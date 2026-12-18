"""Recepție separată pe firma sintetică instalată, cu server și browser reale."""
import os
import re
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import expect
from core import auth_api, db
from core.mediu_test import verifica
from frontend_test.e2e.conftest import BAZA, sesiune
from e2e_pilot_17_5_F157 import firm, window

FIRMA = "KL1 HDD PERFORMANCE TEST SRL"
CUI = "872361227"


@pytest.fixture
def scena(browser):
    verifica(os.environ)
    assert urlsplit(BAZA).hostname in ("127.0.0.1","localhost","::1")
    email=os.environ["EMAIL_TEST"]
    db.init_pool()
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("""SELECT t.id,t.schema_name,u.id FROM public.tenants t JOIN public.users u
            ON u.accounting_firm_id=t.accounting_firm_id WHERE u.email=%s AND u.activ AND t.nume=%s AND t.cui=%s""",
                    (email,FIRMA,CUI))
        (tid,schema,uid),=cur.fetchall()
        token=auth_api.sesiune_pentru_user(c,uid)["token"]
    with browser.new_context(viewport={"width":1366,"height":768},timezone_id="Europe/Bucharest") as ctx:
        ctx.clock.set_fixed_time(datetime(2026,12,15,12,tzinfo=ZoneInfo("Europe/Bucharest")))
        ctx.add_init_script(sesiune(email))
        pg=ctx.new_page()
        pg.set_default_timeout(6000)
        yield pg,tid,schema,uid,token


def citeste(schema,stmt,args=()):
    with db.get_conn(schema) as c,c.cursor() as cur:
        cur.execute(stmt,args)
        return cur.fetchall()


@contextmanager
def noiembrie_blocat(scena):
    _,_,s,uid,_=scena
    with db.get_conn(s) as c,c.cursor() as cur:
        cur.execute("INSERT INTO perioade_blocate(an,luna,blocat_de) VALUES(2026,11,%s) RETURNING an",(uid,))
    try:
        yield
    finally:
        with db.get_conn(s) as c,c.cursor() as cur:
            cur.execute("DELETE FROM perioade_blocate WHERE an=2026 AND luna=11 AND blocat_de=%s",(uid,))


def test_AC831_previzualizare_pe_un_iban(scena):
    pg,_,s,_,_=scena
    inainte=citeste(s,"SELECT id,status FROM inregistrari ORDER BY id")
    firm(pg,FIRMA,"banca")
    w=window(pg)
    w.locator('#bk-carduri [data-card="conturi"]').click()
    w.get_by_text("5121.01",exact=True).click()
    # [17.5-T] actualizat la [17.5-K62, AC905] «Reatribuie notele» stă și la deschiderea ferestrei (static/js/ecrane/firme.js, #cb-reatribuie-intrare):
    # previzualizarea AC831 pornește din butonul contului ales («Reatribuie notele contului …», #cb-reatribuie)
    btn=w.get_by_role("button",name=re.compile("Reatribuie notele contului",re.I))
    expect(btn).to_be_visible(timeout=2000)
    btn.click()
    expect(w).to_contain_text("31,00")
    expect(w).not_to_contain_text("KL ING istoric 2")
    assert citeste(s,"SELECT id,status FROM inregistrari ORDER BY id")==inainte


def test_AC833_stornare_in_detaliul_notei_validate(scena):
    pg,_,s,_,_=scena
    id_,=citeste(s,"SELECT id FROM inregistrari WHERE descriere='KL avans manual'")[0]
    firm(pg,FIRMA,"jurnal")
    w=window(pg)
    row=w.locator(f'tbody[data-nota-id="{id_}"]')
    row.locator(".tn-deschide").click()
    expect(row).to_contain_text("Validată")
    btn=row.get_by_role("button",name=re.compile("Stornează",re.I))
    expect(btn).to_be_visible(timeout=2000)
    btn.click()
    expect(w).to_contain_text("900,00")
    expect(w).to_contain_text(re.compile("motiv",re.I))
    # [17.5-T] stabilizat: după sincronizarea de mai sus, valorile se verifică direct (control_assert_diff_17_5_K63)
    text=w.inner_text()
    assert "900,00" in text and re.search("motiv",text,re.I),text


