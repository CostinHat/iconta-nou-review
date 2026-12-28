"""Recepție pe profilul sintetic al lotului, serial, în Chromium."""
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from conftest import alege_tipul, alege_perioada
from core.mediu_test import verifica
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, home, window

F1 = "F1 Comert Stoc SRL"
F7 = "F7 Preluare Test SRL"
TOP = ".fereastra-overlay:not(.fundal) "


@pytest.fixture
def pagina(browser):
    verifica(os.environ)
    email = os.environ["EMAIL_TEST"]
    with sesiune_izolata(browser, email, 1366, 768) as ctx:
        def local(route):
            if urlsplit(route.request.url).hostname in ("localhost", "127.0.0.1", "::1"):
                route.continue_()
            else:
                route.abort()
        ctx.route("**/*", local)
        with ctx.new_page() as pg:
            pg.set_default_timeout(12000)
            yield pg


def deschide(pg, card, pasi=(), firma=F1):
    firm(pg, firma, card)
    w = window(pg)
    for pas in pasi:
        if pas.startswith("text="):
            w.get_by_role("button", name=re.compile(pas[5:], re.I)).first.click()
        else:
            w.locator(pas).first.click()
    return w


def inactiv(b):
    return b.evaluate("""e => e.disabled || e.getAttribute('aria-disabled') === 'true'
                            || e.getAttribute('data-cadru-inactiv') === '1'""")


def declaratie(pg, tip, an):
    w = deschide(pg, "declaratii")
    w.locator("#dec-tip").wait_for(state="attached")
    alege_tipul(pg, tip, zona=TOP)
    alege_perioada(pg, an, zona=TOP)
    return w


@pytest.mark.parametrize("card,pasi,selector", [
    pytest.param('clienti',['text=Client nou'],'#cln-salveaza',id="AC578"),
    pytest.param('furnizori',['text=Furnizor nou'],'#fzn-salveaza',id="AC579"),
    pytest.param('registratura',['[data-selectie=rg]'],'#rg-add',id="AC582"),
    pytest.param('centrecost',['[data-selectie=cc]'],'#cc-add',id="AC583"),
    pytest.param('planconturi',['[data-analitic="101"]'],'#pcf-adauga',id="AC584"),
    pytest.param('contracte',['#c-nou'],'#c-salveaza',id="AC585"),
    pytest.param('etransport',['text=Adaugă transport'],'#et-genereaza',id="AC586"),
    pytest.param('facturi',['#fac-recurente', 'text=Șablon nou'],'#fr-salveaza',id="AC595"),
])
def test_formular_gol_arata_motivul(pagina,card,pasi,selector):
    w=deschide(pagina,card,pasi)
    b=w.locator(selector)
    b.wait_for()
    assert inactiv(b), (card,b.inner_text())
    expect(w).to_contain_text(re.compile("completeaz", re.I))
    if card in ("centrecost","registratura","planconturi"):
        cerute={"centrecost":[("#cc-nume","Centru sintetic")],
                "registratura":[("#rg-desc","Document sintetic")],
                "planconturi":[("#pcf-simbol","101.998"),("#pcf-denumire","Analitic sintetic")]}[card]
        for j,(camp,valoare) in enumerate(cerute):
            w.locator(camp).fill(valoare)
            if j<len(cerute)-1:
                assert inactiv(b),camp
        assert not inactiv(b),w.inner_text()
        w.locator(cerute[-1][0]).fill("   ")
        assert inactiv(b),w.inner_text()


