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
    email = os.getenv("EMAIL_TEST", "dovada.71507@sesiuneab.test")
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



F4="F4 PFA Sistem Real"

def test_AC875_blocarea_registrului(pagina):
    w=deschide(pagina,"inchidere",firma=F4)
    w.get_by_text("Evidența facturilor",exact=True).first.wait_for()
    assert w.get_by_text("Închide registrul de încasări și plăți",exact=False).count(),w.inner_text()

def test_AC872_factura_PFA_suma_fara_cont_obligatoriu(pagina):
    w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"],firma=F4)
    w.locator("#pm-numar").wait_for()
    assert not w.get_by_text(re.compile(r"Contul facturii.*\*")).count(),w.inner_text()

def test_AC873_variante_PFA(pagina):
    w=deschide(pagina,"regfiscal",firma=F4)
    w.locator("#rf-var").wait_for(state="attached")
    variante=w.locator("#rf-var option").all_text_contents()
    assert not any("impozit pe profit" in s.lower() for s in variante),variante

def test_AC876_datorata_anuala(pagina):
    w=deschide(pagina,"declaratii",firma=F4)
    w.locator("#dec-tip option[value=d212]").first.wait_for(state="attached")
    opt=w.locator("#dec-tip option[value=d212]").evaluate_all("(a)=>a.map(e=>[e.parentElement.label,e.textContent])")
    assert any("datorat" in (grup or "").lower() and "2025" in titlu for grup,titlu in opt),opt

def test_AC872_martor_acces_RJIP(pagina):
    w=deschide(pagina,"rip",firma=F4)
    expect(w.get_by_role("button",name="Fișa D212")).to_be_visible()
    assert w.get_by_role("button",name="Fișa D212").inner_text()=="Fișa D212"

@pytest.fixture
def dosar_pfa():
    from core import db
    from core.test_regresii_17_5_Z4 import RANDURI,inscrie,calculator
    from conftest import firma_noua
    for f in firma_noua("pfa"):
        with db.get_conn(f["schema"]) as cn:
            for i,(data,suma,categorie) in enumerate(RANDURI,1):
                inscrie(cn,f["schema"],"2025-"+data,suma,categorie,f"EX-{i:03}")
            calculator(cn,f["schema"])
        yield f


def test_AC870_dosar5_XML_generat_din_ecran(pagina,dosar_pfa):
    """În profilul calificat, dosarul 5 este executat până la exportul din decembrie."""
    from decimal import Decimal
    from xml.etree import ElementTree as ET
    w = deschide(pagina,"declaratii",firma=dosar_pfa["nume"])
    w.locator("#dec-tip option[value=d212]").first.wait_for(state="attached")
    alege_tipul(pagina,"d212",zona=TOP)
    alege_perioada(pagina,2025,zona=TOP)
    w.locator("#dec-continua").click()
    for camp,valoare in [("d212-cnp","1800101221144"),("d212-nume","PROBA TITULAR"),
                         ("d212-adr","Strada Probe"),("d212-caen","6201")]:
        w.locator("#"+camp).fill(valoare)
    for selector,eticheta in [("#d212-rip","Da"),("#d212-exccass","nicio excepție")]:
        sel=w.locator(selector)
        optiune=sel.locator("option").filter(has_text=re.compile("^"+eticheta)).first
        assert optiune.count(),selector
        sel.select_option(value=optiune.get_attribute("value"),force=True)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/declaratii/d212/valideaza", timeout=90000) as raspuns:
        w.locator("#d212-regen").click()
    res=raspuns.value
    assert res.ok,res.status
    cerere=res.request.post_data_json
    assert cerere["manual"]["din_rip"] and not cerere["manual"].get("cap11"),cerere.get("an")
    import base64
    import hashlib
    data=res.json()
    octeti=base64.b64decode(data["xml_b64"], validate=True)
    assert hashlib.sha256(octeti).hexdigest()==data["amprenta_xml"]
    xml=ET.fromstring(octeti)
    assert xml.get("an_r")=="2025"
    cap,=xml.findall("{*}cap11")
    oblig,=xml.findall("{*}oblig_realizat")
    assert Decimal(cap.attrib["venit_brut"])==78000
    valori=[cap.attrib["chelt_deduc"],cap.attrib["venit_net_anual"],oblig.attrib["cas_datorat"],
            oblig.attrib["cass_datorat_ai"],oblig.attrib["real_impozit_datorat_ai"],oblig.attrib["dif_de_plata"]]
    assert tuple(map(Decimal,valori))==(18200,59800,12150,5980,4167,22297),valori


@pytest.fixture
def firma_cim():
    from datetime import date
    from conftest import firma_noua
    from core import db
    for f in firma_noua():
        with db.get_conn(f["schema"]) as c, c.cursor() as cur:
            cur.execute("UPDATE firma_profil SET caen='6202',declarant_nume='Test',declarant_prenume='KL',declarant_functie='administrator' WHERE id=1")
            for i, zi in enumerate((23,30),1):
                baza = "190020141" + str(i).zfill(3)
                cifra = sum(int(a) * int(b) for a, b in zip(baza, "279146358279")) % 11
                cur.execute("""INSERT INTO salariati(cnp,nume,prenume,data_angajare,data_nastere,part_time,ore_zi,judet_casa,functie_baza,
                    scutit_contrib_minim,persoane_intretinere,copii_scolarizati,declaratie_copii)
                    VALUES(%s,%s,'Test',%s,'1990-01-01',false,8,'B',true,false,0,0,false) RETURNING id""",
                            (baza + str(1 if cifra == 10 else cifra), "EX" + str(i), date(2026, 11, zi)))
                sid = cur.fetchone()[0]
                cur.execute("INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) VALUES(%s,%s,%s)", (sid, date(2026, 11, zi), 4325))
        yield f

@pytest.mark.parametrize("lățime,înălțime", [(610,599),(1366,768)], ids=["610x599","1366x768"])
def test_AC900_mesajul_lasa_alegerea_accesibila(pagina, firma_cim, lățime, înălțime):
    pagina.set_viewport_size({"width": lățime, "height": înălțime})
    w = deschide(pagina, "declaratii", firma=firma_cim["nume"])
    w.locator("#dec-tip").wait_for()
    alege_tipul(pagina, "d112", zona=TOP)
    alege_perioada(pagina, 2026, luna=11, zona=TOP)
    w.locator("#dec-continua").click()
    include = w.get_by_role("radio").last
    expect(include).to_be_visible(timeout=90000)
    assert w.get_by_role("radio").count()==2
    mesaj_initial=w.inner_text().casefold()
    assert "nicio oră lucrată sau suspendată" in mesaj_initial, mesaj_initial
    for rol in w.get_by_role("radio").all():
        rol.scroll_into_view_if_needed()
        # Click de probă Chromium: inclusiv verificarea interceptării de către o casetă suprapusă.
        rol.click(trial=True, timeout=3000)
    def mesaj():
        text = w.inner_text().casefold()
        assert "nicio oră lucrată sau suspendată" in text, text
        assert "baza_ajas" not in text and "b1_6" not in text, text
    mesaj()
    zona = w.locator("#dec-d112-alegere")
    detalii = zona.locator("summary, button[aria-expanded]").filter(has_text=re.compile(r"detalii|S35\.2", re.I)).first
    expect(detalii, "Lipsește controlul de detalii S35.2 lângă alegere").to_be_visible()
    detalii.click()
    formula = re.compile(r"baza_AJAS\s*=\s*true\b.{0,40}?B1_6\s*\+\s*B1_7\s*>\s*0", re.I | re.S)
    expect(zona, "Formula întreagă, vizibilă").to_contain_text(formula, use_inner_text=True)
    assert not re.search(r"B1_7\s*(<|≤|=(?!\s*true))", zona.inner_text()), zona.inner_text()
    detalii.click()
    mesaj()
    for rol in w.get_by_role("radio").all():
        rol.scroll_into_view_if_needed()
        rol.click(trial=True, timeout=3000)
    include.check()
    expect(w.get_by_role("button", name="Confirmă alegerea")).to_be_enabled()
    mesaj()
def test_AC720_vanzatorul_din_titlul_agricultorului(pagina):
    w=deschide(pagina,"operatiuni")
    op=w.locator('button[data-op="agricultor"]')
    op.wait_for(state="attached")
    if not op.is_visible():
        grup=op.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        w.locator(f'.rap-tab[data-grup="{grup}"]').click()
    op.click()
    expect(w.locator("h2").first).to_contain_text(re.compile("agricultor",re.I))
    titlu=w.locator("h2").first.inner_text()
    assert re.search(r"de c[ăa]tre agricultor|agricultorul vinde",titlu,re.I),titlu
    assert "către agricultor" not in titlu.replace("de către agricultor",""),titlu


def sume_pe_randuri_inventar(text):
    """Fiecare sursă pe rândul ei; ultima sumă de pe rând este valoarea ei."""
    randuri=text.replace("\u00a0"," ").split("\n")
    def categorii(r):
        return [nume for nume,expresie in (("creanță",r"crean[țt]"),("datorie",r"datori")) if re.search(expresie,r,re.I)]
    grup=None
    gasite={}
    for r in randuri:
        document=re.search(r"P5-07|F-13",r)
        proprii=categorii(r)
        if document:gasite[document[0]]=proprii[0] if len(proprii)==1 else (None if proprii else grup)
        elif proprii:grup=proprii[0] if len(proprii)==1 else None
    assert gasite=={"P5-07":"creanță","F-13":"datorie"},("Categoria fiecărui document",gasite,text)
    for eticheta,suma in [(r"\bcas[ăa]\b",0),(r"\bbanc[ăa]\b",61200),("P5-07",9000),("F-13",1800),("Calculator",4600)]:
        rand=[r for r in randuri if re.search(eticheta,r,re.I)]
        assert len(rand)==1,(eticheta,"rânduri",rand,text)
        sume=re.findall(r"(?<![\d.,])[-−]?\d{1,3}(?:\.\d{3})*,\d{2}(?!\d)",rand[0])
        assert sume and sume[-1]==f"{suma:,}".replace(",",".")+",00",(eticheta,suma,rand[0])


def test_AC874_RJIP_disponibilul_cu_report(pagina,dosar_pfa):
    w=deschide(pagina,"rip",firma=dosar_pfa["nume"])
    for luna,asteptat in [(12,61200),(11,59200),(10,49200)]:
        perioada=f"{luna:02d}/2025"
        for _ in range(25):
            p=w.locator(".pf-intro").filter(has_text=re.compile(r"Luna \d\d/\d{4}")).first
            p.wait_for()
            antet=p.inner_text()
            if perioada in antet:
                break
            w.locator("#r-prev").click()
            expect(p).not_to_have_text(antet)
        else:
            raise RuntimeError(f"Lipsește perioada solicitată {perioada}: {antet}")
        text=" ".join(antet.replace(".","").split())
        assert re.search(r"(?:sold|disponibil)[^\n]{0,40}\b"+str(asteptat)+r",00",text,re.I),(perioada,antet)


def test_AC871_import_RJIP_si_corectie_in_loc(pagina,dosar_pfa):
    from core import db,reconciliere_api
    f=dosar_pfa
    with db.get_conn(f["schema"]) as cn:
        reconciliere_api.importa_extras(cn,f["schema"],[dict(data="2026-11-02",suma=3000,detalii="Aport titular Z4",referinta="AP-Z4")],fisier="Z4-RJIP.csv")
    w=deschide(pagina,"rip",firma=f["nume"])
    w.locator("#r-imp-banca").click()
    r=w.locator(".pf-frand").filter(has_text="Aport titular Z4").first
    expect(w).to_contain_text("Aport titular Z4")
    assert re.search("aport",r.inner_text(),re.I) and r.get_by_role("button",name=re.compile("modific|corect|edite",re.I)).count()==1,r.inner_text()


def test_AC901_portofoliu_arata_rezultatul_PFA(pagina,dosar_pfa,firma_cim):
    from core.test_regresii_17_5_Z4 import inscrie
    from core import db
    f=dosar_pfa
    with db.get_conn(f["schema"]) as c:
        inscrie(c,f["schema"],"2026-01-08",9000,"activitate","Z4-INC")
        inscrie(c,f["schema"],"2026-01-09",-1800,"cheltuiala_deductibila","Z4-PL")
        inscrie(c,f["schema"],"2026-02-05",100,"activitate","Z4-FEB")
        with c.cursor() as cur:
            cur.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-01-03','Finanțare martor de casă','manual','validata') RETURNING id")
            cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'5311','4551',432)",(cur.fetchone()[0],))
    home(pagina)
    b=pagina.locator("button.cab-card:has([data-cheie=consolidare])")
    if not b.is_visible():
        b.locator("xpath=ancestor::section[1]").locator("button[aria-controls]").first.click()
    with pagina.expect_response(lambda r:"consolidare" in r.url and r.request.method=="GET") as rasp:b.click()
    w=window(pagina)
    nume=w.get_by_text(f["nume"],exact=True).first;nume.wait_for()
    r=nume.locator("xpath=ancestor::*[self::tr or contains(concat(' ',normalize-space(@class),' '),' pf-frand ')][1]")
    data=rasp.value.json()
    assert data["an"]==2026 and 1<=data["luna"]<=12
    vals=[line.strip() for line in r.inner_text().splitlines() if line.strip() and line.strip()!=f["nume"]]
    text=r.inner_text()
    if re.search("necuprins|exclus",text,re.I):
        assert re.search("partidă simplă",text,re.I)
        celule=r.locator(":scope > span")
        for i,coloana in enumerate(("Venituri","Cheltuieli","Venit net")):
            assert re.fullmatch(r"\s*(—|indisponibil)\s*",celule.nth(i).inner_text(),re.I),(coloana,celule.nth(i).inner_text())
        assert re.search("total parțial",w.locator("#cons-total").inner_text(),re.I)
    else:
        incasari=9000+(100 if data["luna"]>=2 else 0);plati=1800
        assert len(vals)>=4 and [bani_ro_z4(c) for c in vals[:3]]==[incasari,plati,incasari-plati],(data["luna"],vals)
        assert re.search("venit net",w.inner_text(),re.I)
        # Numerarul provine exclusiv din finanțarea martor, distinctă de operațiile RJIP.
        martor=next(x for x in data["firme"] if x["nume"]==f["nume"])
        assert martor["kpi"]["cash"]==432 and bani_ro_z4(vals[-1])==432
    assert w.get_by_text(firma_cim["nume"],exact=True).count()


def card_consolidare(pg):
    home(pg)
    b=pg.locator("button.cab-card:has([data-cheie=consolidare])")
    if b.count() and not b.is_visible():
        b.locator("xpath=ancestor::section[1]").locator("button[aria-controls]").first.click()
    return b


def test_AC901_portofoliu_indisponibila_pe_ecran(pagina):
    from conftest import firma_noua
    from core import db
    for f in firma_noua("pfa"):
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("UPDATE public.tenants SET schema_name=%s WHERE id=%s",("z4_indisponibila_"+str(f["tenant_id"]),f["tenant_id"]))
        try:
            card_consolidare(pagina).click()
            w=window(pagina)
            rand=w.locator(".pf-lista .pf-frand").filter(has=pagina.get_by_text(f["nume"],exact=True))
            expect(rand).to_have_count(1)
            celule=rand.locator(":scope > span")
            for i in range(3):
                assert re.fullmatch(r"\s*(—|indisponibil)\s*",celule.nth(i).inner_text(),re.I),celule.nth(i).inner_text()
            assert not re.search("partidă simplă",rand.inner_text(),re.I),rand.inner_text()
            caseta=w.locator("#cons-partial")
            expect(caseta).to_contain_text(f["nume"])
            assert re.search("nu s-a(u)? putut citi|indisponibil",caseta.inner_text(),re.I),caseta.inner_text()
            assert re.search("redeschide|reîncearcă|încearcă din nou",caseta.inner_text(),re.I),"Lipsește pasul următor"
            expect(w.locator("#cons-total")).to_contain_text("Total parțial")
        finally:
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("UPDATE public.tenants SET schema_name=%s WHERE id=%s",(f["schema"],f["tenant_id"]))


