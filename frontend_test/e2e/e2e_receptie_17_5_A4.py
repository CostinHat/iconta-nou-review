"""Parcursuri A4 pe copia de test. Transporturile de eroare sunt locale browserului."""
import os
from datetime import date
import re

import pytest
from playwright.sync_api import expect
from conftest import BAZA, Ecran, alege_perioada, alege_tipul, sesiune, sql
from core.mediu_test import verifica

TOP = ".fereastra-overlay:not(.fundal) "
F1, F2, F5 = "F1 Comert Stoc", "F2 Profit Amortizare", "F5 SRL Salariati"


@pytest.fixture
def ecran(browser,request):
    verifica(os.environ)
    with browser.new_context(viewport={"width":1366,"height":768},timezone_id="Europe/Bucharest",service_workers="block") as ctx:
        ctx.add_init_script(sesiune("dovada.71507@sesiuneab.test"))
        e=Ecran(ctx.new_page(),request.node.name)
        e.pg.set_default_timeout(7000)
        yield e
        e.captura()
        assert not e.erori and not e.cereri_rele,(e.erori,e.cereri_rele)


def firma(e,nume,card):
    e.firma(nume)
    e.pg.locator(TOP+card).click()
    return e.pg


def operatiune(e,nume,tip):
    pg=firma(e,nume,"#fa-operatiuni")
    b=pg.locator(f'[data-op="{tip}"]')
    b.wait_for(state="attached")
    if not b.is_visible():
        grup=b.locator("xpath=ancestor::*[contains(@class,'op-grup')][1]").get_attribute("data-grup")
        pg.locator(f'button.rap-tab[data-grup="{grup}"]').click()
    b.click()
    return pg


def declaratii(e,tip):
    pg=firma(e,F2,"#fa-declaratii")
    pg.locator("#dec-tip").wait_for(state="attached")
    alege_tipul(pg,tip,zona=TOP)
    return pg


@pytest.mark.parametrize("marime",[(1366,768),(603,590)])
@pytest.mark.parametrize("titlu,descriere",[("Declarații","D112"),("Închidere lună","Blocarea perioadei")])
def test_AC610_un_card_in_zi_de_zi(ecran,marime,titlu,descriere):
    pg=ecran.pg
    pg.set_viewport_size(dict(width=marime[0],height=marime[1]))
    ecran.firma(F1)
    def butoane(zona):
        return pg.locator(zona+" button:visible").filter(has=pg.get_by_text(titlu, exact=True))
    assert butoane("#fgc-zilnic").count()==1
    assert butoane("#fgc-termene").count()==0
    card=butoane("#fgc-zilnic")
    assert card.locator("img,svg").count() and descriere in card.inner_text()
    assert "firme-optiune" in card.get_attribute("class").split()
    card.click()
    assert titlu.casefold() in ecran.fereastra().casefold()


def test_AC429_regim_normal_PF(ecran):
    pg=operatiune(ecran,F1,"marja_turism")
    pg.locator("#op-calitate_client").select_option("PF",force=True)
    pg.locator("#op-intermediar").select_option("false",force=True)
    assert not pg.locator(TOP).get_by_text("Opțiune pentru regimul normal de TVA",exact=False).first.is_visible()


def test_AC435_semnal_pe_cash(ecran):
    ecran.acasa()
    pg=ecran.pg
    pg.locator('button.cab-card:has([data-cheie="consolidare"])').click()
    rand=pg.locator(TOP+".pf-frand").filter(has_text=F5)
    expect(rand).to_contain_text("20.000,00")
    # Text accesibil, tooltip ori semnal dedicat contului cash.
    avertismente=rand.evaluate("""e=>[e.innerText,...[...e.querySelectorAll('[title],[aria-label]')].map(n=>n.title||n.getAttribute('aria-label'))].join(' ')""")
    assert re.search(r"(cash|trezorerie|casă|banc[ăa]).{0,80}(negativ|creditor)|(negativ|creditor).{0,80}(cash|trezorerie|casă|banc[ăa])",avertismente,re.I), avertismente