@pytest.mark.parametrize("cont,partener,suma",[("401","KL Furnizor B","420,00"),("4551","KL Asociat B","200,00")])
def test_AC834_detaliu_balanta(scena,cont,partener,suma):
    pg=scena[0]
    firm(pg,FIRMA,"balanta")
    w=window(pg)
    w.get_by_text(cont,exact=True).first.click()
    row=w.get_by_role("row").filter(has_text=partener)
    expect(row).to_have_count(1,timeout=2000)
    expect(row).to_contain_text(suma)
    # [17.5-T] stabilizat: după sincronizarea de mai sus, valorile se verifică direct (control_assert_diff_17_5_K63)
    assert row.count()==1 and suma in row.inner_text(),row.inner_text()


def test_AC837_preaviz_in_luna_blocata(scena):
    pg,_,s,_,_=scena
    with noiembrie_blocat(scena):
        firm(pg,FIRMA,"salariati")
        w=window(pg)
        expect(w.locator(".pf-intro").first).to_contain_text("12/2026")
        w.locator("#sp-prev").click()
        expect(w.locator(".pf-intro").first).to_contain_text("11/2026")
        w.locator("#sp-contare").click()
        expect(w).to_contain_text(re.compile("blocată|închisă",re.I),timeout=2000)
        expect(w).to_contain_text("Deblochează luna")
        b=w.get_by_role("button",name="Scrie nota ciornă")
        assert not b.count() or b.is_disabled() or b.get_attribute("aria-disabled")=="true"
        assert citeste(s,"SELECT count(*) FROM inregistrari WHERE numar='SAL 11/2026'")==[(0,)]


def test_AC837_martor_garda_serverului(scena):
    pg,t,s,_,token=scena
    with noiembrie_blocat(scena):
        r=pg.request.post(f"{BAZA}/tenants/{t}/salarii-contare?an=2026&luna=11",headers={"Authorization":"Bearer "+token},data={})
        assert r.status==423 and "blocată" in r.json()["detail"],r.text()
        assert citeste(s,"SELECT count(*) FROM perioade_blocate WHERE an=2026 AND luna=11")==[(1,)]
        assert citeste(s,"SELECT count(*) FROM inregistrari WHERE numar='SAL 11/2026'")==[(0,)]


def test_AC838_preia_numai_trei_campuri(scena):
    pg,_,s,_,_=scena
    firm(pg,FIRMA,"salariati")
    w=window(pg)
    w.locator("#sp-salariat-nou").click()
    expect(w.locator("#sn-salariu_brut")).to_have_value("")
    # [17.5-T] actualizat la [17.5-K62, AC907] «Preia datele ultimului contract» preia și ocupația (codul COR ascuns «sn-cor» și denumirea
    # vizibilă «sn-cor-cauta», static/js/ecrane/firme.js, «#sn-preia»; core/repo_salariati.py, ultimul_contract): se exceptează numai
    # câmpurile autorizate, iar valorile lor se verifică direct, față de ultimul CIM citit din bază
    def restul():
        return w.locator('input[id^=sn-],select[id^=sn-],textarea[id^=sn-]').evaluate_all(
            "bs=>Object.fromEntries(bs.filter(b=>!['sn-tip_norma','sn-ore_zi','sn-salariu_brut','sn-cor','sn-cor-cauta'].includes(b.id)).map(b=>[b.id,b.value]))")
    rest=restul()
    (cor,),=citeste(s,"SELECT coalesce(trim(cor),'') FROM salariati ORDER BY id DESC LIMIT 1")
    b=w.get_by_role("button",name="Preia datele ultimului contract")
    expect(b).to_be_visible(timeout=2000)
    b.click()
    expect(w.locator("#sn-tip_norma")).to_have_value("intreaga")
    assert Decimal(w.locator("#sn-ore_zi").input_value().replace(",","."))==8
    val=w.locator("#sn-salariu_brut").input_value()
    brut=val.replace(".","").replace(",",".") if "," in val or re.fullmatch(r"\d{1,3}(\.\d{3})+",val) else val
    assert Decimal(brut)==4325 and restul()==rest
    assert w.locator("#sn-cor").input_value()==cor and (not cor or w.locator("#sn-cor-cauta").input_value().startswith(cor+" — "))
    assert citeste(s,"SELECT count(*) FROM salariati")==[(6,)]


