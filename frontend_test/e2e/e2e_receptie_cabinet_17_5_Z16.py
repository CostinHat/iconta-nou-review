"""Recepție pe profilul sintetic al lotului, serial, în Chromium."""
import os
import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from core.mediu_test import verifica
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, home, window

F1 = "F1 Comert Stoc SRL"
F7 = "F7 Preluare Test SRL"
TOP = ".fereastra-overlay:not(.fundal) "


@pytest.fixture
def pagina(browser):
    verifica(os.environ)
    email = os.environ["EMAIL_TEST"]
    with sesiune_izolata(browser, email, 1366, 768) as ctx:
        def local(route):
            if urlsplit(route.request.url).hostname in ("localhost", "127.0.0.1", "::1"):
                route.continue_()
            else:
                route.abort()
        ctx.route("**/*", local)
        with ctx.new_page() as pg:
            pg.set_default_timeout(12000)
            yield pg


TERMEN = "Primești primul răspuns în cel mult o zi lucrătoare de la trimiterea sesizării sau a e-mailului de suport."
PROGRAM = "Răspundem la e-mailuri în zilele lucrătoare."


def suport(pg):
    home(pg)
    pg.locator('[data-banda="raport"]').click()
    zona = window(pg).locator("#rap-zona-sesizare")
    zona.locator("textarea").wait_for()
    return zona


def test_AC664_sesizare_noua(pagina):
    assert TERMEN in suport(pagina).inner_text()


def test_AC664_termeni_in_browser(pagina):
    r = pagina.goto(os.environ["PROBA_BAZA"] + "/public/termeni")
    assert r.status == 200
    text = " ".join(pagina.locator("body").inner_text().split())
    assert PROGRAM + " " + TERMEN in text






def test_AC378_audit_la_firma(pagina):
    firm(pagina, F1)
    w = window(pagina)
    w.locator("button[id^='fa-']").first.wait_for(state="attached")
    candidati = [b for b in w.locator("button[id^='fa-']").all() if re.search(r"\bAudit(?: statutar)?\b", b.text_content(), re.I)]
    assert len(candidati) == 1, "Cardul Audit lipsește din fereastra firmei"
    b = candidati[0]
    if not b.is_visible():
        grup = b.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
        w.locator('button[aria-controls="%s"]' % grup.get_attribute("id")).click()
    b.click()
    expect(window(pagina).get_by_text(re.compile("auditor|audit statutar", re.I)).filter(visible=True).first).to_be_visible()




def test_AC457_activitatea_echipei_citeste_jurnalul_unic(pagina):
    home(pagina)
    card = pagina.locator('button.cab-card:has([data-cheie="activitate"])').first
    if not card.is_visible():
        card.locator("xpath=ancestor::section[1]").locator("button[aria-controls]").first.click()
    card.click()
    apeluri = []
    pagina.on("response", lambda r: apeluri.append((urlsplit(r.url).path, r.status)))
    w = window(pagina)
    w.get_by_role("button", name=re.compile("Activitatea echipei")).click()
    w.get_by_text(re.compile("Jurnal cronologic|Jurnalul acțiunilor|Niciun eveniment", re.I)).first.wait_for()
    for _ in range(60):   # răspunsul poate veni după ce titlul e deja afișat
        if any("/jurnal-actiuni" in cale for cale, _s in apeluri):
            break
        pagina.wait_for_timeout(100)
    assert any("/jurnal-actiuni" in cale and statut == 200 for cale, statut in apeluri), apeluri



def interval_din_antet(doc):
    """Capetele perioadei declarate în Header/SelectionCriteria, în oricare dintre cele două reprezentări ale schemei."""
    import calendar
    from datetime import date
    crit=doc.find("{*}Header/{*}SelectionCriteria")
    assert crit is not None,"Antetul nu are SelectionCriteria"
    start,end=crit.findtext("{*}SelectionStartDate"),crit.findtext("{*}SelectionEndDate")
    if start is not None or end is not None:
        assert start and end,(start,end)
        return date.fromisoformat(start),date.fromisoformat(end),"date"
    an1,l1,an2,l2=(int(crit.findtext("{*}"+k)) for k in ("PeriodStartYear","PeriodStart","PeriodEndYear","PeriodEnd"))
    return date(an1,l1,1),date(an2,l2,calendar.monthrange(an2,l2)[1]),"perioade"


def verifica_antet_interval(doc,de_la,pana_la):
    """F3: perioada declarată în XML este exact intervalul cerut. Un antet extins la luna întreagă cade,
    chiar dacă validatorul oficial îl acceptă; un interval parțial nu se poate declara prin numere de lună."""
    inceput,sfarsit,forma=interval_din_antet(doc)
    assert (inceput,sfarsit)==(de_la,pana_la),("antetul declară",inceput,sfarsit,"cererea este",de_la,pana_la,forma)



PAUZA_DESCARCARI_MS = 2000


class o_singura_descarcare:
    """Observă descărcările paginii de la intrare până la ieșirea din bloc, adică și cât se citește ori se validează fișierul.
    La ieșire așteaptă încă PAUZA_DESCARCARI_MS și cere ca singura descărcare văzută să fie cea așteptată (`asteapta(download)`):
    o descărcare automată, chiar întârziată, pornită de «Generează» cade."""

    def __init__(self, pagina):
        self.pagina, self.vazute, self.asteptata = pagina, [], None

    def _noteaza(self, descarcare):
        self.vazute.append(descarcare)

    def __enter__(self):
        # Funcție numită a instanței: Playwright îi atașează un atribut, ceea ce o metodă încorporată (list.append) nu permite.
        self._observator = lambda descarcare: self._noteaza(descarcare)
        self.pagina.on("download", self._observator)
        return self

    def liniste(self, motiv="Generarea a declanșat o descărcare automată"):
        """După pregătirea rezultatului și fără niciun clic pe un control de descărcare, nu pornește nicio descărcare:
        se așteaptă PAUZA_DESCARCARI_MS. O descărcare automată întârziată nu poate fi luată apoi drept a clicului."""
        self.pagina.wait_for_timeout(PAUZA_DESCARCARI_MS)
        assert not self.vazute, (motiv, [d.url for d in self.vazute])

    def apasa(self, control):
        """Clicul pe controlul de descărcare și descărcarea lui: clicul trebuie să fi ajuns la control, iar dacă acesta este
        link, adresa descărcării este destinația linkului. Cum pornește linkul descărcarea – prin navigarea implicită ori
        prin propriul handler, care o anulează – nu se judecă: se judecă o singură descărcare, a destinației cerute."""
        self.liniste()
        destinatie = control.evaluate("e => e.tagName === 'A' ? e.href : ''")
        control.evaluate("e => { window.__clicDescarcare = 0; e.addEventListener('click', ev => { window.__clicDescarcare += 1; }, {once: true}); }")
        with self.pagina.expect_download() as eveniment:
            control.click()
        descarcare = eveniment.value
        assert self.pagina.evaluate("window.__clicDescarcare") == 1, "Clicul nu a ajuns la control"
        if destinatie:
            assert descarcare.url == destinatie, ("Descărcarea nu este a linkului apăsat", descarcare.url, destinatie)
        self.asteapta(descarcare)
        return descarcare

    def asteapta(self, descarcare):
        assert self.asteptata is None, "Scenariul are o singură descărcare așteptată"
        self.asteptata = descarcare

    def __exit__(self, tip, valoare, urma):
        try:
            if tip is None:
                self.pagina.wait_for_timeout(PAUZA_DESCARCARI_MS)
                adrese = [d.url for d in self.vazute]
                assert self.asteptata is not None, "Scenariul nu a ajuns la descărcarea așteptată"
                assert adrese == [self.asteptata.url], ("Pe lângă descărcarea cerută a mai pornit una", adrese)
        finally:
            self.inchide()
        return False

    def inchide(self):
        self.pagina.remove_listener("download", self._observator)


def controale_descarcare(w, fel):
    """Controalele de descărcare afișate, de orice rol (link ori buton), pentru felul «XML» sau «ZIP»."""
    # Modelul ajunge în motorul de expresii al browserului, unde «\b» nu recunoaște diacriticele: fără «\b» după «ă».
    model = re.compile(r"^\s*Descarcă\s.*" + fel, re.I)
    return [e for e in w.get_by_role("link", name=model).or_(w.get_by_role("button", name=model)).all() if e.is_visible()]


def apasa_genereaza(w):
    """Un singur clic pe «Generează». «Continuă», când există, este pasul dinaintea lui."""
    act = w.get_by_role("button", name=re.compile(r"^(?:Continuă|Generează)(?:\s|$)", re.I)).first
    if re.match(r"continuă", act.inner_text().strip(), re.I):
        act.click()
        act = w.get_by_role("button", name=re.compile(r"^Generează(?:\s|$)", re.I))
    act.click()


SUMA_AUD = 1234
CONTURI_AUD = ("5121", "704")
ANTET_SUME = re.compile(r"sum[ăae]|debit|credit|rulaj|sold|valoare|total", re.I)
ANTET_CONT = re.compile(r"\bcont(?:ul|uri(?:le)?)?\b|\bsimbol(?:ul)?\b", re.I)   # «Contact» nu este «Cont»
# categoria: (modelul numelui de fișier, cum se aleg rândurile verificate)
CATEGORII_AUDIT = {
    "balanță": "balan",
    "registrul jurnal": "jurnal(?!.*modific)",
    "cartea mare": "carte.*mare",
    "registrul-inventar": "inventar",
    "extrase": "extras",
    "jurnalul modificărilor": "modific|ac.tiuni",
}
MODIFICARI_AUDIT = ("Auditor Test Meridian", "Confirmare bănci", "Inventar semnat")   # fișa auditorului, apoi cele două cereri
ACTIUNE_SALVARE = r"salv|[îi]nregistr|creat|creare|ad[ăa]ug|actualiz|modific|complet"
ACTIUNE_ADAUGARE = r"ad[ăa]ug|creat|creare|[îi]nregistr|deschi[sd]"
ACTIUNE_CONTRARA = r"[șs]ter[sg]|elimin|anul|desc[ăa]rc|export|respin|retra"


def numar_ro(celula):
    """Valoarea zecimală a unei celule ori None. Citește 1.234,00 · 1 234,00 · 1234,00 · 1234.00 · 1,234.00; o dată nu este număr."""
    from decimal import Decimal, InvalidOperation
    if isinstance(celula, Decimal):
        return celula
    t = re.sub(r"(?i)[\s\u00a0]|lei|ron", "", str(celula))
    if not re.fullmatch(r"-?\d[\d.,]*", t):
        return None
    if "," in t and "." in t:
        k = max(t.rfind(","), t.rfind("."))
        t = re.sub(r"[.,]", "", t[:k]) + "." + t[k+1:]
    elif "," in t:
        t = t.replace(",", "") if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+", t) else t.replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def randuri_document(nume, raw):
    """Rândurile unui CSV ori XLSX, fiecare ca listă de celule (text; celulele numerice din XLSX ca Decimal), cu foile puse cap la cap.
    Orice alt format (TXT, PDF, HTML) întoarce None: poate însoți dosarul, dar nu ține locul categoriei."""
    foi = foi_document(nume, raw)
    return None if foi is None else [rand for _, randuri in foi for rand in randuri]


def foi_document(nume, raw):
    """[(numele foii, rândurile ei)]: un CSV are o singură foaie; un XLSX își păstrează foile, în ordinea din registru.
    None: alt format ori un XLSX care nu se poate citi (gol, trunchiat, fără registru)."""
    import zipfile
    from xml.etree import ElementTree as ET
    try:
        return _foi_document(nume, raw)
    except (zipfile.BadZipFile, KeyError, IndexError, StopIteration, ET.ParseError, ValueError):
        return None


def _foi_document(nume, raw):
    import csv, io, zipfile
    from decimal import Decimal
    from xml.etree import ElementTree as ET
    ext = nume.lower().rsplit(".", 1)[-1]
    if ext == "csv":
        text = raw.decode("utf-8-sig", errors="replace")
        # Separatorul nu se ghicește după numărul de apariții (virgula este și separator zecimal): se alege citirea în care
        # există un cap de tabel cu sume, apoi cea cu rândul cel mai lat.
        citiri = []
        for delim in (";", "\t", ","):
            randuri = [rand for rand in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in rand)]
            citiri.append((tabel_cu_sume(randuri)[0] is not None, max((len(r) for r in randuri), default=0), randuri))
        return [("", max(citiri, key=lambda c: c[:2])[2])]
    if ext != "xlsx" or not zipfile.is_zipfile(io.BytesIO(raw)):
        return None
    with zipfile.ZipFile(io.BytesIO(raw)) as x:
        nume_parti = x.namelist()
        comune = []
        if "xl/sharedStrings.xml" in nume_parti:
            comune = ["".join(t.text or "" for t in si.findall(".//{*}t")) for si in ET.fromstring(x.read("xl/sharedStrings.xml")).findall(".//{*}si")]
        foi = []
        # Foile se citesc în ordinea și cu numele din registru; fișierul fiecăreia este cel indicat de relația ei (workbook.xml.rels),
        # nu cel ghicit din numărul din cale.
        registru = ET.fromstring(x.read("xl/workbook.xml"))
        relatii = {r.get("Id"): r.get("Target") for r in ET.fromstring(x.read("xl/_rels/workbook.xml.rels"))}
        ordine = []
        for f in registru.findall(".//{*}sheets/{*}sheet"):
            tinta = relatii[next(v for k, v in f.attrib.items() if k.endswith("}id"))]
            ordine.append((f.get("name") or "", tinta.lstrip("/") if tinta.startswith("/") else "xl/" + tinta))
        for nume_foaie, foaie in ordine:
            randuri = []
            for rand in ET.fromstring(x.read(foaie)).findall(".//{*}row"):
                celule = {}
                for c in rand.findall(".//{*}c"):
                    litere = re.match(r"[A-Z]+", c.get("r") or "")
                    col = len(celule) if not litere else sum((ord(ch) - 64) * 26 ** i for i, ch in enumerate(reversed(litere[0]))) - 1
                    v, fel = c.findtext("{*}v"), c.get("t")
                    if fel == "s":
                        val = comune[int(v)]
                    elif fel == "inlineStr":
                        val = "".join(t.text or "" for t in c.findall(".//{*}t"))
                    elif fel in ("str", "b", "e", "d") or v is None:
                        val = v or ""       # text, boolean, eroare ori dată ISO: rămân text
                    else:
                        # Numai celulele numerice devin Decimal; orice altă valoare scrisă într-o celulă fără tip rămâne text.
                        try:
                            val = Decimal(v)
                        except ArithmeticError:
                            val = v
                    celule[col] = val
                if any(str(v).strip() for v in celule.values()):
                    randuri.append([celule.get(j, "") for j in range(max(celule) + 1)])
            foi.append((nume_foaie, randuri))
        return foi


