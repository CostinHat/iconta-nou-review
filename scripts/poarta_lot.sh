#!/bin/sh
# poarta_lot.sh — POARTA IMPLICITĂ (comanda 15.G, 30.10.2026). Mecanică: rulează NUMAI
#   1. testele picate la ultima rulare (pytest --lf; plasa e2e: fișierele din poarta_e2e_cazute.txt),
#   2. testele fișierelor atinse de la ultima publicare (scripts/poarta_selectie.py),
#   3. scenariile deficiențelor: core/test_lot*scenariu* și plasa e2e numai din scenarii_<comanda>.txt (POARTA_COMANDA) + fluxurile atinse
#      (scripts/poarta_harta.txt) + cele picate la ultima rulare,
#   4. nucleul fiscal și de calcul (declarații, TVA, solduri, stocuri, salarii),
#   5. verificatorul (verificator_conformitate.py).
# Nimic altceva. Marcajul POARTA_SARE (scripts/poarta.env) sare peste testele din scripts/poarta_sare.txt și poarta_forma.txt.
# Rularea completă (tot pytest + toată plasa e2e) există numai ca scripts/poarta_completa.sh, cu cheie de la arhitect.
# Refuză: fără ramură; arbore murdar; un SHA deja VERDE sau ROȘU. PE `main` (15.G2) rulează informativ, măsurat: fără verdict scris, fără refuz
# pentru SHA deja VERDE. Scrie `VERDE|ROSU <sha> <ramura> <data>` în
# `<git-common-dir>/poarta_verdicte.log` (îl cere scripts/githooks/reference-transaction la mutarea lui `main`) și durata la final.
ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
# R11 (15.1-E4): `poarta_lot.sh --lista [fisier...]` — modul „listează”, înainte de primul commit al lotului: scrie ce teste de browser și ce fluxuri e2e
# va rula poarta pentru fișierele pe care lotul le va atinge (fără argumente: cele atinse față de `main`), cel mult 20; stil.css / navigator.js / api.js /
# cadru.js = „toate ecranele” (plafonul întreg). Ieșire 1 = zonă neacoperită: harta (scripts/poarta_harta.txt) se extinde întâi, apoi începe lotul.
if [ "$1" = "--lista" ]; then
    shift
    PYL=./venv/bin/python; [ -x "$PYL" ] || PYL=python3
    exec "$PYL" scripts/poarta_selectie.py --lista "$@"
fi
# 16.1-C3 pct.2: de aici în jos poarta (și --baza, --reia, rularea completă, diagnosticul) atinge iconta_test și serverul 8019: intră numai cu lacătul (scripts/lacat_test.py)
. "$ROOT/scripts/lacat_test.sh"
lacat_test_ia
# 16.1 pct.1a: `poarta_lot.sh --baza` — rularea completă pe un worktree curat al commitului de bază; scrie docs/dovezi/16_1/baza.json (scripts/poarta_baza.py).
if [ "$1" = "--baza" ]; then
    PYB=./venv/bin/python; [ -x "$PYB" ] || PYB=python3
    exec "$PYB" scripts/poarta_baza.py
fi
# 16.1 pct.1: poarta de publicare = scripts/poarta_rulare.py — rularea completă (fără argumente) și reluarea după roșu (--reia), pe ramura lotului, cu
# POARTA_PLASA_FIX=scripts/plasa_16_2.manifest. Selecția veche (mai jos) rămâne numai diagnostic (POARTA_DIAGNOSTIC=1) și pe `main`, niciodată pentru publicare:
# nu scrie VERDE, ci DIAGNOSTIC_VERDE / DIAGNOSTIC_ROSU, pe care garda de pe `main` nu le primește.
# [17.5-U756, AC753] `--reluare-punctuala`: rezerva punctuală pe același SHA (scripts/poarta_rulare.py::reluare_punctuala); activă în lanțul oficial după publicarea U756.
if [ "$1" = "--reia" ] || [ "$1" = "--reluare-punctuala" ] || { [ -z "$1" ] && [ "${POARTA_DIAGNOSTIC:-}" != "1" ] && [ "$(git symbolic-ref --short HEAD 2>/dev/null)" != "main" ]; }; then
    PYR=./venv/bin/python; [ -x "$PYR" ] || PYR=python3
    exec "$PYR" scripts/poarta_rulare.py "$@"
