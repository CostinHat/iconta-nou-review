"""17.5-K1 · Panou Admin › Raportări: b.15 (AC514), b.16 (AC515), b.17 (AC516), b.18 (AC517), b.25 (AC524), b.30 (AC529).

Firele martor se scriu aici, cu o etichetă unică a rulării, pe cabinete sintetice; WhatsApp și asistentul AI sunt simulate (directoarele puse de
scripts/e2e_poarta.py). Modulul rulează în afara plasei, cu restaurare.
"""
import json
import os
import re
import time
import uuid

import pytest
from playwright.sync_api import expect
from conftest import ai_pregateste, sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import home, window
from e2e_pilot_17_5_V import verdict_real

ADMIN = "admin@prisma-cont.test"
R12 = [(603, 590), (1366, 768), (2133, 1111)]


def _cabinet(nume, de_test=False):
    cab = sql("INSERT INTO public.accounting_firms (nume, de_test) VALUES (%s, %s) RETURNING id", (nume, de_test))[0][0]
    email = "k1-%s@invalid.test" % uuid.uuid4().hex[:10]
    uid = sql("INSERT INTO public.users (email, password_hash, nume, prenume, rol, accounting_firm_id, activ) VALUES (%s, 'x', 'Proba', 'K1', "
              "'admin_firma', %s, true) RETURNING id", (email, cab))[0][0]
    return cab, uid, email


def _fir(autor, cabinet, subiect, mesaje, decizie=None, pentru_admin=False):
    """mesaje = [(rol, minute în urmă)] — momentele în trecut, distincte."""
    rid = sql("INSERT INTO public.raportari (autor_id, cabinet_id, subiect, tip, triaj_decizie, pentru_admin, ultim_mesaj_la) "
              "VALUES (%s, %s, %s, 'sesizare', %s, %s, now()) RETURNING id", (autor, cabinet, subiect, decizie, pentru_admin))[0][0]
    for rol, minute in mesaje:
        sql("INSERT INTO public.raportari_mesaje (raportare_id, autor_id, rol_autor, text, creat_la) VALUES (%s, %s, %s, %s, now() - %s * interval '1 minute')",
            (rid, autor if rol == "utilizator" else None, rol, "Mesaj %s în firul %s" % (rol, subiect), minute))
    return rid


def _raportari(pg):
    home(pg)
    pg.get_by_role("button", name="Raportări").first.click()
    w = window(pg)
    expect(w.locator(".rap-tabs")).to_be_visible()
    return w


def _trimite(w):
    """«Trimite» la vedere (cadrul îl poate purta în bara de jos a ferestrei, ca acțiune principală)."""
    return w.locator("button:visible").filter(has_text=re.compile(r"^\s*Trimite\s*$")).first


def _rand(w, subiect):
    return w.locator(".rap-rand").filter(has_text=subiect)


