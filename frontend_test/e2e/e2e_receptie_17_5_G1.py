"""Parcursuri de recepție pe date sintetice. Se rulează cu aplicația pe loopback."""
import os
import re
from contextlib import contextmanager, closing
from urllib.parse import urlsplit
import pytest
from playwright.sync_api import sync_playwright, expect
from frontend_test.e2e.conftest import Ecran, sesiune, firma_noua
from core import db
from core.mediu_test import verifica

@pytest.fixture(scope="module")
def chromium_g1():
    verifica(os.environ)
    assert urlsplit(os.environ["PROBA_BAZA"]).hostname in ("localhost","127.0.0.1","::1")
    db.init_pool()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get("G1_CHROMIUM"),
                             args=["--disable-background-networking"])
        yield b
        b.close()

@contextmanager
def ecran(chromium_g1, firma, email=None):
    if email is None:
        with db.get_conn() as c, c.cursor() as cur:
            cur.execute("SELECT email FROM public.users WHERE accounting_firm_id=48765 AND rol='admin_firma' AND activ ORDER BY id LIMIT 1")
            email=cur.fetchone()[0]
    with chromium_g1.new_context(viewport={"width":1366,"height":768},service_workers="block") as ctx:
        ctx.route("**/*", lambda r: r.continue_() if urlsplit(r.request.url).hostname in ("localhost","127.0.0.1","::1") else r.abort())
        ctx.add_init_script(sesiune(email))
        p=ctx.new_page()
        p.set_default_timeout(10000)
        e=Ecran(p,"G1")
        e.firma(firma)
        yield p

def operatie(p, cheie):
    p.locator("#fa-operatiuni").click()
    b=p.locator(f'button[data-op="{cheie}"]')
    b.wait_for(state="attached")
    if not b.is_visible():
        grup=b.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        p.locator(f'.rap-tab[data-grup="{grup}"]').click()
    b.click()
    p.locator("#op-trimite").wait_for()

def alege(p, cheie, valoare):
    s=p.locator("#op-"+cheie)
    if s.is_visible() and s.get_attribute("aria-hidden") != "true":
        s.select_option(valoare)
    else:
        s.locator("..").locator(f'button[role=radio][data-valoare="{valoare}"]').click()

def completeaza(p, **campuri):
    for k,v in campuri.items():
        camp=p.locator("#op-"+k)
        if camp.evaluate("e=>e.tagName")=="SELECT":
            alege(p,k,v)
        else:
            camp.fill(v)

def test_AC717_lista_goala_indica_achizitia(chromium_g1):
    with ecran(chromium_g1,"F3 Intracomunitar") as p:
        p.locator("#fa-mijloace").click()
        text=p.locator(".fereastra-overlay:not(.fundal)").get_by_text("Firma nu are mijloace fixe",exact=False).filter(visible=True).first.inner_text()
        assert "Facturi primite" in text,text

def test_AC717_registrul_cu_activ(chromium_g1):
    with ecran(chromium_g1,"F2 Profit") as p:
        p.locator("#fa-mijloace").click()
        expect(p.get_by_text("MF-001",exact=False).first).to_be_visible()

def test_AC717_refuzul_pentru_6000(chromium_g1):
    with ecran(chromium_g1,"F1 Comert") as p:
        operatie(p,"obiect_inv")
        alege(p,"operatie","achizitie")
        completeaza(p,data="2026-10-14",denumire="Dispozitiv sintetic",valoare="6000",cota="21",
                    furnizor_cui="40372003",furnizor_nume="Furnizor sintetic",numar="G1-OC-1")
        alege(p,"durata_sub_1_an","false")
        p.locator("#op-trimite").click()
        rez=p.locator("#op-mesaj")
        expect(rez).to_contain_text("mijloc fix")
        assert "Facturi primite" in rez.inner_text(),rez.inner_text()