def tabel_cu_sume(randuri):
    """(indicele rândului de antet, coloanele de sume). Antetul este primul rând cu cel puțin trei celule completate, dintre care
    măcar una numește o sumă (sumă, debit, credit, rulaj, sold, valoare, total); coloanele «cont …» nu sunt sume."""
    candidat = None
    for i, rand in enumerate(randuri):
        pline = [c for c in rand if str(c).strip()]
        col = [k for k, c in enumerate(rand) if isinstance(c, str) and numar_ro(c) is None and len(c) <= 40
               and ANTET_SUME.search(c) and not ANTET_CONT.search(c)]
        if len(pline) >= 3 and col:
            # Capul de tabel este urmat de un rând cu sume în coloanele lui; un rând de titlu care pomenește «Sold la 31.12» nu este.
            urmator = randuri[i + 1] if i + 1 < len(randuri) else []
            if any(k < len(urmator) and urmator[k] is not None and numar_ro(urmator[k]) is not None for k in col):
                return i, col
            candidat = candidat or (i, col)
    return candidat or (None, [])


ANTET_ACTIUNI = re.compile(r"^\s*(?:ac[țţt]iune?a?|descrierea?|evenimentul?|modificarea?)\s*$", re.I)
SENS_CONT = {"5121": "D", "704": "C"}   # nota probei este 5121 = 704: banca se debitează, venitul se creditează


def simbol(celula):
    """Simbolul de cont dintr-o celulă, text ori numerică (5121, «5121», 5121.0 → «5121»), fără rotunjiri; altfel None."""
    from decimal import Decimal
    if isinstance(celula, Decimal):
        return str(int(celula)) if celula == celula.to_integral_value() else None
    t = str(celula).strip()
    return t if re.fullmatch(r"\d{3,}", t) else None


def coloane_document(antet):
    """Rolul fiecărei coloane din capul de tabel: sumele cu sensul lor (D, C ori None) și coloanele de cont (cu sens la jurnal)."""
    sume, conturi = {}, {}
    for k, c in enumerate(antet):
        if not isinstance(c, str) or not c.strip():
            continue
        sens = "D" if re.search(r"debit", c, re.I) else ("C" if re.search(r"credit", c, re.I) else None)
        if ANTET_CONT.search(c):
            conturi[k] = sens
        elif ANTET_SUME.search(c) and numar_ro(c) is None:
            sume[k] = sens
    return sume, conturi


def sume_rand(rand, sume, sens=...):
    """Valorile numerice ale unui rând din coloanele de sume; cu `sens` dat, numai din coloanele cu acel sens (D, C ori None)."""
    valori = []
    for k, s in sume.items():
        if sens is not ... and s != sens:
            continue
        v = numar_ro(rand[k]) if k < len(rand) else None
        if v is not None:
            valori.append(v)
    return valori


def fel_coloana(titlu):
    """Felul unei coloane de sume din balanță: «initial» (sold inițial ori precedent), «rulaj», «final» ori «total»."""
    t = titlu.casefold()
    if re.search(r"ini[țţt]ial|precedent|deschidere", t):
        return "initial"
    return "rulaj" if "rulaj" in t else ("final" if re.search(r"final|sold", t) else "total")


def verifica_sens(rand, sume, cont, eticheta, antet=None):
    """Rândul unui cont din nota 5121 = 704 de 1.234 lei, singura a exercițiului: fiecare coloană de pe sensul contului poartă
    exact 1.234 (rulajul și soldul final se judecă fiecare, nu «măcar una»), soldurile inițiale și sensul opus sunt zero.
    Cu `antet` (balanța) se cer și un rulaj, și un sold final pe sensul contului."""
    from decimal import Decimal
    bun = SENS_CONT[cont]
    lipsa, feluri = [], set()
    for k, sens in sume.items():
        v = numar_ro(rand[k]) if k < len(rand) else None
        fel = fel_coloana(antet[k]) if antet is not None else "rulaj"
        asteptat = Decimal(SUMA_AUD) if (sens in (bun, None) and fel != "initial") else Decimal(0)
        if sens == bun:
            feluri.add(fel)
        if (v or Decimal(0)) != asteptat:
            lipsa.append("%s: coloana «%s» are %s, nu %s" % (eticheta, antet[k] if antet is not None else {"D": "debit", "C": "credit", None: "sumă"}[sens], v, asteptat))
    if antet is not None and not {"rulaj", "final"} <= feluri:
        lipsa.append("%s: lipsește rulajul ori soldul final pe %s" % (eticheta, "debit" if bun == "D" else "credit"))
    if antet is None and bun not in sume.values():
        lipsa.append("%s: lipsește coloana de %s" % (eticheta, "debit" if bun == "D" else "credit"))
    return lipsa


# Forma fixată a exportului (contract AC378): fiecare CSV ori XLSX al dosarului declară, înaintea capului de tabel, trei câmpuri
# numite – Firma, CUI, Exercițiul – fiecare cu valoarea lui în aceeași celulă, după «:», ori în celula următoare. Titlul liber
# poate descrie raportul și nu este citit pentru identitate.
CAMPURI_EXPORT = {"Firma": r"firm[aă]", "CUI": r"c\.?u\.?i\.?", "Exercițiul": r"exerci[țţt]iul?"}


def campuri_export(randuri_titlu):
    """{câmp: [valorile declarate]} din rândurile dinaintea capului de tabel. O celulă este declarație dacă începe cu eticheta câmpului
    urmată de «:» ori «=» și de valoare, ori dacă este numai eticheta (cu ori fără «:») și valoarea stă în celula următoare."""
    gasite = {c: [] for c in CAMPURI_EXPORT}
    for rand in randuri_titlu:
        celule = ["" if c is None else str(c).strip() for c in rand]
        for k, celula in enumerate(celule):
            for camp, model in CAMPURI_EXPORT.items():
                m = re.fullmatch(r"(?:" + model + r")\s*(?:[:=]\s*(.*))?", celula, re.I | re.S)
                if not m:
                    continue
                valoare = (m.group(1) or "").strip()
                if not valoare:
                    valoare = next((c for c in celule[k + 1:k + 2] if c), "")
                gasite[camp].append(valoare)
    return gasite


def fara_sc(text):
    """Denumirea fără prefixul «S.C.», care nu deosebește două firme."""
    return re.sub(r"^\s*S\.?\s?C\.?\s+(?=\S)", "", str(text), flags=re.I)


def identitate_export(randuri_titlu, firma, cui, exercitiu, mosteneste=False):
    """Lista abaterilor de la forma fixată: fiecare dintre Firma, CUI și Exercițiul este declarat și fiecare valoare declarată este cea
    a firmei și a exercițiului selectate. Denumirea se compară integral, fără deosebire de majuscule, de punctuație și de prefixul
    «S.C.»; CUI-ul pe cifre, cu ori fără «RO»; exercițiul ca an. `mosteneste`: foaia de continuare a unui registru poate să nu declare,
    dar ce declară trebuie să concorde."""
    declarate = campuri_export(randuri_titlu)
    asteptat = {"Firma": nume_curat(fara_sc(firma)), "CUI": re.sub(r"\D", "", str(cui)), "Exercițiul": str(exercitiu)}
    citit = {"Firma": lambda v: nume_curat(fara_sc(v)), "CUI": lambda v: re.sub(r"[.,]0+$", "", re.sub(r"\s", "", re.sub(r"(?i)^\s*RO\s*", "", v))), "Exercițiul": lambda v: re.sub(r"[.,]0+$", "", v.strip())}
    abateri = []
    for camp, valori in declarate.items():
        if not valori and not mosteneste:
            abateri.append("câmpul «%s» nu este declarat înaintea datelor" % camp)
        for v in valori:
            if citit[camp](v) != asteptat[camp]:
                abateri.append("câmpul «%s» declară «%s», nu «%s»" % (camp, v, {"Firma": firma, "CUI": asteptat["CUI"], "Exercițiul": exercitiu}[camp]))
    return abateri


CELULA_DATA = re.compile(r"\d{2}[./]\d{2}[./]\d{4}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?|\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?)?")


def rand_de_declaratii(rand):
    """Rândul este format numai din declarații ale câmpurilor exportului: etichete, valorile lor ori «Etichetă: valoare»."""
    celule = ["" if c is None else str(c).strip() for c in rand]
    eticheta = lambda c: any(re.fullmatch(r"(?:" + m + r")\s*(?:[:=].*)?", c, re.I | re.S) for m in CAMPURI_EXPORT.values())
    goala = lambda c: any(re.fullmatch(r"(?:" + m + r")\s*[:=]?", c, re.I) for m in CAMPURI_EXPORT.values())
    pline = [k for k, c in enumerate(celule) if c]
    return bool(pline) and all(eticheta(celule[k]) or (k > 0 and goala(celule[k - 1])) for k in pline)


# Schema coloanelor celor șase rapoarte obligatorii (balanță, registru jurnal, carte mare, registru inventar, extrase, jurnalul
# modificărilor). O celulă este nume de coloană dacă întreaga ei valoare este unul dintre aceste nume, fără cifre; un cuvânt
# dintr-un titlu liber («Extrase de cont», «Descriere» lângă «Dosar de audit») nu face din rândul lui un cap de tabel.
CALIFICATIV = r"(?:\s+(?:de|la|în|pe|din|debit\w*|credit\w*|ini[țţt]ial\w*|final\w*|total\w*|curent\w*|precedent\w*|cumulat\w*|contabil\w*|inventar\w*|sold\w*|rulaj\w*|perioad\w*|an\w*|lun\w*|lei|ron|\(lei\)|\(ron\)|[dc]))*"
COLOANA_SUMA = re.compile(r"(?:sum[ăae]|debit\w*|credit\w*|rulaj\w*|sold\w*|valoare\w*|valori|total\w*|diferen[țţt]\w*)" + CALIFICATIV, re.I)
COLOANA_CONT = re.compile(r"(?:cont(?:ul|uri(?:le)?)?|simbol(?:ul)?)(?:\s+(?:cont(?:ul)?|corespondent\w*|sintetic\w*|analitic\w*))?" + CALIFICATIV, re.I)
COLOANA_COMUNA = re.compile(r"(?:nr\.?(?:\s*crt\.?)?|num[ăa]r(?:ul)?\s+curent|dat[ăa]\w*|document\w*|explica[țţt]\w*|detalii|denumire\w*|element\w*|moment\w*|or[ăa]|operator\w*|utilizator\w*|autor\w*"
                            r"|pozi[țţt]i\w*|articol\w*|opera[țţt]iun\w*|partener\w*|referin[țţt]\w*|cantitate\w*|u\.?m\.?|tip\w*)(?:\s+\S+){0,2}", re.I)
DECLARATIE_EXPLICITA = re.compile(r"\s*(?:" + "|".join(CAMPURI_EXPORT.values()) + r")\s*[:=]\s*\S", re.I)


def celule_pline(rand):
    return [c for c in rand if str("" if c is None else c).strip()]


def nume_din_schema(rand):
    """Câte celule ale rândului sunt, întregi și fără cifre, nume de coloană din schema celor șase rapoarte."""
    nume = [c.strip() for c in celule_pline(rand) if isinstance(c, str) and not re.search(r"\d", c)]
    return sum(bool(COLOANA_SUMA.fullmatch(c) or COLOANA_CONT.fullmatch(c) or COLOANA_COMUNA.fullmatch(c) or ANTET_ACTIUNI.fullmatch(c)) for c in nume)


def cap_de_raport(rand):
    """Capul unuia dintre cele șase rapoarte conține cel puțin două denumiri din schema convenită."""
    return nume_din_schema(rand) >= 2


def rand_textual(rand):
    """Rândul poate fi cap de tabel ori titlu: nu este rând de declarații și are cel puțin o celulă care nu este număr ori dată."""
    valoare = lambda c: not isinstance(c, str) or numar_ro(c) is not None or bool(CELULA_DATA.fullmatch(c.strip()))
    pline = celule_pline(rand)
    return bool(pline) and not rand_de_declaratii(rand) and not all(valoare(c) for c in pline)