def test_AC838_martor_luna_817(scena):
    pg=scena[0]
    firm(pg,FIRMA,"salariati")
    w=window(pg)
    expect(w.locator(".pf-intro").first).to_contain_text("11/2026")
    expect(w.locator("#sp-tabel .sp-rand")).to_have_count(6)
    # [17.5-T] stabilizat: după fiecare sincronizare, luna și numărul de rânduri se verifică direct (control_assert_diff_17_5_K63)
    assert "11/2026" in w.locator(".pf-intro").first.inner_text() and w.locator("#sp-tabel .sp-rand").count()==6
    w.locator("#sp-next").click()
    expect(w.locator(".pf-intro").first).to_contain_text("12/2026")
    expect(w.locator("#sp-tabel .sp-rand")).to_have_count(6)
    assert "12/2026" in w.locator(".pf-intro").first.inner_text() and w.locator("#sp-tabel .sp-rand").count()==6


def test_AC838_ultimul_contract_part_time_si_alt_brut(scena):
    pg,_,s,_,_=scena
    query="""SELECT s.id,s.nume,s.part_time,s.ore_zi,h.valabil_din,h.salariu_brut FROM salariati s
             JOIN salariu_istoric h ON h.salariat_id=s.id ORDER BY s.id DESC,h.valabil_din DESC LIMIT 1"""
    (sid,nume,part,ore,data,brut),=citeste(s,query)
    def schimba(n,p,o,b):
        with db.get_conn(s) as c,c.cursor() as cur:
            cur.execute("UPDATE salariati SET nume=%s,part_time=%s,ore_zi=%s WHERE id=%s",(n,p,o,sid))
            cur.execute("UPDATE salariu_istoric SET salariu_brut=%s WHERE salariat_id=%s AND valabil_din=%s",(b,sid,data))
    try:
        schimba("AAA KL ultimul introdus",True,4,2700)
        firm(pg,FIRMA,"salariati")
        w=window(pg)
        w.locator("#sp-salariat-nou").click()
        b=w.get_by_role("button",name="Preia datele ultimului contract")
        expect(b).to_be_visible(timeout=2000)
        b.click()
        expect(w.locator("#sn-tip_norma")).to_have_value("partiala")
        assert Decimal(w.locator("#sn-ore_zi").input_value().replace(",","."))==4
        v=w.locator("#sn-salariu_brut").input_value()
        assert v in ("2700","2700.00","2700,00","2.700","2.700,00"),v
        expect(w.locator("#sn-nume")).to_have_value("")
    finally:
        schimba(nume,part,ore,brut)