def test_AC718_firma_neinregistrata(chromium_g1):
    with ecran(chromium_g1,"F5 SRL") as p:
        operatie(p,"taxare_inversa")
        bloc=p.locator("#op-refuz-fel")
        expect(bloc).to_contain_text("Firma nu e înregistrată")
        bloc.get_by_text("detalii",exact=False).first.click()
        expect(bloc).to_contain_text("Facturi primite")

def test_AC723_turism_sume_si_explicatie(chromium_g1):
    with ecran(chromium_g1,"F2 Profit") as p:
        operatie(p,"marja_turism")
        alege(p,"calitate_client","PJ")
        alege(p,"intermediar","false")
        alege(p,"optiune_normal","false")
        completeaza(p,data="2026-10-14",incasat="12100",cost_ue="6050",cost_non_ue="0",cota="21")
        p.locator("#op-trimite").click()
        rez=p.locator("#op-mesaj")
        expect(rez).to_contain_text("1.050,00")
        text=rez.inner_text()
        for suma in ("6.050,00","5.000,00","1.050,00"): assert suma in text,text
        assert "chiria" not in text.casefold(),text

def octombrie(p, antet, buton):
    for i in range(25):
        t=p.locator(antet).filter(has_text=re.compile(r"Luna \d+/\d{4}")).last
        text=t.inner_text()
        m=re.search(r"Luna (\d+)/(\d{4})",text)
        if (int(m[2]),int(m[1]))==(2026,10): return
        alt=buton.replace("prev","next") if (int(m[2]),int(m[1]))<(2026,10) else buton
        p.locator(alt).click()
        p.wait_for_function(
            "([sel,vechi])=>Array.from(document.querySelectorAll(sel)).filter(x=>x.offsetHeight).every(x=>!x.innerText.includes(vechi))",
            arg=[antet,m[0]])
    raise AssertionError("10/2026 lipsește din parcurs")

def test_AC727_etichete_si_fisa_D212(chromium_g1):
    with ecran(chromium_g1,"F4 PFA") as p:
        p.locator("#fa-rip").click()
        octombrie(p,".pf-intro","#r-prev")
        chirie=p.locator(".pf-frand").filter(has_text="Chirie birou octombrie").last
        text=chirie.inner_text()
        p.locator("#r-d212").click()
        for suma in ("70.700,00","12.150,00","7.070,00","5.148,00"):
            expect(p.locator(".fereastra:visible").last).to_contain_text(suma)
        assert all(t in text.casefold() for t in ("validată","cheltuială deductibilă","prin bancă")),text

@pytest.mark.parametrize("data,cote",[("2025-07-01",[19,9,5,0]),("2026-10-14",[21,11,0])])
def test_AC695_nir_cote_la_data_documentului(chromium_g1,data,cote):
    with ecran(chromium_g1,"F1 Comert") as p:
        p.locator("#fa-stocuri").click()
        if p.locator("[data-card=nir]").count() and not p.locator("#sn-toggle").is_visible():
            p.locator("[data-card=nir]").click()
        p.locator("#sn-toggle").click()
        p.locator("#sn-data").fill(data)
        p.locator("#sn-data").blur()
        s=p.locator("#nir-l0-cota_tva")
        expect(s.locator('option[value="0"]')).to_have_count(1,timeout=3500)
        valori=s.locator('option').evaluate_all("xs=>xs.map(x=>x.value).filter(x=>x!=='').map(Number)")
        assert sorted(valori)==sorted(cote),valori

def test_AC672_statul_are_emitere(chromium_g1):
    with ecran(chromium_g1,"F5 SRL") as p:
        p.locator("#fa-salariati").click()
        expect(p.locator("#sp-tabel")).to_be_visible()
        controale=p.locator(".fereastra:visible").last.get_by_role("button").all_inner_texts()
        assert any(re.search(r"emit(e|ere).*stat",t,re.I) for t in controale),controale

