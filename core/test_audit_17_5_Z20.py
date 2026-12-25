"""Martori complementari pentru regulile numerice și pentru factura de portal."""
from datetime import date
from decimal import Decimal
import pytest
from core.test_regresii_17_5_Z20 import firma, _nota, _profil, _sold, _factura, _obl


def test_AC848_1_inchidere_121_si_reducere_709(firma):
    from core import facturi_api
    conn, _ = firma
    with conn.cursor() as c:
        _profil(c, platitor_tva=False)
        _sold(c, "707.01", 0, 0, "2026-10-31", (310000, 310000))
        _sold(c, "709.01", 0, 0, "2026-10-31", (10000, 10000))
        _sold(c, "7583", 0, 0, "2026-10-31", (15555, 15555))
        _factura(c, "preluata", "2026-10-31", 5000)
        _factura(c, "curenta", "2026-11-02", 94000)
    assert Decimal(facturi_api.plafon_scutire_la(conn, date(2026, 11, 3))["baza"]) == 394000


def test_AC991_procent_nerotunjit_la_prag():
    from core.elemente_salariale import valideaza
    for v in ("74.999", "74.995"):
        _, erori = valideaza({"tip":"ore_suplimentare", "denumire":"Ore suplimentare", "ore":1, "spor_procent":v})
        assert any(e["camp"] == "spor" and v.replace(".", ",") in e["mesaj"] for e in erori)
    for v in ("75.000", "75.001"):
        assert not valideaza({"tip":"ore_suplimentare", "denumire":"Ore suplimentare", "ore":1, "spor_procent":v})[1]


def test_AC1005_postari_validate_plati_reclasificari_stornari_la_data(firma):
    from core import uc_portal,documente_api
    conn,schema=firma
    azi=date(2026,12,24)
    with conn.cursor() as c:
        _nota(c,"2026-11-30",[("4427","4423",300),("641","4315",700),("641","444",50),("691","4411",800)])
        _nota(c,"2026-12-01",[("4315","4316",200),("4411","4418",300)])
        _nota(c,"2026-12-03",[("4423","4424",30),("4316","5121",100),("4418","5121",20)])
        _nota(c,"2026-12-10",[("641","444",200),("641","444",-150)])
        _nota(c,"2026-12-12",[("4423","5121",10)],status="ciorna")
        _nota(c,"2026-12-28",[("4423","5121",260)])
    rez={"lipsa":[_obl(t,11,"2026-12-21") for t in ("d300","d112","d100")],
         "urmarit":[_obl(t,12,"2027-01-25") for t in ("d300","d112","d100")]}
    def bal(a,l):
        return documente_api.balanta(conn,schema,a,l,pana_la=azi)
    def miscari(start,stop,conturi):
        from core import repo_portal
        with conn.cursor() as c:
            return repo_portal.miscari_obligatii(c,schema,start,stop,conturi)
    r=uc_portal.de_platit(rez,bal,"profit",azi,miscari)
    assert {x["ce"]:Decimal(x["suma"]) for x in r if x["restant"]}=={
        "TVA de plată":270,"Contribuții sociale și impozitul pe salarii":650,"Impozitul pe profit":780}
    assert [Decimal(x["suma"]) for x in r if not x["restant"] and x["suma"] is not None]==[50]
    with conn.cursor() as c:
        _nota(c,"2026-12-24",[("4316","5121",100),("4315","5121",500),("444","5121",50),
                              ("4411","5121",500),("4418","5121",280),("4423","5121",270)])
    r=uc_portal.de_platit(rez,bal,"profit",azi,miscari)
    assert not any(x["restant"] for x in r)
    assert [Decimal(x["suma"]) for x in r if x["suma"] is not None]==[50]


def test_AC989_raport_si_reconciliere_separa_ciornele(firma,monkeypatch):
    from core import uc_comun
    from core.test_a1_valuta_pana_in_declaratie import _ConnProxy
    from contextlib import nullcontext
    conn,schema=firma
    with conn.cursor() as c:
        _nota(c,"2026-11-03",[("5311","707",928),("4111","4427",100)])
        ciorna=_nota(c,"2026-11-04",[("401","5311",2011.33),("4111","4427",50)],status="ciorna")
    monkeypatch.setattr(uc_comun.db,"get_conn",lambda *a,**k:nullcontext(_ConnProxy(conn)))
    bal,note=uc_comun._balanta_lunii(schema,2026,11)
    assert len(note)==2 and bal["5311"]["sold"]==928
    rec=uc_comun.reconciliere_tva(schema,2026,11)
    tva=next(x for x in rec["conturi"] if x["cont"]=="4427")
    assert Decimal(str(tva["sold_final"]))==-100 and tva["ciorne"]["note"]==1 and Decimal(tva["ciorne"]["credit"])==50



