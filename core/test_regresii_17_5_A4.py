"""Contract A4. Rulare serială pe o restaurare dispensabilă, exclusiv în mediul test."""
import io
import json
import os
import re
import sqlite3
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pydantic import ValidationError

import main
from core import auth_api, bonuri_pagini, control_incrucisat, cron, db, gdpr_export
from core import salarizare, sinteza_zilnica, vector_fiscal_perioade
from core.mediu_test import verifica

F1, F2, F5, F6 = 105779, 105780, 105783, 105785
SC = {F1: "tenant_9049", F2: "tenant_9050", F5: "tenant_9053", F6: "tenant_9055"}
DATA = "2026-11-20"


@pytest.fixture
def api():
    verifica(os.environ)
    db.init_pool()
    with db.get_conn() as cn:
        token = auth_api.sesiune_pentru_user(cn, 71507)["token"]
    client = TestClient(main.app, headers={"Authorization": "Bearer " + token})
    try:
        yield client
    finally:
        client.close()


def sql(firma, text, valori=()):
    with db.get_conn(SC.get(firma)) as conn, conn.cursor() as cur:
        cur.execute(text, valori)
        if cur.description:
            return cur.fetchall()


def post(api, firma, ruta, **corp):
    return api.post(f"/tenants/{firma}/{ruta}", json=corp)


def linii(firma, nid):
    return sql(firma, "select cont_debit,cont_credit,suma from inregistrari_linii where inregistrare_id=%s order by id", (nid,))


def test_AC511_perioade_si_D112():
    text = "TVA lunar 01.04.2024 01.04.2026\nTVA trimestrial 12.11.2026\n"
    text += "\n".join(f"{n} lunar 23.11.2026" for n in ("412","432","480","602"))
    perioade = vector_fiscal_perioade.din_text(text)
    assert len(perioade) == 6
    with patch.object(vector_fiscal_perioade, "lista", return_value=perioade):
        info = vector_fiscal_perioade.d112(None, "sintetic")
    assert set(info["obligatii"]) == {"412","432","480","602"}
    assert info["periodicitate"] == "lunar"


