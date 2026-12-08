# -*- coding: utf-8 -*-
"""17.5-F12 · probele țintite ale lotului (în afara plasei fixe): matricea de acoperire a fișei arhitectului (docs/dovezi/17_5_F12/acoperire_17_5_F12.tsv,
SHA-256 45900790…), un nod `test_contract_f12[<h>-<caz>-<stare>]` pentru fiecare caz de execuție «lot» și fiecare stare a lui.

Cum se judecă un nod: o singură colectare bună pe copia 8019 (fixtura de modul `colectie`: ecranele la 1366×768 și la 603×590, probele tehnice o dată,
cu pregătirile pe copie), apoi, pentru fiecare caz, măsura bună a stării lui (o copie în memorie) primește mutația cazului — sau lipsa numită, la un
NEEXECUTAT prezis — și trece prin analiza probei REAL (`e2e_fundatie_17_5_F12.ANALIZE`, aceleași analize pure) împreună cu verificările proprii ale
cazului (`_PRE`, `_EXTRA`). Rezultatul măsurat (TRECE / PICĂ / NEEXECUTAT) se compară cu verdictul cerut de matrice; nodul înregistrează commitul
măsurat (`git rev-parse HEAD`, arbore curat) și verdictul măsurat (`record_property`). Browserul nu repornește și datele nu se rescriu pentru o
mutație. Un caz TRECE e măsura reală, fără mutație: dacă produsul nu-l îndeplinește, nodul pică. Un gest ratat la colectare face măsura
NEEXECUTAT, deci nodurile care cer TRECE sau PICĂ pe acea măsură pică — verificarea se oprește acolo.
Rulare (pe candidat, cu restaurare): sh scripts/rulare_8019.sh --restaureaza <ieșire> --arbore --doar=e2e_lot17_5_f12.py"""
import copy
import csv
import hashlib
import json
import os
import re
import subprocess
from decimal import Decimal
from pathlib import Path

import pytest

import e2e_fundatie_17_5_F12 as T

RAD = Path(__file__).resolve().parents[2]
MATRICE = RAD / "docs" / "dovezi" / "17_5_F12" / "acoperire_17_5_F12.tsv"
MATRICE_SHA = "45900790221678476e19ad37911a38aa979404920766287b8ab6408a8d205858"
MARE, MIC, TH = "1366x768", "603x590", "tehnic"
M = T.MINUS
TOP = T.TOP


def _cazuri():
    if hashlib.sha256(MATRICE.read_bytes()).hexdigest() != MATRICE_SHA:
        raise RuntimeError("matricea de acoperire nu e cea a fișei")
    out = []
    with MATRICE.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["executie"] != "lot":
                continue
            for st in r["stari"].split(","):
                out.append(pytest.param(r["id_REAL"], r["nume_caz"], st, r["rezultat_asteptat"], id="%s-%s-%s" % (r["id_REAL"], r["nume_caz"], st)))
    return out


def _depozit():
    """Arborele git al măsurii. [17.5-F14] Rulatorul (scripts/e2e_poarta.py::_exporta) probează o copie fără `.git` și leagă în ea `venv` spre venv-ul
    arborelui din care a exportat: commitul se citește din acel arbore (altfel `git rev-parse HEAD` din copie e gol și nodul n-ar avea commitul)."""
    if (RAD / ".git").exists():
        return RAD
    v = RAD / "venv"
    if v.is_symlink():
        sursa = Path(os.readlink(v))
        sursa = (v.parent / sursa).resolve() if not sursa.is_absolute() else sursa
        return sursa.parent
    return RAD


def _commit():
    """SHA-ul integral al arborelui măsurat; arborele de produs și de teste trebuie să fie curat (altfel măsura n-ar fi a commitului)."""
    rad = _depozit()
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(rad), capture_output=True, text=True).stdout.strip()
    murdar = subprocess.run(["git", "status", "--porcelain", "--", "static", "core", "main.py", "frontend_test", "verificator_conformitate.py",
                             "scripts", "FUNCTIONALITATI.csv"], cwd=str(rad), capture_output=True, text=True).stdout.strip()
    if not sha:
        murdar = murdar or "commitul măsurii nu s-a putut citi (%s)" % rad
    return sha, murdar


class Nejudecabil(Exception):
    pass


def _bani(v):
    return T.fmt_bani(v)


def judeca(i, m, caz=None):
    """«TRECE» / «PICĂ» / «NEEXECUTAT» pentru măsura `m` a identificatorului `i`: precondițiile proprii (`_PRE`), analiza probei REAL (`T.ANALIZE`) și
    verificările proprii ale cazului (`_EXTRA`)."""
    if not isinstance(m, dict) or "neexecutat" in m:
        return "NEEXECUTAT"
    try:
        for f in _PRE.get(i, ()):
            f(m)
        proprie = m.get("judecata_proprie")   # martorul altei stări (fereastra în starea A, firma fără serie): numai verificările proprii
        motive = list(T.ANALIZE[i](m)) if i in T.ANALIZE and not proprie else []
        for f in _EXTRA.get(i, ()):
            motive += f(m)
    except (Nejudecabil, T.Nejudecabil):
        return "NEEXECUTAT"
    except (KeyError, TypeError, IndexError, AttributeError, ValueError):
        return "NEEXECUTAT"
    return "PICĂ" if motive else "TRECE"


# ───────────────────────── precondițiile și verificările proprii (pe lângă analizele REAL) ─────────────────────────
def _pre_h1(m):
    if m.get("api_status") != 200:
        raise Nejudecabil("răspunsul API al facturilor nu e verificabil")
    if m.get("tenant") != m.get("tenant_asteptat") or m.get("luna") != m.get("luna_asteptata"):
        raise Nejudecabil("firma sau perioada listei nu sunt cele pregătite")
    for fid, x in (m.get("facturi") or {}).items():
        api = x.get("api") or {}
        v = api.get("total_de_plata") if api.get("total_de_plata") not in (None, "") else api.get("total")
        if not api.get("storno_din_id"):
            raise Nejudecabil("factura %s nu dovedește legătura storno" % fid)
        if v is None or Decimal(str(v)) >= 0:
            raise Nejudecabil("nicio factură storno negativă eligibilă")


def _extra_h1(m):
    r = []
    for fid, x in (m.get("facturi") or {}).items():
        if x.get("ascuns_cu_minus") and not re.search(M + r"\d", x.get("text") or ""):
            r.append("minusul stă numai într-un nod ascuns")
    return r


def _pre_h2(m):
    a = m.get("api") or {}
    if m.get("api_status") != 200 or not m.get("randuri"):
        raise Nejudecabil("sursa sau celulele nemăsurate")
    nume = [f["nume"] for f in a.get("firme") or []]
    if len(set(nume)) != len(nume):
        raise Nejudecabil("două firme cu același nume")
    f5 = next((f for f in a.get("firme") or [] if f["nume"] == T.F5), None)
    if not f5 or not f5.get("kpi") or Decimal(str(f5["kpi"]["cash"])) >= 0:
        raise Nejudecabil("Cash F5 nu e negativ în sursă")


def _extra_h2(m):
    r = []
    for x in m.get("randuri") or []:
        if x[0] not in {f["nume"] for f in (m.get("api") or {}).get("firme") or []}:
            r.append("nume rescris: %s" % x[0])
    return r


def _pre_h3(m):
    if m.get("ramura") != "De validat" or m.get("tenant") != m.get("tenant_asteptat"):
        raise Nejudecabil("nota nu e din De validat al firmei pregătite")
    if not m.get("detalii") or any(not d.get("deschis") for d in m["detalii"]):
        raise Nejudecabil("detaliul notei nu s-a deschis")


def _extra_h3(m):
    r = []
    for d in m.get("detalii") or []:
        if [x[2] for x in d.get("linii_toate", [])] != [_bani(x[2]) for x in d.get("sql_toate", [])]:
            r.append("liniile notei %s nu sunt toate, cu semnul lor, în ordinea sursei" % d["id"])
        if [x[:2] for x in d.get("linii_toate", [])] != [[str(a), str(b)] for a, b, _ in d.get("sql_toate", [])]:
            r.append("conturile notei %s nu corespund" % d["id"])
        for x in d.get("linii_toate", []):
            if x[2].count(M) > 1 or re.search(r"(?<![\w.,])-\d", x[2]):
                r.append("semn dublu sau cratimă: %s" % x[2])
    # [17.5-F14] sumarul notei deschise are mai multe sume, fiecare cu semnul ei: «semn dublu» = două semne pe aceeași sumă (−− / −- / -−)
    for s_ in m.get("sumare") or []:
        if re.search("[%s-][ \u00a0]*[%s-]\\d" % (M, M), s_):
            r.append("semn dublu în sumar: %s" % s_)
    if m.get("document") and m.get("document") != m.get("document_sursa"):
        r.append("documentul notei a fost rescris")
    return r


def _pre_h4(m):
    if not m.get("ciorna_editabila"):
        raise Nejudecabil("lipsește ciorna editabilă")
    if m.get("inainte") == m.get("dupa_blur") and m.get("valoare_b") == m.get("valoare_a"):
        raise Nejudecabil("aceeași valoare înainte și după")
    if not m.get("cereri") or m.get("corelat") is not True:
        raise Nejudecabil("cererea reală n-a fost captată")
    if m.get("text_brut") is None:
        raise Nejudecabil("lipsește citirea textului nativ")


def _extra_h4(m):
    r = []
    if m.get("canonic") != "56.78":
        r.append("valoarea canonică a câmpului: %s" % m.get("canonic"))
    if m.get("refuz_la_salvare"):
        r.append("salvarea a fost refuzată pe date admise")
    if m.get("descriere_salvata") != m.get("descriere_trimisa"):
        r.append("textul liber al notei a fost rescris")
    return r


def _pre_h5(m):
    if m.get("anexa_sha") != T.ANEXA_SHA or not m.get("anexa_univoca", True):
        raise Nejudecabil("anexa lipsă sau ambiguă")
    tr = m.get("trasee") or {}
    if len(tr) != len(T.TRASEE):
        raise Nejudecabil("lipsește măsura unei ferestre")
    for k, x in tr.items():
        if not x.get("titlu") or not (x["titlu"].get("text_r")):
            raise Nejudecabil("geometria titlului %s nemăsurată" % k)
        if x.get("traseu") not in (None, k):
            raise Nejudecabil("măsura %s e a altui traseu" % k)
        sem = (x["titlu"].get("semne") or [])
        if len(sem) == 1 and not (x.get("ajutor") or {}).get("cereri"):
            raise Nejudecabil("transportul ajutorului %s neobservat" % k)


def _extra_h5(m):
    r = []
    for k, x in (m.get("trasee") or {}).items():
        a = x.get("ajutor") or {}
        if a.get("origine") not in (None, "/ajutor"):
            r.append("%s: ajutorul a venit din altă rută" % k)
        if a.get("text_rezerva"):
            r.append("%s: textul de rezervă al aplicației" % k)
    for c in m.get("garda") or []:
        r.append("garda pe catalogul controlat: %s" % c)
    if m.get("catalog_delta") not in (None, []):
        r.append("delta catalogului: %s" % m["catalog_delta"])
    return r


def _pre_h7(m):
    if m.get("sold_confirmat") is not True:
        raise Nejudecabil("soldul F7 pregătit nu e confirmat independent")


def _extra_h7(m):
    r = []
    i = m.get("dupa_inapoi") or {}
    if i.get("nivel") not in (None, m.get("nivel_audit")):
        r.append("prima «←» nu e la nivelul auditului")
    if (m.get("dupa_clic") or {}).get("tenant") not in (None, (m.get("firma") or {}).get("id")):
        r.append("pasul deschis e al altei firme")
    return r


def _pre_h20(m):
    f = m.get("fereastra") or {}
    if not f.get("corp_h") or (not m.get("judecata_proprie") and not re.match(r"NIR 3 ", f.get("titlu") or "")) or m.get("proba_b") is False:
        raise Nejudecabil("NIR-ul, geometria lui sau proba stării B lipsesc")


def _extra_h20(m):
    if not m.get("judecata_proprie"):
        return []
    f = m["fereastra"]
    r = []
    if f.get("cu_zona") or f.get("zone"):
        r.append("martorul stării A are zonă")
    if any(not x.get("corp") for x in f.get("locuri") or []):
        r.append("în starea A derulează altceva decât corpul")
    return r


def _pre_h21(m):
    if not m.get("cantitativ_valoric") or not m.get("butoane"):
        raise Nejudecabil("fereastra Mișcărilor nepregătită")


#: [17.5-F14, pct. 3 a] cele trei ID-uri ale Mișcărilor, fiecare separat: câte elemente au id-ul, unde stă (bara de jos a ferestrei / corpul) și clasele lui
JS_IDS_H21 = "() => {" + T.SUS + """ const j = top.querySelector('.fereastra-jos'); const o = {};
    for (const id of ['cv-intrare', 'cv-iesire', 'cv-nm-set']) { const toate = [...top.querySelectorAll('[id="' + id + '"]')]; const x = toate[0];
        o[id] = {numar: toate.length, in_bara: !!(x && j && j.contains(x)), in_corp: !!(x && x.closest('.fereastra-corp') && !(j && j.contains(x))),
                 primar: !!(x && x.classList.contains('buton-primar')), fj_principal: !!(x && x.classList.contains('fj-principal')),
                 secundar: !!(x && x.classList.contains('buton-secundar')), marcat_principal: !!(x && x.hasAttribute('data-actiune-principala'))}; }
    return o; }"""
#: forma cerută (F12 pct. 6, F14 pct. 3 a): «Intrare» singurul principal, în bara de jos; «Ieșire la CMP» și «Salvează nivelul minim» secundare, în corp
IDS_H21 = {"cv-intrare": {"numar": 1, "in_bara": True, "in_corp": False, "primar": True, "fj_principal": True, "secundar": False, "marcat_principal": True},
           "cv-iesire": {"numar": 1, "in_bara": False, "in_corp": True, "primar": False, "fj_principal": False, "secundar": True, "marcat_principal": False},
           "cv-nm-set": {"numar": 1, "in_bara": False, "in_corp": True, "primar": False, "fj_principal": False, "secundar": True, "marcat_principal": False}}


def _extra_h21(m):
    r = []
    c = m.get("clic") or {}
    if any(x.get("url", "").endswith("/stocuri/iesire") for x in c.get("toate_cererile") or []):
        r.append("clicul pe «Intrare» a trimis o ieșire")
    if m.get("refuz_camp") is not True:
        r.append("fără refuz la câmp pe datele lipsă")
    for cand in ("ids_la_deschidere", "ids_dupa_redesenare"):
        ids = m.get(cand)
        if not isinstance(ids, dict) or set(ids) != set(IDS_H21):
            raise Nejudecabil("măsura celor trei ID-uri lipsește (%s)" % cand)
        for k, cerut in IDS_H21.items():
            if ids[k] != cerut:
                r.append("#%s %s: %s (se cere %s)" % (k, cand, ids[k], cerut))
    return r


def _pre_h28(m):
    if m.get("serie_referinta") is None:
        raise Nejudecabil("seria de referință absentă")


def _extra_h28(m):
    if m.get("fara_serie"):
        t = m.get("text") or ""
        return [] if ("Configurare emitere" in (m.get("titlu") or "") and "prima factură" in t.lower()) else ["firma fără serie nu are prima configurare"]
    return []


_PRE = {"h.1": (_pre_h1,), "h.2": (_pre_h2,), "h.3": (_pre_h3,), "h.4": (_pre_h4,), "h.5": (_pre_h5,), "h.7": (_pre_h7,), "h.20": (_pre_h20,),
        "h.21": (_pre_h21,), "h.28": (_pre_h28,)}
_EXTRA = {"h.1": (_extra_h1,), "h.2": (_extra_h2,), "h.3": (_extra_h3,), "h.4": (_extra_h4,), "h.5": (_extra_h5,), "h.7": (_extra_h7,),
          "h.20": (_extra_h20,), "h.21": (_extra_h21,), "h.28": (_extra_h28,)}


# ───────────────────────── mutațiile cazurilor (pe o copie a măsurii bune a stării) ─────────────────────────
def _txt(m, cale, vechi, nou):
    """Înlocuiește în textul de la `cale` (listă de chei) prima apariție a lui `vechi`; un text fără `vechi` = mutație neaplicabilă (eroare)."""
    x = m
    for k in cale[:-1]:
        x = x[k]
    assert vechi in x[cale[-1]], (cale, vechi, x[cale[-1]])
    x[cale[-1]] = x[cale[-1]].replace(vechi, nou, 1)
    return m


def _pune(m, cale, v):
    x = m
    for k in cale[:-1]:
        x = x[k]
    x[cale[-1]] = v
    return m


def _scoate(m, cale):
    x = m
    for k in cale[:-1]:
        x = x[k]
    x.pop(cale[-1])
    return m


def _varianta(nume):
    """TRECE pe o măsură reală a altei pregătiri a aceleiași stări (păstrată în `m["variante"]`)."""
    def f(m):
        v = (m.get("variante") or {}).get(nume)
        if v is None:
            return {"neexecutat": "varianta «%s» nu s-a colectat" % nume}
        return copy.deepcopy(v)
    return f


def _sintetic_h2(f):
    def g(m):
        x = copy.deepcopy((m.get("variante") or {}).get("sintetic"))
        if x is None:
            return {"neexecutat": "consolidarea sintetică nu s-a colectat"}
        return f(x) or x
    return g


def _cel(nume, col, nou):
    """Celula `col` (0 = Venituri … 3 = Cash) a rândului firmei `nume` din măsura Consolidării."""
    def f(m):
        r = next(x for x in m["randuri"] if x[0] == nume)
        r[1 + col] = nou
        return m
    return f


