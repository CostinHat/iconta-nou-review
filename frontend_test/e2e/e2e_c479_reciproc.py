"""C479 / F003. Din formular și din fișier, apoi citire independentă a notei, TVA și RIP."""
from contextlib import contextmanager
from urllib.parse import urljoin
from xml.etree import ElementTree as ET

import pytest
from playwright.sync_api import expect

from conftest import firma_noua
from core import db
from e2e_receptie_17_5_Z16 import deschide, pagina


@pytest.fixture(autouse=True)
def _cabinetul_firmei_noi(monkeypatch):
    """`firma_noua` creează firma în cabinetul acestui administrator; sesiunea probei e a lui, oriunde rulează modulul."""
    monkeypatch.setenv("EMAIL_TEST", "patron@prisma-cont.test")


def xml_z(data, numerar, card, cote, scutit, total, tva):
    raport = ET.Element("msj")
    identificator = "8000000001" + data.replace("-", "") + "1830000042"
    rb = ET.SubElement(raport, "rB", idR=identificator, nrB="4", totB=str(total), totTva=str(tva), totNet=str(scutit))
    for tip, suma in [(3, numerar), (1, card)]:
        ET.SubElement(rb, "pl", tipP=str(tip), valPl=str(suma), monPl="RON")
    for cota, suma, taxa in cote:
        rand = ET.SubElement(rb, "coteZ", valOp=str(suma), tva=str(taxa))
        if cota is not None:
            rand.set("cota", str(cota))
    return {"name": "raport.xml", "mimeType": "text/xml", "buffer": ET.tostring(raport)}


def raport_inregistrat(firma):
    with db.get_conn(firma["schema"]) as conn, conn.cursor() as cur:
        cur.execute("SELECT cont_debit, cont_credit, suma FROM inregistrari_linii ORDER BY id")
        sold = {}
        for debit, credit, suma in cur.fetchall():
            sold[debit] = sold.get(debit, 0) - suma
            sold[credit] = sold.get(credit, 0) + suma
        cur.execute("SELECT cota, baza, tva FROM rapoarte_z_cote ORDER BY cota")
        cote = cur.fetchall()
        cur.execute("SELECT suma FROM rip_operatiuni ORDER BY id")
        return sold, cote, [r[0] for r in cur.fetchall()]


@pytest.mark.parametrize("cale", ["tastat", "amef"])
@pytest.mark.parametrize("caz", ["mixt_istoric", "servicii", "marfuri", "produse", "pfa"])
def test_C479_nota_si_registrul(pagina, caz, cale):
    mixt, pfa = caz == "mixt_istoric", caz == "pfa"
    data = "2025-07-14" if mixt else "2026-10-25"
    natura = "mixt" if mixt else caz
    with contextmanager(firma_noua)("pfa" if pfa else "srl") as firma:
        with db.get_conn(firma["schema"]) as conn, conn.cursor() as c:
            c.execute("UPDATE firma_profil SET cont_venit_implicit=%s WHERE id=1", (None if pfa or mixt else "704",))
        w = deschide(pagina, "raportz", firma=firma["nume"])
        if pfa:
            expect(w.locator("#z-natura")).to_have_count(0)
        else:
            expect(w.locator("#z-natura")).to_have_value("")
            w.locator("#z-natura").select_option(natura)
        w.locator("#z-data").fill(data)
        if mixt:
            # 5 % + 9 % + 19 % și operațiuni fără TVA, patru sume, trei feluri.
            for fel, cota, suma in [("produse", 5, 105), ("marfuri", 9, 109), ("servicii", 19, 119), ("servicii", 0, 50)]:
                w.locator(f"#z-d-{fel}-{cota}").fill(str(suma))
            brut, tva, numerar, card, scutit = 383, 33, 180, 218, 50
            cote = [(5, 105, 5), (9, 109, 9), (19, 119, 19)]
            detaliu = [(0, 50, 0), (5, 100, 5), (9, 100, 9), (19, 100, 19)]
            venituri = {"701": 100, "704": 150, "707": 100}
        else:
            brut, tva, numerar, card, scutit = 121, 21, 100, 36, 0
            cote = [(21, 121, 21)]
            detaliu = [(21, 100, 21)]
            venituri = {{"pfa": "707", "servicii": "704", "marfuri": "707", "produse": "701"}[caz]: 100}
        w.locator("#z-bacsis-num").fill("10")
        w.locator("#z-bacsis-card").fill("5")
        if cale == "tastat":
            if mixt:
                expect(w.locator("#z-et-secundar")).to_have_text("Total 5%")
                for id_, val in [("11", 109), ("21", 119), ("zero", 50), ("secundar", 105)]:
                    w.locator("#z-" + id_).fill(str(val))
            else:
                w.locator("#z-21").fill("121")
            for id_, val in [("nui", "8000000001"), ("nr", "0042"), ("bonuri", 4), ("num", numerar), ("card", card)]:
                w.locator("#z-" + id_).fill(str(val))
        def trimite():
            if cale == "tastat":
                w.locator("#z-salveaza").click()
            else:
                w.locator("#z-amef").set_input_files(xml_z(data, numerar, card, cote, scutit, brut, tva))
        with pagina.expect_response(lambda r: r.request.method == "POST" and "/horeca/" in r.url) as cerere:
            trimite()
        assert cerere.value.status == 200, cerere.value.text()
        sold, sume, rip = raport_inregistrat(firma)
        assert sold == {**venituri, "5311": -numerar, "5125": -card, "462": 15, "4427": tva}
        assert sume == detaliu
        assert rip == ([numerar - 10] if pfa else [])