def test_AC901_angajat_fara_alocare_pe_ecran(browser):
    """Angajatul, din același cabinet cu firmele, are alocată numai prima; a doua, cu altă sumă, nu intră nicăieri."""
    from contextlib import contextmanager
    from types import SimpleNamespace
    from conftest import firma_noua
    from core import db
    from e2e_bloc_a import _api
    import uuid
    semn=uuid.uuid4().hex[:10]
    email,email_client=f"angajat.z4.{semn}@sesiuneab.test",f"client.z4.{semn}@sesiuneab.test"
    with contextmanager(firma_noua)() as alocata, contextmanager(firma_noua)() as nealocata:
        for f,suma in ((alocata,100),(nealocata,777)):
            with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
                c.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2026-01-15','Venit Z4','manual','validata') RETURNING id")
                c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'4111','707',%s)",(c.fetchone()[0],suma))
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("INSERT INTO public.users(email,password_hash,rol,activ,accounting_firm_id) VALUES(%s,'x','angajat',true,%s) RETURNING id",
                      (email,alocata["cabinet_id"]))
            uid,=c.fetchone()
            c.execute("INSERT INTO public.user_tenants(user_id,tenant_id) VALUES(%s,%s)",(uid,alocata["tenant_id"]))
        client=None
        try:
            with sesiune_izolata(browser,email,1366,768) as ctx,ctx.new_page() as pg:
                pg.set_default_timeout(12000)
                card=card_consolidare(pg)
                r=_api(SimpleNamespace(pg=pg),"GET","/cabinet/consolidare")
                assert r["status"]==200,("Angajatul cu firmă alocată are acces la portofoliul lui",r)
                nume=[x["nume"] for x in r["json"]["firme"]]
                assert nume==[alocata["nume"]],nume
                assert float(r["json"]["total"]["venituri"])==100,r["json"]["total"]
                expect(card).to_be_visible()
                card.click();w=window(pg)
                expect(w.locator(".pf-lista").first).to_contain_text(alocata["nume"])
                expect(w.locator("#cons-total .pf-frand > span").first,"Totalul vizibil de venituri").to_have_text("100,00")
                randuri=[t.strip() for t in w.locator(".pf-lista").first.locator(".pf-frand-text").all_inner_texts()]
                assert len(randuri)==2 and alocata["nume"] in randuri[1],("Capul de tabel și numai firma alocată",randuri)
                assert nealocata["nume"] not in w.inner_text(),w.inner_text()
            # Refuzul se verifică pe un rol fără drept: contul de client nu intră în aplicația cabinetului.
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("INSERT INTO public.users(email,password_hash,rol,activ,accounting_firm_id) VALUES(%s,'x','client',true,%s) RETURNING id",
                          (email_client,alocata["cabinet_id"]))
                client,=c.fetchone()
            with sesiune_izolata(browser,email_client,1366,768) as ctx,ctx.new_page() as pg:
                pg.goto(os.environ["PROBA_BAZA"])
                r=_api(SimpleNamespace(pg=pg),"GET","/cabinet/consolidare")
                assert r["status"]==403 and re.search("portal",str(r["json"]),re.I),r
        finally:
            with db.get_conn() as cn,cn.cursor() as c:
                if client is not None:c.execute("DELETE FROM public.users WHERE id=%s",(client,))
                c.execute("DELETE FROM public.user_tenants WHERE user_id=%s",(uid,))
                c.execute("DELETE FROM public.users WHERE id=%s",(uid,))


def salariat_pentru_cm(pagina,f):
    w=deschide(pagina,"salariati",firma=f["nume"])
    for _ in range(24):
        perioada=w.locator(".pf-intro").first
        perioada.wait_for()
        m=re.search(r"(\d\d)/(\d{4})",perioada.inner_text())
        if not m:
            raise RuntimeError("Stat fără perioadă")
        luna,an=map(int,m.groups())
        if (an,luna)==(2026,11):break
        w.locator("#sp-next" if (an,luna)<(2026,11) else "#sp-prev").click()
        expect(perioada).not_to_contain_text(m.group(0))
    w.locator("tr.sp-rand .sp-deschide").first.click()
    return window(pagina)


@pytest.mark.parametrize("mesaj",["Document lipsă Z4","Dosar <b>incomplet</b>",""],ids=["motiv","markup_inert","rezerva"])
def test_AC612_motiv_la_deschiderea_certificatelor(pagina,firma_cim,mesaj):
    w=salariat_pentru_cm(pagina,firma_cim)
    cereri=[]
    def refuza(route):
        cereri.append(route.request.url)
        route.fulfill(status=422,json={"detail":mesaj})
    pagina.route("**/salariati/*/concedii",refuza)
    w.locator("#ss-butoane [data-cm]").click()
    w=window(pagina)
    expect(w).to_contain_text(re.compile("concedi|Document lipsă|incomplet",re.I))
    w.locator(".ecran-nota, .msg-eroare, .refuz-salvare, [role=alert]").first.wait_for()
    text=w.inner_text()
    assert len(cereri)==1 and (mesaj in text if mesaj else "încărca concediile medicale" in text),text
    assert w.locator("b").filter(has_text="incomplet").count()==0


CAZURI_AC891=[("aviz",c) for c in ("02","03","04")]+[("fara_aviz",c) for c in ("02","03","04")]+[
    ("urgenta","02"),("aviz_ulterior","02"),("fara_raspuns","02"),("martor","01"),("stergere","02")]
# mz = 25.200 / 126 = 200; 5 zile lucrătoare. (indemnizație, angajator, restul)
SUME_AC891={"stergere":(800,480,320),"aviz":(800,480,320),"urgenta":(1000,600,400),"fara_aviz":(440,440,0),"martor":(440,440,0)}


def salariat_vechi_ac891(f):
    from datetime import date
    from core import db
    baza="190020141777"
    cifra=sum(int(a)*int(b) for a,b in zip(baza,"279146358279"))%11
    with db.get_conn(f["schema"]) as c,c.cursor() as cur:
        # Fără persoanele fără ore ale fixturii: D112 nu cere alegerea separată din AC900.
        cur.execute("DELETE FROM salariu_istoric WHERE salariat_id IN (SELECT id FROM salariati WHERE nume IN ('EX1','EX2'))")
        cur.execute("DELETE FROM salariati WHERE nume IN ('EX1','EX2')")
        cur.execute("""INSERT INTO salariati(cnp,nume,prenume,data_angajare,data_nastere,part_time,ore_zi,judet_casa,functie_baza,
            scutit_contrib_minim,persoane_intretinere,copii_scolarizati,declaratie_copii)
            VALUES(%s,'Vechi','Test',%s,'1990-01-01',false,8,'B',true,false,0,0,false) RETURNING id""",
            (baza+str(1 if cifra==10 else cifra),date(2025,1,1)))
        sid=cur.fetchone()[0]
        cur.execute("INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) VALUES(%s,%s,%s)",(sid,date(2025,1,1),4325))
    return sid


def alege_da_nu(pg,camp,valoare):
    pg.locator(TOP+f".alegere-butoane:has(+ #{camp}) button[data-valoare='{valoare}']").click()


def certificat_ac891(f,sid):
    from core import db
    with db.get_conn(f["schema"]) as c,c.cursor() as cur:
        cur.execute("SELECT id,indemnizatie,brut_ang,brut_fnuass FROM concedii_medicale WHERE salariat_id=%s ORDER BY id",(sid,))
        return cur.fetchall()


def aviz_ac891(f,cid):
    from core import db
    with db.get_conn() as c,c.cursor() as cur:
        cur.execute("SELECT to_regclass('public.cm_avize')")
        assert cur.fetchone()[0],"Lipsește tabela public.cm_avize"
        cur.execute("SELECT numar,urgenta FROM public.cm_avize WHERE tenant_id=%s AND concediu_id=%s",(f["tenant_id"],cid))
        return cur.fetchall()


def suma_pe_ecran(pg,suma,camp="indemnizatie"):
    """Câmpul etichetat, întreg: semnul, altă cifră ori suma scrisă în alt câmp cad."""
    scris=f"{suma:,}".replace(",",".")+",00"
    expect(pg.locator(TOP+f'#cm-rezultat [data-camp="{camp}"]')).to_have_text(
        re.compile(r"^\s*"+re.escape(scris)+r"(\s*lei)?\s*$"),timeout=8000)


def stat_si_d112_ac891(pg,f,sid,caz,cod,tmp_path):
    """Statul și octeții D112 primiți de contabil, pe certificatul salvat."""
    import base64
    from pathlib import Path
    from xml.etree import ElementTree as ET
    from core import db,stat_plata_emis
    from core.stat_plata_api import stat_final
    from core.test_regresii_17_5_Z4 import valideaza_octetii_anaf
    total,ang,rest=SUME_AC891["fara_aviz" if caz=="martor" else ("aviz" if caz=="aviz_ulterior" else caz)]
    confirmat=caz in ("aviz","urgenta","aviz_ulterior")
    with db.get_conn(f["schema"]) as cn:
        rand,=[r for r in stat_final(cn,f["schema"],2026,11) if r["id"]==sid]
        assert (rand["cm_brut"],rand["cm_brut_ang"])==(total,ang),("stat",caz,rand["cm_brut"],rand["cm_brut_ang"])
        assert stat_plata_emis.emite(cn,f["schema"],2026,11,"Recepție AC891"),"Statul nu s-a emis"
        exemplar,=stat_plata_emis.citeste(cn,f["schema"],2026,11,salariat_id=sid)
        inghetat=exemplar["date"]
        assert (float(inghetat["cm_brut"]),float(inghetat["cm_brut_ang"]))==(total,ang),("exemplarul emis",caz,inghetat["cm_brut"],inghetat["cm_brut_ang"])
        with cn.cursor() as c:
            c.execute("SELECT cnp FROM salariati WHERE id=%s",(sid,));cnp,=c.fetchone()
    w=deschide(pg,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for();alege_tipul(pg,"d112",zona=TOP)
    alege_perioada(pg,2026,luna=11,zona=TOP)
    with pg.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/d112/valideaza"),timeout=90000) as rasp:
        w.locator("#dec-continua").click()
    corp=rasp.value.json()
    assert rasp.value.ok and corp.get("xml_b64"),str(corp)[:600]
    octeti=base64.b64decode(corp["xml_b64"])
    dovada=valideaza_octetii_anaf(octeti,"D112",Path(os.environ.get("PROBE",tmp_path))/"AC891"/f"{caz}-{cod}")
    assert dovada["valid"],dovada
    rad=ET.fromstring(octeti)
    def toate(nod,nume):return [e for e in nod.iter() if e.tag.rsplit("}",1)[-1]==nume]
    persoana,=toate(rad,"asigurat")
    assert persoana.get("cnpAsig")==cnp,persoana.attrib
    d=toate(persoana,"asiguratD")
    b3,=toate(persoana,"asiguratB3")
    zero=lambda *k:all(b3.get(x) in (None,"0") for x in k)
    if confirmat:
        # structura D112: accidentul confirmat de casa de pensii nu se raportează în secțiunea D
        assert not d,[e.attrib for e in d]
        assert tuple(b3.get(k) for k in ("B3_8","B3_4","B3_9","B3_10","B3_11"))==("5","2",str(rest),str(ang),str(total)),b3.attrib
        assert zero("B3_6","B3_7","B3_12","B3_13"),b3.attrib
        c3,=toate(rad,"angajatorC3")
        assert (c3.get("C3_total"),c3.get("C3_suma"))==(str(total),str(rest)),c3.attrib
    else:
        unul,=d
        assert (unul.get("D_1"),unul.get("D_2"),unul.get("D_9"))==("AB","8910001",cod),unul.attrib
        assert (unul.get("D_20"),unul.get("D_21"))==(str(ang),str(rest)),unul.attrib
        assert (b3.get("B3_12"),b3.get("B3_13"))==(str(ang),str(rest)),b3.attrib
        assert zero("B3_8","B3_9","B3_10","B3_11"),b3.attrib


def completeaza_aviz(pg,urgenta):
    pg.locator(TOP+"#cm-aviz-nr").fill("AV-891")
    pg.locator(TOP+"#cm-aviz-data").fill("2026-11-10")
    alege_da_nu(pg,"cm-urgenta-acc","true" if urgenta else "false")


@pytest.mark.parametrize("caz,cod",CAZURI_AC891,ids=[f"{a}-{c}" for a,c in CAZURI_AC891])
def test_AC891_suma_pe_ecran_dupa_aviz(pagina,firma_cim,tmp_path,caz,cod):
    sid=salariat_vechi_ac891(firma_cim)
    w=deschide(pagina,"salariati",firma=firma_cim["nume"])
    for _ in range(24):
        antet=w.locator(".pf-intro").first
        antet.wait_for()
        m=re.search(r"(\d\d)/(\d{4})",antet.inner_text())
        assert m,"Stat fără perioadă"
        luna,an=map(int,m.groups())
        if (an,luna)==(2026,11):break
        w.locator("#sp-next" if (an,luna)<(2026,11) else "#sp-prev").click()
        expect(antet).not_to_contain_text(m.group(0))
    w.locator("tr.sp-rand").filter(has_text="Vechi").locator(".sp-deschide").click()
    window(pagina).locator("#ss-butoane [data-cm]").click()
    w=window(pagina);w.locator("#cm-nou").click()
    w.locator("#cm-serie").fill("AB");w.locator("#cm-numar").fill("8910001")
    w.locator("#cm-cod").select_option(cod,force=True)
    w.locator("#cm-acord").fill("2026-11-09");w.locator("#cm-inceput").fill("2026-11-09")
    w.locator("#cm-sfarsit").fill("2026-11-13");w.locator("#cm-sfarsit").dispatch_event("change")
    pagina.wait_for_load_state("networkidle")
    w.locator("#cm-zile").fill("5");w.locator("#cm-ven6").fill("25200");w.locator("#cm-zile6").fill("126")
    for camp in ("cm-continuare","cm-spital","cm-program-national"):
        alege_da_nu(pagina,camp,"false")
    if caz=="martor":
        expect(pagina.locator(TOP+"#cm-aviz")).to_be_hidden()
        assert not pagina.locator(TOP+".alegere-butoane:has(+ #cm-aviz)").is_visible()
    elif caz=="fara_raspuns":
        buton=w.locator("#cm-calc")
        # Blocarea înaintea clicului e acceptată dacă explicația se vede lângă alegere.
        if buton.is_enabled():
            buton.click()
            pagina.wait_for_load_state("networkidle")
        camp=pagina.locator(TOP+".camp:has(#cm-aviz)")
        motiv=re.compile(r"alege.{0,60}aviz|aviz.{0,60}(alege|obligator|lipse)",re.I)
        expect(camp.get_by_text(motiv).first).to_be_visible()
        assert not certificat_ac891(firma_cim,sid),"Fără răspuns la aviz nu se salvează certificatul"
        return
    else:
        assert pagina.locator(TOP+"#cm-aviz").count(),"Formularul nu întreabă despre avizul accidentului"
        cu_aviz=caz in ("aviz","urgenta","stergere")
        intrebare=[pagina.locator(TOP+".alegere-butoane:has(+ #cm-urgenta-acc)"),pagina.locator(TOP+".camp:has(#cm-urgenta-acc)")]
        for raspuns,vizibila in ((None,False),("true",True),("false",False)):
            if raspuns:alege_da_nu(pagina,"cm-aviz",raspuns)
            if vizibila:expect(intrebare[0],"La «Da» apare întrebarea de urgență").to_be_visible()
            else:
                for element in intrebare:expect(element,"Urgența se întreabă numai la aviz «Da»").to_be_hidden()
        alege_da_nu(pagina,"cm-aviz","true" if cu_aviz else "false")
        if cu_aviz:
            completeaza_aviz(pagina,caz=="urgenta")
    with pagina.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/concedii")) as rasp:
        w.locator("#cm-calc").click()
    assert rasp.value.ok,rasp.value.text()
    total,ang,rest=SUME_AC891["fara_aviz" if caz=="aviz_ulterior" else caz]
    (cid,brut,b_ang,b_rest),=certificat_ac891(firma_cim,sid)
    assert (brut,b_ang,b_rest)==(total,ang,rest),(caz,cod,brut,b_ang,b_rest)
    suma_pe_ecran(pagina,total)
    if caz=="stergere":
        from core import db
        with db.get_conn(firma_cim["schema"]) as c,c.cursor() as cur:
            cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name='concedii_medicale' "
                        "AND column_name<>'id' ORDER BY ordinal_position",(firma_cim["schema"],))
            coloane=",".join(r[0] for r in cur.fetchall())
            cur.execute(f"INSERT INTO concedii_medicale({coloane}) SELECT {coloane} FROM concedii_medicale WHERE id=%s RETURNING id",(cid,))
            alt,=cur.fetchone()
            cur.execute("UPDATE concedii_medicale SET numar='8910002',data_inceput='2026-11-16',data_sfarsit='2026-11-20' WHERE id=%s",(alt,))
        with db.get_conn() as c,c.cursor() as cur:
            cur.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid,=cur.fetchone()
            cur.execute("INSERT INTO public.cm_avize(tenant_id,concediu_id,numar,data_aviz,urgenta,utilizator_id) "
                        "VALUES(%s,%s,'AV-ALT','2026-11-10',false,%s)",(firma_cim["tenant_id"],alt,uid))
        buton=pagina.locator(TOP+f"button[data-sterge='{cid}']")
        expect(buton).to_be_visible()
        with pagina.expect_response(lambda r:r.request.method=="DELETE" and r.url.endswith(f"/concedii/{cid}")) as sters:
            buton.click()
            if pagina.locator("#ca-ok").is_visible():pagina.locator("#ca-ok").click()
        assert sters.value.ok,sters.value.text()
        assert [r[0] for r in certificat_ac891(firma_cim,sid)]==[alt] and aviz_ac891(firma_cim,cid)==[]
        assert aviz_ac891(firma_cim,alt)==[("AV-ALT",False)],"S-a șters și avizul altui certificat"
        expect(pagina.locator(TOP+f"button[data-sterge='{alt}']")).to_be_visible()
        return
    if caz in ("aviz","urgenta"):
        assert aviz_ac891(firma_cim,cid)==[("AV-891",caz=="urgenta")]
    elif caz=="fara_aviz":
        assert aviz_ac891(firma_cim,cid)==[]
    elif caz=="aviz_ulterior":
        buton=pagina.locator(TOP+"button[data-aviz]")
        expect(buton).to_have_text(re.compile("Avizul a sosit",re.I))
        buton.click()
        completeaza_aviz(pagina,False)
        pagina.locator(TOP+"#cm-aviz-salveaza").click()
        suma_pe_ecran(pagina,800)
        suma_pe_ecran(pagina,360,"diferenta")
        (cid2,brut,b_ang,b_rest),=certificat_ac891(firma_cim,sid)
        assert (cid2,brut,b_ang,b_rest)==(cid,800,480,320),(cid2,brut,b_ang,b_rest)
        assert aviz_ac891(firma_cim,cid)==[("AV-891",False)]
    stat_si_d112_ac891(pagina,firma_cim,sid,caz,cod,tmp_path)