MUT = {
    # h.1 — Istoric facturi, stornările 60 «F1A11» (RON) și 56 «F1A9» (EUR)
    ("h.1", "storno_corect"): lambda m: m,
    ("h.1", "fallback_total"): lambda m: m,   # măsura cuprinde și răspunsul cu total_de_plata = null pe factura 60 («−125,00 RON»)
    ("h.1", "linie_lunga"): lambda m: _txt(m, ["facturi", "60", "text"], M + "121,00", "–121,00"),
    ("h.1", "alt_camp"): lambda m: _txt(m, ["facturi", "60", "text"], M + "121,00", M + "125,00"),
    ("h.1", "alt_rand_corect"): lambda m: (_txt(m, ["facturi", "60", "text"], M + "121,00", "121,00"), _pune(m, ["pozitiv", "text"], M + "121,00 RON"))[0],
    ("h.1", "semn_doar_ascuns"): lambda m: (_txt(m, ["facturi", "60", "text"], M + "121,00", "-121,00"), _pune(m, ["facturi", "60", "ascuns_cu_minus"], True))[0],
    ("h.1", "factura_absenta"): lambda m: _scoate(m, ["facturi", "60"]),
    ("h.1", "lipsa_storno"): lambda m: [_pune(m, ["facturi", k, "api", "total_de_plata"], "121.00") for k in list(m["facturi"])][0],
    ("h.1", "doar_factura_negativa"): lambda m: _pune(m, ["facturi", "56", "api", "storno_din_id"], None),
    ("h.1", "alta_perioada"): lambda m: _pune(m, ["luna"], "1999-01"),
    ("h.1", "sursa_lipsa"): lambda m: _pune(m, ["api_status"], 503),
    # h.2 — Cabinet › Consolidare (sursa sintetică: F5, «A-12», Total; martorul cu kpi null)
    ("h.2", "consolidare_completa"): _sintetic_h2(lambda x: x),
    ("h.2", "kpi_absent"): _varianta("sintetic_null"),
    ("h.2", "un_minus_ascuns_prin_filtrare"): _sintetic_h2(_cel(T.F5, 3, "5.354,56")),
    ("h.2", "cratima_total"): _sintetic_h2(lambda x: x["total"].__setitem__(4, x["total"][4].replace(M, "-"))),
    ("h.2", "cealalta_firma"): _sintetic_h2(_cel("A-12", 2, "-250,00")),
    ("h.2", "suma_aproximata"): _sintetic_h2(_cel(T.F5, 3, M + "5.354,55")),
    ("h.2", "grupare_invalida"): _sintetic_h2(_cel(T.F5, 3, M + "53.54,56")),
    ("h.2", "firma_dublata"): _sintetic_h2(lambda x: x["randuri"].append(copy.deepcopy(x["randuri"][0]))),
    ("h.2", "zero_sau_lipsa_schimbate"): _sintetic_h2(_cel("A-12", 0, "—")),
    ("h.2", "cratima_in_nume_rescrisa"): _sintetic_h2(lambda x: next(r for r in x["randuri"] if r[0] == "A-12").__setitem__(0, "A" + M + "12")),
    ("h.2", "cash_f5_nenegativ"): _sintetic_h2(lambda x: next(f for f in x["api"]["firme"] if f["nume"] == T.F5)["kpi"].__setitem__("cash", 5354.56)),
    ("h.2", "identitate_ambigua"): _sintetic_h2(lambda x: x["api"]["firme"].append(copy.deepcopy(x["api"]["firme"][0]))),
    ("h.2", "sursa_nemasurata"): _sintetic_h2(lambda x: x.update(api_status=500)),
    # h.3 — Cabinet › De validat, detaliul notei
    ("h.3", "nota_si_detaliu"): lambda m: m,
    ("h.3", "storno_magnitudine"): lambda m: m,   # sumarul rândului (rulaj / stornare ca magnitudine, un singur «−») e în aceeași măsură
    ("h.3", "a_doua_linie"): lambda m: (m["detalii"][0]["celule"].__setitem__(1, m["detalii"][0]["celule"][1].replace(M, "")),
                                       m.update(minusuri=[x for x in m["minusuri"] if x != m["asteptate"][1]]), m["detalii"][0]["linii_toate"].__setitem__(
                                           1, m["detalii"][0]["linii_toate"][1][:2] + [m["detalii"][0]["linii_toate"][1][2].replace(M, "")]))[-1] or m,
    ("h.3", "linii_inversate"): lambda m: m["detalii"][0]["linii_toate"].__setitem__(0, [m["detalii"][0]["linii_toate"][0][1], m["detalii"][0]["linii_toate"][0][0],
                                                                                         m["detalii"][0]["linii_toate"][0][2]]) or m,
    ("h.3", "multiplicitate"): lambda m: m["detalii"][0]["linii_toate"].append(copy.deepcopy(m["detalii"][0]["linii_toate"][0])) or m,
    ("h.3", "dublu_in_sumar"): lambda m: m.update(sumare=[M + M + "121,00"]) or m,
    ("h.3", "pozitiv_inrosit"): lambda m: m["detalii"][0]["linii_toate"].append(["5121", "4111", M + "100,00"]) or m["detalii"][0]["sql_toate"].append(["5121", "4111", "100.00"]) or m,
    ("h.3", "detaliu_eronat_dupa_gest"): lambda m: m["detalii"][0].update(linii_toate=m["detalii"][0]["linii_toate"][1:]) or m,
    ("h.3", "ramura_gresita"): lambda m: m.update(ramura="Consolidare") or m,
    ("h.3", "nedeschis_sau_neincarcat"): lambda m: m["detalii"][0].update(deschis=False) or m,
    # h.4 — editorul notei (martor: textul tastat, PUT cu suma număr, recitirea; suma negativă refuzată)
    ("h.4", "valoare_editata_si_persistata"): lambda m: m,
    ("h.4", "vizual_schimbat"): lambda m: _pune(m, ["inainte"], "12" + M + "34"),
    ("h.4", "canonic_schimbat"): lambda m: _pune(m, ["canonic"], "56,78"),
    ("h.4", "sir_json"): lambda m: m["cereri"][0].__setitem__("corp", m["cereri"][0]["corp"].replace("56.78", '"56.78"')) or m,
    ("h.4", "suma_alterata"): lambda m: m["cereri"][0].__setitem__("corp", m["cereri"][0]["corp"].replace("56.78", "12.34")) or m,
    ("h.4", "linie_sau_tenant_gresit"): lambda m: m["cereri"][0].__setitem__("url", m["cereri"][0]["url"].replace("/jurnal/", "/jurnal/9")) or m,
    ("h.4", "alte_campuri_rescrise"): lambda m: m["cereri"][0].__setitem__("corp", m["cereri"][0]["corp"].replace("2026-11-02", "2026-11-03")) or m,
    ("h.4", "refuz_la_date_valide"): lambda m: _pune(m, ["refuz_la_salvare"], True),
    ("h.4", "ecou_fara_persistenta"): lambda m: _pune(m, ["in_baza"], [["628", "5121", "12.34"]]),
    ("h.4", "ciorna_improprie"): lambda m: _pune(m, ["ciorna_editabila"], False),
    ("h.4", "aceeasi_valoare"): lambda m: (_pune(m, ["dupa_blur"], m["inainte"]), _pune(m, ["valoare_b"], m["valoare_a"]))[0],
    ("h.4", "fara_corelare"): lambda m: _pune(m, ["corelat"], False),
    ("h.4", "fara_text_brut"): lambda m: _pune(m, ["text_brut"], None),
    # h.5 — semnul «?» pe cele 19 trasee și cele cinci controale F11
    ("h.5", "ferestre_si_grup"): lambda m: m,
    ("h.5", "raspunsuri_paralele"): _varianta("raspunsuri_paralele"),
    ("h.5", "grup_ordonat_gresit"): lambda m: _pune(m, ["controale", "Detaliu termen", "ajutor", "sectiuni"], ["F093", "F081"]),
    ("h.5", "clic_incorect"): lambda m: _pune(m, ["trasee", "C4", "ajutor", "nr_ferestre_ajutor"], 2),
    ("h.5", "text_alterat_peste_tot"): lambda m: m["trasee"]["F9"]["ajutor"]["linii"].__setitem__(2, m["trasee"]["F9"]["ajutor"]["linii"][2] + " altfel") or m,
    ("h.5", "ultima_sectiune_lipsa"): lambda m: m["trasee"]["F2"]["ajutor"]["linii"].pop() and m,
    ("h.5", "semn_pe_martor_fara_text"): _varianta("martor_fara_text"),
    ("h.5", "doar_una_din_ferestre"): lambda m: _pune(m, ["trasee", "F6", "titlu", "semne", 0, "id"], "F280"),
    ("h.5", "anexa_lipsa"): lambda m: _pune(m, ["anexa_sha"], "0" * 64),
    ("h.5", "fereastra_nemasurata"): lambda m: _scoate(m, ["trasee", "F8"]),
    ("h.5", "geometrie_indisponibila"): lambda m: _pune(m, ["trasee", "C3", "titlu", "text_r"], None),
    ("h.5", "transport_neobservabil"): lambda m: _pune(m, ["trasee", "C5", "ajutor", "cereri"], {}),
    ("h.5", "consultanta_schimbata"): lambda m: _pune(m, ["trasee", "C8", "titlu", "antet"], m["trasee"]["F1"]["titlu"]["antet"]),
    ("h.5", "doar_18_titluri"): lambda m: _scoate(m, ["trasee", "F1"]),
    ("h.5", "dublura_in_locul_lipsei"): lambda m: _pune(m, ["trasee", "F1"], dict(copy.deepcopy(m["trasee"]["C8"]), traseu="C8")),
    ("h.5", "id_al_copilului"): lambda m: _pune(m, ["trasee", "F4", "titlu", "semne", 0, "id"], "F267"),
    ("h.5", "plan_fara_semn"): lambda m: _pune(m, ["trasee", "F5", "titlu", "semne"], []),
    ("h.5", "delta_csv_straina"): _varianta("delta_straina"),
    ("h.5", "anexa_ambigua"): lambda m: _pune(m, ["anexa_univoca"], False),
    ("h.5", "catalog_multilinie"): lambda m: m,   # textele aprobate au virgule, ghilimele și mai multe paragrafe: parsarea CSV dă exact anexa
    # h.7 — martorul auditului de preluare (F7, 5121 = 10.001,00 pe copie)
    ("h.7", "prima_sageata"): lambda m: m,
    ("h.7", "meniu_intermediar"): lambda m: _pune(m, ["dupa_inapoi", "antet"], "← Import date · F7 Preluare Test SRL ✕"),
    ("h.7", "alt_tenant_sau_pas"): lambda m: _pune(m, ["dupa_clic", "antet"], (m["dupa_clic"]["antet"] or "").replace(T.F7, T.F1)),
    ("h.7", "pas_redeschis"): lambda m: m["scrieri"].append(["POST", "/tenants/%s/import/solduri" % m["firma"]["id"]]) or m,
    ("h.7", "divergenta_negenerata"): lambda m: _pune(m, ["sold_confirmat"], False),
    ("h.7", "constatare_omisa_pe_sold_confirmat"): lambda m: _pune(m, ["constatari"], [c for c in m["constatari"] if c.get("eticheta") != "Balanța de deschidere"]),
    # h.20 — NIR 3 (starea B) și martorul stării A
    ("h.20", "stare_b_la_prag"): lambda m: m,
    ("h.20", "stare_a_legitima"): _varianta("stare_a"),
    ("h.20", "nir_sau_geometrie_lipsa"): lambda m: _pune(m, ["fereastra", "titlu"], "NIR 1 · 01.10.2026"),
    # h.21 — Mișcări: «Intrare» în bara de jos
    ("h.21", "intrare_in_bara"): lambda m: m,
    ("h.21", "vizibil_in_corp"): lambda m: [b.update(in_bara=False) for b in m["butoane"] if b["text"] == "Intrare"] and m,
    ("h.21", "actiune_gresita"): lambda m: m["clic"]["cereri"].append(copy.deepcopy(m["clic"]["cereri"][0])) or m,
    ("h.21", "fereastra_nepregatita"): lambda m: _pune(m, ["cantitativ_valoric"], False),
    # h.27 — AC243
    ("h.27", "buton_larg"): lambda m: m,
    # h.28 — AC245
    ("h.28", "serie_curenta_si_numar"): lambda m: m,
    ("h.28", "prima_configurare_cu_serie"): lambda m: _pune(m, ["text"], (m.get("text") or "") + " Înainte de prima factură: numerotarea."),
    ("h.28", "serie_de_referinta_absenta"): lambda m: _pune(m, ["serie_referinta"], None),
    ("h.28", "firma_fara_serie"): _varianta("fara_serie"),
}

MUT.update({
    # h.8 — lanțul CMP: istoricul F1 neatins (citire), regula pe lanțul reconstituit (schema efemeră)
    ("h.8", "istoric_si_lant_liber"): lambda m: m,
    ("h.8", "rescrie_nota_251"): lambda m: m["istoric_dupa"]["linii"].append([251, "607", "371", "0.01"]) or m,
    ("h.8", "simulare_fara_aplicare"): lambda m: _pune(m, ["dupa"], ["130.00", "200.00"]),
    ("h.8", "reluare_scrie"): lambda m: _pune(m, ["a_doua"], [{"miscare_id": 2, "vechi": "260.00", "nou": "260.00"}]),
    ("h.8", "validare_prematura"): lambda m: _pune(m, ["stari"], ["validata", "ciorna"]),
    ("h.8", "segment_neidentificat"): lambda m: _pune(m, ["istoric_inainte", "articol"], [1, "Alt articol"]),
    # h.9 — inventarul la dată
    ("h.9", "inventar_istoric"): lambda m: m,
    ("h.9", "medie_rotunjita"): lambda m: (m["inventar"]["date"]["rezultate"][0].update(valoare="17.95"),
                                           m.update(miscare_inventar=[["2026-10-25", "intrare", "17.000", "17.95"]], nota=[["2026-10-25", "ciorna", "371", "607", "17.95"]]))[1] or m,
    ("h.9", "include_viitor"): lambda m: m["inventar"]["date"]["rezultate"][0].update(diferenta="15.000", valoare="164.25") or m,
    ("h.9", "nota_independenta"): lambda m: _pune(m, ["note_dupa_zero"], 2),
    ("h.9", "stoc_nepregatit"): lambda m: _pune(m, ["intrari"], [[200, "17.00"], [422, None], [200, "200.00"]]),
    # h.10 — D406 Stocuri (martor)
    ("h.10", "xml_la_limite"): lambda m: m,
    ("h.10", "prima_zi_in_deschidere"): lambda m: m["A"][0].update(oq="12.000", ov="140.00") or m,
    ("h.10", "ultima_zi_exclusa"): lambda m: m["A"][0].update(cq="12.000", cv="146.00") or m,
    ("h.10", "omis_fara_miscari"): lambda m: _pune(m, ["B"], []),
    ("h.10", "pret_unitar_inexact"): lambda m: m["A"][0].update(pret="12.1700") or m,
    ("h.10", "fara_xml_brut"): lambda m: _pune(m, ["xml_brut"], False),
    # h.11 — concurența
    ("h.11", "doua_ordini_si_rollback"): lambda m: m,
    ("h.11", "stare_mixta"): lambda m: m["cursa_B"]["final"][-1].__setitem__(3, "200.00") or m,
    ("h.11", "urma_dupa_rollback"): lambda m: _pune(m, ["atomic", "dupa_injectie_egal"], False),
    ("h.11", "duplicat_dupa_reluare"): lambda m: _pune(m, ["atomic", "nr_miscari"], 3),
    ("h.11", "sesiuni_seriale"): lambda m: m["cursa_A"]["piduri"].__setitem__("B", m["cursa_A"]["piduri"]["A"]) or m,
    # h.22 — AC242
    ("h.22", "trei_mutatii_native"): lambda m: m,
    ("h.22", "ancora_veche"): lambda m: _pune(m, ["test", "rf-adauga"], "buton-primar"),
    ("h.22", "garda_ineficienta"): lambda m: _pune(m, ["parametrizari", "aj-adauga"], "failed"),
    ("h.22", "parametru_sarit"): lambda m: _scoate(m, ["parametrizari", "bl-prec-salveaza"]),
    # h.23 — R021
    ("h.23", "detaliu_si_vies"): lambda m: m,
    ("h.23", "text_doar_ascuns"): lambda m: _pune(m, ["gest", "instructiune_vizibila"], False),
    ("h.23", "localitate_gresita"): lambda m: _pune(m, ["gest", "oras"], "DUBLIN"),
    ("h.23", "mock_neexercitat"): lambda m: _pune(m, ["gest", "cereri_vies"], 0),
    # h.24 — R027
    ("h.24", "martie_octombrie_noiembrie"): lambda m: m,
    ("h.24", "weekend_nemutat"): lambda m: _pune(m, ["termene", "2026-03"], "25.04.2026"),
    ("h.24", "decembrie_25"): lambda m: _pune(m, ["termene", "2026-11"], "25.12.2026"),
    ("h.24", "doar_oct_noi"): lambda m: _scoate(m, ["termene", "2026-03"]),
    # h.25 — e.6
    ("h.25", "duplicat_exercitat"): lambda m: m,
    ("h.25", "exista_pentru_altul"): lambda m: _pune(m, ["gest", "raspuns", "date", "id"], -1),
    ("h.25", "aceeasi_marime_alt_set"): lambda m: m["gest"]["produse_dupa"].__setitem__(0, [m["gest"]["produse_dupa"][0][0] + 100000, "Alt produs"]) or m,
    ("h.25", "selector_gol"): lambda m: _pune(m, ["gest", "rand_gasit"], False),
    # h.26 — scriptul de diagnostic
    ("h.26", "selectie_exacta"): lambda m: m,
    ("h.26", "restaurare_finala_esuata"): lambda m: _pune(m, ["rulare", "meta"], m["rulare"]["meta"] + "\nrestaurare dupa esuata"),
    ("h.26", "selectie_trunchiata"): lambda m: m["rulare"]["junit_fisiere"].pop() and m,
    ("h.26", "junit_neatribuit"): lambda m: _pune(m, ["rulare"], None),
})


def _pre_tehnic(i):
    def f(m):
        if m.get("judecata_tehnica") is False:
            raise Nejudecabil(i)
    return f


def _pre_h10(m):
    if m.get("xml_brut") is not True:
        raise Nejudecabil("XML-ul descărcat lipsește")


def _pre_h22(m):
    if set(m.get("parametrizari") or {}) != {"aj-adauga", "rf-adauga", "bl-prec-salveaza"}:
        raise Nejudecabil("o parametrizare nu s-a executat")


def _extra_h22(m):
    return ["parametrizarea %s: %s" % (k, v) for k, v in sorted((m.get("parametrizari") or {}).items()) if v != "passed"]


def _pre_h23(m):
    g = m.get("gest") or {}
    if not g.get("cereri_vies") or g.get("detalii_deschise") is not True:
        raise Nejudecabil("gestul VIES sau deschiderea detaliilor nu s-a exercitat")


def _extra_h23(m):
    g = m["gest"]
    r = []
    if not g.get("instructiune_vizibila") or "la un articol din stoc, cota TVA vine din articol" not in (g.get("instructiune") or ""):
        r.append("instrucțiunea nu se vede în «▾ detalii»")
    if (g.get("tara"), g.get("oras")) != ("IE", "DUBLIN 2"):
        r.append("țara / localitatea: %s / %s" % (g.get("tara"), g.get("oras")))
    return r


def _pre_h24(m):
    t = m.get("termene") or {}
    if "2026-03" not in t or "2026-10" not in t or "2026-11" not in t:
        raise Nejudecabil("lunile cerute lipsesc din datele accesate")


def _extra_h24(m):
    t = m["termene"]
    # [17.5-F14] termenele citite sunt ISO (aaaa-ll-zz); datele cerute de comandă (27.04.2026, 25.11.2026, 21.12.2026) se compară în aceeași formă
    return ["D112 %s: termen %s, cerut %s" % (k, t.get(k), v) for k, v in (("2026-03", "2026-04-27"), ("2026-10", "2026-11-25"), ("2026-11", "2026-12-21"))
            if t.get(k) != v]


def _pre_h25(m):
    g = m.get("gest") or {}
    if not g.get("rand_gasit") or not g.get("raspuns"):
        raise Nejudecabil("rândul produsului sau POST-ul lipsesc")


def _extra_h25(m):
    g = m["gest"]
    p, rs = g.get("produs") or {}, g.get("raspuns") or {}
    d = rs.get("date") or {}
    r = []
    if rs.get("metoda") != "POST" or d.get("existent") is not True or d.get("id") != p.get("id") or d.get("denumire") != p.get("denumire"):
        r.append("răspunsul nu e «existent» pentru același produs: %s" % rs)
    if g.get("produse_dupa") != g.get("produse_inainte") or g.get("randuri_dupa") != g.get("randuri_inainte"):
        r.append("produsele s-au schimbat după duplicat")
    if "există deja" not in (g.get("mesaj") or ""):
        r.append("refuzul nu e afișat")
    return r


def _pre_h26(m):
    if not m.get("rulare") or not m["rulare"].get("junit_fisiere"):
        raise Nejudecabil("JUnit-ul rulării oficiale a diagnosticului lipsește")


def _extra_h26(m):
    ru = m["rulare"]
    r = []
    if "restaurare dupa esuata" in ru.get("meta", "") or "restaurare inainte esuata" in ru.get("meta", ""):
        r.append("restaurarea bazei a eșuat")
    # a_h26 verifică separat lista și ordinea curente prin --uscat și invocarea-spion.
    istoric = [r.split("\t", 1)[0].split("/")[-1] for r in
               _versiune(_PRELUARE_F17, "scripts/plasa_16_2.manifest").splitlines() if r.startswith("frontend_test/e2e/")]
    if not istoric or len(set(istoric)) != len(istoric):
        r.append("manifest istoric gol sau duplicat")
    if sorted(ru.get("junit_fisiere") or []) != sorted(x[:-3] for x in istoric):
        r.append("selecția din JUnit diferă de manifest")
    if ru.get("argv_doar") != istoric:
        r.append("selecția comenzii diferă de manifest")
    return r


_PRE.update({"h.8": (_pre_tehnic("h.8"),), "h.10": (_pre_h10,), "h.22": (_pre_h22,), "h.23": (_pre_h23,), "h.24": (_pre_h24,), "h.25": (_pre_h25,),
             "h.26": (_pre_h26,)})
_EXTRA.update({"h.22": (_extra_h22,), "h.23": (_extra_h23,), "h.24": (_extra_h24,), "h.25": (_extra_h25,), "h.26": (_extra_h26,)})


# ───────────────────────── contractele 501 / 502: măsura ecranului (pe lângă calculul REAL) ─────────────────────────
def _fixture(cheie, motiv):
    def f(m):
        if not (m.get(cheie) or {}).get("fixture"):
            raise Nejudecabil(motiv)
    return f


def _extra_h12(m):
    p, r = m["pj"], []
    imp = p["impozabil"]
    if imp["tabel"] != imp["asteptat"]:
        r.append("tabelul împărțirii: %s, așteptat %s" % (imp["tabel"], imp["asteptat"]))
    if imp["total"] != imp["total_asteptat"]:
        r.append("totalul: %s, așteptat %s" % (imp["total"], imp["total_asteptat"]))
    if imp["word"] != imp["asteptat"]:
        r.append("tabelul din Word: %s" % imp["word"])
    if any(v not in imp["pdf"] for rand in imp["asteptat"] for v in rand[1:]):
        r.append("PDF-ul nu are valorile împărțirii")
    if sorted(imp["nota"]) != sorted(imp["nota_asteptata"]):
        r.append("nota: %s, așteptat %s" % (imp["nota"], imp["nota_asteptata"]))
    s = p["scutire"]
    if s.get("nota") or not re.search(r"Scutirea nu este dovedită|Lipsesc date", s.get("mesaj") or ""):
        r.append("scutirea nedovedită: %s (notă %s)" % (s.get("mesaj"), s.get("nota")))
    i = p["incert"]
    if i.get("nota") or i.get("document") or "Alege regimul dividendului" not in (i.get("mesaj") or "") or i.get("impozit_afisat"):
        r.append("statutul incert: %s" % i)
    return r


def _extra_h13(m):
    v, r = m["vot"], []
    lg, cp = v["lege"], v["capital"]
    if not (lg.get("text") or "").startswith("Hotărâre neadoptată") or lg.get("nota") or not lg.get("document_refuzat"):
        r.append("votul fără majoritate legală: %s" % lg)
    if not (cp.get("text") or "").startswith("Hotărâre adoptată") or not cp.get("nota") or cp.get("word_unanimitate") or \
            not any("vot împotrivă" in x for x in cp.get("word_voturi") or []):
        r.append("votul adoptat după clauza actului: %s" % {k: cp.get(k) for k in ("text", "nota", "word_unanimitate")})
    return r


def _extra_h14(m):
    t, r = m["t5"], []
    a = t["pierdere"]
    if not any("Disponibil pentru propunere 37.654,33 lei" in x for x in a.get("texte") or []):
        r.append("disponibilul după pierdere și rezervă: %s" % a.get("texte"))
    if "depășește disponibilul 37.654,33 lei" not in (a.get("refuz_peste") or ""):
        r.append("dividendul peste disponibil nu e refuzat: %s" % a.get("refuz_peste"))
    b = t["plafon"]
    if not any("De repartizat la rezerva legală 0,00 lei" in x for x in b.get("texte") or []) or b.get("refuz"):
        r.append("plafonul atins: %s / refuz %s" % (b.get("texte"), b.get("refuz")))
    return r


