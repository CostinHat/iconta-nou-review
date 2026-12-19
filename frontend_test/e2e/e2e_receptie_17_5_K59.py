"""Probe REAL pe copia restaurată. Testele folosesc ferestrele, HTTP și PostgreSQL ale copiei."""
import os
import re
import subprocess
import sys
from xml.etree import ElementTree as ET
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from playwright.sync_api import expect
from conftest import BAZA, Ecran, alege_perioada, alege_tipul, firma_noua, la_luna_ceruta, sesiune, sql
from core import db
from core.mediu_test import verifica

SEF = "dovada.71507@sesiuneab.test"
F1, F3, F4 = "F1 Comert Stoc SRL", "F3 Intracomunitar SRL", "F4 PFA Sistem Real"
TOP = ".fereastra-overlay:not(.fundal) "


@pytest.fixture
def ecran(browser, request):
    verifica(os.environ)
    lat,inalt = getattr(request,"param",(1366,768))
    with browser.new_context(viewport={"width":lat,"height":inalt}) as ctx:
        ctx.add_init_script(sesiune(SEF))
        pg=ctx.new_page()
        e=Ecran(pg,request.node.name)
        yield e
        e.captura()
        if e.erori or e.cereri_rele:
            raise RuntimeError(f"Erori ale aplicației: {e.erori!r}, {e.cereri_rele!r}")


def deschide(e, firma, card):
    e.firma(firma)
    e.pg.locator(TOP + card).click()
    return e.pg


def declaratie(e, firma, tip, an, luna=None, trim=None, continua=True):
    pg=deschide(e,firma,"#fa-declaratii")
    pg.locator(TOP+"#dec-tip").wait_for(state="attached")
    alege_tipul(pg,tip,zona=TOP)
    alege_perioada(pg,an,luna=luna,trim=trim,zona=TOP)
    if continua:
        pg.locator(TOP+"#dec-continua").click()
    return pg


def datorie(schema, reevaluata=True, validata=True):
    """Construieste datoria într-o firmă de probă scoasă integral de fixture."""
    numar="K59-"+uuid4().hex[:12]
    with db.get_conn(schema) as cn, cn.cursor() as c:
        c.execute("""insert into facturi(numar,data_emitere,total,tva,moneda,directie,status,tert_nume,tert_cui,curs_bnr,total_lei,tva_lei,data_curs)
            values (%s,'2026-11-20',1000,0,'EUR','primita','importata','Furnizor K59','DE123456788',5.3442,5344.20,0,'2026-11-19') returning id""",(numar,))
        fid=c.fetchone()[0]
        c.execute("insert into inregistrari(data,descriere,sursa,status,factura_id) values ('2026-11-20',%s,'facturi','validata',%s) returning id",(numar,fid))
        nid=c.fetchone()[0]
        c.execute("insert into inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) values (%s,'371','401',5344.20)",(nid,))
        rev=None
        if reevaluata:
            c.execute("insert into inregistrari(data,descriere,sursa,status) values ('2026-11-30',%s,'reevaluare_valuta',%s) returning id",
                      (numar,"validata" if validata else "ciorna"))
            rev=c.fetchone()[0]
            c.execute("insert into inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) values (%s,'401','765',0.80)",(rev,))
            c.execute("""insert into reevaluari_valuta(data,inregistrare_id,factura_id,cont,moneda,sold_valuta,curs_vechi,curs_nou,diferenta)
                values ('2026-11-30',%s,%s,'401','EUR',1000,5.3442,5.3434,-0.80)""",(rev,fid))
    return fid,rev


@pytest.fixture
def firma_valuta(patron):
    from e2e_bloc_a import pregateste_firma
    # Aceeași situație fiscală ca F3, pe o firmă nouă per test.
    # Fixturea nativă scoate firma și notele validate împreună.
    for firma in firma_noua():
        pregateste_firma(patron,firma,platitor=False)
        yield firma