@pytest.mark.parametrize("dim",[(603,590),(1366,768)])
def test_AC577_rezumat_citibil(pagina,dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w = deschide(pagina, "reginventar")
    rez=w.locator(".ds-rezumat-text").filter(has_text="2634").first
    rez.wait_for(state="attached")
    text = rez.inner_text()
    assert not re.search(r"verbale\.Lege|20OMFP", text), text
    assert rez.locator("br").evaluate_all("(bs)=>bs.every(b=>getComputedStyle(b).display!=='none')"), text
    assert "2634" in text and "82/1991" in text


def test_AC598_titlul_vectorului_incarcat(pagina):
    w = deschide(pagina,"import",firma=F7)
    pas=w.locator('[data-strat="vector_fiscal"]').first
    pas.wait_for()
    pagina.wait_for_load_state("networkidle")
    pas.click()
    w.locator("#vf-salveaza").wait_for()
    prima=w.locator("h2").first.inner_text()
    w=deschide(pagina,"import",firma=F7);w.locator('[data-strat="vector_fiscal"]').first.click();w.locator("#vf-salveaza").wait_for()
    assert "Vector fiscal" in prima and "Vector fiscal" in w.locator("h2").first.inner_text(),prima


def test_AC599_vector_fara_regim(pagina):
    w = deschide(pagina,"import",firma=F7)
    pas=w.locator('[data-strat="vector_fiscal"]').first
    pas.wait_for()
    pagina.wait_for_load_state("networkidle")
    pas.click()
    b = w.locator("#vf-salveaza")
    b.wait_for()
    expect(w.locator(".fereastra-jos")).to_contain_text(re.compile("regim",re.I))
    fara_regim=inactiv(b);motiv=bara_motiv(w)
    w.locator('#vf-regim [data-v="profit"]').click();w.locator('#vf-tva [data-v="nu"]').click()
    cere_ic=not w.locator("#vf-ic .vf-on").count();inainte_ic=inactiv(b)
    w.locator('#vf-ic [data-v="nu"]').click()
    assert not inactiv(b),bara_motiv(w)
    assert fara_regim and "regim" in motiv,(fara_regim,motiv)
    assert not cere_ic or inainte_ic


def test_AC600_motiv_in_bara(pagina):
    w = deschide(pagina, "facturi", ["#fac-primite", "#fp-manual"])
    assert inactiv(w.locator("#pm-valideaza"))
    expect(w.locator(".fereastra-jos")).to_contain_text(re.compile("furnizor",re.I))
    expect(w.locator(".fereastra-jos")).to_contain_text(re.compile("număr|data",re.I))
    text = " ".join(w.locator(".fj-motiv:visible,.fj-motiv-text:visible,#fj-motiv-text:visible,.bara-fixa:visible,.fj-bara:visible").all_inner_texts()).casefold()
    assert "furnizor" in text and ("număr" in text or "data" in text), text


@pytest.mark.parametrize("dim",[(610,599),(1366,768)])
def test_AC786_ajutor_furnizor(pagina,dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w = deschide(pagina, "furnizori", ["text=Furnizor nou"])
    assert re.search("furnizor", probeaza_ajutor(pagina,w,"furnizor"), re.I)


@pytest.mark.parametrize("complet",[False,True])
def test_AC814_ajutor_client(pagina,complet):
    w = deschide(pagina, "clienti", ["text=Client nou"],"F3 Intracomunitar SRL")
    salvari=posturi(pagina,"/clienti")
    if complet:
        for k,v in [("cui","14399840"),("nume","Client de probă"),("oras","Cluj")]:
            w.locator("#cln-"+k).fill(v)
    assert re.search("client", probeaza_ajutor(pagina,w,"client"), re.I)
    assert not salvari


def formular_special(pagina,tip):
    # [17.5-T] actualizat la AC1043 (core/declaratii_speciale.py:436): D393 nu se datorează în 2016–2025; anul 2026 e activ (termen 25.02.2027)
    an={"D101G":2025,"D108":2025,"D120":2025,"D130":2015,"D399":2020}.get(tip,2026)
    w=declaratie(pagina,tip.lower(),an)
    alegere=w.locator("#dec-sp-rasp")
    if alegere.input_value()!="true":
        w.locator('#dec-sp-intrebare button[data-valoare="true"]').click()
    w.locator("#dec-continua").click()
    b=w.get_by_role("button",name=re.compile("Generează "+tip+"$")).first
    b.wait_for()
    return w,b


# [17.5-T] actualizat la AC1047 / AC1043 (core/declaratii_speciale.py:49): ies D106, D119, D401 (declarațiile de stat), intră D392
@pytest.mark.parametrize("tip",("D101G","D108","D120","D130","D169","D169N","D213","D214","D392","D393","D395","D397","D399","D402","D403","D407"))
def test_AC776_actiuni_la_pasul_doi(pagina,tip):
    w,b=formular_special(pagina,tip)
    expect(w.locator("button.buton-primar:visible,button.fj-principal:visible")).to_have_count(1)
    primare=w.locator("button.buton-primar:visible,button.fj-principal:visible").all_inner_texts()
    adaugari=w.get_by_role("button",name=re.compile(r"^\+?\s*Adaugă")).all_inner_texts()
    # [17.5-T] actualizat la AC1043 (core/declaratii_speciale.py:203): D392 se calculează din facturi, rapoarte Z și chitanțe, deci nu cere nimic la pasul doi
    assert inactiv(b)==(tip!="D392") and len(primare)==1 and len(adaugari)==len(set(adaugari)), (tip,inactiv(b),primare,adaugari)


def probeaza_ajutor(pg,w,subiect):
    titlu=w.locator("h2").first
    link=titlu.locator("[data-ajutor]").or_(titlu.locator("xpath=following-sibling::*[1][contains(@class,'semne-ajutor')]").locator("[data-ajutor]"))
    assert link.count()==1 and link.is_visible(), ("Ajutor în titlu",titlu.inner_text(),link.count())
    def valori():
        return w.locator("input:not([type=hidden]),select,textarea").evaluate_all("(xs)=>xs.map(x=>[x.name||x.id,x.value,x.checked])")
    initial=valori()
    link.click()
    text=window(pg).locator(".aj-continut").first
    expect(text).to_be_visible()
    explicatie=text.inner_text()
    pg.keyboard.press("Escape")
    expect(titlu).to_be_visible()
    assert valori()==initial
    return explicatie


# [17.5-T] actualizat la AC1047 / AC1043 (core/declaratii_speciale.py:49): ies D106, D119, D401 (declarațiile de stat), intră D392
@pytest.mark.parametrize("tip",("D101G","D108","D120","D130","D169","D169N","D213","D214","D392","D393","D395","D397","D399","D402","D403","D407"))
@pytest.mark.parametrize("dim",[(610,599),(1366,768)])
def test_AC786_ajutorul_declaratiei_pastreaza_formularul(pagina,tip,dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w,_=formular_special(pagina,tip)
    assert re.search(tip, probeaza_ajutor(pagina,w,tip), re.I)


def test_AC424_refuz_medical_o_singura_data(pagina):
    w=deschide(pagina,"salariati",["text=Ionescu Vasile","text=Concediu medical","#cm-nou"],"F5 SRL Salariati SRL")
    w.locator("#cm-inceput").fill("2026-11-17")
    w.locator("#cm-sfarsit").fill("2026-11-16")
    w.locator('button[id^="cm-"]').filter(has_text=re.compile("alculeaz|alveaz|nregist")).last.click()
    mesaj="Data de sfârșit nu poate fi înaintea datei de început."
    expect(w).to_contain_text(mesaj)
    assert w.inner_text().count(mesaj)==1


@pytest.mark.parametrize("operatiune",['leasing', 'credit', 'asociati', 'avans', 'agricultor', 'necorporala', 'reevaluare', 'obiect_inv', 'provizion', 'productie', 'inventariere', 'tva_incasare', 'marja', 'marja_turism', 'taxare_inversa', 'agricultor_achizitie', 'aur', 'decont_valuta', 'achizitie_ic', 'vanzare_ic', 'import_ec', 'export_ec', 'decont', 'contract_special', 'bacsis', 'sponsorizare', 'subventie', 'chirie', 'perisabilitati', 'sgr', 'ong', 'lichidare'])
def test_AC589_data_initiala_a_operatiunii(pagina,operatiune):
    w=deschide(pagina,"operatiuni")
    b=w.locator(f"button[data-op={operatiune}]")
    if not b.is_visible():
        grup=b.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        w.locator(f'.rap-tab[data-grup="{grup}"]').click()
    b.click()
    data=w.locator("#op-data")
    # Sesiunea Chromium folosește ceasul înghețat al profilului.
    from core.ceas_proba import MOMENT_REF
    assert data.input_value() == MOMENT_REF.date().isoformat(), (operatiune,data.input_value())
    data.fill("2026-10-28")
    varianta=w.locator("#op-operatie:visible")
    if varianta.count():
        optiuni=varianta.locator("option").evaluate_all("os=>os.filter(o=>!o.disabled && o.value).map(o=>o.value)")
        alta=next((v for v in optiuni if v!=varianta.input_value()),None)
        if alta:
            varianta.select_option(alta,force=True)
            assert data.input_value()=="2026-10-28", operatiune



def test_AC592_asociat_incomplet(pagina):
    w=deschide(pagina,"datefirma",["button[data-fila=asociati]"])
    w.locator("#as-adauga").click()
    identitate = w.locator('input[id$="-cnp"]').last
    nume = w.locator('input[id^="as-"][id$="-nume"]').last
    nume.fill("Asociat sintetic Z1")
    identitate.fill("")
    identitate.blur()
    assert inactiv(w.locator("#df-salveaza")), w.inner_text()
    expect(w).to_contain_text(re.compile("CNP|CUI|identific", re.I))



@pytest.mark.parametrize("pas",["Istoric declarații","Articole și stoc inițial","Asociați","Mijloace fixe","Salariați","Solduri inițiale"])
@pytest.mark.parametrize("dim",[(610,599),(1366,768)])
def test_AC596_antet_separat(pagina,pas,dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w=deschide(pagina,"import",["text="+pas],F7)
    expect(w).to_contain_text("Încarcă")
    assert "SRLÎncarcă" not in w.inner_text(), w.inner_text()[:520]


def test_AC601_recipisa_si_data_lipsa(pagina):
    w=deschide(pagina,"control",[".cf-extern-btn"])
    buton=w.locator(".cf-extern-salveaza").first
    buton.wait_for()
    assert inactiv(buton), w.inner_text()


def test_AC602_caen_incomplet(pagina):
    w=deschide(pagina,"datefirma")
    x=w.locator("#df-caen")
    x.fill("12"); x.blur()
    assert inactiv(w.locator("#df-salveaza")), (x.input_value(),x.evaluate("e=>e.validationMessage"))


def test_AC603_o_singura_eroare_cui(pagina):
    home(pagina)
    pagina.locator("button.cab-card:has([data-cheie=firme])").click()
    w=window(pagina)
    w.locator("#opt-existente").click();w.locator("#firme-adauga").click()
    x=w.locator("#fn-cui");x.fill("12345678");x.blur()
    msg="CUI-ul 12345678 nu e valid"
    expect(w).to_contain_text(msg)
    de_cate_ori=w.inner_text().count(msg)
    x.fill("401002001");x.blur();expect(w).not_to_contain_text(msg)
    assert de_cate_ori==1,de_cate_ori


def test_AC604_suspendare_goala(pagina):
    w=deschide(pagina,"salariati",["text=Ionescu Vasile","text=^Suspendare"],"F5 SRL Salariati SRL")
    btn=w.locator("#susp-save")
    btn.wait_for()
    assert inactiv(btn) and w.locator("h2 [data-ajutor]").count()==1,w.inner_text()


def test_AC780_acelasi_titlu_dupa_realegere(pagina):
    firm(pagina,F1)
    home(pagina);pagina.locator("button.cab-card:has([data-cheie=firme])").click()
    w=window(pagina)
    w.get_by_role("button",name=re.compile("Migrare cabinet")).first.click()
    w.get_by_role("button",name=re.compile("Asociați")).first.click()
    gata=w.locator("#mig-alta-firma")
    lista=w.get_by_role("button",name=re.compile("F1 Comert"))
    gata.or_(lista).first.wait_for()
    if not gata.is_visible():
        lista.first.click()
    gata.wait_for()
    expect(w.locator("h2").first).to_contain_text("Asociați")
    titlu=w.locator("h2").first.inner_text()
    gata.click()
    w.get_by_text(F1,exact=True).last.click()
    assert w.locator("h2").first.inner_text()==titlu


def test_AC781_serie_o_singura_data(pagina):
    w=deschide(pagina,"parteneri",["#pt-fisa-cui-14399840"])
    expect(w).to_contain_text("F1A")
    assert not re.search(r"\bF1A\s+F1A\d+",w.inner_text()),w.inner_text()


def test_AC782_ambele_file_impun_judetul(pagina):
    w=deschide(pagina,"facturi",["#fac-emite"])
    for k,v in [("cui","14399840"),("nume","Partener sintetic"),("adresa","Strada A")]:
        w.locator("#em-"+k).fill(v)
    b=w.locator("#em-emite")
    a=inactiv(b);w.locator('button[data-fila=tva]').first.click()
    assert a and inactiv(b),(a,inactiv(b),w.inner_text())


@pytest.mark.parametrize("dim",[(603,590),(1366,768)])
def test_AC813_renunta_dimensiune_secundara(pagina,dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w=deschide(pagina,"acces",["#ac-btn-invita"],"F3 Intracomunitar SRL")
    b=w.locator("#ac-renunta")
    expect(b).to_have_accessible_name("Renunță la invitație")
    expect(b).to_be_visible()
    pagina.evaluate("() => new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")
    latime,zona=b.evaluate("e=>[e.getBoundingClientRect().width,e.closest('.fereastra-corp').getBoundingClientRect().width]")
    alaturi=b.evaluate("""e=>{const a=e.getBoundingClientRect(),c=document.querySelector('#ac-btn').getBoundingClientRect();return Math.min(a.bottom,c.bottom)>Math.max(a.top,c.top)}""")
    scrieri=posturi(pagina,"/client-acces")
    b.click();expect(w.locator("#ac-btn-invita")).to_be_visible()
    assert not scrieri
    assert latime < zona/2 and alaturi,(latime,zona,alaturi)


def test_AC817_email_invalid_inainte_de_clic(pagina):
    w=deschide(pagina,"facturi",["#fac-istoric"])
    for _ in range(4):
        b=w.locator("button[data-doc]").filter(has_text=re.compile("Emisă",re.I)).first
        if b.count():break
        w.get_by_role("button",name=re.compile("^← luna")).first.click()
        pagina.wait_for_timeout(300)
    b.click();w.locator("#fd-email").click()
    for val in ("","gresit"):
        w.locator("#fd-email-input").fill(val)
        assert inactiv(w.locator("#fd-email-send")), val


def test_AC580_ordin_gol_dupa_alegerea_partenerului(pagina):
    w=deschide(pagina,"compensari",["[data-selectie=cz]"])
    w.locator('#cz-partener option[value="14399840"]').wait_for(state="attached")
    w.locator("#cz-partener").select_option("14399840",force=True)
    expect(w.locator("#cz-tabel")).to_contain_text("1.210")
    assert w.locator("#cz-data").input_value() and not w.locator("#cz-numar").input_value()
    buton=w.locator("#cz-genereaza")
    assert inactiv(buton), w.inner_text()
    w.locator("#cz-numar").fill("Z1-PROBA")
    assert not inactiv(buton),w.inner_text()
    expect(w.locator("#cz-tabel")).to_contain_text("1.210")
    w.locator("#cz-numar").fill("")
    assert inactiv(buton), w.inner_text()

# Aceste probe folosesc exclusiv aplicația publicată și firmele sintetice ale recepției.
def bara_motiv(w):
    return " ".join(w.locator(".fereastra-jos .fj-motiv:visible,.fereastra-jos .bara-motiv:visible,.fereastra-jos [role=status]:visible").all_inner_texts()).casefold()


def alege(w, selector, valoare):
    element = w.locator(selector)
    if element.is_visible():
        element.select_option(valoare)
    else:
        grup = element.locator("..")
        buton = grup.locator(f'button[data-valoare="{valoare}"],button[data-val="{valoare}"]')
        if buton.count() and buton.first.is_visible():
            buton.first.click()
        else:
            element.select_option(valoare, force=True)


def posturi(pg, sufix):
    cereri = []
    pg.on("request", lambda r: cereri.append(r) if r.method == "POST" and urlsplit(r.url).path.endswith(sufix) else None)
    return cereri


@pytest.mark.parametrize("stare",["gol","numai_nume","complet","judet_sters"])
def test_AC578_bara_si_starea_dupa_fiecare_camp(pagina,stare):
    w=deschide(pagina,"clienti",["text=Client nou"])
    scrieri=posturi(pagina,"/clienti")
    if stare!="gol":
        w.locator("#cln-nume").fill("Client de probă")
        w.locator("#cln-oras").fill("Cluj")
        alege(w,"#cln-afiliat","false")
    if stare in ("complet","judet_sters"):
        alege(w,"#cln-judet","CJ")
    if stare=="judet_sters":
        alege(w,"#cln-judet","")
    motiv_judet=w.locator(".fereastra-jos").get_by_text(re.compile("județ",re.I)).last
    if stare=="complet":
        expect(motiv_judet).to_be_hidden()
    else:
        expect(motiv_judet).to_be_visible()
    stare_btn=inactiv(w.locator("#cln-salveaza"))
    motiv=bara_motiv(w)
    assert stare_btn==(stare!="complet"),(stare,stare_btn,motiv)
    assert ("județ" in motiv)==(stare!="complet"),(stare,motiv)
    assert bool(re.search("denumir|numele",motiv))==(stare=="gol"),(stare,motiv)
    assert not scrieri,stare


@pytest.mark.parametrize("identitate",["persoana_fizica","firma_cu_cui","cod_invalid"])
def test_AC579_AC781_identificare_si_actiunea_din_bara(pagina,identitate):
    w=deschide(pagina,"furnizori",["text=Furnizor nou"])
    b=w.locator("#fzn-salveaza");b.wait_for()
    scrieri=posturi(pagina,"/furnizori")
    def principale():
        actiuni=w.locator("button.buton-primar:visible,button.fj-principal:visible")
        expect(actiuni).to_have_count(1)
        expect(actiuni).to_contain_text("Salvează")
        return actiuni.all_inner_texts()
    la_deschidere=principale()
    w.locator("#fzn-nume").fill("Furnizor test")
    w.locator("#fzn-oras").fill("Cluj")
    alege(w,"#fzn-judet","CJ")
    cui={"persoana_fizica":"","firma_cu_cui":"14399840","cod_invalid":"12345678"}[identitate]
    w.locator("#fzn-cui").fill(cui);w.locator("#fzn-cui").blur()
    activ_complet=not inactiv(b)
    dupa=principale()
    w.locator("#fzn-nume").fill(" ")
    expect(w.locator(".fereastra-jos")).to_contain_text(re.compile("nume|denumir",re.I))
    motiv=bara_motiv(w)
    assert activ_complet==(identitate!="cod_invalid"),(identitate,activ_complet)
    assert inactiv(b) and re.search("nume|denumir",motiv),(identitate,motiv)
    assert all(len(actiuni)==1 and "Salvează" in actiuni[0] for actiuni in [la_deschidere,dupa]),(la_deschidere,dupa)
    assert w.locator(".fereastra-jos").get_by_role("button",name=re.compile("Salvează")).count()==1
    assert w.locator("#fzn-anaf").is_visible() and w.locator("#fzn-anaf").evaluate("e=>!e.matches('.buton-primar,.fj-principal')")
    assert not scrieri


@pytest.mark.parametrize("nume,continut", [("","Clauză"),("Contract","   "),("Contract","Textul convenit")])
def test_AC585_continut_editabil_si_numele(pagina,nume,continut):
    w=deschide(pagina,"contracte",["#c-nou"])
    w.locator("#c-nume").fill(nume);w.locator("#c-continut").fill(continut)
    b=w.locator("#c-salveaza")
    complet=bool(nume.strip() and continut.strip())
    assert inactiv(b)!=complet,(nume,continut,bara_motiv(w))
    if not complet:
        assert re.search("nume" if not nume else "text|conținut",bara_motiv(w)),bara_motiv(w)
    else:
        w.locator("#c-continut").fill("")
        assert inactiv(b) and re.search("text|conținut",bara_motiv(w)),bara_motiv(w)


@pytest.mark.parametrize("stare",["gol","data","recipisa","ambele"])
def test_AC601_recipisa_si_data_pe_rand_independent(pagina,stare):
    w=deschide(pagina,"control")
    deschide_rand=w.locator(".cf-extern-btn")
    deschide_rand.first.wait_for()
    tinta=w.locator('.cf-extern-btn[data-tip="d300"][data-an="2026"][data-luna="8"]')
    assert tinta.count()==1,"Profilul F1 trebuie să conțină D300 08/2026"
    b1=tinta.first
    cheie=[b1.get_attribute("data-"+k) for k in ("tip","an","luna")]
    alt=next(i for i in range(deschide_rand.count()) if [deschide_rand.nth(i).get_attribute("data-"+k) for k in ("tip","an","luna")]!=cheie)
    b1.click();deschide_rand.nth(alt).click()
    rand=b1.locator("xpath=ancestor::tr[1]")
    data=rand.locator("input[type=date]");rec=rand.locator("input[type=text]");btn=rand.locator(".cf-extern-salveaza")
    if stare in ("data","ambele"):data.fill("2026-09-10")
    if stare in ("recipisa","ambele"):rec.fill("R-2026-08-test")
    marcaje=[(x.get_attribute("id"),x.get_attribute("aria-label") or x.evaluate("e=>Array.from(e.labels||[],l=>l.textContent).join(' ')")) for x in (data,rec)]
    assert inactiv(btn)==(stare not in ("data","ambele")),(cheie,stare,btn.inner_text())
    assert inactiv(deschide_rand.nth(alt).locator("xpath=ancestor::tr[1]").locator(".cf-extern-salveaza"))
    assert all(i and w.locator('[id="'+i+'"]').count()==1 and cheie[0].lower() in et.lower() and cheie[1] in et for i,et in marcaje),marcaje
    assert "data" in marcaje[0][1].lower() and "recipis" in marcaje[1][1].lower()
    iduri=[i for i,_ in marcaje];rand.locator(".cf-extern-renunta").click();b1.click()
    assert [rand.locator("input[type="+t+"]").get_attribute("id") for t in ("date","text")]==iduri


@pytest.mark.parametrize("valoare",["12","4711",""])
def test_AC602_motivul_legat_de_camp_si_codul_valid(pagina,valoare):
    w=deschide(pagina,"datefirma");el=w.locator("#df-caen")
    scrieri=posturi(pagina,"/firma-profil/date")
    el.fill(valoare);el.blur()
    b=w.locator("#df-salveaza")
    motiv=el.evaluate("""e=>[...(e.getAttribute('aria-describedby')||'').split(' ').map(id=>document.getElementById(id)),...e.closest('label, .camp').querySelectorAll('[role=alert],.eroare-camp,.camp-eroare,.mesaj-eroare')].filter(n=>n&&n.getBoundingClientRect().width).map(n=>n.innerText).join(' ')""")
    if valoare=="12":
        assert inactiv(b) and re.search(r"4|patru",motiv), (valoare,motiv,bara_motiv(w))
    elif valoare:
        assert not inactiv(b) and not re.search(r"patru|4 cifre",motiv), (valoare,motiv,bara_motiv(w))
    else:
        assert not inactiv(b), "O valoare necompletată se păstrează la lipsuri, conform regulii fișei firmei"
    assert not scrieri


def test_AC602_scrierea_refuza_codul_scurt_fara_modificare(firma_documente):
    from core import db, firma_profil_api
    from e2e_bloc_b import _patron
    f=firma_documente
    uid=_patron()[0]
    def scrie(valoare):
        with db.get_conn(f["schema"]) as cn:
            return firma_profil_api.salveaza_date(cn,{"caen":valoare},tenant_id=f["tenant_id"],user_id=uid)
    def citeste():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT caen FROM firma_profil WHERE id=1")
            return c.fetchone()[0]
    valid=scrie("4711")
    assert valid["ok"] and citeste()=="4711",valid
    invalid=scrie("12")
    assert not invalid["ok"] and citeste()=="4711",invalid


@pytest.mark.parametrize("lipsa",["cod_scop","cod_tarifar","denumire","cantitate","um","greutate_neta","greutate_bruta","valoare_fara_tva","nr_vehicul","valid"])
def test_AC586_trei_bunuri_si_XML_manual(pagina,lipsa):
    from core.test_etransport_randuri_dinamice import FILL
    from xml.etree import ElementTree as ET
    w=deschide(pagina,"etransport",["text=Adaugă transport"])
    spv=posturi(pagina,"/etransport/trimite")
    alege(w,"#et-tip","30")
    w.locator("button[data-fila=partener]").click()
    for prefix,date in [("p",FILL["partener"]),("t",FILL["transport"])]:
        for cheie,val in date.items():
            w.locator(f"#{prefix}-{cheie}").fill("" if cheie==lipsa else val)
    w.locator("button[data-fila=locuri]").click()
    for prefix,d in [("s",FILL["start"]),("f",FILL["final"])]:
        for cheie,val in d.items():
            if cheie=="cod_judet":alege(w,f"#{prefix}-judet",val)
            else:w.locator(f"#{prefix}-{cheie}").fill(val)
    w.locator("button[data-fila=bunuri]").click()
    for i in range(3):
        if i:w.locator("#et-plus-bun").press("Enter")
        for cheie,val in FILL["bunuri"][0].items():
            v="" if i==1 and cheie==lipsa else val
            if cheie=="cod_scop":alege(w,f"#b{i}-{cheie}",v)
            else:w.locator(f"#b{i}-{cheie}").fill(v)
    b=w.locator("#et-genereaza")
    if lipsa!="valid":
        assert inactiv(b) and re.search(r"bun|cantitat|valoare|transport|vehicul|greutate|scop|tarifar|unitate|denumir",bara_motiv(w)),(lipsa,bara_motiv(w))
    else:
        assert not inactiv(b),bara_motiv(w)
        with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/etransport-xml")) as rezultat:
            b.click()
        r=rezultat.value
        assert r.ok,r.text()[:400]
        root=ET.fromstring(r.json()["xml"])
        bunuri=[e for e in root.iter() if e.get("denumireMarfa")==FILL["bunuri"][0]["denumire"]]
        assert len(bunuri)==3 and all(float(x.get("valoareLeiFaraTva"))==100 for x in bunuri),ET.tostring(root,encoding="unicode")[:1400]
    assert not spv


@pytest.mark.parametrize("stare",["neinceput","identitate_lipsa","cota_invalida","valid","scos"])
def test_AC592_randuri_si_modificare_pe_alta_fila(pagina,stare):
    w=deschide(pagina,"datefirma",["button[data-fila=asociati]"])
    initial=w.locator('input[id$="-nume"][id^="as-"]').evaluate_all("xs=>xs.map(e=>e.value)")
    cereri=posturi(pagina,"/asociati")
    w.locator("#as-adauga").click()
    i=len(initial)+1
    if stare!="neinceput":
        for cheie,v in {"nume":"Asociat sintetic","cnp":"" if stare=="identitate_lipsa" else "14399840",
                         "cota":"101" if stare=="cota_invalida" else "100","cota_beneficii":"100"}.items():
            w.locator(f"#as-{i}-{cheie}").fill(v)
        w.locator("#as-data-cesiune").fill("2026-11-10")
    if stare=="scos":w.locator(f'button[data-as-sterge="{i-1}"]').click()
    b=w.locator("#df-salveaza")
    if stare in ("identitate_lipsa","cota_invalida"):
        assert inactiv(b) and re.search("CNP|CUI|cot",bara_motiv(w),re.I),bara_motiv(w)
    else:
        w.locator("button[data-fila=contact]").click()
        camp=w.locator("#df-telefon");camp.fill("0212345678");camp.blur()
        assert not inactiv(b),bara_motiv(w)
        w.locator("button[data-fila=asociati]").click()
        prezente=w.locator('input[id$="-nume"][id^="as-"]').evaluate_all("xs=>xs.map(e=>e.value)")
        assert prezente[:len(initial)]==initial and (stare!="scos" or prezente==initial),prezente
    assert not cereri


# [17.5-T] actualizat la AC1047 / AC1043 (core/declaratii_speciale.py:49): ies D106, D119, D401 (declarațiile de stat), intră D392
@pytest.mark.parametrize("cod",("D101G","D108","D120","D130","D169","D169N","D213","D214","D392","D393","D395","D397","D399","D402","D403","D407"))
def test_AC776_motiv_contabil_si_activare_din_date(pagina,cod,record_property):
    from core import declaratii_speciale as sp
    from core.test_declaratii_speciale_17_5_K5 import _cazuri,_din_formular
    f=sp.SPECIALE[cod.lower()]
    # [17.5-T] actualizat la AC1043 (core/test_declaratii_speciale_17_5_K5.py:47): D392 n-are model manual (sumele vin din bază); formularul cere numai datele firmei
    _,_,_,martor=_cazuri()[cod.lower()] if cod!="D392" else (None,None,None,{"cif":"14399840","cod_CAEN":"6920","nume1":"Firma de probă SRL","adresa1":"Str. A 1, Cluj",
        "nume_declarant":"Pop","prenume_declarant":"Ion","functia_declarant":"Administrator"})
    date=_din_formular(martor,f["campuri"],f["liste"])
    w,b=formular_special(pagina,cod)
    motiv=bara_motiv(w)
    initial_inactiv=inactiv(b)
    def completeaza(model,prefix=""):
        for cheie,val in model.items():
            if isinstance(val,list):
                cale=prefix+cheie
                for i,sub in enumerate(val):
                    w.locator(f'[data-sp-plus="{cale}"]:visible').first.click()
                    completeaza(sub,cale+"."+str(i)+".")
            else:
                x=w.locator("#dec-sp-"+(prefix+cheie).replace(".","-"))
                if x.evaluate("e=>e.tagName")=="SELECT":alege(w,"#"+x.get_attribute("id"),str(val))
                else:x.fill(str(val))
    completeaza(date)
    if cod in ("D101G", "D108", "D120"):
        confirmare=w.get_by_role("checkbox",name="Confirm datele preluate")
        assert initial_inactiv and "confirm" in motiv and "date" in motiv, (cod,motiv)
        assert not confirmare.is_checked() and inactiv(b)
        confirmare.check()
        assert not inactiv(b), (cod,bara_motiv(w))
        confirmare.uncheck()
        assert inactiv(b) and "confirm" in bara_motiv(w).lower()
        confirmare.check()
        with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/declaratii/"+cod.lower()+"/valideaza"), timeout=150000) as cerere:
            b.click()
        raspuns=cerere.value
        assert raspuns.ok,(cod,raspuns.status,raspuns.text()[:400])
        rez=raspuns.json()
        assert rez["stare"]=="valid" and rez["xml_b64"],(cod,rez.get("stare"),rez.get("erori"),rez.get("temei"))
        import base64, hashlib
        from xml.etree import ElementTree
        xml=base64.b64decode(rez["xml_b64"], validate=True)
        assert ElementTree.fromstring(xml).tag and not rez["erori"], rez
        assert hashlib.sha256(xml).hexdigest()==rez["amprenta_xml"]
        assert "DUKIntegrator" in rez["temei"], rez["temei"]
        record_property("validator", rez["temei"])
        record_property("xml_sha256", rez["amprenta_xml"])
        return
    assert not inactiv(b),(cod,date,bara_motiv(w))
    if cod=="D392":   # [17.5-T] actualizat la AC1043 (core/declaratii_speciale.py:203): sumele vin din bază; butonul e activ de la început, fără motiv
        assert not initial_inactiv and not motiv.strip(),(cod,motiv)
        return
    # Mesajul contabil numește un câmp lipsă ori felul rândului, în limba interfeței.
    etichete=[c["eticheta"] for c in f["campuri"]]+[l["singular"] for l in f["liste"]]
    termeni={cuv[:5] for e in etichete for cuv in re.findall(r"[^\W\d_]{4,}",e.casefold())}
    assert initial_inactiv and any(t in motiv for t in termeni) and "[]" not in motiv,(cod,motiv,termeni)


@pytest.mark.parametrize("moneda",["RON","EUR"])
@pytest.mark.parametrize("lipsa",["judet","pret1","valid"])
def test_AC782_ambele_file_si_pretul_fiecarei_linii(pagina,moneda,lipsa):
    w=deschide(pagina,"facturi",["#fac-emite"])
    b=w.locator("#em-emite");b.wait_for()
    cereri=posturi(pagina,"/facturi/emite")
    for k,v in [("cui","14399840"),("nume","Partener sintetic"),("adresa","Strada A")]:
        w.locator("#em-"+k).fill(v)
    alege(w,"#em-moneda",moneda)
    for i in range(2):
        if i:w.locator("#em-add-linie").click()
        for k,v in [("descriere",f"Serviciu {i}"),("um","buc"),("cantitate","1"),("pret_unitar","" if lipsa=="pret1" and i else "100")]:
            w.locator(f"#em-l{i}-{k}").fill(v)
        alege(w,f"#em-l{i}-cota","21")
    w.locator("button[data-fila=tva]").click()
    w.locator("#em-oras").fill("Cluj")
    alege(w,"#em-judet","" if lipsa=="judet" else "CJ")
    asteptat=lipsa!="valid"
    for tab in ["factura","tva"]:
        w.locator("button[data-fila="+tab+"]").click()
        assert inactiv(b)==asteptat,(tab,moneda,lipsa,bara_motiv(w))
        if asteptat:
            assert ("județ" if lipsa=="judet" else "preț") in bara_motiv(w),(tab,lipsa,bara_motiv(w))
    assert not cereri


def test_AC604_motivul_randului_suspendarii(pagina):
    w=deschide(pagina,"salariati",["text=Ionescu Vasile","text=^Suspendare"],"F5 SRL Salariati SRL")
    w.locator("#susp-adauga").click()
    data=w.locator("input[id^=susp][id$='-inceput']").last
    data.fill("2026-11-12")
    sf=w.locator("input[id^=susp][id$='-sfarsit']").last
    sf.fill("2026-11-13")
    b=w.locator("#susp-save")
    motiv=bara_motiv(w)
    assert inactiv(b) and re.search("rând|suspend|tip|temei",motiv),motiv
    alege(w,"#susp0-tip","cfp");w.locator("#susp0-temei").fill("Cererea 3/2026")
    assert not inactiv(b),bara_motiv(w)
    assert re.search("suspend|concediu",probeaza_ajutor(pagina,w,"suspendare"),re.I)
    assert data.input_value()=="2026-11-12" and sf.input_value()=="2026-11-13"

@pytest.fixture
def firma_documente():
    from conftest import firma_noua
    from e2e_bloc_b import _asigura_serie
    for f in firma_noua():
        _asigura_serie(f)
        yield f


@pytest.mark.parametrize("platitor",[False,True],ids=["scutita","TVA"])
def test_AC595_sablon_complet_si_o_singura_scriere(pagina,firma_documente,platitor):
    from core import db
    f=firma_documente
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=%s, cont_venit_implicit='704' WHERE id=1",(platitor,))
        c.execute("INSERT INTO produse (denumire,um,pret_unitar,cota_tva,sursa,confirmat) VALUES ('Servicii de consultanță','ore',100,%s,'manual',true)",(21 if platitor else 0,))
    w=deschide(pagina,"facturi",["#fac-recurente","text=Șablon nou"],f["nume"])
    scrieri=posturi(pagina,"/facturi-recurente")
    for k,v in [("cui","14399840"),("nume","Partener Z1"),("l0-descriere","Servicii de consultanță"),("l0-um","ore"),("zi","5"),("scadenta","15"),("inceput","2026-10-01")]:
        w.locator("#fr-"+k).fill(v)
    alege(w,"#fr-moneda","RON");w.locator("#fr-pana button[data-val=oprire]").click()
    w.locator("#fr-mod button[data-val=ciorna]").click()
    if platitor:alege(w,"#fr-l0-cota","21")
    b=w.locator("#fr-salveaza")
    initial=inactiv(b);pret=w.locator("#fr-l0-pret_unitar");pret.fill("100")
    contine=w.locator("#fr-l0-cantitate").input_value()
    stari={}
    for k in ("nume","l0-descriere","cui"):
        camp=w.locator("#fr-"+k);bun=camp.input_value()
        camp.fill("12345678" if k=="cui" else "")
        camp.blur()
        stari[k]=(inactiv(b),bara_motiv(w))
        camp.fill(bun);camp.blur()
    if platitor:alege(w,"#fr-l0-cota","21")
    assert float(contine)==1
    assert not inactiv(b) and not scrieri,(platitor,bara_motiv(w))
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/facturi-recurente")) as rez:
        b.click()
    assert rez.value.ok and len(scrieri)==1,rez.value.text()[:400]
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT linii FROM facturi_recurente WHERE tert_cui='14399840'")
        randuri=c.fetchall()
    assert len(randuri)==1 and len(randuri[0][0])==1,randuri
    linie=randuri[0][0][0]
    assert float(linie["pret_unitar"])==100 and float(linie["cota_tva"])==(21 if platitor else 0),linie
    assert initial and all(inact and motiv for inact,motiv in stari.values()),(initial,stari)


@pytest.mark.parametrize("dim",[(610,599),(1366,768)])
@pytest.mark.parametrize("loc",["factura_primita","bon_fiscal","lista_asociati"])
def test_AC786_ajutorul_pe_document_si_lista_firmelor(pagina,firma_documente,loc,dim):
    from core import db
    from e2e_facturi_17_5_K1 import _de_validat,_deschide
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    pid=None
    try:
        if loc=="factura_primita":
            schema,pid,numar=_de_validat([("Servicii Z1","100",21)])
            w=_deschide(pagina,pid)
            assert numar in w.inner_text()
        elif loc=="bon_fiscal":
            f=firma_documente
            with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
                c.execute("INSERT INTO bonuri(comerciant,numar_document,total,data,status) VALUES('Martor Z1','0047',121,'2026-11-18','de_verificat')")
            w=deschide(pagina,"bonuri",firma=f["nume"])
            w.get_by_role("button",name=re.compile("Martor Z1")).click()
            expect(w.locator("h2").first).to_contain_text("0047")
        else:
            home(pagina);pagina.locator("button.cab-card:has([data-cheie=firme])").click()
            w=window(pagina);w.get_by_role("button",name=re.compile("Migrare cabinet")).first.click()
            w.get_by_role("button",name=re.compile("Asociați")).first.click()
            schimba=w.locator("#mig-alta-firma")
            lista=w.get_by_role("button",name=re.compile("F1 Comert"))
            schimba.or_(lista).first.wait_for()
            if schimba.is_visible():schimba.click()
            expect(lista.first).to_be_visible()
        termen={"factura_primita":"factur","bon_fiscal":"bon","lista_asociati":"asocia"}[loc]
        assert termen in probeaza_ajutor(pagina,w,termen).casefold(),loc
    finally:
        if pid is not None:
            with db.get_conn(schema) as cn,cn.cursor() as c:
                c.execute("DELETE FROM efactura_primite WHERE id=%s",(pid,))


@pytest.mark.parametrize("cale",["istoric","scadentar"])
def test_AC817_adresa_pe_ambele_drumuri(pagina,firma_documente,cale):
    from core import db
    from core.test_lot10_tva_incasare import _factura
    from core.ceas_proba import MOMENT_REF
    f=firma_documente
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        fid=_factura(c,"Z1-001",MOMENT_REF.date().isoformat(),"emisa",100,21)
        c.execute("UPDATE facturi SET data_scadenta=data_emitere WHERE id=%s",(fid,))
    w=deschide(pagina,"facturi",["#fac-"+cale],f["nume"])
    w.locator(f'button[data-id="{fid}"]').first.click()
    w.locator("#fd-email").click()
    inp=w.locator("#fd-email-input");b=w.locator("#fd-email-send")
    dest="receptie-z1@example.invalid"
    scrieri=posturi(pagina,f"/facturi/{fid}/email")
    observat=[]
    for valoare in ["","gresit",dest,""]:
        inp.fill(valoare);inp.blur()
        observat.append((inactiv(b),bara_motiv(w)))
    assert not scrieri
    from pathlib import Path
    from uuid import uuid4
    import json
    cutie=Path(os.environ["ICONTA_EMAIL_CUTIE"])
    dest=f"z1-{uuid4().hex}@example.invalid"
    inp.fill(dest)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith(f"/facturi/{fid}/email")) as raspuns:
        b.click()
    assert raspuns.value.ok and len(scrieri)==1 and scrieri[0].post_data_json["email"]==dest,raspuns.value.text()[:240]
    primite=[json.loads(path.read_text()) for path in cutie.glob("*"+re.sub(r"[^a-zA-Z0-9]", "_",dest)+".json")]
    assert len(primite)==1 and primite[0]["catre"]==dest and "Z1-001" in primite[0]["subiect"],primite
    assert [s for s,_ in observat]==[True,True,False,True],(cale,observat)
    assert all(re.search("adres|e-?mail",observat[i][1],re.I) for i in [0,1,3]),observat

@pytest.mark.parametrize("operatiune",["taxare_inversa","lichidare","reevaluare","achizitie_ic"])
def test_AC424_refuz_operatiune_o_data_si_fara_nota(pagina,patron,firma_documente,operatiune):
    from e2e_lot13_ops import _ultima,_note_noi,_solduri_si_asociati
    f=firma_documente
    from core import db
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET luna_preluare='2026-09-30',platitor_tva=true WHERE id=1")
    w=deschide(pagina,"operatiuni",firma=f["nume"])
    opt=w.locator(f'button[data-op="{operatiune}"]')
    if not opt.is_visible():
        grup=opt.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        w.locator(f'.rap-tab[data-grup="{grup}"]').click()
    opt.click()
    date={
        "taxare_inversa":[("furnizor_cui","31654471"),("furnizor_nume","Furnizor probă"),("numar","Z1-1"),("categorie","telefoane"),("valoare","10000"),("cont_destinatie","371"),("cota","21")],
        "lichidare":[("operatie","partaj")],
        "reevaluare":[("operatie","surplus"),("suma","-20")],
        "achizitie_ic":[("moneda","RON"),("cod_tva_furnizor","DE12"),("numar","Z1-DE"),("cont_destinatie","628"),("tip","servicii"),("data_faptului_generator","2026-11-18"),("furnizor_nume","Lieferant Test"),("valoare","100"),("cota","21")],
    }
    def pune(k,v):
        el=w.locator("#op-"+k)
        if el.evaluate("e=>e.tagName")=="SELECT":alege(w,"#op-"+k,v)
        else:el.fill(v)
        el.dispatch_event("change")
    for k,v in [("data","2026-11-18"),*date[operatiune]]:pune(k,v)
    inainte=_ultima(f)
    buton=w.locator("#op-trimite")
    if not inactiv(buton):
        with pagina.expect_response(lambda r:r.request.method=="POST" and "/tenants/" in r.url) as raspuns:
            buton.click()
        if raspuns.value.ok:
            raise RuntimeError(f"Tranzacția martor pentru {operatiune} trebuia refuzată: {raspuns.value.text()[:280]}")
    expresie={"taxare_inversa":r"sub pragul de",
              "lichidare":r"nu e nimic de împărțit","reevaluare":r"pozitiv|mai mare (?:decât|ca) zero","achizitie_ic":r"codul.*DE|cod.*TVA.*invalid|Germania"}[operatiune]
    expect(w).to_contain_text(re.compile(expresie,re.I))
    # Căutăm textul efectiv vizibil, nu copiile ascunse pentru accesibilitate.
    fragmente=[x.strip() for x in w.inner_text().splitlines() if re.search(expresie,x,re.I)]
    assert len(fragmente)==1,(operatiune,fragmente)
    assert _note_noi(f,inainte)==[],operatiune
    if operatiune=="lichidare":
        _solduri_si_asociati(patron,f)
        opt_file=w.locator("#op-data");opt_file.fill("2026-11-19");opt_file.dispatch_event("change")
    elif operatiune=="reevaluare":pune("suma","20")
    elif operatiune=="achizitie_ic":pune("cod_tva_furnizor","DE136695976")
    else:pune("valoare","30000")
    expect(w).not_to_contain_text(fragmente[0])
    assert _note_noi(f,inainte)==[]


def test_AC424_furnizor_cnp_refuz_si_corectie(pagina,firma_documente):
    from core import db
    f=firma_documente
    w=deschide(pagina,"furnizori",["text=Furnizor nou"],f["nume"])
    nume="Furnizor pentru refuz Z1"
    def numara():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT COUNT(*) FROM furnizori WHERE nume=%s",(nume,))
            return c.fetchone()[0]
    w.locator("#fzn-nume").fill(nume);alege(w,"#fzn-judet","CJ")
    cod=w.locator("#fzn-cui");cod.fill("1900101010019");cod.blur()
    b=w.locator("#fzn-salveaza")
    if not inactiv(b):b.click()
    mesaj=re.compile("cifra de control|CNP.{0,30}(?:valid|corect)",re.I)
    expect(w).to_contain_text(mesaj)
    caz=[x.strip() for x in w.inner_text().splitlines() if mesaj.search(x)]
    assert len(caz)==1 and numara()==0,(caz,numara())
    cod.fill("14399840");cod.blur()
    expect(w).not_to_contain_text(caz[0])
    assert numara()==0


def test_AC424_corectarea_certificatului_stinge_refuzul(pagina):
    w=deschide(pagina,"salariati",["text=Ionescu Vasile","text=Concediu medical","#cm-nou"],"F5 SRL Salariati SRL")
    modificari=posturi(pagina,"/concedii-medicale")
    w.locator("#cm-inceput").fill("2026-11-17")
    w.locator("#cm-sfarsit").fill("2026-11-16")
    b=w.locator('button[id^="cm-"]').filter(has_text=re.compile("alculeaz|alveaz|nregist")).last
    if not inactiv(b):b.click()
    mesaj="Data de sfârșit nu poate fi înaintea datei de început."
    expect(w).to_contain_text(mesaj)
    w.locator("#cm-sfarsit").fill("2026-11-18");w.locator("#cm-sfarsit").blur()
    expect(w).not_to_contain_text(mesaj)
    assert not modificari

@pytest.mark.parametrize("extins",[False,True])
@pytest.mark.parametrize("dim",[(603,590),(1366,768)])
def test_AC577_limitele_frazelor_in_rezumat_si_detalii(pagina,extins,dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w=deschide(pagina,"reginventar")
    rez=w.locator(".ds-rezumat-text").filter(has_text="2634").first
    expect(rez).to_be_visible()
    if extins:
        rez.locator("..").get_by_role("button",name="detalii").click()
        text=rez.locator("xpath=../following-sibling::*[1]").inner_text()
    else:text=rez.inner_text()
    assert re.search(r"verbale\.\s+Lege",text) and re.search(r"art\.\s*20\s+OMFP",text),text
    assert "2634" in text and "82/1991" in text


def test_AC600_factura_completa_aratata_inaintea_confirmarii(pagina,firma_documente):
    w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"],firma_documente["nume"])
    scrise=posturi(pagina,"/facturi-primite/manual")
    b=w.locator("#pm-valideaza")
    if not inactiv(b):b.click()
    assert not pagina.locator("#ca-ok").is_visible() and not scrise
    initial=bara_motiv(w)
    w.locator("#pm-cui").fill("14399840")
    w.locator("#pm-furnizor").fill("DANTE INTERNATIONAL SA")
    w.locator("#pm-numar").fill("Z1-123")
    w.locator("#pm-data").fill("2026-11-18");w.locator("#pm-data").dispatch_event("change")
    w.locator("#pm-l1-cota option[value='21']").wait_for(state="attached")
    for k,v in [("descriere","Servicii"),("cantitate","2"),("um","buc"),("pret","50")]:
        w.locator("#pm-l1-"+k).fill(v)
    alege(w,"#pm-l1-cota","21");w.locator("#pr-cont").fill("628")
    assert all(v in w.locator("#pm-total").inner_text() for v in ("100,00","21,00","121,00"))
    assert not inactiv(b) and w.locator("#pm-verifica").is_visible() and not scrise
    assert len(w.locator(".fereastra-jos").get_by_role("button",name=re.compile("Validează")).all())==1
    assert "furnizor" in initial and "număr" in initial and not re.search("completeaz",bara_motiv(w)),(initial,bara_motiv(w))


def test_AC776_D169N_aceeasi_denumire_in_lista_si_cautare(pagina):
    from pathlib import Path
    import json
    w=declaratie(pagina,"d169n",2026)
    titlu=w.locator("#dec-tip option:checked").inner_text().split(" · ",1)[0].strip()
    catalog=json.loads((Path(__file__).resolve().parents[2]/"core/catalog_ecrane.json").read_text())
    lista=[x["titlu"] for sect in catalog for x in sect.get("functii",[]) if x.get("tip")=="d169n"]
    assert lista==[titlu],(titlu,lista)


@pytest.mark.parametrize("directie", ["intrare", "iesire"])
def test_AC582_schimbarea_tipului_si_salvare_fara_partener(pagina, firma_documente, directie):
    from core import db
    f = firma_documente
    w = deschide(pagina, "registratura", ["[data-selectie=rg]"], f["nume"])
    alege(w, "#rg-dir", "iesire" if directie == "intrare" else "intrare")
    alege(w, "#rg-dir", directie)
    w.locator("#rg-data").fill("2026-11-03")
    b = w.locator("#rg-add")
    inactiv_gol = inactiv(b)
    if not b.is_disabled():
        b.click()
    with db.get_conn(f["schema"]) as cn, cn.cursor() as c:
        c.execute("SELECT COUNT(*) FROM registratura")
        assert c.fetchone()[0] == 0
    assert w.locator("#rg-part").input_value() == ""
    w.locator("#rg-desc").fill("Recepție schimbare " + directie)
    assert not inactiv(b), w.inner_text()
    with pagina.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/registratura")) as scriere:
        b.click()
    assert scriere.value.ok
    with db.get_conn(f["schema"]) as cn, cn.cursor() as c:
        c.execute("SELECT directie, data::text, descriere, partener FROM registratura")
        assert c.fetchall() == [(directie, "2026-11-03", "Recepție schimbare " + directie, None)]
    assert inactiv_gol, "După schimbarea direcției, descrierea goală lasă acțiunea disponibilă"


def test_AC584_numai_denumirea_nu_permite_adaugarea(pagina):
    w = deschide(pagina, "planconturi", ['[data-analitic="101"]'])
    w.locator("#pcf-simbol").fill("")
    w.locator("#pcf-denumire").fill("Denumire fără simbol")
    assert inactiv(w.locator("#pcf-adauga")) and "simbol" in bara_motiv(w), w.inner_text()


def test_AC584_analitic_valid_apoi_dublura_pastreaza_prima_denumire(pagina, firma_documente):
    from core import db
    f = firma_documente
    w = deschide(pagina, "planconturi", ['[data-analitic="101"]'], f["nume"])
    simbol, b = "101.998", w.locator("#pcf-adauga")
    w.locator("#pcf-simbol").fill(simbol)
    w.locator("#pcf-denumire").fill("Analitic inițial")
    assert not inactiv(b)
    with pagina.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/plan-conturi")) as prima:
        b.click()
    assert prima.value.ok
    expect(w.locator("#pcf-simbol")).to_have_value("")
    w.locator("#pcf-simbol").fill(simbol)
    w.locator("#pcf-denumire").fill("A doua denumire")
    if not inactiv(b):
        b.click()
    expect(w).to_contain_text(re.compile("există deja|deja exist|același simbol|duplicat|deja în", re.I))
    with db.get_conn(f["schema"]) as cn, cn.cursor() as c:
        c.execute("SELECT denumire FROM plan_conturi WHERE simbol=%s", (simbol,))
        assert c.fetchall() == [("Analitic inițial",)]


def test_AC603_numara_mesajul_la_reincercare_si_firmele_dupa_refuz(pagina):
    from core import db
    home(pagina)
    pagina.locator("button.cab-card:has([data-cheie=firme])").click()
    w = window(pagina)
    w.locator("#opt-existente").click()
    w.locator("#firme-adauga").click()
    with db.get_conn() as cn, cn.cursor() as c:
        c.execute("SELECT id FROM public.tenants WHERE cui='12345678' ORDER BY id")
        inainte = c.fetchall()
    cui = w.locator("#fn-cui")
    mesaj = "CUI-ul 12345678 nu e valid"
    aparitii = []
    for incercare in range(2):
        cui.fill("")
        cui.fill("12345678")
        cui.blur()
        expect(w).to_contain_text(mesaj)
        b = w.locator("#fn-salveaza")
        if not b.is_disabled():
            b.click()
        aparitii.append(w.inner_text().count(mesaj))
    with db.get_conn() as cn, cn.cursor() as c:
        c.execute("SELECT id FROM public.tenants WHERE cui='12345678' ORDER BY id")
        assert c.fetchall() == inainte
    cui.fill("401002001")
    cui.blur()
    expect(w).not_to_contain_text(mesaj)
    assert aparitii == [1, 1], aparitii


@pytest.mark.parametrize("numar", [17, 16, 14, 13])
def test_AC781_acelasi_numar_in_fisa_scadentar_si_casa(pagina, numar):
    from core import db
    with db.get_conn() as cn, cn.cursor() as c:
        c.execute("SELECT schema_name FROM public.tenants WHERE nume=%s", (F1,))
        schema = c.fetchone()[0]
    with db.get_conn(schema) as cn, cn.cursor() as c:
        c.execute("SELECT id, serie, numar FROM facturi WHERE tert_cui='14399840' AND numar=%s", ("F1A" + str(numar),))
        fid, serie, numar_sursa = c.fetchone()
    assert numar_sursa == serie + str(numar)
    w = deschide(pagina, "parteneri", ["#pt-fisa-cui-14399840"])
    rand = w.locator("#pp-documente tbody tr").filter(has_text=re.compile(r"Factură emisă")).filter(
        has_text=re.compile(r"F1A(?:\s*(?:nr\.?\s*)?)?" + str(numar) + r"\b"))
    expect(rand).to_have_count(1)
    afisat = rand.locator("td").nth(2).inner_text().strip()
    w = deschide(pagina, "facturi", ["#fac-scadentar"])
    w.locator("#sc-lista").wait_for()
    scadentar = w.locator(f'#sc-lista [data-id="{fid}"].sc-fact-btn').all_inner_texts()
    w = deschide(pagina, "casa", ["#c-toggle"])
    alege(w, "#c-cat", "incasare_client")
    w.locator("#c-cui").fill("14399840")
    w.locator("#c-cui").blur()
    expect(w.locator("#c-facturi")).to_contain_text("DANTE")
    casa = w.locator(f'#c-facturi label:has([data-cf="{fid}"])').all_inner_texts()
    asteptare = w.locator("#c-facturi .c-fact-asteptare").all_inner_texts()
    model = re.compile(r"\bF1A(?:\s*(?:nr\.?\s*)?)?" + str(numar) + r"\b", re.I)
    if numar == 13:
        assert not scadentar and not casa and not any(model.search(t) for t in asteptare), (scadentar, casa, asteptare)
        istoric = deschide(pagina, "facturi", ["#fac-istoric"])
        doc = istoric.locator(f'.fac-frand-btn[data-id="{fid}"]')
        for _ in range(4):
            istoric.locator("#fac-prev").wait_for()
            if doc.count():
                break
            if istoric.locator("#fac-mai-multe").is_visible():
                istoric.locator("#fac-mai-multe").click()
                if doc.count():
                    break
            with pagina.expect_response(lambda r: "/facturi?" in r.url and r.request.method == "GET"):
                istoric.locator("#fac-prev").click()
        expect(doc).to_have_count(1)
        assert doc.get_attribute("data-doc") == numar_sursa and model.search(doc.inner_text()), doc.inner_text()
    else:
        assert len(scadentar) == len(casa) == 1 and all(model.search(t) for t in scadentar + casa), (scadentar, casa)
    assert model.fullmatch(afisat), (numar_sursa, afisat, scadentar, casa, asteptare)


def _apasa_buton(pg, buton):
    """Clic fizic, inclusiv pe un buton HTML nativ inactiv."""
    buton.scroll_into_view_if_needed()
    drept = buton.bounding_box()
    pg.mouse.click(drept["x"] + drept["width"]/2, drept["y"] + drept["height"]/2)
    pg.wait_for_load_state("networkidle")


def test_AC580_audit3_motiv_inaintea_clicului_si_zero_generari(pagina):
    w = deschide(pagina, "compensari", ["[data-selectie=cz]"])
    w.locator('#cz-partener option[value="14399840"]').wait_for(state="attached")
    alege(w, "#cz-partener", "14399840")
    expect(w.locator("#cz-tabel")).to_contain_text("1.210")
    perechi = w.locator("#cz-tabel").inner_text()
    b = w.locator("#cz-genereaza")
    initial = bara_motiv(w)
    cereri = posturi(pagina, "/compensari")
    _apasa_buton(pagina, b)
    assert len(cereri) == 0, [r.url for r in cereri]
    assert re.search(r"num[ăa]r|ordin", initial), initial
    w.locator("#cz-numar").fill("Z1-ORDIN")
    assert not inactiv(b) and w.locator("#cz-tabel").inner_text() == perechi


def test_AC589_audit3_redeschiderea_propune_data_de_lucru(pagina):
    from core.ceas_proba import MOMENT_REF
    w = deschide(pagina, "operatiuni")
    op = w.locator("button[data-op=avans]")
    op.click()
    data = w.locator("#op-data")
    data.fill("2026-10-28")
    alege(w, "#op-operatie", "avans_platit")
    assert data.input_value() == "2026-10-28"
    w.locator("#op-renunta").click()
    op.click()
    assert data.input_value() == MOMENT_REF.date().isoformat(), data.input_value()


@pytest.mark.parametrize("stare", ["fara_raspuns", "numai_regim"])
def test_AC599_audit3_zero_salvari_si_trei_actiuni_distincte(pagina, stare):
    w = deschide(pagina, "import", firma=F7)
    w.locator('[data-strat="vector_fiscal"]').first.click()
    b = w.locator("#vf-salveaza")
    b.wait_for()
    if stare == "numai_regim":
        w.locator('#vf-regim [data-v="profit"]').click()
    cereri = posturi(pagina, "/vector")
    etichete = ["Importă PDF «Vector fiscal»", "Preia de la ANAF", "Adaugă o perioadă"]
    actiuni = [w.get_by_role("button", name=nume, exact=True) for nume in etichete]
    assert all(x.count() == 1 and x.is_visible() for x in actiuni)
    drepturi = [x.bounding_box() for x in actiuni]
    for i, a in enumerate(drepturi):
        for c in drepturi[i+1:]:
            assert (a["x"]+a["width"] <= c["x"] or c["x"]+c["width"] <= a["x"]
                    or a["y"]+a["height"] <= c["y"] or c["y"]+c["height"] <= a["y"])
    motiv = bara_motiv(w)
    _apasa_buton(pagina,b)
    assert not cereri, [r.url for r in cereri]
    assert inactiv(b) and "intracomunitar" in motiv and (stare != "fara_raspuns" or "regim" in motiv), motiv


# [17.5-T] actualizat la AC1043 (core/declaratii_speciale.py:436): suspendarea D393 se încheie la 31.12.2026, deci refuzul «suspendat» se probează pe 2025
@pytest.mark.parametrize("cod,lege,an", [("D130","istoric",2026),("D393","suspendat",2025),("D399","MOSS",2026)])
def test_AC776_audit3_perioada_2026_refuza_continuarea(pagina,cod,lege,an):
    w = declaratie(pagina,cod.lower(),an)
    motiv = w.locator("#dec-sp-motiv")
    expect(motiv).to_contain_text(re.compile(lege,re.I))
    buton = w.locator("#dec-continua")
    assert inactiv(buton), (cod,motiv.inner_text())
    _apasa_buton(pagina,buton)
    assert motiv.is_visible() and w.get_by_role("button",name=re.compile("Generează "+cod+"$")).count()==0


@pytest.mark.parametrize("firma", [F1,"F3 Intracomunitar SRL"])
def test_AC780_audit3_titlu_si_date_la_schimbarea_firmei(pagina,firma):
    from core import db
    with db.get_conn() as cn, cn.cursor() as cur:
        cur.execute("SELECT id FROM public.tenants WHERE nume=%s",(firma,))
        [(tid,)] = cur.fetchall()
    adresa = f"/migrare/firma/{tid}"
    stari = []
    def observa(r):
        if urlsplit(r.url).path == adresa and r.status == 200:
            stari.append(r)
    pagina.on("response", observa)
    def cabinet(nume):
        firm(pagina,nume)
        home(pagina)
        pagina.locator("button.cab-card:has([data-cheie=firme])").click()
        fereastra=window(pagina)
        fereastra.get_by_role("button",name=re.compile("Migrare cabinet")).first.click()
        expect(fereastra.locator("#mig-firma-lucru b")).to_have_text(nume)
        fereastra.get_by_role("button",name=re.compile("Asociați")).first.click()
        return fereastra
    w = cabinet(firma)
    alt = w.locator("#mig-alta-firma")
    alt.wait_for()
    def date_afisate():
        expect(w.locator(".mig-intro b").first).to_have_text(firma)
        expus = w.locator("#mig-exista")
        expus.wait_for()
        assert stari, adresa
        date = stari[-1].json()["pasi"]["asociati"]
        stare = "Există deja: "+str(date["exista"])+"." if date["exista"] else "Nu e nimic adus încă la acest pas."
        assert expus.inner_text().startswith(stare), (firma,stare,expus.inner_text())
        return w.locator("h2").first.inner_text()
    titlu = date_afisate()
    cealalta = F1 if firma != F1 else "F3 Intracomunitar SRL"
    alt.click()
    w.get_by_text(cealalta,exact=True).click()
    expect(w.locator(".mig-intro b").first).to_have_text(cealalta)
    w = cabinet(cealalta)
    w.locator("#mig-alta-firma").click()
    stari.clear()
    w.get_by_text(firma,exact=True).click()
    revenit = date_afisate()
    assert "Asociați" in titlu and firma in titlu and revenit == titlu,(titlu,revenit)


@pytest.fixture(autouse=True)
def contul_scenariului(request, monkeypatch):
    """Alege cabinetul în fiecare caz, inclusiv în module cu firme din ambele cabinete."""
    nume = request.node.originalname
    parametri = request.node.callspec.params if hasattr(request.node, "callspec") else {}
    suita = "firma_documente" in request.fixturenames
    if nume == "test_AC786_ajutorul_pe_document_si_lista_firmelor":
        suita = parametri["loc"] == "bon_fiscal"
    monkeypatch.setenv("EMAIL_TEST", "patron@prisma-cont.test" if suita else "dovada.71507@sesiuneab.test")