@pytest.mark.parametrize("caz", ["angajat30", "angajat27", "cfp"])
def test_AC856_D112_noiembrie_DUK(scena, tmp_path, caz):
    """Același generator ca la depunere. DUK citește fișierul emis în fiecare caz.
    [17.5-T] actualizat la [17.5-K61, AC856] alegerea contabilului pentru CIM-ul fără zile lucrătoare rămase (core/d112.py:
    confirma_alegeri / _aplica_alegerile; impact_17_5_K61.tsv, rândul angajat30): pe același CIM din 30.11 se verifică omiterea explicită
    (5 asigurați, B_pensie 5, DUK fără erori) și păstrarea explicită (6 asigurați, B_pensie 5, numai S35.2), fără schimbare de pontaj."""
    import hashlib
    import subprocess
    import xml.etree.ElementTree as ET
    from pathlib import Path
    from types import SimpleNamespace
    from core import d112, duk

    schema = scena[2]
    with db.get_conn(schema) as conn, conn.cursor() as cur:
        try:
            cur.execute("SELECT id, cnp FROM salariati WHERE data_angajare='2026-11-30'")
            (ident, cnp30), = cur.fetchall()
            cur.execute("SELECT cnp FROM salariati WHERE data_angajare='2026-11-27'")
            (cnp27,), = cur.fetchall()
            if caz == "angajat27":
                # Firma martor are numai cele cinci contracte cu zile lucrate în noiembrie.
                cur.execute("UPDATE salariati SET data_angajare='2026-12-01' WHERE id=%s", (ident,))
                cur.execute("UPDATE salariu_istoric SET valabil_din='2026-12-01' WHERE salariat_id=%s", (ident,))
            elif caz == "cfp":
                cur.execute("UPDATE salariati SET data_angajare='2026-10-01' WHERE id=%s", (ident,))
                cur.execute("UPDATE salariu_istoric SET valabil_din='2026-10-01' WHERE salariat_id=%s", (ident,))
                cur.execute("""INSERT INTO suspendari_contract(salariat_id,data_inceput,data_sfarsit,tip)
                               VALUES(%s,'2026-11-01','2026-11-30','cfp')""", (ident,))
            cur.execute("SELECT zi, stare FROM pontaj WHERE salariat_id=%s ORDER BY zi", (ident,))
            pontaj_inainte = cur.fetchall()
            if caz == "angajat30":
                variante = []
                for alegere in ("exclude", "include"):
                    d112.confirma_alegeri(conn, schema, scena[1], 2026, 11, {str(ident): alegere}, {"uid": scena[3], "rol": "admin_firma"})
                    variante.append((alegere, d112.genereaza(conn, schema, SimpleNamespace(an=2026, luna=11))[0]))
            else:
                variante = [(None, d112.genereaza(conn, schema, SimpleNamespace(an=2026, luna=11))[0])]
            cur.execute("SELECT zi, stare FROM pontaj WHERE salariat_id=%s ORDER BY zi", (ident,))
            assert cur.fetchall() == pontaj_inainte, "alegerea D112 a schimbat pontajul"
        finally:
            conn.rollback()

    for alegere, xml in variante:
        out = Path(os.environ.get("K60_DUK_DOVEZI", tmp_path)) / caz / (alegere or "")
        out.mkdir(parents=True, exist_ok=True)
        cale = (out / "D112_2026_11.xml").resolve()
        cale.write_bytes(xml.encode("utf-8"))
        rezultat = (out / "duk.txt").resolve()
        rezultat.unlink(missing_ok=True)
        dist = Path(os.environ.get("K60_DUK_DIST", duk.DIST)).resolve()
        integrator = dist / "DUKIntegrator.jar"
        validator = dist / "lib" / "D112Validator.jar"
        assert integrator.is_file() and validator.is_file(), "Lipsește kitul DUK D112"
        cmd = ["java", "-Djava.awt.headless=true", "-jar", str(integrator)]
        config = os.environ.get("K60_DUK_CONFIG")
        if config:
            cmd.extend(["-c", str(Path(config).resolve())])
        cmd.extend(["-v", "D112", str(cale), str(rezultat)])
        proc = subprocess.run(cmd, capture_output=True, timeout=180, cwd=dist)
        (out / "proces.txt").write_bytes(proc.stdout + b"\n" + proc.stderr)
        log = rezultat.read_text(encoding="utf-8", errors="replace").strip() if rezultat.is_file() else ""
        (out / "sha256.txt").write_text("".join(
            f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in (cale, integrator, validator)))
        assert proc.returncode == 0 and log, f"DUK fără confirmare (rc={proc.returncode}). {log}"
        if alegere == "include":
            # [17.5-T] actualizat la [17.5-K61, AC856]: păstrarea explicită = exact refuzul S35.2 al DUK, fără V90
            assert re.findall(r"eroare regula:\s*([\w.]+)", log, re.I) == ["S35.2"] and "V90" not in log, log
            assert not re.search(r"eroare structura:", log, re.I), log
        elif log.casefold() not in ("ok", "ok."):
            mesaje = [m.group(1) for m in re.finditer(r"^\s*([A-Z]):", log, re.M)]
            assert mesaje and all(m == "A" for m in mesaje), log
            assert not re.search(r"eroare regula:|eroare structura:", log, re.I), log
        doc = ET.fromstring(cale.read_bytes())
        persoane = doc.findall("{*}asigurat")
        dupa_cnp = {p.attrib["cnpAsig"]: p for p in persoane}
        assert int(doc.attrib["luna_r"]) == 11 and int(doc.attrib["an_r"]) == 2026
        assert len(dupa_cnp) == len(persoane) == (5 if caz == "angajat27" or alegere == "exclude" else 6)
        assert doc.find(".//{*}angajatorB").attrib["B_pensie"] == "5"
        def valori(p):
            b1 = p.find("{*}asiguratB1")
            if b1 is not None:
                b4 = p.find("{*}asiguratB4")
                return tuple(int(b1.get(k, 0)) for k in ("B1_6","B1_7","B1_15")) + (int(b4.get("B4_8", 0)),)
            a = p.find("{*}asiguratA")
            assert a is not None, "Salariatul trebuie să păstreze declarația nominală de salarii"
            return tuple(int(a.get(k, 0)) for k in ("A_6","A_7","A_8","A_14"))
        angajat27 = dupa_cnp[cnp27]
        assert angajat27.attrib["dataAng"] == "27.11.2026" and valori(angajat27) == (8, 0, 1, 52)
        if caz == "angajat27" or alegere == "exclude":
            assert cnp30 not in dupa_cnp
        else:
            sal = dupa_cnp[cnp30]
            assert sal.attrib["dataAng"] == ("30.11.2026" if caz == "angajat30" else "01.10.2026")
            assert valori(sal) == (0, 0 if caz == "angajat30" else 160, 0, 0)
            contract = sal.find("{*}asiguratB1")
            if contract is None:
                contract = sal.find("{*}asiguratA")
            prefix = "A" if contract.tag.endswith("}asiguratA") else "B1"
            assert contract.get(prefix + "_1") == "1" and contract.get(prefix + "_2") == "0"
            venituri = sal.findall("{*}asiguratE3")
            assert venituri and all(int(x.get("E3_8", 0)) == 0 for x in venituri)
            if caz == "cfp":
                assert sal.attrib["asigSO"] == "1"


