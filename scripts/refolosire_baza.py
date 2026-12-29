# -*- coding: utf-8 -*-
"""scripts/refolosire_baza.py — [17.5-U758, P12 / AC887] refolosirea plasei e2e a porții finale a predecesorului L ca bază a lotului următor.

IMPLICIT DEZACTIVAT (`ACTIV = False`): nimic din poartă nu cheamă modulul; baza oficială rămâne `sh scripts/poarta_lot.sh --baza` (nativă, pe E restaurat).
Activarea e un pas separat, după martorul verde și acceptul explicit pentru proveniență și durate istorice (avizul AC887, secțiunile 2–3).

Ce face (numai calcul, fără scrieri în arbore):
  1. identifică L, C (SHA integral al rulării complete finale VERDE a lui L, din poarta_verdicte.log) și E (publicarea lui L verificată în jurnal: «publicare
     sfarsit publicat e=<E>»), cere C strămoș al lui E, lanț fără merge (părinte unic până la C);
  2. filtrul de căi: `git diff --raw -z --no-renames --no-ext-diff --no-textconv C E`, cu codul de ieșire verificat și fluxul NUL întreg; numai A/M, mod
     100644 (anterior 100644 sau 000000 la A), numai căile listei închise (3 registre; jurnal_verificare.csv numai cu rânduri adăugate; cele 2 lansator.out
     numai adăugate; cele 4 capturi cu numele exact L_<parcurgere>_<P>_<C8>.png, numai adăugate, PNG verificat); orice altceva -> nativ;
  3. al doilea filtru: cititorii căilor schimbate (registrele) în partea refolosită; un inventar textual nu dovedește independența, iar dovada citirilor
     (înregistrarea lor la poarta-sursă) lipsește -> nativ cu motivul;
  4. sursa: o singură tentativă completă finală VERDE pe C (fără INFRA, reluare, consolidare, re-măsurare G2), JUnit-ul original salvat atomic în afara
     arborelui, cu SHA256SUMS și rândul din jurnalul independent; dovadă trunchiată / alterată / executabilă -> nativ;
  5. identitatea mediului: dump-ul (SHA-256 înainte și după), manifestul și ordinea, profilul (BAZA_TEST_ENV, profilul R12 / Chromium, ceasul) — fiecare
     trebuie dovedit în sursă și pe E; imposibil de identificat -> nativ;
  6. varianta experimentală (martorul): nodurile e2e ale lui L, comparate nod cu nod cu baza nativă (lipsuri, surplus, duplicate, stare, mesaje), cu
     duratele JUnit originale însumate pe modul și rotunjite în sus.
Decizia (`decide`) = «refolosire» numai fără niciun motiv de refuz; orice motiv -> «nativ» (baza completă pe E restaurat)."""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ACTIV = False
RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRE = ("DECIZII.md", "DEFICIENTE.md", "PREDARE_LANT.md")
PASI_V1 = ("a.1", "a.2")
_PNG = b"\x89PNG\r\n\x1a\n"


def lot_fisier(lot):
    return re.sub(r"[.\-]", "_", lot)


def _git(rad, *a, brut=False):
    r = subprocess.run(["git", "-C", rad] + list(a), capture_output=True)
    return r.returncode, (r.stdout if brut else r.stdout.decode("utf-8", "replace"))


