"""AC248, controale de regresie pe răspuns populat și răspuns eșuat pentru toate cele trei câmpuri."""
from urllib.parse import parse_qs, urlsplit
import pytest
from e2e_fundatie_17_5_F15 import FIELDS, FIRM, TOP, choose

@pytest.mark.parametrize("scene", list(FIELDS))
@pytest.mark.parametrize("mode", ["populat","eroare"])
def test_ramurile_listei(browser, scene, mode):
    from conftest import BAZA, Ecran, sesiune, sql
    url = urlsplit(BAZA)
    assert url.hostname in ("localhost","127.0.0.1") and sql("select current_database()")==[("iconta_test",)]
    key,tab,field,value,target,req,empty_reason = FIELDS[scene]
    payload_key = {"obiect":"obiecte","factura":"facturi","trezorerie":"conturi"}[scene]
    entries = [dict(id=i,denumire="Probă "+str(i),document="Factură "+str(i),partener="Test F15",cont=str(5120+i),
                    data="2026-10-12",valoare=150,sold=150,zile=3) for i in [1,2]]
    for w,h in ((1366,768),(603,590)):
        with browser.new_context(viewport={"width":w,"height":h},service_workers="block") as ctx:
            ctx.add_init_script(sesiune("dovada.71507@sesiuneab.test"))
            seen=[]
            def intercept(rt):
                u=urlsplit(rt.request.url)
                if u.netloc!=url.netloc:return rt.abort()
                if u.path=="/tenants/105779/operatiuni-date" and parse_qs(u.query).get("ce")==[req]:
                    seen.append(rt.request.method)
                    return rt.fulfill(status=503,json={"detail":"Indisponibil în probă"}) if mode=="eroare" else rt.fulfill(json={payload_key:entries})
                return rt.continue_()
            ctx.route("**/*",intercept)
            pg=ctx.new_page();pg.set_default_timeout(12000)
            Ecran(pg,scene).firma(FIRM)
            pg.locator(TOP+"#fa-operatiuni").click()
            pg.locator(TOP+f'button[data-grup="{tab}"]').click()
            pg.locator(TOP+f'button[data-op="{key}"]').click()
            choose(pg,field,value)
            sel=pg.locator(TOP+"#op-"+target)
            loc=sel.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
            if mode=="eroare":
                err=loc.get_by_text("Lista nu s-a putut încărca — reîncearcă",exact=True).filter(visible=True)
                err.first.wait_for()
                assert sel.input_value()=="" and empty_reason not in loc.inner_text()
            else:
                pg.wait_for_function("s=>document.querySelector(s)?.querySelectorAll('option[value]:not([value=\"\"])').length===2",arg=TOP+"#op-"+target)
                choose(pg,target,"2")
                assert sel.input_value()=="2" and empty_reason not in loc.inner_text()
            assert seen and set(seen)=={"GET"}