def _extra_h15(m):
    a, r = m["acord"], []
    if [x["linii"] for x in a["note"].values()] != [[[c, "5121", s]] for c, s in a["note_asteptate"]]:
        r.append("notele acordării: %s" % {k: x["linii"] for k, x in a["note"].items()})
    for k, x in a["note"].items():
        if not x.get("document", "").startswith("Contract de împrumut nr ") or not x.get("partener") or x.get("status") != x.get("status_asteptat"):
            r.append("nota %s: document / partener / stare %s" % (k, {z: x.get(z) for z in ("document", "partener", "status", "status_asteptat")}))
        if any(c[0] in ("766", "666") or c[1] in ("766", "666") for c in x["linii"]):
            r.append("nota %s are dobândă" % k)
    if a.get("cont_initial") != "" or a.get("conturi_oferite") != a.get("conturi_asteptate"):
        r.append("conturile oferite: %s (inițial «%s»), așteptat %s" % (a.get("conturi_oferite"), a.get("cont_initial"), a.get("conturi_asteptate")))
    if "Decontări cu entitățile asociate și entitățile controlate în comun" not in (a.get("text_4531") or ""):
        r.append("eticheta 4531: %s" % a.get("text_4531"))
    if "nu există în aplicație" in (a.get("text_fereastra") or ""):
        r.append("fereastra mai spune «nu există în aplicație»")
    for k, x in a["refuzuri"].items():
        # [17.5-F14] refuzul la câmp al aplicației e 422 cu `erori_campuri` (core.erori.DateInvalide), nu 400: câmpul cerut și zero note noi rămân cerute
        if x.get("status") != 422 or x.get("note_noi") or (x.get("camp") and x.get("camp_cerut") and x["camp"] != x["camp_cerut"]):
            r.append("refuzul «%s»: %s" % (k, x))
    if a.get("d205_inainte") != a.get("d205_dupa"):
        r.append("D205 s-a schimbat după acordare")
    for k, x in a["permise"].items():
        if x.get("status") != 200:
            r.append("acordarea permisă «%s» refuzată: %s" % (k, x))
    if a.get("limita_un_an") != {"2024-03-01": ["461"], "2024-03-02": ["2675"]}:
        r.append("aniversarea de un an: %s" % a.get("limita_un_an"))
    if a.get("validare_autor") is True:
        r.append("nota de acordare a fost validată de autorul ei")
    if a.get("concurenta") and a["concurenta"].get("rezultat") != a["concurenta"].get("serial"):
        r.append("cursa interimar / acordare: %s" % a["concurenta"])
    r += _ac247(a.get("ac247"))
    return r


#: [17.5-F14, AC247] motivele listelor goale, în textul cerut de comandă (aceleași ca proba REAL)
MOTIVE_AC247 = T.MOTIVE_H15


def _ac247(x):
    """[17.5-F14, pct. 3 b (i)] Lista goală: selectul nu se vede și motivul ei se citește o singură dată în `.camp`-ul lui (`stare-goala--inline`); lista
    populată: piesa de alegere vizibilă, fără motiv rămas; contul nu e ales înainte de gestul omului, iar după gest are valoarea aleasă; înapoi la condițiile
    care golesc lista conturilor, motivul revine."""
    if not isinstance(x, dict) or not all(k in x for k in ("f1_gol", "f2_deschidere", "populat", "revenit", "cont_inainte", "cont_ales")):
        raise Nejudecabil("traseul AC247 (listă goală, apoi populată) nu s-a măsurat")
    r = []

    def gol(l, k, unde):
        o = (l or {}).get(k)
        if not isinstance(o, dict) or o.get("valori") or o.get("control") or o.get("motive") != [{"text": MOTIVE_AC247[k], "inline": True}]:
            r.append("%s: lista goală #%s nu arată o singură dată motivul ei în .camp (%s)" % (unde, k, o))

    def plin(l, k, unde, valori=None):
        o = (l or {}).get(k)
        if not isinstance(o, dict) or not o.get("valori") or o.get("control") is not True or o.get("motive"):
            r.append("%s: lista populată #%s fără piesa de alegere sau cu motiv rămas (%s)" % (unde, k, o))
        elif valori is not None and o["valori"] != valori:
            r.append("%s: variantele #%s: %s (se cer %s)" % (unde, k, o["valori"], valori))
    gol(x["f1_gol"], "op-asociat", "F1")
    gol(x["f1_gol"], "op-cont_creanta", "F1")
    plin(x["f2_deschidere"], "op-asociat", "F2 la deschidere")
    gol(x["f2_deschidere"], "op-cont_creanta", "F2 la deschidere")
    if x.get("beneficiar_inainte") != "" or x.get("beneficiar_ales") != x.get("beneficiar_cerut"):
        r.append("beneficiarul: înainte «%s», după gest «%s» (cerut «%s»)" % (x.get("beneficiar_inainte"), x.get("beneficiar_ales"), x.get("beneficiar_cerut")))
    plin(x["populat"], "op-cont_creanta", "F2 alta / nu / 2027-06-30", ["461"])
    if x.get("cont_inainte") != "":
        r.append("contul creanței e ales înaintea gestului: «%s»" % x.get("cont_inainte"))
    if x.get("cont_ales") != "461":
        r.append("contul ales prin gest: «%s» (se cere 461)" % x.get("cont_ales"))
    gol(x["revenit"], "op-cont_creanta", "F2 după relația nealeasă")
    if x.get("cont_revenit") != "":
        r.append("contul rămâne ales după golirea listei: «%s»" % x.get("cont_revenit"))
    return r


def _pre_h15(m):
    a = m.get("acord") or {}
    if not a.get("fixture") or a.get("optiuni_inainte") is None:
        raise Nejudecabil("firma, contractul sau formularul nu sunt pregătite")
    if a.get("d205_inainte") is None or a.get("d205_dupa") is None or not a.get("validare_citita"):
        raise Nejudecabil("validarea sau D205 necitite")
    c = a.get("concurenta") or {}
    if not c or len(set((c.get("piduri") or {}).values())) != 2:
        raise Nejudecabil("cursa nu identifică cele două tranzacții")


def _extra_h16(m):
    s, r = m["m1"], []
    if s.get("stare") != "Se aplică" or not s.get("text", "").startswith("Se aplică."):
        r.append("M1: %s" % s.get("text"))
    if s.get("persoane") != s.get("asteptat"):
        r.append("persoanele: %s, așteptat %s" % (s.get("persoane"), s.get("asteptat")))
    return r


def _extra_h17(m):
    s, r = m["m2"], []
    if s.get("stare") != "Se aplică" or s.get("ramas") != s.get("ramas_asteptat") or s.get("diferenta") != s.get("diferenta_asteptata"):
        r.append("M2: %s" % {k: s.get(k) for k in ("text", "ramas", "ramas_asteptat", "diferenta", "diferenta_asteptata")})
    if s.get("refuz_peste") != "Propunerea depășește cu 0,01 lei dreptul rămas de %s lei." % s.get("ramas_text"):
        r.append("refuzul peste dreptul rămas: %s" % s.get("refuz_peste"))
    return r


def _extra_h18(m):
    s, r = m["m4"], []
    if s.get("text") != "Se aplică. Venit cumulat 400.000,00 lei; marjă 109.850,00 lei până la plafonul 509.850,00 lei.":
        r.append("M4 cu legata cunoscută: %s" % s.get("text"))
    if not (s.get("text_lipsa") or "").startswith("Lipsesc date:"):
        r.append("M4 cu venitul legatei necunoscut: %s" % s.get("text_lipsa"))
    if s.get("text_egal") != "Se aplică. Venit cumulat 509.850,00 lei; marjă 0,00 lei până la plafonul 509.850,00 lei.":
        r.append("M4 la egalitate: %s" % s.get("text_egal"))
    if s.get("acces_strain") not in (403, 404):
        r.append("altă firmă fără acces: %s" % s.get("acces_strain"))
    return r


def _extra_h19(m):
    s, r = m["m5"], []
    if s.get("contributii") != s.get("asteptat"):
        r.append("contribuțiile: %s, așteptat %s" % (s.get("contributii"), s.get("asteptat")))
    if not (s.get("text_estimare") or "").startswith("Lipsesc date:") or s.get("cabinet_economie") != s.get("cabinet_economie_inainte"):
        r.append("estimarea a intrat în economia cabinetului: %s" % {k: s.get(k) for k in ("text_estimare", "cabinet_economie", "cabinet_economie_inainte")})
    return r


_PRE.update({"h.12": (_fixture("pj", "PJ nepregătită"),), "h.13": (_fixture("vot", "actul constitutiv lipsă"),), "h.14": (_fixture("t5", "balanța nefixată"),),
             "h.15": (_pre_h15,), "h.16": (_fixture("m1", "lipsesc etaloanele"),), "h.17": (_fixture("m2", "plafonul nesursat"),),
             "h.18": (_fixture("m4", "relația nepregătită"),), "h.19": (_fixture("m5", "activele neidentificate"),)})
_EXTRA.update({"h.12": (_extra_h12,), "h.13": (_extra_h13,), "h.14": (_extra_h14,), "h.15": (_extra_h15,), "h.16": (_extra_h16,), "h.17": (_extra_h17,),
               "h.18": (_extra_h18,), "h.19": (_extra_h19,)})

MUT.update({
    ("h.12", "pj_documentata"): lambda m: m,
    ("h.12", "retinere_implicita"): lambda m: _pune(m, ["pj", "incert", "impozit_afisat"], "640,00"),
    ("h.12", "refuz_general_pj"): lambda m: m["pj"]["impozabil"]["tabel"].pop() and m,
    ("h.12", "statut_nepregatit"): lambda m: _pune(m, ["pj", "fixture"], False),
    ("h.13", "vot_real"): lambda m: m,
    ("h.13", "unanimitate_precompletata"): lambda m: _pune(m, ["vot", "capital", "word_unanimitate"], True),
    ("h.13", "aprobata_fara_drepturi"): lambda m: _pune(m, ["vot", "lege", "nota"], True),
    ("h.13", "act_lipsa_fixture"): lambda m: _pune(m, ["vot", "fixture"], False),
    ("h.14", "rezerva_si_pierdere"): lambda m: m,
    ("h.14", "ignora_pierderea"): lambda m: _pune(m, ["t5", "pierdere", "texte"], ["Disponibil pentru propunere 50.000,00 lei; sursa 1171."]),
    ("h.14", "dubla_rezerva"): lambda m: _pune(m, ["t5", "plafon", "refuz"], "Distribuirea nu se poate înregistra: lipsește dovada repartizării la rezerva legală (2.000,00 lei, 129 = 1061)."),
    ("h.14", "balanta_nefixata"): lambda m: _pune(m, ["t5", "fixture"], False),
    ("h.15", "sensuri_probate"): lambda m: m,
    ("h.15", "confunda_sensul"): lambda m: m["acord"]["note"]["pozitiv"]["linii"].__setitem__(0, ["4551", "5121", m["acord"]["note"]["pozitiv"]["linii"][0][2]]) or m,
    ("h.15", "uita_anul_anterior"): lambda m: _pune(m, ["acord", "refuzuri", "interimar_decembrie", "status"], 200),
    ("h.15", "firma_sau_acte_nepregatite"): lambda m: _pune(m, ["acord", "fixture"], False),
    ("h.15", "conturi_documentate"): lambda m: m,
    ("h.15", "dobanda_contractuala_fara_nota_la_acordare"): lambda m: m,
    # [17.5-F14, AC247] presetarea se vede și în traseul populat: contul ales înaintea gestului omului
    ("h.15", "cont_presetat"): lambda m: _pune(_pune(m, ["acord", "cont_initial"], "461"), ["acord", "ac247", "cont_inainte"], "461"),
    ("h.15", "afilierea_presupusa"): lambda m: _pune(m, ["acord", "refuzuri", "cont_necompatibil", "status"], 200),
    ("h.15", "scadenta_singura_2675"): lambda m: _pune(m, ["acord", "conturi_oferite"], {**m["acord"]["conturi_oferite"], "afiliata_lung_dobanda": ["2675"]}),
    ("h.15", "registrul_de_azi"): lambda m: _pune(m, ["acord", "refuzuri", "asociat_intrat_dupa", "status"], 200),
    ("h.15", "contract_incomplet"): lambda m: _pune(m, ["acord", "refuzuri", "fara_scadenta", "note_noi"], 1),
    ("h.15", "regularizare_nepertinenta"): lambda m: _pune(m, ["acord", "refuzuri", "regularizare_ciorna", "status"], 200),
    ("h.15", "regularizare_diferenta_zero"): lambda m: m,
    ("h.15", "blocaj_pe_beneficiar"): lambda m: _pune(m, ["acord", "refuzuri", "interimar_alt_asociat", "status"], 200),
    ("h.15", "numai_ui"): lambda m: _pune(m, ["acord", "refuzuri", "api_direct", "note_noi"], 1),
    ("h.15", "dobanda_sau_d205"): lambda m: m["acord"]["note"]["pozitiv"]["linii"].append(["4551", "766", "10.00"]) or m,
    ("h.15", "martor_vechi_inversat"): lambda m: _pune(m, ["acord", "text_fereastra"], (m["acord"].get("text_fereastra") or "") + " Acordarea nu există în aplicație."),
    ("h.15", "document_pierdut"): lambda m: _pune(m, ["acord", "note", "pozitiv", "document"], ""),
    ("h.15", "validarea_sau_d205_necitite"): lambda m: _pune(m, ["acord", "d205_dupa"], None),
    ("h.15", "limita_un_an"): lambda m: m,
    ("h.15", "aprobari_ocolite"): lambda m: _pune(m, ["acord", "validare_autor"], True),
    ("h.15", "4531_eticheta_trunchiata"): lambda m: _pune(m, ["acord", "text_4531"], "4531 · Decontări cu entitățile asociate și entitățile controlate"),
    ("h.15", "interimar_concurent"): lambda m: _pune(m, ["acord", "concurenta", "rezultat"], {"interimar": "ok", "acordare": "ok"}),
    ("h.15", "doua_sesiuni_fara_ordine"): lambda m: _pune(m, ["acord", "concurenta", "piduri"], {"A": 1, "B": 1}),
    ("h.15", "regularizat_cu_excedent"): lambda m: m,
    ("h.16", "doi_asociati_si_luni"): lambda m: m,
    # [17.5-F14] persoanele măsurii sunt rânduri [nume, dividende, salariu, mixt] (colectorul h16): mutațiile lucrează pe poziții
    ("h.16", "doar_primul"): lambda m: m["m1"]["persoane"].__setitem__(1, [m["m1"]["persoane"][1][0]] + list(m["m1"]["persoane"][0][1:])) or m,
    ("h.16", "minim_anual"): lambda m: m["m1"]["persoane"][0].__setitem__(2, "41345.65") or m,
    ("h.16", "lipsesc_etaloane"): lambda m: _pune(m, ["m1", "fixture"], False),
    ("h.17", "sold_anual_voucher"): lambda m: m,
    ("h.17", "ignora_acordarea"): lambda m: _pune(m, ["m2", "ramas"], m["m2"]["ramas_plafon_intreg"]),
    ("h.17", "plafon_fix"): lambda m: _pune(m, ["m2", "diferenta"], "0.00"),
    ("h.17", "sursa_lipsa"): lambda m: _pune(m, ["m2", "fixture"], False),
    ("h.18", "cumul_cunoscut"): lambda m: m,
    ("h.18", "legata_zero"): lambda m: _pune(m, ["m4", "text_lipsa"], "Se aplică. Venit cumulat 500.000,00 lei; marjă 9.850,00 lei până la plafonul 509.850,00 lei."),
    ("h.18", "alta_firma"): lambda m: _pune(m, ["m4", "acces_strain"], 200),
    ("h.18", "relatie_nepregatita"): lambda m: _pune(m, ["m4", "fixture"], False),
    ("h.19", "active_documentate"): lambda m: m,
    ("h.19", "second_hand_eligibil"): lambda m: _pune(m, ["m5", "contributii"], {**m["m5"]["contributii"], "folosit": "3200.00"}),
    ("h.19", "estimare_in_cabinet"): lambda m: _pune(m, ["m5", "cabinet_economie"], "9.999,00"),
    ("h.19", "active_neidentificate"): lambda m: _pune(m, ["m5", "fixture"], False),
})


# ───────────────────────── colectarea (o dată pe rulare, pe copia 8019) ─────────────────────────
class Neexecutat(Exception):
    pass