# ── 1. identitatea lui L, C, E ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def identifica(lot_L, randuri_jurnal, linii_verdicte, rad=RAD):
    """-> (C, E, motive). C = singura rulare completă finală VERDE a lui L (rând «VERDE <C> … completa lot=L», fără «consolidat»); E = «publicare sfarsit
    publicat» al lui L, cu e=<E>; C strămoș al lui E, fără merge între ele."""
    motive = []
    verzi = [ln.split() for ln in linii_verdicte if ln.startswith("VERDE ") and " completa " in ln and ("lot=%s" % lot_L) in ln.split()]
    curate = [v for v in verzi if not any(x.startswith("consolidat") for x in v)]
    if len(verzi) != len(curate):
        motive.append("verdict consolidat (reluare punctuală) pentru %s: sursa nu e o tentativă nativă unică" % lot_L)
    c = curate[-1][1] if curate else None
    if not c or not re.fullmatch(r"[0-9a-f]{40}", c):
        motive.append("lipsește rularea completă finală VERDE a lui %s" % lot_L)
    pub = [r for r in randuri_jurnal if len(r) > 8 and r[0] == lot_L and r[1] == "publicare" and r[2] == "sfarsit" and r[5] == "publicat"]
    m = re.search(r"\be=([0-9a-f]{40})\b", pub[-1][8]) if pub else None
    e = m.group(1) if m else None
    if not e:
        motive.append("lipsește publicarea verificată a lui %s (e=<E> în «publicare sfarsit publicat»)" % lot_L)
    if c and e:
        if _git(rad, "merge-base", "--is-ancestor", c, e)[0] != 0:
            motive.append("C %s nu e strămoș al lui E %s" % (c[:8], e[:8]))
        rc, merges = _git(rad, "rev-list", "--merges", "%s..%s" % (c, e))
        if rc or merges.strip():
            motive.append("lanțul C..E are merge (sau nu se citește): părintele unic C nu e dovedit")
    for r in randuri_jurnal:
        if len(r) > 5 and r[0] == lot_L and c and c.startswith(r[4]) and r[1] in ("poarta_pytest", "poarta_plasa") and r[5] in ("infra", "infra_g2"):
            motive.append("treapta %s a lui %s pe C are rezultat %s: încercare infra / re-măsurare" % (r[1], lot_L, r[5]))
    plase = [r for r in randuri_jurnal if len(r) > 5 and r[0] == lot_L and c and c.startswith(r[4]) and r[1] == "poarta_plasa" and r[2] == "inceput"]
    if c and len(plase) != 1:
        motive.append("plasa lui %s pe C are %d tentative (se cere exact una)" % (lot_L, len(plase)))
    return c, e, motive


# ── 2. filtrul de căi ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def cai_permise(lotf, c8):
    cap = {"docs/dovezi/%s/dupa/code/capturi/%s_dupa_%s_%s.png" % (lotf, lotf, p, c8) for p in PASI_V1}
    cap |= {"docs/dovezi/%s/haiku_1/haiku/capturi/%s_haiku_1_%s_%s.png" % (lotf, lotf, p, c8) for p in PASI_V1}
    return {"registre": set(REGISTRE), "jurnal": "docs/dovezi/%s/jurnal_verificare.csv" % lotf,
            "lansator": {"docs/dovezi/%s/dupa/code/lansator.out" % lotf, "docs/dovezi/%s/haiku_1/haiku/lansator.out" % lotf}, "capturi": cap}


def parseaza_raw_z(brut):
    """Fluxul `git diff --raw -z`: «:mod_v mod_n sha_v sha_n stare\\0cale\\0». -> [(mod_v, mod_n, sha_v, sha_n, stare, cale)]; ValueError pe flux trunchiat."""
    parti = brut.split(b"\0")
    if parti and parti[-1] == b"":
        parti = parti[:-1]
    if len(parti) % 2:
        raise ValueError("flux -z trunchiat (număr impar de câmpuri)")
    out = []
    for i in range(0, len(parti), 2):
        antet = parti[i].decode("utf-8")
        m = re.fullmatch(r":(\d{6}) (\d{6}) ([0-9a-f]+) ([0-9a-f]+) ([A-Z])\d*", antet)
        if not m:
            raise ValueError("antet --raw nerecunoscut: %r" % antet)
        out.append(m.groups() + (parti[i + 1].decode("utf-8"),))
    return out


