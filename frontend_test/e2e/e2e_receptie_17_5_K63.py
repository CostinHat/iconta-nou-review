"""Recepție pe profilul sintetic al lotului, serial, în Chromium."""
import os
import re
from urllib.parse import urlsplit

from pathlib import Path

import pytest

from core.mediu_test import verifica
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, home, window

F1 = "F1 Comert Stoc SRL"
F7 = "F7 Preluare Test SRL"
TOP = ".fereastra-overlay:not(.fundal) "


@pytest.fixture
def pagina(browser,request):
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
            try:
                yield pg
            finally:
                folder = os.getenv("E2E_CAPTURI")
                if folder and not pg.is_closed():
                    out = Path(folder) / "ecrane_17_5_K63"
                    out.mkdir(parents=True,exist_ok=True)
                    stem = re.sub(r"[^a-zA-Z0-9._-]+","_",request.node.name)
                    pg.screenshot(path=out/(stem+".png"),timeout=15000)


FIRMA_K62 = "KL1 HDD PERFORMANCE TEST SRL"


def test_AC905_intrarea_inainte_de_selectia_iban(pagina):
    firm(pagina,FIRMA_K62,"banca")
    zona=window(pagina)
    zona.locator('#bk-carduri [data-card="conturi"]').click()
    zona.get_by_text("Conturile bancare ale firmei",exact=True).first.wait_for()
    buton=zona.get_by_role("button",name=re.compile("Reatribuie notele",re.I)).first
    assert buton.is_visible(), "Contabilul trebuie să intre în atribuire fără selectarea prealabilă a unui IBAN"


def test_AC907_preia_ocupatia_fara_date_personale(pagina):
    firm(pagina,FIRMA_K62,"salariati")
    zona=window(pagina)
    zona.locator("#sp-salariat-nou").click()
    assert zona.locator("#sn-cor").input_value()==""
    def stare_cim():
        with db.get_conn() as cn, cn.cursor() as cur:
            cur.execute("SELECT schema_name FROM public.tenants WHERE nume=%s",(FIRMA_K62,))
            schema, = cur.fetchone()
        with db.get_conn(schema) as cn, cn.cursor() as cur:
            cur.execute("SELECT to_jsonb(s) FROM salariati s ORDER BY id")
            angajati = cur.fetchall()
            cur.execute("SELECT to_jsonb(h) FROM salariu_istoric h ORDER BY salariat_id,valabil_din")
            return angajati, cur.fetchall()
    inainte = stare_cim()
    scrieri = []
    pagina.on("request",lambda req: scrieri.append(req.method) if req.method in {"POST","PATCH","PUT","DELETE"} and re.search(r"/salariati(?:/|$)|/salariu-istoric",urlsplit(req.url).path) else None)
    zona.get_by_role("button",name="Preia datele ultimului contract").click()
    from playwright.sync_api import expect
    expect(zona.locator("#sn-salariu_brut")).not_to_have_value("")
    assert zona.locator("#sn-tip_norma").input_value() == "intreaga"
    assert Decimal(zona.locator("#sn-ore_zi").input_value().replace(",", ".")) == 8
    brut = zona.locator("#sn-salariu_brut").input_value().replace(" ", "").replace("\xa0", "")
    if "," in brut:
        brut = brut.replace(".", "").replace(",", ".")
    assert Decimal(brut) == 4325
    expect(zona.locator("#sn-cor")).to_have_value("331302")
    assert "contabil" in zona.locator("#sn-cor-cauta").input_value().casefold()
    assert all(zona.locator("#sn-"+n).input_value()=="" for n in ("nume","cnp","nr_cim","data_cim"))
    assert scrieri==[] and stare_cim()==inainte


# Toate notele de pregătire se scriu exclusiv în schema unei firme efemere.
# Citirea rezultatului și acțiunile verificate se fac în Chromium.
from decimal import Decimal
from playwright.sync_api import expect
from conftest import firma_noua
from core import db
from e2e_pilot_17_5_F157 import month


@pytest.fixture
def srl(pagina):
    verifica(os.environ)
    yield from firma_noua()


def nota(cur, data, ref, debit, credit, suma, sursa="manual", partener="", cui=""):
    cur.execute("""INSERT INTO inregistrari(data,numar,document_ref,descriere,sursa,status)
        VALUES(%s,%s,%s,%s,%s,'validata') RETURNING id""", (data,ref,ref,ref,sursa))
    ident = cur.fetchone()[0]
    cur.execute("""INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma,
        partener_nume,partener_cui) VALUES(%s,%s,%s,%s,%s,%s)""",
        (ident,debit,credit,suma,partener,cui))
    return ident


def profil(cur, regim):
    cur.execute("""UPDATE firma_profil SET tip_firma='srl',forma_juridica='SRL',regim_fiscal=%s,
        platitor_tva=false,capital_subscris=200,adresa='Strada Probe',oras='Bucuresti',judet='B',
        caen='6201',email='contabil@example.test',telefon='0722000000',declarant_nume='Proba',
        declarant_prenume='Test',declarant_functie='Administrator' WHERE id=1""", (regim,))
    if cur.rowcount != 1:
        raise RuntimeError("Profil fiscal sintetic absent")


def extras(cur, ref, suma, debit):
    from psycopg2.extras import Json
    ident = nota(cur,"2026-11-05",ref,debit,"5121",suma,"banca","Titular K62")
    alocari = {"inregistrari_ids":[ident], "nota_contata":{"debit":debit,"credit":"5121",
               "partener_nume":"Titular K62","suma":str(suma)}}
    cur.execute("""INSERT INTO extras_linii(data,descriere,suma,tip,status,alocari,fisier_sursa)
        VALUES('2026-11-05',%s,%s,'plata','contat',%s,'K62.csv')""",(ref,suma,Json(alocari)))


@pytest.mark.parametrize("suma,eticheta",[("500.00","500,00 lei"),("1234.50","1.234,50 lei")],
                         ids=["sute","mii"])
def test_AC908_refuzul_corectiei_din_banca(pagina,srl,suma,eticheta):
    ref = "K62 extras duplicat"
    with db.get_conn(srl["schema"]) as conn, conn.cursor() as cur:
        extras(cur,ref,Decimal(suma),"401")
        nota(cur,"2026-11-05","K62 reclasificare","542","401",Decimal(suma))
    firm(pagina,srl["nume"],"banca")
    w = window(pagina)
    rand = w.locator("tbody[data-linie-id]").filter(has_text=ref)
    rand.locator(".tn-deschide").click()
    rand.locator(".bk-cc").fill("542")
    rand.locator(".bk-cp").fill("Titular K62")
    rand.get_by_role("button",name="Corectează nota").click()
    mesaj = rand.get_by_text(re.compile(r"Nota manuală .*mută deja"),exact=False).last
    expect(mesaj).to_contain_text("deja")
    expect(mesaj).to_contain_text(eticheta)
    assert mesaj.inner_text().count(eticheta)==1 and suma+" lei" not in mesaj.inner_text()


def test_AC906_pagina_in_L_trei_bonuri_citite(pagina,srl):
    nume = "fixtura_AC906_17_5_K63.png"
    locuri = [Path(__file__).with_name(nume), Path(__file__).resolve().parents[2]/"dovezi"/nume,
              Path(os.getenv("GHID",Path.home()/"ghid_incoming"))/nume]
    imagine = next((p for p in locuri if p.is_file()),None)
    if imagine is None:
        raise RuntimeError("Fixtura de recepție lipsește: "+nume)
    firm(pagina,srl["nume"],"bonuri")
    w = window(pagina)
    with pagina.expect_file_chooser() as selectie:
        w.locator("#bc-adauga").click()
    selectie.value.set_files(imagine)
    expect(w.locator("#bc-pagini")).to_be_visible(timeout=60000)
    decupaje = w.locator("#bc-pagini .bc-decupaj[data-bon]")
    assert decupaje.count()==3, w.locator("#bc-pagini").inner_text()
    with pagina.expect_response(lambda resp: resp.request.method == "POST"
                                and urlsplit(resp.url).path == "/portal/bon", timeout=180000) as citire:
        w.locator("#bc-trimite-bonuri").click()
    assert citire.value.ok, f"Citirea efectivă a bonului a răspuns HTTP {citire.value.status}"
    documente = w.locator("button[data-doc]")
    expect(documente).to_have_count(3,timeout=180000)
    texte = documente.all_inner_texts()
    sume = [re.findall(r"(?<![\d.,])(\d+,\d{2})\s+lei",t) for t in texte]
    assert sorted(sume)==[["111,00"],["222,00"],["333,00"]], texte


