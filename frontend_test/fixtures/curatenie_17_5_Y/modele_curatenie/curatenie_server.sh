#!/bin/bash
# curatenie_server.sh [--sterge] — curățenia serverului, numai în fereastra liberă (arhitect, 08.11.2026, v3 după auditul audit_curatenie_server.txt).
# Fără argument: listează ce ar face (nimic nu se schimbă). Cu --sterge: arhivează și șterge (rulat de Costin).
# NU atinge: ~/iconta_nou, lotul curent și cele din coadă, ultimele 2 ~/iconta_lot*, ~/verif_17_5_A, backup-urile, ~/ghid_incoming, ~/.claude,
# socket-urile (tmux, postgres), sesiunile lui Code active (fișiere modificate în ultimele 3 zile sau deschise de un proces).
# Fișierele nesalvate în git (untracked/ignored) ale unui worktree se arhivează în ~/arhiva/ înainte de ștergere; ramurile rămân în git.
# 26.11.2026 (Costin, «da»): și modificările nesalvate ale fișierelor urmărite se păstrează în ~/arhiva/, ca patch față de HEAD, înainte de ștergere.
set -u
V_TEMP=/tmp
if [[ -v ICONTA_PROBA_CURATENIE ]]; then
  V_TEMP=$(python3 -I "$HOME/ghid_incoming/protejeaza_tmp.py" --temporare) || { echo "REFUZ: rădăcină de probă neeligibilă" >&2; exit 2; }
  export TMPDIR="$V_TEMP" TMUX_TMPDIR="$ICONTA_PROBA_CURATENIE"
  unset TMUX
fi
MOD=lista; [ "${1:-}" = "--sterge" ] && MOD=sterge
J=~/ghid_incoming/jurnal_arhitect.tsv
cd ~/iconta_nou || exit 1
UZ=$(df --output=pcent / | tail -1 | tr -dc 0-9)
echo "disc înainte: ${UZ}% ($MOD)"
# 0. fereastra liberă; la --sterge lacătul de test se ia pe tot timpul rulării (eliberat la ieșirea shell-ului)
LAC=$(./venv/bin/python scripts/lacat_test.py stare 2>/dev/null | tail -1)
OCUPAT=$(tmux capture-pane -p -t code:0 2>/dev/null | grep -c "esc to interrupt")
if [ "$LAC" != "liber" ] || [ "$OCUPAT" != "0" ]; then
  echo "REFUZ: serverul de test e ținut ($LAC) sau Code lucrează; curățenia rulează numai în fereastra liberă"; exit 2
