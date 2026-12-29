"""17.5-Z28 · proba de ecran pe Postgres (copia de test, 8019).
P8 (AC1057): la un cabinet existent fără acord, șeful e oprit de fereastra «Acord de prelucrare a datelor» (serverul refuză datele firmelor cu
DPA_NEACCEPTAT; exportul, Termenii și suportul rămân deschise), asistentul lucrează mai departe; după acceptare (funcția, declarația) cererile
trec, PDF-ul se descarcă, iar dovada are versiunea, persoana și amprentele. La un cabinet nou nici asistentul nu lucrează înainte de acceptare.
P15 (constatările retestului 17.5-Z6): formatul sumelor, plafonul fără valoare și butoanele principale pe formular gol.
Datele schimbate se pun la loc la capăt (copia rămâne cum era)."""
import hashlib
import json

import pytest
import requests
from playwright.sync_api import expect

from conftest import BAZA, sql, _db
from e2e_meniuri_17_5_CAT import sesiune_izolata


def _cabinet_proba():
    """Un cabinet al copiei cu șef și asistent activi (nu cabinetul de test al asistentului AI din 17.5-Z6)."""
    r = sql("""SELECT f.id, s.email, a.email FROM public.accounting_firms f
               JOIN public.users s ON s.accounting_firm_id = f.id AND s.rol = 'admin_firma' AND s.activ
               JOIN public.users a ON a.accounting_firm_id = f.id AND a.rol = 'angajat' AND a.activ AND NOT a.este_ai
               WHERE f.dpa_cerut IS NOT NULL AND f.id <> 48765 ORDER BY f.id LIMIT 1""")
    assert r, "copia nu are un cabinet cu șef și asistent"
    return r[0]


def _token(email):
    from core import auth_api
    db = _db()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM public.users WHERE email = %s", (email,))
            uid = cur.fetchone()[0]
        s = auth_api.sesiune_pentru_user(conn, uid)
        conn.rollback()
    return s["token"]


def _get(email, cale):
    return requests.get(BAZA + cale, headers={"Authorization": "Bearer " + _token(email)}, timeout=60)


@pytest.fixture
def cabinet_fara_acord():
    cab, sef, asistent = _cabinet_proba()
    salvat = sql("SELECT id, user_id, persoana, email, functie, versiune, model_sha256, pdf, pdf_sha256, acceptat_la FROM public.dpa_acceptari "
                 "WHERE cabinet_id = %s", (cab,))
    regim = sql("SELECT dpa_cerut FROM public.accounting_firms WHERE id = %s", (cab,))[0][0]
    sql("DELETE FROM public.dpa_acceptari WHERE cabinet_id = %s", (cab,))
    yield cab, sef, asistent
    sql("DELETE FROM public.dpa_acceptari WHERE cabinet_id = %s", (cab,))
    for r in salvat:
        sql("INSERT INTO public.dpa_acceptari (id, cabinet_id, user_id, persoana, email, functie, versiune, model_sha256, pdf, pdf_sha256, acceptat_la) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", (r[0], cab) + tuple(r[1:]))
    sql("UPDATE public.accounting_firms SET dpa_cerut = %s WHERE id = %s", (regim, cab))


