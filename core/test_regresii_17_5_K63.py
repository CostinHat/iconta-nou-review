"""Contracte K62. Date sintetice, tranzacții anulate și citirea pixelilor din decupaje."""
import io
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from PIL import Image, ImageDraw, ImageFont


def imagine_bonuri(coloane, randuri, contur):
    font = ImageFont.truetype("DejaVuSans.ttf", 23)
    image = Image.new("L", (1240, 1754), 255)
    draw = ImageDraw.Draw(image)
    for row in range(randuri):
        for col in range(coloane):
            x, y = 70 + col * 580, 60 + row * 465
            nr = row * coloane + col + 1
            if contur:
                draw.rectangle((x, y, x + 440, y + 400), outline=215, width=5)
            lines = ["FURNIZOR TEST SRL", f"BON FISCAL {nr:02}", "17.12.2026", "ARTICOL TEST",
                     "BUCATA 1", "ARTICOL ALFA", "BUCATA 2", "ARTICOL BETA", "BUCATA 3",
                     "PLATA CU CARDUL", "SUMA ACHITATA", "MULTUMIM", f"TOTAL {nr*111},00 LEI"]
            for index, line in enumerate(lines):
                draw.text((x+15, y+10+index*33), line, font=font, fill=0)
    return image, font


def citeste_totaluri(crop, font):
    # Recunoaștere independentă, cu vocabularul închis al fixturii: compară pixelii
    # rândurilor efectiv decupate cu textul monetar randat, fără coordonate de bon.
    def cerne(im):
        return im.point(lambda px: 255 if px < 128 else 0)
    def cheie(im):
        im = im.crop(im.getbbox())
        return im.size, im.tobytes()
    index = {}
    for valoare in (111, 222, 333, 444, 555, 666):
        et = Image.new("L",(420,50),255)
        ImageDraw.Draw(et).text((4,4),f"TOTAL {valoare},00 LEI",font=font,fill=0)
        index[cheie(cerne(et))] = valoare
    mask = cerne(crop)
    y0 = None
    rez = []
    for y, prezent in enumerate(list(mask.getprojection()[1])+[0]):
        if prezent and y0 is None:
            y0 = y
        elif not prezent and y0 is not None:
            valoare = index.get(cheie(mask.crop((0,y0,mask.width,y))))
            if valoare is not None:
                rez.append(valoare)
            y0 = None
    return rez


@pytest.mark.parametrize("cols,rows,contur",[(2,2,False),(1,3,False),(2,2,True),(1,3,True),(1,1,False),(2,3,False)],
                         ids=["patru","trei_vertical","patru_cu_contur","trei_cu_contur","unul","sase"])
def test_AC906_un_total_pe_fiecare_decupaj(cols, rows, contur):
    from core.bonuri_pagini import separa
    im, font = imagine_bonuri(cols,rows,contur)
    fis = io.BytesIO()
    im.save(fis,format="PNG")
    sume = [citeste_totaluri(im.crop(box),font) for box in separa(fis.getvalue())]
    assert len(sume) == cols*rows, sume
    assert all(len(valori)==1 for valori in sume), sume
    assert sorted(s[0] for s in sume)==[111*(i+1) for i in range(cols*rows)]


@pytest.fixture
def firma():
    from core import db, tenant_provisioning
    from core.mediu_test import verifica
    import os
    verifica(os.environ)
    schema = "test_k62_"+uuid4().hex[:16]
    template = (Path(tenant_provisioning.__file__).resolve().parents[1]/"tenant_template.sql").read_text()
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(tenant_provisioning.parametrizeaza_template(template,schema))
                cur.execute(f"SET LOCAL search_path TO {schema}, public")
                cur.execute("""INSERT INTO firma_profil(id,nume,cui,tip_firma,regim_fiscal,platitor_tva)
                               VALUES (1,'Proba K62 SRL','403007072','srl','micro',false)""")
            yield conn,schema
        finally:
            conn.rollback()


@pytest.mark.parametrize("suma,asteptat",[("500.00","500,00 lei"),("1234.50","1.234,50 lei")],
                         ids=["sute","mii"])
