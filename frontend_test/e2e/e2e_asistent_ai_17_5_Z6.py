"""17.5-Z6 · AC927, proba de ecran pe Postgres (copia de test, 8019): fereastra Cabinet › Asistenți are sus, vizibilă la 1366×768, secțiunea
«Asistent AI»; șeful creează asistentul AI (cont tehnic, cu codul lui, fără controale editabile printre oameni); fără o versiune aprobată a
acordului, motivul refuzului e pe ecran; cu versiunea de probă, acordul se acceptă pe firmă. Contul AI nu intră în aplicație pe nicio cale
publică și nu-și dezvăluie existența. Capacitatea îl arată separat de oameni. Datele create se șterg la capăt (copia rămâne cum era)."""
import pytest
import requests
from playwright.sync_api import expect

from conftest import BAZA, sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import home, window

SEF = "dovada.71507@sesiuneab.test"


def _cabinet():
    return sql("SELECT accounting_firm_id FROM public.users WHERE email = %s", (SEF,))[0][0]


def _sterge_ai():
    cab = _cabinet()
    ids = [r[0] for r in sql("SELECT id FROM public.users WHERE este_ai AND accounting_firm_id = %s", (cab,))]
    if not ids:
        return
    for q in ("DELETE FROM public.ai_lucrari WHERE actor_id = ANY(%s)", "DELETE FROM public.ai_actori_istoric WHERE user_id = ANY(%s)",
              "DELETE FROM public.ai_actori WHERE user_id = ANY(%s)", "DELETE FROM public.user_tenants WHERE user_id = ANY(%s)",
              "DELETE FROM public.users WHERE id = ANY(%s)"):
        sql(q, (ids,))
    sql("DELETE FROM public.ai_acorduri WHERE cabinet_id = %s", (cab,))


@pytest.fixture(autouse=True)
def curat():
    _sterge_ai()
    yield
    _sterge_ai()


def _asistenti(pg):
    home(pg)
    card = pg.locator("button.cab-card:has([data-cheie='asistenti'])")
    card.wait_for(state="attached")
    if not card.is_visible():
        pg.locator("#fg-sef button").click()
    card.click()
    w = window(pg)
    w.locator("#asi-adauga").wait_for()
    return w


