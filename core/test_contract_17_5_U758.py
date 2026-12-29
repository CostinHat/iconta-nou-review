# -*- coding: utf-8 -*-
"""[17.5-U758] Contractul lotului de unelte: câte o secțiune pe P (Fise.tsv, U758_anexe). Testele rulează permanent în poartă: fișierul e în
scripts/poarta_nucleu.txt (P3 îl cere pentru garda funcțiilor noi; contractul lotului intră la fel, ca să nu rămână în afara porții)."""
import hashlib
import re
import json
import os
import sys

import pytest

_RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_RAD, "scripts"))

import garda_obligatii as GO  # noqa: E402

_DOV = os.path.join(_RAD, "docs", "dovezi", "17_5_U758")


def _text(cale):
    return open(os.path.join(_RAD, cale), encoding="utf-8").read()


# ── P1 • AC1067 (și P2 • AC920: aceleași obligații) — fără pierdere de acoperire față de E ────────────────────────────────────────────
#: amprenta inventarului înghețat pe E bfa6059e (scripts/garda_obligatii.py --ingheata; copia de referință în afara arborelui: ~/dovezi_17_5_U758/P1/)
AMPRENTA_OBLIGATII = "af6fb59819b98a245b8ba456d3b6008d2ad3b7a0202567a4ed8c99da5a7c263d"
OBLIGATII = os.path.join(_DOV, "obligatii_E.json")

#: corespondența explicită obligație -> înlocuitor (mutare), cu același contract și revizia independentă; goală în U758 (nicio mutare)
MUTARI = {}
#: retragerile fără înlocuitor: decizie aprobată (ID), dată, commit, dovada absenței funcției, revizia; goală în U758
RETRAGERI = {}
#: schimbările de aserțiuni / parametri / substituiri ale unei obligații, cu motivul și revizia; goală în U758
SCHIMBARI = {}


def test_U758_inventar():
    """241 de ID-uri P1 + 37 P2 (10 comune) = 268 de obligații distincte, înghețate pe E; niciuna pierdută, slăbită, sărită sau deselectată."""
    brut = open(OBLIGATII, "rb").read()
    assert hashlib.sha256(brut).hexdigest() == AMPRENTA_OBLIGATII, "inventarul înghețat pe E a fost rescris"
    d = json.loads(brut)
    ob = d["obligatii"]
    p1 = [k for k, o in ob.items() if "P1" in o["grupe"]]
    p2 = [k for k, o in ob.items() if "P2" in o["grupe"]]
    assert (len(p1), len(p2), len(ob), len(set(p1) & set(p2))) == (241, 37, 268, 10)
    assert d["sha"] == "bfa6059e4cdd17a02f81126596582041de34299a" and all(o["exista"] for o in ob.values())
    rele = GO.compara(d, _RAD, MUTARI, RETRAGERI, SCHIMBARI)
    assert not rele, "pierdere de acoperire față de E:\n" + "\n".join(rele)


_BUN = ("import pytest\n\n@pytest.mark.parametrize('x', [1, 2, 3])\ndef test_a(x):\n    assert x == x\n    with pytest.raises(ValueError):\n        int('z')\n\n"
        "def test_b(monkeypatch):\n    r = 2\n    assert r == 2\n")


def _rad_sintetic(tmp_path, src, extra=None):
    (tmp_path / "core").mkdir(parents=True, exist_ok=True)
    (tmp_path / "scripts").mkdir(exist_ok=True)
    (tmp_path / "core" / "test_x.py").write_text(src, encoding="utf-8")
    (tmp_path / "scripts" / "poarta_sare.txt").write_text((extra or "") + "\n", encoding="utf-8")
    return str(tmp_path)


def _inghetat(tmp_path):
    rad = _rad_sintetic(tmp_path / "E", _BUN)
    return GO.ingheata(rad, ["core/test_x.py::test_a[1]", "core/test_x.py::test_b"], "e" * 40)


@pytest.mark.parametrize("ce, src, extra", [
    ("ștergere", _BUN.replace("def test_b(monkeypatch):\n    r = 2\n    assert r == 2\n", ""), None),
    ("skip nou", _BUN.replace("def test_b", "@pytest.mark.skip(reason='motiv')\ndef test_b"), None),
    ("xfail nou", _BUN.replace("def test_b", "@pytest.mark.xfail\ndef test_b"), None),
    ("parametru pierdut", _BUN.replace("[1, 2, 3]", "[1, 2]"), None),
    ("aserțiune slăbită", _BUN.replace("assert r == 2", "assert r in (2, 3)"), None),
    ("aserțiune scoasă", _BUN.replace("    with pytest.raises(ValueError):\n        int('z')\n", "    int('1')\n"), None),
    ("excepție înghițită", _BUN.replace("    assert r == 2\n", "    try:\n        assert r == 2\n    except Exception:\n        pass\n"), None),
    ("return timpuriu", _BUN.replace("    r = 2\n", "    r = 2\n    return\n"), None),
    ("mock care ocolește", _BUN.replace("    r = 2\n", "    monkeypatch.setattr('core.x.f', lambda: 2)\n    r = 2\n"), None),
    ("deselectare", _BUN, "core/test_x.py"),
])
def test_U758_inventar_refuza_slabirile(tmp_path, ce, src, extra):
    inghetat = _inghetat(tmp_path)
    nou = _rad_sintetic(tmp_path / "C", src, extra)
    assert GO.compara(inghetat, nou, git_exista=lambda c: False), "garda trece pe: %s" % ce


def test_U758_inventar_refuza_stergerea_motivata_fictiv_si_accepta_mutarea_echivalenta(tmp_path):
    inghetat = _inghetat(tmp_path)
    fara_b = _BUN.replace("def test_b(monkeypatch):\n    r = 2\n    assert r == 2\n", "")
    nou = _rad_sintetic(tmp_path / "C", fara_b)
    # un motiv scris (fără decizie cu ID, commit existent, dovada absenței, revizie) nu autorizează ștergerea
    fictiv = {"core/test_x.py::test_b": {"motiv": "testul e depășit"}}
    assert GO.compara(inghetat, nou, retrageri=fictiv, git_exista=lambda c: False)
    fictiv2 = {"core/test_x.py::test_b": {"decizie": "AC1", "data": "29.12.2026", "commit": "0" * 40, "absenta": "x", "revizie": "arhitect"}}
    assert any("nu există" in r for r in GO.compara(inghetat, nou, retrageri=fictiv2, git_exista=lambda c: False))
    # mutarea echivalentă: același corp într-un fișier nou, numită explicit, cu contract și revizie -> acceptată
    (tmp_path / "C" / "core" / "test_y.py").write_text("def test_b2(monkeypatch):\n    r = 2\n    assert r == 2\n", encoding="utf-8")
    mut = {"core/test_x.py::test_b": {"inlocuitor": "core/test_y.py::test_b2", "contract": "același corp", "revizie": "arhitect"}}
    assert GO.compara(inghetat, nou, mutari=mut) == []
    # aceeași mutare, cu înlocuitorul slăbit -> refuzată
    (tmp_path / "C" / "core" / "test_y.py").write_text("def test_b2(monkeypatch):\n    r = 2\n", encoding="utf-8")
    assert GO.compara(inghetat, nou, mutari=mut)
    # mutarea fără revizie -> refuzată chiar cu înlocuitorul bun
    (tmp_path / "C" / "core" / "test_y.py").write_text("def test_b2(monkeypatch):\n    r = 2\n    assert r == 2\n", encoding="utf-8")
    assert GO.compara(inghetat, nou, mutari={"core/test_x.py::test_b": dict(mut["core/test_x.py::test_b"], revizie="")})