@pytest.mark.parametrize("directie,cont",[("primita","401"),("emisa","4111")],ids=["furnizori","clienti"])
@pytest.mark.parametrize("istoric", [False, True], ids=["nou","istoric"])
def test_AC899_balanta_achitata_pe_fiecare_partener(pagina,srl,directie,cont,istoric):
    from core import facturi_api,contare_facturi
    # Bază, TVA și total convenite separat pentru o singură linie cu TVA 21%.
    parteneri = [
        ("Partener Alfa K62", "14399840", Decimal("733.88"), Decimal("154.11"), Decimal("887.99")),
        ("Partener Beta K62", "18547290", Decimal("87.00"), Decimal("18.27"), Decimal("105.27")),
    ]
    with db.get_conn(srl["schema"]) as conn, conn.cursor() as cur:
        profil(cur,"profit")
        cur.execute("UPDATE firma_profil SET platitor_tva=true WHERE id=1")
        for nr, (nume, cui, baza, tva, total) in enumerate(parteneri, 1):
            assert (baza * Decimal("0.21")).quantize(Decimal("0.01")) == tva
            assert baza + tva == total
            linii = [{"descriere":"Serviciu","cantitate":1,"pret_unitar":str(baza),
                      "cota_tva":21,"cont_venit":"704"}]
            f = facturi_api.creeaza_factura(conn,f"K62-{nr}","2026-11-05",directie,linii,
                                            tert_nume=nume,tert_cui=cui)
            cur.execute("SELECT tva, total FROM facturi WHERE id=%s", (f["factura_id"],))
            assert cur.fetchone() == (tva, total), (nume, baza, tva, total)
            if directie=="primita":
                with contare_facturi.cursor_dict(conn) as cd:
                    contare_facturi.contabilizeaza(cd,srl["schema"],f["factura_id"],automat=False,cont_cheltuiala="628")
            cur.execute("UPDATE inregistrari SET status='validata' WHERE factura_id=%s",(f["factura_id"],))
            if istoric:
                cur.execute("""UPDATE inregistrari_linii SET partener_nume=NULL,partener_cui=NULL
                    WHERE inregistrare_id IN (SELECT id FROM inregistrari WHERE factura_id=%s)
                    AND (cont_debit=%s OR cont_credit=%s)""", (f["factura_id"],cont,cont))
            debit,credit = (cont,"5121") if directie=="primita" else ("5121",cont)
            nota(cur,"2026-11-12",f"K62 plata {nr}",debit,credit,total,"banca",nume,cui)
    firm(pagina,srl["nume"],"balanta")
    month(pagina,"#b-prev","#b-next","#b-intro",(2026,11))
    w = window(pagina)
    w.locator(f'button.b-defalca[data-cont="{cont}"]').click()
    randuri = w.locator(f'tr.b-partener[data-partener-de="{cont}"]')
    for nume, _, _, _, total in parteneri:
        rand = randuri.filter(has_text=nume)
        expect(rand).to_have_count(1)
        cifre = rand.locator("td.fd-td-num").all_inner_texts()
        rulaj = str(total).replace(".",",")
        assert cifre[4:6]==[rulaj,rulaj] and cifre[-2:]==["0,00","0,00"], (nume,cifre)
    assert randuri.filter(has_text=re.compile("partener neidentificat",re.I)).count()==0
    expect(randuri.filter(has_text="cinci perechi")).to_contain_text("se potrivește")


def registru_bancar(schema):
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("""SELECT e.descriere, c.cont_contabil FROM extras_linii e
            LEFT JOIN conturi_bancare c ON c.id=e.cont_bancar_id
            WHERE e.descriere LIKE 'K62 PROBA %' ORDER BY e.descriere""")
        conturi = dict(cur.fetchall())
        cur.execute("""SELECT i.status,l.cont_debit,l.cont_credit,l.suma FROM inregistrari i
            JOIN inregistrari_linii l ON l.inregistrare_id=i.id
            WHERE i.document_ref='K62 PROBA 01' ORDER BY l.suma,i.id""")
        return conturi, cur.fetchall()


def test_AC905_atribuire_selectiva_extras_integral_si_jurnal(pagina,srl):
    from core import conturi_bancare
    from psycopg2.extras import Json
    from playwright.sync_api import expect
    schema = srl["schema"]
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        for i,iban in enumerate(("RO65INGB0000000000000001","RO38INGB0000000000000002"),1):
            conturi_bancare.salveaza(cn,schema,iban,f"5121.0{i}","ING sintetic")
        for i in range(1,36):
            ref = f"K62 PROBA {i:02}"
            suma = 242 if i == 1 else 10+i
            nid = nota(cur,"2026-11-05",ref,"401","5121",suma,"banca","Furnizor K62")
            sursa = "K62-EXTRAS-A.csv" if i <= 17 else "K62-EXTRAS-B.csv"
            cur.execute("""INSERT INTO extras_linii(data,descriere,suma,tip,status,alocari,fisier_sursa,cont_extras)
                VALUES('2026-11-05',%s,%s,'plata','contat',%s,%s,'')""",(ref,suma,Json({"inregistrari_ids":[nid]}),sursa))
    original = ("validata","401","5121",242)
    goale = {f"K62 PROBA {i:02}":None for i in range(1,36)}
    if registru_bancar(schema) != (goale,[original]):
        raise RuntimeError("Profilul bancar nu are cele 35 de linii fără cont și originalul validat.")
    firm(pagina,srl["nume"],"banca")
    zona=window(pagina)
    zona.locator('#bk-carduri [data-card="conturi"]').click()
    primul=zona.locator("#cb-tabel tbody tr").filter(has_text="5121.01")
    expect(primul).to_be_visible()
    # Și un operator care pornește din IBAN trebuie să poată atribui extrasul neidentificat.
    primul.click()
    zona.get_by_role("button",name=re.compile("Reatribuie notele",re.I)).first.click()
    selectie=zona.get_by_role("button",name="Atribuie linii fără IBAN",exact=True)
    rezultat=zona.locator("#cb-reatr-zona")
    expect(rezultat).not_to_have_text("")
    if not selectie.is_visible():
        assert "K62 PROBA 01" in rezultat.inner_text(), (
            "Extrasul fără IBAN de 242,00 lei nu se poate selecta pentru contul firmei", rezultat.inner_text())
    selectie.click()
    lista=zona.get_by_label("Extras fără IBAN",exact=True)
    lista.select_option(label="K62-EXTRAS-A.csv")
    for nr in (1,2):
        zona.get_by_role("row").filter(has_text=f"K62 PROBA {nr:02}").get_by_role("checkbox").check()
    celule=zona.get_by_role("row").filter(has_text="K62 PROBA 01").get_by_role("cell").all_inner_texts()
    assert [v.strip() for v in celule[1:6]]==["05.11.2026","K62 PROBA 01","−242,00","Furnizor K62","5121.01"],celule
    confirma=zona.get_by_role("button",name="Confirmă atribuirea",exact=True)
    assert registru_bancar(schema)==(goale,[original])
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/banca/" in r.url):
        confirma.click()
    etapa1=dict(goale)
    etapa1.update({"K62 PROBA 01":"5121.01","K62 PROBA 02":"5121.01"})
    assert registru_bancar(schema)==(etapa1,[original])
    rand=zona.get_by_role("row").filter(has_text="K62 PROBA 01")
    buton=rand.get_by_role("button",name=re.compile("Mută pe 5121.01"))
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/reatribuie" in r.url):
        buton.click()
    pereche=[("ciorna","401","5121",-242),original,("ciorna","401","5121.01",242)]
    assert registru_bancar(schema)==(etapa1,pereche)
    expect(rand).to_contain_text("deja pe analitic")
    if buton.count() and buton.is_visible():
        # Un buton aria-disabled poate primi clic. Încercăm gestul contabilului și
        # așteptăm un ciclu complet de reîncărcare înainte de a reciti jurnalul.
        buton.scroll_into_view_if_needed()
        box = buton.bounding_box()
        assert box is not None
        pagina.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    # A doua consultare se face prin bancă, pentru a citi starea persistentă.
    firm(pagina,srl["nume"],"banca")
    zona=window(pagina)
    zona.locator('#bk-carduri [data-card="conturi"]').click()
    zona.locator("#cb-tabel tbody tr").filter(has_text="5121.02").click()
    zona.get_by_role("button",name=re.compile("Reatribuie notele",re.I)).first.click()
    zona.get_by_role("button",name="Atribuie linii fără IBAN").click()
    zona.get_by_label("Extras fără IBAN",exact=True).select_option(label="K62-EXTRAS-B.csv")
    zona.get_by_role("checkbox",name="Întregul extras",exact=True).check()
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/banca/" in r.url):
        zona.get_by_role("button",name="Confirmă atribuirea",exact=True).click()
    final=dict(etapa1)
    final.update({f"K62 PROBA {i:02}":"5121.02" for i in range(18,36)})
    assert registru_bancar(schema)==(final,pereche)


def test_AC609_grupul_cu_trei_carduri(pagina):
    firm(pagina, FIRMA_K62)
    w = window(pagina)
    w.locator("button[id^='fa-']").first.wait_for(state="attached")
    tab = w.get_by_role("button", name=re.compile("Rapoarte și consultanță", re.I))
    assert tab.count() == 1, "Grupul lipsește din fereastra firmei"
    grup = w.locator("#" + tab.get_attribute("aria-controls"))
    if not grup.is_visible():
        tab.click()
    titluri = grup.get_by_role("button").all_inner_texts()
    for nume in ("Rapoarte", "Hotărâri AGA", "Consultanță fiscală"):
        assert any(nume.casefold() in t.casefold() for t in titluri), (nume, titluri)
    grup.get_by_role("button", name=re.compile(r"^Rapoarte(?:$|\s)", re.I)).click()
    rapoarte = window(pagina)
    for titlu in ("balanț", "fișa contului", "registru[l]? jurnal", "cartea mare",
                  "jurnal(?:ul)? (?:de )?vânzări", "jurnal(?:ul)? (?:de )?cumpărări",
                  "partener", "scadențar", "stocuri", "salarii", "mijloace fixe"):
        expect(rapoarte.get_by_text(re.compile(titlu, re.I)).first).to_be_visible()