@pytest.mark.parametrize("reevaluata",[False,True])
def test_AC420_plata_datorie(patron,firma_valuta,reevaluata):
    fid,_=datorie(firma_valuta["schema"],reevaluata)
    pg=deschide(patron,firma_valuta["nume"],"#fa-operatiuni")
    tinta=pg.locator('[data-op="decont_valuta"]')
    tinta.wait_for(state="attached")
    if not tinta.is_visible():
        grup=tinta.locator("xpath=ancestor::*[contains(@class,'op-grup')][1]").get_attribute("data-grup")
        pg.locator(f'button.rap-tab[data-grup="{grup}"]').click()
    tinta.click()
    pg.locator("#op-data").fill("2026-12-01")
    pg.locator("#op-data").dispatch_event("change")
    pg.locator("#op-tip").select_option("datorie",force=True)
    opt=pg.locator(f'#op-factura_id option[value="{fid}"]')
    opt.wait_for(state="attached")
    pg.locator("#op-factura_id").select_option(str(fid),force=True)
    text=opt.inner_text()
    assert pg.locator("#op-factura_id").input_value()==str(fid)
    if reevaluata:
        assert "5,3434" in text and "30.11.2026" in text, text
    else:
        assert "cursul facturii" in text, text


def test_AC432_d318_moneda_statului_la_zero(ecran):
    # [17.5-T] actualizat la AC825 (decizia 07.10 B; HG 1/2016 pct.73 alin.(6) lit.e–f; core/d318.py:191): statul ales nu alege moneda.
    # Înainte de alegere totalul cere moneda; «0,00 EUR» apare numai după alegerea explicită a EUR, apoi urmează orice altă monedă aleasă.
    # Un EUR pus din oficiu face proba roșie (moneda nealeasă trebuie să rămână goală).
    pg=declaratie(ecran,F1,"d318",2025)
    pg.locator("#d318-tara").select_option("DE",force=True)
    assert pg.locator("#d318-tara").input_value()=="DE"
    total=pg.locator(TOP+"p").filter(has_text="Total TVA deductibil cerut").last
    expect(total).to_contain_text("alege moneda")
    assert not pg.locator("#d318-cur").input_value(), "moneda nu se alege din oficiu din statul de rambursare"
    assert "alege moneda" in total.inner_text() and not re.search(r"0,00\s+EUR\b",total.inner_text()), total.inner_text()
    pg.locator("#d318-cur").select_option("EUR",force=True)
    expect(total).to_contain_text(re.compile(r"0,00\s+EUR\b"))
    assert re.search(r"0,00\s+EUR\b",total.inner_text()), total.inner_text()
    pg.locator("#d318-cur").select_option("USD",force=True)
    expect(total).to_contain_text(re.compile(r"0,00\s+USD\b"))
    assert re.search(r"0,00\s+USD\b",total.inner_text()) and "EUR" not in total.inner_text(), total.inner_text()


def test_AC444_d216_identitatea_cunoscuta(ecran):
    pg=declaratie(ecran,F1,"d216",2025)
    nume=pg.locator("#d216-inume").input_value()
    functie=pg.locator("#d216-ifunc").input_value()
    assert set(nume.split())=={"Ion","Ionescu"} and functie.casefold()=="administrator", (nume,functie)


def test_AC444_identificare_d212_comuna_cu_AC451(ecran):
    # F4 are adresa cunoscută. Înscriem explicit numele titularului acestei probe.
    vechi, adresa = sql("SELECT patron_nume, adresa FROM tenant_9052.firma_profil WHERE id=1")[0]
    titular = "Maria Ionescu"
    sql("UPDATE tenant_9052.firma_profil SET patron_nume=%s WHERE id=1", (titular,))
    try:
        pg = declaratie(ecran, F4, "d212", 2025)
        nume = pg.locator("#d212-nume").input_value().strip()
        domiciliu = pg.locator("#d212-adr").input_value().strip()
        cnp = pg.locator("#d212-cnp").input_value().strip()
        assert set(nume.split()) == set(titular.split()) and adresa in domiciliu and not cnp, (nume, domiciliu, cnp)
    finally:
        sql("UPDATE tenant_9052.firma_profil SET patron_nume=%s WHERE id=1", (vechi,))