def test_AC848_1_rulaje_partiale_nu_certifica_venitul(firma):
    from core import facturi_api
    conn, _ = firma
    with conn.cursor() as c:
        _profil(c, platitor_tva=False)
        _sold(c, "707", 0, 300000, "2026-10-31")
        _sold(c, "5121", 100, 0, "2026-10-31", (100, 0))
        _factura(c, "veche", "2026-10-30", 60000)
    rezultat = facturi_api.plafon_scutire_la(conn, date(2026, 11, 3))
    assert Decimal(rezultat["baza"]) == 60000
    assert "poate fi mai mare" in rezultat["lipsa"]

def test_AC874_1_numar_ambiguu_si_extras_o_singura_data(firma):
    from core import rip_api
    from core.test_regresii_17_5_Z20 import _rip, _linie_extras
    conn, schema = firma
    with conn.cursor() as c:
        a = _factura(c, "23", "2026-11-01", 100, directie="primita", serie="A", cui="123456")
        b = _factura(c, "23", "2026-11-02", 130, directie="primita", serie="B", cui="128942")
        _rip(c, "2026-11-05", "plata", 50, "23")
        _rip(c, "2026-11-06", "plata", 10, "A 23")
        banca = _linie_extras(c, "2026-11-09", 30, [{"factura_id":b, "suma":"30.00"}])
        _rip(c, "2026-11-09", "plata", 10, "ref", banca=banca)
        _rip(c, "2026-11-10", "plata", 20, "ref", banca=banca)
        rest = {x["id"]: x["rest"] for x in rip_api._documente_nestinse(c,schema,"primita",date(2026,11,30))}
    assert rest == {a:90, b:100}


def test_AC1005_regularizare_tva_noua_si_anulare_plata():
    from core import uc_portal
    conturi = ("4423",)
    initial = [{"cont":"4423", "sf_c":300}]
    miscari = [("4427","4423",80), ("4423","4427",60), ("4423","5121",100), ("4423","5121",-25)]
    restant = uc_portal.de_platit({"lipsa":[_obl("d300",11,"2026-12-21")]}, lambda a,l:initial,
                                  "profit",date(2026,12,24),lambda *args:miscari)
    assert Decimal(restant[0]["suma"]) == 225

def test_AC1005_acasa_reclasificarea_nu_stinge_restanta(firma, monkeypatch):
    from contextlib import nullcontext
    import datetime
    from core import uc_portal
    from core.test_a1_valuta_pana_in_declaratie import _ConnProxy
    conn, schema = firma
    class ZiDeTest(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 24)
    with conn.cursor() as c:
        _nota(c, "2026-11-30", [("641","4315",700)])
        _nota(c, "2026-12-01", [("4315","4316",200)])
        _nota(c, "2026-12-04", [("4316","5121",100)])
        _nota(c, "2026-12-28", [("4315","5121",350)])
    monkeypatch.setattr(datetime,"date",ZiDeTest)
    monkeypatch.setattr(uc_portal._uc_comun,"_tenant_client",lambda *a: {"id":1,"schema_name":schema})
    monkeypatch.setattr(uc_portal.db,"get_conn",lambda *a:nullcontext(_ConnProxy(conn)))
    monkeypatch.setattr(uc_portal.control_fiscal_api,"evalueaza_firma",lambda *a:{"lipsa":[_obl("d112",11,"2026-12-21")]})
    assert Decimal(uc_portal.portal_acasa(1,{})["de_platit"][0]["suma"]) == 600

def test_AC979_norma_micro_pragul_inaintea_rotunjirii(firma):
    import json
    from core import vector_fiscal_api
    from core.test_regresii_17_5_Z20 import _node, _functie
    conn, _ = firma
    with conn.cursor() as c:
        c.execute("""INSERT INTO salariati(nume, prenume, ore_zi, part_time)
                     VALUES ('Norma', 'Test', 7.99, true) RETURNING id""")
        sid = c.fetchone()[0]
        partial = vector_fiscal_api._conditia_micro(c, date(2026, 12, 24))
        c.execute("UPDATE salariati SET ore_zi=8 WHERE id=%s", (sid,))
        intreg = vector_fiscal_api._conditia_micro(c, date(2026, 12, 24))
    assert Decimal(partial["norme"]) < 1 and Decimal(intreg["norme"]) == 1
    functie = _functie("ecrane/date_firma.js", "_blocMicro")
    script = "const esc=String, dataRo=String, cate=()=> 'contract', bani=String;\n" + functie
    for conditie, fragment, absent in [(partial, "0,99875 din normă", "niciun contract"),
                                      (intreg, "Condiția salariatului e îndeplinită", "Lipsesc dovezile")]:
        html = _node(script + "\nconsole.log(JSON.stringify(_blocMicro(" +
                     json.dumps({"conditie_micro":conditie}) + ")));")
        assert fragment in html and absent not in html
