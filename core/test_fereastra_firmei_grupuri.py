# -*- coding: utf-8 -*-
"""GARD ÎN BROWSER — fereastra firmei, grupată (comanda Costin 05.10.2026 pct.11): „cele peste 20 de carduri se grupează sub câteva
titluri … Fără arbore în fereastra firmei. Un titlu fără niciun card vizibil (drepturi, regim SRL/PFA) nu apare. O singură sursă
pentru grupuri.” Structura sursei o păzește verificatorul (`GRUP_FIRMA`); aici, comportamentul — modulul real, în Chromium.
MUTAȚIE: filtrul grupurilor goale scos din `grupeazaCarduri` -> titlul gol apare -> pică.
"""
import functools
import http.server
import os
import socketserver
import threading

import pytest

from core.test_emitere_randuri_dinamice import _lanseaza_chromium

_RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def pg():
    from playwright.sync_api import sync_playwright
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=_RAD))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pw = sync_playwright().start()
    b = _lanseaza_chromium(pw)
    if b is None:
        pw.stop(); srv.shutdown()
        pytest.fail("GARD headless nu poate rula: chromium indisponibil. NU e skip verde-fals.")
    p = b.new_page()
    p.route("**/tenants/**", lambda r, q: r.fulfill(status=200, content_type="application/json", body="{}"))
    p.goto("http://127.0.0.1:%d/static/" % srv.server_address[1])
    try:
        yield p
    finally:
        b.close(); pw.stop(); srv.shutdown()


def test_grupul_fara_card_vizibil_nu_apare(pg):
    r = pg.evaluate("""async () => {
      const m = await import('/static/js/ecrane/firme.js');
      return m.grupeazaCarduri([{ cheie: 'a', grup: 'registre' }, { cheie: 'b', grup: 'zilnic' }, { cheie: 'c', grup: 'zilnic' }])
              .map(([g, t, c]) => [g, c.map((x) => x.cheie)]);
    }""")
    assert r == [["zilnic", ["b", "c"]], ["registre", ["a"]]], r   # ordinea din GRUPURI_FIRMA; fără personal/contabilitate/termene/parteneri/configurare


@pytest.mark.parametrize("regim", ["dubla", "simpla"])
def test_fereastra_firmei_are_titluri_cu_carduri_si_niciun_arbore(pg, regim):
    r = pg.evaluate("""async (regim) => {
      const m = await import('/static/js/ecrane/firme.js');
      document.body.innerHTML = '';
      // [17.5-T] actualizat la [17.5-K62, AC609] `deschideFirma` deschide fereastra firmei prin `nav.deschideLaFirma` (static/js/ecrane/firme.js,
      // deschideFirma): navigatorul de probă are și metoda aceasta, cu același efect (fereastra în pagină)
      const deschide = (titlu, f) => { const d = document.createElement('div'); d.id = 'fereastra'; document.body.appendChild(d); f(d); };
      const nav = { setFirmaInLucru() {}, deschide, deschideLaFirma(t, titlu, f) { deschide(titlu, f); } };
      m.deschideFirma({ id: 1, nume: 'Firma', cui: '1', regim_contabil: regim }, nav);
      await new Promise((ok) => setTimeout(ok, 300));
      const g = [...document.querySelectorAll('#fereastra .firme-grup')];
      return { titluri: g.map((x) => x.querySelector('h3').innerText.trim()),
               carduri: g.map((x) => x.querySelectorAll('.firme-optiune').length),
               imbricate: document.querySelectorAll('.firme-grup .firme-grup').length,
               inAfaraGrupurilor: [...document.querySelectorAll('#fereastra .firme-optiune')].filter((b) => !b.closest('.firme-grup')).length };
    }""", regim)
    # [17.5-T] actualizat la [17.5-K62, AC609] grupul „Rapoarte și consultanță” (Rapoarte, Hotărâri AGA, Consultanță fiscală), după „Registre”
    # (static/js/ecrane/firme.js, GRUPURI_FIRMA): 8 grupuri; la partida simplă grupul are numai «Rapoarte» (celelalte două sunt de partidă dublă)
    assert [t.lower() for t in r["titluri"]] == ["zi de zi", "personal și stocuri", "contabilitate", "registre", "rapoarte și consultanță", "termene", "parteneri", "configurare"], r   # [15.1-E5, 733.1] titlul de grup e cu majuscule (CSS)
    assert all(n > 0 for n in r["carduri"]) and r["imbricate"] == 0 and r["inAfaraGrupurilor"] == 0, r
    # 33 de carduri: 23 „ambele”, 9 „dubla”, 1 „simpla” — [08.10.2026, decizia Costin U3] „Închidere lună” (ambele), în Zilnic;
    # [368, lotul 9] „Mijloace fixe” trece la „ambele” (decizia Costin 8.2: „Mijloace fixe rămâne vizibil și la PFA”)
    # [lotul 10] 35 / 25: + „Compensări” (dubla, decizia Costin „Construiesc acum”) + „Clienți” (ambele, fișa clientului cu bifa
    # de persoană afiliată, decizia Costin „Bifă pe client”) -> 24 „ambele”, 10 „dubla”, 1 „simpla”
    # [lotul 11] 36 / 26: + „Furnizori” (ambele, fișele furnizorilor cu localitatea / județul citite de D406 / D394, decizia Costin 10.3)
    # [lotul 12] 37 / 27: + „Parteneri” (ambele, grupul Firma: lista și fișa partenerilor firmei, deficiența 461, comanda Costin 12.1)
    # [17.5-T] actualizat la [17.5-K62, AC609] pe E (f5968792) fereastra are 38 / 27 de carduri (numărate din `meniuFirma`); AC609 adaugă
    # «Hotărâri AGA» (partidă dublă, static/js/ecrane/firme.js, cheia «hotarari») -> 39 / 27; «Rapoarte» și «Consultanță fiscală» doar se mută
    # [17.5-T] actualizat la [17.5-Z14, AC378] cardul «Audit» (partidă dublă, grupul «Termene», static/js/ecrane/firme.js, cheia «audit») -> 40 / 27
    assert sum(r["carduri"]) == (40 if regim == "dubla" else 27), r   # [Retest 2 pct.13] + „Plan de conturi” (partida dublă)
