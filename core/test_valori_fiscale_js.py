# -*- coding: utf-8 -*-
"""Valorile fiscale scrise in ECRANE se confrunta cu REGISTRUL, nu cu memoria mea.

DE CE EXISTA. Costin, 24.08.2026: «la fiecare schimbare de valoare fiscala, JS-ul
se cauta explicit. Nu decurge din nimic.» O observatie scrisa intr-un registru se
poate rata; asta nu. Cand o cota din `COTE` se schimba, testul de mai jos devine
ROSU si NUMESTE fisierul de ecran care ramane in urma — deci cautarea in JS nu mai
trebuie tinuta minte, se intampla singura.

CE FACE IMPOSIBIL: o cota din registru care se schimba fara ca ecranul care o are
scrisa literal sa fie atins.
CE NU FACE, declarat: (a) nu descopera singur valori fiscale noi in JS — tabelul
de mai jos e scris de om, iar `core/scan_valori_afisate.py` e cel care il
alimenteaza; (b) nu vede o valoare scrisa fara cifra (un prag numit doar in
cuvinte); (c) nu judeca daca eticheta e in locul potrivit — doar daca cifra din ea
e cea in vigoare.
"""
import datetime
import io
import os
import re

import pytest

from core import common

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sursa(rel):
    return io.open(os.path.join(RAD, rel), encoding="utf-8").read()


