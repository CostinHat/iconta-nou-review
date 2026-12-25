"""Recepție Z5. Fiecare nod folosește regulile și serviciile din produs."""
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg2
import pytest

from core import ajustari_fiscale, d101, db, facturi_api, monitor_fiscal, tenant_provisioning, termene_api


@pytest.fixture
def firma_z5():
    schema = "z5_test_" + uuid4().hex
    conn = psycopg2.connect(db.dsn_din_config(db.config_din_env()), connect_timeout=5)
    try:
        with conn.cursor() as c:
            c.execute("SELECT current_database()")
            assert c.fetchone() == ("iconta_test",)
            p = Path(__file__).resolve().parents[1] / "tenant_template.sql"
            c.execute(tenant_provisioning.parametrizeaza_template(p.read_text(), schema))
            c.execute(f"SET LOCAL search_path TO {schema}, public")
        yield conn, schema
    finally:
        conn.rollback()
        conn.close()






def test_AC909_procedura_unica_si_ambiguitate():
    subiect = "privind stabilirea din oficiu a CAS și CASS datorate de persoanele fizice"
    procedura = {"id": 1, "titlu": "Procedură " + subiect}
    ordin = {"id": 2, "titlu": "Ordin ANAF nr. 1457/2026 pentru aprobarea Procedurii " + subiect}
    altul = dict(ordin, id=3, titlu=ordin["titlu"].replace("1457", "1458"))
    def grupuri(*rows):
        return [[r["id"] for r in g] for g in monitor_fiscal.grupeaza_propuneri(rows)]
    assert grupuri(procedura, ordin) == [[1, 2]]
    assert grupuri(ordin, procedura) == [[2, 1]]
    assert grupuri(procedura, ordin, altul) == [[1], [2], [3]]
    assert grupuri(dict(procedura, titlu=procedura["titlu"] + " nerezidente"), ordin) == [[1], [2]]




@pytest.mark.parametrize("nr,asteptat", [(1, "rămâne închisă"), (2, "rămân închise")])
def test_AC922_ciorne_singular_plural(firma_z5, nr, asteptat):
    from core import uc_comun
    conn, schema = firma_z5
    with conn.cursor() as c:
        for i in range(nr):
            c.execute("INSERT INTO inregistrari(data,descriere,sursa,status,document_ref) "
                      "VALUES ('2025-11-12','servicii','manual','ciorna',%s)", (str(i),))
    blocaje = uc_comun.controale_inchidere(conn, schema, 2025, 11)["blocaje"]
    msg, = [b["mesaj"] for b in blocaje if b["cod"] == "CIORNE"]
    assert asteptat in msg


def test_AC913_xml_importat_si_factura_manuala(firma_z5):
    from core import contare_facturi
    conn, _ = firma_z5
    with conn.cursor() as c:
        def primita(nr, xml):
            c.execute("INSERT INTO facturi(numar,data_emitere,directie,status,xml) "
                      "VALUES (%s,'2026-11-20','primita','importata',%s) RETURNING id", (nr, xml))
            return c.fetchone()[0]
        fid = primita("RTK55-001", "<Invoice/>")
        manuala = primita("M-01", None)
    assert "XML" in (facturi_api.detalii_factura(conn, fid)["motiv_legatura_stergere"] or "")
    with pytest.raises(contare_facturi.RefuzContare, match="XML"):
        facturi_api.sterge_factura(conn, fid)
    assert not facturi_api.detalii_factura(conn, manuala)["motiv_legatura_stergere"]
    with conn.cursor() as c:
        c.execute("SELECT id FROM facturi ORDER BY id")
        assert c.fetchall() == [(fid,), (manuala,)]


def test_AC926_forma_juridica_lipsa(firma_z5):
    from core import hotarare_dividende as hd
    from psycopg2.extras import RealDictCursor
    conn, schema = firma_z5
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        c.execute("INSERT INTO firma_profil(id,nume,cui,tip_firma) VALUES(1,'F8','403005055','srl')")
        r = hd.rezumat_cabinet(c, schema, date(2026, 12, 19))
        assert not r["eligibil"] and "completează forma juridică" in r["motiv"].lower()


