# -*- coding: utf-8 -*-
"""Monitor fiscal: cron saptamanal. Citeste noutatile ANAF/MF, AI filtreaza
relevanta pentru iConta (TVA, salarii, plafoane, declaratii), salveaza + email."""
import re
from contextvars import ContextVar

import requests

from core import clasificator_alerte as _ca
from core import repo_monitor_fiscal as _repo
from core.common import cate as _cate

SURSA_LISTA = "https://static.anaf.ro/static/10/Anaf/Legislatie_R/noutati_legislative.htm"
BAZA = "https://static.anaf.ro/static/10/Anaf/Legislatie_R/"

# [31.08.2026] Prompt-ul NU mai cere o judecata de ansamblu. Cere DOUA FAPTE, iar relevanta se
# calculeaza din ele in cod (`clasificator_alerte.relevanta_din`). Motivul e masurat, nu estetic:
# vechea forma cerea `relevanta: mare|medie` — o judecata FARA MOTIVE, care nu se poate contrazice.
# A gresit pe 2 din 2 acte, in directii OPUSE, si a putut sa taca fiindca nimic n-avea cu ce s-o
# compare. Doua fapte se pot confrunta cu masuratoarea; un verdict, nu.
#
# `mare|medie` nici nu continea raspunsul corect pentru un act care nu ne atinge deloc — nomenclatorul
# insusi cerea o minciuna. De-aia `zero` e acum o valoare.
PROMPT = """Esti asistent fiscal pentru un soft de contabilitate romanesc.
Din textul de mai jos, extrage DOAR modificarile legislative fiscale noi care afecteaza:
cote TVA, salariu minim, CAS/CASS/impozit, plafoane (micro, TVA, MF), declaratii (structura/termen), dividende.

Pentru fiecare, raspunde la DOUA INTREBARI DE FAPT, nu la «cat de important e»:

1. `directie` — incotro merge documentul pe care actul il reglementeaza:
   "catre_contribuabil" = ANAF emite catre contribuabil (decizii, referate, notificari, proceduri
                          interne ale organului fiscal). Softul NU produce asemenea documente.
   "catre_anaf"         = contribuabilul depune la ANAF (declaratii, formulare de declarare).
   "necunoscut"         = nu reiese din text. NU ghici.

2. `declaratii_atinse` — lista codurilor de declaratie carora actul le schimba modelul, continutul,
   nomenclatorul de obligatii sau termenul. Exemple de coduri: D100, D101, D112, D212, D300, D390,
   D394, D406, D710. Lista GOALA daca actul nu schimba niciuna. Un act care doar SE REFERA la o
   declaratie (o citeste ca intrare) NU o atinge — nu o pune in lista.

Raspunde DOAR JSON, cu EXACT campurile: %s
`data_vigoare` = "YYYY-MM-DD" sau null daca nu apare data intrarii in vigoare.
`data_publicarii` = "YYYY-MM-DD", data publicarii actului in Monitorul Oficial, sau null daca nu apare. NU ghici.
Daca nu e nimic relevant, raspunde [].
TEXT:
""" % ", ".join('"%s"' % c for c in _ca.CAMPURI_CERUTE)


def extrage_text(html):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return " ".join(t.split())[:12000]


_buget = ContextVar("monitor_analize_ramase", default=None)


def analizeaza(text):
    from core import ai_client
    import json
    if not ai_client.disponibil():
        raise RuntimeError("Analiza fiscală indisponibilă")
    from core import consum_ai
    with consum_ai.lucrare(None, "monitor_fiscal"):
        ramas = _buget.get()
        if ramas is not None:
            if ramas <= 0:
                raise RuntimeError("Plafon AI epuizat")
            _buget.set(ramas - 1)
        try:
            r = ai_client.genereaza_text(PROMPT + text, max_tokens=4000, temperatura=0,
                                         cere_final=True)
        except Exception as exc:  # noqa: BLE001 — SDK-ul propagă erori proprii (429, rețea); actul rămâne restant
            raise RuntimeError("Apelul de analiză a eșuat: %s" % type(exc).__name__) from exc
    try:
        curat = re.sub(r"```json|```", "", r or "").strip()
        d = json.loads(curat)
    except ValueError as exc:
        raise RuntimeError("Analiză fiscală JSON invalidă") from exc
    if not isinstance(d, list) or not all(isinstance(a, dict) and a.get("titlu") for a in d):
        raise RuntimeError("Format invalid al analizei fiscale")
    return d