def test_AC908_refuzul_cu_suma_romaneasca(monkeypatch,suma,asteptat):
    from core import reconciliere_api as banca, contare_facturi
    conn = MagicMock()
    cur = conn.cursor.return_value.__enter__.return_value
    cur.fetchone.return_value = dict(data=date(2026,11,12),id=4,status='validata')
    cur.fetchall.return_value = [dict(cont_debit='401',cont_credit='5121',suma=Decimal(suma),partener_cui='100',partener_nume='Test')]
    monkeypatch.setattr(banca,'_linie_cu_cont',lambda *a,**kw:dict(status='contat',alocari={'inregistrari_ids':[4]},cont_bancar='5121',valuta='RON'))
    monkeypatch.setattr(contare_facturi,'luna_blocata',lambda *a,**kw:False)
    monkeypatch.setattr(banca,'nota_aleasa',lambda *a,**kw:(dict(debit='542',credit='5121'),None))
    monkeypatch.setattr(banca,'_reclasificare_manuala',lambda *a,**kw:'TEST 5')
    mesaj=banca.corecteaza(conn,'martor',1,2,1,cont='542')['eroare']
    assert asteptat in mesaj and suma+" lei" not in mesaj, mesaj


@pytest.mark.parametrize("directie,cont", [("primita", "401"), ("emisa", "4111")], ids=["furnizor", "client"])
def test_AC899_identitatea_pe_toate_liniile_de_tert(firma, directie, cont):
    from core import contare_facturi, facturi_api
    conn, schema = firma
    with conn.cursor() as cur:
        cur.execute("""UPDATE firma_profil SET tip_firma='srl', regim_fiscal='profit', forma_juridica='SRL',
                    platitor_tva=true, capital_subscris=200, adresa='Strada Probe', oras='Bucuresti',
                    judet='B', caen='6201', email='p@example.test', telefon='0722000000',
                    declarant_nume='Proba', declarant_prenume='Test', declarant_functie='Administrator' WHERE id=1""")
    linii = [{"descriere": "Serviciu", "cantitate": 1, "pret_unitar": 1000, "cota_tva": 21, "cont_venit": "704"}]
    factura = facturi_api.creeaza_factura(conn, "K62-701", "2026-11-05", directie, linii,
                                         tert_nume="Partener K62 SRL", tert_cui="RO14399840")
    if directie == "primita":
        with contare_facturi.cursor_dict(conn) as cur:
            contare_facturi.contabilizeaza(cur, schema, factura["factura_id"], automat=False, cont_cheltuiala="628")
    with conn.cursor() as cur:
        cur.execute("""SELECT l.partener_cui,l.partener_nume,l.suma FROM inregistrari_linii l
                    JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.factura_id=%s AND i.sursa='facturi'
                    AND (l.cont_debit=%s OR l.cont_credit=%s) ORDER BY l.suma""", (factura["factura_id"], cont, cont))
        tert = cur.fetchall()
    assert [r[2] for r in tert] == [210, 1000], tert
    assert all(str(cui or "").removeprefix("RO") == "14399840" and nume == "Partener K62 SRL" for cui, nume, _ in tert), tert


def test_AC844_firma_noua_fara_alegere_tacita(firma):
    from core.firma_profil_api import citeste_date
    conn,_ = firma
    with conn.cursor() as cur:
        cur.execute("SELECT cont_venit_implicit FROM firma_profil WHERE id=1")
        valoare, = cur.fetchone()
    assert not str(valoare or "").strip(), valoare
    assert not str(citeste_date(conn)["profil"].get("cont_venit_implicit") or "").strip()


@pytest.mark.parametrize("luna,inscris,rest",[(9,0,100),(9,40,60),(9,100,0),(8,0,0)],
                         ids=["lipsa","partial","concordant","intermediar"])
def test_AC842_micro_blocaj_pe_diferenta(firma,monkeypatch,luna,inscris,rest):
    from core import d100, uc_comun
    conn,schema = firma
    monkeypatch.setattr(d100,"obligatii_perioada",lambda *a,**kw:([dict(cod_oblig="121",suma_dat=100)],{}))
    if inscris:
        with conn.cursor() as cur:
            cur.execute("""INSERT INTO inregistrari(data,status,sursa,descriere,document_ref)
                           VALUES('2026-09-30','validata','manual','Impozit micro','D100 T3') RETURNING id""")
            cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,'698','4418',%s)",
                        (cur.fetchone()[0],inscris))
    controale = uc_comun.controale_inchidere(conn,schema,2026,luna)
    blocaje = [b for b in controale["blocaje"] if b["cod"]=="IMPOZIT_NECONTABILIZAT"]
    assert len(blocaje)==int(bool(rest)), controale
    if rest:
        nota = blocaje[0]["nota_propusa"]
        assert (nota["debit"],nota["credit"],Decimal(nota["suma"]))==("698","4418",rest)


def test_AC886_plata_ramane_avans_inainte_de_clarificare():
    from core.banca import regula_cont
    r = regula_cont(dict(sens="debit",suma=65,descriere="Plata POS card titular POPESCU ION"))
    assert (r["nota"]["debit"],r["nota"]["credit"],r["nota"]["suma"],r["nota"]["titular"])==("542","5121",65,"Popescu Ion")


