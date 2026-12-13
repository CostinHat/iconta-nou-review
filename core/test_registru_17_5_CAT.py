"""AC374. Inventarul pornește din implementări. Interogările pornesc din registrul livrat."""
import ast
import json
import re
from pathlib import Path

from core import cautare, declaratii_api

RAD = Path(__file__).resolve().parents[1]
# [17.5-K54, AC436 / AC713] cele 18 declarații speciale (decizia lui Costin din 09.12.2026, 09:29) au fereastra comună din grupul
# «Declarații speciale» și se găsesc în căutare; inventarul generatoarelor rămâne integral.
SPECIALE = {
    "d101g", "d106", "d108", "d119", "d120", "d130", "d169", "d169n", "d213",
    "d214", "d393", "d395", "d397", "d399", "d401", "d402", "d403", "d407",
}


def registru():
    return json.loads((RAD / "core/catalog_ecrane.json").read_text())


def test_generatorii_inclusiv_cei_fara_ecran():
    functii = [f for grup in registru() for f in grup.get("functii", [])]
    declaratii = {f["tip"]: f for f in functii if f["fel"] == "declaratie"}
    module = set()
    for path in (RAD / "core").glob("d*.py"):
        if not re.fullmatch(r"d\d+[a-z]*", path.stem):
            continue
        tree = ast.parse(path.read_bytes())
        if any(isinstance(n, ast.FunctionDef) and n.name == "genereaza" for n in tree.body):
            module.add(path.stem)
    assert module == set(declaratii_api.DECLARATII) == set(declaratii)
    assert {k for k, f in declaratii.items() if f["acces"] == "declarații speciale"} == SPECIALE == declaratii_api._DOAR_API
    assert not {k for k, f in declaratii.items() if f["acces"] == "fără ecran"}
    for code, f in declaratii.items():
        assert f["modul"] == "core/" + code + ".py" and f["ruta_api"] == "POST /declaratii/" + code
        assert f["titlu"].startswith(code.upper() + " — ") and code.upper() in f["cuvinte"]
    bilant = {f["tip"] for f in functii if f["fel"] == "bilant"}
    rute = re.findall(r'@app\.get\("/tenants/\{tenant_id\}/(s\d+)-xml"\)', (RAD / "main.py").read_text())
    assert bilant == set(rute) and bilant


def test_cautarea_gaseste_fiecare_declaratie_speciala_cu_intrarea_ei():
    from core import declaratii_speciale
    assert set(declaratii_speciale.SPECIALE) == SPECIALE
    for code in SPECIALE:
        for firma in (None, {"tip_firma": "srl"}):
            rezultate = cautare.cauta(code, firma)
            assert rezultate and rezultate[0].get("tip") == code, (code, firma)
            assert rezultate[0]["fel"] == "declaratie" and rezultate[0]["unde"] == "Declarații › Declarații speciale"
            assert rezultate[0]["titlu"].startswith(code.upper() + " — ")


def test_interogari_pentru_fiecare_intrare():
    def identitate(r):
        return r["fel"], r.get("id") or r.get("cheie") or r.get("tip")
    intrari = []
    for p in registru():
        if "catalog" in p:
            intrari.append(dict(p["catalog"], fel="ecran", id=p["nume"], pasi=p["pasi"]))
        intrari.extend(p.get("functii", []))
    assert len({identitate(f) for f in intrari}) == len(intrari)
    transferate = {f["inlocuieste_card"]: f for f in intrari if f.get("inlocuieste_card")}
    for f in intrari:
        if f.get("acces") == "declarații speciale":
            assert f.get("tip") in SPECIALE
        dest = transferate.get(f.get("cheie"), f) if f["fel"] == "card" else f
        rol = (f.get("roluri") or ["admin_firma"])[0]
        def potrivire(q, firma):
            return next((r for r in cautare.cauta(q, firma, rol) if identitate(r) == identitate(dest)), None)

        # Contextul admis trebuie să existe. Aceeași alegere trimite exact aceiași pași
        # și aceeași cheie din ambele antete, indiferent de interogarea care a găsit-o.
        model = potrivire(f["titlu"], None)
        assert model is not None, (f["titlu"], rol)
        if dest["fel"] == "ecran":
            assert model["pasi"] == dest["pasi"]
        if dest["fel"] == "operatiune":
            assert model["ruta"] == dest["ruta"]
        contexte = [{"tip_firma": tip, "activitate_exceptata_amef": True} for tip in ("srl", "pfa")]
        eligibile = [firma for firma in contexte if potrivire(f["titlu"], firma)]
        assert eligibile, (f["titlu"], rol)
        for q in dict.fromkeys((f["titlu"], *f["cuvinte"])):
            assert q.strip()
            for firma in [None, *eligibile]:
                assert potrivire(q, firma) == model, (q, f["titlu"], firma)


