# -*- coding: utf-8 -*-
"""[17.5-F7] Ruta formularului „Emite factură” (`uc_tenants.facturi_emite`, corpul `main.EmitereIn`):

- AC204: refuzul fără codul fiscal al partenerului cere bifa „Partener persoană fizică fără cod fiscal”; bifa există acum în formular și
  ajunge la server ca `tert_pf`. Fără CUI și fără bifă (câmp lipsă sau `tert_pf=False`) = refuzul de azi, nicio factură scrisă; fără CUI
  cu bifa = factura emisă, cu partenerul fără cod. `EmitereIn.tert_pf` e implicit False (căile fără ecran rămân neschimbate).
- AC206: după o emitere reușită, numerotarea citită de la server (aceeași cerere ca reîncărcarea ecranului) dă numărul următor efectiv.

Temei: `facturi_api.cere_cod_partener` (excepția explicită `tert_pf`, decizia lui Costin din 23.08.2026); numerotarea neîntreruptă,
CF art. 319 alin. (20) lit. a. Schemă efemeră din `tenant_template.sql`, o singură conexiune reală, anulată la final (fixtura R193)."""
import pytest

from core import erori
from core.test_r193_model_fara_conexiune import _SCHEMA, _db_ok, mediu  # noqa: F401 — fixtura (schemă efemeră, ruta formularului)

pytestmark = pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")

FARA_CUI = "fără codul fiscal al partenerului"
_LINIE = {"descriere": "Serviciu proba F7", "cantitate": 1, "pret_unitar": 100, "cota_tva": 21, "um": "buc", "cont_venit": "704"}


def _corp(**k):
    import main
    return main.EmitereIn(**dict({"linii": [_LINIE], "tert_nume": "Ion Proba F7", "tert_cui": None, "tert_adresa": "Str. Proba 1",
                                  "data_emitere": "2026-10-10", "data_scadenta": "2026-11-09", "cere_adresa_beneficiar": True}, **k))


def _facturi(mediu):
    with mediu["conn"].cursor() as cur:
        cur.execute("SELECT count(*) FROM %s.facturi WHERE directie = 'emisa'" % _SCHEMA)
        return cur.fetchone()[0]


def _mesaje(exc):
    det = exc.detaliu if isinstance(exc.detaliu, dict) else {"mesaj": exc.detaliu}
    return [str(det.get("mesaj") or "")] + [str(c.get("mesaj") or "") for c in det.get("erori_campuri") or []]


def test_campul_tert_pf_e_implicit_fals_in_corpul_emiterii():
    import main
    assert main.EmitereIn(linii=[_LINIE]).tert_pf is False


@pytest.mark.parametrize("bifa", [{}, {"tert_pf": False}], ids=["fara_camp", "bifa_nepusa"])
def test_fara_cod_fiscal_si_fara_bifa_se_refuza_ca_azi(mediu, bifa):
    """MUTAȚIE: `tert_pf=True` trimis mereu din `facturi_emite` -> factura se emite -> pică."""
    from core import uc_tenants
    inainte = _facturi(mediu)
    with pytest.raises(erori.DateInvalide) as e:
        uc_tenants.facturi_emite(1, _corp(**bifa), {"uid": 1})
    assert any(FARA_CUI in m and "bifează" in m for m in _mesaje(e.value)), _mesaje(e.value)
    assert _facturi(mediu) == inainte


def test_fara_cod_fiscal_cu_bifa_persoana_fizica_factura_se_emite(mediu):
    """MUTAȚIE: `tert_pf` netransmis până la `facturi_api.emite_factura` -> refuzul de cod fiscal -> pică."""
    from core import uc_tenants
    inainte = _facturi(mediu)
    r = uc_tenants.facturi_emite(1, _corp(tert_pf=True), {"uid": 1})
    assert r["ok"] is True and isinstance(r["factura_id"], int)
    assert _facturi(mediu) == inainte + 1
    with mediu["conn"].cursor() as cur:
        cur.execute("SELECT tert_nume, coalesce(tert_cui, '') FROM %s.facturi WHERE id = %%s" % _SCHEMA, (r["factura_id"],))
        assert cur.fetchone() == ("Ion Proba F7", "")


def test_dupa_emitere_numerotarea_serverului_da_numarul_urmator(mediu):
    """AC206: ecranul cere după emitere `facturi/numerotare?data=…` (aceeași cerere ca reîncărcarea); răspunsul trebuie să fie numărul
    care urmează efectiv celui emis, în aceeași serie."""
    from core import uc_tenants
    inainte = uc_tenants.facturi_numerotare_get(1, {"uid": 1}, la_data="2026-10-10")
    r = uc_tenants.facturi_emite(1, _corp(tert_cui="14399840", tert_nume="Client F7 SRL"), {"uid": 1})
    dupa = uc_tenants.facturi_numerotare_get(1, {"uid": 1}, la_data="2026-10-10")
    numar = int(str(r["numar"])[len(r["serie"]):]) if str(r["numar"]).startswith(r["serie"]) else int(r["numar"])
    assert r["serie"] == inainte["serie"] == dupa["serie"]
    assert numar == int(inainte["urmator_numar"])
    assert int(dupa["urmator_numar"]) == numar + 1