def limita_metadate(randuri, raport=False):
    """Indicele capului de tabel ori None dacă foaia nu are cap. Foaia se citește în ordinea: titlul liber, declarațiile firmei,
    CUI-ului și exercițiului, capul tabelului de date, datele.
    `raport` – documentul este unul dintre cele șase rapoarte obligatorii (categoria lui, dată de dosar): titlul liber poate ocupa
    mai multe celule și poate conține chiar denumiri de coloane; capul este primul rând de după declarații care are cel puțin două
    denumiri din schemă. Un raport cu o singură denumire din schemă nu are cap, cu titlu ori fără.
    Altfel documentul este o notă numai de text: titlul liber ocupă cel mult o celulă pe rând și stă deasupra declarațiilor – un rând
    lat aflat deasupra lor este capul, iar declarațiile de sub el fac documentul să cadă; după declarații, capul este primul rând,
    dacă este de text (și când are o singură coloană). Rândurile numai cu numere ori date nu sunt cap de tabel.
    Pe o foaie fără declarații (continuarea unui registru) capul este primul rând din schemă, respectiv primul rând lat de text."""
    declaratii = [i for i, rand in enumerate(randuri) if rand_de_declaratii(rand)]
    textuale = [i for i, rand in enumerate(randuri) if rand_textual(rand)]
    if raport:
        # Capul este cel care precedă rândurile de date: ultimul rând cu două denumiri din schemă aflat între declarații și primul
        # rând de date (rând cu o celulă număr ori dată). O denumire dintr-un subsol ori dintr-un cap pus după tranzacții nu
        # completează schema capului tranzacțiilor. Fără rânduri de date, capul este primul rând din schemă de după declarații.
        de_la = declaratii[0] + 1 if declaratii else 0
        valoare = lambda c: not isinstance(c, str) or numar_ro(c) is not None or bool(CELULA_DATA.fullmatch(c.strip()))
        # un cap cu denumirile din schemă poate avea și o coloană numită prin an ori prin dată («2024», «31.12.2024»): rămâne cap
        date = next((i for i in range(de_la, len(randuri)) if not rand_de_declaratii(randuri[i]) and not cap_de_raport(randuri[i])
                     and any(valoare(c) for c in celule_pline(randuri[i]))), None)
        capete = [i for i in textuale if cap_de_raport(randuri[i]) and i >= de_la and (date is None or i < date)]
        return (capete[0] if date is None else capete[-1]) if capete else None
    late = [i for i in textuale if len(celule_pline(randuri[i])) >= 2]
    if not declaratii:
        return late[0] if late else (textuale[0] if textuale else None)
    sus = [i for i in late if i < declaratii[0]]
    if sus:
        return sus[0]
    dupa = next((i for i in range(declaratii[0] + 1, len(randuri)) if celule_pline(randuri[i]) and not rand_de_declaratii(randuri[i])), None)
    return dupa if dupa in textuale else None


def forma_foii(randuri, firma, cui, exercitiu, mosteneste=False, raport=False):
    """Abaterile unei foi de la forma exportului: cele trei câmpuri deasupra capului de tabel, cu valorile firmei și ale exercițiului
    selectate, și nicio declarație sub cap – nici un rând de declarații, nici o celulă «Firma: …», «CUI: …» ori «Exercițiul: …»
    pe un rând care mai are și altceva. O observație obișnuită («Verifică firma din dosar») nu este declarație. În nota numai de
    text, fiecare coloană populată a tabelului are o denumire în cap: un titlu pus între declarații și tabelul cu două coloane cade."""
    limita = limita_metadate(randuri, raport)
    sus = randuri if limita is None else randuri[:limita]
    abateri = identitate_export(sus, firma, cui, exercitiu, mosteneste=mosteneste)
    if limita is None:
        # coperta (titlu și declarații, nimic după ele) nu are tabel; rândurile de după declarații cer însă un cap deasupra lor
        declaratii = [i for i, r in enumerate(randuri) if rand_de_declaratii(r)]
        # foaia de continuare a unui raport începe cu date ori cu un cap din schemă: un prim rând lat numai de text, cu mai puțin de
        # două denumiri din schemă, este un cap insuficient, nu un rând de date
        primul = next((r for r in randuri if celule_pline(r)), None)
        if raport and not declaratii and primul is not None and len(celule_pline(primul)) >= 2 and rand_textual(primul) and not any(
                not isinstance(c, str) or numar_ro(c) is not None or CELULA_DATA.fullmatch(c.strip()) for c in celule_pline(primul)):
            abateri.append("capul foii nu are două denumiri din schema raportului")
        if declaratii and any(celule_pline(r) and not rand_de_declaratii(r) for r in randuri[declaratii[0] + 1:]):
            abateri.append("după declarații nu urmează un cap de tabel" + (" cu două denumiri din schema raportului" if raport else ""))
        return abateri
    plin = lambda c: bool(str("" if c is None else c).strip())
    abateri += ["rândul %d, de sub capul de tabel, declară câmpuri ale exportului: %s" % (limita + 2 + k, [str(c) for c in celule_pline(r)])
                for k, r in enumerate(randuri[limita + 1:])
                if rand_de_declaratii(r) or any(isinstance(c, str) and DECLARATIE_EXPLICITA.match(c) for c in r)]
    if not raport:
        cap = randuri[limita]
        fara_nume = sorted({k + 1 for r in randuri[limita + 1:] for k, c in enumerate(r) if plin(c) and not (k < len(cap) and plin(cap[k]))})
        if fara_nume:
            abateri.append("coloanele %s ale tabelului nu au denumire în capul de tabel «%s»" % (fara_nume, " / ".join(str(c) for c in celule_pline(cap))))
    return abateri


EXTENSIE_TABEL = re.compile(r"\.(?:csv|xlsx)$", re.I)


def forma_documentului(nume, raw, firma, cui, exercitiu):
    """Abaterile unui CSV ori XLSX de la forma exportului, foaie cu foaie: foaia cu indicele zero din registru declară cele trei câmpuri,
    și când este goală; foile următoare le pot moșteni, iar ce declară ele concordă; nicio foaie nu are declarații sub capul ei de tabel;
    documentul are un cap de tabel – într-un registru, coperta care declară poate fi urmată de tabel pe altă foaie."""
    foi = foi_document(nume, raw)
    if foi is None:
        return ["nu se poate citi ca %s" % nume.rsplit(".", 1)[-1].upper()] if EXTENSIE_TABEL.search(nume) else []
    # Categoria este cea a documentului livrat: numele lui îl așază între cele șase rapoarte obligatorii ori îl lasă notă însoțitoare.
    raport = any(re.search(model, nume, re.I) for model in CATEGORII_AUDIT.values())
    motive = []
    for k, (foaie, randuri) in enumerate(foi):
        motive += [("foaia «%s»: " % foaie if len(foi) > 1 or foaie else "") + x for x in forma_foii(randuri, firma, cui, exercitiu, mosteneste=k > 0, raport=raport)]
    if all(limita_metadate(randuri, raport) is None for _, randuri in foi):
        motive.append("nu are cap de tabel cu două denumiri din schema raportului" if raport else "nu are cap de tabel")
    return motive


def metadate_document(randuri, raport=True):
    """Rândurile dinaintea tabelului: numai aici se citesc cele trei câmpuri ale exportului."""
    limita = limita_metadate(randuri, raport)
    return randuri if limita is None else randuri[:limita]


def nume_curat(text):
    return re.sub(r"[\W_]+", "", str(text)).casefold()


def verifica_document_audit(categorie, nume, raw, firma, cui, exercitiu):
    """Lista lipsurilor unui document din dosar; lista goală înseamnă document bun."""
    from decimal import Decimal
    randuri = randuri_document(nume, raw)
    if randuri is None:
        return ["nu este CSV ori XLSX"]
    are = lambda rand, model: any(isinstance(c, str) and re.search(model, c) for c in rand)
    lipsa = []
    # Fiecare tabel se citește cu capul de pe foaia lui, găsit cu aceeași regulă ca la controlul formei: pe el se verifică și cele
    # două denumiri din schemă, și rolul coloanelor din care se citesc valorile. Rândurile unei foi următoare se așază pe coloanele
    # cu același nume ale primului cap, oricare ar fi ordinea lor pe foaie; celulele coloanelor pe care primul cap nu le are se
    # păstrează după ultima lui coloană, fără rol de sumă ori de cont (foaia de detaliu a unei balanțe nu îi schimbă coloanele). O foaie de
    # continuare fără cap propriu păstrează coloanele tabelului dinaintea ei. Verificarea de conținut privește toate tranzacțiile
    # astfel citite, deci și dublurile dintre foi.
    antet, decalaj, cap, date_tabel, loc = None, 0, None, [], None

    def rol(c):
        """Rolul unei coloane: («suma», sensul, felul ei în balanță) ori («cont», sensul); None pentru celelalte."""
        if not isinstance(c, str) or not c.strip() or numar_ro(c) is not None:
            return None
        sens = "D" if re.search(r"debit", c, re.I) else ("C" if re.search(r"credit", c, re.I) else None)
        if ANTET_CONT.search(c):
            return ("cont", sens)
        return ("suma", sens, fel_coloana(c) if sens else None) if ANTET_SUME.search(c) else None

    def asaza(r):
        """Rândul unei foi, pe coloanele primului cap, după rolurile ultimului cap aplicabil (`loc`); ce nu are loc rămâne după ele."""
        if loc is None:
            return list(r)
        asezat = [""] * len(cap)
        for j, v in enumerate(r):
            if j in loc:
                asezat[loc[j]] = v
            elif str("" if v is None else v).strip():
                asezat.append(v)
        return asezat

    for _, foaie in foi_document(nume, raw) or []:
        limita = limita_metadate(foaie, raport=True)
        if limita is None:
            # foaia fără cap păstrează rolurile și ordinea ultimului cap aplicabil, chiar dacă o foaie dinainte avea altă ordine
            if cap is not None:
                date_tabel += [asaza(r) for r in foaie if not rand_de_declaratii(r)]
        elif cap is None:
            antet, cap = decalaj + limita, list(foaie[limita])
            date_tabel += [list(r) for r in foaie[limita + 1:]]
        else:
            # Coloanele foii se rezolvă local: întâi după nume, apoi după rol – «Suma», «Valoare» și «Total» denumesc aceeași sumă
            # a extrasului. Suma fără sens a unei foi de detaliu nu ia locul unei coloane de debit ori de credit a balanței.
            local, loc, folosite = foaie[limita], {}, set()
            for j, c in enumerate(local):
                k = next((i for i, x in enumerate(cap) if i not in folosite and nume_curat(c) and nume_curat(x) == nume_curat(c)), None)
                if k is not None:
                    loc[j] = k
                    folosite.add(k)
            for j, c in enumerate(local):
                if j not in loc and rol(c) is not None:
                    k = next((i for i, x in enumerate(cap) if i not in folosite and rol(x) == rol(c)), None)
                    if k is not None:
                        loc[j] = k
                        folosite.add(k)
            date_tabel += [asaza(r) for r in foaie[limita + 1:]]
        decalaj += len(foaie)
    if antet is None:
        return ["capul de tabel cu două denumiri din schema raportului, înaintea rândurilor de date"]
    # Firma, CUI-ul și exercițiul se citesc din cele trei câmpuri numite dinaintea capului de tabel, nu din titlul liber și nu din numele fișierului.
    # Forma întreagă a fiecărui fișier – foaie cu foaie, cu declarațiile numai deasupra capului – o judecă `forma_documentului`.
    lipsa += identitate_export(randuri[:antet], firma, cui, exercitiu)
    if categorie == "jurnalul modificărilor":
        # Evenimentul se citește din rubrica acțiunii: salvarea fișei cu auditorul ei, adăugarea fiecărei cereri cu obiectul ei.
        # O rubrică goală, o descărcare, o ștergere ori acțiunea negată («nu a salvat», «nu a adăugat») nu dovedesc evenimentul,
        # chiar dacă numele apare pe rând.
        actiuni = [k for k, c in enumerate(cap) if isinstance(c, str) and ANTET_ACTIUNI.fullmatch(c)]
        if not actiuni:
            return lipsa + ["coloana «Acțiunea» ori «Descriere» în capul de tabel"]
        def consemnat(obiect, verb):
            for r in date_tabel:
                actiune = " ".join(str(r[k]) for k in actiuni if k < len(r)).casefold()
                negat = re.search(r"\b(?:nu|n-a|n-au|n-am|f[ăa]r[ăa])\s+(?:\w+\s+){0,3}?\w*(?:" + verb + ")", actiune)
                if re.search(verb, actiune) and not negat and not re.search(ACTIUNE_CONTRARA, actiune) and are(r, re.escape(obiect)):
                    return True
            return False
        return lipsa + ["%s «%s» în rubrica acțiunii" % ("salvarea fișei auditorului" if i == 0 else "adăugarea cererii", m)
                        for i, m in enumerate(MODIFICARI_AUDIT) if not consemnat(m, ACTIUNE_SALVARE if i == 0 else ACTIUNE_ADAUGARE)]
    sume, conturi = coloane_document(cap)
    # Dacă tabelul are o rubrică de cont ori de simbol, contul rândului este cel din acea rubrică: o referință de document egală cu
    # 5121 ori 704 nu dovedește contul. Fără rubrică de cont (fișa cărții mari cu contul în titlu), simbolul se caută pe rând.
    cont_rand = lambda rand: next((simbol(rand[k]) for k in conturi if k < len(rand) and simbol(rand[k]) in SENS_CONT), None) if conturi else next(
        (simbol(c) for k, c in enumerate(rand) if k not in sume and simbol(c) in SENS_CONT), None)
    suma_simpla = lambda rand, eticheta: [] if (Decimal(SUMA_AUD) in sume_rand(rand, sume) and all(v in (0, Decimal(SUMA_AUD)) for v in sume_rand(rand, sume))) \
        else ["suma %s pe rândul pentru %s (citit: %s)" % (SUMA_AUD, eticheta, [str(v) for v in sume_rand(rand, sume)])]
    cu_sens = {"D", "C"} <= set(sume.values())
    if categorie == "balanță":
        if not cu_sens:
            return lipsa + ["coloanele de sume pe debit și pe credit"]
        for cont in CONTURI_AUD:
            alese = [r for r in date_tabel if cont_rand(r) == cont]
            if len(alese) != 1:
                lipsa.append("contul %s are %d rânduri în balanță, nu unul" % (cont, len(alese)))
            lipsa += [m for r in alese for m in verifica_sens(r, sume, cont, "contul " + cont, cap)]
    elif categorie == "registrul jurnal":
        alese = [r for r in date_tabel if are(r, "AUD-2025")]
        if not alese:
            return lipsa + ["rândul pentru nota AUD-2025"]
        pe_sens = {s: [k for k, v in conturi.items() if v == s] for s in "DC"}
        if pe_sens["D"] and pe_sens["C"]:
            # Un rând pe notă, cu «cont debitor» și «cont creditor»: sensul îl dă coloana în care stă simbolul.
            # Nota este una singură: două rânduri ale aceluiași document înseamnă operația scrisă de două ori.
            if len(alese) != 1:
                lipsa.append("nota AUD-2025 apare pe %d rânduri, nu pe unul" % len(alese))
            for r in alese:
                pereche = tuple(simbol(r[pe_sens[s][0]]) if pe_sens[s][0] < len(r) else None for s in "DC")
                if pereche != ("5121", "704"):
                    lipsa.append("nota AUD-2025 este 5121 = 704, în document %s = %s" % pereche)
                lipsa += suma_simpla(r, "nota AUD-2025")
        elif cu_sens:
            # Un rând pe cont, cu sumele pe coloanele «debit» și «credit».
            for cont in CONTURI_AUD:
                ale_contului = [r for r in alese if cont_rand(r) == cont]
                if len(ale_contului) != 1:
                    lipsa.append("contul %s apare pe %d rânduri ale notei, nu pe unul" % (cont, len(ale_contului)))
                lipsa += [m for r in ale_contului for m in verifica_sens(r, sume, cont, "contul %s în nota AUD-2025" % cont)]
            if len(alese) != len(CONTURI_AUD):
                lipsa.append("nota AUD-2025 are %d rânduri, nu câte unul pe cont" % len(alese))
        else:
            lipsa.append("coloanele «cont debitor» și «cont creditor» ori sumele pe debit și pe credit")
    elif categorie == "cartea mare":
        if not cu_sens:
            return lipsa + ["coloanele de sume pe debit și pe credit"]
        # Fișa contului: contul rândului este cel din coloana de cont ori cel din titlul de secțiune de deasupra operației.
        curent, gasite = None, []
        for r in date_tabel:
            if not are(r, "AUD-2025"):
                titlu_sectiune = [m for c in r for m in re.findall(r"(?<!\d)(5121|704)(?!\d)", str(simbol(c) or c))]
                if titlu_sectiune and not sume_rand(r, sume):
                    curent = titlu_sectiune[0]
                continue
            cont = cont_rand(r) or curent
            if cont not in SENS_CONT:
                lipsa.append("operația AUD-2025 fără contul fișei")
                continue
            gasite.append(cont)
            lipsa += verifica_sens(r, sume, cont, "operația AUD-2025 în fișa contului " + cont)
        lipsa += ["operația AUD-2025 apare de %d ori în fișa contului %s, nu o dată" % (gasite.count(c), c) for c in CONTURI_AUD if gasite.count(c) != 1]
    elif categorie == "registrul-inventar":
        alese = [r for r in date_tabel if any(simbol(c) == "5121" or (isinstance(c, str) and re.search(r"(?<!\d)5121(?!\d)", c)) for c in r)]
        lipsa += ["contul 5121 are %d rânduri în inventar, nu unul" % len(alese)] if len(alese) != 1 else suma_simpla(alese[0], "contul 5121")
    else:
        alese = [r for r in date_tabel if are(r, "Încasare AUD-2025")]
        lipsa += ["încasarea AUD-2025 are %d rânduri în extrase, nu unul" % len(alese)] if len(alese) != 1 else suma_simpla(alese[0], "încasarea AUD-2025")
    return lipsa