class Colector:
    """Gesturile și măsurile, ca în proba REAL (e2e_fundatie_17_5_F12.py), cu măsurile suplimentare ale matricei. Scrie numai pe copia 8019."""

    def __init__(self, sql, baza):
        self.sql, self.baza = sql, baza

    # ── ajutoare ──
    @staticmethod
    def stabil(pg):
        pg.evaluate(T.STABIL)

    @staticmethod
    def api(pg, cale):
        return pg.evaluate("""async (cale) => { const t = sessionStorage.getItem('iconta_token');
          const r = await fetch(cale, {headers: {Authorization: 'Bearer ' + t}, cache: 'no-store'}); let dt = null; try { dt = await r.json(); } catch (e) {}
          return {status: r.status, date: dt}; }""", cale)

    @staticmethod
    def cerere(pg, metoda, cale, corp=None):
        return pg.evaluate("""async ([m, c, b]) => { const t = sessionStorage.getItem('iconta_token');
          const r = await fetch(c, {method: m, headers: {Authorization: 'Bearer ' + t, 'Content-Type': 'application/json'}, body: b ? JSON.stringify(b) : undefined, cache: 'no-store'});
          let dt = null; try { dt = await r.json(); } catch (e) {} return {status: r.status, date: dt}; }""", [metoda, cale, corp])

    @staticmethod
    def descarca_text(pg, cale, corp):
        """Un document generat de server (Word / PDF): octeții prin fetch, ca text extras (docx: textul paragrafelor și al celulelor; pdf: pdftotext)."""
        b64 = pg.evaluate("""async ([c, b]) => { const t = sessionStorage.getItem('iconta_token');
          const r = await fetch(c, {method: 'POST', headers: {Authorization: 'Bearer ' + t, 'Content-Type': 'application/json'}, body: JSON.stringify(b)});
          if (!r.ok) { let x = null; try { x = await r.json(); } catch (e) {} return {status: r.status, eroare: x}; }
          const a = new Uint8Array(await r.arrayBuffer()); let s = ''; for (const v of a) s += String.fromCharCode(v); return {status: r.status, b64: btoa(s)}; }""", [cale, corp])
        if b64.get("status") != 200:
            return {"status": b64.get("status"), "eroare": b64.get("eroare")}
        import base64
        import io
        import tempfile
        import zipfile
        date = base64.b64decode(b64["b64"])
        if cale.endswith("docx"):
            z = zipfile.ZipFile(io.BytesIO(date))
            x = z.read("word/document.xml").decode("utf-8")
            return {"status": 200, "text": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x.replace("</w:p>", "\n").replace("</w:tc>", " | ")))}
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(date)
            f.flush()
            t = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", f.name, "-"], capture_output=True).stdout.decode("utf-8")
        return {"status": 200, "text": re.sub(r"\s+", " ", t)}

    def tid(self, pg, nume):
        t = next((t for t in ((self.api(pg, "/tenants")["date"] or {}).get("tenants") or []) if t.get("nume") == nume), None)
        if not t:
            raise Neexecutat("firma %s lipsește" % nume)
        return t["id"]

    def card_cabinet(self, pg, titlu):
        from e2e_ferestre_17_5_Q5 import acasa
        acasa(pg)
        pg.wait_for_timeout(1200)
        c = pg.locator("button.cab-card").filter(has=pg.locator(".cab-card-titlu", has_text=re.compile("^%s$" % re.escape(titlu))))
        if titlu == "Recomandă":
            c = pg.locator("button.cab-banda").filter(has_text="Recomandă")
        c.first.wait_for(state="attached", timeout=20000)
        for _ in range(4):
            if c.first.is_visible():
                break
            pg.wait_for_timeout(800)
            for b in pg.locator("button[aria-expanded='false'][aria-controls]").all():
                if b.is_visible():
                    b.click()
                    pg.wait_for_timeout(300)
        c.first.scroll_into_view_if_needed()
        c.first.click()
        pg.wait_for_timeout(2200)
        self.stabil(pg)

    # ── h.1 Istoric facturi ──
    def h1(self, pg, z):
        from e2e_ferestre_17_5_Q5 import firma
        f1 = self.tid(pg, T.F1)
        r = self.api(pg, "/tenants/%d/facturi" % f1)
        fac = {f["id"]: f for f in ((r["date"] or {}).get("facturi") or [])}
        firma(pg, T.F1, "#fa-facturi")
        pg.locator(TOP + "#fac-istoric").click()
        pg.locator(TOP + "#fac-prev").wait_for(state="visible", timeout=30000)
        m = {"facturi": {}, "api_status": r["status"], "tenant": f1, "tenant_asteptat": f1}
        for fid in T.STORNO:
            if fid not in fac:
                raise Neexecutat("factura storno %d lipsește din API" % fid)
            rand = pg.locator(TOP + ".fac-frand-btn[data-id='%d']" % fid)
            for _ in range(30):
                if rand.count():
                    break
                mai = pg.locator(TOP + "#fac-mai-multe")
                (mai.first if mai.count() and mai.first.is_visible() else pg.locator(TOP + "#fac-prev")).click()
                pg.wait_for_timeout(700)
            rand.first.scroll_into_view_if_needed()
            m["facturi"][str(fid)] = {"api": {k: fac[fid].get(k) for k in ("id", "numar", "total", "total_de_plata", "moneda", "storno_din_id", "data_emitere")},
                                      "doc_dom": rand.first.get_attribute("data-doc"), "text": rand.first.inner_text().replace("\n", " ")}
        m["luna"] = m["luna_asteptata"] = str(fac[60]["data_emitere"])[:7]
        for rp in pg.locator(TOP + ".fac-frand-btn").all():
            ob = fac.get(int(rp.get_attribute("data-id")))
            if ob and ob.get("total") is not None and Decimal(str(ob["total"])) > 0 and rp.is_visible():
                m["pozitiv"] = {"doc": ob["numar"], "doc_dom": rp.get_attribute("data-doc"), "suma": ob["total_de_plata"] if ob.get("total_de_plata") is not None else ob["total"],
                                "moneda": ob.get("moneda") or "lei", "text": rp.locator(".pf-frand-suma").inner_text()}
                break
        ruta, atingeri = re.compile(r"/tenants/%d/facturi[?]" % f1), []

        def raspuns(route):
            o = route.fetch()
            b = o.json()
            for x in b.get("facturi", []):
                if x["id"] == 60:
                    x.update(total_de_plata=None, total=-125)
                    atingeri.append(60)
            route.fulfill(response=o, json=b)
        pg.route(ruta, raspuns)
        try:
            firma(pg, T.F1, "#fa-facturi")
            pg.locator(TOP + "#fac-istoric").click()
            # Așteaptă lista interceptată înainte de a decide dacă trebuie schimbată luna.
            pg.locator(TOP + "#fac-prev").wait_for(state="visible", timeout=30000)
            rand = pg.locator(TOP + ".fac-frand-btn[data-id='60']")
            for _ in range(30):
                if rand.count() and rand.first.is_visible():
                    break
                mai = pg.locator(TOP + "#fac-mai-multe")
                (mai if mai.count() and mai.first.is_visible() else pg.locator(TOP + "#fac-prev")).first.click()
                pg.wait_for_timeout(700)
            rand.first.wait_for(state="visible")
            m["fallback"] = dict(id=60, doc_dom=rand.first.get_attribute("data-doc"), atingeri=len(atingeri), text=rand.first.inner_text())
        finally:
            pg.unroute(ruta, raspuns)
        return m

    # ── h.2 Consolidare (reală și sintetică) ──
    def _consolidare(self, pg, sursa=None):
        ruta = "**/cabinet/consolidare"
        if sursa is not None:
            pg.route(ruta, lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(sursa)))
        try:
            a = {"status": 200, "date": sursa} if sursa is not None else self.api(pg, "/cabinet/consolidare")
            self.card_cabinet(pg, "Consolidare")
            pg.locator(TOP + ".pf-frand").first.wait_for(state="visible", timeout=30000)
            rand = pg.evaluate("() => {" + T.SUS + T.TXT + " return [...top.querySelectorAll('.pf-frand')].map(r => [...r.children].map(txt)); }")
        finally:
            if sursa is not None:
                pg.unroute(ruta)
        corp = [x for x in rand if x and x[0] not in ("Firma", "Total")]
        tot = [x for x in rand if x and x[0] == "Total"]
        return {"api": a["date"], "api_status": a["status"], "randuri": corp, "total": tot[0] if len(tot) == 1 else []}

    def h2(self, pg, z):
        real = self.api(pg, "/cabinet/consolidare")["date"] or {}
        baza = {k: v for k, v in real.items() if k not in ("firme", "total")}
        k5 = {"venituri": 1000, "cheltuieli": 250, "profit": 750, "cash": -5354.56}
        ka = {"venituri": 0, "cheltuieli": 250, "profit": -250, "cash": 2329.56}
        sint = dict(baza, firme=[{"nume": T.F5, "kpi": k5}, {"nume": "A-12", "kpi": ka}],
                    total={"venituri": 1000, "cheltuieli": 500, "profit": 500, "cash": -3025})
        nul = dict(sint, firme=sint["firme"] + [{"nume": "Firma fără cifre", "kpi": None}])
        m = self._consolidare(pg)
        m["variante"] = {"sintetic": self._consolidare(pg, sint), "sintetic_null": self._consolidare(pg, nul)}
        return m

    # ── h.3 De validat ──
    def h3(self, pg, z):
        from e2e_ferestre_17_5_Q5 import acasa
        acasa(pg)
        pg.wait_for_timeout(1200)
        pg.locator("button.cab-card:has([data-cheie='validat'])").first.click()
        pg.wait_for_timeout(3000)
        self.stabil(pg)
        tenant = self.tid(pg, T.F1)
        note = []
        for grup in pg.locator(TOP + "tbody.tn-nota[data-tenant='%d'][data-ciorna]" % tenant).all():
            nid = int(grup.get_attribute("data-ciorna"))
            neg = self.sql('SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id=%%s AND suma < 0 ORDER BY id' % T.SCHEMA_F1, (nid,))
            if not neg or not grup.is_visible():
                continue
            toate = self.sql('SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id=%%s ORDER BY id' % T.SCHEMA_F1, (nid,))
            if not grup.locator(".tn-detaliu").is_visible():
                grup.locator(".tn-deschide").click()
            celule = grup.locator(".tn-detaliu .tn-linii tbody td.fd-td-num")
            celule.first.wait_for(state="visible")
            linii = grup.locator(".tn-detaliu .tn-linii tbody tr").evaluate_all("rs => rs.map(r => [...r.cells].slice(0,3).map(c => c.innerText.trim()))")
            doc = self.sql('SELECT document_ref FROM "%s".inregistrari WHERE id=%%s' % T.SCHEMA_F1, (nid,))[0][0]
            sumar = grup.locator("td").evaluate_all("cs => cs.map(c => c.innerText.trim()).filter(t => /\\d+,\\d{2}/.test(t))")
            note.append({"id": nid, "tenant": tenant, "deschis": grup.locator(".tn-detaliu").is_visible(),
                         "asteptate": [T.fmt_bani(v) for _, _, v in neg], "conturi_sql": [[str(a), str(b), T.fmt_bani(v)] for a, b, v in neg],
                         "linii": linii, "linii_toate": linii, "sql_toate": [[str(a), str(b), str(v)] for a, b, v in toate],
                         "celule": [c.inner_text().strip() for c in celule.all() if c.is_visible()], "document": doc, "sumar": sumar})
            if len(note) == 3:
                break
        text = pg.evaluate("() => {" + T.SUS + " return top.innerText; }")
        return {"titlu": pg.locator(TOP + "h2.pf-titlu").inner_text(), "tenant": tenant, "tenant_asteptat": tenant, "ramura": "De validat", "detalii": note,
                "cratime": T.RX_CRATIMA.findall(text), "minusuri": sorted(set(T.RX_MINUS.findall(text))), "asteptate": [v for n in note for v in n["asteptate"]],
                "sumare": [s_ for n in note for s_ in n["sumar"] if M in s_], "document": note[0]["document"] if note else None,
                "document_sursa": note[0]["document"] if note else None}

    # ── h.4 editorul notei (martor) ──
    def h4(self, pg, z):
        from e2e_ferestre_17_5_Q5 import firma
        f1 = self.tid(pg, T.F1)
        doc = "Notă contabilă SF12L-%s din 02.11.2026" % z
        descr = "Proba F12 lot -12 " + z
        linie = {"debit": "628", "credit": "5121", "suma": 12.34, "centru_cost_id": None, "partener_cui": "", "partener_nume": ""}
        p = self.cerere(pg, "POST", "/tenants/%d/jurnal" % f1, {"descriere": descr, "data": "2026-11-02", "document_ref": doc, "linii": [linie]})
        nid = (p["date"] or {}).get("id") or (p["date"] or {}).get("nota_id") or (p["date"] or {}).get("inregistrare_id")
        if p["status"] not in (200, 201) or not nid:
            return {"neexecutat": "ciorna de probă nu s-a putut crea"}
        m = {"tenant": f1, "nid": nid, "document": doc, "ciorna_editabila": True, "descriere_trimisa": descr,
             "negativ": self.cerere(pg, "POST", "/tenants/%d/jurnal" % f1, {"descriere": "Proba F12 negativ", "data": "2026-11-02", "document_ref": doc + " bis",
                                                                             "linii": [dict(linie, suma=-12.34)]})}
        firma(pg, T.F1, "#fa-jurnal")
        for _ in range(6):
            self.stabil(pg)
            pg.wait_for_function("() => {" + T.SUS + " return !!top && /Luna \\d{2}\\/\\d{4}/.test(top.innerText); }", timeout=20000)
            lm = re.search(r"Luna (\d{2})/(\d{4})", pg.evaluate("() => {" + T.SUS + " return top.innerText; }"))
            acum = (int(lm.group(2)), int(lm.group(1)))
            if acum == (2026, 11):
                break
            pg.locator(TOP + ("#j-next" if acum < (2026, 11) else "#j-prev")).first.click()
            pg.wait_for_timeout(1500)
        b = pg.locator(TOP + "[data-edit='%s']" % nid)
        b.first.wait_for(state="attached", timeout=30000)
        d_ = pg.locator(TOP + "tbody[data-nota-id='%s'] button.tn-deschide" % nid).first
        d_.scroll_into_view_if_needed()
        if d_.get_attribute("aria-expanded") != "true":
            d_.click()
        b.first.wait_for(state="visible", timeout=10000)
        b.first.click()
        pg.locator(TOP + "#je-salveaza").wait_for(state="visible", timeout=20000)
        self.stabil(pg)
        camp = pg.locator(TOP + ".je-sum").first
        m["inainte"] = m["valoare_a"] = camp.input_value()
        camp.fill("56.78")
        camp.blur()
        pg.wait_for_timeout(300)
        m["dupa_blur"] = m["valoare_b"] = m["text_brut"] = camp.input_value()
        cap = []

        def prinde(rq):
            if rq.method in ("PUT", "POST") and "/jurnal" in rq.url:
                cap.append({"metoda": rq.method, "url": rq.url.split(":8019")[-1].split("?")[0], "corp": rq.post_data})
        pg.on("request", prinde)
        try:
            pg.locator(TOP + "#je-salveaza").click()
            pg.wait_for_timeout(2500)
        finally:
            pg.remove_listener("request", prinde)
        m["cereri"] = cap
        m["corelat"] = len(cap) == 1 and cap[0]["url"].endswith("/jurnal/%s" % nid)
        try:
            m["canonic"] = str(json.loads(cap[0]["corp"])["linii"][0]["suma"])
        except Exception:   # noqa: BLE001
            m["canonic"] = None
        m["refuz_la_salvare"] = pg.locator(TOP + ".refuz-salvare").count() > 0 and pg.locator(TOP + ".refuz-salvare").first.is_visible()
        m["in_baza"] = [[a, c, str(s_)] for a, c, s_ in self.sql('SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s ORDER BY id'
                                                               % T.SCHEMA_F1, (nid,))]
        m["descriere_salvata"] = self.sql('SELECT descriere FROM "%s".inregistrari WHERE id = %%s' % T.SCHEMA_F1, (nid,))[0][0]
        return m

    # ── h.5 semnul «?» ──
    def semn_si_ajutor(self, pg, ids, intarzie=None):
        t = pg.evaluate(T.JS_TITLU)
        out = {"titlu": t, "ajutor": None}
        if t and len(t.get("semne") or []) == 1:
            cereri = {}

            def prinde(rs):
                mm = re.search(r"/ajutor/(F\d+)$", rs.url.split("?")[0])
                if mm:
                    try:
                        j = rs.json()
                    except Exception:   # noqa: BLE001
                        j = {}
                    cereri[mm.group(1)] = {"status": rs.status, "titlu": j.get("titlu"), "sha_text": T.sha((j.get("ajutor") or "").encode())}
            if intarzie:   # răspunsul primului ID al grupului întârziat: al doilea sosește înainte
                pg.route("**/ajutor/%s" % intarzie, lambda r: (pg.wait_for_timeout(900), r.continue_()))
            pg.on("response", prinde)
            try:
                pg.locator(TOP + "h2.pf-titlu [data-ajutor]").first.click()
                pg.wait_for_timeout(1500 + (1200 if intarzie else 0))
                self.stabil(pg)
                a = pg.evaluate(T.JS_AJUTOR)
                a["cereri"] = cereri
                a["origine"] = "/ajutor" if cereri else None
                a["text_rezerva"] = bool(re.search(r"Ajutorul nu s-a putut încărca", " ".join(a.get("linii") or [])))
                out["ajutor"] = a
            finally:
                pg.remove_listener("response", prinde)
                if intarzie:
                    pg.unroute("**/ajutor/%s" % intarzie)
        return out

    def h5(self, pg, z):
        from e2e_ferestre_17_5_Q5 import firma
        m = {"trasee": {}, "controale": {}, "anexa_sha": T.sha((RAD / "docs/dovezi/17_5_F12/anexa_ajutor_17_5_F12.json").read_bytes())
             if (RAD / "docs/dovezi/17_5_F12/anexa_ajutor_17_5_F12.json").exists() else None, "anexa_univoca": True}
        for cheie, context, fereastra, fid in T.TRASEE:
            if context == "cabinet":
                self.card_cabinet(pg, fereastra)
            else:
                firma(pg, T.F1, T.SEL_FIRMA[fereastra])
                pg.wait_for_timeout(2200)
                self.stabil(pg)
            x = self.semn_si_ajutor(pg, [fid])
            x["traseu"] = cheie
            x["captura"] = "%s_%s" % (cheie, z)
            m["trasee"][cheie] = x
        self.card_cabinet(pg, "Control fiscal")
        m["controale"]["Control fiscal"] = self.semn_si_ajutor(pg, ["F022"])
        self.card_cabinet(pg, "Control fiscal")
        pg.locator(TOP + "tbody tr", has_text=T.F1).locator("button", has_text="Deschide").first.click()
        pg.wait_for_timeout(2200)
        m["controale"]["Detaliu firmă"] = self.semn_si_ajutor(pg, ["F022"])
        self.card_cabinet(pg, "Termene")
        pg.locator(TOP + "tbody tr button", has_text="Deschide").first.click()
        pg.wait_for_timeout(2200)
        m["controale"]["Detaliu termen"] = self.semn_si_ajutor(pg, ["F081", "F093"])
        firma(pg, T.F1, "#fa-verificari")
        pg.wait_for_timeout(2200)
        m["controale"]["Verificări"] = self.semn_si_ajutor(pg, ["F101"])
        firma(pg, T.F1, "#fa-fisacont")
        pg.wait_for_timeout(2200)
        m["controale"]["Cartea mare"] = self.semn_si_ajutor(pg, ["F061"])
        # garda și catalogul: pe catalogul real nicio constatare și numai delta anexei; pe copiile controlate, constatarea cerută
        m["garda"], m["catalog_delta"] = _garda_ajutor(), _delta_catalog()
        par = copy.deepcopy(m)
        self.card_cabinet(pg, "Termene")
        pg.locator(TOP + "tbody tr button", has_text="Deschide").first.click()
        pg.wait_for_timeout(2200)
        par["controale"]["Detaliu termen"] = self.semn_si_ajutor(pg, ["F081", "F093"], intarzie="F081")
        martor = copy.deepcopy(m)
        martor["garda"] = _garda_ajutor(fara_text="F280")
        delta = copy.deepcopy(m)
        delta["catalog_delta"] = _delta_catalog(altereaza=True)
        m["variante"] = {"raspunsuri_paralele": par, "martor_fara_text": martor, "delta_straina": delta}
        return m

    # ── h.7 martorul auditului ──
    def h7(self, pg, z):
        f7 = {"id": self.tid(pg, T.F7), "nume": T.F7}
        if self.sql('SELECT cont, sold_debitor::text, sold_creditor::text FROM "%s".solduri_initiale WHERE cont = \'5121\'' % T.SCHEMA_F7) != [("5121", "10000.00", "0.00")]:
            return {"neexecutat": "balanța F7 nu e cea a copiei"}
        if self.sql('UPDATE "%s".solduri_initiale SET sold_debitor = 10001 WHERE cont = \'5121\' AND sold_debitor = 10000 RETURNING cont' % T.SCHEMA_F7) != [("5121",)]:
            return {"neexecutat": "pregătirea n-a modificat contul de probă"}
        m = {"firma": f7}
        try:
            m["sold_pregatit"] = [list(x) for x in self.sql('SELECT cont, sold_debitor::text, sold_creditor::text FROM "%s".solduri_initiale WHERE cont = \'5121\'' % T.SCHEMA_F7)]
            m["sold_confirmat"] = m["sold_pregatit"] == [["5121", "10001.00", "0.00"]]
            self.card_cabinet(pg, "Control fiscal")
            pg.locator(TOP + "tbody tr", has_text=T.F7).locator("button", has_text="Deschide").first.click()
            b = pg.locator(TOP + "#cf-audit-run")
            b.first.wait_for(state="visible", timeout=30000)
            m["nivel_audit"] = pg.evaluate("() => document.querySelectorAll('.fereastra-overlay:not(.fundal)').length")
            scrieri = []

            def prinde(rq):
                if rq.method != "GET":
                    scrieri.append([rq.method, rq.url.split(":8019")[-1].split("?")[0]])
            pg.on("request", prinde)
            try:
                with pg.expect_response(lambda rs: "/audit-preluare" in rs.url and rs.request.method == "POST", timeout=60000) as ri:
                    b.first.scroll_into_view_if_needed()
                    b.first.click()
                m["constatari"] = (ri.value.json() or {}).get("constatari")
                pg.wait_for_timeout(2000)
                self.stabil(pg)
                bloc = pg.locator(TOP + ".cf-audit-ultimul")
                if not bloc.count():
                    bloc = pg.locator(TOP + "div.cf-audit-primul")
                bi = bloc.locator("button[data-ecran-destinatie='import_pas'][data-pas='Solduri inițiale']")
                m["nr_butoane_pas"] = bi.count()
                if bi.count():
                    bi.first.scroll_into_view_if_needed()
                    bi.first.click()
                    pg.wait_for_timeout(2500)
                    self.stabil(pg)
                    m["dupa_clic"] = pg.evaluate("() => {" + T.SUS + T.TXT + " return {antet: txt(top.querySelector('.fereastra-antet')), nivel: document.querySelectorAll('.fereastra-overlay:not(.fundal)').length}; }")
                    pg.locator(TOP + ".fereastra-antet .nav-inapoi").first.click()
                    pg.wait_for_timeout(2500)
                    self.stabil(pg)
                    m["dupa_inapoi"] = pg.evaluate("() => {" + T.SUS + T.TXT + T.VIZ + """ return {antet: txt(top.querySelector('.fereastra-antet')), are_audit: top.querySelectorAll('#cf-audit-run').length,
                        nivel: document.querySelectorAll('.fereastra-overlay:not(.fundal)').length,
                        constatare_vizibila: /Balanța: debit 17\\.201,00 lei, credit 17\\.200,00 lei/.test(top.innerText)}; }""")
            finally:
                pg.remove_listener("request", prinde)
            m["scrieri"] = scrieri
            return m
        finally:
            self.sql('UPDATE "%s".solduri_initiale SET sold_debitor = 10000 WHERE cont = \'5121\' AND sold_debitor = 10001 RETURNING cont' % T.SCHEMA_F7)

    # ── h.20 NIR 3 (starea B) și martorul stării A ──
    def h20(self, pg, z):
        from e2e_ferestre_17_5_Q5 import firma
        firma(pg, T.F1, "#fa-stocuri")
        pg.locator(TOP + "[data-card='nir']").click()
        pg.locator(TOP + ".nir-deschide").first.wait_for(state="visible", timeout=30000)
        pg.wait_for_timeout(800)
        t = pg.evaluate("() => [...document.querySelectorAll('" + TOP + ".nir-deschide')].map(b => { let e = b; for (let i = 0; i < 6 && e && !/NIR \\d/.test(e.innerText || ''); i++) e = e.parentElement; return (e ? e.innerText : '').replace(/\\s+/g, ' ').slice(0, 60); })")
        idx = next((i for i, x in enumerate(t) if re.match(r"NIR 3 · 19\.10\.2026", x)), None)
        if idx is None:
            return {"neexecutat": "NIR 3 lipsește"}
        pg.locator(TOP + ".nir-deschide").nth(idx).click()
        pg.wait_for_timeout(1800)
        self.stabil(pg)
        m = {"fereastra": pg.evaluate(T.JS_LOCURI), "proba_b": True}
        # [17.5-F14] aceeași măsură ca proba REAL bd54998a: ultimul rând al tabelului de articole, în limitele vizibile ale strămoșilor și ale ferestrei
        m["ultimul_articol_accesibil"] = pg.evaluate(T.JS_ARTICOL_NIR)
        m["subtitlu_dupa_derulare"] = pg.evaluate("async () => {" + T.SUS + """ const s = [...top.querySelectorAll('h3')].find(e => /Notele NIR-ului/.test(e.textContent)); if (!s) return false;
            s.scrollIntoView({block: 'nearest'}); await new Promise(x => setTimeout(x, 300)); const jos = top.querySelector('.fereastra-jos'); const jt = jos ? jos.getBoundingClientRect().top : innerHeight;
            const b = s.getBoundingClientRect(); const h = document.elementFromPoint(b.left + 20, b.top + b.height / 2); return b.top >= 0 && b.bottom <= jt + 1 && !!h && (s.contains(h) || h === s); }""")
        self.card_cabinet(pg, "Setări cont")   # martorul stării A: fereastra fără tabel, corpul e singurul loc care derulează
        m["variante"] = {"stare_a": {"fereastra": pg.evaluate(T.JS_LOCURI), "judecata_proprie": True, "proba_b": True}}
        return m

    # ── h.21 Mișcări ──
    def h21(self, pg, z):
        from e2e_ferestre_17_5_Q5 import firma
        f1 = self.tid(pg, T.F1)
        firma(pg, T.F1, "#fa-stocuri")
        pg.locator(TOP + "#cv-toggle").wait_for(state="attached", timeout=30000)
        pg.locator(TOP + "#cv-toggle").click()
        pg.locator(TOP + '[data-selectie="cv"]').click()
        pg.locator(TOP + "#cv-intrare").wait_for(state="attached", timeout=30000)
        pg.wait_for_timeout(1200)
        self.stabil(pg)
        # [17.5-F14, pct. 3 a] aceeași măsură a butoanelor ca proba REAL (bd54998a: #cv-nm-set și «secundar în corp»), plus cele trei ID-uri separat
        b = pg.evaluate("() => {" + T.SUS + T.VIZ + T.TXT + """ const j = top.querySelector('.fereastra-jos'); const jt = j ? j.getBoundingClientRect().top : innerHeight;
            return [...top.querySelectorAll('button')].filter(x => /buton-primar|fj-principal/.test(x.className) || x.id === "cv-nm-set" || /^(Intrare|Ieșire)/.test(txt(x))).map(x => { const r = x.getBoundingClientRect();
              const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); const inb = !!(j && j.contains(x));
              return {id: x.id, text: txt(x), primar: /buton-primar|fj-principal/.test(x.className), in_bara: inb, secundar_in_corp: !!x.closest('.fereastra-corp') && x.classList.contains('buton-secundar') && viz(x), activ: !x.disabled && x.getAttribute('aria-disabled') !== 'true',
                      vizibil: viz(x) && r.top >= 0 && r.bottom <= (inb ? innerHeight : jt) + 1, lovit: !!h && x.contains(h), r: [r.x, r.y, r.width, r.height]}; }); }""")
        m = {"butoane": b, "scroll": pg.evaluate("() => {" + T.SUS + " const c = top.querySelector('.fereastra-corp'); return c ? c.scrollTop : null; }"),
             "cantitativ_valoric": self.sql('SELECT metoda_stoc FROM "%s".firma_profil WHERE id = 1' % T.SCHEMA_F1)[0][0] == "cantitativ_valoric",
             "ids_la_deschidere": pg.evaluate(JS_IDS_H21)}
        intrare = pg.locator(TOP + "button").filter(has_text=re.compile(r"^\s*Intrare\s*$")).first
        intrare.click()   # fără articol și fără denumire: refuzul stă lângă câmp
        pg.wait_for_timeout(800)
        m["refuz_camp"] = pg.locator(TOP + ".msg-eroare, .camp-eroare, [id$='-eroare']").filter(has_text=re.compile("articol|nume", re.I)).count() > 0
        den, doc = "Proba F12L miscari " + z, "SF12L-MISC-" + z
        clic = {"denumire": den, "document": doc, "tenant": f1}
        pg.locator(TOP + "#cv-art").select_option("")
        pg.locator(TOP + "#cv-den").fill(den)
        pg.locator(TOP + "#cv-cant").fill("3")
        pg.locator(TOP + "#cv-pret").fill("7")
        pg.locator(TOP + "#cv-doc").fill(doc)
        cap, toate = [], []

        def prinde(rq):
            if rq.method == "POST":
                toate.append({"url": rq.url.split("?")[0]})
                if rq.url.split("?")[0].endswith("/stocuri/intrare"):
                    cap.append({"url": rq.url.split(":8019")[-1].split("?")[0], "corp": rq.post_data})
        pg.on("request", prinde)
        try:
            intrare.click()
            pg.wait_for_timeout(2500)
        finally:
            pg.remove_listener("request", prinde)
        clic["cereri"], clic["toate_cererile"] = cap, toate
        clic["miscari"] = [list(x) for x in self.sql('SELECT tip, cantitate::text, valoare::text FROM "%s".miscari_stoc WHERE document = %%s ORDER BY id' % T.SCHEMA_F1, (doc,))]
        m["clic"] = clic
        # după intrare ecranul își redesenează zona (sectiuneaCV), iar cadrul transformă din nou bara: cele trei ID-uri, măsurate iar
        pg.wait_for_timeout(1200)
        self.stabil(pg)
        # După salvare editorul este din nou pliat. Aceeași alegere trebuie să refacă bara.
        pg.locator(TOP + '[data-selectie="cv"][aria-expanded="false"]').click()
        self.stabil(pg)
        m["ids_dupa_redesenare"] = pg.evaluate(JS_IDS_H21)
        return m

    # ── h.27 AC243 ──
    def h27(self, pg, z):
        self.card_cabinet(pg, "Control fiscal")
        pg.locator(TOP + "tbody tr", has_text=T.F1).locator("button", has_text="Deschide").first.click()
        pg.locator(TOP + ".cf-extern-btn").first.wait_for(state="visible", timeout=30000)
        self.stabil(pg)
        b = pg.evaluate("() => {" + T.SUS + """ return [...top.querySelectorAll('.cf-extern-btn')].map(x => { const r = x.getBoundingClientRect(), c = getComputedStyle(x); const g = document.createRange(); g.selectNodeContents(x); const t = g.getBoundingClientRect();
              return {text: x.textContent.trim(), linii: new Set([...g.getClientRects()].filter(a => a.width > 0).map(a => Math.round(a.top))).size, h: r.height, w: r.width, lh: parseFloat(c.lineHeight),
                      in_caseta: t.top >= r.top - 1 && t.bottom <= r.bottom + 1 && t.left >= r.left - 1 && t.right <= r.right + 1}; }); }""")
        return {"butoane": b}

    # ── h.28 AC245 ──
    def _numerotare(self, pg, nume):
        from e2e_ferestre_17_5_Q5 import firma
        firma(pg, nume, "#fa-facturi")
        pg.locator(TOP + "#fac-emite").click()
        pg.locator(TOP + "#em-schimba-serie").wait_for(state="attached", timeout=30000)
        self.stabil(pg)
        numere = pg.locator(TOP + "#em-numar b").all_inner_texts()
        pg.locator(TOP + "#em-schimba-serie").click()
        pg.wait_for_timeout(1800)
        self.stabil(pg)
        x = pg.evaluate("() => {" + T.SUS + T.TXT + " return {antet: txt(top.querySelector('.fereastra-antet')), titlu: txt(top.querySelector('h2.pf-titlu')), text: txt(top.querySelector('.fereastra-corp'))}; }")
        x["campuri"] = [v.input_value() for v in pg.locator(TOP + ".fereastra-corp input:visible").all()]
        x["numere"] = numere
        return x

    def h28(self, pg, z):
        x = self._numerotare(pg, T.F1)
        if len(x["numere"]) != 2:
            return {"neexecutat": "seria și numărul F1 neidentificate"}
        x.update({"serie": x["numere"][0], "urmator": x["numere"][1], "serie_referinta": x["numere"][0]})
        # martorul firmei fără serie: seria F1 golită pe copie, numai pe durata gestului
        vechi = self.sql('SELECT serie_factura FROM "%s".firma_profil WHERE id = 1' % T.SCHEMA_F1)[0][0]
        self.sql('UPDATE "%s".firma_profil SET serie_factura = NULL WHERE id = 1 RETURNING id' % T.SCHEMA_F1)
        try:
            f = self._numerotare(pg, T.F1)
            f.update({"fara_serie": True, "judecata_proprie": True, "serie_referinta": ""})
        finally:
            self.sql('UPDATE "%s".firma_profil SET serie_factura = %%s WHERE id = 1 RETURNING id' % T.SCHEMA_F1, (vechi,))
        x["variante"] = {"fara_serie": f}
        return x