def test_U758_inventar_verde_pe_neschimbat_si_pe_intarit(tmp_path):
    inghetat = _inghetat(tmp_path)
    assert GO.compara(inghetat, _rad_sintetic(tmp_path / "C", _BUN)) == []
    intarit = _BUN.replace("    assert r == 2\n", "    assert r == 2\n    assert r > 1\n")
    assert GO.compara(inghetat, _rad_sintetic(tmp_path / "C", intarit)) == []


# ── P3 • AC921 — garda funcțiilor noi în nucleul porții, o singură dată, executată (nu sărită) ─────────────────────────────────────────
GARDA_P3 = "core/test_fara_functii_noi.py"


def test_U758_nucleu():
    """Modulul e în nucleu o singură dată (și deci selectat chiar dacă lotul nu-l atinge), nu e deselectat de marcajul POARTA_SARE, iar cele trei
    teste ale lui (garda, martorul anti-vacuu, criteriile pilotului) există ca funcții de test."""
    import poarta_lib as PL
    import poarta_sare as PS
    nucleu = PL.fisiere_nucleu(_RAD)
    assert nucleu.count(GARDA_P3) == 1, "garda funcțiilor noi apare de %d ori în nucleu" % nucleu.count(GARDA_P3)
    assert nucleu.count("core/test_contract_17_5_U758.py") == 1
    assert len(nucleu) == len(set(nucleu)), "nucleul are module dublate: %s" % sorted({x for x in nucleu if nucleu.count(x) > 1})
    import fnmatch
    assert not any(fnmatch.fnmatch(GARDA_P3, t) for t in PS.tipare()), "garda e încă pe lista de sărit a porții"
    teste = GO.fapte_fisier(_text(GARDA_P3))
    for t in ("test_nicio_functie_noua_pana_la_pilot", "test_garda_functiilor_noi_nu_e_vida", "test_criteriile_pilotului_sunt_cele_11_domenii_cu_stare"):
        assert t in teste and teste[t]["aserturi"] >= 1 and teste[t]["slabiri"] == 0, t


def test_U758_nucleu_ruta_neinscrisa_e_refuzata_cu_numele_ei():
    """Martor pe funcțiile reale ale gărzii (nu pe o copie): o rută / un ID / o trecere în LIVE neînscrise -> abatere cu identificatorul exact."""
    sys.path.insert(0, os.path.join(_RAD, "core"))
    import test_fara_functii_noi as F
    stare, drum = F.masoara()
    ref, _ = F.citeste_referinta(F._citeste(F.REFERINTA))
    numere = F._numere_deficiente()
    assert F.abateri(stare, ref, F.EXCEPTII, numere) == [] and drum == []
    rau = dict(stare, rute=stare["rute"] | {"POST /proba-u758/neinscrisa"})
    assert any("POST /proba-u758/neinscrisa" in r for r in F.abateri(rau, ref, F.EXCEPTII, numere))
    rau = dict(stare, functionalitati=stare["functionalitati"] | {"F999"})
    assert any("F999" in r for r in F.abateri(rau, ref, F.EXCEPTII, numere))
    planificate = sorted(stare["functionalitati"] - stare["live"])
    assert planificate, "anti-vacuu: nicio funcționalitate în afara aplicației de trecut în LIVE"
    rau = dict(stare, live=stare["live"] | {planificate[0]})
    assert any(planificate[0] in r for r in F.abateri(rau, ref, F.EXCEPTII, numere))
    # fără derogare globală AC927: fiecare excepție AC927 e o rută numită, existentă
    ac927 = [k for k, v in F.EXCEPTII.items() if v == "AC927"]
    assert len(ac927) == 13 and all(" /" in k and k in stare["rute"] for k in ac927), ac927


# ── P7 • AC675 — perechile verificator / verificat: predicatele comune clasificate, fiecare ramură înghețată ────────────────────────────────
import garda_perechi as GP  # noqa: E402

_V = "sursă comună justificată"
_D = "duplicare voită pentru independență"
_REV = "2027-06-30"   # termenul de revizuire al clasificărilor (o clasificare expirată = abatere)
_VAL = "regula declarației: numai documentele validate de contabil intră în declarație, pe ambele căi (aceeași regulă, fără alternativă): "
#: tabelul celor 9 perechi de declarație: amprenta predicatelor pe fiecare ramură (pe E bfa6059e) și clasificarea fiecărui predicat comun
TABEL_PERECHI = {
    ("core/d100_reconciliere.py", "core/d100.py"): {"ver": "7b9de18e67116e98", "tinta": "298d88db876bc550", "comune": {
        "sql:status = 'validata'": (_V, _VAL + "core/d100_reconciliere.py:94 ~ core/repo_d100.py:39", _REV)}},
    ("core/d101_reconciliere.py", "core/d101.py"): {"ver": "7b9de18e67116e98", "tinta": "7b9de18e67116e98", "comune": {
        "sql:status = 'validata'": (_V, _VAL + "core/d101_reconciliere.py:59 ~ core/repo_d101.py:26", _REV)}},
    ("core/d112_reconciliere.py", "core/d112.py"): {"ver": "e3b0c44298fc1c14", "tinta": "f12b949eb82a2a1f", "comune": {}},
    ("core/d205_reconciliere.py", "core/d205.py"): {"ver": "7b9de18e67116e98", "tinta": "dd7741294bce6b58", "comune": {
        "sql:status = 'validata'": (_V, _VAL + "core/repo_d205_reconciliere.py:18 ~ core/repo_d205.py:60", _REV)}},
    ("core/d300_reconciliere.py", "core/d300.py"): {"ver": "f9141b8cce3e5870", "tinta": "4cf50affd1d87906", "comune": {
        "sql:status = 'validata'": (_V, _VAL + "core/d300_reconciliere.py:193 ~ core/repo_d300.py:38", _REV),
        "sql:taxare_inversa?false = false": (_D, "core/d300_reconciliere.py:94-97 («Scris aici, nu importat») ~ core/repo_d300.py:39; proba: "
                                             "core/test_d300_reconciliere.py::test_abaterea_numai_in_calea_principala_pe_taxare_inversa_e_prinsa", _REV),
        "sql:directie = 'primita'": (_D, "core/d300_reconciliere.py:108 (SQL propriu al căii a doua) ~ core/repo_d300.py:49", _REV),
        "py:directie = 'emisa'": (_D, "core/d300_reconciliere.py:144 (ramura proprie pe colectată) ~ core/d300.py:439", _REV)}},
    ("core/d301_reconciliere.py", "core/d301.py"): {"ver": "b98bab1825f784a1", "tinta": "e3b0c44298fc1c14", "comune": {}},
    ("core/d390_reconciliere.py", "core/d390.py"): {"ver": "e3b0c44298fc1c14", "tinta": "50b20d48b2f07333", "comune": {}},
    ("core/d394_reconciliere.py", "core/d394.py"): {"ver": "4ad9876761c072dc", "tinta": "8b8e527523b4ce6e", "comune": {
        "sql:status = 'validata'": (_V, _VAL + "core/d394_reconciliere.py:241 ~ core/repo_d394.py:37", _REV),
        "py:directie = 'emisa'": (_D, "core/d394_reconciliere.py:154 (ramura proprie pe livrări) ~ core/d394.py:1474", _REV)}},
    ("core/d406_reconciliere.py", "core/d406.py"): {"ver": "7b9de18e67116e98", "tinta": "d8e49a4f65c34d77", "comune": {
        "sql:status = 'validata'": (_V, _VAL + "core/d406_reconciliere.py:64 ~ core/repo_d406.py:72", _REV)}},
}