@pytest.mark.parametrize("inscris,rest", [(0,100),(40,60)], ids=["zero","patruzeci"])
def test_AC842_micro_blocaj_si_diferenta_pe_ecran(pagina,srl,inscris,rest):
    with db.get_conn(srl["schema"]) as conn, conn.cursor() as cur:
        profil(cur,"micro")
        nota(cur,"2026-09-10","K62 venit T3","4111","704",10000)
        if inscris:
            nota(cur,"2026-09-30","K62 impozit T3","698","4418",inscris)
    firm(pagina,srl["nume"],"inchidere")
    month(pagina,"#il-prev","#il-next",".pf-intro:has(#il-prev)",(2026,9))
    w = window(pagina)
    blocaje = w.locator("#il-sem-blocaje")
    extinde = blocaje.get_by_role("button",name=re.compile("încă",re.I))
    if extinde.count() and extinde.first.is_visible():
        extinde.first.click()
    # Martor din semnale pe G4 sau din blocaje pe C: depistăm o bază fiscală greșită înainte de verdict.
    semnale = w.locator("#il-sem-semnale")
    if "impozit" not in blocaje.inner_text().casefold() and semnale.count():
        deschide = semnale.get_by_role("button").first
        if deschide.count() and deschide.is_visible():
            deschide.click()
    diagnostic = w.locator("#il-controale").inner_text()
    if "4418" not in diagnostic or not re.search(rf"(?<![\d.]){rest}(?:,00)?(?![\d,])",diagnostic):
        raise RuntimeError(f"Fixtura D100 necalificată pe ecran: {diagnostic}")
    assert "impozit" in blocaje.inner_text().casefold(), diagnostic
    expect(blocaje).to_contain_text("698")
    expect(blocaje).to_contain_text("4418")
    expect(blocaje).to_contain_text(re.compile(rf"(?<![\d.]){rest}(?:,00)?\s*lei",re.I))
    btn = w.locator("#il-lock")
    assert btn.is_disabled() or btn.get_attribute("aria-disabled")=="true", btn.inner_text()


def test_AC844_implicitul_vazut_la_firma_noua(pagina,srl):
    firm(pagina,srl["nume"],"datefirma")
    w = window(pagina)
    w.get_by_role("tab",name=re.compile("Evidența firmei")).click()
    selector = w.locator("#df-cont_venit")
    expect(selector).to_be_visible()
    assert selector.input_value()=="", selector.locator("option:checked").inner_text()
    for cont in ("701","704","707"):
        opt = selector.locator(f'option[value="{cont}"]')
        assert opt.count()==1 and len(opt.inner_text().strip())>5, cont


def test_AC886_plata_fara_document_iese_din_avans(pagina,srl):
    ref = "Plata POS card titular Titular K62"
    with db.get_conn(srl["schema"]) as conn, conn.cursor() as cur:
        profil(cur,"profit")
        extras(cur,ref,65,"542")
    firm(pagina,srl["nume"],"banca")
    w = window(pagina)
    rand = w.locator("tbody[data-linie-id]").filter(has_text=ref)
    rand.locator(".tn-deschide").click()
    expect(rand).to_contain_text("65,00")
    opt = rand.get_by_text(re.compile("fără document justificativ",re.I))
    assert "fără document justificativ" in rand.inner_text().casefold(), rand.inner_text()
    opt.click()
    expect(w).to_contain_text(re.compile(r"6588\s*=\s*542"))
    assert "65,00" in w.inner_text() and "nedeductibil" in w.inner_text().casefold()


def test_AC886_registrul_trimestrial_dupa_preluare(pagina,srl):
    with db.get_conn(srl["schema"]) as conn, conn.cursor() as cur:
        profil(cur,"profit")
        cur.execute("UPDATE firma_profil SET luna_preluare='2026-06-30' WHERE id=1")
        ident = nota(cur,"2026-09-08","Combustibil K62","6022","401",Decimal("2315.00"))
        from core import ajustari_fiscale
        ajustari_fiscale.adauga(cur,srl["schema"],2026,3,"P33",Decimal("1157.50"),
                                "Combustibil utilizare mixtă","K62 08.09",inregistrare_id=ident)
    firm(pagina,srl["nume"],"regfiscal")
    w = window(pagina)
    an = w.locator("#rf-an")
    an.fill("2026")
    an.press("Tab")
    expect(an).to_have_value("2026")
    expect(w.locator("#rf-carduri")).to_be_visible()
    # Se alege din controlul de perioadă vizibil, indiferent dacă este buton sau listă.
    trimestru = w.get_by_role("button",name=re.compile(r"trimestrul (III|3)\b|\bT3\b",re.I))
    if trimestru.count() and trimestru.first.is_visible():
        trimestru.first.click()
    else:
        perioada=w.get_by_role("combobox",name=re.compile("perioad|trimestru",re.I))
        assert perioada.count()==1, ("În registrul încărcat, alegerile vizibile sunt", w.inner_text())
        eticheta=perioada.locator("option").filter(has_text=re.compile(r"trimestrul (III|3)\b|\bT3\b",re.I))
        perioada.select_option(label=eticheta.inner_text())
    expect(w).to_contain_text("1.157,50")
    assert re.search(r"T3|[Tt]rimestrul (III|3)",w.inner_text())


def test_AC886_anul_incomplet_afiseaza_intervalul(pagina,srl):
    with db.get_conn(srl["schema"]) as conn, conn.cursor() as cur:
        profil(cur,"profit")
        cur.execute("UPDATE firma_profil SET luna_preluare='2026-06-30' WHERE id=1")
        nota(cur,"2026-09-10","K62 activitate semestrul II","4111","704",10000)
    firm(pagina,srl["nume"],"regfiscal")
    w = window(pagina)
    an = w.locator("#rf-an")
    an.fill("2026")
    an.press("Tab")
    expect(an).to_have_value("2026")
    expect(w.locator("#rf-carduri")).to_be_visible()
    avertizare = w.get_by_role("button",name=re.compile("nu s-a putut întocmi|rulaje lipsă",re.I))
    if avertizare.count():
        avertizare.first.click()
    ecran = w.inner_text()
    assert re.search(r"01[./]06[./]2026.*31[./]12[./]2026", ecran, re.S), ecran
    assert re.search(r"01[./]01[./]2026.*31[./]05[./]2026", ecran, re.S), ecran
    assert re.search(r"01[./]07[./]2026.*31[./]12[./]2026",ecran,re.S), ecran
    assert re.search(r"lips|incomplet",ecran,re.I) and re.search(r"01[./]01.*30[./]06",ecran,re.S), ecran

def stare_facturare(schema):
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT cont_venit_implicit FROM firma_profil WHERE id=1")
        cont, = cur.fetchone()
        cur.execute("SELECT id, total, tva FROM facturi WHERE directie='emisa' ORDER BY id")
        return (cont or ""), cur.fetchall()


def deschide_emiterea(pg, firma_test, descriere):
    from e2e_bloc_b import _client, _linie
    firm(pg, firma_test["nume"], "facturi")
    zona = window(pg)
    zona.locator("#fac-emite").click()
    _client(pg)
    _linie(pg, 0, descriere, 2, 100)
    return zona


def contul_notei(schema, factura):
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("""SELECT l.cont_credit,l.suma FROM inregistrari i JOIN inregistrari_linii l
            ON i.id=l.inregistrare_id WHERE i.factura_id=%s AND l.cont_credit LIKE '7%%'""", (factura,))
        return cur.fetchall()


def test_AC844_prima_factura_anulare_alegere_persistenta_si_schimbare(pagina, browser, srl):
    from e2e_bloc_b import _asigura_serie
    schema = srl["schema"]
    implicit_initial, facturi = stare_facturare(schema)
    if facturi:
        raise RuntimeError("Firma nouă are deja facturi.")
    _asigura_serie(srl)
    # Helperul istoric setează și 704. Restaurăm exact implicitul inițial al acestei firme.
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("UPDATE firma_profil SET cont_venit_implicit=%s, metoda_stoc='global_valoric' WHERE id=1",
                    (implicit_initial or None,))
    zona = deschide_emiterea(pagina, srl, "Serviciu consultanță K62 fără articol")
    usa = zona.locator("#em-emite")
    usa.click()
    alegere = zona.get_by_label(re.compile("Cont (?:de )?venit",re.I)).and_(zona.locator("select"))
    # Se așteaptă o decizie de produs: alegerea contabilului ori rezultatul emiterii.
    from playwright.sync_api import expect
    terminal = zona.locator("#em-rezultat.em-bun, #em-rezultat.em-rau")
    expect(alegere.or_(terminal).first).to_be_visible(timeout=20000)
    curent, emise = stare_facturare(schema)
    assert not emise, ("Factura a fost emisă înainte de alegerea contabilului", emise, curent)
    assert alegere.is_visible(), ("Lipsește alegerea contului la prima factură liberă", zona.inner_text())
    for simbol, radacina in (("701","produs"),("704","servici"),("707","mărf")):
        opt = alegere.locator(f'option[value="{simbol}"]')
        assert opt.count()==1 and radacina in opt.inner_text().casefold(), (simbol, alegere.inner_text())
    zona.get_by_role("button",name=re.compile("^Anulează(?: alegerea)?$")).click()
    assert stare_facturare(schema)==("",[])
    usa.click()
    alegere.select_option("704")
    zona.get_by_role("button",name=re.compile("Confirmă.*(?:cont|emite)|Emite cu",re.I)).click()
    expect(zona.locator("#em-rezultat.em-bun")).to_contain_text("242,00",timeout=30000)
    cont, emise = stare_facturare(schema)
    assert cont=="704" and len(emise)==1 and emise[0][1:]==(242,42)
    assert contul_notei(schema,emise[0][0])==[("704",200)]
    with sesiune_izolata(browser,os.environ["EMAIL_TEST"],1366,768) as ctx, ctx.new_page() as pg:
        firm(pg,srl["nume"],"datefirma")
        v=window(pg)
        v.get_by_role("tab",name=re.compile("Evidența firmei")).click()
        implicit=v.locator("#df-cont_venit")
        expect(implicit).to_have_value("704")
        implicit.select_option("701")
        with pg.expect_response(lambda r:r.request.method=="POST" and "/firma-profil/date" in r.url):
            v.locator("#df-salveaza").click()
        assert stare_facturare(schema)[0]=="701"
        v=deschide_emiterea(pg,srl,"Produs finit K62 după schimbarea contului")
        v.locator("#em-emite").click()
        expect(v.locator("#em-rezultat.em-bun")).to_contain_text("242,00",timeout=30000)
        cont, emise=stare_facturare(schema)
        assert cont=="701" and len(emise)==2 and contul_notei(schema,emise[1][0])==[("701",200)]
        assert contul_notei(schema,emise[0][0])==[("704",200)]

