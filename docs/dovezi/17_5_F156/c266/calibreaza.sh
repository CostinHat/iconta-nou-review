#!/bin/sh
# C266 · F156 — calibrarea producătorului pe cazuri bune (arborele E neschimbat) și greșite (mutanți ai lui E), pe serverul privat 8029.
# Uz: sh calibreaza.sh <worktree E curat> <director ieșire nou>
# Mutanții (fiecare trebuie să dea abaterea măsurată, nu lipsa măsurării):
#   M1 setari.js       eticheta acțiunii principale din Setări › Notificări «Salvează» -> «Salvare»     (L2_03: text A10 PICĂ)
#   M2 asistent.js     cardul «Pachete lunare» al asistentei deschide fereastra «Termene»            (traseu catalog_asistent_pachete_lunare: efect PICĂ)
#                      [calibrarea 5 viza cabinet.js, pe care asistenta nu-l folosește: mutantul n-avea efect pe traseu]
#   M3 FUNCTIONALITATI ajutorul F287 «care nu a venit prin SPV» -> «care nu a sosit prin SPV»          (L2_82: ajutor F287 §3 PICĂ)
#   M4 firme.js        «+ Notă nouă» mută registrul jurnal cu o lună înapoi înainte de deschidere      (nota nouă: perioada la «←» PICĂ)
set -eu
E_WT=$(cd "$1" && pwd)
OUT=$2
AICI=$(cd "$(dirname "$0")" && pwd)
PY=$HOME/iconta_nou/venv/bin/python
GHID=$HOME/ghid_incoming
E=$(git -C "$E_WT" rev-parse HEAD)
# [faza E v1] + selectorii «.fereastra …» (control fiscal, emitere), «Descarcă PDF» (balanța), alegerea fișierului și cardul cu date simulate (banca)
POZ="--pozitie L2_03 --pozitie L2_16 --pozitie L2_81 --pozitie L2_82 --pozitie catalog_contabil_registru_jurnal_nota_noua_f1 --pozitie catalog_asistent_activitate --pozitie catalog_asistent_balanta_de_verificare_f1 --pozitie catalog_asistent_banca_f1 --pozitie catalog_asistent_control_fiscal --pozitie catalog_asistent_emite_factura_f1"
mkdir -p "$OUT"
judeca() {   # $1 director observații, $2 faza, $3 commit, $4 rulare
    "$PY" "$GHID/verifica_referinte_17_5_F154.py" "$E_WT" --faza "$2" --commit "$3" --rulare "$4" --observatii "$1/index.jsonl" > "$1/verdicte.tsv" || true
    grep -E "^(L2_03|L2_16|L2_81|L2_82|catalog_contabil_registru_jurnal_nota_noua_f1|catalog_asistent_activitate|catalog_asistent_balanta_de_verificare_f1|catalog_asistent_banca_f1|catalog_asistent_control_fiscal|catalog_asistent_emite_factura_f1)\|" "$1/verdicte.tsv" > "$1/verdicte_calibrare.tsv" || true
}
# --- cazuri bune: E neschimbat
"$PY" "$AICI/server_privat.py" restaureaza | tee "$OUT/restaurare_bun.log"
"$PY" "$AICI/server_privat.py" porneste "$E_WT" "$E"
"$PY" "$AICI/producator_c266.py" --repo "$E_WT" --url http://127.0.0.1:8029 --faza E --commit "$E" --rulare calibrare_bun --iesire "$OUT/bun" $POZ > "$OUT/bun.log" 2>&1 || true
"$PY" "$AICI/server_privat.py" opreste
judeca "$OUT/bun" E "$E" calibrare_bun
# --- cazuri greșite: arborele mutant al lui E
MUT="$OUT/arbore_mutant"
mkdir -p "$MUT"
git -C "$E_WT" archive "$E" | tar -x -C "$MUT"
ln -s "$HOME/iconta_nou/venv" "$MUT/venv"
ln -s "$HOME/iconta_nou/import_fiscalos" "$MUT/import_fiscalos"
sed -i 's|id="not-salveaza-canal" data-actiune-principala>Salvează</button>|id="not-salveaza-canal" data-actiune-principala>Salvare</button>|' "$MUT/static/js/ecrane/setari.js"
sed -i 's|deschide: (nav) => nav.deschide("Pachete lunare", (corp) => randeazaPachete(corp, nav)) },|deschide: (nav) => nav.deschide("Termene", (corp) => randeazaTermene(corp, nav)) },|' "$MUT/static/js/ecrane/asistent.js"
sed -i 's|care nu a venit prin SPV|care nu a sosit prin SPV|g' "$MUT/FUNCTIONALITATI.csv"
sed -i 's|    corp.querySelector("#j-nota-noua").addEventListener("click", async () => {|    corp.querySelector("#j-nota-noua").addEventListener("click", async () => { luna--; if (luna < 1) { luna = 12; an--; } deseneaza();|' "$MUT/static/js/ecrane/firme.js"
( cd "$MUT" && git -C "$E_WT" diff --no-index --stat -- /dev/null /dev/null >/dev/null 2>&1 || true )
for f in static/js/ecrane/setari.js static/js/ecrane/asistent.js FUNCTIONALITATI.csv static/js/ecrane/firme.js; do
    git -C "$E_WT" show "$E:$f" > "$OUT/orig.tmp"
    diff "$OUT/orig.tmp" "$MUT/$f" >> "$OUT/mutanti.diff" || true
done
rm -f "$OUT/orig.tmp"
test "$(grep -c '^>' "$OUT/mutanti.diff")" -ge 5 || { echo "mutanții nu s-au aplicat"; exit 1; }
"$PY" "$AICI/server_privat.py" restaureaza | tee "$OUT/restaurare_mutant.log"
"$PY" "$AICI/server_privat.py" porneste-dir "$MUT" mutant
"$PY" "$AICI/producator_c266.py" --repo "$E_WT" --url http://127.0.0.1:8029 --faza C --commit 0000000000000000000000000000000000000000 --rulare calibrare_mutant --iesire "$OUT/mutant" $POZ > "$OUT/mutant.log" 2>&1 || true
"$PY" "$AICI/server_privat.py" opreste
judeca "$OUT/mutant" C 0000000000000000000000000000000000000000 calibrare_mutant
rm -rf "$MUT"
echo "calibrare gata: $OUT/bun/verdicte_calibrare.tsv $OUT/mutant/verdicte_calibrare.tsv"
