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


#: [17.5-A4, AC520] latura pe care se caută contururile (ramele desenate și foile de hârtie ale bonurilor); cerneala se subțiază întâi pe
#: pagina întreagă (scrisul de un pixel dispare, ramele și foile rămân), ca un gol de câțiva pixeli între două rame să nu se închidă
LATIME_CONTUR = 640
#: [17.5-A4, AC520] fără contururi, blocurile de text din aceeași coloană despărțite de cel mult atât din lățimea paginii sunt același bon
#: (un bon tipărit în blocuri: antet, articole, total); coloanele alăturate rămân bonuri distincte
GOL_BLOC = 0.06
SUPRAPUNERE_COLOANA = 0.6


def _componente(binar, arie_minima):
    """Componentele conexe (4-vecini) ale pixelilor nenuli ai unei imagini «1»/«L» binare: [(x0, y0, x1, y1)] cu caseta cel puțin
    `arie_minima` (fracțiune din pagină)."""
    w, h = binar.size
    pline = [i for i, v in enumerate(binar.convert("L").tobytes()) if v]
    plin = set(pline)
    vazut = set()
    casete = []
    for start in pline:
        if start in vazut:
            continue
        vazut.add(start)
        stiva = [start]
        bx0, by0, bx1, by1 = w, h, -1, -1
        while stiva:
            i = stiva.pop()
            y, x = divmod(i, w)
            bx0, by0, bx1, by1 = min(bx0, x), min(by0, y), max(bx1, x), max(by1, y)
            for j in ((i + 1) if x + 1 < w else -1, (i - 1) if x > 0 else -1, i + w if y + 1 < h else -1, i - w if y > 0 else -1):
                if j >= 0 and j in plin and j not in vazut:
                    vazut.add(j)
                    stiva.append(j)
        if (bx1 - bx0 + 1) * (by1 - by0 + 1) >= arie_minima * w * h:
            casete.append((bx0, by0, bx1, by1))
    return casete


def _contururi(im, fond):
    """Contururile bonurilor de pe pagină, în pixelii paginii: rame desenate sau foi de hârtie distincte de fond. Conținutul unui contur
    (scrisul, codul de bare din interiorul lui) nu e alt contur."""
    from PIL import Image, ImageFilter
    W, H = im.size
    continut = im.point(lambda v: 255 if abs(v - fond) > PRAG_FOND else 0)
    subtire = continut.filter(ImageFilter.MinFilter(3))          # scrisul de un pixel dispare; ramele și foile rămân
    f = min(1.0, LATIME_CONTUR / float(W))
    mic = subtire.resize((max(1, int(W * f)), max(1, int(H * f))), Image.BOX).point(lambda v: 255 if v >= 128 else 0) if f < 1 else subtire
    casete = [(int(x0 / f), int(y0 / f), min(W, int((x1 + 1) / f)), min(H, int((y1 + 1) / f))) for x0, y0, x1, y1 in _componente(mic, ARIE_MINIMA)]
    return [c for c in casete if not any(d != c and d[0] <= c[0] and d[1] <= c[1] and d[2] >= c[2] and d[3] >= c[3] for d in casete)]


def _ton_fond(im):
    """[17.5-Z4, AC906] Tonul fondului = tonul cel mai des întâlnit pe marginea paginii (o bandă de 2% de jur împrejur), nu pe toată pagina:
    patru bonuri albe pe un birou gri acoperă mai mult decât biroul, iar tonul cel mai des al paginii întregi ar fi hârtia bonurilor."""
    W, H = im.size
    b = max(1, int(min(W, H) * 0.02))
    hist = [0] * 256
    for caseta in ((0, 0, W, b), (0, H - b, W, H), (0, b, b, H - b), (W - b, b, W, H - b)):
        if caseta[2] > caseta[0] and caseta[3] > caseta[1]:
            for v, n in enumerate(im.crop(caseta).histogram()[:256]):
                hist[v] += n
    return max(range(256), key=lambda v: hist[v])