def firma_dosar2(scena, variabila):
    _, _, _, uid, _ = scena
    cui = os.environ[variabila]
    with db.get_conn() as conexiune, conexiune.cursor() as cur:
        cur.execute("""SELECT t.id, t.schema_name FROM public.tenants t JOIN public.users u
                       ON t.accounting_firm_id = u.accounting_firm_id
                       WHERE u.id = %s AND t.cui = %s AND t.nume LIKE 'K60 Dosar 2%%'""", (uid, cui))
        firma, = cur.fetchall()
    return firma


def test_AC841_D100_lunar_dividende_PF(scena):
    from xml.etree import ElementTree
    pg, _, _, _, token = scena
    tid, _ = firma_dosar2(scena, "K60_DOSAR2_CUI")
    r = pg.request.post(BAZA + "/declaratii/d100", data={"tenant_id": tid, "an": 2026, "luna": 9},
                        headers={"Authorization": "Bearer " + token})
    assert r.ok, r.text()
    xml = ElementTree.fromstring(r.json()["xml"])
    sume = [int(x.get("suma_plata")) for x in xml.findall("{*}obligatie") if x.get("cod_oblig") == "604"]
    assert sume == [3200], sume


@pytest.mark.parametrize("cu_nota", [False, True], ids=["fara_nota", "nota_validata"])
def test_AC842_controlul_impozitului_inainte_de_blocare(scena, cu_nota):
    from core import uc_comun
    _, schema = firma_dosar2(scena, "K60_DOSAR2_MARTOR_CUI")
    # Martor deschis, imediat înainte de nota de impozit. Nu persistăm nota de contrast.
    with db.get_conn(schema) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("""SELECT COALESCE(SUM(l.suma),0) FROM inregistrari_linii l
                    JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.data BETWEEN '2026-07-01' AND '2026-09-30'
                    AND l.cont_debit='691' AND l.cont_credit='4411'""")
                assert cur.fetchone()[0] == 0, "Restabilește martorul dinaintea notei trimestriale"
                if cu_nota:
                    cur.execute("""INSERT INTO inregistrari(data,status,sursa,descriere,document_ref)
                        VALUES ('2026-09-30','validata','manual','Impozit pe profit T3','D100 T3') RETURNING id""")
                    iid = cur.fetchone()[0]
                    cur.execute("""INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma)
                        VALUES (%s,'691','4411',4666)""", (iid,))
            blocaje = uc_comun.controale_inchidere(conn, schema, 2026, 9)["blocaje"]
            fiscale = [b for b in blocaje if any(c in str(b).lower() for c in ("impozit", "691", "4411", "profit", "d100"))]
            assert bool(fiscale) == (not cu_nota), blocaje
        finally:
            conn.rollback()


