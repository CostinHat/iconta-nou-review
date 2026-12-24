"""Parcursuri A5 pe aplicația pornită cu baza sintetică, la adresa de test."""
import os
import re
from contextlib import contextmanager
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from playwright.sync_api import sync_playwright
from frontend_test.e2e.conftest import Ecran, sesiune
from core import db
from core.mediu_test import verifica


@pytest.fixture(scope="module")
def navigator():
    verifica(os.environ)
    assert urlsplit(os.environ["PROBA_BAZA"]).hostname in ("localhost","127.0.0.1","::1")
    db.init_pool()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("A5_CHROMIUM"))
        yield browser
        browser.close()


def utilizator(admin):
    with db.get_conn() as conn, conn.cursor() as cur:
        if admin:
            cur.execute("SELECT email FROM public.users WHERE rol='superadmin' AND activ ORDER BY id LIMIT 1")
        else:
            cur.execute("SELECT email FROM public.users WHERE accounting_firm_id=48765 AND rol='admin_firma' AND activ ORDER BY id LIMIT 1")
        row = cur.fetchone()
    assert row, "Lipsește utilizatorul sintetic din snapshotul calificat"
    return row[0]


@contextmanager
def ecran(browser, admin=False):
    with browser.new_context(viewport={"width":1366,"height":768}) as ctx:
        ctx.add_init_script(sesiune(utilizator(admin)))
        page = ctx.new_page()
        page.set_default_timeout(12000)
        yield Ecran(page, "A5")


def cauta(e, firma, termen):
    e.firma(firma)
    camp = e.pg.locator("input.cautare-camp:visible").last
    camp.fill(termen)
    zona = e.pg.locator(".cautare-rez:visible").last
    zona.locator(".cautare-item, .cautare-mesaj").first.wait_for()
    return zona.locator("button")


@pytest.mark.parametrize("termen,destinatie", [("e-Transport","transport"),("producție în curs","producție"),("Generează adeverința salariatului","adeverin")])
def test_AC431_cautare_deschide_actiunea(navigator, termen, destinatie):
    with ecran(navigator) as e:
        opt = cauta(e, "F1 Comert", termen)
        assert opt.count(), termen
        opt.first.click()
        f = e.pg.locator(".fereastra:visible").last
        e.pg.wait_for_timeout(650)
        nume = f.get_attribute("aria-label") or ""
        antet = f.locator("h1,h2,.fereastra-titlu").all_text_contents()
        assert destinatie in " ".join([nume,*antet]).casefold(), [nume,antet]


@pytest.mark.parametrize("termen", ["MT940","rețetar","bare","monitor fiscal","fluturași"])
def test_AC453_rezultat_si_fluturas(navigator, termen):
    # [17.5-T] actualizat la AC453 (17.5-Z4; monitorul fiscal F060 e al administratorului platformei, /admin/alerte-fiscale): utilizatorul
    # cabinetului nu primește rezultat pentru «monitor fiscal»; celelalte căutări (MT940, rețetar, bare, fluturași) își păstrează destinația
    with ecran(navigator) as e:
        opt = cauta(e, "F1 Comert", termen)
        if termen == "monitor fiscal":
            assert not opt.count(), (termen, opt.all_text_contents())
            return
        assert opt.count(), termen
        if termen == "fluturași":
            opt.first.click()
            e.pg.wait_for_timeout(650)
            f = e.pg.locator(".fereastra:visible").last
            texte = [f.get_attribute("aria-label") or "", *f.locator("h1,h2,.fereastra-titlu").all_text_contents()]
            assert "flutura" in " ".join(texte).casefold(), texte