def _intersecteaza(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _uneste_blocuri(casete, W):
    """Fără contururi: blocurile din aceeași coloană (se suprapun pe orizontală cel puțin SUPRAPUNERE_COLOANA din cel mai îngust), despărțite
    pe verticală de cel mult GOL_BLOC din lățimea paginii, sunt același bon."""
    casete = list(casete)
    schimbat = True
    while schimbat:
        schimbat = False
        for i in range(len(casete)):
            for j in range(i + 1, len(casete)):
                a, b = casete[i], casete[j]
                comun = min(a[2], b[2]) - max(a[0], b[0])
                ingust = min(a[2] - a[0], b[2] - b[0]) or 1
                gol = max(a[1], b[1]) - min(a[3], b[3])
                if comun >= SUPRAPUNERE_COLOANA * ingust and gol <= GOL_BLOC * W:
                    casete[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                    del casete[j]
                    schimbat = True
                    break
            if schimbat:
                break
    return casete


#: [17.5-K62, AC906] bonuri tipărite direct pe pagină, unul sub altul, fără contur: în coloana unui bon, rândurile de text sunt despărțite de
#: golul obișnuit dintre rânduri; între două bonuri golul e mai mare. Se taie la un gol de cel puțin GOL_BON_RANDURI × pasul median al
#: rândurilor (și cel puțin GOL_BON_ALB × golul median dintre rânduri), numai dacă fiecare parte are cel puțin RANDURI_BON rânduri de text
#: (un antet de două rânduri nu e un bon); un gol sub GOL_SIGUR_RANDURI × pas e o tăietură nesigură, numită contabilului.
GOL_BON_RANDURI = 1.35
GOL_BON_ALB = 2.2
RANDURI_BON = 4
GOL_SIGUR_RANDURI = 3.0


def _randuri_text(masca):
    """[(y0, y1)] — benzile orizontale cu cerneală ale unei măști binare (rândurile de text), de sus în jos."""
    proiectie = list(masca.getprojection()[1]) + [0]
    benzi, y0 = [], None
    for y, plin in enumerate(proiectie):
        if plin and y0 is None:
            y0 = y
        elif not plin and y0 is not None:
            benzi.append((y0, y))
            y0 = None
    return benzi


def _taie_pe_verticala(caseta, cerneala):
    """[17.5-K62, AC906] O casetă fără contur, cu bonuri așezate unul sub altul -> [(caseta, nesigura)]: tăiată la golurile mult mai mari
    decât spațiul dintre rândurile aceluiași bon. `nesigura` = tăietura de deasupra casetei are un gol apropiat de cel al unui rând lăsat
    liber pe bon (contabilul verifică)."""
    import statistics
    x0, y0, x1, y1 = caseta
    benzi = _randuri_text(cerneala.crop((x0, y0, x1, y1)))
    if len(benzi) < 2 * RANDURI_BON:
        return [(caseta, False)]
    pasi = [b[0] - a[0] for a, b in zip(benzi, benzi[1:])]
    goluri = [b[0] - a[1] for a, b in zip(benzi, benzi[1:])]
    pas, alb = statistics.median(pasi), max(1, statistics.median(goluri))
    prag = max(GOL_BON_RANDURI * pas, GOL_BON_ALB * alb)
    taieturi, ultim = [], 0
    for i, g in enumerate(goluri):
        if g >= prag and i + 1 - ultim >= RANDURI_BON and len(benzi) - (i + 1) >= RANDURI_BON:
            taieturi.append((i + 1, g < GOL_SIGUR_RANDURI * pas))
            ultim = i + 1
    if not taieturi:
        return [(caseta, False)]
    out, start, nesigur = [], 0, False
    for capat, incert in taieturi + [(len(benzi), False)]:
        parte = benzi[start:capat]
        out.append(((x0, y0 + parte[0][0], x1, y0 + parte[-1][1]), nesigur))
        start, nesigur = capat, incert
    return out


def separa(imagine_png):
    """Casetele bonurilor de pe o pagină (vezi `separa_cu_note`)."""
    return separa_cu_note(imagine_png)[0]


def separa_cu_note(imagine_png):
    """Casetele bonurilor de pe o pagină: [(x0, y0, x1, y1)] în pixelii paginii, de sus în jos și de la stânga la dreapta. Un singur grup ->
    o casetă (pagina întreagă, bonul e unic).
    [17.5-A4, AC520] Întâi contururile (ramele desenate și foile de hârtie): două sau mai multe = câte un bon fiecare, cu tot conținutul lor,
    oricât de mic e golul dintre ele. Fără contururi, blocurile de text ale aceleiași coloane rămân un singur bon.
    [17.5-K62, AC906] … afară de bonurile așezate unul sub altul, despărțite de un gol mult mai mare decât cel dintre rânduri (`_taie_pe_verticala`).
    -> (casete, nesigure): `nesigure` = indicii casetelor a căror tăietură de deasupra e apropiată de un rând lăsat liber pe un bon."""
    from PIL import Image
    im = Image.open(io.BytesIO(imagine_png)).convert("L")
    W, H = im.size
    f = LATIME_CAUTARE / float(W)
    w, h = LATIME_CAUTARE, max(1, int(H * f))
    mic = im.resize((w, h), Image.BOX)
    px = mic.load()
    # fondul scanării = tonul marginii paginii; „conținut” = orice se abate de la el (hârtia albă a bonului pe fond gri, cerneala pe fond alb)
    fond = _ton_fond(mic)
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
    plin = Image.new("L", (w, h), 0)
    pp = plin.load()
    for y in range(h):
        y0, y1 = max(0, y - k), min(h, y + k + 1)
        for x in range(w):
            x0, x1 = max(0, x - k), min(w, x + k + 1)
            if (I[y1][x1] - I[y0][x1] - I[y1][x0] + I[y0][x0]) > 0:
                pp[x, y] = 255
    grupuri = [(int(x0 / f), int(y0 / f), min(W, int((x1 + 1) / f)), min(H, int((y1 + 1) / f))) for x0, y0, x1, y1 in _componente(plin, ARIE_MINIMA)]
    contururi = _contururi(im, fond)
    if len(contururi) >= 2:
        # fiecare contur e un bon; un grup de scris care atinge un singur contur îi aparține (îl lărgește), unul care atinge mai multe e
        # golul închis de îngroșare între rame alăturate (conținutul e deja în rame), unul care nu atinge niciunul e un bon fără contur
        casete = list(contururi)
        for g in grupuri:
            atinse = [i for i, c in enumerate(contururi) if _intersecteaza(g, c)]
            if len(atinse) == 1:
                c = casete[atinse[0]]
                casete[atinse[0]] = (min(c[0], g[0]), min(c[1], g[1]), max(c[2], g[2]), max(c[3], g[3]))
            elif not atinse:
                casete.append(g)
        nesigure = set()
    else:
        # [17.5-K62, AC906] fără contururi: coloana unui bon se taie apoi la golurile dintre bonuri așezate unul sub altul
        cerneala_mare = im.point(lambda v: 255 if abs(v - fond) > PRAG_FOND else 0)
        casete, nesigure = [], set()
        for c in _uneste_blocuri(grupuri, W):
            for parte, incert in _taie_pe_verticala(c, cerneala_mare):
                if incert:
                    nesigure.add(parte)
                casete.append(parte)
    if len(casete) <= 1:
        return [(0, 0, W, H)], []
    perechi = [((max(0, x0 - MARGINE), max(0, y0 - MARGINE), min(W, x1 + MARGINE), min(H, y1 + MARGINE)), (x0, y0, x1, y1) in nesigure)
               for x0, y0, x1, y1 in casete]
    perechi.sort(key=lambda p: (round(p[0][1] / (H / 6.0)), p[0][0]))   # pe rânduri (o șesime de pagină), apoi de la stânga
    return [p[0] for p in perechi], [i for i, p in enumerate(perechi) if p[1]]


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
        casete, nesigure = separa_cu_note(png)
        bonuri = []
        for i, c in enumerate(casete, 1):
            bonuri.append({"cheie": "p%db%d" % (nr, i), "caseta": list(c),
                           "imagine": "data:image/jpeg;base64," + base64.b64encode(_jpeg(im.crop(c))).decode()})
            if i - 1 in nesigure:
                # [17.5-K62, AC906] tăietura nesigură se numește pe decupajul de sub ea: contabilul știe unde să intervină
                bonuri[-1]["atentie"] = ("Bonul %d e despărțit de bonul de deasupra lui printr-un spațiu mic: verifică dacă sunt două bonuri. "
                                         "Dacă e un singur bon, alege «Pagina e un singur bon»." % i)
        pagini.append({"nr": nr, "bonuri": bonuri, "intreaga": "data:image/jpeg;base64," + base64.b64encode(_jpeg(im)).decode()})
    return {"pagini": pagini, "bonuri": sum(len(p["bonuri"]) for p in pagini)}