def verifica_dosar_audit(membri, firma, cui, exercitiu):
    """F1: fiecare dintre cele șase categorii are cel puțin un fișier CSV ori XLSX cu cele trei câmpuri ale exportului (Firma, CUI,
    Exercițiul) și cu datele firmei citite pe celule, cu sensul lor: 1.234 lei pe debitul contului 5121 și pe creditul contului 704
    în balanță, în registrul jurnal și în cartea mare. `membri` = {nume: octeți}. Jurnalul modificărilor consemnează fișa
    auditorului și fiecare dintre cele două cereri. Un TXT ori un PDF poate însoți, dar nu ține locul categoriei.
    Fiecare CSV ori XLSX din arhivă, oricum s-ar numi, declară cele trei câmpuri și fiecare valoare este a firmei și a exercițiului
    selectate: redenumirea unui fișier nu schimbă verificarea. Într-un XLSX, prima foaie declară; o foaie de continuare poate
    moșteni, iar ce declară ea trebuie să concorde."""
    for categorie, model in CATEGORII_AUDIT.items():
        nume = [n for n in membri if re.search(model, n, re.I) and not n.endswith("/")]
        assert nume, (categorie, "lipsește din arhivă", sorted(membri))
        motive = {n: verifica_document_audit(categorie, n, membri[n], firma, cui, exercitiu) for n in nume}
        assert any(not m for m in motive.values()), (categorie, "niciun CSV ori XLSX cu datele firmei", motive)
    abateri = {}
    for n in sorted(membri):
        if n.endswith("/") or not EXTENSIE_TABEL.search(n):
            continue
        # Fiecare membru cu extensia CSV ori XLSX se controlează; cel care nu se poate citi cade cu numele lui. Obligația de
        # declarare este a foii cu indicele zero din registru, și când este goală; numai foile următoare pot moșteni.
        motive = forma_documentului(n, membri[n], firma, cui, exercitiu)
        if motive:
            abateri[n] = motive
    assert not abateri, ("dosarul conține documente care nu declară firma și exercițiul selectate", abateri)


DATA_RO = r"(?<!\d)\d{2}\.\d{2}\.\d{4}(?!\d)"
ETICHETA_TERMEN = re.compile(r"termen[^\n]*(?:situa[țţt]ii\w* financiare|raport\w* de audit)|"
                             r"(?:situa[țţt]ii\w* financiare|raport\w* de audit)[^\n]*termen", re.I)


def termene_situatii(text):
    """Datele afișate în câmpul termenului pentru situațiile financiare cu raport de audit: pe rândul etichetei ori,
    dacă eticheta nu are nicio dată pe rândul ei, pe rândul următor. Alte termene de pe ecran (ale cererilor) nu se citesc."""
    randuri = [r.strip() for r in text.replace("\u00a0", " ").splitlines() if r.strip()]
    gasite = []
    for i, rand in enumerate(randuri):
        if ETICHETA_TERMEN.search(rand):
            date_rand = re.findall(DATA_RO, rand)
            if not date_rand and i + 1 < len(randuri):
                date_rand = re.findall(DATA_RO, randuri[i + 1])
            gasite.append(date_rand)
    return gasite


@pytest.mark.parametrize("firma,tip", [("F2 Profit Amortizare SRL", "Active"), (F1, "Stocuri")], ids=["AC613", "AC614"])
def test_declaratia_exista_in_selector(pagina, firma, tip):
    firm(pagina, firma, "declaratii")
    w = window(pagina)
    sel = w.locator("#dec-tip")
    sel.wait_for(state="attached")
    buton = w.locator("#dec-alte")
    if buton.count() and buton.get_attribute("aria-expanded") != "true":
        buton.click()
    assert any("406" in t and tip.casefold() in t.casefold() for t in sel.locator("option").all_text_contents())


CAR_ADRESA=r"A-Za-z0-9._%+\-@"


def aparitii_adresa(text,adresa):
    """Aparițiile adresei complete în text: «client@example.invalid» nu apare în «alt-client@example.invalid»."""
    return list(re.finditer(r"(?<!["+CAR_ADRESA+r"])"+re.escape(adresa)+r"(?!["+CAR_ADRESA.replace(".","")+r"]|\.[A-Za-z0-9])",text))


def rezultate_pe_adresa(zona,adrese,toate=None,motive=None,campuri_motiv=None):
    """{adresă: textul rândului ei}. Rândul unui destinatar este rândul de listă (li, rol listitem) ori de tabel (tr, rol row) în care
    adresa lui completă este prima adresă afișată; ori, când adresa stă singură în celula ei, celulele aflate pe același rând afișat
    (grila plată se delimitează după coordonatele celulelor: rândul următor nu face parte din rând); ori segmentul ei din blocul de
    text: de la despărțitorul dinainte («.», «;», «!», «?», rând nou ori adresa altui destinatar) până la următorul. Un antet, un
    subsol ori rândul vecin nu fac parte din rând. Adresa citată în motivul altui destinatar și adresa mai scurtă cuprinsă în textul
    altei adrese nu identifică rândul. `motive` = {adresă: motivul ei}: motivul propriu poate conține despărțitori și alte adrese.
    Întoarce {adresă: [textele tuturor locurilor în care adresa este afișată ca destinatar]}, cu rândurile înaintea segmentelor de text.
    `campuri_motiv`, dacă este dat, primește {(adresă, textul rândului): conținutul celulei de sub capul «Motiv»} pentru rândurile de tabel."""
    toate=list(toate or adrese);motive=motive or {}
    brut=zona.evaluate("""(z,adrese)=>{const viz=e=>e.getClientRects().length>0;const out={};
      const car='[A-Za-z0-9._%+\\\\-@]';
      const are=(t,a)=>new RegExp('(?<!'+car+')'+a.replace(/[.*+?^${}()|[\\]\\\\]/g,'\\\\$&')+'(?!'+car.replace('.','')+'|\\\\.[A-Za-z0-9])').test(t);
      for(const a of adrese){const vazute=new Set();out[a]=[];
        for(const e of [z,...z.querySelectorAll('*')]){
          if(!viz(e)||!are(e.innerText||'',a))continue;
          if([...e.children].some(c=>viz(c)&&are(c.innerText||'',a)))continue;
          const rand=e.closest('li,tr,[role="row"],[role="listitem"]');
          let b=e,fel='text';
          if(rand&&rand!==z&&z.contains(rand)){b=rand;fel='rand'}
          else{while(b!==z&&b.parentElement&&getComputedStyle(b).display.startsWith('inline'))b=b.parentElement;
            if(b!==z&&b.parentElement&&(b.innerText||'').trim()===a){
              // adresa singură în celula ei: rândul este format din celulele aflate pe același rând afișat (grilă plată ori rând de div-uri)
              const r=b.getBoundingClientRect();
              const pe_rand=[...b.parentElement.children].filter(c=>{if(!viz(c))return false;const q=c.getBoundingClientRect();return q.bottom>r.top+1&&q.top<r.bottom-1});
              if(vazute.has(b))continue;vazute.add(b);out[a].push(['celule',pe_rand.map(c=>c.innerText||'').join(' '),null]);continue}}
          // rubrica explicită de motiv a rândului de tabel: celula de sub capul «Motiv»
          let camp=null;
          if(fel==='rand'&&b.matches('tr')){const t=b.closest('table');
            const capete=t?[...t.querySelectorAll('thead th, tr:first-child th')]:[];
            const m=capete.find(h=>/^\\s*motiv/i.test(h.innerText||''));
            if(m&&b.cells[m.cellIndex]&&!b.contains(m))camp=b.cells[m.cellIndex].innerText||''}
          if(vazute.has(b))continue;vazute.add(b);out[a].push([fel,b.innerText||'',camp])}}
      return out}""",list(adrese))
    EMAIL=r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+"
    def fara_motiv(text,adresa,de_la=0):
        """Textul cu motivul propriu al adresei mascat (prima apariție de după adresă): despărțitorii și adresele din motiv nu taie rândul."""
        m=motive.get(adresa);k=text.find(m,de_la) if m else -1
        return text if k<0 else text[:k]+"\x00"*len(m)+text[k+len(m):]
    def in_motiv_strain(linie,poz,adresa):
        """Apariția adresei stă în motivul altui destinatar, care o citează – și când rândul acela este o celulă fără adresa lui."""
        for b in toate:
            m=motive.get(b)
            if b==adresa or not m or not aparitii_adresa(m,adresa):continue
            k=linie.find(m)
            while k>=0:
                if k<=poz<k+len(m):return True
                k=linie.find(m,k+1)
        return False
    out={}
    for a in adrese:
        candidate=[]
        for fel,text,camp in brut.get(a) or []:
            if fel=="rand":
                prima=re.search(EMAIL,text)
                if not prima or prima.group(0)!=a:continue          # adresa este citată pe rândul altui destinatar
                if any(aparitii_adresa(fara_motiv(text,a,prima.end()),b) for b in toate if b!=a):continue
                candidate.append((fel,text.strip()))
                if camp is not None and campuri_motiv is not None:campuri_motiv[(a,text.strip())]=camp
                continue
            # adresa singură în celula ei (rânduri ori grile din div-uri): rândul se caută în elementul care ține celulele
            for linie in ([" ".join(text.split())] if fel=="celule" else text.split("\n")):
                for x in aparitii_adresa(linie,a):
                    if in_motiv_strain(linie,x.start(),a):continue
                    mascat=fara_motiv(linie,a,x.end())
                    straine=sorted(y.start() for b in toate if b!=a for y in aparitii_adresa(mascat,b))
                    inceput=max([s.end() for s in re.finditer(r"[.;!?]\s+",mascat[:x.start()])] or [0])
                    if any(inceput<=y<x.start() for y in straine):inceput=x.start()
                    sfarsit=re.search(r"[.;!?](?:\s+|$)",mascat[x.end():])
                    sfarsit=x.end()+sfarsit.start()+1 if sfarsit else len(linie)
                    sfarsit=min([sfarsit]+[y for y in straine if y>=x.end()])
                    candidate.append((fel,linie[inceput:sfarsit].strip()))
        out[a]=list(dict.fromkeys([c for f,c in candidate if f!="text" and c]+[c for f,c in candidate if f=="text" and c]))
    return out