def test_AC429_marja_cu_factura_de_cost(pagina,firma_cim):
    from core import db
    from core.test_lot10_tva_incasare import _factura
    f=firma_cim
    with db.get_conn(f["schema"]) as c,c.cursor() as cur:
        for nr in ("T-01","T-02"):
            _factura(cur,nr,"2026-10-10","primita",500)
    w=deschide(pagina,"operatiuni",firma=f["nume"])
    b=w.locator('button[data-op="marja_turism"]')
    b.wait_for(state="attached")
    if not b.is_visible():
        grup=b.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        w.locator(f'.rap-tab[data-grup="{grup}"]').click()
    b.click();w.locator("#op-calitate_client").select_option("PF",force=True)
    w.locator("#op-intermediar").select_option("false",force=True)
    w.locator("#op-incasat").fill("1210")
    doc=w.get_by_role("combobox",name=re.compile("factur|document.*cost",re.I))
    assert doc.count() or w.get_by_text("T-01",exact=False).count(),(1210-605,605*21//121,w.inner_text())
    assert not w.locator("#op-optiune_normal").is_visible()


def test_procedura_sesiune_cabinet_calificata(contabil_nativ,patron,firma_cim):
    from urllib.parse import urlparse
    email=os.environ.get("EMAIL_TEST")
    assert email=="patron@prisma-cont.test" and os.environ.get("JWT_SECRET"),"Mediul sintetic nu e calificat"
    assert urlparse(os.environ["PROBA_BAZA"]).hostname in ("localhost","127.0.0.1","::1")
    patron.firma(firma_cim["nume"]); w=deschide(contabil_nativ.pg,"declaratii",firma=F1)
    w.locator("#dec-tip").wait_for()
    assert w.locator("#dec-tip option").count()>1 and F1 in w.inner_text(),w.inner_text()


@pytest.mark.parametrize("suma_691,manual,asteptat", [(5000,None,5000),(5000,3500,3500),(0,None,0)],
                         ids=["din_cont","ajustare_manuala","fara_nota"])
def test_AC882_D101_preia_691_in_XML(pagina,firma_cim,suma_691,manual,asteptat):
    from core import db
    from e2e_bloc_b import _firma_gata
    from xml.etree import ElementTree as ET
    from base64 import b64decode
    f=firma_cim;_firma_gata(f)
    with db.get_conn(f["schema"]) as c,c.cursor() as cur:
        cur.execute("UPDATE firma_profil SET luna_preluare='2024-12-31',regim_fiscal='profit',caen='6201' WHERE id=1")
        if manual is not None:
            from core.ajustari_fiscale import adauga
            adauga(cur,f["schema"],2025,4,"P23",manual,"Ajustare explicită Z4")
        for d,cr,s in [("4111","704",40000),("691","4411",suma_691)]:
            if not s:
                continue
            cur.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES('2025-11-10','Probă Z4','manual','validata') RETURNING id")
            cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,%s,%s,%s)",(cur.fetchone()[0],d,cr,s))
    w=deschide(pagina,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for();alege_tipul(pagina,"d101",zona=TOP)
    alege_perioada(pagina,2025,zona=TOP)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/d101/valideaza")) as rezultat:
        w.locator("#dec-continua").click()
    r=rezultat.value
    if not r.ok or not r.json().get("xml_b64"):
        raise RuntimeError(f"Fixtura D101: {r.status} {r.text()[:400]}")
    xml=ET.fromstring(b64decode(r.json()["xml_b64"]))
    randuri=[x.get("P23") for x in xml.iter() if x.get("P23") is not None]
    from decimal import Decimal
    assert r.json().get("stare")=="valid",("Validatorul D101",r.json().get("stare"),r.json().get("erori"))
    valori=[Decimal(s) for s in randuri]
    assert valori==[asteptat] or (asteptat==0 and not valori),(asteptat,valori,r.json().get("avertismente"))

    rd48=[Decimal(el.get("P48")) for el in xml.iter() if el.get("P48") is not None]
    impozit=round((40000-suma_691+asteptat)*16/100)
    assert rd48==[impozit],(suma_691,manual,rd48,impozit)
    t=w.inner_text()
    if suma_691:
        assert "691" in t and re.search(r"rd\.?\s*23|P23|rândul 23",t,re.I),t
        if manual is not None:assert re.search(r"manual|Ajustare explicită Z4",t,re.I) and "3.500" in t
        else:assert re.search(r"preluat|rulaj|5\.000",t,re.I)
        urme=w.get_by_role("button",name=re.compile("surs|detalii|registr|ajust",re.I)).or_(w.get_by_role("link",name=re.compile("surs|registr|ajust",re.I)))
        assert urme.count(),"Lipsește trimiterea la calculul P23"
        urme.first.click()
        expect(w).to_contain_text(re.compile("Ajustare explicită Z4" if manual is not None else "691"))


@pytest.mark.parametrize("tip",["d300","d394"])
@pytest.mark.parametrize("zi",[11,12])
def test_AC897_ciorna_anterioara_inregistrarii_pe_ecran(pagina,firma_cim,tip,zi):
    from core import db
    from core.test_ciorne_decont_17_5_W import _z
    from e2e_bloc_b import _firma_gata
    f=firma_cim;_firma_gata(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET tip_decont='trimestrial',platitor_tva=true,platitor_tva_anaf_inceput='2026-08-12' WHERE id=1")
        c.execute("INSERT INTO vector_fiscal_perioade(obligatie,periodicitate,de_la) VALUES('tva','trimestrial','2026-08-12')")
        _z(c,f"2026-08-{zi}",f"Z-08-{zi}",[(21,100,21)])
    w=deschide(pagina,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for();alege_tipul(pagina,tip,zona=TOP)
    alege_perioada(pagina,2026,trim=3,zona=TOP)
    if tip=="d300":
        w.locator("#dec-continua").click()
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/"+tip+"/valideaza")) as rez:
        w.locator("#d300-regen" if tip=="d300" else "#dec-continua").click()
    r=rez.value
    if not r.ok or not r.json().get("xml_b64"):
        raise RuntimeError(f"Fixtura {tip}: HTTP {r.status} {r.text()[:350]}")
    expect(w.locator("#dec-se-genereaza")).to_have_count(0,timeout=45000)
    t=w.inner_text()
    assert (f"Z-08-{zi}" in t)==(zi==12),(tip,zi,t)
    if zi==12:
        assert re.search(r"Raport(ul|ului|ele)? Z",t) and re.search(r"valid(ează|area)",t,re.I),("Refuzul trebuie să spună cauza și pasul următor",t)


@pytest.mark.parametrize("modul,nod",[
    ("e2e_receptie_17_5_A5","test_AC453_rezultat_si_fluturas"),
    ("e2e_receptie_17_5_A5","test_AC639_calculatorul_din_firma"),
    ("e2e_lot11_z","test_def_c82_exporturile_saga_si_winmentor_au_valoarea_liniei_din_xml"),
    ("e2e_lot11_s9","test_def_c99_suprataxa_in_luna_cu_cm_aceeasi_pe_stat_fluturas_si_d112"),
],ids=["AC453","AC639","AC894","AC877_C99"])
def test_nodul_istoric_de_ecran_si_asteptarea_lui(modul,nod,tmp_path):
    """În aceste poziții obiectul corecției este chiar proba istorică. Păstrează corpul ei executabil."""
    import subprocess,sys
    from xml.etree import ElementTree as ET
    from pathlib import Path
    xml=tmp_path/"receptie.xml"
    nume=f"frontend_test/e2e/{modul}.py::{nod}"
    cale=Path(__file__).resolve().parents[2]
    comanda=[sys.executable,"-m","pytest","-q","--rootdir","frontend_test/e2e","-o","python_files=e2e_*.py",nume,"--junitxml="+str(xml)]
    proc=subprocess.run(comanda,cwd=cale,text=True,capture_output=True,timeout=240)
    if proc.returncode not in (0,1) or not xml.exists():
        raise RuntimeError(f"Rularea {nume} nu a ajuns la test: {proc.stdout[-1000:]}")
    cazuri=list(ET.parse(xml).iter("testcase"))
    if not cazuri or any(t.find("error") is not None or t.find("skipped") is not None for t in cazuri):
        raise RuntimeError(f"Pregătirea lui {nume}: {proc.stdout[-1100:]}")
    gresite={t.get("name"):t.find("failure").get("message","")[:600] for t in cazuri if t.find("failure") is not None}
    assert not gresite and proc.returncode==0,(nume,gresite)


def test_AC874_inventarul_cuprinde_documentele_nestinse(pagina,dosar_pfa):
    from core import db
    from core.test_lot10_tva_incasare import _factura
    f=dosar_pfa
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        _factura(c,"P5-07","2025-12-22","emisa",9000,0)
        _factura(c,"F-13","2025-12-23","primita",1800,0)
    w=deschide(pagina,"rip",firma=f["nume"])
    luna=w.locator(".pf-intro").filter(has_text=re.compile(r"Luna \d\d/\d{4}")).first
    for _ in range(25):
        t=luna.inner_text(); perioada=re.search(r"(\d\d)/(\d{4})",t)
        if not perioada:raise RuntimeError("Perioada RJIP nu e disponibilă")
        m,y=map(int,perioada.groups())
        if (y,m)==(2025,12):break
        w.locator("#r-prev" if (y,m)>(2025,12) else "#r-next").click()
        expect(luna).not_to_contain_text(perioada.group(0))
    expect(luna).to_contain_text("12/2025")
    w.locator("#r-inv").click()
    rez=w.locator(".pf-frand").filter(has_text="31.12.2025").first
    expect(rez).to_contain_text("Calculator")
    sume_pe_randuri_inventar(rez.inner_text())


def test_AC894_export_pe_firma_cu_stoc_cere_confirmarea(patron,firma_cim):
    from core import db
    from playwright.sync_api import TimeoutError as Expirat
    from e2e_lot11_z import test_def_c82_exporturile_saga_si_winmentor_au_valoarea_liniei_din_xml as verificare
    import zipfile
    f=firma_cim
    with db.get_conn(f["schema"]) as c,c.cursor() as cur:
        cur.execute("INSERT INTO articole(denumire,um,cont_stoc,cont_cheltuiala) VALUES('Martor marfă Z4','buc','371','607')")
    try:
        verificare(patron,f)
    except Expirat:
        act=patron.pg.get_by_role("button",name="Exportă oricum")
        if not act.count() or not act.first.is_visible():raise
        with patron.pg.expect_download(timeout=30000) as dl:
            act.first.click()
        with zipfile.ZipFile(dl.value.path()) as arh:
            cale=next(n for n in arh.namelist() if n.lower().startswith("facturi"))
            continut=arh.read(cale).decode("cp1250")
        assert "Item_1_TVA=21.11" in continut,continut[:400]
        raise AssertionError("Testul istoric așteaptă descărcarea înainte de «Exportă oricum». După clic, arhiva reală conține Item_1_TVA=21.11.") from None
    assert patron.pg.locator("#fac-winmentor-luna").count()==1


def test_AC877_eticheta_din_PDF_si_stat(pagina,firma_cim):
    from core import db
    from types import SimpleNamespace
    from e2e_lot11_a453 import _pdf_fluturas
    from e2e_lot11_s9 import _ETICHETA_SUPRATAXA
    f=firma_cim
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE salariati SET part_time=true, ore_zi=2, data_angajare='2026-01-05' WHERE nume='EX1'")
        c.execute("UPDATE salariu_istoric SET salariu_brut=1300,valabil_din='2026-01-05' WHERE salariat_id=(SELECT id FROM salariati WHERE nume='EX1')")
    w=salariat_pentru_cm(pagina,f)
    assert "EX1" in w.inner_text(),w.inner_text()
    pdf=" ".join(_pdf_fluturas(SimpleNamespace(pg=pagina)).split()).casefold()
    assert "ex1" in pdf and re.search("contribuții până la baza minimă",pdf,re.I),pdf[-1500:]
    assert " ".join(_ETICHETA_SUPRATAXA.casefold().split()) in pdf,(pdf[-1300:],_ETICHETA_SUPRATAXA)

@pytest.mark.parametrize("regim",["profit","micro"])
def test_AC881_D100_sursa_si_obligatia_lunara(pagina,firma_cim,regim):
    from core import db
    from e2e_bloc_b import _firma_gata
    from xml.etree import ElementTree as ET
    from base64 import b64decode
    f=firma_cim;_firma_gata(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET regim_fiscal=%s,tip_decont='trimestrial' WHERE id=1",(regim,))
        c.execute("INSERT INTO inregistrari(data,descriere,sursa,status,document_ref) VALUES('2026-10-25','Distribuire bacșiș','manual','validata','B-30') RETURNING id")
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'462','446',30)",(c.fetchone()[0],))
    w=deschide(pagina,"declaratii",firma=f["nume"])
    sel=w.locator("#dec-tip")
    sel.wait_for(state="attached")
    if w.locator("#dec-alte").count() and w.locator("#dec-alte").get_attribute("aria-expanded")!="true":w.locator("#dec-alte").click()
    expect(sel.locator("option").filter(has_text=re.compile("D100",re.I)).first).to_be_attached()
    opt=[o for o in sel.locator("option").all() if "D100" in o.inner_text() and re.search("lun|reținer|bacș",o.inner_text(),re.I)]
    if not opt:
        alege_tipul(pagina,"d100",zona=TOP)
        luna=w.locator("#dec-luna").or_(w.get_by_role("button",name=re.compile("lunar|reținere",re.I)))
        switch=w.get_by_role("button",name=re.compile("lunar|reținere",re.I)).first
        assert w.locator("#dec-luna option").count() or (switch.count() and switch.is_visible()),"D100 al lunii nu se poate selecta în cazul reținerii de 30 lei din bacșiș"
        if switch.count() and switch.is_visible():switch.click()
    else:sel.select_option(opt[0].get_attribute("value"),force=True)
    alege_perioada(pagina,2026,luna=10,zona=TOP)
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/declaratii/d100" in r.url) as resp:
        w.locator("#dec-continua").click()
    body=resp.value.json()
    assert resp.value.ok,body
    raw=b64decode(body["xml_b64"]) if "xml_b64" in body else body["xml"]
    xml=ET.fromstring(raw)
    assert [int(r.get("suma_plata")) for r in xml.findall("{*}obligatie") if r.get("cod_oblig")=="690"]==[30]
    assert not any(r.get("cod_oblig") in ("103","100","121") for r in xml.findall("{*}obligatie"))


def test_AC898_parcurs_declaratii_si_jeton_incarcat(pagina):
    from pathlib import Path
    from urllib.parse import parse_qs,urlsplit
    import sys
    rad=Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(rad))
    import versioneaza_assets as generator
    tinta=(rad/"static/js/ecrane/declaratii.js").resolve()
    refs=[r for r in generator.descopera() if Path(r["tinta"]).resolve()==tinta]
    assert refs
    cereri=[]
    pagina.on("response",lambda r:cereri.append(r.url) if urlsplit(r.url).path.endswith("/declaratii.js") and r.ok else None)
    w=deschide(pagina,"declaratii",firma=F1);w.locator("#dec-tip").wait_for(state="attached")
    alege_tipul(pagina,"d300",zona=TOP);alege_perioada(pagina,2026,luna=11,zona=TOP)
    assert w.locator("#dec-tip").input_value()=="d300" and w.locator("#dec-an").input_value()=="2026"
    urls=cereri+pagina.evaluate("performance.getEntriesByType('resource').map(e=>e.name).filter(u=>new URL(u).pathname.endsWith('/declaratii.js'))")
    tokens={parse_qs(urlsplit(url).query).get("v",[""])[0] for url in urls}
    assert tokens=={refs[0]["token_asteptat"]},(tokens,refs[0]["token_asteptat"])
    assert all(r["token_curent"]==r["token_asteptat"] for r in refs)


@pytest.mark.parametrize("caz",["calendar","titular","fara_titular"])
def test_AC876_din_calendar_si_identitate_pe_firma(pagina,dosar_pfa,caz,contabil_nativ):
    f=dosar_pfa;cnp="1800101221144"
    if caz=="calendar":
        w=deschide(pagina,"declaratii",firma=f["nume"])
        opt=w.locator("#dec-tip option[value=d212]");opt.first.wait_for(state="attached")
        assert any("datorat" in o.evaluate("e=>e.parentElement.label||''").lower() and "2025" in o.inner_text() for o in opt.all())
        home(pagina)
        card=pagina.locator("button.cab-card:has([data-cheie=termene])")
        if not card.is_visible():
            card.locator("xpath=ancestor::section[1]").locator("button[aria-controls]").first.click()
        card.click();w=window(pagina)
        lin=w.locator("tr").filter(has_text="D212").filter(has_text=re.compile(r"25(?:[. /]05[. /]2026| mai(?: 2026)?)",re.I))
        expect(lin.first).to_be_visible()
        assert lin.count(),w.inner_text()
        lin.first.get_by_role("button",name="Deschide",exact=True).click()
        firma=w.locator("#term-firme .mig-frand").filter(has_text=f["nume"])
        expect(firma).to_have_count(1)
        expect(firma).to_contain_text("2025")
        assert firma.count()==1 and "2025" in firma.inner_text()
        firma.get_by_role("button",name="Deschide declarația").click()
        assert w.locator("#dec-tip").input_value()=="d212"
        assert w.locator("#dec-an").input_value()=="2025"
        return
    w=deschide(pagina,"datefirma",firma=f["nume"])
    w.locator("#df-salveaza").wait_for(state="attached")
    camp=w.get_by_label(re.compile("CNP.*titular|titular.*CNP",re.I))
    assert camp.count()==1,"În Date firmă lipsește CNP-ul titularului PFA"
    camp.fill("" if caz=="fara_titular" else cnp);w.locator("#df-salveaza").click();pagina.wait_for_load_state("networkidle")
    for nr in range(2):
        w=deschide(pagina,"declaratii",firma=f["nume"]);w.locator("#dec-tip").wait_for(state="attached")
        alege_tipul(pagina,"d212",zona=TOP);alege_perioada(pagina,2025,zona=TOP)
        w.locator("#dec-continua").click()
        cif=w.locator("#d212-cnp");cif.wait_for(state="attached")
        assert cif.input_value()==("" if caz=="fara_titular" else cnp)
        if caz=="fara_titular":
            assert re.search(r"(completeaz|lipse|necesar)[^\n]{0,90}CNP|CNP[^\n]{0,90}(completeaz|lipse|necesar)",w.inner_text(),re.I),w.inner_text()
            assert re.search(r"Date firm",w.inner_text(),re.I),"Mesajul trebuie să spună unde se completează CNP-ul titularului"
    w=deschide(contabil_nativ.pg,"datefirma",firma=F4)
    w.locator("#df-salveaza").wait_for(state="attached")
    camp=w.get_by_label(re.compile("CNP.*titular|titular.*CNP",re.I))
    assert not camp.count() or camp.input_value()!=cnp


@pytest.mark.parametrize("document",["aport","restituire","amenda","calculator","serviciu","incasare"])
def test_AC871_tipul_operatiunii_importate_si_corectarea(pagina,dosar_pfa,document):
    from core import db,reconciliere_api
    f=dosar_pfa
    date={"aport":(3000,"Aport titular","aport"),"restituire":(-1500,"Restituire aport titular","aport_retragere"),
          "amenda":(-500,"Amendă contravențională","cheltuiala_nedeductibila"),
          "calculator":(-4800,"Calculator mijloc fix MF-P5","cheltuiala_nedeductibila"),
          "serviciu":(-2000,"Consultanță factura SERV-99","cheltuiala_deductibila"),
          "incasare":(6000,"Încasare factura Client 010","activitate")}
    suma,exp,cat=date[document]
    lin=dict(data="2026-11-02",suma=suma,detalii=exp,referinta="Z4-R-"+document)
    with db.get_conn(f["schema"]) as cn:reconciliere_api.importa_extras(cn,f["schema"],[lin],fisier="proba-z4.csv")
    w=deschide(pagina,"rip",firma=f["nume"]);w.locator("#r-imp-banca").click()
    r=w.locator(".pf-frand").filter(has_text=exp).first;expect(r).to_be_visible()
    def gasite():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT id,banca_linie_id,categorie,suma FROM rip_operatiuni WHERE banca_linie_id IS NOT NULL")
            return c.fetchall()
    initial=gasite()
    assert len(initial)==1 and initial[0][2:]==(cat,abs(suma)),(document,initial)
    ed=r.get_by_role("button",name=re.compile("modific|corect|edite",re.I))
    assert ed.count()==1,"Ciorna importată nu oferă corectarea în loc"
    ed.click()
    doc=w.get_by_label(re.compile("Document nr|Număr document",re.I)).last
    doc.fill("CORECTAT-"+document)
    w.get_by_role("button",name=re.compile("salvează.*(corec|modif)|salvează$",re.I)).last.click()
    assert gasite()==initial,"Corectarea trebuie să păstreze rândul și linia extrasului"
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT document_numar FROM rip_operatiuni WHERE id=%s",(initial[0][0],))
        assert c.fetchone()==("CORECTAT-"+document,)
    w.locator("#r-imp-banca").click();pagina.wait_for_load_state("networkidle")
    assert gasite()==initial
    with db.get_conn(f["schema"]) as cn:
        reconciliere_api.importa_extras(cn,f["schema"],[dict(lin,detalii=exp+" document nou",referinta="Z4-R-NOU")],fisier="proba-z4-nou.csv")
    w.locator("#r-imp-banca").click();pagina.wait_for_load_state("networkidle")
    assert len(gasite())==2 and len({v[1] for v in gasite()})==2


@pytest.mark.parametrize("drum",["factura_serviciu","factura_calculator","date","preluare","MF_gol","SRL"])
def test_AC872_partida_simpla_pe_ecranele_firmei(pagina,drum):
    from conftest import firma_noua
    from core import db
    for f in firma_noua("srl" if drum=="SRL" else "pfa"):
        if drum.startswith("factura") or drum=="SRL":
            w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"],f["nume"])
            w.locator("#pm-numar").wait_for()
            if drum=="SRL":
                assert w.get_by_text(re.compile(r"Contul facturii.*\*")).count()
                return
            assert not w.get_by_text(re.compile(r"Contul facturii.*\*")).count()
            for k,v in [("furnizor","Furnizor Probe SRL"),("cui","14399840"),("adresa","Strada Probe 1"),
                    ("oras","București"),("numar","PFA-872"),("data","2026-11-05"),("l1-cantitate","1"),
                    ("l1-um","buc"),("l1-descriere","Calculator" if drum.endswith("calculator") else "Serviciu"),
                    ("l1-pret","4800" if drum.endswith("calculator") else "2000")]:
                w.locator("#pm-"+k).fill(v)
            cat=w.get_by_label(re.compile("categor|natur",re.I)).first
            if cat.count():
                o=cat.locator("option").filter(has_text=re.compile("imobiliz|mijloc fix" if drum.endswith("calculator") else "servicii",re.I))
                assert o.count();cat.select_option(o.first.get_attribute("value"))
            w.locator("#pm-valideaza").click()
            ok=pagina.locator("#ca-ok")
            if ok.is_visible():ok.click()
            pagina.wait_for_load_state("networkidle")
            with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
                c.execute("SELECT i.status FROM inregistrari i JOIN facturi f ON f.id=i.factura_id WHERE f.numar='PFA-872'")
                assert c.fetchall()==[("validata",)]
            assert not re.search(r"ciornă.{0,30}validat",w.inner_text(),re.I)
        elif drum=="MF_gol":
            w=deschide(pagina,"mijloace",firma=f["nume"])
            w.get_by_text(re.compile("nu are mijloace|niciun|nu (?:ai|există)",re.I)).first.wait_for()
            instructiuni=w.inner_text()
            assert re.search(r"facturi primite|operațiuni",instructiuni,re.I) and re.search("factur|achizi",instructiuni,re.I)
            w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"],f["nume"])
            assert w.locator("#pm-numar").is_visible()
        elif drum=="date":
            w=deschide(pagina,"datefirma",firma=f["nume"])
            w.locator("#df-salveaza").wait_for(state="attached")
            assert re.search(r"partidă simplă|încasări și plăți",w.inner_text(),re.I)
            assert not w.get_by_text(re.compile("cont.{0,10}(venit|cheltuială).{0,10}obligatoriu",re.I)).count()
        else:
            w=deschide(pagina,"import",firma=f["nume"])
            w.locator(".mig-frand").first.wait_for()
            assert re.search("registrul de încasări|partidă simplă|RJIP",w.inner_text(),re.I)
            assert not re.search(r"balanța de (?:preluare|verificare).{0,35}obligatorie",w.inner_text(),re.I)


@pytest.mark.parametrize("caz",["unica","cui","ambigua"])
def test_AC872_banca_potrivirea_pe_referinta_si_data(pagina,dosar_pfa,caz):
    from core import db,reconciliere_api
    from core.test_lot10_tva_incasare import _factura
    f=dosar_pfa;s=f["schema"]
    with db.get_conn(s) as cn,cn.cursor() as c:
        for i,zi in enumerate(["2026-11-01","2026-11-30"]+(["2026-11-02"] if caz=="ambigua" else [])):
            fid=_factura(c,"NR-872",zi,"primita",100,cota=0)
            c.execute("UPDATE facturi SET tert_nume=%s,tert_cui=%s,data_scadenta=%s WHERE id=%s",("Furnizor "+str(i),["14399840","40571235","40510009"][i],zi,fid))
        lin=dict(data="2026-11-10",suma=-100,detalii="Plată factura NR-872",referinta="NR-872")
        if caz=="cui":lin.update(cui_partener="14399840",detalii="Plată 14399840 factura NR-872")
        reconciliere_api.importa_extras(cn,s,[lin],fisier="PFA-872.csv")
    w=deschide(pagina,"banca",firma=f["nume"])
    r=w.locator("tbody[data-linie-id]").filter(has_text="Plată").first;r.locator(".tn-deschide").click()
    t=r.inner_text()
    assert "Furnizor 0" in t and "Furnizor 1" not in t,t
    if caz=="ambigua":
        assert "Furnizor 2" in t and re.search("alege|ambigu",t,re.I)
        with db.get_conn(s) as cn,cn.cursor() as c:
            c.execute("SELECT status FROM extras_linii");assert all(x[0]!="contat" for x in c.fetchall())
    else:
        assert re.search("NR-872",t) and not re.search("cont corespondent.{0,16}obligator",t,re.I)
        a=r.get_by_role("button",name=re.compile("^contează$|^confirm|înregistreaz|asociaz",re.I)).first
        assert a.count();a.click();pagina.wait_for_load_state("networkidle")
        assert re.search("RJIP|registrul de încasări|înregistrat|contat",w.inner_text(),re.I) and not re.search("notă ciornă",r.inner_text(),re.I)


@pytest.mark.parametrize("caz",["sursa","manual","gol","SRL"])
def test_AC873_totaluri_surse_si_reconciliere(pagina,dosar_pfa,caz):
    from core import db
    from core.test_regresii_17_5_Z4 import genereaza
    from xml.etree import ElementTree as ET
    f=dosar_pfa
    if caz=="SRL":
        w=deschide(pagina,"regfiscal",firma="F2 Profit Amortizare SRL")
        w.locator("#rf-an").wait_for(state="attached")
        assert re.search("impozit pe profit",w.inner_text(),re.I) or w.locator("#rf-var option").filter(has_text=re.compile("profit",re.I)).count()
        return
    an=2024 if caz=="gol" else 2025
    def registru():
        w=deschide(pagina,"regfiscal",firma=f["nume"])
        a=w.locator("#rf-an");a.wait_for();a.fill(str(an));a.dispatch_event("change");pagina.wait_for_load_state("networkidle")
        return w
    w=registru()
    for _ in range(2):
        t=w.inner_text()
        assert "Ce nu s-a putut cita" not in t,t
        assert re.search("activit[ăa]ți independente",t,re.I) and not re.search("impozit pe profit",t,re.I)
        asteptat=(0,0,0) if caz=="gol" else (78000,18200,59800)
        for et,v in zip(("venit brut","cheltuieli deductibile","venit net"),asteptat):
            assert re.search(et+r"[^\n]{0,80}"+format(v,",").replace(",",r"\.")+r"(?:,00)?\b",t,re.I),(et,v,t)
        if caz=="gol":return
        for doc in ("EX-002","EX-003","Calculator"):
            sursa=w.get_by_role("link",name=re.compile(doc,re.I)).or_(w.get_by_role("button",name=re.compile(doc,re.I)))
            assert sursa.count() and sursa.first.is_visible(),doc
        if caz=="manual" and _==0:
            w.locator("#rf-sursa_venit").fill("Amortizare Calculator")
            w.locator("#rf-venit_brut").fill("0");w.locator("#rf-cheltuieli_deductibile").fill("200")
            for sel in ("#rf-categorie","#rf-mod_venit_net"):
                camp=w.locator(sel);o=camp.locator("option").filter(has_text=re.compile("independent|real",re.I))
                assert o.count();camp.select_option(o.first.get_attribute("value"))
            w.locator("#rf-adauga").click();pagina.wait_for_load_state("networkidle")
            assert re.search("deja|reconcil|aceeași|preluat",w.inner_text(),re.I)
        w=registru()
    with db.get_conn(f["schema"]) as cn:xml=ET.fromstring(genereaza(cn,f["schema"]))
    assert xml.find("{*}cap11").get("venit_net_anual")=="59800"


@pytest.mark.parametrize("gest",["adaugare","modificare","stergere","validare","import_banca","import_casa","mutare_din","mutare_in","redeschidere"])
def test_AC875_blocare_pe_ambele_date_si_redeschidere(pagina,dosar_pfa,gest):
    from core import db,rip_api,reconciliere_api
    from core.test_regresii_17_5_Z4 import genereaza
    from types import SimpleNamespace
    from e2e_bloc_a import _api
    f=dosar_pfa;s=f["schema"];b=f"/tenants/{f['tenant_id']}/rip"
    op=dict(data_operatiune="2025-12-30",tip="plata",suma=100,metoda="banca",explicatie="Z4-100",categorie="cheltuiala_deductibila",deductibilitate="integral")
    with db.get_conn(s) as cn:
        iddec=rip_api.adauga(cn,s,op)["id"]
        idian=rip_api.adauga(cn,s,dict(op,data_operatiune="2026-01-09"))["id"]
        reconciliere_api.importa_extras(cn,s,[dict(data="2025-12-30",suma=-100,detalii="TEST Z4")],fisier="AC875.csv")
        xml=genereaza(cn,s)
    w=deschide(pagina,"inchidere",firma=f["nume"])
    w.get_by_text("Evidența facturilor",exact=True).first.wait_for()
    but=w.get_by_role("button",name=re.compile("închide registrul de încasări",re.I))
    assert but.count() and but.is_visible(),"Închiderea nu oferă blocarea registrului PFA"
    for luna in (10,11,12):
        data=w.get_by_label(re.compile("luna|perioada",re.I)).first
        data.fill(f"2025-{luna:02}") if data.get_attribute("type")=="month" else data.select_option(label=f"{luna:02}/2025")
        but.click()
        if pagina.locator("#ca-ok").is_visible():pagina.locator("#ca-ok").click()
        expect(w).to_contain_text(re.compile("blocat|închis",re.I))
    api=lambda m,p,co=None:_api(SimpleNamespace(pg=pagina),m,b+p,co)
    def stare():
        with db.get_conn(s) as cn,cn.cursor() as c:
            c.execute("SELECT id,status,data_operatiune,suma FROM rip_operatiuni ORDER BY id")
            return c.fetchall(),genereaza(cn,s)
    vechi=stare()
    if gest=="redeschidere":
        r=api("PUT",f"/operatiuni/{idian}/valideaza",{});assert r["status"]==200,r
        assert stare()[1]==xml
        w.get_by_role("button",name=re.compile("redeschide",re.I)).click()
        if pagina.locator("#ca-ok").is_visible():pagina.locator("#ca-ok").click()
        expect(w).to_contain_text(re.compile("redeschis",re.I))
        r=api("PUT",f"/operatiuni/{iddec}/valideaza",{});assert r["status"]==200,r
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("SELECT descriere,felul FROM public.jurnal_actiuni WHERE firma_id=%s",(f["tenant_id"],))
            assert any("redesch" in str(x).lower() for x in c.fetchall())
        return
    # Revede în registru perioada blocată pe care tocmai a închis-o contabilul.
    # Cererile de mai jos verifică separat că aceeași regulă ține și la scriere.
    registru=deschide(pagina,"rip",firma=f["nume"])
    cauta_luna_rjip(pagina,registru,2025,12)
    motiv=registru.get_by_text(re.compile("registr.{0,60}închis|perioad.{0,40}blocat|redeschid",re.I))
    assert motiv.count() and any(x.is_visible() for x in motiv.all()),registru.inner_text()
    assert re.search(r"redeschid",registru.inner_text(),re.I),"Lângă refuz trebuie spus că registrul se poate redeschide"
    rand=registru.locator(".pf-frand").filter(has_text="Z4-100").first
    campuri={"validare":rand.locator("[data-val]"),"stergere":rand.locator("[data-del]"),
             "adaugare":registru.locator("#r-toggle"),"import_banca":registru.locator("#r-imp-banca"),
             "import_casa":registru.locator("#r-imp-casa"),"modificare":rand.get_by_role("button",name=re.compile("modific|corect",re.I)),
             "mutare_din":rand.get_by_role("button",name=re.compile("modific|corect",re.I))}
    if gest in campuri:
        buton=campuri[gest]
        if buton.count() and buton.first.is_visible() and not (buton.first.is_disabled() or buton.first.get_attribute("aria-disabled")=="true"):
            buton.first.click()
            assert re.search(r"închis|blocat|redeschid",registru.inner_text(),re.I)
        assert stare()==vechi
    metode={"adaugare":("POST","/operatiuni",op),"modificare":("PUT",f"/operatiuni/{iddec}",dict(op,suma=120)),
        "stergere":("DELETE",f"/operatiuni/{iddec}",None),"validare":("PUT",f"/operatiuni/{iddec}/valideaza",{}),
        "import_banca":("POST","/import-banca?an=2025&luna=12",{}),"import_casa":("POST","/import-casa?an=2025&luna=12",{}),
        "mutare_din":("PUT",f"/operatiuni/{iddec}",dict(op,data_operatiune="2026-01-08")),
        "mutare_in":("PUT",f"/operatiuni/{idian}",op)}
    resp=api(*metode[gest]);assert resp["status"] in (409,422,423) and re.search("blocat|închis",str(resp["json"]),re.I),resp
    assert stare()==vechi and vechi[1]==xml

# Contractul acestui grup privește redarea refuzului. Se schimbă numai răspunsul
# cererii identificate. Toate datele preliminare sunt citite din aplicația locală.
_RAMURI_700 = {
    "admin": ("GET", "**/admin/activitate/cabinet/*"),
    "verifica_cui": ("GET", "**/public/verifica-cui/*"),
    "brut": ("POST", "**/prapastie-salariu"),
    "reges": ("POST", "**/reges-trimite-salariat"),
    "casa": ("POST", "**/casa/previzualizare"),
    "plan": ("GET", "**/plan-conturi"),
    "bonuri": ("GET", "**/bonuri/de-verificat"),
    "clienti_contract": ("GET", "**/clienti"),
    "control_detaliu": ("GET", "**/control-fiscal/*"),
    "numar_firme": ("GET", "**/tenants"),
    "salvare_cm": ("POST", "**/salariati/*/concedii"),
    "asociati": ("POST", "**/asociati-import"),
    "corectura_cui": ("POST", "**/cui/corectura"),
    "chitanta": ("POST", "**/chitante"),
    "email": ("POST", "**/facturi/*/email"),
}


def deschide_ramura_700(pg, f, ramura, instaleaza):
    from core import db
    nume=f["nume"]
    if ramura=="admin":
        home(pg)
        pg.evaluate("""async () => {
          const zona = document.createElement('main'); zona.id='audit-cabinet';
          document.body.append(zona);
          const nav={setInapoi(){}, deschide(t,render){return render(zona,nav)}};
          const m=await import('/static/js/ecrane/admin_activitate.js');
          await m.randeazaAdminActivitate(zona,nav);
        }""")
        instaleaza();pg.locator("#audit-cabinet [data-fisa]").first.click()
        return pg.locator("#audit-cabinet")
    if ramura=="control_detaliu":
        home(pg)
        card=pg.locator("button.cab-card:has([data-cheie='control'])")
        if not card.is_visible():
            card.locator("xpath=ancestor::section[1]").locator("button[aria-controls]").first.click()
        card.click();w=window(pg)
        w.locator("tr").filter(has_text=F1).first.wait_for()
        instaleaza();w.locator("tr").filter(has_text=F1).first.get_by_role("button",name="Deschide").click()
        return window(pg)
    if ramura=="numar_firme":
        instaleaza();home(pg)
        return pg.locator("button.cab-card:has([data-cheie='firme'])")
    if ramura=="verifica_cui":
        home(pg);pg.locator("button.cab-card:has([data-cheie='firme'])").click()
        w=window(pg);w.locator("#opt-existente").click();w.locator("#firme-adauga").click()
        instaleaza();w.locator("#fn-cui").fill("14399840")
        return w
    if ramura in ("plan","bonuri"):
        instaleaza();return deschide(pg,{"plan":"planconturi","bonuri":"bonuri"}[ramura],firma=nume)
    if ramura=="brut":
        w=deschide(pg,"salariati",["#sp-salariat-nou"],nume)
        instaleaza();w.locator("#sn-salariu_brut").fill("4500");w.locator("#sn-salariu_brut").blur()
        return w
    if ramura=="casa":
        w=deschide(pg,"casa",["#c-toggle"],nume)
        w.locator("#c-data").fill("2026-11-06");w.locator("#c-cat").select_option("plata_furnizor",force=True)
        w.locator("#c-part").fill("Furnizor Z4");w.locator("#c-cui").fill("14399840")
        instaleaza();w.locator("#c-suma").fill("500");w.locator("#c-suma").blur()
        return w
    if ramura=="clienti_contract":
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("INSERT INTO contracte_sabloane(nume,continut) VALUES('Model Z4','Contract cu clientul ales') RETURNING id")
            sid=c.fetchone()[0]
        w=deschide(pg,"contracte",firma=nume)
        instaleaza();w.locator(f"button[data-gen='{sid}']").click()
        return window(pg)
    if ramura=="reges":
        from core import repo_salariati
        with db.get_conn() as cn,cn.cursor() as c:
            repo_salariati.salveaza_cheile_reges(c,f["tenant_id"],"sintetic","marcaj-local","test")
        try:
            w=salariat_pentru_cm(pg,f);but=w.locator("button[data-reges]")
            but.wait_for(state="attached")
            if not but.is_visible():w.locator("#ss-mai-multe > summary").click()
            but.click();w=window(pg);w.locator("#rg-adresa").fill("Strada Probe 7, București")
            instaleaza();w.locator("#rg-trimite").click()
        finally:
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("DELETE FROM public.reges_chei WHERE tenant_id=%s AND username='sintetic'",(f["tenant_id"],))
        return window(pg)
    if ramura=="salvare_cm":
        w=salariat_pentru_cm(pg,f);w.locator("#ss-butoane [data-cm]").click();w=window(pg);w.locator("#cm-nou").click()
        w.locator("#cm-cod").select_option("01",force=True)
        for key,val in [("serie","PL"),("numar","90001"),("acord","2026-11-16"),("inceput","2026-11-16"),("sfarsit","2026-11-20"),("ven6","18000"),("zile6","120"),("stagiu","Adeverință de stagiu 2026")]:
            w.locator("#cm-"+key).fill(val)
        for key in ("continuare","spital","program-national"):
            w.locator(".alegere-butoane:has(+ #cm-"+key+") button[data-valoare='false']").click()
        instaleaza();w.locator("#cm-calc").click()
        return window(pg)
    if ramura=="asociati":
        from e2e_lot12_migr import asociati_60_40
        w=deschide(pg,"import",firma=nume);w.locator(".mig-frand").filter(has_text="Asocia").first.click()
        w.locator("#mig-file").set_input_files({"name":"asociati.csv","mimeType":"text/csv","buffer":asociati_60_40()})
        instaleaza();w.locator("#mig-salveaza-asoc").click()
        return window(pg)
    if ramura=="corectura_cui":
        w=deschide(pg,"datefirma",firma=nume);w.locator("#df-cui-corecteaza").click()
        w.locator("#df-cui-nou").fill("14399840");instaleaza();w.locator("#df-cui-continua").click()
        return window(pg)
    from core.test_lot10_tva_incasare import _factura
    from core.ceas_proba import MOMENT_REF
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        fid=_factura(c,"Z4-001",MOMENT_REF.date().isoformat(),"emisa",100,21)
        c.execute("UPDATE facturi SET data_scadenta=data_emitere WHERE id=%s",(fid,))
    w=deschide(pg,"facturi",["#fac-istoric"],nume);w.locator(f'button[data-id="{fid}"]').first.click()
    instaleaza()
    if ramura=="email":
        w.locator("#fd-email").click();w.locator("#fd-email-input").fill("test@example.invalid")
        w.locator("#fd-email-send").click()
    elif ramura=="chitanta":
        w.locator("#fd-chitanta").click();w.locator("#fd-chit-ok").click()
    else:raise ValueError(ramura)
    return window(pg)


@pytest.mark.parametrize("ramura",list(_RAMURI_700))
@pytest.mark.parametrize("mesaj",["Motiv transmis de serviciu","Document <b>incomplet</b>",""],ids=["motiv","markup_inert","rezerva"])
def test_AC612_motivul_pe_ramurile_din_paragraful_700(pagina,browser,firma_cim,ramura,mesaj):
    from contextlib import ExitStack
    method,pattern=_RAMURI_700[ramura]
    with ExitStack() as stack:
        pg=pagina
        if ramura=="admin":
            from e2e_receptie_17_5_A5 import utilizator
            ctx=stack.enter_context(sesiune_izolata(browser,utilizator(True),1366,768))
            pg=ctx.new_page()
        pg.set_default_timeout(4500)
        vazute=[]
        def intercept(route):
            if route.request.method!=method:
                route.continue_()
                return
            vazute.append(route.request.url)
            route.fulfill(status=422,json={"detail":mesaj})
        def instaleaza():
            pg.route(pattern,intercept)
        zona=deschide_ramura_700(pg,firma_cim,ramura,instaleaza)
        for _ in range(30):
            if vazute:break
            pg.wait_for_timeout(100)
        if not vazute:
            raise RuntimeError(f"Proba nu a ajuns la cererea {method} {pattern} pentru {ramura}")
        pg.wait_for_load_state("networkidle")
        specific={"verifica_cui":"#fn-cui-info","brut":"#sn-prapastie","reges":"#rg-rez",
                  "casa":"#c-previz","email":"#fd-email-rez","chitanta":"#fd-chit-msg"}
        # Unele formulare mută zona mesajului în caseta comună «NU s-a salvat».
        if ramura in specific:
            loc=zona.locator(specific[ramura]+":visible, .refuz-salvare:visible, .caseta-refuz:visible").first
            if loc.count():zona=loc
        if mesaj:
            expect(zona).to_contain_text(mesaj,timeout=2400,use_inner_text=True)
            assert mesaj in zona.inner_text(),(ramura,mesaj,zona.inner_text())
        else:
            rezerva=re.compile(r"nu (?:s-a|s-au|se poate)|eroare|refuz|nereu[sș]|indisponibil|reîncearcă|trimiterea a eșuat|încearcă din nou",re.I)
            expect(zona).to_contain_text(rezerva,timeout=2400,use_inner_text=True)
            assert rezerva.search(zona.inner_text()),(ramura,zona.inner_text())
        assert zona.locator("b").filter(has_text="incomplet").count()==0


@pytest.mark.parametrize("ramura",["tipare","semafor","ai","capacitate","woo_ecran","control"])
@pytest.mark.parametrize("mesaj",["Detaliu A4","<b>Motiv A4</b>",""],ids=["motiv","markup_inert","rezerva"])
def test_AC612_martorii_A4_pentru_motiv_si_rezerva(pagina,ramura,mesaj):
    from types import SimpleNamespace
    from e2e_receptie_17_5_A4 import test_AC612_motiv_si_rezerva
    test_AC612_motiv_si_rezerva(SimpleNamespace(pg=pagina),ramura,mesaj)
    zona=pagina.locator("#probaA4")
    assert zona.is_visible() and (mesaj in zona.inner_text() if mesaj else re.search("nu s-a|nu s-au|eroare 422",zona.inner_text(),re.I))
    assert not zona.locator("b").filter(has_text="Motiv A4").count()

def bani_ro_z4(valoare):
    from decimal import Decimal
    gasit=re.search(r"[-−]?[0-9][0-9. ]*,[0-9]{2}",valoare)
    return Decimal(gasit.group().replace(" ","").replace(".","").replace(",",".").replace("−","-")) if gasit else None


@pytest.mark.parametrize("perioada",["ianuarie","februarie","profil_simplu","fara_activitate","nealocata","indisponibila"])
def test_AC901_perioada_din_portofoliu_si_firma_nealocata(perioada):
    from conftest import firma_noua
    from core import db,uc_cabinet
    from core.test_regresii_17_5_Z4 import inscrie
    for f in firma_noua("srl" if perioada=="profil_simplu" else "pfa"):
        with db.get_conn(f["schema"]) as cn:
            if perioada=="profil_simplu":
                with cn.cursor() as c:c.execute("UPDATE firma_profil SET tip_firma='pfa' WHERE id=1")
            if perioada not in ("fara_activitate","nealocata"):
                for data,val,cat in [("2026-01-08",9000,"activitate"),("2026-01-09",-1800,"cheltuiala_deductibila"),("2026-02-02",100,"activitate")]:
                    inscrie(cn,f["schema"],data,val,cat,"Martor "+data)
        luna=2 if perioada=="februarie" else 1
        ctx={"firm":f["cabinet_id"],"rol":"admin_firma"}
        if perioada=="nealocata":
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("SELECT id FROM public.users WHERE rol='angajat' AND activ AND accounting_firm_id=%s ORDER BY id LIMIT 1",(f["cabinet_id"],))
                uid,=c.fetchone()
                c.execute("SELECT count(*) FROM public.user_tenants WHERE user_id=%s AND tenant_id=%s",(uid,f["tenant_id"]))
                assert c.fetchone()==(0,)
            ctx.update(rol="angajat",uid=uid)
        if perioada=="indisponibila":
            # Numai firma nouă a probei. Referința este restaurată înaintea curățării ei.
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("UPDATE public.tenants SET schema_name=%s WHERE id=%s",("z4_indisponibila_"+str(f["tenant_id"]),f["tenant_id"]))
            try:
                portofoliu=uc_cabinet.cabinet_consolidare(2026,luna,ctx)
                indisponibila,=[r for r in portofoliu["firme"] if r["tenant_id"]==f["tenant_id"]]
                assert indisponibila["kpi"] is None
                assert portofoliu["total_partial"] and f["nume"] in portofoliu["firme_indisponibile"]
                assert not re.search("partidă simplă.{0,30}necuprinsă",str(indisponibila),re.I)
            finally:
                with db.get_conn() as cn,cn.cursor() as c:
                    c.execute("UPDATE public.tenants SET schema_name=%s WHERE id=%s",(f["schema"],f["tenant_id"]))
            continue
        portofoliu=uc_cabinet.cabinet_consolidare(2026,luna,ctx)
        randuri=[r for r in portofoliu["firme"] if r["tenant_id"]==f["tenant_id"]]
        if perioada=="nealocata":
            assert not randuri and f["nume"] not in portofoliu["firme_indisponibile"]
            continue
        rand,=randuri
        kpi=rand.get("kpi") or {}
        if kpi.get("venituri") is None:
            assert portofoliu["total_partial"] and f["nume"] in portofoliu["firme_indisponibile"]
        else:
            venit,chelt=(0,0) if perioada=="fara_activitate" else (9000+(100 if luna==2 else 0),1800)
            assert (kpi["venituri"],kpi["cheltuieli"],kpi.get("venit_net",kpi.get("profit")))==(venit,chelt,venit-chelt)


def test_AC871_dosarul_5_doua_importuri_si_inlocuirea_ciornei(pagina):
    from conftest import firma_noua
    from core import db,reconciliere_api
    from core.test_regresii_17_5_Z4 import RANDURI
    denumiri={"activitate":"Încasare factură de servicii","aport":"Aport titular",
              "aport_retragere":"Restituire aport titular","cheltuiala_deductibila":"Plată servicii curente"}
    for f in firma_noua("pfa"):
        linii=[]
        for i,(zi,suma,cat) in enumerate(RANDURI,1):
            descriere=denumiri.get(cat,"Amendă contravențională" if zi=="12-12" else "Achiziție calculator amortizabil")
            linii.append(dict(data="2025-"+zi,suma=suma,detalii=descriere+f" EX-{i:03}",referinta=f"EX-{i:03}"))
        with db.get_conn(f["schema"]) as cn:
            reconciliere_api.importa_extras(cn,f["schema"],linii,fisier="dosar5-an-2025.csv")
        w=deschide(pagina,"rip",firma=f["nume"])
        def luna_din_ecran():
            el=w.locator(".pf-intro").filter(has_text=re.compile(r"Luna \d\d/\d{4}")).first
            val=re.search(r"Luna (\d\d)/(\d{4})",el.inner_text())
            return int(val[2])*12+int(val[1])
        def citeste():
            with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
                c.execute("""SELECT data_operatiune,tip,suma,categorie,banca_linie_id,id FROM rip_operatiuni
                             ORDER BY data_operatiune""")
                return c.fetchall()
        for luna in (12,11,10,9,6,3,1):
            tinta=2025*12+luna
            for _pas in range(25):
                prez=luna_din_ecran()
                if prez==tinta:break
                actiune=w.locator("#r-prev" if prez>tinta else "#r-next")
                with pagina.expect_response(lambda r:"/rip" in r.url and r.request.method=="GET"):actiune.click()
                pagina.wait_for_load_state("networkidle")
            else:raise RuntimeError(f"Luna {luna}/2025 nu a putut fi selectată")
            for _ in range(2):
                with pagina.expect_response(lambda r:"/rip/" in r.url and r.request.method=="POST"):
                    w.locator("#r-imp-banca").click()
                pagina.wait_for_load_state("networkidle")
            if luna==12:
                date_dec=citeste()
                assert sum(r[2] for r in date_dec if r[1]=="plata")==4000
                # Ștergerea voluntară a ciornei și reimportul refac o singură legătură cu linia originală.
                inlocuit=date_dec[0]
                w.locator(f"[data-sterge='{inlocuit[-1]}'],[data-del='{inlocuit[-1]}']").first.click()
                confirm=pagina.locator("#caseta-atentie-activa #ca-ok")
                with pagina.expect_response(lambda r:r.request.method=="DELETE" and "/rip/operatiuni/" in r.url):
                    confirm.click()
                pagina.wait_for_load_state("networkidle")
                assert not any(r[-1]==inlocuit[-1] for r in citeste())
                cauta_luna_rjip(pagina,w,2025,12)
                with pagina.expect_response(lambda r:r.request.method=="POST" and "/rip/import-banca" in r.url) as reaplicat:
                    w.locator("#r-imp-banca").click()
                rez=reaplicat.value.json()
                assert reaplicat.value.ok,rez
                assert sum(r[-2]==inlocuit[-2] for r in citeste())==1,(inlocuit,citeste(),rez)
        toate=citeste()
        assert len(toate)==len({r[-2] for r in toate})==17
        assert [(str(r[0])[5:],r[2] if r[1]=="incasare" else -r[2],r[3]) for r in toate]==RANDURI
        assert sum(r[2] for r in toate if r[3]=="cheltuiala_deductibila")==18000

def test_AC881_D300_trimestrial_fara_luna_neeligibila(pagina,firma_cim):
    from core import db
    from core.test_c7_periodicitate_trimestriala import pft
    from e2e_bloc_b import _firma_gata,_patron
    from core import vector_fiscal_api
    f=firma_cim;_firma_gata(f)
    with db.get_conn(f["schema"]) as cn:
        r=vector_fiscal_api.salveaza(cn,"micro",True,"trimestrial",False,inreg_art317=False,tva_data_inceput="2025-01-01",user_id=_patron()[0])
        assert r.get("ok",True) is not False,r
    w=deschide(pagina,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for(state="attached");pagina.wait_for_load_state("networkidle")
    alege_tipul(pagina,"d300",zona=TOP)
    trimestru=w.locator("#dec-trim")
    assert trimestru.locator("option").count() and not w.locator("#dec-luna option[value='10']").count()
    alege_perioada(pagina,2026,trim=4,zona=TOP)
    assert trimestru.input_value()=="4"
    from core.declaratii_api import valideaza_cerere
    motive=valideaza_cerere("d300",{"an":2026,"luna":10},per_efectiv="trimestrial")
    assert len(motive)==1 and motive[0].endswith(pft.norma("d300","trimestrial"))

def cauta_luna_rjip(pagina, registru, an, luna):
    tinta=an*12+luna
    antet=registru.locator(".pf-intro").filter(has_text=re.compile(r"Luna \d\d/\d{4}")).first
    for _ in range(25):
        perioada=re.search(r"Luna (\d\d)/(\d{4})",antet.inner_text())
        prezent=int(perioada[2])*12+int(perioada[1])
        if prezent==tinta:return
        cuprins=antet.inner_text()
        registru.locator("#r-prev" if prezent>tinta else "#r-next").click()
        expect(antet).not_to_have_text(cuprins)
    raise RuntimeError(f"Registrul nu a ajuns la {luna}/{an}")


@pytest.mark.parametrize("document",["T-01","T-02","T-03"])
def test_AC429_audit2_marja_din_document_si_refuzuri(pagina,firma_cim,document):
    """Alege separat două facturi de 605 (marja 605, TVA 105) și una de 726 (marja 484, TVA 84). Confruntă ID-ul, sumele și nota. Referințele străine nu scriu."""
    from core import db
    from core.test_lot10_tva_incasare import _factura
    from conftest import firma_noua
    from decimal import Decimal
    from contextlib import contextmanager
    import copy
    firma=firma_cim
    with db.get_conn(firma["schema"]) as cn,cn.cursor() as c:
        ids={n:_factura(c,n,"2026-10-10","primita",baza) for n,baza in (("T-01",500),("T-02",500),("T-03",600))}
        c.execute("SELECT id,total FROM facturi ORDER BY id")
        assert c.fetchall()==[(ids["T-01"],605),(ids["T-02"],605),(ids["T-03"],726)]
    with contextmanager(firma_noua)() as alta:
        with db.get_conn(alta["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT setval(pg_get_serial_sequence('facturi','id'),98763)")
            strain=_factura(c,"ALTA-01","2026-10-10","primita",500)
        w=deschide(pagina,"operatiuni",firma=firma["nume"])
        b=w.locator('button[data-op="marja_turism"]');b.wait_for(state="attached")
        if not b.is_visible():
            grup=b.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
            w.locator(f'.rap-tab[data-grup="{grup}"]').click()
        b.click();w.locator("#op-data").fill("2026-10-20")
        w.locator("#op-calitate_client").select_option("PF",force=True)
        w.locator("#op-intermediar").select_option("false",force=True)
        assert not w.locator("#op-optiune_normal").is_visible()
        w.locator("#op-incasat").fill("1210")
        for k,v in (("cost_non_ue","0"),("cota","21")):
            input_=w.locator("#op-"+k)
            if k=="cota":
                input_.locator("option[value='21']").wait_for(state="attached")
                input_.select_option("21",force=True)
            elif input_.is_visible() and input_.is_editable():input_.fill(v)
        opt=w.locator("select").filter(has=w.locator("option").filter(has_text=document))
        altern=w.get_by_role("checkbox",name=re.compile(document))
        assert opt.count() or altern.count(),f"Lipsește alegerea documentului {document}"
        if opt.count():
            val=opt.first.locator("option").filter(has_text=document).get_attribute("value")
            opt.first.select_option(val,force=True)
        else:altern.check()
        with pagina.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/vanzare-marja-turism")) as em:
            w.locator("#op-trimite").click()
        rez=em.value
        assert rez.ok,rez.text()
        payload=rez.request.post_data_json
        def cai(v,path=()):
            if isinstance(v,dict):
                for k,s in v.items():yield from cai(s,path+(k,))
            elif isinstance(v,list):
                for i,s in enumerate(v):yield from cai(s,path+(i,))
            elif str(v)==str(ids[document]) and re.search("factur|doc|cost",str(path),re.I):yield path
        paths=list(cai(payload))
        assert len(paths)==1,(document,payload)
        r=rez.json();marja=1210-(726 if document=="T-03" else 605);tva=marja*21//121
        assert (Decimal(r["marja_bruta"]),Decimal(r["tva"]))==(marja,tva)
        def note():
            with db.get_conn(firma["schema"]) as cn,cn.cursor() as c:
                c.execute("SELECT i.id,l.cont_debit,l.cont_credit,l.suma FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id ORDER BY i.id,l.id")
                return c.fetchall()
        inainte=note()
        assert sum(v for i,d,cr,v in inainte if i==r["inregistrare_id"] and d=="4111" and cr=="4427")==tva
        assert sum(v for i,d,cr,v in inainte if i==r["inregistrare_id"] and d=="4111")==1210
        for inexistent in (999999,strain):
            fals=copy.deepcopy(payload);container=fals
            for k in paths[0][:-1]:container=container[k]
            container[paths[0][-1]]=inexistent
            cerere=pagina.request.post(rez.url,headers=rez.request.all_headers(),data=fals)
            assert cerere.status in (400,403,404,409,422) and note()==inainte,(inexistent,cerere.status,note())


def test_AC894_audit2_renuntarea_nu_descarca(patron,firma_cim):
    """Cu marfă în firmă, SAGA păstrează valoarea XML. La WinMentor contorul cererilor și al descărcărilor rămâne zero după Renunță, apoi unu după confirmare."""
    import time,zipfile
    from xml.etree import ElementTree as ET
    from core import db
    from e2e_lot11_z import pregateste_firma,_ubl_emisa,_cifrele,_importa_emisa,_istoric_luna
    f=firma_cim;pg=patron.pg
    pregateste_firma(patron,f,platitor=True,regim_fiscal="profit")
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("INSERT INTO articole(denumire,um,cont_stoc,cont_cheltuiala) VALUES('Martor Z4','buc','371','607')")
    tag="Z4C894"+str(time.time_ns())
    xml=_ubl_emisa(tag,_cifrele(f),f["nume"],linii=[("3.333","100.50",21)],subtotaluri=[("100.50","21.11",21)],bt109="100.50",bt110="21.11",bt112="121.61")
    fid=_importa_emisa(patron,f,tag,xml)
    _istoric_luna(patron,f)
    expect(pg.locator(f".fac-frand-btn[data-id='{fid}']")).to_be_visible()
    with pg.expect_download() as saga:pg.locator("#fac-saga-luna").click()
    with zipfile.ZipFile(saga.value.path()) as arh:
        p=next(n for n in arh.namelist() if tag in n and n.endswith(".xml"))
        arb=ET.fromstring(arh.read(p))
        assert arb.findtext(".//Valoare")=="100.50" and arb.findtext(".//TVA")=="21.11" and arb.findtext(".//Total")=="121.61"
    descarcari=[];cereri=[]
    pg.on("download",lambda dl:descarcari.append(dl))
    pg.on("request",lambda req:cereri.append(req.url) if req.method=="POST" and "/export-winmentor" in req.url else None)
    export=pg.locator("#fac-winmentor-luna")
    export.click();renunta=pg.get_by_role("button",name="Renunță",exact=True)
    expect(renunta).to_be_visible();renunta.click();expect(renunta).not_to_be_visible()
    pg.wait_for_load_state("networkidle")
    assert (descarcari,cereri)==([],[])
    export.click()
    with pg.expect_download() as wm:pg.get_by_role("button",name="Exportă oricum").click()
    with zipfile.ZipFile(wm.value.path()) as arh:
        text=arh.read(next(n for n in arh.namelist() if n.lower().startswith("facturi"))).decode("cp1250")
        assert "Item_1_TVA=21.11" in text
    assert len(descarcari)==len(cereri)==1


@pytest.mark.parametrize("origine",["inexistent","alta_firma"])
def test_AC429_audit2_cost_fara_document_nu_scrie(origine):
    """Refuzul serviciului când suma de 605 este plauzibilă, dar documentul indicat nu aparține registrului firmei. Jurnalul se recitește după cerere."""
    from contextlib import contextmanager
    from core import uc_tenants,db,erori
    from core.test_lot10_tva_incasare import _factura
    import os
    from conftest import firma_noua
    from decimal import Decimal
    noua=contextmanager(firma_noua)
    with noua() as firma,noua() as alta:
        with db.get_conn(alta["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT setval(pg_get_serial_sequence('facturi','id'),42899)")
            strain=_factura(c,"T-ALT","2026-10-10","primita",500)
        with db.get_conn(firma["schema"]) as cn,cn.cursor() as c:
            ids=[_factura(c,n,"2026-10-10","primita",500) for n in ("T-01","T-02")]
            c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid=c.fetchone()[0]
        def numara():
            with db.get_conn(firma["schema"]) as cn,cn.cursor() as c:
                c.execute("SELECT id FROM inregistrari ORDER BY id");return c.fetchall()
        corp=dict(data="2026-10-20",calitate_client="PF",intermediar=False,incasat=1210,cost_ue=605,cost_non_ue=0,cota=21,factura_cost_id=ids[0])
        corect=uc_tenants.vanzare_marja_turism(firma["tenant_id"],corp,{"uid":uid})
        assert (Decimal(corect["marja_bruta"]),Decimal(corect["tva"]))==(605,105)
        inainte=numara()
        ceruta=strain if origine=="alta_firma" else 999999
        assert ceruta not in ids and corect["inregistrare_id"] in [i for i, in inainte]
        refuz=None
        try:uc_tenants.vanzare_marja_turism(firma["tenant_id"],dict(corp,factura_cost_id=ceruta),{"uid":uid})
        except (erori.DateInvalide,erori.Inexistent,erori.Conflict) as e:refuz=str(e)
        dupa=numara()
        assert refuz and dupa==inainte,(origine,ceruta,refuz,inainte,dupa)


def xml_din_generator(pagina,dosar_pfa,cnp_din_profil=False):
    """Generează de la zero și întoarce octeții primiți de contabil."""
    w = deschide(pagina,"declaratii",firma=dosar_pfa["nume"])
    w.locator("#dec-tip option[value=d212]").first.wait_for(state="attached")
    alege_tipul(pagina,"d212",zona=TOP)
    alege_perioada(pagina,2025,zona=TOP)
    w.locator("#dec-continua").click()
    for camp,valoare in [("d212-cnp","1800101221144"),("d212-nume","PROBA TITULAR"),
                         ("d212-adr","Strada Probe"),("d212-caen","6201")]:
        if camp=="d212-cnp" and cnp_din_profil:
            assert w.locator("#"+camp).input_value()==valoare
        else:
            w.locator("#"+camp).fill(valoare)
    for selector,eticheta in [("#d212-rip","Da"),("#d212-exccass","nicio excepție")]:
        sel=w.locator(selector)
        optiune=sel.locator("option").filter(has_text=re.compile("^"+eticheta)).first
        assert optiune.count(),selector
        sel.select_option(value=optiune.get_attribute("value"),force=True)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/declaratii/d212/valideaza", timeout=90000) as raspuns:
        w.locator("#d212-regen").click()
    res=raspuns.value
    assert res.ok,res.status
    cerere=res.request.post_data_json
    assert cerere["manual"]["din_rip"] and not cerere["manual"].get("cap11"),cerere.get("an")
    import base64
    import hashlib
    data=res.json()
    octeti=base64.b64decode(data["xml_b64"], validate=True)
    assert hashlib.sha256(octeti).hexdigest()==data["amprenta_xml"]
    return octeti


def test_AC870_audit3_DUK_pe_octetii_din_ecran_inainte_si_dupa_D12(pagina,dosar_pfa,tmp_path):
    from pathlib import Path
    from decimal import Decimal
    from xml.etree import ElementTree as ET
    from core import db
    from core.test_regresii_17_5_Z4 import valideaza_octetii_anaf,inscrie
    xmluri=[]
    for etapa in ("inainte","dupa"):
        if etapa=="dupa":
            with db.get_conn(dosar_pfa["schema"]) as cn:
                inscrie(cn,dosar_pfa["schema"],"2026-01-08",9000,"activitate","P5-07")
                inscrie(cn,dosar_pfa["schema"],"2026-01-09",-1800,"cheltuiala_deductibila","F-13")
        octeti=xml_din_generator(pagina,dosar_pfa)
        dovada=valideaza_octetii_anaf(octeti,"D212",Path(os.environ.get("PROBE",tmp_path))/"AC870"/etapa)
        assert dovada["valid"] and dovada["sha256"]==dovada["dupa"],dovada
        xmluri.append(octeti)
    assert xmluri[0]==xmluri[1]
    rad=ET.fromstring(xmluri[0])
    cap=rad.find("{*}cap11"); oblig=rad.find("{*}oblig_realizat")
    assert tuple(Decimal(n.get(k)) for n,k in [(cap,"chelt_deduc"),(cap,"venit_net_anual"),(oblig,"cas_datorat"),(oblig,"cass_datorat_ai"),(oblig,"real_impozit_datorat_ai"),(oblig,"dif_de_plata")])==(18200,59800,12150,5980,4167,22297)


def test_AC876_audit3_doua_deschideri_si_DUK_pe_XML_ul_titularului(pagina,dosar_pfa,tmp_path):
    from pathlib import Path
    from xml.etree import ElementTree as ET
    from core.test_regresii_17_5_Z4 import valideaza_octetii_anaf
    f=dosar_pfa
    cnp="1800101221144"
    w=deschide(pagina,"datefirma",firma=f["nume"])
    w.locator("#df-salveaza").wait_for(state="attached")
    camp=w.get_by_label(re.compile("titular.*CNP|CNP.*titular",re.I))
    are_titular=camp.count()==1
    if are_titular:
        camp.fill(cnp);w.locator("#df-salveaza").click();pagina.wait_for_load_state("networkidle")
    xmluri=[]
    for etapa in ("prima","a_doua"):
        octeti=xml_din_generator(pagina,f,cnp_din_profil=are_titular)
        doc=ET.fromstring(octeti)
        assert doc.get("an_r")=="2025" and cnp in doc.attrib.values(),doc.attrib
        rezultat=valideaza_octetii_anaf(octeti,"D212",Path(os.environ.get("PROBE",tmp_path))/"AC876"/etapa)
        assert rezultat["valid"] and rezultat["sha256"]==rezultat["dupa"],rezultat
        xmluri.append(octeti)
    assert are_titular,"Am generat de două ori pe completare manuală. Lipsește câmpul titularului în Date firmă."
    assert xmluri[0]==xmluri[1]


def test_AC874_audit3_inventarul_la_31_decembrie_inainte_si_dupa_ianuarie(pagina,dosar_pfa):
    from core import db
    from core.test_regresii_17_5_Z4 import inscrie
    from core.test_lot10_tva_incasare import _factura
    f=dosar_pfa
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        _factura(c,"P5-07","2025-12-22","emisa",9000,0)
        _factura(c,"F-13","2025-12-23","primita",1800,0)
    fotografii=[]
    for dupa in (False,True):
        if dupa:
            with db.get_conn(f["schema"]) as cn:
                inscrie(cn,f["schema"],"2026-01-08",9000,"activitate","P5-07")
                inscrie(cn,f["schema"],"2026-01-09",-1800,"cheltuiala_deductibila","F-13")
        w=deschide(pagina,"rip",firma=f["nume"])
        ant=w.locator(".pf-intro").filter(has_text=re.compile(r"Luna \d\d/\d{4}")).first
        for _ in range(25):
            t=ant.inner_text();m=re.search(r"(\d\d)/(\d{4})",t)
            if not m:raise RuntimeError(t)
            if m[0]=="12/2025":break
            w.locator("#r-prev" if (int(m[2]),int(m[1]))>(2025,12) else "#r-next").click()
            expect(ant).not_to_contain_text(m[0])
        expect(ant).to_contain_text("12/2025");w.locator("#r-inv").click()
        zona=w.locator(".pf-frand").filter(has_text="31.12.2025").first
        expect(zona).to_contain_text("Calculator")
        fotografii.append(zona.inner_text().replace("\u00a0"," "))
    assert fotografii[0]==fotografii[1],fotografii
    sume_pe_randuri_inventar(fotografii[0])


@pytest.mark.parametrize("optiune",["include","exclude"])
@pytest.mark.parametrize("dim",[(610,599),(1366,768)],ids=["610x599","1366x768"])
def test_AC900_audit3_confirma_si_redeschide_pe_firma_distincta(pagina,firma_cim,optiune,dim):
    pagina.set_viewport_size(dict(width=dim[0],height=dim[1]))
    w=deschide(pagina,"declaratii",firma=firma_cim["nume"])
    w.locator("#dec-tip").wait_for();alege_tipul(pagina,"d112",zona=TOP)
    alege_perioada(pagina,2026,luna=11,zona=TOP);w.locator("#dec-continua").click()
    zona=w.locator("#dec-d112-alegere");zona.wait_for()
    but=zona.locator(f'input[name=d112-alegere][value="{optiune}"]')
    eticheta=but.locator("xpath=ancestor::label").inner_text().strip()
    assert len(eticheta)>5 and not but.is_checked(),eticheta
    but.check()
    w.get_by_role("button",name="Confirmă alegerea").click()
    schimba=w.get_by_role("button",name="Schimbă alegerea")
    expect(schimba).to_be_visible(timeout=45000)
    curent=w.locator("#dec-d112-alegeri")
    assert curent.inner_text().count("EX2 Test")==1 and eticheta in curent.inner_text(),curent.inner_text()
    schimba.click();zona.wait_for()
    assert zona.inner_text().count("EX2 Test")==1,zona.inner_text()
    ales=zona.locator("form.dec-alegere-pers").first
    assert re.search("confirmat|alegerea (?:salvată|curentă)",ales.inner_text(),re.I) and eticheta in ales.locator("p").inner_text(),ales.inner_text()


def rezerva_contabila(text):
    """Judecă o explicație operabilă; un cod HTTP ori «Eroare» izolat nu constituie mesaj."""
    if re.search(r"(?:\bHTTP\s*[:=]?\s*[45]\d{2}\b|\b(?:eroare|error)\s*[:=]?\s*[45]\d{2}\b|(?:^|\n)\s*(?:eroare|error|refuz)\s*[.!:]?\s*(?:$|\n))",text,re.I):
        return False
    return bool(re.search(r"nu (?:s-a|s-au) (?:putut |salvat|trimis|încărcat|generat|găsit|înregistrat)|nu se (?:poate|pot) (?:încărca|salva|trimite|verifica|genera|deschide)|reîncearcă|încearcă din nou|trimiterea a eșuat|(?:temporar indisponibil|indisponibil temporar)",text,re.I))


@pytest.mark.parametrize("ramura",list(_RAMURI_700))
def test_AC612_audit3_refuz_fara_motiv_explica_operatia(pagina,browser,firma_cim,ramura):
    mesaj=""
    from contextlib import ExitStack
    method,pattern=_RAMURI_700[ramura]
    with ExitStack() as stack:
        pg=pagina
        if ramura=="admin":
            from e2e_receptie_17_5_A5 import utilizator
            ctx=stack.enter_context(sesiune_izolata(browser,utilizator(True),1366,768))
            pg=ctx.new_page()
        pg.set_default_timeout(4500)
        vazute=[]
        def intercept(route):
            if route.request.method!=method:
                route.continue_()
                return
            vazute.append(route.request.url)
            route.fulfill(status=422,json={"detail":mesaj})
        def instaleaza():
            pg.route(pattern,intercept)
        zona=deschide_ramura_700(pg,firma_cim,ramura,instaleaza)
        for _ in range(30):
            if vazute:break
            pg.wait_for_timeout(100)
        if not vazute:
            raise RuntimeError(f"Proba nu a ajuns la cererea {method} {pattern} pentru {ramura}")
        pg.wait_for_load_state("networkidle")
        specific={"verifica_cui":"#fn-cui-info","brut":"#sn-prapastie","reges":"#rg-rez",
                  "casa":"#c-previz","email":"#fd-email-rez","chitanta":"#fd-chit-msg"}
        # Unele formulare mută zona mesajului în caseta comună «NU s-a salvat».
        if ramura in specific:
            loc=zona.locator(specific[ramura]+":visible, .refuz-salvare:visible, .caseta-refuz:visible").first
            if loc.count():zona=loc
        text=zona.inner_text()
        assert rezerva_contabila(text),(ramura,text)


@pytest.mark.parametrize("ramura",["tipare","semafor","ai","capacitate","woo_ecran","control"])
def test_AC612_audit3_rezerva_A4_inteligibila(pagina,ramura):
    from types import SimpleNamespace
    from e2e_receptie_17_5_A4 import test_AC612_motiv_si_rezerva
    test_AC612_motiv_si_rezerva(SimpleNamespace(pg=pagina),ramura,"")
    zona=pagina.locator("#probaA4")
    text=zona.inner_text()
    assert rezerva_contabila(text),(ramura,text)


@pytest.mark.parametrize("text,asteptat",[("Eroare",False),("Eroare 422",False),("HTTP 422",False),("Nu s-a putut salva certificatul. Încearcă din nou.",True)])
def test_AC612_audit3_criteriul_de_rezerva(text,asteptat):
    assert rezerva_contabila(text)==asteptat


@pytest.mark.parametrize("achizitie",[False,True],ids=["vanzare","achizitie"])
def test_AC720_audit3_miscari_distincte_pentru_1000_plus_80(pagina,dosar_pfa,firma_cim,achizitie):
    from pathlib import Path
    from core import db
    import json
    f=firma_cim if achizitie else dosar_pfa
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=%s WHERE id=1",(achizitie,))
    cheie="agricultor_achizitie" if achizitie else "agricultor"
    catalog=json.loads((Path(__file__).resolve().parents[2]/"core/catalog_ecrane.json").read_text())
    def viziteaza(n):
        if isinstance(n,dict):
            if n.get("cheie")==cheie and n.get("fel")=="operatiune":yield n
            for v in n.values():yield from viziteaza(v)
        elif isinstance(n,list):
            for v in n:yield from viziteaza(v)
    entry,=viziteaza(catalog)
    firm(pagina,f["nume"]);w=window(pagina)
    expect(w.locator("h2").first).to_contain_text(f["nume"])
    acces=w.locator("#fa-operatiuni")
    assert acces.count()==1,("Intrarea în Operațiuni speciale pentru "+f["nume"],w.inner_text())
    grup=acces.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
    if grup.count() and not grup.is_visible():
        w.locator('button[aria-controls="'+grup.get_attribute("id")+'"]').click()
    acces.click()
    op=w.locator(f'button[data-op="{cheie}"]');op.wait_for(state="attached")
    if not op.is_visible():
        grup=op.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        w.locator(f'.rap-tab[data-grup="{grup}"]').click()
    op.click()
    expect(w.locator("h2").first).to_contain_text(re.compile("agricultor",re.I))
    titlu=w.locator("h2").first.inner_text().removesuffix("?").strip()
    w.locator("#op-data").fill("2026-11-02")
    if achizitie:
        w.locator("#op-agricultor_cui").fill("14399840")
        w.locator("#op-agricultor_nume").fill("Agricultor Test")
        w.locator("#op-valoare").fill("1000")
        w.locator("#op-cont_cheltuiala").fill("301")
        sel=w.locator("#op-agricultor_in_registru")
        val=sel.locator("option").filter(has_text=re.compile("^Da$",re.I)).get_attribute("value")
        sel.select_option(val,force=True)
    else:
        w.locator("#op-fel").select_option("produse",force=True)
        w.locator("#op-pret").fill("1000")
    pagina.wait_for_load_state("networkidle")
    but=w.locator("#op-trimite")
    assert but.is_enabled(),w.inner_text()
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/"+entry["ruta"])) as rezultat:
        but.click()
    resp=rezultat.value
    assert resp.ok,(resp.status,resp.text())
    body=resp.json()
    assert tuple(float(body[k]) for k in ("pret","compensatie","total"))==(1000,80,1080),body
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT i.descriere,l.cont_debit,l.cont_credit,l.suma FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id WHERE i.id=%s ORDER BY l.id",(body["inregistrare_id"],))
        rows=c.fetchall()
    assert sum(r[3] for r in rows)==1080,rows
    if achizitie:
        assert all(r[2]=="401" for r in rows) and re.search("achiziție de la agricultor",rows[0][0],re.I),rows
    else:
        assert [(d,cr,s) for _,d,cr,s in rows]==[("4111","701",1000),("4111","701",80)],rows
        assert "livrare" in rows[0][0].lower(),rows
    assert titlu==entry["titlu"],(titlu,entry)
    assert re.search(r"achiziție de la agricultor" if achizitie else r"de către agricultor|agricultorul vinde",titlu,re.I),titlu


def test_AC720_audit3_serviciul_vanzatorului_PFA_confirma_pret_compensatie_si_jurnal(pagina,dosar_pfa):
    from core import db
    from types import SimpleNamespace
    from e2e_bloc_a import _api
    f=dosar_pfa
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=false WHERE id=1")
    firm(pagina,f["nume"])
    r=_api(SimpleNamespace(pg=pagina),"POST",f"/tenants/{f['tenant_id']}/vanzare-agricultor",
           {"data":"2026-11-02","fel":"produse","pret":1000})
    assert r["status"]==200,r
    nota=r["json"]
    assert tuple(float(nota[k]) for k in ("pret","compensatie","total"))==(1000,80,1080),nota
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT i.descriere,l.cont_debit,l.cont_credit,l.suma FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id WHERE i.id=%s ORDER BY l.id",(nota["inregistrare_id"],))
        rows=c.fetchall()
    assert [(d,cr,s) for _,d,cr,s in rows]==[("4111","701",1000),("4111","701",80)],rows
    assert all("livrare" in r[0].lower() for r in rows),rows


@pytest.fixture(autouse=True)
def contul_scenariului(request, monkeypatch):
    """Alege cabinetul în fiecare caz, inclusiv în module cu firme din ambele cabinete."""
    nume = request.node.originalname
    parametri = request.node.callspec.params if hasattr(request.node, "callspec") else {}
    suita = bool({"dosar_pfa", "firma_cim"} & set(request.fixturenames))
    if nume in {"test_AC872_partida_simpla_pe_ecranele_firmei",
                "test_AC901_perioada_din_portofoliu_si_firma_nealocata",
                "test_AC871_dosarul_5_doua_importuri_si_inlocuirea_ciornei",
                "test_AC429_audit2_cost_fara_document_nu_scrie",
                "test_AC901_portofoliu_indisponibila_pe_ecran","test_AC901_angajat_fara_alocare_pe_ecran"}:
        suita = True
    if parametri.get("ramura") == "control_detaliu":
        suita = False  # Lista Control fiscal se deschide pe F1.
    if nume == "test_AC873_totaluri_surse_si_reconciliere" and parametri["caz"] == "SRL":
        suita = False
    monkeypatch.setenv("EMAIL_TEST", "patron@prisma-cont.test" if suita else "dovada.71507@sesiuneab.test")


@pytest.fixture
def contabil_nativ(browser, request):
    from conftest import _ecran
    yield from _ecran(browser, request, "dovada.71507@sesiuneab.test")


@pytest.fixture
def stat_noiembrie_F5():
    from core import db, stat_plata_emis
    from core.stat_plata_api import stat_final
    from datetime import date
    firma = "F5 SRL Salariati SRL"
    with db.get_conn() as cn, cn.cursor() as c:
        c.execute("SELECT schema_name FROM public.tenants WHERE nume=%s AND accounting_firm_id=48765",(firma,))
        schema,=c.fetchone()
    # În noiembrie sunt 21 de zile luni–vineri, inclusiv 30.11, sărbătoare.
    zile=sum(1 for n in range(1,31) if date(2026,11,n).weekday()<5 and n!=30)
    assert zile==20
    with db.get_conn(schema) as cn:
        randuri=stat_final(cn,schema,2026,11)
        persoane={r["id"]:r["zile_lucrate"] for r in randuri}
        assert persoane and zile in persoane.values(), "Profilul F5 nu conține un contract activ cu 20 zile în stat"
    # Determinist și la rerulare: exemplarele existente ale lunii se pun deoparte și se refac la final.
    prima_zi=date(2026,11,1)
    with db.get_conn(schema) as cn,cn.cursor() as c:
        c.execute("SELECT to_jsonb(s.*)::text FROM state_plata s WHERE luna=%s ORDER BY id",(prima_zi,))
        vechi=[r[0] for r in c.fetchall()]
    try:
        with db.get_conn(schema) as cn,cn.cursor() as c:
            c.execute("DELETE FROM state_plata WHERE luna=%s",(prima_zi,))
        with db.get_conn(schema) as cn:
            noi=stat_plata_emis.emite(cn,schema,2026,11,"Recepție sintetică AC609")
        assert len(noi)>=2,"Pregătirea cere cel puțin două exemplare noi (luna fără exemplare în profil)"
        with db.get_conn(schema) as cn,cn.cursor() as c:
            # Ce au scris exemplarele noi se citește aici și se judecă în corpul testului.
            c.execute("SELECT salariat_id,zile_lucrate,(date->>'zile_lucrate')::int FROM state_plata WHERE id=ANY(%s)",([r["id"] for r in noi],))
            scrise=c.fetchall()
            # Un exemplar ISTORIC: documentul emis spune 18, coloana veche ține zilele de tichete (12), pontajul de azi dă 20.
            istoric=next(r for r in noi if persoane[r["salariat_id"]]==zile)
            c.execute("UPDATE state_plata SET zile_lucrate=12, date=jsonb_set(date,'{zile_lucrate}','18') WHERE id=%s",(istoric["id"],))
            persoane[istoric["salariat_id"]]=18
            c.execute("SELECT id,trim(concat_ws(' ',nume,prenume)) FROM salariati WHERE id=ANY(%s)",(list(persoane),))
            asteptate={nume:persoane[i] for i,nume in c.fetchall()}
        noi_scrise=[(sid,coloana,document,persoane[sid]) for sid,coloana,document in scrise if sid!=istoric["salariat_id"]]
        yield firma,asteptate,noi_scrise
    finally:
        with db.get_conn(schema) as cn,cn.cursor() as c:
            c.execute("DELETE FROM state_plata WHERE luna=%s",(prima_zi,))
            for rand in vechi:
                c.execute("INSERT INTO state_plata OVERRIDING SYSTEM VALUE SELECT * FROM jsonb_populate_record(NULL::state_plata,%s::jsonb)",(rand,))


@pytest.mark.parametrize("format",["ecran","Excel","PDF"])
def test_AC609_zile_lucrate_stat_raport_export(pagina,stat_noiembrie_F5,tmp_path,format):
    from types import SimpleNamespace
    from e2e_receptie_17_5_K63 import sume_excel
    from pypdf import PdfReader
    firma,asteptate,noi_scrise=stat_noiembrie_F5
    assert noi_scrise,"Lipsește un exemplar nou de măsurat"
    for sid,coloana,document,lucrate in noi_scrise:
        assert (coloana,document)==(lucrate,lucrate),("exemplar nou: coloana și documentul țin zilele lucrate",sid,coloana,document,lucrate)
    w=deschide(pagina,"rapoarte",firma=firma)
    w.get_by_role("button",name="Salarii",exact=True).click()
    w.get_by_label("De la",exact=True).fill("2026-11-01")
    w.get_by_label("Până la",exact=True).fill("2026-11-30")
    w.get_by_label("Grupare",exact=True).select_option(label="Salariat")
    w.get_by_role("button",name="Aplică",exact=True).click()
    expect(w.locator("#rfm-perioada")).to_contain_text(re.compile(r"01[./]11[./]2026"))
    if format=="ecran":
        for nume,zile in asteptate.items():
            rand=w.get_by_role("row").filter(has=pagina.get_by_text(nume,exact=True))
            expect(rand).to_have_count(1)
            assert int(rand.locator('[data-coloana="zile"]').inner_text())==zile, (nume,zile,rand.inner_text())
    else:
        ext="xlsx" if format=="Excel" else "pdf"
        with pagina.expect_download() as dl:
            w.get_by_role("button",name=format,exact=True).click()
        dest=tmp_path/("salarii."+ext);dl.value.save_as(dest)
        for nume,zile in asteptate.items():
            if format=="Excel":
                sume=sume_excel(dest,SimpleNamespace(coloana="Zile lucrate",filtru=nume),"__absent__")
            else:
                sume=[]
                for page in PdfReader(dest).pages:
                    antet=None
                    for linie in page.extract_text(extraction_mode="layout").splitlines():
                        camps=re.split(r"\s{2,}",linie.strip())
                        if "Zile lucrate" in camps:antet=camps
                        elif antet and nume in camps and len(camps)==len(antet):
                            sume.append(int(camps[antet.index("Zile lucrate")]))
            assert sume==[zile],(nume,format,sume,zile)


@pytest.mark.parametrize("fond",["gri","colorat"])
def test_AC906_pagina_patru_bonuri_pe_birou(pagina,firma_cim,tmp_path,fond):
    from PIL import Image,ImageDraw,ImageFont
    poza=Image.new("RGB",(1240,1754),{"gri":"#a5a5a5","colorat":"#94734e"}[fond])
    desen=ImageDraw.Draw(poza)
    font=ImageFont.truetype("DejaVuSans.ttf",30)
    sume=[111,222,333,444]
    for i,val in enumerate(sume):
        x,y=60+600*(i%2),65+855*(i//2)
        desen.rectangle((x,y,x+515,y+757),fill="white")
        for j,text in enumerate(("MAGAZIN TEST SRL","BON FISCAL",f"NR. 000{i+1}","03.12.2026","PRODUS TEST",f"TOTAL  {val},00 LEI","NUMERAR",f"{val},00 LEI")):
            desen.text((x+32,y+40+j*80),text,fill="black",font=font)
    dest=tmp_path/"patru-documente.png";poza.save(dest)
    w=deschide(pagina,"bonuri",firma=firma_cim["nume"])
    with pagina.expect_file_chooser() as selectie:w.locator("#bc-adauga").click()
    selectie.value.set_files(dest)
    def remediu():
        explic=w.locator("#bc-separare").get_by_text(re.compile(r"mai multe bonuri|(?:două|patru|[2-9]) bonuri",re.I)).first
        expect(explic,"Mesajul trebuie să identifice situația cu mai multe bonuri").to_be_visible(timeout=6000)
        assert re.search(r"separat|decup|individual|câte un|fundal (?:alb|deschis)",w.locator("#bc-separare").inner_text(),re.I)
    prev=w.locator("#bc-pagini")
    final=w.locator("#bc-reluare")
    expect(prev.or_(final).or_(w.locator("button[data-doc]")).first,"Apare rezultatul încărcării").to_be_visible(timeout=60000)
    if prev.is_visible():
        crops=prev.locator("[data-bon]")
        mesaj_multiple=prev.get_by_text(re.compile("mai multe bonuri|două bonuri|patru bonuri",re.I))
        if crops.count()!=4 and mesaj_multiple.count() and re.search("separat|individual|câte un|fundal (?:alb|deschis)",prev.inner_text(),re.I):
            remediu();return
        prev.locator("#bc-trimite-bonuri").click()
    expect(final.or_(w.locator("button[data-doc]")).first,"Apare rezultatul citirii decupajelor").to_be_visible(timeout=60000)
    if final.is_visible():
        remediu();return
    docs=w.locator("button[data-doc]")
    expect(docs).to_have_count(4,timeout=60000)
    from decimal import Decimal
    texte=docs.all_inner_texts()
    totaluri=[re.findall(r"(?<![\d.,])([-−]?\d+,\d{2})\s+lei", t) for t in texte]
    assert all(len(x)==1 for x in totaluri),("Fiecare document arată un singur total",texte)
    assert sorted(x[0] for x in totaluri)==[f"{v},00" for v in sume],texte
    perechi=[]
    for n,v in enumerate(sume,1):
        w=deschide(pagina,"bonuri",firma=firma_cim["nume"])
        card=w.locator("button[data-doc]").filter(has_text=re.compile(rf"(?<![\d.,]){v},00\s+lei"))
        expect(card).to_have_count(1)
        pe_card=re.findall(r"(?<![\d.,])([-−]?\d+,\d{2})\s+lei",card.inner_text())
        assert len(pe_card)==1,("Fiecare document arată un singur total",pe_card)
        card.click()
        camp_total=pagina.locator(TOP+"#d-tot")
        expect(camp_total).to_be_visible()
        titlu=window(pagina).locator("h2").first.inner_text()
        numar=re.search(r"nr\.?\s*0*([1-9]\d*)\b",titlu,re.I)
        assert numar,("Documentul deschis arată numărul bonului",titlu)
        perechi.append((int(numar[1]),Decimal(camp_total.input_value().replace(",",".")),Decimal(pe_card[0].replace(",",".").replace("−","-"))))
    assert perechi==[(n,Decimal(v),Decimal(v)) for n,v in enumerate(sume,1)],("Numărul bonului, totalul din detaliu și totalul de pe card",perechi)


@pytest.mark.parametrize("caz",["doua_note","diferenta_un_leu","partener_diferit","centru_diferit","exercitiu_diferit"])
def test_AC929_inversa_compusa_si_corectia_din_banca(pagina,firma_cim,caz):
    completa=caz!="diferenta_un_leu"
    from decimal import Decimal
    from core import db
    from e2e_receptie_17_5_K63 import nota,extras
    schema=firma_cim["schema"];ref="Z4 extras pentru nota 1"
    with db.get_conn(schema) as cn,cn.cursor() as c:
        extras(c,ref,Decimal(500),"401")
        a=nota(c,"2026-11-05","1","542","401",500)
        b=nota(c,"2026-11-06","63","542","401",400)
        inv=nota(c,"2026-11-07","64","401","542",500)
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'401','542',%s)",(inv,400 if completa else 399))
        if caz=="partener_diferit":
            c.execute("UPDATE inregistrari_linii SET partener_nume='Partener Alfa' WHERE inregistrare_id IN (%s,%s,%s)",(a,b,inv))
            c.execute("UPDATE inregistrari_linii SET partener_nume='Partener Beta' WHERE inregistrare_id=%s AND suma=500",(inv,))
        if caz=="centru_diferit":
            centre=[]
            for nume in ("Centru Z4 A","Centru Z4 B"):
                c.execute("INSERT INTO centre_cost(nume) VALUES(%s) RETURNING id",(nume,));centre.append(c.fetchone()[0])
            c.execute("UPDATE inregistrari_linii SET centru_cost_id=%s WHERE inregistrare_id IN (%s,%s,%s)",(centre[0],a,b,inv))
            c.execute("UPDATE inregistrari_linii SET centru_cost_id=%s WHERE inregistrare_id=%s AND suma=500",(centre[1],inv))
        if caz=="exercitiu_diferit":
            c.execute("UPDATE inregistrari SET data='2025-11-06' WHERE id=%s",(b,))
    from e2e_pilot_17_5_F157 import month

    def pregateste():
        w=deschide(pagina,"jurnal",firma=firma_cim["nume"])
        month(pagina,"#j-prev","#j-next","#j-rezumat",(2026,11))
        rand=w.locator(f'tbody[data-nota-id="{a}"]');rand.locator(".tn-deschide").click()
        rand.get_by_role("button",name=re.compile("Stornează")).click()
        w.locator("#jn-storno-motiv").fill("Nota 64 inversează exact notele 1 și 63")
        confirma=w.get_by_role("button",name=re.compile("Confirmă nota inversă"))
        grup=w.locator('input[name="jn-inversa"]').locator("..").filter(has_text=re.compile(r"\b64\b"))
        if grup.count():grup.click()
        expect(w.locator(f'input[name="jn-original"][value="{a}"]')).to_be_checked()
        return w,confirma,w.locator(f'input[name="jn-original"][value="{b}"]')

    w,confirma,al_doilea=pregateste()

    def legaturi():
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("SELECT (detalii::jsonb->>'original')::int,(detalii::jsonb->>'storno')::int,detalii::jsonb->>'grup' "
                      "FROM public.audit_log WHERE tenant_id=%s AND actiune='storno_pereche_confirmata' ORDER BY 1",(firma_cim["tenant_id"],))
            return c.fetchall()

    if caz=="exercitiu_diferit":
        # Originala altui exercițiu ori nu se oferă, ori se refuză cu motiv; în ambele nu se scrie nimic.
        if al_doilea.count():
            blocat=al_doilea
            if al_doilea.is_enabled():
                al_doilea.check()
                assert confirma.is_disabled() or confirma.get_attribute("aria-disabled")=="true"
                blocat=confirma
            legate=(blocat.get_attribute("aria-describedby") or "").split()
            selector=",".join(f'[id="{i}"]' for i in [*legate,"jn-inversa-motiv"])
            explicatii=w.locator(selector).locator("visible=true")
            expect(explicatii.first,"Control blocat fără motiv vizibil").to_be_visible()
            text=" ".join(explicatii.all_inner_texts())
            assert re.search("exerci",text,re.I) and re.search("difer|alt",text,re.I),("Motivul nu spune că exercițiile diferă",text)
            assert re.search("bifează|corectează|alege|debifează",text,re.I),("Motivul nu spune ce are de făcut contabilul",text)
        assert legaturi()==[]
        return
    al_doilea.check()
    if caz in ("partener_diferit","centru_diferit"):
        assert confirma.is_disabled() or confirma.get_attribute("aria-disabled")=="true"
        mesaj=w.locator("#jn-inversa-motiv")
        expect(mesaj).to_be_visible()
        assert re.search("partener" if caz=="partener_diferit" else "centr",mesaj.inner_text(),re.I),mesaj.inner_text()
        assert re.search(r"bifează|corectează|alege",mesaj.inner_text(),re.I),mesaj.inner_text()
        assert legaturi()==[]
        return
    if not completa:
        assert confirma.is_disabled() or confirma.get_attribute("aria-disabled")=="true"
        mesaj=w.locator("#jn-inversa-motiv")
        expect(mesaj).to_be_visible()
        assert re.search(r"\b64\b",mesaj.inner_text()) and re.search(r"(?<!\d)1,00",mesaj.inner_text()),mesaj.inner_text()
        assert re.search(r"bifează|corectează|alege",mesaj.inner_text(),re.I),("Motivul nu spune ce are de făcut contabilul",mesaj.inner_text())
        assert legaturi()==[]
        return
    expect(confirma,"Nota 64 acoperă exact ambele originale validate").to_be_enabled()
    # Înaintea primei confirmări: o originală reală din altă firmă și una inexistentă se refuză, fără legături nicăieri.
    import json
    from contextlib import contextmanager
    from conftest import firma_noua
    def schimba(v,cu,facut):
        if isinstance(v,list):
            for i,x in enumerate(v):
                if str(x)==str(b):v[i]=cu;facut.append(1)
                else:schimba(x,cu,facut)
        elif isinstance(v,dict):
            for x in v.values():schimba(x,cu,facut)
    with contextmanager(firma_noua)() as alta:
        with db.get_conn(alta["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT setval(pg_get_serial_sequence('inregistrari','id'),98763)")
            strain=nota(c,"2026-11-06","63","542","401",400)
        for inlocuitor in (strain,999999):
            facut=[]
            def falsifica(route,_cerere=None,cu=inlocuitor,facut=facut):
                corp=route.request.post_data_json;schimba(corp,cu,facut)
                route.continue_(post_data=json.dumps(corp))
            pagina.route("**/confirma-storno",falsifica)
            with pagina.expect_response(lambda r:r.request.method=="POST" and "confirma-storno" in r.url) as refuz:
                confirma.click()
            pagina.unroute("**/confirma-storno",falsifica)
            assert facut,("Cererea nu trimite lista originalelor",refuz.value.request.post_data)
            assert refuz.value.status in (400,403,404,409,422),(inlocuitor,refuz.value.status,refuz.value.text())
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("SELECT count(*) FROM public.audit_log WHERE tenant_id IN (%s,%s) AND actiune='storno_pereche_confirmata'",
                          (firma_cim["tenant_id"],alta["tenant_id"]))
                assert c.fetchone()==(0,)
            w,confirma,al_doilea=pregateste();al_doilea.check()
    expect(confirma).to_be_enabled()
    with pagina.expect_response(lambda r:r.request.method=="POST" and "confirma-storno" in r.url) as resp:
        confirma.click()
    assert resp.value.ok,resp.value.text()
    scrise=legaturi()
    assert [r[:2] for r in scrise]==[(a,inv),(b,inv)] and scrise[0][2] and scrise[0][2]==scrise[1][2],scrise
    cerere=resp.value.request
    repetat=pagina.request.post(cerere.url,data=cerere.post_data,headers=cerere.all_headers())
    assert repetat.ok and repetat.json().get("existent") is True,repetat.text()
    assert legaturi()==scrise,"Confirmarea repetată nu dublează legăturile"
    w=deschide(pagina,"banca",firma=firma_cim["nume"])
    banc=w.locator("tbody[data-linie-id]").filter(has_text=ref)
    banc.locator(".tn-deschide").click()
    banc.locator(".bk-cc").fill("542");banc.locator(".bk-cp").fill("Titular K62")
    with pagina.expect_response(lambda r:r.request.method=="POST" and "corect" in r.url) as raspuns:
        banc.get_by_role("button",name="Corectează nota").click()
    assert raspuns.value.ok,raspuns.value.text()
    with db.get_conn(schema) as cn:
        from core.jurnal_api import stare_storno
        from psycopg2.extras import RealDictCursor
        with cn.cursor(cursor_factory=RealDictCursor) as c:
            assert all(stare_storno(c,schema,firma_cim["tenant_id"],n) for n in (a,b,inv))


def sold_4424_in_rezumat(text):
    """Rezumatul numește soldul final al contului 4424 pentru 30.11.2026 cu eticheta lui; suma etichetată, cu semn, este +113,14."""
    t=text.replace("\u00a0"," ")
    sume=re.findall(r"sold(?:ul)? final(?:\s+al contului)?\s*\(?4424\)?\s+la\s+30\.11\.2026\s*:?\s*([-−]?\s?\d{1,3}(?:\.\d{3})*,\d{2})",t,re.I)
    assert sume and set(sume)=={"113,14"},("Soldul final etichetat",sume,text)


def test_AC930_rezumat_TVA_si_tabel_la_aceeasi_data(pagina,firma_cim):
    from core import db
    from e2e_receptie_17_5_K63 import nota,bani_din_text
    from decimal import Decimal
    with db.get_conn(firma_cim["schema"]) as cn,cn.cursor() as c:
        nota(c,"2026-11-02","Z4 sold de recuperat","4424","401",Decimal("113.14"))
        nota(c,"2026-11-02","Z4 TVA deductibilă","4426","401",Decimal("1913.19"))
    w=deschide(pagina,"verificari",firma=firma_cim["nume"])
    from e2e_pilot_17_5_F157 import month
    month(pagina,"#vf-prev","#vf-next","#vf-rezumat",(2026,11))
    expect(w.locator("#vf-rezumat")).to_contain_text("11/2026")
    tabel=w.locator("#vf-rtva-tabel")
    for cont,suma in [("4424","113.14"),("4426","1913.19")]:
        rand=tabel.get_by_role("row").filter(has=tabel.page.get_by_text(re.compile("^"+cont+r"\s*·")))
        expect(rand).to_have_count(1)
        assert bani_din_text(rand.get_by_role("cell").nth(4).inner_text())==Decimal(suma)
    text=w.locator(".pf-frand").filter(has=pagina.get_by_text("TVA",exact=True)).locator(".pf-frand-sub").inner_text()
    sold_4424_in_rezumat(text)

def test_AC612_refuzul_real_ANAF_ajunge_la_contabil(pagina):
    """Adaptorul extern dă un răspuns inutilizabil. Ruta și ecranul rămân cele ale aplicației."""
    import json
    from pathlib import Path
    from scripts.e2e_poarta import _env_test

    verifica(os.environ)
    mediu = _env_test()
    cale = Path(mediu["ICONTA_ANAF_SIMULAT"]) / "anaf.json"
    initial = cale.read_bytes() if cale.exists() else None
    raspunsuri = json.loads(initial) if initial else {}
    cui = "14399840"

    def scrie_atomic(date):
        temporar = cale.with_suffix(".AC612.tmp")
        temporar.write_bytes(date)
        temporar.replace(cale)

    home(pagina)
    pagina.locator("button.cab-card:has([data-cheie='firme'])").click()
    w = window(pagina)
    w.locator("#opt-existente").click()
    w.locator("#firme-adauga").click()
    # O valoare nulă la un singur CUI reproduce un răspuns extern ilizibil.
    scrie_atomic(json.dumps({**raspunsuri, cui: None}).encode())
    try:
        with pagina.expect_response(lambda r: r.url.endswith("/public/verifica-cui/" + cui)) as eveniment:
            w.locator("#fn-cui").fill(cui)
        raspuns = eveniment.value
        if raspuns.status != 502:
            pytest.fail(f"Pregătirea nu a produs indisponibilitatea serviciului. HTTP {raspuns.status}")
        motiv = raspuns.json()["detail"]
        assert "ANAF" in motiv and "Încearcă" in motiv, motiv
        expect(w.locator("#fn-cui-info")).to_contain_text(motiv, timeout=4500)
    finally:
        if initial is None:
            cale.unlink(missing_ok=True)
        else:
            scrie_atomic(initial)


def test_AC879_confidentialitatea_publica_si_cabinetul_cu_sesiune(browser):
    baza=os.environ["PROBA_BAZA"].rstrip("/")
    with browser.new_context(viewport={"width":1366,"height":768}) as context:
        pagina=context.new_page()
        rezultat=pagina.goto(baza+"/public/confidentialitate")
        assert rezultat and rezultat.status==200
        assert "confidențialitate" in pagina.locator("body").inner_text().lower()
        raspuns=context.request.get(baza+"/tenants",max_redirects=0)
        assert raspuns.status in (401,403),raspuns.status


def test_AC453_monitorul_are_rolul_corect(browser):
    from e2e_receptie_17_5_A5 import cauta,ecran
    from e2e_bloc_a import _api
    with ecran(browser) as e:
        rez=cauta(e,"F1 Comert","monitor fiscal")
        assert not rez.count(),rez.all_text_contents()
        rezultat=_api(e,"GET","/admin/alerte-fiscale")
        assert rezultat["status"]==403,rezultat
    with ecran(browser,admin=True) as e:
        e.pg.goto(os.environ["PROBA_BAZA"])
        rezultat=_api(e,"GET","/admin/alerte-fiscale")
        assert rezultat["status"]==200 and isinstance(rezultat["json"].get("alerte"),list),rezultat


def test_AC639_calculul_asteapta_lista_reala_de_coduri(browser):
    from e2e_receptie_17_5_A5 import cauta,ecran
    from decimal import Decimal
    with ecran(browser) as e:
        opt=cauta(e,"F5","calculator concediu medical")
        assert opt.count()
        e.pg.evaluate("""() => {
            const original=window.fetch.bind(window);
            window.fetch=async (...args)=>{
                const r=await original(...args);
                if (new URL(r.url).pathname.endsWith('/concedii/coduri')){
                    await new Promise(resolve=>{window.elibereazaCoduriCM=resolve;});
                }
                return r;
            };
        }""")
        opt.first.click()
        e.pg.wait_for_function("""() => typeof window.elibereazaCoduriCM==="function" ||
            Boolean(document.querySelector("#sp-calculator-cm")?.getClientRects().length)""")
        if not e.pg.evaluate("typeof window.elibereazaCoduriCM === 'function'"):
            e.pg.locator("#sp-calculator-cm:visible").click()
        e.pg.wait_for_function("() => typeof window.elibereazaCoduriCM === 'function'")
        e.pg.evaluate("window.elibereazaCoduriCM()")
        w=window(e.pg)
        form=w.locator("#ccm-form")
        expect(form).to_be_visible()
        form.locator("#ccm-sal").select_option(index=1)
        form.locator("#ccm-cod").select_option("01")
        form.locator("#ccm-data").fill("2026-11-09")
        form.locator("#ccm-zile").fill("5")
        with e.pg.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/calcul-cm")) as rep:
            w.locator("#ccm-calculeaza").click()
        assert rep.value.ok,rep.value.text()
        calcul=rep.value.json()
        brut=Decimal(str(calcul["brut"]))
        assert brut==Decimal(str(calcul["brut_ang"]))+Decimal(str(calcul["brut_fnuass"]))
        expect(w.locator("#ccm-calcul")).to_contain_text(f"{brut:,.2f}".replace(",","_").replace(".",",").replace("_",".")+" lei")
