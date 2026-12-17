# -*- coding: utf-8 -*-
"""scripts/scan_proiectii_U757.py — AC701 (CONFORMITATE R177): clasa „artefact care își declară prospețimea pe o listă de surse”, numărată
pe tot depozitul, apoi, pe familii, sursele DECLARATE față de cele CITITE.

PASUL 1 — CLASA (static, fără bază). Purtătorii, pe patru feluri, cu locul:
  * `lista_surse`  — o constantă de modul în core/ al cărei nume declară surse (`TABELE_*`, `SURSE*`, `DEPENDENTE*`, `ASPECTE`) și care
                     conține nume de tabele (literali), ori un registru de aspecte cu cheia „surse”;
  * `trigger`      — o proiecție întreținută de trigger: `CREATE TRIGGER` în `tenant_template.sql` sau în core/ (DDL scris în Python);
  * `versiune_sursa` — o tabelă derivată care își poartă versiunea sursei (coloana `versiune_sursa` în DDL);
  * `cache_declarat` — cache-urile declarate din clasificarea P6 (`scripts/p6_clasificare.TABEL`, felul „declarat”).
  Calibrarea, în ambele direcții (`calibreaza`): o listă de surse literală TREBUIE găsită, un modul fără listă NU, o listă construită la
  rulare se raportează ca „dinamică” (nemăsurabilă static), nu ca absentă.
PASUL 2 — FAMILIILE (cu bază: `scripts/scan_dependente.masoara`, PLAN + STAT pe copia de test). Pentru fiecare familie numită: sursele
declarate, sursele citite de calculul ei pe o firmă, diferențele în ambele sensuri (lipsă = citită, nedeclarată — SUB-invalidare; în plus =
declarată, necitită pe acel drum — supra-invalidare sau ramură neatinsă).

CE NU VEDE, declarat: (a) o listă construită la rulare (din concatenări de apeluri, din fișiere) — numărată ca „dinamică”; (b) ce citește
un drum de calcul pe care firma măsurată nu-l parcurge (măsurarea e pe o firmă, o lună); (c) cititorii care nu-și declară prospețimea
(un cititor obișnuit) nu sunt în clasă — sunt martorul opus, nu o omisiune. REGULA FINALĂ NU SE SCRIE aici (decizia din R177: numai după
numărătoarea integrală); instrumentul produce cifra și diferențele.

    ./venv/bin/python scripts/scan_proiectii_U757.py clasa            # pasul 1 (JSON)
    ./venv/bin/python scripts/scan_proiectii_U757.py calibreaza
    ./venv/bin/python scripts/scan_proiectii_U757.py familii <schema> <an> <luna> <iesire.json>   # pasul 2, cere baza de test
"""
import ast
import io
import json
import os
import re
import sys

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUME_LISTA = re.compile(r"^(TABELE_\w+|SURSE\w*|DEPENDENTE\w*|ASPECTE)$")
TRIGGER = re.compile(r"CREATE\s+(?:OR\s+REPLACE\s+)?TRIGGER\s+\"?(\w+)", re.I)


def _literali(nod):
    """Șirurile literale dintr-un nod (tuplu / listă / set / dict); None dacă nodul nu e o colecție literală (listă dinamică)."""
    if isinstance(nod, (ast.Tuple, ast.List, ast.Set)):
        out = []
        for e in nod.elts:
            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                out.append(e.value)
            elif isinstance(e, (ast.Tuple, ast.List, ast.Set, ast.Dict)):
                out += _literali(e) or []
            else:
                return None
        return out
    if isinstance(nod, ast.Dict):
        out = []
        for k, v in zip(nod.keys, nod.values):
            if isinstance(k, ast.Constant) and k.value in ("surse", "tabele", "tabele_public"):
                out += _literali(v) or []
            elif isinstance(v, (ast.Dict, ast.Tuple, ast.List, ast.Set)):
                out += _literali(v) or []
        return out
    return None