@pytest.mark.parametrize("firma_,negativ",[(F5,True),(F1,False)])
def test_AC716_soldul_in_fereastra_casa(ecran,firma_,negativ):
    pg=firma(ecran,firma_,"#fa-casa")
    expect(pg.locator(TOP+".fereastra-corp")).to_contain_text(re.compile("sold final",re.I))
    text=ecran.fereastra()
    if negativ:
        assert "1.026,00" in text
        assert re.search(r"negativ|creditor",text,re.I),text
        assert pg.locator(TOP).get_by_role("button",name=re.compile("ciorn|not[aeă]|jurnal",re.I)).count()+pg.locator(TOP).get_by_role("link",name=re.compile("ciorn|not[aeă]|jurnal",re.I)).count()>0
    else:
        assert "568,46" in text and not re.search(r"sold (de casă )?negativ",text,re.I)


@pytest.mark.parametrize("tip",["d107","d207","d216","d205"])
def test_AC725_an_eligibil(ecran,tip):
    pg=declaratii(ecran,tip)
    an=pg.locator("#dec-an").input_value()
    if not an:
        continua=pg.locator("#dec-continua")
        assert continua.is_disabled() or continua.get_attribute("aria-disabled")=="true"
        assert re.search(r"eligibil|încheiat|înființ",ecran.fereastra(),re.I)
    else:
        assert 2026<=int(an)<=date.today().year


@pytest.mark.parametrize("tip",["d107","d207","d216","d307"])
def test_AC725_formular_gol(ecran,tip):
    pg=declaratii(ecran,tip)
    alege_perioada(pg,2026,zona=TOP)
    pg.locator("#dec-continua").click()
    b=pg.get_by_role("button",name=re.compile("Generează "+tip,re.I)).first
    b.wait_for()
    assert b.is_disabled() or b.get_attribute("aria-disabled")=="true"
    assert re.search("Completează|Adaugă",ecran.fereastra())


def test_AC722_confirmare_nula_inainte_de_coada(ecran):
    initial=sql("select data_infiintare,luna_preluare from tenant_9050.firma_profil where id=1")[0]
    sql("update tenant_9050.firma_profil set data_infiintare='2024-01-01',luna_preluare='2024-01-01' where id=1")
    try:
        pg=declaratii(ecran,"d101")
        alege_perioada(pg,2025,zona=TOP)
        pg.locator("#dec-continua").click()
        b=pg.locator("#dec-trimite")
        b.wait_for(state="attached",timeout=45000)
        text=ecran.fereastra()
        assert re.search(r"DUK|validat",text,re.I),text
        assert re.search(r"nul[ăa]|fără activitate",text,re.I),text
        assert b.is_disabled() or b.get_attribute("aria-disabled")=="true"
    finally:
        sql("update tenant_9050.firma_profil set data_infiintare=%s,luna_preluare=%s where id=1",initial)


@pytest.mark.parametrize("nume,tip,prima,a_doua",[(F2,"productie","obtinere","pic"),(F5,"asociati","dividend","imprumut")])
def test_AC724_dupa_refuzul_generarii(ecran,nume,tip,prima,a_doua):
    pg=operatiune(ecran,nume,tip)
    opt=pg.locator("#op-operatie")
    opt.select_option(prima,force=True)
    campuri={"data":"2026-11-20"}
    if tip=="productie":
        campuri.update(produs="Produs A4",um="buc",gestiune="Magazia A4",cantitate="1",cost_standard="100")
    else:
        campuri.update(numar_hotarare="A4",data_hotarare="2026-11-20",brut="100",an_situatii="2025",interimar="0",cu_plata="false",vot="unanimitate")
    for nume,val in campuri.items():
        camp=pg.locator("#op-"+nume)
        if camp.count():
            if camp.evaluate("e=>e.tagName==='SELECT'"):
                if camp.locator(f'option[value="{val}"]').count():
                    camp.select_option(val,force=True)
            else:
                camp.fill(val,force=True)
            camp.dispatch_event("change")
    actiune=pg.locator(TOP).get_by_role("button",name="Deschide Date firmă")
    with pg.expect_response(lambda r: r.request.method=="POST" and "/tenants/" in r.url and 400<=r.status<500, timeout=8000):
        pg.locator("#op-trimite").evaluate("e => e.click()")
    expect(pg.locator("#op-mesaj")).to_contain_text(re.compile("asociați|global.valor",re.I))
    expect(actiune.last).to_be_visible(timeout=5000)
    opt.select_option(a_doua,force=True)
    assert pg.locator("#op-operatie").input_value()==a_doua
    assert not actiune.count() or not any(b.is_visible() for b in actiune.all())


