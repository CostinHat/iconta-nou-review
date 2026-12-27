from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
import psycopg2
import pytest
from core import ajustari_fiscale, d101, db, eticheta_nota, facturi_api, tenant_provisioning, termene_api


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


@pytest.mark.parametrize("manual,p23,baza,impozit", [({}, 11066, 69161, 11066), ({"P23": 0}, 0, 58095, 9295),
                                                   ({"P23": 5000}, 5000, 63095, 10095)])
def test_AC903_rulajul_si_ajustarea(manual, p23, baza, impozit):
    conturi = ajustari_fiscale.din_conturi({"chelt_impozit": 11066, "amenzi": 1000})
    r, _ = d101.calcul_cu_ajustari({}, 2026, {"P1": 100000, "P2": 42905}, manual, date(2026, 12, 31),
                                   din_conturi=conturi)
    assert [r.P.get(k, 0) for k in ("P23", "P25", "P34", "P40", "P41")] == [p23, 1000, p23+1000, baza, impozit]


def test_AC916_o_singura_consumare_pe_linie(firma_z5):
    conn, _ = firma_z5
    with conn.cursor() as c:
        def factura(nr, q, original=None):
            c.execute("INSERT INTO facturi(numar,data_emitere,storno_din_id) VALUES (%s,'2026-11-20',%s) RETURNING id",
                      (nr, original))
            fid = c.fetchone()[0]
            c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva) "
                      "VALUES (%s,'Marfa A',%s,80,21) RETURNING id", (fid, q))
            return fid, c.fetchone()[0]
        fid, linie = factura("47", 20)
        orig = {"linii": [{"id": linie, "cantitate": 20, "descriere": "Marfa A"}]}
        def rezerva(q):
            return facturi_api._linii_de_stornat(conn, orig, [{"linie_id": linie, "cantitate": q}])
        rezerva(5)
        sid, sl = factura("49", -5, fid)
        c.execute("INSERT INTO stornari_facturi VALUES (%s,%s,'nou',%s)", (sid, fid, str(uuid4())))
        c.execute("INSERT INTO stornari_facturi_linii VALUES (%s,%s,%s,5)", (sl, sid, linie))
        c.execute("SELECT vanduta-stornata FROM cantitati_stornate_linii WHERE linie_sursa=%s", (linie,))
        assert c.fetchone() == (Decimal(15),)
        assert rezerva(12)[0]["cantitate"] == 12
        with pytest.raises(ValueError, match="disponibil"):
            rezerva(16)


def test_AC917_419_nu_se_conteaza_pe_brut(firma_z5):
    from core import avans_bancar, reconciliere_api
    conn, schema = firma_z5
    linie = dict(tip="incasare",valuta="RON",suma=1210,cont_bancar="5121.01",
                 nota_propusa={"debit":"5121.01","credit":"419","sigur":True})
    for alegere in ("419",None):
        nota,motiv = reconciliere_api.nota_aleasa(conn,schema,linie,alegere,{"nume":"Client test"})
        assert nota is None and "avans" in motiv.lower() and "document" in motiv.lower()
    assert avans_bancar.imparte(1210,21) == (1000,210)
    assert avans_bancar.imparte(300,21) == (Decimal("247.93"),Decimal("52.07"))


def test_AC917_referinta_rest_si_ambiguitate():
    from core import reconciliere
    f = dict(id=1,directie="emisa",serie="F1A",numar="47",data_emitere="2026-10-01",tert_cui="123456",sold=1452,total=1936)
    altele = [f, dict(f, id=2,numar="48",data_emitere="2026-10-15")]
    linie = dict(cui="123456", suma=1600, tip="incasare", descriere="factura F1A 48", data="2026-11-01")
    r = reconciliere.potriveste_linie(linie,altele)
    assert r["status"] == "galben" and r["alocari"] == [dict(factura_id=2,suma=1452)]
    r = reconciliere.potriveste_linie(dict(linie, descriere="F1A 47 și F1A 48"), altele)
    assert r["status"] == "rosu" and not r["alocari"]
    for descriere, moneda in [("factura F1A47 și factura F1A48", "RON"), ("factura F1A48", "EUR")]:
        r = reconciliere.potriveste_linie(dict(linie, cui=None, descriere=descriere),
                                          [dict(x, moneda=moneda) for x in altele])
        assert r["status"] == "rosu" and not r["alocari"]

@pytest.mark.parametrize("construieste", ["nota_garantie_achizitie", "nota_garantie_vanzare", "nota_restituire_consumator"])
def test_AC985_numar_si_suma(construieste):
    from core import sgr
    nota = getattr(sgr, construieste)
    for numar, suma in [(100, 70), (None, "0.499"), (None, "0.49"), (1.5, None), (0, 50)]:
        with pytest.raises(ValueError):
            nota(numar, suma)
    for numar, suma in [(100, 50), (100, None), (None, "50.00")]:
        assert nota(numar, suma)["linii"][0][2] == Decimal(50)


@pytest.mark.parametrize("datorat, inregistrat, directie, suma", [
    (8660, 5000, "691 = 4411", "3.660"), (8660, 9000, "4411 = 691", "340"),
    (9410, 5000, "691 = 4411", "4.410"), (8660, 8660, None, None)])
def test_AC973_comparatie_anuala(monkeypatch, datorat, inregistrat, directie, suma):
    from types import SimpleNamespace
    from core import d101_reconciliere, uc_declaratii
    monkeypatch.setattr(d101_reconciliere, "_baza_contabila_independenta", lambda *a: {})
    r = SimpleNamespace(an=2026, P={"P41": 9410, "P48": datorat}, chelt_impozit_691=inregistrat)
    rand, = [c for c in uc_declaratii._fata_de_balanta_d101(None, None, r)["constatari"] if c["cont"] == "691"]
    assert rand["stare"] == ("galben" if directie else "verde")
    assert "rd.48" in rand["mesaj"]
    if directie:
        assert directie in rand["mesaj"] and suma in rand["mesaj"]


def test_AC987_impozit_la_leu_si_net():
    from core.contracte_speciale import calcul_zilier, calcul_mandat
    z = calcul_zilier(500, date(2026, 11, 30))
    assert (z["cas"], z["impozit"], z["net"]) == (125, 38, 337)
    m = calcul_mandat(1005, cu_cam=True)
    assert (m["cas"], m["cass"], m["impozit"], m["net"]) == (251, 101, 65, 588)


def test_AC440_1_denumire_din_ultima_factura():
    from core import d394
    from core.test_declaratii_speciale_17_5_K5 import _date394, Perioada
    d = _date394({})
    d["facturi"][0]["data_emitere"] = "2026-11-29"
    d["facturi"][1]["data_emitere"] = "2026-11-02"
    profil = {"tip_decont":"lunar", "platitor_tva":True, "cui":"14399840", "nume":"Test"}
    r = d394.calcul_d394(profil, Perioada(2026, luna=11), d)
    assert list(r.op1.items()) == [(("L", 1, 21, "403000015", d["facturi"][0]["nume"]), [2, 300, 63])]
    assert any(all(f["nume"] in a for f in d["facturi"]) for a in r.avertismente)
    d["facturi"][1]["data_emitere"] = "2026-11-29"
    egal = d394.calcul_d394(profil, Perioada(2026, luna=11), d)
    assert list(egal.op1)[0][-1] == d["facturi"][1]["nume"]
    d["facturi"][1]["cota"] = 11
    separat = d394.calcul_d394(profil, Perioada(2026, luna=11), d)
    assert {k[2] for k in separat.op1} == {11, 21}
    d["facturi"][1].update(cui="14399840", nume=d["facturi"][0]["nume"], cota=21)
    separat = d394.calcul_d394(profil, Perioada(2026, luna=11), d)
    assert {k[3] for k in separat.op1} == {"403000015", "14399840"}


def test_AC902_doua_perioade_la_acelasi_termen(monkeypatch):
    trim = dict(tip="d100", an=2026, luna=9, termen="2026-10-26", perioada="T3/2026")
    luna = dict(trim, perioada="09/2026")
    for azi, restante in [(date(2026, 10, 20), False), (date(2026, 11, 1), True)]:
        def vector(*a, **k):
            return {"datorate": [trim] if k["jos"] is None or k["jos"] <= date(2026, 10, 26) else []}
        monkeypatch.setattr(termene_api.cf, "obligatii_datorate", vector)
        rez = termene_api.termene_firma({}, False, set(), azi, restante=restante,
                                      declaratii_fapt=lambda *a: {"datorate": [luna, luna, trim]})
        assert [x["perioada"] for x in rez] == ["T3/2026", "09/2026"]


def test_AC918_regularizare_fara_document_refuzata_la_emitere(monkeypatch, firma_z5):
    from contextlib import nullcontext
    from core import uc_tenants as uc, erori
    from main import EmitereIn
    conn, schema = firma_z5
    monkeypatch.setattr(uc._uc_comun,"_preincalzeste_cursul",lambda *a: None)
    monkeypatch.setattr(uc._uc_comun,"_platitor_tva_tert",lambda *a: True)
    monkeypatch.setattr(uc._uc_comun,"_schema_sau_404",lambda *a: schema)
    monkeypatch.setattr(uc._uc_comun,"_intreaba_modelul",lambda *a: {})
    monkeypatch.setattr(uc.db,"get_conn",lambda *a: nullcontext(conn))
    factura = EmitereIn(tert_nume="Client",tert_cui="403005055",data_emitere="2026-11-02",
        tip_operatiune="regularizare_avans",linii=[dict(descriere="Servicii",cantitate=1,
        pret_unitar=2000,cota_tva=21,um="buc",cont_venit="704")])
    with pytest.raises(erori.DateInvalide) as e:
        uc.facturi_emite(1,factura,{"uid":1})
    assert isinstance(e.value.detaliu,dict) and e.value.detaliu.get("cod")=="AVANS_REGULARIZARE"
    with conn.cursor() as c:
        c.execute("SELECT COUNT(*) FROM facturi")
        assert c.fetchone()[0]==0