fi
[ -n "$1" ] && { echo "[poarta lot] REFUZ: poarta implicita nu are argumente (primit: $1)."; exit 1; }
COMUN=$(git rev-parse --path-format=absolute --git-common-dir) || exit 1
JV="$COMUN/poarta_verdicte.log"
RAM=$(git symbolic-ref --short HEAD 2>/dev/null)
if [ -z "$RAM" ]; then
    echo "[poarta lot] REFUZ: poarta ruleaza pe o ramura (acum: HEAD detasat)."
    exit 1
fi
MURDAR=$(git status --porcelain --untracked-files=normal)
if [ -n "$MURDAR" ]; then
    echo "[poarta lot] REFUZ: arborele nu e curat — poarta judeca COMMITUL lotului; comite tot ce intra in lot, intai:"
    echo "$MURDAR" | head -20 | sed 's/^/    /'
    exit 1
fi
SHA=$(git rev-parse HEAD)
[ "$RAM" != "main" ] && grep -q "^VERDE $SHA " "$JV" 2>/dev/null && { echo "[poarta lot] REFUZ: $SHA are deja poarta VERDE."; exit 1; }
[ "$RAM" != "main" ] && grep -q "^ROSU $SHA " "$JV" 2>/dev/null && { echo "[poarta lot] REFUZ: $SHA are deja poarta ROSIE — pe rosu se repara codul (commit nou) si se ruleaza din nou."; exit 1; }
PY=./venv/bin/python
[ -x "$PY" ] || PY=python3
J=${POARTA_JURNALE:-/tmp}
CAPTURI="$J/e2e_poarta_capturi"
CAZUTE_E2E="$COMUN/poarta_e2e_cazute.txt"
NW=${POARTA_PROCESE:-3}
export POARTA_SARE=1
ROSII=""
rosu() { ROSII="$ROSII $1"; echo "[poarta lot] ROSU: $1"; }
T0=$(date +%s)
echo "[poarta lot] $RAM, commit $SHA: poarta implicita (marcaj POARTA_SARE=1)"

"$PY" scripts/poarta_selectie.py > "$J/poarta_selectie.json" || { echo "[poarta lot] selectia a esuat"; exit 1; }
"$PY" - "$J/poarta_selectie.json" "$J" <<'PYE'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
open(sys.argv[2] + "/poarta_pytest_fisiere.txt", "w").write("\n".join(d["pytest"]) + "\n")
open(sys.argv[2] + "/poarta_e2e_fisiere.txt", "w").write("\n".join(d["e2e"]) + "\n")
print("[poarta lot] selectie: %d fisiere pytest, %d fisiere e2e; perimetru incert (nu extinde): %s" % (len(d["pytest"]), len(d["e2e"]), d["incerte"] or "nimic"))
open(sys.argv[2] + "/poarta_flux_harta.txt", "w").write("\n".join(d["flux_harta"]) + "\n")   # lista completa a fluxurilor din harta (raport, D)
print("[poarta lot] fluxuri atinse (b): %d fisiere din harta%s; lista completa: %s/poarta_flux_harta.txt" % (len(d["flux_harta"]),
      " — peste 20: inlocuite cu cele numite sub FLUXURI in scenarii" if d["flux_inlocuit"] else "", sys.argv[2]))
PYE

