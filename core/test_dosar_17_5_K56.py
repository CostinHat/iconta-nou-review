"""Martori contabili K56. Execuție în repo, sub profilul nativ de test."""
from datetime import date
from decimal import Decimal
from xml.etree import ElementTree as ET

import pytest

from core import d300, d406, facturi_api, mediu_test, repo_facturi, stocuri_cv_api
from core.common import Perioada
from core.test_a1_valuta_pana_in_declaratie import SCH, firma  # fixture cu rollback și firmă separată


@pytest.mark.parametrize("net,lei,text", [("5348.49","5348","5.348"),("5348.50","5349","5.349")])
def test_ac807_mesaj_si_xml(net,lei,text):
    profil = dict(cui="14399840", nume="Martor K56", tip_decont="L", pro_rata=100, caen="4711")
    f = dict(directie="primita", tert_tara="DE", linii=[(1,Decimal(net),0)])
    res = d300.calcul_d300(profil, Perioada(2026,luna=11), [f])
    root = ET.fromstring(d300.build_xml(res))
    assert root.get("R5_1") == root.get("R18_1") == lei
    assert root.get("R5_2") == root.get("R18_2") == "1123"
    assert any(f"bază {text} lei" in s and "1.123 lei" in s for s in res.avertismente), res.avertismente


def achizitie(firma, numar, linii, moneda="RON", curs="1"):
    mediu_test.verifica()
    conn = firma["conn"]
    with conn.cursor() as cur:
        cur.execute("SELECT current_database(),current_user,host(inet_server_addr())")
        db, user, host = cur.fetchone()
        if (db,user) != ("iconta_test","iconta_test_user") or host not in ("127.0.0.1","::1"):
            raise RuntimeError("Identitatea bazei de test diferă")
        cur.execute('SET LOCAL search_path TO "' + SCH + '", public')
        cur.execute("UPDATE firma_profil SET metoda_stoc='cantitativ_valoric' WHERE id=1")
    r = facturi_api.creeaza_factura(conn,numar,"2026-11-18","primita",linii,
        tert_nume="Furnizor sintetic", tert_cui="DE136695976", tert_tara="DE", tert_oras="Berlin",
        moneda=moneda, curs=Decimal(curs), data_curs="2026-11-17", curs_sursa="manual",
        status="importata")
    with conn.cursor() as cur:
        repo_facturi.actualizeaza_conturi_linii(cur,SCH,r["factura_id"],[l["cont_cheltuiala"] for l in linii])
    return conn,r["factura_id"]


def linie(nume,cant,pret,cont):
    return dict(descriere=nume, cantitate=cant, um="buc", pret_unitar=pret, cota_tva=0, cont_cheltuiala=cont)


@pytest.mark.parametrize("cant,pret,moneda,curs,total",[
    (1,1000,"EUR","5.3485","5348.50"), (10,100,"EUR","5.3485","5348.50"), (10,100,"RON","1","1000.00")])
def test_ac805_unitate_curs_si_reintrare(firma,cant,pret,moneda,curs,total):
    conn,fid=achizitie(firma,"K56-STOC",[linie("Articol martor",cant,pret,"371")],moneda,curs)
    for _ in range(2):
        stocuri_cv_api.intrare_din_factura(conn,SCH,fid,"371",date(2026,11,18))
    with conn.cursor() as cur:
        cur.execute("SELECT cantitate,pret_unitar,valoare FROM miscari_stoc WHERE factura_id=%s",(fid,))
        assert cur.fetchall() == [(Decimal(cant),Decimal(total)/cant,Decimal(total))]


def test_ac806_doua_conturi_pe_factura(firma):
    linii=[linie("Consultanta K56",1,1000,"628"),linie("Combustibil K56",1,700,"6022")]
    conn,fid=achizitie(firma,"K56-CONTURI",linii)
    with conn.cursor() as cur:
        cur.execute("SELECT descriere,cont_cheltuiala FROM factura_linii WHERE factura_id=%s ORDER BY id",(fid,))
        sursa=cur.fetchall()
    assert sursa == [("Consultanta K56","628"),("Combustibil K56","6022")]
    cumparari = d406.pull(conn,SCH,2026,11)[6]
    documente=[f for f in cumparari if any(l.descriere=="Consultanta K56" for l in f.linii)]
    assert len(documente)==1, "Factura de cumpărare lipsește sau este duplicată"
    assert [(l.descriere,l.cont) for l in documente[0].linii]==sursa
