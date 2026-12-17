#!/usr/bin/env python3
"""Seed REPRODUCTIBIL (AC683, CONFORMITATE R48) — două trasee care n-aveau date pe nicio firmă: T16 pontajul și T19 scadențarul.

T16: firma sintetică de salarizare S4 (identitatea din `date_test/seed/transa1_salarizare_s4.py`: CUI 96653616), primul salariat activ la
15.06.2026 (luni, zi lucrătoare), o zi de delegație în `pontaj` (salariat_id, zi, stare «delegatie», notă de probă).
T19: firma sintetică «Comert Micro TVA SRL» (CUI 95141537), un partener local cu e-mail de probă, o factură emisă neîncasată cu scadența cu
7 zile înaintea datei fixe de probă (`core.ceas_proba.DATA_REF`), opt-in pe notificările de scadență, apoi emiterea reală
(`core.notificari_scadenta.emite_pentru_firma`) cu transportul de e-mail CAPTURAT (nimic nu pleacă): un rând în `notificari_scadenta`
pentru (factura_id, 7) și un singur e-mail capturat.

Idempotent: a doua rulare nu dublează pontajul, factura, partenerul sau notificarea (cheile: pontaj (salariat_id, zi); partenerul după nume;
factura după serie + număr; notificarea după (factura_id, prag), iar emiterea nu mai găsește prag de trimis).
Refuză orice altă bază decât copia de test (ICONTA_MEDIU=test, baza `iconta_test`). Nu atinge snapshotul aprobat: rulează pe copia restaurată.

Rulare:
  ./venv/bin/python date_test/seed/trasee_r48_U757.py --iesire <fișier.json>          # seed + identificatorii
  ./venv/bin/python date_test/seed/trasee_r48_U757.py --verifica <fișier.json>        # confruntă JSON-ul cu SQL (cod 1 la diferență)
"""
import datetime
import json
import os
import sys

sys.path.insert(0, ".")
from core import db  # noqa: E402
from core.ceas_proba import DATA_REF  # noqa: E402

S4_CUI = "96653616"
T19_CUI = "95141537"
ZI_T16 = datetime.date(2026, 6, 15)
NOTA_T16 = "proba AC683 (17.5-U757): zi de delegație"
PARTENER = "U757 Partener Scadenta SRL"
PARTENER_EMAIL = "partener.u757@example.invalid"
SERIE, NUMAR = "U757", "U757-T19-1"
PRAG = 7


def _refuza_in_afara_copiei(cur):
    cur.execute("SELECT current_database()")
    baza = cur.fetchone()[0]
    if os.environ.get("ICONTA_MEDIU") != "test" or baza != "iconta_test":
        raise SystemExit("REFUZ: seedul AC683 rulează numai pe copia de test (ICONTA_MEDIU=test, baza iconta_test); aici: %s" % baza)


def _schema(cur, cui):
    cur.execute("SELECT schema_name FROM public.tenants WHERE cui = %s ORDER BY id", (cui,))
    r = cur.fetchall()
    if len(r) != 1:
        raise SystemExit("REFUZ: firma cu CUI %s nu e unică pe copie (%d)" % (cui, len(r)))
    return r[0][0]


def t16(cur):
    sch = _schema(cur, S4_CUI)
    cur.execute("SELECT id FROM %s.salariati WHERE data_angajare <= %%s AND (data_incetare IS NULL OR data_incetare >= %%s) "
                "ORDER BY id LIMIT 1" % sch, (ZI_T16, ZI_T16))
    sid = cur.fetchone()[0]
    cur.execute("INSERT INTO %s.pontaj (salariat_id, zi, stare, nota) VALUES (%%s, %%s, 'delegatie', %%s) "
                "ON CONFLICT (salariat_id, zi) DO NOTHING" % sch, (sid, ZI_T16, NOTA_T16))
    return {"schema": sch, "cui": S4_CUI, "salariat_id": sid, "zi": ZI_T16.isoformat(), "stare": "delegatie"}


