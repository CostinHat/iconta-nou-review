"""Audit reciproc C482–C484. Sumele din notă, registru și gestiune sunt verificate independent."""
import json
from contextlib import contextmanager
from decimal import Decimal
from types import SimpleNamespace

import pytest
from playwright.sync_api import expect

from conftest import firma_noua
from core import db, stocuri_api, uc_tenants, z_descarcare
from e2e_receptie_17_5_Z16 import deschide, pagina
from e2e_c479_reciproc import _cabinetul_firmei_noi, xml_z  # noqa: F401 — sesiunea administratorului cabinetului în care se creează firma


def test_C483_mixt_sume_pe_cota_inainte_de_generare(pagina):
    with contextmanager(firma_noua)() as firma:
        w = deschide(pagina, "raportz", firma=firma["nume"])
        for camp, val in [("data", "2026-10-25"), ("nui", "8000000001"), ("nr", "0081"), ("bonuri", 3),
                          ("11", "111,30"), ("21", "121,70"), ("num", 233)]:
            w.locator("#z-" + camp).fill(str(val))
        w.locator("#z-natura").select_option("mixt")
        salveaza = w.locator("#z-salveaza")
        expect(salveaza).to_be_disabled()
        w.locator("#z-d-produse-11").fill("112,30")
        w.locator("#z-d-servicii-21").fill("120,70")
        expect(salveaza).to_be_disabled()
        w.locator("#z-d-produse-11").fill("111,30")
        w.locator("#z-d-servicii-21").fill("121,70")
        expect(salveaza).to_be_enabled()
        with pagina.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/horeca/raport-z")) as r:
            salveaza.click()
        assert r.value.ok, r.value.text()


def test_C484_date_vechi_confirmarea_are_cotele_notei(pagina):
    with contextmanager(firma_noua)() as firma:
        w = deschide(pagina, "raportz", firma=firma["nume"])
        w.locator("#z-natura").select_option("servicii")
        w.locator("#z-data").fill("2025-07-14")
        expect(w.locator("#z-camp-secundar")).to_be_visible()
        for camp, val in [("11", 109), ("21", 119), ("secundar", 105), ("num", 333), ("nr", "0082"), ("nui", "8000000001"), ("bonuri", 3)]:
            w.locator("#z-" + camp).fill(str(val))
        w.locator("#z-salveaza").click()
        with db.get_conn(firma["schema"]) as c, c.cursor() as cur:
            expect(w.locator("#z-nota-linii")).to_be_visible()
            cur.execute("SELECT cota, baza, tva FROM rapoarte_z_cote ORDER BY cota")
            assert cur.fetchall() == [(5, 100, 5), (9, 100, 9), (19, 100, 19)]
        for cota in [5, 9, 19]:
            expect(w.locator("#z-rezultat")).to_contain_text(f"TVA {cota}%:")
        expect(w.locator("#z-rezultat")).not_to_contain_text("TVA 21%:")


@pytest.mark.parametrize("cale", ["tastat", "amef"])
def test_C479_bacsis_pfa_confirmarea_egala_cu_registrul(pagina, cale):
    with contextmanager(firma_noua)("pfa") as firma:
        w = deschide(pagina, "raportz", firma=firma["nume"])
        w.locator("#z-bacsis-num").fill("10")
        w.locator("#z-bacsis-card").fill("5")
        if cale == "tastat":
            for k, v in [("data", "2026-10-25"), ("nui", "8000000001"), ("nr", "0083"), ("bonuri", 4), ("21", 121), ("num", 100), ("card", 36)]:
                w.locator("#z-" + k).fill(str(v))
            w.locator("#z-salveaza").click()
            mesaj = w.locator("#z-rip")
        else:
            w.locator("#z-amef").set_input_files(xml_z("2026-10-25", 100, 36, [(21, 121, 21)], 0, 121, 21))
            mesaj = w.locator("#z-amef-msg")
        expect(mesaj).to_contain_text("registr")
        with db.get_conn(firma["schema"]) as c, c.cursor() as cur:
            cur.execute("SELECT suma FROM rip_operatiuni")
            assert cur.fetchall() == [(90,)]
        expect(mesaj).to_contain_text("90,00 lei")
        expect(mesaj).to_contain_text("31,00 lei")