def _garda_ajutor(fara_text=None):
    """Constatările gărzii F11-AJUTOR (verificator_conformitate.reguli_f11) pe sursele arborelui și pe catalog; `fara_text` = ID-ul al cărui text de ajutor
    se golește într-o copie controlată a catalogului (în memorie)."""
    import ast
    import glob
    src = (RAD / "verificator_conformitate.py").read_text(encoding="utf-8")
    ns = {"re": re}
    for n in ast.parse(src).body:
        nume = n.name if isinstance(n, ast.FunctionDef) else (n.targets[0].id if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) else None)
        if nume in ("reguli_f11", "_decodeaza_js", "_ids_semne", "AJUTOR_TITLURI_F11", "FARA_AJUTOR_F11"):
            exec(ast.get_source_segment(src, n), ns)
    cat = (RAD / "FUNCTIONALITATI.csv").read_text(encoding="utf-8")
    if fara_text:
        import io
        rows = list(csv.reader(io.StringIO(cat)))
        i = rows[0].index("ajutor")
        for r in rows[1:]:
            if r[2] == fara_text:
                r[i] = ""
        b = io.StringIO()
        csv.writer(b, lineterminator="\n").writerows(rows)
        cat = b.getvalue()
    surse = {str(Path(p).relative_to(RAD)): Path(p).read_text(encoding="utf-8") for p in sorted(glob.glob(str(RAD / "static/js/**/*.js"), recursive=True))}
    return [x[3] for x in ns["reguli_f11"](surse, (RAD / "static/js/cadru.js").read_text(encoding="utf-8"), cat)]


# Preluarea publicată F17 conține anexa F12 și diagnosticul F14.
# Cele două probe istorice au nevoie de versiunile de la acea preluare.
_PRELUARE_F17 = "2fce0134602391b6ac4fe341a89eeca4245efdea"


def _versiune(rev, cale):
    return subprocess.check_output(["git", "show", rev + ":" + cale], cwd=str(_depozit()), encoding="utf-8")


def _delta_catalog(altereaza=False):
    """Verifică adăugarea inițială F269–F286, păstrarea ei și absența altor modificări în lotul curent."""
    import io

    def citeste(rev):
        return list(csv.DictReader(io.StringIO(_versiune(rev, "FUNCTIONALITATI.csv"))))

    baza = subprocess.check_output(["git", "merge-base", "HEAD", "main"], cwd=str(_depozit()), text=True).strip()
    vechi, preluat, publicat = citeste(_PRELUARE_F17 + "^"), citeste(_PRELUARE_F17), citeste(baza)
    nou = list(csv.DictReader(io.StringIO((RAD / "FUNCTIONALITATI.csv").read_text(encoding="utf-8"))))
    if not vechi or not publicat or not nou:
        return ["catalog lipsă sau gol"]
    if altereaza:
        nou[0] = dict(nou[0], Descriere=nou[0]["Descriere"] + " (schimbat)")
    anexa = json.loads((RAD / "docs/dovezi/17_5_F12/anexa_ajutor_17_5_F12.json").read_text(encoding="utf-8"))["randuri_catalog"]
    r = []
    if preluat[:len(vechi)] != vechi or nou[:len(preluat)] != preluat:
        r.append("rânduri existente schimbate sau mutate")
    if preluat[len(vechi):] != [{k: a[k] for k in vechi[0]} for a in anexa]:
        r.append("rândurile noi diferă de anexă")
    if nou != publicat or list(nou[0]) != list(publicat[0]):
        r.append("catalogul diferă de baza lotului curent")
    if len({x["ID"] for x in nou}) != len(nou):
        r.append("ID dublat")
    return r


class ColectorTehnic(Colector):
    """Probele tehnice (cheia «tehnic»): lanțul CMP, inventarul la dată, D406 Stocuri, concurența, testele aduse la zi și scriptul de diagnostic."""

    def efemer(self):
        import io
        from core import db, tenant_provisioning as tprov
        from core import test_stocuri_cmp_17_5_F8 as f
        db.init_pool()
        with db.get_conn() as c:
            with c.cursor() as cur:
                cur.execute("SELECT current_database()")
                if cur.fetchone()[0] != "iconta_test":
                    raise Neexecutat("conexiunea nu e la copia de probă")
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % f.SCH)
                cur.execute(tprov.parametrizeaza_template(io.open(str(RAD / "tenant_template.sql"), encoding="utf-8").read(), f.SCH))
                cur.execute("SET LOCAL search_path TO %s, public" % f.SCH)
                cur.execute("INSERT INTO firma_profil (id, nume, cui, platitor_tva, forma_juridica, capital_subscris, metoda_stoc) VALUES (1, 'F8 SRL', '14399840', true, 'SRL', 200, 'cantitativ_valoric')")
            c.commit()
        return db, f

    def sterge_efemer(self):
        from core import db
        from core import test_stocuri_cmp_17_5_F8 as f
        with db.get_conn() as c:
            with c.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % f.SCH)
                cur.execute("DELETE FROM public.audit_log WHERE actiune = 'stoc_miscare_stearsa' AND detalii->>'schema' = %s", (f.SCH,))
            c.commit()

    def istoric_f1(self, pg):
        articole = self.sql("SELECT id, denumire FROM tenant_9049.articole WHERE id=1")
        miscari = self.sql("SELECT m.id,m.articol_id,m.data::text,m.document,m.valoare::text,m.inregistrare_id,i.status FROM tenant_9049.miscari_stoc m LEFT JOIN "
                           "tenant_9049.inregistrari i ON i.id=m.inregistrare_id WHERE m.id IN (52,53) ORDER BY m.id")
        linii = self.sql("SELECT inregistrare_id,cont_debit,cont_credit,suma::text FROM tenant_9049.inregistrari_linii WHERE inregistrare_id IN (248,251) ORDER BY id")
        return {"articol": list(articole[0]) if articole else None, "miscari": [list(x) for x in miscari], "linii": [list(x) for x in linii]}

    def h8(self, pg):
        from core import stocuri_lant as sl
        istoric = self.istoric_f1(pg)
        db, f = self.efemer()
        try:
            with db.get_conn(f.SCH) as c:
                aid = f._sold(c, 10, 50)
                _na, ma, va = f._iesire(c, aid, f.Z3, 2, "Factură F1A nr. 2 din 15.10.2026")
                _nb, mb, vb = f._iesire(c, aid, f.Z4, 4, "Factură F1A nr. 3 din 20.10.2026")
                f._receptie(c, "5", f.Z2, 10, 80, "ciorna")
                with c.cursor() as cur:
                    cur.execute("SELECT m.valoare::text, l.suma::text, i.status FROM miscari_stoc m JOIN inregistrari_linii l ON l.inregistrare_id = m.inregistrare_id "
                                "JOIN inregistrari i ON i.id = m.inregistrare_id WHERE m.id IN (%s, %s) ORDER BY m.id", (ma, mb))
                    rd = cur.fetchall()
                    a_doua = sl.dupa_scriere(cur, f.SCH, [aid], None, "a doua rulare")
                c.rollback()
            return {"istoric_inainte": istoric, "istoric_dupa": self.istoric_f1(pg), "inainte": [str(va), str(vb)], "dupa": [x[0] for x in rd],
                    "nota_egala_cu_miscarea": all(x[0] == x[1] for x in rd), "stari": [x[2] for x in rd], "a_doua": json.loads(json.dumps(a_doua, default=str))}
        finally:
            self.sterge_efemer()

    def h9(self, pg):
        f1 = self.tid(pg, T.F1)
        pre = "/tenants/%d/stocuri" % f1
        sq = '"%s"' % T.SCHEMA_F1
        aid, intrari = None, []
        for nr, (data, cant, pret) in enumerate((("2026-10-20", 17, 1), ("2026-10-20", 1, 2), ("2026-11-02", 2, 100)), 1):
            corp = {"data": data, "cantitate": cant, "pret_unitar": pret, "um": "buc", "document": "SF12L-INV-%d" % nr}
            corp.update({"denumire": "Proba F12L inventar"} if aid is None else {"articol_id": aid})
            r = self.cerere(pg, "POST", pre + "/intrare", corp)
            intrari.append([r["status"], (r["date"] or {}).get("valoare")])
            aid = aid or (r["date"] or {}).get("articol_id")
        m = {"intrari": intrari, "articol": aid}
        q_m = "SELECT data::text, tip, cantitate::text, valoare::text FROM " + sq + ".miscari_stoc WHERE articol_id = %s AND document = 'inventar' ORDER BY id"
        q_n = ("SELECT i.data::text, i.status, l.cont_debit, l.cont_credit, l.suma::text FROM " + sq + ".inregistrari i JOIN " + sq + ".inregistrari_linii l ON l.inregistrare_id = i.id "
               "WHERE i.id IN (SELECT inregistrare_id FROM " + sq + ".miscari_stoc WHERE articol_id = %s AND document = 'inventar') ORDER BY i.id, l.id")
        m["inventar"] = self.cerere(pg, "POST", pre + "/inventar", {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 35}]})
        m["miscare_inventar"] = [list(x) for x in self.sql(q_m, (aid,))]
        m["nota"] = [list(x) for x in self.sql(q_n, (aid,))]
        m["zero"] = self.cerere(pg, "POST", pre + "/inventar", {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 35}]})
        m["note_dupa_zero"] = len(self.sql(q_n, (aid,)))
        for x in (m["inventar"], m["zero"]):   # rezultatul API are denumirea articolului de probă al lotului
            for r_ in ((x.get("date") or {}).get("rezultate") or []):
                r_["denumire"] = "Proba F12 inventar" if r_.get("denumire") == "Proba F12L inventar" else r_.get("denumire")
        return m

    def h10(self, pg):
        f1 = self.tid(pg, T.F1)
        pre = "/tenants/%d/stocuri" % f1
        sq = '"%s"' % T.SCHEMA_F1
        cui = self.sql("SELECT cui FROM " + sq + ".firma_profil WHERE id = 1")[0][0]
        ra = self.cerere(pg, "POST", pre + "/intrare", {"denumire": "Proba F12L D406 A", "data": "2026-10-20", "cantitate": 10, "pret_unitar": 10, "um": "buc", "document": "SF12L-D406-A0"})
        a = (ra["date"] or {}).get("articol_id")
        if not a:
            return {"pregatire": [ra["status"]]}
        r1 = self.cerere(pg, "POST", pre + "/intrare", {"articol_id": a, "data": "2026-10-21", "cantitate": 2, "pret_unitar": 20, "um": "buc", "document": "SF12L-D406-A1"})
        self.sql("INSERT INTO " + sq + ".miscari_stoc (articol_id, data, tip, cantitate, pret_unitar, valoare, document) VALUES (%s, '2026-10-21', 'ajustare', 0, NULL, 6, 'SF12L-D406-AJ') RETURNING id", (a,))
        ri = self.cerere(pg, "POST", pre + "/iesire", {"articol_id": a, "data": "2026-10-31", "cantitate": 2, "document": "SF12L-D406-A2"})
        r3 = self.cerere(pg, "POST", pre + "/intrare", {"articol_id": a, "data": "2026-11-01", "cantitate": 1, "pret_unitar": 1000, "um": "buc", "document": "SF12L-D406-A3"})
        rb = self.cerere(pg, "POST", pre + "/intrare", {"denumire": "Proba F12L D406 B", "data": "2026-10-20", "cantitate": 3, "pret_unitar": 7, "um": "buc", "document": "SF12L-D406-B0"})
        b = (rb["date"] or {}).get("articol_id")
        x = pg.evaluate("""async (c) => { const t = sessionStorage.getItem('iconta_token'); const r = await fetch(c, {headers: {Authorization: 'Bearer ' + t}, cache: 'no-store'});
          return {status: r.status, text: await r.text()}; }""", "/tenants/%d/d406-stocuri?data_start=2026-10-21&data_end=2026-10-31&cui=%s" % (f1, cui))
        m = {"pregatire": [ra["status"], r1["status"], ri["status"], r3["status"], rb["status"]], "iesire_valoare": (ri["date"] or {}).get("valoare"), "status": x["status"],
             "xml_brut": "PhysicalStock" in (x["text"] or "")}
        for cheie, art in (("A", a), ("B", b)):
            m[cheie] = []
            for e in re.findall(r"<nsSAFT:PhysicalStockEntry>.*?</nsSAFT:PhysicalStockEntry>", x["text"] or "", re.S):
                if "<nsSAFT:ProductCode>%s</nsSAFT:ProductCode>" % art in e:
                    g = lambda t_, e=e: (re.search(r"<nsSAFT:%s>([^<]*)</nsSAFT:%s>" % (t_, t_), e) or [None, None])[1]   # noqa: E731
                    m[cheie].append({"um": g("UOMPhysicalStock"), "pret": g("UnitPrice"), "oq": g("OpeningStockQuantity"), "ov": g("OpeningStockValue"),
                                     "cq": g("ClosingStockQuantity"), "cv": g("ClosingStockValue")})
        return m

    def h11(self, pg):
        import threading
        import time
        from concurrent.futures import ThreadPoolExecutor
        from core import coada_api

        def stare(c):
            with c.cursor() as cur:
                cur.execute("SELECT m.data::text, m.tip, m.cantitate::text, m.valoare::text, m.document, i.status FROM miscari_stoc m LEFT JOIN inregistrari i ON i.id = m.inregistrare_id ORDER BY m.data, m.id")
                fin = [list(x) for x in cur.fetchall()]
                cur.execute("SELECT id, status FROM inregistrari ORDER BY id")
                return fin, [list(x) for x in cur.fetchall()]

        def cod(rol, r):
            if isinstance(r, dict) and "exceptie" in r:
                return next((k for k in ("CMP_LANT_VALIDAT", "CMP_PREFIX_IN_CIORNA") if k in r["exceptie"]), r["exceptie"][:80])
            if rol == "A":
                return "ok" if isinstance(r, dict) and r.get("ok") is True else str((r or {}).get("cod") or (r or {}).get("eroare"))[:80]
            return "ok"

        def pregateste():
            db, f = self.efemer()
            with db.get_conn(f.SCH) as c:
                _nr, aid, _ = f._receptie(c, "12", f.Z1, 10, 50, "validata")
                nota, _m, valoare = f._iesire(c, aid, f.Z3, 4, "F12-iesire")
                c.commit()
            return db, f, nota

        def operatii(f, nota):
            return {"A": lambda c: json.loads(json.dumps(coada_api.valideaza_documentul(c, f.SCH, nota), default=str)),
                    "B": lambda c: [str(x) for x in f._receptie(c, "13", f.Z2, 10, 80, "ciorna")]}

        def serial(ordine):
            db, f, nota = pregateste()
            try:
                ops, rez = operatii(f, nota), {}
                with db.get_conn(f.SCH) as c:
                    for rol in ordine:
                        try:
                            rez[rol] = ops[rol](c)
                            c.commit()
                        except Exception as e:   # noqa: BLE001
                            rez[rol] = {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:400])}
                            c.rollback()
                with db.get_conn(f.SCH) as c3:
                    fin, note = stare(c3)
                return {"coduri": {k: cod(k, v) for k, v in rez.items()}, "final": fin, "note": note}
            finally:
                self.sterge_efemer()

        def cursa(primul):
            db, f, nota = pregateste()
            try:
                ops, piduri, rez = operatii(f, nota), {}, {}
                al_doilea = "B" if primul == "A" else "A"
                tine, elibereaza = threading.Event(), threading.Event()

                def lucrator(rol, e_primul):
                    with db.get_conn(f.SCH) as c:
                        with c.cursor() as cur:
                            cur.execute("SELECT pg_backend_pid()")
                            piduri[rol] = cur.fetchone()[0]
                            cur.execute("SET LOCAL statement_timeout = '20s'")
                        try:
                            rez[rol] = ops[rol](c)
                        except Exception as e:   # noqa: BLE001
                            rez[rol] = {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:400])}
                            c.rollback()
                        if e_primul:
                            tine.set()
                            elibereaza.wait(15)
                        c.commit()
                blocat = None
                with ThreadPoolExecutor(max_workers=2) as ex:
                    f1_ = ex.submit(lucrator, primul, True)
                    if not tine.wait(15):
                        elibereaza.set()
                        raise Neexecutat("prima sesiune n-a ajuns la punctul de întâlnire")
                    f2_ = ex.submit(lucrator, al_doilea, False)
                    with db.get_conn() as c3:
                        for _ in range(100):
                            if al_doilea in piduri:
                                with c3.cursor() as cur:
                                    cur.execute("SELECT pg_blocking_pids(%s)", (piduri[al_doilea],))
                                    bl = cur.fetchone()[0]
                                c3.rollback()
                                if bl:
                                    blocat = list(bl)
                                    break
                            if f2_.done():
                                break
                            time.sleep(0.1)
                    elibereaza.set()
                    f1_.result(30)
                    f2_.result(30)
                with db.get_conn(f.SCH) as c3:
                    fin, note = stare(c3)
                return {"piduri": piduri, "blocat_de": blocat, "coduri": {k: cod(k, v) for k, v in rez.items()}, "final": fin, "note": note}
            finally:
                self.sterge_efemer()

        def atomic():
            db, f, nota = pregateste()
            try:
                out = {}
                with db.get_conn(f.SCH) as c:
                    inainte = stare(c)
                    c.commit()
                    try:
                        f._receptie(c, "14", f.Z4, 1, 1, "ciorna")
                        raise RuntimeError("eroare injectată după prima scriere")
                    except RuntimeError:
                        c.rollback()
                    with db.get_conn(f.SCH) as c2:
                        out["dupa_injectie_egal"] = stare(c2) == inainte
                    r1 = coada_api.valideaza_documentul(c, f.SCH, nota)
                    c.commit()
                    r2 = coada_api.valideaza_documentul(c, f.SCH, nota)
                    c.commit()
                    out["validare_1"] = "ok" if (r1 or {}).get("ok") is True else str(r1)[:120]
                    out["validare_2"] = str((r2 or {}).get("eroare") or r2)[:120]
                    with c.cursor() as cur:
                        cur.execute("SELECT id, status FROM inregistrari ORDER BY id")
                        out["note"] = [list(x) for x in cur.fetchall()]
                        cur.execute("SELECT count(*) FROM miscari_stoc")
                        out["nr_miscari"] = cur.fetchone()[0]
                return out
            finally:
                self.sterge_efemer()
        return {"serial_AB": serial("AB"), "serial_BA": serial("BA"), "cursa_A": cursa("A"), "cursa_B": cursa("B"), "atomic": atomic()}

    def sursa_functiei(self, cale, nume):
        import ast
        t = (RAD / cale).read_text(encoding="utf-8")
        for x in ast.walk(ast.parse(t)):
            if isinstance(x, ast.FunctionDef) and x.name == nume:
                return ast.get_source_segment(t, x)
        return None

    def restanta(self, rid):
        return any(ln.startswith(rid + " |") for ln in (RAD / "scripts/poarta_e2e_restante.txt").read_text(encoding="utf-8").splitlines())

    def h22(self, pg):
        import tempfile
        t = (RAD / "core/test_lot10_rezumat_fix.py").read_text(encoding="utf-8")
        fj = (RAD / "static/js/ecrane/firme.js").read_text(encoding="utf-8")
        cls = lambda b: (re.search(r'<button class="(buton-[a-z]+)" id="%s"' % b, t) or [None, None])[1]   # noqa: E731
        m = {"test": {b: cls(b) for b in ("aj-adauga", "rf-adauga", "bl-prec-salveaza")},
             "firme": {b: fj.count('<button class="buton-secundar" id="%s"' % b) for b in ("aj-adauga", "rf-adauga")}}
        with tempfile.TemporaryDirectory() as td:
            j = Path(td) / "j.xml"
            subprocess.run(["./venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "core/test_lot10_rezumat_fix.py", "-k", "bara_scoasa",
                            "--junitxml=%s" % j], cwd=str(RAD), capture_output=True, timeout=600)
            import xml.etree.ElementTree as ET
            par = {}
            if j.exists():
                for tc in ET.parse(j).getroot().iter("testcase"):
                    mm = re.search(r"\[([a-z-]+)\]$|\b(aj-adauga|rf-adauga|bl-prec-salveaza)\b", tc.get("name") or "")
                    k = next((x for x in ("aj-adauga", "rf-adauga", "bl-prec-salveaza") if x in (tc.get("name") or "")), None)
                    if k:
                        par[k] = "failed" if (tc.find("failure") is not None or tc.find("error") is not None) else ("skipped" if tc.find("skipped") is not None else "passed")
        m["parametrizari"] = par
        return m

    def h23(self, pg):
        from e2e_ferestre_17_5_Q5 import firma
        s_ = self.sursa_functiei("frontend_test/e2e/e2e_lot72_facturi.py", "test_def_305_nota_cotei_si_localitatea_din_vies")
        m = {"gasit": bool(s_)}
        if s_:
            m.update({"deschide_detalii": any("detalii" in ln and "click" in ln for ln in s_.splitlines()), "citeste_ascuns": "textContent" in s_ or "text_content" in s_,
                      "verifica_vies": "#em-verifica" in s_, "dublin": "DUBLIN 2" in s_, "in_restante": self.restanta("R021")})
        # gestul, pe ecran: Emite factură la F1 (plătitoare de TVA), «▾ detalii» cu un clic, instrucțiunea vizibilă, apoi «Verifică» cu VIES simulat
        g = {"cereri_vies": 0}
        firma(pg, T.F1, "#fa-facturi")
        pg.locator(TOP + "#fac-emite").click()
        pg.locator(TOP + "#em-cui").wait_for(state="visible", timeout=30000)
        det = pg.locator(TOP + ".em-sectiune details.ds-detalii-linie").first
        pg.locator(TOP + ".em-sectiune details.ds-detalii-linie > summary").first.click()
        g["detalii_deschise"] = det.get_attribute("open") is not None
        ins = det.locator(".tip-micut")
        g["instructiune_vizibila"] = ins.is_visible()
        g["instructiune"] = ins.inner_text() if g["instructiune_vizibila"] else ""

        def vies(r):
            g["cereri_vies"] += 1
            r.fulfill(status=200, content_type="application/json", body=json.dumps({"valid": True, "nume": "CLIENT IRLANDA E2E LTD", "adresa": "1 GRAND CANAL SQUARE\nDUBLIN 2", "tara": "IE"}))
        pg.route("**/verifica-vies**", vies)
        try:
            # Localitatea din VIES completează doar un câmp gol. O ciornă poate avea deja o adresă.
            oras = pg.locator(TOP + "#em-oras")
            if oras.input_value():
                pg.locator(TOP + '[role="tab"][data-fila="tva"]').click()
                oras.fill("")
                pg.locator(TOP + '[role="tab"][data-fila="factura"]').click()
            pg.locator(TOP + "#em-cui").fill("IE9999999ZZ")
            pg.locator(TOP + "#em-verifica").click()
            pg.wait_for_function("() => { const e = document.querySelector('" + TOP + "#em-oras'); return e && e.value !== ''; }", timeout=15000)
            g["tara"], g["oras"] = pg.locator(TOP + "#em-tara").input_value(), pg.locator(TOP + "#em-oras").input_value()
        finally:
            pg.unroute("**/verifica-vies**")
        m["gest"] = g
        return m

    def h24(self, pg):
        import datetime as dt
        from core import control_fiscal_api as cfa
        s_ = self.sursa_functiei("frontend_test/e2e/e2e_pozitii_validate.py", "test_pozitie_f081_termenul_d112_e_25_ale_lunii_urmatoare_pe_zi_lucratoare")
        m = {"gasit": bool(s_)}
        if s_:
            m.update({"date": [d_ for d_ in ("27.04.2026", "25.11.2026", "21.12.2026") if d_ in s_], "in_restante": self.restanta("R027")})
        # termenele D112 ale lunilor cerute, din motorul termenelor (aceeași sursă ca Control fiscal și Termene), fără ziua de azi
        v = {"regim_fiscal": "micro", "platitor_tva": False, "tip_decont": None, "operatiuni_ic": False, "partida_simpla": False, "tva_data_inceput": None}
        r = cfa.obligatii_datorate(v, True, azi=dt.date(2026, 12, 22), jos=None, sus_zile=0)   # după 21.12: lunile 12/2025 – 11/2026, cu termenele trecute
        m["termene"] = {"%04d-%02d" % (d["an"], d["luna"]): d["termen"].strftime("%d.%m.%Y") if hasattr(d["termen"], "strftime") else str(d["termen"])
                        for d in r["datorate"] if d["tip"] == "d112" and d.get("luna")}
        return m

    def h25(self, pg):
        from e2e_ferestre_17_5_Q5 import firma
        p = RAD / "frontend_test/e2e/e2e_fundatie_17_5_F8.py"
        s_ = p.read_text(encoding="utf-8")
        rd = [ln.split("\t") for ln in (RAD / "scripts/plasa_16_2.manifest").read_text(encoding="utf-8").splitlines() if ln.startswith("frontend_test/e2e/e2e_fundatie_17_5_F8.py\t")]
        m = {"selector_vechi": s_.count("#pr-lista tbody tr td"), "rand_produs": ".pr-rand[data-id" in s_, "existent": "existent" in s_,
             "manifest_sha": len(rd) == 1 and rd[0][1] == T.sha(p.read_bytes())}
        f1 = self.tid(pg, T.F1)

        def nomenclator():
            r = self.api(pg, "/tenants/%d/produse" % f1)
            lista = r["date"] if isinstance(r["date"], list) else ((r["date"] or {}).get("produse") or [])
            return sorted([[x["id"], x.get("denumire")] for x in lista if x.get("id") and not x.get("din_stoc")])
        firma(pg, T.F1, "#fa-produse")
        pg.locator(TOP + "#pr-add").wait_for(state="visible")
        pg.wait_for_timeout(1000)
        inainte = nomenclator()
        ales = next(([i, n] for i, n in inainte if n and pg.locator(TOP + ".pr-rand[data-id='%s'] .pr-rand-nume" % i).filter(has_text=re.compile("^" + re.escape(n) + "$")).count() == 1), None)
        g = {"rand_gasit": bool(ales), "produse_inainte": inainte, "randuri_inainte": pg.locator(TOP + ".pr-rand").count()}
        if ales:
            g["produs"] = {"id": ales[0], "denumire": ales[1]}
            pg.locator(TOP + "#pr-add").click()
            pg.locator(TOP + "#pr-den").wait_for(state="visible")
            pg.locator(TOP + "#pr-den").fill(ales[1])
            with pg.expect_response(lambda r: r.url.split("?")[0].endswith("/tenants/%d/produse" % f1) and r.request.method == "POST", timeout=20000) as rr:
                pg.locator(TOP + "#pr-salveaza").click()
            try:
                corp = rr.value.json()
            except Exception:   # noqa: BLE001
                corp = None
            g["raspuns"] = {"metoda": rr.value.request.method, "stare_http": rr.value.status, "date": corp if isinstance(corp, dict) else {}}
            pg.wait_for_timeout(800)
            g["mesaj"] = pg.evaluate("() => { const e = document.querySelector('" + TOP + "#pr-mesaj'); return e ? e.textContent.trim() : null; }")
            firma(pg, T.F1, "#fa-produse")
            pg.locator(TOP + "#pr-add").wait_for(state="visible")
            pg.wait_for_timeout(1000)
            g["randuri_dupa"] = pg.locator(TOP + ".pr-rand").count()
            g["produse_dupa"] = nomenclator()
        m["gest"] = g
        return m

    def h26(self, pg):
        import sys
        import tempfile
        p = RAD / "scripts/diagnostic_plasa.py"
        if not p.is_file():
            return {"exista": False}
        man = [ln.split("\t")[0].split("/")[-1] for ln in (RAD / "scripts/plasa_16_2.manifest").read_text(encoding="utf-8").splitlines() if ln.startswith("frontend_test/e2e/")]
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run([sys.executable, str(p), "--uscat", td + "/iesire"], cwd=str(RAD), capture_output=True, text=True, timeout=120)
            probe, iesire_proba = T.probe_diagnostic(p, td)
            gol = Path(td) / "gol.manifest"
            gol.write_text("# fără fișiere\n", encoding="utf-8")
            r2 = subprocess.run([sys.executable, str(p), "--uscat", "--manifest=" + str(gol), td + "/iesire2"], cwd=str(RAD), capture_output=True, text=True, timeout=120)
        m = {"exista": True, "probe": probe, "iesire_proba": iesire_proba, "radacina": str(RAD), "iesire": td + "/iesire", "rc": r.returncode,
             "comenzi": [ln[len("COMANDA: "):] for ln in r.stdout.splitlines() if ln.startswith("COMANDA: ")], "stderr": r.stderr[-300:], "manifest": man,
             "rc_fara_manifest": r2.returncode}
        # rularea oficială a diagnosticului pe candidat (docs/dovezi/17_5_F12/diagnostic_plasa/): JUnit-ul, rulare.meta și comanda tipărită
        d = RAD / "docs/dovezi/17_5_F14/diagnostic_plasa"   # [17.5-F14] dovezile F12 rămân neschimbate după preluare: rularea oficială e a lui F14
        if (d / "junit.xml").exists() and (d / "rulare.meta").exists() and (d / "comanda.txt").exists():
            import shlex
            import xml.etree.ElementTree as ET
            mods = sorted({(tc.get("classname") or "").split(".")[-1] for tc in ET.parse(d / "junit.xml").getroot().iter("testcase")})
            argv = shlex.split((d / "comanda.txt").read_text(encoding="utf-8").strip().split("COMANDA: ", 1)[-1])
            m["rulare"] = {"junit_fisiere": mods, "meta": (d / "rulare.meta").read_text(encoding="utf-8"),
                           "argv_doar": [x.split("=", 1)[1] for x in argv if x.startswith("--doar=")]}
        else:
            m["rulare"] = None
        return m