def aparitii_motiv(text,motiv):
    """Aparițiile motivului întreg în text: «E12» nu apare în «E123»."""
    return list(re.finditer(r"(?<!\w)"+re.escape(motiv)+r"(?!\w)",text)) if motiv else []


def fara_motivul_propriu(rand,motiv):
    """Rândul fără apariția motivului propriu (ultima, cea de după stare)."""
    gasit=aparitii_motiv(rand,motiv)
    return rand[:gasit[-1].start()]+" "+rand[gasit[-1].end():] if gasit else rand


def stare_fara_motiv(rand,motiv):
    """Stările afirmate de un rând, citite fără o apariție a motivului (ultima): «2 trimise anterior» din motiv nu este stare, iar
    starea «eșuat» rămâne citită și când motivul serviciului este tot «eșuat»."""
    text=fara_motivul_propriu(rand,motiv)
    # câmpurile rezumatului aflate în aceeași propoziție cu adresa («…, Trimise: 1, Eșuate: 0») sunt numărători, nu stări ale ei
    campuri,_,fara=rezumat_recomandare(text)
    return stari_in_rand(fara if any(campuri.values()) else text)


def randuri_pe_adresa(zona,adrese,toate=None,motive=None):
    """{adresă: rândul ei}: dintre locurile în care adresa este afișată ca destinatar, cel care îi afirmă o stare; o mențiune neutră
    («Adresa de contact este …») nu este rezultat. Dintre mai multe rezultate, cel care îi poartă motivul. None: adresa nu are rând."""
    motive=motive or {}
    out={}
    for a,locuri in rezultate_pe_adresa(zona,adrese,toate,motive).items():
        cu_stare=[c for c in locuri if stare_fara_motiv(c,motive.get(a))] or locuri
        cu_motiv=[c for c in cu_stare if motive.get(a) and motive[a] in c]
        out[a]=(cu_motiv or cu_stare or [None])[0]
    return out


NEGATIE_TRIMIS=r"netrimis\w*|n[- ]?(?:u\s+)?(?:s-)?a\s+(?:fost\s+|putut\s+)?(?:fi\s+)?trimis\w*|nu\s+s-a\s+putut\s+trimite"
TRIMIS_AFIRMAT=r"(?<![a-zăâîșț])trimis[ăe]?(?![a-zăâîșț])"
NEGATIE_DEZABONARE=r"nedezabon\w*|n[- ]?(?:u\s+)?(?:(?:este|e|sunt|era|s-a|s-au|a\s+fost|au\s+fost)\s+)(?:\w+\s+)?dezabon\w*"


def fara_adrese(text):
    """Textul fără adresele de e-mail: «dezabonari@…», «esuat@…» ori «trimis@…» sunt adrese, nu stări."""
    return re.sub(r"[^\s<>()\[\],;:]+@[^\s<>()\[\],;:]+", " ", text)


def stari_in_rand(rand):
    """Ce afirmă rândul unei adrese: «trimis» (spus afirmativ), «esec» (eșuat, eșec), «netrimis» (nu s-a trimis, netrimis), «dezabonat»."""
    t=fara_adrese(rand.casefold())
    gasite=set()
    if re.search(TRIMIS_AFIRMAT,re.sub(NEGATIE_TRIMIS," ",t)):gasite.add("trimis")
    if re.search(r"e[șs]uat|e[șs]ec",t):gasite.add("esec")
    if re.search(NEGATIE_TRIMIS,t):gasite.add("netrimis")
    # «nu este dezabonată» neagă dezabonarea; «s-a dezabonat», «este dezabonată», «dezabonat» o afirmă.
    if "dezabon" in re.sub(NEGATIE_DEZABONARE," ",t):gasite.add("dezabonat")
    return gasite


# Forma fixată a rezumatului (contract AC730): după trimitere, un singur rezumat cu trei câmpuri numite – Trimise, Eșuate, Dezabonate –
# fiecare cu un întreg vizibil, inclusiv zero. Etichetele câmpurilor sunt la plural; starea de pe rândul unei adrese («eșuat: 550
# mailbox unavailable») nu este un câmp al rezumatului.
CAMPURI_REZUMAT=(("trimis",r"trimise"),("esuat",r"e[șs]uate"),("dezabonat",r"dezabonate"))
ALTE_NUMARATORI=(("trimis",r"trimis\w*|expediat\w*"),("esuat",r"e[șs]uat\w*|e[șs]ecuri?"),("dezabonat",r"dezabonat\w*|dezabon[ăa]ri"))


def rezumat_recomandare(text):
    """({stare: [valorile câmpului, ca text]}, {stare: [numărători scrise în proză]}, textul fără ele). Câmpul este eticheta lui urmată
    de valoare: după «:» ori «=», în celula următoare ori pe rândul următor (dt/dd, tabel). Valoarea se întoarce întreagă, până la
    sfârșitul câmpului, ca recepția să poată refuza «1 din 2»."""
    t=text.casefold().replace("\u00a0"," ")
    campuri={s:[] for s,_ in CAMPURI_REZUMAT};proza={s:[] for s,_ in CAMPURI_REZUMAT}
    for stare,m in CAMPURI_REZUMAT:
        # Valoarea ține până la despărțitorul câmpului ori până la eticheta câmpului următor.
        valoare=r"((?:(?![ \t]+(?:trimise|e[șs]uate|dezabonate)(?![\w@]))(?:[^\n\t;,.\u00b7|!?]|[.,](?=\d)))*)"
        def camp(g):
            campuri[stare].append(re.sub(r"\s*[/\u2013\u2014-]\s*$","",g.group(1)).strip());return "\n" if "\n" in g.group(0) else " "
        # Eticheta urmată de «:» ori «=»; ori eticheta singură la începutul rândului, cu valoarea în celula ori pe rândul următor.
        t=re.sub(r"(?<![\w@.])(?:"+m+r")(?![\w@])[ \t]*[:=][ \t]*\n?[ \t]*"+valoare,camp,t)
        t=re.sub(r"(?m)^[ \t]*(?:"+m+r")[ \t]*(?:\t|\n)[ \t]*"+valoare,camp,t)
    for stare,m in ALTE_NUMARATORI:
        model=r"(?<![\d.,@\w])(\d+)[ \t]+(?:de[ \t]+)?(?:invita[țţt]i\w*[ \t]+|mesaj\w*[ \t]+|adres\w*[ \t]+)?(?:"+m+r")(?![\w@]|\.\w)"
        def numar(g):
            proza[stare].append(int(g.group(1)));return " "
        t=re.sub(model,numar,t)
    return campuri,proza,t


def verifica_afisare_recomandare(zona,rezultate):
    """AC730: rezumatul are cele trei câmpuri numite, cu numerele serviciului; lângă fiecare adresă neexpediată stă starea ei – cea întoarsă de serviciu, nu una opusă – și, la eșec, motivul acelei
    adrese. Motivul unui destinatar lângă altul, un eșec afișat ca «trimis» ori ca «dezabonat», o dezabonare afișată ca eșec
    și numărătorile greșite cad. «Nu s-a trimis» lângă o adresă dezabonată spune același lucru și trece."""
    intreg=zona.inner_text()
    afectate=[r for r in rezultate if r["stare"]!="trimis"]
    cate={s:sum(r["stare"]==s for r in rezultate) for s in ("trimis","esuat","dezabonat")}
    # Rezumatul: fiecare dintre cele trei câmpuri apare o singură dată, valoarea lui vizibilă este un întreg și este numărul
    # rezultatelor serviciului în acea stare. Lipsa unui câmp, o fracție («1 din 2»), un total greșit ori o numărătoare scrisă în
    # proză care îl contrazice cad.
    # Rândul fiecărei adrese neexpediate se găsește întâi. Totalurile se judecă pe tot textul zonei, din care se scoate o singură
    # apariție a motivului fiecărui destinatar eșuat: cea de pe rândul lui, ultima din rând. Aceeași propoziție repetată în rezumat
    # ori oriunde altundeva rămâne în text și este judecată ca numărătoare.
    motive={r["email"]:(r.get("motiv") or "").strip() for r in afectate if r["stare"]=="esuat"}
    # Toate locurile în care fiecare adresă a răspunsului – și cea trimisă – este afișată ca destinatar, cu stările afirmate de
    # fiecare (citite fără textul motivului propriu). Rândul complet al unei adrese neexpediate îi afirmă starea și, la eșec, îi
    # poartă motivul; el se alege după conținut, nu după ordinea de pe ecran.
    adrese=[r["email"] for r in rezultate]
    campuri_motiv={}
    locuri={a:[(c,stare_fara_motiv(c,motive.get(a))) for c in l] for a,l in rezultate_pe_adresa(zona,adrese,adrese,motive,campuri_motiv).items()}
    complet={"esuat":lambda a,c,st:bool(st&{"esec","netrimis"}) and bool(aparitii_motiv(c,motive.get(a))),
             "dezabonat":lambda a,c,st:"dezabonat" in st}
    randuri={r["email"]:next((c for c,st in locuri.get(r["email"]) or [] if complet[r["stare"]](r["email"],c,st)),None) for r in afectate}
    in_afara=intreg
    for adresa,m in motive.items():
        rand=randuri.get(adresa)
        if not (m and rand and aparitii_motiv(rand,m)):continue
        k=in_afara.find(rand)
        j=k+aparitii_motiv(rand,m)[-1].start() if k>=0 else in_afara.find(m,max(in_afara.find(adresa),0))
        if j>=0:in_afara=in_afara[:j]+" "+in_afara[j+len(m):]
    campuri,proza,fara_numaratori=rezumat_recomandare(in_afara)
    for s,valori in campuri.items():
        assert len(valori)==1,("rezumatul are câmpul o singură dată" if valori else "rezumatul nu are câmpul",s,valori,intreg)
        assert re.fullmatch(r"\d+",valori[0]) and int(valori[0])==cate[s],("câmpul rezumatului nu este numărul serviciului",s,valori[0],cate,intreg)
    # O singură reprezentare a totalurilor: nicio numărătoare scrisă și în proză, nici când coincide cu câmpurile.
    assert not any(proza.values()),("totalurile sunt repetate în proză",proza,intreg)
    # Trimiterea reușită nu este negată: «Invitația nu a fost trimisă» pentru un mesaj trimis cade. Negația este admisă numai pe
    # rândul unei adrese neexpediate.
    if cate["trimis"] and not afectate:
        assert not re.search(NEGATIE_TRIMIS+r"|e[șs]uat|e[șs]ec|dezabon",fara_adrese(fara_numaratori)),("mesaj de succes cu o stare de nereușită",intreg)
    # Fiecare afirmație de stare despre o adresă este compatibilă cu starea ei din serviciu, oriunde ar sta și oricâte ar fi pe un
    # rând: lângă adresa trimisă nu apare eșec, dezabonare ori netrimitere; lângă cea eșuată nu apare «trimis» ori «dezabonat»;
    # lângă cea dezabonată nu apare «trimis» ori «eșuat». «Nu s-a trimis» este compatibil cu eșecul și cu dezabonarea. Rândul
    # adresei trimise este opțional; mențiunea neutră nu afirmă nimic.
    ADMISE={"trimis":{"trimis"},"esuat":{"esec","netrimis"},"dezabonat":{"dezabonat","netrimis"}}
    for r in rezultate:
        adresa=r["email"]
        straine=[(c,sorted(st-ADMISE[r["stare"]])) for c,st in locuri.get(adresa) or [] if st-ADMISE[r["stare"]]]
        assert not straine,("lângă adresă este afișată o stare incompatibilă cu rezultatul ei din serviciu",adresa,r["stare"],straine)
    for r in afectate:
        adresa=r["email"]
        assert locuri.get(adresa),("adresa nu are un rând al ei, cu starea ei",adresa,intreg)
        if r["stare"]=="esuat":
            assert randuri.get(adresa),("adresa eșuată nu are un rând propriu cu eșecul și cu motivul ei",adresa,motive.get(adresa),[c for c,_ in locuri[adresa]])
        else:
            assert randuri.get(adresa),("adresa dezabonată nu are un rând propriu care îi afirmă dezabonarea",adresa,[c for c,_ in locuri[adresa]])
    # Rubrica explicită de motiv – celula de sub capul «Motiv» ori textul de după eticheta «Motiv:» din rândul adresei – se compară
    # întreagă cu motivul întors de serviciu pentru acea adresă: «E12 / E99» și «nu E12» nu sunt «E12», iar adresa fără motiv în
    # serviciu (trimisă ori dezabonată) nu afișează un motiv în rubrica ei. Mesajele din afara rubricii nu sunt judecate aici.
    curat=lambda t:" ".join(t.split()).strip(" .;,")
    for r in rezultate:
        adresa=r["email"];propriu=motive.get(adresa) or ""
        for c,_ in locuri.get(adresa) or []:
            camp=campuri_motiv.get((adresa,c))
            if camp is None:
                eticheta=re.search(r"(?is)\bmotiv(?:ul)?\s*[:=]\s*(.*)$",c)
                camp=eticheta.group(1) if eticheta else None
            if camp is None:continue
            afisat=curat(camp)
            if propriu:
                assert afisat==curat(propriu),("rubrica de motiv a adresei nu conține exact motivul ei din serviciu",adresa,propriu,camp)
            else:
                assert afisat in ("","\u2014","\u2013","-"),("adresa fără motiv în serviciu afișează un motiv în rubrica ei",adresa,camp)
    # Motivul rămâne la destinatarul lui: în niciun loc al unei adrese – trimisă, dezabonată ori eșuată cu alt motiv – nu apare
    # motivul întors de serviciu pentru altă adresă. Se caută motivul întreg («E12» nu este «E123»), în ce rămâne din rând după
    # scoaterea motivului propriu și a afirmațiilor de stare. Două adrese pot afișa același motiv când serviciul l-a dat ambelor.
    STARE=NEGATIE_TRIMIS+"|"+TRIMIS_AFIRMAT+r"|e[șs]uat\w*|e[șs]ec\w*|\w*dezabon\w*"
    for r in rezultate:
        adresa=r["email"];propriu=motive.get(adresa)
        for c,_ in locuri.get(adresa) or []:
            rest=re.sub(STARE," ",fara_motivul_propriu(c,propriu),flags=re.I)
            straine=sorted({m for a,m in motive.items() if a!=adresa and m and m!=propriu and aparitii_motiv(rest,m)})
            assert not straine,("lângă adresă este afișat motivul altui destinatar",adresa,straine,c)