# POARTA_PLASA_FIX=<manifest> (16.0, pct.K): plasa fixă a măsurătorii. Manifestul (scripts/plasa_16_2.manifest: cale, sha256, teste descoperite, comandă) se verifică ÎNAINTE
# de orice treaptă; un fișier lipsă, un hash diferit sau un număr de teste descoperite diferit = REFUZ, cu numele fișierului. Selecția veche nu se folosește: pytest rulează
# lista scripts/poarta_nucleu.txt, plasa e2e rulează fișierele manifestului. Baza de test se restaurează înainte de pytest și înainte de plasa e2e (scripts/baza_test.sh).
# Hash-ul manifestului intră în verdict.
rm -f "$J/poarta_restante_scazute.txt"
FIX="${POARTA_PLASA_FIX:-}"
MANIFEST_HASH=""
if [ -n "$FIX" ]; then
    [ -f "$FIX" ] || { echo "[poarta lot] REFUZ: POARTA_PLASA_FIX=$FIX nu există."; exit 1; }
    "$PY" scripts/genereaza_manifest_plasa.py --verifica "$FIX" || { echo "[poarta lot] REFUZ: manifestul $FIX nu se potrivește cu fișierele (vezi mai sus)."; exit 1; }
    "$PY" scripts/inventar_restante.py valideaza || { echo "[poarta lot] REFUZ: inventarul scripts/poarta_e2e_restante.txt are rânduri fără ID, clasă sau număr."; exit 1; }
    sh scripts/verifica_plasa_pilot.sh || { echo "[poarta lot] REFUZ: verifica_plasa_pilot (pozitii pilot ok fara test)."; exit 1; }
    MANIFEST_HASH=$(sha256sum "$FIX" | cut -d' ' -f1)
    grep -v '^#' scripts/poarta_nucleu.txt | grep . > "$J/poarta_pytest_fisiere.txt"
    grep -v '^#' "$FIX" | cut -f1 | xargs -n1 basename > "$J/poarta_e2e_fisiere.txt"
    echo "[poarta lot] PLASA FIXĂ $FIX (sha256 $MANIFEST_HASH): $(grep -c . "$J/poarta_pytest_fisiere.txt") fișiere pytest (nucleu), $(grep -c . "$J/poarta_e2e_fisiere.txt") fișiere e2e"
fi
restaureaza_baza() { [ -n "$FIX" ] && { sh scripts/baza_test.sh restaureaza > "$J/poarta_baza_restaurare.log" 2>&1 || { echo "[poarta lot] REFUZ: restaurarea bazei a eșuat"; tail -3 "$J/poarta_baza_restaurare.log"; rosu "restaurarea bazei"; final; }; }; }

# POARTA_DOAR_PLASA=<sha>: rerularea numai a plasei e2e, dupa o rulare in care pytest si verificatorul au fost VERZI pe <sha> (verdict compus, 15.1).
# Permis numai daca diferenta <sha>..HEAD atinge exclusiv fisiere ale portii, CLAUDE.md sau registre (nicio schimbare de aplicatie).
DOAR_PLASA="${POARTA_DOAR_PLASA:-}"
if [ -n "$DOAR_PLASA" ]; then
    ALTELE=$(git diff --name-only "$DOAR_PLASA" HEAD | grep -vE '^(scripts/poarta|CLAUDE\.md$|DECIZII\.md$|DEFICIENTE\.md$|PREDARE_LANT\.md$)' )
    if [ -n "$ALTELE" ]; then
        echo "[poarta lot] REFUZ: POARTA_DOAR_PLASA=$DOAR_PLASA, dar de atunci s-au schimbat si alte fisiere:"; echo "$ALTELE" | head -10 | sed 's/^/    /'
        exit 1
    fi
    echo "[poarta lot] DOAR PLASA e2e (pytest si verificatorul sunt verzi pe $DOAR_PLASA; fisiere schimbate de atunci: numai ale portii / registre)"
fi

