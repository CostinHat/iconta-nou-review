"""Fișa r7. Citește contractul înghețat, traseele observate și măsurile din aceeași rulare."""
import hashlib
import sys
from pathlib import Path
from e2e_pilot_clase_17_5_F15 import inspect_run
from criterii_brute_F15 import abateri_din_fapte
from numara_clase_17_5_F15 import parse, require, table
from verifica_pilot_final_17_5_F15 import E, loadfile, pair

ROOT = Path(__file__).resolve().parent
CAT = ROOT / "catalog_nivel2_17_5_F15.json"
SPEC = ROOT / "oracol_clase_17_5_F15.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def contract():
    spec = parse(SPEC.read_text())
    require(spec["catalog_sha256"] == digest(CAT), "Alt catalog")
    require(spec["contract_sha256"] == digest(ROOT / "contract_pilot_17_5_F15.txt"), "Alt contract")
    routes = parse(CAT.read_text())["intrari"]
    keys = {r["id"] + "|" + w for r in routes for w in ("603x590", "1366x768")}
    require(keys == set(spec["pozitii"]), "Oracol incomplet")
    return spec, routes


def prescribed(spec, pos, rule):
    row = {key: (spec["reguli"][rule][key]["op"], spec["reguli"][rule][key]["asteptat"], True)
           for key in pos["reguli"][rule]}
    for key, value in pos["tinte"].get(rule, {}).items():
        if key == "exceptie_ds":
            row["numar_primare"] = ("egal", 0, False)
        elif key != "titlu":
            row[key] = ("egal", value, False)
    return row


def valid_rule(obj, spec, pos, rule, raw, read_observation):
    """Etalonul vine numai din fișă. Numără abaterile individuale ale recensământului observat."""
    source = "contract_pilot_17_5_F15.txt#" + rule
    if rule in pos["exceptii"]:
        require(obj["verdict"] == "NEAPLICABIL" and obj["temei"] == pos["exceptii"][rule]
                and obj["sursa_contract"] == source and obj.get("conditie_observata"), "Excepție nelalocul ei")
        return
    require(obj["verdict"] in ("TRECE", "PICĂ"), "Lipsește execuția " + rule)
    expected = prescribed(spec, pos, rule)
    checks = obj["masuri"]
    require(isinstance(checks, list) and len(checks) == len(expected)
            and {b["cheie"] for b in checks} == set(expected), "Inventarul subregulilor " + rule)
    good = True
    for b in checks:
        key = b["cheie"]
        op, target, counted = expected[key]
        require(b["op"] == op and type(b["asteptat"]) is type(target) and b["asteptat"] == target
                and b["sursa_asteptarii"] == source and b["selector_sau_gest"], "Etalon străin " + key)
        trace = read_observation(b)
        require(trace["subregula"] == key and trace["regula"] == rule and trace["gest"] == b["selector_sau_gest"]
                and trace["sha256_traseu"] == raw and trace.get("observatie_bruta"), "Martor străin " + key)
        value = trace["valoare"]
        if counted:
            population, failures = trace["controale_examinate"], trace["abateri"]
            require(isinstance(population, list) and all(isinstance(x, str) and x.strip() for x in population)
                    and len(population) == len(set(population)), "Populație invalidă " + key)
            require(isinstance(failures, list) and all(isinstance(x, str) for x in failures)
                    and len(set(failures)) == len(failures) and set(failures) <= set(population), "Abateri fără ținte " + key)
            require(population or trace.get("motiv_multime_goala"), "Recensământ gol nejustificat " + key)
            computed = abateri_din_fapte(key, trace["observatie_bruta"], pos["tinte"].get(rule, {}))
            require(set(trace["observatie_bruta"]["elemente"]) == set(population) and computed == set(failures),
                    "Clasificare contrazisă de datele brute " + key)
            require(type(value) is int and value == len(failures), "Număr diferit de abaterile identificate")
            if key in {"semn_dupa_redesenare", "ierarhie_gresita", "derulare_exterioara", "identitate_gresita"}:
                require(population, "Lipsește suprafața obligatorie " + key)
        else:
            facts = trace["observatie_bruta"]
            if key == "ids_ajutor":
                ids = facts["ids_dupa_clic"]
                require(isinstance(ids, list) and all(isinstance(x, str) for x in ids) and facts["selector_titlu"],
                        "Observație ajutor incompletă")
                derived = ",".join(ids)
            elif key in ("principal", "numar_primare"):
                labels = facts["etichete_primare_in_bara"]
                require(isinstance(labels, list) and all(isinstance(x, str) for x in labels)
                        and facts["selector_bara"], "Observație bară incompletă")
                derived = (labels[0] if len(labels) == 1 else "") if key == "principal" else len(labels)
            elif key == "entitate":
                require(facts["selector_antet"], "Selector de antet lipsă")
                derived = facts["text_entitate_antet"]
            elif key == "continua_activ":
                require(type(facts["disabled"]) is bool and type(facts["aria_disabled"]) is bool,
                        "Stare Continuă nemăsurată")
                derived = not (facts["disabled"] or facts["aria_disabled"])
            else:
                raise ValueError("Țintă fără sursă brută " + key)
            require(type(derived) is type(value) and derived == value, "Țintă contrazisă de dovada brută " + key)
        require(type(target) is type(value) and type(b["observat"]) is type(value) and b["observat"] == value,
                "Măsură diferită de observația brută " + key)
        good = good and value == target
    require(obj["verdict"] == ("TRECE" if good else "PICĂ"), "Verdict incorect " + rule)


