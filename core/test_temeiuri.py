# -*- coding: utf-8 -*-
"""Gardul temeiurilor (PASUL 4): impune forma canonica de citare a REGULILOR de validator din
CLAUDE.md §3.1, pe ce e MARCAT ca regula (optiunea A - nu ghiceste din forma tokenului; codurile
bare = randuri de declaratie, NU se cer).

ACOPERA: `regula <cod>` trebuie sa fie `DUK regula <cod>` sau `eFactura regula <cod>` (cod = litera
+ cifra: A91b, R28, F10_68, BR-RO-100). Distinctiv, nu apare in proza -> robust.

ACOPERA si [17.5-A5, AC644] citarea STRUCTURII ANAF: referinta normativa e delimitata de propozitia explicativa
printr-un marcaj (textul cu majuscule de la `core.temeiuri._STRUCTURA_MARCAJ`); un text marcat are forma canonica
<marcaj> <formular> <versiune> (anaf_surse/<fisier existent>) — `core.temeiuri.incalcari_structura`. Proza
('de verificat in structura oficiala D300') nu poarta marcajul si nu se judeca. Inventarul: docs/dovezi/17_5_A5/AC644_citari_structura.tsv.

NU acopera (raportat, nu fortat):
- forma NORMATIVA (`<TIP> <nr>/<an>`): intra dupa normalizarea celor 113 citari (PASUL 3 rest).

Escape hatch: o linie care contine `# TEMEI LIBER: <motiv>` e exceptata."""
import re
import pathlib

_RAD = pathlib.Path(__file__).resolve().parent.parent
# cod real de regula: litera(e) + cifra (A91b, R28, R11b, F10_68) sau EN16931 (BR-RO-100).
# Case: re.IGNORECASE la finditer e GLOBAL (al 3-lea arg pozitional) -> se aplica si lui _COD,
# deci [A-Z] prinde si minuscule; "regula a91b" e prins la fel ca "regula A91b". Proza fara cifra
# ("regula fiscala", "regula de aur") tot NU se prinde (lipseste \d) - selectia e structurala.
_COD = r"(?:[A-Z][A-Za-z0-9]*\d[A-Za-z0-9_]*|BR-[A-Z]{1,3}-\d+)"


def _incalcari_temei(text):
    """[(linie, motiv, continut)] - citari de `regula <cod>` in forma NEcanonica (fara prefixul
    validatorului). Codurile bare fara 'regula' = randuri de declaratie, NU se raporteaza."""
    viol = []
    for i, line in enumerate(text.splitlines(), 1):
        if "TEMEI LIBER" in line:            # escape hatch adnotat
            continue
        for m in re.finditer(r"\bregul[aăi]\s+(%s)\b" % _COD, line, re.IGNORECASE):
            if not re.search(r"(?:DUK|eFactura)\s+$", line[:m.start()]):
                viol.append((i, "regula '%s' fara prefix 'DUK regula'/'eFactura regula'" % m.group(1),
                             line.strip()))
    return viol


def test_temeiuri_reguli_validator_canonice():
    """Nicio citare `regula <cod>` fara prefix DUK/eFactura in core/*.py."""
    rap = []
    for f in sorted(_RAD.glob("core/*.py")):
        if f.name == "test_temeiuri.py":
            continue  # contine mostre cu incalcari intentionate (testul de mutatie)
        for (ln, motiv, cont) in _incalcari_temei(f.read_text(encoding="utf-8", errors="replace")):
            rap.append("%s:%d %s | %s" % (f.name, ln, motiv, cont[:80]))
    assert not rap, "citari de regula necanonice (vezi CLAUDE.md §3.1):\n" + "\n".join(rap)


def test_gard_temeiuri_prinde_si_tace():
    """Mutatie pe gard, ambele sensuri: prinde forma necanonica, tace pe cea canonica + escape hatch."""
    # PRINDE (necanonic):
    assert _incalcari_temei("    # dovedit prin regula A91b pe validator"), "nu prinde 'regula A91b' bare"
    assert _incalcari_temei("    # regula BR-RO-100 (validator ANAF)"), "nu prinde 'regula BR-RO-100' bare"
    assert _incalcari_temei("    # dovedit prin regula a91b minuscula"), "nu prinde codul cu minuscula (IGNORECASE e global)"
    # TACE (canonic sau irelevant):
    assert not _incalcari_temei("    # DUK regula A91b pe validator"), "fals-pozitiv pe 'DUK regula'"
    assert not _incalcari_temei("    # eFactura regula BR-RO-100 (RO-CIUS)"), "fals-pozitiv pe 'eFactura regula'"
    assert not _incalcari_temei("    # regula de aur: verifica la sursa"), "fals-pozitiv pe 'regula' + cuvant fara cifra"
    # [17.5-A5, AC643] atribuirea corectata: TOTAL TAXA DEDUSA e R32 (structura D300 A10.0.0, rd.34 / formular OPANAF 174/2026 rd.35); R28 e subtotalul
    assert not _incalcari_temei("    # R32 = randul TOTAL TAXA DEDUSA (D300)"), "fals-pozitiv pe cod bare (rand)"
    assert not _incalcari_temei("    # de verificat in structura oficiala D300"), "fals-pozitiv pe proza (structura)"
    # ESCAPE HATCH:
    assert not _incalcari_temei("    # regula A91b  # TEMEI LIBER: mostra didactica"), "escape hatch ignorat"


