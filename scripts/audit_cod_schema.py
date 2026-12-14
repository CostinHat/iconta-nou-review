"""audit_cod_schema.py — AC707 (17.5-U756; GARZI cat.2): controlul legăturii cod–schemă pe traseele declarate.

CE FACE. Pentru fiecare traseu (un modul Python cu interogări SQL), extrage din cod (AST, fără import) interogările literale date lui
`execute(...)`, cu fișierul și linia, și le confruntă cu schema EFECTIVĂ a copiei: fiecare interogare se pregătește cu `EXPLAIN` (nu se
execută nimic: tranzacție în ROLLBACK, `search_path` pe schema unei firme și public), deci o coloană sau un tabel inexistent e refuzat
de PostgreSQL, nu de un parser scris de mână (filosofia lui core/audit_schema.py). Pe traseele marcate «interzis» (proiecția trebuie
să fie explicită), un `SELECT *` / `alias.*` e refuz. Interogările construite dinamic (f-string, formatare, concatenare cu variabile) se
inventariază ca «dinamice» (neverificabile static), fără verdict fals verde.
Rezultatul: inventarul traseelor (fișier, interogări verificate / dinamice), versiunea schemei folosite (baza, schema, versiunea
serverului, amprenta sha256 a coloanelor) și refuzurile, fiecare cu traseu, fișier, linie și motiv. Ieșire 0 = verde, 1 = refuzuri,
2 = eroare de citire (vizibilă, nu verde).

Uz: python3 scripts/audit_cod_schema.py --profil <env> [--schema tenant_NNNN] [--traseu nume=cale[:interzis]] ... [--json <fișier>]
Fără --traseu: traseele declarate în TRASEE (GARZI cat.2). Rulat din rădăcina depozitului sau din orice director (căile sunt relative la
depozit). Profilul trebuie să fie de test (ICONTA_MEDIU=test).
"""
import argparse
import ast
import json
import os
import re
import sys

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: traseele declarate (GARZI.md cat.2: d394 / bilant_api / rip_api / stocuri_cv_api / reconciliere_api): cale, proiecția explicită obligatorie
TRASEE = {
    "d394": ("core/repo_d394.py", True),
    "bilant_api": ("core/bilant_api.py", True),
    "rip_api": ("core/rip_api.py", True),
    "stocuri_cv_api": ("core/stocuri_cv_api.py", True),
    "reconciliere_api": ("core/reconciliere_api.py", True),
}
#: numele variabilelor care poartă schema firmei într-un f-string (`f"SELECT … FROM {schema}.articole"`): se înlocuiesc cu schema copiei
NUME_SCHEMA = ("schema", "s", "sch", "schema_name", "schema_firma", "tenant", "tenant_schema")
SCHEMA_MARCAJ = "\x00schema\x00"
_STEA = re.compile(r"\bselect\s+(distinct\s+)?(\w+\.)?\*|,\s*(\w+\.)\*", re.I)
_PARAM = re.compile(r"%\((\w+)\)s|%s")


def _constanta(nod, nume=None):
    """Textul unei expresii formate numai din constante șir (concatenări, nume de modul legate de o constantă); None = dinamică."""
    if isinstance(nod, ast.Constant) and isinstance(nod.value, str):
        return nod.value
    if isinstance(nod, ast.Name) and nume and nod.id in nume:
        return nume[nod.id]
    if isinstance(nod, ast.BinOp) and isinstance(nod.op, ast.Add):
        a, b = _constanta(nod.left, nume), _constanta(nod.right, nume)
        return a + b if a is not None and b is not None else None
    return None


def interogari(cale):
    """[(linie, sql | None)] — interogările date lui `<cursor>.execute(...)` în fișierul `cale`; None = construită dinamic. Un nume de modul
    atribuit o singură dată unei constante șir (ex. `SQL_X = "SELECT …"`) se rezolvă la textul lui."""
    arbore = ast.parse(open(cale, encoding="utf-8").read(), cale)
    atribuiri = {}
    for nod in arbore.body:
        if isinstance(nod, ast.Assign) and len(nod.targets) == 1 and isinstance(nod.targets[0], ast.Name):
            atribuiri.setdefault(nod.targets[0].id, []).append(_constanta(nod.value))
    nume = {k: v[0] for k, v in atribuiri.items() if len(v) == 1 and v[0] is not None}
    out = []
    for nod in ast.walk(arbore):
        if isinstance(nod, ast.Call) and isinstance(nod.func, ast.Attribute) and nod.func.attr in ("execute", "executemany") and nod.args:
            out.append((nod.lineno, _constanta(nod.args[0], nume), _sablon(nod.args[0], nume)))
    return sorted(out, key=lambda x: x[0])