def test_AC923_stergerea_preferintei_si_camp_omis(firma_z5):
    from core import firma_profil_api as profil
    conn, _ = firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO firma_profil(id,nume,cui,tip_firma,cont_venit_implicit) "
                  "VALUES(1,'F1','403005055','srl','701')")
    for payload, asteptat in [({}, "701"), ({"cont_venit_implicit":""}, None)]:
        r = profil.salveaza_date(conn, payload, user_id=1)
        assert r.get("ok"), r
        with conn.cursor() as c:
            c.execute("SELECT cont_venit_implicit FROM firma_profil WHERE id=1")
            assert c.fetchone() == (asteptat,)


def test_AC915_cont_pe_linie_are_prioritate(monkeypatch, firma_z5):
    from contextlib import nullcontext
    from core import uc_tenants as uc
    conn, schema = firma_z5
    monkeypatch.setattr(uc._uc_comun, "_schema_sau_404", lambda *a: schema)
    monkeypatch.setattr(uc.db, "get_conn", lambda *a: nullcontext(conn))
    monkeypatch.setattr(uc.repo_efactura, "contul_invatat_al_emitentului", lambda *a: ("371",))
    for descriere, asteptat in [("Motorina", "6022"), ("Servicii consultanta", "628"), ("Piesă necunoscută", "371")]:
        r = uc.cont_propus_factura_primita(1, "403005055", descriere, {})
        assert r["cont"] == asteptat
        assert r["carburant"] == (asteptat == "6022")


def test_AC910_refuz_prag_la_campul_valoare(monkeypatch, firma_z5):
    from contextlib import nullcontext
    from core import erori, obiecte_inventar, uc_tenants as uc
    conn, schema = firma_z5
    monkeypatch.setattr(uc.db, "get_conn", lambda *a: nullcontext(conn))
    monkeypatch.setattr(uc.auth_api, "schema_tenant", lambda *a: schema)
    martor = {"operatie":"achizitie", "denumire":"Bun test", "numar":"Z5-17",
              "furnizor_cui":"403005055", "furnizor_nume":"Furnizor test", "cota":21, "data":"2026-11-02"}
    assert obiecte_inventar.e_obiect_inventar(4999, date(2026, 11, 2))
    for valoare in (5000, 5001):
        with pytest.raises(erori.DateInvalide) as e:
            uc.nota_obiect_inventar(1, dict(martor, valoare=valoare), {"uid":1})
        d = e.value.detaliu
        assert isinstance(d, dict), d
        camp, = d["erori_campuri"]
        assert camp["camp"] == "op-valoare"
        assert camp["mesaj"].startswith("Valoarea") and camp["mesaj"].endswith(".")
        assert "Facturi primite" in camp["mesaj"] and "Facturi primite" not in d["mesaj"]


def test_AC911_pdf_separat_pe_exemplar(firma_z5):
    import subprocess
    from core import stat_plata_emis as emis, stat_plata_api as api
    conn, schema = firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO salariati(id,nume) OVERRIDING SYSTEM VALUE VALUES(7,'Test'),(8,'Martor')")
    rand = dict(id=7,nume="Salariat test",brut=5000,net=3000,cas=1250,cass=500,impozit=250,cam=112.5)
    primul = emis._insereaza(conn,schema,rand,2026,11,1,"contabil")
    urm = emis._insereaza(conn,schema,dict(rand,brut=5500,net=3300),2026,11,2,"contabil",primul,"Corecție documentată")
    for eid,net,absent in [(primul,"3.000,00","3.300,00"),(urm,"3.300,00","3.000,00")]:
        pdf = api.fluturas_pdf(conn,schema,7,2026,11,"Firma test",exemplar_id=eid)
        lectura = subprocess.run(["pdftotext","-","-"],input=pdf,capture_output=True,check=True)
        txt = lectura.stdout.decode()
        assert net in txt and absent not in txt
    assert api.fluturas_pdf(conn,schema,8,2026,11,exemplar_id=primul) is None