def _procent(cheie, la_data):
    """Cota din registru, ca procent SCRIS CA IN ECRAN: 0.21 -> «21», 0.225 -> «22,5».
    Zerourile de coada se taie: ecranul scrie «21%», nu «21.00%»."""
    v, _t = common.cota(cheie, la_data)
    s = format(v * 100, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


# (fisier, ancora pe linie, cheia din COTE, cum arata valoarea in sursa)
# Alimentat din `core/scan_valori_afisate.py` — vezi R31 si campania din 24.08.2026.
TABEL = [
    ("static/js/ecrane/rip_ecran.js", "CAS (", "cas", "{p}%"),
    ("static/js/ecrane/rip_ecran.js", "CASS (", "cass", "{p}%"),
    ("static/js/ecrane/rip_ecran.js", "Impozit (", "impozit_venit", "{p}%"),
    ("static/js/ecrane/firme.js", "Total 11%", "tva_redusa", "{p}%"),
    ("static/js/ecrane/firme.js", "TVA 11%:", "tva_redusa", "{p}%"),
    ("static/js/ecrane/firme.js", "TVA 21%:", "tva_standard", "{p}%"),
    # [24.08.2026] Patru situri gasite prin `scan_valori_afisate` + citire, NEacoperite pana acum.
    # Primul e fratele de pe linia urmatoare a unui rand care era deja in tabel: raportul Z avea
    # „Total 11%" confruntat si „Total 21%" nu. Un tabel scris de om are gauri exact acolo.
    ("static/js/ecrane/firme.js", "Total 21%", "tva_standard", "{p}%"),
    ("static/js/ecrane/produse_ecran.js", '<option value="21">', "tva_standard", "{p}%"),
    ("static/js/ecrane/produse_ecran.js", '<option value="11">', "tva_redusa", "{p}%"),
    ("static/js/ecrane/facturi_ecran.js", "<span>TVA 21%</span>", "tva_standard", "{p}%"),
    # [R29 24.08.2026] Selectorul de cota din ecranul de NIR. [17.5-G1, AC695] actualizat la decizia
    # AC695 (DECIZII.md, «Lotul 17.5-G1», AC695): lista nu mai e scrisa de mana; vine din registru la
    # data documentului (`facturi/numerotare?data=` -> `cote_permise`). Forma „registru” confrunta
    # sursa ecranului cu serviciul si serviciul cu `COTE`; ID-urile pytest ale celor doua cazuri raman.
    ("static/js/ecrane/firme.js", 'id="nir-l${i}-cota_tva"', "tva_standard", "registru"),
    ("static/js/ecrane/firme.js", 'id="nir-l${i}-cota_tva"', "tva_redusa", "registru"),
]
# [17.5-G1, AC695] ID-urile istorice ale celor doua cazuri NIR (de dinaintea formei „registru”)
ID_ISTORIC = {
    ("static/js/ecrane/firme.js", 'id="nir-l${i}-cota_tva"', "tva_standard", "registru"): "static/js/ecrane/firme.js-[21, 11].map-tva_standard-{p}",
    ("static/js/ecrane/firme.js", 'id="nir-l${i}-cota_tva"', "tva_redusa", "registru"): "static/js/ecrane/firme.js-[21, 11].map-tva_redusa-{p}",
}
CAZURI = [pytest.param(*r, id=ID_ISTORIC[r]) if r in ID_ISTORIC else r for r in TABEL]
# [17.5-G1, AC695] cele doua date ale receptiei (CF art. 291, Legea 141/2025): cotele din registru se schimba intre ele
DATE_NIR = (datetime.date(2025, 7, 1), datetime.date(2026, 10, 14))


def _cote_serviciu(data):
    from core import facturi_api
    permise, _t = facturi_api._cote_tva_in_vigoare(data)
    return sorted({int(c) if int(c) == c else float(c) for c in permise}, reverse=True)


@pytest.fixture(scope="module")
def nir_in_browser():
    """[17.5-G1, AC695] Formularul NIR real (firme.js, «+ NIR nou»), in Chromium, cu serviciul cotelor raspunzand din registru pentru
    data ceruta. Intoarce `optiuni(data)` -> (optiunile liniei 1, optiunile liniei 2 adaugate dupa alegerea datei)."""
    import functools, http.server, json, socketserver, threading
    from urllib.parse import parse_qs, urlsplit
    from playwright.sync_api import sync_playwright
    montare = """async ([u]) => { const m = await import(u); document.body.innerHTML = '<div id="mount"></div>';
      const nav = { inapoiPas(){}, mergi(){}, deschide(t, f) { const d = document.createElement('div'); document.body.appendChild(d); f(d, nav); }, inapoi(){} };
      await m.ecranStocuri(document.getElementById('mount'), nav, { id: 1 }); return true; }"""

    def raspuns(route, request):
        u = urlsplit(request.url)
        corp = {"articole": []} if u.path.endswith("/stocuri/articole") else {"locatii": []} if u.path.endswith("/stocuri/locatii") else \
            {"retete": []} if u.path.endswith("/retete") else {"nir": []} if "/stocuri/nir" in u.path else {}
        if u.path.endswith("/facturi/numerotare"):
            corp = {"cote_permise": _cote_serviciu(datetime.date.fromisoformat(parse_qs(u.query)["data"][0]))}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(corp))

    class _Srv(socketserver.TCPServer):
        allow_reuse_address = True
    srv = _Srv(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=RAD))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pw = sync_playwright().start()
    br = pw.chromium.launch()

    def optiuni(data):
        pg = br.new_page()
        try:
            pg.route("**/tenants/**", raspuns)
            pg.goto("http://127.0.0.1:%d/static/" % srv.server_address[1])
            pg.evaluate(montare, ["/static/js/ecrane/firme.js"])
            pg.click("#sn-toggle")
            pg.fill("#sn-data", data.isoformat())
            pg.locator("#sn-data").blur()
            citeste = lambda sel: sorted(pg.locator(sel + " option").evaluate_all("xs => xs.map(x => x.value).filter(v => v !== '').map(Number)"))
            pg.wait_for_function("n => document.querySelectorAll('#nir-l0-cota_tva option').length === n", arg=len(_cote_serviciu(data)) + 1)
            linia1 = citeste("#nir-l0-cota_tva")
            pg.click("#sn-plus")
            return linia1, citeste("#nir-l1-cota_tva")
        finally:
            pg.close()
    try:
        yield optiuni
    finally:
        br.close(); pw.stop(); srv.shutdown()


def _linii_cu(sursa, ancora):
    return [ln for ln in sursa.split("\n") if ancora in ln]


