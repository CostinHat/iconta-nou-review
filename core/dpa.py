# -*- coding: utf-8 -*-
"""core/dpa.py — [17.5-Z28, P8, AC1057] Acordul de prelucrare a datelor (DPA) dintre cabinet și iConta.eu, încheiat în aplicație.

Deciziile arhitectului (28.12.2026, E):
  1) exemplarul în vigoare este docs/lansare/DPA_CABINET.md, versiunea 1.0 (proiectul 1.1, la avocat, nu intră);
  2) semnarea este electronică în aplicație: modelul completat cu datele cabinetului, reprezentantul declară că are dreptul să îl încheie
     și îl acceptă; PDF-ul rezultat, cu versiunea, data (a serverului), persoana și amprenta, se păstrează și se descarcă de cabinet și de
     administratorul platformei;
  3) la cabinetele existente (`dpa_cerut = 'existent'`, scris de migrare) ecranul de acceptare oprește numai șeful de cabinet (exportul,
     Termenii și suportul rămân accesibile), ceilalți lucrează mai departe; la cabinetele noi (`'nou'`, scris la înregistrare) nimeni nu
     lucrează cu datele firmelor înainte de acceptare.
Fără acceptare retroactivă: data e cea a serverului la acceptare; o acceptare existentă pentru versiunea în vigoare nu se rescrie.
Cabinetul de test al platformei (`de_test`, marcat în Admin) nu e oprit: nu prelucrează date ale unui client sub un acord.
LIMITĂ DECLARATĂ: un cabinet creat altfel decât prin înregistrare (fixture de test) are `dpa_cerut` NULL și nu e oprit; garda
core/test_dpa_17_5_Z28.py cere ca singura scriere în public.accounting_firms din aplicație să fie înregistrarea, care pune «nou»."""
import hashlib
import io
import os
import re

from core import erori as _erori

VERSIUNE = "1.0"
MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "lansare", "DPA_CABINET.md")
DECLARATIE = ("Declar că am dreptul să închei acest acord în numele cabinetului și îl accept, în versiunea %s, completat cu datele "
              "cabinetului de mai sus.")

#: căile pe care șeful de cabinet le folosește și înainte de acceptare: autentificarea, contul propriu, acordul, exportul, Termenii,
#: suportul, abonamentul, notificările. Restul (firmele, declarațiile, documentele) așteaptă acceptarea.
CAI_LIBERE = ("/auth/", "/public/", "/ghid", "/static/", "/ajutor/", "/favicon", "/robots.txt", "/sitemap", "/deschide/",
              "/cabinet/dpa", "/cabinet/suport", "/cabinet/abonament", "/gdpr/export-cabinet", "/gdpr/cerere-stergere",
              "/eu/drepturi", "/eu/anunturi", "/eu/inceput", "/eu/notificari", "/eu/telefon", "/eu/profil", "/eu/schimba-parola",
              "/eu/permisiuni", "/eu/cabinet", "/notificari/contor", "/cont/bun-venit-vazut")

MESAJ_SEF = ("Înainte de a lucra cu datele firmelor, acceptă Acordul de prelucrare a datelor (DPA) din fereastra «Acord de prelucrare a "
             "datelor». Până atunci poți descărca exportul, citi Termenii și scrie la suport.")
MESAJ_ECHIPA = ("Șeful cabinetului nu a acceptat încă Acordul de prelucrare a datelor (DPA). Până atunci nu se lucrează cu datele "
                "firmelor; cere-i să intre în aplicație și să îl accepte.")


def cale_libera(cale):
    """PURĂ. True dacă `cale` (calea cererii) se folosește și fără acord acceptat."""
    return cale == "/" or any(cale == c.rstrip("/") or cale.startswith(c) for c in CAI_LIBERE)


def text_model():
    with io.open(MODEL, encoding="utf-8") as f:
        return f.read()


def _corp_contract(model):
    """Contractul propriu-zis: de la «## 1. Părțile» la sfârșit (statutul și circuitul sunt note despre document, nu clauze)."""
    i = model.find("## 1. Părțile")
    if i < 0:
        raise _erori.Conflict("Modelul acordului nu are secțiunea «1. Părțile»: acordul nu se poate încheia.")
    return model[i:]