# Contractul controalelor pentru vederea nouă este în RECEPTIE_17_5_K63.md.
# Datele de intrare sunt create în firma de test înainte de deschiderea vreunui raport.
from dataclasses import dataclass
from contextlib import contextmanager


@dataclass(frozen=True)
class RaportMartor:
    cheie: str
    titlu: str
    grupare: str
    filtru: str
    coloana: str
    valori: tuple
    documente: tuple


def martor_raport(cheie, titlu, grupare, filtru, coloana, sume, documente):
    return RaportMartor(cheie,titlu,grupare,filtru,coloana,
                        tuple(Decimal(s) for s in sume),tuple(documente))


NOTE_R = ["K62-N1","K62-N2"]
BANCA_R = ["131.25","207.45"]
VANZARI_R = ["K62-V1","K62-V2"]
CLIENT_R = "Client Raport K62"
RAPOARTE_K62 = [
    martor_raport("balanta","Balanță","Cont","5121","Rulaj debitor",BANCA_R,NOTE_R),
    martor_raport("fisa","Fișa contului","Cont","5121","Debit",BANCA_R,NOTE_R),
    martor_raport("jurnal","Registru jurnal","Cont debitor","5121","Sumă",BANCA_R,NOTE_R),
    martor_raport("carte","Cartea mare","Cont","5121","Debit",BANCA_R,NOTE_R),
    martor_raport("vanzari","Jurnal de vânzări","Partener",CLIENT_R,"Bază",["100","300"],VANZARI_R),
    martor_raport("cumparari","Jurnal de cumpărări","Partener","Furnizor Raport K62","Bază",
                  ["200","500"],["K62-C1","K62-C2"]),
    martor_raport("parteneri","Fișele de parteneri","Partener",CLIENT_R,"De încasat",
                  ["121","363"],VANZARI_R),
    martor_raport("scadentar","Scadențar","Partener",CLIENT_R,"De încasat",
                  ["121","363"],VANZARI_R),
    martor_raport("stocuri","Stocuri","Articol","Articol K62","Valoare intrări",
                  ["51","78"],["K62-NIR1","K62-NIR2"]),
    martor_raport("salarii","Salarii","Salariat","Martor K62","Brut",
                  ["4200","4350"],["10/2026","11/2026"]),
    martor_raport("mf","Mijloace fixe","Cont","2131","Valoare de intrare",
                  ["2550","3700"],["K62-MF1","K62-MF2"]),
]


def pregateste_raport(schema, r):
    # Două documente intră în total, al treilea este în decembrie, al patrulea are altă cheie.
    zile=["2026-10-12","2026-11-12","2026-12-12","2026-11-15"]
    valori=[*r.valori,Decimal("900.00"),Decimal("850.00")]
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        profil(cur,"profit")
        cur.execute("UPDATE firma_profil SET platitor_tva=true WHERE id=1")
        if r.cheie=="stocuri":
            cur.execute("UPDATE firma_profil SET metoda_stoc='cantitativ_valoric' WHERE id=1")
            cur.execute("INSERT INTO articole(denumire) VALUES ('Articol K62'),('Articol exclus') RETURNING id")
            articole=[row[0] for row in cur.fetchall()]
        if r.cheie=="salarii":
            cur.execute("INSERT INTO salariati(nume,prenume,data_angajare) VALUES ('Martor','K62','2026-09-01'),('Alt','Salariat','2026-09-01') RETURNING id")
            salariati=[row[0] for row in cur.fetchall()]
        for i,(zi,val) in enumerate(zip(zile,valori)):
            alt=i==3
            ref=r.documente[i] if i<2 else ("K62-DEC" if i==2 else "K62-ALT")
            if r.cheie in ("balanta","fisa","jurnal","carte"):
                nota(cur,zi,ref,"5311" if alt else "5121","4551",val)
            elif r.cheie=="stocuri":
                cur.execute("""INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document)
                            VALUES(%s,%s,'intrare',3,%s,%s,%s)""",(articole[int(alt)],zi,val/3,val,ref))
            elif r.cheie=="salarii":
                cur.execute("INSERT INTO state_plata(salariat_id,luna,venit_brut,zile_lucrate) VALUES(%s,%s,%s,20)",
                            (salariati[int(alt)],zi[:7]+"-01",val))
            elif r.cheie=="mf":
                cur.execute("""INSERT INTO mijloace_fixe(cod,denumire,cont_imobilizare,valoare,data_pif)
                            VALUES(%s,%s,%s,%s,%s)""",(ref,ref,"214" if alt else "2131",val,zi))
            else:
                from core import facturi_api
                primita=r.cheie=="cumparari"
                baza=val if r.cheie in ("vanzari","cumparari") else (
                    val/Decimal("1.21")).quantize(Decimal("0.01"))
                tert=("Partener exclus" if alt else r.filtru)
                linie=dict(descriere="Serviciu K62",cantitate=1,um="buc",pret_unitar=str(baza),
                           cota_tva=21,cont_venit="704")
                f=facturi_api.creeaza_factura(cn,ref,zi,"primita" if primita else "emisa",[linie],
                    tert_nume=tert,tert_cui="18547290" if alt else "14399840",
                    data_scadenta=zi,tert_platitor_tva=True)
                if i<2 and Decimal(str(f["total"])) != (baza*Decimal("1.21")).quantize(Decimal("0.01")):
                    raise RuntimeError(f"Fixtura facturii {ref} nu este calificată")
                if primita:
                    from core import contare_facturi
                    with contare_facturi.cursor_dict(cn) as cd:
                        contare_facturi.contabilizeaza(cd,schema,f["factura_id"],automat=False,cont_cheltuiala="628")
                cur.execute("UPDATE inregistrari SET status='validata' WHERE factura_id=%s",(f["factura_id"],))


def deschide_raport(pg, firma_test, raport):
    home(pg)
    pg.locator("button.cab-card:has([data-cheie='firme'])").click()
    lista = window(pg)
    optiune = lista.locator("#opt-existente")
    randuri = lista.locator("#firme-lista button.firme-rand")
    optiune.or_(randuri).first.wait_for()
    if optiune.is_visible():
        optiune.click()
    rand = randuri.filter(has=pg.get_by_text(firma_test["nume"], exact=True))
    expect(rand).to_have_count(1)
    rand.click()
    zona=window(pg)
    zona.locator("button[id^='fa-']").first.wait_for(state="attached")
    grup=zona.get_by_role("button",name=re.compile("Rapoarte și consultanță",re.I))
    assert grup.count()==1, f"{raport.titlu}: grupul de rapoarte lipsește din fereastra firmei"
    panou=zona.locator("#"+grup.get_attribute("aria-controls"))
    if not panou.is_visible():
        grup.click()
    panou.get_by_role("button",name=re.compile("^Rapoarte(?:$|\\s)",re.I)).click()
    window(pg).get_by_text(raport.titlu,exact=True).click()
    return window(pg)


def aplica_raport(zona,r):
    zona.get_by_label("De la",exact=True).fill("2026-10-01")
    zona.get_by_label("Până la",exact=True).fill("2026-11-30")
    zona.get_by_label("Filtru",exact=True).fill(r.filtru)
    zona.get_by_label("Grupare",exact=True).select_option(label=r.grupare)
    zona.get_by_role("button",name="Coloane",exact=True).click()
    camp=zona.get_by_role("checkbox",name=r.coloana,exact=True)
    camp.check()
    nume=None
    optiuni=zona.get_by_role("group",name="Coloane",exact=True).get_by_role("checkbox")
    for buton in optiuni.all():
        eticheta=buton.evaluate("(el) => el.getAttribute('aria-label') || Array.from(el.labels || []).map(x => x.innerText.trim()).join(' ')")
        if eticheta and eticheta not in (r.coloana,r.grupare) and buton.is_checked() and buton.is_enabled():
            nume=eticheta
            buton.uncheck()
            break
    assert nume, "O coloană vizibilă opțională trebuie să poată fi ascunsă"
    zona.get_by_role("button",name="Aplică",exact=True).click()
    expect(zona.get_by_role("table",name="Rezultatul raportului").get_by_role("columnheader",name=nume,exact=True)).to_have_count(0)
    return nume


def bani_din_text(text):
    text=str(text).strip().replace("\u00a0"," ").replace("\u202f"," ")
    if not re.fullmatch(r"-?\d[\d. ]*,\d{2}(?: lei)?",text):
        raise ValueError(f"Suma afișată nu e număr monetar: {text!r}")
    return Decimal(text.removesuffix(" lei").replace(" ","").replace(".","").replace(",","."))


def asteapta_suma(celula,suma):
    afisat=f"{suma:,.2f}".replace(","," ").replace(".",",")
    pattern=re.escape(afisat).replace(r"\ ",r"[ .\u00a0\u202f]?")
    expect(celula).to_have_text(re.compile("^"+pattern+r"(?: lei)?$"))
    assert bani_din_text(celula.inner_text())==suma


def celula_raport(zona,r):
    tabel=zona.get_by_role("table",name="Rezultatul raportului")
    titluri=tabel.get_by_role("columnheader").all_text_contents()
    coloana=[s.strip() for s in titluri].index(r.coloana)
    rand=tabel.get_by_role("row").filter(has=zona.page.get_by_role("cell",name=r.filtru,exact=True))
    expect(rand).to_have_count(1)
    return rand.get_by_role("cell").nth(coloana)