def purtatori_din_sursa(fisier, src):
    """[(fel, fișier, linie, nume, surse | None)] din textul unui modul Python."""
    out = []
    try:
        arbore = ast.parse(src)
    except SyntaxError:
        return out
    for n in arbore.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and NUME_LISTA.match(n.targets[0].id):
            surse = _literali(n.value)
            if surse is None:
                out.append(("lista_surse_dinamica", fisier, n.lineno, n.targets[0].id, None))
            elif surse:
                out.append(("lista_surse", fisier, n.lineno, n.targets[0].id, sorted(set(surse))))
    for m in TRIGGER.finditer(src):
        out.append(("trigger", fisier, src.count("\n", 0, m.start()) + 1, m.group(1), None))
    for m in re.finditer(r"\bversiune_sursa\b\s+(?:bigint|integer|int|text)", src, re.I):
        out.append(("versiune_sursa", fisier, src.count("\n", 0, m.start()) + 1, "versiune_sursa", None))
    return out


def clasa(rad=RAD):
    out = []
    for f in sorted(os.listdir(os.path.join(rad, "core"))):
        if f.endswith(".py") and not f.startswith("test_"):
            out += purtatori_din_sursa("core/" + f, io.open(os.path.join(rad, "core", f), encoding="utf-8").read())
    tpl = os.path.join(rad, "tenant_template.sql")
    if os.path.exists(tpl):
        src = io.open(tpl, encoding="utf-8").read()
        for m in TRIGGER.finditer(src):
            out.append(("trigger", "tenant_template.sql", src.count("\n", 0, m.start()) + 1, m.group(1), None))
        for m in re.finditer(r"\bversiune_sursa\b\s+(?:bigint|integer|int|text)", src, re.I):
            out.append(("versiune_sursa", "tenant_template.sql", src.count("\n", 0, m.start()) + 1, "versiune_sursa", None))
    try:
        sys.path.insert(0, os.path.join(rad, "scripts"))
        import p6_clasificare as CL
        for (modul, nume), v in sorted(CL.TABEL.items()):
            if v.fel == "declarat":
                out.append(("cache_declarat", modul.replace(".", "/") + ".py", 0, nume, None))
    except Exception as e:   # noqa: BLE001 — un registru P6 necitibil se raportează, nu se tace
        out.append(("cache_declarat_necitibil", "scripts/p6_clasificare.py", 0, type(e).__name__, None))
    return out


def numara(purtatori):
    n = {}
    for fel, *_r in purtatori:
        n[fel] = n.get(fel, 0) + 1
    return n


def calibreaza():
    """[(caz, a trecut)] — în ambele direcții, pe surse construite."""
    cu_lista = 'TABELE_TENANT = ("facturi", "clienti")\nSQL = "CREATE TRIGGER trg_x AFTER INSERT ON facturi"\n'
    fara = 'def f(cur):\n    cur.execute("SELECT 1 FROM facturi")\n'
    dinamic = 'SURSE = tuple(t for t in citeste())\n'
    a, b, c = (purtatori_din_sursa("m.py", s) for s in (cu_lista, fara, dinamic))
    return [
        ("POZITIV lista literală de surse găsită, cu sursele ei", ("lista_surse", "m.py", 1, "TABELE_TENANT", ["clienti", "facturi"]) in a),
        ("POZITIV triggerul proiecției găsit", any(x[0] == "trigger" and x[3] == "trg_x" for x in a)),
        ("NEGATIV cititorul obișnuit (fără listă, fără trigger) nu intră în clasă", b == []),
        ("DINAMIC lista construită la rulare: raportată ca dinamică, nu ca absentă", [x[0] for x in c] == ["lista_surse_dinamica"]),
    ]


def compara(declarate, citite):
    """(lipsă: citite și nedeclarate, în_plus: declarate și necitite) — pe identitate, nu pe număr."""
    d, c = set(declarate), set(citite)
    return sorted(c - d), sorted(d - c)


