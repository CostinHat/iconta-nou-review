"""AC539. În lipsa istoricului, Control fiscal folosește profilul trimestrial al firmei F2."""
import pytest
from playwright.sync_api import expect
from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, window


@pytest.mark.parametrize(("luna", "trimestru"), [(10, "T3/2026"), (11, "T4/2026")],
                         ids=["octombrie-scadenta-T3", "noiembrie-T4"])
def test_ac539_fara_istoric_alege_perioada(browser, luna, trimestru):
    firma = "F2 Profit Amortizare SRL"
    tid, schema = sql("SELECT id, schema_name FROM public.tenants WHERE nume = %s", (firma,))[0]
    profil = sql(f'SELECT platitor_tva, tip_decont FROM "{schema}".firma_profil')[0]
    assert profil[0] and str(profil[1]).lower() in ("t", "trimestrial")
    assert sql(f"""SELECT count(*) FROM "{schema}".vector_fiscal_perioade WHERE obligatie = 'tva'""")[0][0] == 0
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test") as ctx, ctx.new_page() as pg:
        firm(pg, firma, "control")
        w = window(pg)
        w.locator("select.cf-luna-comparata").select_option(label=f"{luna}/2026")
        expect(w.locator("#cf-incrucisat")).to_contain_text(f"D300 {trimestru}", use_inner_text=True)
        raport = pg.evaluate("""([tid, luna]) => fetch('/control-fiscal/' + tid + '?an=2026&luna=' + luna, {headers: {
            Authorization: 'Bearer ' + sessionStorage.getItem('iconta_token')}}).then(r => r.json())""", [tid, luna])
        tva = raport["verificari_contabile"]["tva_incrucisat"]
        assert tva["perioada"] == trimestru, tva.get("perioada")
        if luna == 11 and tva["stare"] == "gri" and "nedepus" in str(tva["constatari"]):
            assert "T4/2026" in tva["limita"] and "Date firmă" in tva["limita"]