def sume_excel(fis,r,ascunsa):
    from openpyxl import load_workbook
    carte=load_workbook(fis,read_only=True,data_only=True)
    sume=[]
    try:
        for tab in carte.worksheets:
            col=None
            for linie in tab.values:
                if r.coloana in linie:
                    assert ascunsa not in linie, "Excel conține coloana ascunsă"
                    col=linie.index(r.coloana)
                elif col is not None and col<len(linie) and r.filtru in map(str,linie):
                    assert isinstance(linie[col],(int,float,Decimal)), linie
                    sume.append(Decimal(str(linie[col])))
    finally:
        carte.close()
    return sume


def sume_pdf(fis,r,ascunsa):
    from pypdf import PdfReader
    sume=[]
    for pagina in PdfReader(fis).pages:
        antet=None
        for linie in pagina.extract_text(extraction_mode="layout").splitlines():
            campuri=list(re.finditer(r"\S(?:.*?\S)?(?=\s{2,}|$)",linie.rstrip()))
            texte=[c.group() for c in campuri]
            if r.coloana in texte:
                assert ascunsa not in texte, "PDF-ul conține coloana ascunsă"
                col=texte.index(r.coloana)
                antet=campuri
            elif antet is not None and r.filtru in texte:
                if len(campuri)==len(antet):
                    valoare=texte[col]
                else:
                    inceput=antet[col].start()
                    sfarsit=antet[col+1].start() if col+1<len(antet) else None
                    valoare=linie[inceput:sfarsit].strip()
                sume.append(bani_din_text(valoare))
    return sume


def verifica_exporturi(pg,zona,r,dosar,total,ascunsa):
    for eticheta,extensie,citeste in (("Excel","xlsx",sume_excel),("PDF","pdf",sume_pdf)):
        with pg.expect_download() as lot:
            zona.get_by_role("button",name=eticheta,exact=True).click()
        fis=dosar/("AC609_"+r.cheie+"."+extensie)
        lot.value.save_as(fis)
        sume=citeste(fis,r,ascunsa)
        assert sume==[total], (r.titlu,extensie,sume,total)




@pytest.mark.parametrize("raport",RAPOARTE_K62,ids=lambda r:r.cheie)
def test_AC609_raport_cifra_exporturi_si_documente(pagina,browser,srl,raport,tmp_path):
    pregateste_raport(srl["schema"],raport)
    total=sum(raport.valori,Decimal(0))
    zona=deschide_raport(pagina,srl,raport)
    ascunsa=aplica_raport(zona,raport)
    cel=celula_raport(zona,raport)
    expect(cel).to_be_visible()
    asteapta_suma(cel,total)
    dosar=Path(os.environ.get("E2E_CAPTURI",tmp_path))/"exporturi_AC609"
    dosar.mkdir(exist_ok=True,parents=True)
    verifica_exporturi(pagina,zona,raport,dosar,total,ascunsa)
    cel.click()
    detalii=window(pagina).get_by_role("table",name="Documente sursă")
    expect(detalii).to_be_visible()
    sume=[]
    for document,val in zip(raport.documente,raport.valori):
        rand=detalii.get_by_role("row").filter(has=pagina.get_by_text(document,exact=True))
        expect(rand).to_have_count(1)
        valoare=bani_din_text(rand.locator('[data-col="valoare"]').inner_text())
        assert valoare==val
        rand.get_by_text(document,exact=True).click()
        det=window(pagina).get_by_role("region",name="Document justificativ")
        expect(det).to_contain_text(document)
        valoare_document=f"{val:,.2f}".replace(","," ").replace(".",",")
        cifre=det.inner_text().replace("\xa0"," ").replace("\u202f"," ")
        pattern=re.escape(valoare_document).replace(r"\ ",r"[ .]?")
        assert re.search(r"(?<![\d,])"+pattern+r"(?![\d,])",cifre), (document,val,cifre)
        det.get_by_role("button",name="Înapoi",exact=True).click()
        sume.append(valoare)
    assert sum(sume)==total and detalii.get_by_role("row").filter(has=pagina.locator("td")).count()==2
    window(pagina).get_by_role("button",name="Înapoi la raport",exact=True).click()
    verifica_variante(pagina,browser,srl,raport,ascunsa)

@contextmanager
def acces_variante(srl):
    from uuid import uuid4
    from core import asistenti_api, tenant_provisioning
    from conftest import PREFIX_FIRMA, cui_cu_control, _scoate_firmele_e2e, sql
    from e2e_bloc_b import _cont_asistent, _scoate_cont
    from e2e_raportari_17_5_K1 import _cabinet
    membru=alt_cab=uid=t=None
    with contextmanager(firma_noua)() as vecina:
        try:
            membru=_cont_asistent(srl,"r5-k62")
            with db.get_conn() as cn:
                asistenti_api.atribuie_firma(cn,srl["cabinet_id"],membru["id"],vecina["tenant_id"])
            alt_cab,uid,email=_cabinet("K62 test "+uuid4().hex[:8],de_test=True)
            nume=PREFIX_FIRMA+" K62 extern "+uuid4().hex[:8]
            with db.get_conn() as cn:
                t=tenant_provisioning.provision_tenant(cn,nume,cui_cu_control(90000000+uuid4().int%9000000),
                    alt_cab,uid,(Path(__file__).resolve().parents[2]/"tenant_template.sql").read_text())
            yield membru["email"],vecina,email,{"nume":nume,"tenant_id":t["tenant_id"]}
        finally:
            if t:
                _scoate_firmele_e2e(t["tenant_id"])
            if uid:
                _scoate_cont(uid)
            if alt_cab:
                sql("DELETE FROM public.accounting_firms WHERE id=%s",(alt_cab,))
            if membru:
                _scoate_cont(membru["id"])


def salveaza_varianta(zona,nume,domeniu):
    zona.get_by_role("button",name="Salvează varianta",exact=True).click()
    zona.get_by_label("Nume variantă",exact=True).fill(nume)
    zona.get_by_label("Disponibilă pentru",exact=True).select_option(label=domeniu)
    zona.get_by_role("button",name="Confirmă salvarea",exact=True).click()
    lista=zona.get_by_label("Variantă",exact=True)
    expect(lista.locator("option").filter(has_text=nume)).to_have_count(1)


def citeste_variante(browser,user,firma_test,r,permise,interzise,coloana_ascunsa):
    with sesiune_izolata(browser,user,1366,768) as ctx, ctx.new_page() as pg:
        zona=deschide_raport(pg,firma_test,r)
        lista=zona.get_by_label("Variantă",exact=True)
        expect(lista).to_be_visible()
        expect(lista).to_be_enabled()
        for nume,inceput,suma in permise:
            lista.select_option(label=nume)
            expect(zona.get_by_label("De la",exact=True)).to_have_value(inceput)
            expect(zona.get_by_label("Până la",exact=True)).to_have_value("2026-11-30")
            expect(zona.get_by_label("Filtru",exact=True)).to_have_value(r.filtru)
            expect(zona.get_by_label("Grupare",exact=True).locator("option:checked")).to_have_text(r.grupare)
            expect(zona.get_by_role("table",name="Rezultatul raportului").get_by_role(
                "columnheader",name=coloana_ascunsa,exact=True)).to_have_count(0)
            if firma_test.get("martor_cifre"):
                asteapta_suma(celula_raport(zona,r),suma)
        for nume in interzise:
            assert nume not in [v.strip() for v in lista.locator("option").all_text_contents()]



def verifica_variante(pg,browser,srl,r,coloana_ascunsa):
    from uuid import uuid4
    sufix=uuid4().hex[:8]
    privat,comun="K62 firmă "+sufix,"K62 cabinet "+sufix
    zona=window(pg)
    salveaza_varianta(zona,privat,"Firma")
    zona.get_by_label("Până la",exact=True).fill("2026-11-30")
    # Modifică filtrul temporal și dovedește că fereastra a recalculat rezultatul.
    # Valoarea de intrare și stocul pot fi cumulative: păstrăm perioada și
    # demonstrăm domeniul variantei prin redeschidere de către alt utilizator.
    perioada_comuna = "2026-11-01" if r.cheie not in ("mf","parteneri","scadentar") else "2026-10-01"
    suma_comuna=r.valori[1] if perioada_comuna=="2026-11-01" else sum(r.valori)
    zona.get_by_label("De la",exact=True).fill(perioada_comuna)
    zona.get_by_role("button",name="Aplică",exact=True).click()
    asteapta_suma(celula_raport(zona,r),suma_comuna)
    salveaza_varianta(zona,comun,"Cabinetul")
    var_f=(privat,"2026-10-01",sum(r.valori))
    var_c=(comun,perioada_comuna,suma_comuna)
    with acces_variante(srl) as (membru,vecina,extern,straina):
        citeste_variante(browser,membru,dict(srl,martor_cifre=True),r,[var_f,var_c],[],coloana_ascunsa)
        citeste_variante(browser,membru,vecina,r,[var_c],[privat],coloana_ascunsa)
        # Martor pozitiv în cabinetul străin: propria variantă revine într-o sesiune nouă.
        proprie="K62 extern "+sufix
        with sesiune_izolata(browser,extern,1366,768) as ctx, ctx.new_page() as pg2:
            extern_zona=deschide_raport(pg2,straina,r)
            proprie_ascunsa=aplica_raport(extern_zona,r)
            salveaza_varianta(extern_zona,proprie,"Firma")
        citeste_variante(browser,extern,straina,r,[(proprie,"2026-10-01",0)],[privat,comun],proprie_ascunsa)