def _data_iso(v):
    """PURĂ. O dată AAAA-LL-ZZ validă din răspunsul analizei, altfel None (nu se ghicește o dată)."""
    import datetime as _dt
    try:
        return _dt.date.fromisoformat(str(v)).isoformat() if v else None
    except ValueError:
        return None


def salveaza(conn, sursa, alerte, url, *, comite=True):
    noi = []
    with conn.cursor() as cur:
        for a in alerte:
            dv = _data_iso(a.get("data_vigoare"))
            dp = _data_iso(a.get("data_publicarii"))   # [lotul 13, 646 b]
            # Relevanta se DERIVA din cele doua fapte, nu se ia din raspuns. Daca modelul o mai
            # trimite (prompt vechi in cache, alt apelant), e IGNORATA — altfel verdictul s-ar
            # strecura inapoi pe usa din dos, iar confruntarea n-ar mai avea ce compara.
            from core import clasificator_alerte as _ca
            directie = a.get("directie") or "necunoscut"
            if directie not in _ca.DIRECTII:
                directie = "necunoscut"
            decl = [str(x)[:16] for x in (a.get("declaratii_atinse") or [])]
            rel = _ca.relevanta_din(directie, decl)
            if _repo.insert_public(cur, sursa, url, rel, dv, directie, decl, a, dp):
                noi.append(dict(a, _relevanta=rel))   # relevanța DERIVATĂ (nu cea din răspuns), pentru notificare
    if comite:
        conn.commit()
    return noi


# ── [17.5-A5, AC739] IDENTITATEA ACTULUI: același act venit din surse diferite e o singură propunere ─────────────────────────────────
# Cheia unei propuneri e actul juridic: tipul (ordin / HG / OUG / lege / decizie), emitentul (dacă apare), numărul normalizat (fără
# punctul miilor: 1.444 = 1444) și anul. Un titlu fără număr („Procedură privind stabilirea din oficiu a CAS și CASS…”) se leagă de
# actul la care trimite rezumatul sau URL-ul canonic al portalului, numai dacă trimiterea e UNICĂ; altfel rămâne separat, de verificat.
# Numerele egale cu ani sau emitenți diferiți rămân acte distincte.
_TIPURI_ACT = (("ordin", "ordin"), ("hot", "hg"), ("hg", "hg"), ("ordonan", "oug"), ("oug", "oug"), ("leg", "lege"), ("decizi", "decizie"))
_REF_ACT = re.compile(
    r"\b(?P<tip>ordin(?:ul)?|hot[aă]r[aâ]re[a]?(?:\s+a\s+guvernului)?|hg|ordonan[tț]a\s+de\s+urgen[tț][aă](?:\s+a\s+guvernului)?|oug|"
    r"lege[a]?|decizi[ae])\s+(?:comun\s+)?(?:(?:al|a)\s+)?(?:pre[sș]edintelui\s+)?"
    r"(?:(?P<em>ANAF|MFP|MF|ministrului\s+finan[tț]elor(?:\s+publice)?)\s+)?(?:nr\.?|num[aă]rul)\s*"
    r"(?P<nr>\d{1,3}(?:\.\d{3})+|\d+)\s*(?:/\s*(?P<an1>\d{4})|din\s+(?:\d{1,2}\s+[a-zăâîșț]+\s+)?(?P<an2>\d{4}))",
    re.IGNORECASE)
_URL_PORTAL = re.compile(r"legislatie\.just\.ro/Public/DetaliiDocument/(\d+)", re.IGNORECASE)


def _tip_act(t):
    t = t.lower()
    return next(v for k, v in _TIPURI_ACT if t.startswith(k))


def _emitent(e):
    if not e:
        return None
    e = e.upper()
    return "MF" if e.startswith(("MF", "MINISTRUL")) else e


def acte_citate(text):
    """PURĂ. Mulțimea actelor citate într-un text: {(tip, emitent sau None, număr, an)}."""
    return {(_tip_act(m.group("tip")), _emitent(m.group("em")), m.group("nr").replace(".", ""), m.group("an1") or m.group("an2"))
            for m in _REF_ACT.finditer(str(text or ""))}