def test_AC688_statul_distinge_brutul_contractual(chromium_g1):
    with ecran(chromium_g1,"F5 SRL") as p:
        salarii=[]
        def citeste_stat(r):
            u=urlsplit(r.url)
            from urllib.parse import parse_qs
            q=parse_qs(u.query)
            if u.path.endswith("/stat-plata") and q.get("an")==["2026"] and q.get("luna")==["10"] and r.ok:
                salarii.extend(r.json()["stat"])
        p.on("response",citeste_stat)
        p.locator("#fa-salariati").click()
        expect(p.locator("#sp-tabel")).to_be_visible()
        octombrie(p,".rezumat-fix","#sp-prev")
        pagina=p.locator(".fereastra:visible").last
        expect(pagina).to_contain_text("4.815,34")
        expect(pagina).to_contain_text("885,00")
        if not re.search("brut contractual|brut de încadrare",pagina.inner_text(),re.I):
            buton=pagina.get_by_role("button",name=re.compile("compozi|detali|desfăș",re.I))
            if buton.count(): buton.first.click()
        assert re.search("brut contractual|brut de încadrare",pagina.inner_text(),re.I), "Lipsește brutul contractual în stat sau în detaliile sale."

        from core.pdf_util import bani
        martor=next(r for r in salarii if "Ionescu" in r["nume"])
        assert bani(martor["brut_contractual"]) in pagina.inner_text(), "Brutul contractual din serviciu lipsește din ecran"

def test_AC690_evidente_verificate_la_zero(chromium_g1):
    with closing(firma_noua()) as firme:
        f=next(firme)
        with ecran(chromium_g1,f["nume"],"patron@prisma-cont.test") as p:
            p.locator(".firme-scoatere button").first.click()
            zona=p.locator(".fereastra:visible").last
            expect(zona).to_contain_text(re.compile("document|eviden",re.I))
            randuri=zona.inner_text().splitlines()
            for categorie in ("artefact","declara","[eE].?[fF]actur","[eE].?[tT]ransport","stat.*plat"):
                assert any(re.search(categorie,r,re.I) and re.search(r"\b0\b",r) for r in randuri), (categorie,randuri)

def test_AC718_furnizor_neinregistrat_in_browser(chromium_g1, monkeypatch):
    """Înlocuiește doar răspunsul registrului TVA. POST-ul este executat de ruta aplicației."""
    from fastapi.testclient import TestClient
    from core import uc_tenants
    from main import app
    consultari=[]
    def neplatitor(cui, la_data):
        consultari.append((cui, la_data))
        return False
    monkeypatch.setattr(uc_tenants,"_platitor_tva_strict",neplatitor)
    with ecran(chromium_g1,"F2 Profit") as p, TestClient(app) as client:
        def pe_copie(route):
            req=route.request
            raspuns=client.post(urlsplit(req.url).path,json=req.post_data_json,
                                headers={"Authorization":req.header_value("authorization")})
            route.fulfill(status=raspuns.status_code,content_type="application/json",body=raspuns.content)
        p.route("**/achizitie-taxare-inversa",pe_copie)
        operatie(p,"taxare_inversa")
        # Lista lungă este prezentată în controlul de căutare; selectul sursă declanșează
        # aceleași evenimente de schimbare, iar refuzul este citit în mesajul vizibil.
        p.locator("#op-categorie").select_option("deseuri",force=True)
        completeaza(p,data="2026-10-14",furnizor_cui="14399840",
                    furnizor_nume="Furnizor sintetic",numar="G1-TI",valoare="1500",cont_destinatie="371",cota="21")
        p.locator("#op-trimite").click()
        rez=p.locator("#op-mesaj")
        expect(rez).to_contain_text(re.compile("TVA|furnizor",re.I))
        assert consultari==[("14399840", "2026-10-14")],consultari
        text=rez.inner_text().casefold()
        assert "furnizor" in text and "facturi primite" in text,text

def test_AC690_firma_cu_evidenta(chromium_g1):
    with ecran(chromium_g1,"F5 SRL") as p:
        p.locator(".firme-scoatere button").first.click()
        zona=p.locator(".fereastra:visible").last
        expect(zona).to_contain_text("4 note contabile")
        expect(zona).to_contain_text("1 artefact păstrat")
