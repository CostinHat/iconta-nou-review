"""17.5-Z6 · AC1054, proba de ecran pe 8019: pagina principală, în HTML-ul servit fără JavaScript (GET /), are titlul cu «program de
contabilitate» și blocul static — ce este iConta, ce face, prețul conform Termenilor și «Ghiduri contabile», cu legăturile spre /ghid și spre
temele din cuprins; fiecare legătură răspunde 200; blocul se vede pe telefon și pe calculator."""
import re
from urllib.parse import urljoin

import pytest
import requests
from playwright.sync_api import expect

from conftest import BAZA


def _pagina():
    r = requests.get(BAZA + "/", timeout=30)
    assert r.status_code == 200 and r.headers.get("content-type", "").startswith("text/html"), r.status_code
    return r.text


def test_get_radacina_are_titlul_blocul_si_legaturile_care_raspund():
    h = _pagina()
    titlu = re.search(r"<title>(.*?)</title>", h, re.S).group(1)
    assert "program de contabilitate" in titlu, titlu
    bloc = re.search(r'<main id="despre-iconta">(.*?)</main>', h, re.S)
    assert bloc, "blocul static lipsește din GET /"
    b = bloc.group(1)
    assert "program de contabilitate" in b and "<h2>Ghiduri contabile</h2>" in b and "<h2>Preț</h2>" in b and "lei pe firmă" in b
    legaturi = re.findall(r'href="(/ghid[^"]*)"', b)
    assert "/ghid" in legaturi and any(x.startswith("/ghid/tema/") for x in legaturi), legaturi
    for x in legaturi + ["/public/termeni"]:
        assert requests.get(urljoin(BAZA, x), timeout=60).status_code == 200, x


@pytest.mark.parametrize("latime,inaltime", [(375, 812), (1366, 768)], ids=["telefon", "calculator"])
def test_blocul_se_vede_fara_javascript_pe_telefon_si_pe_calculator(browser, latime, inaltime):
    with browser.new_context(java_script_enabled=False, viewport={"width": latime, "height": inaltime}) as ctx, ctx.new_page() as pg:
        pg.goto(BAZA + "/", wait_until="domcontentloaded")
        bloc = pg.locator("#despre-iconta")
        expect(bloc).to_be_visible()
        expect(bloc.locator("h1")).to_contain_text("program de contabilitate")
        expect(bloc.get_by_role("heading", name="Ghiduri contabile")).to_be_visible()
        expect(bloc.get_by_role("link", name="Toate ghidurile contabile")).to_be_visible()
        cutie = bloc.bounding_box()
        assert cutie and cutie["width"] <= latime + 1, cutie                                     # încape pe lățimea ecranului