def test_temeiuri_gaseste_act_pe_forme_partiale():
    """`gaseste` prinde ACTUL si in citarile cu articol (cauti actul, nu potrivirea exacta) si
    populeaza functia care contine fiecare linie (prin ast)."""
    from core import temeiuri
    hits = temeiuri.gaseste("OUG 89/2025")
    assert hits, "OUG 89/2025 negasit (ar trebui in salarizare)"
    assert any("art.III" in h["context"] for h in hits), "nu prinde forma partiala cu articol (art.III)"
    assert all(isinstance(h["functie"], str) and h["functie"] for h in hits), "functia nepopulata"


def test_temeiuri_gaseste_regula_si_gol():
    from core import temeiuri
    hits = temeiuri.gaseste("A91b")
    assert hits and any("DUK regula A91b" in h["context"] for h in hits), "nu gaseste regula validator canonizata"
    # query construit prin concatenare: forma UNITA nu apare in sursa (nici in acest test) -> [] real
    absent = "OUG-" + "inexistent-" + "77zz/1899"
    assert temeiuri.gaseste(absent) == [], "gaseste ceva pe un act inexistent"


# ── [17.5-A5, AC644] gardul citarii structurii ANAF ──────────────────────────────────────────────────────────────────────────────────
#: citarile marcate NEcanonice ramase in fisiere din afara listei permise a lotului 17.5-A5 (core/d205.py, d301.py, d390.py, test_d390.py:
#: formularul fara versiune / sursa in afara corpusului); inventarul nominal: docs/dovezi/17_5_A5/AC644_citari_structura.tsv. Numarul nu
#: poate creste (o citare noua necanonica pica) si nu poate ramane mai mare decat realitatea (o canonizare scade baza).
_STRUCTURA_PRELUATE = {"d205.py": 5, "d301.py": 1, "d390.py": 1, "test_d390.py": 1}


def test_citari_structura_anaf_canonice():
    """Fiecare citare marcata a structurii ANAF din core/*.py are formular, versiune si sursa reala din anaf_surse/."""
    from core.temeiuri import incalcari_structura
    numar, rap = {}, []
    for f in sorted(_RAD.glob("core/*.py")):
        if f.name in ("temeiuri.py", "test_temeiuri.py"):
            continue   # definitia gardului si mostrele lui
        v = incalcari_structura(f.read_text(encoding="utf-8", errors="replace"), _RAD)
        if v:
            numar[f.name] = len(v)
        if len(v) > _STRUCTURA_PRELUATE.get(f.name, 0):
            rap += ["%s:%d %s | %s" % (f.name, ln, motiv, cont[:90]) for ln, motiv, cont in v]
    assert not rap, "citari marcate ale structurii ANAF necanonice:\n" + "\n".join(rap)
    stale = ["%s: acum %d < %d" % (f, numar.get(f, 0), n) for f, n in _STRUCTURA_PRELUATE.items() if numar.get(f, 0) < n]
    assert not stale, "inventarul preluat e mai mare decat realitatea (scade _STRUCTURA_PRELUATE): " + "; ".join(stale)


def test_gard_structura_prinde_si_tace():
    """Mutatie pe gardul structurii, ambele sensuri, si martorii prefixului de regula (R28)."""
    from core.temeiuri import incalcari_structura as st
    # PRINDE: citare marcata fara versiune / fara formular / fara sursa / cu sursa inexistenta
    assert st("    # ANAF structura D300 (anaf_surse/d300_struct_anaf.txt)"), "nu prinde citarea marcata fara versiune"
    assert st("    # dupa ANAF structura oficiala"), "nu prinde citarea marcata fara formular"
    assert st("    # ANAF structura D300 A10.0.0, structura_D300.pdf"), "nu prinde citarea fara sursa din corpus"
    assert st("    # ANAF structura D300 A10.0.0 (anaf_surse/nu_exista_A5.txt)"), "nu prinde sursa inexistenta"
    # TACE: citarea canonica si propozitia explicativa
    assert not st("    # ANAF structura D300 A10.0.0 (anaf_surse/d300_struct_anaf.txt)"), "fals-pozitiv pe citarea canonica"
    assert not st("    # de verificat in structura oficiala D300"), "fals-pozitiv pe proza explicativa"
    assert not st("    # ANAF structura D300 (mostra)  # TEMEI LIBER: mostra didactica"), "escape hatch ignorat"
    # martorii regulii de validator (gardul vecin): «regula R28» = 1 incalcare, «DUK regula R28» = 0
    assert len(_incalcari_temei("    # regula R28")) == 1
    assert _incalcari_temei("    # DUK regula R28") == []