def test_p8_seful_cabinetului_existent_accepta_acordul_inainte_de_lucru(browser, cabinet_fara_acord):
    cab, sef, asistent = cabinet_fara_acord
    r = _get(sef, "/tenants")
    assert r.status_code == 403 and r.json().get("cod") == "DPA_NEACCEPTAT", (r.status_code, r.text[:200])
    assert _get(asistent, "/tenants").status_code == 200                       # cabinet existent: asistentul lucrează mai departe
    assert _get(sef, "/public/termeni").status_code == 200 and _get(sef, "/cabinet/dpa").json()["acceptat"] is False
    with sesiune_izolata(browser, sef, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        pg.goto(BAZA + "/", wait_until="domcontentloaded")
        fer = pg.locator("#dpa-acord")
        expect(fer).to_be_visible()
        expect(fer.locator("#dpa-titlu")).to_have_text("Acord de prelucrare a datelor")
        expect(fer.locator("#dpa-text")).to_contain_text("1. Părțile")
        expect(fer.locator("#dpa-text")).to_contain_text("reprezentat de")
        expect(fer.locator("a[href='/public/termeni']")).to_be_visible()
        expect(fer.locator("#dpa-export")).to_be_visible()
        fer.locator("#dpa-accepta").click()
        expect(fer.locator("#dpa-mesaj")).to_contain_text("funcția ta")
        fer.locator("#dpa-functie").fill("administrator")
        fer.locator("#dpa-accepta").click()
        expect(fer.locator("#dpa-mesaj")).to_contain_text("Bifează declarația")
        assert sql("SELECT count(*) FROM public.dpa_acceptari WHERE cabinet_id = %s", (cab,))[0][0] == 0
        fer.locator("#dpa-declar").check()
        fer.locator("#dpa-accepta").click()
        expect(fer.locator(".fereastra-corp")).to_contain_text("a fost acceptat la")
        with pg.expect_download() as d:
            fer.locator("#dpa-pdf").click()
        pdf = open(d.value.path(), "rb").read()
        fer.locator("#dpa-continua").click()
        expect(pg.locator("#dpa-acord")).to_have_count(0)
    rand = sql("SELECT versiune, persoana, functie, pdf_sha256, model_sha256, acceptat_la FROM public.dpa_acceptari WHERE cabinet_id = %s", (cab,))
    assert len(rand) == 1 and rand[0][0] == "1.0" and rand[0][2] == "administrator" and rand[0][1]
    assert pdf.startswith(b"%PDF") and hashlib.sha256(pdf).hexdigest() == rand[0][3] and len(rand[0][4]) == 64
    assert _get(sef, "/tenants").status_code == 200
    stare = _get(sef, "/cabinet/dpa").json()
    assert stare["acceptat"] and stare["acceptare"]["pdf_sha256"] == rand[0][3]
    # reîncercarea (a doua sesiune, același text) nu creează o a doua acceptare
    p = requests.post(BAZA + "/cabinet/dpa/accepta", headers={"Authorization": "Bearer " + _token(sef)}, timeout=60,
                      json={"versiune": "1.0", "model_sha256": rand[0][4], "functie": "administrator", "declar": True})
    assert p.status_code == 200 and p.json()["deja"] is True
    assert sql("SELECT count(*) FROM public.dpa_acceptari WHERE cabinet_id = %s", (cab,))[0][0] == 1


def test_p8_versiunea_schimbata_si_asistentul_nu_accepta(cabinet_fara_acord):
    cab, sef, asistent = cabinet_fara_acord
    s = _get(sef, "/cabinet/dpa").json()
    sha = s["de_acceptat"]["model_sha256"]
    h = {"Authorization": "Bearer " + _token(sef)}
    r = requests.post(BAZA + "/cabinet/dpa/accepta", headers=h, json={"versiune": "1.1", "model_sha256": sha, "functie": "admin", "declar": True}, timeout=60)
    assert r.status_code == 409, r.text[:200]
    r = requests.post(BAZA + "/cabinet/dpa/accepta", headers=h, json={"versiune": "1.0", "model_sha256": "0" * 64, "functie": "admin", "declar": True}, timeout=60)
    assert r.status_code == 409, r.text[:200]
    r = requests.post(BAZA + "/cabinet/dpa/accepta", headers={"Authorization": "Bearer " + _token(asistent)}, timeout=60,
                      json={"versiune": "1.0", "model_sha256": sha, "functie": "asistent", "declar": True})
    assert r.status_code == 403
    assert sql("SELECT count(*) FROM public.dpa_acceptari WHERE cabinet_id = %s", (cab,))[0][0] == 0


def test_p8_la_cabinetul_nou_toata_echipa_asteapta_acceptarea(browser, cabinet_fara_acord):
    cab, sef, asistent = cabinet_fara_acord
    sql("UPDATE public.accounting_firms SET dpa_cerut = 'nou' WHERE id = %s", (cab,))
    r = _get(asistent, "/tenants")
    assert r.status_code == 403 and "Șeful cabinetului nu a acceptat încă" in r.json()["detail"]
    with sesiune_izolata(browser, asistent, 1366, 768) as c, c.new_page() as pg:
        pg.goto(BAZA + "/", wait_until="domcontentloaded")
        fer = pg.locator("#dpa-acord")
        expect(fer).to_be_visible(timeout=20000)
        expect(fer).to_contain_text("Șeful cabinetului nu a acceptat încă")
        expect(fer.locator("#dpa-accepta")).to_have_attribute("aria-disabled", "true")      # vizibil, inactiv, cu motivul


# ---------------------------------------------------------------- P15 (retestul 17.5-Z6): secțiunea «Asistent AI» din Asistenți, 603×590
from e2e_asistent_ai_17_5_Z6 import SEF as SEF_AI, _asistenti, _sterge_ai   # noqa: E402

_MASOARA_TABEL = """() => {
  const t = document.querySelector('#asi-ai .ds-tabel'); if (!t) return null;
  const cutie = t.closest('.ds-tabel-cutie'); const cs = getComputedStyle(cutie);
  const vw = innerWidth;
  const th = [...t.querySelectorAll('thead th')].map((e) => { const r = e.getBoundingClientRect(); return [e.textContent.trim(), Math.round(r.left), Math.round(r.width)]; });
  const cr = cutie.getBoundingClientRect();
  return {th, cutie: [Math.round(cr.left), Math.round(cr.width), cutie.scrollWidth, cutie.clientWidth, cs.overflowX], vw,
          celule: [...t.querySelectorAll('tbody tr:first-child td')].map((e) => e.textContent.trim())};
}"""


@pytest.fixture
def asistent_ai_curat():
    _sterge_ai()
    yield
    _sterge_ai()


def test_p15_asistent_ai_la_603_coloanele_formatul_si_mesajele(browser, asistent_ai_curat):
    with sesiune_izolata(browser, SEF_AI, 603, 590) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        w = _asistenti(pg)
        w.locator("#asi-ai-creeaza").click()
        expect(w.locator("#asi-ai-actor")).to_be_visible()
        # P15.6: eroarea de sub «Alocă firma» se vede fără derulare manuală
        w.locator("#asi-ai-aloca").click()
        er = w.locator(".refuz-salvare").filter(has_text="Alege firma")     # refuzul stă o dată, în caseta de lângă buton (api.js refuzSalvare)
        expect(er).to_be_visible()
        b = er.bounding_box()
        assert b and b["y"] >= 0 and b["y"] + b["height"] <= 590, b
        w.locator("#asi-ai-firma").select_option(index=1)
        w.locator("#asi-ai-aloca").click()
        expect(w.locator("#asi-ai .ds-tabel tbody tr")).to_have_count(1)
        m = pg.evaluate(_MASOARA_TABEL)
        print("MASURA P15.1", json.dumps(m, ensure_ascii=False))
        # P15.1: fiecare coloană are lățime și se vede ori se ajunge la ea (derulare orizontală în cutia tabelului)
        assert all(x[2] > 20 for x in m["th"]), m
        st, lat, sw, cw, ov = m["cutie"]
        assert all(x[1] + x[2] <= st + lat + 1 for x in m["th"]) or (sw > cw and ov in ("auto", "scroll")), m
        # P15.5: sumele în formatul românesc
        assert any(x.endswith(" lei") and "," in x and "." not in x.split(" ")[0] for x in m["celule"]), m["celule"]
        # P15.2: «Acceptă acordul» cât textul nu e aprobat: inactiv, cu motivul lângă el
        acord = w.locator("[data-ai='acord']")
        if w.locator("#asi-ai-motiv").count():
            assert acord.get_attribute("aria-disabled") == "true" or acord.is_disabled()
            assert (acord.get_attribute("data-motiv-inactiv") or acord.get_attribute("title") or "").strip()
        # P15.3 / P15.4: plafonul gol spune ce lipsește, o singură dată
        meniu = w.locator("#asi-ai .ds-tabel tbody tr").first
        plafon = meniu.locator("[data-ai='plafon']")
        if not plafon.first.is_visible():
            meniu.locator("details > summary").first.click()            # meniul «Acțiuni» al rândului (meniuActiuni)
        plafon.first.click()
        f = pg.locator(".fereastra").last
        f.locator("#asi-ai-plafon-salveaza").click()
        expect(f).to_contain_text("Scrie plafonul în lei")
        text = f.inner_text()
        assert text.count("Scrie plafonul în lei") == 1, text
        assert "fără să spună motivul" not in text


# ---------------------------------------------------------------- P15.12 / P15.13: formularele din căutare (Ctrl+K), 1366×768 și 603×590
from e2e_meniuri_17_5_CAT import alege_din_cautare, operatiuni   # noqa: E402
from e2e_pilot_17_5_F157 import F1, F5, firm, window   # noqa: E402

_INACTIV = """(id) => { const b = document.querySelector('.fereastra-overlay:not(.fundal) .fj-principal');
  const bara = b && b.closest('.fereastra-jos, .bara-jos, [class*="fj-"]');
  return b ? {text: b.textContent.trim(), inactiv: !!(b.disabled || b.dataset.cadruInactiv || b.getAttribute('aria-disabled') === 'true'),
              motiv: (document.querySelector('.fereastra-overlay:not(.fundal) #fj-motiv-text') || {}).textContent || ''} : null; }"""


@pytest.mark.parametrize("firma,titlu,unde", [
    (F1, "Transfer între locații", "Stocuri"), (F1, "Reclasificare tip produs", "Stocuri"), (F5, "Chei REGES", "Fereastra firmei › Stat de plată"),
    (F1, "Decontări asociați (455/457)", None)])
def test_p15_12_butonul_principal_pe_formularul_gol_e_inactiv_cu_motivul(browser, firma, titlu, unde):
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test", 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        firm(pg, firma)
        intrare = next((o for o in operatiuni() if o["titlu"] == titlu), {"titlu": titlu})
        alege_din_cautare(pg, intrare, titlu, unde)
        pg.wait_for_timeout(1500)
        st = pg.evaluate(_INACTIV)
        print("MASURA P15.12", titlu, json.dumps(st, ensure_ascii=False))
        assert st and st["inactiv"] and st["motiv"].startswith("Completează"), st


def test_p15_13_explicatiile_de_sub_camp_se_citesc_intregi(browser):
    for lat, inalt in ((1366, 768), (603, 590)):
        with sesiune_izolata(browser, "dovada.71507@sesiuneab.test", lat, inalt) as c, c.new_page() as pg:
            pg.set_default_timeout(20000)
            firm(pg, F1)
            intrare = next(o for o in operatiuni() if o["cheie"] == "taxare_inversa")
            alege_din_cautare(pg, intrare, intrare["titlu"])
            pg.wait_for_timeout(1200)
            taiate = pg.evaluate("""() => [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .camp-ajutor')].filter((e) => e.offsetParent)
                .filter((e) => e.scrollWidth > e.clientWidth + 1 || getComputedStyle(e).textOverflow === 'ellipsis' && getComputedStyle(e).whiteSpace === 'nowrap')
                .map((e) => e.textContent.trim().slice(0, 60))""")
            assert taiate == [], (lat, taiate)


# ---------------------------------------------------------------- P15.9 (emitere fără cantitate) și P15.10 (D100, veniturile dinaintea preluării)
from conftest import alege_tipul, alege_perioada   # noqa: E402
from e2e_pilot_17_5_F157 import TOP   # noqa: E402


def test_p15_9_linia_fara_cantitate_tine_emiterea_inactiva_cu_motivul(browser):
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test", 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(25000)
        firm(pg, F1, "facturi")
        window(pg).locator("#fac-emite").click()
        pg.wait_for_selector(TOP + " #em-l0-descriere")
        pg.locator(TOP + " #em-l0-descriere").fill("Consultanță")
        pg.locator(TOP + " #em-l0-pret_unitar").fill("100")
        assert pg.locator(TOP + " #em-l0-cantitate").input_value() == ""     # cantitatea nescrisă (linia nouă)
        b = pg.locator(TOP + " #em-emite")
        expect(b).to_have_attribute("aria-disabled", "true")
        assert "cantitatea la linia 1" in (b.get_attribute("data-motiv-inactiv") or ""), b.get_attribute("data-motiv-inactiv")
        pg.locator(TOP + " #em-l0-cantitate").fill("2")
        pg.wait_for_timeout(500)
        assert "cantitatea la linia 1" not in (b.get_attribute("data-motiv-inactiv") or "")


def test_p15_10_d100_veniturile_vechi_butonul_inactiv_pe_campurile_goale(browser):
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test", 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(25000)
        firm(pg, F1, "declaratii")
        window(pg).locator("#dec-tip").wait_for(state="attached", timeout=30000)
        alege_tipul(pg, "d100", zona=TOP + " ")
        alege_perioada(pg, 2026, None, 3, zona=TOP + " ")
        window(pg).locator("#dec-continua").click()
        expect(window(pg).locator("#dec-d100-vechi")).to_be_visible()
        pg.wait_for_timeout(800)
        st = pg.evaluate(_INACTIV)
        assert st and st["inactiv"] and st["motiv"].startswith("Completează"), st
        window(pg).locator("#d100v-7").fill("1000")
        window(pg).locator("#d100v-document").fill("balanța lunii iulie, programul vechi")
        pg.wait_for_timeout(600)
        st = pg.evaluate(_INACTIV)
        assert st and not st["inactiv"], st


def test_p15_11_motivul_blocajului_se_vede_langa_de_depus(browser):
    """D406 pe 10/2026 la F1 (17 facturi fără notă validată): «Pune în „De depus”» e inactiv, iar caseta motivului stă sub marginea ecranului la
    1366×768; motivul (prima propoziție) se vede în bara de jos, lângă buton."""
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test", 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(30000)
        firm(pg, F1, "declaratii")
        window(pg).locator("#dec-tip").wait_for(state="attached", timeout=30000)
        alege_tipul(pg, "d406", zona=TOP + " ")
        alege_perioada(pg, 2026, 10, zona=TOP + " ")
        window(pg).locator("#dec-continua").click()
        pg.wait_for_function("() => [...document.querySelectorAll('.fereastra')].pop().innerText.includes('Pasul 2 din 3')", timeout=120000)
        b = window(pg).locator("#dec-trimite")
        expect(b).to_be_disabled()
        caseta = window(pg).locator("#dec-blocaj")
        prima = caseta.inner_text().strip().split(". ")[0]
        motiv = window(pg).locator("#fj-motiv-text")
        expect(motiv).to_be_visible()
        r = motiv.bounding_box()
        assert r and r["y"] + r["height"] <= 768, r
        assert motiv.inner_text().startswith(prima[:40]), (motiv.inner_text(), prima)
