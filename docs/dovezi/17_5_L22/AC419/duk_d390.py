"""[17.5-L22, AC419] Două XML D390 de test, identice în afara cifrei de control a codului german (DE123456789 vs DE123456788),
validate cu DUK local (fără transmitere). Uz: python duk_d390.py <depozit> <ieșire>"""
import json, sys, hashlib
from pathlib import Path
rad, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path.insert(0, str(rad))
from core import duk
from core.d390 import calcul_d390, build_xml
out.mkdir(parents=True, exist_ok=True)
prof = {"cui": "14399840", "nume": "F3 INTRACOMUNITAR SRL", "adresa": "Str. Test 1", "telefon": "0212345678", "declarant_nume": "POPESCU", "declarant_prenume": "ION", "declarant_functie": "ADMINISTRATOR"}
rez = {"validator": duk.versiune_validator("d390")}
for cod in ("123456789", "123456788"):
    r = calcul_d390(prof, 2026, 11, [], manual=[{"tip": "A", "tara": "DE", "cod": cod, "den": "LIEFERANT TEST GMBH", "baza": 1000}])
    xml = build_xml(r)
    (out / ("D390_DE%s.xml" % cod)).write_text(xml, encoding="utf-8")
    v = duk.valideaza(xml, "d390")
    rez["DE" + cod] = {"sha256_xml": hashlib.sha256(xml.encode()).hexdigest(), "duk": v if isinstance(v, (dict, str, list)) else str(v)}
a, b = (out / "D390_DE123456789.xml").read_text().splitlines(), (out / "D390_DE123456788.xml").read_text().splitlines()
rez["linii_diferite"] = [(x, y) for x, y in zip(a, b) if x != y]
(out / "duk_d390.json").write_text(json.dumps(rez, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
print(json.dumps(rez, ensure_ascii=False, indent=1, default=str)[:3000])
