"""Contracte G1. Folosește exclusiv o bază sintetică."""
from datetime import date
import os
import pytest
from core import db, facturi_api, taxare_inversa
from core.mediu_test import verifica
from core.test_search_console_404 import EXPORT_404_20261018, INCHISE, permis
from fastapi.testclient import TestClient

@pytest.fixture(scope="module", autouse=True)
def mediu():
    verifica(os.environ)
    db.init_pool()

def test_AC642_exportul_si_limita_googlebot():
    from main import app
    with TestClient(app) as c:
        rules = c.get("/robots.txt").text
        assert len(EXPORT_404_20261018) == 17 and len(INCHISE) == 11
        for path in EXPORT_404_20261018:
            assert c.get(path, follow_redirects=False).status_code == 410 and permis(rules, path), path
        assert all(not permis(rules, path) for path in INCHISE)

def test_AC662_recipisa_si_raspuns_neasteptat():
    from core import test_spv_poll as poll
    poll.test_clasifica_ok_cu_id_descarcare()
    poll.test_clasifica_gunoi_neasteptat_nu_verde()

def test_AC672_al_doilea_exemplar_pastreaza_primul():
    from core.test_stat_plata_emis import test_corectia_supracrie_vederea_dar_nu_exemplarul
    test_corectia_supracrie_vederea_dar_nu_exemplarul()


def test_AC688_calibrarea_detectorului():
    import scan_r97_livrat_tacut as s
    probe=s.calibrare_sintetica()
    assert len(probe)>=7 and all(ok for _,ok in probe),probe

def test_AC690_lipsa_evidentei_nu_devine_zero():
    from core.test_tenant_stergere import test_o_tabela_lipsa_din_schema_NU_se_numara_ca_zero
    test_o_tabela_lipsa_din_schema_NU_se_numara_ca_zero()

@pytest.mark.parametrize("data,cote", [(date(2025,7,1),[19,9,5,0]),(date(2026,10,14),[21,11,0])])
def test_AC695_sursa_pe_data(data,cote):
    valori,_=facturi_api._cote_tva_in_vigoare(data)
    assert sorted(map(float,valori))==sorted(cote)

@pytest.mark.parametrize("furnizor,beneficiar,parti",[(False,True,("furnizor",)),(True,False,("firm",)),(False,False,("firm","furnizor"))])
def test_AC718_refuzul_numeste_partile_si_drumul(furnizor,beneficiar,parti):
    with pytest.raises(ValueError) as err:
        taxare_inversa.se_aplica("deseuri",1000,furnizor,beneficiar,date(2026,10,14))
    text=str(err.value).casefold()
    assert all(p in text for p in parti) and "facturi primite" in text, text

def test_AC718_ambii_inregistrati():
    assert taxare_inversa.se_aplica("deseuri",1000,True,True,date(2026,10,14))[0] is True