@pytest.mark.parametrize("stari",[("trimis",),("dezabonat",),("esuat",),("trimis","dezabonat","esuat")],ids=["trimis","dezabonat","esuat","mixt"])
def test_AC730_recomandare_pe_adresa(pagina,stari):
    """Exercită ruta reală. ENAMETOOLONG se evită: pentru adresa eșuată doar fișierul propriu nu se poate crea."""
    from pathlib import Path
    from core import db
    from uuid import uuid4
    import json
    from playwright.sync_api import expect
    import time
    from contextlib import ExitStack
    import os
    from urllib.parse import urlsplit
    rad=Path(os.environ["ICONTA_EMAIL_CUTIE"])
    prefix=uuid4().hex[:12]
    adrese={s:f"z3-{prefix}-{s}@example.invalid" for s in stari}
    # Interzicem scrierea numai pe cutia de TEST dedicată acestei sesiuni. Pentru o listă mixtă,
    # limita componentei numelui FS refuză doar fișierul destinatarului lung. Adresa rămâne validă.
    if "esuat" in stari:
        max_nume=os.pathconf(rad,"PC_NAME_MAX")
        assert max_nume==255
        lung="z3"+prefix+"x"*45+"@"+"e"*60+"."+"a"*60+"."+"b"*47+".invalid"
        assert len(lung)<=254 and len(str(time.time_ns())+"_"+lung+".json")>max_nume
        adrese["esuat"]=lung
    with ExitStack() as stack:
        if "dezabonat" in stari:
            with db.get_conn() as cn,cn.cursor() as c:
                c.execute("INSERT INTO public.emailuri_dezabonate(email) VALUES(%s)",(adrese["dezabonat"],))
            def curata():
                with db.get_conn() as cn,cn.cursor() as c:c.execute("DELETE FROM public.emailuri_dezabonate WHERE email=%s",(adrese["dezabonat"],))
            stack.callback(curata)
        home(pagina);pagina.locator("[data-banda=recomanda]").click()
        w=window(pagina)
        w.locator("#rec-emails").fill(", ".join(adrese.values()))
        with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/recomanda")) as rez:
            w.locator("#rec-trimite").click()
        assert rez.value.ok,rez.value.text()[:400]
        rezultate=rez.value.json()["rezultate"]
        assert {(r["email"],r["stare"]) for r in rezultate}=={(e,s) for s,e in adrese.items()}
        text=w.locator("#rec-msg")
        expect(text).not_to_have_text("")
        mesaje=[json.loads(path.read_text()) for path in rad.glob("*"+prefix+"*.json")]
        for r in rezultate:
            assert sum(m["catre"]==r["email"] for m in mesaje)==int(r["stare"]=="trimis")
        verifica_afisare_recomandare(text,rezultate)




@pytest.mark.parametrize("firma,tip,perioada",[
    pytest.param("F2 Profit Amortizare SRL","Active","an",id="AC613_an"),
    pytest.param(F1,"Stocuri","luna",id="AC614_luna"),
    pytest.param(F1,"Stocuri","partial",id="AC614_interval"),
    pytest.param("F2 Profit Amortizare SRL","Active","antet_incomplet",id="AC613_antet_incomplet"),
    pytest.param(F1,"Active","alta_firma",id="AC613_alta_firma"),
    pytest.param("F2 Profit Amortizare SRL","Stocuri","alta_firma",id="AC614_alta_firma"),
    pytest.param(F1,"Stocuri","gol",id="AC614_sold_zero"),
    pytest.param(F1,"Stocuri","invers",id="AC614_invers")])
def test_declaratia_descarcata_din_selector(pagina,firma,tip,perioada,tmp_path):
    from core import db,duk
    from core.test_d406_active_duk import _ANTET_SINTETIC
    from xml.etree import ElementTree as ET
    from decimal import Decimal
    from datetime import date
    from pathlib import Path
    from psycopg2 import sql
    import hashlib,json
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT schema_name,cui FROM public.tenants WHERE nume=%s",(firma,))
        schema,cui=c.fetchone()
    keys=list(_ANTET_SINTETIC)
    def profil(c,schema,valori):
        c.execute(sql.SQL("UPDATE {}.firma_profil SET {} WHERE id=1").format(sql.Identifier(schema),sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(k)) for k in keys)),valori)
    with db.get_conn(schema) as cn,cn.cursor() as c:
        c.execute(sql.SQL("SELECT {} FROM firma_profil WHERE id=1").format(sql.SQL(",").join(sql.Identifier(k) for k in keys)))
        vechi=c.fetchone()
        profil(c,schema,["" if perioada=="antet_incomplet" and k=="declarant_nume" else (v or _ANTET_SINTETIC[k]) for k,v in zip(keys,vechi)])
    activ_proba=articol_proba=None
    if perioada=="alta_firma":
        with db.get_conn(schema) as cn,cn.cursor() as c:
            if tip=="Active":
                c.execute("""INSERT INTO mijloace_fixe(cod,denumire,cont_imobilizare,cont_amortizare,valoare,rezidual,dnf_luni,data_pif,metoda,activ)
                    VALUES('Z3-MARTOR','Activ martor Z3','2131','2813',12000,0,60,'2025-01-15','liniara',true) RETURNING id""")
                activ_proba=c.fetchone()[0]
            else:
                c.execute("INSERT INTO articole(denumire,um) VALUES ('Martor Z3','buc') RETURNING id")
                articol_proba=c.fetchone()[0]
                c.execute("""INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document)
                    VALUES(%s,'2026-10-05','intrare',5,10,50,'NIR martor Z3')""",(articol_proba,))
    try:
        firm(pagina,firma,"declaratii");w=window(pagina)
        sel=w.locator("#dec-tip")
        sel.wait_for(state="attached")
        altele=w.locator("#dec-alte")
        if altele.count() and altele.get_attribute("aria-expanded")!="true":altele.click()
        opt=sel.locator("option").filter(has_text=re.compile(r"406.*"+tip,re.I))
        expect(opt, f"D406 {tip} în selectorul firmei {firma}").to_have_count(1)
        assert opt.count()==1,f"D406 {tip} lipsește din selectorul firmei {firma}"
        sel.select_option(opt.get_attribute("value"),force=True)
        if tip=="Active":
            an=w.get_by_label(re.compile("exerciți|anul",re.I)).and_(w.locator("input:visible"))
            expect(an).to_have_count(1)
            an.fill("2026");an.blur()
        else:
            start=w.get_by_label(re.compile("de la|data de început|încep",re.I)).and_(w.locator("input[type=date]:visible"))
            end=w.get_by_label(re.compile("până|sfârșit",re.I)).and_(w.locator("input[type=date]:visible"))
            expect(start).to_have_count(1);expect(end).to_have_count(1)
            di=date(2026,10,20 if perioada=="partial" else 1);ds=date(2026,10,31)
            if perioada=="gol":di=date(2000,1,1);ds=date(2000,1,31)
            start.fill((ds if perioada=="invers" else di).isoformat())
            end.fill((di if perioada=="invers" else ds).isoformat());end.blur()
        act=w.get_by_role("button",name=re.compile("Continuă|Generează",re.I)).first
        # «Continuă», când există, este pasul dinaintea lui «Generează»; altfel primul clic este chiar generarea
        # și nu mai urmează un al doilea clic pe același buton.
        cu_pas=lambda:bool(re.match(r"\s*continuă",act.inner_text(),re.I))
        descarcare_de=lambda fel:controale_descarcare(w,fel)
        if perioada=="invers":
            assert act.is_disabled() or act.get_attribute("aria-disabled")=="true" or act.get_attribute("data-cadru-inactiv")=="1"
            assert re.search("interval|înainte|sfârșit",w.inner_text(),re.I)
            return
        if perioada=="gol":
            raspunsuri=[]
            descarcari=[]
            def noteaza_raspuns(r):
                if "d406" in r.url.lower():raspunsuri.append(r)
            def noteaza_descarcare(d):
                descarcari.append(d)
            pagina.on("response", noteaza_raspuns)
            pagina.on("download", noteaza_descarcare)
            pas=cu_pas()
            act.click()
            if pas and not any(r.status==422 for r in raspunsuri):
                gen=w.get_by_role("button",name=re.compile("Generează",re.I)).first
                if gen.is_visible() and not any(r.status==422 for r in raspunsuri):gen.click()
            expect(w).to_contain_text(re.compile(r"niciun articol cu mișcări",re.I))
            assert any(r.status==422 for r in raspunsuri),[(r.url,r.status) for r in raspunsuri]
            assert not descarcari
            assert not descarcare_de("XML") and not descarcare_de("ZIP"),"Intervalul fără stoc nu oferă nicio descărcare"
            return
        # Observatorul descărcărilor pornește înaintea generării și rămâne până după validarea fișierului.
        observator=o_singura_descarcare(pagina).__enter__()
        pas=cu_pas()
        if perioada=="antet_incomplet":
            with pagina.expect_response(lambda r:"d406" in r.url.lower() and r.request.method=="POST") as raspuns:
                act.click()
                if pas:
                    gen=w.get_by_role("button",name=re.compile("Generează",re.I)).first
                    if gen.is_visible():gen.click()
            assert not raspuns.value.ok,raspuns.value.status
            expect(w).to_contain_text(re.compile(r"declarant|numele|date.*lips",re.I))
        else:
            act.click()
            if pas:
                gen=w.get_by_role("button",name=re.compile("Generează",re.I)).first
                if gen.is_visible():gen.click()
        xml_btn=w.get_by_role("button",name=re.compile("descarcă.*XML|XML.*descarcă",re.I)).or_(w.get_by_role("link",name=re.compile("XML",re.I)))
        if perioada=="antet_incomplet":
            assert not xml_btn.count() or xml_btn.first.is_disabled()
            assert re.search(r"declarant|numele|date.*lips",w.inner_text(),re.I)
            # Refuzul nu livrează nimic: nici după explicație nu pornește vreo descărcare.
            observator.liniste("Antetul incomplet a livrat totuși un fișier")
            observator.inchide()
            return
        if tip=="Stocuri":
            # AC614, o singură perioadă: un singur control de descărcare afișat, «Descarcă XML», și niciun control ZIP.
            xml_btn=w.get_by_role("link",name="Descarcă XML",exact=True).or_(w.get_by_role("button",name="Descarcă XML",exact=True))
            expect(xml_btn).to_have_count(1)
            expect(xml_btn).to_be_visible()
            assert len(descarcare_de("XML"))==1 and not descarcare_de("ZIP")
        descarcare=observator.apasa(xml_btn.first)
        path=tmp_path/"d406.xml";descarcare.save_as(path)
        raw=path.read_bytes();doc=ET.fromstring(raw);antet=doc.find("{*}Header")
        assert doc.tag.endswith("}AuditFile") and antet is not None
        assert antet.findtext("{*}HeaderComment")==("A" if tip=="Active" else "C")
        identitati=[(el.text or "").removeprefix("RO") for el in antet.iter() if el.tag.rsplit("}",1)[-1] in ("RegistrationNumber","TaxRegistrationNumber")]
        assert str(cui).removeprefix("RO") in identitati,(cui,identitati)
        if tip=="Stocuri":verifica_antet_interval(doc,di,ds)
        if tip=="Active":
            ani=[antet.findtext(".//{*}"+cheie) for cheie in ("PeriodStartYear","PeriodEndYear")]
            assert ani==["2026","2026"]
            active={el.findtext("{*}AssetID"):el.findtext("{*}AccountID") for el in doc.findall(".//{*}Asset")}
            if perioada=="alta_firma":
                with db.get_conn(schema) as cn,cn.cursor() as c:
                    from core.repo_mijloace_fixe import active_pentru_d406
                    randuri=active_pentru_d406(c,schema,2026);coloane=[v[0] for v in c.description]
                    oficial=[dict(zip(coloane,r)) for r in randuri]
                    assert active=={str(r.get("cod") or r["id"]):r["cont_imobilizare"] for r in oficial},active
            else:assert active.get("MF-001")=="2131",active
            assert not doc.findall(".//{*}PhysicalStockEntry")
        else:
            with db.get_conn(schema) as cn,cn.cursor() as c:
                c.execute("""SELECT articol_id,
                    COALESCE(SUM((CASE WHEN tip='iesire' THEN -1 ELSE 1 END)*cantitate) FILTER(WHERE data<%s),0),
                    COALESCE(SUM((CASE WHEN tip='iesire' THEN -1 ELSE 1 END)*valoare) FILTER(WHERE data<%s),0),
                    SUM((CASE WHEN tip='iesire' THEN -1 ELSE 1 END)*cantitate),
                    SUM((CASE WHEN tip='iesire' THEN -1 ELSE 1 END)*valoare)
                    FROM miscari_stoc WHERE data<=%s GROUP BY articol_id""",(di,di,ds))
                referinta={str(i):tuple(vals) for i,*vals in c.fetchall()}
            pozitii={el.findtext("{*}ProductCode"):tuple(Decimal(el.findtext("{*}"+k)) for k in
                ("OpeningStockQuantity","OpeningStockValue","ClosingStockQuantity","ClosingStockValue"))
                for el in doc.findall(".//{*}PhysicalStockEntry")}
            assert pozitii==referinta,(pozitii,referinta)
            if perioada=="luna":
                assert len(pozitii)==6 and pozitii["1"][-2:]==(145,Decimal("7534.28"))
        verdict=duk.valideaza(raw.decode("utf-8-sig"),"d406",an=2026,luna=12 if tip=="Active" else 10)
        assert verdict["stare"]=="valid",(hashlib.sha256(raw).hexdigest(),verdict)
        reper=os.environ.get("DOVEZI_D406_Z3")
        if reper:
            dest=Path(reper);dest.mkdir(parents=True,exist_ok=True)
            (dest/f"{tip}-{perioada}.xml").write_bytes(raw)
            (dest/f"{tip}-{perioada}.json").write_text(json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(),validator=duk.versiune_validator("d406"),rezultat=verdict),default=str,ensure_ascii=False))
        # După citirea și validarea fișierului: nicio altă descărcare nu a pornit între timp.
        observator.__exit__(None,None,None)
    finally:
        with db.get_conn(schema) as cn,cn.cursor() as c:
            profil(c,schema,vechi)
            if activ_proba:c.execute("DELETE FROM mijloace_fixe WHERE id=%s",(activ_proba,))
            if articol_proba:
                c.execute("DELETE FROM miscari_stoc WHERE articol_id=%s",(articol_proba,))
                c.execute("DELETE FROM articole WHERE id=%s",(articol_proba,))