# Ordinea treptelor (regula 15.1, 31.10.2026): 1. verificatorul de design, 2. pytest țintit, 3. plasa e2e. Prima treaptă ROȘIE oprește poarta și
# scrie ROȘU imediat (fără să continue), ca timpul să nu se piardă pe treptele de după.
final() {   # scrie verdictul și iese
    RESTANTE=""; [ -s "$J/poarta_restante_scazute.txt" ] && RESTANTE=" · $(grep -c '^restanță' "$J/poarta_restante_scazute.txt") restanțe scăzute: $(grep '^restanță' "$J/poarta_restante_scazute.txt" | cut -d' ' -f2 | tr '\n' ',')"
    DUR="verificator ${T_VERIF:-0}s · pytest ${T_PYTEST:-0}s · plasa e2e ${T_E2E:-0}s · total $(( $(date +%s) - T0 ))s${MANIFEST_HASH:+ · manifest $MANIFEST_HASH}$RESTANTE"
    if [ -z "$ROSII" ]; then V=VERDE; RCF=0; else V=ROSU; RCF=1; fi
    [ "$RAM" != "main" ] && echo "DIAGNOSTIC_$V $SHA $RAM $(date -Is)${MANIFEST_HASH:+ manifest=$MANIFEST_HASH}" >> "$JV"
    # [15.1] reluarea după roșu pornește de la acest commit (scripts/poarta_ultima.txt, ignorat de git); pe VERDE zona e gata: următoarea pornește de la `main`
    if [ "$V" = ROSU ]; then echo "$SHA" > "$ROOT/scripts/poarta_ultima.txt"; else rm -f "$ROOT/scripts/poarta_ultima.txt"; fi
    echo "    DURATE: $(date -Is) $V ·$ROSII · poarta implicita · $DUR" >> "$ROOT/.poarta_jurnal.log"
    echo "[poarta lot] $V $SHA ($RAM) -> $JV · $DUR"
    exit $RCF
}
# pytest pe o listă de nume (un nume pe rând), cu codul de ieșire real al lui pytest (xargs îl strică: 123)
lf_ruleaza() { "$PY" -c 'import subprocess, sys; ids = [i for i in open(sys.argv[1], encoding="utf-8").read().split("\n") if i]; sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q"] + ids))' "$1"; }
T_VERIF=0; T_PYTEST=0; T_E2E=0
if [ -z "$DOAR_PLASA" ]; then
    # 1. verificatorul de design
    T_V0=$(date +%s)
    "$PY" verificator_conformitate.py > "$J/poarta_verificator.log" 2>&1
    T_VERIF=$(( $(date +%s) - T_V0 ))
    TOT=$(grep -i "TOTAL" "$J/poarta_verificator.log")
    echo "[poarta lot] verificator: $TOT (${T_VERIF}s)"
    case "$TOT" in *"TOTAL: 0"*) ;; *) rosu "verificator"; final ;; esac
    # 2. pytest țintit (întâi cele picate la ultima rulare)
    T_P0=$(date +%s)
    # [15.1-E2, pct.1] picatele memorate se rulează PE NUME (`--lf` cu o memorie veche a rulat tot suitul, 11.553 de teste, 1 h 43 min, pe cod neschimbat);
    # fără nicio nume memorat, treapta se sare, cu un rând în log
    "$PY" - > "$J/poarta_lf_ids.txt" <<'PYE'
import json, os
p = ".pytest_cache/v/cache/lastfailed"
d = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
for k in d:
    f = k.split("::")
    # numai testele care mai există (o memorie veche poate numi funcții șterse: pytest le-ar refuza cu „not found” și poarta ar fi roșie degeaba)
    if os.path.isfile(f[0]) and (len(f) < 2 or ("def " + f[-1].split("[")[0].split("::")[-1]) in open(f[0], encoding="utf-8").read()):
        print(k)