def t19_date(cur):
    sch = _schema(cur, T19_CUI)
    cur.execute("SELECT id FROM %s.clienti WHERE nume = %%s ORDER BY id" % sch, (PARTENER,))
    r = cur.fetchone()
    if r is None:
        cur.execute("INSERT INTO %s.clienti (nume, email) VALUES (%%s, %%s) RETURNING id" % sch, (PARTENER, PARTENER_EMAIL))
        r = cur.fetchone()
    cid = r[0]
    scad = DATA_REF - datetime.timedelta(days=PRAG)
    cur.execute("SELECT id FROM %s.facturi WHERE serie = %%s AND numar = %%s" % sch, (SERIE, NUMAR))
    r = cur.fetchone()
    if r is None:
        cur.execute("INSERT INTO %s.facturi (serie, numar, data_emitere, data_scadenta, total, tva, total_lei, tva_lei, directie, tip, "
                    "status, client_id, tert_nume, moneda) VALUES (%%s, %%s, %%s, %%s, 1210, 210, 1210, 210, 'emisa', 'factura', 'emisa', "
                    "%%s, %%s, 'RON') RETURNING id" % sch, (SERIE, NUMAR, scad - datetime.timedelta(days=30), scad, cid, PARTENER))
        r = cur.fetchone()
        # antetul din linie (R32): 1.000 lei × 21 % = 210 lei
        cur.execute("INSERT INTO %s.factura_linii (factura_id, descriere, um, cantitate, pret_unitar, cota_tva) "
                    "VALUES (%%s, 'probă AC683', 'buc', 1, 1000, 21)" % sch, (r[0],))
    cur.execute("UPDATE %s.firma_profil SET notificari_scadenta_activ = true WHERE id = 1" % sch)
    return {"schema": sch, "cui": T19_CUI, "client_id": cid, "factura_id": r[0], "data_scadenta": scad.isoformat(),
            "data_fixa": DATA_REF.isoformat(), "prag": PRAG}


def t19_emite(schema):
    """Emiterea reală pe data fixă, cu transportul capturat în proces (nicio trimitere)."""
    from core import notificari_scadenta, observare
    capturate = []
    orig = observare.trimite_email_html

    def captura(catre, subiect, corp, **k):
        capturate.append({"catre": catre, "subiect": subiect})
        return True

    observare.trimite_email_html = captura
    try:
        rez = notificari_scadenta.emite_pentru_firma(schema, azi=DATA_REF)
    finally:
        observare.trimite_email_html = orig
    return rez, capturate


def numara(cur, ident):
    """Cifrele din SQL, regenerate din date (nu din JSON)."""
    a, b = ident["T16"], ident["T19"]
    cur.execute("SELECT count(*) FROM %s.pontaj WHERE salariat_id = %%s AND zi = %%s AND stare = 'delegatie'" % a["schema"],
                (a["salariat_id"], a["zi"]))
    p = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM %s.facturi WHERE serie = %%s AND numar = %%s" % b["schema"], (SERIE, NUMAR))
    f = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM %s.notificari_scadenta WHERE factura_id = %%s AND prag = %%s" % b["schema"], (b["factura_id"], PRAG))
    n = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM %s.clienti WHERE nume = %%s" % b["schema"], (PARTENER,))
    c = cur.fetchone()[0]
    return {"pontaj_delegatie": p, "factura_t19": f, "notificari_prag_7": n, "partener": c}


def main(a):
    db.init_pool()
    if len(a) == 2 and a[0] == "--verifica":
        ident = json.load(open(a[1], encoding="utf-8"))
        with db.get_conn() as conn, conn.cursor() as cur:
            _refuza_in_afara_copiei(cur)
            sql = numara(cur, ident)
        dif = {k: (ident["cifre"].get(k), v) for k, v in sql.items() if ident["cifre"].get(k) != v}
        print(json.dumps({"sql": sql, "json": ident["cifre"], "diferente": dif}, ensure_ascii=False))
        return 1 if dif else 0
    if len(a) != 2 or a[0] != "--iesire":
        print(__doc__)
        return 2
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            _refuza_in_afara_copiei(cur)
            ident = {"T16": t16(cur), "T19": t19_date(cur)}
        conn.commit()
    rez, capturate = t19_emite(ident["T19"]["schema"])
    ident["T19"]["emitere"] = rez
    ident["T19"]["email_capturate"] = capturate
    with db.get_conn() as conn, conn.cursor() as cur:
        ident["cifre"] = numara(cur, ident)
    json.dump(ident, open(a[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(ident, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
