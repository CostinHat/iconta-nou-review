"""Receptor înghețat. Același document, aceeași navigare și aceleași aserțiuni înainte/după."""
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
import importlib.util
import pytest
from core.ceas_proba import MOMENT_REF

@pytest.fixture(scope="module")
def observatii(tmp_path_factory):
    from playwright.sync_api import sync_playwright
    from frontend_test.e2e.conftest import sesiune
    pachet=Path(os.environ["Z1_PACHET"]).resolve()
    spec=importlib.util.spec_from_file_location("parcurs_z1",pachet/"parcurs_17_5_Z1.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    baza=os.environ["PROBA_BAZA"]
    assert urlsplit(baza).hostname in ("localhost","127.0.0.1","::1")
    ctx=SimpleNamespace(lot="17.5-Z1",parcurgere=os.environ["Z1_ETAPA"],verificator="GPT",
                        pasi_json=str(pachet/"pasi_17_5_Z1.json"),
                        csv=str(tmp_path_factory.mktemp("oracol_z1")/"jurnal_verificare.csv"))
    with sync_playwright() as pw, pw.chromium.launch(executable_path=os.getenv("Z1_CHROMIUM")) as browser, browser.new_context() as context:
        context.clock.set_fixed_time(MOMENT_REF)
        context.add_init_script(sesiune("dovada.71507@sesiuneab.test"))
        pagina=context.new_page()
        pagina.goto(baza)
        rezultat=mod.factura_AC674(pagina,ctx)
        w=pagina.locator(".fereastra-overlay:not(.fundal)")
        titlu=w.locator(".fd-antet-sus h2").inner_text()
        stare=w.locator(".fd-antet-sus > h2 + .semne-ajutor + .fd-stare").inner_text().strip().casefold()
        return rezultat,titlu,stare


@pytest.mark.parametrize("indice,ident",[(0,"b.1"),(1,"b.2")],ids=["document","stare"])
def test_AC674_detaliu_factura(observatii,indice,ident):
    rezultat,titlu,ecuson=observatii
    randuri,stare=rezultat[indice]
    assert [r[0] for r in randuri]==[ident]
    if ident=="b.1":
        assert "M1-AC674" in titlu and stare=="trece", (titlu,randuri)
    else:
        assert ecuson=="emisă" and stare=="trece", (titlu,ecuson,randuri)