def test_AC426_documente_etape_si_solduri(firma_z5):
    from core import lichidare
    conn, schema = firma_z5
    corp = dict(operatie="bilant",data="2026-11-30",document="B1",inventar="PV1",evaluare="EV1")
    with pytest.raises(ValueError, match="începerea"):
        lichidare.consemneaza_etapa(conn, schema, corp)
    deschide = dict(corp, operatie="incepere", data="2026-11-01", document="H1")
    r = lichidare.consemneaza_etapa(conn, schema, deschide)
    assert r == lichidare.consemneaza_etapa(conn, schema, deschide) and r["situatie"] == {}
    with conn.cursor() as c:
        c.execute("INSERT INTO solduri_initiale(cont,sold_debitor,sold_creditor) VALUES ('5121',12000,0),('401',0,2000),('1012',0,6000),('1171',0,4000)")
        assert lichidare.consemneaza_etapa(conn, schema, corp)["situatie"] == dict(active="12000.00",datorii="2000.00",alte_pasive="0.00",activ_net="10000.00")
        c.execute("SELECT COUNT(*) FROM inregistrari")
        assert c.fetchone() == (0,)
    with pytest.raises(ValueError, match="diferit"):
        lichidare.consemneaza_etapa(conn, schema, dict(corp,document="B2"))
    from core import uc_tenants, erori
    with pytest.raises(erori.DateInvalide, match="asocia"):
        uc_tenants._partaj_lichidare(conn, schema, date(2026,11,30))
    with conn.cursor() as c:
        c.execute("SELECT COUNT(*) FROM inregistrari")
        assert c.fetchone() == (0,)
    r = lichidare.partaj(6000, profituri=4000, la_data=date(2026,11,30))
    assert (r["castig_impozabil"],r["impozit"]) == (4000,400)


def test_AC912_fisa_factura_sold_pe_rol(firma_z5):
    from core import clienti_api
    conn, schema = firma_z5
    with conn.cursor() as c:
        for i in range(2):
            c.execute("INSERT INTO solduri_parteneri(cont,cui,denumire,data_referinta) VALUES ('4111','RO 123456','Din sold','2026-10-31') ON CONFLICT DO NOTHING")
        c.execute("SELECT count(*) FROM clienti WHERE cui='123456'")
        assert c.fetchone() == (1,)
        c.execute("INSERT INTO facturi(tip,directie,numar,data_emitere,tert_cui,tert_nume,tert_adresa,tert_oras) VALUES ('factura','emisa','1','2026-11-01','123456','Din factură','Strada 1','Cluj')")
        r = clienti_api.din_evidenta(conn,"clienti","RO 123456")
        assert (r["nume"],r["adresa"],r["surse"]["nume"],r["surse"]["adresa"]) == ("Din sold","Strada 1","fișa clientului","ultima factură")
        assert clienti_api.din_evidenta(conn,"furnizori","123456") == {"surse":{}}
        c.execute("DELETE FROM clienti")
        assert clienti_api.din_evidenta(conn,"clienti","123456")["surse"]["nume"] == "ultima factură"
        c.execute("INSERT INTO solduri_parteneri(cont,cui,denumire) VALUES ('401','DE944','Sold furnizor')")
        c.execute("DELETE FROM furnizori WHERE cui='DE944'")
        assert clienti_api.din_evidenta(conn,"furnizori","DE944") == {"nume":"Sold furnizor","surse":{"nume":"soldul partenerului"}}
        alta = "z5_alta_" + uuid4().hex
        template = (Path(__file__).resolve().parents[1] / "tenant_template.sql").read_text()
        c.execute(tenant_provisioning.parametrizeaza_template(template, alta))
        c.execute(f"SET LOCAL search_path TO {alta}, public")
        assert clienti_api.din_evidenta(conn,"clienti","123456") == {"surse":{}}
        for nr in ("1","2"):
            c.execute("INSERT INTO facturi(tip,directie,numar,data_emitere,tert_cui,tert_nume) VALUES ('factura','emisa',%s,'2026-11-01','123456','Altă firmă')",(nr,))
        c.execute("SELECT COUNT(*) FROM clienti WHERE cui='123456'")
        assert c.fetchone() == (1,)
        assert clienti_api.din_evidenta(conn,"clienti","123456")["nume"] == "Altă firmă"
        c.execute(f"SET LOCAL search_path TO {schema}, public")
        assert clienti_api.din_evidenta(conn,"clienti","123456")["nume"] == "Din factură"