def _versiunea_din_model(model):
    m = re.search(r"\*\*Model, versiunea ([0-9.]+)", model)
    return m.group(1) if m else None


def date_cabinet(cur, cabinet_id):
    """Datele de facturare ale cabinetului (Abonament), cu numele cabinetului ca rezervă. -> dict."""
    cur.execute("""SELECT f.id, f.nume, a.denumire, a.cui, a.adresa, a.oras, a.judet
                   FROM public.accounting_firms f LEFT JOIN public.abonament_cabinet a ON a.cabinet_id = f.id WHERE f.id = %s""",
                (cabinet_id,))
    r = cur.fetchone()
    if r is None:
        raise _erori.Inexistent("Cabinetul nu există.")
    r = dict(r)
    sediu = ", ".join(x for x in (r.get("adresa"), r.get("oras"), r.get("judet")) if x)
    return {"denumire": (r.get("denumire") or r.get("nume") or "").strip(), "cui": (r.get("cui") or "").strip(), "sediu": sediu}


def completeaza(model, cab, persoana):
    """PURĂ. Contractul completat: rândul operatorului din «1. Părțile» primește denumirea, CUI-ul, sediul și reprezentantul."""
    corp = _corp_contract(model)
    gol = re.search(r"cabinetul de contabilitate …+ \(denumire, CUI, sediu, reprezentant\)", corp)
    if gol is None:
        raise _erori.Conflict("Modelul acordului nu are rândul de completat al operatorului: acordul nu se poate încheia.")
    date = "cabinetul de contabilitate %s, CUI %s, cu sediul în %s, reprezentat de %s" % (
        cab["denumire"] or "—", cab["cui"] or "—", cab["sediu"] or "—", persoana)
    return corp[:gol.start()] + date + corp[gol.end():]


