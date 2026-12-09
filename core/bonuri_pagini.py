# -*- coding: utf-8 -*-
"""core/bonuri_pagini.py — [17.5-K1, AC518 / AC520] paginile unui document de bonuri (PDF scanat sau poză) și bonurile de pe fiecare pagină.
Sesizarea 3577/1 și /3: „Clienții ne trimit bonurile scanate ca PDF, câte o pagină cu mai multe bonuri”; „O pagină scanată cu 5–6 bonuri dă
«Nu s-a putut citi bonul»”.

- PDF -> o imagine pe pagină, în ordine (pdftoppm, 150 dpi); PDF deteriorat sau protejat cu parolă = refuz explicat, nimic salvat.
- Separarea: pe pagina micșorată, cerneala (pixelii închiși) se „îngroașă” cu o fereastră de câțiva milimetri, iar grupurile despărțite de
  spațiu gol sunt bonurile; fiecare se decupează din pagina întreagă, cu o margine. Un singur grup = un singur bon (pagina rămâne întreagă).
  Separarea e o propunere: contabilul o vede, o corectează (scoate un decupaj, ține pagina întreagă) și abia apoi trimite bonurile la citire.
Nimic de aici nu scrie în bază."""
import base64
import io
import os
import subprocess
import tempfile

from core import erori as _erori

DPI = 150
MAX_PAGINI = 20
#: latura paginii micșorate pe care se caută bonurile (px) și fereastra de „îngroșare” a cernelii (px pe pagina micșorată ≈ 4 mm la A4)
LATIME_CAUTARE = 420
INGROSARE = 5
#: abaterea de la tonul fondului de la care un pixel e conținut (hârtie, text)
PRAG_FOND = 18
#: un grup mai mic decât atât din pagină nu e un bon (o pată, un număr de pagină)
ARIE_MINIMA = 0.012
MARGINE = 12


def e_pdf(continut):
    return bool(continut) and continut[:5] == b"%PDF-"