def test_AC902_ambele_xml_pe_aceleasi_note(firma_z5, tmp_path):
    import os
    from xml.etree import ElementTree as ET
    from core import d100
    from core.common import Perioada
    conn, schema = firma_z5
    with conn.cursor() as c:
        c.execute("""INSERT INTO firma_profil(id,nume,cui,adresa,oras,judet,caen,banca,iban,regim_fiscal,
                  platitor_tva,tip_decont,declarant_nume,declarant_prenume,declarant_functie,luna_preluare)
                  VALUES(1,'PROBA Z5','14399840','Str 1','București','B','6202','BCR','RO49RNCB0000000000000001',
                         'profit',true,'L','Pop','Ion','administrator','2020-01-01')""")
        for d, cr, suma in [('4111','704','29162.50'), ('457','446','3200'), ('457','5121','16800')]:
            c.execute("""INSERT INTO inregistrari(data,status,sursa,descriere,document_ref)
                      VALUES ('2026-09-20','validata','test','document Z5','Z5') RETURNING id""")
            c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)",
                      (c.fetchone()[0], d, cr, suma))
    from core import repo_main
    with conn.cursor() as c:
        c.execute("INSERT INTO public.accounting_firms(nume) VALUES ('D100 test') RETURNING id")
        cabinet = c.fetchone()[0]
        c.execute("INSERT INTO public.tenants(nume,schema_name,cui,accounting_firm_id) VALUES ('D100',%s,'14399840',%s) RETURNING id", (schema,cabinet))
        tid = c.fetchone()[0]
    for nume, rezultat, asteptat in [
        ("D100_09", d100.genereaza_lunar(conn, schema, 2026, 9), ("604", "3200")),
        ("D100_T3", d100.genereaza(conn, schema, Perioada(2026, trim=3)), ("103", "4666"))]:
        xml, _ = rezultat
        assert [(r.get("cod_oblig"),r.get("suma_dat")) for r in ET.fromstring(xml).findall(".//{*}obligatie")] == [asteptat]
        (Path(os.environ.get("ICONTA_PROBE_Z19", tmp_path)) / (nume + ".xml")).write_text(xml)
        with conn.cursor() as c:
            depunere = 1 if nume == "D100_09" else 2
            c.execute("INSERT INTO public.declaratii_depuse(tenant_id,an,luna,tip,xml,nr_depunere) VALUES (%s,2026,9,'d100',%s,%s)", (tid,xml,depunere))
            chei = repo_main.perioade_depuse_termene(c, tid)
            assert ("d100",2026,9,"09/2026") in chei
            assert (("d100",2026,9,"T3/2026") in chei) == (depunere == 2)


def test_AC902_depunerea_lunara_pastreaza_trimestrul(monkeypatch):
    zi = date(2026,10,20)
    trimestru = dict(tip="d100",an=2026,luna=9,termen="2026-10-26",perioada="T3/2026")
    lunar = dict(trimestru,perioada="09/2026")
    monkeypatch.setattr(termene_api.cf,"obligatii_datorate",lambda *a,**k:{"datorate":[trimestru]})
    for depuse, ramas in [({("d100",2026,9,"09/2026")},[trimestru]),({("d100",2026,9,"T3/2026")},[lunar]),
                           ({("d100",2026,9)},[trimestru,lunar])]:
        assert termene_api.termene_firma({},False,depuse,zi,declaratii_fapt=lambda *a:{"datorate":[lunar]}) == ramas


def test_AC902_cabinetul_numara_firma_pe_perioada():
    t = dict(tip="d100", an=2026, luna=9, termen="2026-10-26", perioada="T3/2026")
    grup = termene_api.portofoliu([dict(tenant_id=1, nume="Test", termene=[t, dict(t, perioada="09/2026")])],
                                  azi=date(2026, 10, 20))["grupuri"][0]
    assert [(i["nr_firme"], i["firme"][0]["perioada"]) for i in grup["items"]] == [(1, "09/2026"), (1, "T3/2026")]