def test_AC886_registrul_admite_trimestrul():
    from core.registru_evidenta_fiscala import poate_totaliza
    da,motiv = poate_totaliza("trimestru")
    assert da, motiv


# Aceeași fixtură tranzacțională ca la stornarea K60, într-o schemă sintetică proprie.
from core.test_regresii_17_5_K60 import caz


@pytest.mark.parametrize("stare", ["activa", "storno-ciorna", "storno-validat"])
def test_AC908_corectia_asteapta_stornarea_validata(caz, stare):
    from core import jurnal_api, reconciliere_api
    from core.test_regresii_17_5_K60 import extras, manuala, storno, IBAN_B, PARTENER, scrieri
    linie, _ = extras(caz, -500, IBAN_B, "R7 extras", "401")
    initiala = manuala(caz, "542", "401", 500, "R7 reclasificare")
    if stare != "activa":
        inversa = storno(caz, initiala)["storno_id"]
        if stare == "storno-validat":
            assert jurnal_api.valideaza(caz.db, caz.s, inversa)["ok"]
    inainte = scrieri(caz)
    r = reconciliere_api.corecteaza(caz.db,caz.s,caz.t,linie,caz.user,cont="542",partener=PARTENER)
    if stare == "storno-validat":
        assert r.get("inregistrari") and r["nota"].split("=")[0].strip()=="542", r
        with caz.db.cursor() as cur:
            cur.execute("SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id=ANY(%s)",(r["inregistrari"],))
            assert cur.fetchall()==[("542","5121",500)]
    else:
        assert r.get("eroare","").count("500,00 lei")==1, r
        assert scrieri(caz)==inainte


@pytest.mark.parametrize("cu_rulaje", [False, True], ids=["refuz-fara-rulaje","an-complet"])
def test_AC886_anul_din_registru_si_xml_D101(caz, cu_rulaje):
    from core import d101, registru_evidenta_fiscala as reg
    from core.common import Perioada
    from core.erori import RefuzGenerare
    import xml.etree.ElementTree as ET
    with caz.db.cursor() as cur:
        cur.execute("""UPDATE firma_profil SET regim_fiscal='profit', forma_juridica='SRL', data_infiintare='2025-01-01',
          capital_subscris=200, adresa='Strada Probe', oras='Bucuresti', judet='B', caen='6201', email='a@example.test',
          telefon='0722000000', declarant_nume='Proba', declarant_prenume='Test', declarant_functie='Administrator',
          luna_preluare='2026-06-30' WHERE id=1""")
        if cu_rulaje:
            for cont,d,c in [("4111",750,0),("704",0,750)]:
                cur.execute("""INSERT INTO solduri_initiale(cont,data_referinta,sold_debitor,sold_creditor,rulaj_an_debit,rulaj_an_credit)
                      VALUES(%s,'2026-05-31',%s,%s,%s,%s)""",(cont,d,c,d,c))
        cur.execute("INSERT INTO inregistrari(data,status,sursa,document_ref) VALUES('2026-09-10','validata','manual','R7') RETURNING id")
        cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,'4111','704',10000)",(cur.fetchone()[0],))
    if not cu_rulaje:
        with pytest.raises(RefuzGenerare) as refuz:
            d101.genereaza(caz.db,caz.s,Perioada(2026))
        assert "D101" in str(refuz.value) and "rulaj" in str(refuz.value).casefold()
        return
    xml, _ = d101.genereaza(caz.db,caz.s,Perioada(2026))
    doc = ET.fromstring(xml)
    sume = [int(e.attrib["P1"]) for e in doc.iter() if "P1" in e.attrib]
    assert sume==[10750], ET.tostring(doc,encoding="unicode")[:1300]
    an = reg.registru_profit(caz.db,caz.s,2026)
    randuri = [r for s in an["corp"]["sectiuni"] for r in s["randuri"]]
    assert [r["valoare"] for r in randuri if r["camp"]=="P1"] == sume
    assert "incomplet" not in an and an["corp"]["totalizare"]=="an"
    campuri_xml = {k:int(v) for el in doc.iter() for k,v in el.attrib.items() if k.startswith("P") and v.lstrip("-").isdigit()}
    for sectiune in an["corp"]["sectiuni"]:
        valori = [campuri_xml.get(r["camp"],0) for r in sectiune["randuri"]]
        assert [r["valoare"] for r in sectiune["randuri"]]==valori,sectiune["cod"]
        assert sectiune["total"]==sum(valori),sectiune["cod"]