def cheie_act(titlu, rezumat=None, url=None):
    """PURĂ. Cheia actului unei propuneri: din titlu; titlul fără număr -> trimiterea UNICĂ din rezumat, apoi URL-ul canonic al
    portalului; altfel None (propunerea rămâne separată). -> (tip, emitent|None, număr, an) sau ("url", id) sau None."""
    for text in (titlu, rezumat):
        acte = acte_citate(text)
        if len(acte) == 1:
            return next(iter(acte))
        if len(acte) > 1:
            return None   # titlul sau rezumatul numește mai multe acte: nu se alege unul
    m = _URL_PORTAL.search(str(url or ""))
    return ("url", m.group(1)) if m else None


def grupeaza_propuneri(randuri):
    """[17.5-A5, AC739] PURĂ. Propunerile (rânduri din `alerte_fiscale`, cele mai noi întâi) -> grupuri pe act, în ordinea primei
    apariții. Emitentul lipsă dintr-o reprezentare se potrivește cu UN SINGUR emitent cunoscut al aceluiași (tip, număr, an); cu doi
    sau mai mulți, rândul rămâne separat. Fiecare grup păstrează toate reprezentările (sursa, titlul, rezumatul, URL-ul, data)."""
    chei = [cheie_act(r.get("titlu"), r.get("rezumat"), r.get("url")) for r in randuri]
    cunoscute = {}
    for k in chei:
        if k and k[0] != "url" and k[1]:
            cunoscute.setdefault((k[0], k[2], k[3]), set()).add(k[1])
    proceduri = {}
    for i, (r, k) in enumerate(zip(randuri, chei)):
        if not k or k[0] == "url":
            continue
        if not k[1]:
            em = cunoscute.get((k[0], k[2], k[3]), set())
            k = (k[0], next(iter(em)), k[2], k[3]) if len(em) == 1 else (k if not em else None)
            chei[i] = k
        if k:
            for camp in ("titlu", "rezumat"):
                titlu = " ".join((r.get(camp) or "").casefold().split()).rstrip(".")
                m = re.search(r"\baprobarea procedurii (privind .+)$", titlu)
                if m:
                    proceduri.setdefault(m[1], set()).add(k)
    grupuri, ordine = {}, []
    for r, k in zip(randuri, chei):
        titlu = " ".join((r.get("titlu") or "").casefold().split()).rstrip(".")
        m = re.fullmatch(r"procedur[ăa] (privind .+)", titlu)
        if m and (not k or k[0] == "url") and not acte_citate(r.get("rezumat")):
            potriviri = proceduri.get(m[1], set())
            if len(potriviri) == 1:
                k = next(iter(potriviri))
        g = k if k else ("rand", r["id"])
        if g not in grupuri:
            grupuri[g] = []
            ordine.append(g)
        grupuri[g].append(r)
    return [grupuri[g] for g in ordine]


def buletine_din_lista(html):
    """Extrage (titlu, url) pentru buletinele PDF din pagina-index ANAF."""
    rez = []
    for m in re.finditer(r'href="([^"]*Noutati_legislative[^"]*\.pdf)"[^>]*>([^<]+)', html):
        rez.append(("Buletin " + m.group(2).strip(), m.group(1)))
    return rez[:20]


def text_din_pdf(continut):
    """Extrage text dintr-un PDF (bytes)."""
    try:
        from pypdf import PdfReader
        from io import BytesIO
        r = PdfReader(BytesIO(continut))
        return " ".join((p.extract_text() or "") for p in r.pages)[:12000]
    except Exception:
        return ""


def _procesat(conn, titlu):
    with conn.cursor() as cur:
        return _repo.select_public(cur, titlu) is not None