@pytest.mark.parametrize("pas", ["b.15"])
def test_ac514_sesizarea_escaladata_ramane_la_utilizatori_si_e_in_coada_ai(browser, pas):
    tag = "K1ESC%s" % uuid.uuid4().hex[:6].upper()
    cab, uid, _e = _cabinet("Cabinet K1 escaladare %s" % tag)
    esc = _fir(uid, cab, "%s escaladată de AI" % tag, [("utilizator", 30), ("ai", 29)], decizie="escaladare", pentru_admin=True)
    _fir(uid, cab, "%s răspunsă de AI" % tag, [("utilizator", 20), ("ai", 19)], decizie="raspuns")
    with sesiune_izolata(browser, ADMIN, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        w = _raportari(pg)
        w.locator('.rap-tab[data-tab="useri"]').click()
        expect(_rand(w, "%s escaladată de AI" % tag)).to_have_count(1)        # rămâne la utilizator
        expect(_rand(w, "%s răspunsă de AI" % tag)).to_have_count(1)
        w.locator('.rap-tab[data-tab="tine"]').click()
        expect(_rand(w, "%s escaladată de AI" % tag)).to_have_count(1)        # și în coada escaladărilor, o dată
        expect(_rand(w, "%s răspunsă de AI" % tag)).to_have_count(0)          # răspunsul AI fără escaladare nu intră aici
        _rand(w, "%s escaladată de AI" % tag).click()
        expect(w.locator("#rap-triaj")).to_contain_text("Asistentul AI a trimis sesizarea la echipă")
        assert sql("SELECT pentru_admin, triaj_decizie FROM public.raportari WHERE id = %s", (esc,)) == [(True, "escaladare")]


@pytest.mark.parametrize("pas", ["b.16"])
def test_ac515_randurile_listei_nu_se_suprapun(browser, pas):
    tag = "K1LUNG%s" % uuid.uuid4().hex[:6].upper()
    cab, uid, _e = _cabinet("Cabinet K1 cu un nume suficient de lung ca să ocupe a doua linie a rândului %s" % tag)
    subiecte = ["%s %d Subiect lung al sesizării care trece pe două linii în lista firelor din Panou Admin" % (tag, i) for i in range(4)]
    for i, s in enumerate(subiecte):
        _fir(uid, cab, s, [("utilizator", 40 - i)])
    with sesiune_izolata(browser, ADMIN, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        w = _raportari(pg)
        for lat, h in R12:
            pg.set_viewport_size({"width": lat, "height": h})
            randuri = [_rand(w, s) for s in subiecte]
            for r in randuri:
                expect(r).to_have_count(1)
            m = [r.evaluate("""e => { const b = e.getBoundingClientRect(); const t = [...e.querySelectorAll('.rap-subiect, .rap-rand-jos')]
                                   .map(x => x.getBoundingClientRect()); return {top: b.top, bottom: b.bottom,
                                   text_in: t.every(x => x.top >= b.top - 1 && x.bottom <= b.bottom + 1),
                                   taiat: [...e.querySelectorAll('.rap-subiect, .rap-rand-jos')].some(x => x.scrollWidth > x.clientWidth + 1)}; }""")
                 for r in randuri]
            ordonate = sorted(m, key=lambda x: x["top"])
            assert all(x["text_in"] for x in m), (lat, h, m)                     # textul în rândul lui
            assert not any(x["taiat"] for x in m), (lat, h, m)
            assert all(a["bottom"] <= b["top"] + 1 for a, b in zip(ordonate, ordonate[1:])), (lat, h, m)
        pg.set_viewport_size({"width": 1366, "height": 768})
        # [17.5-T] actualizat la AC1050 (static/js/ecrane/admin_raportari.js:149): rândul are o singură linie, în coloane; clicul pe subiect deschide sesizarea în fereastra ei
        _rand(w, subiecte[1]).locator(".rap-subiect").click()
        expect(w.locator(".rap-fir-subiect")).to_have_text(subiecte[1])


@pytest.mark.parametrize("pas", ["b.17"])
def test_ac516_contorul_numara_firele_distincte(browser, pas):
    tag = "K1NR%s" % uuid.uuid4().hex[:6].upper()
    cab, uid, _e = _cabinet("Cabinet K1 contor %s" % tag)
    for i in range(4):
        _fir(uid, cab, "%s fir %d" % (tag, i), [("utilizator", 50 - i), ("utilizator", 45 - i), ("admin", 40 - i)])
    with sesiune_izolata(browser, ADMIN, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        w = _raportari(pg)
        w.locator('.rap-tab[data-tab="useri"]').click()
        expect(_rand(w, "%s fir 3" % tag)).to_have_count(1)
        # fila «De la utilizatori» numără firele deschise (ID-uri distincte), câte un rând pe fir — nu mesajele, nici cutia listei (E: «1 rând»)
        # [17.5-T] actualizat la AC1050 pct. 6 (static/js/ecrane/admin_raportari.js:105): cabinetele de test sunt ascunse implicit, iar cifra numără ce se vede
        n = sql("SELECT count(*) FROM public.raportari r LEFT JOIN public.accounting_firms af ON af.id = r.cabinet_id "
                "WHERE r.stare IS DISTINCT FROM 'inchisa' AND NOT coalesce(af.de_test, false)")[0][0]
        cauta, numar = w.locator("#rap-cauta"), w.locator("#rap-numar")
        expect(numar).to_have_text("%d %ssesizări" % (n, "de " if n % 100 == 0 or n % 100 >= 20 else ""))
        assert len(set(w.locator(".rap-rand").evaluate_all("rs => rs.map(r => r.innerText)"))) == w.locator(".rap-rand").count() == n
        expect(cauta).to_be_visible()
        cauta.fill(tag)
        expect(numar).to_have_text("4 sesizări")
        cauta.fill("%s fir 2" % tag)
        expect(numar).to_have_text("1 sesizare")
        cauta.fill("%s fir 9" % tag)
        expect(numar).to_have_text("0 sesizări")
        cauta.fill(tag)
        expect(numar).to_have_text("4 sesizări")
        w.locator('.rap-tab[data-tab="tine"]').click()
        expect(numar).to_have_text("0 sesizări")
        w.locator('.rap-tab[data-tab="useri"]').click()
        expect(numar).to_have_text("4 sesizări")


@pytest.mark.parametrize("pas", ["b.18"])
def test_ac517_editorul_si_trimite_raman_la_vedere_pe_firul_lung(browser, pas):
    tag = "K1FIR%s" % uuid.uuid4().hex[:6].upper()
    cab, uid, _e = _cabinet("Cabinet K1 fir lung %s" % tag)
    rid = _fir(uid, cab, "%s fir lung" % tag, [("utilizator" if i % 2 == 0 else "admin", 200 - i) for i in range(40)])
    raspuns = "Răspuns de probă %s" % tag
    with sesiune_izolata(browser, ADMIN, 603, 590) as c, c.new_page() as pg, verdict_real(pas):
        w = _raportari(pg)
        _rand(w, "%s fir lung" % tag).click()
        mesaje = w.locator("#rap-mesaje")
        expect(mesaje.locator(".rap-msg")).to_have_count(40)
        trimite = _trimite(w)
        # [17.5-T] actualizat la AC1050 (static/js/ecrane/fir_chat.js:82): câmpul de scris al ferestrei sesizării, fix jos
        text = w.locator("#rap-chat-text")

        def la_vedere(loc):
            b = loc.bounding_box()
            return bool(b) and b["y"] >= 0 and b["y"] + b["height"] <= 590 and b["x"] >= 0 and b["x"] + b["width"] <= 603

        for capat in ("0", "e.scrollHeight"):
            mesaje.evaluate("e => e.scrollTop = %s" % capat)
            pg.wait_for_timeout(200)
            assert la_vedere(text) and la_vedere(trimite), (text.bounding_box(), trimite.bounding_box())
        text.fill(raspuns)
        expect(text).to_be_focused()
        trimite.click()
        expect(mesaje.locator(".rap-msg", has_text=raspuns)).to_have_count(1)
        assert sql("SELECT count(*) FROM public.raportari_mesaje WHERE raportare_id = %s AND text = %s", (rid, raspuns)) == [(1,)]


def _trimise():
    d = os.environ["ICONTA_WHATSAPP_SIMULAT"]
    cale = os.path.join(d, "trimise.jsonl")
    return [json.loads(x) for x in open(cale, encoding="utf-8")] if os.path.exists(cale) else []


def _sesizeaza(pg, subiect, raspuns_ai):
    ai_pregateste(json.dumps(raspuns_ai))
    r = pg.evaluate("""([s, t]) => fetch('/raportari', {method: 'POST', headers: {'Content-Type': 'application/json',
                          Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}, body: JSON.stringify({subiect: s, text: t})})
                          .then(x => x.json())""", [subiect, "Textul sesizării %s, cu detalii despre firma-client" % subiect])
    rid = r["raportare_id"]
    for _ in range(60):
        if sql("SELECT triaj_decizie FROM public.raportari WHERE id = %s", (rid,))[0][0]:
            break
        time.sleep(0.5)
    time.sleep(1)
    return rid


@pytest.mark.parametrize("pas", ["b.25"])
def test_ac524_o_alerta_scurta_pentru_fiecare_sesizare_escaladata_a_unui_cabinet_real(browser, pas):
    tag = "K1WA%s" % uuid.uuid4().hex[:6].upper()
    d = os.environ["ICONTA_WHATSAPP_SIMULAT"]
    json.dump({"messages": [{"id": "wamid.K1"}]}, open(os.path.join(d, "whatsapp.json"), "w"))
    if os.path.exists(os.path.join(d, "trimise.jsonl")):
        os.remove(os.path.join(d, "trimise.jsonl"))
    _cr, _ur, er = _cabinet("Cabinet Real K1 %s" % tag, de_test=False)
    _ct, _ut, et = _cabinet("Cabinet Test K1 %s" % tag, de_test=True)
    try:
        with sesiune_izolata(browser, er, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
            home(pg)
            a = _sesizeaza(pg, "%s secret 1" % tag, {"decizie": "escaladez", "motiv": "eroare de date"})
            b = _sesizeaza(pg, "%s secret 2" % tag, {"decizie": "escaladez", "motiv": "eroare de date"})
            r = _sesizeaza(pg, "%s intrebare" % tag, {"decizie": "raspund", "raspuns": "Apasă pe Asistenți, apoi pe Adaugă."})
            with sesiune_izolata(browser, et, 1366, 768) as c2, c2.new_page() as p2:
                home(p2)
                t = _sesizeaza(p2, "%s cabinet de test" % tag, {"decizie": "escaladez", "motiv": "eroare de date"})
            with sesiune_izolata(browser, ADMIN, 1366, 768) as c3, c3.new_page() as p3:   # simpla deschidere a firului nu trimite nimic
                w = _raportari(p3)
                w.locator('.rap-tab[data-tab="tine"]').click()
                _rand(w, "%s secret 1" % tag).click()
                expect(w.locator(".rap-fir-subiect")).to_have_text("%s secret 1" % tag)
            alerte = [x for x in _trimise() if any("Sesizare escaladată de AI" in str(p) for p in x.get("parametri") or [])]
            assert len(alerte) == 2, alerte                                   # una pe fiecare ID eligibil, nimic pentru restul
            for x in alerte:
                p = " ".join(str(v) for v in x["parametri"])
                assert "Cabinet Real K1 %s" % tag in p and "secret" not in p and "eroare de date" not in p and x["parametri"][-1] == "raportari"
            stari = dict(sql("SELECT id, alerta_escaladare_la IS NOT NULL FROM public.raportari WHERE id = ANY(%s)", ([a, b, r, t],)))
            assert stari == {a: True, b: True, r: False, t: False}
    finally:
        os.remove(os.path.join(d, "whatsapp.json"))


@pytest.mark.parametrize("pas", ["b.30"])
def test_ac529_raspunsul_din_a_acopera_b_iar_c_ramane_nerasp(browser, pas):
    tag = "K1NR%s" % uuid.uuid4().hex[:6].upper()
    cab, uid, _e = _cabinet("Cabinet K1 fire asociate %s" % tag)
    _alt, uid2, _e2 = _cabinet("Cabinet K1 alt %s" % tag)
    a = _fir(uid, cab, "%s A" % tag, [("utilizator", 30), ("ai", 29)])
    b = _fir(uid, cab, "%s B" % tag, [("utilizator", 28), ("ai", 27)])
    _fir(uid, cab, "%s C" % tag, [("utilizator", 26)])
    with sesiune_izolata(browser, ADMIN, 1366, 768) as c, c.new_page() as pg, verdict_real(pas):
        w = _raportari(pg)
        nerasp = w.locator('[data-k1="nerasp"]')
        expect(nerasp).to_have_text("Nerăspunse")
        w.locator('.rap-tab[data-tab="nerasp"]').click()
        for x in "ABC":                                                       # confirmarea automată AI nu stinge bulina
            expect(_rand(w, "%s %s" % (tag, x))).to_have_count(1)
        _rand(w, "%s A" % tag).click()
        # [17.5-T] actualizat la AC1050 (static/js/ecrane/fir_chat.js:82, admin_raportari.js:188): sesizarea e în fereastra ei; «Leagă de alt fir» deschide alegerea firului
        w.locator("#rap-chat-text").fill("Răspunsul comun pentru A și B %s" % tag)
        _trimite(w).click()
        expect(w.locator("#rap-mesaje .rap-msg", has_text="Răspunsul comun")).to_have_count(1)
        w.locator("#rap-leaga-deschide").click()
        alegere = w.locator("#rap-leaga-fir")
        if alegere.is_visible():
            alegere.select_option(str(b))
        else:                                                                 # listă scurtă: grup de butoane (DS)
            w.get_by_role("radio", name=re.compile(r"^#%d · " % b)).click()
        w.locator("#rap-leaga").click()
        expect(w.locator("#rap-chat-stare")).to_contain_text("Firul #%d e legat" % b)
        w = _raportari(pg)                                                    # lista e fereastra de dedesubt: se redeschide
        w.locator('.rap-tab[data-tab="nerasp"]').click()
        expect(_rand(w, "%s A" % tag)).to_have_count(0)
        expect(_rand(w, "%s B" % tag)).to_have_count(0)
        expect(_rand(w, "%s C" % tag)).to_have_count(1)
        assert sql("SELECT acoperita_de FROM public.raportari WHERE id = %s", (b,)) == [(a,)]
        # legătura între cabinete se refuză
        r = pg.evaluate("""([x, y]) => fetch('/raportari/' + x + '/acopera', {method: 'POST', headers: {'Content-Type': 'application/json',
                           Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}, body: JSON.stringify({fir_raspuns: y})}).then(r => r.status)""",
                        [_fir(uid2, _alt, "%s străin" % tag, [("utilizator", 5)]), a])
        assert r == 422
        # un mesaj nou al utilizatorului în B îl readuce
        sql("INSERT INTO public.raportari_mesaje (raportare_id, autor_id, rol_autor, text, creat_la) VALUES (%s, %s, 'utilizator', 'Încă o întrebare', "
            "now() + interval '1 minute')", (b, uid))
        w = _raportari(pg)
        w.locator('.rap-tab[data-tab="nerasp"]').click()
        expect(_rand(w, "%s B" % tag)).to_have_count(1)