fi
if [ "$MOD" = sterge ]; then ./venv/bin/python scripts/lacat_test.py ia $$ curatenie_server || { echo "REFUZ: lacătul de test nu s-a putut lua"; exit 2; }; fi
LOT=$(cat .git/lot_curent.txt 2>/dev/null)
COADA=$(grep -o "comanda_[0-9A-Za-z_]*" ~/ghid_incoming/coada_comenzi.txt 2>/dev/null | sed "s/comanda_//")
cheie() { echo "$1" | tr -d '._-' | tr 'A-Z' 'a-z'; }
PASTRATE="$(ls -dt ~/iconta_lot* 2>/dev/null | head -2)"
protejat() {
  local w="$1" n; n=$(cheie "$(basename "$w" | sed 's/^iconta_lot//')")
  [ "$w" = "$HOME/iconta_nou" ] && return 0
  case "$w" in "$HOME"/verif_17_5_A*) return 0;; esac
  echo "$PASTRATE" | grep -qx "$w" && return 0
  [ -n "$LOT" ] && [ "$n" = "$(cheie "$LOT")" ] && return 0
  for c in $COADA; do [ "$n" = "$(cheie "$c")" ] && return 0; done
  return 1
}
# căile folosite acum: cwd, cmdline și fișierele deschise ale tuturor proceselor utilizatorului
FOLOSITE=$( (for p in /proc/[0-9]*; do readlink "$p/cwd" 2>/dev/null; tr '\0' '\n' < "$p/cmdline" 2>/dev/null; for f in "$p"/fd/*; do readlink "$f" 2>/dev/null; done; done) | grep "^/" | sort -u)
folosit() {
  CALE_FOLOSITA="$1" awk 'BEGIN {p=ENVIRON["CALE_FOLOSITA"]} $0==p || index($0,p"/")==1 {gasit=1; exit} END {exit !gasit}' <<< "$FOLOSITE"
}
garda() { python3 -I "$HOME/ghid_incoming/protejeaza_tmp.py" "$1"; }
L=$(mktemp -d) || exit 1
# 1. dovezi vechi: se arhivează primele (inclusiv worktree-ul din ele), apoi se șterg
echo "=== 1. dovezi vechi (arhivate în ~/arhiva/, apoi șterse) ==="
for d in ~/l13_dovezi ~/verif_17_2_A; do [ -d "$d" ] && { echo "$d" >> "$L/arh"; du -sm "$d" | awk -v p="$d" '{print $1" MB  "p}'; }; done
# 2. worktree-uri git
echo "=== 2. worktree-uri (ramura rămâne; fișierele în afara git se arhivează) ==="
git worktree list --porcelain | awk '/^worktree /{print $2}' | while read -r w; do
  case "$w" in "$HOME"/*) ;; *) continue;; esac
  protejat "$w" && { echo "păstrat: $w"; continue; }
  case "$w" in "$HOME"/verif_17_2_A*) continue;; esac          # tratat la pasul 1
  [ -d "$w" ] || { echo "lipsă pe disc (se curăță cu prune): $w"; continue; }
  folosit "$w" && { echo "folosit de un proces, păstrat: $w"; continue; }
  X=$(git -C "$w" ls-files --others 2>/dev/null | grep -v -E "^(venv|import_fiscalos)$|(^|/)__pycache__/|\.pyc$|^node_modules/" | wc -l)
  echo "$w" >> "$L/wt"
  Mo=$(git -C "$w" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
  du -sm "$w" | awk -v p="$w" -v x="$X" -v mo="$Mo" '{print $1" MB  "p"  (în afara git: "x" fișiere; modificate nesalvate: "mo"; se arhivează)"}'
done
# 3. /tmp
echo "=== 3. /tmp mai vechi de 3 zile (fără socket-uri, fără sesiuni active) ==="
if ! find "$V_TEMP" -xdev -mindepth 1 -maxdepth 1 -type f -user "$(whoami)" -mtime +3 \
     \( -name 'iconta_*.tmp' -o -name 'iconta_*.log' -o -name 'e2e_17_5_*.log' \) -print0 > "$L/inventar"; then
  rm -rf -- "$L"
  echo "REFUZ: inventar temporar incomplet" >&2
  exit 1
fi
temporar() { python3 -I "$HOME/ghid_incoming/protejeaza_tmp.py" --fisier-temporar "$1"; }
while IFS= read -r -d '' t; do
  [[ "$t" != *$'\n'* ]] || continue
  temporar "$t" && ! folosit "$t" || continue
  printf '%s\n' "$t" >> "$L/tmp"
done < "$L/inventar"
N=$( [ -f "$L/tmp" ] && wc -l < "$L/tmp" || echo 0)
MB=$( [ -f "$L/tmp" ] && tr '\n' '\0' < "$L/tmp" | du -smc --files0-from=- 2>/dev/null | tail -1 | cut -f1 || echo 0)
echo "$N intrări în $V_TEMP, $MB MB"
# 4. procese vechi (numai raport)
echo "=== 4. procese mai vechi de 2 zile (numai raport; le oprește Costin) ==="
ps -u "$(whoami)" -o pid=,etimes=,cmd= | awk '$2>172800' | grep -v -E "claude|postgres|uvicorn|sshd|tmux|systemd|sd-pam|dbus|sftp-server|bash$" | cut -c1-140
T1=$( [ -f "$L/wt" ] && xargs -a "$L/wt" du -smc 2>/dev/null | tail -1 | cut -f1 || echo 0)
T2=$( [ -f "$L/arh" ] && xargs -a "$L/arh" du -smc 2>/dev/null | tail -1 | cut -f1 || echo 0)
echo "=== TOTAL (worktree-urile din /tmp pot fi numărate de două ori): worktree $T1 MB + dovezi $T2 MB + /tmp $MB MB ==="
if [ "$MOD" = sterge ]; then
  mkdir -p ~/arhiva; Z=$(date +%Y%m%d)
  [ -f "$L/arh" ] && while read -r d; do
    garda "$d" || continue
    tar -czf ~/arhiva/$(basename "$d")_$Z.tar.gz -C "$(dirname "$d")" "$(basename "$d")" || { echo "tar eșuat, păstrat: $d"; continue; }
    git worktree list --porcelain | awk '/^worktree /{print $2}' | grep "^$d/" | while read -r w; do git worktree remove --force "$w"; done
    garda "$d" && rm -rf -- "$d"
  done < "$L/arh"
  [ -f "$L/wt" ] && while read -r w; do
    git -C "$w" ls-files --others -z 2>/dev/null | grep -z -v -E "^(venv|import_fiscalos)$|(^|/)__pycache__/|\.pyc$|^node_modules/" > "$L/extra"
    if [ -s "$L/extra" ]; then tar -czf ~/arhiva/$(basename "$w")_extra_$Z.tar.gz -C "$w" --null -T "$L/extra" || { echo "tar eșuat, păstrat: $w"; continue; }; fi
    # 26.11.2026: modificările nesalvate ale fișierelor urmărite se păstrează ca patch față de HEAD; dacă nu se pot salva, worktree-ul rămâne
    ST=$(git -C "$w" status --porcelain --untracked-files=no 2>/dev/null) || { echo "starea git ilizibilă, păstrat: $w"; continue; }
    if [ -n "$ST" ]; then
      M=~/arhiva/$(basename "$w")_modificari_$Z.patch
      { git -C "$w" diff --binary HEAD > "$M" && [ -s "$M" ] && echo "HEAD $(git -C "$w" rev-parse HEAD) ramura $(git -C "$w" branch --show-current)" > "${M%.patch}.txt"; } \
        || { echo "salvarea modificărilor a eșuat, păstrat: $w"; continue; }
      echo "modificări nesalvate păstrate: $M"
    fi
    garda "$w" && git worktree remove --force "$w" && { [ ! -e "$w" ] || { garda "$w" && rm -rf -- "$w"; }; }
  done < "$L/wt"
  git worktree prune
  [ -f "$L/tmp" ] && while IFS= read -r t; do temporar "$t" && ! folosit "$t" && rm -f -- "$t"; done < "$L/tmp"
fi
rm -rf "$L"
UZ2=$(df --output=pcent / | tail -1 | tr -dc 0-9)
echo "disc după: ${UZ2}%"
printf "server\tcuratenie_%s\t%s\tdisc %s%% -> %s%%\n" "$MOD" "$(date +%FT%T)" "$UZ" "$UZ2" >> "$J"
echo "jurnalele sistemului (numai Costin, cere parola): sudo journalctl --vacuum-time=7d"