def filtru_cai(intrari, lot_L, c, citeste_blob):
    """PURĂ (citește blob-uri prin `citeste_blob(sha) -> bytes`). -> motive de refuz (gol = toate căile admise)."""
    import csv
    import io
    lotf, c8 = lot_fisier(lot_L), c[:8]
    p = cai_permise(lotf, c8)
    motive = []
    for mod_v, mod_n, sha_v, sha_n, stare, cale in intrari:
        if stare not in ("A", "M"):
            motive.append("%s: stare %s (ștergere, redenumire sau tip schimbat)" % (cale, stare))
            continue
        if mod_n != "100644" or (stare == "M" and mod_v != "100644") or (stare == "A" and mod_v != "000000"):
            motive.append("%s: mod %s -> %s (executabil, legătură simbolică sau submodul)" % (cale, mod_v, mod_n))
            continue
        if cale in p["registre"]:
            continue
        if cale == p["jurnal"]:
            if stare != "M":
                motive.append("%s: jurnalul verificării trebuie să existe la C (numai rânduri adăugate)" % cale)
                continue
            v, n = citeste_blob(sha_v), citeste_blob(sha_n)
            if not n.startswith(v):
                motive.append("%s: rânduri modificate sau șterse (numai adăugare permisă)" % cale)
            else:
                antet = next(csv.reader(io.StringIO(v.decode("utf-8", "replace").splitlines()[0])), [])
                noi = list(csv.DictReader(io.StringIO(n[len(v):].decode("utf-8", "replace")), fieldnames=antet))
                rele = [r for r in noi if r.get("lot") != lot_L or r.get("commit") != c or None in r]
                if rele:
                    motive.append("%s: rânduri noi fără legătura cu lotul %s și rularea %s (sau cu coloane în plus)" % (cale, lot_L, c8))
            continue
        if cale in p["lansator"]:
            if stare != "A":
                motive.append("%s: lansator.out numai adăugat" % cale)
            continue
        if cale in p["capturi"]:
            if stare != "A":
                motive.append("%s: captura numai adăugată" % cale)
            elif not citeste_blob(sha_n).startswith(_PNG):
                motive.append("%s: nu e PNG" % cale)
            continue
        motive.append("%s: cale în afara listei închise" % cale)
    return motive


def filtru_cai_git(rad, c, e, lot_L):
    rc, brut = _git(rad, "diff", "--raw", "-z", "--no-renames", "--no-ext-diff", "--no-textconv", "--abbrev=40", c, e, brut=True)
    if rc != 0:
        return ["git diff C E a ieșit cu %d" % rc]
    try:
        intrari = parseaza_raw_z(brut)
    except ValueError as x:
        return [str(x)]
    return filtru_cai(intrari, lot_L, c, lambda sha: _git(rad, "cat-file", "blob", sha, brut=True)[1])