def _perechi_u758():
    sys.path.insert(0, os.path.join(_RAD, "core"))
    import test_cale_a_doua as CA
    toate = CA._perechi()
    unice, dublate = GP.perechi_declaratie(toate)
    assert (len(toate), len(unice), len(dublate)) == (18, 9, 9), "reconcilierea numitorului: %d = %d + %d" % (len(toate), len(unice), len(dublate))
    assert {(v.replace("repo_", ""), t.replace("repo_", "")) for v, t in dublate} == set(unice), "intrările repo_* nu sunt aceleași 9 declarații"
    return unice


def test_U758_perechi():
    unice = _perechi_u758()
    assert set(unice) == set(TABEL_PERECHI)
    rele = GP.abateri(GP.stare(unice), TABEL_PERECHI, GP.data_commit())
    assert not rele, "\n".join(rele)
    # adevărat / fals pe predicatul D300 cerut de fișă: taxare_inversa schimbat unilateral pe calea principală
    st = GP.stare(unice, surse_fn=lambda r: GP.surse(r).replace("COALESCE(f.taxare_inversa, false) = false", "COALESCE(f.taxare_inversa, false) = true")
                  if r == "core/d300.py" else GP.surse(r))
    rele = GP.abateri(st, TABEL_PERECHI, GP.data_commit())
    assert any("core/d300_reconciliere.py ~ core/d300.py" in r and "«tinta»" in r for r in rele), rele


@pytest.mark.parametrize("pereche", sorted(TABEL_PERECHI), ids=lambda p: p[1].split("/")[1])
@pytest.mark.parametrize("ramura", ["ver", "tinta"])
def test_U758_perechi_conditie_mutata_pe_o_ramura(pereche, ramura):
    """Pentru fiecare pereche și fiecare ramură: un predicat adăugat (sau unul comun răsturnat) numai pe acea ramură e prins."""
    tinta = pereche[0] if ramura == "ver" else pereche[1]
    comune = sorted(TABEL_PERECHI[pereche]["comune"])

    def surse_mutate(r):
        s = GP.surse(r)
        if r != tinta:
            return s
        return s + "\n# mutant\ncur.execute(\"SELECT 1 FROM facturi f WHERE f.directie = 'mutant_u758'\")\n"

    rele = GP.abateri(GP.stare([pereche], surse_fn=surse_mutate), {pereche: TABEL_PERECHI[pereche]}, "2026-12-29")
    assert any("«%s»" % ramura in r for r in rele), rele
    if comune and comune[0].startswith("sql:status"):
        def surse_rasturnate(r):
            s = GP.surse(r)
            return re.sub(r"status\s*=\s*'validata'", "status <> 'validata'", s) if r == tinta else s
        rele = GP.abateri(GP.stare([pereche], surse_fn=surse_rasturnate), {pereche: TABEL_PERECHI[pereche]}, "2026-12-29")
        assert any("«%s»" % ramura in r for r in rele), rele


def test_U758_perechi_limite_si_garda():
    # limita: alias, spații și ghilimele nu schimbă predicatul; valoarea îl schimbă
    assert GP.atomi("WHERE i.status='validata'") == GP.atomi('WHERE  x.status =  \'validata\'') == {"sql:status = 'validata'"}
    assert GP.atomi("WHERE i.status = 'ciorna'") != GP.atomi("WHERE i.status = 'validata'")
    assert GP.atomi('if r["directie"] != "emisa":') == GP.atomi("if r.get('directie') != 'emisa':") == {"py:directie <> 'emisa'"}
    assert GP.atomi("WHERE f.suma = 0") == set()
    p = ("core/zz_reconciliere.py", "core/zz.py")
    surse = {"core/zz_reconciliere.py": "WHERE i.status = 'validata'", "core/zz.py": "WHERE i.status = 'validata'"}.get
    st = GP.stare([p], surse_fn=surse)
    assert any("pereche nouă neclasificată" in r for r in GP.abateri(st, {}, "2026-12-29"))
    a = GP.amprenta({"sql:status = 'validata'"})
    tab = {p: {"ver": a, "tinta": a, "comune": {"sql:status = 'validata'": (_V, "ref", "2026-12-01")}}}
    assert any("a expirat" in r for r in GP.abateri(st, tab, "2026-12-29")), "excepție expirată trecută"
    tab[p]["comune"]["sql:status = 'validata'"] = (_V, "ref", "2027-12-01")
    assert GP.abateri(st, tab, "2026-12-29") == []
    tab[p]["comune"]["sql:status = 'validata'"] = ("aliniat", "ref", "2027-12-01")
    assert GP.abateri(st, tab, "2026-12-29"), "clasă inventată trecută"


# ── P5 • AC667 — plafon_intrastat de la sursă la consumatori; anul de referință separat de intrarea în vigoare ─────────────────────────────
import ast  # noqa: E402
import datetime as _dt  # noqa: E402
from decimal import Decimal  # noqa: E402

_LANT_INTRASTAT = {"plafon_intrastat", "prag_intrastat", "analiza_flux", "intrastat_praguri"}


def _referinte_intrastat():
    """Toate citirile din cod (fără teste) ale cheii, ale funcțiilor lanțului și ale aliasurilor lor -> {(fișier, funcția care citește, ce citește)}."""
    import glob
    out = set()
    for cale in sorted(glob.glob(os.path.join(_RAD, "core", "*.py"))) + [os.path.join(_RAD, "main.py")]:
        rel = os.path.relpath(cale, _RAD)
        if os.path.basename(cale).startswith("test_"):
            continue
        src = open(cale, encoding="utf-8").read()
        if not any(x in src for x in _LANT_INTRASTAT):
            continue
        arb = ast.parse(src)
        alias = {a.asname: a.name for n in ast.walk(arb) if isinstance(n, ast.ImportFrom) for a in n.names if a.asname and a.name in _LANT_INTRASTAT}

        def vizita(nod, fn):
            for c in ast.iter_child_nodes(nod):
                f2 = c.name if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
                nume = None
                if isinstance(c, ast.Constant) and c.value == "plafon_intrastat":
                    nume = "plafon_intrastat"
                elif isinstance(c, ast.Attribute) and c.attr in _LANT_INTRASTAT:
                    nume = c.attr
                elif isinstance(c, ast.Name) and (c.id in _LANT_INTRASTAT or c.id in alias):
                    nume = alias.get(c.id, c.id)
                if nume and not (isinstance(c, ast.Name) and nume == fn):
                    out.add((rel, fn, nume))
                vizita(c, f2)
        vizita(arb, "<modul>")
    return out


def test_U758_forma_consumatorii_lantului():
    """Sursa (registrul) -> prag_intrastat (cota directă) -> analiza_flux -> intrastat_praguri (ambele fluxuri) -> rezumatul firmei și ruta.
    Un consumator nou (inclusiv prin alias sau prin `cota()` direct) schimbă mulțimea și face testul roșu până e urmărit aici."""
    assert _referinte_intrastat() == {
        ("core/common.py", "<modul>", "plafon_intrastat"),            # registrul (COTE) și eticheta (ETICHETE_COTE)
        ("core/intrastat.py", "prag_intrastat", "plafon_intrastat"),  # cota("plafon_intrastat", …) directă
        ("core/intrastat.py", "analiza_flux", "prag_intrastat"),
        ("core/uc_tenants.py", "intrastat_praguri", "analiza_flux"),  # de două ori: introduceri și expedieri
        ("core/uc_comun.py", "_construieste_contabil", "intrastat_praguri"),
        ("main.py", "intrastat_praguri", "intrastat_praguri"),
    }, sorted(_referinte_intrastat())


