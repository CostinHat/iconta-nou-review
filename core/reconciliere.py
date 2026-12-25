# -*- coding: utf-8 -*-
"""Reconciliere bancară — matching linii extras pe facturi deschise.

Motor pur: nu atinge DB. Primește linii de extras (din banca_parser.parse_extras,
îmbogățite cu cui via banca.extrage_cui) și facturi deschise ca liste de dict.

Factură deschisă: {"id", "tert_cui", "directie" ('emisa'/'primita'),
                   "data_emitere" (date/str sortabil), "sold" (Decimal/float)}
Linie extras:     {"suma" (>0), "tip" ('incasare'/'plata'), "cui" (str|None),
                   "descriere", "data"}

Rezultat per linie: {"status": 'verde'|'galben'|'rosu',
                     "alocari": [{"factura_id", "suma"}],
                     "motiv": str}
verde  = match exact (o factură sau combinație cu sumă identică)
galben = alocare parțială / FIFO (necesită confirmare atentă)
rosu   = fără CUI sau fără facturi deschise ale partenerului
"""
from core import afirmatii as _af  # [P8] absenta spune UNDE s-a cautat
from core.unde import Unde as _Unde  # [P8] domeniul e LINIA, nu o luna
from decimal import Decimal
from itertools import combinations
import re

from core.common import cate as _cate
from core.pdf_util import bani as _bani
# [lotul 11, decizia Costin 10.3 pct.4, clasa „normalizare locală a CUI”] partenerul liniei de extras / al facturii = codul fiscal în
# forma păstrată (`cui_forma.stocare`). Înainte: `_norm_cui`, cu `.replace("RO", "")` — scotea „RO” de oriunde, iar spațiile din
# mijloc („185 47290”) rămâneau, deci același partener nu se mai potrivea.
from core import cui_forma as _forma_cui

TOLERANTA = Decimal("0.01")
MAX_COMBO = 4  # max facturi într-o combinație exactă


def _d(v):
    return v if isinstance(v, Decimal) else Decimal(str(v))


def facturi_partener(facturi_deschise, cui, tip):
    """Facturile deschise ale partenerului cu CUI dat, pe direcția potrivită tipului.
    incasare -> emise; plata -> primite. Sortate crescător după data_emitere (FIFO)."""
    cui = _forma_cui.stocare(cui)
    if not cui:
        return []
    directie = "emisa" if tip == "incasare" else "primita"
    rez = [f for f in facturi_deschise
           if _forma_cui.stocare(f.get("tert_cui")) == cui
           and f.get("directie") == directie
           and _d(f.get("sold", 0)) > TOLERANTA]
    return sorted(rez, key=lambda f: (str(f.get("data_emitere") or ""), f["id"]))


def _match_exact_una(suma, facturi):
    for f in facturi:
        if abs(_d(f["sold"]) - suma) <= TOLERANTA:
            return f
    return None


def _match_combo(suma, facturi):
    """Combinație de 2..MAX_COMBO facturi cu sumă exactă. Preferă seturile mai mici,
    apoi facturile mai vechi (facturi e deja FIFO)."""
    if len(facturi) > 12:  # limită anti-exploziv; peste, doar FIFO
        facturi = facturi[:12]
    for n in range(2, min(MAX_COMBO, len(facturi)) + 1):
        for combo in combinations(facturi, n):
            if abs(sum(_d(f["sold"]) for f in combo) - suma) <= TOLERANTA:
                return list(combo)
    return None


def _alocare_fifo(suma, facturi):
    """Alocă suma FIFO pe facturi; ultima poate fi parțială. Întoarce (alocari, rest)."""
    alocari, rest = [], suma
    for f in facturi:
        if rest <= TOLERANTA:
            break
        sold = _d(f["sold"])
        parte = min(sold, rest)
        alocari.append({"factura_id": f["id"], "suma": parte})
        rest -= parte
    return alocari, rest


def _directie(tip):
    return "emisa" if tip == "incasare" else "primita"


def numar_in_descriere(serie, numar, descriere):
    """PURĂ. [lotul 12, deficiența 480] Seria și numărul facturii („F1A 7”) scrise în descrierea liniei: seria, apoi numărul de ordine în
    serie (`pdf_util.numar_in_serie`), cu separatorii obișnuiți sau „nr.” între ele și zerourile din față permise — „factura F1A7”,
    „F1A-0007”, „fact. F1A nr. 7”. Numărul întreg, nu o bucată: „F1A77” / „F1A17” nu sunt F1A 7. Fără serie nu se caută (un „7” singur
    ar fi oricare număr din descriere)."""
    from core.pdf_util import numar_in_serie
    sr, n = str(serie or "").strip().upper(), numar_in_serie(serie, numar)
    if not sr or sr == "-" or n is None:
        return False
    tipar = r"(?<![0-9A-Z])" + re.escape(sr) + r"[\s\-/._]*(?:NR\.?\s*)?0*" + str(n) + r"(?![0-9])"
    return re.search(tipar, str(descriere or "").upper()) is not None