def test_AC928_migrare_consum_si_revenire(firma_z5):
    from core import consum_ai, migrare_17_5_z5 as mig
    from types import SimpleNamespace as Obj
    conn, schema = firma_z5
    mig.aplica(conn,[schema])
    mig.aplica(conn,[schema])
    from core import migrari_registru
    template = (Path(__file__).resolve().parents[1] / "tenant_template.sql").read_text()
    with conn.cursor() as verificator:
        assert migrari_registru._schema_z5(verificator, [schema], template, True) == []
        # firma mai veche: `facturi` are altă ordine a coloanelor decât șablonul, deci nu e o diferență a migrării; un trigger oprit este
        verificator.execute("SAVEPOINT firma_veche")
        verificator.execute("ALTER TABLE facturi ADD COLUMN proba_ordine text")
        assert migrari_registru._schema_z5(verificator, [schema], template, True) == []
        verificator.execute("ALTER TABLE facturi DISABLE TRIGGER z5_fisa_din_factura")
        assert migrari_registru._schema_z5(verificator, [schema], template, True) == ["Structură Z5 diferită în " + schema]
        verificator.execute("ROLLBACK TO SAVEPOINT firma_veche")
    with conn.cursor() as verificator:
        verificator.execute("SELECT 'regularizari_avans_numerar'::regclass::oid")
        id_tabel_z19 = verificator.fetchone()
    mig.revino(conn,[schema])
    with conn.cursor() as verificator:
        verificator.execute("SELECT 'regularizari_avans_numerar'::regclass::oid")
        assert verificator.fetchone() == id_tabel_z19
        assert migrari_registru._schema_z5(verificator, [schema], template, False) == []
    mig.aplica(conn,[schema])
    doc = str(uuid4())
    resp = Obj(id="msg1",model="claude-sonnet-4-6",usage=Obj(input_tokens=1000,output_tokens=500))
    with conn.cursor() as c:
        c.execute("INSERT INTO public.accounting_firms(nume) VALUES ('Z5') RETURNING id")
        cabinet = c.fetchone()[0]
        c.execute("INSERT INTO public.tenants(nume,schema_name,cui,accounting_firm_id) VALUES ('Z5',%s,'123456',%s) RETURNING id",(schema,cabinet))
        tid = c.fetchone()[0]
        for apel in ("msg1","msg1","msg2"):
            resp.id = apel
            consum_ai.scrie(conn,resp,tid,doc,"document_portal")
        c.execute("UPDATE public.consum_ai SET moment='2026-12-10T12:00Z' WHERE tenant_id=%s",(tid,))
        [r] = consum_ai.raport(conn,[tid],2026,12)
        assert r["apeluri"] == 2 and r["documente"] == 1 and Decimal(r["usd"]) == Decimal("0.021")
        assert consum_ai.raport(conn,[],2026,12) == []
        [platforma] = consum_ai.raport(conn,[],2026,12,detaliat=True)
        assert platforma["firma"] == tid and platforma["nume"] == "Firma #" + str(tid)
        assert platforma["operatie"] == "document_portal" and platforma["apeluri"] == 2
        assert consum_ai.cost({"input_tokens":1000,"output_tokens":500},{"input_tokens":"2","output_tokens":"6"}) == Decimal("0.005")
        resp.model = "model-necotat"
        resp.id = "msg3"
        consum_ai.scrie(conn,resp,tid,doc,"document_portal")
        c.execute("UPDATE public.consum_ai SET moment='2026-12-10T12:00Z' WHERE tenant_id=%s",(tid,))
        assert consum_ai.raport(conn,[tid],2026,12)[0]["usd"] is None
        with pytest.raises(ValueError,match="date"):
            mig.revino(conn,[schema])