@pytest.mark.parametrize("cont", ["707", "707.01"])
@pytest.mark.parametrize("cale", ["tastat", "amef"])
def test_C482_gestiune_numai_marfa_neta_si_analiticul(cale, cont):
    with contextmanager(firma_noua)() as firma:
        schema = firma["schema"]
        with db.get_conn(schema) as c, c.cursor() as cur:
            cur.execute("UPDATE firma_profil SET cont_venit_implicit=%s, metoda_stoc='global_valoric' WHERE id=1", (cont,))
            cur.execute("INSERT INTO solduri_initiale (cont,sold_debitor,sold_creditor) VALUES ('371',1210,0),('378',0,400),('4428.02',0,210)")
            cur.execute("SELECT id FROM public.users WHERE email='patron@prisma-cont.test'")
            ctx = {"uid": cur.fetchone()[0]}
        parti = [{"natura": n, "cota": 21, "suma": 121} for n in ("marfuri", "servicii", "produse")]
        if cale == "tastat":
            raport = SimpleNamespace(nui="8000000001", nr_raport="0084", nr_bonuri=4, data="2026-10-25", total_11=0, total_21=363,
                                   numerar=373, card=0, bacsis_numerar=10, natura="mixt", defalcare=parti, cote_explicite=True)
            nid = uc_tenants.horeca_raport_z(firma["tenant_id"], raport, ctx)["nota_id"]
        else:
            raw = xml_z("2026-10-25", 373, 0, [(21, 363, 63)], 0, 363, 63)["buffer"]
            nid = uc_tenants.horeca_import_amef(firma["tenant_id"], raw, ctx, natura="mixt", defalcare=json.dumps(parti), bacsis_numerar=10)["inregistrare_id"]
        with db.get_conn(schema) as c, c.cursor() as cur:
            rand, = z_descarcare.lista_luna(c, schema, 2026, 10)
            preview = z_descarcare.plan_stergere(cur, schema, nid)["z"]
            assert (Decimal(rand["incasat"]), Decimal(rand["vanzari_fara_tva"]), Decimal(preview["tva"])) == (363, 300, 63)
            cur.execute("UPDATE inregistrari SET status='validata' WHERE id=%s", (nid,))
            rez = stocuri_api.descarca_luna(c, schema, 2026, 10)
            assert [Decimal(rez[k]) for k in ("cmv", "adaos", "tva", "total_371")] == [60, 40, 21, 121], rez


def test_C484_defalcare_fara_cotele_datei_si_revenire(pagina):
    with contextmanager(firma_noua)() as firma:
        w = deschide(pagina, "raportz", firma=firma["nume"])
        w.locator("#z-natura").select_option("mixt")
        w.locator("#z-data").fill("2025-07-14")
        w.locator("#z-d-produse-5").fill("105")
        w.locator("#z-data").fill("")
        expect(w.locator("#z-defalcare [data-cota]:visible")).to_have_count(0)
        expect(w.locator("#z-salveaza")).to_be_disabled()
        cale = "**/facturi/numerotare?data=2026-10-25"
        pagina.route(cale, lambda route: route.fulfill(json={"cote_permise": None}))
        with pagina.expect_response(lambda r: "numerotare?data=2026-10-25" in r.url) as raspuns:
            w.locator("#z-data").fill("2026-10-25")
        assert raspuns.value.ok
        expect(w.locator("#z-defalcare [data-cota]:visible")).to_have_count(0)
        pagina.unroute(cale)
        w.locator("#z-data").fill("2026-10-26")
        expect(w.locator("#z-d-produse-21")).to_be_visible()
        expect(w.locator("#z-d-produse-5")).to_have_value("")


def test_C482_nota_istorica_cu_tva_direct_din_casa(pagina):
    with contextmanager(firma_noua)() as firma:
        w = deschide(pagina, "raportz", firma=firma["nume"])
        w.locator("#z-natura").select_option("marfuri")
        for camp, valoare in [("data", "2026-10-25"), ("nui", "8000000001"), ("nr", "0085"),
                              ("bonuri", 1), ("21", 121), ("num", 121)]:
            w.locator("#z-" + camp).fill(str(valoare))
        with pagina.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/horeca/raport-z")) as raspuns:
            w.locator("#z-salveaza").click()
        assert raspuns.value.ok
        nota = raspuns.value.json()["nota_id"]
        with db.get_conn(firma["schema"]) as conn, conn.cursor() as cur:
            # Convenția păstrată în test_flux_factura_f1_d: 5311 -> 707 net și 5311 -> 4427.
            cur.execute("UPDATE inregistrari_linii SET suma=100 WHERE inregistrare_id=%s AND cont_credit='707'", (nota,))
            assert cur.rowcount == 1
            cur.execute("UPDATE inregistrari_linii SET cont_debit='5311' WHERE inregistrare_id=%s AND cont_credit='4427'", (nota,))
            assert cur.rowcount == 1
            rand, = z_descarcare.lista_luna(conn, firma["schema"], 2026, 10)
            preview = z_descarcare.plan_stergere(cur, firma["schema"], nota)["z"]
            assert (Decimal(rand["incasat"]), Decimal(rand["vanzari_fara_tva"])) == (121, 100)
            assert (Decimal(preview["incasat"]), Decimal(preview["tva"])) == (121, 21)
