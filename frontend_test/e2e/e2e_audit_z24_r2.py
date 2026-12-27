"""Verifică etichetele din sinteză în browser, cu date sintetice."""
from pathlib import Path

from frontend_test.e2e.e2e_receptie_17_5_Z5 import navigator_z5, pagina  # noqa: F401


def test_AC457_2_sinteza(pagina):  # noqa: F811
    js = Path(__file__).resolve().parents[2] / "static/js/ecrane/cabinet.js"
    pagina.route("**/cabinet.js", lambda r: r.fulfill(content_type="text/javascript",
                 body=js.read_text() + "\nexport {randeazaSintezaAzi};"))
    pagina.route("**/centralizator?**", lambda r: r.fulfill(json={"totaluri": {"create": 1, "aprobate": 2}}))
    pagina.route("**/jurnal?**", lambda r: r.fulfill(json={"evenimente": []}))
    pagina.evaluate("async () => (await import('/static/js/ecrane/cabinet.js')).randeazaSintezaAzi(corp, {})")
    text = pagina.locator("#corp").inner_text().lower()
    assert "declarație pregătită" in text and "declarații validate" in text, text