def test_AC690_previzualizare_goala_cu_evidenta_si_sursa_lipsa(firma_z5):
    import json, os
    from core import tenant_stergere as ts, migrare_17_5_z5 as z5, migrare_17_5_z3 as z3
    conn,schema = firma_z5
    with conn.cursor() as c:
        z3.aplica(conn)
        z5.aplica(conn,[schema])
        c.execute("INSERT INTO public.accounting_firms(nume) VALUES ('Cabinet de test Z5') RETURNING id")
        cabinet = c.fetchone()[0]
        c.execute("INSERT INTO public.tenants(nume,schema_name,cui,accounting_firm_id) VALUES ('Firma test',%s,'123456',%s) RETURNING id",(schema,cabinet))
        tid = c.fetchone()[0]
        def martor():
            c.execute("SELECT (SELECT count(*) FROM inregistrari),(SELECT count(*) FROM artefacte_produse),(SELECT count(*) FROM public.firme_scoase),(SELECT count(*) FROM public.tenants WHERE id=%s)",(tid,))
            return c.fetchone()
        for caz in ("goala","patru_note","necunoscut"):
            if caz == "patru_note":
                c.execute("INSERT INTO inregistrari(data,status,sursa,descriere) SELECT '2026-11-20','validata','test','Probă' FROM generate_series(1,4)")
                c.execute("INSERT INTO artefacte_produse(fel,cheie,exemplar,amprenta) VALUES ('test','raport',1,'martor')")
            elif caz == "necunoscut":
                c.execute("ALTER TABLE etransport_trimiteri RENAME TO etransport_lipseste")
            inainte = martor()
            p = ts.previzualizare(conn,tid)
            e = ts.pentru_ecran(p)
            assert martor() == inainte and e["se_poate_sterge"] == (caz == "goala")
            verificate = {r["cheie"]:r["numar"] for r in p["verificari"]}
            assert len([r for r in e["verificari"] if r["baza"]]) == 5
            assert verificate["inregistrari"] == (0 if caz == "goala" else 4)
            assert verificate["artefacte_produse"] == (0 if caz == "goala" else 1)
            assert verificate["etransport_trimiteri"] == (None if caz=="necunoscut" else 0)
            if os.environ.get("ICONTA_PROBE_Z5"):
                (Path(os.environ["ICONTA_PROBE_Z5"])/("scoatere_"+caz+".json")).write_text(json.dumps(e,ensure_ascii=False))


def test_AC688_clichetul_cade_la_un_camp_nou():
    from scripts import scan_r97_livrat_tacut as scan
    def rezultat(payload):
        chei = scan.chei_recursiv(payload)
        sigur, *_ = scan.clasifica(chei, "r.detalii", "r.detalii")
        return [dict(fisier="ecran.js",ruta="/stat",tacut_sigur=sigur)]
    reper = {"ecran.js|/stat":[]}
    assert not any(scan.compara_cu_reper(rezultat({"detalii":125}),reper).values())
    assert scan.compara_cu_reper(rezultat({"detalii":125,"camp_livrat_nou":125}),reper)["campuri_noi"] == [("ecran.js|/stat","camp_livrat_nou")]
    assert scan.compara_cu_reper([],reper)["perechi_nemasurate"] == list(reper)




