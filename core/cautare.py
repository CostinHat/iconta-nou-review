"""Căutarea funcțiilor din registrul comun. Datele contabile ale firmei nu sunt indexate."""
from functools import lru_cache
import json
import os
import re
import unicodedata

from core.cache_declarat import Declaratie as _Dec

SURSA_CATALOG = os.path.join(os.path.dirname(__file__), "catalog_ecrane.json")
_cache = {}
_cache_DECLARATIE = _Dec(
    rol="indexul funcțiilor din căutarea globală",
    sursa="core/catalog_ecrane.json, fișier versionat",
    motiv="evită recitirea și normalizarea registrului la fiecare literă",
    invalidare="calea, inode-ul, lungimea și data modificării fișierului, plus repornirea procesului",
    dovada="core/test_cache_declarat.py::test_cautare_se_reconstruieste_identic",
)


def normalizeaza(text):
    """Text de comparat: litere mici, fără diacritice (ș/ş, ț/ţ, ă, â, î), spațiile strânse."""
    t = unicodedata.normalize("NFKD", str(text or "").lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = re.sub(r"(?<=\w)[\-‐‑‒–—](?=\w)", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _registru():
    stat = os.stat(SURSA_CATALOG)
    cheie = (SURSA_CATALOG, stat.st_ino, stat.st_size, stat.st_mtime_ns)
    if cheie not in _cache:
        with open(SURSA_CATALOG, encoding="utf-8") as fis:
            parcursuri = json.load(fis)
        functii = []
        for parcurs in parcursuri:
            if "catalog" in parcurs:
                e = parcurs["catalog"]
                functii.append(dict(e, fel="ecran", id=parcurs["nume"], pasi=parcurs["pasi"]))
            functii.extend(parcurs.get("functii", []))
        acoperite = {e["inlocuieste_card"] for e in functii if e.get("inlocuieste_card")}
        destinatii = {f["fel"] + ":" + (f.get("id") or f.get("cheie") or f["tip"]): f for f in functii}
        for f in functii:
            if f["fel"] == "functie":
                tinta = destinatii[f["tinta"]]
                if tinta["fel"] == "functie" or tinta.get("acces") == "fără ecran":
                    raise ValueError(f"Destinația funcției {f['id']} nu este o fereastră disponibilă")
                f["deschidere"] = _rezultat(tinta)
                f["firma"] = tinta.get("firma", tinta["fel"] not in ("ecran", "destinatie"))
        index = []
        for f in functii:
            if f.get("acces") == "fără ecran" or (f["fel"] == "card" and f["cheie"] in acoperite):
                continue
            titlu = normalizeaza(f["titlu"])
            alias = {normalizeaza(a) for a in f.get("cuvinte", [])}
            if f.get("titlu_ecran"):
                alias.add(normalizeaza(f["titlu_ecran"]))
            unde = f.get("unde", f.get("cat", f.get("grup_titlu", "")))
            text = " ".join([f["titlu"], unde, f.get("desc", ""), *f.get("cuvinte", [])])
            cuvinte = set(re.findall(r"[^\W_]+", normalizeaza(text) + " " + normalizeaza(re.sub(r"[‐‑‒–—-]", " ", text))))
            index.append((f, titlu, alias, cuvinte))
        _cache.clear()
        _cache[cheie] = functii, index
    return _cache[cheie]


def carduri_firma():
    return [f.copy() for f in _registru()[0] if f["fel"] == "card"]


def operatiuni():
    return [f.copy() for f in _registru()[0] if f["fel"] == "operatiune"]


def ecrane_catalog():
    return [dict(f, firma=bool(f.get("firma")), regim=f.get("regim", "ambele")) for f in _registru()[0] if f["fel"] == "ecran"]


def destinatii():
    return [f.copy() for f in _registru()[0] if f["fel"] == "destinatie"]


def _rezultat(f):
    r = {k: v for k, v in f.items() if k in ("fel", "titlu", "unde", "cheie", "id", "tip", "pasi", "desc", "actiune", "destinatie", "roluri", "firma", "motiv_firma", "ireversibil", "deschidere", "tinta", "strat_import", "intentie")}
    r.setdefault("actiune", None)
    if f["fel"] == "card":
        r["unde"] = "Fereastra firmei › " + f["grup_titlu"]
    elif f["fel"] == "operatiune":
        r.update(unde="Operațiuni speciale › " + f["cat"], ruta=f["ruta"])
    elif f["fel"] == "ecran":
        r["firma"] = bool(f.get("firma"))
    return r


def cauta(q, firma=None, rol="admin_firma", destinatie_admisa=None):
    """Toate egalitățile de titlu sau sinonim rămân accesibile, inclusiv pentru sinonime comune."""
    from core.migrare_api import regim_contabil
    from core import control_fiscal_api
    qn = normalizeaza(q)
    if len(qn) < 2:
        return []
    parti = re.findall(r"[^\W_]+", qn)
    if not parti:
        return []
    forma = firma.get("tip_firma") if firma else None
    regim = regim_contabil(forma) if firma else None
    neap = control_fiscal_api.neaplicabile_forma(forma) if firma else {}
    potriviri = []
    for f, titlu, alias, cuvinte in _registru()[1]:
        if regim and f.get("regim", "dubla" if f["fel"] == "operatiune" else "ambele") not in ("ambele", regim):
            continue
        tinta = f.get("deschidere", f)
        if tinta["fel"] == "declaratie" and tinta["tip"] in neap and tinta["tip"] in control_fiscal_api._NEAP_PERSOANA_JURIDICA:
            continue
        if firma is not None and f.get("conditie_firma") and not firma.get(f["conditie_firma"]):
            continue
        if rol not in f.get("roluri", ("admin_firma", "angajat")):
            continue
        exact = qn == titlu or qn in alias
        if not exact and not all(any(c.startswith(part) for c in cuvinte) for part in parti):
            continue
        if destinatie_admisa is not None and not destinatie_admisa(tinta):
            continue
        scor = 60 if qn == titlu or qn == f.get("tip") else 35 if exact else 0
        if all(any(c.startswith(part) for c in titlu.split()) for part in parti):
            scor += 10
        scor += f.get("prioritate", {}).get(qn, 0)
        if f["fel"] == "ecran":
            scor += 2
        potriviri.append((exact, scor, titlu, f))
    potriviri.sort(key=lambda hit: (-hit[0], -hit[1], hit[2]))
    limita = max(12, sum(hit[0] for hit in potriviri))
    return [_rezultat(hit[-1]) for hit in potriviri[:limita]]


def cauta_pentru(q, tenant_id, ctx):
    """Corpul rutei `GET /cautare`: firma în lucru citită numai cu dreptul utilizatorului asupra ei (`_schema_sau_404`)."""
    firma = None
    if tenant_id is not None:
        from core import db, repo_firma_profil
        from core.uc_comun import _schema_sau_404
        schema = _schema_sau_404(ctx, tenant_id)
        with db.get_conn(schema) as conn:
            with conn.cursor() as cur:
                row = repo_firma_profil.profil_cautare(cur)
        firma = {"tenant_id": tenant_id, "tip_firma": row[0] if row else None,
                 "activitate_exceptata_amef": bool(row and row[1])}
    if tenant_id is None:
        return {"rezultate": cauta(q, rol=ctx.get("rol")), "firma": None}

    # Aceleași reguli ca în selector și în meniul de import, citite doar la o potrivire.
    # Cache-ul durează o cerere HTTP: schimbările vectorului fiscal se văd la interogarea următoare.
    @lru_cache(maxsize=1)
    def declaratii_admise():
        from core.uc_declaratii import declaratii_tipuri
        date = declaratii_tipuri(tenant_id, ctx, doar_disponibilitate=True)
        # [17.5-K54, AC436] + declarațiile speciale pe care grupul «Declarații speciale» al selectorului le oferă firmei: aceeași regulă ca
        # `declaratii_speciale.pentru_ecran` (excluse numai cele pe care forma firmei le face incompatibile)
        from core import declaratii_speciale as _sp
        speciale = {c for c in _sp.SPECIALE if not _sp.eligibilitate(c, None, None, firma["tip_firma"])}
        return (set(date["tipuri"]) | speciale) - set(date["neaplicabile"])

    @lru_cache(maxsize=1)
    def straturi_admise():
        from core.uc_migrare import straturi_firmei
        return set(straturi_firmei(tenant_id, ctx)["straturi"])

    def admisa(tinta):
        if tinta["fel"] == "declaratie":
            return tinta["tip"] in declaratii_admise()
        return not tinta.get("strat_import") or tinta["strat_import"] in straturi_admise()

    return {"rezultate": cauta(q, firma, ctx.get("rol"), admisa), "firma": tenant_id}