def test_AC639_calculatorul_din_firma(navigator):
    # [17.5-T] stabilizat: AC639 (17.5-Z4) — după clic, fereastra activă își încarcă formularul calculatorului (lista codurilor CM vine de la
    # server); proba așteaptă formularul specific (#ccm-form) în fereastra activă, deschis din Salariați dacă e nevoie, fără pauză fixă
    with ecran(navigator) as e:
        opt = cauta(e, "F5", "calculator concediu medical")
        assert opt.count(), "Lipsește intrarea în calculatorul CM din F5"
        opt.first.click()
        f = e.pg.locator(".fereastra-overlay:not(.fundal)").last
        e.pg.wait_for_function("""() => Boolean(document.querySelector(".fereastra-overlay:not(.fundal) #ccm-form")?.getClientRects().length) ||
            Boolean(document.querySelector(".fereastra-overlay:not(.fundal) #sp-calculator-cm")?.getClientRects().length)""")
        if not f.locator("#ccm-form").count():
            f.locator("#sp-calculator-cm:visible").click()
        f.locator("#ccm-form").wait_for(state="visible")
        assert f.get_by_role("button", name=re.compile("calculeaz", re.I)).count(), f.inner_text()[:350]


def test_AC732_istoric_limita_este_vizibila(navigator):
    with ecran(navigator) as e:
        e.firma("F1 Comert")
        pg = e.pg
        pg.locator("#fa-facturi").click()
        pg.locator("#fac-istoric").click()
        btn = pg.locator("#fac-winmentor-luna")
        btn.wait_for(state="visible")
        f = pg.locator(".fereastra:visible").last
        text = f.inner_text()
        # Avertismentul poate fi permanent sau poate preceda explicit exportul.
        if not re.search(r"704|numai servicii|doar servicii",text,re.I) and btn.is_enabled():
            with _fara_descarcare(pg) as lansari:
                btn.click()
                pg.wait_for_timeout(300)
                text = f.inner_text()
                assert not lansari, "Export pornit înainte de avertisment pe F1 cu marfă"
        assert re.search(r"704|numai servicii|doar servicii|stoc.{0,30}(?:indisponibil|nesuportat)", text, re.I), text[-800:]


@contextmanager
def _fara_descarcare(pg):
    lansari = []
    def observa(route):
        lansari.append(route.request.url)
        route.fulfill(status=409,json={"detail":"probă A5"})
    pg.route("**/export-winmentor*", observa)
    try:
        yield lansari
    finally:
        pg.unroute("**/export-winmentor*", observa)


def test_AC733_offline_la_radacina(navigator):
    with ecran(navigator, admin=True) as e:
        e.acasa()
        pg = e.pg
        pg.evaluate("async()=>{await navigator.serviceWorker.getRegistrations()}")
        pg.reload(wait_until="load")
        pg.wait_for_timeout(500)
        scope = pg.evaluate("async()=> (await navigator.serviceWorker.getRegistration('/'))?.scope || null")
        assert scope and urlsplit(scope).path == "/", scope
        pg.context.set_offline(True)
        try:
            pg.goto(os.environ["PROBA_BAZA"] + "/", wait_until="domcontentloaded")
            assert re.search(r"offline|conexiune|internet", pg.locator("body").inner_text(), re.I)
        finally:
            pg.context.set_offline(False)


def test_AC733_manifest_si_pictograme(navigator):
    with ecran(navigator, admin=True) as e:
        e.acasa()
        stare = e.pg.evaluate("""async()=>{const m=await fetch('/static/manifest.json');const data=await m.json();
          return [m.status, await Promise.all(data.icons.map(async i=>[i.sizes,(await fetch(new URL(i.src,m.url))).status]))]}""")
        assert stare[0] == 200 and {tuple(x) for x in stare[1]} >= {("192x192",200),("512x512",200)}


