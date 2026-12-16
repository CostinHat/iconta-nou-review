"""Probe E/C pe firme sintetice. Se execută separat de plasa fixă."""
import base64
from datetime import date
import os
from pathlib import Path

import pytest
import xml.etree.ElementTree as ET
from types import SimpleNamespace
from core.mediu_test import verifica
from core import d112, db, stat_plata_api
from probe_17_5_K61 import client_local, duk, firma, xml_real


def date_stat(schema, luna):
    with db.get_conn(schema) as conn:
        return stat_plata_api.stat_plata(conn, schema, 2026, luna)


def generare(client, url, tid, luna, validare=False):
    return client.post(url + "/declaratii/d112" + ("/valideaza" if validare else ""),
                       json={"tenant_id":tid,"an":2026,"luna":luna}, timeout=180)


def test_fara_alegere_nu_se_genereaza():
    tid, _, uid = firma("Proba K61 Initial SRL")
    url, client = client_local(uid)
    for validare in (False, True):
        resp = generare(client, url, tid, 11, validare)
        assert resp.status_code in (400,409,422), f"Generarea fără alegere: HTTP {resp.status_code}"
        assert "S35.2" in resp.text and "30.11.2026" in resp.text
        assert all(not resp.json().get(k) for k in ("xml","xml_b64","amprenta_xml"))


@pytest.mark.parametrize("optiune,nume", [("exclude","Omitere"),("include","Pastrare")],ids=["nu_intra","ramane"])
def test_alegere_jurnal_stat_si_xml(optiune,nume,tmp_path):
    tid, schema, uid = firma(f"Proba K61 {nume} SRL")
    r, = [s for s in date_stat(schema,11) if str(s["data_angajare"])=="2026-11-30"]
    assert all(r[k]==0 for k in ("zile_lucrate","brut","cas","cass","impozit","cam"))
    url, client = client_local(uid)
    cale = "/declaratii/d112"
    corp = {"tenant_id":tid,"an":2026,"luna":11,"manual":{
        "alegeri_cim_fara_zile": {str(r["id"]):optiune}}}
    for _ in range(2):
        resp=client.post(url+cale,json=corp,timeout=60)
        assert resp.status_code in (200,204), (cale,resp.status_code)
    ref=f"2026-11/{r['id']}"
    with db.get_conn() as c,c.cursor() as q:
        q.execute("""SELECT j.felul,j.moment,o.cont_id FROM public.jurnal_actiuni j
                   JOIN public.operatori o ON o.cod=j.cod_operator
                   WHERE j.firma_id=%s AND j.document_tip='d112_alegere' AND j.document_ref=%s
                   ORDER BY j.id""",(tid,ref))
        events=q.fetchall()
    assert len(events)==1 and events[0][0]=="d112_"+optiune and events[0][1] and events[0][2]==uid,events
    feed=client.get(url+f"/tenants/{tid}/jurnal-actiuni",params={"document_tip":"d112_alegere","document_ref":ref},timeout=30)
    assert feed.ok and ref in feed.text and "d112_"+optiune in feed.text
    out=Path(os.environ.get("K61_DOVEZI",tmp_path))/nume
    for luna in (11,12):
        fresh_url,fresh=client_local(uid)
        resp=generare(fresh,fresh_url,tid,luna)
        assert resp.ok,resp.text[:400]
        xml=resp.json()["xml"]
        root=xml_real(xml,"D112",2026,luna)
        items=root.findall("{*}asigurat")
        cnps=[p.attrib["cnpAsig"] for p in items]
        stat=date_stat(schema,luna)
        expected={s["cnp"] for s in stat}
        if luna==11 and optiune=="exclude":
            expected.remove(r["cnp"])
        assert len(cnps)==len(set(cnps)) and set(cnps)==expected
        assert int(root.find(".//{*}angajatorB").get("B_pensie"))==(5 if luna==11 else 6)
        refus=luna==11 and optiune=="include"
        duk(xml,"D112",out/str(luna),"S35.2" if refus else None)
        assert any(str(s["data_angajare"])=="2026-11-30" and s["cnp"]==r["cnp"] for s in stat)
        if luna==11:
            assert len(stat)==6 and all(next(s for s in stat if s["id"]==r["id"])[k]==0
                  for k in ("zile_lucrate","brut","cas","cass","impozit","cam"))
            check=generare(fresh,fresh_url,tid,11,True)
            assert check.ok,check.text[:300]
            payload=check.json()
            assert base64.b64decode(payload["xml_b64"])==xml.encode()
            if refus:
                assert "S35.2" in str(payload["erori"]) and payload["stare"]!="valid"
            else:
                assert payload["stare"]=="valid",payload["erori"]