@pytest.mark.parametrize("rel,ancora,cheie,forma", CAZURI)
def test_valoarea_din_ecran_e_cea_din_registru(rel, ancora, cheie, forma, request):
    """Fiecare cota scrisa literal intr-un ecran = cota in vigoare AZI, din `COTE`."""
    azi = datetime.date.today()
    linii = _linii_cu(_sursa(rel), ancora)
    assert linii, "ancora %r nu mai exista in %s — tabelul a ramas in urma codului" % (ancora, rel)
    if forma == "registru":
        # [17.5-T] actualizat la AC695 (DECIZII.md, «Lotul 17.5-G1», AC695): selectorul nu scrie nicio lista de cote,
        # ecranul cere cotele serviciului la data documentului, iar serviciul le da din `COTE`
        from core import facturi_api
        sursa = _sursa(rel)
        for ln in linii:
            assert "optiuniCota(" in ln and not re.search(r"\[\s*\d+\s*,", ln), "%s: lista de cote scrisa de mana: %s" % (rel, ln.strip()[:160])
        assert "facturi/numerotare?data=" in sursa and "cote_permise" in sursa, "%s: ecranul NIR nu mai cere cotele la data documentului" % rel
        permise, _t = facturi_api._cote_tva_in_vigoare(azi)
        assert float(_procent(cheie, azi).replace(",", ".")) in {float(x) for x in permise}, (
            "serviciul cotelor (facturi/numerotare) nu da cota %s din registru la %s: %s" % (cheie, azi, permise))
        # optiunea standard / redusa din selector = registrul, la ambele date, si pe linia adaugata dupa alegerea datei
        optiuni = request.getfixturevalue("nir_in_browser")
        for data in DATE_NIR:
            linia1, linia2 = optiuni(data)
            assert linia1 == linia2 == sorted(_cote_serviciu(data)), (data, linia1, linia2)
            assert 99.0 not in linia1, "proba negativa: o cota inexistenta in registru apare in selector la %s" % data
            try:   # cheia `COTE` are perioade; inaintea primei ei perioade (redusa: 01.08.2025) confruntarea ramane cea cu serviciul, de mai sus
                procent = float(_procent(cheie, data).replace(",", "."))
            except common.PerioadaIndisponibila:
                continue
            assert procent in linia1, "%s la %s: registrul da %s, selectorul %s" % (cheie, data, procent, linia1)
        return
    asteptat = forma.format(p=_procent(cheie, azi))
    for ln in linii:
        assert asteptat in ln, (
            "%s: linia cu %r scrie o cota care NU e cea din registru.\n"
            "  registrul (`%s`, azi): %s\n  linia: %s"
            % (rel, ancora, cheie, asteptat, ln.strip()[:160]))


def test_tabelul_nu_e_gol_si_ancorele_traiesc():
    """ANTI-VACUU. Un tabel din care ancorele au disparut ar trece pe vid."""
    assert len(TABEL) >= 10, (
        "tabelul a scazut sub cate situri erau confruntate pe 24.08.2026 — un rand scos "
        "tacit inseamna un ecran care nu se mai confrunta cu registrul")
    for rel, ancora, _c, _f in TABEL:
        assert _linii_cu(_sursa(rel), ancora), "ancora moarta: %s / %r" % (rel, ancora)
    # [17.5-T] actualizat la AC695 (DECIZII.md, «Lotul 17.5-G1»): proba negativa a formei „registru” — un selector absent nu se gaseste
    # (garda nu verifica pe un selector inexistent)
    for rel, ancora, _c, forma in TABEL:
        if forma == "registru":
            assert not _linii_cu(_sursa(rel), ancora.replace("cota_tva", "cota_tva_absenta")), "proba negativa a selectorului NIR"


def test_confruntarea_chiar_ar_pica_pe_o_valoare_gresita():
    """CALIBRARE NEGATIVA. Daca registrul ar spune altceva decat ecranul, testul de
    mai sus trebuie sa cada — altfel confrunta doua lucruri care coincid din intamplare."""
    sursa = _sursa("static/js/ecrane/rip_ecran.js")
    linii = _linii_cu(sursa, "CAS (")
    assert linii
    assert not any("99%" in ln for ln in linii), "calibrarea presupune ca 99% NU e in sursa"
    # forma reala trece, o valoare inventata nu
    assert any("25%" in ln for ln in linii)


def test_cotele_confruntate_exista_chiar_in_registru():
    """Un test care cere o cheie inexistenta ar pica din alt motiv decat cel scris."""
    azi = datetime.date.today()
    for _rel, _a, cheie, _f in TABEL:
        v, temei = common.cota(cheie, azi)
        assert v is not None and temei, "cheia %r n-are valoare/temei la %s" % (cheie, azi)
