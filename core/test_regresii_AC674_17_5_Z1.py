"""Receptor E/C. Verifică starea persistată de calea de emitere și contractul datelor cu registrul."""
import pytest
from core import facturi_api
from core import migrari_registru as registru
from core.test_417_storno_trimitere import conn  # fixtura bazei efemere

@pytest.mark.parametrize("optiuni", [{}, {"status":"de_preluat"}], ids=["implicit","client_vechi"])
def test_AC674_emitere_canonica(conn, optiuni):
    linie=dict(descriere="Serviciu Z1",cantitate=1,pret_unitar=100,cota_tva=21,cont_venit="704")
    rezultat=facturi_api.emite_factura(conn,[linie],tert_nume="Client Z1",tert_adresa="Strada Test 1",
        tert_cui="RO14399840",tert_judet="B",tert_oras="București",**optiuni)
    with conn.cursor() as cur:
        cur.execute("SELECT directie,status,total,tva FROM facturi WHERE id=%s",(rezultat["factura_id"],))
        assert tuple(cur.fetchone()) == ("emisa","emisa",121,21)


@pytest.mark.parametrize("moment,martori,registrat,asteptat", [
    ("inainte",True,False,"asteapta_migrare"),
    ("dupa",True,True,"pregatit"),
    ("dupa",False,True,"refuz"),
    ("inainte",False,False,"refuz"),
    ("dupa",True,False,"refuz"),
])
def test_AC674_decizie_nominala(moment,martori,registrat,asteptat):
    # Intrări ale funcției pure; verificarea integrării trebuie să le obțină din Git, registru și DB.
    p=registru._reguli().Plan("17.5-Z1","c"*40,"e"*40,"core/migrare_17_5_z1.py","a"*64,"facturi","status")
    r=(p.fisier,p.digest,"rulata",p.e)
    ev=dict(lipsa=[(p.fisier,p.digest)] if moment=="inainte" else [],drift={},randuri=[r] if registrat else [],
            schema=[],z1={"etapa":moment,"inventar_verificat":martori})
    assert registru.decizie_plan(ev,p)[0]==asteptat


# Aceeași schemă fiscală efemeră și aceeași tranzacție ca în probele native ale API-ului.
from core.test_lot12_fx3_c84_c157_transforma import platitor, SCH, CTX
from core import uc_api, uc_comun, uc_tenants


def _serviciu():
    return dict(descriere="Serviciu Z1", cantitate=1, pret_unitar=100, cota_tva=21, cont_venit="704")


def _client():
    return dict(tert_nume="Client Z1", tert_adresa="Strada Test 1", tert_cui="RO14399840",
                tert_judet="B", tert_oras="București")


def _document(conn, ident):
    with conn.cursor() as cur:
        cur.execute("SELECT directie,tip,status,total FROM facturi WHERE id=%s", (ident,))
        return tuple(cur.fetchone())


@pytest.mark.parametrize("optiuni", [{}, {"status":"de_preluat"}], ids=["implicit","client_vechi"])
def test_AC674_emitere_api_citita_din_baza(platitor, monkeypatch, optiuni):
    monkeypatch.setattr(uc_comun, "_api_schema", lambda *_: SCH)
    rezultat = uc_api.apiv1_factura_emite(1, dict(_client(), linii=[_serviciu()], **optiuni), {"firm":1})
    assert _document(platitor, rezultat["factura_id"]) == ("emisa","factura","emisa",121)


def test_AC674_storno_pastreaza_sensul_si_referinta(conn):
    factura = facturi_api.emite_factura(conn, [_serviciu()], **_client())
    original = factura["factura_id"]
    storno = facturi_api.storneaza(conn, original)["factura_id"]
    with conn.cursor() as cur:
        cur.execute("SELECT storno_din_id FROM facturi WHERE id=%s", (storno,))
        assert cur.fetchone()[0] == original
    assert _document(conn, storno) == ("emisa","factura","emisa",-121)


@pytest.mark.parametrize("tip", ["proforma", "aviz"])
def test_AC674_documentul_sursa_si_factura_noua(platitor, tip):
    sursa = facturi_api.emite_factura(platitor, [_serviciu()], tip=tip, **_client())["factura_id"]
    assert _document(platitor, sursa)[:3] == ("emisa", tip, "de_preluat")
    nou = uc_tenants.proforma_transforma(1, sursa, CTX)["factura_id"]
    assert nou != sursa
    assert _document(platitor, nou) == ("emisa","factura","emisa",121)