@pytest.mark.parametrize("articol", [False,True],ids=["firma-configurata","articol-din-stoc"])
def test_AC844_martor_emitere_si_contare(pagina,srl,articol):
    from e2e_bloc_b import _articol_cu_stoc, _asigura_serie, _client, _linie
    _asigura_serie(srl)
    if articol:
        aid=_articol_cu_stoc(srl,denumire="Marfă K62 din nomenclator")
        initial,cont="704","707"
    else:
        aid=None
        initial,cont="707","704"
    with db.get_conn(srl["schema"]) as cn, cn.cursor() as cur:
        cur.execute("UPDATE firma_profil SET cont_venit_implicit=%s WHERE id=1",(initial,))
    firm(pagina,srl["nume"],"facturi")
    zona=window(pagina)
    zona.locator("#fac-emite").click()
    _client(pagina)
    _linie(pagina,0,"Serviciu consultanță martor K62",2,100,articol_id=aid)
    zona.locator("#em-emite").click()
    if articol:
        expect(zona.locator("#em-poarta-nu")).to_be_visible(timeout=30000)
        with pagina.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/facturi/emite"),timeout=90000) as trimitere:
            zona.locator("#em-poarta-nu").click()
        assert trimitere.value.ok, trimitere.value.text()
    expect(zona.locator("#em-rezultat.em-bun")).to_contain_text("242,00",timeout=30000)
    ramas,emise=stare_facturare(srl["schema"])
    assert ramas==initial and len(emise)==1 and emise[0][1:]==(242,42)
    assert contul_notei(srl["schema"],emise[0][0])==[(cont,200)]


def test_AC906_avertizarea_este_pe_decupajul_ambiguu(pagina, srl):
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("L", (1240, 1754), 255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype("DejaVuSans.ttf", 23)
    for x, start, total in ((80, 80, 111), (80, 80 + 10 * 33 + 45, 222), (740, 1000, 333)):
        for i, line in enumerate(["FURNIZOR PROBA", "BON FISCAL", "17.12.2026", "FACTURA CLIENT",
                                  "BUCATA 1", "PRODUS ALFA", "BUCATA 2", "PRODUS BETA",
                                  "PLATA CU CARDUL", f"TOTAL {total},00 LEI"]):
            draw.text((x, start + i * 33), line, font=font, fill=0)
    out = BytesIO()
    img.save(out, format="PNG")
    firm(pagina, srl["nume"], "bonuri")
    w = window(pagina)
    with pagina.expect_file_chooser() as select:
        w.locator("#bc-adauga").click()
    select.value.set_files({"name":"doua-bonuri.png", "mimeType":"image/png", "buffer":out.getvalue()})
    expect(w.locator("#bc-pagini .bc-decupaj").first).to_be_visible()
    crops = w.locator("#bc-pagini .bc-decupaj")
    assert crops.count() == 3, w.locator("#bc-pagini").inner_text()
    assert all("verifică" not in crops.nth(i).inner_text().casefold() for i in (0,2))
    assert re.search(r"bonul 2.*verifică.*două bonuri", crops.nth(1).inner_text(), re.I | re.S)
    w.get_by_role("button", name="Pagina e un singur bon").click()
    expect(crops).to_have_count(1)
    assert "două bonuri" not in crops.first.inner_text().casefold()


@pytest.mark.parametrize("are_contract", [False, True], ids=["fara-contract","refuz-inlocuire"])
def test_AC907_fara_scrieri_la_preluare_si_refuz(pagina, srl, are_contract):
    nume = FIRMA_K62 if are_contract else srl["nume"]
    with db.get_conn() as cn, cn.cursor() as cur:
        cur.execute("SELECT schema_name FROM public.tenants WHERE nume=%s", (nume,))
        schema, = cur.fetchone()
    def salariati():
        with db.get_conn(schema) as cn, cn.cursor() as cur:
            cur.execute("SELECT to_jsonb(s) FROM salariati s ORDER BY id")
            angajati = cur.fetchall()
            cur.execute("SELECT to_jsonb(h) FROM salariu_istoric h ORDER BY salariat_id,valabil_din")
            return angajati, cur.fetchall()
    inainte = salariati()
    firm(pagina, nume, "salariati")
    w = window(pagina)
    w.locator("#sp-salariat-nou").click()
    if are_contract:
        w.locator("#sn-salariu_brut").fill("4500")
    ids = ("sn-salariu_brut", "sn-tip_norma", "sn-ore_zi", "sn-cor", "sn-cor-cauta")
    def valori():
        return [w.locator("#"+i).input_value() for i in ids]
    initial = valori()
    scrieri = []
    def observa(req):
        if req.method in {"POST","PUT","PATCH","DELETE"} and re.search(r"/salariati(?:/|$)|/salariu-istoric", urlsplit(req.url).path):
            scrieri.append((req.method, urlsplit(req.url).path))
    pagina.on("request", observa)
    w.locator("#sn-preia").click()
    mesaj = w.locator("#sn-preia-sursa")
    if are_contract:
        mesaj = pagina.locator("#caseta-atentie-activa")
        expect(mesaj).to_contain_text(re.compile("înlocuiești", re.I))
        mesaj.get_by_role("button", name=re.compile("Renunță|Anulează|^Nu$", re.I)).click()
    else:
        expect(mesaj).to_contain_text(re.compile("niciun|nu (?:există|are)", re.I))
    assert valori() == initial
    assert scrieri == [] and salariati() == inainte


def test_AC905_atribuire_concurenta_si_refuzuri(srl):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from contextlib import contextmanager
    from core import conturi_bancare, reconciliere_api
    from psycopg2.extras import Json
    schema, tid = srl["schema"], srl["tenant_id"]
    assert callable(getattr(reconciliere_api,"atribuie_fara_iban",None)), "Lipsește atribuirea extrasului fără IBAN"
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],))
        uid, = cur.fetchone()
        cont = conturi_bancare.salveaza(cn,schema,"RO65INGB0000000000000001","5121.01","ING")["id"]
        ids = []
        for zi, valuta in (("2026-11-05",False),("2026-10-05",False),("2026-11-07",True)):
            ref = f"R7 {zi}"
            nid = nota(cur,zi,ref,"401","5121",242,"banca")
            cur.execute("""INSERT INTO extras_linii(data,descriere,suma,tip,status,alocari,fisier_sursa,valuta)
                VALUES(%s,%s,242,'plata','contat',%s,'R7.csv',%s) RETURNING id""",(zi,ref,Json({"inregistrari_ids":[nid]}),valuta))
            ids.append(cur.fetchone()[0])
        cur.execute("INSERT INTO perioade_blocate(an,luna,blocat_de) VALUES(2026,10,%s)",(uid,))
    with contextmanager(firma_noua)() as alta:
        with db.get_conn(alta["schema"]) as cn, cn.cursor() as cur:
            cur.execute("SELECT setval(pg_get_serial_sequence('conturi_bancare','id'),905)")
            strain = conturi_bancare.salveaza(cn,alta["schema"],"RO38INGB0000000000000002","5121.02","ING")["id"]
        with db.get_conn(schema) as cn:
            resp = reconciliere_api.atribuie_fara_iban(cn,schema,tid,strain,[ids[0]],None,uid)
            assert "firmei" in resp.get("eroare","")
    with db.get_conn(schema) as cn:
        resp = reconciliere_api.atribuie_fara_iban(cn,schema,tid,cont,ids[1:],None,uid)
        assert resp["atribuite"] == []
        assert [r["linie_id"] for r in resp["refuzate"]] == ids[1:]
        assert "închisă" in resp["refuzate"][0]["motiv"] and "Moneda" in resp["refuzate"][1]["motiv"]
    bariera = Barrier(2)
    def atribuie_si_muta(_):
        with db.get_conn(schema) as cn:
            bariera.wait(timeout=15)
            a = reconciliere_api.atribuie_fara_iban(cn,schema,tid,cont,[ids[0]],None,uid)
            m = reconciliere_api.reatribuie_iban(cn,schema,tid,cont,[ids[0]],uid,confirma=True)
            return len(a["atribuite"]), len(m["scrise"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        rezultate = list(pool.map(atribuie_si_muta, range(2)))
    assert sorted(rezultate) == [(0,0),(1,2)]
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT cont_bancar_id FROM extras_linii WHERE id=ANY(%s) ORDER BY id",(ids,))
        assert cur.fetchall() == [(cont,), (None,), (None,)]
        cur.execute("""SELECT status,cont_credit,suma FROM inregistrari JOIN inregistrari_linii ON inregistrare_id=inregistrari.id
                    WHERE document_ref='R7 2026-11-05' ORDER BY suma,cont_credit""")
        assert cur.fetchall()==[("ciorna","5121",-242),("validata","5121",242),("ciorna","5121.01",242)]


def operator_sintetic():
    with db.get_conn() as cn, cn.cursor() as cur:
        cur.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],))
        return {"uid":cur.fetchone()[0], "rol":"admin_firma"}


@pytest.mark.parametrize("regim",["micro","profit"])
def test_AC842_ruta_blocarii_ciorna_si_validarea(pagina,srl,regim):
    from core import jurnal_api
    from core.uc_comun import controale_inchidere
    schema = srl["schema"]
    debit,credit = ("698","4418") if regim=="micro" else ("691","4411")
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        profil(cur,regim)
        cur.execute("UPDATE firma_profil SET capital_subscris=0 WHERE id=1")
        nota(cur,"2026-09-10","R7 venit","4111","704",10000)
        datorat = 100 if regim=="micro" else 1600
        proiect = nota(cur,"2026-09-30","R7 impozit",debit,credit,datorat)
        cur.execute("UPDATE inregistrari SET status='ciorna' WHERE id=%s",(proiect,))
    firm(pagina,srl["nume"],"inchidere")
    url=f"/tenants/{srl['tenant_id']}/perioade-blocate?an=2026&luna=9&confirmare=true"
    resp = pagina.evaluate("""async url => {const {api}=await import('/static/js/api.js');
        try {return await api.post(url,{});} catch(e){return e.detaliu || {mesaj:e.mesaj};} }""",url)
    if not isinstance(resp,dict):
        pytest.fail(f"Refuzul rutei nu conține motive: {resp}")
    relevant = [x for x in resp.get("blocaje",[]) if x.get("cod")=="IMPOZIT_NECONTABILIZAT"]
    assert len(relevant)==1,resp
    prop = relevant[0]["nota_propusa"]
    assert (prop["debit"],prop["credit"],Decimal(prop["suma"]),prop["data"]) == (debit,credit,datorat,"2026-09-30")
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT count(*) FROM perioade_blocate WHERE an=2026 AND luna=9")
        assert cur.fetchone()==(0,)
        assert jurnal_api.valideaza(cn,schema,proiect)["ok"]
        assert "IMPOZIT_NECONTABILIZAT" not in {b["cod"] for b in controale_inchidere(cn,schema,2026,9)["blocaje"]}


