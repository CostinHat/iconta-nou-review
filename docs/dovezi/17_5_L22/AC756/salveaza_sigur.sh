#!/bin/sh
# [17.5-L22, AC756 / C349] Salvarea snapshotului de test numai într-o destinație NOUĂ, cu refuz ÎNAINTEA oricărei scrieri.
# Uz: BAZA_TEST_ENV=<profil privat complet> [PROTEJATE_EXTRA=<listă de căi>] sh salveaza_sigur.sh <depozit>
#  - ținta se citește din profilul dat prin mediu (BAZA_TEST_ENV), exact ca scripts/baza_test.sh (profilul fixează BAZA_TEST_DIR);
#  - directorul și fișierul ținței se judecă după rezolvarea legăturilor (realpath) și după identitatea fizică (dispozitiv:inode);
#  - refuz (ieșirea 4) dacă ținta e o arhivă aprobată sau protejată (snapshoturile numite în fișele de pornire, orice snapshot_* existent,
#    ~/backups_test, căile din PROTEJATE_EXTRA), un alias al ei (legătură simbolică, același inode de director) sau dacă directorul ținței
#    are deja vreun fișier (inclusiv o legătură fizică a unei arhive): destinația trebuie să fie nouă și distinctă;
#  - abia după toate verificările cheamă scripts/baza_test.sh salveaza (care ia lacătul) din <depozit>.
set -u
DEP="${1:?depozitul (worktree-ul) din care rulează baza_test.sh}"
PROFIL="${BAZA_TEST_ENV:?BAZA_TEST_ENV trebuie să numească profilul privat complet}"
[ -f "$PROFIL" ] || { echo "[salveaza_sigur] REFUZ: profilul $PROFIL lipsește"; exit 4; }
[ "$(readlink -f "$PROFIL")" != "$(readlink -f "$HOME/.iconta/test.env")" ] || { echo "[salveaza_sigur] REFUZ: profilul e test.env comun, nu un profil privat"; exit 4; }
TINTA=$(sh -c 'set -a; . "$1"; set +a; printf %s "${BAZA_TEST_DIR:-}"' _ "$PROFIL")
[ -n "$TINTA" ] || { echo "[salveaza_sigur] REFUZ: profilul nu fixează BAZA_TEST_DIR"; exit 4; }
REAL=$(readlink -m "$TINTA")
echo "[salveaza_sigur] ținta din profil: $TINTA -> rezolvată: $REAL (fișier $REAL/iconta_test.dump)"
id_fizic() { stat -L -c '%d:%i' "$1" 2>/dev/null; }
PROT=$(mktemp); trap 'rm -f "$PROT"' EXIT
{ for f in "$HOME"/ghid_incoming/pornire_*.txt; do sed -n 's/^snapshot: *\([^/]*\)\/.*/\1/p' "$f"; done | sort -u | while read -r s; do echo "$HOME/$s"; echo "$HOME/ghid_incoming/$s"; done
  ls -d "$HOME"/snapshot_* "$HOME"/ghid_incoming/snapshot_* 2>/dev/null; echo "$HOME/backups_test"
  [ -n "${PROTEJATE_EXTRA:-}" ] && cat "$PROTEJATE_EXTRA"; } | sort -u > "$PROT"
RID=$(id_fizic "$REAL"); RC=0
while read -r p; do
    [ -e "$p" ] || continue
    pr=$(readlink -m "$p"); pd="$pr"; [ -f "$pr" ] && pd=$(dirname "$pr")
    if [ "$REAL" = "$pd" ] || [ "$REAL" = "$pr" ] || { [ -n "$RID" ] && [ "$RID" = "$(id_fizic "$pd")" ]; }; then
        echo "[salveaza_sigur] REFUZ: ținta $TINTA este arhiva protejată $p (rezolvată $pd)"; RC=4
    fi
    for a in "$pd"/*.dump; do
        [ -f "$a" ] || continue
        for t in "$REAL"/*; do [ -e "$t" ] && [ "$(id_fizic "$t")" = "$(id_fizic "$a")" ] && { echo "[salveaza_sigur] REFUZ: $t are aceeași identitate fizică (dispozitiv:inode, legătură fizică sau același fișier) cu arhiva $a"; RC=4; }; done
    done
done < "$PROT"
if [ -d "$REAL" ] && [ -n "$(ls -A "$REAL" 2>/dev/null)" ]; then echo "[salveaza_sigur] REFUZ: directorul ținței $REAL nu e nou (are fișiere)"; RC=4; fi
[ "$RC" = 0 ] || exit "$RC"
echo "[salveaza_sigur] ținta e nouă și distinctă de $(wc -l < "$PROT") arhive protejate; salvez"
cd "$DEP" && BAZA_TEST_ENV="$PROFIL" sh scripts/baza_test.sh salveaza
