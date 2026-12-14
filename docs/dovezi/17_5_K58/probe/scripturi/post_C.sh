#!/bin/bash
# [K58 pct. 4–5] revenirea copiei de test la E (revenire_K56.sql, apoi restaurarea nativă a L22), D301 serial pe E și pe C (DUK), REAL b.101–b.106 pe E
set -u
O=/home/costin/dovezi_17_5_K58/post_C; mkdir -p $O; exec > $O/rulare.log 2>&1
FISA=/home/costin/ghid_incoming; RESTORE_SHA=b5e1def9876c2cfe32e27163166418a95f821e84a6f50ff5e0f78fa1c41b270e
cd /home/costin/iconta_lot17_5k56 || exit 2
./venv/bin/python scripts/lacat_test.py ia $$ post_C_K58 || { echo "LACAT REFUZAT"; exit 90; }
export LACAT_TEST_PID=$$
export BAZA_TEST_ENV=/home/costin/.iconta/test.env
./venv/bin/python scripts/verificator_design.py opreste > $O/opreste.out 2>&1
set -a; . "$BAZA_TEST_ENV"; set +a
case "$DB_HOST" in localhost|127.0.0.1|::1) ;; *) echo "host nelocal"; exit 2 ;; esac
[ "$DB_NAME" = iconta_test ] && [ "$DB_USER" = iconta_test_user ] || exit 2
export PGHOST="$DB_HOST" PGPORT="$DB_PORT" PGDATABASE="$DB_NAME" PGUSER="$DB_USER" PGPASSWORD="$DB_PASSWORD"
[ "$(sha256sum "$BAZA_TEST_DIR/iconta_test.dump" | cut -d' ' -f1)" = "$RESTORE_SHA" ]; echo "sha_sursa rc=$?"
IDENT=$(psql -XAt -v ON_ERROR_STOP=1 -c "select current_database() = 'iconta_test' and current_user = 'iconta_test_user' and host(inet_server_addr()) in ('127.0.0.1','::1') and current_setting('server_version_num')::int / 10000 = 16")
echo "identitate_psql=$IDENT"; [ "$IDENT" = t ] || exit 3
psql -X -v ON_ERROR_STOP=1 -f "$FISA/migrare/revenire_K56.sql" > $O/revenire_sql.log 2>&1; echo "revenire_sql rc=$?"
sh scripts/baza_test.sh restaureaza > $O/restaurare.log 2>&1; echo "restaurare rc=$? erori=$(grep -ci 'error' $O/restaurare.log)"
PYTHONPATH="$PWD:$FISA/migrare" ./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > $O/martori_revenire.json 2> $O/martori_revenire.err; echo "martori rc=$?"
cmp /home/costin/dovezi_17_5_K58/migrare/califica_K58/martori_inainte.json $O/martori_revenire.json; echo "cmp_martori_E rc=$?"
for X in E:/home/costin/lant_K58/E C:/home/costin/iconta_lot17_5k56; do
  n=${X%%:*}; d=${X#*:}
  ( cd $d && t0=$(date +%s) && ./venv/bin/python -m pytest -q core/test_d301_zero_ruptura.py --junitxml=$O/D301_$n.xml > $O/D301_$n.log 2>&1; echo "D301_$n rc=$? $(( $(date +%s)-t0 )) s $(tail -1 $O/D301_$n.log)" )
done
cd /home/costin/lant_K58/E
t0=$(date +%s); sh scripts/rulare_8019.sh --restaureaza $O/REAL_E --arbore --doar=e2e_receptie_17_5_K56.py; echo "REAL_E rc=$? $(( $(date +%s)-t0 )) s $(tail -1 $O/REAL_E/e2e.out | cut -c1-200)"
echo "SFARSIT $(date -Iseconds)"
