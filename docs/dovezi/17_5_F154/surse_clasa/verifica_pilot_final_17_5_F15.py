"""Verifică perechea E/C pentru regulile A1–A10 și martorii nominali i.1–i.23.
Din pachet: python verifica_pilot_final_17_5_F15.py director_E director_C sha_candidat
Cohorta și oracolele se citesc din fișierele care intră în amprenta fișei.
"""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from analiza_i_17_5_F15 import verdict, CAZURI
from numara_clase_17_5_F15 import WIDTHS, RULES, parse, require, table

ROOT=Path(__file__).resolve().parent
E="dbe84e4828d5acbc81a5ed34aca08bd710c21074"


def loadfile(directory,name,sha):
    base=directory.resolve()
    file=(base/name).resolve()
    require(not Path(name).is_absolute() and file.is_relative_to(base) and file.is_file(),"Fișier de dovadă în afara rulării")
    data=file.read_bytes()
    require(hashlib.sha256(data).hexdigest()==sha,"SHA dovadă")
    return data


def anchored_rows(d):
    rows={}
    for l in (d/"registru.jsonl").read_text().splitlines():
        r=parse(l)
        ev=parse(loadfile(d,r["dovada"],r["sha256"]).decode())
        for rule,o in ev["reguli"].items():
            key=(r["traseu"],r["rezolutie"],rule)
            if o["verdict"]=="NEAPLICABIL":rows[key]=("NA",o["sursa_contract"],o["temei"])
            else:
                checks=[(b["cheie"],b["op"],b["sursa_asteptarii"],json.dumps(b["asteptat"],sort_keys=True,ensure_ascii=False)) for b in o["masuri"]]
                require(len(checks)==len(set(x[0] for x in checks)),"Subregulă duplicată")
                rows[key]=set(checks)
    return rows


def pair(before,after,sha):
    require(re.fullmatch("[0-9a-f]{40}",sha) and sha!=E,"SHA C")
    catalog=parse((ROOT/'catalog_nivel2_17_5_F15.json').read_text())["intrari"]
    a,red_e=table('E',catalog,before,E)
    b,red_c=table('C',catalog,after,sha)
    require(not red_e and not red_c,"Date lipsă sau C roșu")
    for w in WIDTHS:
        for rule in RULES:
            require(a[w][rule]["aplicabile"] and b[w][rule]["aplicabile"],"Regulă goală")
    e,c=anchored_rows(before),anchored_rows(after)
    for k,v in e.items():
        if isinstance(v,set):
            require(isinstance(c[k],set) and v<=c[k],"C a pierdut o subregulă sau a schimbat etalonul: "+str(k))
        elif isinstance(c[k],tuple):
            require(c[k]==v,"Temei diferit pentru neaplicabil")
    runs=[]
    for phase,d,version in [('E',before,E),('C',after,sha)]:
        expected={(id,w) for id in CAZURI for w in WIDTHS}
        seen=set();images=set();run=None
        records=(d/"masuri_i.jsonl").read_text().splitlines()
        for row in map(parse,records):
            key=row["id"],row["rezolutie"]
            require(key in expected and key not in seen and row["commit"]==version,"Identitate sau duplicat i")
            seen.add(key)
            require(re.fullmatch("[0-9a-f]{32}",row["rulare"]) and (run is None or run==row["rulare"]),"Rulări amestecate")
            run=row["rulare"]
            source=parse(loadfile(d,row["dovada"],row["sha256"]).decode())
            require(all(source[k]==row[k] for k in ("commit","rulare","rezolutie","id")),"Dovadă de la altă scenă")
            require(source.get("identitate_observata") and source.get("pregatire_verificata") and source.get("gesturi") and source.get("sursa_asteptarii"),"Lipsește pregătirea, sursa ori gestul")
            raw=loadfile(d,source["captura"],source["sha256_captura"])
            require(raw.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",raw[16:24])==tuple(map(int,key[1].split('x'))),"Dimensiunea capturii")
            require(source["sha256_captura"] not in images,"Imagine reutilizată")
            images.add(source["sha256_captura"])
            v=verdict(key[0],source["masura"])
            require(v!='NEEXECUTAT' and (phase=='E' or v=='TRECE'),phase+' '+str(key)+' '+v)
        require(seen==expected,"Lipsesc probe nominale i la "+phase)
        runs.append(run)
    require(len(set(runs))==2,"Rulare refolosită între E și C")
    return {"E":a,"C":b,"martori_pe_faza":len(CAZURI)*len(WIDTHS)}

if __name__=="__main__":
    try: print(json.dumps(pair(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),ensure_ascii=False,indent=2))
    except (ValueError,TypeError,OSError,KeyError,IndexError,struct.error) as exc:sys.exit("REFUZ: "+str(exc))
