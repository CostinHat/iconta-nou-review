"""Poarta Pilot F15. Execută traseele pe aplicația porții și păstrează cohorta acelei rulări."""
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit
import re

CATALOG = "catalog_nivel2_17_5_F15.json"
DRIVER = "parcurge_catalog_17_5_F15.py"
SOURCES = {
    'catalog_nivel2_17_5_F15.json': '31592574bdb9e9a7bf5994f857fe01b688abccb3010aad0f9e66a0a95c2926d1',
    'parcurge_catalog_17_5_F15.py': '2935a0f53296755399db90085fd94fd11e80c2e9508288a722afed5e8c1612f0',
    'verifica_pilot_final_17_5_F15.py': '51fac315f7cbd382253d8b84ae30ae545bd07890fefb7da7e6cde61e41a9e4ce',
    'analiza_i_17_5_F15.py': '79ad0f65dd852a0cfed9bf1e39cc093461d1f1c5667402ed480c7e3fd5165647',
    'calibrare_i_17_5_F15.json': 'f66647875398add1c40c452deebc021bcd4bc47f06aa5a29cac4a25c1cb4a21b',
    'numara_clase_17_5_F15.py': '64b71c591b295ca44a96ef34443136f734ff64208e5032c300114b87effc7684',
}
ANCHORS = (
    ("k.1", "catalog_superadmin_panou_admin_notificari"),
    ("k.2", "catalog_superadmin_panou_admin_analytics"),
    ("k.3", "catalog_client_portal_documente"),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verifica_incercari(rec):
    n = rec.get("incercari")
    istoric = rec.get("istoric_incercari")
    if type(n) is not int or n not in (1, 2) or not isinstance(istoric, list) or len(istoric) != n:
        raise ValueError("Inventar încercări invalid")
    for nr, item in enumerate(istoric, 1):
        if type(item.get("numar")) is not int or item["numar"] != nr or not isinstance(item.get("motiv"), str):
            raise ValueError("Încercare fără identitate")
        if type(item.get("durata_s")) not in (int, float) or not 0 <= item["durata_s"] < float("inf"):
            raise ValueError("Durată de încercare invalidă")
    if n == 2 and (istoric[0]["rezultat"] != "TIMEOUT" or not istoric[0]["motiv"]):
        raise ValueError("Reluare fără timeout demonstrat")
    if istoric[-1]["rezultat"] != rec["stare"] or istoric[-1]["motiv"]:
        raise ValueError("Ultima încercare nu confirmă poziția")


def check_state(rule,rec):
    def need(ok,why):
        if not ok: raise ValueError(rec['traseu']+': '+why)
    ev=rec['martor'];kind=rule['tip'];state=rec['stare'];dom=rec['dom']
    need(ev['tip']==kind and dom['body'],'Stare lipsă')
    checks=rule['conditii']
    need([v[0] for v in ev['controale']]==[c['selector'] for c in checks],'Martor incomplet')
    for (_,value),c in zip(ev['controale'],checks):
        need(c['text'].casefold() in value.casefold(),'Altă stare')
    if rec['rol']=='asistent':
        u=ev['user']
        need(u['id']==71508 and u['rol']=='angajat' and type(u['poate_valida']) is bool and 'firme' in ev['carduri'],'Alt rol')
    if kind=='card_absent':
        if rule.get('drept') and u['poate_valida']:
            need(rule['card'] in ev['carduri'] and ev['validare_deschisa'] and state=='IDENTITATE CONFIRMATĂ','Validare neexercitată')
        else:
            need(rule['card'] not in ev['carduri'] and state=='NEAPLICABIL ROLULUI','Card ori drept incompatibil')
    elif kind in ('firma_neatribuita','lista','fara_adaugare','fara_migrare'):
        shown={re.search(r'CUI\s+(\d+)',v)[1] for v in ev['firme']}
        need(shown and shown==set(ev['atribuiri_sql']),'Lista firmelor')
        if kind=='firma_neatribuita':
            need(ev['cui_cerut'] not in shown and state=='NEAPLICABIL ROLULUI','Firma apare în listă')
        elif kind=='lista':need(state=='IDENTITATE CONFIRMATĂ','Lista atribuită')
        else:need(ev['control_absent'] and state=='NEAPLICABIL ROLULUI','Control prezent')
    elif kind=='fara_chei':
        need(state=='NEAPLICABIL ROLULUI' and any('Date profil' in a for a in ev['meniu']) and not any('Chei API' in a for a in ev['meniu']),'Setări')
    elif kind=='refuz177':
        need(state=='REFUZ DOCUMENTAT' and 'micro' in ev['motiv'].lower() and 'nu se poate genera' in ev['rand'].lower() and ev['continua_blocat'] is True,'Refuz D177')
    else:
        need(state=='IDENTITATE CONFIRMATĂ','Alt statut')
        if kind in ('nota','detaliu','storno'):need(ev['perioada']=='10/2026' and '19' in ev['factura'][0] and '401002001' in ev['factura'][1],'Altă factură/perioadă')
        if kind=='casare':need(ev['activ_curatat'] and ev['activ'][1] in dom['titlu'] and '401002001' in ev['parinte'],'Alt activ')
        if kind=='fisier':need(ev['input_fisier']=='bc-fisier','Alt selector de fișier')
        if kind=='pdf':need(ev['pdf'][0]>1000 and re.fullmatch('[a-f0-9]{64}',ev['pdf'][1]),'PDF')
        if kind=='d205':need(any(c==422 and s.endswith('/declaratii/d205/valideaza') for c,s in ev['raspunsuri']),'Refuz D205')


def inspect_run(directory, catalog):
    result = json.loads((directory / "rezumat.json").read_text())
    rows = json.loads(catalog.read_text())["intrari"]
    if result["sha_catalog"] != digest(catalog) or result["pozitii"] != len(rows) * 2:
        raise ValueError("NEEXECUTAT: cohortă incompletă ori catalog schimbat")
    run = result["rulare"]
    raw_files=sorted(f for f in directory.glob('*.json') if f.name!='rezumat.json')
    bound=hashlib.sha256(b''.join(hashlib.sha256(f.read_bytes()).digest() for f in raw_files)).hexdigest()
    if len(raw_files)!=len(rows)*2 or bound!=result.get('sha_masuri'):
        raise ValueError("NEEXECUTAT: integritatea măsurilor")
    driver_path = catalog.parent / DRIVER
    if digest(driver_path) != SOURCES[DRIVER]:
        raise ValueError("Alt parcurs de catalog")
    module_spec = importlib.util.spec_from_file_location("f15_parcurs_verificat", driver_path)
    driver = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(driver)
    states = {}
    anchors = {name: key for key, name in ANCHORS}
    measured = {key: [] for key, _ in ANCHORS}
    for spec in rows:
        for w, h in ((1366, 768), (603, 590)):
            stem = directory / (spec["id"] + "_" + str(w))
            rec = json.loads(stem.with_suffix(".json").read_text())
            if (rec["rulare"], rec["traseu"], rec["rol"], rec["rezolutie"], rec["fereastra"]) != (
                    run, spec["id"], spec["role"], f"{w}x{h}", spec["window_id"]):
                raise ValueError("NEEXECUTAT: altă poziție " + stem.name)
            if rec["captura_sha256"] != digest(stem.with_suffix(".png")):
                raise ValueError("NEEXECUTAT: altă captură " + stem.name)
            state = rec["stare"]
            if rec['firma']!=spec['firm'] or state not in ('IDENTITATE CONFIRMATĂ','REFUZ DOCUMENTAT','NEAPLICABIL ROLULUI'):
                raise ValueError("NEEXECUTAT: "+stem.name+' '+str(rec.get('motiv','')))
            verifica_incercari(rec)
            if spec["window_id"] == "admin_panou_admin_activitate_cabinete":
                if spec["role"] != "superadmin" or not driver.identitate_cabinete(rec["dom"], w):
                    raise ValueError("Martorul Activitate cabinete nu corespunde")
            r = spec.get('martor_r4')
            if r:
                check_state(r,rec)
            elif state!='IDENTITATE CONFIRMATĂ':
                raise ValueError("Clasare fără regulă "+stem.name)
            states[state] = states.get(state, 0) + 1
            if spec["id"] not in anchors:
                continue
            if state != "IDENTITATE CONFIRMATĂ":
                raise ValueError("NEEXECUTAT: identitatea martorului " + stem.name)
            dom = rec["dom"]
            key = anchors[spec["id"]]
            if key == "k.2":
                observed = sum(1 for help_item in dom["ajutor"] if help_item[2])
                ok = observed == 1
            else:
                buttons = [c for c in dom["controale"] if c["primar"]]
                ok = len(buttons) == 1 and buttons[0]["in_bara"]
            measured[key].append(bool(ok))
    if states != result["stari"]:
        raise ValueError("NEEXECUTAT: sumar diferit de fișierele de măsură")
    return {key: all(values) and len(values) == 2 for key, values in measured.items()}


def test_pilot_clase_17_5_F15(capsys, record_property):
    root = Path.cwd().resolve()
    helper = root / 'frontend_test/e2e/conftest.py'
    module = importlib.util.spec_from_file_location('f15_config_e2e',helper)
    config = importlib.util.module_from_spec(module)
    module.loader.exec_module(config)
    BAZA, CAPTURI = config.BAZA, config.CAPTURI
    fixture = Path(__file__).resolve().parent
    if not (fixture / CATALOG).is_file():
        fixture = Path.home() / "ghid_incoming"
    for name, sha in SOURCES.items():
        assert digest(fixture / name) == sha, "Instrument sau catalog străin: " + name
    out = Path(CAPTURI) / "17_5_F15_pilot"
    raw = out / "trasee"
    cmd = [sys.executable, str(fixture / DRIVER), str(fixture / CATALOG), str(raw),
           "--url", BAZA, "--concurenta", "4"]
    rc = subprocess.run(cmd, cwd=root).returncode
    assert rc in (0, 1) and (raw / "rezumat.json").is_file(), "NEEXECUTAT: colectare întreruptă"
    measured = inspect_run(raw, fixture / CATALOG)
    record_property("F15_rezumat_trasee", digest(raw / "rezumat.json"))
    with capsys.disabled():
        for key, ok in measured.items():
            print("VERDICT", key, "trece" if ok else "pica", flush=True)
    red = [k for k, ok in measured.items() if not ok]
    assert not red, "F15_PILOT " + ",".join(red)
    # După repararea martorilor, producătorul de dovezi din produs trebuie să exercite gesturile reale.
    # Directorul este nou la fiecare poartă. Fără ambele registre nu poate ieși verde.
    proof = out / "pozitii"
    proof.mkdir(exist_ok=False)
    producer = root / "scripts" / "verificator_design_lot.py"
    subprocess.run([sys.executable, str(producer), "--f15-poarta", str(raw), str(proof), BAZA],
                   cwd=root, check=True)
    for name, count in (("registru.jsonl", len(json.loads((fixture / CATALOG).read_text())["intrari"])*2),
                        ("masuri_i.jsonl", 46)):
        src = proof / name
        assert len(src.read_text().splitlines()) == count, "NEEXECUTAT: " + name
        record_property("F15_" + name, digest(src))
    # La C, statutul nodului însuși depinde de toate regulile și toate gesturile.
    sys.path.insert(0, str(fixture))
    from verifica_pilot_final_17_5_F15 import pair
    with (proof / "registru.jsonl").open() as source:
        first = json.loads(next(source))
    run = json.loads((raw / "rezumat.json").read_text())["rulare"]
    for name in ("registru.jsonl", "masuri_i.jsonl"):
        with (proof / name).open() as source:
            assert all(json.loads(line)["rulare"] == run for line in source), "Rulare străină"
    pair(Path.home() / "ghid_incoming" / "pilot_E_17_5_F15", proof, first["commit"])