def test_AC843_profit_fara_P23_manual(scena):
    from core import d100
    from core.common import Perioada
    _, schema = firma_dosar2(scena, "K60_DOSAR2_MARTOR_CUI")
    with db.get_conn(schema) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM ajustari_fiscale WHERE an=2026 AND rand='P23' AND trim=2 AND suma=6400")
            rezultat = d100.profit_trimestru(conn, schema, Perioada(2026, trim=3))
            assert rezultat["suma"] == 4666, rezultat["suma"]
        finally:
            conn.rollback()


def test_AC844_contul_celor_doua_facturi_de_servicii(scena):
    _, schema = firma_dosar2(scena, "K60_DOSAR2_CUI")
    valori = citeste(schema, """SELECT l.cont_credit, l.suma FROM inregistrari_linii l
        JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.data BETWEEN '2026-07-01' AND '2026-09-30'
        AND i.sursa='facturi' AND l.cont_debit='4111' AND l.cont_credit LIKE '7%%' ORDER BY l.suma""")
    assert valori == [("704", 20000), ("704", 30000)], valori


@contextmanager
def vector_sintetic_AC866(schema, preluare, inceput_tva):
    # Scena identifică firma de test prin cabinet, nume și CUI. Simulăm inclusiv un profil vechi.
    with db.get_conn(schema) as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM vector_fiscal_perioade")
        assert cur.fetchone() == (0,), "Reîncarcă profilul sintetic K60 cu zero perioade"
        cur.execute("""SELECT regim_fiscal,platitor_tva,tip_decont,luna_preluare,platitor_tva_anaf_inceput
                       FROM firma_profil WHERE id=1""")
        anterior, = cur.fetchall()
        cur.execute("""UPDATE firma_profil SET regim_fiscal='profit',platitor_tva=true,tip_decont='lunar',
                       luna_preluare=%s,platitor_tva_anaf_inceput=%s WHERE id=1""", (preluare, inceput_tva))
    try:
        yield
    finally:
        with db.get_conn(schema) as conn, conn.cursor() as cur:
            cur.execute("""UPDATE firma_profil SET regim_fiscal=%s,platitor_tva=%s,tip_decont=%s,
                           luna_preluare=%s,platitor_tva_anaf_inceput=%s WHERE id=1""", anterior)


