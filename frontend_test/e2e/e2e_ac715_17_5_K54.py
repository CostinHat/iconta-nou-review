"""17.5-K54 · AC715 (C322 / b.14): deschiderea «Migrare cabinet» cât răspunsul /migrare/status e reținut și după sosirea lui.

Probă de lot (în afara plasei, necomisă): cererea /migrare/status nu doarme în handler (C322), ci e reținută de probă
și eliberată numai după aserțiunile stării «în așteptare». Ordinea celor două momente se consemnează cu ceasul monoton
și se verifică explicit. Proba se repetă de trei ori în aceeași rulare; rularea se repetă de la restaurare.
"""
import json
import os
import time

import pytest
from playwright.sync_api import expect
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import home, window

SEF = "dovada.71507@sesiuneab.test"



@pytest.mark.parametrize("repetare", [1, 2, 3])
def test_ac715_migrare_cu_raspunsul_retinut(browser, repetare):
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(20000)
        tinute, momente = [], []
        retinere = True

        def retine(route):
            if not retinere:
                route.continue_()
                return
            momente.append(("cerere_retinuta", time.monotonic()))
            tinute.append(route)

        home(pg)
        pg.locator("button.cab-card:has([data-cheie='firme'])").click()
        w = window(pg)
        pg.route("**/migrare/status", retine)                               # numai cererea ferestrei «Migrare cabinet»
        w.get_by_text("Migrare cabinet", exact=False).first.click()
        for _ in range(200):
            if tinute:
                break
            pg.wait_for_timeout(50)
        assert tinute, "cererea /migrare/status n-a plecat"
        incarcare = w.locator(".mig-incarcare[aria-busy='true'][role='status']")
        expect(incarcare).to_be_visible()                                  # starea «în așteptare»: indicatorul
        expect(w.locator("#mig-eroare-incarcare")).to_have_count(0)
        pg.wait_for_timeout(1500)                                           # răspunsul rămâne reținut: starea nu se schimbă singură
        expect(incarcare).to_be_visible()
        momente.append(("asteptare_verificata", time.monotonic()))
        text_asteptare = w.inner_text()
        retinere = False
        momente.append(("raspuns_eliberat", time.monotonic()))
        for ruta in tinute:
            ruta.continue_()
        expect(w.locator(".mig-incarcare")).to_have_count(0, timeout=30000)  # starea «după sosire»: lista stabilizată
        expect(w.locator("#mig-meniu button.mig-op").first).to_be_visible(timeout=5000)
        expect(w.locator("#mig-eroare-incarcare")).to_have_count(0)
        expect(w.locator("[aria-busy='true']")).to_have_count(0)
        momente.append(("lista_stabilizata", time.monotonic()))
        text_dupa = w.inner_text()
        pg.unroute("**/migrare/status")
        ordine = [m for i, (m, _) in enumerate(momente) if i == 0 or momente[i - 1][0] != m]   # cererile reținute consecutive = o fază
        assert ordine == ["cerere_retinuta", "asteptare_verificata", "raspuns_eliberat", "lista_stabilizata"], ordine
        assert all(a[1] <= b[1] for a, b in zip(momente, momente[1:]))
        assert text_asteptare != text_dupa
        cale = os.path.join(os.environ["E2E_CAPTURI"], f"AC715-{repetare}.json")
        with open(cale, "x", encoding="utf-8") as f:
            f.write(json.dumps({"repetare": repetare, "momente": momente, "cereri_retinute": len(tinute),
                                "asteptare": text_asteptare[:400], "dupa": text_dupa[:400]}, ensure_ascii=False) + "\n")