def deschide_semnale(w):
    buton=w.locator("button.ds-semnale-sub")
    if buton.count() and buton.first.get_attribute("aria-expanded")!="true":buton.first.click()


def card_audit(pg, nume):
    firm(pg,nume)
    w=window(pg)
    w.locator("button[id^='fa-']").first.wait_for(state="attached")
    card=w.get_by_role("button",name=re.compile(r"^Audit(?: statutar)?(?:\s|$)",re.I),include_hidden=True)
    expect(card,"Cardul Audit în fișa firmei").to_have_count(1)
    assert card.count()==1,"Lipsește cardul Audit din fișa firmei"
    if not card.is_visible():
        grup=card.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
        w.locator('button[aria-controls="%s"]'%grup.get_attribute("id")).click()
    card.click()
    window(pg).locator("#au-exercitiu").wait_for(state="attached")
    pg.wait_for_load_state("networkidle")
    return window(pg)


@pytest.mark.parametrize("istoric,obligat",[
    ("sub",False),("egal",False),("un_an",False),("doi_ani",True),
    ("iesire_un_an",True),("iesire_doi_ani",False),("an_lipsa",None)])
def test_AC378_bilanturile_si_decizia_statutara(pagina,entitate_audit,istoric,obligat):
    from core import db
    from e2e_receptie_17_5_Z16 import nota
    f=entitate_audit
    prag=(16000000,32000000,50)
    sub=(15900000,31900000,0);egal=(*prag[:2],0);sus=(16000001,32000001,0)
    ani={"sub":[sub,sub],"egal":[egal,egal],"un_an":[sub,sus],"doi_ani":[sus,sus],
         "iesire_un_an":[sus,sus,sub],"iesire_doi_ani":[sus,sus,sub,sub],"an_lipsa":[sub]}[istoric]
    primul=2026-len(ani); precedent=0
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET luna_preluare=%s WHERE id=1",(f"{primul-1}-12-31",))
        for an,(active,venit,_) in enumerate(ani,primul):
            data=f"{an}-12-31";cost=precedent+venit-active
            for d,cr,suma in [("5121","704",venit),("628","5121",cost),("704","121",venit),("121","628",cost)]:
                nota(c,data,"Închidere AUD-"+str(an),d,cr,suma)
            precedent=active
    w=card_audit(pagina,f["nume"])
    text=lambda:" ".join(w.inner_text().replace(".","").replace("\u00a0"," ").split())
    exerc=w.get_by_label(re.compile("exerciți|anul",re.I)).first
    if exerc.count() and exerc.evaluate("e=>e.tagName")== "SELECT":exerc.select_option(label="2025",force=True)
    expect(w.locator("#au-exercitiu")).to_be_visible()
    pagina.wait_for_load_state("networkidle")
    deschide_semnale(w)
    expect(w).to_contain_text(re.compile("563"),use_inner_text=True)
    if obligat is not None:expect(w).to_contain_text(re.compile("consecutiv|la rând|succesiv",re.I),use_inner_text=True)
    assert re.search(r"563",text()) and all(str(v) in text() for v in prag),text()
    if obligat is None:
        assert re.search("lips|complet|necunoscut",text(),re.I) and "2024" in text()
        return
    for an,valori in list(enumerate(ani,primul))[-2:]:
        rand=w.get_by_role("row").filter(has_text=str(an))
        assert rand.count(),"Lipsește exercițiul "+str(an)
        numere=[int(v) for v in re.findall(r"(?<!\d)\d+(?!\d)",rand.first.inner_text().replace(".",""))]
        assert all(v in numere for v in valori),(an,valori,numere)
    assert re.search(r"2|două",text()) and re.search("consecutiv|la rând|succesiv",text(),re.I)
    assert all(str(abs(lim-v)) in text() for lim,v in zip(prag,ani[-1])),text()
    verdict=w.get_by_text(re.compile("audit obligatoriu|auditul este obligatoriu|fără obligație|auditul nu este obligatoriu|nu este obligatoriu",re.I))
    assert verdict.count() and bool(re.search("fără|nu este",verdict.first.inner_text(),re.I))==(not obligat)
    if istoric=="sub":assert re.search(r"aprop|până la prag",text(),re.I)


@pytest.mark.parametrize("categorie",["companie națională","capital majoritar de stat","regie autonomă","entitate mijlocie","entitate mare","consolidat"])
def test_AC378_categorii_cu_obligatie_proprie(pagina,entitate_audit,categorie):
    w=card_audit(pagina,entitate_audit["nume"])
    select=w.get_by_label(re.compile("categoria|categorie|situații",re.I)).first
    opt=select.locator("option").filter(has_text=re.compile(categorie,re.I))
    assert opt.count()>=1,categorie
    select.select_option(opt.first.get_attribute("value"));pagina.wait_for_load_state("networkidle")
    expect(w).to_contain_text(re.compile(r"audit(?:ul)? (?:este )?obligatoriu|supus.{0,12}audit",re.I),use_inner_text=True)
    assert ("564" if categorie=="consolidat" else "563") in w.inner_text()


def test_AC378_auditor_cereri_export_si_izolare(pagina,entitate_audit,tmp_path,contabil_nativ):
    import zipfile
    from core import db
    from e2e_receptie_17_5_Z16 import nota
    f=entitate_audit
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        nota(c,"2025-11-20","Eșantion AUD-2025","5121","704",1234,document="AUD-2025")
        c.execute("SELECT cui FROM public.tenants WHERE id=%s",(f["tenant_id"],));cui=c.fetchone()[0]
    with db.get_conn(f["schema"]) as cn:
        from core import reconciliere_api
        reconciliere_api.importa_extras(cn,f["schema"],[dict(data="2025-11-20",detalii="Încasare AUD-2025",suma=1234)],fisier="extras-AUD-2025.csv")
    w=card_audit(pagina,f["nume"])
    for et,val in [("exerciț","2025"),("nume.*auditor|auditor.*nume","Auditor Test Meridian"),("ASPAAS","4312"),("contract","CTR-2025")]:
        loc=w.get_by_label(re.compile(et,re.I)).first
        if et=="exerciț" and loc.input_value()!=val:
            with pagina.expect_response(lambda r:r.request.method=="GET" and "/audit" in r.url and val in r.url):
                if loc.evaluate("e=>e.tagName")=="SELECT":loc.select_option(label=val)
                else:loc.fill(val);loc.press("Tab")
            pagina.wait_for_load_state("networkidle")
            continue
        if loc.evaluate("e=>e.tagName")=="SELECT":loc.select_option(label=val)
        else:loc.fill(val)
    w.get_by_role("button",name=re.compile("salvează",re.I)).first.click()
    cerere_noua=w.locator("#au-adauga-cerere")
    expect(cerere_noua).to_have_count(1);expect(cerere_noua).to_be_enabled()
    for txt,zi in [("Confirmare bănci","2026-02-13"),("Inventar semnat","2026-03-16")]:
        expect(cerere_noua).to_have_count(1)
        cerere_noua.click()
        w.get_by_label(re.compile("descriere|obiect",re.I)).last.fill(txt)
        w.get_by_label(re.compile("termen",re.I)).last.fill(zi)
        w.get_by_role("button",name=re.compile("salvează",re.I)).last.click()
    w=card_audit(pagina,f["nume"])
    text=w.inner_text()
    assert all(s in text or w.locator("input").evaluate_all("(a)=>a.map(e=>e.value)").count(s) for s in ("4312","Auditor Test Meridian","CTR-2025"))
    for txt,zi in [("Confirmare bănci","13.02.2026"),("Inventar semnat","16.03.2026")]:
        r=w.get_by_role("row").filter(has_text=txt);assert r.count()==1 and zi in r.inner_text()
        assert "de trimis" in r.inner_text().lower()
        for stare in ("trimis","închis"):
            r.get_by_role("combobox").select_option(label=stare)
            assert stare==r.locator("option:checked").inner_text().lower()
    # Legea 82/1991 art. 36 alin. (1) și (1^1): 31 mai inclusiv; 31.05.2026 și 01.06.2026 sunt nelucrătoare
    # (duminică, Rusalii și 1 iunie – Codul muncii art. 139), deci pentru exercițiul 2025 termenul este 02.06.2026.
    # Data se citește din câmpul etichetat al termenului, nu de oriunde de pe ecran.
    deschide_semnale(w)
    termene=[d for rand in termene_situatii(w.inner_text()) for d in rand]
    assert termene and set(termene)=={"02.06.2026"},(termene_situatii(w.inner_text()),w.inner_text())
    assert "31.05.2026" not in w.inner_text() and "01.06.2026" not in w.inner_text()
    with pagina.expect_download() as dl:w.get_by_role("button",name=re.compile("export|dosar.*ZIP",re.I)).first.click()
    dest=tmp_path/"audit.zip";dl.value.save_as(dest)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        membri={n:z.read(n) for n in z.namelist() if not n.endswith("/")}
    verifica_dosar_audit(membri,f["nume"],cui,2025)
    alta=card_audit(contabil_nativ.pg,F1)
    assert not any(x in alta.inner_text() for x in ("Auditor Test Meridian","Confirmare bănci","Inventar semnat"))


@pytest.fixture
def entitate_audit():
    from conftest import firma_noua
    yield from firma_noua("srl")


RUTA_VALIDARE="POST /tenants/{tenant_id}/jurnal/{nota_id}/valideaza"
# Tipul de document al notei în jurnalul acțiunilor: segmentul rutei dinaintea ID-ului (core/jurnal_actiuni.document_din_ruta).
TIP_NOTA="jurnal"


def referinta_nota(nota_id):
    """Referința pe care contabilul o citește în fiecare vedere și în export: «nr. <ID-ul notei>», fără alte cifre lipite."""
    return re.compile(r"(?<![\w.])nr\.\s*"+str(int(nota_id))+r"(?!\d)")


VERB_VALIDARE=re.compile(r"^\s*a validat(?![a-zăâîșț])")


def eveniment_validare(randuri_noi,nota_id):
    """F2: validarea făcută de contabil în Registrul jurnal lasă pentru notă exact un eveniment, scris de produs pe ruta reală a
    validării, cu tipul de document al notei, ID-ul ei, autorul (codul operatorului) și o descriere în verbul validării care îi
    poartă numărul. Zero evenimente, două, altă notă, alt tip de document, alt verb («a anulat»), fără operator ori fără număr cad."""
    ale_rutei=[r for r in randuri_noi if (r.get("felul") or "").strip()==RUTA_VALIDARE and str(r.get("document_ref"))==str(nota_id)]
    assert len(ale_rutei)==1,("evenimente ale validării notei",nota_id,[(r.get("id"),r.get("felul"),r.get("document_tip"),r.get("document_ref")) for r in randuri_noi])
    ev=ale_rutei[0]
    assert type(ev.get("id")) is int and ev.get("document_tip")==TIP_NOTA,ev
    descriere=ev.get("descriere") or ""
    assert VERB_VALIDARE.search(descriere),("descrierea nu spune că nota a fost validată",ev)
    assert referinta_nota(nota_id).search(descriere),("descrierea nu poartă numărul notei",ev)
    assert re.fullmatch(r"OP-\d{6,}",ev.get("operator") or ""),("evenimentul nu are codul operatorului",ev)
    return ev


def operator_sesiune(email):
    """Codul afișat (OP-000724) al operatorului unui cont, din registrul operatorilor – independent de jurnalul acțiunilor."""
    from core import db
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT o.cod FROM public.operatori o JOIN public.users u ON u.id=o.cont_id WHERE u.email=%s",(email,))
        coduri=c.fetchall()
    assert len(coduri)==1,("contul sesiunii nu are exact un operator",email,coduri)
    return "OP-%06d"%int(coduri[0][0])


