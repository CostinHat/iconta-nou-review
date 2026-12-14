#!/bin/sh
# [17.5-K56, REVENIRE.md: «Dacă snapshotul are migrări istorice fără recipisă, folosește copia calificată a lotului și documentează starea»]
# Snapshotul aprobat (b5e1def9) nu are în registrul copiei patru migrări anterioare lotului (bon_cui_cumparator, securitate_s8,
# sesiuni_revocate, tara_partener); pe copie ele se MARCHEAZĂ (fără DDL, motiv scris), apoi: starea canalului înainte, aplicarea înregistrată
# prin canal, starea după, revenirea la snapshotul aprobat. Nicio recipisă de producție nu se scrie.
# Uz: sh califica_marcata.sh <ieșire nouă>
set -u
OUT="${1:?}"; [ -e "$OUT/coduri.txt" ] && exit 2; mkdir -p "$OUT"
W="$(pwd)"; D="$W/docs/dovezi/17_5_K56/migrare"; E=29cf5e7a8eb363ab6c1e5b79c37dcec4f19e6525; C=$(git rev-parse HEAD)
K() { echo "$*" >> "$OUT/coduri.txt"; }
./venv/bin/python scripts/lacat_test.py ia $$ califica_K56 || exit 90
export LACAT_TEST_PID=$$
./venv/bin/python scripts/verificator_design.py opreste > "$OUT/opreste.out" 2>&1
set -a; . "$HOME/.iconta/test.env"; set +a
export PGHOST=localhost PGPORT="$DB_PORT" PGDATABASE=iconta_test PGUSER=iconta_test_user PGPASSWORD="$DB_PASSWORD" PYTHONPATH="$W"
K "C=$C E=$E"
sh scripts/baza_test.sh restaureaza > "$OUT/restaurare.log" 2>&1; K "restaurare rc=$?"
for f in core/migrare_bon_cui_cumparator.py core/migrare_securitate_s8.py core/migrare_sesiuni_revocate.py core/migrare_tara_partener.py; do
  ./venv/bin/python -m core.migrari_registru marcheaza "$f" "proba K56 pe copie: registrul snapshotului L22 adus la starea producției (migrare anterioară lotului, fără DDL)" >> "$OUT/marcheaza.out" 2>&1
  K "marcheaza $f rc=$?"
done
./venv/bin/python "$D/califica_pauza.py" "$C" "$E" inainte > "$OUT/stare_inainte.json" 2>&1; K "stare_inainte rc=$?"
./venv/bin/python -m core.migrari_registru ruleaza core/migrare_17_5_k56.py > "$OUT/canal_ruleaza.out" 2>&1; K "canal_ruleaza rc=$?"
./venv/bin/python "$D/califica_pauza.py" "$C" "$E" dupa > "$OUT/stare_dupa.json" 2>&1; K "stare_dupa rc=$?"
psql -X -f "$D/revenire_K56.sql" > "$OUT/revenire_sql.log" 2>&1; K "revenire_sql rc=$?"
sh scripts/baza_test.sh restaureaza > "$OUT/restaurare_E.log" 2>&1; K "restaurare_E rc=$?"
K "gata $(date -Iseconds)"