@pytest.mark.parametrize("cont", ["401","4111"])
def test_AC899_coincidenta_nu_identifica_tertul(srl,cont):
    from contextlib import contextmanager
    from core.documente_api import balanta_parteneri
    def insamantare(firma,nume,doar_locala):
        with db.get_conn(firma["schema"]) as cn, cn.cursor() as cur:
            cur.execute("""INSERT INTO facturi(id,numar,data_emitere,directie,total,tert_nume,tert_cui)
            OVERRIDING SYSTEM VALUE VALUES(899,'R7','2026-11-05',%s,87,%s,%s)""",("primita" if cont=="401" else "emisa",nume,"11111111" if doar_locala else "22222222"))
            d,c=("628","401") if cont=="401" else ("4111","704")
            legata = nota(cur,"2026-11-05","R7 factura",d,c,87)
            cur.execute("UPDATE inregistrari SET factura_id=899 WHERE id=%s",(legata,))
            if doar_locala:
                nota(cur,"2026-11-05","R7 fără referință",d,c,87)
    with contextmanager(firma_noua)() as alta:
        insamantare(alta,"Partener cabinet vecin",False)
        insamantare(srl,"Numai local",True)
        with db.get_conn(srl["schema"]) as cn, cn.cursor() as cur:
            r = balanta_parteneri(cn,srl["schema"],2026,11,cont)
            suma = "rul_c" if cont=="401" else "rul_d"
            assert [(x["partener_nume"],x[suma]) for x in r if not x["neidentificat"]]==[("Numai local",87)],r
            assert [x[suma] for x in r if x["neidentificat"]]==[87]
            cur.execute("SELECT partener_cui,partener_nume FROM inregistrari_linii ORDER BY id")
            assert all(not cui and not nume for cui,nume in cur.fetchall())


@pytest.mark.parametrize("implicit", [None,"704"],ids=["gol","ales-704"])
@pytest.mark.parametrize("cale", ["xml","woocommerce-servicii","woocommerce-marfa","chitanta","raport-z"])
def test_AC844_cai_automate_fara_intrebarea_din_ecran(srl,implicit,cale):
    from e2e_bloc_b import _asigura_serie
    from core import facturi_api, efactura_import, uc_tenants, woocommerce
    from core.test_lot12_c160_c162_tara_axa import _xml
    from types import SimpleNamespace
    _asigura_serie(srl)
    schema, tid, ctx = srl["schema"],srl["tenant_id"],operator_sintetic()
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        profil(cur,"profit")
        cur.execute("""UPDATE firma_profil SET cont_venit_implicit=%s, activitate_exceptata_amef=true,
                       serie_chitanta='R7',metoda_stoc='global_valoric',platitor_tva=false WHERE id=1 RETURNING cui""",(implicit,))
        cui, = cur.fetchone()
    if cale=="chitanta":
        c = SimpleNamespace(suma=121,data="2026-10-10",factura_id=None,cota_tva=21,client_nume="R7",reprezentand="vânzare")
        r = uc_tenants.chitanta_emite(tid,c,ctx)
        assert r["ok"] and r["numar"]==1
        with db.get_conn(schema) as cn, cn.cursor() as cur:
            cur.execute("""SELECT l.cont_credit,l.suma FROM chitante c JOIN inregistrari_linii l
                        ON c.inregistrare_id=l.inregistrare_id WHERE c.id=%s ORDER BY l.suma DESC""",(r["chitanta_id"],))
            assert cur.fetchall()==[(implicit or "707",100),("4427",21)]
    elif cale=="raport-z":
        rz=SimpleNamespace(data="2026-10-10",nui="K62",nr_raport="1",nr_bonuri=1,total_11=0,total_21=121,numerar=121,card=0)
        r=uc_tenants.horeca_raport_z(tid,rz,ctx)
        with db.get_conn(schema) as cn, cn.cursor() as cur:
            cur.execute("SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id=%s ORDER BY suma DESC",(r["nota_id"],))
            assert cur.fetchall()==[("5311","707",121),("707","4427",21)]
    elif cale=="xml":
        xml=_xml("R7", [("Poziție liberă","E",0,100)],tara="RO",cod_client="RO14399840",
                 data="2026-10-10",furnizor="RO"+cui.removeprefix("RO"),client_nume="R7 SRL")
        f=efactura_import.parseaza_xml(xml.encode(),cui)
        with db.get_conn(schema) as cn, cn.cursor() as cur:
            fid, nou = uc_tenants._factura_importata(cur,schema,f)
            assert nou and f["directie"]=="emisa"
        uc_tenants.factura_recunoaste(tid,fid,ctx)
        assert contul_notei(schema,fid)==[(implicit or "707",100)]
    else:
        comanda={"id":844,"date_created":"2026-10-10","currency":"RON","total":"100",
                 "billing":{"first_name":"Test","last_name":"Woo"},
                 "line_items":[{"quantity":1,"total":"100","total_tax":"0","name":("Servicii de consultanță IT" if cale=="woocommerce-servicii" else "Marfă pentru revânzare")}]}
        with db.get_conn(schema) as cn:
            rezultat=woocommerce._importa(cn,schema,[comanda],facturi_api,[],0)
        assert len(rezultat["importate"])==1 and not rezultat["refuzate"],rezultat
        fid=rezultat["importate"][0]["factura_id"]
        assert contul_notei(schema,fid)==[("704" if cale=="woocommerce-servicii" else "707",100)]
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT cont_venit_implicit FROM firma_profil WHERE id=1")
        assert cur.fetchone()==(implicit,)


def test_AC886_confirmarea_singura_in_registru(pagina,srl):
    from core import ajustari_fiscale, jurnal_api
    schema = srl["schema"]
    ref = "Plata POS card titular Titular K62 R7"
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        profil(cur,"profit")
        cur.execute("UPDATE firma_profil SET luna_preluare='2026-01-01' WHERE id=1")
        nota(cur,"2026-11-02","R7 altă cheltuială pe 6588","6588","401",95)
        combustibil = nota(cur,"2026-11-03","R7 combustibil","6022","401",2315)
        ajustari_fiscale.adauga(cur,schema,2026,4,"P33",Decimal("1157.50"),
                                 "Combustibil mixt","R7 combustibil",inregistrare_id=combustibil)
        extras(cur,ref,65,"542")
    def ajustari():
        from core.registru_evidenta_fiscala import registru_profit_perioada
        with db.get_conn(schema) as cn:
            reg=registru_profit_perioada(cn,schema,2026,"trimestru",4)
            return sorted(Decimal(a["suma"]) for a in reg["corp"]["ajustari"] if a["rand"]=="P33")
    firm(pagina,srl["nume"],"banca")
    w=window(pagina)
    rand=w.locator("tbody[data-linie-id]").filter(has_text=ref)
    rand.locator(".tn-deschide").click()
    assert rand.get_by_role("button",name="Fără document justificativ").count()==1, rand.inner_text()
    rand.get_by_role("button",name="Fără document justificativ").click()
    assert ajustari()==[Decimal("1157.50")]
    motiv="Titularul confirmă că bonul lipsește."
    rand.get_by_label("Motivul").fill(motiv)
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/corecteaza" in r.url) as cerere:
        rand.get_by_role("button",name="Confirmă cheltuiala nedeductibilă").click()
    assert cerere.value.ok
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT alocari FROM extras_linii WHERE descriere=%s",(ref,))
        legatura=cur.fetchone()[0]["fara_document"]
        nota_noua=legatura["nota"]
        assert legatura["motiv"]==motiv and Decimal(legatura["suma"])==65
        cur.execute("""SELECT status,cont_debit,cont_credit,suma,partener_nume FROM inregistrari JOIN inregistrari_linii
                    ON inregistrari.id=inregistrare_id WHERE inregistrare_id=%s""",(nota_noua,))
        assert cur.fetchall()==[("ciorna","6588","542",65,"Titular K62")]
    assert ajustari()==[Decimal("1157.50")]
    with db.get_conn(schema) as cn:
        assert jurnal_api.valideaza(cn,schema,nota_noua)["ok"]
    assert ajustari()==[65,Decimal("1157.50")]
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT count(*) FROM inregistrari_linii WHERE cont_debit='4426' OR cont_credit='4426'")
        assert cur.fetchone()==(0,)
    firm(pagina,srl["nume"],"regfiscal")
    w=window(pagina)
    w.locator("#rf-an").fill("2026")
    w.locator("#rf-an").press("Tab")
    periode=w.get_by_role("combobox",name=re.compile("perioad",re.I))
    expect(periode).to_be_visible(timeout=20000)
    periode.select_option(value="t4")
    expect(periode).to_have_value("t4")
    interval=w.locator("#rf-perioada-text")
    expect(interval).to_contain_text("T4/2026")
    expect(w).to_contain_text("65,00")
    expect(w).to_contain_text("1.157,50")
    assert ajustari()==[65,Decimal("1157.50")]