def rand_eveniment(randuri,ev,nota_id):
    """Rândul evenimentului într-o vedere ori în export: descrierea lui întreagă apare într-un singur rând, iar acel rând poartă
    codul operatorului care a validat. `randuri` = textele rândurilor. Un rând fără autor ori cu autorul altui rând cade."""
    model=re.compile(re.escape(" ".join(ev["descriere"].split())).replace(r"\ ",r"\s+")+r"(?!\d)")
    ale_lui=[r for r in randuri if model.search(" ".join(r.split()))]
    assert len(ale_lui)==1,("descrierea evenimentului apare în %d rânduri"%len(ale_lui),ev["descriere"],randuri[:12])
    rand=" ".join(ale_lui[0].split())
    assert len(model.findall(rand))==1 and VERB_VALIDARE.search(model.search(rand)[0]) and referinta_nota(nota_id).search(rand),rand
    coduri=set(re.findall(r"OP-\d{6,}",rand))
    assert coduri=={ev["operator"]},("rândul evenimentului poartă alt autor ori niciunul",ev["operator"],coduri,rand)
    return rand


def filtreaza_jurnal_admin(pagina, firma):
    """Citește tabelul după răspunsul filtrat și după ce toate rândurile lui au ajuns pe ecran."""
    w = window(pagina)
    def raspunsul_firmei(r):
        url = urlsplit(r.url)
        return (r.request.method == "GET" and url.path == "/jurnal-actiuni" and
                parse_qs(url.query).get("tenant_id") == [str(firma["tenant_id"])])
    with pagina.expect_response(raspunsul_firmei) as cerere:
        w.get_by_label(re.compile("firma", re.I)).select_option(label=firma["nume"])
    raspuns = cerere.value
    assert raspuns.ok, raspuns.status
    primite = raspuns.json()["randuri"]
    assert primite and all(r["firma"] == firma["nume"] for r in primite)
    randuri = w.locator("#ja-lista tbody tr")
    expect(randuri).to_have_count(len(primite))
    expect(randuri.get_by_role("cell", name=firma["nume"], exact=True)).to_have_count(len(primite))
    return w


def test_AC457_validarea_din_ecran_scrie_evenimentul_urmarit(pagina,entitate_audit,browser,tmp_path):
    """Evenimentul nu este inserat de test: îl scrie produsul la validarea unei ciorne din Registrul jurnal. Același eveniment se
    regăsește la document, la firmă, în vederea cabinetului, în export și în jurnalul Admin, deosebit de evenimentul unei note
    martor al cărei număr începe cu aceleași cifre."""
    import subprocess,uuid
    from types import SimpleNamespace
    from core import db
    from e2e_receptie_17_5_A5 import utilizator
    from e2e_bloc_a import _api
    from e2e_bloc_b import _firma_gata
    from e2e_pilot_17_5_F157 import month
    f=entitate_audit;_firma_gata(f)
    ref="AC457-"+uuid.uuid4().hex[:10]
    numere=[]
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        # Martorul primește, când numerotarea o permite, un număr care începe cu cifrele notei urmărite (7350 și 73501):
        # o căutare după început de număr le-ar confunda. ID-urile le dă tot baza, din secvența tabelei.
        c.execute("SELECT pg_get_serial_sequence('inregistrari','id')");secventa=c.fetchone()[0]
        for k,inaintea in enumerate((7349,73500)):
            if secventa:c.execute("SELECT setval(%s,%s)",(secventa,inaintea))
            c.execute("INSERT INTO inregistrari(data,descriere,sursa,status,document_ref) VALUES('2026-11-03',%s,'manual','ciorna',%s) RETURNING id",("Notă de probă %s-%d"%(ref,k),"%s-%d"%(ref,k)))
            numere.append(c.fetchone()[0])
            c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'628','401',100)",(numere[-1],))
    nid,martor=numere
    assert nid!=martor
    sesiune=SimpleNamespace(pg=pagina)
    def randuri(cale):
        return _api(sesiune,"GET",cale)["json"]["randuri"]
    firm(pagina,f["nume"],"jurnal");w=window(pagina)
    # Ciornele sunt din 03.11.2026; registrul se deschide pe luna de lucru a firmei, deci luna se alege explicit.
    month(pagina,"#j-prev","#j-next","#j-rezumat .pf-intro",(2026,11))
    inainte={r["id"] for r in randuri(f"/tenants/{f['tenant_id']}/jurnal-actiuni")}
    for numar in (nid,martor):
        buton=w.locator("[data-val='%d']"%numar)
        expect(buton,"Ciorna de probă nu apare în Registrul jurnal din 11/2026").to_have_count(1)
        with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith(f"/jurnal/{numar}/valideaza")) as raspuns:
            buton.click()
        assert raspuns.value.ok,raspuns.value.text()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT id,status FROM inregistrari WHERE id IN (%s,%s) ORDER BY id",(nid,martor));assert c.fetchall()==[(nid,"validata"),(martor,"validata")]
    noi=[r for r in randuri(f"/tenants/{f['tenant_id']}/jurnal-actiuni") if r["id"] not in inainte]
    ev=eveniment_validare(noi,nid);ev_martor=eveniment_validare(noi,martor)
    # Autorul nu se ia din răspunsul serviciului: este operatorul contului cu care sesiunea a apăsat «Validează», citit din
    # registrul operatorilor. Un eveniment atribuit consecvent altui operator, în toate vederile, cade aici.
    operator=operator_sesiune(os.environ["EMAIL_TEST"])
    assert ev["operator"]==ev_martor["operator"]==operator,("validarea este atribuită altui operator",operator,ev["operator"],ev_martor["operator"])
    assert ev["id"]!=ev_martor["id"] and len([r for r in noi if (r.get("felul") or "").strip()==RUTA_VALIDARE])==2,noi
    # Același ID la document; la firmă și în vederea unificată a cabinetului, alături de martor.
    ale_validarii=lambda cale:sorted(r["id"] for r in randuri(cale) if (r.get("felul") or "").strip()==RUTA_VALIDARE)
    assert ale_validarii(f"/tenants/{f['tenant_id']}/jurnal-actiuni?document_tip={TIP_NOTA}&document_ref={nid}")==[ev["id"]]
    for cale in (f"/tenants/{f['tenant_id']}/jurnal-actiuni",f"/jurnal-actiuni?tenant_id={f['tenant_id']}"):
        assert ale_validarii(cale)==sorted([ev["id"],ev_martor["id"]]),cale
    home(pagina)
    b=pagina.locator('button.cab-card:has([data-cheie="activitate"])').first
    if not b.is_visible():b.locator("xpath=ancestor::section[1]").locator("button[aria-controls]").first.click()
    b.click();w=window(pagina);w.get_by_role("button",name=re.compile("Activitatea echipei")).click()
    w.get_by_text(re.compile("Jurnal cronologic|Jurnalul acțiunilor|Niciun eveniment",re.I)).first.wait_for()
    filtru=w.get_by_label(re.compile("firma",re.I))
    assert filtru.count() and filtru.first.is_visible(),"Lipsește filtrul firmei din Activitatea echipei"
    filtru.first.select_option(str(f["tenant_id"]),force=True)
    act=w.get_by_label(re.compile("felul acțiunii",re.I));act.fill("valideaza")
    with pagina.expect_response(lambda r:"jurnal-actiuni" in r.url and "valideaza" in r.url):
        act.press("Enter")
    pagina.wait_for_load_state("networkidle")
    expect(w).to_contain_text(re.compile(r"(?<!\d)2 (?:evenimente|acțiuni|rezultate)\b",re.I))
    randuri_vedere=lambda fereastra:fereastra.get_by_role("row").all_inner_texts()
    rand_eveniment(randuri_vedere(w),ev,nid);rand_eveniment(randuri_vedere(w),ev_martor,martor)
    with pagina.expect_download() as dl:w.get_by_role("button",name=re.compile("descarcă PDF|export",re.I)).first.click()
    out=tmp_path/"actiuni.pdf";dl.value.save_as(out)
    continut=subprocess.check_output(["pdftotext","-layout",str(out),"-"],text=True)
    # În export, rândul evenimentului este linia de text a PDF-ului: descrierea și codul operatorului pe aceeași linie.
    rand_eveniment(continut.splitlines(),ev,nid);rand_eveniment(continut.splitlines(),ev_martor,martor)
    with sesiune_izolata(browser,utilizator(True),1366,768) as ctx:
        admin=ctx.new_page();home(admin)
        admin.get_by_role("button",name=re.compile("panou admin|administrare platform",re.I)).first.click()
        window(admin).get_by_role("button",name=re.compile("jurnal",re.I)).first.click()
        wadmin=filtreaza_jurnal_admin(admin, f)
        expect(wadmin).to_contain_text(referinta_nota(nid),use_inner_text=True)
        rand_eveniment(randuri_vedere(wadmin),ev,nid);rand_eveniment(randuri_vedere(wadmin),ev_martor,martor)

def test_AC457_un_eveniment_in_toate_vederile_si_export(pagina,entitate_audit,browser,tmp_path):
    import subprocess
    from types import SimpleNamespace
    from core import db,jurnal_actiuni as J
    from e2e_receptie_17_5_A5 import utilizator
    from e2e_bloc_a import _api
    f=entitate_audit
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],))
        uid=c.fetchone()[0]
        note=[]
        for nr in ("35411","35412"):
            note.append(J.inregistreaza(c,felul="POST /tenants/{tenant_id}/note/{nota_id}/valideaza",
                descriere="a validat nota Z3 nr. "+nr,uid=uid,rol="admin_firma",cabinet_id=f["cabinet_id"],
                tenant_id=f["tenant_id"],document_tip="note",document_ref=nr))
    home(pagina)
    b=pagina.locator('button.cab-card:has([data-cheie="activitate"])').first
    if not b.is_visible():b.locator("xpath=ancestor::section[1]").locator("button[aria-controls]").first.click()
    b.click();w=window(pagina);w.get_by_role("button",name=re.compile("Activitatea echipei")).click()
    w.get_by_text(re.compile("Jurnal cronologic|Jurnalul acțiunilor|Niciun eveniment",re.I)).first.wait_for()
    filt=w.get_by_label(re.compile("firma",re.I))
    assert filt.count() and filt.first.is_visible(),"Lipsește filtrul firmei din vederea unificată"
    filt.first.select_option(str(f["tenant_id"]),force=True)
    act=w.get_by_label(re.compile("felul acțiunii",re.I))
    act.fill("valideaza");act.press("Enter")
    expect(w).to_contain_text(re.compile(r"(?<!\d)2 (?:evenimente|acțiuni|rezultate)\b",re.I))
    for nr in ("35411","35412"):assert w.get_by_text(re.compile("a validat nota Z3 nr. "+nr)).count()==1
    assert re.search(r"2 (?:evenimente|acțiuni|rezultate)",w.inner_text(),re.I)
    with pagina.expect_download() as dl:w.get_by_role("button",name=re.compile("descarcă PDF|export",re.I)).first.click()
    out=tmp_path/"actiuni.pdf";dl.value.save_as(out)
    continut=subprocess.check_output(["pdftotext","-layout",str(out),"-"],text=True)
    assert all(n in continut for n in ("35411","35412")) and "OP-" in continut
    for cale,asteptate in [(f"/jurnal-actiuni?tenant_id={f['tenant_id']}",set(note)),
                            (f"/tenants/{f['tenant_id']}/jurnal-actiuni",set(note)),
                            (f"/tenants/{f['tenant_id']}/jurnal-actiuni?document_tip=note&document_ref=35411",{note[0]})]:
        body=_api(SimpleNamespace(pg=pagina),"GET",cale)["json"]
        gasite={r["id"] for r in body["randuri"] if r["id"] in note}
        assert gasite==asteptate,(cale,gasite)
    with sesiune_izolata(browser,utilizator(True),1366,768) as ctx:
        admin=ctx.new_page()
        home(admin)
        buton=admin.get_by_role("button",name=re.compile("panou admin|administrare platform",re.I))
        assert buton.count(),"Accesul la jurnalul Admin lipsește"
        buton.first.click()
        jurnal=window(admin).get_by_role("button",name=re.compile("jurnal",re.I))
        assert jurnal.count();jurnal.first.click()
        wadmin=filtreaza_jurnal_admin(admin, f)
        assert all(wadmin.get_by_text(re.compile("a validat nota Z3 nr. "+n)).count()==1 for n in ("35411","35412"))




@pytest.fixture(autouse=True)
def contul_scenariului(request, monkeypatch):
    """Alege cabinetul în fiecare caz, inclusiv în module cu firme din ambele cabinete."""
    suita = "entitate_audit" in request.fixturenames
    monkeypatch.setenv("EMAIL_TEST", "patron@prisma-cont.test" if suita else "dovada.71507@sesiuneab.test")


@pytest.fixture
def contabil_nativ(browser, request):
    from conftest import _ecran
    yield from _ecran(browser, request, "dovada.71507@sesiuneab.test")


def test_AC730_lista_cu_adresa_invalida_se_refuza_integral(pagina):
    from pathlib import Path
    from uuid import uuid4
    from playwright.sync_api import expect
    tag="z3"+uuid4().hex[:12]
    buna=tag+"@example.invalid"
    rea=tag+"-fara-arond"
    cutie=Path(os.environ["ICONTA_EMAIL_CUTIE"])
    home(pagina)
    pagina.locator("[data-banda=recomanda]").click()
    w=window(pagina)
    w.locator("#rec-emails").fill(buna+", "+rea)
    w.locator("#rec-trimite").click()
    expect(w.locator("#rec-msg")).to_contain_text(rea)
    assert w.locator("#rec-emails").input_value()==buna+", "+rea
    assert list(cutie.glob("*"+tag+"*"))==[]