def _familia_supervizor(schema, an, luna):
    import scan_dependente as SD
    from core import db, supervizor as sv, supervizor_cache as sc
    with SD.masoara([schema, "public"], cu_stat=True) as m:
        with db.get_conn(schema) as c:
            sv._culege_firma(c, schema, an, luna)
    r = m.raport()
    citite = sorted({t for s, t in r["acord"] + r["doar_plan"] + r["doar_stat"] if s == schema} |
                    {"public." + t for s, t in r["acord"] + r["doar_plan"] + r["doar_stat"] if s == "public"})
    declarate = sorted(set(sc.TABELE_TENANT) | {"public." + t for t in sc.TABELE_PUBLIC} | {"public." + t for t in sc.NEURMARITE})
    lipsa, in_plus = compara(declarate, citite)
    return {"familie": "supervizor_cache (proiecție întreținută de trigger: core/supervizor_cache.py::TABELE_TENANT, TABELE_PUBLIC, NEURMARITE)",
            "calcul_masurat": "core/supervizor.py::_culege_firma", "declarate": declarate, "citite": citite,
            "lipsa_sub_invalidare": lipsa, "in_plus": in_plus, "plan": r["plan"], "stat": r["stat"], "stat_stabil": r.get("stat_stabil")}


def _familia_firma_rezumat(schema, cu_stat=False):
    """PLAN implicit (STAT cere backenduri liniștite: pe o copie folosită în paralel așteaptă fără capăt); `cu_stat=True` adaugă martorul STAT."""
    import scan_dependente as SD
    from core import db, firma_rezumat as fr
    import datetime
    from core.ceas_proba import DATA_REF
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("SELECT id FROM public.tenants WHERE schema_name = %s", (schema,))
        tid = cur.fetchone()[0]
    out = {}
    for aspect in sorted(fr.ASPECTE):
        try:
            r = SD._masoara_aspect(aspect, tid, schema, DATA_REF, [schema, "public"], cu_stat)
        except Exception as e:   # noqa: BLE001 — un aspect care nu se poate măsura pe firmă se raportează
            out[aspect] = {"eroare": "%s: %s" % (type(e).__name__, e)}
            continue
        citite = sorted({t for s, t in r["acord"] + r["doar_plan"] + r["doar_stat"] if s == schema})
        declarate = sorted(set(fr.ASPECTE[aspect].get("tabele", ())))
        lipsa, in_plus = compara(declarate, citite)
        out[aspect] = {"declarate": declarate, "citite": citite, "lipsa_sub_invalidare": lipsa, "in_plus": in_plus}
    _ = datetime
    return {"familie": "firma_rezumat (model de citire: core/firma_rezumat.py::ASPECTE, sursele pe aspect)", "instrument": "PLAN" + ("+STAT" if cu_stat else ""), "aspecte": out}


def main(a):
    if a[:1] == ["clasa"]:
        p = clasa()
        print(json.dumps({"numaratoare": numara(p), "purtatori": p}, ensure_ascii=False, indent=1))
        return 0
    if a[:1] == ["calibreaza"]:
        rez = calibreaza()
        print("\n".join("%s %s" % ("DA" if ok else "NU", c) for c, ok in rez))
        return 0 if all(ok for _c, ok in rez) else 1
    if a[:1] == ["familii"] and len(a) == 5:
        sys.path.insert(0, RAD)
        sys.path.insert(0, os.path.join(RAD, "scripts"))
        from core import db
        db.init_pool()
        schema, an, luna, iesire = a[1], int(a[2]), int(a[3]), a[4]
        rez = {"schema": schema, "an": an, "luna": luna, "familii": [_familia_firma_rezumat(schema), _familia_supervizor(schema, an, luna)]}
        json.dump(rez, open(iesire, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
        print(json.dumps({f["familie"][:40]: (f.get("lipsa_sub_invalidare") if "lipsa_sub_invalidare" in f else
                                               {k: v.get("lipsa_sub_invalidare") for k, v in f["aspecte"].items()}) for f in rez["familii"]},
                         ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
