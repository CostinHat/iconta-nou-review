"""Regresii de serviciu și martori pe date sintetice."""
from contextlib import closing
import os
import uuid
from unittest.mock import patch

import pytest
from core import db
from core.mediu_test import verifica


@pytest.fixture
def firma():
    verifica(os.environ)
    db.init_pool()
    with db.get_conn() as cn, cn.cursor() as cur:
        cur.execute("SELECT id, schema_name FROM public.tenants WHERE nume=%s", ("F1 Comert Stoc SRL",))
        randuri = cur.fetchall()
        assert len(randuri) == 1, randuri
        return randuri[0]


def test_AC580_ordinul_gol_este_refuzat():
    from core import erori, uc_compensari
    with pytest.raises(erori.CerereGresita) as exc:
        uc_compensari.compensari_genereaza(1, {"data":"2026-10-20","numar":" ","perechi":[]},{"uid":0})
    assert any(e["camp"] == "cz-numar" for e in exc.value.detaliu["erori_campuri"])


def test_AC776_mesaj_pentru_contabil_fara_actionar():
    from core import d106
    mesaje = d106.erori_generare({"den":"Operator","cui":"14399840","adresa":"Adresă",
         "declarant_nume":"Pop","declarant_prenume":"Ion","declarant_functie":"Administrator"},{})
    assert any("acționar" in m.casefold() for m in mesaje), mesaje
    assert all("[]" not in m for m in mesaje), mesaje


@pytest.mark.parametrize("corp,coduri", [({}, {"DIRECTIE_INVALIDA","DESCRIERE_GOALA"}),
                                        ({"directie":"intrare","descriere":" "},{"DESCRIERE_GOALA"})])
def test_AC582_campuri_goale_fara_scrieri(corp,coduri):
    from unittest.mock import Mock
    from core import registratura_api
    conn=Mock()
    rezultat=registratura_api.inregistreaza(conn,"tenant_sintetic",corp,None)
    assert not rezultat["ok"] and set(rezultat["coduri"])==coduri
    conn.cursor.assert_not_called()


def test_AC589_audit3_luna_blocata_refuza_si_jurnalul_ramane_intact(firma):
    from core import erori, uc_tenants
    tid,schema=firma
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT an,luna FROM perioade_blocate ORDER BY an,luna LIMIT 1")
        an,luna=cur.fetchone()
        cur.execute("SELECT id FROM public.users WHERE email=%s",('dovada.71507@sesiuneab.test',))
        (uid,)=cur.fetchone()
        cur.execute("SELECT count(*) FROM inregistrari")
        (inainte,)=cur.fetchone()
    data=f"{an:04}-{luna:02}-15"
    with pytest.raises(erori.Blocat) as refuz:
        uc_tenants.nota_sponsorizare_ep(tid,{"data":data,"suma":"10.00","mod":"contract","beneficiar_cui":"14399840","beneficiar_nume":"Martor sintetic","beneficiar_in_registru":False},{"uid":uid})
    assert "închis" in str(refuz.value).casefold() or "blocat" in str(refuz.value).casefold(), refuz.value
    with db.get_conn(schema) as cn, cn.cursor() as cur:
        cur.execute("SELECT count(*) FROM inregistrari")
        assert cur.fetchone()==(inainte,)