def ruleaza(max_buletine=3):
    """[P5 val 3, 11.09.2026] NU mai primeste o conexiune. Cele doua descarcari au termen de 30 s
    fiecare, iar forma dinainte le facea cu o conexiune din pool in mana — pentru tot lotul.

    Acum: HTTP fara conexiune -> tranzactie scurta pentru citirea `_procesat` -> HTTP fara
    conexiune -> tranzactie scurta pentru scriere. `_procesat` ramane unde era, ca verificare de
    DINAINTE, si `salveaza` marcheaza buletinul chiar si fara alerte — idempotenta, neschimbata.
    [17.5-A5, AC746] Marcajul „procesat” cere un buletin CITIT (PDF 200 cu text) și analizat; o sursă necitită se reia.
    """
    from core import db
    toate_noi = []
    try:
        r = requests.get(SURSA_LISTA, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
    except Exception as e:
        CADERI.append("lista ANAF")
        print(f"lista: EROARE {e}")
        return []
    procesate = 0
    for titlu, href in buletine_din_lista(r.text):
        with db.get_conn() as conn:                 # scurta, doar citirea
            deja = _procesat(conn, titlu)
        if deja:
            continue
        if procesate >= max_buletine:
            CADERI.append("buletine ANAF restante")
            break
        procesate += 1
        url = href if href.startswith("http") else BAZA + href.lstrip("/")
        stare = "?"
        try:                                        # fara nicio conexiune in mana
            rb = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            stare = rb.status_code
            text = text_din_pdf(rb.content) if rb.status_code == 200 else ""
        except Exception as e:
            print(f"{titlu}: EROARE la descărcare {e}")
            text = ""
        if not text:
            # [17.5-A5, AC746] sursa necitită (PDF indisponibil — 503, eroare de rețea — sau fără text extras) NU e „0 modificări
            # relevante”: buletinul nu se marchează procesat, deci se recitește la rularea următoare. Numai un buletin citit și
            # analizat se marchează (chiar cu zero alerte — idempotența rezultatului rămâne).
            CADERI.append("PDF ANAF")
            print(f"{titlu}: necitit (stare {stare}), se reia la rularea următoare")
            continue
        try:
            alerte = analizeaza(text)
        except RuntimeError:
            CADERI.append("analiză buletin ANAF")
            continue
        with db.get_conn() as conn:                 # scurta, doar scrierea
            # marcam buletinul ca procesat chiar si fara alerte (idempotenta)
            salveaza(conn, "anaf_buletin", [{"titlu": titlu, "rezumat": _cate(len(alerte), "modificare relevantă", "modificări relevante"), "relevanta": "info"}], url, comite=False)
            toate_noi += salveaza(conn, "anaf_alerta", alerte, url)
            conn.commit()
    return toate_noi


# ── A DOUA SURSĂ: Portalul Legislativ (legislatie.just.ro) ─────────────────────────────────────────────────────────────────────────
# [17.10.2026, lotul 7 pct.2.6, comanda Costin verbatim în DECIZII „Lotul 6 închis”] „Alertele legislative: ultima a plecat pe 05.07. Află
# de ce s-au oprit, repară [...] (a doua sursă legislatie.just.ro, alertele importante pe canalul meu de notificare)”. Măsurat 17.10:
# pagina de buletine ANAF are ultima modificare pe 31.08 (ultimul buletin, nr. 30 din 28.08; nr. 31–35 -> 404), iar monitorul o citea ca
# SINGURĂ sursă — în timp ce ANAF a publicat în Monitorul Oficial 14 acte între 01.09 și 17.10 (portalul, emitentul ANAF), niciunul văzut.
# Portalul Ministerului Justiției listează actele după EMITENT și DATA PUBLICĂRII: `GET /Public/RezultateCautare?page=N&sectiuneact=<id
# emitent>&publicatinceputtext=AAAA/LL/ZZ&publicatsfarsittext=AAAA/LL/ZZ` (10 pe pagină), iar `/Public/DetaliiDocument/<id>` dă textul.
PORTAL = "https://legislatie.just.ro"
#: emitenții urmăriți (id-ul din lista portalului, citit 17.10.2026); ANAF și MF: orice act merge la analiză; Guvernul și Parlamentul emit
#: mult în afara fiscalului, deci numai actele al căror text pomenește un subiect fiscal (`_FISCAL`) merg la analiză
PORTAL_EMITENTI = {"239": "ANAF", "5": "Ministerul Finanțelor", "134": "Ministerul Finanțelor Publice", "3": "Guvernul", "2": "Parlamentul"}
PORTAL_TOATE = ("239", "5", "134")
_FISCAL = re.compile(r"Codul fiscal|Codului fiscal|procedur\w+ fiscal|impozit|tax[aăe] pe valoarea adăugată|TVA|contribuți\w+ sociale|"
                     r"contribuți\w+ de asigurări|salariul de bază minim|declarați\w+ fiscal|e-Factura|SAF-T", re.I)
PORTAL_ZILE = 45
PORTAL_MAX_ACTE = 25          # analize AI pe rulare
PORTAL_LIMITE_TRECERI = 8     # reluări ale listării (paginare instabilă)
PORTAL_LIMITE_CITIRI = 250       # acte citite pe rulare: cele fără subiect fiscal nu consumă din plafonul de analize
_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) iConta.eu monitor fiscal"}