def amprenta(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stare(cur, ctx):
    """Starea acordului pentru utilizatorul din `ctx`: {cerut, acceptat, versiune, poate_accepta, acceptare|None}."""
    cur.execute("""SELECT f.id, CASE WHEN f.de_test THEN NULL ELSE f.dpa_cerut END AS dpa_cerut, d.id AS acc_id, d.persoana, d.functie,
                          d.acceptat_la, d.pdf_sha256, d.model_sha256
                   FROM public.users u JOIN public.accounting_firms f ON f.id = u.accounting_firm_id
                   LEFT JOIN public.dpa_acceptari d ON d.cabinet_id = f.id AND d.versiune = %s WHERE u.id = %s""", (VERSIUNE, ctx["uid"]))
    r = cur.fetchone()
    if r is None:
        return {"cerut": False, "acceptat": False, "versiune": VERSIUNE, "poate_accepta": False, "acceptare": None}
    acc = None
    if r["acc_id"]:
        acc = {"id": r["acc_id"], "persoana": r["persoana"], "functie": r["functie"], "acceptat_la": r["acceptat_la"].isoformat(),
               "pdf_sha256": r["pdf_sha256"], "model_sha256": r["model_sha256"]}
    return {"cerut": r["dpa_cerut"] is not None, "acceptat": acc is not None, "versiune": VERSIUNE,
            "poate_accepta": ctx.get("rol") == "admin_firma", "acceptare": acc, "regim": r["dpa_cerut"]}


def refuz_pentru(cur, ctx):
    """Mesajul refuzului pentru o cerere spre datele firmelor, sau None dacă cererea trece (garda din main.py)."""
    if ctx.get("rol") in ("superadmin", "client") or ctx.get("preview"):
        return None
    cur.execute("""SELECT f.dpa_cerut, f.de_test, EXISTS (SELECT 1 FROM public.dpa_acceptari d WHERE d.cabinet_id = f.id AND d.versiune = %s) AS acc
                   FROM public.users u JOIN public.accounting_firms f ON f.id = u.accounting_firm_id WHERE u.id = %s""",
                (VERSIUNE, ctx["uid"]))
    r = cur.fetchone()
    # cabinetul de test al platformei (marcat în Admin, `de_test`) nu prelucrează date ale unui client sub un acord: nu e oprit
    if r is None or r["dpa_cerut"] is None or r["de_test"] or r["acc"]:
        return None
    if ctx.get("rol") == "admin_firma":
        return MESAJ_SEF
    return MESAJ_ECHIPA if r["dpa_cerut"] == "nou" else None


def previzualizare(cur, ctx, persoana=None):
    """Ce vede șeful înainte de acceptare: contractul completat, versiunea, amprenta textului afișat și declarația."""
    cabinet_id = ctx.get("firm")
    cab = date_cabinet(cur, cabinet_id)
    model = text_model()
    if _versiunea_din_model(model) != VERSIUNE:
        raise _erori.Conflict("Versiunea modelului din aplicație nu e cea în vigoare (%s): acordul nu se poate încheia acum. Scrie la "
                              "suport." % VERSIUNE)
    persoana = (persoana or _nume_utilizator(cur, ctx["uid"])).strip()
    text = completeaza(model, cab, persoana)
    return {"versiune": VERSIUNE, "cabinet": cab, "persoana": persoana, "text": text, "model_sha256": amprenta(text),
            "declaratie": DECLARATIE % VERSIUNE}


def _nume_utilizator(cur, uid):
    cur.execute("SELECT trim(coalesce(prenume, '') || ' ' || coalesce(nume, '')) AS n, email FROM public.users WHERE id = %s", (uid,))
    r = cur.fetchone()
    return (r["n"] or r["email"] or "").strip() if r else ""


def accepta(conn, ctx, versiune, model_sha256, functie, declar):
    """Acceptarea: numai șeful de cabinet, cu declarația bifată, pe textul pe care l-a văzut (amprenta) și pe versiunea în vigoare. Sub
    blocarea cabinetului: două sesiuni sau două clicuri dau o singură acceptare; a doua primește acceptarea existentă. -> dict acceptare."""
    if ctx.get("rol") != "admin_firma":
        raise _erori.FaraDrept("Acordul îl acceptă numai șeful cabinetului.")
    if declar is not True:
        raise _erori.DateInvalide("Bifează declarația că ai dreptul să închei acordul în numele cabinetului.")
    functie = (functie or "").strip()
    if not functie:
        raise _erori.DateInvalide("Scrie funcția ta în cabinet (de exemplu administrator).")
    if versiune != VERSIUNE:
        raise _erori.Conflict("Acordul s-a schimbat între timp (versiunea în vigoare e %s). Citește-l din nou și acceptă-l." % VERSIUNE)
    from psycopg2.extras import RealDictCursor
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("SELECT id FROM public.accounting_firms WHERE id = %s FOR UPDATE", (ctx["firm"],))
        cur.execute("SELECT * FROM public.dpa_acceptari WHERE cabinet_id = %s AND versiune = %s", (ctx["firm"], VERSIUNE))
        exista = cur.fetchone()
        if exista:
            conn.commit()
            return _iesire(exista, deja=True)
        p = previzualizare(cur, ctx)
        if p["model_sha256"] != model_sha256:
            raise _erori.Conflict("Textul acordului s-a schimbat între afișare și trimitere. Citește-l din nou și acceptă-l.")
        cur.execute("SELECT now() AS acum")
        acum = cur.fetchone()["acum"]
        pdf = genereaza_pdf(p, functie, acum)
        cur.execute("""INSERT INTO public.dpa_acceptari (cabinet_id, user_id, persoana, email, functie, versiune, model_sha256, pdf, pdf_sha256,
                       acceptat_la) SELECT %s, u.id, %s, u.email, %s, %s, %s, %s, %s, %s FROM public.users u WHERE u.id = %s RETURNING *""",
                    (ctx["firm"], p["persoana"], functie, VERSIUNE, p["model_sha256"], pdf, hashlib.sha256(pdf).hexdigest(), acum, ctx["uid"]))
        r = cur.fetchone()
    conn.commit()
    return _iesire(r)


def _iesire(r, deja=False):
    return {"id": r["id"], "versiune": r["versiune"], "persoana": r["persoana"], "functie": r["functie"], "email": r["email"],
            "acceptat_la": r["acceptat_la"].isoformat(), "model_sha256": r["model_sha256"], "pdf_sha256": r["pdf_sha256"], "deja": deja}


def pdf_acceptare(cur, cabinet_id, versiune=VERSIUNE):
    """(nume_fișier, bytes) ale exemplarului acceptat al cabinetului, sau None."""
    cur.execute("SELECT pdf, acceptat_la FROM public.dpa_acceptari WHERE cabinet_id = %s AND versiune = %s", (cabinet_id, versiune))
    r = cur.fetchone()
    if r is None:
        return None
    return "acord_prelucrare_v%s_cabinet_%s.pdf" % (versiune, cabinet_id), bytes(r["pdf"])


def fapt_fisa(cur, cabinet_id):
    """Rândul din fișa cabinetului (Admin): (text, acceptat?)."""
    cur.execute("""SELECT f.dpa_cerut, d.versiune, d.persoana, d.functie, d.acceptat_la FROM public.accounting_firms f
                   LEFT JOIN public.dpa_acceptari d ON d.cabinet_id = f.id AND d.versiune = %s WHERE f.id = %s""", (VERSIUNE, cabinet_id))
    r = cur.fetchone()
    if r is None or (r["dpa_cerut"] is None and r["versiune"] is None):
        return "nu se cere (cabinet creat în afara înregistrării)", False
    if r["versiune"] is None:
        return "neacceptat (versiunea %s)" % VERSIUNE, False
    from core.pdf_util import data_ro
    return "versiunea %s, acceptat la %s de %s (%s)" % (r["versiune"], data_ro(r["acceptat_la"].date()), r["persoana"], r["functie"]), True


def genereaza_pdf(p, functie, acum):
    """PDF-ul exemplarului acceptat: contractul completat, apoi declarația, persoana, funcția, data serverului și amprenta textului."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from xml.sax.saxutils import escape
    from core.pdf_fonturi import init_fonturi, font
    init_fonturi()
    fr, fb = font("sans")
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="Acord de prelucrare a datelor, versiunea %s" % p["versiune"], author="iConta.eu")
    S = getSampleStyleSheet()
    norm = ParagraphStyle("n", parent=S["Normal"], fontName=fr, fontSize=9.5, leading=13)
    tit = ParagraphStyle("t", parent=norm, fontName=fb, fontSize=13, leading=17)
    sub = ParagraphStyle("s", parent=norm, fontName=fb, fontSize=10.5, leading=14)
    el = [Paragraph("Contract de împuternicire (DPA) — cabinet ↔ iConta.eu, versiunea %s" % escape(p["versiune"]), tit), Spacer(1, 4 * mm)]

    def _inline(t):
        return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(t))
    for linie in p["text"].split("\n"):
        linie = linie.rstrip()
        if not linie or linie.startswith("|---"):
            continue
        if linie.startswith("## "):
            el += [Spacer(1, 2 * mm), Paragraph(_inline(linie[3:]), sub)]
        elif linie.startswith("|"):
            el.append(Paragraph(_inline(" · ".join(c.strip() for c in linie.strip("|").split("|"))), norm))
        elif linie.startswith("- "):
            el.append(Paragraph("• " + _inline(linie[2:]), norm))
        else:
            el.append(Paragraph(_inline(linie), norm))
    from core.pdf_util import data_ro
    el += [Spacer(1, 6 * mm), Paragraph("Acceptare electronică în aplicația iConta.eu", sub),
           Paragraph(escape(p["declaratie"]), norm),
           Paragraph("Reprezentantul cabinetului: %s, %s" % (escape(p["persoana"]), escape(functie)), norm),
           Paragraph("Data și ora acceptării (serverul iConta.eu): %s, %s" % (data_ro(acum.date()), acum.strftime("%H:%M:%S %z")), norm),
           Paragraph("Amprenta SHA-256 a textului acceptat: %s" % p["model_sha256"], norm)]
    doc.build(el)
    return buf.getvalue()
