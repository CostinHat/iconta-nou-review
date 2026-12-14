#!/bin/sh
# [17.5-K57, comanda pct. 2, REVENIRE.md] Calificarea pauzei 75 pe o restaurare privată din E (snapshot_17_5_L22, b5e1def9),
# cu revizia de lucru T = HEAD (codul C364, modulul K56 și declarația K57). Pași: identitatea copiei, martorii înainte, starea înainte de
# marcare (cele 4 rânduri istorice lipsă comparate cu K56), marcarea celor 4 (motiv individual), «inainte» (asteapta_migrare),
# «ruleaza» prin canal, «dupa» (pregatit, T integral), revenirea (revenire_K56.sql, apoi restaurarea nativă), martorii după.
# Uz: sh califica_K57.sh <ieșire nouă>
set -u
OUT="${1:?}"; [ -e "$OUT/coduri.txt" ] && exit 2; mkdir -p "$OUT"
FISA=/home/costin/ghid_incoming
W="$(pwd)"; E=29cf5e7a8eb363ab6c1e5b79c37dcec4f19e6525; C_TEST=$(git rev-parse --verify 'HEAD^{commit}')
RESTORE_SHA=b5e1def9876c2cfe32e27163166418a95f821e84a6f50ff5e0f78fa1c41b270e
export BAZA_TEST_ENV=/home/costin/.iconta/test_K57_califica.env
K() { echo "$*" >> "$OUT/coduri.txt"; }
./venv/bin/python scripts/lacat_test.py ia $$ califica_K57 || exit 90
export LACAT_TEST_PID=$$
./venv/bin/python scripts/verificator_design.py opreste > "$OUT/opreste.out" 2>&1
set -a; . "$BAZA_TEST_ENV"; set +a
case "$DB_HOST" in localhost|127.0.0.1|::1) ;; *) K "profil: host nelocal"; exit 2 ;; esac
[ "$DB_NAME" = iconta_test ] && [ "$DB_USER" = iconta_test_user ] && [ "$ICONTA_MEDIU" = test ] || { K "profil: identitate"; exit 2; }
export PGHOST="$DB_HOST" PGPORT="$DB_PORT" PGDATABASE="$DB_NAME" PGUSER="$DB_USER" PGPASSWORD="$DB_PASSWORD" PYTHONPATH="$W:$FISA/migrare"
K "C_TEST=$C_TEST E=$E profil=$BAZA_TEST_ENV dir=$BAZA_TEST_DIR"
[ "$(sha256sum "$BAZA_TEST_DIR/iconta_test.dump" | cut -d' ' -f1)" = "$RESTORE_SHA" ]; K "sha_sursa rc=$?"
IDENT=$(psql -XAt -v ON_ERROR_STOP=1 -c "select current_database() = 'iconta_test' and current_user = 'iconta_test_user' and host(inet_server_addr()) in ('127.0.0.1','::1') and current_setting('server_version_num')::int / 10000 = 16")
K "identitate_psql=$IDENT"; [ "$IDENT" = t ] || exit 3
./venv/bin/python -c "import core.db as d; c=d.get_conn(); q=c.cursor(); q.execute(\"select current_database(),current_user,host(inet_server_addr()),current_setting('server_version_num')\"); print(q.fetchone())" > "$OUT/identitate_aplicatie.txt" 2>&1; K "identitate_aplicatie rc=$?"
sh scripts/baza_test.sh restaureaza > "$OUT/restaurare.log" 2>&1; K "restaurare rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/martori_inainte.json" 2> "$OUT/martori_inainte.err"; K "martori_inainte rc=$?"
./venv/bin/python "$FISA/migrare/verifica_stare.py" inainte "$C_TEST" > "$OUT/stare_bruta.json" 2>&1; K "stare_bruta (asteptat refuz, 5 lipsuri) rc=$?"
for f in core/migrare_bon_cui_cumparator.py core/migrare_securitate_s8.py core/migrare_sesiuni_revocate.py core/migrare_tara_partener.py; do
  ./venv/bin/python -m core.migrari_registru marcheaza "$f" "proba K57 pe copie: rândul istoric $(basename $f) lipsă din registrul snapshotului L22 (C364), efectul prezent în schemă; marcat numai pe copie" >> "$OUT/marcheaza.out" 2>&1
  K "marcheaza $f rc=$?"
done
./venv/bin/python "$FISA/migrare/verifica_stare.py" inainte "$C_TEST" > "$OUT/inainte-plan.json" 2>&1; K "inainte rc=$?"
./venv/bin/python -m core.migrari_registru ruleaza core/migrare_17_5_k56.py > "$OUT/canal.log" 2>&1; K "canal_ruleaza rc=$?"
./venv/bin/python "$FISA/migrare/verifica_stare.py" dupa "$C_TEST" > "$OUT/dupa-plan.json" 2>&1; K "dupa rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/martori_migrat.json" 2> "$OUT/martori_migrat.err"; K "martori_migrat rc=$?"
psql -X -v ON_ERROR_STOP=1 -f "$FISA/migrare/revenire_K56.sql" > "$OUT/revenire_sql.log" 2>&1; K "revenire_sql rc=$?"
[ "$(sha256sum "$BAZA_TEST_DIR/iconta_test.dump" | cut -d' ' -f1)" = "$RESTORE_SHA" ]; K "sha_revenire rc=$?"
sh scripts/baza_test.sh restaureaza > "$OUT/restaurare_revenire.log" 2>&1; K "restaurare_revenire rc=$?"
./venv/bin/python "$FISA/migrare/verifica_copia.py" martori > "$OUT/martori_revenire.json" 2> "$OUT/martori_revenire.err"; K "martori_revenire rc=$?"
cmp "$OUT/martori_inainte.json" "$OUT/martori_revenire.json" > "$OUT/cmp_martori.txt" 2>&1; K "cmp_martori rc=$?"
K "gata $(date -Iseconds)"
