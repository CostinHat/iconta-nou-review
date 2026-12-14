#!/bin/sh
# [17.5-K56, comanda pct. 2; REVENIRE.md pct. 1–4] Cele patru probe ale migrării pe COPIA DE TEST iconta_test, sub lacătul comun (8019 oprit):
#   1. martorii copiei E restaurate din snapshotul aprobat + dumpul de dinaintea operației (pg_dump -Fc, destinație distinctă de snapshot);
#   recepția SQL (receptie_sql_rollback.py, tranzacție anulată); 2. aplicarea și reaplicarea modulului prin canalul copiei (verifica_copia.py);
#   3. concurența (probe_schema.py: istoric cert/ambiguu, a doua aplicare, rollback, două curse); 4. revenirea: obiectele K56 scoase
#   (revenire_K56.sql), dumpul de dinaintea operației restaurat cu unealta nativă (baza_test.sh), martorii recitiți și comparați.
# Uz (din rădăcina worktree-ului lotului): sh docs/dovezi/17_5_K56/migrare/probe_copie.sh <ieșire nouă>
set -u
OUT="${1:?director de ieșire nou}"; [ -e "$OUT/coduri.txt" ] && { echo "ieșirea există deja"; exit 2; }
mkdir -p "$OUT/dump"
W="$(pwd)"; D="$W/docs/dovezi/17_5_K56/migrare"; FISA="$HOME/ghid_incoming"
SNAP="$HOME/snapshot_17_5_L22/iconta_test.dump"; SNAP_APROBAT="$HOME/ghid_incoming/snapshot_17_5_L22/iconta_test.dump"
SHA=b5e1def9876c2cfe32e27163166418a95f821e84a6f50ff5e0f78fa1c41b270e
C() { echo "$*" >> "$OUT/coduri.txt"; }
opreste() { C "OPRIT: $*"; exit 3; }
./venv/bin/python scripts/lacat_test.py ia $$ probe_copie_K56 || exit 90
export LACAT_TEST_PID=$$
./venv/bin/python scripts/verificator_design.py opreste > "$OUT/opreste.out" 2>&1
C "port8019_ascultatori=$(ss -ltn 'sport = :8019' | tail -n +2 | wc -l)"
test "$(sha256sum "$SNAP" | cut -d' ' -f1)" = "$SHA" || opreste "snapshot diferit"
grep -q "^BAZA_TEST_DIR=$HOME/snapshot_17_5_L22$" "$HOME/.iconta/test.env" || opreste "test.env nu indică snapshotul L22"
set -a; . "$HOME/.iconta/test.env"; set +a
export PGHOST=localhost PGPORT="$DB_PORT" PGDATABASE=iconta_test PGUSER=iconta_test_user PGPASSWORD="$DB_PASSWORD" PYTHONPATH="$W"
C "sursa_snapshot=$SNAP_APROBAT (citire) copie=$SNAP sha256=$SHA inode_aprobat=$(stat -L -c %i "$SNAP_APROBAT") inode_copie=$(stat -L -c %i "$SNAP")"
C "modul=$(sha256sum core/migrare_17_5_k56.py | cut -d' ' -f1) sablon=$(sha256sum tenant_template.sql | cut -d' ' -f1) head=$(git rev-parse HEAD)"
# 1. copia E din snapshot, martorii, dumpul de dinaintea operației
sh scripts/baza_test.sh restaureaza > "$OUT/restaurare_E.log" 2>&1; C "restaurare_E rc=$?"
psql -XAt -F'|' -f "$D/martori_extra.sql" > "$OUT/extra_inainte.txt" 2>&1; C "martori_extra_inainte rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/inainte.json" 2> "$OUT/inainte.err"; C "martori_inainte rc=$?"
pg_dump -Fc -f "$OUT/dump/iconta_test.dump" iconta_test 2> "$OUT/dump.err"; C "pg_dump rc=$?"
for p in "$SNAP" "$SNAP_APROBAT"; do
  [ "$(realpath "$OUT/dump/iconta_test.dump")" = "$(realpath "$p")" ] && opreste "destinația dumpului e snapshotul"
  [ "$(stat -c %i "$OUT/dump/iconta_test.dump")" = "$(stat -L -c %i "$p")" ] && opreste "destinația dumpului are inode-ul snapshotului"