def test_AC445_actiune_de_depus(ecran):
    numar="K59-"+uuid4().hex[:12]
    before=sql("select count(*) from public.declaratii_coada where tenant_id=105781")
    fid=sql("""insert into tenant_9051.facturi(numar,data_emitere,total,tva,moneda,directie,status,tert_nume,tert_cui,tert_tara,curs_bnr,total_lei,tva_lei)
        values (%s,'2026-11-20',1000,0,'EUR','primita','importata','Furnizor sintetic','DE12','DE',5.3442,5344.20,0) returning id""",(numar,))[0][0]
    try:
        pg=declaratie(ecran,F3,"d390",2026,luna=11)
        buton=pg.locator("#dec-trimite")
        buton.wait_for(state="attached")
        text=pg.locator(TOP+".fereastra-corp").inner_text()
        assert "DE12" in text, text
        assert buton.is_disabled() and sql("select count(*) from public.declaratii_coada where tenant_id=105781")==before
        assert re.fullmatch(r'Pune în [„“"]?De depus[”"»]?\s*→',buton.text_content().strip()) and "După modificări" in text, (buton.text_content(),text)
    finally:
        sql("delete from tenant_9051.facturi where id=%s",(fid,))


def test_AC446_d104_calitatea_declarantului(ecran):
    pg=declaratie(ecran,F1,"d104",2026,trim=3,continua=False)
    zona=pg.locator(TOP+".fereastra-corp")
    assert re.search(r"asociat(ul)? desemnat",zona.inner_text(),re.I), zona.inner_text()
    assert zona.get_by_role("radio",name=re.compile("^Da$")).count() or zona.get_by_role("button",name="Da",exact=True).count() or zona.locator("select option").filter(has_text=re.compile("^Da$")).count()


@pytest.mark.parametrize("ecran",[(603,590),(1366,768)],indirect=True)
def test_AC450_din_registru_la_reconciliere(ecran):
    pg=deschide(ecran,F1,"#fa-jurnal")
    la_luna_ceruta(ecran,"#j-prev",2026,11)
    link=pg.locator(TOP+"button:visible, "+TOP+"a:visible").filter(has_text=re.compile(r"reconcili|față de contabilitate|control (?:fiscal|încrucișat)",re.I))
    optiuni=link.all_inner_texts()
    assert optiuni, ecran.fereastra()
    link.first.click()
    text=ecran.fereastra()
    assert re.search(r"(?:11/2026|noiembrie 2026)",text,re.I) and re.search(r"D300|4427",text),text


def test_AC451_d603_categoriile_au_denumire(ecran):
    pg=declaratie(ecran,F4,"d603",2025)
    opt=pg.locator("#d603-exc option")
    pg.locator("#d603-exc").wait_for(state="attached")
    texte={o.get_attribute("value"):o.inner_text().strip() for o in opt.all()}
    assert all(c in texte and re.search(r"[A-Za-zĂÂÎȘȚăâîșț]{3}",texte[c]) for c in ("2","3","4")),texte


def test_AC770_soldul_la_luna_si_la_revenire(ecran):
    pg=deschide(ecran,F1,"#fa-stocuri")
    observate=[]
    for luna in (9,10,11,9):
        la_luna_ceruta(ecran,"#s-prev",2026,luna)
        card=pg.locator('#s-carduri [data-card="reconciliere"]')
        card.wait_for()
        observate.append(card.inner_text())
    for text,valoare in zip(observate,("5.500,00","6.272,38","6.272,38","5.500,00")):
        assert valoare in text and "371" in text, observate


def test_AC791_costuri_cu_si_fara_ciorne(ecran):
    pg=deschide(ecran,F1,"#fa-stocuri")
    la_luna_ceruta(ecran,"#s-prev",2026,11)
    rand=pg.locator(TOP+"tr").filter(has=pg.get_by_text("Marfa A",exact=True))
    rand.wait_for()
    zona=pg.locator(TOP+".fereastra-corp")
    text=zona.inner_text()
    if "51,9606" not in text:
        rand.get_by_text("Marfa A",exact=True).click()
        pg.locator(TOP+".fereastra-corp").get_by_text(re.compile("Marfa A")).first.wait_for()
        text+="\n"+ecran.fereastra()
    assert "51,1875" in text and "51,9606" in text, text


