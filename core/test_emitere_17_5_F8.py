# -*- coding: utf-8 -*-
"""[17.5-F8 pct. 5, AC220] Emiterea strânge toate lipsurile într-un singur refuz structurat (DS cap.6, toate erorile deodată): codul fiscal al
beneficiarului, adresa lui și liniile incomplete vin în ACELAȘI răspuns, fiecare cu cheia câmpului ecranului Emite factură (`em-cui`,
`em-adresa`, `em-l<i>-…`), fără dubluri și fără erori în cascadă; refuzul precedă emiterea și rezervarea numărului. Excepția PF declarată
și proforma (fără adresă cerută) rămân. Ruta formularului (`uc_tenants.facturi_emite`), schemă efemeră (fixtura R193).
MUTAȚIE: `cere_cod_partener` lăsat să oprească emiterea înaintea adresei -> lipsește `em-adresa` -> pică."""
import pytest

from core import erori
from core.test_r193_model_fara_conexiune import _SCHEMA, _db_ok, mediu  # noqa: F401 — fixtura (schemă efemeră, ruta formularului)
from core.test_emitere_17_5_F7 import _LINIE, _corp, _facturi

pytestmark = pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")


def _refuz(corp):
    from core import uc_tenants
    with pytest.raises(erori.DateInvalide) as e:
        uc_tenants.facturi_emite(1, corp, {"uid": 1})
    d = e.value.detaliu
    assert isinstance(d, dict) and d.get("cod") == "LINII_INCOMPLETE", d
    return [c["camp"] for c in d["campuri"]], d


def _numar(mediu):
    with mediu["conn"].cursor() as cur:
        cur.execute("SELECT urmator_numar_factura FROM %s.firma_profil WHERE id = 1" % _SCHEMA)
        return cur.fetchone()[0]


def test_fara_cui_si_fara_adresa_ambele_campuri_in_acelasi_refuz(mediu):
    inainte, nr = _facturi(mediu), _numar(mediu)
    campuri, d = _refuz(_corp(tert_adresa=None))
    assert campuri == ["em-cui", "em-adresa"], campuri
    assert d["mesaj"].startswith("Factura nu s-a emis: ") and "fără codul fiscal" in d["mesaj"] and "adresa beneficiarului" in d["mesaj"]
    assert (_facturi(mediu), _numar(mediu)) == (inainte, nr)        # nimic emis, niciun număr rezervat


def test_si_linia_incompleta_intra_in_acelasi_refuz_fara_cascada(mediu):
    rea = dict(_LINIE, descriere="", cantitate=0)
    campuri, _d = _refuz(_corp(tert_adresa=None, linii=[_LINIE, rea]))
    assert set(campuri) == {"em-l1-descriere", "em-l1-cantitate", "em-cui", "em-adresa"}, campuri
    assert len(campuri) == len(set(campuri))                        # fără dubluri


@pytest.mark.parametrize("lipsa,camp", [({"tert_cui": None, "tert_adresa": "Str. Proba 1"}, "em-cui"),
                                        ({"tert_cui": "RO14399840", "tert_adresa": None}, "em-adresa")], ids=["cui", "adresa"])
def test_fiecare_lipsa_singura(mediu, lipsa, camp):
    campuri, _d = _refuz(_corp(**lipsa))
    assert campuri == [camp], campuri


def test_pf_declarata_si_proforma_raman(mediu):
    from core import uc_tenants
    campuri, _d = _refuz(_corp(tert_adresa=None, tert_pf=True))
    assert campuri == ["em-adresa"], campuri                        # PF declarată: codul nu se cere, adresa da
    inainte = _facturi(mediu)
    r = uc_tenants.facturi_emite(1, _corp(tert_pf=True), {"uid": 1})
    assert r["ok"] is True and _facturi(mediu) == inainte + 1      # emiterea validă, o singură dată