def test_AC916_contori_concurenta_si_revenire():
    """Două sesiuni PostgreSQL la barieră. O singură cerere de 12 încape în restul 15."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from core import migrare_17_5_z19 as mig
    dsn = db.dsn_din_config(db.config_din_env())
    schema = "z5_storno_" + uuid4().hex
    conn = psycopg2.connect(dsn)
    def factura(c, nr, cant, original=None):
        c.execute("INSERT INTO facturi(numar,data_emitere,storno_din_id) VALUES (%s,'2026-11-20',%s) RETURNING id",(nr,original))
        fid = c.fetchone()[0]
        c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva) VALUES (%s,'Marfă',%s,80,21) RETURNING id",(fid,cant))
        return fid, c.fetchone()[0]
    def storno(c, nr, cant):
        sid, linie = factura(c,nr,-cant,fid)
        c.execute("INSERT INTO stornari_facturi VALUES (%s,%s,'nou',%s)",(sid,fid,str(uuid4())))
        c.execute("INSERT INTO stornari_facturi_linii VALUES (%s,%s,%s,%s)",(linie,sid,lid,cant))
    def consumat(c):
        c.execute("SELECT stornata FROM cantitati_stornate_linii WHERE linie_sursa=%s",(lid,))
        return c.fetchone()[0]
    try:
        with conn.cursor() as c:
            c.execute("SELECT current_database()")
            assert c.fetchone() == ("iconta_test",)
            c.execute(tenant_provisioning.parametrizeaza_template(Path("tenant_template.sql").read_text(),schema))
            c.execute(f"SET search_path TO {schema}, public")
            fid,lid = factura(c,"47",20)
            storno(c,"48",5)
            c.execute("UPDATE cantitati_stornate_linii SET stornata=10 WHERE linie_sursa=%s",(lid,))
            # Leagă verificarea de tranzacția de probă; revenirea nu atinge jurnalul unei alte firme.
            c.execute("SAVEPOINT inainte_migrare")
            mig.aplica(conn,[schema])
            mig.aplica(conn,[schema])
            assert consumat(c) == 5
            mig.revino(conn,[schema])
            assert consumat(c) == 10
            c.execute("ROLLBACK TO SAVEPOINT inainte_migrare")
            mig.aplica(conn,[schema])
            assert consumat(c) == 5
            # Publicarea fixturei e necesară celorlalte două sesiuni. Numai datele firmei de test persistă.
            c.execute("ROLLBACK TO SAVEPOINT inainte_migrare")
            c.execute("UPDATE cantitati_stornate_linii SET stornata=5 WHERE linie_sursa=%s",(lid,))
        conn.commit()
        bariera = Barrier(2,timeout=10)
        def incearca(nr):
            worker=psycopg2.connect(dsn)
            try:
                with worker.cursor() as c:
                    c.execute(f"SET LOCAL search_path TO {schema},public")
                    bariera.wait()
                    try:
                        facturi_api._linii_de_stornat(worker,{"linii":[{"id":lid,"cantitate":20,"descriere":"Marfă"}]},
                                                     [{"linie_id":lid,"cantitate":12}])
                    except ValueError as e:
                        assert "disponibil" in str(e)
                        return False
                    storno(c,nr,12)
                worker.commit()
                return True
            finally:
                worker.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(incearca, ("49","50"))) == [False, True]
        with conn.cursor() as c:
            assert 20 - consumat(c) == 3
            c.execute("SELECT count(*) FROM miscari_stoc")
            assert c.fetchone() == (0,)
    finally:
        conn.rollback()
        with conn.cursor() as c:
            c.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        conn.commit()
        conn.close()
from core.test_fluxuri_17_5_K56 import (CLIENT, caz, firma, deschise, emisa, jurnal, linie, numere, ok, refuz, req, rows)

def test_AC918_numerar_pastreaza_chitanta_si_legatura_in_casa(caz):
    rows(caz, "UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    corp = dict(data="2026-11-12",categorie="incasare_client",partener="Client dosar",cui=CLIENT,
                suma=1210,avans=True,cerere_avans=str(uuid4()))
    inainte = numere(caz)
    refuz(req(caz,"POST","casa/operatiuni",corp),"cotă","cota")
    assert numere(caz) == inainte
    corp["cota_avans"] = 21
    op = ok(req(caz,"POST","casa/operatiuni",corp))
    [incasare] = op["operatiuni"]
    fid = incasare["factura_id"]
    assert incasare["avans"] and fid
    assert rows(caz, "SELECT factura_id,suma FROM chitante WHERE casa_operatiune_id=%s AND NOT anulata",
                (incasare["id"],)) == [(fid,1210)]
    assert jurnal(caz,"2026-11-12") == {("5311","4111"):1210,("4111","419"):1000,("4111","4427"):210}
    cale = f"casa/operatiuni/{incasare['id']}/leaga"
    refuz(req(caz,"POST",cale,{"factura_id":fid}),"legată")
    refuz(req(caz,"POST","casa/operatiuni",corp),"deja")
    params=dict(cui=CLIENT,moneda="RON",data="2026-11-20")
    assert ok(req(caz,"GET","avansuri-disponibile",params=dict(params,moneda="EUR")))["avansuri"] == []
    [disponibil] = ok(req(caz,"GET","avansuri-disponibile",params=params))["avansuri"]
    assert (disponibil["casa_id"],Decimal(disponibil["baza"]),Decimal(disponibil["tva"])) == (incasare["id"],1000,210)
    selectie = dict(tip_operatiune="regularizare_avans",avans_casa_id=incasare["id"],avans_baza=1000,avans_tva=210)
    finala = ok(emisa(caz,[linie("Servicii dosar",2000)],**selectie))["factura_id"]
    assert jurnal(caz,"2026-11-20") == {("4111","704"):2000,("4111","4427"):420,("419","4111"):1000,("4427","4111"):210}
    assert deschise(caz)[finala] == 1210
    assert not ok(req(caz,"GET","avansuri-disponibile",params=params))["avansuri"]
    refuz(emisa(caz,[linie("Servicii dosar",2000)],**selectie),"consumat","disponibil")
    assert rows(caz,"SELECT count(*) FROM extras_linii") == [(0,)]
    assert rows(caz,"SELECT count(*) FROM avansuri_bancare_incasate") == [(0,)]
    assert rows(caz,"SELECT count(*) FROM regularizari_avans_bancar") == [(0,)]


def test_AC440_1_operatie_manuala_si_document():
    from core import d394
    from core.common import Perioada
    from core.test_d394 import PROF
    from core.test_declaratii_speciale_17_5_K5 import _date394
    date = _date394({})
    date["facturi"] = date["facturi"][:1]
    nume = date["facturi"][0]["nume"]
    op = dict(tip="L", tip_partener=1, cota=21, cuiP="RO403000015", denP="Alt nume",
              nrFact=1, baza=200, tva=42)
    rezultat = d394.calcul_d394(PROF, Perioada(2026, luna=11), date, {"operatiuni": [op]})
    assert list(rezultat.op1.items()) == [(("L", 1, 21, "403000015", nume), [2, 300, 63])]


def test_AC917_referinta_cu_alt_cui():
    from core import reconciliere
    factura = dict(id=1,directie="emisa",serie="F1A",numar="F1A48",data_emitere="2026-10-01",
                   tert_cui="14399840",sold=1452,total=1936)
    linie = dict(cui="403000015",suma=100,tip="incasare",descriere="factura F1A48",data="2026-11-01")
    rezultat = reconciliere.potriveste_linie(linie,[factura])
    assert rezultat["status"] == "rosu" and not rezultat["alocari"]


def test_AC918_suma_partiala_cu_tva_calculata(caz):
    rows(caz, "UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    operatie = dict(data="2026-11-12",categorie="incasare_client",partener="Client dosar",cui=CLIENT,
                    suma=1210,avans=True,cerere_avans=str(uuid4()),cota_avans=21)
    incasare, = ok(req(caz, "POST", "casa/operatiuni", operatie))["operatiuni"]
    assert incasare.get("factura_id"), "La încasare trebuie emisă factura de avans."
    selectat = dict(tip_operatiune="regularizare_avans", avans_casa_id=incasare["id"], avans_baza=250)
    ok(emisa(caz, [linie("Servicii dosar", 2000)], **selectat))
    assert rows(caz, "SELECT baza_folosita,tva_folosita FROM avansuri_numerar") == [(250, Decimal("52.50"))]


@pytest.mark.parametrize("cui", ["123456", None])
def test_AC917_doua_facturi_numite_platite_integral(cui):
    from core import reconciliere
    f = lambda i, nr, sold, **x: dict(dict(id=i, directie="emisa", serie="F1A", numar=nr, data_emitere="2026-10-0%d" % i, tert_cui="123456",
                                           sold=sold), **x)
    linie = dict(cui=cui, suma=300, tip="incasare", descriere="plata F1A 47 si F1A 48", data="2026-11-01")
    r = reconciliere.potriveste_linie(linie, [f(1, "47", 100), f(2, "48", 200)])
    assert r["alocari"] == [dict(factura_id=1, suma=100), dict(factura_id=2, suma=200)]
    for linie2, a_doua in ((dict(linie, suma=250), {}), (linie, {"tert_cui": "654321"}), (linie, {"data_emitere": "2026-12-01"})):
        r = reconciliere.potriveste_linie(linie2, [f(1, "47", 100), f(2, "48", 200, **a_doua)])
        assert r["status"] == "rosu" and not r["alocari"]


@pytest.mark.parametrize("randuri,asteptat", [
    (None, {("d100", 2026, 9), ("d100", 2026, 9, "09/2026"), ("d100", 2026, 9, "T3/2026")}),
    ({"obligatii": [{"cod_oblig": "605"}]}, {("d100", 2026, 9)}),
    ({"obligatii": [{"cod_oblig": "604"}]}, {("d100", 2026, 9, "09/2026")}),
    ({"obligatii": [{"cod_oblig": "103"}]}, {("d100", 2026, 9, "T3/2026")})])
def test_AC902_depunerea_fara_coduri_ramane_depusa(randuri, asteptat):
    from core import repo_main
    class Cursor:
        raspunsuri = [[("d100", 2026, 9)], [(2026, 9, randuri, None)]]
        def execute(self, *a): pass
        def fetchall(self): return self.raspunsuri.pop(0)
    assert repo_main.perioade_depuse_termene(Cursor(), 1) == asteptat


def test_AC918_avans_numerar_de_la_client_fara_cui(caz):
    """[Z19-V-918] Persoana fizică fără cod fiscal: avansul se documentează pe numele ei și se consumă numai la factura ei."""
    rows(caz, "UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    corp = dict(data="2026-11-12", categorie="incasare_client", partener="Ion  Popa", suma=1210, avans=True, cerere_avans=str(uuid4()), cota_avans=21)
    [incasare] = ok(req(caz, "POST", "casa/operatiuni", corp))["operatiuni"]
    assert rows(caz, "SELECT coalesce(tert_cui,''),tip_operatiune FROM facturi WHERE id=%s", (incasare["factura_id"],)) == [("", "avans")]
    assert jurnal(caz, "2026-11-12") == {("5311", "4111"): 1210, ("4111", "419"): 1000, ("4111", "4427"): 210}
    params = dict(moneda="RON", data="2026-11-20")
    [av] = ok(req(caz, "GET", "avansuri-disponibile", params=dict(params, nume="ion popa")))["avansuri"]
    assert av["casa_id"] == incasare["id"]
    for alt in (dict(nume="Ion Popescu"), dict(nume=""), dict(cui=CLIENT, nume="Ion Popa")):
        assert ok(req(caz, "GET", "avansuri-disponibile", params=dict(params, **alt)))["avansuri"] == []
    alegere = dict(tip_operatiune="regularizare_avans", avans_casa_id=incasare["id"], avans_baza=1000, tert_cui=None, tert_pf=True)
    servicii = [linie("Servicii dosar", 2000)]
    refuz(emisa(caz, servicii, **dict(alegere, tert_nume="Ion Popescu")), "aceluiași client")
    refuz(emisa(caz, servicii, **dict(alegere, tert_cui=CLIENT, tert_pf=False, tert_nume="Ion Popa")), "aceluiași client")
    ok(emisa(caz, servicii, **dict(alegere, tert_nume="Ion Popa")))
    assert jurnal(caz, "2026-11-20") == {("4111", "704"): 2000, ("4111", "4427"): 420, ("419", "4111"): 1000, ("4427", "4111"): 210}
    refuz(req(caz, "POST", "casa/operatiuni", dict(corp, partener=None, cerere_avans=str(uuid4()))), "numele")


def test_AC918_firma_neplatitoare_nu_alege_cota(caz):
    propusa = dict(data="2026-11-12", categorie="incasare_client", partener="Ion Popa", suma=500, avans=True)
    assert ok(req(caz, "POST", "casa/previzualizare", propusa))["cere_cota_avans"] is True
    rows(caz, "UPDATE firma_profil SET serie_chitanta='CT', platitor_tva=false WHERE id=1")
    assert ok(req(caz, "POST", "casa/previzualizare", propusa))["cere_cota_avans"] is False
    [incasare] = ok(req(caz, "POST", "casa/operatiuni", dict(propusa, cerere_avans=str(uuid4()))))["operatiuni"]
    assert rows(caz, "SELECT total,tva FROM facturi WHERE id=%s", (incasare["factura_id"],)) == [(500, 0)]


def test_AC916_verificarea_listeaza_tot_fara_scriere(firma_z5):
    """[Z19-V-916] Contorul dublu e defectul pe care migrarea îl repară; celelalte se numesc toate, înaintea migrării."""
    from core import migrare_17_5_z19 as mig
    conn, schema = firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO facturi(numar,data_emitere) VALUES ('1','2026-11-20') RETURNING id")
        fid = c.fetchone()[0]
        linii = []
        for contor in (10, 7, 5):
            c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva) VALUES (%s,'M',20,80,21) RETURNING id", (fid,))
            lid = c.fetchone()[0]
            c.execute("INSERT INTO facturi(numar,data_emitere,storno_din_id) VALUES (%s,'2026-11-21',%s) RETURNING id", ("S%d" % contor, fid))
            sid = c.fetchone()[0]
            c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva) VALUES (%s,'M',-5,80,21) RETURNING id", (sid,))
            sl = c.fetchone()[0]
            c.execute("INSERT INTO cantitati_stornate_linii(linie_sursa,vanduta,stornata) VALUES (%s,20,0) ON CONFLICT DO NOTHING", (lid,))
            c.execute("INSERT INTO stornari_facturi VALUES (%s,%s,'nou',%s)", (sid, fid, str(uuid4())))
            c.execute("INSERT INTO stornari_facturi_linii VALUES (%s,%s,%s,5)", (sl, sid, lid))
            c.execute("UPDATE cantitati_stornate_linii SET stornata=%s WHERE linie_sursa=%s", (contor, lid))
            linii.append(lid)
        c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva) VALUES (%s,'M',20,80,21) RETURNING id", (fid,))
        orfan = c.fetchone()[0]
        c.execute("INSERT INTO cantitati_stornate_linii(linie_sursa,vanduta,stornata) VALUES (%s,20,3)", (orfan,))
        c.execute("SELECT * FROM cantitati_stornate_linii ORDER BY 1")
        inainte = c.fetchall()
        assert mig.verifica(conn, [schema]) == [(schema, linii[1], 7, 5), (schema, orfan, 3, 0)]
        c.execute("SELECT * FROM cantitati_stornate_linii ORDER BY 1")
        assert c.fetchall() == inainte
    with pytest.raises(ValueError, match="reconciliere"):
        mig.aplica(conn, [schema])

@pytest.mark.parametrize("suma", ["299.99","300.01"])
@pytest.mark.parametrize("cui", [None,"123456"])
def test_r2_AC917_referinte_la_ban(suma,cui):
    from core import reconciliere
    facturi = [dict(id=i, serie="F1A", numar=nr, tert_cui="123456", directie="emisa", sold=v)
               for i,nr,v in [(1,"47",100),(2,"48",200)]]
    r = reconciliere.potriveste_linie(dict(tip="incasare",suma=suma,cui=cui,descriere="F1A 47 si F1A 48"), facturi)
    assert r["status"] == "rosu" and not r["alocari"]

def test_r2_AC967_avans_pe_factura_o_singura_regularizare(caz):
    from core.test_fluxuri_17_5_K56 import avans
    eid,_ = avans(caz)
    sel=dict(tip_operatiune="regularizare_avans",avans_extras_id=eid,avans_baza=1000,avans_tva=210)
    r = ok(emisa(caz, [linie("Servicii dosar",2000,cont_venit="704"),linie("Avans regularizat",-1000,cont_venit="419")],**sel))
    fid=r["factura_id"]
    assert rows(caz,"SELECT count(*) FROM inregistrari WHERE factura_id=%s",(fid,)) == [(1,)]
    j = jurnal(caz,"2026-11-20")
    assert j.get(("4111","704")) == 2000 and j.get(("4111","419"),0)-j.get(("419","4111"),0) == -1000
    assert j.get(("4111","4427"),0)-j.get(("4427","4111"),0) == 210
    assert deschise(caz)[fid] == 1210

def test_r2_AC966_avans_marfa_fara_articol(caz):
    r = ok(emisa(caz, [linie("Marfă pentru avans",100,cont_venit="707")],tip_operatiune="avans"))
    assert jurnal(caz,"2026-11-20") == {("4111","419"):100,("4111","4427"):21}
    assert rows(caz,"SELECT count(*) FROM miscari_stoc WHERE factura_id=%s",(r["factura_id"],))==[(0,)]

def test_r2_AC990_pereche_si_validare_partial(firma_z5):
    from core import salarii_rectificare as s
    conn, schema = firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO inregistrari(data,numar,sursa,status,document_ref) VALUES('2026-11-30','TEST-SAL','salarii','ciorna','Stat de plată 11') RETURNING id")
        orig = c.fetchone()[0]
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'641','421',17172)",(orig,))
        c.execute("UPDATE inregistrari SET status='validata' WHERE id=%s",(orig,))
        p={"note":[dict(debit="641",credit="421",suma="17981.88")]}
        d=s.comparatie(c,schema,orig,p)
        assert Decimal(d["diferente"][0]["diferenta"]) == Decimal("809.88")
        ids=s.scrie(c,schema,2026,11,d,p["note"])
        c.execute("UPDATE inregistrari SET status='validata' WHERE id=%s",(ids[0],))
        assert set(s.comparatie(c,schema,orig,p)["in_validare"]) == set(ids)
        c.execute("UPDATE inregistrari SET status='validata' WHERE id=%s",(ids[1],))
        assert s.comparatie(c,schema,orig,p) is None
        p["note"][0]["debit"]="642"
        assert len(s.comparatie(c,schema,orig,p)["diferente"]) == 2

def test_r2_AC996_repartizare_aleasa():
    from core import compensari_api as c
    d=Decimal
    assert c.repartizare(d(1109),{"401": d(121),"404": d(988)}) == {"401":121,"404":988}
    assert c.repartizare(d(100),{"404": d(988)}) == {"404":100}
    with pytest.raises(c.RefuzCompensare):
        c.repartizare(d(100),{"401":121,"404":988})
    assert c.repartizare(d(100),{"401":121,"404":988},{"404":"80","401":"20"}) == {"404":80,"401":20}
    with pytest.raises(c.RefuzCompensare):
        c.repartizare(d(201),{"401":121,"404":988},{"401":"201"})

@pytest.mark.parametrize("cont,asteptat",[("2133","404"),("371","401"),("628","401")])
def test_r2_AC1001_datorie_aic(cont,asteptat):
    from core import intracomunitar
    assert intracomunitar.note_taxare_inversa(cont,5343,"1122.03",True)[0] == [
        (cont,asteptat,5343),("4426","4427",Decimal("1122.03"))]


def _fixture_988(fel, brut=1000, cnp="2900101450010"):
    from core import contracte_speciale as cs
    corp = dict(data="2026-11-24", data_intrare="2026-11-01", nume="IONESCU", prenume="Maria",
                cnp=cnp, fel=fel, brut=brut, casa_sn="_B", zile=1, ore=8, norma=8, pensionar=False)
    return dict(cs.persoana(corp), brut=Decimal(brut), data=date(2026, 11, 24), nota_id=1)


@pytest.mark.parametrize("fel,tip,cam,cass", [("mandat",6,23,100),("director",12,23,100),
                                               ("cenzor",4,0,100),("zilier",3,0,0)])
def test_AC988_persoana_sectiunea_A_si_obligatii(fel, tip, cam, cass):
    from core import d112, test_d112
    from lxml import etree as ET
    calc = d112.calcul_d112(test_d112._prof(), [], 2026, 11, contracte=[_fixture_988(fel)])
    root = ET.fromstring(d112.build_xml(calc).encode("utf-8"))
    a = root.find("{*}asigurat")
    assert a.find("{*}asiguratA").get("A_1") == str(tip)
    assert a.find("{*}asiguratE3").get("E3_2") == str(tip)
    assert {o.cod_oblig:o.datorat for o in calc.rezultat.obligatii} == {
        "602":75 if fel=="zilier" else 65,"412":250,"432":cass,"480":cam,"458":0,"459":0}
    assert int(root.find("{*}angajator").get("totalPlata_A")) == calc.rezultat.total_plata_a


def test_AC987_CAM_pe_luna_si_AC988_un_CNP_pentru_CIM_si_mandat():
    from core import d112, test_d112
    from lxml import etree as ET
    doua = [_fixture_988("mandat",500),dict(_fixture_988("mandat",500, test_d112.cnp_valid("190010145001")),nota_id=2)]
    calc = d112.calcul_d112(test_d112._prof(), [], 2026, 11, contracte=doua)
    assert next(o.datorat for o in calc.rezultat.obligatii if o.cod_oblig=="480") == 23
    calc = d112.calcul_d112(test_d112._prof(), test_d112._sal(12000), 2026, 11, contracte=[_fixture_988("mandat")])
    root = ET.fromstring(d112.build_xml(calc).encode("utf-8"))
    assert len(root.findall("{*}asigurat")) == 1
    assert [b.get("B1_1") for b in root.findall(".//{*}asiguratB1")] == ["1","6"]
    assert root.find(".//{*}angajatorC4").get("C4_ct") == "293"


def test_AC988_CNP_gresit_refuzat():
    with pytest.raises(ValueError,match="CNP"):
        _fixture_988("mandat",cnp="2900101450011")


def _profil_988(cur):
    cur.execute("""INSERT INTO firma_profil(id,nume,cui,caen,judet,declarant_nume,declarant_prenume,declarant_functie)
                VALUES(1,'PROBA SRL','14399840','4711','B','POPESCU','Ion','ADMINISTRATOR')""")


def _nota_988(cur, schema, fel, brut, cnp="2900101450010", fara_persoana=False):
    from core import contracte_speciale as cs, repo_contracte_speciale as rc, repo_contabilitate
    r = _fixture_988(fel,brut,cnp)
    iid = repo_contabilitate.nota_operatiune_ciorna(cur, schema, r["data"],
                "Remunerație - L52/2011" if fel == "zilier" else "Remunerație - art. 76(2)g/i CF")[0]
    for dd,cc,ss in cs.nota(brut,fel,la_data=r["data"])["linii"]:
        repo_contabilitate.adauga_linie(cur,schema,iid,dd,cc,ss)
    if not fara_persoana:
        rc.inscrie(cur,schema,iid,brut,r)
    return iid


def _valideaza_988(cur, iid):
    cur.execute("UPDATE inregistrari SET status='validata' WHERE id=%s", (iid,))


def test_AC988_AC987_PG_ciorna_istoric_si_doua_mandate(firma_z5):
    from core import d112, test_d112, repo_contracte_speciale as rc, control_incrucisat as ci
    from core.common import Perioada
    conn, schema = firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        id1 = _nota_988(c,schema,"mandat",500)
        id2 = _nota_988(c,schema,"mandat",500,test_d112.cnp_valid("190010145001"))
        id3 = _nota_988(c,schema,"cenzor",1000,fara_persoana=True)
        _valideaza_988(c,id3)
        _valideaza_988(c,id2)
        periode = Perioada(2026,luna=11)
        xml,res = d112.genereaza(conn,schema,periode)
        avert = " ".join(res.avertismente)
        assert all("Nota " + eticheta_nota.nota(c, schema, i) in avert for i in (id1, id3))
        assert len(res.asigurati) == 1
        assert ci.verifica_d112(conn,schema,2026,11)["stare"]=="gri"
        historique = rc.linii_nota(c,schema,id3)
        assert rc.nota_veche(c,schema,id3)
        assert id3 in [n["id"] for n in rc.fara_persoana(c,schema)]
        rc.inscrie(c,schema,id3,1000,_fixture_988("cenzor"))
        assert historique == rc.linii_nota(c,schema,id3)
        _valideaza_988(c,id1)
        xml,res = d112.genereaza(conn,schema,periode)
        assert res.avertismente == []
        assert ci.totaluri_d112_din_xml(xml)["480"] == 23
        c.execute("SELECT suma FROM inregistrari_linii WHERE cont_credit='436' ORDER BY inregistrare_id")
        assert c.fetchall() == [(12,),(11,)]


def test_AC988_PG_stat_plus_administrator_balanța_și_D112(firma_z5):
    from core import d112, test_d112, repo_contracte_speciale as rc, control_incrucisat as ci, salarii_contare as sc
    from core.common import Perioada
    conn, schema = firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        for brut,cnp,nume,pren in [(4476,"2900101450010","IONESCU","Maria"),
                                    (7524,test_d112.cnp_valid("190010145001"),"DUMITRU","Radu")]:
            c.execute("""INSERT INTO salariati(cnp,nume,prenume,data_angajare,ore_zi,judet_casa)
                         VALUES(%s,%s,%s,'2024-01-15',8,'B') RETURNING id""",(cnp,nume,pren))
            c.execute("INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) VALUES(%s,'2024-01-15',%s)",
                      (c.fetchone()[0],brut))
        sp = _nota_988(c,schema,"mandat",1000)
        _valideaza_988(c,sp)
        xml,res = d112.genereaza(conn,schema,Perioada(2026,luna=11))
        total = ci.totaluri_d112_din_xml(xml)
        assert [total[k] for k in ("412","432","602","480")] == [3250,1300,767,293]
        assert len(res.asigurati)==2 and xml.count('cnpAsig="2900101450010"')==1
        prop = sc.propunere(conn,schema,2026,11)
        c.execute("""INSERT INTO inregistrari(data,numar,document_ref,sursa,status,baza_cam_stat)
                    VALUES('2026-11-30','SAL 11/2026','Stat de plată','salarii','ciorna',%s) RETURNING id""",
                  (prop["baza_cam_stat"],))
        stat=c.fetchone()[0]
        for n in prop["note"]:
            c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)",
                      (stat,n["debit"],n["credit"],n["suma"]))
        _valideaza_988(c,stat)
        c.execute("""SELECT cont_credit,sum(suma) FROM inregistrari_linii WHERE cont_credit IN ('4315','4316','444','436')
                    GROUP BY cont_credit""")
        assert dict(c.fetchall()) == dict(zip(("4315","4316","444","436"),(3250,1300,767,293)))


def test_AC987_PG_doua_indemnizatii_aceeasi_persoana(firma_z5):
    from core import d112, control_incrucisat as ci
    from core.common import Perioada
    conn, schema = firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        for _ in range(2):
            _valideaza_988(c,_nota_988(c,schema,"mandat",500))
        xml, res = d112.genereaza(conn,schema,Perioada(2026,luna=11))
        total = ci.totaluri_d112_din_xml(xml)
        assert [total[k] for k in ("412","432","602","480")] == [250,100,65,23]
        c.execute("SELECT cont_credit,sum(suma) FROM inregistrari_linii GROUP BY cont_credit")
        vals = dict(c.fetchall())
        assert [vals[k] for k in ("4315","4316","444","436","5311")] == [250,100,65,23,585]


@pytest.mark.parametrize("nou_intai",[False,True])
def test_AC987_AC990_PG_CAM_rectificare_stat_ambele_ordini(firma_z5,nou_intai):
    from core import repo_contracte_speciale as rc, salarii_rectificare as rect
    conn,schema=firma_z5
    with conn.cursor() as c:
        _valideaza_988(c,_nota_988(c,schema,"mandat",500))
        c.execute("""INSERT INTO inregistrari(data,numar,document_ref,sursa,status,baza_cam_stat)
                    VALUES('2026-11-30','SAL 11/2026','Stat','salarii','ciorna',510) RETURNING id""")
        baza=c.fetchone()[0]
        cam=rc.cam_stat(conn,schema,2026,11,510,11)
        assert cam==12
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,'646','436',%s)",(baza,cam))
        _valideaza_988(c,baza)
        cam_nou=rc.cam_stat(conn,schema,2026,11,550,12)
        assert cam_nou==13
        note=[{"debit":"646","credit":"436","suma":cam_nou}]
        vechi,nou=rect.scrie(c,schema,2026,11,dict(nota=baza),note,550)
        for iid in ((nou,vechi) if nou_intai else (vechi,nou)):
            _valideaza_988(c,iid)
        assert rect.comparatie(c,schema,baza,dict(note=note)) is None
        _valideaza_988(c,_nota_988(c,schema,"mandat",500))
        c.execute("SELECT sum(suma) FROM inregistrari_linii WHERE cont_credit='436'")
        assert c.fetchone()[0]==35  # 2,25% × (550 + 1.000)

def test_r2_AC969_creditnote_linii_defalcare_si_factura(firma_z5):
    from core import efactura_import as e, uc_comun
    from core.test_lot11_z_valoare_neta import _xml, _FIRMA, _TERT
    brut = _xml("F-1",_TERT,_FIRMA,[("2","200",21)],"200","42","242",[("200","42",21)])
    cred = brut.replace('F-1','C-1').replace('Invoice-2','CreditNote-2').replace('<Invoice ','<CreditNote ').replace('</Invoice>','</CreditNote>').replace('cac:InvoiceLine','cac:CreditNoteLine').replace('cbc:InvoicedQuantity','cbc:CreditedQuantity')
    cred = cred.replace('<cac:AccountingSupplierParty>', '<cac:BillingReference><cac:InvoiceDocumentReference><cbc:ID>F-1</cbc:ID></cac:InvoiceDocumentReference></cac:BillingReference><cac:AccountingSupplierParty>')
    conn,schema=firma_z5
    with conn.cursor() as c:
        par=e.parseaza_xml(brut,_FIRMA[0])
        orig,creat=uc_comun._factura_din_parsat(c,schema,par)
        assert creat
        par=e.parseaza_xml(cred,_FIRMA[0]); assert e.neconcordanta_tva(par) is None
        assert (par["linii"][0]["cantitate"],par["linii"][0]["valoare_neta"],par["tva_cote"][0]["tva"]) == ("-2","-200","-42")
        fid,creat=uc_comun._factura_din_parsat(c,schema,par)
        assert creat and uc_comun._factura_din_parsat(c,schema,par)==(fid,False)
        c.execute("SELECT total,tva,storno_din_id FROM facturi WHERE id=%s",(fid,))
        assert c.fetchone()==(-242,-42,orig)

def test_r2_AC972_protocol_sponsorizare_zero(firma_z5):
    from core import ajustari_fiscale as a, sponsorizari
    conn,schema=firma_z5
    assert a.din_conturi(dict(protocol=2000,ven_expl=7500,chelt_expl=2000,sponsorizari=1500)) == {"P26":1850,"P27":1500}
    assert sponsorizari.nota_sponsorizare(1500,"contract")["linii"][0][:2] == ("6584","401")
    assert a.valideaza(2026,1,"P26",0) is None
    with conn.cursor() as c:
        c.execute("INSERT INTO ajustari_fiscale(an,trim,rand,suma) VALUES(2026,1,'P26',0)")
        assert a.cumulat(c,schema,2026,1)["P26"] == 0
    res,x=d101.calcul_cu_ajustari({},2026,{"P1":100000,"P2":90000},{"P26":0},date(2026,12,31),
                                 din_conturi={"P26":1850,"P27":1500},cifra_afaceri=100000)
    assert res.P.get("P26",0)==0 and res.P["P27"]==1500 and x["credit_sponsorizare"]==0

@pytest.mark.parametrize("constituita,p13",[(0,0),(15,15),(60,40)])
def test_r2_AC974_rezerva_efectiva(constituita,p13):
    p=d101.calcul_d101({},2026,{"P1":800},rezerva=dict(capital=1000,rezerva_existenta=0,constituita=constituita))
    assert p.P.get("P13",0)==p13

def test_r2_AC983_conturi_firma(firma_z5):
    from core import conturi_bancare as cb, erori
    conn,schema=firma_z5
    linii=[("167","5121",100)]
    assert cb.linii_operatiune(conn,schema,{},linii)==linii
    with conn.cursor() as c:
        c.execute("INSERT INTO conturi_bancare(iban,cont_contabil,valuta,sursa) VALUES('RO01TEST0000000000000001','5121.01','RON','manual'),('RO01TEST0000000000000002','5121.02','RON','manual') RETURNING id")
        ids=[r[0] for r in c.fetchall()]
    with pytest.raises(erori.DateInvalide): cb.linii_operatiune(conn,schema,{},linii)
    with pytest.raises(erori.DateInvalide): cb.linii_operatiune(conn,schema,dict(cont_bancar_id=-2),linii)
    assert cb.linii_operatiune(conn,schema,dict(cont_bancar_id=ids[1]),linii)==[("167","5121.02",100)]

def test_r2_AC961_AC971_virement_si_taxe():
    from core import banca
    x=dict(sens="debit",suma=5317,descriere="Impozit și contribuții pe salarii IBAN RO07TREZ5503XXXXXX")
    ctx=dict(solduri={"4315":3250,"4316":1300,"444":767,"436":293})
    n=banca.regula_cont(x,ctx)["nota"]
    assert {k:Decimal(v) for k,v in n["repartizare_taxe"].items()}=={"4315":3250,"4316":1300,"444":767}
    cam=banca.regula_cont(dict(x,descriere="Contribuții salariale RO07TREZ20470300XX",suma=293),ctx)["nota"]
    assert cam["debit"]=="436"
    assert banca.regula_cont(dict(x,suma=5610),ctx)["nota"] is None
    assert banca.regula_cont(dict(x,descriere="Plata salarii 11/2026"),ctx)["nota"]["debit"]=="421"
    assert banca.regula_cont(dict(x,descriere="Transfer intern între conturi proprii"),ctx)["nota"]["debit"]=="581"
    assert banca.regula_cont(dict(x,descriere="Transfer la furnizor, factura 2"),ctx)["nota"]["debit"]=="401"

def test_r2_AC975_profit_pierdere_si_sold_129():
    from core import repartizare_an
    assert repartizare_an.report({"121":(0,10000),"129":(500,0)})==[("121","129",500),("121","1171",9500)]
    assert repartizare_an.report({"121":(3000,0)})==[("1171","121",3000)]
    assert repartizare_an.report({"121":(0,10000)})==[("121","1171",10000)]

def test_r2_AC982_cost_vamal_rotunjire(caz):
    corp=dict(data="2026-11-18",numar_dvi="DV1",furnizor_nume="Exportator",valoare_vamala=10000,
              procent_taxa_vamala=5,cota=21,cont_destinatie="371",articole=[dict(denumire="Marfă import",um="buc",cantitate=10,valoare=10000)])
    r=ok(req(caz,"POST","import-extracomunitar",corp))
    assert rows(caz,"SELECT cantitate,valoare FROM miscari_stoc WHERE nir_id=%s",(r["nir_id"],))==[(10,10500)]
    inainte=numere(caz)
    refuz(req(caz,"POST","import-extracomunitar",corp),"deja","NIR")
    assert numere(caz)==inainte
    from core.stoc_import_dvi import repartizeaza
    assert sum(repartizeaza([{"valoare":1,"cantitate":1}]*3,Decimal(3),Decimal(".01")))==Decimal("3.01")

def test_r2_AC993_AC994_solduri_semnate_la_data(firma_z5):
    from core import reconciliere_api
    conn,schema=firma_z5
    with conn.cursor() as c:
        for nr,v in [("FD55",1190),("FD88",1180),("Reducere",-100)]:
            c.execute("""INSERT INTO facturi(numar,data_emitere,data_scadenta,directie,status,tip,total,tva,tert_nume,tert_cui)
                VALUES(%s,'2026-09-01','2026-10-10','primita','importata','preluata',%s,0,'Firma Z','12345')""",(nr,v))
    r=reconciliere_api.facturi_deschise(conn,schema,la_data=date(2026,10,31),raport=True)
    assert sum(x["sold"] for x in r)==2270 and all(x["preluata"] and x["data_scadenta"]==date(2026,10,10) for x in r)
    assert {x["numar"] for x in reconciliere_api.facturi_deschise(conn,schema)}=={"FD55","FD88"}
    assert not reconciliere_api.facturi_deschise(conn,schema,la_data=date(2026,8,31),raport=True)

def test_r2_AC964_plata_intre_generare_si_depunere(caz):
    from core import d300_report
    from core.test_fluxuri_17_5_K56 import SCH
    conn=caz["conn"]
    rows(caz,"UPDATE firma_profil SET tip_decont='L' WHERE id=1")
    rows(caz,"""INSERT INTO public.declaratii_depuse(tenant_id,tip,an,luna,xml) VALUES(%s,'d300',2026,10,%s)""",
         (caz["tid"],'<declaratie300 xmlns="mfp:anaf:dgti:d300:declaratie:v12" R41_2="1200"/>'))
    p=d300_report.propunere(conn,SCH,2026,11)
    assert p["propunere"]==1200
    rows(caz,"INSERT INTO d300_confirmari_report VALUES(2026,11,%s,1200,'aprobat')",(__import__('json').dumps(p["sursa"]),))
    xml=b'<declaratie300 R35_2="1200"/>'
    assert d300_report.refuz(conn,SCH,2026,11,xml) is None
    nid=rows(caz,"INSERT INTO inregistrari(data,numar,document_ref) VALUES('2026-11-05','OP1','Plată D300 10/2026') RETURNING id")[0][0]
    rows(caz,"INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'4423','5121',500)",(nid,))
    rows(caz,"UPDATE inregistrari SET status='validata' WHERE id=%s",(nid,))
    p=d300_report.propunere(conn,SCH,2026,11)
    assert p["propunere"]==700 and not p["confirmata"]
    motiv=d300_report.refuz(conn,SCH,2026,11,xml)
    assert "1200" in motiv and "700" in motiv


def test_AC987_CAM_bazele_nominale_cu_bani(firma_z5):
    from core import d112, test_d112, control_incrucisat as ci
    from core.common import Perioada
    conn,schema=firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        _valideaza_988(c,_nota_988(c,schema,"mandat",Decimal("500.50")))
        _valideaza_988(c,_nota_988(c,schema,"mandat",Decimal("543.50"),test_d112.cnp_valid("190010145001")))
        xml,_=d112.genereaza(conn,schema,Perioada(2026,luna=11))
        c.execute("SELECT sum(suma) FROM inregistrari_linii WHERE cont_credit='436'")
        assert c.fetchone()[0]==ci.totaluri_d112_din_xml(xml)["480"]==24


def test_AC988_stat_vechi_validat_baza_documentata_fara_modificare(firma_z5):
    from core import d112, salarii_contare, control_incrucisat as ci
    from core.common import Perioada
    conn,schema=firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        c.execute("INSERT INTO salariati(cnp,nume,prenume,data_angajare,ore_zi,judet_casa) VALUES('2900101450010','IONESCU','Maria','2024-01-15',8,'B') RETURNING id")
        c.execute("INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) VALUES(%s,'2024-01-15',12000)",(c.fetchone()[0],))
        prop=salarii_contare.propunere(conn,schema,2026,11)
        c.execute("""INSERT INTO inregistrari(data,numar,document_ref,sursa,status)
                    VALUES('2026-11-30','SAL 11/2026','Stat','salarii','ciorna') RETURNING id""")
        sid=c.fetchone()[0]
        for n in prop["note"]:
            c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)",(sid,n["debit"],n["credit"],n["suma"]))
        _valideaza_988(c,sid)
        nid=_nota_988(c,schema,"mandat",1000)
        _valideaza_988(c,nid)
        c.execute("SELECT stat_istoric_id,baza_stat_istoric FROM contracte_speciale_persoane WHERE nota_id=%s",(nid,))
        assert c.fetchone()==(sid,12000)
        c.execute("SELECT baza_cam_stat FROM inregistrari WHERE id=%s",(sid,))
        assert c.fetchone()==(None,)
        xml,_=d112.genereaza(conn,schema,Perioada(2026,luna=11))
        c.execute("SELECT sum(suma) FROM inregistrari_linii WHERE cont_credit='436'")
        assert c.fetchone()[0]==ci.totaluri_d112_din_xml(xml)["480"]==293


def _nota_veche_z19(c,fid,sursa,linii, numar=None, zi="2026-11-20"):
    c.execute("INSERT INTO inregistrari(data,factura_id,sursa,status,document_ref,numar) VALUES (%s,%s,%s,'ciorna','Document istoric',%s) RETURNING id",(zi,fid,sursa,numar))
    nid=c.fetchone()[0]
    for d,k,suma in linii:
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)",(nid,d,k,suma))
    c.execute("UPDATE inregistrari SET status='validata' WHERE id=%s",(nid,))
    return nid


def test_AC967_istoric_plafon_419_si_corectie_manuala(firma_z5):
    from core import corectii_z19
    from core.test_lot10_compensari import _factura
    conn,schema=firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        fid=_factura(c,"1","2026-11-20","emisa",100,"14399840")
        c.execute("UPDATE facturi SET tip_operatiune='regularizare_avans' WHERE id=%s",(fid,))
        c.execute("UPDATE factura_linii SET cont_venit='707' WHERE factura_id=%s",(fid,))
        nid=_nota_veche_z19(c,fid,"facturi",[("4111","419",100),("4111","4427",21)])
        assert corectii_z19.propuneri(conn,schema,nid)[0]["linii"] == [["419","707","100.00"]]
        _nota_veche_z19(c,fid,"manual",[("419","707",40)])
        assert corectii_z19.propuneri(conn,schema,nid)[0]["linii"] == [["419","707","60.00"]]
        _nota_veche_z19(c,fid,"manual",[("419","707",60)])
        assert corectii_z19.propuneri(conn,schema,nid) == []


def test_AC996_corectie_manuala_unica_pe_doua_compensari(firma_z5):
    from core import corectii_z19
    from core.test_lot10_compensari import _factura
    conn,schema=firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        fid=_factura(c,"FD110","2026-11-20","primita",200,"14399840")
        eid=_factura(c,"F18","2026-11-20","emisa",200,"14399840")
        _nota_veche_z19(c,fid,"facturi",[("214","404",200)])
        gresite=[]
        for _ in range(2):
            nid=_nota_veche_z19(c,None,"operatiuni",[("401","4111",100)])
            c.execute("INSERT INTO compensari(data,factura_emisa_id,factura_primita_id,suma,inregistrare_id,document_ref) VALUES ('2026-11-20',%s,%s,100,%s,'Ordin')",(eid,fid,nid))
            gresite.append(nid)
        _nota_veche_z19(c,fid,"manual",[("404","401",100)])
        assert corectii_z19.propuneri(conn,schema,gresite[0])==[]
        separat=corectii_z19.propuneri(conn,schema,gresite[1])
        assert len(separat)==1 and separat[0]["linii"]==[["404","401","100.00"]]
        assert corectii_z19.propuneri(conn,schema)==separat


def test_AC967_marfa_stoc_regularizare_integrala_D406(caz):
    from core.test_fluxuri_17_5_K56 import avans, req, xml
    articol = rows(caz, "INSERT INTO articole(denumire,um) VALUES ('Marfa AC967','buc') RETURNING id")[0][0]
    rows(caz, """INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document)
                VALUES (%s,'2026-10-31','intrare',10,40,400,'Preluare AC967')""",(articol,))
    extras_id, _ = avans(caz)
    f = ok(emisa(caz, [linie("Marfa AC967",100,10,articol_id=articol,cont_venit="707"),
                        linie("Avans AC967",-1000,cont_venit="419")],
                 pleaca_marfa=True,tip_operatiune="regularizare_avans",avans_extras_id=extras_id,avans_baza=1000,avans_tva=210))
    while ciorne := rows(caz, "SELECT id FROM inregistrari WHERE status='ciorna' ORDER BY id LIMIT 1"):
        ok(req(caz,"POST",f"jurnal/{ciorne[0][0]}/valideaza"))
    fid = f["factura_id"]
    pozitii = rows(caz, """SELECT n.cont_debit,n.cont_credit,n.suma FROM inregistrari i JOIN inregistrari_linii n ON n.inregistrare_id=i.id
                           WHERE i.factura_id=%s AND i.status='validata'""",(fid,))
    assert ("4111","707",1000) in pozitii
    assert any((d,c,v)==("4111","419",-1000) or (d,c,v)==("419","4111",1000) for d,c,v in pozitii)
    assert sum(v*((d=="4111")-(c=="4111")) for d,c,v in pozitii)==0
    assert ("4111","4427",210) in pozitii
    assert ("4111","4427",-210) in pozitii or ("4427","4111",210) in pozitii
    assert sum(v*((c=="4427")-(d=="4427")) for d,c,v in pozitii)==0
    assert jurnal(caz,"2026-11-20")[("607","371")]==400
    assert fid not in deschise(caz)
    root = xml(caz,"D406")
    randuri = {l.findtext("{*}Description"):l.findtext("{*}AccountID")
               for l in root.findall(".//{*}SalesInvoices/{*}Invoice/{*}InvoiceLine")}
    assert randuri["Marfa AC967"]=="707" and randuri["Avans AC967"]=="419"

def test_r2_AC970_retur_avec_intrare(firma_z5):
    from core import retur_furnizor,erori
    conn,schema=firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO firma_profil(id,nume,cui,metoda_stoc) VALUES(1,'Test','RO123456','cantitativ_valoric') ON CONFLICT(id) DO UPDATE SET metoda_stoc=excluded.metoda_stoc")
        c.execute("INSERT INTO articole(denumire,um,cont_stoc,cont_cheltuiala) VALUES('Marfă retur','buc','371','607') RETURNING id")
        aid=c.fetchone()[0]
        c.execute("""INSERT INTO facturi(numar,data_emitere,total,tva,directie,tert_nume,tert_cui) VALUES('F1','2026-10-01',550,0,'primita','Firma','123') RETURNING id""")
        orig=c.fetchone()[0]
        c.execute("INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,factura_id) VALUES(%s,'2026-10-01','intrare',5,110,550,%s)",(aid,orig))
        c.execute("""INSERT INTO facturi(numar,data_emitere,total,tva,directie,tert_nume,tert_cui,storno_din_id) VALUES('CR','2026-11-01',-220,0,'primita','Firma','123',%s) RETURNING id""",(orig,))
        fid=c.fetchone()[0]
        c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva,um) VALUES(%s,'Marfă retur',-2,110,0,'buc')",(fid,))
        c.execute("INSERT INTO inregistrari(data,factura_id,document_ref) VALUES('2026-11-01',%s,'CR') RETURNING id",(fid,))
        nid=c.fetchone()[0]
        assert retur_furnizor.descarca(conn,schema,fid,nid,"371",False)==[]
        r=retur_furnizor.descarca(conn,schema,fid,nid,"371",True)
        assert len(r)==1 and Decimal(r[0]["valoare"])==220 and Decimal(r[0]["diferenta_cost"])==0
        c.execute("SELECT cantitate,valoare FROM miscari_stoc WHERE id=%s",(r[0]["id"],))
        assert c.fetchone()==(2,220)
        with pytest.raises(erori.DateInvalide,match="deja"):
            retur_furnizor.descarca(conn,schema,fid,nid,"371",True)
        c.execute("UPDATE factura_linii SET cantitate=-4 WHERE factura_id=%s",(fid,))
        with pytest.raises(erori.DateInvalide):
            retur_furnizor.descarca(conn,schema,fid,nid,"371",True)

def test_r2_AC986_capital_peste_sold_refuzat(caz):
    corp=dict(tip="rata",data="2026-11-30",capital=2001,dobanda=50,comision=5,cota=21,locator_cui="403000015",locator_nume="Leasing SRL")
    r=req(caz,"POST","nota-leasing",corp)
    refuz(r,"167")
    assert "Primire bun" in r.text and not rows(caz,"SELECT id FROM inregistrari WHERE sursa='operatiuni'")

def test_r2_AC968_total_negativ_partial_nu_inchide(firma_z5):
    conn,_=firma_z5
    with conn.cursor() as c:
        c.execute("""INSERT INTO facturi(numar,data_emitere,total,tva,directie,tert_nume) VALUES('F1','2026-10-01',-100,0,'emisa','Client') RETURNING id""")
        fid=c.fetchone()[0]
        c.execute("""INSERT INTO facturi(numar,data_emitere,total,tva,directie,tert_nume,storno_din_id) VALUES('S1','2026-10-05',40,0,'emisa','Client',%s)""",(fid,))
        from psycopg2.extras import RealDictCursor
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT * FROM facturi WHERE id=%s",(fid,))
            f=cur.fetchone(); facturi_api._cu_stare_incasare(cur,[f])
            assert f["stare_incasare"]["stare"]!="stornata"


def test_AC961_AC971_extras_cu_iban_partener():
    from core import banca, banca_parser
    propriu = "RO12BANK0000000000000001"
    destinatie = "RO12BANK0000000000000002"
    rand, = banca_parser._parse_grid([["data","detalii","suma","IBAN beneficiar"],
                                      ["02.11.2026","Virament", "-30",destinatie]])
    linie = dict(sens="debit", suma=30, descriere=rand["detalii"], cont_extras=propriu,cont_partener=rand["cont_partener"])
    ctx = dict(ibanuri_proprii=[propriu,destinatie])
    assert banca.regula_cont(linie,ctx)["nota"]["debit"] == "581"
    assert banca.regula_cont(dict(linie,cont_partener="",descriere="transfer "+destinatie),ctx)["nota"]["debit"] == "581"
    assert banca.regula_cont(dict(linie,cont_partener="",descriere="Furnizor factura 5503"),ctx)["nota"]["debit"] == "401"


def test_AC996_compensare_mixta_resturi_dupa_prima_validare(firma_z5):
    from core import compensari_api as comp
    from core.test_lot10_compensari import _factura
    from datetime import date
    conn,schema=firma_z5
    with conn.cursor() as c:
        _profil_988(c)
        ci="14399840"
        fid=_factura(c,"FD110","2026-11-20","primita",200,ci)
        eid=_factura(c,"F18","2026-11-20","emisa",200,ci)
        _nota_veche_z19(c,fid,"facturi",[("214","404",100),("4426","404",21),("371","401",100),("4426","401",21)])
        _nota_veche_z19(c,eid,"facturi",[("4111","704",200),("4111","4427",42)])
        pereche=dict(factura_emisa_id=eid,factura_primita_id=fid,suma="100")
        with pytest.raises(comp.RefuzCompensare,match="fiecare cont"):
            comp.verifica(conn,schema,"2026-11-24",[pereche])
        [prima]=comp.verifica(conn,schema,"2026-11-24",[dict(pereche,repartizare={"404":"100"})])
        nota,linii=comp.scrie(c,schema,date(2026,11,24),"Compensare 1",prima)
        assert linii==[("404","4111",100)]
        _valideaza_988(c,nota)
        [a_doua]=comp.verifica(conn,schema,"2026-11-24",[dict(pereche,suma="142")])
        nota,linii=comp.scrie(c,schema,date(2026,11,24),"Compensare 2",a_doua)
        assert set(linii)=={("404","4111",21),("401","4111",121)}
        _valideaza_988(c,nota)
        c.execute("""SELECT l.cont_debit,l.cont_credit,l.suma FROM inregistrari_linii l
                JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.status='validata'""")
        toate=c.fetchall()
        for cont in ("401","404","4111"):
            assert sum(v*((d==cont)-(k==cont)) for d,k,v in toate)==0


def test_AC997_FD55_FD88_compensate_contul_datoriei_si_refuzuri(caz):
    def factura(nr,directie,suma,cont,tip="preluata",moneda="RON",cui="14399840"):
        return rows(caz,"""INSERT INTO facturi(numar,data_emitere,data_scadenta,directie,status,tip,
                   total,total_lei,tva,moneda,tert_nume,tert_cui,cont_sold_preluat)
                   VALUES(%s,'2026-10-31','2026-11-15',%s,'importata',%s,%s,%s,0,%s,'Firma Z',%s,%s)
                   RETURNING id""",(nr,directie,tip,suma,suma,moneda,cui,cont))[0][0]
    fd55=factura("FD55","primita",1190,"401")
    fd88=factura("FD88","primita",1300,"404")
    emisa_id=factura("FC91","emisa",2370,"4111")
    pf=factura("Fără CUI","primita",20,"401",cui=None)
    euro=factura("EUR","primita",20,"401",moneda="EUR")
    proforma=factura("Proforma","primita",20,None,tip="proforma")
    aviz=factura("Aviz","primita",20,None,tip="aviz")
    with caz["conn"].cursor() as cur:
        _nota_veche_z19(cur,fd88,"banca",[("404","5121",120)])
    propunere=ok(req(caz,"GET","compensari/propunere"))
    [partener]=propunere["parteneri"]
    eligibile={p["factura_primita_id"]:Decimal(p["suma"]) for p in partener["perechi"]}
    assert eligibile=={fd55:1190,fd88:1180}
    assert [f["id"] for f in propunere["excluse"]]==[pf]
    assert "codul fiscal" in propunere["excluse"][0]["afirmatie"]["motiv"]
    primite={f["id"]:f for f in partener["primite"]}
    assert {k:Decimal(v) for k,v in primite[fd88]["conturi"].items()}=={"404":1180}
    assert "valută" in primite[euro]["afirmatie"]["motiv"]
    assert proforma not in primite and aviz not in primite
    def cerere(fid,suma):
        return dict(factura_emisa_id=emisa_id,factura_primita_id=fid,suma=suma)
    def scrie(perechi):
        return req(caz,"POST","compensari",dict(data="2026-11-25",numar="AC997",perechi=perechi))
    refuz(scrie([cerere(pf,20)]),"codul fiscal")
    refuz(scrie([cerere(euro,20)]),"valută")
    refuz(scrie([cerere(proforma,20)]),"factura primită")
    refuz(scrie([cerere(aviz,20)]),"factura primită")
    assert rows(caz,"SELECT count(*) FROM compensari")==[(0,)]
    raspuns=ok(scrie([cerere(fd55,1190),cerere(fd88,1180)]))
    assert Decimal(raspuns["total"])==2370 and raspuns["document"].count("25.11.2026")==1
    for nid in raspuns["inregistrari"]:
        ok(req(caz,"POST",f"jurnal/{nid}/valideaza"))
    assert jurnal(caz,"2026-11-25")=={("401","4111"):1190,("404","4111"):1180}
    assert not ok(req(caz,"GET","compensari/propunere"))["parteneri"]
    refuz(scrie([cerere(fd88,1)]),"nimic de încasat","nimic de plătit")
    assert rows(caz,"SELECT count(*) FROM compensari")==[(2,)]


def test_AC986_sold_istoric_pe_locator_capital_dobanda_separate(caz):
    rows(caz,"INSERT INTO solduri_parteneri(cont,cui,denumire,sold_creditor,data_referinta) VALUES ('167','403000015','Locator',2000,'2026-10-31'),('167','14399840','Alt locator',8000,'2026-10-31')")
    corp=dict(tip="rata",data="2026-11-30",capital=2000,dobanda=50,comision=5,cota=21,locator_cui="403000015",locator_nume="Locator")
    r=ok(req(caz,"POST","nota-leasing",corp))
    assert r["inregistrare_id"]
    assert rows(caz,"SELECT suma FROM inregistrari_linii WHERE inregistrare_id=%s AND cont_debit='167'",(r["inregistrare_id"],))==[(2000,)]
    refuz(req(caz,"POST","nota-leasing",dict(corp,capital=1)),"167")


@pytest.mark.parametrize("credit,debit,alocare",[("10000",0,500),(0,"3000",0)])
def test_AC975_report_pe_document_ianuarie_si_repetare(caz,credit,debit,alocare):
    rows(caz,"INSERT INTO solduri_initiale(cont,sold_creditor,sold_debitor,data_referinta) VALUES('121',%s,%s,'2025-12-31'),('129',0,%s,'2025-12-31')",(credit,debit,alocare))
    def trimite():
        return req(caz,"POST","repartizare-an/report",params={"an":2025})
    refuz(trimite(),"decembrie")
    rows(caz,"INSERT INTO perioade_blocate(an,luna) VALUES(2025,12)")
    nota=ok(trimite())["nota_id"]
    assert ok(trimite())["nota_id"]==nota
    assert rows(caz,"SELECT data,status FROM inregistrari WHERE id=%s",(nota,))==[(date(2026,1,1),"ciorna")]
    linii=rows(caz,"SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id=%s",(nota,))
    assert set(linii)==({("121","129",500),("121","1171",9500)} if alocare else {("1171","121",3000)})
    ok(req(caz,"POST",f"jurnal/{nota}/valideaza"))
    assert ok(trimite())["nota_id"] is None


def test_AC961_AC971_extrase_importate_pana_la_sold(caz):
    from core.test_a1_valuta_pana_in_declaratie import _H
    a,b="RO12BANK0000000000000001","RO12BANK0000000000000002"
    rows(caz,"INSERT INTO conturi_bancare(iban,cont_contabil) VALUES(%s,'5121.01'),(%s,'5121.02')",(a,b))
    with caz["conn"].cursor() as cur:
        _nota_veche_z19(cur,None,"manual",[("641","4315",3250),("641","4316",1300),("641","444",767),("646","436",293)], zi="2026-10-31")
    def incarca(nume,iban,linii):
        fisier=("IBAN;"+iban+"\nData;Detalii;Suma;IBAN beneficiar\n"+"\n".join(linii)).encode()
        raspuns=ok(caz["http"].post(f"/tenants/{caz['tid']}/banca/reconciliere/import",headers=_H(caz),
                            files={"fisier":(nume,fisier,"text/csv")}, data={"confirma_cont":"true"}))
        assert raspuns.get("linii"), raspuns
    incarca("A.csv",a,[f"24.11.2026;Virament;-30;{b}","24.11.2026;Contributii salariale;-5317;RO01TREZ5503XXXXXXXXXXXX",
                       "24.11.2026;CAM;-293;RO01TREZ20470300XXXXXXXX"])
    incarca("B.csv",b,[f"25.11.2026;Virament;30;{a}"])
    extrase=rows(caz,"SELECT id FROM extras_linii ORDER BY id")
    assert len(extrase)==4
    for (eid,) in extrase:
        r=ok(req(caz,"POST",f"banca/reconciliere/{eid}/conteaza",{}))
        [nid]=r["inregistrari"]
        ok(req(caz,"POST",f"jurnal/{nid}/valideaza"))
    assert set(rows(caz,"SELECT l.cont_debit,l.cont_credit,l.suma FROM inregistrari_linii l JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.sursa='banca' AND i.status='validata'"))=={
        ("581","5121.01",30),("5121.02","581",30),("4315","5121.01",3250),("4316","5121.01",1300),("444","5121.01",767),("436","5121.01",293)}


def test_AC918_factura_legata_de_avansul_in_numerar_nu_se_sterge(caz):
    """Refuzul numit, nu eroarea bazei: factura de avans și factura care îl regularizează au legături fără ON DELETE."""
    from core import contare_facturi
    rows(caz, "UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    corp = dict(data="2026-11-12", categorie="incasare_client", partener="Client dosar", cui=CLIENT, suma=1210, avans=True,
                cerere_avans=str(uuid4()), cota_avans=21)
    [incasare] = ok(req(caz, "POST", "casa/operatiuni", corp))["operatiuni"]
    finala = ok(emisa(caz, [linie("Servicii dosar", 2000)], tip_operatiune="regularizare_avans", avans_casa_id=incasare["id"], avans_baza=1000))
    for fid, text in ((incasare["factura_id"], "numerar"), (finala["factura_id"], "regularizează avansul")):
        rows(caz, "SELECT 1")   # search_path pe firma cazului
        with pytest.raises(contare_facturi.RefuzContare, match=text):
            facturi_api.sterge_factura(caz["conn"], fid)
        assert rows(caz, "SELECT count(*) FROM facturi WHERE id=%s", (fid,)) == [(1,)]


def test_AC988_D112_din_coada_vede_contractele_speciale(caz):
    """Nota cu persoană, starea ei și corectura persoanei schimbă amprenta lunii; altă lună nu o schimbă."""
    from core import coada_api
    from core.test_fluxuri_17_5_K56 import SCH as SCH_CAZ
    def amprenta(de_la="2026-11-01", pana="2026-12-01"):
        rows(caz, "SELECT 1")
        with caz["conn"].cursor() as c:
            return coada_api.amprenta_salarii(c, SCH_CAZ, de_la, pana)
    inainte, altele = amprenta(), amprenta("2026-10-01", "2026-11-01")
    [(nid,)] = rows(caz, "INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-11-10','Mandat','operatiuni','ciorna') RETURNING id")
    assert amprenta() == inainte, "nota fără persoană nu intră în D112"
    rows(caz, "INSERT INTO contracte_speciale_persoane(nota_id,cnp,nume,prenume,casa_sn,fel,brut,data_intrare,zile,ore,norma,pensionar) "
              "VALUES(%s,'1800101420010','Pop','Ana','CJ','mandat',1000,'2026-01-01',21,168,8,false)", (nid,))
    cu_ciorna = amprenta()
    rows(caz, "UPDATE contracte_speciale_persoane SET zile=20 WHERE nota_id=%s", (nid,))
    assert len({inainte, cu_ciorna, amprenta()}) == 3 and amprenta("2026-10-01", "2026-11-01") == altele
