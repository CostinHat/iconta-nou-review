# -*- coding: utf-8 -*-
"""core/contracte_api.py — F147: generare contracte din sabloane (mail-merge).

Firma isi scrie propriul text de contract cu marcaje {{...}}; generarea completeaza datele
partenerului (din clienti) + firmei (firma_profil) si scoate PDF (tiparul adeverinta.py,
DS cap.7 reportlab). NU autoram continut legal. Contractul NU se stocheaza (doar descarcare).
Vocabular de marcaje FIX, verificat la scriere (previne marcaje orfane). Vezi DECIZII.md 17.07.
"""
import re
from io import BytesIO
from datetime import date
from psycopg2.extras import RealDictCursor
from core.pdf_fonturi import init_fonturi, font
from core import chei_unice as _chei   # [lotul 10, C73 / U2] numele dublat -> NUME_EXISTA și la cursă, nu 500

# Vocabular FIX de marcaje (marcaj -> descriere pentru UI). Un marcaj in afara listei =
# orfan (ramane necompletat) -> se respinge la scrierea sablonului.
MARCAJE = {
    "partener_nume": "Numele partenerului",
    "partener_cui": "CUI / CNP partener",
    "partener_adresa": "Adresa partenerului",
    "partener_email": "Email partener",
    "partener_telefon": "Telefon partener",
    "firma_nume": "Numele firmei",
    "firma_cui": "CUI firma",
    "firma_adresa": "Adresa firmei",
    "reprezentant": "Reprezentantul firmei",
    "data": "Data curenta (zz.ll.aaaa)",
}

_MARCAJ_RX = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def _marcaje_folosite(text):
    return set(_MARCAJ_RX.findall(text or ""))


def lista_sabloane(conn, schema):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"SELECT id, nume, continut FROM {schema}.contracte_sabloane ORDER BY nume")
        return [{"id": r["id"], "nume": r["nume"], "continut": r["continut"]} for r in cur.fetchall()]


def salveaza_sablon(conn, schema, sablon_id, nume, continut, creat_de):
    """Creeaza (sablon_id None) sau actualizeaza un sablon. Vocabular verificat: orice marcaj
    necunoscut -> MARCAJ_INVALID. Nume unic -> NUME_EXISTA. Coduri: NUME_GOL/CONTINUT_GOL."""
    nume = (nume or "").strip()
    continut = (continut or "").strip()
    # [440, comanda Costin 11.1 pct.16] numele, textul și TOATE marcajele necunoscute se judecă deodată (`ErorileFormularului`), fiecare
    # lângă câmpul ei din editor (`c-nume`, `c-continut`); `cod` rămâne codul primei probleme (contractul vechi al refuzului)
    from core.erori import ErorileFormularului as _Erori
    er, coduri = _Erori("Șablonul nu s-a salvat"), []
    if not nume:
        er.camp("c-nume", "Scrie numele șablonului."); coduri.append("NUME_GOL")
    if not continut:
        er.camp("c-continut", "Scrie textul contractului."); coduri.append("CONTINUT_GOL")
    necunoscute = sorted(_marcaje_folosite(continut) - set(MARCAJE))
    for m in necunoscute:   # fiecare marcaj necunoscut, cu textul lui
        er.camp("c-continut", "Marcajul {{%s}} nu e în lista „Marcaje disponibile”: ar rămâne necompletat în contract." % m)
    if necunoscute:
        coduri.append("MARCAJ_INVALID")
    if er:
        return dict(er.detaliu(), ok=False, cod=coduri[0], marcaje=necunoscute)
    # [lotul 10, C73 / U2] numele dublat îl refuză baza (`contracte_sabloane_nume_unic`), prin helperul comun: ACELAȘI cod NUME_EXISTA
    # la a doua salvare și la cursa dintre două salvări simultane. Verificarea prealabilă de dinainte (`SELECT`, apoi scrierea) ținea
    # numai cererile una după alta; în cursă, a doua cădea cu 500.
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        try:
            with _chei.refuza_dublura(cur, ("contracte_sabloane_nume_unic",), lambda cur, e: _chei.CheieDublata("NUME_EXISTA", nume)):
                if sablon_id:
                    cur.execute(f"UPDATE {schema}.contracte_sabloane SET nume=%s, continut=%s WHERE id=%s RETURNING id",
                                (nume, continut, sablon_id))
                    row = cur.fetchone()
                else:
                    cur.execute(f"INSERT INTO {schema}.contracte_sabloane (nume, continut, creat_de) "
                                f"VALUES (%s,%s,%s) RETURNING id", (nume, continut, creat_de))
                    row = cur.fetchone()
        except _chei.CheieDublata:
            return {"ok": False, "cod": "NUME_EXISTA"}
        if not row:
            return {"ok": False, "cod": "INEXISTENT"}
        return {"ok": True, "id": row["id"]}