@pytest.mark.parametrize("preluare", ["2026-09-01", "2026-10-01"], ids=["preluare09", "preluare10"])
@pytest.mark.parametrize("inceput_tva", [None, "2026-10-01", "2026-11-01"], ids=["data_goala", "tva_oct", "tva_nov"])
def test_AC866_datorate_si_inchidere_cu_zero_perioade(scena, preluare, inceput_tva):
    pg, tid, schema, _, token = scena
    formulare = {"d300", "d394", "d406"}

    def indrumare_tva(text):
        # Indiciu vizibil, legat de data de început sau de ipoteza de preluare.
        data = r"(?:data|dată|început\w*|începând|înregistr\w* în scopuri|prelu[ăa]\w*)"
        act = r"(?:complet\w*|confirm\w*|preciz\w*|lipsește|neprecizat\w*|necunoscut\w*|provizori\w*|vector fiscal|verific\w*|presupun\w*|estim\w*)"
        return any(re.search(data, line, re.I) and re.search(act, line, re.I) and "tva" in line.casefold()
                   for line in text.splitlines())

    with vector_sintetic_AC866(schema, preluare, inceput_tva):
        with pg.expect_response(lambda r: "/declaratii/tipuri?" in r.url and r.request.method == "GET") as incarcare:
            firm(pg, FIRMA, "declaratii")
        assert incarcare.value.ok, incarcare.value.status
        w = window(pg)
        selector = w.locator('#dec-tip')
        # Așteaptă lista încărcată sau îndrumarea unui formular care oprește alegerea.
        gata = w.locator('#dec-tip optgroup option').first.or_(
            w.get_by_text(re.compile(r"(?:complet|confirm|lipsește|necunoscut|preciz|provizori).{0,120}TVA|TVA.{0,120}(?:complet|confirm|lipsește|necunoscut|preciz|provizori)", re.I)).first)
        gata.first.wait_for(state="attached")
        def selectate(luna):
            opt = selector.locator(f'optgroup option[data-an="2026"][data-luna="{luna}"]')
            return set(opt.evaluate_all("(xs) => xs.map(x => x.value.toLowerCase())")) & formulare
        octombrie = selectate(10)
        text_ecran = w.inner_text()
        r = pg.request.get(f"{BAZA}/tenants/{tid}/perioade-blocate?an=2026&luna=10",
                           headers={"Authorization": "Bearer " + token})
        assert r.ok, r.text()
        controale = r.json()["controale"]
        mesaje = controale["semnale"] + controale["blocaje"]
        oct_inchidere = {m.get("tip", "").lower() for m in mesaje
                         if "10/2026" in m.get("mesaj", "")} & formulare
        if inceput_tva is None:
            # Pentru un profil deja salvat ambele suprafețe trebuie să explice lipsa datei
            # ori originea intervalului folosit. Simpla enumerare ca tip de declarație nu este dovadă.
            text_inchidere = "\n".join(m.get("mesaj", "") for m in mesaje)
            aliniate = octombrie == oct_inchidere
            assert indrumare_tva(text_ecran) and indrumare_tva(text_inchidere) and aliniate, (
                f"Profil vechi fără dată, zero perioade: Datorate={sorted(octombrie)}, "
                f"Închidere={sorted(oct_inchidere)}, cu îndrumare TVA pe ecran/închidere="
                f"{indrumare_tva(text_ecran)}/{indrumare_tva(text_inchidere)}")
        elif inceput_tva == "2026-10-01":
            assert octombrie == oct_inchidere == formulare, (octombrie, mesaje)
        else:
            assert not ({"d300", "d394"} & (octombrie | oct_inchidere)), (octombrie, mesaje)
            assert selectate(11) == formulare, selectate(11)
            assert ("d406" in octombrie) == ("d406" in oct_inchidere), (octombrie, mesaje)