def test_meniurile_implementate_au_destinatie_in_registru():
    import subprocess
    from collections import Counter

    surse = subprocess.check_output(
        ["node", str(RAD / "scripts/inventar_meniuri_catalog.cjs"), str(RAD / "static/js/ecrane")],
        text=True,
    )
    declarate = Counter()
    for grup in registru():
        for intrare in [grup.get("catalog", {}), *grup.get("functii", [])]:
            declarate.update(intrare.get("surse_ui", []))
    cerute = Counter(element["sursa"] for element in json.loads(surse))
    assert cerute
    assert cerute == declarate, {"lipsa": cerute - declarate, "fara_implementare": declarate - cerute}


def test_chitanta_fara_factura_urmeaza_activitatea_firmei():
    def este_oferita(firma):
        return any(r.get("id") == "casa.chitanta" for r in cautare.cauta("Chitanță fără factură", firma))
    assert este_oferita(None)
    assert este_oferita({"tip_firma": "srl", "activitate_exceptata_amef": True})
    assert not este_oferita({"tip_firma": "srl", "activitate_exceptata_amef": False})
    assert not este_oferita({"tip_firma": "srl", "activitate_exceptata_amef": None})


def test_rezultatele_cabinetului_urmeaza_rolul():
    def ecrane(q, rol):
        return {r.get("id") for r in cautare.cauta(q, rol=rol)}
    assert "Capacitate" in ecrane("Capacitate", "admin_firma")
    assert "Capacitate" not in ecrane("Capacitate", "angajat")
    assert "Panou Admin — Anunțuri" in ecrane("Anunțuri", "superadmin")
    assert "Panou Admin — Anunțuri" not in ecrane("Anunțuri", "admin_firma")
    assert not cautare.cauta("D394", rol="client")


def test_nicio_fereastra_sau_actiune_fara_destinatie():
    from scripts.acoperire_actiuni_catalog import confrunta
    surse, asociate, disparute = confrunta()
    lipsa = sorted({r["referinta"] for r in surse if r["referinta"] not in asociate})
    assert not disparute, sorted(disparute)
    assert not lipsa, f"{len(lipsa)} referințe fără destinație. Primele exemple: {lipsa[:8]}"


def test_functiile_ireversibile_deschid_numai_lista_sau_documentul():
    functii, _ = cautare._registru()
    index = {f["fel"] + ":" + (f.get("id") or f.get("cheie") or f["tip"]): f for f in functii}
    for f in functii:
        if f["fel"] != "functie":
            continue
        drepturi = f.get("actiune", "").lower()
        periculos = re.search(r"delete /|/(?:storno|storneaza|depune)(?:$|[/?|])|/trimite[-/]spv", drepturi)
        if periculos or re.search(r"^(storneaz|șterge|depune)|trimite.*spv", f["titlu"], re.I):
            assert f.get("ireversibil") == "da", f["id"]
        destinatie = index[f["tinta"]]
        assert f["deschidere"] == cautare._rezultat(destinatie)
        if f.get("ireversibil") == "da":
            assert destinatie.get("primire_ireversibila") in {"listă", "document"}, f["tinta"]
            assert not any(re.search(r"storno|sterge|depune|trimite|confirm", p.get("click", ""), re.I)
                           for p in destinatie.get("pasi", [])), f["id"]
            assert not any(k in f for k in ("pasi", "ruta", "destinatie")), f["id"]


def test_matricea_cere_fiecare_pereche_ecran_rezolutie(tmp_path):
    from scripts import matrice_text_taiat as matrice
    import itertools
    perechi = set(itertools.product(("Fereastră existentă", "Fereastră nouă"), matrice.REZOLUTII))
    randuri = [matrice.rand_ecran(nume, rezolutie, None) for nume, rezolutie in sorted(perechi)]
    assert matrice.scrie_rezultate(randuri, tmp_path, "registru", 0, perechi) == 0
    assert matrice.scrie_rezultate(randuri[:-1] + randuri[:1], tmp_path, "duplicat", 0, perechi) == 1