PYE
    [ -n "$FIX" ] && : > "$J/poarta_lf_ids.txt"
    if [ -s "$J/poarta_lf_ids.txt" ]; then
        lf_ruleaza "$J/poarta_lf_ids.txt" > "$J/poarta_pytest_lf.log" 2>&1
        RC=$?
        # nume memorate care nu mai există (parametri schimbați): pytest se oprește la primul; se scot pe rând (cel mult 100 de ori) și se rulează restul
        cp "$J/poarta_lf_ids.txt" "$J/poarta_lf_curente.txt"; ITER=0
        while [ "$RC" -eq 4 ] && [ "$ITER" -lt 100 ]; do
            ITER=$((ITER + 1))
            grep '^ERROR: not found: ' "$J/poarta_pytest_lf.log" | sed 's#^ERROR: not found: ##; s#^'"$ROOT"'/##' | sort -u > "$J/poarta_lf_lipsa.txt"
            [ -s "$J/poarta_lf_lipsa.txt" ] || break
            grep -vxFf "$J/poarta_lf_lipsa.txt" "$J/poarta_lf_curente.txt" > "$J/poarta_lf_noi.txt"
            mv "$J/poarta_lf_noi.txt" "$J/poarta_lf_curente.txt"
            if [ -s "$J/poarta_lf_curente.txt" ]; then lf_ruleaza "$J/poarta_lf_curente.txt" > "$J/poarta_pytest_lf.log" 2>&1; RC=$?; else RC=0; fi
        done
        [ "$RC" -eq 4 ] && echo "[poarta lot] pytest picate la ultima rulare: nume memorate vechi, care nu mai există (cod 4) — nu sunt teste picate"
        case "$RC" in 0|4|5) ;; *) rosu "pytest picate la ultima rulare" ;; esac
        tail -1 "$J/poarta_pytest_lf.log"
    else
        echo "[poarta lot] pytest picate la ultima rulare: SARIT — niciun test picat memorat"
    fi
    if [ -z "$ROSII" ]; then
        restaureaza_baza
        xargs "$PY" -m pytest -q -n "$NW" --dist loadfile < "$J/poarta_pytest_fisiere.txt" > "$J/poarta_pytest.log" 2>&1
        RC=$?
        [ "$RC" -ne 0 ] && rosu "pytest (atinse + nucleu + scenarii)"
        tail -1 "$J/poarta_pytest.log"
    fi
    T_PYTEST=$(( $(date +%s) - T_P0 ))
    [ -n "$ROSII" ] && final
fi

# plasa e2e: scenariile + fisierele atinse + cele cazute la rularea anterioara; dupa pytest (aceeasi baza de test)
E2E="$(cat "$J/poarta_e2e_fisiere.txt")"
[ -f "$CAZUTE_E2E" ] && [ -z "$FIX" ] && E2E="$E2E
$(cat "$CAZUTE_E2E")"
ARG=""
for f in $(echo "$E2E" | sort -u); do [ -n "$f" ] && ARG="$ARG --doar=$f"; done
T_E0=$(date +%s)
rm -f "$CAPTURI/pytest.log"
if [ -n "$ARG" ]; then
    restaureaza_baza
    # shellcheck disable=SC2086
    "$PY" scripts/e2e_poarta.py $ARG "$CAPTURI" > "$J/poarta_e2e.log" 2>&1
    RC=$?
    tail -1 "$J/poarta_e2e.log"
    if [ "$RC" -ne 0 ] && [ -n "$FIX" ]; then
        # plasa fixă: picăturile cu rând a/b/c în inventar sunt „restanță <ID>” (nu fac ROȘU); orice altă picătură = baza s-a mișcat
        "$PY" scripts/inventar_restante.py scade "$J/poarta_e2e.log" "$CAPTURI/pytest.log" | tee "$J/poarta_restante_scazute.txt" | tail -40
        grep -q "PICĂ FĂRĂ RÂND" "$J/poarta_restante_scazute.txt" || RC=0
    fi
    [ "$RC" -ne 0 ] && rosu "plasa e2e"
    # cazutele plasei raman pentru urmatoarea rulare (echivalentul lui --lf)
    grep -hE "^(FAILED|ERROR) " "$CAPTURI/pytest.log" "$J/poarta_e2e.log" 2>/dev/null | sed -E 's#^(FAILED|ERROR) ([^: ]*/)?([^:/ ]+\.py).*#\3#' | grep "\.py$" | sort -u > "$CAZUTE_E2E"
    [ "$RC" -eq 0 ] && : > "$CAZUTE_E2E"
fi
T_E2E=$(( $(date +%s) - T_E0 ))

if [ "$(git rev-parse HEAD)" != "$SHA" ] || [ -n "$(git diff --name-only)" ]; then
    echo "[poarta lot] arborele/HEAD s-au schimbat cat a rulat poarta — verdictul nu mai e despre $SHA."
    rosu "arbore schimbat"
fi
final