def phase(label, directory, commit):
    require(label in ("E", "C") and (commit == E) == (label == "E"), "Revizie sau fază greșită")
    spec, routes = contract()
    directory = Path(directory)
    raw = directory.parent / "trasee" if directory.name == "pozitii" else directory / "trasee"
    anchors = inspect_run(raw, CAT)
    require(set(anchors) == {"k.1","k.2","k.3"} and
            (all(anchors.values()) if label == "C" else not any(anchors.values())),
            "Martorii k nu confirmă faza " + label)
    run = parse((raw / "rezumat.json").read_text())["rulare"]
    scores, invalid = table(label, routes, directory, commit)
    require(not invalid, "Execuție incompletă ori C roșu")
    peer_actions = {}
    for line in (directory / "registru.jsonl").read_text().splitlines():
        item = parse(line)
        route, view = item["traseu"], item["rezolutie"]
        pos = spec["pozitii"][route + "|" + view]
        shot = raw / (route + "_" + view.split("x")[0] + ".json")
        rec = parse(shot.read_text())
        hashed = digest(shot)
        require(rec["traseu"] == route and rec["rezolutie"] == view and rec["fereastra"] == pos["fereastra"]
                and rec["rol"] == pos["rol"] and rec["firma"] == pos["firma"] and rec["stare"] == pos["stare"]
                and item["rulare"] == rec["rulare"] == run, "Alte date de pornire " + route)
        ev = parse(loadfile(directory, item["dovada"], item["sha256"]).decode())
        require(ev["sha256_traseu"] == hashed, "Poziție legată de alt traseu")
        if "A8" not in pos["exceptii"]:
            entry = ev["comparatie_actiuni"]
            actions = entry["actiuni_accesibile"]
            require(isinstance(actions, list) and all(isinstance(a, str) and a.strip() for a in actions)
                    and len(actions) == len(set(actions)) and entry["date_martor"] and entry["gesturi_meniu"],
                    "Comparație A8 fără inventar")
            pair_key = (route, view)
            peer_actions[pair_key] = (set(actions), entry["date_martor"], ev["reguli"]["A8"])
        def read_observation(b):
            source = parse(loadfile(directory, b["observatie"], b["sha256_observatie"]).decode())
            require(all(source[k] == item[k] for k in ("commit", "rulare", "traseu", "rezolutie", "rol", "fereastra")),
                    "Observație refolosită")
            return source
        for rule, obj in ev["reguli"].items():
            valid_rule(obj, spec, pos, rule, hashed, read_observation)
    for (route, view), (actions, witness, rule) in peer_actions.items():
        other_width = "603x590" if view == "1366x768" else "1366x768"
        other, witness2, _ = peer_actions[(route, other_width)]
        require(witness == witness2, "A8: alt document, altă stare ori alte date")
        missing = other - actions
        counts = {m["cheie"]: m["observat"] for m in rule["masuri"]}
        require(counts["actiuni_lipsa"] >= len(missing), "A8: diferență ascunsă între cele două inventare")
    return run, scores


def pair_r7(before, after, sha):
    e, _ = phase("E", before, E)
    c, _ = phase("C", after, sha)
    require(e != c, "Aceeași rulare în ambele faze")
    return pair(Path(before), Path(after), sha)


if __name__ == "__main__":
    try:
        label, folder, version = sys.argv[1:]
        run, _ = phase(label, Path(folder), version)
        print("TRECE", label, version, run)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit("REFUZ: " + str(exc))
