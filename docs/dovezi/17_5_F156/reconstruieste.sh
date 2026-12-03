#!/bin/sh
# Se execută într-o bază locală iconta_test NOUĂ, fără aplicație conectată.
# Argumente: arhiva F155, calea unui fișier de ieșire nou.
set -eu
[ "$#" -eq 2 ]
: "${DATABASE_URL:?Conexiunea către copia privată iconta_test lipsește}"
: "${PYTHONPATH:?Indică rădăcina proiectului Q + delta}"
src="$1"
dest="$2"
[ ! -e "$dest" ]
dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test "$(sha256sum "$src" | cut -d' ' -f1)" = df70d249c22cef139c2ce64cb99ab72f37bc34783396df102b010ace8a39bea5
test "$(psql "$DATABASE_URL" -XAt -c "SELECT current_database()='iconta_test' AND NOT EXISTS (SELECT FROM pg_catalog.pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p','S')) AND NOT EXISTS (SELECT FROM pg_namespace WHERE nspname LIKE 'tenant_%')")" = t
pg_restore --exit-on-error --section=pre-data -d "$DATABASE_URL" "$src"
pg_restore --exit-on-error --section=data -d "$DATABASE_URL" "$src"
psql "$DATABASE_URL" -X -v ON_ERROR_STOP=1 -f "$dir/pregateste_martori.sql"
pg_restore --exit-on-error --section=post-data -d "$DATABASE_URL" "$src"
python "$dir/curata_reziduuri_F155.py"
python "$dir/verifica_martori.py"
tmp=$(mktemp "${dest}.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
pg_dump -Fc -f "$tmp" "$DATABASE_URL"
ln "$tmp" "$dest"
sha256sum "$dest"
