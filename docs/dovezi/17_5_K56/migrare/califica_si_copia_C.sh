#!/bin/sh
# [17.5-K56, comanda pct. 2 și 7] Pe copia curată a snapshotului aprobat: starea canalului înainte, aplicarea înregistrată prin canalul
# aplicației (python -m core.migrari_registru ruleaza, fără --productie: numai baza de test), starea după, martorii, apoi copia C
# (pg_dump -Fc într-un director nou, niciodată în directorul snapshotului aprobat). La sfârșit iconta_test revine la snapshotul aprobat
# (revenire_K56.sql + restaurarea nativă), pentru măsurarea pe E.
# Uz: sh califica_si_copia_C.sh <ieșire nouă> <director copie C nou>
set -u
OUT="${1:?}"; CDIR="${2:?}"; [ -e "$OUT/coduri.txt" ] && exit 2; [ -e "$CDIR/iconta_test.dump" ] && exit 2
mkdir -p "$OUT" "$CDIR"
W="$(pwd)"; D="$W/docs/dovezi/17_5_K56/migrare"; FISA="$HOME/ghid_incoming"; E=29cf5e7a8eb363ab6c1e5b79c37dcec4f19e6525; C=$(git rev-parse HEAD)
K() { echo "$*" >> "$OUT/coduri.txt"; }
./venv/bin/python scripts/lacat_test.py ia $$ califica_K56 || exit 90
export LACAT_TEST_PID=$$
./venv/bin/python scripts/verificator_design.py opreste > "$OUT/opreste.out" 2>&1
set -a; . "$HOME/.iconta/test.env"; set +a
export PGHOST=localhost PGPORT="$DB_PORT" PGDATABASE=iconta_test PGUSER=iconta_test_user PGPASSWORD="$DB_PASSWORD" PYTHONPATH="$W"
K "C=$C E=$E modul=$(sha256sum core/migrare_17_5_k56.py | cut -d' ' -f1)"
sh scripts/baza_test.sh restaureaza > "$OUT/restaurare.log" 2>&1; K "restaurare rc=$?"
./venv/bin/python "$D/califica_pauza.py" "$C" "$E" inainte > "$OUT/stare_inainte.json" 2>&1; K "stare_inainte rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/inainte.json" 2> "$OUT/martori.err"; K "martori_inainte rc=$?"
./venv/bin/python -m core.migrari_registru ruleaza core/migrare_17_5_k56.py > "$OUT/canal_ruleaza.out" 2>&1; K "canal_ruleaza rc=$?"
./venv/bin/python "$D/califica_pauza.py" "$C" "$E" dupa > "$OUT/stare_dupa.json" 2>&1; K "stare_dupa rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/prima.json" 2>> "$OUT/martori.err"; K "martori_dupa rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" compara-prima "$OUT/inainte.json" "$OUT/prima.json" > "$OUT/compara_prima.txt" 2>&1; K "compara_prima rc=$?"
psql -XAt -F'|' -f "$D/martori_extra.sql" > "$OUT/extra_C.txt" 2>&1; K "martori_extra rc=$?"
psql -XAt -c "select fisier, amprenta, fel, commit from public.migrari_rulate where fisier='core/migrare_17_5_k56.py'" > "$OUT/registru.txt" 2>&1
pg_dump -Fc -f "$CDIR/iconta_test.dump" iconta_test 2> "$OUT/dump.err"; K "pg_dump_C rc=$?"
K "copia_C=$CDIR/iconta_test.dump $(stat -c %s "$CDIR/iconta_test.dump") octeți sha256=$(sha256sum "$CDIR/iconta_test.dump" | cut -d' ' -f1)"
# înapoi la snapshotul aprobat (măsurarea pe E)
psql -X -f "$D/revenire_K56.sql" > "$OUT/revenire_sql.log" 2>&1; K "revenire_sql rc=$?"
sh scripts/baza_test.sh restaureaza > "$OUT/restaurare_E.log" 2>&1; K "restaurare_E rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/dupa_revenire.json" 2>> "$OUT/martori.err"; K "martori_revenire rc=$?"
cmp "$OUT/inainte.json" "$OUT/dupa_revenire.json" > /dev/null 2>&1; K "cmp_inainte_revenire rc=$?"
./venv/bin/python "$D/califica_pauza.py" "$C" "$E" dupa_revenire > "$OUT/stare_dupa_revenire.json" 2>&1; K "stare_dupa_revenire rc=$?"
K "gata $(date -Iseconds)"
