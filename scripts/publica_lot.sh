#!/bin/sh
# publica_lot.sh — SINGURA cale de publicare (comanda 16.1, pct.4). Din worktree-ul lotului, pe ramura lui, după rularea completă finală VERDE:
#   1. începutul fazei „publicare” în jurnal; 2. ZIP + verificări + verdictul PASS/STOP (scripts/publica_lot.py); 3. fast-forward pe `main` din ~/iconta_nou
#   (hook-ul reference-transaction cere VERDE și PASS) + post-commit (push pe origin/public/backup, restart, four-way); 4. sfârșitul fazei „publicare”, după push.
# Pe STOP: nu mută nimic și cheamă scripts/incheie_lot.sh <lot> nepublicat (fișierul-semnal OPRIT_<lot>.txt). Backup-ul bazei de producție și migrările rămân ale operatorului (CLAUDE.md §6).
# 16.1-C3, pct.7: după push urmează pasul „restart” (scripts/publica_prod.sh: refuză fără PASS pentru HEAD; statica, restartul, four-way) înaintea sfârșitului fazei „publicare”;
# post-commit nu mai repornește nimic. Pct.4: la sfârșit (publicat, STOP sau eșec) scripts/incheie_lot.sh scrie fișierul-semnal pe care îl citește coada.
# [17.5-P0] Migrarea declarată (specificația 17.5-P0, A–D): după PASS, scripts/reguli_publicare_migrare.py `deschide` citește din Git, la C și E, documentul
# docs/dovezi/<lot>/migrare_asteptata.json; fără el traseul e cel de mai sus. Cu el: operația lot+E+id (id = id-ul fazei „publicare”) și recipisa în directorul
# Git comun, post-commit cu `--ref-migrare <E> <id>`, iar 75 de la publica_prod.sh (așteptarea demonstrată) închide „restart” și „publicare” cu asteapta_migrare,
# fără OPRIT și fără rând publicat, și iese 75 cu „AȘTEAPTĂ MIGRAREA <lot> pe <E> — operația <id>”. Continuarea, singura care repornește după migrare:
#   sh scripts/publica_lot.sh --confirma-migrare <lot> <E>      (din depozitul principal, pe main = E)
# Toate intrările care schimbă starea rulează sub lacătul exclusiv din directorul Git comun (`sub-lacat`; procesele copil nu-l reașteaptă).
ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
PY=./venv/bin/python; [ -x "$PY" ] || PY=python3
# [17.5-U757, AC700 / R176] Verdictul final cere ambele destinații: HEAD-ul depozitului principal, origin/main și public/main, fiecare la SHA-ul candidatului.
# Destinațiile se citesc din depozitele lor (git ls-remote), nu din copiile locale refs/remotes; pe fiecare: SHA așteptat, SHA citit, disponibilitatea.
# O destinație în urmă, în față, absentă ori necitibilă (sau un HEAD nepotrivit) = „incomplet”, cu motivul în jurnal și în semnal; numai „publicat” iese 0.
# `--verdict-final <lot> <id> <principal> <sha>` rulează exact acest pas (probele lui în depozite temporare, cu LOT_JURNAL și OPRIT_DIR proprii).
verdict_final() {
    _VL=$1; _VI=$2; _VP=$3; _VS=$4; _VM=""
    _VH=$(git -C "$_VP" rev-parse HEAD 2>/dev/null) || _VH=necitibil
    echo "[publica_lot] destinație HEAD: așteptat $_VS, citit $_VH"
    [ "$_VH" = "$_VS" ] || _VM="HEAD la $_VH, nu la $_VS"
    for _VR in origin public; do
        _VC=$(git -C "$_VP" ls-remote --exit-code "$_VR" refs/heads/main 2>/dev/null | cut -f1); _VD=da
        [ -n "$_VC" ] || { _VC=necitibil; _VD=nu; }
        echo "[publica_lot] destinație $_VR/main: așteptat $_VS, citit $_VC, disponibilă $_VD"
        if [ "$_VD" = nu ]; then _VM="${_VM:+$_VM; }$_VR/main absentă sau necitibilă"
        elif [ "$_VC" != "$_VS" ]; then _VM="${_VM:+$_VM; }$_VR/main la $_VC, nu la $_VS"; fi
    done
    if [ -z "$_VM" ]; then _VV=publicat; else _VV=incomplet; fi
    "$PY" scripts/jurnal_lot.py sfarsit "$_VL" publicare "$_VI" "$_VV" "$([ -n "$_VM" ] && echo "destinatii: $_VM")"
    echo "[publica_lot] $_VV $_VS"
    if [ "$_VV" = publicat ]; then sh scripts/incheie_lot.sh "$_VL" publicat "$_VS"; else echo "[publica_lot] destinații: $_VM"; sh scripts/incheie_lot.sh "$_VL" nepublicat - "publicare incompletă: $_VM"; fi
    [ "$_VV" = publicat ]
}
if [ "${1:-}" = "--verdict-final" ]; then
    [ "$#" -eq 5 ] || { echo "[publica_lot] utilizare: sh scripts/publica_lot.sh --verdict-final <lot> <id> <principal> <sha>"; exit 2; }
    verdict_final "$2" "$3" "$4" "$5"; exit $?
