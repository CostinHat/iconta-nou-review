# -*- coding: utf-8 -*-
"""core/test_k1_bonuri.py — testele de serviciu 17.5-K1 pentru Bonuri și chitanțe: AC518 (PDF scanat -> o imagine pe pagină, refuzul PDF-ului
deteriorat sau protejat), AC520 (separarea a cinci / șase bonuri de pe o pagină; un bon rămâne unul), AC521 (dublura bonului față de factura
primită și de bonurile contate). Paginile sunt sintetice (fără date reale), făcute aici; dublurile se caută într-o schemă efemeră, anulată.
"""
import datetime
import io
import os
from decimal import Decimal

import psycopg2
import pytest

from core import tenant_provisioning as _tprov

POZITII = [(60, 60), (680, 80), (90, 640), (700, 700), (120, 1240), (720, 1260)]
ROTIRI = (0, 90, 0, 0, 180, 0)


def _bon(n):
    from PIL import Image, ImageDraw, ImageFont
    b = Image.new("L", (300, 420), 255)
    d = ImageDraw.Draw(b)
    f = ImageFont.load_default()
    for i, r in enumerate(["SC PROBA K1 SRL", "BON FISCAL", "MARKER K1-%d" % n, "TOTAL %0.2f" % (10.0 * n + 0.5), "23.11.2026"]):
        d.text((20, 30 + i * 40), r, fill=0, font=f)
    for y in range(340, 400, 6):
        d.line((20, y, 280, y), fill=0)
    return b


def _pagina(n_bonuri, rot=ROTIRI):
    from PIL import Image
    p = Image.new("L", (1240, 1754), 225)
    for i in range(n_bonuri):
        p.paste(_bon(i + 1).rotate(rot[i], expand=True, fillcolor=225), POZITII[i])
    return p


def _png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def _pdf(*pagini):
    from PIL import Image
    Image.init()
    b = io.BytesIO()
    rgb = [p.convert("RGB") for p in pagini]
    rgb[0].save(b, "PDF", save_all=True, append_images=rgb[1:], resolution=150)
    return b.getvalue()


# ── AC520 · separarea ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("n", [5, 6])
def test_ac520_cinci_si_sase_bonuri_se_separa_fiecare_cu_markerul_lui(n):
    from core import bonuri_pagini as bp
    casete = bp.separa(_png(_pagina(n)))
    assert len(casete) == n
    for (x, y) in POZITII[:n]:                                  # fiecare bon (colțul lui) e într-un singur decupaj
        assert sum(1 for (x0, y0, x1, y1) in casete if x0 <= x + 40 <= x1 and y0 <= y + 40 <= y1) == 1


def test_ac520_un_bon_unic_ramane_unic():
    from core import bonuri_pagini as bp
    assert len(bp.separa(_png(_pagina(1)))) == 1


# ── AC518 · PDF-ul scanat ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_ac518_pdf_cu_doua_pagini_da_doua_imagini_in_ordine():
    from core import bonuri_pagini as bp
    pagini = bp.pagini_pdf(_pdf(_pagina(1), _pagina(5)))
    assert len(pagini) == 2
    assert [len(bp.separa(p)) for p in pagini] == [1, 5]       # ordinea paginilor se păstrează


def test_ac518_pdf_deteriorat_sau_protejat_se_refuza_cu_explicatie():
    import pypdf
    from core import bonuri_pagini as bp, erori
    with pytest.raises(erori.DateInvalide, match="deteriorat"):
        bp.pagini_pdf(_pdf(_pagina(1))[:400])
    w = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(_pdf(_pagina(1)))))
    w.encrypt("parola-proba")
    b = io.BytesIO()
    w.write(b)
    with pytest.raises(erori.DateInvalide, match="parolă"):
        bp.pagini_pdf(b.getvalue())


def test_ac518_previzualizarea_numeste_pagina_si_bonurile():
    from core import bonuri_pagini as bp
    r = bp.previzualizare(_pdf(_pagina(6)), "scan.pdf")
    assert r["bonuri"] == 6 and [p["nr"] for p in r["pagini"]] == [1]
    assert all(b["imagine"].startswith("data:image/jpeg;base64,") for b in r["pagini"][0]["bonuri"])


# ── AC521 · dublura ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def schema():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("fără DATABASE_URL")
    try:
        c = psycopg2.connect(url)
    except Exception as e:   # noqa: BLE001
        pytest.skip("baza de test indisponibilă: %s" % e)
    s = "efemer_k1_bonuri"
    try:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % s)
            cur.execute(_tprov.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), s))
            cur.execute('SET search_path TO "%s", public' % s)
        yield c, s
    finally:
        c.rollback()
        c.close()


ZI = datetime.date(2026, 11, 23)


def test_ac521_factura_validata_al_aceluiasi_furnizor_e_dublura_sigura(schema):
    from core import factura_primita_dublura as fd
    c, s = schema
    with c.cursor() as cur:
        cur.execute(f"INSERT INTO {s}.facturi (directie, numar, tert_nume, tert_cui, data_emitere, total, status) "
                    "VALUES ('primita', 'TEST1', 'Furnizor Proba', 'RO40000013', %s, 121.00, 'validata') RETURNING id", (ZI,))
        fid = cur.fetchone()[0]
        sigure, ambigue = fd.dubluri_bon(cur, s, 0, "40000013", ZI, Decimal("121.00"))
        assert [x["id"] for x in sigure] == [fid] and ambigue == []
        assert fd.dubluri_bon(cur, s, 0, "RO18547290", ZI, Decimal("121.00")) == ([], [])     # alt furnizor: nicio potrivire
        assert fd.dubluri_bon(cur, s, 0, "40000013", ZI, Decimal("121.50")) == ([], [])       # alt total
        sigure, ambigue = fd.dubluri_bon(cur, s, 0, None, ZI, Decimal("121.00"))              # furnizorul bonului necitit
        assert sigure == [] and [x["id"] for x in ambigue] == [fid]