def test_AC792_actiune_pentru_nota_individuala(patron,firma_valuta):
    schema=firma_valuta["schema"]
    _,rev=datorie(schema,validata=False)
    pg=deschide(patron,firma_valuta["nume"],"#fa-inchidere")
    la_luna_ceruta(patron,"#il-prev",2026,11)
    from conftest import arata_blocajele_inchiderii
    zona=arata_blocajele_inchiderii(pg)
    assert sql(f"select l.suma from {schema}.inregistrari_linii l where inregistrare_id=%s and cont_debit='401' and cont_credit='765'",(rev,))==[(Decimal("0.80"),)]
    assert "ciorn" in zona.inner_text(),zona.inner_text()
    actiuni=pg.locator(TOP+"button:visible, "+TOP+"a:visible").all_inner_texts()
    assert any(re.search(r"valid.*not|not.*valid|deschide nota",t,re.I) for t in actiuni), actiuni


def test_AC797_pas_date_firma_dupa_preluare(patron, firma_e2e):
    from e2e_bloc_a import _api, _ok, scoate_forma_si_capitalul
    firma = firma_e2e
    scoate_forma_si_capitalul(patron, firma)
    date = {"data_referinta":"2026-09-30","randuri":[
        {"cont":"5121","denumire":"Conturi la bănci în lei","debit":200},
        {"cont":"1012","denumire":"Capital subscris vărsat","credit":200}]}
    solduri = _ok(_api(patron,"POST",f"/tenants/{firma['tenant_id']}/solduri",date), "Solduri inițiale")
    assert solduri.get("ok") is not False, solduri
    ecran = patron
    pg=deschide(ecran,firma["nume"],"#fa-import")
    pg.get_by_text("Solduri inițiale",exact=True).last.wait_for()
    text=ecran.fereastra()
    assert "Date firmă" in text, text
    pg.locator(TOP+"button, "+TOP+"a").filter(has_text=re.compile("Date firmă",re.I)).first.click()
    assert re.search(r"capital|juridic",ecran.fereastra(),re.I)


@pytest.mark.parametrize("ecran",[(603,590),(1366,768)],indirect=True)
def test_AC802_vector_temei_si_actiune(ecran):
    pg=deschide(ecran,F1,"#fa-import")
    pg.locator(TOP+"button").filter(has_text="Vector fiscal").first.click()
    pg.locator("#vf-salveaza").wait_for(state="attached")
    text=ecran.fereastra()
    butoane=pg.locator(TOP+".fereastra-jos button:visible").all_inner_texts()
    assert re.search(r"705\s*/\s*2020",text) and any("Salvează vectorul" in t for t in butoane), (text,butoane)


def test_AC774_comision_pe_analitic_si_reimport(patron,firma_e2e):
    from e2e_bloc_a import pregateste_firma, _card
    pregateste_firma(patron,firma_e2e)
    s=firma_e2e["schema"]
    sql(f'insert into "{s}".conturi_bancare(iban,banca,cont_contabil) values (%s,%s,%s)',
        ("RO49AAAA1B31007593840000","Primul cont K59","5121.01"))
    sql(f'insert into "{s}".conturi_bancare(iban,banca,cont_contabil) values (%s,%s,%s)',
        ("RO09AAAA1B31007593840000","Banca K59","5121.02"))
    patron.firma(firma_e2e["nume"])
    _card(patron,"banca","#bk-fisier")
    pg=patron.pg
    fis={"name":"K59.csv","mimeType":"text/csv","buffer":b"Data;Detalii;Suma\n18.11.2026;Comision administrare K59;-12,50\n18.11.2026;Incasare necunoscuta K59;500,00\n"}
    def incarca(asteapta):
        pg.locator("#bk-fisier").set_input_files(fis)
        lista=pg.locator("#bk-cont-ales")
        lista.wait_for(state="attached")
        opt=lista.locator("option").filter(has_text="5121.02")
        lista.select_option(opt.get_attribute("value"),force=True)
        pg.locator("#bk-import-confirma").click()
        expect(pg.locator("#bk-mesaj")).to_contain_text(asteapta)
        return pg.locator("#bk-mesaj").inner_text()
    mesaj=incarca("2 linii importate")
    assert all(x in mesaj for x in ("0 potriviri exacte","0 potriviri parțiale","1 fără potrivire","1 operațiune a băncii")),mesaj
    pg.locator("#bk-lista tbody.tn-nota",has_text="Comision administrare K59").locator("[data-cont]").click()
    expect(pg.locator("#bk-mesaj")).to_contain_text("627=5121.02")
    def stare():
        return (sql(f'select id from "{s}".extras_linii order by id'),
                sql(f'select id from "{s}".inregistrari order by id'))
    stare_initiala=stare()
    assert sql(f"""select suma from "{s}".inregistrari_linii where cont_debit='627' and cont_credit='5121.02'""")==[(Decimal("12.50"),)]
    incarca("Nicio linie nouă")
    assert stare()==stare_initiala