# ── 3. cititorii căilor schimbate ──────────────────────────────────────────────────────────────────────────────────────────────────────
def cititori_textuali(rad, cai, radacini=("frontend_test/e2e", "scripts/e2e_poarta.py", "main.py", "core", "static", "templates")):
    """Inventarul textual (ajută, nu dovedește): fișierele părții refolosite (plasa și aplicația pornită de ea) care numesc o cale schimbată."""
    out = {}
    nume = [os.path.basename(c) for c in cai]
    for r in radacini:
        baza = os.path.join(rad, r)
        fis = [baza] if os.path.isfile(baza) else [os.path.join(d, f) for d, _, fs in os.walk(baza) for f in fs if f.endswith((".py", ".js", ".html"))]
        for f in fis:
            if os.path.basename(f).startswith("test_"):
                continue
            try:
                t = open(f, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            gasite = [n for n in nume if n in t]
            if gasite:
                out[os.path.relpath(f, rad)] = gasite
    return out


def motive_cititori(cai_schimbate, inventar, dovada_citirilor):
    """Fără înregistrarea citirilor la poarta-sursă (`dovada_citirilor` None) independența nu e dovedită: orice cale schimbată cu cititor (sau orice
    cale schimbată, dacă inventarul e gol) -> treapta întreagă nativ."""
    if not cai_schimbate:
        return []
    if dovada_citirilor is None:
        cit = sorted(inventar)
        return ["dependența de %s nu se poate izola: nicio înregistrare a citirilor la poarta-sursă (inventar textual: %d fișiere, ex. %s) -> treapta "
                "e2e se reexecută întreagă" % (", ".join(sorted(cai_schimbate)), len(cit), ", ".join(cit[:3]) or "niciunul")]
    atinse = sorted({c for c in cai_schimbate if c in dovada_citirilor})
    return ["căile %s sunt citite de partea refolosită (înregistrarea citirilor)" % atinse] if atinse else []


# ── 4. dovada sursei ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def verifica_dovada(director, jurnal_independent):
    """SHA256SUMS din director = fișierele de acum; amprenta SHA256SUMS = rândul din jurnalul independent; niciun fișier executabil; JUnit-ul se parsează."""
    motive = []
    sume = os.path.join(director, "SHA256SUMS")
    try:
        linii = [ln.split(None, 1) for ln in open(sume, encoding="utf-8").read().splitlines() if ln.strip()]
    except OSError:
        return ["dovada fără SHA256SUMS"]
    for h, f in linii:
        cale = os.path.join(director, f.strip())
        if not os.path.exists(cale):
            motive.append("dovada: lipsește %s" % f.strip())
        elif hashlib.sha256(open(cale, "rb").read()).hexdigest() != h:
            motive.append("dovada: %s alterat (sha256 diferit)" % f.strip())
        elif os.stat(cale).st_mode & 0o111:
            motive.append("dovada: %s e executabil" % f.strip())
    amp = hashlib.sha256(open(sume, "rb").read()).hexdigest()
    try:
        jur = open(jurnal_independent, encoding="utf-8").read()
    except OSError:
        jur = ""
    if amp not in jur:
        motive.append("amprenta dovezii (%s) nu e în jurnalul independent" % amp[:12])
    try:
        ET.parse(os.path.join(director, "poarta_e2e.xml"))
    except (OSError, ET.ParseError) as x:
        motive.append("JUnit e2e necitibil sau trunchiat: %s" % type(x).__name__)
    return motive


def noduri_junit(cale, nume_stabil):
    """-> [{nume, rezultat, durata (secundele JUnit, ca text și float), mesaj}] în ordinea raportului."""
    out = []
    for tc in ET.parse(cale).getroot().iter("testcase"):
        r, mesaj = "trece", ""
        for fiu in tc:
            if fiu.tag in ("failure", "error"):
                r, mesaj = "pica", (fiu.get("message") or "")[:300]
            elif fiu.tag == "skipped" and r == "trece":
                r = "sarit"
        out.append({"nume": nume_stabil(tc.get("classname", ""), tc.get("name", "")), "rezultat": r, "durata_text": tc.get("time") or "0",
                    "durata": float(tc.get("time") or 0), "mesaj": mesaj})
    return out


# ── 5. identitatea mediului ────────────────────────────────────────────────────────────────────────────────────────────────────────────
CHEI_IDENTITATE = ("dump_sha256_inainte", "dump_sha256_dupa", "manifest_sha256", "ordinea_sha256", "profil_test", "profil_r12", "chromium", "ceas", "runner")


def motive_identitate(sursa, e):
    """`sursa` / `e`: {cheie: valoare}; o cheie lipsă în sursă (neînregistrată la poarta lui L) = neidentificabilă -> nativ."""
    motive = []
    for k in CHEI_IDENTITATE:
        if sursa.get(k) in (None, ""):
            motive.append("identitatea «%s» nu e înregistrată în dovada sursei: neidentificabilă" % k)
        elif sursa[k] != e.get(k):
            motive.append("identitatea «%s» diferă: sursa %s, E %s" % (k, str(sursa[k])[:16], str(e.get(k))[:16]))
    return motive


# ── 6. varianta experimentală și comparația cu baza nativă ─────────────────────────────────────────────────────────────────────────────
def compara(refolosite, native):
    """refolosite / native: liste de noduri e2e. -> {lipsa, surplus, duplicate_ref, duplicate_nat, stare, mesaje, comune}"""
    def dup(x):
        v = [n["nume"] for n in x]
        return sorted({n for n in v if v.count(n) > 1})
    r = {n["nume"]: n for n in refolosite}
    n_ = {n["nume"]: n for n in native}
    comune = sorted(set(r) & set(n_))
    return {"lipsa": sorted(set(n_) - set(r)), "surplus": sorted(set(r) - set(n_)), "duplicate_ref": dup(refolosite), "duplicate_nat": dup(native),
            "stare": [x for x in comune if r[x]["rezultat"] != n_[x]["rezultat"]],
            "mesaje": [x for x in comune if r[x]["rezultat"] == n_[x]["rezultat"] and (r[x].get("mesaj") or "") != (n_[x].get("mesaj") or "")],
            "comune": len(comune)}


def durate_pe_modul(noduri):
    """Secundele JUnit originale însumate pe modul (cu precizia lor), apoi rotunjite în sus."""
    s = {}
    for n in noduri:
        mod = n["nume"].split("::")[0]
        s[mod] = s.get(mod, 0.0) + n["durata"]
    return {m: {"suma": round(v, 3), "rotunjit": int(math.ceil(v))} for m, v in sorted(s.items())}


def decide(*liste_motive):
    motive = [m for x in liste_motive for m in x]
    return {"decizie": "nativ" if motive or not ACTIV else "refolosire", "motive": motive, "activ": ACTIV}


def main(argv):
    if argv[:1] != ["--martor"]:
        print(__doc__)
        return 2
    print(json.dumps({"activ": ACTIV, "nota": "martorul se rulează din docs/dovezi (scriptul lotului), nu din poartă"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