def _alfanum(v):
    """Literele și cifrele textului, cu majuscule, fără spații și separatori („TEST 00427” -> „TEST00427”)."""
    return re.sub(r"[^0-9A-Z]", "", str(v or "").upper())


def numar_complet_in_descriere(serie, numar, descriere):
    """PURĂ. [17.5-K1, AC505, sesizarea 3576/6] Numărul ÎNTREG al facturii (seria lipită de număr, cum vine din e-Factura: „SERIE00123”, sau
    seria și numărul) scris în descriere cu spații ori separatori între bucăți („Plat factura SERIE 00123”, „SERIE-00123”). Spațiile și
    separatorii se scot; seria și zerourile scrise rămân (zerourile din număr sunt ale numărului: „TEST 427” nu e „TEST00427”). Cel puțin 5
    caractere, cu litere ȘI cifre (un număr scurt ar găsi orice); după el nu urmează altă cifră."""
    ident = _alfanum(("" if str(serie or "").strip() in ("", "-") else str(serie)) + str(numar or ""))
    if len(ident) < 5 or not re.search(r"[A-Z]", ident) or not re.search(r"[0-9]", ident):
        return False
    text = _alfanum(descriere)
    i = text.find(ident)
    while i >= 0:
        dupa = text[i + len(ident):i + len(ident) + 1]
        if not dupa.isdigit():
            return True
        i = text.find(ident, i + 1)
    return False


def facturi_dupa_numar(facturi_deschise, descriere, tip, complet=False):
    """[480] Facturile deschise, pe direcția liniei, al căror număr (cu seria) e scris în descriere — FIFO. [17.5-K1, AC505] `complet=True`:
    numărul întreg, cu seria lipită (`numar_complet_in_descriere`), pentru facturile pe care regula seriei nu le găsește."""
    potrivit = numar_complet_in_descriere if complet else numar_in_descriere
    rez = [f for f in facturi_deschise if f.get("directie") == _directie(tip) and _d(f.get("sold", 0)) > TOLERANTA
           and potrivit(f.get("serie"), f.get("numar"), descriere)]
    return sorted(rez, key=lambda f: (str(f.get("data_emitere") or ""), f["id"]))


def facturi_dupa_referinta(facturi_deschise, linie):
    """PURĂ. [17.5-Z4, AC872] Plata fără cod fiscal, cu referința documentului: facturile deschise, pe direcția liniei, al căror număr
    (fără serie, cel puțin 4 litere și cifre, cu o cifră) e scris ca un întreg în referința ori în descrierea liniei și care au fost emise
    până la data plății (o factură de după plată nu e eligibilă) — în ordinea datei."""
    text = (str(linie.get("referinta") or "") + " " + str(linie.get("descriere") or "")).upper()
    data = str(linie.get("data") or "")[:10]
    rez = []
    for f in facturi_deschise:
        nr = str(f.get("numar") or "").strip().upper()
        if (f.get("directie") != _directie(linie.get("tip")) or _d(f.get("sold", 0)) <= TOLERANTA or len(_alfanum(nr)) < 4
                or not re.search(r"[0-9]", nr)):
            continue
        if not re.search(r"(?<![0-9A-Z])" + re.escape(nr) + r"(?![0-9A-Z])", text):
            continue
        if data and str(f.get("data_emitere") or "")[:10] > data:
            continue
        rez.append(f)
    return sorted(rez, key=lambda f: (str(f.get("data_emitere") or ""), f["id"]))


def cod_partener_in_descriere(facturi_deschise, descriere, tip):
    """[480] Codul fiscal al unui partener cu facturi deschise pe direcția liniei, scris în descriere — și codul de TVA al unui partener
    din alt stat („DE136695976”), pe care `banca.extrage_cui` nu-l citește (caută numai „RO…” / „CUI …”). Codurile vin din facturi, nu
    dintr-o listă de formate; în descriere se caută ca un întreg (nu o bucată dintr-un cuvânt sau număr mai lung), cu spațiile din
    interiorul codului permise („DE 136695976”) și, la codul românesc, cu „RO” în față. Un singur partener găsit -> codul lui; niciunul
    sau mai mulți -> None."""
    text = str(descriere or "").upper()
    gasite = set()
    for f in facturi_deschise:
        c = _forma_cui.stocare(f.get("tert_cui"))
        if not c or len(c) < 6 or f.get("directie") != _directie(tip):
            continue
        cod = re.escape(c[0]) + "".join(r"\s?" + re.escape(ch) for ch in c[1:])
        if re.search(r"(?<![0-9A-Z])" + (r"(?:RO\s?)?" if c.isdigit() else "") + cod + r"(?![0-9A-Z])", text):
            gasite.add(c)
    return gasite.pop() if len(gasite) == 1 else None


