"""Agregă un registru DOM și verifică dovada exactă a fiecărei poziții.
Utilizare: python numara_clase_17_5_F15.py E|C catalog.json director_rulare commit_SHA
Intrare: registru.jsonl și dovezi JSON relative, păstrate de măsurătorile din aplicația de test.
Un rând se leagă de o singură stare și rezoluție. Ferestrele se numără separat pentru fiecare regulă.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

RULES = tuple("A"+str(i) for i in range(1,11))
WIDTHS = ("1366x768","603x590")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse(text):
    def unique(items):
        d={}
        for k,v in items:
            require(k not in d, "Cheie JSON repetată: "+k)
            d[k]=v
        return d
    return json.loads(text,object_pairs_hook=unique)


def table(phase, routes, directory, sha):
    require(phase in ("E","C") and re.fullmatch("[0-9a-f]{40}",sha), "Fază sau SHA invalid")
    expected = {(r["id"],w): r for r in routes for w in WIDTHS}
    require(len(expected) == 2*len(routes) and len(routes)>0, "Catalog gol sau repetat")
    seen=set()
    run=None
    records={w:{a:{} for a in RULES} for w in WIDTHS}
    order={"NEAPLICABIL":0,"TRECE":1,"PICĂ":2,"NEEXECUTAT":3}
    for line in (directory/"registru.jsonl").read_text().splitlines():
        item=parse(line)
        key=(item["traseu"],item["rezolutie"])
        require(key in expected and key not in seen, "Traseu lipsă din catalog sau repetat: "+str(key))
        seen.add(key)
        spec=expected[key]
        require(item["commit"]==sha and item["rol"]==spec["role"] and item["fereastra"]==spec["window_id"],"Identitatea poziției "+str(key))
        require(isinstance(item["rulare"],str) and re.fullmatch("[0-9a-f]{32}",item["rulare"]),"ID rulare")
        run=run or item["rulare"]
        require(run==item["rulare"],"Rulări amestecate")
        name=Path(item["dovada"])
        base=directory.resolve()
        dest=(base/name).resolve()
        require(not name.is_absolute() and dest.is_relative_to(base) and dest!=base,"Cale dovadă")
        proof=dest.read_bytes()
        require(hashlib.sha256(proof).hexdigest()==item["sha256"],"SHA dovadă")
        data=parse(proof.decode())
        require(all(data[k]==item[k] for k in ("commit","rulare","traseu","rezolutie","rol","fereastra")), "Dovadă de la altă poziție")
        require(data.get("identitate_observata") and data.get("gesturi"),"Identitate sau gest lipsă")
        require(set(data["reguli"])==set(RULES),"Reguli omise la "+str(key))
        for rule,o in data["reguli"].items():
            status=o.get("verdict")
            require(status in order,"Verdict lipsă")
            if status=="NEAPLICABIL":
                require(o.get("temei") and o.get("conditie_observata") and o.get("sursa_contract"),"Excepție nemotivată")
            elif status=="NEEXECUTAT":
                require(o.get("motiv"),"Motiv NEEXECUTAT")
            else:
                checks=o.get("masuri")
                require(isinstance(checks,list) and len(checks)>0,"Măsură lipsă")
                good=[]
                for b in checks:
                    require(b.get("selector_sau_gest") and b.get("sursa_asteptarii") and b.get("cheie"),"Origine măsură")
                    v=b["observat"]; e=b["asteptat"];op=b["op"]
                    require(v is not None and e is not None and type(v)==type(e),"Valori lipsă sau tipuri diferite")
                    if op=="egal": good.append(v==e)
                    elif op=="cel_mult" and type(v) in (float,int): good.append(v<=e)
                    elif op=="cel_putin" and type(v) in (float,int): good.append(v>=e)
                    elif op=="contine" and type(v) is str and e: good.append(e in v)
                    else: raise ValueError("Operator sau operand invalid")
                require(status==("TRECE" if all(good) else "PICĂ"),"Verdict diferit de măsură")
            win=records[key[1]][rule]
            states=win.setdefault(spec["window_id"],set())
            states.add(status)
    require(seen==set(expected),"Lipsesc "+str(len(set(expected)-seen))+" poziții din catalog")
    summary={}
    issues=False
    for w, rules in records.items():
        summary[w]={}
        for rule,wins in rules.items():
            counts={s:sum(s in v for v in wins.values()) for s in order}
            counts["distincte"]=len(wins)
            counts["numai_neaplicabil"]=sum(v=={"NEAPLICABIL"} for v in wins.values())
            counts["aplicabile"]=sum(bool(v-{"NEAPLICABIL"}) for v in wins.values())
            summary[w][rule]=counts
            issues|=counts["NEEXECUTAT"]>0 or (phase=="C" and counts["PICĂ"]>0)
    return summary,issues

if __name__=="__main__":
    try:
        phase,catalog,folder,sha=sys.argv[1:]
        data,red=table(phase,parse(Path(catalog).read_text())["intrari"],Path(folder),sha)
        print(json.dumps(data,ensure_ascii=False,indent=2))
        sys.exit(int(red))
    except (ValueError,TypeError,KeyError,OSError) as exc:
        sys.exit("REFUZ: "+str(exc))