def acte_din_pagina(html):
    """PURĂ. [(id document, eticheta)] din pagina de rezultate (`<nr>. ORDIN 1215 08/10/2026`)."""
    out = []
    for m in re.finditer(r'href="/Public/DetaliiDocument/(\d+)"[^>]*>\s*\d+\.\s*([^<]+)', html):
        out.append((m.group(1), " ".join(m.group(2).split())))
    return out


def _ia(url, params=None, incercari=4):
    """[17.5-Z25, AC1064] Portalul limitează cererile dese (429, măsurat 28.12.2026) și are căderi scurte (5xx): se așteaptă și se reia; după ultima
    încercare eroarea ajunge la apelant."""
    import time
    for i in range(incercari):
        time.sleep(0.5)
        r = requests.get(url, headers=_UA, timeout=60, params=params)
        if (r.status_code == 429 or r.status_code >= 500) and i < incercari - 1:
            cerut = str(r.headers.get("Retry-After") or "")
            time.sleep(min(int(cerut), 60) if cerut.isdigit() else 10 * (i + 1))
            continue
        r.raise_for_status()
        return r


def acte_portal(emitent, de, pana, pagini=40):     # Guvernul: 17 pagini în 45 de zile (măsurat 29.12)
    """Actele unui emitent publicate între `de` și `pana` (date), pe toate paginile.

    [AC1064] Portalul nu păstrează aceeași ordine între cereri: la o singură trecere lipsesc acte (măsurat 29.12: 160, apoi 159 din
    aceeași interogare). Listarea se reia și se reunește până când două treceri la rând nu mai aduc nimic nou."""
    vazute, out, fara_nou = set(), [], 0
    for _trecere in range(PORTAL_LIMITE_TRECERI):
        inainte = len(out)
        intalnite = set()
        for page in range(1, pagini + 1):
            try:
                r = _ia(PORTAL + "/Public/RezultateCautare", {
                    "page": page, "sectiuneact": emitent, "publicatinceputtext": de.strftime("%Y/%m/%d"),
                    "publicatsfarsittext": pana.strftime("%Y/%m/%d")})
                if isinstance(r.text, str) and not r.text.strip():
                    raise ValueError("răspuns gol")
                acte = acte_din_pagina(r.text)
            except Exception as exc:  # noqa: BLE001 — păstrăm actele din paginile deja citite
                CADERI.append("listare %s %s–%s pagina %s (%s)" % (
                    emitent, de, pana, page, type(exc).__name__))
                return out
            if not acte:
                break
            # O pagină exclusiv cu duplicate poate preceda alte acte.
            for act in acte:
                intalnite.add(act[0])
                if act[0] not in vazute:
                    vazute.add(act[0])
                    out.append(act)
        else:
            CADERI.append("paginare limitată %s %s–%s" % (emitent, de, pana))
            break
        # Fără rezultate după o trecere pozitivă nu înseamnă confirmare.
        stabil = len(out) == inainte and (bool(intalnite) or not out)
        fara_nou = fara_nou + 1 if stabil else 0
        if fara_nou == 2:
            break
    else:
        CADERI.append("listare instabilă %s %s–%s" % (emitent, de, pana))
    return out


def text_act(doc_id):
    """(titlul, textul) unui act din portal — titlul = prima frază care începe cu felul actului."""
    r = _ia("%s/Public/DetaliiDocument/%s" % (PORTAL, doc_id))
    t = extrage_text(r.text)
    m = re.search(r"\b(ORDIN|HOTĂRÂRE|ORDONANȚĂ DE URGENȚĂ|ORDONANȚĂ|LEGE|PROCEDURĂ|INSTRUCȚIUNI|DECIZIE)\b nr\..{0,300}", t)
    titlu = m.group(0) if m else t[:300]
    return ((titlu.rsplit(" ", 1)[0] + " …") if len(titlu) >= 300 else titlu.strip(), t)