@pytest.mark.parametrize("caz", ["angajat27", "cfp"])
def test_stat_si_xml_noiembrie(caz, tmp_path):
    _, schema, _ = firma("Proba K61 Salarii SRL")
    out = Path(os.environ.get("K61_DOVEZI", tmp_path)) / caz
    out.mkdir(parents=True, exist_ok=True)
    with db.get_conn(schema) as c, c.cursor() as cur:
        try:
            cur.execute("SELECT id,cnp FROM salariati WHERE data_angajare=%s", (date(2026,11,30),))
            (sid,cnp), = cur.fetchall()
            if caz != "angajat30":
                start = date(2026,12,1) if caz == "angajat27" else date(2026,10,1)
                cur.execute("UPDATE salariati SET data_angajare=%s WHERE id=%s", (start,sid))
                cur.execute("UPDATE salariu_istoric SET valabil_din=%s WHERE salariat_id=%s", (start,sid))
            if caz == "cfp":
                cur.execute("""INSERT INTO suspendari_contract(salariat_id,data_inceput,data_sfarsit,tip)
                               VALUES (%s,'2026-11-01','2026-11-30','cfp')""", (sid,))
            stat = stat_plata_api.stat_plata(c,schema,2026,11)
            xml, _ = d112.genereaza(c,schema,SimpleNamespace(an=2026,luna=11))
        finally:
            c.rollback()
    out.mkdir(parents=True,exist_ok=True)
    xp = (out / "D112.xml").resolve()
    xp.write_text(xml, encoding="utf-8")
    root = ET.fromstring(xp.read_bytes())
    asig = root.findall("{*}asigurat")
    persoane = {p.attrib["cnpAsig"]: p for p in asig}
    assert int(root.get("an_r")) == 2026 and int(root.get("luna_r")) == 11
    assert len(persoane)==len(asig)==len(stat)==(5 if caz=="angajat27" else 6)
    assert root.find(".//{*}angajatorB").get("B_pensie")=="5"
    r27, = [r for r in stat if r["data_angajare"]=="2026-11-27"]
    assert r27["zile_lucrate"]==1 and r27["brut"]>0 and r27["cas"]==52
    def date_xml(p):
        for tag, chei in [("asiguratB1",("B1_6","B1_7","B1_15")),("asiguratA",("A_6","A_7","A_8"))]:
            el=p.find("{*}"+tag)
            if el is not None:
                return tuple(int(el.get(k,0)) for k in chei)
        pytest.fail("Lipsește secțiunea nominală A/B1")
    assert date_xml(persoane[r27["cnp"]])==(8,0,1)
    if caz=="angajat27":
        assert cnp not in persoane
    else:
        sal=persoane[cnp]
        r,=[s for s in stat if s["id"]==sid]
        assert all(r[k]==0 for k in ["zile_lucrate","brut","cas","cass","impozit","cam"])
        assert sal.get("dataAng")==("01.10.2026" if caz=="cfp" else "30.11.2026")
        assert date_xml(sal)==(0,160 if caz=="cfp" else 0,0)
        if caz=="cfp":
            assert sal.get("asigSO")=="1"
    duk(xml,"D112",out)


def firma_dosar():
    name=os.environ["K61_FIRMA_2K"]
    assert name.startswith("Proba ") and "2K" in name
    return firma(name)


@pytest.mark.parametrize("tip",["D300","D394"])
def test_dosar2k_trimestru_si_duk(tip,tmp_path):
    from control_tva_17_5_K61 import genereaza,cifre_d300,cifre_d394
    _, schema, _=firma_dosar()
    with db.get_conn(schema) as c:
        xml=genereaza(c,schema,tip)
    out=Path(os.environ.get("K61_DOVEZI",tmp_path))/"dosar2K"
    duk(xml,tip,out)
    (cifre_d300 if tip=="D300" else cifre_d394)(xml)


def test_dosar2k_control_inchidere_4426():
    from core import inchidere_an
    _,schema,_=firma_dosar()
    with db.get_conn(schema) as c:
        r=inchidere_an.diferenta_tva_decont(c,schema,2026,12)
    assert r and r["deductibila_carte"]==105 and r["colectata_carte"]==12600,r
    assert not r["diferente"],r