def _numite_integral(suma, numite, eligibile):
    """PURĂ. Mai multe facturi numite în descriere, toate ale plătitorului, iar suma liniei e exact restul lor împreună: plata le stinge pe
    toate. Orice altă sumă rămâne la alegerea contabilului."""
    return (len(numite) > 1 and len(eligibile) == len(numite)
            and len({str(f.get("moneda") or "RON").upper() for f in eligibile}) == 1
            and sum((_d(f.get("sold", 0)) for f in eligibile), Decimal(0)) == suma)


def potriveste_linie(linie, facturi_deschise):
    """Matching pentru o linie de extras. Vezi docstring modul pentru contract.
    [lotul 12, deficiența 480] Când CUI-ul din descriere nu duce la nicio factură deschisă (sau lipsește), se caută întâi numărul facturii
    scris în descriere („factura F1A7”), apoi codul fiscal al unui partener cu facturi deschise (și codul de TVA al altui stat)."""
    if linie.get("sens_invers"):
        return dict(_af.afirmatie(
            "absenta_observatie", "reconciliere extras", "operațiune bancară în sens invers",
            surse_consultate="sensul liniei și monografia bancară"), status="rosu", alocari=[])
    suma = _d(linie.get("suma", 0)).copy_abs()
    cui = _forma_cui.stocare(linie.get("cui"))
    facturi = facturi_partener(facturi_deschise, cui, linie.get("tip")) if cui else []
    if facturi:
        descriere = linie.get("descriere")
        tip = linie.get("tip")
        referinte = {f["id"]: f for complet in (False, True)
                     for f in facturi_dupa_numar(facturi_deschise, descriere, tip, complet=complet)}
        if referinte:
            eligibile = [f for f in referinte.values() if f in facturi
                         and (str(f.get("moneda") or "RON").upper() != "RON") == bool(linie.get("valuta"))
                         and (not linie.get("data") or not f.get("data_emitere") or str(f["data_emitere"]) <= str(linie["data"]))]
            if _numite_integral(suma, list(referinte.values()), eligibile):
                return _pe_facturi(suma, sorted(eligibile, key=lambda f: (str(f.get("data_emitere") or ""), f["id"])), cui,
                                   "referințele facturilor din descriere")
            if len(referinte) != 1 or len(eligibile) != 1:
                return dict(_af.afirmatie("fapt", "reconciliere extras", "Referință ambiguă sau incompatibilă: alege factura.",
                                          unde=_Unde("linie_extras", cui, str(suma)),
                                          temei_completitudine="documentele deschise numite în descriere"), status="rosu", alocari=[])
            return _pe_facturi(suma, eligibile, cui, "referința facturii din descriere")
    if not facturi:
        dupa_nr = facturi_dupa_numar(facturi_deschise, linie.get("descriere"), linie.get("tip"))
        if dupa_nr:
            factura = dupa_nr[0]
            moneda = (factura.get("moneda") or "RON").upper()
            # [deficiența 480] codul de TVA străin din descriere poate fi altul decât cel din fișa aceluiași client; codul unei alte firme din
            # România rămâne incompatibil (AC917)
            strain = bool(re.match(r"[A-Z]{2}", str(cui or "")) and re.match(r"[A-Z]{2}", str(_forma_cui.stocare(factura.get("tert_cui")) or "")))
            incompatibila = ((cui and not strain and _forma_cui.stocare(factura.get("tert_cui")) != cui) or
                             (moneda != "RON") != bool(linie.get("valuta")) or
                             (linie.get("data") and factura.get("data_emitere") and str(factura["data_emitere"]) > str(linie["data"])))
            if incompatibila or (len(dupa_nr) != 1 and not (
                    len({(_forma_cui.stocare(f.get("tert_cui")), str(f.get("moneda") or "RON").upper()) for f in dupa_nr}) == 1
                    and not any(linie.get("data") and f.get("data_emitere") and str(f["data_emitere"]) > str(linie["data"]) for f in dupa_nr)
                    and _numite_integral(suma, dupa_nr, dupa_nr))):
                return dict(_af.afirmatie("fapt", "reconciliere extras", "Referință ambiguă sau incompatibilă: alege factura.",
                                          unde=_Unde("linie_extras", cui or "număr factură", str(suma)),
                                          temei_completitudine="documentele deschise numite în descriere"), status="rosu", alocari=[])
            from core.pdf_util import serie_nr
            et = ", ".join(serie_nr(f.get("serie"), f.get("numar")).replace(" nr. ", " ") for f in dupa_nr)
            return _pe_facturi(suma, dupa_nr, cui or "număr factură", "numărul facturii din descriere (%s)" % et)
        complet = [f for f in facturi_dupa_numar(facturi_deschise, linie.get("descriere"), linie.get("tip"), complet=True)
                   if (not cui or _forma_cui.stocare(f.get("tert_cui")) == cui)
                   and (str(f.get("moneda") or "RON").upper() == "RON") != bool(linie.get("valuta"))]   # același partener și aceeași monedă
        if complet:
            # [17.5-K1, AC505] numărul întreg al facturii, scris cu spații sau separatori: o singură factură deschisă, la suma liniei, se
            # leagă; același număr pe mai multe facturi deschise ori altă sumă = alegerea contabilului (nicio alocare propusă)
            from core.pdf_util import serie_nr
            et = ", ".join(serie_nr(f.get("serie"), f.get("numar")).replace(" nr. ", " ") for f in complet)
            unde = _Unde("linie_extras", "număr factură", "suma %s" % suma)
            if len(complet) > 1:
                return dict(_af.afirmatie("fapt", "reconciliere extras", "numărul din descriere (%s) e pe %s deschise: alege factura"
                                          % (et, _cate(len(complet), "factură", "facturi")), unde=unde,
                                          temei_completitudine="facturile deschise numite în descriere, pe direcția liniei"),
                            status="rosu", alocari=[])
            if abs(_d(complet[0]["sold"]) - suma) > TOLERANTA:
                return dict(_af.afirmatie("fapt", "reconciliere extras", "numărul din descriere (%s) e al unei facturi cu alt rest de plată "
                                          "(%s lei): alege factura" % (et, _d(complet[0]["sold"])), unde=unde,
                                          temei_completitudine="factura numită în descriere, la suma ei"),
                            status="rosu", alocari=[])
            return _pe_facturi(suma, complet, cui or "număr factură", "numărul facturii din descriere (%s)" % et)
        if not cui:
            ref = facturi_dupa_referinta(facturi_deschise, linie)
            if ref:
                # [17.5-Z4, AC872] referința documentului, fără cod fiscal: o singură factură eligibilă la suma liniei se propune; mai
                # multe facturi cu același număr = ambiguitate, nicio alocare automată (contabilul alege dintre cele numite)
                from core.pdf_util import serie_nr
                et = "; ".join("%s · %s · %s" % (serie_nr(f.get("serie"), f.get("numar")).replace(" nr. ", " "), f.get("tert_nume") or "",
                                                 str(f.get("data_emitere") or "")[:10]) for f in ref)
                unde = _Unde("linie_extras", "referința documentului", "suma %s" % suma)
                if len(ref) > 1:
                    return dict(_af.afirmatie("fapt", "reconciliere extras", "referința %s e pe %s emise până la data plății: alege factura "
                                              "(ambiguu: %s)" % (ref[0].get("numar"), _cate(len(ref), "factură", "facturi"), et), unde=unde,
                                              temei_completitudine="facturile deschise cu numărul din referință, emise până la data plății"),
                                status="rosu", alocari=[], candidati=[f["id"] for f in ref])
                if abs(_d(ref[0]["sold"]) - suma) <= TOLERANTA:
                    return dict(_af.afirmatie("fapt", "reconciliere extras", "potrivire pe referința documentului (%s)" % et, unde=unde,
                                              temei_completitudine="factura deschisă cu numărul din referință, emisă până la data plății"),
                                status="verde", alocari=[{"factura_id": ref[0]["id"], "suma": suma}])
                return dict(_af.afirmatie("fapt", "reconciliere extras", "referința (%s) e a unei facturi cu alt rest de plată (%s lei): alege "
                                          "factura" % (et, _d(ref[0]["sold"])), unde=unde,
                                          temei_completitudine="factura cu numărul din referință, la suma ei"),
                            status="rosu", alocari=[], candidati=[ref[0]["id"]])
        cod = cod_partener_in_descriere(facturi_deschise, linie.get("descriere"), linie.get("tip"))
        if cod:
            cui, facturi = cod, facturi_partener(facturi_deschise, cod, linie.get("tip"))
    if not cui:
        return dict(_af.afirmatie(
            "absenta_observatie", "reconciliere extras",
            "fără CUI în descriere",
            surse_consultate="descrierea liniei de extras (câmpul din care se extrage CUI-ul)"),
            status="rosu", alocari=[])

    if not facturi:
        return dict(_af.afirmatie(
            "absenta_observatie", "reconciliere extras",
            f"niciun document deschis pentru CUI {cui}",
            surse_consultate=f"documentele DESCHISE ale partenerului cu CUI {cui} "
                             f"(cele stinse nu se caută)"),
            status="rosu", alocari=[])

    f = _match_exact_una(suma, facturi)
    if f:
        return dict(_af.afirmatie(
            "fapt", "reconciliere extras", "potrivire exactă pe o factură",
            unde=_Unde("linie_extras", cui, "suma %s" % suma),
            temei_completitudine="documentele deschise ale partenerului, la suma exacta"),
            status="verde", alocari=[{"factura_id": f["id"], "suma": suma}])

    combo = _match_combo(suma, facturi)
    if combo:
        return dict(_af.afirmatie(
            "fapt", "reconciliere extras", f"potrivire exactă pe {_cate(len(combo), 'factură', 'facturi')}",
            unde=_Unde("linie_extras", cui, "suma %s" % suma),
            temei_completitudine="documentele deschise ale partenerului, pe combinație de solduri"),
            status="verde",
            alocari=[{"factura_id": f["id"], "suma": _d(f["sold"])} for f in combo])

    alocari, rest = _alocare_fifo(suma, facturi)
    if rest > TOLERANTA:
        return dict(_af.afirmatie(
            "fapt", "reconciliere extras",
            f"suma depășește soldul total; rest nealocat {_bani(rest, 'lei')}",   # [17.5-K59, AC789] suma în forma contabilului, nu «300.00»
            unde=_Unde("linie_extras", cui, "suma %s" % suma),
            temei_completitudine="soldurile deschise ale partenerului, însumate"),
            status="galben", alocari=alocari)
    return dict(_af.afirmatie(
        "fapt", "reconciliere extras", "alocare parțială, pe facturile cele mai vechi întâi",
        unde=_Unde("linie_extras", cui, "suma %s" % suma),
        temei_completitudine="documentele deschise, alocate în ordinea vechimii (FIFO)"),
        status="galben", alocari=alocari)