@pytest.mark.parametrize("ramura",["tipare","semafor","ai","capacitate","woo_ecran","control"])
@pytest.mark.parametrize("mesaj",["Detaliu A4","<b>Motiv A4</b>",""])
def test_AC612_motiv_si_rezerva(ecran,ramura,mesaj):
    pg=ecran.pg
    pg.goto(BAZA+"/")
    if ramura in ("tipare","semafor","ai"):
        for cheie,url,ok in [("tipare","**/tipare",{"are_date":True}),("semafor","**/asistenti/echipa/semafor",{"asistenti":[]}),("ai","**/tipare/ai",{})]:
            cod,corp=(422,{"detail":mesaj}) if ramura==cheie else (200,ok)
            def raspuns(status, data):
                def livreaza(route):
                    route.fulfill(status=status,json=data)
                return livreaza
            pg.route(url,raspuns(cod,corp))
        modul,functie="tipare","randeazaTipare"
    else:
        modul=ramura
        functie,url={"capacitate":("randeazaCapacitate","**/capacitate"),"woo_ecran":("ecranMagazin","**/woocommerce/config"),"control":("randeazaControl","**/control-fiscal")}[ramura]
        pg.route(url,lambda r:r.fulfill(status=422,json={"detail":mesaj}))
    pg.evaluate("""async ([mod,fn])=>{let p=document.createElement('main');p.id='probaA4';document.body.appendChild(p);let m=await import('/static/js/ecrane/'+mod+'.js');await m[fn](p,{setInapoi(){}},105779)}""",[modul,functie])
    zona=pg.locator("#probaA4")
    if ramura=="ai":
        with pg.expect_response(lambda r:r.url.endswith("/tipare/ai")):
            zona.locator("#tip-ai").evaluate("e=>e.click()")
    rezerva=re.compile(r"nu (s-a|s-au) putut|eroare 422",re.I)
    asteptat=mesaj or rezerva
    expect(zona).to_contain_text(asteptat,timeout=1400)
    if mesaj.startswith("<b>"):
        assert not zona.locator("b").filter(has_text="Motiv A4").count()


def test_AC731_data_clopotel(ecran):
    pg=ecran.pg
    date=[("2025-12-09T08:00:00","09.12.2025 08:00"),("2026-02-01T08:00:00","01.02.2026 08:00")]
    pg.route("**/notificari",lambda r:r.fulfill(json={"notificari":[dict(text="Martor A4",cand=d,citit=True) for d,_ in date]}))
    ecran.acasa()
    pg.locator("#nav-clopot").click()
    expect(pg.locator(".clopot-cand")).to_have_count(2)
    assert pg.locator(".clopot-cand").all_text_contents()==[v for _,v in date]


def test_AC656_politica_la_inregistrare(browser):
    with browser.new_context() as guest:
        pg=guest.new_page()
        pg.route("**/public/inregistrare",lambda r:r.fulfill(json={"deschisa":True}))
        pg.goto(BAZA+"/")
        for selector in ("#pagina-acces-btn","#acces-client-nou","#pr-continua"):
            pg.locator(selector).click()
        pg.locator("#reg-termeni").wait_for(state="attached")
        link=pg.locator("#acces-modal").get_by_role("link",name=re.compile(r"confidențialitate",re.I))
        assert link.count()==1
        raspuns=pg.request.get(BAZA+link.get_attribute("href")) if link.get_attribute("href").startswith("/") else pg.request.get(link.get_attribute("href"))
        assert raspuns.status==200 and "confidențialitate" in raspuns.text().lower()