def test_sectiunea_asistent_ai_e_sus_vizibila_si_seful_creeaza_asistentul(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _asistenti(pg)
        titlu = w.locator("#asi-ai-titlu")
        expect(titlu).to_have_text("Asistent AI")
        cutie = titlu.bounding_box()
        assert cutie and cutie["y"] >= 0 and cutie["y"] + cutie["height"] <= 768, cutie          # vizibilă fără derulare, la 1366×768
        assert cutie["y"] < w.locator("#asi-adauga").bounding_box()["y"]                         # sus, înaintea oamenilor
        w.locator("#asi-ai-creeaza").click()
        actor = w.locator("#asi-ai-actor")
        expect(actor).to_contain_text("asistent AI (OP-")
        expect(actor).to_contain_text("nu validează și nu depune")
        expect(w.locator("#asi-lista")).not_to_contain_text("asistent AI")                     # fără «Editează» printre oameni
        u = sql("SELECT este_ai, rol, poate_pregati, poate_valida, poate_depune, password_hash, email FROM public.users "
                "WHERE este_ai AND accounting_firm_id = %s", (_cabinet(),))
        assert len(u) == 1 and u[0][:6] == (True, "angajat", True, False, False, "!") and u[0][6].endswith("@asistent-ai.invalid"), u
        expect(w.locator("#asi-ai-creeaza")).to_have_count(0)                                   # un singur asistent AI pe cabinet


def test_acordul_motivul_fara_versiune_ori_acceptarea_pe_firma(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _asistenti(pg)
        w.locator("#asi-ai-creeaza").click()
        expect(w.locator("#asi-ai-actor")).to_be_visible()
        w.locator("#asi-ai-aloca").click()
        expect(w.locator("#asi-ai-eroare")).to_contain_text("Alege firma")                     # nimic ales din oficiu
        w.locator("#asi-ai-firma").select_option(index=1)
        w.locator("#asi-ai-aloca").click()
        expect(w.locator("#asi-ai .ds-tabel tbody tr")).to_have_count(1)
        motiv = w.locator("#asi-ai-motiv")
        if motiv.count():                                     # fără versiunea aprobată: refuzul explicit, pe ecran
            expect(motiv).to_contain_text("jurist")
            w.locator("[data-ai='acord']").click()
            expect(w.locator("#asi-ai-eroare")).to_contain_text("jurist")
            assert sql("SELECT count(*) FROM public.ai_acorduri WHERE cabinet_id = %s", (_cabinet(),))[0][0] == 0
        else:                                                 # versiunea de probă (mediul de test dovedit): acceptarea scrisă, cu textul
            w.locator("[data-ai='acord']").click()
            caseta = pg.locator("#caseta-atentie-activa")
            expect(caseta).to_contain_text("Acord de prelucrare, versiunea")
            caseta.locator("#ca-ok").click()
            expect(w.locator("#asi-ai .ds-tabel tbody tr")).to_contain_text("acceptat")
            r = sql("SELECT furnizor, versiune, acceptat_de IS NOT NULL, retras_la IS NULL FROM public.ai_acorduri WHERE cabinet_id = %s", (_cabinet(),))
            assert len(r) == 1 and r[0][2:] == (True, True), r


def test_contul_ai_nu_intra_pe_nicio_cale_publica_si_nu_se_dezvaluie(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        w = _asistenti(pg)
        w.locator("#asi-ai-creeaza").click()
        expect(w.locator("#asi-ai-actor")).to_be_visible()
    email = sql("SELECT email FROM public.users WHERE este_ai AND accounting_firm_id = %s", (_cabinet(),))[0][0]
    ai = requests.post(BAZA + "/auth/login", json={"email": email, "parola": "!"}, timeout=30)
    necunoscut = requests.post(BAZA + "/auth/login", json={"email": "nimeni-z6@exemplu-necunoscut.test", "parola": "!"}, timeout=30)
    assert ai.status_code == necunoscut.status_code and ai.status_code >= 400 and ai.json() == necunoscut.json(), (ai.text, necunoscut.text)
    m_ai = requests.post(BAZA + "/public/magic-link", json={"email": email}, timeout=30)
    m_nec = requests.post(BAZA + "/public/magic-link", json={"email": "nimeni-z6@exemplu-necunoscut.test"}, timeout=30)
    assert (m_ai.status_code, m_ai.json()) == (m_nec.status_code, m_nec.json())
    r_ai = requests.post(BAZA + "/public/reset-parola/cere", json={"email": email}, timeout=30)
    assert r_ai.json() == requests.post(BAZA + "/public/reset-parola/cere", json={"email": "nimeni-z6@exemplu-necunoscut.test"}, timeout=30).json()
    uid = sql("SELECT id FROM public.users WHERE email = %s", (email,))[0][0]
    assert sql("SELECT count(*) FROM public.tokene_activare WHERE user_id = %s", (uid,))[0][0] == 0
    assert sql("SELECT count(*) FROM public.reset_parola_token WHERE user_id = %s", (uid,))[0][0] == 0


def test_capacitatea_arata_asistentul_ai_separat_de_oameni(browser):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _asistenti(pg)
        w.locator("#asi-ai-creeaza").click()
        expect(w.locator("#asi-ai-actor")).to_be_visible()
        home(pg)
        card = pg.locator("button.cab-card:has([data-cheie='capacitate'])")
        card.wait_for(state="attached")
        if not card.is_visible():
            pg.locator("#fg-sef button").click()
        card.click()
        linie = window(pg).locator("#cap-asistent-ai")
        expect(linie).to_contain_text("asistent AI (OP-")
        expect(linie).to_contain_text("Nu intră în încărcarea oamenilor")