def _sablon(nod, nume=None):
    """Partea statică a unei interogări dinamice (f-string, concatenare, `%` / `.format` pe o constantă), cu «?» în locul părților calculate;
    None = nicio parte statică. Servește numai controlului proiecției (`SELECT *`), nu pregătirii pe schemă."""
    c = _constanta(nod, nume)
    if c is not None:
        return c
    if isinstance(nod, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else (SCHEMA_MARCAJ if _e_schema(v) else "?") for v in nod.values)
    if isinstance(nod, ast.BinOp):
        st = _sablon(nod.left, nume)
        dr = _sablon(nod.right, nume) if isinstance(nod.op, ast.Add) else None
        return (st or "?") + (dr or "") if st or dr else None
    if isinstance(nod, ast.Call) and isinstance(nod.func, ast.Attribute) and nod.func.attr == "format":
        return _sablon(nod.func.value, nume)
    return None


def _e_schema(v):
    return isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name) and v.value.id in NUME_SCHEMA and v.format_spec is None


def stea(sql):
    """Proiecția are `*` (SELECT *, SELECT DISTINCT *, alias.*)? Comentariile SQL se scot întâi."""
    fara = re.sub(r"--[^\n]*", "", sql)
    return bool(_STEA.search(fara))


def versiune_schema(cur, schema):
    cur.execute("SELECT current_database(), current_setting('server_version'), "
                "md5(string_agg(table_schema||'.'||table_name||'.'||column_name||':'||data_type, '|' ORDER BY 1)) "
                "FROM (SELECT table_schema, table_name, column_name, data_type FROM information_schema.columns "
                "WHERE table_schema IN (%s, 'public') ORDER BY 1,2,3) c", (schema,))
    baza, ver, md5 = cur.fetchone()
    return dict(baza=baza, schema=schema, server=ver, amprenta_coloane=md5)


def judeca(cur, sql):
    """None = interogarea se pregătește pe schema copiei; altfel primul rând al erorii PostgreSQL."""
    import psycopg2
    corp = _PARAM.sub("NULL", sql.strip().rstrip(";"))
    cur.execute("SAVEPOINT ac707")
    try:
        cur.execute("EXPLAIN " + corp)
        cur.execute("RELEASE SAVEPOINT ac707")
        return None
    except psycopg2.Error as e:
        cur.execute("ROLLBACK TO SAVEPOINT ac707")
        return (e.pgerror or str(e)).strip().splitlines()[0]


def audit(conn, trasee, schema):
    """-> dict(versiune, trasee=[{nume, fisier, interzis_stea, verificate, dinamice}], refuzuri=[{traseu, fisier, linie, motiv}])."""
    rez = dict(trasee=[], refuzuri=[], dinamice=[])
    with conn.cursor() as cur:
        rez["versiune"] = versiune_schema(cur, schema)
        cur.execute("SET LOCAL search_path TO %s, public" % ('"%s"' % schema.replace('"', "")))
        for nume, (cale, interzis) in sorted(trasee.items()):
            abs_ = cale if os.path.isabs(cale) else os.path.join(RAD, cale)
            inv = dict(nume=nume, fisier=cale, interzis_stea=interzis, verificate=0, dinamice=0, refuzuri=0)
            for linie, sql, sablon in interogari(abs_):
                if sql is None and sablon and "?" not in sablon and SCHEMA_MARCAJ in sablon:
                    sql = sablon.replace(SCHEMA_MARCAJ, '"%s"' % schema)   # singura parte calculată e schema firmei: se verifică pe schema copiei
                if sql is None:
                    inv["dinamice"] += 1
                    rez["dinamice"].append(dict(traseu=nume, fisier=cale, linie=linie))
                    if interzis and sablon and stea(sablon):
                        rez["refuzuri"].append(dict(traseu=nume, fisier=cale, linie=linie,
                                                    motiv="SELECT * pe traseul cu proiecție explicită obligatorie (interogare dinamică)"))
                        inv["refuzuri"] += 1
                    continue
                inv["verificate"] += 1
                if interzis and stea(sql):
                    rez["refuzuri"].append(dict(traseu=nume, fisier=cale, linie=linie, motiv="SELECT * pe traseul cu proiecție explicită obligatorie"))
                    inv["refuzuri"] += 1
                eroare = judeca(cur, sql)
                if eroare:
                    rez["refuzuri"].append(dict(traseu=nume, fisier=cale, linie=linie, motiv="schema copiei: " + eroare))
                    inv["refuzuri"] += 1
            rez["trasee"].append(inv)
    conn.rollback()
    return rez


