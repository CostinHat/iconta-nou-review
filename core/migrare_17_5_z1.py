"""17.5-Z1. DML de referință. Intrarea oficială furnizează inventarul validat și chitanța durabilă."""
import hashlib
import json
from contextlib import closing

from psycopg2 import sql
from core.audit_schema import _schemele_tenant

LOT = "17.5-Z11"
VECHI = "de_preluat"
NOU = "emisa"


def citeste(cur, referinta=None):
    """Toate schemele, toți martorii; niciun XML sau nume de client exportat."""
    cur.execute("SET LOCAL TIME ZONE 'UTC'")
    cur.execute("SET LOCAL DateStyle TO 'ISO, YMD'")
    rezultat = {}
    for schema in _schemele_tenant(cur):
        ids = set((referinta or {}).get(schema, {}).get("facturi", {}))
        query = sql.SQL("""
            SELECT f.id, f.directie, f.status, f.data_emitere, f.tip, EXISTS (
                SELECT 1 FROM {s}.perioade_blocate p
                WHERE p.an=extract(year from f.data_emitere)
                  AND p.luna=extract(month from f.data_emitere)),
                jsonb_build_array(to_jsonb(f)-'status', COALESCE(l.randuri, '[]'::jsonb))::text
            FROM {s}.facturi f
            LEFT JOIN (
                SELECT factura_id, jsonb_agg(to_jsonb(linie) ORDER BY linie.id) AS randuri
                FROM {s}.factura_linii linie GROUP BY factura_id
            ) l ON l.factura_id = f.id
            ORDER BY f.id
        """).format(s=sql.Identifier(schema))
        cur.execute(query)
        facturi = {}
        martori = hashlib.sha256()
        for ident, directie, status, data, tip, blocat, continut in cur:
            cheie = str(ident)
            amprenta = hashlib.sha256(continut.encode()).hexdigest()
            if directie == "emisa" and status == VECHI and tip != "factura":
                raise ValueError(f"{schema}/{ident}: tip de document diferit de factura; reconciliază inventarul înaintea migrării")
            if cheie in ids or (directie == "emisa" and status == VECHI):
                if data is None or directie != "emisa" or tip != "factura":
                    raise ValueError(f"{schema}/{ident}: dată sau direcție incompatibilă")
                facturi[cheie] = dict(data=data.isoformat(), blocat=blocat, status=status, sha256=amprenta)
            else:
                # Separă fără ambiguitate NULL, șirul gol și caracterele de control.
                martori.update(json.dumps([ident, status, amprenta], separators=(",", ":")).encode()+b"\n")
        rezultat[schema] = dict(facturi=facturi, martori_sha256=martori.hexdigest())
    if not rezultat:
        raise ValueError("Inventarul nu are scheme")
    return rezultat


def tinta(inainte):
    rezultat = {}
    for schema, grup in inainte.items():
        facturi = {}
        for ident, factura in grup["facturi"].items():
            status = VECHI if factura["blocat"] else NOU
            facturi[ident] = {**factura, "status": status}
        rezultat[schema] = {**grup, "facturi": facturi}
    return rezultat


def aplica(cur, inainte, revenire=False, atinse=None):
    """Apelantul deține tranzacția. La revenire cere explicit chitanța aceleiași operații."""
    scheme = _schemele_tenant(cur)
    if not inainte or sorted(inainte) != scheme:
        raise ValueError("Lista schemelor diferă")
    if any(r["status"] != VECHI for grup in inainte.values() for r in grup["facturi"].values()):
        raise ValueError("Inventar inițial cu altă stare")
    for s in scheme:
        cur.execute(sql.SQL("LOCK TABLE {s}.facturi, {s}.factura_linii, {s}.perioade_blocate IN SHARE ROW EXCLUSIVE MODE")
                    .format(s=sql.Identifier(s)))
    final = tinta(inainte)
    initial, dorit = (final, inainte) if revenire else (inainte, final)
    schimbari = {s: sorted(int(i) for i,r in g["facturi"].items() if not r["blocat"])
                 for s,g in inainte.items()}
    if revenire and atinse != schimbari:
        raise ValueError("Chitanța RETURNING diferă")
    if citeste(cur, inainte) != initial:
        raise ValueError("Inventar, stare, perioade sau martori diferiți")
    vechi, nou = (NOU, VECHI) if revenire else (VECHI, NOU)
    rezultat = {}
    for schema, ids in schimbari.items():
        rezultat[schema] = []
        if ids:
            cur.execute(sql.SQL("""
                UPDATE {s}.facturi f SET status=%s
                WHERE f.id=ANY(%s) AND f.directie='emisa' AND f.tip='factura' AND f.status=%s
                AND NOT EXISTS (SELECT 1 FROM {s}.perioade_blocate p
                    WHERE p.an=extract(year from f.data_emitere) AND p.luna=extract(month from f.data_emitere))
                RETURNING f.id
            """).format(s=sql.Identifier(schema)), (nou, ids, vechi))
            rezultat[schema] = sorted(r[0] for r in cur.fetchall())
            if rezultat[schema] != ids:
                raise ValueError(f"{schema}: RETURNING diferă de selecția aprobată")
    if citeste(cur, inainte) != dorit:
        raise ValueError("Postcondiție neîndeplinită")
    return rezultat


def executa(context):
    """Registrul deschide conexiunea, validează acordul și inventarul; păstrează RETURNING înainte de commit."""
    if context is None or context["lot"] != LOT:
        raise RuntimeError("Folosește rulatorul migrării declarate cu contextul Z1 verificat")
    with closing(context["conexiune"]()) as conn, conn, conn.cursor() as cur:
        if conn.autocommit:
            raise RuntimeError("Este necesară o tranzacție")
        rezultat = aplica(cur, context["inventar"])
        context["salveaza_intentie"](rezultat)


if __name__ == "__main__":
    executa(globals().get("context_z1"))