def _marcaj(doc_id):
    return "portal:%s" % doc_id


#: [17.5-Z25, AC1064] sursele necitite la rularea curentă. Pe 21.12.2026 portalul a răspuns cu eroare la toți cei cinci emitenți, jobul a raportat
#: „OK”, iar OUG 54/2026 (publicată cu două zile înainte) n-a fost anunțată. O sursă necitită face rularea nereușită: alertă, fără bătaie.
CADERI = []


def ruleaza_portal(azi=None, max_acte=PORTAL_MAX_ACTE):
    """Actele noi din portal: fiecare intră o singură dată (marcajul `portal_act`), cu alertele extrase de analiză (`portal_alerta`).
    Ca la buletine: HTTP fără conexiune în mână, tranzacții scurte; un act eșuat la citire se reia la rularea următoare."""
    from core import db
    import datetime as _dt
    azi = azi or _dt.date.today()
    de = azi - _dt.timedelta(days=PORTAL_ZILE)
    noi, procesate, citite = [], 0, 0
    from itertools import zip_longest
    # Data actului din titlu nu este neapărat data publicării.
    # Separăm ziua care iese mâine din interval, apoi restul, fără suprapunere.
    def candidati():
        for start, stop in ((de, de), (de + _dt.timedelta(days=1), azi)):
            liste = []
            for emitent in PORTAL_EMITENTI:
                try:
                    acte = acte_portal(emitent, start, stop)
                except Exception as e:
                    print("portal %s: EROARE %s" % (PORTAL_EMITENTI[emitent], e))
                    CADERI.append("%s %s" % (PORTAL_EMITENTI[emitent], start))
                    continue
                liste.append([(emitent, i) for i, _ in acte])
            for grupa in zip_longest(*liste):
                yield start == de, grupa

    vazute = set()
    for expira, grupa in candidati():
        for pereche in grupa:
            if pereche is None:
                continue
            emitent, doc_id = pereche
            if doc_id in vazute:
                continue
            vazute.add(doc_id)
            with db.get_conn() as conn:
                with conn.cursor() as cur:
                    deja = _repo.select_marcaj(cur, "portal_act", _marcaj(doc_id))
            if deja:
                continue
            def restanta(motiv):
                if expira:
                    print("URGENT ultima zi %s: %s" % (de, motiv))
                    motiv = "ultima zi " + motiv
                CADERI.append(motiv)

            if citite >= PORTAL_LIMITE_CITIRI:
                restanta("plafon %d citiri, act restant %s" % (PORTAL_LIMITE_CITIRI, doc_id))
                return noi
            citite += 1
            try:
                titlu, text = text_act(doc_id)
                if not text.strip():
                    raise ValueError("act gol")
            except Exception as e:  # noqa: BLE001 — se reia la rularea următoare (marcajul nu se scrie)
                print("portal %s: EROARE la actul %s: %s" % (PORTAL_EMITENTI[emitent], doc_id, e))
                restanta("actul %s" % doc_id)
                continue
            de_analizat = emitent in PORTAL_TOATE or bool(_FISCAL.search(text))
            if de_analizat and procesate >= max_acte:
                restanta("plafon %d analize, act restant %s" % (max_acte, doc_id))
                continue
            if de_analizat:
                procesate += 1  # inclusiv răspuns invalid sau trunchiat
            try:
                alerte = analizeaza(text) if de_analizat else []
            except RuntimeError:
                restanta("analiză act %s" % doc_id)
                continue
            url = "%s/Public/DetaliiDocument/%s" % (PORTAL, doc_id)
            with db.get_conn() as conn:
                salveaza(conn, "portal_act", [{"titlu": _marcaj(doc_id), "rezumat": "%s — %s: %s" % (
                    PORTAL_EMITENTI[emitent], titlu[:300], _cate(len(alerte), "modificare relevantă", "modificări relevante")
                    if de_analizat else "fără subiect fiscal în text"), "relevanta": "info"}], url, comite=False)
                noi += salveaza(conn, "portal_alerta", alerte, url)

    return noi


