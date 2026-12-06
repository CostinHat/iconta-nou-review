"""AC374. Inventariază și confruntă controalele și deschiderile de ferestre cu registrul."""
import csv
import json
import subprocess
import sys
from pathlib import Path

RAD = Path(__file__).resolve().parents[1]


def confrunta():
    surse = json.loads(subprocess.check_output([
        "node", str(RAD / "scripts/inventar_actiuni_catalog.cjs"), str(RAD / "static/js/ecrane"),
    ]))
    registru = json.loads((RAD / "core/catalog_ecrane.json").read_bytes())
    asociate = {}
    for grup in registru:
        intrari = [grup["catalog"]] if "catalog" in grup else []
        for f in [*intrari, *grup.get("functii", [])]:
            for loc in f.get("surse_actiuni", []):
                asociate.setdefault(loc, []).append(f["titlu"])
    gasite = {r["referinta"] for r in surse}
    return surse, asociate, set(asociate) - gasite


def main():
    surse, legaturi, disparute = confrunta()
    iesire = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    iesire.writerow(("fișier", "linie", "funcție JS", "fel", "țintă", "etichetă", "drept", "destinații în registru", "verdict"))
    for r in surse:
        titluri = sorted(set(legaturi.get(r["referinta"], [])))
        iesire.writerow(("static/js/ecrane/" + r["fisier"], r["linie"], r["functie"], r["fel"], r["tinta"],
                         r["eticheta"], r["drept"], " | ".join(titluri), "asociat" if titluri else "de verificat"))
    for ref in sorted(disparute):
        print("Referință fără implementare:", ref, file=sys.stderr)
    return int(bool(disparute) or any(r["referinta"] not in legaturi for r in surse))


if __name__ == "__main__":
    raise SystemExit(main())