NODURI_AC773 = (
    'frontend_test/e2e/e2e_bloc_c.py::test_def_87_stocul_arata_intrarea_nir_imediat',
    'frontend_test/e2e/e2e_bloc_d.py::test_def_99_nir_respins_scade_marfa_din_stoc',
    'frontend_test/e2e/e2e_bloc_e.py::test_def_144_factura_dupa_nir_fara_factura_se_leaga_fara_a_doua_intrare',
    'frontend_test/e2e/e2e_comanda_1310.py::test_def_c17_paginile_publice_au_contrast_si_data_actualizarii',
    'frontend_test/e2e/e2e_lot10b_stoc.py::test_def_435_articolul_din_stoc_apare_in_produse_si_cota_se_completeaza',
    'frontend_test/e2e/e2e_lot11_b.py::test_def_450_pct23_borderoul_sta_langa_nir_nu_in_operatiuni',
    'frontend_test/e2e/e2e_lot92.py::test_def_399_nir_cere_factura_sosita_si_tva_transportului',
    'frontend_test/e2e/e2e_lot92.py::test_def_406_plata_peste_soldul_casei_e_refuzata_la_salvare',
    'frontend_test/e2e/e2e_lot92.py::test_def_410_date_firma_refuzul_se_vede_langa_salveaza_cu_campurile',
    'frontend_test/e2e/e2e_lot92.py::test_def_c58_primul_clic_pe_adauga_dupa_tastare_pleaca',
    'frontend_test/e2e/e2e_lot92.py::test_def_c62_stornarea_se_trimite_in_spv_din_ecran',
)

NOD_AC774 = "frontend_test/e2e/e2e_bloc_a.py::test_def_26_banca_spune_exact_ce_a_importat_si_ce_nota_a_creat"


def ruleaza_istorice(noduri, nume, tmp_path):
    """Judecă numai rularea curentă și păstrează JUnit-ul interior cu fiecare cauză."""
    verifica(os.environ)
    director=Path(os.environ.get("K59_JUNIT_DIR",tmp_path)).resolve()
    director.mkdir(parents=True,exist_ok=True)
    raport=director/nume
    if raport.exists():
        raise FileExistsError(f"Se cere un dosar de dovezi nou: {raport}")
    root=Path(__file__).resolve().parents[2]
    comanda=[sys.executable,"-m","pytest","-q","-o","python_files=e2e_*.py",*noduri,
             "--tb=short","--junitxml",str(raport)]
    rezultat=subprocess.run(comanda,cwd=root,capture_output=True,text=True)
    if rezultat.returncode not in (0,1) or not raport.is_file():
        raise RuntimeError(f"Rularea istorică nu s-a încheiat: {rezultat.returncode} {rezultat.stderr[-1200:]}")
    cazuri=list(ET.parse(raport).iter("testcase"))
    asteptate={n.split("::")[-1] for n in noduri}
    if len(cazuri)!=len(noduri) or {n.get("name") for n in cazuri}!=asteptate:
        raise RuntimeError("Nodurile colectate diferă de selecția înghețată")
    probleme={n.get("name"): [(e.tag,e.get("message","")[:180]) for e in n if e.tag in ("error","skipped","failure")]
              for n in cazuri}
    probleme={n:erori for n,erori in probleme.items() if erori}
    assert not probleme and rezultat.returncode==0, probleme


def test_AC773_cele_11_noduri_originale(tmp_path):
    assert len({n.split("::")[0] for n in NODURI_AC773})==7
    ruleaza_istorice(NODURI_AC773,"AC773.xml",tmp_path)


def test_AC774_nodul_istoric_distinct(tmp_path):
    ruleaza_istorice((NOD_AC774,),"AC774-istoric.xml",tmp_path)
    # [17.5-T] actualizat la regula «assert propriu» a comenzii 17.5-Z2 pct. 32 (control_assert_diff_17_5_Z2.py): JUnit-ul nodului istoric există
    assert (Path(os.environ.get("K59_JUNIT_DIR",tmp_path)).resolve()/"AC774-istoric.xml").is_file()