@pytest.mark.parametrize("caz,status", [("cota_lipsa", 200), ("cote_repetate", 200), ("excedent", 400),
                                        ("antet_tva", 400), ("natura_lipsa", 400)])
def test_C479_import_si_refuz_atomic(pagina, caz, status):
    with contextmanager(firma_noua)() as firma:
        w = deschide(pagina, "raportz", firma=firma["nume"])
        randuri = [(21, 121, 21)]
        if caz == "cota_lipsa":
            randuri = [(None, 121, 21)]
        elif caz == "cote_repetate":
            randuri = [(21, "60.50", "10.50")] * 2
        total = 124 if caz == "excedent" else 121
        fisier = xml_z("2026-10-25", total, 0, randuri, 0, total, 20 if caz == "antet_tva" else 21)
        expect(w.locator("#z-natura")).to_have_value("")
        if caz == "natura_lipsa":
            w.locator("#z-amef").set_input_files(fisier)
            expect(w.locator('[data-camp="z-natura"]')).to_be_visible()
            # Client vechi, fără alegere și fără cont configurat.
            jeton = pagina.evaluate("sessionStorage.getItem('iconta_token')")
            r = pagina.request.post(urljoin(pagina.url, f"/tenants/{firma['tenant_id']}/horeca/import-amef"),
                                    headers={"Authorization": "Bearer " + jeton}, multipart={"fisier": fisier})
        else:
            w.locator("#z-natura").select_option("servicii")
            with pagina.expect_response(lambda r: r.request.method == "POST" and "/horeca/import-amef" in r.url) as rr:
                w.locator("#z-amef").set_input_files(fisier)
            r = rr.value
        assert r.status == status, r.text()
        sold, cote, rip = raport_inregistrat(firma)
        if status == 200:
            assert sold == {"5311": -121, "704": 100, "4427": 21} and cote == [(21, 100, 21)]
        else:
            assert (sold, cote, rip) == ({}, [], [])
            with db.get_conn(firma["schema"]) as conn, conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM inregistrari")
                assert cur.fetchone() == (0,)


def test_C482_vanzarile_pe_704_intra_in_lista_si_C483_C484_pe_ecran(pagina):
    """Butonul cere alegerea; defalcarea arată numai cotele zilei; Z-ul pe servicii își arată vânzările fără TVA, nu zero."""
    with contextmanager(firma_noua)() as firma:
        w = deschide(pagina, "raportz", firma=firma["nume"])
        for id_, val in [("data", "2026-10-25"), ("nui", "8000000001"), ("nr", "0043"), ("bonuri", 4), ("21", 242), ("num", 242)]:
            w.locator("#z-" + id_).fill(str(val))
        expect(w.locator("#z-salveaza")).to_be_disabled()
        expect(w).to_contain_text("Completează: Ce s-a vândut")
        w.locator("#z-natura").select_option("mixt")
        expect(w.locator("#z-salveaza")).to_be_disabled()
        w.locator("#z-d-servicii-21").fill("242")
        expect(w.locator("#z-salveaza")).to_be_enabled()
        expect(w.locator("#z-defalcare [data-cota]:visible")).to_have_count(9)
        w.locator("#z-data").fill("2025-07-14")
        expect(w.locator("#z-d-marfuri-19")).to_be_visible()
        expect(w.locator("#z-d-marfuri-21")).to_be_hidden()
        w.locator("#z-data").fill("2026-10-25")
        expect(w.locator("#z-d-marfuri-21")).to_be_visible()
        w.locator("#z-natura").select_option("servicii")
        with pagina.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/horeca/raport-z")) as r:
            w.locator("#z-salveaza").click()
        assert r.value.ok, r.value.text()
        from core import z_descarcare
        with db.get_conn() as conn:
            (rand,) = z_descarcare.lista_luna(conn, firma["schema"], 2026, 10)
        assert (rand["incasat"], rand["vanzari_fara_tva"]) == ("242.00", "200.00")