# ───────────────────────── contractele 501 / 502: pregătirile pe copie, gesturile pe ecran și cererile ─────────────────────────
def _calcule(i):
    """Exemplele numerice ale contractului `i`, cerute funcțiilor produsului, ca în proba REAL (`masoara_calcule`)."""
    from core import consultanta_fiscala as cf, decontari_asociati as da, hotarare_dividende as hd
    return T.masoara_calcule(hd, cf, da)[i]


F2 = "F2 Profit Amortizare SRL"
SCHEMA_F2, SCHEMA_F5 = "tenant_9050", "tenant_9053"
ZI = "2026-11-03"
HOT = {"operatie": "dividend", "data": ZI, "brut": "10000", "data_hotarare": ZI, "interimar": "0", "cu_plata": "true", "aprobare_anuala": "da",
       "an_situatii": "2025", "termen_plata": "2026-12-15", "modalitate_plata": "virament", "loc_adunare": "sediul societății", "prezenta": "toti",
       "vot": "unanimitate", "administrator": "Popescu Petru", "exemplare": "3"}


def _bani_ro(v):
    return T.fmt_bani(v)


class ColectorContracte(Colector):
    """501.1–501.4 pe F2 (profit, doi asociați), 502.1 / 502.4 pe F2, 502.2 pe F5 (salariați), 502.3 pe F1 (micro). Cererile (propunere, Word, PDF, notă)
    se fac o dată, pe API-ul aplicației (aceeași sesiune ca ecranul); gesturile de ecran se fac la fiecare rezoluție."""

    def __init__(self, sql, baza):
        super().__init__(sql, baza)
        self.comun = {}

    def _ultima_nota(self):
        return self.sql('SELECT COALESCE(max(id), 0) FROM "%s".inregistrari' % SCHEMA_F2)[0][0]

    def _fara_ciornele_de_dupa(self, prag):
        """[17.5-F14] Notele în ciornă scrise de cererile unei pregătiri (nota dividendului de 10.000 lei consumă profitul nerepartizat al F2 și refuza
        propunerea de pe ecran: «depășește profitul nerepartizat … deja propuși ca dividende»): șterse după ce rândurile lor au fost citite."""
        self._sterge_note([r[0] for r in self.sql('SELECT id FROM "%s".inregistrari WHERE id > %%s AND status <> %%s ORDER BY id' % SCHEMA_F2, (prag, "validata"))])

    def asociati_f2(self):
        from core import decontari_asociati as da
        return [(da.cheie_asociat(c), n, q) for n, c, q in self.sql('SELECT nume, cnp, cota FROM "%s".asociati ORDER BY cota DESC, id' % SCHEMA_F2)]

    def dividend_ui(self, pg, campuri_dosar=None, extra_ui=None):
        """Formularul dividendului la F2, cu câmpurile dosarului hotărârii (id -> valoare), și propunerea afișată."""
        from e2e_ferestre_17_5_Q5 import firma
        firma(pg, F2, "#fa-operatiuni")
        pg.locator(TOP + 'button[data-op="asociati"]').click()
        pg.locator(TOP + "#op-operatie").select_option("dividend")
        for c in ("data", "brut", "numar_hotarare", "data_hotarare"):
            pg.locator(TOP + "#op-" + c).fill({"numar_hotarare": "91"}.get(c, HOT.get(c, "")))
            pg.locator(TOP + "#op-" + c).dispatch_event("change")
        pg.locator(TOP + "#op-interimar").select_option("0")
        for c, v in (extra_ui or {}).items():
            el = pg.locator(TOP + "#op-" + c)
            (el.select_option(v) if el.evaluate("e => e.tagName") == "SELECT" else el.fill(v))
            el.dispatch_event("change")
        try:
            pg.locator(TOP + "#op-div-tabel").wait_for(state="visible", timeout=30000)
        except Exception:   # noqa: BLE001 — [17.5-F14] gestul nereușit își spune motivul de pe ecran (refuzul împărțirii), nu doar termenul depășit
            mesaj = pg.evaluate("() => {" + T.SUS + T.TXT + " return txt(top.querySelector('#op-propunere')) + ' | ' + txt(top.querySelector('#op-mesaj')); }")
            raise Neexecutat("împărțirea pe asociați nu s-a afișat: %s" % (mesaj or "")[:280])
        pg.wait_for_timeout(800)
        for id_, v in (campuri_dosar or {}).items():
            el = pg.locator(TOP + "#" + id_)
            el.wait_for(state="visible", timeout=10000)
            (el.select_option(v) if el.evaluate("e => e.tagName") == "SELECT" else el.fill(v))
            el.dispatch_event("change")
            pg.wait_for_timeout(500)
        pg.wait_for_timeout(1200)
        self.stabil(pg)
        return pg.evaluate("() => {" + T.SUS + T.TXT + """ const t = top.querySelector('#op-div-tabel');
            return {rand: t ? [...t.tBodies[0].rows].map(r => [...r.cells].map(txt)) : null, total: t && t.tFoot ? [...t.tFoot.rows[0].cells].map(txt) : null,
                    vot: txt(top.querySelector('[data-vot-text]')), t5: [...top.querySelectorAll('[data-t5-text] p')].map(txt),
                    regim: [...top.querySelectorAll('[data-regim-pj-text]')].map(txt), mesaje: txt(top.querySelector('#op-propunere'))}; }""")

    # ── 501.1 ──
    def pregateste_pj(self):
        rand = self.sql('SELECT id, nume, cnp FROM "%s".asociati WHERE cota = 40 ORDER BY id LIMIT 1' % SCHEMA_F2)
        if not rand:
            return None
        self.sql('UPDATE "%s".asociati SET cnp = %%s, nume = %%s WHERE id = %%s RETURNING id' % SCHEMA_F2, ("14399840", "Proba Holding SRL", rand[0][0]))
        return rand[0]

    def reface_pj(self, vechi):
        if vechi:
            self.sql('UPDATE "%s".asociati SET cnp = %%s, nume = %%s WHERE id = %%s RETURNING id' % SCHEMA_F2, (vechi[2], vechi[1], vechi[0]))

    def comun_h12(self, pg):
        from core import decontari_asociati as da, hotarare_dividende as hd
        import datetime as dt
        f2 = self.tid(pg, F2)
        k = da.cheie_asociat("14399840")
        pj = {"pj_regim_" + k: "impozabil", "pj_dovada_" + k: "Certificat ONRC și declarația de rezidență din 01.11.2026", "pj_rezidenta_" + k: "RO"}
        corp = dict(HOT, numar_hotarare="92", **pj)
        rows = hd.dividende_pe_beneficiari(Decimal("10000"), [{"cheie": "A", "procent": 60, "fel": "PF"}, {"cheie": "B", "procent": 40, "fel": "PJ", "regim_pj": "impozabil"}],
                                           dt.date(2026, 11, 3))
        nume = {"A": "Ion Test", "B": "Proba Holding SRL"}
        asteptat = [[nume[x["cheie"]], _bani_ro(x["brut"]), _bani_ro(x["impozit"]), _bani_ro(x["net"])] for x in rows]
        w = self.descarca_text(pg, "/tenants/%d/hotarare-dividende/docx" % f2, corp)
        p = self.descarca_text(pg, "/tenants/%d/hotarare-dividende/pdf" % f2, corp)
        prag = self._ultima_nota()
        prop = self.api(pg, "/tenants/%d/dividende-impartire?brut=10000&data_hotarare=%s&data=%s&numar_hotarare=92&interimar=0&dosar=%s" % (f2, ZI, ZI, json.dumps(pj)))
        nota = self.cerere(pg, "POST", "/tenants/%d/nota-asociati" % f2, corp)
        nid = (nota["date"] or {}).get("inregistrare_id")
        linii = [[a, b, str(c)] for a, b, c in self.sql('SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s ORDER BY id' % SCHEMA_F2, (nid,))] if nid else []
        self._fara_ciornele_de_dupa(prag)   # [17.5-F14] ciorna de 10.000 lei ar consuma profitul și ar refuza cererile următoare pe «depășește profitul»
        # [17.5-F14] profitul preluat pe sinteticul 117 se reclasifică în aceeași notă (117 = 1171, lotul 13, 527); sursa o spune propunerea (`cont_sursa`)
        reclasare = [["117", "1171", "10000.00"]] if ((prop.get("date") or {}).get("cont_sursa") == "117") else []
        ast_nota = reclasare + [[a, b, str(c)] for x in rows for a, b, c in (("1171", "457", x["brut"]), ("457", "446", x["impozit"]), ("457", "5121", x["net"])) if c > 0]
        word_rand = []
        for n_ in ("Ion Test", "Proba Holding SRL"):
            mm = re.search(re.escape(n_) + r"[^|]*\|\s*[\d,]+%\s*\|\s*([\d.,]+)\s*\|\s*([\d.,]+)\s*\|\s*([\d.,]+)", (w.get("text") or ""))
            word_rand.append([n_] + (list(mm.groups()) if mm else [None, None, None]))
        sc = dict(HOT, numar_hotarare="93", **{"pj_regim_" + k: "scutire", "pj_detinere_" + k: "2025-11-04", "pj_conditii_" + k: "da",
                                               "pj_dovada_" + k: "Extras ONRC din 01.11.2026", "pj_rezidenta_" + k: "RO"})
        s_n = self.cerere(pg, "POST", "/tenants/%d/nota-asociati" % f2, sc)
        self._fara_ciornele_de_dupa(prag)
        inc = dict(HOT, numar_hotarare="94", **{"pj_regim_" + k: "neclar"})
        i_n = self.cerere(pg, "POST", "/tenants/%d/nota-asociati" % f2, inc)
        i_d = self.descarca_text(pg, "/tenants/%d/hotarare-dividende/pdf" % f2, inc)
        mesaj = lambda r: json.dumps(r.get("date") or r.get("eroare"), ensure_ascii=False)   # noqa: E731
        return {"fixture": True, "cheie": k,
                "impozabil": {"asteptat": asteptat, "total_asteptat": [_bani_ro(10000), _bani_ro(sum(x["impozit"] for x in rows)), _bani_ro(sum(x["net"] for x in rows))],
                              "word": word_rand, "pdf": p.get("text") or "", "nota": linii, "nota_asteptata": ast_nota, "nota_status": nota["status"]},
                "scutire": {"mesaj": mesaj(s_n), "nota": s_n["status"] == 200},
                "incert": {"mesaj": mesaj(i_n), "nota": i_n["status"] == 200, "document": i_d.get("status") == 200}}

    def h12(self, pg, z):
        vechi = self.pregateste_pj()
        if not vechi:
            return {"neexecutat": "asociatul de 40% al F2 lipsește"}
        try:
            if "h.12" not in self.comun:
                prag = self._ultima_nota()
                try:
                    self.comun["h.12"] = self.comun_h12(pg)
                finally:
                    self._fara_ciornele_de_dupa(prag)
            c = copy.deepcopy(self.comun["h.12"])
            k = c["cheie"]
            ui = self.dividend_ui(pg, {"op-pj-regim-" + k: "impozabil", "op-pj-dovada-" + k: "Certificat ONRC", "op-pj-rezidenta-" + k: "RO"})
            c["impozabil"]["tabel"] = [[r[0], r[2], r[3], r[4]] for r in (ui["rand"] or [])]
            c["impozabil"]["total"] = [x for x in (ui["total"] or [])[2:5]]
            ui2 = self.dividend_ui(pg, {"op-pj-regim-" + k: "neclar"})
            rpj = next((r for r in (ui2["rand"] or []) if r[0] == "Proba Holding SRL"), None)
            c["incert"]["impozit_afisat"] = rpj[3] if rpj and len(rpj) > 4 and re.search(r"\d,\d{2}", rpj[3] or "") else None
            c["incert"]["mesaj"] = (c["incert"]["mesaj"] or "") + " · " + " ".join(ui2["regim"])
            return {"calcule": _calcule("h.12"), "pj": c}
        finally:
            self.reface_pj(vechi)

    # ── 501.2 ──
    def h13(self, pg, z):
        f2 = self.tid(pg, F2)
        asoc = self.asociati_f2()
        if len(asoc) != 2 or [int(q) for _, _, q in asoc] != [60, 40]:
            return {"neexecutat": "F2 nu are asociații 60 / 40"}
        (ka, _na, _qa), (kb, _nb, _qb) = asoc
        voturi = {"vot_" + ka: "pentru", "vot_" + kb: "impotriva", "a_doua_convocare": "nu", "vot_dovada": "Proces-verbal din 03.11.2026"}
        if "h.13" not in self.comun:
            prag = self._ultima_nota()
            lege = dict(HOT, vot="majoritate", prezenta="parte", regula_vot="lege", numar_hotarare="95", **voturi)
            act = dict(HOT, vot="majoritate", prezenta="parte", regula_vot="act", numar_hotarare="96", **voturi)
            pl = self.api(pg, "/tenants/%d/dividende-impartire?brut=10000&data_hotarare=%s&data=%s&numar_hotarare=95&interimar=0&dosar=%s"
                          % (f2, ZI, ZI, json.dumps(dict(lege, vot="majoritate"))))
            pa = self.api(pg, "/tenants/%d/dividende-impartire?brut=10000&data_hotarare=%s&data=%s&numar_hotarare=96&interimar=0&dosar=%s"
                          % (f2, ZI, ZI, json.dumps(dict(act, vot="majoritate"))))
            dl = self.descarca_text(pg, "/tenants/%d/hotarare-dividende/docx" % f2, lege)
            nl = self.cerere(pg, "POST", "/tenants/%d/nota-asociati" % f2, lege)
            self._fara_ciornele_de_dupa(prag)   # [17.5-F14] fiecare cerere pornește de la același profit disponibil
            da_ = self.descarca_text(pg, "/tenants/%d/hotarare-dividende/docx" % f2, act)
            na = self.cerere(pg, "POST", "/tenants/%d/nota-asociati" % f2, act)
            t = da_.get("text") or ""
            self.comun["h.13"] = {"fixture": True,
                                  "lege": {"text": ((pl["date"] or {}).get("vot") or {}).get("text"), "nota": nl["status"] == 200, "document_refuzat": dl.get("status") != 200},
                                  "capital": {"text": ((pa["date"] or {}).get("vot") or {}).get("text"), "nota": na["status"] == 200,
                                              "word_unanimitate": "cu votul asociaților care reprezintă 100% din capitalul social" in t,
                                              "word_voturi": re.findall(r"\d\. [^;]*vot [^;]*;", t)}}
            self._fara_ciornele_de_dupa(prag)
        c = copy.deepcopy(self.comun["h.13"])
        ui = self.dividend_ui(pg, {"op-regula_vot": "act", "op-a_doua_convocare": "nu", "op-vot-dovada": "Proces-verbal din 03.11.2026",
                                   "op-vot-" + ka: "pentru", "op-vot-" + kb: "impotriva"}, extra_ui={"vot": "majoritate", "prezenta": "parte"})
        c["capital"]["text_ecran"] = ui["vot"]
        if (ui["vot"] or "") != (c["capital"]["text"] or ""):
            c["capital"]["text"] = "(ecran diferit de API) " + (ui["vot"] or "")
        return {"calcule": _calcule("h.13"), "vot": c}

    # ── 501.3 ──
    def h14(self, pg, z):
        f2 = self.tid(pg, F2)
        e2 = {"t5_rezerva": "da", "t5_pn": "50000", "t5_baza": "58000", "t5_rezerva_anterioara": "2000", "t5_rezerva_din_an": "0", "t5_pierdere": "12345.67",
              "t5_statutara": "0", "t5_act": "Actul constitutiv, art. 12"}
        e4 = dict(e2, t5_rezerva="nu", t5_rezerva_anterioara="0", t5_rezerva_din_an="2000", t5_pierdere="0")
        if "h.14" not in self.comun:
            prag = self._ultima_nota()
            q = "/tenants/%d/dividende-impartire?brut=%s&data_hotarare=%s&data=%s&numar_hotarare=97&interimar=0&dosar=%s"
            a = self.api(pg, q % (f2, "10000", ZI, ZI, json.dumps(e2)))
            peste = self.api(pg, q % (f2, "37654.34", ZI, ZI, json.dumps(e2)))
            b = self.api(pg, q % (f2, "10000", ZI, ZI, json.dumps(e4)))
            nb = self.cerere(pg, "POST", "/tenants/%d/nota-asociati" % f2, dict(HOT, numar_hotarare="98", **e4))
            mesaj = lambda r: (r.get("date") or {}).get("detail", {}).get("mesaj") if isinstance((r.get("date") or {}).get("detail"), dict) else json.dumps(r.get("date"), ensure_ascii=False)   # noqa: E731
            self.comun["h.14"] = {"fixture": a["status"] == 200,
                                  "pierdere": {"texte": ((a["date"] or {}).get("t5") or {}).get("texte"), "refuz_peste": mesaj(peste) if peste["status"] != 200 else None},
                                  "plafon": {"texte": ((b["date"] or {}).get("t5") or {}).get("texte"), "refuz": None if nb["status"] == 200 else mesaj(nb)}}
            self._fara_ciornele_de_dupa(prag)
        c = copy.deepcopy(self.comun["h.14"])
        ui = self.dividend_ui(pg, {"op-" + k.replace("_", "-", 1): v for k, v in e2.items()})
        c["pierdere"]["texte_ecran"] = ui["t5"]
        if ui["t5"] != c["pierdere"]["texte"]:
            c["pierdere"]["texte"] = ["(ecran diferit de API)"] + list(ui["t5"])
        return {"calcule": _calcule("h.14"), "t5": c}

    # ── 501.4 ──
    def _nota(self, data, status, linii, descriere, document_ref=None):
        """O notă pe copie, cu rândurile ei, într-o singură instrucțiune. [17.5-F14] Regula fondului (core/migrare_reguli_fond.py, R1) admite rândurile
        unei note validate numai în tranzacția care a creat-o: nota validată și rândurile ei se scriu deodată (`WITH … INSERT`)."""
        valori = ", ".join(["(%s, %s, %s, %s, %s)"] * len(linii))
        q = ('WITH n AS (INSERT INTO "{s}".inregistrari (data, status, sursa, descriere, document_ref) VALUES (%s, %s, \'operatiuni\', %s, %s) RETURNING id), '
             'l AS (INSERT INTO "{s}".inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume) '
             'SELECT n.id, v.d, v.c, v.s::numeric, v.cui, v.nume FROM n, (VALUES {v}) AS v(d, c, s, cui, nume) RETURNING inregistrare_id) '
             'SELECT DISTINCT inregistrare_id FROM l').format(s=SCHEMA_F2, v=valori)
        par = [data, status, descriere, document_ref] + [x for d, c, suma, cui, nume in linii for x in (d, c, str(suma), cui, nume)]
        return self.sql(q, tuple(par))[0][0]

    def _interimar(self, data, suma, status, asociat_cnp=None, nume=None):
        """O notă de distribuire interimară 463 = 456 (cu beneficiarul pe rând), în starea cerută, pe copie."""
        return self._nota(data, status, [("463", "456", suma, asociat_cnp, nume)], "Proba F12 interimar", "Hotărârea AGA nr F12-I din %s" % data)

    def _regularizare(self, data, comp, anual, status):
        linii = ([("1171", "457", anual, None, None)] if anual else []) + [("457", "463", comp, None, None)]
        return self._nota(data, status, linii, "Proba F12 regularizare", "Situațiile financiare anuale aprobate, proba F12 din %s" % data)

    def _sterge_note(self, ids):
        """Curățenia unei pregătiri. [17.5-F14] O notă în ciornă se șterge; una validată nu se mai șterge și nu se mai modifică (regula fondului,
        OMFP 1802/2014 pct. 69): se stornează, cu o notă validată la aceeași dată, cu rândurile ei în roșu — distribuirea interimară stornată nu mai
        intră în totalul exercițiului (`hotarare_dividende.acordarea_imprumutului_blocata` adună rândurile 463 = 456 validate)."""
        for nid in ids:
            st = self.sql('SELECT status, data FROM "%s".inregistrari WHERE id = %%s' % SCHEMA_F2, (nid,))
            if not st:
                continue
            if st[0][0] != "validata":
                self.sql('DELETE FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s RETURNING id' % SCHEMA_F2, (nid,))
                self.sql('DELETE FROM "%s".inregistrari WHERE id = %%s RETURNING id' % SCHEMA_F2, (nid,))
                continue
            linii = self.sql('SELECT cont_debit, cont_credit, suma, partener_cui, partener_nume FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s ORDER BY id'
                             % SCHEMA_F2, (nid,))
            self._nota(st[0][1], "validata", [(d, c, -suma, cui, nume) for d, c, suma, cui, nume in linii], "Proba F12 stornare",
                       "Stornarea notei de probă %d" % nid)

    def _d205(self):
        from core import d205, db
        db.init_pool()
        with db.get_conn() as c:
            try:
                prof, ben = d205.pull_beneficiari(c, SCHEMA_F2, "2026")
                return json.loads(json.dumps(ben, default=str))
            except Exception as e:   # noqa: BLE001 — aceeași eroare înainte și după e tot o comparație
                return "eroare: %s" % type(e).__name__
            finally:
                c.rollback()

    def comun_h15(self, pg):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        f2 = self.tid(pg, F2)
        asoc = self.asociati_f2()
        (ka, na, _), (kb, nb_, _) = asoc
        cnp = {x[1]: x[0] for x in [(c, n) for n, c in self.sql('SELECT nume, cnp FROM "%s".asociati' % SCHEMA_F2)]}
        baza = {"operatie": "imprumut", "fel": "acordare", "data": ZI, "suma": 1000, "asociat": ka, "contract_nr": "F12-17", "contract_data": "2026-11-01",
                "scadenta": "2027-06-30", "relatie": "alta", "dobanda_contract": "nu", "cont_creanta": "461"}
        post = lambda corp: self.cerere(pg, "POST", "/tenants/%d/nota-asociati" % f2, corp)   # noqa: E731
        nr_note = lambda: self.sql('SELECT count(*) FROM "%s".inregistrari' % SCHEMA_F2)[0][0]   # noqa: E731
        a = {"fixture": True, "note": {}, "refuzuri": {}, "permise": {}}
        oferite = lambda rel, dob, sc, zi=ZI: [x["cont"] for x in ((self.api(pg, "/tenants/%d/operatiuni-date?ce=conturi_creanta&data=%s&relatie=%s&dobanda=%s&scadenta=%s"
                                                                              % (f2, zi, rel, dob, sc))["date"] or {}).get("conturi") or [])]   # noqa: E731
        a["conturi_oferite"] = {"%s_%s" % (rel, "lung_dobanda" if lung else "curent"): oferite(rel, "da" if lung else "nu", "2028-12-31" if lung else "2027-06-30")
                                for rel in ("afiliata", "asociata", "alta") for lung in (True, False)}
        a["conturi_asteptate"] = {"afiliata_lung_dobanda": ["2671"], "asociata_lung_dobanda": ["2673"], "alta_lung_dobanda": ["2675"],
                                  "afiliata_curent": ["4511"], "asociata_curent": ["4531"], "alta_curent": ["461"]}
        a["limita_un_an"] = {sc: oferite("alta", "da", sc, "2023-03-01") for sc in ("2024-03-01", "2024-03-02")}
        a["d205_inainte"] = self._d205()
        r = post(baza)
        nid = (r["date"] or {}).get("inregistrare_id")
        r2 = post(dict(baza, contract_nr="F12-18", scadenta="2028-11-03", dobanda_contract="da", cont_creanta="2675"))
        nid2 = (r2["date"] or {}).get("inregistrare_id")
        a["note_asteptate"] = [("461", "1000.00"), ("2675", "1000.00")]
        for k, n_ in (("pozitiv", nid), ("cu_dobanda", nid2)):
            rd = self.sql('SELECT i.document_ref, i.status FROM "%s".inregistrari i WHERE i.id = %%s' % SCHEMA_F2, (n_,)) if n_ else []
            ln = self.sql('SELECT cont_debit, cont_credit, suma::text, partener_nume FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s ORDER BY id' % SCHEMA_F2, (n_,)) if n_ else []
            a["note"][k] = {"linii": [[x[0], x[1], x[2]] for x in ln], "document": rd[0][0] if rd else "", "status": rd[0][1] if rd else None, "status_asteptat": "ciorna",
                            "partener": ln[0][3] if ln else None}
        a["d205_dupa"] = self._d205()
        a["validare_citita"] = bool(nid) and self.sql('SELECT status FROM "%s".inregistrari WHERE id = %%s' % SCHEMA_F2, (nid,))[0][0] == "ciorna"
        a["validare_autor"] = False
        # refuzurile (fiecare: starea HTTP, câmpul, notele noi)

        def refuz(nume, corp, camp_cerut=None, pregatire=None):
            ids = pregatire() if pregatire else []
            try:
                n0 = nr_note()
                x = post(corp)
                det = (x.get("date") or {}).get("detail") if isinstance(x.get("date"), dict) else None
                camp = (((det or {}).get("erori_campuri") or [{}])[0].get("camp")) if isinstance(det, dict) else None
                a["refuzuri"][nume] = {"status": x["status"], "camp": camp, "camp_cerut": camp_cerut, "note_noi": nr_note() - n0}
            finally:
                self._sterge_note(ids)
        refuz("interimar_decembrie", dict(baza, contract_nr="R1"), "op-fel", lambda: [self._interimar("2025-12-10", 1000, "validata")])
        refuz("regularizare_ciorna", dict(baza, contract_nr="R2"), "op-fel",
              lambda: [self._interimar("2025-12-10", 1000, "validata"), self._regularizare("2026-03-20", 1000, 1000, "ciorna")])
        refuz("interimar_alt_asociat", dict(baza, contract_nr="R3", asociat=kb), "op-fel", lambda: [self._interimar("2026-06-15", 500, "validata", cnp.get(na), na)])
        refuz("cont_necompatibil", dict(baza, contract_nr="R4", relatie="afiliata", cont_creanta="461"), "op-cont_creanta")
        refuz("fara_scadenta", {k: v for k, v in dict(baza, contract_nr="R5").items() if k != "scadenta"}, "op-scadenta")
        refuz("api_direct", dict(baza, contract_nr="R6", cont_creanta="4551"), "op-cont_creanta")
        ist = []

        def istoric():   # al doilea asociat intră în registru numai după 05.11.2026: la data operației registrul îl are numai pe primul (100%)
            self.sql('INSERT INTO "%s".asociati_istoric (cnp, nume, cota, valabil_pana_la) VALUES (%%s, %%s, 100, \'2026-11-05\') RETURNING id' % SCHEMA_F2, (cnp.get(na), na))
            ist.append(1)
            return []
        refuz("asociat_intrat_dupa", dict(baza, contract_nr="R7", asociat=kb), "op-asociat", istoric)
        if ist:
            self.sql('DELETE FROM "%s".asociati_istoric WHERE valabil_pana_la = \'2026-11-05\' AND cota = 100 RETURNING id' % SCHEMA_F2)
        # acordările permise după o regularizare completă (diferență zero și exces determinat)
        for nume, (comp, anual) in (("regularizare_diferenta_zero", (1000, 1000)), ("regularizat_cu_excedent", (600, 600))):
            ids = [self._interimar("2025-12-10", 1000, "validata"), self._regularizare("2026-03-20", comp, anual, "validata")]
            try:
                x = post(dict(baza, contract_nr="P-" + nume[:6]))
                a["permise"][nume] = {"status": x["status"]}
            finally:
                self._sterge_note(ids)
        # cursa: A validează distribuirea interimară (ciornă), B acordă împrumutul; A ține blocarea până ce B e văzut blocat
        from core import db, jurnal_api, uc_tenants
        uid = self.sql("SELECT id FROM public.users WHERE email = %s", (T.CONT_PROBA,))[0][0]
        nota_i = self._interimar("2026-10-20", 700, "ciorna")
        piduri, rez, tine, elib = {}, {}, threading.Event(), threading.Event()

        def sesiune_a():
            with db.get_conn(SCHEMA_F2) as c:
                with c.cursor() as cur:
                    cur.execute("SELECT pg_backend_pid()")
                    piduri["A"] = cur.fetchone()[0]
                r_ = jurnal_api.valideaza(c, SCHEMA_F2, nota_i)
                rez["interimar"] = "ok" if r_ and not r_.get("eroare") else str(r_)[:80]
                tine.set()
                elib.wait(10)
                c.commit()

        def sesiune_b():
            with db.get_conn() as c:
                with c.cursor() as cur:
                    cur.execute("SELECT pg_backend_pid()")
                    piduri["B"] = cur.fetchone()[0]
            try:
                uc_tenants.nota_asociati(f2, dict(baza, contract_nr="C-1"), {"uid": uid, "rol": "admin_firma"})
                rez["acordare"] = "ok"
            except Exception as e:   # noqa: BLE001
                rez["acordare"] = "refuz" if "2³" in str(getattr(e, "args", [""])[0]) or "interimare" in str(e) else type(e).__name__
        db.init_pool()
        try:
            with ThreadPoolExecutor(max_workers=2) as ex:
                fa = ex.submit(sesiune_a)
                tine.wait(15)
                fb = ex.submit(sesiune_b)
                import time
                time.sleep(1.5)
                elib.set()
                fa.result(30)
                fb.result(60)
        finally:
            self._sterge_note([nota_i])
        a["concurenta"] = {"piduri": piduri, "rezultat": rez, "serial": {"interimar": "ok", "acordare": "refuz"}}
        return a

    def h15(self, pg, z):
        from e2e_ferestre_17_5_Q5 import firma
        if "h.15" not in self.comun:
            self.comun["h.15"] = self.comun_h15(pg)
        a = copy.deepcopy(self.comun["h.15"])
        firma(pg, F2, "#fa-operatiuni")
        pg.locator(TOP + "button[data-op='asociati']").first.click()
        pg.locator(TOP + "#op-operatie").wait_for(state="visible", timeout=30000)
        pg.locator(TOP + "#op-operatie").select_option("imprumut")
        pg.wait_for_timeout(600)
        opt = "(id) => {" + T.SUS + " const e = top.querySelector(id); return e ? [...e.options].filter(o => o.value !== '').map(o => [o.value, o.textContent.trim()]) : null; }"
        a["optiuni_inainte"] = pg.evaluate(opt, "#op-fel")
        e = {"optiuni_inainte": a["optiuni_inainte"]}
        if a["optiuni_inainte"] and "acordare" in [x[0] for x in a["optiuni_inainte"]]:
            pg.locator(TOP + "#op-fel").select_option("acordare")
            pg.wait_for_timeout(800)
            e["campuri"] = pg.evaluate("() => {" + T.SUS + T.VIZ + " const o = {}; for (const k of ['op-asociat', 'op-contract_nr', 'op-contract_data', 'op-scadenta', 'op-cont_creanta']) o[k] = viz(top.querySelector('#' + k)); return o; }")
            e["cont_initial"] = a["cont_initial"] = pg.evaluate("() => {" + T.SUS + " const s = top.querySelector('#op-cont_creanta'); return s ? s.value : null; }")
            e["conturi"] = pg.evaluate("() => {" + T.SUS + " const s = top.querySelector('#op-cont_creanta'); return s && s.options ? [...s.options].map(o => o.value) : null; }")
            self.stabil(pg)
            e.update(pg.evaluate(T.JS_FORMULAR_H15))   # [17.5-F14, AC247] etichetele celor șapte câmpuri și starea celor două liste, ca proba REAL
            a["ac247"] = self.ac247(pg, z, e)
            for id_, v in (("#op-relatie", "asociata"), ("#op-dobanda_contract", "nu")):
                pg.locator(TOP + id_).select_option(v)
                pg.locator(TOP + id_).dispatch_event("change")
            pg.locator(TOP + "#op-scadenta").fill("2027-06-30")
            pg.locator(TOP + "#op-scadenta").dispatch_event("change")
            pg.wait_for_timeout(1500)
            a["text_4531"] = e["text_4531"] = pg.evaluate("() => {" + T.SUS + " const s = top.querySelector('#op-cont_creanta'); const o = s && s.options ? [...s.options].find(x => x.value === '4531') : null; return o ? o.textContent.trim() : null; }")
        a["text_fereastra"] = e["text"] = pg.evaluate("() => {" + T.SUS + T.TXT + " return txt(top.querySelector('.fereastra-corp')); }")
        return {"calcule": _calcule("h.15"), "ecran": e, "acord": a}

    # ── [17.5-F14, pct. 3 b, AC247] listele beneficiarului și ale contului creanței: goale (motivul în .camp), apoi populate (alegere explicită) ──
    def _alege_in_camp(self, pg, id_, valoare):
        """Alegerea omului în piesa DS a selectului `id_`: butonul grupului sau rândul listei cu căutare (nu `select_option` pe sursa ascunsă)."""
        camp = TOP + ".camp:has(> #%s)" % id_
        buton = pg.locator(camp + " > .alegere-butoane button[data-valoare='%s']" % valoare)
        if buton.count():
            buton.click()
            return "butoane"
        titlu = pg.locator(camp + " > .ds-lista .ds-lista-titlu")
        if titlu.count():
            titlu.click()
            pg.locator(camp + " > .ds-lista .ds-lista-rand").filter(has_text=re.compile(r"^\s*%s\b" % re.escape(valoare))).first.click()
            return "lista"
        raise Neexecutat("#%s nu are piesa DS de alegere" % id_)

    def ac247(self, pg, z, e_f2):
        from e2e_ferestre_17_5_Q5 import firma
        liste = lambda: pg.evaluate(T.JS_FORMULAR_H15)["liste"]   # noqa: E731
        val = lambda id_: pg.evaluate("(id) => {" + T.SUS + " const s = top.querySelector(id); return s ? s.value : null; }", "#" + id_)   # noqa: E731
        r = {"f2_deschidere": e_f2.get("liste")}
        # traseul cu listă goală: firma F1 n-are asociați în registru, relația / dobânda / scadența nealese
        firma(pg, T.F1, "#fa-operatiuni")
        pg.locator(TOP + "button[data-op='asociati']").first.click()
        pg.locator(TOP + "#op-operatie").wait_for(state="visible", timeout=30000)
        pg.locator(TOP + "#op-operatie").select_option("imprumut")
        pg.wait_for_timeout(600)
        pg.locator(TOP + "#op-fel").select_option("acordare")
        pg.wait_for_timeout(1200)
        self.stabil(pg)
        r["f1_gol"] = liste()
        # traseul populat: F2, beneficiarul pregătit în registru la data operației, ales explicit; apoi cazul cu cont permis din matrice (alta / nu / 2027-06-30 → 461)
        asoc = self.asociati_f2()
        if not asoc:
            raise Neexecutat("beneficiarul de probă nu e în registrul F2 la data operației")
        firma(pg, F2, "#fa-operatiuni")
        pg.locator(TOP + "button[data-op='asociati']").first.click()
        pg.locator(TOP + "#op-operatie").wait_for(state="visible", timeout=30000)
        pg.locator(TOP + "#op-operatie").select_option("imprumut")
        pg.wait_for_timeout(600)
        pg.locator(TOP + "#op-fel").select_option("acordare")
        pg.wait_for_timeout(1200)
        self.stabil(pg)
        r["beneficiar_inainte"] = val("op-asociat")
        r["piesa_beneficiar"] = self._alege_in_camp(pg, "op-asociat", asoc[0][0])
        r["beneficiar_ales"], r["beneficiar_cerut"] = val("op-asociat"), asoc[0][0]
        for id_, v in (("#op-relatie", "alta"), ("#op-dobanda_contract", "nu")):
            pg.locator(TOP + id_).select_option(v)
            pg.locator(TOP + id_).dispatch_event("change")
        pg.locator(TOP + "#op-scadenta").fill("2027-06-30")
        pg.locator(TOP + "#op-scadenta").dispatch_event("change")
        pg.wait_for_timeout(1500)
        self.stabil(pg)
        r["populat"] = liste()
        r["cont_inainte"] = val("op-cont_creanta")
        r["piesa_cont"] = self._alege_in_camp(pg, "op-cont_creanta", "461")
        pg.wait_for_timeout(400)
        r["cont_ales"] = val("op-cont_creanta")
        # înapoi la condițiile care golesc lista conturilor: relația nealeasă
        pg.locator(TOP + "#op-relatie").select_option("")
        pg.locator(TOP + "#op-relatie").dispatch_event("change")
        pg.wait_for_timeout(1500)
        self.stabil(pg)
        r["revenit"] = liste()
        r["cont_revenit"] = val("op-cont_creanta")
        # fereastra de lucru a probei rămâne cea a F2 cu acordarea deschisă, ca înainte (pașii următori ai lui h15 o folosesc)
        pg.locator(TOP + "#op-relatie").select_option("")
        return r

    # ── 502: fereastra Consultanță fiscală, «Detalii» cu dosarul ──
    def consultanta_ui(self, pg, firma_nume, cod, campuri):
        from e2e_ferestre_17_5_Q5 import firma
        firma(pg, firma_nume, "#fa-consultanta")
        pg.locator(TOP + ".cs-masura[data-masura='%s'] .cs-det-btn" % cod).wait_for(state="visible", timeout=60000)
        pg.locator(TOP + ".cs-masura[data-masura='%s'] .cs-det-btn" % cod).click()
        pg.wait_for_timeout(500)
        for id_, v in campuri.items():
            el = pg.locator(TOP + "#" + id_)
            el.scroll_into_view_if_needed()
            (el.select_option(v) if el.evaluate("e => e.tagName") == "SELECT" else el.fill(v))
        with pg.expect_response(lambda r: "/consultanta-fiscala?" in r.url and "dosar=" in r.url, timeout=60000):
            pg.locator(TOP + ".cs-dosar-calc[data-cod='%s']" % cod).click()
        pg.wait_for_timeout(800)
        return pg.evaluate("(c) => {" + T.SUS + T.TXT + """ const z = top.querySelector('#cs-sim-' + c);
            return {text: txt(z && z.querySelector('.cs-sim-text')), toate: z ? [...z.querySelectorAll('.cs-sim-text, li')].map(txt) : []}; }""", cod)

    def sim(self, pg, tid, cod, dosar):
        r = self.api(pg, "/tenants/%d/consultanta-fiscala?data=%s&dosar=%s" % (tid, ZI, json.dumps({cod: dosar})))
        return next((x.get("simulare") for x in ((r["date"] or {}).get("masuri") or []) if x["cod"] == cod), None), r

    def h16(self, pg, z):
        f2 = self.tid(pg, F2)
        asoc = self.asociati_f2()
        (ka, na, _), (kb, nb_, _) = asoc
        dos = {"buget": "150000", "asociati": {ka: {"venituri": "25000", "complet": "da", "cim": "proiectat"}, kb: {"venituri": "0", "complet": "da", "cim": "proiectat"}}}
        s_, _r = self.sim(pg, f2, "M1", dos)
        if not s_:
            return {"neexecutat": "simularea M1 lipsește"}
        ui = self.consultanta_ui(pg, F2, "M1", {"cs-m1-buget": "150000", "cs-m1-venituri-" + ka: "25000", "cs-m1-complet-" + ka: "da",
                                                "cs-m1-venituri-" + kb: "0", "cs-m1-complet-" + kb: "da"})
        m1 = {"fixture": True, "stare": s_.get("stare"), "text": s_.get("text") if ui["text"] == s_.get("text") else "(ecran diferit) %s" % ui["text"],
              "persoane": [[p["nume"], p["dividende"], p["salariu"], p["mixt"]] for p in s_.get("persoane") or []],
              # contractul 502.1, E2 (doi asociați 60 / 40, buget 150.000,00, X_A = 25.000, X_B = 0): cifrele scrise în contract
              "asteptat": [[na, "68310.00", "51491.58", "53084.35"], [nb_, "45540.00", "34955.70", "47555.57"]]}
        return {"calcule": _calcule("h.16"), "m1": m1}

    def pregateste_m2(self):
        s_ = self.sql('SELECT s.id FROM "%s".salariati s ORDER BY s.id LIMIT 1' % SCHEMA_F5)
        if not s_:
            return None
        self.sql('INSERT INTO "%s".salariu_istoric (salariat_id, valabil_din, salariu_brut) VALUES (%%s, \'2026-06-01\', 8000) RETURNING id' % SCHEMA_F5, (s_[0][0],))
        return s_[0][0]

    def h17(self, pg, z):
        sid = self.pregateste_m2()
        if not sid:
            return {"neexecutat": "F5 fără salariat"}
        try:
            f5 = self.tid(pg, T.F5)
            alti = [str(x[0]) for x in self.sql('SELECT id FROM "%s".salariati WHERE id <> %%s' % SCHEMA_F5, (sid,))]
            d = {"data": "2026-06-15", "sector": "privat", "salariati": dict({str(sid): {"drept": "eligibil", "anterior": "23300", "vac": "1000", "zile": "0", "cim": "1"}},
                                                                           **{k: {"drept": "neeligibil"} for k in alti})}
            r = self.api(pg, "/tenants/%d/consultanta-fiscala?data=2026-06-15&dosar=%s" % (f5, json.dumps({"M2": d})))
            s_ = next((x.get("simulare") for x in ((r["date"] or {}).get("masuri") or []) if x["cod"] == "M2"), None) or {}
            peste = copy.deepcopy(d)
            peste["salariati"][str(sid)]["vac"] = "1000.01"
            rp = self.api(pg, "/tenants/%d/consultanta-fiscala?data=2026-06-15&dosar=%s" % (f5, json.dumps({"M2": peste})))
            sp = next((x.get("simulare") for x in ((rp["date"] or {}).get("masuri") or []) if x["cod"] == "M2"), None) or {}
            x = (s_.get("salariati") or [{}])[0]
            campuri = {"cs-m2-data": "2026-06-15", "cs-m2-sector": "privat", "cs-m2-drept-%s" % sid: "eligibil", "cs-m2-anterior-%s" % sid: "23300",
                       "cs-m2-vac-%s" % sid: "1000", "cs-m2-zile-%s" % sid: "0", "cs-m2-cim-%s" % sid: "1"}
            campuri.update({"cs-m2-drept-%s" % k: "neeligibil" for k in alti})
            ui = self.consultanta_ui(pg, T.F5, "M2", campuri)
            m2 = {"fixture": s_.get("stare") is not None, "stare": s_.get("stare"), "text": s_.get("text") if ui["text"] == s_.get("text") else "(ecran diferit) %s" % ui["text"],
                  "ramas": x.get("ramas"), "diferenta": x.get("diferenta"),
                  # contractul 502.2, E1: iunie 2026, plafonul 6 × 4.050 = 24.300, acordate anterior 23.300, vacanță 1.000 -> rămas 0,00; diferența 238,01
                  "ramas_asteptat": "0.00", "diferenta_asteptata": "238.01", "ramas_plafon_intreg": "23300.00", "ramas_text": "1.000,00",
                  "refuz_peste": sp.get("text")}
            return {"calcule": _calcule("h.17"), "m2": m2}
        finally:
            self.sql('DELETE FROM "%s".salariu_istoric WHERE salariat_id = %%s AND valabil_din = \'2026-06-01\' AND salariu_brut = 8000 RETURNING id' % SCHEMA_F5, (sid,))

    def h18(self, pg, z):
        f1 = self.tid(pg, T.F1)
        d = {"legate": "exista", "curs": "5.0985", "ca": "300000", "relatii": {"L1": {"tip": "PJ", "relatie": "art. 47 alin. (1¹) lit. a), 30%", "venit": "100000", "doc": "Act din 01.10.2026"}}}
        s_, _r = self.sim(pg, f1, "M4", d)
        sl, _ = self.sim(pg, f1, "M4", dict(d, relatii={"L1": dict(d["relatii"]["L1"], venit="")}))
        se, _ = self.sim(pg, f1, "M4", dict(d, ca="405000", relatii={"L1": dict(d["relatii"]["L1"], venit="104850")}))
        straina = self.sql("SELECT min(id) - 1 FROM public.tenants")[0][0]
        acces = self.api(pg, "/tenants/%d/consultanta-fiscala?data=%s" % (straina, ZI))["status"]
        ui = self.consultanta_ui(pg, T.F1, "M4", {"cs-m4-legate": "exista", "cs-m4-curs": "5.0985", "cs-m4-ca": "300000", "cs-m4-tip-L1": "PJ",
                                                  "cs-m4-relatie-L1": "art. 47 alin. (1¹) lit. a), 30%", "cs-m4-venit-L1": "100000", "cs-m4-doc-L1": "Act din 01.10.2026"})
        m4 = {"fixture": bool(s_), "text": (s_ or {}).get("text") if ui["text"] == (s_ or {}).get("text") else "(ecran diferit) %s" % ui["text"],
              "text_lipsa": (sl or {}).get("text"), "text_egal": (se or {}).get("text"), "acces_strain": acces}
        return {"calcule": _calcule("h.18"), "m4": m4}

    def pregateste_m5(self):
        ids = []
        for den, val, cod, pif, cont in (("Utilaj F12", 50000, "2.1.1", "2026-06-01", "2131"), ("Program F12", 10000, None, "2026-06-01", "208"),
                                         ("Folosit F12", 20000, "2.1.1", "2026-06-01", "2131"), ("Nepornit F12", 30000, "2.1.1", None, "2131")):
            ids.append(self.sql('INSERT INTO "%s".mijloace_fixe (denumire, valoare, cod_catalog, data_pif, cont_imobilizare) VALUES (%%s, %%s, %%s, %%s, %%s) RETURNING id'
                                % SCHEMA_F2, (den, val, cod, pif, cont))[0][0])
        return ids

    def h19(self, pg, z):
        ids = self.pregateste_m5()
        try:
            f2 = self.tid(pg, F2)
            u, p, fo, ne = (str(x) for x in ids)
            act = {u: {"nou": "da", "pif": "da", "categorie": "2.1.1", "metoda": "liniara"}, p: {"nou": "da", "pif": "da", "categorie": "software", "metoda": "liniara"},
                   fo: {"nou": "nu", "pif": "da", "categorie": "2.1.1", "metoda": "liniara"}, ne: {"nou": "da", "pif": "nu", "categorie": "2.1.1", "metoda": "liniara"}}
            d = {"profit": "80000", "impozit": "12800", "scutiri_profit": "0", "scutiri_impozit": "0", "active": act}
            cab0 = (self.api(pg, "/cabinet/consultanta")["date"] or {})
            s_, _ = self.sim(pg, f2, "M5", d)
            sest, _ = self.sim(pg, f2, "M5", dict(d, active=dict(act, **{fo: dict(act[fo], nou="necunoscut")})))
            cab1 = (self.api(pg, "/cabinet/consultanta")["date"] or {})
            campuri = {"cs-m5-profit": "80000", "cs-m5-impozit": "12800", "cs-m5-scutiri": "0", "cs-m5-scutiri-impozit": "0"}
            for k, x in act.items():
                campuri.update({"cs-m5-nou-" + k: x["nou"], "cs-m5-pif-" + k: x["pif"], "cs-m5-categorie-" + k: x["categorie"]})
            ui = self.consultanta_ui(pg, F2, "M5", campuri)
            nume = {u: "utilaj", p: "program", fo: "folosit", ne: "nepornit"}
            econ = lambda c: json.dumps(((c.get("carduri") or {}).get("consultanta") or {}).get("economie"))   # noqa: E731
            m5 = {"fixture": bool(s_) and (s_ or {}).get("contributii") is not None,
                  "contributii": {nume[k]: v for k, v in ((s_ or {}).get("contributii") or {}).items() if k in nume},
                  # contractul 502.4, E1: utilaj 2.1 50.000 + program 10.000, profit 80.000, impozit 12.800 -> 8.000,00 și 1.600,00; folosit și nepornit 0,00
                  "asteptat": {"utilaj": "8000.00", "program": "1600.00", "folosit": "0.00", "nepornit": "0.00"},
                  "text": (s_ or {}).get("text") if ui["text"] == (s_ or {}).get("text") else "(ecran diferit) %s" % ui["text"],
                  "text_estimare": (sest or {}).get("text"), "cabinet_economie_inainte": econ(cab0), "cabinet_economie": econ(cab1)}
            return {"calcule": _calcule("h.19"), "m5": m5}
        finally:
            for i in ids:
                self.sql('DELETE FROM "%s".mijloace_fixe WHERE id = %%s RETURNING id' % SCHEMA_F2, (i,))