@pytest.mark.parametrize("spatiu", [30, 12, 3])
def test_AC520_sase_bonuri(spatiu):
    im = Image.new("RGB",(960,1180),"white")
    dr = ImageDraw.Draw(im)
    for n in range(6):
        x = 50 + (n % 2) * (380 + spatiu)
        y = 38 + (n // 2) * (300 + spatiu)
        dr.rectangle((x,y,x+380,y+300),outline="black",width=4)
        for j in range(13):
            dr.text((x+15,y+12+j*20),f"BON FISCAL NR {n+1}     LINIA {j+1}       TOTAL 21,00",fill="black")
    buf = io.BytesIO()
    im.save(buf,format="PNG")
    assert bonuri_pagini.previzualizare(buf.getvalue())["bonuri"] == 6


@pytest.mark.parametrize("spatiu",[12,40])
def test_AC520_un_bon_cu_trei_blocuri(spatiu):
    im = Image.new("RGB",(800,1100),"white")
    dr = ImageDraw.Draw(im)
    for i in range(3):
        for j in range(10):
            dr.text((175,135+i*(130+spatiu)+j*13),f"BON FISCAL DOCUMENT   {i:02} LINIA {j:02}   21,00 LEI",fill="black")
    buf = io.BytesIO()
    im.save(buf,format="PNG")
    assert bonuri_pagini.previzualizare(buf.getvalue())["bonuri"] == 1


def test_AC426_mesaj_partaj(api):
    r = post(api,F5,"nota-lichidare",data=DATA,operatie="partaj",tip="partaj")
    assert r.status_code == 422
    motiv = json.dumps(r.json()["detail"],ensure_ascii=False).lower()
    assert "partaj" in motiv and "dividend" not in motiv, motiv


@pytest.mark.parametrize("normal,status", [(True,422),(False,200)])
def test_AC429_regim_PF(api, normal, status):
    r = post(api,F1,"vanzare-marja-turism",data=DATA,calitate_client="PF",optiune_normal=normal,
             locuri=["RO"],cota=21,incasat=1210,cost_ue=605)
    assert r.status_code == status, r.text
    if not normal:
        assert Decimal(r.json()["tva"]) == 105 and Decimal(r.json()["marja_bruta"]) == 605


@pytest.mark.parametrize("livrare,asteptat",[(True,0),(False,1)])
def test_AC607_alerteaza_la_livrare_ratata(api, livrare, asteptat):
    with patch.object(sinteza_zilnica.observare,"trimite_email_html",return_value=livrare) as mail, patch.object(sinteza_zilnica.observare,"alerteaza") as alerta:
        cron.ruleaza("sinteza_zilnica", lambda: sinteza_zilnica.ruleaza(test_email="martor@example.invalid"))
        assert mail.call_count == 1
        assert alerta.call_count == asteptat


@pytest.mark.parametrize("articol,descriere,cont",[(True,"Articol Q6 A4","707"),(False,"Servicii contabilitate A4","704")])
def test_AC608_cont_din_natura(api, articol, descriere, cont):
    aid = sql(F1,"select id from articole where cont_stoc='371' order by id limit 1")[0][0] if articol else None
    r = post(api,F1,"facturi/emite",tert_nume="Test A4",tert_cui="14399840",tert_adresa="Bucuresti",data_emitere=DATA,pleaca_marfa=False,
             linii=[dict(articol_id=aid,descriere=descriere,cantitate=1,pret_unitar=100,cota_tva=21)])
    assert r.status_code == 200, r.json()
    assert sql(F1,"select cont_venit from factura_linii where descriere=%s order by id desc limit 1",(descriere,))[0][0] == cont


RANDURI = {
    "DocumentPreluatRand":dict(numar="A4",data=DATA,suma=121,tva_fisier=21),
    "SoldRand":dict(cont="5121",debit=100),
    "PartenerRand":dict(cont="4111",denumire="Exemplu",debit=121,tva_fisier=21),
    "SalariatRand":dict(nume="Test",prenume="A",salariu_brut=5000,functie_baza=True,tip_norma="intreaga",ore_zi=8),
    "AsociatRand":dict(nume="Test A",cota=100),
    "MijlocFixRand":dict(cod="A4",denumire="Utilaj",valoare=12000,dnf_luni=48,data_pif="2026-01-01",cont_imobilizare="2131"),
    "IstoricDeclRand":dict(tip="D300",an=2026,luna=10,data_depunere=DATA),
}


@pytest.mark.parametrize("nume",list(RANDURI))
def test_AC611_coloana_necunoscuta(nume):
    model = getattr(main,nume)
    rand = RANDURI[nume]
    rezultat = model.model_validate(rand).model_dump()
    if "tva_fisier" in rand:
        assert rezultat["tva_fisier"] == 21
    with pytest.raises(ValidationError,match="coloana_necunoscuta_a4"):
        model.model_validate(dict(rand,coloana_necunoscuta_a4=1))


def test_AC694_numara_ciorna_de_salarii(api):
    r = post(api,F5,"salarii-contare?an=2026&luna=10")
    assert r.status_code == 200, r.json()
    status = sql(F5,"select status from inregistrari where id=%s",(r.json()["nota_id"],))[0][0]
    assert status == "ciorna", status
    with db.get_conn(SC[F5]) as cn:
        assert control_incrucisat.note_salarii_ciorna(cn,SC[F5],2026,10) >= 1


def test_AC706_sens_absent_si_necunoscut(api):
    def motiv(**date):
        r = post(api,F1,"nota-tva-incasare",**date)
        assert r.status_code == 422
        return r.json()["detail"].lower()
    assert "data" in motiv()
    lipsa, invalid = motiv(data=DATA), motiv(data=DATA,sens="xyz")
    assert "sens" in lipsa and lipsa != invalid, (lipsa,invalid)


def test_AC711_garda_istorica(monkeypatch):
    import datetime
    from core import test_prag_per_articol as gard
    class Decembrie(datetime.date):
        @classmethod
        def today(cls):
            return cls(2026,12,11)
    with monkeypatch.context() as m:
        m.setattr(gard.datetime,"date",Decembrie)
        gard.test_volumul_in_plus_e_CEL_MASURAT()


OPS = [
    ("nota-avans",dict(operatie="avans_platit",suma=1000,cota=21),"4091",1210),
    ("achizitie-agricultor",dict(valoare=1000,agricultor_in_registru=True,cont_cheltuiala="301",agricultor_cui="14399840",agricultor_nume="Test A4"),"301",1080),
    ("nota-chirie",dict(fel="chirie_platita",chirie=1000,cota=21,proprietar="pj",furnizor_cui="14399840",furnizor_nume="Test A4"),"612",1210),
    ("nota-leasing",dict(tip="operational",chirie=1000,cota=21,cont_cheltuiala="612",locator_cui="14399840",locator_nume="Test A4"),"612",1210),
]


@pytest.mark.parametrize("firma",[F1,F5])
@pytest.mark.parametrize("op,corp,cont,total",OPS,ids=[x[0] for x in OPS])
def test_AC719_tva_dupa_regimul_firmei(api,firma,op,corp,cont,total):
    r = post(api,firma,op,data=DATA,**corp)
    assert r.status_code == 200, r.json()
    rezultat = r.json()
    ids = rezultat["inregistrari"] if "inregistrari" in rezultat else [rezultat["inregistrare_id"]]
    note = [linie for nid in ids for linie in linii(firma,nid)]
    debite = {d:sum(v for a,c,v in note if a==d and c=="401") for d,_,_ in note}
    if firma == F5:
        assert "4426" not in debite and debite.get(cont)==total, note
    else:
        assert debite.get("4426")==total-1000 and debite.get(cont)==1000, note


def test_AC719_avans_incasat_fara_TVA(api):
    r=post(api,F5,"nota-avans",data=DATA,operatie="avans_incasat",suma=1000,cota=21)
    if r.status_code == 422:
        assert "tva" in r.text.lower()
    else:
        assert r.status_code == 200
        assert all(c!="4427" for d,c,v in linii(F5,r.json()["inregistrare_id"]))


def test_AC720_calitate_agricultor(api):
    r=post(api,F5,"vanzare-agricultor",data=DATA,pret=1000)
    assert r.status_code == 422 and "agricultor" in r.text.lower(), r.json()


def test_AC726_blocare_fara_cont(api):
    t=f"/tenants/{F2}"
    conturi=api.get(t+"/client-acces")
    assert conturi.status_code==200 and conturi.json()["clienti"]==[]
    mesaj="A4 "+uuid4().hex[:8]
    r=post(api,F2,"solicitari",mesaj=mesaj)
    assert r.status_code in (409,422) and mesaj not in api.get(t+"/solicitari").text, r.json()


def test_AC729_nota_in_jurnal(api):
    azi=date.today()
    jurnal="/asistenti/echipa/jurnal?de="+azi.isoformat()+"&pana="+azi.isoformat()+"&limit=200"
    def lista():
        r=api.get(jurnal)
        assert r.status_code==200
        return r.json()
    inainte=lista()
    r=post(api,F5,"nota-avans",data=DATA,operatie="avans_platit",suma=17,cota=0)
    assert r.status_code==200 and linii(F5,r.json()["inregistrare_id"])
    dupa=lista()
    assert dupa["total"]==inainte["total"]+1, (inainte["total"],dupa["total"])


@pytest.mark.parametrize("brut,cas,cass",[(3000,281,113),(4325,0,0)])
def test_AC735_contributii(brut,cas,cass):
    r=salarizare.calcul_salariu(brut,la_data=date(2026,11,30))
    assert (r["cas_suprataxa"],r["cass_suprataxa"])==(cas,cass)


@pytest.mark.parametrize("beneficii,deducere,impozit",[
    ({},562,269), (dict(tichet_zile=20,tichet_valoare=40),216,375),
])
def test_AC736_deducere_si_impozit(beneficii,deducere,impozit):
    r=salarizare.calcul_salariu(5000,la_data=date(2026,11,30),**beneficii)
    if beneficii:
        assert (r["cass_tichete"],r["impozit_tichete"])==(80,72)
    assert (r["deducere"]["total"],r["impozit"])==(deducere,impozit)


def test_AC743_export_date_portabile():
    # Motor SQL în memorie: o proiecție explicită sau filtrarea la serializare
    # sunt ambele acceptate. Singurul câmp tehnic din martor are valoare NULL.
    mem=sqlite3.connect(":memory:")
    mem.execute("attach ':memory:' as public")
    mem.execute("create table public.users(id integer,nume text,accounting_firm_id integer,password_hash text)")
    mem.execute("insert into public.users values(7,'Utilizator sintetic',1,NULL)")
    def dump(cur, statement, params=None):
        if "from public.users" in statement.lower():
            cur=mem.execute(statement.replace("%s","?"), params or ())
            cols=[col[0] for col in cur.description]
            return [dict(zip(cols,row)) for row in cur.fetchall()]
        return []
    try:
        with patch.object(gdpr_export,"_dump",side_effect=dump):
            with zipfile.ZipFile(io.BytesIO(gdpr_export.export_cabinet(MagicMock(),1))) as z:
                rows=json.loads(z.read("public/users.json"))
    finally:
        mem.close()
    assert len(rows)==1 and rows[0]["id"]==7 and rows[0]["nume"]=="Utilizator sintetic"
    assert "password_hash" not in rows[0]
def factura_eur(firma, cont):
    num="A4-"+uuid4().hex[:12]
    fid=sql(firma,"""insert into facturi(numar,data_emitere,total,tva,moneda,directie,status,tert_nume,tert_cui,curs_bnr,total_lei,tva_lei,data_curs)
        values (%s,'2026-11-18',121,21,'EUR','emisa','emisa','Client A4','14399840',5.3497,647.31,112.34,'2026-11-17') returning id""",(num,))[0][0]
    sql(firma,"insert into factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva) values (%s,'Servicii A4',1,100,21)",(fid,))
    nid=sql(firma,"insert into inregistrari(data,descriere,sursa,status,factura_id) values ('2026-11-18',%s,'facturi','ciorna',%s) returning id",(num,fid))[0][0]
    for credit,suma in [("704",534.97),(cont,112.34)]:
        sql(firma,"insert into inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) values(%s,'4111',%s,%s)",(nid,credit,suma))
    sql(firma,"update inregistrari set status='validata' where id=%s",(nid,))
    return fid


@pytest.mark.parametrize("firma,transe,tva,diferente",[
    (F6,[121],["112.34"],["0"]), (F6,[60,61],["55.71","56.63"],["3.02","3.07"]), (F1,[121],["0"],["0"]),
])
def test_AC737_decontare_validata(api,firma,transe,tva,diferente):
    from xml.etree import ElementTree as ET
    def d300():
        r=api.post("/declaratii/d300",json=dict(tenant_id=firma,an=2026,luna=11))
        assert r.status_code==200, r.json()
        return int(ET.fromstring(r.json()["xml"]).get("R9_2","0"))

    sql(None,"insert into public.curs_bnr_zilnic(data,moneda,curs) values('2026-11-18','EUR',5.3497),('2026-11-19','EUR',5.4000) on conflict do nothing")
    fid=factura_eur(firma,"4428" if firma==F6 else "4427")
    inainte=d300()
    observat=[]
    for suma in transe:
        data="2026-11-19" if len(transe)==1 else "2026-11-20"
        r=post(api,firma,"decontare-valuta",data=data,tip="creanta",factura_id=fid,valoare_valuta=suma,cont_banca="5124")
        assert r.status_code==200,r.json()
        nid=r.json()["inregistrare_id"]
        validare=post(api,firma,f"jurnal/{nid}/valideaza")
        assert validare.status_code==200,validare.json()
        note=linii(firma,nid)
        observat.append((sum(v for d,c,v in note if (d,c)==("4428","4427")),
                         sum(v for d,c,v in note if c=="765")))
    assert Decimal(r.json()["rest_valuta"])==0
    delta=d300()-inainte
    if firma==F6:
        # D300 rotunjește totalul perioadei în lei; a doua factură poate adăuga 113.
        assert delta in (112,113), delta
    assert observat==[(Decimal(a),Decimal(b)) for a,b in zip(tva,diferente)], observat


def test_AC735_semnal_specific_si_eticheta(api):
    r=api.get(f"/tenants/{F6}/stat-plata?an=2026&luna=11")
    assert r.status_code==200
    angajat=next(a for a in r.json()["stat"] if a["nume"]=="Minimescu Ana")
    assert angajat["cas_suprataxa"]+angajat["cass_suprataxa"]==394
    assert re.search(r"sub.{0,30}minim",json.dumps(angajat["semne"],ensure_ascii=False),re.I),angajat["semne"]
    assert "part-time" not in json.dumps(angajat["compozitie_coloane"],ensure_ascii=False).casefold()


@pytest.mark.parametrize("pozitie,fisier",[
    ("AC657","DPA_CABINET.md"),("AC659","INCIDENTE_DATE.md"),("AC660","RECUPERARE_SERVER.md"),
],ids=["AC657","AC659","AC660"])
def test_documentul_de_lansare_este_accesibil_din_index(pozitie,fisier):
    root=Path(__file__).resolve().parents[1]
    doc=root/"docs"/"lansare"/fisier
    index=root/"LANSARE.md"
    assert doc.is_file(),f"{pozitie}: lipsește documentul livrabil {doc.relative_to(root)}"
    assert str(doc.relative_to(root)) in index.read_text(encoding="utf-8")
    assert doc.read_text(encoding="utf-8").strip(),pozitie


def test_AC722_exercitiul_dinaintea_infiintarii(api):
    r=api.post("/declaratii/d101",json={"tenant_id":F2,"an":2025})
    assert r.status_code==422
    assert "2025" in r.text and "înființ" in r.text.lower()


def test_AC729_factura_in_jurnal_si_sinteza(api):
    azi=date.today()
    cab=sql(None,"select accounting_firm_id from public.users where id=%s",(71507,))[0][0]
    def citeste():
        r=api.get("/asistenti/echipa/jurnal",params={"de":azi.isoformat(),"pana":azi.isoformat(),"limit":200})
        assert r.status_code==200
        with db.get_conn() as cn:
            sinteza=sinteza_zilnica.sinteza_cabinet(cn,cab,azi)
        return r.json(),sinteza
    jurnal0,sinteza0=citeste()
    r=post(api,F1,"facturi/emite",tert_nume="Test A4",tert_cui="14399840",tert_adresa="Bucuresti",data_emitere=DATA,pleaca_marfa=False,
           linii=[dict(descriere="Servicii A4 activitate",cantitate=1,pret_unitar=100,cota_tva=21,cont_venit="704")])
    assert r.status_code==200,r.json()
    jurnal,sinteza=citeste()
    numar=r.json()["numar"]
    assert jurnal["total"]>jurnal0["total"] and numar in json.dumps(jurnal["evenimente"],ensure_ascii=False),numar
    assert sinteza!=sinteza0 and not sinteza["gol"]


def test_AC607_exceptie_alerteaza_o_data(api):
    def eroare():
        raise ValueError("sinteza simulată indisponibilă")
    with patch.object(sinteza_zilnica.observare,"alerteaza") as alerta:
        with pytest.raises(SystemExit) as oprire:
            cron.ruleaza("sinteza_zilnica",eroare)
        assert oprire.value.code==1
        assert alerta.call_count==1