fi
if [ "${1:-}" = "--confirma-migrare" ]; then
    [ "$#" -eq 3 ] || { echo "[publica_lot] utilizare: sh scripts/publica_lot.sh --confirma-migrare <lot> <E>"; exit 2; }
    exec "$PY" scripts/reguli_publicare_migrare.py confirma "$0" "$@"
fi
[ "$#" -eq 0 ] || { echo "[publica_lot] REFUZ: argument necunoscut: $1"; exit 2; }
# fără modulul adaptorilor (o copie parțială a scripturilor) nu există lacăt; `deschide` de mai jos refuză atunci înainte de fast-forward
[ -n "${PUBLICA_LACAT:-}" ] || [ ! -f scripts/reguli_publicare_migrare.py ] || exec "$PY" scripts/reguli_publicare_migrare.py sub-lacat sh "$0"
LOT=$("$PY" scripts/jurnal_lot.py lot-curent)
SHA=$(git rev-parse HEAD)
RAM=$(git symbolic-ref --short HEAD)
[ "$RAM" = "main" ] && { echo "[publica_lot] REFUZ: se publică de pe ramura lotului."; exit 1; }
[ -n "$(git status --porcelain --untracked-files=normal)" ] && { echo "[publica_lot] REFUZ: arbore murdar."; exit 1; }
ID=$("$PY" scripts/jurnal_lot.py inceput "$LOT" publicare "script_sha256=$(sha256sum "$0" | cut -c1-16)")
# [17.5-U, U.5] ieșirea lui publica_lot.py într-un fișier temporar (sh e dash: fără pipefail și fără PIPESTATUS, deci fără tee): codul se citește din $? imediat după, fișierul se afișează,
# iar motivul opririi pentru alertă îl scoate scripts/motiv_oprire.py (linia „OPRIT — gata: <lot> nepublicat, <motiv>”; fără ea, motivul de rezervă cu codul de ieșire)
IES=$(mktemp) || exit 1
"$PY" scripts/publica_lot.py > "$IES" 2>&1; RP=$?
cat "$IES"
if [ "$RP" != 0 ]; then
    MOTIV=$("$PY" scripts/motiv_oprire.py "$IES" "$RP")
    rm -f "$IES"
    "$PY" scripts/jurnal_lot.py sfarsit "$LOT" publicare "$ID" stop; sh scripts/incheie_lot.sh "$LOT" nepublicat - "$MOTIV"; exit 1
