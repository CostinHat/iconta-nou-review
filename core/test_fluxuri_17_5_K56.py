"""Contract de recepție prin rutele folosite de ecrane. Datele de intrare sunt sintetice.
Fiecare caz pornește cu o firmă efemeră. Nicio cerere spre un serviciu extern.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal as D
from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest

from core import cote_tva, curs_bnr, declaratii_api, mediu_test, uc_comun, uc_factura_primita
from core.test_a1_valuta_pana_in_declaratie import SCH, _client, _ConnProxy, _H, firma

CLIENT = "410001005"
FURN = "403000015"
UE = "DE136695976"


def rows(f, sql, args=()):
    with f["conn"].cursor() as cur:
        cur.execute(f'SET LOCAL search_path TO "{SCH}", public')
        cur.execute(sql, args)
        return cur.fetchall() if cur.description else []


@pytest.fixture(autouse=True)
def profil_de_test():
    from core import db
    mediu_test.verifica()
    db.init_pool()
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT current_database(),current_user,host(inet_server_addr())")
        assert cur.fetchone() in (("iconta_test","iconta_test_user","::1"),
                                  ("iconta_test","iconta_test_user","127.0.0.1"))


@pytest.fixture
def caz(firma, monkeypatch):
    mediu_test.verifica()
    assert rows(firma, "SELECT current_database(), current_user, host(inet_server_addr())")[0] in (
        ("iconta_test", "iconta_test_user", "127.0.0.1"), ("iconta_test", "iconta_test_user", "::1"))
    rows(firma, """UPDATE firma_profil SET metoda_stoc='cantitativ_valoric' WHERE id=1""")
    # Numai surse externe fixate: curs BNR, statut ANAF și clasificare AI. Notele, stocul,
    # repartizarea și declarațiile se produc prin codul aplicației.
    monkeypatch.setattr(uc_comun, "_preincalzeste_cursul", lambda *a, **k: None)
    monkeypatch.setattr(curs_bnr, "curs_pentru", lambda *a, **k: (D("5.3485"), date(2026,11,17), "BNR"))
    monkeypatch.setattr(uc_factura_primita, "statut_furnizor",
                        lambda f: dict(platitor_tva=True, tva_la_incasare=False))
    monkeypatch.setattr(cote_tva, "potriveste_cota", lambda descriere, *a, **k: dict(
        ok=True, cota=21, tip="servicii" if "Servicii" in descriere else "bunuri",
        categorie="standard", justificare="simulator", incredere="mare", sursa="regula"))
    http=_client()
    try:
        yield dict(firma, http=http)
    finally:
        http.close()


def req(f, method, path, body=None, params=None):
    return f["http"].request(method, f"/tenants/{f['tid']}/{path}", json=body,
                             params=params, headers=_H(f))


def ok(r):
    assert r.is_success, (r.status_code, r.text)
    result = r.json()
    assert not isinstance(result, dict) or not result.get("eroare"), result
    return result


def refuz(r, *cuvinte):
    assert r.status_code in (400,409,422), (r.status_code, r.text)
    assert any(c.casefold() in r.text.casefold() for c in cuvinte), r.text


def linie(nume, pret, cant=1, cota=21, **opt):
    return dict(descriere=nume,pret_unitar=pret,cantitate=cant,cota_tva=cota,um="buc",**opt)


def manual(nr, linii, conturi, zi="2026-11-03", **extra):
    return dict(dict(numar=nr, data_emitere=zi, data_scadenta="2026-11-30",
            tert_nume="Furnizor dosar", tert_cui=FURN, tert_tara="RO", tert_oras="Brașov",
            tert_adresa="Strada Test 1", tert_platitor_tva=True, furnizor_tva_incasare=False,
            moneda="RON", linii=linii, cont=conturi[0], conturi=conturi), **extra)


def emisa(f, linii, zi="2026-11-20", **extra):
    data = dict(dict(tert_cui=CLIENT,tert_nume="Client dosar",tert_tara="RO",
                tert_oras="Sibiu",tert_adresa="Strada Test 2",tert_judet="SB",
                data_emitere=zi, data_scadenta="2026-11-30", moneda="RON",linii=linii), **extra)
    return req(f,"POST","facturi/emite",data)


def extras(f, suma, zi, cui=CLIENT):
    return rows(f,"""INSERT INTO extras_linii(data,tip,suma,cui_detectat,descriere,fisier_sursa)
                VALUES (%s,%s,%s,%s,'Dosar sintetic','K56.csv') RETURNING id""",
                (zi,"incasare" if suma>0 else "plata",abs(suma),cui))[0][0]


def aloc(fid, suma):
    return dict(factura_id=fid,suma=suma)


def banca(f, eid, **data):
    return req(f,"POST",f"banca/reconciliere/{eid}/conteaza",data)


def valideaza(f):
    for nid, in rows(f,"SELECT id FROM inregistrari WHERE status='ciorna' ORDER BY id"):
        ok(req(f,"POST",f"jurnal/{nid}/valideaza"))


def jurnal(f, zi):
    sold=defaultdict(D)
    for debit, credit, suma in rows(f,"""SELECT l.cont_debit,l.cont_credit,l.suma FROM inregistrari i
        JOIN inregistrari_linii l ON l.inregistrare_id=i.id WHERE i.data=%s """,(zi,)):
        sold[debit.split(".")[0],credit.split(".")[0]]+=suma
    return {k:v for k,v in sold.items() if v}


def numere(f):
    return rows(f,"SELECT (SELECT count(*) FROM facturi),(SELECT count(*) FROM inregistrari),"
                  "(SELECT count(*) FROM miscari_stoc)")[0]


def xml(f,tip):
    rows(f,"SELECT 1")
    out,_ = declaratii_api.genereaza(_ConnProxy(f["conn"]),SCH,tip.lower(),{"an":2026,"luna":11})
    return ET.fromstring(out)


def deschise(f):
    return {int(r["id"]):D(str(r["sold"])) for r in
            ok(req(f,"GET","banca/reconciliere/facturi-deschise"))["facturi"]}


def avans(f):
    eid=extras(f,1210,"2026-11-12")
    opt=dict(tratament_rest="avans",cota_avans=21,partener=dict(cui=CLIENT,nume="Client dosar"))
    ok(banca(f,eid,**opt))
    assert jurnal(f,"2026-11-12")=={("5121","4111"):1210,("4111","419"):1000,("4111","4427"):210}
    return eid,opt


def test_ac794_incasare_document_si_reluare(caz):
    eid,opt=avans(caz)
    inainte=numere(caz)
    banca(caz,eid,**opt)  # răspuns idempotent sau deja înregistrat
    assert numere(caz)==inainte
    assert rows(caz,"SELECT baza,tva,baza_folosita,tva_folosita FROM avansuri_bancare_incasate WHERE extras_id=%s",
                (eid,))==[(1000,210,0,0)]
    d=rows(caz,"SELECT factura_avans FROM avansuri_bancare_incasate WHERE extras_id=%s",(eid,))[0][0]
    assert d not in deschise(caz)


def test_ac793_regularizare_din_emitere(caz):
    eid,_=avans(caz)
    randuri=[linie("Servicii dosar",2000)]
    selectie=dict(tip_operatiune="regularizare_avans",avans_extras_id=eid,avans_baza=1000,avans_tva=210)
    inainte=numere(caz)
    refuz(emisa(caz,randuri,**dict(selectie,avans_baza=1001)),"disponibil","avans")
    assert numere(caz)==inainte
    refuz(emisa(caz,randuri,tert_cui=FURN,**selectie),"client","partener","avans")
    assert numere(caz)==inainte
    fid=ok(emisa(caz,randuri,**selectie))["factura_id"]
    assert jurnal(caz,"2026-11-20")=={("4111","704"):2000,("4111","4427"):420,
                                       ("419","4111"):1000,("4427","4111"):210}
    assert rows(caz,"SELECT extras_id,baza,tva FROM regularizari_avans_bancar WHERE factura_finala=%s",(fid,))==[(eid,1000,210)]
    assert deschise(caz)[fid]==1210
    inainte=numere(caz)
    refuz(emisa(caz,randuri,**selectie),"avans","disponibil")
    assert numere(caz)==inainte


def aic(f,cale):
    if cale=="manual":
        data=manual("Y-18",[linie("Marfa Y",1000,cota=0)],["371"],"2026-11-18",
                    tert_cui=UE,tert_nume="Handel Test",tert_tara="DE",tert_oras="Berlin",moneda="EUR")
        before=numere(f)
        for extra in ({},{"achizitie_ic":False,"motiv_non_ic":""}):
            refuz(req(f,"POST","facturi-primite/manual",dict(data,**extra)),"intracomunit","motiv")
            assert numere(f)==before
        return ok(req(f,"POST","facturi-primite/manual",dict(data,achizitie_ic=True)))
    return ok(req(f,"POST","achizitie-ic",dict(data="2026-11-18",numar="Y-18",tip="bunuri",
            moneda="EUR",valoare=1000,cota=21,cont_destinatie="371",cod_tva_furnizor=UE,
            furnizor_nume="Handel Test",descriere="Marfa Y",data_faptului_generator="2026-11-18")))


@pytest.mark.parametrize("cale",["manual","dedicat"])
def test_ac795_taxare_inversa_in_jurnal_stoc_si_declaratii(caz,cale):
    aic(caz,cale)
    # Aceeași factură, aceeași linie și același articol în fișa de magazie.
    miscare = rows(caz, """SELECT m.cantitate,l.cantitate,m.valoare,a.denumire,l.descriere,a.um,l.um
                            FROM miscari_stoc m JOIN articole a ON a.id=m.articol_id
                            JOIN facturi f ON f.id=m.factura_id
                            JOIN factura_linii l ON l.factura_id=f.id
                            WHERE f.numar=%s AND f.directie='primita' AND m.tip='intrare'""", ("Y-18",))
    assert len(miscare) == 1, miscare
    cant, cant_linie, valoare, articol, descriere, um_stoc, um_linie = miscare[0]
    assert (cant, cant_linie, valoare) == (1, 1, D("5348.50"))
    assert articol == descriere.strip() and "Marfa Y" in articol
    assert um_stoc == ((um_linie or "").strip() or "buc")
    assert jurnal(caz,"2026-11-18")=={("371","401"):D("5348.50"),("4426","4427"):D("1123.19")}
    assert rows(caz,"SELECT sum(valoare) FROM miscari_stoc WHERE data='2026-11-18' AND tip='intrare'")==[(D("5348.50"),)]
    valideaza(caz)
    r=xml(caz,"D300")
    assert [r.get(k) for k in ("R5_1","R18_1","R5_2","R18_2")]==["5349","5349","1123","1123"]
    declaratie=xml(caz,"D390")
    assert [(x.get("codO"),x.get("baza")) for x in declaratie.findall(".//{*}operatie[@tip='A']")]==[("136695976","5349")]


@pytest.mark.parametrize("litri,motorina,tva",[(100,"773.50","283.50"),(50,"386.75","246.75")])
def test_ac787_nota_primita_pe_doua_conturi(caz,litri,motorina,tva):
    data=manual("MIXT",[linie("Servicii consultanță",1000),linie("Motorină",7,litri)],["","6022"],
                destinatii=["taxabil","vehicul_50"])
    before=numere(caz)
    refuz(req(caz,"POST","facturi-primite/manual",data),"cont")
    assert numere(caz)==before
    data["conturi"][0]="628"   # antetul rămâne gol
    ok(req(caz,"POST","facturi-primite/manual",data))
    assert jurnal(caz,"2026-11-03")=={("628","401"):1000,("6022","401"):D(motorina),("4426","401"):D(tva)}


def test_ac788_excedent_alocare_si_avans(caz):
    fid=ok(emisa(caz,[linie("Servicii dosar",826.45)],zi="2026-11-02"))["factura_id"]
    i=extras(caz,400,"2026-11-10")
    ok(banca(caz,i,alocari=[aloc(fid,400)]))
    assert deschise(caz)[fid]==600
    j=extras(caz,900,"2026-11-12")
    before=numere(caz)
    refuz(banca(caz,j,alocari=[aloc(fid,600)]),"rest","300")
    assert numere(caz)==before and deschise(caz)[fid]==600
    assert rows(caz,"SELECT status FROM extras_linii WHERE id=%s",(j,))[0][0]!="contat"
    ok(banca(caz,j,alocari=[aloc(fid,600)],tratament_rest="avans",cota_avans=21,
             partener=dict(cui=CLIENT,nume="Client dosar")))
    assert fid not in deschise(caz)
    assert jurnal(caz,"2026-11-12")=={("5121","4111"):900,("4111","419"):D("247.93"),("4111","4427"):D("52.07")}
    assert rows(caz,"SELECT baza+tva FROM avansuri_bancare_incasate WHERE extras_id=%s",(j,))==[(300,)]


def cont_net(perechi,cont):
    return sum((v*(int(d==cont)-int(c==cont)) for (d,c),v in perechi.items()),D(0))


def test_ac796_retur_identificat_pe_linie_si_cantitate(caz):
    art=rows(caz,"INSERT INTO articole(denumire,um) VALUES ('Marfa X','buc') RETURNING id")[0][0]
    rows(caz,"""INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document)
                VALUES (%s,'2026-10-31','intrare',100,50,5000,'Preluare X')""",(art,))
    linii = [linie("Marfa X",80,20,articol_id=art,cont_venit="707")]
    inainte = numere(caz)
    intrebare = emisa(caz,linii,zi="2026-11-05")
    assert intrebare.status_code == 422, intrebare.text
    assert intrebare.json()["detail"]["cod"] == "INTREABA_PLEACA_MARFA", intrebare.text
    assert numere(caz) == inainte
    fid = ok(emisa(caz,linii,zi="2026-11-05",pleaca_marfa=True))["factura_id"]
    lid=rows(caz,"SELECT id FROM factura_linii WHERE factura_id=%s",(fid,))[0][0]
    ok(banca(caz,extras(caz,1370,"2026-11-10"),alocari=[aloc(fid,1370)]))
    assert deschise(caz)[fid]==566
    cerere=dict(data="2026-11-25",retur=True,cerere=str(uuid4()),linii=[dict(linie_id=lid,cantitate=5)])
    path=f"facturi/{fid}/storno"
    ok(req(caz,"POST",path,cerere))
    assert rows(caz,"SELECT data_emitere,total,tva FROM facturi WHERE storno_din_id=%s",(fid,))==[(date(2026,11,25),-484,-84)]
    assert rows(caz,"""SELECT x.cantitate,m.valoare,o.articol_id,m.articol_id FROM stornari_facturi_linii x
          JOIN retururi_stoc k ON k.linie_storno=x.linie_storno JOIN miscari_stoc m ON m.id=k.miscare_retur
          JOIN miscari_stoc o ON o.id=k.miscare_iesire WHERE x.linie_sursa=%s""",(lid,))==[(5,250,art,art)]
    sold=jurnal(caz,"2026-11-25")
    assert [cont_net(sold,c) for c in ("4111","707","4427","371","607")]==[-484,400,84,250,-250]
    assert deschise(caz)[fid]==82
    assert rows(caz,"SELECT sum(CASE WHEN tip='iesire' THEN -cantitate ELSE cantitate END) FROM miscari_stoc WHERE articol_id=%s",(art,))==[(85,)]
    inainte=numere(caz)
    req(caz,"POST",path,cerere)
    assert numere(caz)==inainte
    refuz(req(caz,"POST",path,dict(cerere,cerere=str(uuid4()),linii=[dict(linie_id=lid,cantitate=16)])),"cantitat","disponibil")
    assert numere(caz)==inainte


def test_ac790_certificat_cod01_stagiu_si_baza(caz):
    sid=rows(caz,"""INSERT INTO salariati(nume,prenume,cnp,data_nastere,data_angajare,data_asigurat)
                  VALUES ('S2','Dosar','1800101410013','1980-01-01','2026-11-16','2026-11-16') RETURNING id""")[0][0]
    rows(caz,"INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) VALUES (%s,'2026-11-16',6000)",(sid,))
    path=f"salariati/{sid}/concedii"
    corp=dict(serie="CMZT",numar="113",cod="01",data_acordare="2026-11-24",data_inceput="2026-11-24",
              data_sfarsit="2026-11-26",an=2026,luna=11,zile_cm=3,venituri_6_luni=30000,zile_6_luni=120)
    for extra in ({},{"drept_cm_dovedit":False}):
        refuz(req(caz,"POST",path,dict(corp,**extra)),"stagiu","asigur","doved")
        assert rows(caz,"SELECT count(*) FROM concedii_medicale WHERE salariat_id=%s",(sid,))==[(0,)]
    venituri=[[5000,20,f"2026-{m:02d}-01"] for m in range(5,11)]
    pozitiv=dict(corp,drept_cm_dovedit=True,referinta_stagiu="Adeverință sintetică S2/11",
                 venituri_lunare=venituri)
    ok(req(caz,"POST",path,pozitiv))
    [(cod,suma)]=rows(caz,"SELECT cod,indemnizatie FROM concedii_medicale WHERE salariat_id=%s",(sid,))
    assert cod=="01" and suma==275  # 30.000 / 120 × 55% × două zile plătite


def test_ac804_tva_bruta_si_419_opresc_blocarea(caz, monkeypatch):
    aic(caz,"dedicat")
    params=dict(an=2026,luna=11)
    rows(caz,"SAVEPOINT stare_corecta")
    # Stare de intrare deliberat inconsistentă. Eliminăm numai poziția oglindă din
    # copia efemeră. Nota de intrare, factura UE și decontul rămân.
    eliminate=rows(caz,"""DELETE FROM inregistrari_linii WHERE cont_debit='4426' AND cont_credit='4427'
                      AND suma=1123.19 RETURNING inregistrare_id""")
    assert len(eliminate)==1
    valideaza(caz)
    assert xml(caz,"D300").get("R5_2")=="1123"
    ctl=ok(req(caz,"GET","perioade-blocate",params=params))["controale"]["blocaje"]
    assert any(b.get("cod")=="TVA_DECONT_DIFERIT" and "1123" in str(b).replace(".","").replace(" ","") and
               ("4426" in str(b) or "4427" in str(b)) for b in ctl),ctl
    refuz(req(caz,"POST","perioade-blocate",params=dict(params,confirmare=True)),"TVA","4426","4427")
    assert rows(caz,"SELECT count(*) FROM perioade_blocate WHERE an=2026 AND luna=11")==[(0,)]
    rows(caz,"ROLLBACK TO stare_corecta")
    valideaza(caz)
    # Un 419 fără avans documentat: nota este deja validată în datele de intrare.
    rows(caz,"SAVEPOINT fara_avans")
    rows(caz,"""WITH n AS (INSERT INTO inregistrari(data,descriere,status,document_ref) VALUES
          ('2026-11-12','Martor 419 orfan','ciorna','K56-419') RETURNING id)
          INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma,partener_cui)
          SELECT id,'4111','419',1000,%s FROM n""",(CLIENT,))
    valideaza(caz)
    ctl=ok(req(caz,"GET","perioade-blocate",params=params))["controale"]["blocaje"]
    assert any(b.get("cod")=="AVANS_NERECONCILIAT" and "419" in str(b) and "1000" in str(b).replace(".","").replace(" ","") for b in ctl),ctl
    rows(caz,"ROLLBACK TO fara_avans")
    # Reia starea corectă și încheie regularizarea fiscală folosind ruta ferestrei.
    valideaza(caz)
    ctl=ok(req(caz,"GET","perioade-blocate",params=params))["controale"]["blocaje"]
    assert not [b for b in ctl if b["cod"] in ("TVA_DECONT_DIFERIT","AVANS_NERECONCILIAT")]
    if any(b["cod"]=="TVA_NEREGULARIZAT" for b in ctl):
        ok(req(caz,"POST","inchidere/regularizare-tva",params=params))
        valideaza(caz)
    # C365: cotația operațiunii este provizorie pentru închiderea din noiembrie.
    def blocaje():
        return ok(req(caz, "GET", "perioade-blocate", params=params))["controale"]["blocaje"]

    assert any(b["cod"] == "REEVALUARE_VALUTA" for b in blocaje())

    curs_operatiune = curs_bnr.curs_pentru

    def curs_simulat(conn, moneda, data_factura, prag_zile=curs_bnr.PRAG_VECHIME_ZILE,
                     regula=curs_bnr.REGULA_OPERATIUNE):
        if regula == curs_bnr.REGULA_SFARSIT_LUNA:
            assert (moneda, data_factura) == ("EUR", date(2026, 11, 30))
            return D("5.3485"), date(2026, 11, 27), "BNR"
        return curs_operatiune(conn, moneda, data_factura, prag_zile=prag_zile, regula=regula)

    monkeypatch.setattr(curs_bnr, "curs_pentru", curs_simulat)
    assert not any(b["cod"] == "REEVALUARE_VALUTA" for b in blocaje())
    refuz(req(caz,"POST","perioade-blocate",params=params),"confirm")
    ok(req(caz,"POST","perioade-blocate",params=dict(params,confirmare=True)))
    assert rows(caz,"SELECT count(*) FROM perioade_blocate WHERE an=2026 AND luna=11")==[(1,)]


def test_ac803_adrese_facturi_si_d406(caz):
    data=manual("ADRESA-DE",[linie("Servicii externe",100,cota=0)],["628"],tert_cui=UE,
                tert_tara="DE",tert_adresa="Teststrasse 1",tert_oras="",achizitie_ic=False,
                motiv_non_ic="Operațiune locală a sediului din Germania, martor sintetic")
    before=numere(caz)
    refuz(req(caz,"POST","facturi-primite/manual",data),"localitat","oraș")
    assert numere(caz)==before
    ok(req(caz,"POST","facturi-primite/manual",dict(data,tert_oras="Berlin")))
    ok(emisa(caz,[linie("Servicii dosar",2000)]))
    valideaza(caz)
    root=xml(caz,"D406")
    for tag,adr,idtag,oras,nr in (("Supplier","PurchaseInvoices","SupplierID","Berlin","ADRESA-DE"),
                                   ("Customer","SalesInvoices","CustomerID","Sibiu",None)):
        docs=root.findall(f".//{{*}}{adr}/{{*}}Invoice")
        if nr:
            docs=[d for d in docs if nr in d.findtext("{*}InvoiceNo","")]
        assert len(docs)==1
        doc=docs[0]
        part=doc.findtext(f"{{*}}{idtag}") or doc.findtext(f".//{{*}}{idtag}")
        assert part and part!="0"
        master=[p for p in root.findall(f".//{{*}}{tag}") if p.findtext(f"{{*}}{idtag}")==part]
        assert len(master)==1 and oras in [n.text for n in master[0].findall(".//{*}City")]
        assert oras in [n.text for n in doc.findall(".//{*}City")]


def test_ac799_aceeasi_firma_401_si_404_la_plata(caz):
    # Soldul de preluare se introduce ca document vechi și sold contabil, niciodată ca plată.
    from core.nomenclator_status_factura import TIP_SOLD_PRELUAT
    v=rows(caz,"""INSERT INTO facturi(numar,data_emitere,data_scadenta,directie,total,total_lei,
           tva,moneda,tip,tert_nume,tert_cui) VALUES ('PREL-401','2026-10-31','2026-11-01',
           'primita',6050,6050,0,'RON',%s,'Furnizor dosar',%s) RETURNING id""",(TIP_SOLD_PRELUAT,FURN))[0][0]
    rows(caz,"INSERT INTO solduri_initiale(cont,sold_creditor,data_referinta) VALUES ('401',6050,'2026-10-31')")
    rows(caz,"INSERT INTO solduri_initiale(cont,sold_debitor,data_referinta) VALUES ('5121',6050,'2026-10-31')")
    rows(caz,"INSERT INTO solduri_parteneri(cont,cui,denumire,sold_creditor,data_referinta) VALUES ('401',%s,'Furnizor dosar',6050,'2026-10-31')",(FURN,))
    laptop=manual("LAP-2",[linie("Laptop",6000)],["214"],"2026-11-02",cont="")
    before=numere(caz)
    refuz(req(caz,"POST","facturi-primite/manual",laptop),"catalog","HG 2139")
    assert numere(caz)==before
    det=dict(cod_catalog="2.2.9",dnf_luni=36,data_pif="2026-11-02",metoda="liniara")
    r=ok(req(caz,"POST","facturi-primite/manual",dict(laptop,imobilizari=[det])))
    asset=r["factura_id"]
    assert len(r["mijloace_fixe"])==1
    assert jurnal(caz,"2026-11-02")=={("214","404"):6000,("4426","404"):1260}
    mixt=manual("MIXT-3",[linie("Servicii consultanță",1000),linie("Motorină",7,100)],["628","6022"],
                  destinatii=["taxabil","vehicul_50"])
    chelt=ok(req(caz,"POST","facturi-primite/manual",mixt))["factura_id"]
    valideaza(caz)
    registru=ok(req(caz,"GET","mijloace-fixe"))["mijloace"]
    [mf]=[m for m in registru if m["id"]==r["mijloace_fixe"][0]["id"]]
    plan={(z["an"],z["luna"]):D(str(z["rata"])) for z in mf["plan_lunar"]}
    assert plan.get((2026,11),0)==0 and plan[(2026,12)]==D("166.67")
    des=deschise(caz)
    assert [des[i] for i in (v,asset,chelt)]==[6050,7260,2057]
    plat=extras(caz,-7000,"2026-11-15",FURN)
    ok(banca(caz,plat,alocari=[aloc(v,6050),aloc(asset,950)]))
    valideaza(caz)
    assert jurnal(caz,"2026-11-15")=={("401","5121"):6050,("404","5121"):950}
    des=deschise(caz)
    assert v not in des and [des[i] for i in (asset,chelt)]==[6310,2057]
    de_plata=ok(req(caz,"GET","scadentar"))["de_plata"]
    pozitii={r["factura_id"]:(r["cont"],D(str(r["sold"]))) for r in de_plata if r["tert_cui"]==FURN}
    assert pozitii=={asset:("404",6310),chelt:("401",2057)}
    fisa=ok(req(caz,"GET","parteneri-firma/fisa",params={"cheie":"cui-"+FURN}))
    creditor={r["cont"]:D(str(r["creditor"])) for r in fisa["sold"]["conturi"]}
    assert [creditor[c] for c in ("401","404")]==[2057,6310]
    assert sum(creditor[c] for c in ("401","404"))==8367


def factura_martor(f, numar, directie="emisa", sursa=None):
    return rows(f, """INSERT INTO facturi(numar,data_emitere,total,tva,tert_cui,directie,storno_din_id)
                      VALUES (%s,'2026-11-12',%s,%s,%s,%s,%s) RETURNING id""",
                (numar, -1210 if sursa else 1210, -210 if sursa else 210, CLIENT, directie, sursa))[0][0]


@pytest.mark.parametrize("rol", ["avans", "finala", "sursa", "storno"])
def test_ac783_document_legat_refuzat_inainte_de_delete(caz, rol):
    # Pe C cu schema nouă. Nu confunda o FK ori o eroare în fixtură cu refuzul de domeniu.
    av = factura_martor(caz, "AV-TEST")
    finala = factura_martor(caz, "FIN-TEST")
    sursa = factura_martor(caz, "ORIG-TEST")
    storno = factura_martor(caz, "ST-TEST", sursa=sursa)
    banca_id = extras(caz, 1210, "2026-11-12")
    nota = rows(caz, "INSERT INTO inregistrari(data) VALUES ('2026-11-12') RETURNING id")[0][0]
    rows(caz, """INSERT INTO avansuri_bancare_incasate(extras_id,factura_avans,nota_incasare,baza,tva)
                 VALUES (%s,%s,%s,1000,210)""", (banca_id,av,nota))
    rows(caz, """INSERT INTO regularizari_avans_bancar(extras_id,factura_finala,nota_id,baza,tva)
                 VALUES (%s,%s,%s,1000,210)""", (banca_id,finala,nota))
    rows(caz, """INSERT INTO stornari_facturi(factura_storno,factura_sursa,stare,cerere)
                 VALUES (%s,%s,'nou',%s)""", (storno,sursa,str(uuid4())))
    tinta, cuvant, document = {
        "avans": (av,"încasarea","AV-TEST"), "finala": (finala,"regularizează","AV-TEST"),
        "sursa": (sursa,"stornare","ST-TEST"), "storno": (storno,"stornare","ORIG-TEST")
    }[rol]
    cale = f"facturi/{tinta}"
    motiv = ok(req(caz,"GET",cale))["motiv_legatura_stergere"]
    assert cuvant in motiv.casefold() and document in motiv, motiv
    stare = numere(caz)
    # O încercare de DELETE (chiar și cu 0 rânduri afectate) e eroare de test. Numai firma efemeră.
    rows(caz, """CREATE FUNCTION martor_stergere_prematura() RETURNS trigger LANGUAGE plpgsql
                 AS $$ BEGIN RAISE EXCEPTION 'DELETE înainte de refuzul de domeniu'; END $$""")
    for tabel in ("facturi","inregistrari","d301_operatiuni","factura_linii"):
        rows(caz, f"""CREATE TRIGGER martor_inainte_de_stergere BEFORE DELETE ON {tabel}
                     FOR EACH STATEMENT EXECUTE FUNCTION martor_stergere_prematura()""")
    raspuns = req(caz,"DELETE",cale)
    assert raspuns.status_code == 409, (raspuns.status_code,raspuns.text)
    assert raspuns.json()["detail"] == motiv, raspuns.text
    assert numere(caz) == stare
    assert rows(caz, """SELECT baza_folosita,tva_folosita FROM avansuri_bancare_incasate
                        WHERE extras_id=%s""", (banca_id,)) == [(1000,210)]
    assert rows(caz, "SELECT count(*) FROM stornari_facturi WHERE factura_sursa=%s", (sursa,)) == [(1,)]


def test_ac783_document_liber_stergibil(caz):
    fid = factura_martor(caz, "LIBER-TEST", directie="primita")
    rows(caz, "UPDATE facturi SET status='ciorna' WHERE id=%s", (fid,))
    d = f"facturi/{fid}"
    assert not ok(req(caz,"GET",d)).get("motiv_legatura_stergere")
    assert ok(req(caz,"DELETE",d))["ok"] is True
    assert rows(caz,"SELECT count(*) FROM facturi WHERE id=%s",(fid,)) == [(0,)]


def test_ac794_numerar_pastreaza_chitanta_si_legatura_in_casa(caz):
    rows(caz, "UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    op = ok(req(caz,"POST","casa/operatiuni",dict(data="2026-11-12",categorie="incasare_client",
                partener="Client dosar", cui=CLIENT, suma=1210, avans=True)))
    [incasare] = op["operatiuni"]
    assert incasare["avans"] and incasare["factura_id"] is None
    fid = ok(emisa(caz, [linie("Avans servicii",1000)],zi="2026-11-12",tip_operatiune="avans"))["factura_id"]
    cale = f"casa/operatiuni/{incasare['id']}/leaga"
    assert ok(req(caz,"POST",cale,{"factura_id":fid}))["ok"]
    assert rows(caz, "SELECT factura_id,suma FROM chitante WHERE casa_operatiune_id=%s AND NOT anulata",
                (incasare["id"],)) == [(fid,1210)]
    assert jurnal(caz,"2026-11-12") == {("5311","4111"):1210,("4111","419"):1000,("4111","4427"):210}
    refuz(req(caz,"POST",cale,{"factura_id":fid}),"legată")
    assert rows(caz,"SELECT count(*) FROM extras_linii") == [(0,)]
    # Pe E schema nouă lipsește. Identitatea contabilă de mai sus e martor pe ambele versiuni.
    if rows(caz, "SELECT to_regclass('avansuri_bancare_incasate') IS NOT NULL")[0][0]:
        assert rows(caz,"SELECT count(*) FROM avansuri_bancare_incasate") == [(0,)]
        assert rows(caz,"SELECT count(*) FROM regularizari_avans_bancar") == [(0,)]