@pytest.mark.parametrize("document",["bon","factura"])
def test_AC886_avans_cu_document_justificativ(pagina,srl,document):
    from types import SimpleNamespace
    from core import uc_tenants, facturi_api, contare_facturi, jurnal_api
    schema, ctx = srl["schema"],operator_sintetic()
    ref = "R7 plata POS justificata"
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        profil(cur,"profit")
        extras(cur,ref,65,"542")
        cur.execute("SELECT id FROM extras_linii WHERE descriere=%s",(ref,))
        linie,=cur.fetchone()
        if document=="bon":
            cur.execute("INSERT INTO bonuri(comerciant,data,total,status,tip) VALUES('R7','2026-11-05',65,'de_verificat','bon') RETURNING id")
            bid,=cur.fetchone()
    if document=="bon":
        firm(pagina,srl["nume"],"bonuri")
        chemin=f"/tenants/{srl['tenant_id']}/bonuri/{bid}/aproba"
        rez=pagina.evaluate("""async ([url,body]) => (await import('/static/js/api.js')).api.post(url,body)""",
             [chemin,{"tva":0,"total":65,"data":"2026-11-05","comerciant":"R7","linii":[{"cont":"628","valoare":65}],
                      "extras_linie_id":linie}])
        assert rez["ok"] and rez["tva_dedus"]==0
        jid=rez["nota_id"]
    else:
        with db.get_conn(schema) as cn:
            f=facturi_api.creeaza_factura(cn,"R7-JUST", "2026-11-05","primita",
                 [{"descriere":"Serviciu","cantitate":1,"pret_unitar":65,"cota_tva":0}],tert_nume="R7 SRL",tert_cui="14399840")
            with contare_facturi.cursor_dict(cn) as cur:
                contare_facturi.contabilizeaza(cur,schema,f["factura_id"],automat=False,cont_cheltuiala="628")
            with cn.cursor() as cur:
                cur.execute("SELECT id FROM inregistrari WHERE factura_id=%s",(f["factura_id"],))
                factura_nota=cur.fetchone()[0]
            assert jurnal_api.valideaza(cn,schema,factura_nota)["ok"]
            rez=jurnal_api.creeaza(cn,schema,"Decont POS după factura R7-JUST","2026-11-05",
                            [{"debit":"401","credit":"542","suma":65,"partener_nume":"R7 SRL","partener_cui":"14399840"}],"R7-JUST")
            jid=rez["id"]
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id=%s",(jid,))
        assert cur.fetchall()==[("628" if document=="bon" else "401","542",65)]
        cur.execute("SELECT status FROM inregistrari WHERE id=%s",(jid,))
        if cur.fetchone()[0]=="ciorna":
            validare=jurnal_api.valideaza(cn,schema,jid)
            assert validare.get("ok"),validare
        cur.execute("SELECT sum(CASE WHEN cont_debit='542' THEN suma ELSE -suma END) FROM inregistrari_linii WHERE '542' IN(cont_debit,cont_credit)")
        assert cur.fetchone()==(0,)
        cur.execute("SELECT count(*) FROM ajustari_fiscale WHERE rand='P33'")
        assert cur.fetchone()==(0,)


def test_AC886_justificativ_ulterior_corectia_este_urmarita(pagina,srl):
    from core import reconciliere_api, jurnal_api, facturi_api, contare_facturi, ajustari_fiscale, repo_ajustari_fiscale
    schema, ctx=srl["schema"],operator_sintetic()
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        profil(cur,"profit")
        extras(cur,"R7 avans de justificat",65,"542")
        cur.execute("SELECT id FROM extras_linii WHERE descriere='R7 avans de justificat'")
        linie,=cur.fetchone()
        clarifica=getattr(reconciliere_api,"fara_document",None)
        assert callable(clarifica), "Lipsește clarificarea plății din extras"
        initial=clarifica(cn,schema,srl["tenant_id"],linie,ctx["uid"],"Nu s-a predat documentul")
        nid,=initial["inregistrari"]
        assert jurnal_api.valideaza(cn,schema,nid)["ok"]
        factura=facturi_api.creeaza_factura(cn,"R7-ULTERIOR","2026-11-05","primita",
            [{"descriere":"Serviciu","cantitate":1,"pret_unitar":65,"cota_tva":0}],tert_nume="R7 SRL",tert_cui="14399840")
        with contare_facturi.cursor_dict(cn) as cd:
            contare_facturi.contabilizeaza(cd,schema,factura["factura_id"],automat=False,cont_cheltuiala="628")
        cur.execute("SELECT id FROM inregistrari WHERE factura_id=%s",(factura["factura_id"],))
        assert jurnal_api.valideaza(cn,schema,cur.fetchone()[0])["ok"]
    firm(pagina,srl["nume"],"banca")
    zona=window(pagina)
    rand=zona.locator("tbody[data-linie-id]").filter(has_text="R7 avans de justificat")
    rand.locator(".tn-deschide").click()
    expect(rand).to_contain_text("65,00")
    corectie=rand.get_by_role("button",name=re.compile("document justificativ adus ulterior",re.I))
    assert corectie.count()==1 and corectie.is_visible(),rand.inner_text()
    corectie.click()
    lista=zona.get_by_role("combobox",name="Document justificativ")
    lista.select_option(label=lista.locator("option").filter(has_text="R7-ULTERIOR").inner_text())
    motiv="Factura R7-ULTERIOR justifică avansul de 65 lei"
    zona.get_by_label("Motivul corecției").fill(motiv)
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/banca/reconciliere/" in r.url) as efect:
        zona.get_by_role("button",name="Confirmă corecția documentată").click()
    assert efect.value.ok,efect.value.text()
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT alocari FROM extras_linii WHERE id=%s",(linie,))
        legatura=cur.fetchone()[0]["corectie_justificata"]
        assert (legatura["original_id"],legatura["factura_id"],legatura["motiv"])==(nid,factura["factura_id"],motiv)
        sid, decont=legatura["storno_id"],legatura["decont_id"]
        def p33_net():
            randuri = ajustari_fiscale.lista(cur,schema,2026)
            lista = sum(Decimal(a["suma"]) for a in randuri if a["rand"] == "P33" and a["in_calcul"])
            cumulat = dict(repo_ajustari_fiscale.cumulat(cur, schema, 2026, 4))
            return lista, cumulat.get("P33", Decimal("0"))

        cur.execute("SELECT id,status FROM inregistrari WHERE id=ANY(%s)",([sid,decont],))
        assert dict(cur.fetchall()) == {sid:"ciorna", decont:"ciorna"}
        assert p33_net() == (Decimal("65"), Decimal("65")), "Ciorna de storno a scos prematur 65 lei din P33"
        assert jurnal_api.valideaza(cn,schema,sid)["ok"]
        assert p33_net() == (0, 0), "Stornarea validată trebuie să neutralizeze exact cei 65 lei"
        jurnal_api.valideaza(cn,schema,sid)
        assert p33_net() == (0, 0), "Reluarea validării a aplicat corecția P33 a doua oară"
        assert jurnal_api.valideaza(cn,schema,decont)["ok"]
        cur.execute("SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id=ANY(%s) ORDER BY suma",([sid,decont],))
        assert cur.fetchall()==[("6588","542",-65),("401","542",65)]
        cur.execute("SELECT status FROM inregistrari WHERE id=%s",(nid,))
        assert cur.fetchone()==("validata",)
        cur.execute("SELECT sum(CASE WHEN cont_debit='542' THEN suma ELSE -suma END) FROM inregistrari_linii WHERE '542' IN(cont_debit,cont_credit)")
        assert cur.fetchone()==(0,)
        assert sum(Decimal(a["suma"]) for a in ajustari_fiscale.lista(cur,schema,2026) if a["rand"]=="P33" and a["in_calcul"])==0


@pytest.mark.parametrize("din_avans",[False,True],ids=["numerar","din-extras"])
def test_AC886_contabilul_alege_plata_bonului(pagina,srl,din_avans):
    from psycopg2.extras import Json
    schema=srl["schema"]
    ref="R7 avans bon titular"
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        profil(cur,"profit")
        nota(cur,"2026-11-01","Sold de casă sintetic","5311","4551",200)
        extras(cur,ref,65,"542")
        cur.execute("""INSERT INTO bonuri(comerciant,data,total,status,tip,articole)
            VALUES('R7 Bon martor','2026-11-05',65,'de_verificat','bon',%s) RETURNING id""",
            (Json([{"denumire":"Serviciu","valoare":65,"cont":"628"}]),))
        bid,=cur.fetchone()
    firm(pagina,srl["nume"],"bonuri")
    w=window(pagina)
    w.locator("button[data-doc]").filter(has_text="R7 Bon martor").click()
    expect(w.locator("#d-certifica")).to_be_visible()
    if din_avans:
        plati=w.get_by_role("combobox",name="Plata din extras")
        assert plati.count()==1 and plati.is_visible(),w.inner_text()
        plati.select_option(label=plati.locator("option").filter(has_text=ref).inner_text())
    w.locator("#d-cont-0").fill("628")
    with pagina.expect_response(lambda resp: resp.request.method=="POST" and resp.url.endswith(f"/bonuri/{bid}/aproba")) as salvare:
        w.locator("#d-certifica").click()
    assert salvare.value.ok,salvare.value.text()
    with db.get_conn(schema) as cn,cn.cursor() as cur:
        cur.execute("""SELECT l.cont_debit,l.cont_credit,l.suma FROM bonuri b JOIN inregistrari_linii l
                    ON l.inregistrare_id=b.inregistrare_id WHERE b.id=%s""",(bid,))
        assert cur.fetchall()==[("628","542" if din_avans else "5311",65)]
