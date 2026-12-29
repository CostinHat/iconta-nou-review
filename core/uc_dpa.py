# -*- coding: utf-8 -*-
"""core/uc_dpa.py — [17.5-Z28, P8, AC1057] cazurile de folosire ale acordului de prelucrare (DPA): starea și textul de acceptat,
acceptarea, exemplarul PDF (cabinetul și administratorul platformei) și garda cererilor spre datele firmelor."""
from psycopg2.extras import RealDictCursor

from core import db, dpa as D, erori as _erori


def stare(ctx):
    """Starea acordului; pentru șeful unui cabinet care trebuie să accepte, și textul completat de citit."""
    with db.get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        s = D.stare(cur, ctx)
        if s["cerut"] and not s["acceptat"] and s["poate_accepta"]:
            s["de_acceptat"] = D.previzualizare(cur, ctx)
        conn.rollback()
    return s


def accepta(ctx, date):
    with db.get_conn() as conn:
        return D.accepta(conn, ctx, date.versiune, date.model_sha256, date.functie, date.declar)


def pdf_cabinet(ctx):
    if ctx.get("rol") == "client":
        raise _erori.FaraDrept("Acordul de prelucrare îl descarcă oamenii cabinetului.")
    with db.get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        r = D.pdf_acceptare(cur, ctx.get("firm"))
        conn.rollback()
    if r is None:
        raise _erori.Inexistent("Cabinetul nu a acceptat încă acordul de prelucrare.")
    return r


def pdf_admin(cabinet_id):
    with db.get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        r = D.pdf_acceptare(cur, cabinet_id)
        conn.rollback()
    if r is None:
        raise _erori.Inexistent("Cabinetul nu a acceptat încă acordul de prelucrare.")
    return r


def refuz(ctx):
    """Mesajul refuzului pentru o cerere spre datele firmelor, sau None (garda din main.py)."""
    with db.get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        r = D.refuz_pentru(cur, ctx)
        conn.rollback()
    return r