def _profil(cale):
    env = {}
    for ln in open(cale, encoding="utf-8").read().splitlines():
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1)
            env[k.replace("export ", "").strip()] = v.strip().strip("'\"")
    return env


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profil", default=os.path.expanduser("~/.iconta/test.env"))
    ap.add_argument("--schema", default=None, help="schema firmei pe care se pregătesc interogările (implicit: prima tenant_NNNN)")
    ap.add_argument("--traseu", action="append", default=[], help="nume=cale[:interzis]")
    ap.add_argument("--json", default=None)
    a = ap.parse_args(argv)
    trasee = {}
    for t in a.traseu:
        nume, rest = t.split("=", 1)
        cale, _, mod = rest.partition(":")
        trasee[nume] = (cale, mod == "interzis")
    trasee = trasee or dict(TRASEE)
    try:
        import psycopg2
        p = _profil(a.profil)
        if p.get("ICONTA_MEDIU") != "test":
            print("[audit_cod_schema] REFUZ: profilul %s nu e de test" % a.profil)
            return 2
        conn = psycopg2.connect(host=p["DB_HOST"], port=p.get("DB_PORT", "5432"), dbname=p["DB_NAME"], user=p["DB_USER"], password=p.get("DB_PASSWORD"),
                                connect_timeout=5)
        with conn.cursor() as cur:
            cur.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name ~ '^tenant_[0-9]+$' ORDER BY 1 LIMIT 1")
            r = cur.fetchone()
        schema = a.schema or (r[0] if r else None)
        if not schema:
            print("[audit_cod_schema] EROARE DE CITIRE: nicio schemă de firmă pe copie")
            return 2
        rez = audit(conn, trasee, schema)
        conn.close()
    except Exception as e:  # noqa: BLE001 — o citire nereușită e vizibilă (ieșirea 2), nu o verificare verde
        print("[audit_cod_schema] EROARE DE CITIRE: %s: %s" % (type(e).__name__, str(e).splitlines()[0] if str(e) else ""))
        return 2
    v = rez["versiune"]
    print("[audit_cod_schema] schema folosită: %s / %s, PostgreSQL %s, amprenta coloanelor %s" % (v["baza"], v["schema"], v["server"], v["amprenta_coloane"]))
    for t in rez["trasee"]:
        print("[audit_cod_schema] traseu %-18s %-28s verificate %3d · dinamice %3d · refuzuri %d%s" % (
            t["nume"], t["fisier"], t["verificate"], t["dinamice"], t["refuzuri"], " · proiecție explicită obligatorie" if t["interzis_stea"] else ""))
    for r in rez["refuzuri"]:
        print("[audit_cod_schema] REFUZ traseu %s: %s:%d — %s" % (r["traseu"], r["fisier"], r["linie"], r["motiv"]))
    if a.json:
        json.dump(rez, open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("[audit_cod_schema] %s: %d refuzuri, %d interogări dinamice (neverificabile static)" % (
        "VERDE" if not rez["refuzuri"] else "ROȘU", len(rez["refuzuri"]), len(rez["dinamice"])))
    return 0 if not rez["refuzuri"] else 1


if __name__ == "__main__":
    sys.exit(main())
