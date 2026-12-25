"""Verificare independentă a scrierilor Z20 pe PostgreSQL local."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from uuid import uuid4

import psycopg2
import pytest

from core import db, erori, tenant_provisioning
from core.test_regresii_17_5_Z20 import XML, _profil
from core.test_regresii_17_5_Z20 import firma as firma_tenant


def conecteaza():
    conn = psycopg2.connect(db.dsn_din_config(db.config_din_env()), connect_timeout=5)
    with conn.cursor() as c:
        c.execute("SELECT current_database(),host(inet_server_addr()),current_user")
        assert c.fetchone() in (("iconta_test","127.0.0.1","iconta_test_user"),("iconta_test","::1","iconta_test_user"))
    return conn


@pytest.fixture
def firma_comisa():
    schema = "z20_scrieri_" + uuid4().hex[:16]
    conn = conecteaza()
    try:
        with conn.cursor() as c:
            ddl=(Path(__file__).resolve().parents[1]/"tenant_template.sql").read_text()
            c.execute(tenant_provisioning.parametrizeaza_template(ddl,schema))
            c.execute(f"SET search_path TO {schema}, public")
            c.execute("CREATE TABLE martor (id integer PRIMARY KEY)")
        conn.commit()
        yield conn,schema
    finally:
        conn.rollback()
        with conn.cursor() as c:
            c.execute(f"DROP SCHEMA {schema} CASCADE")
        conn.commit()
        conn.close()


def rand_vector(luna):
    return dict(obligatie="tva",periodicitate="lunar",de_la=f"2026-{luna:02d}-01",pana_la=f"2026-{luna:02d}-28")


def asteapta_blocaj(observator, pid):
    inceput=monotonic()
    with observator.cursor() as c:
        while monotonic()-inceput < 10:
            c.execute("SELECT pg_blocking_pids(%s)",(pid,))
            if c.fetchone()[0]:
                return
            sleep(.025)
    pytest.fail("A doua conexiune nu a așteptat prima tranzacție în PostgreSQL.")


def test_AC980_concurenta_cheie_vector_si_rollback_al_lotului(firma_comisa):
    """Un writer independent deține cheia. Operațiunea concurentă pierde după prima sa inserare."""
    from core import vector_fiscal_perioade as v
    prima,schema=firma_comisa
    secunda=conecteaza()
    pornit=Event()
    try:
        with prima.cursor() as c:
            c.execute("INSERT INTO vector_fiscal_perioade(obligatie,periodicitate,de_la,pana_la,sursa) VALUES ('tva','lunar','2026-03-01','2026-03-28','manual')")
        def salveaza():
            with secunda.cursor() as c:
                c.execute(f"SET LOCAL search_path TO {schema},public")
                c.execute("INSERT INTO martor VALUES(4)")
            pornit.set()
            with pytest.raises(erori.Conflict):
                v.salveaza(secunda,schema,[rand_vector(1),rand_vector(3)],"manual")
            with secunda.cursor() as c:
                c.execute("SELECT id FROM martor")
                assert c.fetchall()==[(4,)]
                c.execute("SELECT de_la FROM vector_fiscal_perioade ORDER BY de_la")
                assert c.fetchall()==[(date(2026,3,1),)]
            secunda.commit()
        with ThreadPoolExecutor(max_workers=1) as pool:
            f=pool.submit(salveaza)
            try:
                assert pornit.wait(4)
                asteapta_blocaj(prima,secunda.get_backend_pid())
            finally:
                prima.commit()
            f.result(timeout=12)
    finally:
        secunda.close()


def test_AC980_alta_constrangere_pastreaza_diagnosticul_si_martorul(firma_tenant):
    from core import vector_fiscal_perioade as v
    conn,schema=firma_tenant
    with conn.cursor() as c:
        c.execute("CREATE UNIQUE INDEX alta_sursa_z20 ON vector_fiscal_perioade(sursa)")
        c.execute("CREATE TEMP TABLE martor_z20(id int)")
        c.execute("INSERT INTO martor_z20 VALUES(4)")
        with pytest.raises(psycopg2.errors.UniqueViolation) as exceptie:
            v.salveaza(conn,schema,[rand_vector(1),rand_vector(3)],"manual")
        assert exceptie.value.diag.constraint_name=="alta_sursa_z20"
        c.execute("SELECT (SELECT count(*) FROM vector_fiscal_perioade),(SELECT id FROM martor_z20)")
        assert c.fetchone()==(0,4)


def test_AC958_data_reala_cand_exista_si_angajator():
    from core import salariati_import_api as s
    document="Nume;Prenume;CNP;Angajator;Data contract;Data de început a activității;Salariu brut\nPop;Ana;2900101410019;Firma SRL;30.10.2026;02.11.2026;5000\n"
    [rand]=s.extrage(document.encode(),"salariati.csv")
    assert str(rand["data_angajare"])=="2026-11-02"


@pytest.mark.parametrize("tara,judet,cod", [("DE","Berlin",None),("RO","RO-CJ","CJ")])
def test_AC965_import_propunere_si_fisa_cu_strada_tarii(firma_tenant,tara,judet,cod):
    from core import efactura_import,repo_main,clienti_api
    conn,schema=firma_tenant
    text=(XML % (judet,tara)).replace("<cbc:StreetName>Str. Lungă 5</cbc:StreetName>",
                                      "<cac:AddressLine><cbc:Line>Str. Lungă 5</cbc:Line></cac:AddressLine>")
    if tara == "DE":
        text = text.replace("RO14399840", "DE136695976")
    factura=efactura_import.parseaza_xml(text.encode(),"123456")
    with conn.cursor() as c:
        fid=repo_main.insert_facturi(c,schema,"importata",factura)[0]
        c.execute("SELECT tert_adresa,tert_oras,tert_judet,tert_tara FROM facturi WHERE id=%s",(fid,))
        assert c.fetchone()==("Str. Lungă 5","Turda",cod,tara)
        c.execute("DELETE FROM furnizori")   # [17.5-Z5, AC912] factura dinaintea fișei automate: propunerea rămâne pentru firmele existente
        [p]=clienti_api.parteneri_fara_fisa(conn,"furnizori")
        assert (p["adresa"],p["oras"],p["judet"],p["tara"])==("Str. Lungă 5","Turda",cod,tara)
        detaliu = clienti_api.fisa_partenerului(conn, schema, p["cheie"])
        assert detaliu["propunere"] == p
        rez=clienti_api.creeaza_furnizor(conn,**{k:p[k] for k in ("nume","cui","adresa","oras","judet")})
        c.execute("SELECT adresa,oras,judet FROM furnizori WHERE id=%s",(rez["furnizor_id"],))
        assert c.fetchone()==("Str. Lungă 5","Turda",cod)
        from core import d406
        _profil(c, tip_decont="L")
        c.execute("UPDATE facturi SET status='primita' WHERE id=%s", (fid,))
        date_d406 = d406.pull(conn, schema, 2026, 11)
        furnizori, facturi = date_d406[3], date_d406[6]
        assert len(facturi) == 1 and (facturi[0].oras, facturi[0].tara) == ("Turda", tara)
        assert not d406.parteneri_fara_localitate([], furnizori, facturi)


def test_AC956_format_romanesc_peste_reziduul_aritmetic(firma_tenant):
    from core import conturi_bancare, firma_profil_api
    bban="12340000000000000000"
    control=98-int(bban+"272400")%97
    invalid=f"RO{control:02d}{bban}"
    assert not conturi_bancare.iban_corect(invalid)
    conn,schema=firma_tenant
    with conn.cursor() as c:
        _profil(c,iban="RO12")
    rezultat = firma_profil_api.salveaza_date(conn, {"iban": invalid}, user_id=1)
    assert not rezultat["ok"] and "iban" in {r["camp"] for r in rezultat["erori_campuri"]}
    with conn.cursor() as c:
        c.execute("SELECT iban FROM firma_profil WHERE id=1")
        assert c.fetchone() == ("RO12",)


def test_AC981_scurtcircuitul_generatorului_nu_devine_KeyError(monkeypatch):
    from core import avans_bancar, facturi_api
    monkeypatch.setattr(facturi_api,"emite_factura",lambda *a,**k:dict(ok=False,mesaj="Cursul nu este disponibil",cod="CURS"))
    with pytest.raises(erori.DateInvalide) as e:
        avans_bancar._emite(None,[],platitor_tva=True)
    assert "Cursul nu este disponibil" in str(e.value.detaliu)


def test_AC980_doi_apelanti_NIR_aceeasi_factura(firma_comisa):
    from core import stocuri_cv_api
    from core.test_regresii_17_5_Z20 import _factura
    prima, schema = firma_comisa
    with prima.cursor() as c:
        factura = _factura(c, "FD9", "2026-11-20", 121, "primita")
    prima.commit()
    nir = stocuri_cv_api._nir_din_factura(prima, schema, factura)
    secunda = conecteaza()
    def concurent():
        with pytest.raises(erori.Conflict) as e:
            stocuri_cv_api._nir_din_factura(secunda, schema, factura)
        assert "nir" in str(e.value.detaliu).lower()
        assert stocuri_cv_api._nir_din_factura(secunda, schema, factura) == nir
        with secunda.cursor() as c:
            c.execute(f"SELECT count(*) FROM {schema}.nir WHERE factura_id=%s", (factura,))
            assert c.fetchone() == (1,)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            f = pool.submit(concurent)
            try:
                asteapta_blocaj(prima, secunda.get_backend_pid())
            finally:
                prima.commit()
            f.result(timeout=12)
    finally:
        secunda.close()


def test_AC980_doi_apelanti_banca_acelasi_analitic(firma_comisa):
    from core import conturi_bancare as banca
    prima, schema = firma_comisa
    iban = "RO49AAAA1B31007593840000"
    banca.salveaza(prima, schema, iban, "5121.01")
    secunda = conecteaza()
    def concurent():
        with pytest.raises(erori.Conflict) as e:
            banca.salveaza(secunda, schema, "RO09BCYP0000001234567890", "5121.01")
        assert "5121.01" in str(e.value.detaliu)
        assert [x["iban"] for x in banca.lista(secunda, schema)] == [iban]
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            f = pool.submit(concurent)
            try:
                asteapta_blocaj(prima, secunda.get_backend_pid())
            finally:
                prima.commit()
            f.result(timeout=12)
    finally:
        secunda.close()


from core.test_a1_valuta_pana_in_declaratie import firma as firma_dosar
from core.test_fluxuri_17_5_K56 import caz


@pytest.fixture
def firma(firma_dosar):
    try:
        yield firma_dosar
    finally:
        if firma_dosar["conn"].get_transaction_status() == psycopg2.extensions.TRANSACTION_STATUS_INERROR:
            firma_dosar["conn"].rollback()



def test_AC980_avans_dublat_dupa_factura_si_note(firma):
    from core import avans_bancar
    from core.test_fluxuri_17_5_K56 import CLIENT, SCH, extras, numere, rows
    conn = firma["conn"]
    zis = date(2026, 11, 12)
    eid = extras(firma, 1210, zis)
    args = (conn, SCH, {"id": eid,"data": zis}, 1210, 21, dict(cui=CLIENT,nume="Client dosar"), "extras test", "5121")
    avans_bancar.incaseaza_avans(*args)
    inainte = numere(firma)
    with pytest.raises(erori.Conflict) as refuz:
        avans_bancar.incaseaza_avans(*args)
    assert "avans" in str(refuz.value.detaliu).lower()
    assert numere(firma) == inainte
    assert rows(firma,"SELECT count(*) FROM avansuri_bancare_incasate WHERE extras_id=%s",(eid,)) == [(1,)]


@pytest.mark.parametrize("numerar", [False, True])
def test_AC981_serie_lipsa_pastreaza_sursa_si_nu_emite(firma, numerar):
    from core import avans_bancar
    from core.test_fluxuri_17_5_K56 import CLIENT, SCH, extras, numere, rows
    conn = firma["conn"]
    zi = date(2026, 11, 12)
    eid = extras(firma, 1210, zi)
    rows(firma,"UPDATE firma_profil SET serie_factura=NULL WHERE id=1")
    inainte = numere(firma)
    with pytest.raises(erori.DateInvalide) as refuz:
        if numerar:
            avans_bancar.documenteaza_numerar(conn,SCH,dict(data=zi,partener="Client dosar",cui=CLIENT,cota_avans=21),dict(suma=1210))
        else:
            avans_bancar.incaseaza_avans(conn,SCH,dict(id=eid,data=zi),1210,21,dict(cui=CLIENT,nume="Client dosar"),"extras", "5121")
    assert "înregistrat" in str(refuz.value.detaliu).lower()
    assert "seri" in str(refuz.value.detaliu).lower()
    assert numere(firma) == inainte
    assert rows(firma,"SELECT id FROM extras_linii WHERE id=%s",(eid,))==[(eid,)]


@pytest.mark.parametrize("stare,asteptat", [("refuz_furnizor",False), ("expediere",False), ("acceptat",True), ("livrat",True)])
def test_AC980_repetarea_cererii_email_citeste_starea(firma, monkeypatch, stare, asteptat):
    from core import livrare_email as email
    from core.test_fluxuri_17_5_K56 import rows
    cerere = str(uuid4())
    rows(firma,"INSERT INTO public.livrari_tranzactionale(furnizor,stare,cerere) VALUES ('brevo',%s,%s)",(stare,cerere))
    monkeypatch.setattr(email,"emite",lambda *a: pytest.fail("A doua cerere a expediat din nou."))
    assert email.trimite({"continut":"test local"},cerere) is asteptat
    assert rows(firma,"SELECT stare FROM public.livrari_tranzactionale WHERE cerere=%s",(cerere,))==[(stare,)]


def test_AC980_adaugarea_contului_nu_modifica_alt_analitic(firma_tenant):
    from core import conturi_bancare as banca
    conn, schema = firma_tenant
    iban = "RO49AAAA1B31007593840000"
    primul = banca.salveaza(conn, schema, iban, "5121.01")
    with pytest.raises(erori.Conflict):
        banca.salveaza(conn, schema, iban, "5121.07")
    assert banca.dupa_id(conn,schema,primul["id"])["cont"] == "5121.01"
    assert banca.salveaza(conn, schema, iban, "5121.01")["id"] == primul["id"]
    assert banca.salveaza(conn, schema, iban, "5121.07", cont_id=primul["id"])["cont"] == "5121.07"


def test_AC980_doi_apelanti_plan_ong_raporteaza_numai_ce_au_inserat(firma_comisa):
    from core import plan_omfp
    prima,schema = firma_comisa
    secunda=conecteaza()
    with prima.cursor() as c:
        simboluri = plan_omfp.asigura_plan_ong(c, schema)
        assert simboluri
    def concurent():
        with secunda.cursor() as c:
            assert plan_omfp.asigura_plan_ong(c,schema) == []
            c.execute(f"SELECT count(*) FROM {schema}.plan_conturi WHERE simbol=ANY(%s)",(simboluri,))
            assert c.fetchone() == (len(simboluri),)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            f = pool.submit(concurent)
            try:
                asteapta_blocaj(prima,secunda.get_backend_pid())
            finally:
                prima.commit()
            f.result(timeout=12)
    finally:
        secunda.close()


def refuz_postgres(f, tabela, constrangere):
    """Injectează la ultima scriere aceeași clasă și același nume ca PG. Cursele reale sunt în probele separate."""
    from core.test_fluxuri_17_5_K56 import rows
    rows(f,f"""CREATE FUNCTION refuza_ultima_scriere_z20() RETURNS trigger LANGUAGE plpgsql AS $$
                 BEGIN RAISE unique_violation USING CONSTRAINT = '{constrangere}'; END $$""")
    rows(f,f"CREATE TRIGGER refuz_z20 BEFORE INSERT ON {tabela} FOR EACH ROW EXECUTE PROCEDURE refuza_ultima_scriere_z20()")


@pytest.mark.parametrize("tabela,constrangere", [
    ("stornari_facturi","stornari_facturi_cerere_key"),
    ("stornari_facturi_linii","stornari_facturi_linii_factura_storno_linie_sursa_key"),
    ("retururi_stoc","retururi_stoc_linie_storno_miscare_iesire_key")])
def test_AC980_refuz_tarziu_stornare_retur_pe_ruta(caz,tabela,constrangere):
    from core.test_fluxuri_17_5_K56 import rows, emisa, linie, ok, req, numere
    art=rows(caz,"INSERT INTO articole(denumire,um) VALUES ('Marfa audit','buc') RETURNING id")[0][0]
    rows(caz,"""INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document)
                VALUES (%s,'2026-10-31','intrare',100,50,5000,'Preluare')""",(art,))
    fid=ok(emisa(caz,[linie("Marfa audit",80,20,articol_id=art,cont_venit="707")],zi="2026-11-05",pleaca_marfa=True))["factura_id"]
    lid=rows(caz,"SELECT id FROM factura_linii WHERE factura_id=%s",(fid,))[0][0]
    cerere=dict(data="2026-11-25",retur=True,cerere=str(uuid4()),linii=[dict(linie_id=lid,cantitate=5)])
    refuz_postgres(caz,tabela,constrangere)
    inainte=numere(caz)
    resp=req(caz,"POST",f"facturi/{fid}/storno",cerere)
    assert resp.status_code==409, resp.text
    assert numere(caz)==inainte
    for t in ("stornari_facturi","stornari_facturi_linii","retururi_stoc"):
        assert rows(caz, f"SELECT count(*) FROM {t}")==[(0,)]
    rows(caz, f"DROP TRIGGER refuz_z20 ON {tabela}")
    ok(req(caz,"POST",f"facturi/{fid}/storno",cerere))
    assert rows(caz,"SELECT count(*) FROM retururi_stoc")==[(1,)]


def test_AC980_corectie_tva_blocata_dupa_nota_apoi_reluata(caz):
    from core.test_regresii_17_5_Z20 import _factura
    from core.test_fluxuri_17_5_K56 import rows, req, numere, ok
    rows(caz,"SELECT 1")
    with caz["conn"].cursor() as c:
        fid = _factura(c,"FD9","2026-11-20",121,"primita")
    rows(caz,"UPDATE facturi SET tva=21,tva_lei=21 WHERE id=%s",(fid,))
    refuz_postgres(caz,"corectii_tva","corectii_tva_factura_unic")
    cale = f"facturi/{fid}/corectie-tva"
    inainte=numere(caz)
    refuz=req(caz,"POST",cale,{"nota_noua":True})
    assert refuz.status_code==409, refuz.text
    assert numere(caz)==inainte
    rows(caz,"DROP TRIGGER refuz_z20 ON corectii_tva")
    ok(req(caz,"POST",cale,{"nota_noua":True}))
    assert rows(caz,"SELECT count(*) FROM corectii_tva WHERE factura_id=%s",(fid,)) == [(1,)]
    reluare=req(caz,"POST",cale,{"nota_noua":True})
    assert reluare.status_code==409, reluare.text


@pytest.fixture
def pagina_cu_api(caz):
    from urllib.parse import urlsplit
    from playwright.sync_api import sync_playwright
    from core.test_fluxuri_17_5_K56 import _H
    static = Path(__file__).resolve().parents[1] / "static"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            page=browser.new_page()
            def raspunde(route):
                u=urlsplit(route.request.url)
                if u.hostname!="proba.test":
                    return route.abort()
                if u.path=="/":
                    return route.fulfill(content_type="text/html", body="<meta charset=utf-8><main id='corp'></main>")
                if u.path.startswith("/static/"):
                    f=static / u.path.removeprefix("/static/")
                    if f.name == "migrare.js" and f.is_file():
                        return route.fulfill(content_type="text/javascript", body=f.read_text()+"\nexport {importAsociatiFirma};")
                    return route.fulfill(content_type="text/javascript",path=f) if f.is_file() else route.abort()
                assert u.path.startswith(f"/tenants/{caz['tid']}/") or u.path == f"/migrare/firma/{caz['tid']}"

                r=caz["http"].request(route.request.method, u.path+("?"+u.query if u.query else ""),
                                      content=route.request.post_data_buffer, headers={**_H(caz),"Content-Type":route.request.headers.get("content-type","application/json")})
                return route.fulfill(status=r.status_code, body=r.content, content_type=r.headers["Content-Type"])
            page.route("**/*", raspunde)
            page.goto("http://proba.test/")
            yield page
        finally:
            browser.close()


@pytest.mark.parametrize("cale", ["lista", "registru"])
def test_AC965_Chromium_fisa_postata_in_pg(caz, cale, pagina_cu_api):
    from playwright.sync_api import expect
    from core import efactura_import, repo_main
    from core.test_fluxuri_17_5_K56 import rows, SCH
    schema = SCH
    rows(caz, "SELECT 1")
    apartine_de = rows(caz, "SELECT cui FROM firma_profil")[0][0]
    text = (XML % ("Berlin","DE")).replace("RO14399840","DE136695976").replace("123456", apartine_de)
    with caz["conn"].cursor() as c:
        f=efactura_import.parseaza_xml(text.encode(),apartine_de)
        repo_main.insert_facturi(c,schema,"importata",f)
    rows(caz, "DELETE FROM furnizori WHERE cui='DE136695976'")   # [17.5-Z5, AC912] factura dinaintea fișei automate
    page = pagina_cu_api
    page.evaluate("""async ([cale,tid]) => {
        const m = await import('/static/js/ecrane/clienti_ecran.js');
        const c=document.querySelector('#corp');
        if(cale==='lista') await m.ecranFurnizori(c, {}, {id:tid});
        else await m.ecranFisaPartener(c, {}, {id:tid}, 'cui-DE136695976', {editeaza:true});
    }""", [cale, caz["tid"]])
    if cale=="lista":
        expect(page.get_by_text("Str. Lungă 5", exact=True)).to_be_visible(timeout=5000)
        page.locator('tr[data-cheie="pDE136695976"] [data-editeaza-rand]').click()
        button=page.locator("#fz-salveaza-pDE136695976")
    else:
        expect(page.locator("#pp-e-adresa")).to_have_value("Str. Lungă 5", timeout=5000)
        expect(page.locator("#pp-e-oras")).to_have_value("Turda")
        button=page.locator("#pp-e-salveaza")
    with page.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/furnizori"), timeout=5000) as response:
        button.click(timeout=5000)
    assert response.value.ok, response.value.text()
    assert rows(caz,"SELECT adresa,oras,judet FROM furnizori WHERE cui=%s",("DE136695976",))==[("Str. Lungă 5","Turda",None)]


def test_AC980_AC981_refuz_tarziu_numerar_nu_lasa_incasare_sau_chitanta(caz):
    from core.test_fluxuri_17_5_K56 import rows, req, ok, CLIENT, numere
    rows(caz,"UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    corp = dict(data="2026-11-12",categorie="incasare_client",partener="Client dosar",cui=CLIENT,
                suma=1210,avans=True,cerere_avans=str(uuid4()),cota_avans=21)
    refuz_postgres(caz,"avansuri_numerar","avansuri_numerar_cerere_key")
    def scrieri():
        return numere(caz), rows(caz,"SELECT (SELECT count(*) FROM casa_operatiuni),(SELECT count(*) FROM chitante),(SELECT count(*) FROM avansuri_numerar)")
    inainte = scrieri()
    resp=req(caz,"POST","casa/operatiuni",corp)
    assert resp.status_code==409, resp.text
    assert scrieri()==inainte
    rows(caz,"DROP TRIGGER refuz_z20 ON avansuri_numerar")
    ok(req(caz,"POST","casa/operatiuni",corp))
    dupa=scrieri()
    assert dupa[1]==[(1,1,1)]
    assert req(caz,"POST","casa/operatiuni",corp).status_code==409
    assert scrieri()==dupa


def test_AC981_cursul_refuzat_anuleaza_numai_emiterea(firma,monkeypatch):
    from core import facturi_api
    from core.test_fluxuri_17_5_K56 import CLIENT, rows, linie
    rows(firma,"SELECT 1")
    rows(firma,"CREATE TEMP TABLE martor_cr(id int)")
    rows(firma,"INSERT INTO martor_cr VALUES(41)")
    diagnostic=dict(ok=False, mesaj="Lipsește cursul pentru EUR.", cod="CURS")
    monkeypatch.setattr(facturi_api, "curs_automat", lambda *a:diagnostic)
    rezultat=facturi_api.emite_factura(firma["conn"], [linie("Servicii",100)], tert_cui=CLIENT,
                tert_nume="Client audit", data_emitere="2026-11-12", data_scadenta="2026-11-12", moneda="EUR", platitor_tva=True)
    assert rezultat == diagnostic
    assert rows(firma,"SELECT id FROM martor_cr")==[(41,)]
    assert rows(firma,"SELECT count(*) FROM facturi")==[(0,)]


def test_AC958_Chromium_import_asociati_numele_coloanei_originale(caz,pagina_cu_api):
    from playwright.sync_api import expect
    page=pagina_cu_api
    page.evaluate("""async tid => {
        const m=await import('/static/js/ecrane/migrare.js');
        m.importAsociatiFirma(document.querySelector('#corp'), {setInapoi(){},laInchidere(){}},
                              {tenant_id:tid, nume:"Firmă de probă"});
    }""",caz["tid"])
    fisier=b"Nume;CNP;Cota;Data intrarii\nPop Ana;2900101410019;100;01.03.2024\n"
    with page.expect_response(lambda r:r.url.endswith("/asociati-import/incarca"), timeout=8000) as resp:
        page.locator("#mig-file").set_input_files({"name":"asociati.csv","mimeType":"text/csv","buffer":fisier})
    assert resp.value.ok, resp.value.text()
    assert resp.value.json()["coloane_necitite"]==["Data intrarii"]
    expect(page.locator("#mig-necitite")).to_contain_text("«Data intrarii»", timeout=5000)
    expect(page.locator("#mig-salveaza-asoc")).to_be_visible()
