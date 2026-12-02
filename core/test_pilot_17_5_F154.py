"""Martorul documentat al transportului NIR 3 și ramurile 401/408, 0/21%."""
from decimal import Decimal
import pytest
from core import stocuri
from core.test_lot14_2_712_tara_cod_fiscal import test_tara_urmeaza_codul, test_motivul_numeste_codul_si_tara
from core.test_lot14_2_712_tara_cod_fiscal import conn_t, test_emiterea_se_opreste_cu_motiv_pe_campul_tarii


@pytest.mark.parametrize("motor", [stocuri.nir_cost, stocuri.nir_gv])
@pytest.mark.parametrize("creditor, cota, debit_tva", [
    ("401", 0, None), ("401", 21, "4426"), ("408", 0, None), ("408", 21, "4428.01"),
])
def test_transport_100_urmeaza_documentul_si_creditorul(motor, creditor, cota, debit_tva):
    linii = [{"denumire": "Marfa A", "cantitate": 10, "pret_achizitie": 100,
              "pret_vanzare": 150, "cota_tva": 21}]
    rezultat = motor(linii, transport=100, cont_transport=creditor, cont_furnizor="408",
                     cont_tva="4428.01", cota_tva_transport=cota)
    note = [(n["debit"], n["credit"], n["suma"]) for n in rezultat["note"]]
    assert ("371", creditor, Decimal("100.00")) in note
    assert ("4428.01", "408", Decimal("210.00")) in note
    tva = [n for n in note if n[0] in ("4426", "4428.01") and n[2] == Decimal("21.00")]
    assert tva == ([(debit_tva, creditor, Decimal("21.00"))] if debit_tva else [])