@pytest.mark.parametrize("caz,data", [("trimestru_intreg","2026-10-01"),("data_goala",None)])
@pytest.mark.parametrize("tip",["D300","D394"])
def test_xml_martor_octet_cu_octet(caz,data,tip):
    from control_tva_17_5_K61 import cale_martor,genereaza
    _,schema,_=firma("Proba K61 Martor TVA SRL")
    with db.get_conn(schema) as c,c.cursor() as q:
        try:
            q.execute("UPDATE firma_profil SET platitor_tva=true,platitor_tva_anaf_inceput=%s WHERE id=1",(data,))
            if data is None:
                q.execute("DELETE FROM vector_fiscal_perioade")
            xml=genereaza(c,schema,tip)
        finally:
            c.rollback()
    r=xml_real(xml,tip,2026,12)
    if tip=="D300":
        assert int(r.attrib["R22_2"])==210 and int(r.attrib["R17_2"])==210
    else:
        assert sorted((x.get("tip"),x.get("nrFact")) for x in r.findall("{*}op1"))==[("A","1"),("L","1")]
    ref=cale_martor(caz,tip)
    if os.environ["K61_ETAPA"]=="E":
        ref.parent.mkdir(parents=True,exist_ok=True)
        if not ref.exists():
            with ref.open("xb") as f: f.write(xml)
    assert os.environ["K61_ETAPA"] in ("E","C")
    assert ref.read_bytes()==xml,(caz,tip,"martor E față de XML generat")


def test_ecran_alegere_inainte_de_generare(tmp_path):
    from playwright.sync_api import sync_playwright
    from frontend_test.e2e.conftest import sesiune
    from parcurs_17_5_K61 import deschide
    from probe_17_5_K61 import EXCLUDE, INCLUDE
    tid, _, uid = firma("Proba K61 Interfata SRL")
    out=Path(os.environ.get("K61_DOVEZI",tmp_path))/"interfata"
    out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get("K61_CHROMIUM") or None)
        try:
            page=browser.new_page(viewport={"width":1366,"height":768})
            page.set_default_timeout(12000)
            page.add_init_script(sesiune(os.environ["EMAIL_TEST"]))
            page.goto(os.environ["PROBA_BAZA"])
            deschide(page,"Proba K61 Interfata SRL")
            corp=page.locator(".fereastra-overlay:not(.fundal) .fereastra-corp")
            text=corp.inner_text()
            page.screenshot(path=str(out/"inainte.png"))
            for token in ("30.11.2026","S35.2","ANAF", "KL6","contabil",EXCLUDE,INCLUDE):
                assert token.casefold() in text.casefold(),token
            import re
            assert re.search(r"(?:0\s+zile\s+lucrătoare|zile\s+lucrătoare.{0,30}\b0\b)",text,re.I)
            assert re.search(r"sec[țţ]iun(?:ea|ii)\s+A",text,re.I) and re.search(r"(?:sec[țţ]iun(?:ea|ii)\s+|și\s+)B\b",text,re.I)
            assert corp.get_by_role("radio",name=EXCLUDE,exact=True).is_checked() is False
            assert corp.get_by_role("radio",name=INCLUDE,exact=True).is_checked() is False
            confirma=corp.get_by_role("button",name="Confirmă alegerea",exact=True)
            assert not confirma.is_enabled()
            corp.get_by_role("radio",name=INCLUDE,exact=True).check()
            assert confirma.is_enabled()
            assert "respinge" in corp.inner_text().lower()
            with page.expect_response(lambda r: "/declaratii/d112" in r.url and r.request.method=="POST"
                                      and "alegeri_cim_fara_zile" in (r.request.post_data or ""),timeout=30000) as trimitere:
                confirma.click()
            assert trimitere.value.ok, trimitere.value.status
            url,client=client_local(uid)
            feed=client.get(url+f"/tenants/{tid}/jurnal-actiuni",params={"document_tip":"d112_alegere"},timeout=30)
            assert feed.ok and "d112_include" in feed.text
            page.screenshot(path=str(out/"confirmat.png"))
        finally:
            browser.close()


def test_cim_cu_zi_lucratoare_ramasa_fara_intrebare():
    tid,_,uid=firma("Proba K61 Martor Zile SRL")
    url,c=client_local(uid)
    r=generare(c,url,tid,11)
    assert r.ok,r.text[:300]
    root=xml_real(r.json()["xml"],"D112",2026,11)
    oameni=root.findall("{*}asigurat")
    assert len(oameni)==5
    p,=[o for o in oameni if o.get("dataAng")=="27.11.2026"]
    assert int(p.find("{*}asiguratB1").get("B1_6"))==8
