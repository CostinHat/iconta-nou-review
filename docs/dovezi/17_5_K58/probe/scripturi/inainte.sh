#!/bin/sh
# «inainte» K58 pe E 29cf5e7a: restaurarea nativă a snapshotului aprobat L22 (test.env), 8019 din arborele E, lansatorul oracolului (verificator code)
set -u
cd /home/costin/lant_K58/E || exit 2
O=/home/costin/dovezi_17_5_K58/E
./venv/bin/python scripts/lacat_test.py ia $$ inainte_K58 || exit 90
export LACAT_TEST_PID=$$
./venv/bin/python scripts/verificator_design.py opreste > $O/inainte_opreste.out 2>&1
sh scripts/baza_test.sh restaureaza > $O/inainte_restaurare.out 2>&1; echo "restaurare rc=$?" >> $O/inainte_coduri.txt
./venv/bin/python scripts/verificator_design.py porneste > $O/inainte_porneste.out 2>&1; echo "porneste rc=$?" >> $O/inainte_coduri.txt
D=docs/dovezi/17_5_K58
./venv/bin/python scripts/lanseaza_verificator.py --lot 17.5-K58 --parcurs $D/parcurs_17_5_K58.py --parcurgere inainte --verificator code \
  --pasi-txt $D/pasi.txt --pasi-json $D/pasi.json --csv $D/jurnal_verificare.csv > $O/inainte_lansator.out 2>&1; echo "lansator rc=$?" >> $O/inainte_coduri.txt
./venv/bin/python scripts/verificator_design.py opreste >> $O/inainte_opreste.out 2>&1
echo "gata $(date -Iseconds)" >> $O/inainte_coduri.txt