# ───────────────────────── fixtura colectării și nodul matricei ─────────────────────────
ECRAN = ("h.1", "h.2", "h.3", "h.4", "h.5", "h.7", "h.20", "h.21", "h.27", "h.28", "h.12", "h.13", "h.14", "h.15", "h.16", "h.17", "h.18", "h.19")
TEHNIC = ("h.8", "h.9", "h.10", "h.11", "h.22", "h.23", "h.24", "h.25", "h.26")


@pytest.fixture(scope="module")
def colectie(browser):
    """Măsurile bune: ecranele (și ecranele contractelor) la 1366×768 și 603×590, probele tehnice o dată. Un gest care nu se poate face lasă măsura
    {"neexecutat": …} a acelui identificator și acelei stări; colectarea continuă cu celelalte."""
    from conftest import BAZA, sesiune, sql
    from core.ceas_proba import MOMENT_REF
    from e2e_ferestre_17_5_Q5 import acasa, origine_proba
    origine_proba(BAZA)
    if sql("SELECT current_database()")[0][0] != "iconta_test":
        raise RuntimeError("bază de test neconfirmată")
    from core import firma_rezumat as _fr
    for t_id, schema in sql("SELECT id, schema_name FROM public.tenants WHERE schema_name LIKE 'tenant_90%%' ORDER BY id"):
        _fr.recalculeaza_firma(t_id, schema, ["hotarari_aga", "consultanta"])
        # Termene este un aspect greu. Cu lucrătorul oprit pe 8019, h.5 are nevoie
        # de scadențe calculate pe copie, inclusiv pentru proba cu răspunsuri paralele.
        greu = _fr.recalculeaza_greu(t_id, schema)
        if "termene" in greu["erori"]:
            raise RuntimeError("Pregătire F12, termene, firma %s: %s" % (t_id, greu["erori"]["termene"]))
    sha, murdar = _commit()
    ecran, tehnic, contracte = Colector(sql, BAZA), ColectorTehnic(sql, BAZA), ColectorContracte(sql, BAZA)
    masuri = {i: {} for i in ECRAN + TEHNIC}
    for w, h in T.DIM:
        z = "%dx%d" % (w, h)
        ctx = browser.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
        try:
            ctx.clock.set_fixed_time(MOMENT_REF)
            ctx.add_init_script(sesiune(T.CONT_PROBA))
            pg = ctx.new_page()
            pg.goto(BAZA + "/", wait_until="domcontentloaded")
            for i in ECRAN:
                fn = getattr(contracte if i in ("h.12", "h.13", "h.14", "h.15", "h.16", "h.17", "h.18", "h.19") else ecran, "h" + i[2:])
                try:
                    masuri[i][z] = fn(pg, z)
                except Exception as e:   # noqa: BLE001 — un gest care nu se poate face e NEEXECUTAT, nu roșu și nici verde
                    masuri[i][z] = {"neexecutat": "%s: %s" % (type(e).__name__, str(e)[:300])}
                    try:
                        acasa(pg)
                    except Exception:   # noqa: BLE001
                        pg.goto(BAZA + "/", wait_until="domcontentloaded")
            if (w, h) == T.DIM[0]:
                for i in TEHNIC:
                    try:
                        masuri[i][TH] = getattr(tehnic, "h" + i[2:])(pg)
                    except Exception as e:   # noqa: BLE001
                        masuri[i][TH] = {"neexecutat": "%s: %s" % (type(e).__name__, str(e)[:300])}
        finally:
            ctx.close()
    # [17.5-F14] măsurile bune, întregi, lângă capturile rulării: judecata nodurilor se poate reface din ele, fără browser
    if os.environ.get("E2E_CAPTURI"):
        with open(os.path.join(os.environ["E2E_CAPTURI"], "masuri_f12.json"), "w", encoding="utf-8") as f:
            json.dump({"commit": [sha, murdar], "masuri": masuri}, f, ensure_ascii=False, default=str, indent=0)
    return {"masuri": masuri, "commit": (sha, murdar)}


@pytest.mark.parametrize("h, caz, stare, asteptat", _cazuri())
def test_contract_f12(h, caz, stare, asteptat, colectie, record_property):
    sha, murdar = colectie["commit"]
    m0 = colectie["masuri"].get(h, {}).get(stare)
    if isinstance(m0, dict) and "neexecutat" not in m0:
        m = MUT[(h, caz)](copy.deepcopy(m0))
    else:
        m = m0
    v = judeca(h, m)
    record_property("commit_masurat", sha)
    record_property("verdict_masurat", v)
    assert not murdar, "arborele măsurat nu e curat (produs și teste): %s" % murdar[:300]
    assert v == asteptat, "%s / %s / %s: măsurat %s, cerut %s; măsura: %s" % (h, caz, stare, v, asteptat, json.dumps(m, ensure_ascii=False, default=str)[:1500])


def test_mutatiile_acopera_matricea():
    """Fiecare caz «lot» al matricei are mutația lui (sau măsura bună): niciun nod fără gest de judecată."""
    lipsa = sorted({(p.values[0], p.values[1]) for p in _cazuri()} - set(MUT))
    assert not lipsa, lipsa
