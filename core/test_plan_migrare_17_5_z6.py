# -*- coding: utf-8 -*-
"""[17.5-Z6, AC927] Planul migrării declarate a asistentului AI: acceptat numai pe starea inițială întreagă (publicarea în doi timpi, oprirea la 75)
ori pe cea finală; o migrare pe jumătate, un alt digest ori un registru discordant sunt refuzate."""
import json
import os
import sys

from core import migrare_asistent_ai as Mig
from core import migrari_registru as M

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _plan():
    sys.path.insert(0, os.path.join(RAD, "scripts"))
    import reguli_publicare_migrare as R
    with open(os.path.join(RAD, "docs", "dovezi", "17_5_Z6", "migrare_asteptata.json"), encoding="utf-8") as f:
        d = json.load(f)
    e = "b" * 40
    return R.Plan(lot=d["lot"], c=e, e=e, fisier=d["fisier"], digest=d["digest"], tabel=d["tabel"], coloana=d["coloana"])


def test_declaratia_se_potriveste_cu_fisierul_migrarii():
    plan = _plan()
    with open(os.path.join(RAD, plan.fisier), encoding="utf-8") as f:
        assert M.amprenta(f.read()) == plan.digest
    assert M._plan_z6(plan) and not M._plan_z25(plan)


def test_starea_initiala_asteapta_migrarea_iar_cea_partiala_e_refuzata():
    plan = _plan()
    toate = Mig.toate_lipsurile()
    assert len(toate) == len(Mig.COLOANE) + len(Mig.CONSTRANGERI) + 1 + len(Mig.TABELE) + len(Mig.INDECSI)
    ev = lambda **k: dict(dict(lipsa=[], drift={}, schema=[], randuri=[]), **k)   # noqa: E731
    lipsa = [(plan.fisier, plan.digest)]
    assert M.decizie_plan(ev(lipsa=lipsa, schema=toate), plan) == ("asteapta_migrare", "")
    assert M.decizie_plan(ev(lipsa=lipsa, schema=toate[1:]), plan)[0] == "refuz"
    assert M.decizie_plan(ev(lipsa=[(plan.fisier, "0" * 64)], schema=toate), plan)[0] == "refuz"
    assert M.decizie_plan(ev(randuri=[(plan.fisier, plan.digest, "rulata", plan.e)]), plan) == ("pregatit", "")
    assert M.decizie_plan(ev(randuri=[(plan.fisier, plan.digest, "rulata", plan.e)], schema=toate[:1]), plan)[0] == "refuz"
