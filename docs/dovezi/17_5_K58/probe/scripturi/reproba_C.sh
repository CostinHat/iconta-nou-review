#!/bin/sh
# [K58 pct. 5] reproba.py al fișei din worktree-ul candidatului, cu profilul de test încărcat (iconta_test pe snapshotul L22), sub lacătul comun
set -u
cd /home/costin/iconta_lot17_5k56 || exit 2
./venv/bin/python scripts/lacat_test.py ia $$ reproba_K58 || exit 90
export LACAT_TEST_PID=$$
set -a; . /home/costin/.iconta/test.env; set +a
./venv/bin/python "$HOME/ghid_incoming/verificari/reproba.py" "$1"
echo "reproba rc=$?"