def sterge_sablon(conn, schema, sablon_id):
    with conn.cursor() as cur:
        cur.execute(f"DELETE FROM {schema}.contracte_sabloane WHERE id=%s", (sablon_id,))
        return {"ok": cur.rowcount > 0}


def _date_firma(conn, schema):
    with conn.cursor() as cur:
        # [R66 (c)] contractul tipareste numele administratorului; fara el nu se produce
        from core import firma_profil_api as _fpa
        _fpa.cere_administrator(conn, "Contractul de muncă")
        cur.execute(f"SELECT nume, cui, adresa, patron_nume, declarant_nume FROM {schema}.firma_profil WHERE id=1")
        f = cur.fetchone() or (None,) * 5
    return {"firma_nume": f[0] or "", "firma_cui": f[1] or "", "firma_adresa": f[2] or "",
            "reprezentant": f[3] or f[4] or ""}


def _date_partener(conn, schema, client_id, manual):
    """Datele partenerului: din clienti (daca client_id) suprascrise de campurile manuale."""
    d = {"partener_nume": "", "partener_cui": "", "partener_adresa": "",
         "partener_email": "", "partener_telefon": ""}
    if client_id:
        with conn.cursor() as cur:
            cur.execute(f"SELECT nume, cui, adresa, email, telefon FROM {schema}.clienti WHERE id=%s",
                        (client_id,))
            c = cur.fetchone()
        if c:
            d.update({"partener_nume": c[0] or "", "partener_cui": c[1] or "",
                      "partener_adresa": c[2] or "", "partener_email": c[3] or "",
                      "partener_telefon": c[4] or ""})
    for k in list(d):
        v = (manual or {}).get(k)
        if v:
            d[k] = v
    return d


def partener_eligibil(conn, schema, client_id, manual=None):
    """[17.5-Z2, AC812] Contractul se generează numai pentru un partener: un client al firmei (`client_id` din lista ei de clienți) sau
    un partener scris de mână, cu denumire. Altfel refuz motivat (ValueError -> 422), înaintea PDF-ului: un contract fără partener nu e
    un document de dat clientului."""
    if client_id not in (None, ""):
        try:
            cid = int(client_id)
        except (TypeError, ValueError):
            raise ValueError("Partenerul ales nu e un client al firmei: alege-l din lista clienților.")
        with conn.cursor() as cur:
            cur.execute(f"SELECT 1 FROM {schema}.clienti WHERE id = %s", (cid,))
            if not cur.fetchone():
                raise ValueError("Partenerul ales nu e în lista clienților firmei: alege-l din listă sau adaugă-l în Clienți.")
        return
    if str((manual or {}).get("partener_nume") or "").strip():
        return
    raise ValueError("Alege partenerul (clientul) contractului: fără el contractul nu se generează.")


def _completeaza(text, date_dict):
    return _MARCAJ_RX.sub(lambda m: str(date_dict.get(m.group(1), m.group(0))), text)


def genereaza_pdf(conn, schema, sablon_id, corp):
    """Genereaza PDF-ul contractului. corp: {client_id?, partener?{...}}. Intoarce bytes,
    sau None daca sablonul nu exista."""
    with conn.cursor() as cur:
        cur.execute(f"SELECT nume, continut FROM {schema}.contracte_sabloane WHERE id=%s", (sablon_id,))
        row = cur.fetchone()
    if not row:
        return None
    _nume, continut = row
    partener_eligibil(conn, schema, corp.get("client_id"), corp.get("partener"))
    date_dict = {}
    date_dict.update(_date_firma(conn, schema))
    date_dict.update(_date_partener(conn, schema, corp.get("client_id"), corp.get("partener")))
    date_dict["data"] = "%02d.%02d.%04d" % (date.today().day, date.today().month, date.today().year)
    text = _completeaza(continut, date_dict)

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    init_fonturi()
    fr, fb = font("sans")
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title=str(_nume or "Contract"), author="iConta")   # [05.10.2026] fără titlu: „(anonymous)”
    S = getSampleStyleSheet()
    p = ParagraphStyle("p", parent=S["Normal"], fontName=fr, fontSize=11, leading=17)
    from xml.sax.saxutils import escape as _esc
    el = []
    for linie in text.split("\n"):
        if linie.strip():
            el.append(Paragraph(_esc(linie), p))
        else:
            el.append(Spacer(1, 6 * mm))
    doc.build(el)
    return buf.getvalue()