def test_U758_forma_anul_de_referinta_separat_de_vigoare():
    from core import common as c
    intrare = [x for x in c.COTE["plafon_intrastat"]]
    assert len(intrare) == 1, "un succesor nou al pragului cere probele limitelor lui"
    din, val, temei = intrare[0]
    assert din == _dt.date(2026, 1, 1) and str(temei.data_in) == "2026-02-01" and val == Decimal("1000000"), "anul de referință 2026 vs vigoarea 01.02.2026"
    with pytest.raises(c.PerioadaIndisponibila):
        c.cota("plafon_intrastat", _dt.date(2025, 12, 31))   # înaintea anului de referință: fără valoare (Ordinul INS 2353/2024 neadus, R112)
    for zi in (_dt.date(2026, 1, 15), _dt.date(2026, 2, 1), _dt.date(2026, 12, 15), _dt.date(2027, 1, 15)):
        assert c.cota("plafon_intrastat", zi)[0] == Decimal("1000000")
        with pytest.raises(c.ValoareCurentaNeconfirmata, match="ordin_1604_2025_intrastat_mo.txt"):
            c.cota_curenta("plafon_intrastat", zi)
        avert = c.citire_cu_forma("plafon_intrastat", zi)[2]
        assert "ordin_1604_2025_intrastat_mo.txt" in avert and "01.01.2026" in avert and zi.strftime("%d.%m.%Y") in avert, avert


def test_U758_forma_istoricul_valid_si_sursa_la_zi_fara_alerta():
    from core import common as c
    assert c.cota_curenta("impozit_dividend", _dt.date(2025, 6, 1))[0] == Decimal("0.10")
    assert c.citire_cu_forma("impozit_dividend", _dt.date(2025, 6, 1))[2] is None
    assert c.citire_cu_forma("tva_standard", _dt.date(2026, 12, 15))[2] is None


def test_U758_forma_celelalte_valori_refuzate_strict():
    """Raportul separat al celorlalte: pe E, la 15.12.2026, cheile registrului (fără constantele ancorate `modul.NUME`) refuzate strict sunt
    plafon_intrastat + 5; față de cele 8 din U757 lipsesc nominal facilitate_salariu_minim și plafon_facilitate_salariu_minim (succesor din
    01.01.2027, OUG 54/2026, adus în 17.5-Z25 — AC1042). Constantele ancorate refuzate (11, registrul complet) sunt în raport, separat."""
    from core import common as c
    refuzate = set()
    for k in [x for x in c.registru_complet() if "." not in x]:
        try:
            c.cota_curenta(k, _dt.date(2026, 12, 15))
        except c.ValoareCurentaNeconfirmata:
            refuzate.add(k)
        except c.PerioadaIndisponibila:
            pass
    assert refuzate == {"plafon_intrastat", "plafon_avans_decontare", "plafon_mijloc_fix", "plafon_sold_casa", "salariu_minim", "tichet_masa_plafon"}
    for k in ("facilitate_salariu_minim", "plafon_facilitate_salariu_minim"):
        assert c.cota_curenta(k, _dt.date(2026, 12, 15))[1].nr == 89 and any(t.nr == 54 for _d, _v, t in c.COTE[k])


@pytest.mark.xfail(strict=True, reason="C513: core/intrastat.py::prag_intrastat citește valoarea brută prin cota(), nu prin citire_cu_forma; avertismentul "
                   "sursei nu ajunge la rezultatul analiza_flux / intrastat_praguri (repararea cere core/intrastat.py, în afara listei permise a lotului de unelte)")
def test_U758_forma_avertismentul_ajunge_la_rezultat(monkeypatch):
    """Ocolirea prin valoare brută face testul roșu: consumatorul trebuie să treacă prin citirea cu formă, iar rezultatul să poarte avertismentul."""
    from core import common as c, intrastat
    chemari = []
    original = c.citire_cu_forma

    def spion(nume, la_data):
        chemari.append(nume)
        return original(nume, la_data)
    monkeypatch.setattr(c, "citire_cu_forma", spion)
    monkeypatch.setattr(intrastat, "citire_cu_forma", spion, raising=False)
    r = intrastat.analiza_flux({1: 10}, prag=None)
    assert chemari == ["plafon_intrastat"], "prag_intrastat a ocolit citirea cu formă"
    assert "ordin_1604_2025_intrastat_mo.txt" in (r.get("avertisment") or "")


# ── P6 • AC668 — notele corpusului: scanarea, consumatorii, propagarea până la citire (rece și la cald), încărcarea la cerere ───────────
import shutil  # noqa: E402
import subprocess  # noqa: E402


def note_si_consumatori(rad=_RAD):
    """-> {fișier cu notă (INDEX.json: «nota» sau act cu anexe incomplete): [chei din registrul complet al căror Temei îl citează]}."""
    from core import common as c
    idx = json.load(open(os.path.join(rad, "anaf_surse", "INDEX.json"), encoding="utf-8"))
    note = {f for f, m in idx["fisiere"].items() if m.get("nota")}
    for a in (idx.get("anexe") or {}).get("acte", {}).values():
        if a.get("stare") != "complet":
            note.update(a.get("fisiere_actului", []))
    cons = {}
    for k, intrari in c.registru_complet().items():
        for _d, _v, t in intrari:
            cons.setdefault(os.path.basename(getattr(t, "url", "") or ""), set()).add(k)
    return {f: sorted(cons.get(f, ())) for f in sorted(note)}


def test_U758_propagare_scanarea_notelor():
    """Pe E: 3 note + 1 act parțial (OPANAF 394/2017, anexa 2); niciunul nu are consumator în registru (notă orfană = fără Temei care o citește)."""
    assert note_si_consumatori() == {
        "hg_685_1999_norme_compensare_creante_datorii.html": [],
        "omfp_1802_2014.pdf": [],   # citit numai de scripts/plan_conturi_omfp.py (unealtă, nu valoare din registru)
        "opanaf_394_2017_d390_anexa2_instructiuni.txt": [],
        "oug_8_2009_acordarea_tichetelor_vacanta.html": [],
    }


_SONDA = ("import datetime as d, json\nfrom core import common as c\nr = {'lenes': c._FORME_CORPUS is None}\n"
          "v, t, a = c.citire_cu_forma('plafon_intrastat', d.date(2026, 12, 15))\nr['rece'] = a\nr['temei'] = t.avertisment_forma\n"
          "v, t, a = c.citire_cu_forma('plafon_intrastat', d.date(2026, 12, 15))\nr['cald'] = a\nprint(json.dumps(r))\n")
_ORFAN = "oug_8_2009_acordarea_tichetelor_vacanta.html"


