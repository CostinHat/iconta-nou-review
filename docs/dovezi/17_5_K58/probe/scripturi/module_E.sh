#!/bin/sh
# [K58 pct. 5] cele trei module istorice din module_pytest.txt pe E 29cf5e7a, cu transportul extern blocat (offline/sitecustomize.py), sub lacăt
set -u
cd /home/costin/lant_K58/E || exit 2
O=/home/costin/dovezi_17_5_K58/module_E; mkdir -p $O
./venv/bin/python scripts/lacat_test.py ia $$ module_E_K58 || exit 90
export LACAT_TEST_PID=$$
set -a; . /home/costin/.iconta/test.env; set +a
unset ICONTA_ANAF_SIMULAT PYTEST_ADDOPTS
export PYTHONPATH="$HOME/ghid_incoming/verificari/offline:$PWD" OFFLINE_LOG=$O/transport.log
./venv/bin/python -m pytest -q --tb=line core/test_lot13_ops_mf_factura.py core/test_poarta_inchidere.py core/test_scrieri_pana_in_declaratie.py --junitxml $O/E.xml > $O/E.log 2>&1
echo "pytest_E rc=$?" | tee -a $O/coduri.txt
