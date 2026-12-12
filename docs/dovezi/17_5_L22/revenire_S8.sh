#!/bin/sh
# [17.5-L22] REVENIRE.md pe copia de test: iconta_test adusă la S8 (dddb0f7e…), sub lacătul comun, cu 8019 oprit; curățarea strictă a obiectelor
# migrării L2 (revenire_L22.sql: o tranzacție, RESTRICT) numai dacă ele există; identitatea psql + aplicație, inventarul înainte / după, martorii.
# Uz: sh revenire_S8.sh <ieșire nouă>
set -u
OUT="${1:?director de ieșire}"; mkdir -p "$OUT"
W=/home/costin/iconta_lot17_5l2; D=$W/docs/dovezi/17_5_L22
DUMP=/home/costin/snapshot_17_5_S8/iconta_test.dump; SHA=dddb0f7e9c300265b59ee7a4bde5576e0a8eafaac7cb90743c78f5afd8db06cf
cd $W || exit 2
./venv/bin/python scripts/lacat_test.py ia $$ revenire_L22 || exit 90
export LACAT_TEST_PID=$$
./venv/bin/python scripts/verificator_design.py opreste > "$OUT/opreste.out" 2>&1
echo "port8019_ascultatori=$(ss -ltn 'sport = :8019' | tail -n +2 | wc -l)" > "$OUT/coduri.txt"
test "$(sha256sum "$DUMP" | cut -d' ' -f1)" = "$SHA" || { echo "S8 sha diferit" >> "$OUT/coduri.txt"; exit 3; }
grep -q "^BAZA_TEST_DIR=/home/costin/snapshot_17_5_S8$" $HOME/.iconta/test.env || { echo "test.env nu indică S8" >> "$OUT/coduri.txt"; exit 4; }
set -a; . $HOME/.iconta/test.env; set +a
pg_restore -l "$DUMP" > "$OUT/dump-inventar.txt"
id() { psql "$DATABASE_URL" -XAt -v ON_ERROR_STOP=1 -c "select current_database(),current_user,inet_server_addr(),inet_server_port()"; \
  ./venv/bin/python -c "import os,psycopg2; c=psycopg2.connect(os.environ['DATABASE_URL']).cursor(); c.execute('select current_database(),current_user'); print('aplicatie', c.fetchone())"; }
inv() { psql "$DATABASE_URL" -XAt -v ON_ERROR_STOP=1 -c "select table_schema,table_name from information_schema.tables where table_type='BASE TABLE' and table_schema not in ('pg_catalog','information_schema') order by 1,2"; }
id > "$OUT/identitate-inainte.txt" 2>&1; inv > "$OUT/tabele-inainte.tsv"
if [ "$(psql "$DATABASE_URL" -XAtc "select to_regclass('public.operatori') is not null")" = t ]; then
  psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f $D/revenire_L22.sql > "$OUT/curatare.log" 2>&1; echo "curatare rc=$?" >> "$OUT/coduri.txt"
else echo "curatare: schema fără obiectele lotului (nimic de curățat)" >> "$OUT/coduri.txt"; fi
sh scripts/baza_test.sh restaureaza --fara-lucrator > "$OUT/restaurare.log" 2>&1; echo "restaurare rc=$?" >> "$OUT/coduri.txt"
grep -c "error" "$OUT/restaurare.log" | sed 's/^/erori_pg_restore=/' >> "$OUT/coduri.txt"
sh scripts/baza_test.sh verifica > "$OUT/martori.log" 2>&1; echo "verifica rc=$?" >> "$OUT/coduri.txt"
id > "$OUT/identitate-dupa.txt" 2>&1; inv > "$OUT/tabele-dupa.tsv"
psql "$DATABASE_URL" -XAt -c "select count(*) from public.tenants" -c "select count(*) from public.users" -c "select to_regclass('public.operatori'), to_regclass('public.jurnal_actiuni')" -c "select count(*) from public.migrari_rulate where fisier='core/migrare_17_5_l2.py'" > "$OUT/martori-dupa.txt" 2>&1
sha256sum "$DUMP" >> "$OUT/coduri.txt"