done
C "dump_inainte=$(stat -c %s "$OUT/dump/iconta_test.dump") octeți sha256=$(sha256sum "$OUT/dump/iconta_test.dump" | cut -d' ' -f1)"
./venv/bin/python "$FISA/migrare/receptie_sql_rollback.py" --firma tenant_9049 > "$OUT/receptie_sql.txt" 2>&1; C "receptie_sql_rollback rc=$?"
# 2. aplicarea și reaplicarea prin canalul copiei
./venv/bin/python "$FISA/migrare/verifica_copia.py" aplica > "$OUT/aplica_1.txt" 2>&1; R1=$?; C "aplica_1 rc=$R1"
[ $R1 = 0 ] || opreste "prima aplicare"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/prima.json" 2>> "$OUT/inainte.err"; C "martori_prima rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" aplica > "$OUT/aplica_2.txt" 2>&1; C "aplica_2 rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/a_doua.json" 2>> "$OUT/inainte.err"; C "martori_a_doua rc=$?"
cmp "$OUT/prima.json" "$OUT/a_doua.json" > "$OUT/cmp_prima_a_doua.txt" 2>&1; C "cmp_prima_a_doua rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" compara-prima "$OUT/inainte.json" "$OUT/prima.json" > "$OUT/compara_prima.txt" 2>&1; C "compara_prima rc=$?"
psql -XAt -F'|' -f "$D/martori_extra.sql" > "$OUT/extra_migrat.txt" 2>&1; C "martori_extra_migrat rc=$?"
# 3. concurența (schemă efemeră din șablon) — nu înlocuiește cele două apeluri de mai sus
./venv/bin/python "$FISA/migrare/probe_schema.py" --template tenant_template.sql > "$OUT/probe_schema.txt" 2>&1; C "probe_schema rc=$?"
# 4. revenirea: obiectele K56 scoase, dumpul de dinaintea operației restaurat cu unealta nativă, martorii recitiți
./venv/bin/python scripts/verificator_design.py opreste >> "$OUT/opreste.out" 2>&1
psql -X -f "$D/revenire_K56.sql" > "$OUT/revenire_sql.log" 2>&1; C "revenire_sql rc=$?"
sed "s#^BAZA_TEST_DIR=.*#BAZA_TEST_DIR=$OUT/dump#" "$HOME/.iconta/test.env" > "$OUT/test_revenire.env"; chmod 600 "$OUT/test_revenire.env"
BAZA_TEST_ENV="$OUT/test_revenire.env" sh scripts/baza_test.sh restaureaza > "$OUT/restaurare_revenire.log" 2>&1; C "restaurare_revenire rc=$?"
rm -f "$OUT/test_revenire.env"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/dupa_revenire.json" 2>> "$OUT/inainte.err"; C "martori_dupa_revenire rc=$?"
cmp "$OUT/inainte.json" "$OUT/dupa_revenire.json" > "$OUT/cmp_inainte_revenire.txt" 2>&1; C "cmp_inainte_dupa_revenire rc=$?"
psql -XAt -F'|' -f "$D/martori_extra.sql" > "$OUT/extra_dupa_revenire.txt" 2>&1; C "martori_extra_dupa_revenire rc=$?"
diff "$OUT/extra_inainte.txt" "$OUT/extra_dupa_revenire.txt" > "$OUT/diff_extra_revenire.txt" 2>&1; C "diff_extra_inainte_revenire rc=$?"
sha256sum "$SNAP" "$OUT/dump/iconta_test.dump" "$OUT"/*.json >> "$OUT/coduri.txt"
C "gata $(date -Iseconds)"