def test_AC928_deduplicare_la_doua_documente(monkeypatch):
    from core import cote_tva
    apeluri = []
    monkeypatch.setattr(cote_tva, "potriveste_cota", lambda d, platitor_tva: apeluri.append((d, platitor_tva)) or 21)
    raspunsuri = {}
    for descrieri in ([" A ", "B"], ["A", ("B", False)]):
        cote_tva.intreaba(descrieri, True, raspunsuri=raspunsuri)
    assert apeluri == [("A", True), ("B", True), ("B", False)]


def test_AC928_clientii_text_si_imagine_jurnalizeaza_aceeasi_lucrare(firma_z5, monkeypatch):
    from contextlib import nullcontext
    import sys
    from types import SimpleNamespace as Obj
    from core import ai_client, consum_ai, migrare_17_5_z5
    conn, schema = firma_z5
    migrare_17_5_z5.aplica(conn, [schema])
    with conn.cursor() as c:
        c.execute("INSERT INTO public.accounting_firms(nume) VALUES ('Cabinet Z5') RETURNING id")
        cabinet = c.fetchone()[0]
        c.execute("INSERT INTO public.tenants(nume,schema_name,cui,accounting_firm_id) VALUES ('Z5',%s,'123456',%s) RETURNING id",
                  (schema, cabinet))
        tid = c.fetchone()[0]
    apeluri = iter(["z5-text", "z5-imagine"])
    def raspunde(**kwargs):
        return Obj(id=next(apeluri), model="claude-sonnet-4-6", content=[Obj(type="text", text="Rezultat")],
                   usage=Obj(input_tokens=1000, output_tokens=500, cache_read_input_tokens=20, cache_creation_input_tokens=10,
                             cache_creation=Obj(ephemeral_5m_input_tokens=0, ephemeral_1h_input_tokens=10)))
    monkeypatch.setitem(sys.modules, "anthropic", Obj(Anthropic=lambda **kw: Obj(messages=Obj(create=raspunde))))
    monkeypatch.delenv(ai_client.CHEIE_SIMULAT, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "simulare-locala")
    monkeypatch.setattr(db, "get_conn", lambda: nullcontext(conn))
    doc = uuid4()
    with consum_ai.lucrare(schema, "factura", document=doc):
        assert ai_client.genereaza_text("text exclus din jurnal") == "Rezultat"
    with consum_ai.lucrare(schema, "propunere_cota", document=doc):
        assert ai_client.citeste_imagini([(b"date sintetice","image/png")], "OCR exclus") == "Rezultat"
    with conn.cursor() as c:
        c.execute("SELECT COUNT(*),count(DISTINCT document), min(moneda), SUM(usd),bool_and(tenant_id=%s),min(tarif_din) FROM public.consum_ai",(tid,))
        assert c.fetchone() == (2,1,"USD",Decimal("0.021132"),True,date(2026,12,23))
        c.execute("SELECT to_jsonb(a)::text FROM public.consum_ai a")
        assert all("exclus" not in row[0] and "sintetice" not in row[0] for row in c.fetchall())


def test_AC912_fisa_clientului_strain_are_tara_din_factura(firma_z5):
    """Fișa creată din factură păstrează țara clientului străin (și niciun județ); la clientul din România țara rămâne necompletată, ca până acum."""
    conn, _ = firma_z5
    with conn.cursor() as c:
        for nr, cui, tara, judet in (("1", "DE811", "DE", "BY"), ("2", "123456", "RO", "CJ")):
            c.execute("INSERT INTO facturi(tip,directie,numar,data_emitere,tert_cui,tert_nume,tert_tara,tert_judet) "
                      "VALUES ('factura','emisa',%s,'2026-11-01',%s,'Client',%s,%s)", (nr, cui, tara, judet))
        c.execute("SELECT cui,tara,judet FROM clienti ORDER BY id")
        assert c.fetchall() == [("DE811", "DE", None), ("123456", None, "CJ")]
