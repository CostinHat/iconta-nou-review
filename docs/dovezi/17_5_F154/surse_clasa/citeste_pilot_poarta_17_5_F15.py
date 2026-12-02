"""Leagă cohorta și cele 46 de măsuri nominale de JUnit înainte de publicare.
E junit director_capturi/17_5_F15_pilot rc
C junit director_capturi/17_5_F15_pilot rc dovezi_pilot_E sha_C
"""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from e2e_pilot_clase_17_5_F15 import digest, inspect_run, CATALOG
from verifica_pilot_final_17_5_F15 import pair, require

MODULE = "e2e_pilot_clase_17_5_F15"
NODE = "test_pilot_clase_17_5_F15"


def check(phase, junit, folder, rc, before=None, sha=None):
    cases = ET.parse(junit).findall(".//testcase")
    require(len(cases) == 1, "JUnit-ul probei integrale trebuie să conțină numai k")
    modules = (MODULE, "frontend_test.e2e." + MODULE)
    hits = [n for n in cases if n.get("classname") in modules or n.get("name") == NODE]
    require(len(hits) == 1 and hits[0].get("classname") in modules and hits[0].get("name") == NODE, "Nod")
    n = hits[0]
    require(n.find("skipped") is None and n.find("error") is None, "Skip sau eroare")
    props = n.findall("./properties/property")
    def bound(key, p):
        require([v.get("value") for v in props if v.get("name") == key] == [digest(p)], "Altă dovadă: " + key)
    raw = folder / "trasee"
    bound("F15_rezumat_trasee", raw / "rezumat.json")
    res = inspect_run(raw, Path(__file__).with_name(CATALOG))
    failures = n.findall("failure")
    if phase == "E":
        require(rc == 1 and len(cases) == 1 and len(failures) == 1, "Altă fază E sau alt nod")
        require(not any(res.values()) and "F15_PILOT k.1,k.2,k.3" in failures[0].get("message",""), "Altă predicție E")
        return {"E": res}
    require(phase == "C" and rc == 0 and not failures and all(res.values()), "Poartă sau martor roșu")
    require(all(v.find("failure") is None and v.find("error") is None for v in cases), "JUnit roșu")
    run = json.loads((raw/"rezumat.json").read_text())["rulare"]
    after = folder / "pozitii"
    for name in ("registru.jsonl", "masuri_i.jsonl"):
        bound("F15_" + name, after / name)
        require(all(json.loads(line)["rulare"] == run for line in (after/name).read_text().splitlines()),
                "Poziții de la altă rulare")
    return pair(Path(before), after, sha)


if __name__ == "__main__":
    try:
        print(json.dumps(check(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), *sys.argv[5:]), ensure_ascii=False))
    except (ValueError, KeyError, TypeError, IndexError, OSError, ET.ParseError) as error:
        sys.exit("REFUZ: " + str(error))