fi
PRINCIPAL=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")
# [17.5-P0, A.1–A.2] planul migrării declarate (sau „fara_plan”); un plan corupt, discordant sau al altei operații în așteptare oprește publicarea înainte de fast-forward
PLAN=$("$PY" scripts/reguli_publicare_migrare.py deschide "$LOT" "$SHA" "$ID" 2>"$IES"); RPL=$?
cat "$IES"
if [ "$RPL" != 0 ] || { [ "$PLAN" != plan ] && [ "$PLAN" != fara_plan ]; }; then
    MOTIV="migrarea declarată refuzată: $(tail -1 "$IES" | sed 's/^\[publicare\] REFUZ: //')"; rm -f "$IES"
    echo "[publica_lot] $MOTIV"
    "$PY" scripts/jurnal_lot.py sfarsit "$LOT" publicare "$ID" stop; sh scripts/incheie_lot.sh "$LOT" nepublicat - "$MOTIV"; exit 1
fi
rm -f "$IES"
ARG_HOOK=""; [ "$PLAN" = plan ] && ARG_HOOK="--ref-migrare $SHA $ID"
[ "$PLAN" = plan ] && echo "[publica_lot] migrare declarată: operația $ID pe $SHA"
(cd "$PRINCIPAL" && git merge --ff-only "$RAM" && sh scripts/githooks/post-commit $ARG_HOOK) || { [ "$PLAN" = plan ] && "$PY" scripts/reguli_publicare_migrare.py incheie "$SHA" "$ID" "publicarea a esuat dupa PASS"; "$PY" scripts/jurnal_lot.py sfarsit "$LOT" publicare "$ID" esec_publicare; echo "[publica_lot] publicarea a eșuat după PASS."; sh scripts/incheie_lot.sh "$LOT" nepublicat - "publicarea a eșuat după PASS"; exit 1; }
IDR=$("$PY" scripts/jurnal_lot.py inceput "$LOT" restart)
(cd "$PRINCIPAL" && sh scripts/publica_prod.sh); RS=$?
if [ "$RS" = 75 ] && [ "$PLAN" = plan ]; then
    # [17.5-P0, B1 pct.1] ordinea producătorului: operația persistată (deschide) -> „restart” și „publicare” închise asteapta_migrare -> mesajul -> 75
    "$PY" scripts/reguli_publicare_migrare.py asteapta "$SHA" "$ID" || { "$PY" scripts/jurnal_lot.py sfarsit "$LOT" restart "$IDR" esec; "$PY" scripts/jurnal_lot.py sfarsit "$LOT" publicare "$ID" esec_restart; sh scripts/incheie_lot.sh "$LOT" nepublicat - "starea așteptării migrării nu s-a putut scrie"; exit 1; }
    "$PY" scripts/jurnal_lot.py sfarsit "$LOT" restart "$IDR" asteapta_migrare
    "$PY" scripts/jurnal_lot.py sfarsit "$LOT" publicare "$ID" asteapta_migrare "e=$SHA operatie=$ID"
    echo "[publica_lot] pașii operatorului: acordul semnat în <git-common-dir>/operatii-migrare/$SHA/$ID/, backup-inainte, backupul manual, ruleaza --productie, apoi: sh scripts/publica_lot.sh --confirma-migrare $LOT $SHA"
    echo "AȘTEAPTĂ MIGRAREA $LOT pe $SHA — operația $ID"
    exit 75
fi
"$PY" scripts/jurnal_lot.py sfarsit "$LOT" restart "$IDR" "$([ "$RS" = 0 ] && echo ok || echo esec)"
[ "$RS" = 0 ] || { [ "$PLAN" = plan ] && "$PY" scripts/reguli_publicare_migrare.py incheie "$SHA" "$ID" "restartul productiei nu s-a facut"; true; }
[ "$RS" = 0 ] || { "$PY" scripts/jurnal_lot.py sfarsit "$LOT" publicare "$ID" esec_restart; echo "[publica_lot] restartul producției nu s-a făcut (vezi mai sus)."; sh scripts/incheie_lot.sh "$LOT" nepublicat - "restartul producției nu s-a făcut"; exit 1; }
verdict_final "$LOT" "$ID" "$PRINCIPAL" "$SHA"