def _pe_facturi(suma, facturi, cheie, dupa):
    """[480] Potrivirea pe facturile găsite după numărul din descriere: suma exactă (una sau o combinație) -> verde; altfel alocare pe
    ele, cele mai vechi întâi -> galben (de confirmat). `dupa` spune pe ce s-a găsit."""
    unde = _Unde("linie_extras", cheie, "suma %s" % suma)
    f = _match_exact_una(suma, facturi)
    combo = None if f else _match_combo(suma, facturi)
    if f or combo:
        return dict(_af.afirmatie("fapt", "reconciliere extras", "potrivire după %s" % dupa, unde=unde,
                                  temei_completitudine="facturile deschise numite în descrierea liniei, la suma exactă"),
                    status="verde", alocari=[{"factura_id": f["id"], "suma": suma}] if f
                    else [{"factura_id": x["id"], "suma": _d(x["sold"])} for x in combo])
    alocari, rest = _alocare_fifo(suma, facturi)
    text = ("%s; suma depășește soldul; rest nealocat %s" % (dupa, rest)) if rest > TOLERANTA else \
        ("%s; suma nu e soldul facturii: alocare parțială, de confirmat" % dupa)
    return dict(_af.afirmatie("fapt", "reconciliere extras", text, unde=unde,
                              temei_completitudine="facturile deschise numite în descrierea liniei, alocate în ordinea vechimii"),
                status="galben", alocari=alocari)


def potriveste_extras(linii, facturi_deschise):
    """Matching pentru toate liniile. Soldurile se consumă secvențial:
    o factură alocată integral la linia N nu mai e disponibilă la linia N+1."""
    solduri = {f["id"]: _d(f["sold"]) for f in facturi_deschise}
    rezultate = []
    for linie in linii:
        disponibile = [dict(f, sold=solduri[f["id"]])
                       for f in facturi_deschise if solduri[f["id"]] > TOLERANTA]
        rez = potriveste_linie(linie, disponibile)
        for a in rez["alocari"]:
            solduri[a["factura_id"]] -= _d(a["suma"])
        rezultate.append(rez)
    return rezultate