def notifica_importante(noi):
    """Alertele `mare` -> o notificare pentru fiecare superadmin, pe canalul lui (`core/notificari.py`); restul rămân în Panou Admin ->
    Anunțuri (propunerile monitorului). Întoarce câte notificări s-au scris."""
    from core import db
    from core import notificari as _notif
    importante = [a for a in noi if a.get("_relevanta") == "mare"]
    if not importante:
        return 0
    text = "Alertă legislativă importantă: %s" % "; ".join(str(a.get("titlu", ""))[:120] for a in importante[:3])
    with db.get_conn() as conn:
        r = _notif.pentru_superadmini(conn, "alerta_legislativa", text[:1000], "deschide:anunturi")
    return r.get("trimise", 0)


def _cu_buget(f):
    """[AC1064] Un singur buget de analize AI pe rulare, comun buletinelor și portalului; se reface la ieșire."""
    def rulare():
        token = _buget.set(PORTAL_MAX_ACTE)
        try:
            return f()
        finally:
            print("Analize AI solicitate: %d/%d" % (PORTAL_MAX_ACTE - _buget.get(), PORTAL_MAX_ACTE))
            _buget.reset(token)
    return rulare


@_cu_buget
def _main():
    import sys as _sys
    from core import db
    db.init_pool()
    CADERI.clear()
    # [F103 auto] cronul zilnic 7/3/0; [AC1064] portalul se citește zilnic, nu numai lunea: un act publicat sâmbăta poate intra în vigoare luni
    noi = [] if "--doar-emitere" in _sys.argv else ruleaza()   # [P5 val 3] isi deschide singura tranzactiile scurte
    noi += ruleaza_portal(max_acte=_buget.get())            # [17.10.2026, lotul 7 pct.2.6] a doua sursa: Portalul Legislativ
    with db.get_conn() as conn:
        emise = emite_alerte_programate(conn)  # [F103 auto] si dupa detectie
    # [17.10.2026, lotul 7 pct.2.6] „alertele importante vin la mine pe canalul de notificare” — nu mai pleaca un email-rezumat pe
    # adresa de alerta; cele importante devin notificari ale superadminilor (WhatsApp / email, dupa canalul fiecaruia), toate raman in
    # Panou Admin -> Anunturi (propunerile monitorului)
    notificate = notifica_importante(noi)
    print(f"{len(noi)} alerte noi ({sum(1 for a in noi if a.get('_relevanta') == 'mare')} importante, {notificate} notificari); "
          f"{emise} anunturi automate")
    if CADERI:
        raise RuntimeError("Monitorul fiscal nu a citit toate sursele (%s). Verificați restanțele înainte de ieșirea din interval." % ", ".join(CADERI[:6]))

def emite_alerte_programate(conn):
    """[F103 auto] La 7/3/0 zile inainte de data intrarii in vigoare, anunt automat
    catre TOATE cabinetele active. Idempotent: jurnal public.alerte_emise (alerta_id, prag)."""
    emise = 0
    with conn.cursor() as cur:
        alerte = _repo.select_public_2(cur)
        for aid, titlu, rezumat, dv in alerte:
            for prag in (7, 3, 0):
                if not _repo.select(cur, dv, prag)[0]:
                    continue
                if not _repo.revendica_pragul(cur, aid, prag):
                    continue  # deja emis pragul asta (sau îl emite chiar acum altă rulare) — [lotul 10, C73 / U3] revendicat ÎNAINTE de anunțuri
                if prag == 0:
                    cap = "AZI intra in vigoare: "
                else:
                    cap = "In %s intra in vigoare: " % _cate(prag, "zi", "zile")
                mesaj = cap + (titlu or "") + ((" - " + rezumat) if rezumat else "")
                _repo.select_public_4(cur)
                ids = [_repo.insert_public_2(cur, cid, mesaj) for (cid,) in cur.fetchall()]
                _repo.leaga_trimiterea(cur, ids)   # [lotul 13, 646 c] o trimitere în lista anunțurilor din Panou Admin
                emise += len(ids)
    conn.commit()
    return emise

if __name__ == "__main__":
    from core import cron
    cron.ruleaza("monitor_fiscal", _main)
