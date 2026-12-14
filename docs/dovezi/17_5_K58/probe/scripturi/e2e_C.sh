#!/bin/bash
# [K58 pct. 5] e2e pe copia MIGRATĂ (BAZA_TEST_ENV=~/.iconta/test_K57_C.env, dump f16f7faf), din indexul candidatului, fiecare modul integral, cu restaurare
set -u
T=/home/costin/dovezi_17_5_K58/e2e_C; mkdir -p $T; exec > $T/rulare.log 2>&1
cd /home/costin/iconta_lot17_5k56 || exit 2
echo "HEAD $(git rev-parse HEAD) index $(git write-tree)"
export LOT_JURNAL=$T/j.log POARTA_JURNALE=$T BAZA_TEST_ENV=$HOME/.iconta/test_K57_C.env
D=$(grep '^BAZA_TEST_DIR=' $BAZA_TEST_ENV | cut -d= -f2)
echo "sursa $D/iconta_test.dump $(sha256sum $D/iconta_test.dump | cut -c1-64)"
[ "$(sha256sum $D/iconta_test.dump | cut -c1-64)" = f16f7faf38c4cefbc049a7d54deba1ce953676843aaf3911cf1b779be6be8ffc ] || { echo "SURSA DIFERITA"; exit 3; }
./venv/bin/python scripts/lacat_test.py ia $$ e2e_C_K58 || { echo "LACAT REFUZAT"; exit 90; }
export LACAT_TEST_PID=$$
for B in e2e_pilot_luna e2e_receptie_17_5_K54 e2e_fundatie_17_5_F8 e2e_receptie_17_5_K56; do
  t0=$(date +%s); sh scripts/rulare_8019.sh --restaureaza $T/$B --arbore --doar=$B.py; rc=$?
  echo "E2E $B rc $rc $(( $(date +%s)-t0 )) s $(tail -1 $T/$B/e2e.out 2>/dev/null | cut -c1-200)"
done
echo "SFARSIT $(date -Iseconds)"