def _copie(tmp_path, consumator=True, fara_nota=False, rupe=False):
    """Copie izolată pe disc (core/ și INDEX-ul corpusului); `consumator` = primul consumator al notei orfane, introdus prin registrul real
    (Temei-ul lui plafon_intrastat trimite la fișierul cu notă), nu prin marcaj în cache."""
    rad = tmp_path / "copie"
    shutil.copytree(os.path.join(_RAD, "core"), rad / "core", ignore=shutil.ignore_patterns("__pycache__", "test_*"))
    (rad / "anaf_surse").mkdir()
    for f in ("INDEX.json", "gen_index.py"):
        shutil.copy(os.path.join(_RAD, "anaf_surse", f), rad / "anaf_surse" / f)
    if consumator:
        p = rad / "core" / "common.py"
        s = p.read_text(encoding="utf-8")
        assert s.count('url="anaf_surse/ordin_1604_2025_intrastat_mo.txt"') == 1
        p.write_text(s.replace('url="anaf_surse/ordin_1604_2025_intrastat_mo.txt"', 'url="anaf_surse/%s"' % _ORFAN), encoding="utf-8")
    if fara_nota:
        p = rad / "anaf_surse" / "INDEX.json"
        idx = json.loads(p.read_text(encoding="utf-8"))
        idx["fisiere"][_ORFAN].pop("nota")
        p.write_text(json.dumps(idx), encoding="utf-8")
    if rupe:   # ruperea propagării: _forme_corpus nu mai citește nota din INDEX
        p = rad / "core" / "common.py"
        s = p.read_text(encoding="utf-8")
        assert s.count('if m.get("nota"):') == 1
        p.write_text(s.replace('if m.get("nota"):', 'if m.get("nota_"):'), encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(rad), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-c", _SONDA], cwd=str(rad), env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def propagare_ok(r, nota):
    """Avertismentul are sursa, nota și data citirii, identic la rece și la cald, pe citire și pe Temei; încărcarea rămâne la cerere."""
    return (r["lenes"] and r["rece"] is not None and r["rece"] == r["cald"] and ("nota sursei %s: %s" % (_ORFAN, nota)) in r["rece"]
            and ("nota sursei %s: %s" % (_ORFAN, nota)) in (r["temei"] or ""))


def test_U758_propagare(tmp_path):
    nota = json.load(open(os.path.join(_RAD, "anaf_surse", "INDEX.json"), encoding="utf-8"))["fisiere"][_ORFAN]["nota"]
    cu = _copie(tmp_path / "a")
    assert propagare_ok(cu, nota), cu
    fara_cons = _copie(tmp_path / "b", consumator=False)
    assert _ORFAN not in (fara_cons["rece"] or "") and fara_cons["lenes"], "controlul fără consumator a moștenit mesajul notei"
    fara_nota = _copie(tmp_path / "c", fara_nota=True)
    assert "nota sursei" not in (fara_nota["rece"] or ""), "nota eliminată a produs alarmă"
    rupt = _copie(tmp_path / "d", rupe=True)
    assert not propagare_ok(rupt, nota), "ruperea propagării nu e detectată"


@pytest.mark.xfail(strict=True, reason="C514: citire_cu_forma / Temei.avertisment_forma dau pentru o notă numai sursa și nota, fără data citirii și fără "
                   "limita valorii (repararea cere core/common.py, în afara listei permise a lotului de unelte)")
def test_U758_propagare_avertismentul_notei_are_data_si_limita(tmp_path):
    cu = _copie(tmp_path)
    assert "15.12.2026" in cu["rece"] and "valabil" in cu["rece"], cu["rece"]


# ── P11 • AC878 — memorarea pragului (core/expirare_cote.py::_PRAGURI, existentă din 17.5-Z4): observată, nu substituită ───────────────────
_SONDA_P11 = r'''
import datetime as dt, json, os, shutil, sys, types
from core import graf_temei as gt, expirare_cote as ec, common as c, reverificare as rv
from core import scan_pereche_act_articol as S
n = {"real": 0, "apel": 0}
o_real, o_apel = gt._construieste_graf, gt.construieste_graf
def r_(*a, **k):
    n["real"] += 1
    return o_real(*a, **k)
def a_(*a, **k):
    n["apel"] += 1
    return o_apel(*a, **k)
gt._construieste_graf, gt.construieste_graf = r_, a_      # observare: apelul trece la funcția reală, rezultatul nu se înlocuiește
def pas(f):
    b = dict(n)
    v = f()
    return [v, {k: n[k] - b[k] for k in n}]
t = c.COTE["tva_standard"][0][2]
o = {}
o["rece"] = pas(lambda: ec._prag_pentru("tva_standard", t))
o["cald"] = pas(lambda: ec._prag_pentru("tva_standard", t))
o["fara_memorare"] = pas(lambda: rv.categorie(t)["prag_luni"])
ec._PRAGURI.clear()
o["memorare_dezactivata"] = [pas(lambda: ec._prag_pentru("tva_standard", t)), (ec._PRAGURI.clear(), pas(lambda: ec._prag_pentru("tva_standard", t)))[1]]
o["alta_referinta"] = pas(lambda: ec._prag_pentru("impozit_profit", c.COTE["impozit_profit"][0][2]))
# eroare tranzitorie, apoi recuperare: None (podeaua globală) nememorat, apoi pragul real
ec._PRAGURI.clear()
orig_cat = rv.categorie
def cade(*a, **k):
    raise OSError("tranzitoriu")
rv.categorie = cade
o["eroare"] = pas(lambda: ec._prag_pentru("tva_standard", t))
rv.categorie = orig_cat
o["recuperare"] = pas(lambda: ec._prag_pentru("tva_standard", t))
# schimbarea datei în același proces (ceasul modulului, nu rezultatul)
class Zi(dt.date):
    @classmethod
    def today(cls):
        return dt.date(2030, 1, 1)
rv.datetime = types.SimpleNamespace(date=Zi, timedelta=dt.timedelta, datetime=dt.datetime)
o["data_noua_memorat"] = pas(lambda: ec._prag_pentru("tva_standard", t))
o["data_noua_la_rece"] = orig_cat(t)["prag_luni"]
rv.datetime = dt
# document cu alt conținut, aceeași mărime și același mtime (pe o copie, în directorul dat)
cop = os.path.join(sys.argv[1], "doc.html")
shutil.copy(S.document_tinta(t), cop)
st = os.stat(cop)
o_doc = S.document_tinta
S.document_tinta = lambda tt: cop
ec._PRAGURI.clear()
o["doc_inainte"] = pas(lambda: ec._prag_pentru("tva_standard", t))
b = bytearray(open(cop, "rb").read())
i = b.find(b"Articolul")
b[i:i + 9] = b"ARTICOLUL"
open(cop, "wb").write(bytes(b))
os.utime(cop, ns=(st.st_atime_ns, st.st_mtime_ns))
o["doc_aceeasi_marime_mtime"] = pas(lambda: ec._prag_pentru("tva_standard", t))
S.document_tinta = o_doc
print(json.dumps(o))
'''
_P11 = {}


def _p11(tmp_path_factory):
    if not _P11:
        d = tmp_path_factory.mktemp("p11")
        r = subprocess.run([sys.executable, "-c", _SONDA_P11, str(d)], cwd=_RAD, env=dict(os.environ, PYTHONPATH=_RAD),
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[-3000:]
        _P11.update(json.loads(r.stdout.strip().splitlines()[-1]))
    return _P11


def test_U758_cache(tmp_path_factory):
    """La rece (proces nou): N = 5 apeluri ale grafului memoizat, 1 construcție reală (graf_temei._CACHE pe rădăcină); la cald zero; același
    prag ca fără memorare; altă referință se recalculează; eroarea tranzitorie cade pe podeaua globală (None) fără să fie memorată și se
    recuperează; memorarea dezactivată (cache golit înaintea fiecărei citiri) face controlul «zero la cald» roșu."""
    o = _p11(tmp_path_factory)
    assert o["rece"][1] == {"real": 1, "apel": 5} and o["rece"][0] is not None
    assert o["cald"] == [o["rece"][0], {"real": 0, "apel": 0}]
    assert o["fara_memorare"][0] == o["rece"][0]
    dez = o["memorare_dezactivata"]
    assert dez[1][0] == o["rece"][0] and dez[1][1]["apel"] > 0, "fără memorare citirea a doua n-ar mai fi zero: controlul trebuie să fie roșu"
    assert o["alta_referinta"][1]["apel"] > 0
    assert o["eroare"][0] is None and o["recuperare"][0] == o["rece"][0] and o["recuperare"][1]["apel"] > 0


@pytest.mark.xfail(strict=True, reason="C515: cheia memorării (core/expirare_cote.py::_cheie_prag) nu conține data citirii și nici conținutul "
                   "documentului (numai mărimea și mtime): după schimbarea zilei sau a conținutului la aceeași mărime și același mtime, pragul "
                   "memorat rămâne cel vechi (repararea cere core/expirare_cote.py, în afara listei permise a lotului de unelte)")
def test_U758_cache_data_si_continutul_invalideaza(tmp_path_factory):
    o = _p11(tmp_path_factory)
    assert o["data_noua_memorat"][0] == o["data_noua_la_rece"], "data nouă: prag memorat %s, la rece %s" % (o["data_noua_memorat"][0], o["data_noua_la_rece"])
    assert o["doc_aceeasi_marime_mtime"][1]["apel"] > 0, "conținut nou la aceeași mărime și mtime: pragul nu s-a recalculat"


# ── P12 • AC887 — refolosirea bazei din poarta finală a predecesorului: implicit oprită, fiecare refuz cu motiv și cale nativă ──────────────
import refolosire_baza as RB  # noqa: E402

_C = "c" * 40
_LOT = "17.5-Z6"
_LF = "17_5_Z6"


def test_U758_refolosire_e_oprita_si_poarta_nu_o_cheama():
    assert RB.ACTIV is False and RB.decide([])["decizie"] == "nativ"
    for f in ("scripts/poarta_lot.sh", "scripts/poarta_rulare.py", "scripts/poarta_lib.py", "scripts/poarta_baza.py", "scripts/publica_lot.py"):
        assert "refolosire_baza" not in _text(f), "%s cheamă refolosirea înaintea activării" % f


def _intrare(cale, stare="A", mod_v=None, mod_n="100644", sha_n="n"):
    return (mod_v or ("000000" if stare == "A" else "100644"), mod_n, "v", sha_n, stare, cale)


_BLOB = {"v": b"lot,commit,pas\n17.5-Z6,%s,a.1\n" % _C.encode(), "n": b"\x89PNG\r\n\x1a\nxx"}


def _blob(over=None):
    d = dict(_BLOB, **(over or {}))
    return lambda sha: d[sha]


def test_U758_refolosire_filtrul_de_cai():
    cap = "docs/dovezi/%s/dupa/code/capturi/%s_dupa_a.1_%s.png" % (_LF, _LF, _C[:8])
    jur = "docs/dovezi/%s/jurnal_verificare.csv" % _LF
    bun = [_intrare("DEFICIENTE.md", "M", sha_n="v"), _intrare(cap), _intrare(jur, "M", sha_n="j")]
    jv = _BLOB["v"] + b"17.5-Z6,%s,a.2\n" % _C.encode()
    assert RB.filtru_cai(bun, _LOT, _C, _blob({"j": jv})) == []
    rele = {
        "cale .py": [_intrare("core/x.py", "M")],
        "manifest": [_intrare("scripts/plasa_16_2.manifest", "M")],
        "conftest": [_intrare("frontend_test/e2e/conftest.py", "M")],
        "baza.json": [_intrare("docs/dovezi/%s/baza.json" % _LF)],
        "ștergere": [_intrare("DECIZII.md", "D")],
        "executabil în dovezi": [_intrare(cap, mod_n="100755")],
        "legătură simbolică": [_intrare(cap, mod_n="120000")],
        "captură cu alt SHA": [_intrare(cap.replace(_C[:8], "deadbeef"))],
        "captură care nu e PNG": [_intrare(cap, sha_n="v")],
        "jurnal rescris": [_intrare(jur, "M", sha_n="j2")],
        "jurnal cu rând străin": [_intrare(jur, "M", sha_n="j3")],
    }
    blob = _blob({"j2": b"lot,commit,pas\n", "j3": _BLOB["v"] + b"17.5-Z5,%s,a.1\n" % _C.encode()})
    for ce, intrari in rele.items():
        assert RB.filtru_cai(intrari, _LOT, _C, blob), "filtrul admite: %s" % ce
    with pytest.raises(ValueError):
        RB.parseaza_raw_z(b":100644 100644 a b M\0DECIZII.md\0:000000 100644 0 c A\0")   # flux trunchiat


def test_U758_refolosire_identitatea_sursei():
    rows = [["17.5-Z6", "poarta_plasa", "inceput", "t", _C[:12], "-", "1", "1", ""],
            ["17.5-Z6", "publicare", "sfarsit", "t", "e" * 12, "publicat", "2", "2", "e=" + "e" * 40]]
    ver = ["VERDE %s lucru/x 2026 manifest=m completa lot=17.5-Z6" % _C]
    c, e, m = RB.identifica(_LOT, rows, ver, rad=_RAD)
    assert c == _C and e == "e" * 40 and any("strămoș" in x for x in m), "SHA-uri inexistente trec drept strămoș"
    c, e, m = RB.identifica(_LOT, rows, ver + ["VERDE %s lucru/x 2026 manifest=m completa lot=17.5-Z6 consolidat:reluare_punctuala nod=x" % _C], rad=_RAD)
    assert any("consolidat" in x for x in m), "reluarea consolidată trece"
    rows2 = rows + [["17.5-Z6", "poarta_plasa", "inceput", "t", _C[:12], "-", "3", "3", ""], ["17.5-Z6", "poarta_plasa", "sfarsit", "t", _C[:12], "infra", "3", "3", ""]]
    m = RB.identifica(_LOT, rows2, ver, rad=_RAD)[2]
    assert any("tentative" in x for x in m) and any("infra" in x for x in m), "a doua tentativă / infra trec"
    rows3 = [r for r in rows if r[1] != "publicare"]
    assert any("publicarea" in x for x in RB.identifica(_LOT, rows3, ver, rad=_RAD)[2])


def test_U758_refolosire_mediul_si_dovada(tmp_path):
    e = {k: "x" for k in RB.CHEI_IDENTITATE}
    assert RB.motive_identitate(dict(e), e) == []
    for k, ce in (("dump_sha256_dupa", "dump diferit"), ("profil_r12", "R12 diferit"), ("manifest_sha256", "manifest diferit"), ("ordinea_sha256", "ordine diferită")):
        assert any(k in m for m in RB.motive_identitate(dict(e, **{k: "y"}), e)), ce
    assert any("neidentificabilă" in m for m in RB.motive_identitate({k: v for k, v in e.items() if k != "profil_r12"}, e))
    d = tmp_path / "dovada"
    d.mkdir()
    (d / "poarta_e2e.xml").write_text('<testsuites><testsuite><testcase classname="e2e_a" name="test_x" time="1.25"/></testsuite></testsuites>')
    (d / "poarta_restaurare_e2e.log").write_text("[baza_test] restaurat în 89s\n")
    import hashlib as h
    sume = "".join("%s  %s\n" % (h.sha256((d / f).read_bytes()).hexdigest(), f) for f in ("poarta_e2e.xml", "poarta_restaurare_e2e.log"))
    (d / "SHA256SUMS").write_text(sume)
    jur = tmp_path / "jurnal.tsv"
    jur.write_text("t\tsalvare\t%s\n" % h.sha256((d / "SHA256SUMS").read_bytes()).hexdigest())
    assert RB.verifica_dovada(str(d), str(jur)) == []
    assert RB.verifica_dovada(str(d), str(tmp_path / "alt.tsv")), "dovadă fără rând în jurnalul independent"
    (d / "poarta_restaurare_e2e.log").write_text("[baza_test] restaurarea a eșuat\n")
    assert any("alterat" in m for m in RB.verifica_dovada(str(d), str(jur))), "dovadă alterată (restaurare eșuată rescrisă)"
    (d / "poarta_e2e.xml").write_text('<testsuites><testsuite><testcase classname="e2e_a"')
    assert any("alterat" in m or "trunchiat" in m for m in RB.verifica_dovada(str(d), str(jur))), "dovadă trunchiată"
    os.chmod(d / "SHA256SUMS", 0o755)
    (d / "poarta_e2e.xml").write_text('<testsuites><testsuite><testcase classname="e2e_a" name="test_x" time="1.25"/></testsuite></testsuites>')
    (d / "poarta_restaurare_e2e.log").write_text("[baza_test] restaurat în 89s\n")
    os.chmod(d / "poarta_e2e.xml", 0o755)
    assert any("executabil" in m for m in RB.verifica_dovada(str(d), str(jur)))


def test_U758_refolosire_comparatia_nod_cu_nod_si_duratele():
    def n(nume, r="trece", d=1.0, m=""):
        return {"nume": nume, "rezultat": r, "durata": d, "mesaj": m}
    nat = [n("a.py::t[1]"), n("a.py::t[2]"), n("b.py::u", d=2.5)]
    assert RB.compara(list(nat), nat) == {"lipsa": [], "surplus": [], "duplicate_ref": [], "duplicate_nat": [], "stare": [], "mesaje": [], "comune": 3}
    assert RB.compara(nat[:1] + nat[2:], nat)["lipsa"] == ["a.py::t[2]"], "parametru lipsă"
    assert RB.compara(nat + [nat[0]], nat)["duplicate_ref"] == ["a.py::t[1]"], "parametru dublat"
    assert RB.compara(nat + [n("c.py::supliment")], nat)["surplus"] == ["c.py::supliment"], "suplimentul exclusiv al candidatului"
    regresie = [nat[0], nat[1], n("b.py::u", "pica", m="assert 1 == 2")]
    assert RB.compara(nat, regresie)["stare"] == ["b.py::u"], "regresia reală injectată în nativ e păstrată"
    instabil = [n("a.py::t[1]", "pica", m="h.15")] + nat[1:]
    assert RB.compara(instabil, nat)["stare"] == ["a.py::t[1]"], "proba instabilă divergentă"
    d = RB.durate_pe_modul([n("a.py::t[1]", d=1.25), n("a.py::t[2]", d=1.5), n("b.py::u", d=2.0)])
    assert d == {"a.py": {"suma": 2.75, "rotunjit": 3}, "b.py": {"suma": 2.0, "rotunjit": 2}}


def test_U758_refolosire_cititorii_registrelor():
    assert RB.motive_cititori(set(), {}, None) == []
    m = RB.motive_cititori({"DEFICIENTE.md"}, {"frontend_test/e2e/conftest.py": ["DEFICIENTE.md"]}, None)
    assert m and "nu se poate izola" in m[0], "registru citit trecut fără înregistrarea citirilor"
    assert RB.motive_cititori({"DEFICIENTE.md"}, {}, {"PREDARE_LANT.md"}) == []
    assert RB.motive_cititori({"DEFICIENTE.md"}, {}, {"DEFICIENTE.md"})


# ── P2 • AC920 / C436 — incarcaListe: numai ultima cerere scrie în formular, indiferent de ordinea răspunsurilor ─────────────────────────────
#: rădăcina servită (implicit depozitul); o copie mutată a lui operatiuni_ecran.js se probează punând aici directorul copiei (dovada mutației)
_STATIC_U758 = os.environ.get("U758_RAD_STATIC") or _RAD

_MONTEAZA_OP = """async ([modUrl]) => {
  const m = await import(modUrl);
  document.body.innerHTML = '<div class="fereastra"><div id="mount"></div></div>';
  const corp = document.getElementById('mount');
  const nav = { inapoi(){}, setInapoi(){}, deschide(){}, mergi(titlu, f) { return f(corp); } };
  await m.ecranOperatiuni(corp, nav, { id: 1, regim_contabil: "dubla" }, {});
  return true;
}"""


@pytest.fixture(scope="module")
def browser_u758():
    import functools
    import http.server
    import socketserver
    import threading
    from playwright.sync_api import sync_playwright

    class _Srv(socketserver.TCPServer):
        allow_reuse_address = True

    srv = _Srv(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=_STATIC_U758))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pw = sync_playwright().start()
    br = pw.chromium.launch()
    try:
        yield br, srv.server_address[1]
    finally:
        br.close()
        pw.stop()
        srv.shutdown()


def _deschide_obiecte(br, port, retinute):
    from core.ceas_proba import pagina_cu_ceas_fix

    def h(route, request):
        if "ce=obiecte" in request.url:
            retinute.setdefault("magazie" if "tip=magazie" in request.url else "folosinta", []).append(route)
            return
        route.fulfill(status=200, content_type="application/json", body="{}")
    pg = pagina_cu_ceas_fix(br)
    pg.route("**/tenants/**", h)
    pg.goto("http://127.0.0.1:%d/static/" % port)
    pg.evaluate(_MONTEAZA_OP, ["/static/js/ecrane/operatiuni_ecran.js"])
    pg.locator("button[data-op='obiect_inv']").first.click()
    pg.wait_for_selector("#op-operatie")
    return pg


def _obiecte(lista):
    return json.dumps({"obiecte": [{"id": i, "denumire": d, "valoare": 100, "data": "2026-11-01"} for i, d in lista]})


@pytest.mark.parametrize("raspuns_vechi", ["succes", "eroare"])
def test_U758_ultima_cerere(browser_u758, raspuns_vechi):
    """A = «Dare în folosință» (lista din magazie), B = «Scoatere din folosință» (lista din folosință), cerute în ordinea A, B; se rezolvă întâi B,
    apoi A (cu succes sau cu eroare). Starea finală e a ultimei cereri: numai obiectul lui B, fără mesajul sau eroarea lui A."""
    br, port = browser_u758
    retinute = {}
    pg = _deschide_obiecte(br, port, retinute)
    try:
        pg.select_option("#op-operatie", "dare_folosinta")
        pg.wait_for_function("() => true")
        pg.select_option("#op-operatie", "scoatere")
        for _ in range(50):
            if retinute.get("magazie") and retinute.get("folosinta"):
                break
            pg.wait_for_timeout(100)
        assert retinute.get("magazie") and retinute.get("folosinta"), "cererile A și B n-au plecat amândouă: %s" % retinute
        retinute["folosinta"][-1].fulfill(status=200, content_type="application/json", body=_obiecte([(2, "Obiect B în folosință")]))
        pg.wait_for_timeout(300)
        if raspuns_vechi == "succes":
            retinute["magazie"][-1].fulfill(status=200, content_type="application/json", body=_obiecte([(1, "Obiect A din magazie")]))
        else:
            retinute["magazie"][-1].fulfill(status=500, content_type="application/json", body=json.dumps({"detail": "eroare A"}))
        pg.wait_for_timeout(500)
        sel = pg.locator("select[data-ce='obiect']").first
        optiuni = sel.locator("option").all_inner_texts()
        camp = pg.locator("#op-operatie").locator("xpath=ancestor::form[1]").first
        text = (camp.inner_text() if camp.count() else pg.inner_text("body"))
        assert any("Obiect B" in o for o in optiuni), optiuni
        assert not any("Obiect A" in o for o in optiuni), "răspunsul vechi (A) a scris în listă: %s" % optiuni
        assert "Lista nu s-a putut încărca" not in text and "Niciun obiect intrat" not in text, "mesajul cererii vechi (A) a ajuns pe ecran"
        assert pg.locator("#op-operatie").input_value() == "scoatere"
    finally:
        pg.context.close()


# ── P8 • AC683 — T08 (NIR -> recepție) și T32 (RIP -> registrul în partidă simplă), pe dumpul fixat, cu oracolul citit de arhitect din dump ────
#: oracolul (comanda U758, P8; snapshot_17_5_Z6_M2, SHA-256 152ddaf8…): T08 = tenant_9049, suma cantitate × preț de achiziție pe NIR
T08_SCHEMA, T08_ORACOL = "tenant_9049", {1: Decimal("550"), 2: Decimal("600"), 3: Decimal("550"), 4: Decimal("1000"), 5: Decimal("300"),
                                         6: Decimal("500"), 8: Decimal("500")}
T32_SCHEMA, T32_IDS = "tenant_9052", [1, 2, 13, 14]
T32_INCASARI, T32_PLATI, T32_SOLD = Decimal("101000.00"), Decimal("30300.00"), Decimal("70700.00")
MARTOR_FARA_RIP = "tenant_9049"


@pytest.fixture
def conn_u758():
    from core import db
    db.init_pool()
    c = db.pool().getconn()
    c.autocommit = False
    try:
        yield c
    finally:
        c.rollback()
        db.pool().putconn(c)


def _total_nir(conn, schema, nir_id):
    from core import stocuri_api
    with conn.cursor() as cur:
        cur.execute("SET LOCAL search_path TO %s, public" % schema)
    d = stocuri_api.nir_detaliu(conn, schema, nir_id)
    linii = d.get("linii") or d.get("articole") or []
    return sum((Decimal(str(x.get("cantitate") or 0)) * Decimal(str(x.get("pret_achizitie") or x.get("pret_unitar") or 0)) for x in linii), Decimal("0"))


def test_U758_trasee_T08_receptia(conn_u758):
    totaluri = {n: _total_nir(conn_u758, T08_SCHEMA, n) for n in T08_ORACOL}
    assert totaluri == T08_ORACOL and sum(totaluri.values()) == Decimal("4000"), totaluri
    with conn_u758.cursor() as cur:   # ștergerea liniei relevante (în tranzacție, anulată) schimbă rezultatul și e detectată
        cur.execute("DELETE FROM %s.nir_linii WHERE id = (SELECT min(id) FROM %s.nir_linii WHERE nir_id = 1)" % (T08_SCHEMA, T08_SCHEMA))
    assert _total_nir(conn_u758, T08_SCHEMA, 1) != T08_ORACOL[1]


def test_U758_trasee_T32_registrul(conn_u758):
    from core import rip_api
    with conn_u758.cursor() as cur:
        cur.execute("SELECT id, EXTRACT(YEAR FROM data_operatiune)::int FROM %s.rip_operatiuni WHERE status = 'validata' ORDER BY id" % T32_SCHEMA)
        r = cur.fetchall()
    assert [x[0] for x in r] == T32_IDS and len({x[1] for x in r}) == 1, r
    an = r[0][1]
    reg = rip_api.lista(conn_u758, T32_SCHEMA, an, status="validata")
    assert [o["id"] for o in reg["operatiuni"]] == T32_IDS
    assert (Decimal(reg["total_incasari"]), Decimal(reg["total_plati"]), Decimal(reg["sold"])) == (T32_INCASARI, T32_PLATI, T32_SOLD)
    assert T32_SOLD == T32_INCASARI - T32_PLATI   # sold final = inițial (0, primul an) + încasări − plăți validate
    reg2 = rip_api.lista(conn_u758, T32_SCHEMA, an, status="validata")
    assert reg2["sold"] == reg["sold"] and len(reg2["operatiuni"]) == 4, "citirea repetată dublează"
    martor = rip_api.lista(conn_u758, MARTOR_FARA_RIP, an, status="validata")
    assert martor["operatiuni"] == [] and Decimal(martor["sold"]) == 0, "izolarea: firma martor fără date are rânduri"
    with conn_u758.cursor() as cur:
        cur.execute("DELETE FROM %s.rip_operatiuni WHERE id = %s" % (T32_SCHEMA, T32_IDS[0]))
    assert Decimal(rip_api.lista(conn_u758, T32_SCHEMA, an, status="validata")["sold"]) != T32_SOLD


# ── P9 • AC701 / C416 — invalidarea pe firmă: sursa firmei A invalidează aspectul dependent al lui A, nu firma B ─────────────────────────────
def dependente_neacoperite(masurate, declarate, neurmarite=()):
    """PURĂ. Tabelele citite efectiv (măsurate) care nu sunt nici declarate, nici declarate neurmărite -> sub-invalidare."""
    return sorted(set(masurate) - set(declarate) - set(neurmarite))


def test_U758_invalidare_dependenta_omisa_e_prinsa():
    from core import supervizor_cache as SC
    from core import firma_rezumat as FR
    masurat = set(FR.ASPECTE["plan_conturi"]["tabele"]) | {"facturi"}
    assert dependente_neacoperite(masurat, FR.ASPECTE["plan_conturi"]["tabele"]) == ["facturi"]
    assert dependente_neacoperite(SC.TABELE_TENANT, SC.TABELE_TENANT) == []
    omis = tuple(t for t in SC.TABELE_TENANT if t != "facturi")
    assert dependente_neacoperite(SC.TABELE_TENANT, omis, SC.NEURMARITE) == ["facturi"], "dependența omisă artificial n-a fost prinsă"


def test_U758_invalidare(conn_u758):
    from core import firma_rezumat as FR
    with conn_u758.cursor() as cur:
        cur.execute("SELECT id, schema_name FROM public.tenants WHERE schema_name IN (%s, %s)", (T08_SCHEMA, T32_SCHEMA))
        tid = {s: i for i, s in cur.fetchall()}
    a, b = tid[T08_SCHEMA], tid[T32_SCHEMA]
    asp = ("plan_conturi", "salariati")
    va0, vb0 = FR.versiuni_aspecte(conn_u758, a, asp), FR.versiuni_aspecte(conn_u758, b, asp)
    with conn_u758.cursor() as cur:
        cur.execute("INSERT INTO %s.plan_conturi (simbol, denumire) VALUES ('9999U758', 'probă U758')" % T08_SCHEMA)
    va1, vb1 = FR.versiuni_aspecte(conn_u758, a, asp), FR.versiuni_aspecte(conn_u758, b, asp)
    assert va1["plan_conturi"] > va0["plan_conturi"], "sursa firmei A nu a invalidat aspectul dependent"
    assert va1["salariati"] == va0["salariati"], "aspectul independent al lui A a fost invalidat"
    assert vb1 == vb0, "scrierea în firma A a invalidat firma B"
    with conn_u758.cursor() as cur:
        cur.execute("SELECT count(*) FROM %s.plan_conturi" % T08_SCHEMA)
        direct = cur.fetchone()[0]
    assert FR.ASPECTE["plan_conturi"]["calcul"](conn_u758, T08_SCHEMA) == {"conturi": direct}, "recalcularea diferă de citirea directă"