@pytest.mark.parametrize("variante", [2,3],ids=["numar-cu-si-fara-punct","inclusiv-titlu-fara-numar"])
def test_AC739_titluri_aceeasi_propunere(navigator,variante):
    from core import monitor_fiscal
    tag = uuid4().hex[:8]
    numar = 81000 + int(tag[:4],16) % 18000
    punctat = f"{numar:,}".replace(",",".")
    litere = tag.translate(str.maketrans("0123456789","ghijklmnop"))
    titluri = [f"Ordin ANAF nr. {numar}/2026",f"ORDIN nr. {punctat} din 20 octombrie 2026",f"Procedură privind stabilirea din oficiu a CAS și CASS · anexa {litere}"]
    rezumat = f"Anexa la Ordinul ANAF nr. {numar}/2026. Martor {tag}"
    with db.get_conn() as conn:
        for i, titlu in enumerate(titluri[:variante]):
            monitor_fiscal.salveaza(conn, ("anaf_alerta","portal_anaf","anaf_alerta")[i],
                [dict(titlu=titlu,rezumat=rezumat,directie="creste",declaratii_atinse=["D212"],data_publicarii="2026-11-02" if i else None)],
                f"https://example.invalid/sursa-{i}/{numar}")
        martor = "act distinct " + uuid4().hex[:10]
        monitor_fiscal.salveaza(conn,"portal_anaf",[dict(titlu=f"Ordin ANAF nr. {numar}/2025",rezumat=martor,directie="creste",declaratii_atinse=["D212"])],f"https://example.invalid/alt-an/{numar}")
    with ecran(navigator, admin=True) as e:
        e.acasa()
        e.pg.locator("button:has([data-cheie='anunturi'])").click()
        zona = e.pg.locator("#an-propuneri [data-alerta]")
        zona.filter(has_text=martor).first.wait_for()
        assert zona.filter(has_text=martor).count()==1
        prop = zona.filter(has_text=tag)
        prop.first.wait_for()
        assert prop.count() == 1, prop.all_text_contents()
        assert "02.11.2026" in prop.inner_text()


@pytest.mark.parametrize("lipsa", [False,True],ids=["complet","partial"])
def test_AC750_totalul_consolidat(navigator, lipsa):
    from core import uc_cabinet as cabinet
    from unittest.mock import patch
    original = cabinet.documente_api.balanta
    def balanta(conn, schema, *args):
        if lipsa and schema=="tenant_9049":
            raise ValueError("balanță F1 indisponibilă în proba sintetică")
        return original(conn,schema,*args)
    with patch.object(cabinet.documente_api,"balanta",balanta):
        date = cabinet.cabinet_consolidare(2026,12,dict(rol="admin_firma",firm=48765))
    fara = [r for r in date["firme"] if not r["kpi"]]
    assert len(fara) == int(lipsa), fara
    with ecran(navigator) as e:
        pg=e.pg
        pg.route("**/cabinet/consolidare*", lambda r:r.fulfill(json=date))
        e.acasa()
        pg.locator("button:has([data-cheie='consolidare'])").click()
        f=pg.locator(".fereastra:visible").last
        f.get_by_text("F1 Comert Stoc SRL",exact=True).first.wait_for()
        text=f.inner_text()
        if lipsa:
            assert re.search(r"parțial|incomplet|indisponibil|lips",text,re.I), text[-950:]
            assert fara[0]["nume"] in text
        else:
            assert "Total" in text and "15.799,30" in text, text[-950:]


@pytest.mark.parametrize("email,asteptat", [("",False),("fara-at",False),("a5@example.invalid",True)])
def test_AC751_activare_la_email_valid(navigator, email, asteptat):
    with ecran(navigator, admin=True) as e:
        e.acasa()
        pg = e.pg
        pg.locator("button:has([data-cheie='invitatii'])").click()
        pg.locator("[data-selectie=inv]").click()
        pg.locator("#inv-email").fill(email)
        btn = pg.locator("#inv-trimite")
        activ = btn.is_enabled() and btn.get_attribute("aria-disabled")!="true"
        assert activ == asteptat, (email,activ)


def test_AC751_invalida_dupa_editarea_adresei(navigator):
    with ecran(navigator, admin=True) as e:
        e.acasa()
        pg = e.pg
        pg.locator("button:has([data-cheie='invitatii'])").click()
        pg.locator("[data-selectie=inv]").click()
        field,btn=pg.locator("#inv-email"),pg.locator("#inv-trimite")
        field.fill("a5@example.invalid")
        assert btn.is_enabled()
        field.fill("")
        assert not btn.is_enabled() or btn.get_attribute("aria-disabled")=="true"
