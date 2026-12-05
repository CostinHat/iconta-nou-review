"""Inventar de surse pentru gărzi. Modificările de identitate sau multiplicitate cer o nouă clasificare."""
from collections import Counter
import csv
import json
import subprocess
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
LISTA = ROOT / "scripts" / "exceptii_interactiuni_y.tsv"
TAG = re.compile(r'''<(button|a|div|span|p|label|input|select|textarea|summary|option|tr|li|section|dialog|ul|table)\b([^<>]*?)>''', re.I)
CLICK = re.compile(r'''(?:addEventListener\s*\(\s*["']click["']|\.onclick\s*=)''')
INSERT = re.compile(r'''insertAdjacentHTML\s*\(''')
ATR = re.compile(r'''(?:\bid\s*=\s*\\?["']([-\w]+)|\bclass\s*=\s*["']([^"']+)|\b(data-[\w-]+)(?=[=\s>]|$))''')
NATIVE = {"button", "a", "input", "select", "label", "option", "summary"}
CAMPURI = ["tip", "fisier", "linie", "semnatura", "incadrare"]


def marci(text):
    for id_, clase, data in ATR.findall(text):
        if id_:
            yield "#" + id_
        elif clase:
            yield from ("." + c for c in clase.split() if re.fullmatch(r"[-\w]+", c))
        else:
            yield "[" + data + "]"


def surse(root=ROOT):
    cai = sorted((root / "static/js").rglob("*.js"))
    candidate = [p for p in cai if "ds-motiv-inactiv" in p.read_text()]
    if candidate:
        script = Path(__file__).with_name("inventar_motive_y.js")
        iesire = subprocess.check_output(["node", str(script), *(str(p.resolve()) for p in candidate)], text=True)
        for cale, linie, ident, forma, sigur in json.loads(iesire):
            verdict = "unicitate verificată în fereastră" if sigur else "motiv fără curățare sau reutilizare în fereastră"
            yield ["T2", Path(cale).relative_to(root.resolve()).as_posix(), str(linie), f"motiv mutat {forma} #{ident}", verdict]
    for p in cai:
        text = p.read_text()
        tags = {}
        for tag, a in TAG.findall(text):
            et = tag.lower()
            if re.search(r'''role=["']button["']''', a) and re.search(r'''tabindex=["']0["']''', a):
                et = "button"
            for k in marci(a):
                tags.setdefault(k, set()).add(et)
        lines = text.splitlines()
        for i, lin in enumerate(lines):
            if lin.lstrip().startswith(("//", "*", "/*")):
                continue
            cale = p.relative_to(root).as_posix()
            for match in CLICK.finditer(lin):
                stanga = lin[:match.start()].strip()
                # Caută selectorul apelului imediat, apoi asignarea locală a receptorului.
                ids = re.findall(r'''(?:querySelector(?:All)?|getElementById|gv|q|\$)\s*\(\s*["']([^"']+)''', stanga)
                receiver = re.search(r'(\w+)\??\.\s*$', stanga)
                if receiver and not ids:
                    nume = re.escape(receiver[1])
                    context = "\n".join(lines[max(0, i-40):i+1])
                    declaratii = re.findall(r'\b'+nume+r'''(?:\s*=\s*[^;\n]*?\.querySelector(?:All)?\(\s*["']([^"']+)|\s*=\s*document\.createElement\(\s*["'](\w+))''',context)
                    if declaratii:
                        sel,element=declaratii[-1]
                        ids=[sel] if sel else []
                    else:
                        element=""
                else:
                    element=""
                sel=ids[-1] if ids else ""
                if "getElementById" in stanga and sel and not sel.startswith("#"):
                    sel="#"+sel
                taguri=tags.get(sel,set()) | ({element} if element else set())
                if not taguri and sel:
                    ultima = sel.strip().split(" ")[-1]
                    loc = re.sub(r":(?:not|has)\(.*", "", ultima)
                    repere = re.findall(r"#[\w-]+|\.[\w-]+|\[data-[\w-]+\]",loc)
                    if repere:
                        taguri = tags.get(repere[-1],set())
                if sel.startswith("#fa-") and 'buton' in text.lower() and '/ecrane/firme.js' in cale:
                    # Cardurile firmei vin din registru și sunt produse din același șablon button.
                    if re.search(r'<button[^>]{0,1800}id="fa-\$\{', text):
                        taguri = {"button"}
                if re.fullmatch(r'(button|input|select|a)(?:[.#\[].*)?',sel):
                    taguri={re.match(r'\w+',sel)[0]}
                if taguri and taguri<=NATIVE:
                    verdict="control nativ"
                elif re.search(r'\b(?:closest|matches)\s*\(', lin[match.end():] + " ".join(lines[i+1:i+4])):
                    verdict="delegare; acțiunea este pe ținta descendentă"
                elif taguri & {"span","div","p"}:
                    verdict=("fundal de dialog; gest suplimentar de închidere al ferestrei" if receiver and receiver[1] in {"ov","o","overlay"} else "receptor structural de verificat: "+sel+" "+",".join(sorted(taguri)))
                else:
                    verdict="ascultător dinamic sau container; verificare în fereastra randată"
                yield ["T4",cale,str(i+1),lin.strip().split("//")[0].strip(),verdict]
            for m in INSERT.finditer(lin):
                bucata=lin[m.start():] + "\n" + "\n".join(lines[i+1:i+4])
                bucata=bucata.split(");",1)[0]
                ids=re.findall(r'''\bid=\\?["']([-\w]+)''',bucata)
                if ids:
                    yield ["T2",cale,str(i+1),"insertAdjacentHTML "+",".join(ids),"identificator literal; verifică înlocuirea sau remontarea părintelui"]
            for var, ident in re.findall(r'''(\w+)\.id\s*=\s*["']([-\w]+)["']''',lin):
                zona="\n".join(lines[i:i+35])
                if re.search(r'\b(?:appendChild|append|prepend|after|before)\s*\([^)]*\b'+re.escape(var)+r'\b',zona):
                    yield ["T2",cale,str(i+1),"nod "+ident,"nod construit în JS; unicitate în rădăcina de montare"]
            for m in re.finditer(r'''<(div|span|p)\b([^>]*(?:class=["'][^"']*\bbtn-link\b|onclick\s*=)[^>]*)>''',lin):
                if not ('role="button"' in m[0] and 'tabindex="0"' in m[0]):
                    yield ["T4",cale,str(i+1),m[0],"acțiune fără semantică"]


def refuzuri(root=ROOT):
    with (root/"scripts"/LISTA.name).open() as f:
        baza=Counter((r["tip"],r["fisier"],r["semnatura"]) for r in csv.DictReader(f,delimiter="\t"))
    rele=[]
    for tip,f,l,s,d in surse(root):
        if s.startswith("motiv mutat "):
            if d != "unicitate verificată în fereastră":
                rele.append(f"{f}:{l} T2: {s} — {d}")
        elif d=="acțiune fără semantică":
            rele.append(f"{f}:{l} {d}")
        elif d!="control nativ":
            k=(tip,f,s)
            if baza[k]<=0:
                rele.append(f"{f}:{l} {tip}: receptor/inserare nouă fără clasificare: {s[:140]}")
            baza[k]-=1
    return rele