def pagini_pdf(continut):
    """PDF -> [octeții PNG ai fiecărei pagini], în ordine. Refuz explicat: PDF protejat, deteriorat sau fără pagini."""
    try:
        import pypdf
        r = pypdf.PdfReader(io.BytesIO(continut))
        if r.is_encrypted:
            raise _erori.DateInvalide("PDF-ul e protejat cu parolă: bonurile din el nu se pot citi. Salvează-l din nou fără parolă (sau "
                                      "trimite pozele bonurilor) și încearcă din nou. Nimic nu s-a salvat.")
        n = len(r.pages)
    except _erori.EroareDeDomeniu:
        raise
    except Exception:   # noqa: BLE001 — structura PDF stricată: refuzul numit de mai jos
        raise _erori.DateInvalide("PDF-ul e deteriorat și nu se poate citi. Scanează documentul din nou sau trimite pozele bonurilor. "
                                  "Nimic nu s-a salvat.")
    if n < 1:
        raise _erori.DateInvalide("PDF-ul n-are nicio pagină. Nimic nu s-a salvat.")
    if n > MAX_PAGINI:
        raise _erori.CerereGresita("PDF-ul are %d pagini; se citesc cel mult %d odată. Împarte-l și trimite-l pe bucăți." % (n, MAX_PAGINI))
    with tempfile.TemporaryDirectory() as d:
        cale = os.path.join(d, "doc.pdf")
        open(cale, "wb").write(continut)
        try:
            p = subprocess.run(["pdftoppm", "-r", str(DPI), "-png", cale, os.path.join(d, "p")], capture_output=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            p = None
        fisiere = sorted(f for f in os.listdir(d) if f.startswith("p") and f.endswith(".png"))
        if p is None or p.returncode != 0 or len(fisiere) != n:
            raise _erori.DateInvalide("PDF-ul nu s-a putut transforma în imagini (deteriorat sau protejat). Scanează-l din nou sau trimite "
                                      "pozele bonurilor. Nimic nu s-a salvat.")
        fisiere.sort(key=lambda f: int("".join(c for c in f if c.isdigit()) or 0))
        return [open(os.path.join(d, f), "rb").read() for f in fisiere]


def separa(imagine_png):
    """Casetele bonurilor de pe o pagină: [(x0, y0, x1, y1)] în pixelii paginii, de sus în jos și de la stânga la dreapta. Un singur grup ->
    o casetă (pagina întreagă, bonul e unic)."""
    from PIL import Image
    im = Image.open(io.BytesIO(imagine_png)).convert("L")
    W, H = im.size
    f = LATIME_CAUTARE / float(W)
    w, h = LATIME_CAUTARE, max(1, int(H * f))
    mic = im.resize((w, h), Image.BOX)
    px = mic.load()
    # fondul scanării = tonul cel mai des întâlnit; „conținut” = orice se abate de la el (hârtia albă a bonului pe fond gri, cerneala pe fond alb)
    hist = mic.histogram()
    fond = max(range(256), key=lambda v: hist[v])
    cerneala = [[abs(px[x, y] - fond) > PRAG_FOND for x in range(w)] for y in range(h)]
    # integrala cernelii -> „îngroșarea”: o celulă e plină dacă fereastra ei are cerneală
    I = [[0] * (w + 1) for _ in range(h + 1)]
    for y in range(h):
        s = 0
        rI, rS = I[y + 1], I[y]
        rc = cerneala[y]
        for x in range(w):
            s += rc[x]
            rI[x + 1] = rS[x + 1] + s
    k = INGROSARE
    plin = [[False] * w for _ in range(h)]
    for y in range(h):
        y0, y1 = max(0, y - k), min(h, y + k + 1)
        for x in range(w):
            x0, x1 = max(0, x - k), min(w, x + k + 1)
            plin[y][x] = (I[y1][x1] - I[y0][x1] - I[y1][x0] + I[y0][x0]) > 0
    vazut = [[False] * w for _ in range(h)]
    casete = []
    for y in range(h):
        for x in range(w):
            if not plin[y][x] or vazut[y][x]:
                continue
            stiva, bx0, by0, bx1, by1, n = [(x, y)], x, y, x, y, 0
            vazut[y][x] = True
            while stiva:
                cx, cy = stiva.pop()
                n += 1
                bx0, by0, bx1, by1 = min(bx0, cx), min(by0, cy), max(bx1, cx), max(by1, cy)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and plin[ny][nx] and not vazut[ny][nx]:
                        vazut[ny][nx] = True
                        stiva.append((nx, ny))
            if (bx1 - bx0 + 1) * (by1 - by0 + 1) >= ARIE_MINIMA * w * h:
                casete.append((bx0, by0, bx1, by1))
    if len(casete) <= 1:
        return [(0, 0, W, H)]
    out = []
    for bx0, by0, bx1, by1 in casete:
        out.append((max(0, int(bx0 / f) - MARGINE), max(0, int(by0 / f) - MARGINE), min(W, int((bx1 + 1) / f) + MARGINE),
                    min(H, int((by1 + 1) / f) + MARGINE)))
    out.sort(key=lambda c: (round(c[1] / (H / 6.0)), c[0]))   # pe rânduri (o șesime de pagină), apoi de la stânga
    return out


def _jpeg(im, latura=1600):
    im = im.convert("RGB")
    if max(im.size) > latura:
        r = latura / float(max(im.size))
        im = im.resize((int(im.size[0] * r), int(im.size[1] * r)))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def previzualizare(continut, nume_fisier=""):
    """Documentul (PDF sau imagine) -> {"pagini": [{nr, bonuri: [{cheie, caseta, imagine (data:URL JPEG)}], intreaga}]}. Nimic scris."""
    from PIL import Image
    from core import common as _common
    if e_pdf(continut):
        imagini = pagini_pdf(continut)
    else:
        if not _common.tip_imagine(continut):
            raise _erori.DateInvalide("«%s» nu e o imagine sau un PDF: se primesc poze (JPEG, PNG, GIF, WEBP) sau PDF-uri scanate."
                                      % (nume_fisier or "fișierul trimis"))
        imagini = [continut]
    pagini = []
    for nr, png in enumerate(imagini, 1):
        im = Image.open(io.BytesIO(png))
        casete = separa(png)
        bonuri = []
        for i, c in enumerate(casete, 1):
            bonuri.append({"cheie": "p%db%d" % (nr, i), "caseta": list(c),
                           "imagine": "data:image/jpeg;base64," + base64.b64encode(_jpeg(im.crop(c))).decode()})
        pagini.append({"nr": nr, "bonuri": bonuri, "intreaga": "data:image/jpeg;base64," + base64.b64encode(_jpeg(im)).decode()})
    return {"pagini": pagini, "bonuri": sum(len(p["bonuri"]) for p in pagini)}
