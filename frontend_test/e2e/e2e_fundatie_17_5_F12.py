"""17.5-F12 · proba REAL a arhitectului (Claude, 29.11.2026) — fixată la fișă pe E_F11 = b8307fd2, pe copia 8019 restaurată.
Model: e2e_fundatie_17_5_F11.py (măsuri pe ID în masuri.json, capturi cu SHA-256, analiza pură aici, reluată de cititor).
Probele de ecran (IDS_ECRAN) se măsoară la 1366×768 și 603×590, fiecare cu captura ei; probele tehnice (IDS_TEHNIC) se măsoară o dată, sub cheia «tehnic», fără captură.
h.6 (AC216) nu există: constatarea nu s-a reprodus pe copie la fișă.

  h.1  martor AC241 · Istoric facturi F1, facturile storno 60 «F1A11» și 56 «F1A9»: suma afișată = câmpul API (total_de_plata, altfel total), moneda, un singur U+2212.
  h.2  AC241 · Cabinet › Consolidare: fiecare celulă = valoarea API formatată independent (U+2212, mii cu punct, două zecimale); Cash F5 negativ cerut.
  h.3  AC241 · Cabinet › De validat: nicio sumă negativă cu cratimă în fereastră; cel puțin o sumă negativă reală, toate cu U+2212.
  h.4  martor AC241 · editorul de notă (F1): câmpul sumei păstrează textul tastat, «Salvează» trimite suma ca număr, baza o păstrează; suma negativă e refuzată de server
       ca pe E_F11 (o notă nu poate avea sumă negativă: proba din ciorna r2 cu «sumă negativă A / B» nu se poate pregăti).
  h.5  AC238.b · cele 19 trasee din anexa arhitectului: exact un semn «?» pe h2-ul afișat, cu ID-ul din anexă; clicul cere /ajutor/<ID> (200) și arată textul anexei.
       Separat, cele cinci controale F11 (Control fiscal, Detaliu firmă, Detaliu termen, Verificări, Cartea mare).
  h.7  martor F11 · Control fiscal › Detaliu firmă F7 › «Rulează auditul de preluare» cu o balanță de deschidere dezechilibrată cu 1 leu (pregătită în SQL pe copie) ›
       «Deschide Solduri inițiale» › prima «←» readuce «Detaliu firmă» al aceleiași firme; singura scriere a drumului e rularea auditului.
  h.8  martor · lanțul de ciorne al CMP-ului (schemă efemeră): sold 10 × 50, ieșiri în ciornă de 2 și 4 (100,00 / 200,00), recepție antedatată 10 × 80 → 130,00 / 260,00; a doua reevaluare nu scrie.
  h.9  inventar la dată (F1, prin API): 17 × 1 și 1 × 2 la 20.10.2026, 2 × 100 la 02.11.2026; inventar la 25.10.2026 cu faptic 35 → plus 17 buc. = 17,94 lei (19 / 18 nerotunjit), notă 371 = 607 în ciornă;
       al doilea inventar la aceeași dată dă diferență 0 și nicio notă.
  h.10 martor · D406 Stocuri (F1, exportul nativ, 21–31.10.2026): A = 10 / 100,00 → 10 / 121,67 (intrare 2 / 40,00, ajustare 6,00, ieșire 2 la CMP = 24,33; intrarea din 01.11 rămâne afară); B = 3 / 21,00 la ambele capete.
  h.11 martor · concurență (schemă efemeră, două sesiuni cu PID diferit, blocarea văzută din a treia): validarea ieșirii și recepția antedatată, în ambele ordini, dau exact starea execuției în serie;
       eroarea injectată după prima scriere nu lasă urme; validarea repetată nu scrie a doua oară.
  h.12–h.14, h.16–h.19 · exemplele numerice ale contractelor 501.1–501.3 și 502.1–502.4, cerute funcțiilor din interfata_calcule_17_5_F12.txt (masoara_calcule / ASTEPTAT_CALC).
  h.15 501.4 · «Sens» are a treia opțiune «Acordare către asociat» (acordare), cu câmpurile contractului și lista închisă a conturilor creanței; nota principalului = cont ales / 5121.
  h.22 AC242 · ancorele #aj-adauga și #rf-adauga din core/test_lot10_rezumat_fix.py cer buton-secundar, câte o dată în firme.js.
  h.23 R021 · testul deschide «▾ detalii» cu clic înainte de a citi instrucțiunea; R021 scos din restanțe.   h.24 R027 · testul cere scadențele D112 27.04.2026, 25.11.2026, 21.12.2026; R027 scos din restanțe.
  h.25 e.6 · e2e_fundatie_17_5_F8.py identifică rândul .pr-rand[data-id] și răspunsul «existent», fără «#pr-lista tbody tr td»; SHA-ul din manifestul plasei e al fișierului.
  h.26 · scripts/diagnostic_plasa.py --uscat tipărește o singură comandă cu «--restaureaza» și câte un «--doar=» pentru fiecare fișier al manifestului; refuză un manifest gol.
  h.20 AC234 · NIR 3 al firmei F1: un singur loc de derulare, zona peste prag (50% la 1366, 40% la 603), subtitlul «Notele NIR-ului» și ultimul articol accesibile.
  h.21 Mișcări · «Intrare» e singurul principal vizibil, în bara de jos; «Ieșire la CMP» secundar.
  h.27 AC243 · Detaliu firmă: butonul «Marchează depusă în afara iConta.eu» are cel puțin 200 px lățime și cel mult două rânduri de text, cu textul în casetă (pe E_F11 la 603×590: 149 px).
  h.28 AC245 · «Schimbă seria / numerotarea» la o firmă cu serie: fereastra nu vorbește de «prima factură» și arată seria curentă.
O pregătire imposibilă, o listă fără rând sau un gest care nu se poate face = {"neexecutat": …} = NEEXECUTAT, niciodată PICĂ sau TRECE.
"""

import hashlib
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

LOT = "17_5_F12"
NOD = "test_fundatie_17_5_F12"
IDS_ECRAN = ("h.1", "h.2", "h.3", "h.4", "h.5", "h.7", "h.15", "h.20", "h.21", "h.27", "h.28")
IDS_TEHNIC = ("h.8", "h.9", "h.10", "h.11", "h.12", "h.13", "h.14", "h.16", "h.17", "h.18", "h.19", "h.22", "h.23", "h.24", "h.25", "h.26")
IDS = tuple(sorted(IDS_ECRAN + IDS_TEHNIC, key=lambda i: int(i[2:])))
TEHNIC = "tehnic"
DIM = ((1366, 768), (603, 590))
CONT_PROBA = "dovada.71507@sesiuneab.test"
F1 = "F1 Comert Stoc SRL"
F5 = "F5 SRL Salariati SRL"
F7 = "F7 Preluare Test SRL"
SCHEMA_F1, SCHEMA_F7 = "tenant_9049", "tenant_9057"
TOP = ".fereastra-overlay:not(.fundal) "
MINUS = "\u2212"
STORNO = {60: "F1A11", 56: "F1A9"}
SECTIUNI = ["Ce face", "Când se folosește", "Ce trebuie pregătit înainte", "Pas cu pas", "Ce iese la capăt", "Greșeli frecvente", "Reguli fiscale"]
CONTROALE_F11 = (("Control fiscal", ["F022"]), ("Detaliu firmă", ["F022"]), ("Detaliu termen", ["F081", "F093"]), ("Verificări", ["F101"]), ("Cartea mare", ["F061"]))
SEL_FIRMA = {"Consultanță fiscală": "#fa-consultanta", "Solicitări client": "#fa-solicitari", "Operațiuni speciale": "#fa-operatiuni", "Balanță de verificare": "#fa-balanta",
             "Plan de conturi": "#fa-planconturi", "Registrul de evidență fiscală": "#fa-regfiscal", "Registrul-inventar": "#fa-reginventar", "Registre art. 321": "#fa-registre321",
             "Închidere lună": "#fa-inchidere", "Acces client": "#fa-acces", "Date firmă": "#fa-datefirma"}
H2_AFISAT = {"C6": "Consolidare portofoliu"}
ANEXA_SHA = '518fbc1558f2089eb45f9a5d3613f14edebf5c23bd75d057fb8b76b33c301395'
AJUTOR = {
 # AC569: textul F269 păstrează cele 18 linii și explică schimbarea firmei din antet.
 "F269": {
  "titlu": "Firmele cabinetului (lista și migrarea)",
  "sha": "23be358657b1eb24740801b8f3a8719c55c961b5ce8eaa80242d00aa4fb30102",
  "n": 18
 },
 "F270": {
  "titlu": "Setările contului și ale cabinetului",
  "sha": "ab452af9a5d19d6bff429dc11c6b8928c0794b9d603887c7ca592e82f3a36f27",
  "n": 17
 },
 "F271": {
  "titlu": "Recomandarea aplicației către un alt cabinet",
  "sha": "242707ddd516e934ea7ed07d77034f9ea92cd3d7823aed487b7f1ce671313f7d",
  "n": 16
 },
 "F272": {
  "titlu": "Supervizorul: confruntarea dintre declarațiile firmelor",
  "sha": "bbac7dd75ba9b23e709b170ffb8281191e1fa3f7328075a395caa25f413f2bde",
  "n": 18
 },
 "F273": {
  "titlu": "Activitatea cabinetului (echipa și tiparele de erori)",
  "sha": "c199c730257f9e22b8f8bc3086339edd8029e3491def73b22c830edee00c5f0c",
  "n": 16
 },
 "F274": {
  "titlu": "Consolidarea portofoliului (cifrele tuturor firmelor)",
  "sha": "cd6921d136b6aff54b895d92e8cc74758bfc8bf55449836470718485373c29cc",
  "n": 17
 },
 "F275": {
  "titlu": "Hotărâri AGA: firmele cu profit de distribuit",
  "sha": "d65d63739bd5df975ba519ee6f5bfab9d9219dfd9b6eebc1e58f4ecf8b49bb6d",
  "n": 19
 },
 "F276": {
  "titlu": "Consultanța fiscală: măsurile legale prin care firma plătește mai puțin impozit",
  "sha": "3527bcc911073be1ce0404be13060c08ceb8570f985ac16e62dfa7610de35b9f",
  "n": 18
 },
 "F277": {
  "titlu": "Solicitările clientului (mesajele cu firma-client)",
  "sha": "dc8369a57e0f773b27c61a7419612862ca2e0c1088c2fe77534b01a29c3a5087",
  "n": 16
 },
 "F278": {
  "titlu": "Operațiunile speciale ale firmei (lista operațiunilor)",
  "sha": "43fc7243528b83b9fc449619bed5b757592bf3710fec0cdc80c6c5b69c0bb868",
  "n": 18
 },
 "F279": {
  "titlu": "Balanța de verificare lunară",
  "sha": "bf0eebbede61f6d1d02bf352cc5676c9d384b952e57aabb296e74cde75aaf5b0",
  "n": 19
 },
 "F280": {
  "titlu": "Planul de conturi al firmei și conturile analitice",
  "sha": "1692c7cf7a0efc796ff2845f3634a9219490576fb7c3f3b618fe8727536ad4af",
  "n": 18
 },
 "F281": {
  "titlu": "Registrul de evidență fiscală (impozit pe profit și persoane fizice)",
  "sha": "1c2410c1c7aa3898587742e4373cd7693612279886300122a400ca5c659b06d4",
  "n": 18
 },
 "F282": {
  "titlu": "Registrul-inventar (cod 14-1-2)",
  "sha": "c713e4b25e7ab8cb87e8c0d1ec05346547009c0d518f77704f2211ca90390eb5",
  "n": 20
 },
 "F283": {
  "titlu": "Registrele de la art. 321: nontransferuri și bunuri primite",
  "sha": "caed86d34ff4c7841b7582b8f2cbdea8c775669179dd9d88d2a40e2c65176fc7",
  "n": 18
 },
 "F284": {
  "titlu": "Închiderea lunii (controale, amortizare, regularizare TVA, blocare)",
  "sha": "23c406a45f617804f0bb885f3df18b699444cec7e500dce7a499fbe3cb007939",
  "n": 21
 },
 "F285": {
  "titlu": "Accesul clientului în portal (conturile de client ale firmei)",
  "sha": "a1a151b8b7b1401a971401816e7eb6697f9a16ef0cedbfb8a1ac8a8d9ac23eec",
  "n": 20
 },
 "F286": {
  "titlu": "Datele firmei (profilul din care se fac declarațiile)",
  "sha": "4427d8794c8e22b2e3e9ace572e982f38fa93338445b94b6e344998e27d4208a",
  "n": 20
 }
}
TRASEE = [('C1', 'cabinet', 'Firme', 'F269'), ('C2', 'cabinet', 'Setări cont', 'F270'), ('C3', 'cabinet', 'Recomandă', 'F271'), ('C4', 'cabinet', 'Supervizor', 'F272'), ('C5', 'cabinet', 'Activitate', 'F273'), ('C6', 'cabinet', 'Consolidare', 'F274'), ('C7', 'cabinet', 'Hotărâri AGA', 'F275'), ('C8', 'cabinet', 'Consultanță fiscală', 'F276'), ('F1', 'firma', 'Consultanță fiscală', 'F276'), ('F2', 'firma', 'Solicitări client', 'F277'), ('F3', 'firma', 'Operațiuni speciale', 'F278'), ('F4', 'firma', 'Balanță de verificare', 'F279'), ('F5', 'firma', 'Plan de conturi', 'F280'), ('F6', 'firma', 'Registrul de evidență fiscală', 'F281'), ('F7', 'firma', 'Registrul-inventar', 'F282'), ('F8', 'firma', 'Registre art. 321', 'F283'), ('F9', 'firma', 'Închidere lună', 'F284'), ('F10', 'firma', 'Acces client', 'F285'), ('F11', 'firma', 'Date firmă', 'F286')]

SUS = "const top = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].pop();"
TXT = "const txt = e => (e ? e.textContent.replace(/\\s+/g, ' ').trim() : null);"
VIZ = ("const viz = e => !!e && e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}) && e.getClientRects().length > 0 "
       "&& (() => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; })();")
STABIL = """() => new Promise((ok, rau) => { const t = setTimeout(() => rau(Error('pagina nedesenata')), 3000);
  requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(t); ok(true); })); })"""
JS_TITLU = "() => {" + SUS + TXT + VIZ + """ if (!top) return null; const hs = [...top.querySelectorAll('h2.pf-titlu')].filter(viz); const h = hs[0];
  const r = e => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; };
  const semne = h ? [...h.querySelectorAll('[data-ajutor]')] : [];
  const tx = h ? (() => { const g = document.createRange(); const n = [...h.childNodes].find(x => x.nodeType === 3 && x.textContent.trim()); if (!n) return null; g.selectNodeContents(n); return r(g); })() : null;
  return {antet: txt(top.querySelector('.fereastra-antet')), nr_h2: hs.length, h2: h ? txt(h).replace(/\\s*\\?\\s*$/, '') : null, text_r: tx, vp: [innerWidth, innerHeight],
          semne: semne.map(s => { const b = r(s); const el = document.elementFromPoint(b[0] + b[2] / 2, b[1] + b[3] / 2);
             return {id: s.dataset.ajutor, simbol: txt(s), vizibil: viz(s), activ: !s.disabled && s.getAttribute('aria-disabled') !== 'true', nume: s.getAttribute('aria-label'), r: b, lovit: !!el && s.contains(el)}; })}; }"""
JS_AJUTOR = "() => {" + SUS + TXT + """ if (!top) return null; const c = top.querySelector('.aj-continut');
  return {nr_ferestre_ajutor: document.querySelectorAll('.fereastra-overlay .aj-continut').length, titlu: txt(top.querySelector('.fereastra-antet')),
          linii: c ? [...c.querySelectorAll('h3.aj-sectiune-titlu, h4.aj-sec, p.aj-p')].map(e => (e.tagName === 'H4' ? '## ' : e.tagName === 'H3' ? '### ' : '') + e.textContent) : null,
          sectiuni: c ? [...c.querySelectorAll('[data-ajutor-sectiune]')].map(e => e.dataset.ajutorSectiune) : []}; }"""
JS_LOCURI = "() => {" + SUS + TXT + VIZ + """ if (!top) return null; const corp = top.querySelector('.fereastra-corp'); const jos = top.querySelector('.fereastra-jos');
  const loc = [...top.querySelectorAll('*')].filter(e => { const s = getComputedStyle(e); return /(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 2; });
  const jt = jos ? jos.getBoundingClientRect().top : innerHeight; const cr = corp.getBoundingClientRect();
  const vazut = e => { if (!viz(e)) return false; const r = e.getBoundingClientRect(); if (r.top < cr.top - 1 || r.bottom > Math.min(jt, innerHeight) + 1) return false;
     const h = document.elementFromPoint(r.left + Math.min(r.width / 2, 40), r.top + r.height / 2); return !!h && (e.contains(h) || h.contains(e)); };
  const zone = [...top.querySelectorAll('.zona-derulare')].filter(viz).map(z => ({h: z.clientHeight, sh: z.scrollHeight, y: z.getBoundingClientRect().top}));
  const sub = [...top.querySelectorAll('h3')].find(e => /Notele NIR-ului/.test(e.textContent));
  return {vp: [innerWidth, innerHeight], titlu: txt(top.querySelector('h2.pf-titlu')), cu_zona: corp.classList.contains('cu-zona'), corp_h: corp.clientHeight, corp_sh: corp.scrollHeight,
          util: Math.min(jt, cr.bottom) - cr.top, zone: zone, locuri: loc.map(e => ({corp: e === corp, zona: e.classList.contains('zona-derulare'), h: e.clientHeight, sh: e.scrollHeight})),
          subtitlu_note: sub ? {exista: true, vazut: vazut(sub)} : {exista: false}, text: txt(top).slice(0, 400)}; }"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fmt_bani(v):
    """Formatul așteptat al unei sume afișate, independent de produs: «−1.234,56» (U+2212, punct la mii, virgulă, două zecimale)."""
    d = Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    s = "{:,.2f}".format(abs(d)).replace(",", "X").replace(".", ",").replace("X", ".")
    return (MINUS if d < 0 else "") + s


RX_CRATIMA = re.compile(r"(?<![0-9A-Za-zĂÂÎȘȚăâîșț./])-\d{1,3}(?:\.\d{3})*,\d{2}(?!\d)")
RX_MINUS = re.compile(MINUS + r"\d{1,3}(?:\.\d{3})*,\d{2}(?!\d)")


def amprenta_dovezi(d):
    h = hashlib.sha256()
    for n in ("masuri.json", "capturi.json", "pregatire.json"):
        h.update(hashlib.sha256((d / n).read_bytes()).digest())
    return h.hexdigest()


def nume_png(i, z, sufix=""):
    return "%s%s_%s.png" % (i.replace(".", ""), ("_" + sufix) if sufix else "", z)


# ───────────────────────── analizele (pure; le reia cititorul) ─────────────────────────
def a_h1(m):
    r = []
    for fid, doc in STORNO.items():
        x = (m.get("facturi") or {}).get(str(fid))
        if not x:
            r.append("factura %d «%s» fără măsură" % (fid, doc))
            continue
        api = x["api"]
        v = api.get("total_de_plata") if api.get("total_de_plata") not in (None, "") else api.get("total")
        astept = "%s %s" % (fmt_bani(v), api.get("moneda") or "RON")
        if Decimal(str(v)) >= 0:
            r.append("%s: valoarea API nu e negativă (%s)" % (doc, v))
        ref, moneda = {60: (59, "RON"), 56: (55, "EUR")}[fid]
        if (api["id"], api["numar"], api["storno_din_id"], api["moneda"], x["doc_dom"]) != (fid, doc, ref, moneda, doc):
            r.append("identitatea facturii sau moneda diferă între rând și document")
        if not re.search(r"(?<![\d.,])" + re.escape(astept) + r"(?![\w.,])", x.get("text") or ""):
            r.append("%s: rândul «%s» nu conține «%s»" % (doc, (x.get("text") or "")[:120], astept))
        if (x.get("text") or "").count(MINUS) != 1 or RX_CRATIMA.search(x.get("text") or ""):
            r.append("%s: semnul nu e exact un U+2212 («%s»)" % (doc, (x.get("text") or "")[:120]))
    pozitiv = m["pozitiv"]
    if Decimal(str(pozitiv["suma"])) <= 0 or pozitiv["doc"] != pozitiv["doc_dom"]:
        raise Nejudecabil("lipsește factura pozitivă de control")
    if pozitiv["text"] != fmt_bani(pozitiv["suma"]) + " " + pozitiv["moneda"]:
        r.append("suma sau semnul facturii pozitive a fost schimbat")
    f = m["fallback"]
    if f["id"] != 60 or f["doc_dom"] != STORNO[60] or f["atingeri"] < 1:
        raise Nejudecabil("înlocuirea răspunsului pentru factura 60 nu a fost exercitată")
    if not re.search(r"(?<![\d.,])−125,00 RON(?![\w.,])", f["text"]):
        r.append("total_de_plata nul: lipsește totalul distinct −125,00 RON")
    return r


def a_h2(m):
    r = []
    api, ecran = m.get("api") or {}, m.get("randuri") or []
    firme = api.get("firme") or []
    pe_nume = {}
    for x in ecran:
        pe_nume.setdefault(x[0], []).append(x[1:])
    for f in firme:
        k = f.get("kpi")
        cel = pe_nume.get(f["nume"])
        if not cel or len(cel) != 1:
            r.append("firma «%s»: %d rânduri pe ecran" % (f["nume"], len(cel or [])))
            continue
        astept = [fmt_bani(k[c]) for c in ("venituri", "cheltuieli", "profit", "cash")] if k else ["—"] * 4
        if cel[0] != astept:
            r.append("«%s»: pe ecran %s, așteptat %s" % (f["nume"], cel[0], astept))
    if len({f["nume"] for f in firme}) != len(firme) or set(pe_nume) != {f["nume"] for f in firme}:
        r.append("inventarul firmelor nu corespunde")
    t = api["total"]
    astept_t = [fmt_bani(t[c]) for c in ("venituri", "cheltuieli", "profit", "cash")]
    if (m.get("total") or [None])[1:] != astept_t:
        r.append("Total: pe ecran %s, așteptat %s" % ((m.get("total") or [None])[1:], astept_t))
    f5 = next((f for f in firme if f["nume"] == F5), None)
    if not f5 or not f5.get("kpi") or Decimal(str(f5["kpi"]["cash"])) >= 0:
        r.append("martorul Cash negativ la F5 lipsește din API")
    if len(ecran) != len(firme):
        r.append("%d rânduri pe ecran, %d firme în API" % (len(ecran), len(firme)))
    return r


def a_h3(m):
    r = []
    detalii = m["detalii"]
    if not detalii or not m.get("asteptate") or len({x["id"] for x in detalii}) != len(detalii):
        raise Nejudecabil("lipsesc notele distincte cu linii negative")
    from collections import Counter
    for nota in detalii:
        if nota["tenant"] != m["tenant"] or not nota["asteptate"] or not nota["celule"]:
            raise Nejudecabil("nota sau detaliul ei lipsește")
        proiectate = [x for x in nota["linii"] if len(x) == 3 and x[2].startswith((MINUS, "-"))]
        if [x[2] for x in nota["conturi_sql"]] != nota["asteptate"] or proiectate != nota["conturi_sql"]:
            r.append("identitatea sau ordinea liniilor din detaliul notei %s" % nota["id"])
        if Counter(nota["asteptate"]) - Counter(nota["celule"]):
            r.append("sume lipsă în detaliul notei %s" % nota["id"])
    if m.get("cratime"):
        r.append("sume negative cu cratimă în fereastră: %s" % m["cratime"][:6])
    if not m.get("minusuri") and not m.get("cratime"):
        raise Nejudecabil("nicio sumă negativă în fereastră: constatarea nu se poate judeca pe aceste date")
    lip = [s for s in (m.get("asteptate") or []) if s not in (m.get("minusuri") or [])]
    if lip:
        r.append("sumele negative ale notelor deschise lipsesc de pe ecran: %s" % lip[:6])
    return r


def a_h4(m):
    r = []
    # câmpul editabil arată suma cu virgulă zecimală, fără separator de mii și fără semn tipografic (măsurat pe E_F11, 29.11.2026)
    if m.get("inainte") != "12,34" or m.get("dupa_blur") != "56,78":
        r.append("câmpul sumei: «%s» la deschidere, «%s» după editare (așteptat «12,34», «56,78»)" % (m.get("inainte"), m.get("dupa_blur")))
    c = m.get("cereri") or []
    if len(c) != 1 or c[0].get("metoda") != "PUT" or c[0].get("url") != "/tenants/%d/jurnal/%d" % (m["tenant"], m["nid"]):
        r.append("«Salvează» n-a trimis exact un PUT pe nota %s: %s" % (m.get("nid"), [(x.get("metoda"), x.get("url")) for x in c]))
    else:
        corp = json.loads(c[0].get("corp") or "{}")
        l = (corp.get("linii") or [{}])[0]
        if len(corp.get("linii") or []) != 1 or type(l.get("suma")) is not float or l.get("suma") != 56.78 or (l.get("debit"), l.get("credit")) != ("628", "5121"):
            r.append("corpul cererii: %s" % json.dumps(corp, ensure_ascii=False)[:200])
        if corp.get("data") != "2026-11-02" or corp.get("document_ref") != m.get("document"):
            r.append("câmpurile protejate s-au schimbat: data «%s», documentul «%s»" % (corp.get("data"), corp.get("document_ref")))
    if m.get("in_baza") != [["628", "5121", "56.78"]]:
        r.append("nota recitită din bază: %s" % m.get("in_baza"))
    n = m.get("negativ") or {}
    if n.get("status") != 400 or "strict pozitivă" not in json.dumps(n.get("date"), ensure_ascii=False):
        r.append("suma negativă nu mai e refuzată ca pe E_F11: %s" % str(n)[:200])
    return r


def a_h7(m):
    r = []
    f = m.get("firma") or {}
    if m.get("sold_pregatit") != [["5121", "10001.00", "0.00"]]:
        raise Nejudecabil("pregătirea n-a lăsat 5121 = 10.001,00: %s" % m.get("sold_pregatit"))
    c = next((x for x in (m.get("constatari") or []) if x.get("eticheta") == "Balanța de deschidere"), None)
    if not c or c.get("stare") != "rosu" or (c.get("remediu") or {}).get("cod") != "importa_pas" or (c.get("remediu") or {}).get("pas") != "Solduri inițiale":
        r.append("constatarea roșie «Balanța de deschidere» cu remediul importa_pas / Solduri inițiale lipsește din raport: %s" % json.dumps(c, ensure_ascii=False)[:300])
    if m.get("nr_butoane_pas") != 1:
        r.append("butoane spre «Solduri inițiale»: %s (se cere unul)" % m.get("nr_butoane_pas"))
    d = m.get("dupa_clic") or {}
    if "Solduri inițiale" not in (d.get("antet") or "") or f.get("nume") not in (d.get("antet") or "") or d.get("nivel") != 1:
        r.append("clicul n-a deschis o singură fereastră «Solduri inițiale» a firmei: %s" % d)
    i = m.get("dupa_inapoi") or {}
    if "Detaliu firmă" not in (i.get("antet") or "") or f.get("nume") not in (i.get("antet") or "") or i.get("are_audit") != 1 or not i.get("constatare_vizibila"):
        r.append("prima «←» n-a readus auditul aceleiași firme cu constatarea: %s" % i)
    if m.get("scrieri") != [["POST", "/control-fiscal/%s/audit-preluare" % f.get("id")]]:
        r.append("scrierile drumului: %s (se cere numai rularea auditului)" % m.get("scrieri"))
    return r


def _a_semn(t, ids, h2):
    r = []
    if not t or t.get("nr_h2") != 1 or t.get("h2") != h2:
        return ["titlul ferestrei: «%s» (%s h2), așteptat «%s»" % ((t or {}).get("h2"), (t or {}).get("nr_h2"), h2)]
    s = t.get("semne") or []
    if len(s) != 1:
        return ["semne «?» în titlu: %s (se cere exact unul, %s)" % ([x.get("id") for x in s], ",".join(ids))]
    x = s[0]
    if x["simbol"] != "?" or not str(x.get("nume") or "").strip():
        r.append("semnul vizibil sau denumirea accesibilă lipsește")
    if x["id"] != ",".join(ids):
        r.append("semnul are ID-ul «%s», nu «%s»" % (x["id"], ",".join(ids)))
    if not (x.get("vizibil") and x.get("activ") and x.get("lovit")):
        r.append("semnul nu e vizibil, activ și la îndemână: %s" % {k: x.get(k) for k in ("vizibil", "activ", "lovit")})
    tr, sr = t.get("text_r"), x.get("r")
    if not tr or not sr or sr[1] + sr[3] <= tr[1] or sr[1] >= tr[1] + tr[3]:
        r.append("semnul nu stă pe rândul textului titlului (titlu %s, semn %s)" % (tr, sr))
    if sr and (sr[0] < 0 or sr[0] + sr[2] > (t.get("vp") or [0])[0]):
        r.append("semnul iese din pagină: %s" % sr)
    return r


def _a_ajutor(a, ids):
    r = []
    if not a:
        return ["fereastra de ajutor nu s-a deschis"]
    if a.get("nr_ferestre_ajutor") != 1:
        r.append("%s ferestre de ajutor (se cere una)" % a.get("nr_ferestre_ajutor"))
    for i in ids:
        c = (a.get("cereri") or {}).get(i) or {}
        if c.get("status") != 200:
            r.append("/ajutor/%s: %s" % (i, c.get("status")))
    if len(ids) == 1 and ids[0] in AJUTOR:
        e = AJUTOR[ids[0]]
        c = (a.get("cereri") or {}).get(ids[0]) or {}
        if c.get("sha_text") != e["sha"] or c.get("titlu") != e["titlu"]:
            r.append("/ajutor/%s nu întoarce textul anexei (titlu «%s», sha %s)" % (ids[0], c.get("titlu"), str(c.get("sha_text"))[:12]))
        linii = a.get("linii") or []
        if sha("\n".join(linii).encode()) != e["sha"]:
            r.append("textul din fereastra de ajutor nu e cel al anexei (%d linii, așteptat %d)" % (len(linii), e["n"]))
        if [x[3:] for x in linii if x.startswith("## ")] != SECTIUNI:
            r.append("secțiunile din fereastră: %s" % [x[3:] for x in linii if x.startswith("## ")])
        if e["titlu"] not in (a.get("titlu") or ""):
            r.append("titlul ferestrei de ajutor: «%s»" % a.get("titlu"))
    elif len(ids) > 1 and a.get("sectiuni") != ids:
        r.append("secțiunile grupului: %s, așteptat %s" % (a.get("sectiuni"), ids))
    return r


def a_h5(m):
    r = []
    tr = m.get("trasee") or {}
    for cheie, context, fereastra, fid in TRASEE:
        x = tr.get(cheie)
        if not x:
            r.append("%s «%s»: fără măsură" % (cheie, fereastra))
            continue
        if "neexecutat" in x or not x.get("titlu"):
            raise Nejudecabil("traseul %s nu a fost măsurat" % cheie)
        e = _a_semn(x.get("titlu"), [fid], H2_AFISAT.get(cheie, fereastra))
        if not e:
            e = _a_ajutor(x.get("ajutor"), [fid])
        ctx = (x.get("titlu") or {}).get("antet") or ""
        if (context == "firma") != (F1 in ctx):
            e.append("contextul ferestrei: «%s»" % ctx[:80])
        r += ["%s «%s»: %s" % (cheie, fereastra, y) for y in e]
    for nume, ids in CONTROALE_F11:
        x = (m.get("controale") or {}).get(nume)
        e = ["fără măsură"] if not x else (_a_semn(x.get("titlu"), ids, nume) or _a_ajutor(x.get("ajutor"), ids))
        r += ["control F11 «%s»: %s" % (nume, y) for y in e]
    if len(tr) != len(TRASEE) or len({json.dumps(v.get("captura")) for v in tr.values()}) != len(tr):
        r.append("observații lipsă sau capturi refolosite: %d trasee, %d capturi distincte" % (len(tr), len({json.dumps(v.get("captura")) for v in tr.values()})))
    return r


def a_h20(m):
    r = []
    f = m.get("fereastra") or {}
    if not re.match(r"NIR 3 ", f.get("titlu") or ""):
        raise Nejudecabil("fereastra măsurată nu e NIR 3: «%s»" % f.get("titlu"))
    loc = f.get("locuri") or []
    prag = Decimal("0.40") if f["vp"][0] < 700 else Decimal("0.50")
    if len(loc) > 1:
        r.append("%d locuri de derulare în fereastră" % len(loc))
    if (not f.get("cu_zona") and f.get("zone")) or not f.get("corp_h") or f["corp_h"] <= 0:
        r.append("geometria zonei nu corespunde stării ferestrei")
    if f.get("cu_zona"):
        if any(x.get("corp") for x in loc):
            r.append("corpul derulează deși fereastra are zonă")
        if len(f.get("zone") or []) != 1:
            r.append("%d zone de derulare în fereastră (se cere una)" % len(f.get("zone") or []))
        for z in f.get("zone") or []:
            if Decimal(str(z["h"])) < prag * Decimal(str(f["corp_h"])):
                r.append("zonă de %s px din corpul de %s px, sub pragul de %s" % (z["h"], f["corp_h"], prag))
    elif any(not x.get("corp") for x in loc):
        r.append("un descendent derulează într-o fereastră fără zonă")
    s = f.get("subtitlu_note") or {}
    if not s.get("exista") or not (s.get("vazut") or m.get("subtitlu_dupa_derulare")):
        r.append("subtitlul «Notele NIR-ului» nu se poate aduce în vedere: %s" % s)
    if type(m.get("ultimul_articol_accesibil")) is not bool:
        raise Nejudecabil("tabelul de articole NIR sau ultimul lui rând lipsește")
    if not m["ultimul_articol_accesibil"]:
        r.append("ultimul articol al NIR-ului nu se poate aduce întreg în vedere")
    return r


def a_h21(m):
    r = []
    b = m.get("butoane") or []
    pr = [x for x in b if x.get("primar") and x.get("vizibil")]
    if [(x["text"], x["in_bara"]) for x in pr] != [("Intrare", True)]:
        r.append("butoane cu aspect de principal vizibile: %s (se cere numai «Intrare», în bara de jos)" % [(x["text"], x["in_bara"]) for x in pr])
    i = next((x for x in b if x["text"] == "Intrare"), None)
    if not i or i["id"] != "cv-intrare" or m["scroll"] != 0 or not (i.get("vizibil") and i.get("activ") and i.get("lovit")):
        r.append("«Intrare» nu e vizibil, activ și la îndemână: %s" % i)
    e = next((x for x in b if x["text"].startswith("Ieșire")), None)
    if not e or e.get("primar") or not (e.get("activ") and e.get("vizibil")) or e["id"] != "cv-iesire":
        r.append("«Ieșire la CMP» lipsește sau e principal: %s" % e)
    etichete = {"cv-iesire": {"Ieșire la CMP", "Ieșire la CMP (nota ciornă)"}, "cv-nm-set": {"Salvează nivelul minim"}}
    for ident, texte in etichete.items():
        sec = [x for x in b if x["id"] == ident]
        if len(sec) != 1 or sec[0]["text"] not in texte or not sec[0].get("secundar_in_corp") or sec[0]["in_bara"] or sec[0]["primar"]:
            r.append("se cere un singur buton secundar în corpul ferestrei: #" + ident)
    c = m.get("clic") or {}
    if "neexecutat" in c or not c:
        raise Nejudecabil("gestul pe «Intrare» nu s-a putut face: %s" % c.get("neexecutat"))
    cr = c.get("cereri") or []
    if len(cr) != 1:
        r.append("clicul pe «Intrare» a trimis %d cereri POST …/stocuri/intrare (se cere una)" % len(cr))
    else:
        corp = json.loads(cr[0].get("corp") or "{}")
        if (corp.get("denumire"), corp.get("cantitate"), corp.get("pret_unitar"), corp.get("document")) != (c.get("denumire"), 3, 7, c.get("document")) or cr[0].get("url") != "/tenants/%d/stocuri/intrare" % c["tenant"]:
            r.append("cererea trimisă de «Intrare»: %s %s" % (cr[0].get("url"), json.dumps(corp, ensure_ascii=False)[:200]))
    if c.get("miscari") != [["intrare", "3.000", "21.00"]]:
        r.append("mișcarea scrisă de «Intrare»: %s (se cere o intrare de 3 buc. = 21,00)" % c.get("miscari"))
    return r


def a_h27(m):
    r = []
    # [r3, Claude, măsurat pe E_F11 la 1366×768] clasa .cf-extern-btn o poartă și butonul «Modifică» al unei declarații deja marcate (76 px, o altă acțiune):
    # AC243 judecă numai butoanele cu eticheta constatării; celelalte rămân în măsură, nejudecate
    b = [x for x in (m.get("butoane") or []) if x.get("text") == "Marchează depusă în afara iConta.eu"]
    if not b:
        raise Nejudecabil("niciun buton «Marchează depusă în afara iConta.eu» de măsurat")
    for x in b:
        if not 1 <= x["linii"] <= 2:
            r.append("textul butonului stă pe %s rânduri (se cer cel mult două)" % x["linii"])
        if x["h"] > 2 * x["lh"] + 12:
            r.append("butonul are %s px înălțime (peste două rânduri de text de %s px)" % (x["h"], x["lh"]))
        if x["w"] < 200:
            r.append("butonul are %s px lățime (sub 200 px textul se rupe pe mai mult de două rânduri la un font mai lat: pe producție, patru rânduri)" % x["w"])
        if not x.get("in_caseta"):
            r.append("textul iese din buton")
    return r[:4]


def a_h28(m):
    r = []
    t = m.get("text") or ""
    if "Numerotare facturi" not in (m.get("antet") or ""):
        raise Nejudecabil("clicul n-a deschis «Numerotare facturi»: «%s»" % (m.get("antet") or "")[:80])
    for rau in ("prima factură", "ai mai emis facturi până acum"):
        if rau in t.lower():
            r.append("fereastra unei firme cu serie spune «%s»" % rau)
    campuri = m["campuri"]
    if not re.fullmatch(r"[0-9]+", str(m.get("urmator", ""))):
        raise Nejudecabil("sursa următorului număr lipsește")
    if m["urmator"] not in campuri and not re.search(r"(?:următor(?:ul)?(?: număr)?|continuă de la|nr\.)\s*[:·]?\s*" + re.escape(m["urmator"]) + r"(?!\d)", t, re.I):
        r.append("lipsește următorul număr al seriei")
    if not m.get("serie") or (m["serie"] not in campuri and not re.search(r"(?<!\w)" + re.escape(m["serie"]) + r"(?!\w)", t)):
        r.append("fereastra nu arată seria curentă «%s»" % m.get("serie"))
    return r


# ───────────────────────── probele tehnice (o singură stare, cheia «tehnic») ─────────────────────────
class Nejudecabil(Exception):
    """Ridicată de o analiză când pregătirea sau măsura nu permite judecata: identificatorul e NEEXECUTAT, nici roșu, nici verde."""


def _b(x):
    """Suma la ban, ca text («6000.00»); None rămâne None."""
    if x is None:
        return None
    v = Decimal(str(x))
    if not v.is_finite() or v != v.quantize(Decimal("0.01")):
        raise ValueError("sumă nefinita sau submultipli de ban")
    return format(v, ".2f")


def _cheama(mod, nume, proiectie, *a, **k):
    """Chemarea unei funcții din interfața de calcul: {"lipsa"} dacă funcția nu există, {"refuz"} la ValueError, {"exceptie"} la orice altă eroare, altfel {"r": proiecția rezultatului}."""
    f = getattr(mod, nume, None)
    if not callable(f):
        return {"lipsa": "%s.%s" % (getattr(mod, "__name__", "?").split(".")[-1], nume)}
    try:
        r = f(*a, **k)
    except ValueError as e:
        return {"refuz": str(e)[:160]}
    except Exception as e:   # noqa: BLE001
        return {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:160])}
    try:
        return {"r": proiectie(r)}
    except Exception as e:   # noqa: BLE001
        return {"exceptie": "rezultat cu altă formă: %s: %s · %s" % (type(e).__name__, str(e)[:100], repr(r)[:160])}


def masoara_calcule(hd, cf, da):
    """Exemplele numerice ale contractelor 501.1–501.4 și 502.1–502.4, cerute funcțiilor din interfata_calcule_17_5_F12.txt.
    hd = core.hotarare_dividende, cf = core.consultanta_fiscala, da = core.decontari_asociati (cititorul și calibrarea dau aceleași module sau referința)."""
    from datetime import date
    m = {}
    # 501.1
    p_ben = lambda r: [[x["cheie"], _b(x["brut"]), _b(x["impozit"]), _b(x["net"]), x["stare"]] for x in r]
    ben = lambda regim: [{"cheie": "A", "procent": 60, "fel": "PF"}, {"cheie": "B", "procent": 40, "fel": "PJ", "regim_pj": regim}]
    zi = date(2026, 3, 16)
    m["h.12"] = {
        "E1": _cheama(hd, "dividende_pe_beneficiari", p_ben, Decimal("10000"), ben("impozabil"), zi),
        "E2": _cheama(hd, "dividende_pe_beneficiari", p_ben, Decimal("10000"), ben("scutire"), zi),
        "E3": _cheama(hd, "dividende_pe_beneficiari", p_ben, Decimal("1000.01"), ben("impozabil"), zi),
        "L": _cheama(hd, "dividende_pe_beneficiari", p_ben, Decimal("10000"), ben(None), zi),
        "2025": _cheama(hd, "dividende_pe_beneficiari", p_ben, Decimal("10000"), ben("impozabil"), date(2025, 6, 30)),
        "scutire": {k: _cheama(hd, "scutire_pj_dovedita", lambda r: r, *a) for k, a in (
            ("un_an_si_o_zi", (date(2025, 3, 15), zi, 40, True)), ("aniversare", (date(2025, 3, 16), zi, 10, True)), ("o_zi_lipsa", (date(2025, 3, 17), zi, 40, True)),
            ("sub_prag", (date(2025, 3, 15), zi, Decimal("9.99"), True)), ("conditii_necunoscute", (date(2025, 3, 15), zi, 40, None)), ("bisect", (date(2024, 2, 29), date(2025, 2, 28), 10, True)))},
    }
    # 501.2
    p_vot = lambda r: [r["adoptata"], r["pentru_persoane"], r["total_persoane"], r["pentru_parti"], r["total_parti"]]
    v = lambda parti, voturi: [{"cheie": c, "parti": p, "vot": x} for c, p, x in zip("ABC", parti, voturi.split())]
    m["h.13"] = {
        "E1": _cheama(hd, "rezultat_vot", p_vot, v((50, 30, 20), "pentru pentru impotriva")),
        "E2": _cheama(hd, "rezultat_vot", p_vot, v((50, 30, 20), "impotriva pentru pentru")),
        "E3": _cheama(hd, "rezultat_vot", p_vot, v((60, 40), "pentru impotriva")),
        "E3_act": _cheama(hd, "rezultat_vot", p_vot, v((60, 40), "pentru impotriva"), regula="capital"),
        "E4": _cheama(hd, "rezultat_vot", p_vot, v((50, 30, 20), "absent pentru pentru"), a_doua_convocare=True),
        "E4_prima": _cheama(hd, "rezultat_vot", p_vot, v((50, 30, 20), "absent pentru pentru")),
        "E4_abtinere": _cheama(hd, "rezultat_vot", p_vot, v((50, 30, 20), "pentru abtinere absent"), a_doua_convocare=True),
        "E5": _cheama(hd, "rezultat_vot", p_vot, v((50, 30, 20), "impotriva pentru pentru"), a_doua_convocare=True),
        "L": _cheama(hd, "rezultat_vot", p_vot, [{"cheie": "A", "parti": None, "vot": "pentru"}]),
        "R": _cheama(hd, "rezultat_vot", p_vot, v((50, 30, 20), "pentru pentru impotriva") + [{"cheie": "A", "parti": 50, "vot": "pentru"}]),
    }
    # 501.3
    p_t5 = lambda r: r if r is None else [_b(r["rt"]), _b(r["rd"]), _b(r["disponibil"])]
    t5 = lambda **k: _cheama(hd, "disponibil_t5", p_t5, **dict(dict(pn=Decimal("50000"), baza_rezerva=Decimal("58000"), capital_social=Decimal("10000"), rezerva_anterioara=Decimal("0"),
                                                                    rezerva_din_an=Decimal("0"), pierdere_din_an=Decimal("0"), rezerva_statutara=Decimal("0")), **k))
    m["h.14"] = {"E1": t5(), "E2": t5(rezerva_anterioara=Decimal("2000"), pierdere_din_an=Decimal("12345.67")), "E3": t5(rezerva_anterioara=Decimal("1500")),
                 "E4": t5(rezerva_din_an=Decimal("2000")), "E5": t5(rezerva_anterioara=Decimal("2000")),
                 "E6": t5(rezerva_anterioara=Decimal("2000"), pierdere_din_an=Decimal("1000"), rezerva_statutara=Decimal("3000")),
                 "peste_minim": t5(rezerva_hotarata=Decimal("3500")), "L": t5(capital_social=None)}
    # 502.1
    def p_m1(r):
        if r.get("stare") != "calculat":
            return [r.get("stare")]
        return ["calculat", [[x["cheie"], _b(x["dividende"]), _b(x["salariu"]), _b(x["mixt"])] for x in r["persoane"]], [_b(r["total"][k]) for k in ("dividende", "salariu", "mixt")]]
    a1 = lambda *x: [{"cheie": c, "procent": p, "venituri_externe": e} for c, p, e in x]
    m["h.16"] = {
        "E1": _cheama(cf, "m1_comparatie", p_m1, Decimal("72000"), a1(("A", 100, Decimal("0"))), 2026),
        "E2": _cheama(cf, "m1_comparatie", p_m1, Decimal("150000"), a1(("A", 60, Decimal("25000")), ("B", 40, Decimal("0"))), 2026),
        "E3": _cheama(cf, "m1_comparatie", p_m1, Decimal("20000"), a1(("A", 100, Decimal("24299.99"))), 2026),
        "L": _cheama(cf, "m1_comparatie", p_m1, Decimal("150000"), a1(("A", 60, Decimal("0")), ("B", 40, None)), 2026),
        "R": _cheama(cf, "m1_comparatie", p_m1, Decimal("150000"), a1(("A", 60, Decimal("0")), ("B", 39, Decimal("0"))), 2026),
    }
    for eticheta, distributie, plata in (("2017", 2017, 2026), ("2018", 2018, 2026),
                                         ("plata_ulterioara", 2018, 2027), ("nedovedit", None, 2026)):
        persoana = a1(("A", 100, Decimal("23350")))
        persoana[0]["dividende_externe"] = [dict(an_distribuire=distributie, an_incasare=plata, net=Decimal("950"))]
        m["h.16"]["E4_" + eticheta] = _cheama(cf, "m1_comparatie", p_m1, Decimal("2000"), persoana, 2026)
    # 502.2
    def p_m2(r):
        if r.get("stare") == "refuz":
            return ["refuz", _b(r["depasire"])]
        if r.get("stare") != "calculat":
            return [r.get("stare")]
        return ["calculat"] + [_b(r[k]) for k in ("ramas", "net_a", "brut_b", "net_b", "cost_a", "cost_b", "diferenta")]
    m2 = lambda luna, ant, vac, zile: _cheama(cf, "m2_vouchere", p_m2, 2026, luna, Decimal("8000"), ant, vac, zile)
    m["h.17"] = {"E1": m2(6, Decimal("23300"), Decimal("1000"), 0), "E2": m2(7, Decimal("24300"), Decimal("600"), 10), "E3": m2(6, Decimal("0"), Decimal("300"), 0),
                 "R": m2(6, Decimal("23300"), Decimal("1000.01"), 0), "L": m2(7, None, Decimal("600"), 10)}
    for k, options, anterior, propunere in (
        ("drept_aprobat", {"drept_aprobat": Decimal("500")}, 400, 101),
        ("perioada_partiala", {"factor_eligibil": Decimal("0.5")}, 12050, 101),
        ("exces_istoric", {}, 25000, 0)):
        m["h.17"][k] = _cheama(cf, "m2_vouchere", p_m2, 2026, 6, Decimal("8000"), anterior, propunere, 0, **options)
    # 502.3
    p_m4 = lambda r: [r.get("stare")] + ([_b(r[k]) for k in ("plafon", "total", "marja")] if r.get("stare") == "calculat" else [])
    m4 = lambda ca, legate, **k: _cheama(cf, "m4_marja", p_m4, Decimal("5.0985"), ca, legate, **k)
    m["h.18"] = {
        "E1_T2": m4(Decimal("300000"), [("L", Decimal("100000"))]), "E1_T3": m4(Decimal("390000"), [("L", Decimal("125000"))]),
        "E2": m4(Decimal("405000"), [("L", Decimal("104850"))]), "E2_ban": m4(Decimal("405000"), [("L", Decimal("104850.01"))]),
        "E3_T1": m4(Decimal("480000"), [], transferuri=[("2.1", Decimal("12000"))]), "E3_T2": m4(Decimal("480000"), [], transferuri=[("2.1", Decimal("12000")), ("2.1", Decimal("20000"))]),
        "E3_alta": m4(Decimal("480000"), [], transferuri=[("2.1", Decimal("12000")), ("2.2", Decimal("20000"))]), "E4": m4(Decimal("500000"), [], norma_anuala=Decimal("40000")),
        "L": m4(Decimal("500000"), [("L", None)]), "R": m4(Decimal("0"), [("L", Decimal("100000")), ("L", Decimal("100000"))]),
    }
    # 502.4
    def p_m5(r):
        if r.get("stare") != "calculat":
            return [r.get("stare")]
        return ["calculat", _b(r["baza"]), _b(r["economie"]), sorted([str(k), _b(x)] for k, x in r["contributii"].items())]
    act = lambda i, val, **k: dict(dict(id=i, valoare=Decimal(str(val)), cod=None, nou=True, pif=True, utilizare=None, software=False, metoda="liniara"), **k)
    m5 = lambda active, pc, pf, ic, if_: _cheama(cf, "m5_scutire", p_m5, active, pc, pf, ic, if_, date(2026, 6, 30))
    m["h.19"] = {
        "E1": m5([act("utilaj", 50000, cod="2.1.1"), act("program", 10000, software=True), act("folosit", 20000, cod="2.1.1", nou=False), act("nepornit", 30000, cod="2.1.1", pif=False)],
                 Decimal("80000"), Decimal("0"), Decimal("12800"), Decimal("0")),
        "E2": m5([act("hala", 80000, cod="1.1.2", utilizare=True)], Decimal("70000"), Decimal("20000"), Decimal("12000"), Decimal("3200")),
        "E2_fara_utilizare": m5([act("hala", 80000, cod="1.1.2", utilizare=False)], Decimal("70000"), Decimal("20000"), Decimal("12000"), Decimal("3200")),
        "E3": m5([act("drept", 40000, software=True)], Decimal("30000"), Decimal("0"), Decimal("1500"), Decimal("0")),
        "cod_2_10": m5([act("x", 20000, cod="2.10.1", utilizare=True)], Decimal("80000"), Decimal("0"), Decimal("12800"), Decimal("0")),
        "cod_1_2_6": m5([act("x", 20000, cod="1.2.6", utilizare=True)], Decimal("80000"), Decimal("0"), Decimal("12800"), Decimal("0")),
        "L": m5([act("utilaj", 50000, cod="2.1.1")], Decimal("80000"), Decimal("0"), None, Decimal("0")),
    }
    # 501.4 — nota principalului la acordare; martorii primirii și restituirii
    p_nota = lambda r: [[d_, c_, _b(s_)] for d_, c_, s_ in r["linii"]]
    m["h.15"] = {
        "acordare_461": _cheama(da, "nota_imprumut_asociat", p_nota, Decimal("1000"), "acordare", cont_creanta="461"),
        "acordare_2675": _cheama(da, "nota_imprumut_asociat", p_nota, Decimal("1000"), "acordare", cont_creanta="2675"),
        "acordare_fara_cont": _cheama(da, "nota_imprumut_asociat", p_nota, Decimal("1000"), "acordare"),
        "acordare_4551": _cheama(da, "nota_imprumut_asociat", p_nota, Decimal("1000"), "acordare", cont_creanta="4551"),
        "primire": _cheama(da, "nota_imprumut_asociat", p_nota, Decimal("1000"), "primire"),
        "restituire": _cheama(da, "nota_imprumut_asociat", p_nota, Decimal("1000"), "restituire"),
    }
    for cont in ("2671", "2673", "4511", "4531"):
        m["h.15"]["acordare_" + cont] = _cheama(da, "nota_imprumut_asociat", p_nota, Decimal("1000"), "acordare", cont_creanta=cont)
    for camp in ("nou", "pif", "cod"):
        activ = act("test", 50000, cod="2.1.1")
        activ[camp] = None
        m["h.19"]["necunoscut_" + camp] = m5([activ], 80000, 0, 12800, 0)
    m["h.18"]["categorie_nedovedita"] = m4(480000, [], transferuri=[(None, 12000), (None, 20000)])
    for nume, active in (
        ("transa_repetata", [act("u", 10000, cod="2.1"), act("u", 10000, cod="2.1")]),
        ("superaccelerata", [act("u", 10000, cod="2.1", metoda="superaccelerata")]),
        ("utilizare_neclara", [act("u", 50000, cod="1.1.2", utilizare=None)]),
        ("ordine_pif", [act("b", 30000, cod="2.1", data_pif=date(2026,6,15)), act("a", 10000, cod="2.1", data_pif=date(2026,6,1))])):
        m["h.19"][nume] = m5(active, 30000, 0, 1500, 0)
    return m


_R = lambda x: {"r": x}
_REFUZ = "refuz"
ASTEPTAT_CALC = {
    "h.12": {"E1": _R([["A", "6000.00", "960.00", "5040.00", "definitiv"], ["B", "4000.00", "640.00", "3360.00", "definitiv"]]),
             "E2": _R([["A", "6000.00", "960.00", "5040.00", "definitiv"], ["B", "4000.00", "0.00", "4000.00", "definitiv"]]),
             "E3": _R([["A", "600.01", "96.00", "504.01", "definitiv"], ["B", "400.00", "64.00", "336.00", "definitiv"]]),
             "L": _R([["A", "6000.00", "960.00", "5040.00", "definitiv"], ["B", "4000.00", None, None, "lipsesc_date"]]),
             "2025": _R([["A", "6000.00", "600.00", "5400.00", "definitiv"], ["B", "4000.00", "400.00", "3600.00", "definitiv"]]),
             "scutire": {"un_an_si_o_zi": _R(True), "aniversare": _R(True), "o_zi_lipsa": _R(False), "sub_prag": _R(False), "conditii_necunoscute": _R(None), "bisect": _R(True)}},
    "h.13": {"E1": _R([True, 2, 3, 80, 100]), "E2": _R([False, 2, 3, 50, 100]), "E3": _R([False, 1, 2, 60, 100]), "E3_act": _R([True, 1, 2, 60, 100]),
             "E4": _R([True, 2, 2, 50, 50]), "E4_prima": _R([False, 2, 3, 50, 100]), "E4_abtinere": _R([False, 1, 2, 50, 80]), "E5": _R([False, 2, 3, 50, 100]),
             "L": _R([None, None, None, None, None]), "R": _REFUZ},
    "h.14": {"E1": _R(["2000.00", "2000.00", "48000.00"]), "E2": _R(["0.00", "0.00", "37654.33"]), "E3": _R(["500.00", "500.00", "49500.00"]), "E4": _R(["2000.00", "0.00", "48000.00"]),
             "E5": _R(["0.00", "0.00", "50000.00"]), "E6": _R(["0.00", "0.00", "46000.00"]), "peste_minim": _R(["3500.00", "3500.00", "46500.00"]), "L": _R(None)},
    "h.16": {"E1": _R(["calculat", [["A", "55620.00", "41345.64", "49014.96"]], ["55620.00", "41345.64", "49014.96"]]),
             "E2": _R(["calculat", [["A", "68310.00", "51491.58", "53084.35"], ["B", "45540.00", "34955.70", "47555.57"]], ["113850.00", "86447.28", "100639.92"]]),
             "E3": _R(["calculat", [["A", "14370.00", None, None]], ["14370.00", None, None]]), "L": _R(["lipsesc_date"]), "R": _REFUZ},
    "h.17": {"E1": _R(["calculat", "0.00", "4490.00", "8977.99", "5251.99", "9180.00", "9179.99", "238.01"]),
             "E2": _R(["calculat", "1050.00", "4480.00", "9026.89", "5279.89", "9230.00", "9230.00", "250.11"]),
             "E3": _R(["calculat", "24000.00", "4623.00", "8293.40", "4852.40", "8480.00", "8480.00", "70.60"]), "R": _R(["refuz", "0.01"]), "L": _R(["lipsesc_date"])},
    "h.18": {"E1_T2": _R(["calculat", "509850.00", "400000.00", "109850.00"]), "E1_T3": _R(["calculat", "509850.00", "515000.00", "-5150.00"]),
             "E2": _R(["calculat", "509850.00", "509850.00", "0.00"]), "E2_ban": _R(["calculat", "509850.00", "509850.01", "-0.01"]),
             "E3_T1": _R(["calculat", "509850.00", "480000.00", "29850.00"]), "E3_T2": _R(["calculat", "509850.00", "512000.00", "-2150.00"]),
             "E3_alta": _R(["calculat", "509850.00", "480000.00", "29850.00"]), "E4": _R(["calculat", "509850.00", "510000.00", "-150.00"]), "L": _R(["lipsesc_date"]), "R": _REFUZ},
    "h.19": {"E1": _R(["calculat", "60000.00", "9600.00", [["folosit", "0.00"], ["nepornit", "0.00"], ["program", "1600.00"], ["utilaj", "8000.00"]]]),
             "E2": _R(["calculat", "50000.00", "8000.00", [["hala", "8000.00"]]]), "E2_fara_utilizare": _R(["calculat", "0.00", "0.00", [["hala", "0.00"]]]),
             "E3": _R(["calculat", "30000.00", "1500.00", [["drept", "1500.00"]]]), "cod_2_10": _R(["calculat", "0.00", "0.00", [["x", "0.00"]]]),
             "cod_1_2_6": _R(["calculat", "0.00", "0.00", [["x", "0.00"]]]), "L": _R(["lipsesc_date"])},
    "h.15": {"acordare_461": _R([["461", "5121", "1000.00"]]), "acordare_2675": _R([["2675", "5121", "1000.00"]]), "acordare_fara_cont": _REFUZ, "acordare_4551": _REFUZ,
             "primire": _R([["5121", "4551", "1000.00"]]), "restituire": _R([["4551", "5121", "1000.00"]])},
}


for _c in ("2671", "2673", "4511", "4531"):
    ASTEPTAT_CALC["h.15"]["acordare_" + _c] = _R([[_c, "5121", "1000.00"]])
for _k, _suma in (("2017", "-750.00"), ("2018", "1680.00"), ("plata_ulterioara", "-750.00")):
    ASTEPTAT_CALC["h.16"]["E4_" + _k] = _R(["calculat", [["A", _suma, None, None]], [_suma, None, None]])
ASTEPTAT_CALC["h.16"]["E4_nedovedit"] = _R(["lipsesc_date"])
for _camp in ("nou", "pif", "cod"):
    ASTEPTAT_CALC["h.19"]["necunoscut_" + _camp] = _R(["lipsesc_date"])


ASTEPTAT_CALC["h.17"].update(drept_aprobat=_R(["refuz","1.00"]), perioada_partiala=_R(["refuz","1.00"]),
                            exces_istoric=_R(["calculat","0.00","4680.00","8000.00","4680.00","8180.00","8180.00","0.00"]))
ASTEPTAT_CALC["h.18"]["categorie_nedovedita"] = _R(["lipsesc_date"])
ASTEPTAT_CALC["h.19"].update(transa_repetata=_REFUZ, superaccelerata=_REFUZ, utilizare_neclara=_R(["lipsesc_date"]),
                            ordine_pif=_R(["calculat","30000.00","1500.00",[["a","1500.00"],["b","0.00"]]]))


def _compara_calc(masurat, asteptat, cale=""):
    """Motivele pentru care măsurile unui identificator nu sunt cele așteptate; cheile trebuie să fie exact cele așteptate."""
    r = []
    if masurat is None:
        raise Nejudecabil("calculul nu a fost măsurat")
    if not isinstance(masurat, dict) or set(masurat) != set(asteptat):
        return ["%scazurile măsurate %s nu sunt cele cerute %s" % (cale, sorted(masurat) if isinstance(masurat, dict) else type(masurat).__name__, sorted(asteptat))]
    for k, a in asteptat.items():
        x = masurat[k]
        if isinstance(a, dict) and "r" not in a:
            r += _compara_calc(x, a, cale + k + ".")
        elif not isinstance(x, dict):
            r.append("%s%s: măsură fără formă" % (cale, k))
        elif "lipsa" in x:
            r.append("%s%s: funcția %s lipsește" % (cale, k, x["lipsa"]))
        elif a == _REFUZ:
            if set(x) != {"refuz"} or not isinstance(x["refuz"], str) or not x["refuz"].strip():
                r.append("%s%s: se cere refuz (ValueError), s-a obținut %s" % (cale, k, json.dumps(x, ensure_ascii=False)[:160]))
        elif json.dumps(x, sort_keys=True, allow_nan=False) != json.dumps(a, sort_keys=True, allow_nan=False):
            r.append("%s%s: %s, așteptat %s" % (cale, k, json.dumps(x, ensure_ascii=False)[:200], json.dumps(a["r"], ensure_ascii=False)[:200]))
    return r


def _a_calc(i):
    return lambda m: _compara_calc(m.get("calcule"), ASTEPTAT_CALC[i])


def a_h8(m):
    r = []
    h = m["istoric_inainte"]
    if h["articol"] != [1, "Marfa A"]:
        raise Nejudecabil("alt articol istoric")
    if h != m["istoric_dupa"]:
        r.append("mișcările sau liniile istorice s-au schimbat")
    if h["miscari"]:
        ids = [(v[0],v[1],v[2],v[5]) for v in h["miscari"]]
        if ids != [(52,1,"2026-11-24",248),(53,1,"2026-11-25",251)] or h["miscari"][-1][-1] != "validata":
            raise Nejudecabil("ID-uri prezente, alt segment sau altă stare istorică")
        # Nu se aplică o migrare pe un segment doar pentru că ID-urile coincid.
        if not all(re.search(r"F1A\D*%s(?!\d)" % n, v[3] or "") for v,n in zip(h["miscari"],(25,27))):
            raise Nejudecabil("documentele segmentului istoric nu corespund")
    if m.get("inainte") != ["100.00", "200.00"]:
        raise Nejudecabil("lanțul de probă nu pornește de la 100,00 / 200,00: %s" % m.get("inainte"))
    if m.get("dupa") != ["130.00", "260.00"]:
        r.append("după recepția antedatată de 10 × 80 ieșirile în ciornă sunt %s, nu 130,00 / 260,00" % m.get("dupa"))
    if m.get("nota_egala_cu_miscarea") is not True:
        r.append("rândul de cost al notei nu are valoarea mișcării")
    if m.get("a_doua") != []:
        r.append("a doua reevaluare a mai scris: %s" % m.get("a_doua"))
    if m.get("stari") != ["ciorna", "ciorna"]:
        r.append("ieșirile nu au rămas în ciornă: %s" % m.get("stari"))
    return r


def a_h9(m):
    r = []
    if m.get("intrari") != [[200, "17.00"], [200, "2.00"], [200, "200.00"]]:
        raise Nejudecabil("pregătirea n-a înregistrat cele trei intrări (17 × 1 și 1 × 2 la 20.10.2026, 2 × 100 la 02.11.2026): %s" % m.get("intrari"))
    x = (m.get("inventar") or {})
    rez = ((x.get("date") or {}).get("rezultate") or [{}])
    if x.get("status") != 200 or len(rez) != 1:
        return ["inventarul la 25.10.2026 n-a întors un rezultat: %s" % json.dumps(x, ensure_ascii=False)[:200]]
    if rez[0].get("articol_id") != m["articol"] or not rez[0].get("inregistrare_id"):
        r.append("articolul inventariat sau nota sa lipsește")
    if Decimal(str(rez[0].get("diferenta") or 0)) != 17 or _b(rez[0].get("valoare")) != "17.94":
        r.append("inventar la 25.10.2026 cu faptic 35: diferență %s, valoare %s (scripticul zilei e 18 buc. / 19,00 lei: plus 17 buc. = 17,94 lei; recepția din 02.11.2026 nu intră)" % (rez[0].get("diferenta"), rez[0].get("valoare")))
    mi = m.get("miscare_inventar")
    if mi != [["2026-10-25", "intrare", "17.000", "17.94"]]:
        r.append("mișcarea de inventar scrisă: %s" % mi)
    if m.get("nota") != [["2026-10-25", "ciorna", "371", "607", "17.94"]]:
        r.append("nota de inventar scrisă: %s" % m.get("nota"))
    z = (m.get("zero") or {})
    rz = ((z.get("date") or {}).get("rezultate") or [{}])
    if z.get("status") != 200 or len(rz) != 1 or rz[0].get("articol_id") != m["articol"] or Decimal(str(rz[0].get("diferenta", 1))) != 0 or rz[0].get("inregistrare_id") or m.get("note_dupa_zero") != 1:
        r.append("al doilea inventar la aceeași dată, cu faptic 35, trebuie să dea diferență 0 fără notă nouă: %s, note %s" % (json.dumps(z, ensure_ascii=False)[:160], m.get("note_dupa_zero")))
    return r


def a_h10(m):
    r = []
    if m.get("pregatire") != [200, 200, 200, 200, 200] or m.get("iesire_valoare") != "24.33":
        raise Nejudecabil("pregătirea D406 n-a reușit: %s, ieșirea %s" % (m.get("pregatire"), m.get("iesire_valoare")))
    if m.get("status") != 200:
        return ["exportul D406 Stocuri: %s" % m.get("status")]
    a, b = m.get("A") or [], m.get("B") or []
    if a != [{"um": "buc", "pret": "12.1670", "oq": "10.000", "ov": "100.00", "cq": "10.000", "cv": "121.67"}]:
        r.append("articolul A (deschidere 10 / 100,00; + 2 / 40,00; ajustare + 6,00; ieșire 2 la CMP = 24,33): %s" % a)
    if b != [{"um": "buc", "pret": "7.0000", "oq": "3.000", "ov": "21.00", "cq": "3.000", "cv": "21.00"}]:
        r.append("articolul B (3 / 21,00, fără mișcări în perioadă): %s" % b)
    return r


def a_h11(m):
    r = []
    for sens in ("A", "B"):
        c, s = m.get("cursa_" + sens) or {}, m.get("serial_" + ("AB" if sens == "A" else "BA")) or {}
        p = c.get("piduri") or {}
        if set(p) != {"A", "B"} or any(type(v) is not int or v <= 0 for v in p.values()) or p.get("A") == p.get("B") or c.get("blocat_de") != [p.get(sens)]:
            raise Nejudecabil("cursa %s: suprapunerea nu e dovedită (sesiuni %s, al doilea blocat de %s)" % (sens, p, c.get("blocat_de")))
        expected = [["2026-10-05", "intrare", "10.000", "500.00"]]
        if sens == "B":
            expected.append(["2026-10-10", "intrare", "10.000", "800.00"])
        expected.append(["2026-10-15", "iesire", "4.000", "200.00" if sens == "A" else "260.00"])
        stare = "validata" if sens == "A" else "ciorna"
        note = [[1, "validata"], [2, stare]] + ([[3, "ciorna"]] if sens == "B" else [])
        if [v[:4] for v in s["final"]] != expected or s["final"][-1][-1] != stare or s["note"] != note:
            r.append("serialul nu respectă soldul, starea sau notele cerute")
        if not s.get("final") or c.get("final") != s.get("final") or c.get("note") != s.get("note") or c.get("coduri") != s.get("coduri"):
            r.append("cursa %s: starea finală %s / %s / %s diferă de execuția în serie %s / %s / %s" % (sens, c.get("final"), c.get("note"), c.get("coduri"), s.get("final"), s.get("note"), s.get("coduri")))
    if (m.get("serial_AB") or {}).get("coduri") != {"A": "ok", "B": "CMP_LANT_VALIDAT"} or (m.get("serial_BA") or {}).get("coduri") != {"B": "ok", "A": "CMP_PREFIX_IN_CIORNA"}:
        r.append("execuțiile în serie nu dau refuzurile cunoscute: %s; %s" % ((m.get("serial_AB") or {}).get("coduri"), (m.get("serial_BA") or {}).get("coduri")))
    a = m.get("atomic") or {}
    if a.get("dupa_injectie_egal") is not True:
        r.append("eroarea injectată după prima scriere a lăsat urme")
    if a.get("validare_1") != "ok" or a.get("validare_2") != "nota nu e ciorna" or a.get("note") != [[1, "validata"], [2, "validata"]] or a.get("nr_miscari") != 2:
        r.append("repetarea validării: %s" % a)
    return r


ETICHETE_H15 = ("op-asociat", "op-contract_nr", "op-contract_data", "op-scadenta", "op-relatie", "op-dobanda_contract", "op-cont_creanta")


MOTIVE_H15 = {
    "op-asociat": "Firma nu are asociați în registru la această dată (Date firmă → Asociați)",
    "op-cont_creanta": "Alege relația, dobânda și scadența: contul potrivit apare după ele",
}
TITLURI_H15 = {"op-asociat": "Beneficiarul", "op-contract_nr": "Numărul contractului"}


JS_ARTICOL_NIR = "async () => {" + SUS + """
    const tabel = top.querySelector('#nir-detaliu-linii');
    const u = tabel?.querySelector('tbody tr:last-child');
    if (!u) return null;
    u.scrollIntoView({block:'nearest', inline:'nearest'});
    await new Promise(ok => setTimeout(ok, 300));
    const b = u.getBoundingClientRect(), jos = top.querySelector('.fereastra-jos');
    let l = 0, r = innerWidth, t = 0, j = jos ? Math.min(innerHeight, jos.getBoundingClientRect().top) : innerHeight;
    for (let a = u.parentElement; a; a = a.parentElement) {
        const c = getComputedStyle(a), box = a.getBoundingClientRect();
        if (/^(auto|scroll|hidden|clip)$/.test(c.overflowX)) {
            l = Math.max(l, box.left + a.clientLeft); r = Math.min(r, box.left + a.clientLeft + a.clientWidth);
        }
        if (/^(auto|scroll|hidden|clip)$/.test(c.overflowY)) {
            t = Math.max(t, box.top + a.clientTop); j = Math.min(j, box.top + a.clientTop + a.clientHeight);
        }
    }
    if (b.width <= 2 || b.height <= 2 || b.left < l-1 || b.right > r+1 || b.top < t-1 || b.bottom > j+1) return false;
    const dx = Math.min(8, b.width/4), dy = Math.min(4, b.height/4);
    return [b.top+dy,b.bottom-dy].every(y => [b.left+dx,b.right-dx].every(x => u.contains(document.elementFromPoint(x,y))));
}"""


JS_FORMULAR_H15 = "() => {" + SUS + VIZ + TXT + """
    const campuri = {}, liste = {}, etichete = {};
    const referinta = top.querySelector('label[for="op-fel"]');
    for (const id of ['op-asociat','op-contract_nr','op-contract_data','op-scadenta','op-relatie','op-dobanda_contract','op-cont_creanta']) {
        const control = top.querySelector('#' + id), camp = control?.closest('.camp');
        const l = camp?.querySelector('label[for="' + id + '"]');
        etichete[id] = l ? {text: txt(l), vizibil: viz(l), cerut: l.scrollWidth, loc: l.clientWidth,
            font: parseFloat(getComputedStyle(l).fontSize), font_ds: referinta ? parseFloat(getComputedStyle(referinta).fontSize) : null} : null;
        campuri[id] = viz(control);
        if (!['op-asociat','op-cont_creanta'].includes(id)) continue;
        if (control?.tagName !== 'SELECT' || !camp) { liste[id] = null; continue; }
        const optiuni = [...control.options].filter(o => o.value && !o.hidden && !o.hasAttribute('data-alege'));
        const motive = [...camp.querySelectorAll('.stare-goala')].filter(viz);
        const grup = control.previousElementSibling, dupa = control.nextElementSibling;
        const radio = grup?.matches('.alegere-butoane') ? [...grup.querySelectorAll('button[data-valoare]')].filter(viz) : [];
        const radioCorect = optiuni.length > 0 && radio.length === optiuni.length &&
            optiuni.every(o => radio.some(b => b.dataset.valoare === o.value && txt(b) === (o.dataset.buton || txt(o)).trim() && b.disabled === (control.disabled || o.disabled)));
        const cautare = control.classList.contains('ds-lista-sursa') && dupa?.matches('.ds-lista') &&
            viz(dupa.querySelector('.ds-lista-titlu, .ds-lista-cauta'));
        const unica = id === 'op-asociat' && optiuni.length === 1 && grup?.matches('.alegere-text') && viz(grup) &&
            txt(grup) === (optiuni[0].dataset.buton || txt(optiuni[0])).trim();
        const controlActiv = !control.disabled && (viz(control) || radioCorect || !!cautare || !!unica);
        liste[id] = {valori: optiuni.map(o => o.value), control: controlActiv,
            motive: motive.map(el => ({text: txt(el), inline: el.classList.contains('stare-goala--inline')}))};
        campuri[id] = optiuni.length ? controlActiv : motive.length > 0;
    }
    return {campuri, etichete, liste};
}"""


def a_h15(m):
    r = _compara_calc(m.get("calcule"), ASTEPTAT_CALC["h.15"])
    e = m.get("ecran") or {}
    if e.get("optiuni_inainte") is None:
        raise Nejudecabil("formularul «Împrumut asociat» nu s-a deschis")
    if [x[0] for x in e.get("optiuni_inainte")] != ["primire", "restituire", "acordare"] or (e.get("optiuni_inainte") or [[None, None]] * 3)[2][1] != "Acordare către asociat":
        r.append("opțiunile câmpului «Sens»: %s (se cere a treia: acordare · «Acordare către asociat»)" % e.get("optiuni_inainte"))
        return r
    lipsa = [k for k in ("op-asociat", "op-contract_nr", "op-contract_data", "op-scadenta", "op-cont_creanta") if not (e.get("campuri") or {}).get(k)]
    if lipsa:
        r.append("la «Acordare către asociat» lipsesc de pe ecran câmpurile %s" % lipsa)
    # [17.5-F13] etichetele celor șapte câmpuri ale acordării: prezente, vizibile și întregi (textul nu cere mai mult loc decât are eticheta)
    et = e.get("etichete")
    if not isinstance(et, dict) or set(et) != set(ETICHETE_H15):
        raise Nejudecabil("măsura etichetelor acordării lipsește sau e incompletă")
    for k in ETICHETE_H15:
        x = et[k]
        if not isinstance(x, dict) or not x.get("vizibil") or not (x.get("text") or "").strip():
            r.append("câmpul #%s al acordării nu are etichetă vizibilă" % k)
        elif not (type(x.get("cerut")) is int and type(x.get("loc")) is int and x["loc"] > 0 and x["cerut"] > 0):
            raise Nejudecabil("măsura etichetei #%s nu are lățimile" % k)
        elif x["cerut"] > x["loc"] + 1:
            r.append("eticheta «%s» (#%s) nu încape în locul ei: cere %d px, are %d px (se suprapune cu câmpul vecin)" % (x["text"], k, x["cerut"], x["loc"]))
        else:
            if k in TITLURI_H15 and x["text"].rstrip("* ").strip() != TITLURI_H15[k]:
                r.append("etichetă incorectă la #" + k)
            font, referinta = x.get("font"), x.get("font_ds")
            if not all(type(v) in (int, float) and v > 0 for v in (font, referinta)):
                raise Nejudecabil("lipsește măsurarea fontului la #" + k)
            if font + 0.01 < referinta:
                r.append("eticheta folosește un font mai mic decât eticheta DS la #" + k)
    liste = e["liste"]
    for k, motiv in MOTIVE_H15.items():
        o = liste[k]
        if o is None:
            r.append("lipsește selectul sursă #" + k)
            continue
        if not isinstance(o["valori"], list) or type(o["control"]) is not bool or not isinstance(o["motive"], list):
            raise Nejudecabil("măsură incompletă la #" + k)
        if o["valori"]:
            if not o["control"] or o["motive"]:
                r.append("listă populată fără alegerea ei sau cu motiv rezidual la #" + k)
        elif o["control"] or o["motive"] != [{"text": motiv, "inline": True}]:
            r.append("lista goală nu arată o singură dată motivul ei în stare-goala--inline la #" + k)
    conturi = e.get("conturi") or []
    if e.get("cont_initial") != "" or "" not in conturi or len(conturi) != len(set(conturi)) or set(conturi) - {"", "2671", "2673", "2675", "4511", "4531", "461"}:
        r.append("lista conturilor creanței: %s, valoarea inițială «%s» (se cere lista închisă 2671, 2673, 2675, 4511, 4531, 461, nealeasă)" % (e.get("conturi"), e.get("cont_initial")))
    if "4531" in conturi and "Decontări cu entitățile asociate și entitățile controlate în comun" not in (e.get("text_4531") or ""):
        r.append("opțiunea 4531 nu poartă denumirea întreagă: «%s»" % e.get("text_4531"))
    if "nu există în aplicație" in (e.get("text") or ""):
        r.append("fereastra mai spune că acordarea «nu există în aplicație»")
    return r


def a_h22(m):
    r = []
    for b in ("aj-adauga", "rf-adauga"):
        if (m.get("test") or {}).get(b) != "buton-secundar":
            r.append("ancora #%s din core/test_lot10_rezumat_fix.py cere «%s», nu buton-secundar" % (b, (m.get("test") or {}).get(b)))
        if (m.get("firme") or {}).get(b) != 1:
            r.append("ancora #%s cu buton-secundar apare de %s ori în firme.js (se cere o dată)" % (b, (m.get("firme") or {}).get(b)))
    if (m.get("test") or {}).get("bl-prec-salveaza") != "buton-secundar":
        r.append("martorul bl-prec-salveaza s-a schimbat: %s" % (m.get("test") or {}).get("bl-prec-salveaza"))
    return r


def a_h23(m):
    r = []
    if not m.get("gasit"):
        raise Nejudecabil("testul test_def_305_nota_cotei_si_localitatea_din_vies nu se găsește în e2e_lot72_facturi.py")
    if not m.get("deschide_detalii"):
        r.append("testul R021 nu deschide «▾ detalii» cu un clic înainte de a citi instrucțiunea")
    if m.get("citeste_ascuns"):
        r.append("testul R021 citește instrucțiunea cu textContent (text ascuns)")
    if not m.get("verifica_vies") or not m.get("dublin"):
        r.append("testul R021 nu mai face gestul «Verifică» și nu mai cere IE / DUBLIN 2")
    if m.get("in_restante"):
        r.append("R021 e încă în scripts/poarta_e2e_restante.txt")
    return r


def a_h24(m):
    r = []
    if not m.get("gasit"):
        raise Nejudecabil("testul test_pozitie_f081_termenul_d112_e_25_ale_lunii_urmatoare_pe_zi_lucratoare nu se găsește în e2e_pozitii_validate.py")
    lipsa = [d_ for d_ in ("27.04.2026", "25.11.2026", "21.12.2026") if d_ not in (m.get("date") or [])]
    if lipsa:
        r.append("testul R027 nu cere scadențele D112 %s" % lipsa)
    if m.get("in_restante"):
        r.append("R027 e încă în scripts/poarta_e2e_restante.txt")
    return r


def a_h25(m):
    r = []
    if m.get("selector_vechi") != 0:
        r.append("e2e_fundatie_17_5_F8.py mai folosește selectorul «#pr-lista tbody tr td» (%s)" % m.get("selector_vechi"))
    if not m.get("rand_produs") or not m.get("existent"):
        r.append("proba e.6 nu identifică rândul .pr-rand[data-id] al produsului și răspunsul «existent»")
    if m.get("manifest_sha") is not True:
        r.append("SHA-ul din scripts/plasa_16_2.manifest nu e al fișierului e2e_fundatie_17_5_F8.py din arbore")
    return r


def probe_diagnostic(script, temp):
    import os
    import shutil
    import subprocess
    import sys
    root = Path(temp) / "arbore"
    scripts = root / "scripts"
    tests = root / "frontend_test/e2e"
    scripts.mkdir(parents=True)
    tests.mkdir(parents=True)
    diagnostic = scripts / "diagnostic_plasa.py"
    shutil.copyfile(script, diagnostic)
    runner = scripts / "rulare_8019.sh"
    runner.write_text("""#!/bin/sh
printf '%s\\n' "$@" >> "$F12_ARGS"
exit 91
""", encoding="utf-8")
    runner.chmod(0o755)
    files = ["e2e_proba_a.py", "e2e_proba_b.py"]
    lines = []
    for name in files:
        path = tests / name
        path.write_text("def test_exemplu(): pass\n")
        rel = path.relative_to(root).as_posix()
        lines.append(f"{rel}\t{sha(path.read_bytes())}\t1\tpython -m pytest -q {rel}")
    manifest = scripts / "plasa_16_2.manifest"
    log = root / "args"
    iesire = root / "iesire"
    out = {}
    for label, rows, dry in (("uscat", lines, True), ("normal", lines, False),
                             ("gol", [], False), ("duplicat", lines + lines[:1], False),
                             ("sha", [lines[0].replace(lines[0].split("\t")[1], "0"*64)], False),
                             ("cale", [lines[0].replace(files[0], "absent.py")], False)):
        manifest.write_text("\n".join(rows) + "\n")
        log.unlink(missing_ok=True)
        cmd = [sys.executable, str(diagnostic)] + (["--uscat"] if dry else []) + [str(iesire)]
        r = subprocess.run(cmd, cwd=root, env=dict(os.environ, F12_ARGS=str(log)), capture_output=True, text=True, timeout=30)
        out[label] = {"rc": r.returncode, "argv": log.read_text().splitlines() if log.exists() else []}
    return out, str(iesire)


def a_h26(m):
    r = []
    if not m.get("exista"):
        return ["scripts/diagnostic_plasa.py lipsește"]
    if m.get("rc") != 0 or len(m.get("comenzi") or []) != 1:
        return ["«diagnostic_plasa.py --uscat» trebuie să tipărească exact un rând «COMANDA: …» cu ieșirea 0: rc %s, %s rânduri · %s" % (m.get("rc"), len(m.get("comenzi") or []), (m.get("stderr") or "")[:200])]
    import shlex
    c = shlex.split(m["comenzi"][0])
    if c and Path(c[0]).name in ("bash", "sh"):
        c = c[1:]
    if len(c) < 4 or not (c[0] == "scripts/rulare_8019.sh" or Path(c[0]).resolve() == (Path(m.get("radacina", ".")) / "scripts/rulare_8019.sh").resolve()) or c[1] != "--restaureaza" or c[3:] != ["--arbore"] + ["--doar=" + f for f in m["manifest"]] or c[2] != m["iesire"]:
        r.append("alt rulator, destinație, mod sau argument suplimentar")
    doar = [x.split("=", 1)[1] for x in c if x.startswith("--doar=")]
    if "--restaureaza" not in c or doar != m.get("manifest"):
        r.append("comanda tipărită nu are «--restaureaza» și câte un «--doar=<fișier>» pentru fiecare fișier al manifestului, în ordinea lui: %s cerute, %s tipărite" % (len(m.get("manifest") or []), len(doar)))
    probe = m["probe"]
    for situatie in ("gol", "duplicat", "sha", "cale"):
        if probe[situatie]["rc"] == 0 or probe[situatie]["argv"]:
            r.append(situatie + ": manifest invalid acceptat sau rulator lansat")
    argv = ["--restaureaza", m["iesire_proba"], "--arbore", "--doar=e2e_proba_a.py", "--doar=e2e_proba_b.py"]
    if probe["uscat"] != {"rc": 0, "argv": []} or probe["normal"]["argv"] != argv or probe["normal"]["rc"] == 0:
        r.append("mod uscat, selecție sau refuzul rulatorului pierdut")
    if not m.get("manifest"):
        r.append("manifestul plasei n-a dat niciun fișier")
    if m.get("rc_fara_manifest") in (0, None):
        r.append("cu un manifest fără niciun fișier scriptul trebuie să refuze (ieșire nenulă): rc %s" % m.get("rc_fara_manifest"))
    return r


ANALIZE = {"h.8": a_h8, "h.9": a_h9, "h.10": a_h10, "h.11": a_h11, "h.12": _a_calc("h.12"), "h.13": _a_calc("h.13"), "h.14": _a_calc("h.14"), "h.15": a_h15, "h.16": _a_calc("h.16"),
           "h.17": _a_calc("h.17"), "h.18": _a_calc("h.18"), "h.19": _a_calc("h.19"), "h.22": a_h22, "h.23": a_h23, "h.24": a_h24, "h.25": a_h25, "h.26": a_h26,
           "h.1": a_h1, "h.2": a_h2, "h.3": a_h3, "h.4": a_h4, "h.5": a_h5, "h.7": a_h7, "h.20": a_h20, "h.21": a_h21, "h.27": a_h27, "h.28": a_h28}


def stari(i):
    """Stările în care se măsoară un identificator: cele două rezoluții pentru ecran, «tehnic» pentru probele tehnice."""
    return {"%dx%d" % d for d in DIM} if i in IDS_ECRAN else {TEHNIC}


def verdict(i, motive):
    """motive = {stare: [motive] | {"neexecutat": text}} -> «trece» | «pica» | «neexecutat»."""
    if any(isinstance(v, dict) for v in motive.values()) or set(motive) != stari(i):
        return "neexecutat"
    return "trece" if all(not v for v in motive.values()) else "pica"


def analiza(masuri):
    out = {}
    for i in IDS:
        out[i] = {}
        for z, m in (masuri.get(i) or {}).items():
            if not isinstance(m, dict) or "neexecutat" in m:
                out[i][z] = {"neexecutat": (m or {}).get("neexecutat") if isinstance(m, dict) else "măsură lipsă"}
            else:
                try:
                    out[i][z] = ANALIZE[i](m)
                except Nejudecabil as e:
                    out[i][z] = {"neexecutat": str(e)[:300]}
                except Exception as e:   # noqa: BLE001 — o măsură incompletă nu e roșu de produs
                    out[i][z] = {"neexecutat": "măsură incompletă: %s: %s" % (type(e).__name__, str(e)[:200])}
    return out


class Neexecutat(Exception):
    pass


def test_fundatie_17_5_F12(browser, capsys, record_property):
    from conftest import BAZA, CAPTURI, sesiune, sql
    from core.ceas_proba import MOMENT_REF
    from e2e_ferestre_17_5_Q5 import acasa, firma, origine_proba

    origine_proba(BAZA)
    if sql("SELECT current_database()")[0][0] != "iconta_test":
        raise Neexecutat("bază de test neconfirmată")
    d = Path(CAPTURI) / LOT
    d.mkdir(parents=True, exist_ok=True)
    capturi = {}
    pregatire = {"anexa_sha": ANEXA_SHA, "rezumate": {}}
    from core import firma_rezumat as _fr   # pregătirea: rezumatele firmelor cabinetului de probă (Termene, Consultanță), o dată, pe copie
    for t_id, schema in sql("SELECT id, schema_name FROM public.tenants WHERE schema_name LIKE 'tenant_90%%' ORDER BY id"):
        try:
            pregatire["rezumate"][str(t_id)] = sorted(json.loads(json.dumps(_fr.recalculeaza_firma(t_id, schema, ["termene", "hotarari_aga", "consultanta"]), default=str)).get("valori", {}))
        except Exception as e:   # noqa: BLE001 — consemnat; probele care cer rezumatul devin NEEXECUTAT dacă lista lor rămâne goală
            pregatire["rezumate"][str(t_id)] = "%s: %s" % (type(e).__name__, str(e)[:200])

    def stabil(pg):
        pg.evaluate(STABIL)

    def poza(pg, i, z, sufix=""):
        f = d / nume_png(i, z, sufix)
        if f.exists():
            raise ValueError("captură repetată: " + f.name)
        pg.screenshot(path=str(f))
        capturi[f.name] = {"id": i, "rezolutie": z, "sha256": sha(f.read_bytes())}
        return f.name

    def api(pg, cale):
        return pg.evaluate("""async (cale) => { const t = sessionStorage.getItem('iconta_token');
          const r = await fetch(cale, {headers: {Authorization: 'Bearer ' + t}, cache: 'no-store'}); let dt = null; try { dt = await r.json(); } catch (e) {}
          return {status: r.status, date: dt}; }""", cale)

    def tid(pg, nume):
        t = next((t for t in ((api(pg, "/tenants")["date"] or {}).get("tenants") or []) if t.get("nume") == nume), None)
        if not t:
            raise Neexecutat("firma %s lipsește din portofoliul contului" % nume)
        return t["id"]

    def card_cabinet(pg, titlu):
        acasa(pg)
        pg.wait_for_timeout(1200)
        c = pg.locator("button.cab-card").filter(has=pg.locator(".cab-card-titlu", has_text=re.compile("^%s$" % re.escape(titlu))))
        if titlu == "Recomandă":
            c = pg.locator("button.cab-banda").filter(has_text="Recomandă")
        c.first.wait_for(state="attached", timeout=20000)
        for _ in range(4):
            if c.first.is_visible():
                break
            pg.wait_for_timeout(800)
            for b in pg.locator("button[aria-expanded='false'][aria-controls]").all():
                if b.is_visible():
                    b.click()
                    pg.wait_for_timeout(300)
        c.first.scroll_into_view_if_needed()
        c.first.click()
        pg.wait_for_timeout(2200)
        stabil(pg)

    def semn_si_ajutor(pg, ids):
        """Titlul ferestrei de sus; dacă are exact un semn, clicul real pe el și fereastra de ajutor."""
        t = pg.evaluate(JS_TITLU)
        out = {"titlu": t, "ajutor": None}
        if t and len(t.get("semne") or []) == 1:
            cereri = {}

            def prinde(rs):
                mm = re.search(r"/ajutor/(F\d+)$", rs.url.split("?")[0])
                if mm:
                    try:
                        j = rs.json()
                    except Exception:   # noqa: BLE001
                        j = {}
                    cereri[mm.group(1)] = {"status": rs.status, "titlu": j.get("titlu"), "sha_text": sha((j.get("ajutor") or "").encode())}
            pg.on("response", prinde)
            try:
                pg.locator(TOP + "h2.pf-titlu [data-ajutor]").first.click()
                pg.wait_for_timeout(1500)
                stabil(pg)
                a = pg.evaluate(JS_AJUTOR)
                a["cereri"] = cereri
                out["ajutor"] = a
            finally:
                pg.remove_listener("response", prinde)
        return out

    def h1(pg, z):
        f1 = tid(pg, F1)
        fac = {f["id"]: f for f in ((api(pg, "/tenants/%d/facturi" % f1)["date"] or {}).get("facturi") or [])}
        firma(pg, F1, "#fa-facturi")
        pg.locator(TOP + "#fac-istoric").click()
        pg.locator(TOP + "#fac-prev").wait_for(state="visible", timeout=30000)
        m = {"facturi": {}}
        for fid in STORNO:
            if fid not in fac or not fac[fid].get("storno_din_id"):
                raise Neexecutat("factura storno %d lipsește din API" % fid)
            an, luna = int(fac[fid]["data_emitere"][:4]), int(fac[fid]["data_emitere"][5:7])
            rand = pg.locator(TOP + ".fac-frand-btn[data-id='%d']" % fid)
            for _ in range(30):
                if rand.count():
                    break
                mai = pg.locator(TOP + "#fac-mai-multe")
                if mai.count() and mai.first.is_visible():
                    mai.first.click()
                else:
                    pg.locator(TOP + "#fac-prev").click()
                pg.wait_for_timeout(700)
            if not rand.count():
                raise Neexecutat("rândul facturii %d (%02d/%d) nu apare în Istoric" % (fid, luna, an))
            rand.first.scroll_into_view_if_needed()
            m["facturi"][str(fid)] = {"api": {k: fac[fid].get(k) for k in ("id", "numar", "total", "total_de_plata", "moneda", "storno_din_id", "data_emitere")},
                                      "doc_dom": rand.first.get_attribute("data-doc"), "text": rand.first.inner_text().replace("\n", " ")}
        pozitive = pg.locator(TOP + ".fac-frand-btn")
        for rand_positiv in pozitive.all():
            pid = int(rand_positiv.get_attribute("data-id"))
            ob = fac.get(pid)
            if ob and ob.get("total") is not None and Decimal(str(ob["total"])) > 0 and rand_positiv.is_visible():
                suma = ob["total_de_plata"] if ob.get("total_de_plata") is not None else ob["total"]
                m["pozitiv"] = {"doc": ob["numar"], "doc_dom": rand_positiv.get_attribute("data-doc"),
                                "suma": suma, "moneda": ob.get("moneda") or "lei", "text": rand_positiv.locator(".pf-frand-suma").inner_text()}
                break
        m["captura"] = poza(pg, "h.1", z)
        ruta = re.compile(r"/tenants/%d/facturi[?]" % f1)
        atingeri = []
        def raspuns(route):
            original = route.fetch()
            body = original.json()
            for factura in body.get("facturi", []):
                if factura["id"] == 60:
                    factura.update(total_de_plata=None, total=-125)
                    atingeri.append(60)
            route.fulfill(response=original, json=body)
        pg.route(ruta, raspuns)
        try:
            firma(pg, F1, "#fa-facturi")
            pg.locator(TOP + "#fac-istoric").click()
            rand = pg.locator(TOP + ".fac-frand-btn[data-id='60']")
            for _ in range(30):
                if rand.count() and rand.first.is_visible():
                    break
                mai = pg.locator(TOP + "#fac-mai-multe")
                comutator = mai if mai.count() and mai.first.is_visible() else pg.locator(TOP + "#fac-prev")
                comutator.first.click()
                pg.wait_for_timeout(700)
            rand.first.wait_for(state="visible")
            m["fallback"] = dict(id=60, doc_dom=rand.first.get_attribute("data-doc"),
                                 atingeri=len(atingeri), text=rand.first.inner_text())
        finally:
            pg.unroute(ruta, raspuns)
        return m

    def h2(pg, z):
        a = api(pg, "/cabinet/consolidare")
        if a["status"] != 200:
            raise Neexecutat("/cabinet/consolidare: %s" % a["status"])
        card_cabinet(pg, "Consolidare")
        pg.locator(TOP + ".pf-frand").first.wait_for(state="visible", timeout=30000)
        randuri = pg.evaluate("() => {" + SUS + TXT + " return [...top.querySelectorAll('.pf-frand')].map(r => [...r.children].map(txt)); }")
        corp = [r for r in randuri if r and r[0] not in ("Firma", "Total") ]
        totaluri = [r for r in randuri if r and r[0] == "Total"]
        total = totaluri[0] if len(totaluri) == 1 else []
        return {"api": a["date"], "randuri": corp, "total": total, "captura": poza(pg, "h.2", z)}

    def h3(pg, z):
        acasa(pg)
        pg.wait_for_timeout(1200)
        pg.locator("button.cab-card:has([data-cheie='validat'])").first.click()
        pg.wait_for_timeout(3000)
        stabil(pg)
        tenant = tid(pg, F1)
        grupuri = pg.locator(TOP + "tbody.tn-nota[data-tenant='%d'][data-ciorna]" % tenant)
        note = []
        for grup in grupuri.all():
            nid = int(grup.get_attribute("data-ciorna"))
            valori = sql("SELECT cont_debit, cont_credit, suma FROM tenant_9049.inregistrari_linii WHERE inregistrare_id=%s AND suma < 0 ORDER BY id" % nid)
            if not valori or not grup.is_visible():
                continue
            if not grup.locator(".tn-detaliu").is_visible():
                grup.locator(".tn-deschide").click()
            celule = grup.locator(".tn-detaliu .tn-linii tbody td.fd-td-num")
            celule.first.wait_for(state="visible")
            linii = grup.locator(".tn-detaliu .tn-linii tbody tr").evaluate_all(
                "rs => rs.map(r => [...r.cells].slice(0,3).map(c => c.innerText.trim()))")
            note.append({"id": nid, "tenant": tenant, "asteptate": [fmt_bani(v) for _, _, v in valori],
                         "conturi_sql": [[str(deb),str(cr),fmt_bani(v)] for deb,cr,v in valori], "linii": linii,
                         "celule": [c.inner_text().strip() for c in celule.all() if c.is_visible()]})
            if len(note) == 3:
                break
        text = pg.evaluate("() => {" + SUS + " return top.innerText; }")
        return {"titlu": pg.locator(TOP + "h2.pf-titlu").inner_text(), "tenant": tenant, "detalii": note,
                "cratime": RX_CRATIMA.findall(text), "minusuri": sorted(set(RX_MINUS.findall(text))),
                "asteptate": [v for n in note for v in n["asteptate"]], "captura": poza(pg, "h.3", z)}

    def cerere(pg, metoda, cale, corp=None):
        return pg.evaluate("""async ([m, c, b]) => { const t = sessionStorage.getItem('iconta_token');
          const r = await fetch(c, {method: m, headers: {Authorization: 'Bearer ' + t, 'Content-Type': 'application/json'}, body: b ? JSON.stringify(b) : undefined, cache: 'no-store'});
          let dt = null; try { dt = await r.json(); } catch (e) {} return {status: r.status, date: dt}; }""", [metoda, cale, corp])

    def h4(pg, z):
        f1 = tid(pg, F1)
        doc = "Notă contabilă SF12-%s din 02.11.2026" % z
        linie = {"debit": "628", "credit": "5121", "suma": 12.34, "centru_cost_id": None, "partener_cui": "", "partener_nume": ""}
        p = cerere(pg, "POST", "/tenants/%d/jurnal" % f1, {"descriere": "Proba F12 h.4 " + z, "data": "2026-11-02", "document_ref": doc, "linii": [linie]})
        nid = (p["date"] or {}).get("id") or (p["date"] or {}).get("nota_id") or (p["date"] or {}).get("inregistrare_id")
        if p["status"] not in (200, 201) or not nid:
            raise Neexecutat("ciorna de probă nu s-a putut crea: %s %s" % (p["status"], json.dumps(p["date"], ensure_ascii=False)[:200]))
        m = {"tenant": f1, "nid": nid, "document": doc, "negativ": cerere(pg, "POST", "/tenants/%d/jurnal" % f1, {"descriere": "Proba F12 h.4 negativ", "data": "2026-11-02", "document_ref": doc + " bis",
                                                                                                "linii": [dict(linie, suma=-12.34)]})}
        firma(pg, F1, "#fa-jurnal")
        # jurnalul se deschide pe luna de lucru a firmei: se merge cu «luna →» / «← luna» până la luna notei de probă
        for _ in range(6):
            stabil(pg)
            try:
                pg.wait_for_function("() => {" + SUS + " return !!top && /Luna \\d{2}\\/\\d{4}/.test(top.innerText); }", timeout=20000)
            except Exception:   # noqa: BLE001
                raise Neexecutat("jurnalul nu arată luna afișată")
            lm = re.search(r"Luna (\d{2})/(\d{4})", pg.evaluate("() => {" + SUS + " return top.innerText; }"))
            acum = (int(lm.group(2)), int(lm.group(1)))
            if acum == (2026, 11):
                break
            pg.locator(TOP + ("#j-next" if acum < (2026, 11) else "#j-prev")).first.click()
            pg.wait_for_timeout(1500)
        else:
            raise Neexecutat("jurnalul n-a ajuns la luna 11/2026")
        b = pg.locator(TOP + "[data-edit='%s']" % nid)
        b.first.wait_for(state="attached", timeout=30000)
        # «Editează» stă în detaliul rândului: întâi se deschide detaliul notei
        d_ = pg.locator(TOP + "tbody[data-nota-id='%s'] button.tn-deschide" % nid).first
        d_.scroll_into_view_if_needed()
        if d_.get_attribute("aria-expanded") != "true":
            d_.click()
        b.first.wait_for(state="visible", timeout=10000)
        b.first.scroll_into_view_if_needed()
        b.first.click()
        pg.locator(TOP + "#je-salveaza").wait_for(state="visible", timeout=20000)
        stabil(pg)
        camp = pg.locator(TOP + ".je-sum").first
        m["inainte"] = camp.input_value()
        camp.fill("56.78")
        camp.blur()
        pg.wait_for_timeout(300)
        m["dupa_blur"] = camp.input_value()
        cap = []

        def prinde(rq):
            if rq.method in ("PUT", "POST") and "/jurnal" in rq.url:
                cap.append({"metoda": rq.method, "url": rq.url.split(":8019")[-1].split("?")[0], "corp": rq.post_data})
        pg.on("request", prinde)
        try:
            m["captura"] = poza(pg, "h.4", z)
            pg.locator(TOP + "#je-salveaza").click()
            pg.wait_for_timeout(2500)
        finally:
            pg.remove_listener("request", prinde)
        m["cereri"] = cap
        m["in_baza"] = [[a, c, str(s_)] for a, c, s_ in sql('SELECT cont_debit, cont_credit, suma FROM "%s".inregistrari_linii WHERE inregistrare_id = %%s ORDER BY id' % SCHEMA_F1, (nid,))]
        return m

    def h7(pg, z):
        f7 = {"id": tid(pg, F7), "nume": F7}
        if sql('SELECT cont, sold_debitor::text, sold_creditor::text FROM "%s".solduri_initiale WHERE cont = \'5121\'' % SCHEMA_F7) != [("5121", "10000.00", "0.00")]:
            raise Neexecutat("balanța de deschidere a firmei F7 nu e cea a copiei (5121 = 10.000,00)")
        if sql('UPDATE "%s".solduri_initiale SET sold_debitor = 10001 WHERE cont = \'5121\' AND sold_debitor = 10000 RETURNING cont' % SCHEMA_F7) != [("5121",)]:
            raise Neexecutat("pregătirea n-a modificat exclusiv contul de probă")
        m = {"firma": f7}
        try:
            m["sold_pregatit"] = [list(x) for x in sql('SELECT cont, sold_debitor::text, sold_creditor::text FROM "%s".solduri_initiale WHERE cont = \'5121\'' % SCHEMA_F7)]
            card_cabinet(pg, "Control fiscal")
            pg.locator(TOP + "tbody tr", has_text=F7).locator("button", has_text="Deschide").first.click()
            b = pg.locator(TOP + "#cf-audit-run")
            b.first.wait_for(state="visible", timeout=30000)
            scrieri = []

            def prinde(rq):
                if rq.method != "GET":
                    scrieri.append([rq.method, rq.url.split(":8019")[-1].split("?")[0]])
            pg.on("request", prinde)
            try:
                with pg.expect_response(lambda rs: "/audit-preluare" in rs.url and rs.request.method == "POST", timeout=60000) as ri:
                    b.first.scroll_into_view_if_needed()
                    b.first.click()
                m["constatari"] = (ri.value.json() or {}).get("constatari")
                pg.wait_for_timeout(2000)
                stabil(pg)
                bloc = pg.locator(TOP + ".cf-audit-ultimul")
                if not bloc.count():
                    bloc = pg.locator(TOP + "div.cf-audit-primul")
                if bloc.count() != 1:
                    raise Neexecutat("raportul auditului curent nu este identificabil")
                bi = bloc.locator("button[data-ecran-destinatie='import_pas'][data-pas='Solduri inițiale']")
                m["nr_butoane_total"] = pg.locator(TOP + "button[data-ecran-destinatie='import_pas'][data-pas='Solduri inițiale']").count()
                m["nr_butoane_pas"] = bi.count()
                if not bi.count():
                    m["captura"] = poza(pg, "h.7", z)
                    return m
                bi.first.scroll_into_view_if_needed()
                bi.first.click()
                pg.wait_for_timeout(2500)
                stabil(pg)
                m["dupa_clic"] = pg.evaluate("() => {" + SUS + TXT + " return {antet: txt(top.querySelector('.fereastra-antet')), nivel: document.querySelectorAll('.fereastra-overlay:not(.fundal)').length}; }")
                pg.locator(TOP + ".fereastra-antet .nav-inapoi").first.click()
                pg.wait_for_timeout(2500)
                stabil(pg)
                m["dupa_inapoi"] = pg.evaluate("() => {" + SUS + TXT + VIZ + """ return {antet: txt(top.querySelector('.fereastra-antet')), are_audit: top.querySelectorAll('#cf-audit-run').length,
                    constatare_vizibila: /Balanța: debit 17\\.201,00 lei, credit 17\\.200,00 lei/.test(top.innerText)}; }""")
            finally:
                pg.remove_listener("request", prinde)
            m["scrieri"] = scrieri
            m["captura"] = poza(pg, "h.7", z)
            return m
        finally:
            if sql('UPDATE "%s".solduri_initiale SET sold_debitor = 10000 WHERE cont = \'5121\' AND sold_debitor = 10001 RETURNING cont' % SCHEMA_F7) != [("5121",)]:
                raise Neexecutat("soldul martorului F7 nu a fost restaurat")

    def h5(pg, z):
        m = {"trasee": {}, "controale": {}}
        for cheie, context, fereastra, fid in TRASEE:
            try:
                if context == "cabinet":
                    card_cabinet(pg, fereastra)
                else:
                    firma(pg, F1, SEL_FIRMA[fereastra])
                    pg.wait_for_timeout(2200)
                    stabil(pg)
                x = semn_si_ajutor(pg, [fid])
                x["captura"] = poza(pg, "h.5", z, cheie)
                m["trasee"][cheie] = x
            except Neexecutat:
                raise
            except Exception as e:   # noqa: BLE001
                raise Neexecutat("traseul %s «%s»: %s: %s" % (cheie, fereastra, type(e).__name__, str(e)[:200]))
        # controalele F11
        card_cabinet(pg, "Control fiscal")
        m["controale"]["Control fiscal"] = semn_si_ajutor(pg, ["F022"])
        card_cabinet(pg, "Control fiscal")
        pg.locator(TOP + "tbody tr", has_text=F1).locator("button", has_text="Deschide").first.click()
        pg.wait_for_timeout(2200)
        m["controale"]["Detaliu firmă"] = semn_si_ajutor(pg, ["F022"])
        card_cabinet(pg, "Termene")
        pg.locator(TOP + "tbody tr button", has_text="Deschide").first.click()
        pg.wait_for_timeout(2200)
        m["controale"]["Detaliu termen"] = semn_si_ajutor(pg, ["F081", "F093"])
        firma(pg, F1, "#fa-verificari")
        pg.wait_for_timeout(2200)
        m["controale"]["Verificări"] = semn_si_ajutor(pg, ["F101"])
        firma(pg, F1, "#fa-fisacont")
        pg.wait_for_timeout(2200)
        m["controale"]["Cartea mare"] = semn_si_ajutor(pg, ["F061"])
        return m

    def h20(pg, z):
        firma(pg, F1, "#fa-stocuri")
        pg.locator(TOP + "[data-card='nir']").click()
        pg.locator(TOP + ".nir-deschide").first.wait_for(state="visible", timeout=30000)
        pg.wait_for_timeout(800)
        t = pg.evaluate("() => [...document.querySelectorAll('" + TOP + ".nir-deschide')].map(b => { let e = b; for (let i = 0; i < 6 && e && !/NIR \\d/.test(e.innerText || ''); i++) e = e.parentElement; return (e ? e.innerText : '').replace(/\\s+/g, ' ').slice(0, 60); })")
        idx = next((i for i, x in enumerate(t) if re.match(r"NIR 3 · 19\.10\.2026", x)), None)
        if idx is None:
            raise Neexecutat("NIR 3 din 19.10.2026 lipsește din listă: %s" % t)
        pg.locator(TOP + ".nir-deschide").nth(idx).click()
        pg.wait_for_timeout(1800)
        stabil(pg)
        m = {"fereastra": pg.evaluate(JS_LOCURI), "captura": poza(pg, "h.20", z)}
        # accesul: derulare reală (rotița) în locul de derulare, apoi vederea subtitlului și a ultimului articol
        # [17.5-F13] punctele de control ale ultimului articol stau în interiorul rândului (4 px pe verticală, 8 px pe orizontală): la 1 px de margine cădeau pe bordura
        # comună a tabelului (border-collapse) și dădeau roșu pe un rând aflat întreg în vedere (măsurat pe S 0a874740 la 1366×768)
        m["ultimul_articol_accesibil"] = pg.evaluate(JS_ARTICOL_NIR)
        m["subtitlu_dupa_derulare"] = pg.evaluate("async () => {" + SUS + """ const s = [...top.querySelectorAll('h3')].find(e => /Notele NIR-ului/.test(e.textContent)); if (!s) return false;
            s.scrollIntoView({block: 'nearest'}); await new Promise(x => setTimeout(x, 300)); const jos = top.querySelector('.fereastra-jos'); const jt = jos ? jos.getBoundingClientRect().top : innerHeight;
            const b = s.getBoundingClientRect(); const h = document.elementFromPoint(b.left + 20, b.top + b.height / 2); return b.top >= 0 && b.bottom <= jt + 1 && !!h && (s.contains(h) || h === s); }""")
        return m

    def h21(pg, z):
        firma(pg, F1, "#fa-stocuri")
        pg.locator(TOP + "#cv-toggle").wait_for(state="attached", timeout=30000)
        pg.locator(TOP + "#cv-toggle").click()
        pg.locator(TOP + '[data-selectie="cv"]').click()
        pg.locator(TOP + "#cv-intrare").wait_for(state="attached", timeout=30000)
        pg.wait_for_timeout(1200)
        stabil(pg)
        b = pg.evaluate("() => {" + SUS + VIZ + TXT + """ const j = top.querySelector('.fereastra-jos'); const jt = j ? j.getBoundingClientRect().top : innerHeight;
            return [...top.querySelectorAll('button')].filter(x => /buton-primar|fj-principal/.test(x.className) || x.id === "cv-nm-set" || /^(Intrare|Ieșire)/.test(txt(x))).map(x => { const r = x.getBoundingClientRect();
              const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); const inb = !!(j && j.contains(x));
              return {id: x.id, text: txt(x), primar: /buton-primar|fj-principal/.test(x.className), in_bara: inb, secundar_in_corp: !!x.closest('.fereastra-corp') && x.classList.contains('buton-secundar') && viz(x), activ: !x.disabled && x.getAttribute('aria-disabled') !== 'true',
                      vizibil: viz(x) && r.top >= 0 && r.bottom <= (inb ? innerHeight : jt) + 1, lovit: !!h && x.contains(h), r: [r.x, r.y, r.width, r.height]}; }); }""")
        m = {"butoane": b, "scroll": pg.evaluate("() => {" + SUS + " const c = top.querySelector('.fereastra-corp'); return c ? c.scrollTop : null; }"), "captura": poza(pg, "h.21", z)}
        # gestul real: un articol nou, 3 buc. × 7,00, apoi clic pe «Intrare» (butonul principal vizibil; dacă nu e niciunul principal, cel vizibil cu acest text)
        den, doc = "Proba F12 miscari " + z, "SF12-MISC-" + z
        clic = {"denumire": den, "document": doc, "tenant": tid(pg, F1)}
        try:
            pg.locator(TOP + "#cv-art").select_option("")
            pg.locator(TOP + "#cv-den").fill(den)
            pg.locator(TOP + "#cv-cant").fill("3")
            pg.locator(TOP + "#cv-pret").fill("7")
            pg.locator(TOP + "#cv-doc").fill(doc)
            toate = pg.locator(TOP + "button").filter(has_text=re.compile(r"^\s*Intrare\s*$")).all()
            vizibile = [x for x in toate if x.is_visible()]
            tinta = next((x for x in vizibile if re.search(r"buton-primar|fj-principal", x.get_attribute("class") or "")), vizibile[0] if vizibile else None)
            if tinta is None:
                raise Neexecutat("niciun buton «Intrare» vizibil")
            cap = []

            def prinde(rq):
                if rq.method == "POST" and rq.url.split("?")[0].endswith("/stocuri/intrare"):
                    cap.append({"url": rq.url.split(":8019")[-1].split("?")[0], "corp": rq.post_data})
            pg.on("request", prinde)
            try:
                tinta.scroll_into_view_if_needed()
                tinta.click()
                pg.wait_for_timeout(2500)
            finally:
                pg.remove_listener("request", prinde)
            clic["cereri"] = cap
            clic["miscari"] = [list(x) for x in sql('SELECT tip, cantitate::text, valoare::text FROM "%s".miscari_stoc WHERE document = %%s ORDER BY id' % SCHEMA_F1, (doc,))]
        except Exception as e:   # noqa: BLE001
            clic["neexecutat"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        m["clic"] = clic
        return m

    def h27(pg, z):
        card_cabinet(pg, "Control fiscal")
        pg.locator(TOP + "tbody tr", has_text=F1).locator("button", has_text="Deschide").first.click()
        pg.locator(TOP + ".cf-extern-btn").first.wait_for(state="visible", timeout=30000)
        stabil(pg)
        b = pg.evaluate("() => {" + SUS + """ return [...top.querySelectorAll('.cf-extern-btn')].map(x => { const r = x.getBoundingClientRect(), c = getComputedStyle(x); const g = document.createRange(); g.selectNodeContents(x); const t = g.getBoundingClientRect();
              return {text: x.textContent.trim(), linii: new Set([...g.getClientRects()].filter(a => a.width > 0).map(a => Math.round(a.top))).size, h: r.height, w: r.width, lh: parseFloat(c.lineHeight), rand_h: x.closest('tr') ? x.closest('tr').getBoundingClientRect().height : null,
                      in_caseta: t.top >= r.top - 1 && t.bottom <= r.bottom + 1 && t.left >= r.left - 1 && t.right <= r.right + 1}; }); }""")
        return {"butoane": b, "captura": poza(pg, "h.27", z)}

    def h28(pg, z):
        firma(pg, F1, "#fa-facturi")
        pg.locator(TOP + "#fac-emite").click()
        pg.locator(TOP + "#em-schimba-serie").wait_for(state="attached", timeout=30000)
        stabil(pg)
        numere = pg.locator(TOP + "#em-numar b").all_inner_texts()
        if len(numere) != 2 or not numere[1].isdigit():
            raise Neexecutat("seria și următorul număr nu au fost identificate")
        serie, urmator = numere
        pg.locator(TOP + "#em-schimba-serie").click()
        pg.wait_for_timeout(1800)
        stabil(pg)
        x = pg.evaluate("() => {" + SUS + TXT + " return {antet: txt(top.querySelector('.fereastra-antet')), text: txt(top.querySelector('.fereastra-corp'))}; }")
        x["campuri"] = [v.input_value() for v in pg.locator(TOP + ".fereastra-corp input:visible").all()]
        x.update({"serie": serie, "urmator": urmator, "captura": poza(pg, "h.28", z)})
        return x


    # ───────────────────────── probele tehnice ─────────────────────────
    RAD = Path(__file__).resolve().parents[2]
    SQ = '"%s"' % SCHEMA_F1

    def sursa_functiei(cale, nume):
        import ast
        t = (RAD / cale).read_text(encoding="utf-8")
        for x in ast.walk(ast.parse(t)):
            if isinstance(x, ast.FunctionDef) and x.name == nume:
                return ast.get_source_segment(t, x)
        return None

    def efemer():
        """Schema efemeră a testului core/test_stocuri_cmp_17_5_F8.py (firma cantitativ-valorică din template), creată din nou la fiecare chemare."""
        import io
        from core import db, tenant_provisioning as tprov
        from core import test_stocuri_cmp_17_5_F8 as f
        db.init_pool()
        with db.get_conn() as c:
            with c.cursor() as cur:
                cur.execute("SELECT current_database()")
                if cur.fetchone()[0] != "iconta_test":
                    raise Neexecutat("conexiunea nu e la copia de probă")
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % f.SCH)
                cur.execute(tprov.parametrizeaza_template(io.open(str(RAD / "tenant_template.sql"), encoding="utf-8").read(), f.SCH))
                cur.execute("SET LOCAL search_path TO %s, public" % f.SCH)
                cur.execute("INSERT INTO firma_profil (id, nume, cui, platitor_tva, forma_juridica, capital_subscris, metoda_stoc) VALUES (1, 'F8 SRL', '14399840', true, 'SRL', 200, 'cantitativ_valoric')")
            c.commit()
        return db, f

    def sterge_efemer():
        from core import db
        from core import test_stocuri_cmp_17_5_F8 as f
        with db.get_conn() as c:
            with c.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % f.SCH)
                cur.execute("DELETE FROM public.audit_log WHERE actiune = 'stoc_miscare_stearsa' AND detalii->>'schema' = %s", (f.SCH,))
            c.commit()

    def stare_efemer(c):
        with c.cursor() as cur:
            cur.execute("SELECT m.data::text, m.tip, m.cantitate::text, m.valoare::text, m.document, i.status FROM miscari_stoc m LEFT JOIN inregistrari i ON i.id = m.inregistrare_id ORDER BY m.data, m.id")
            fin = [list(x) for x in cur.fetchall()]
            cur.execute("SELECT id, status FROM inregistrari ORDER BY id")
            return fin, [list(x) for x in cur.fetchall()]

    def istoric_f1(pg):
        f = sql("SELECT schema_name FROM public.tenants WHERE id=%s", (tid(pg, F1),))
        if f != [(SCHEMA_F1,)]:
            raise Neexecutat("firma de probă nu corespunde schemei istorice")
        articole = sql("SELECT id, denumire FROM tenant_9049.articole WHERE id=1")
        if articole != [(1, "Marfa A")]:
            raise Neexecutat("articolul istoric nu este identificabil")
        miscari = sql("SELECT m.id,m.articol_id,m.data::text,m.document,m.valoare::text,m.inregistrare_id,i.status "
                      "FROM tenant_9049.miscari_stoc m LEFT JOIN tenant_9049.inregistrari i ON i.id=m.inregistrare_id "
                      "WHERE m.id IN (52,53) ORDER BY m.id")
        linii = sql("SELECT inregistrare_id,cont_debit,cont_credit,suma::text FROM tenant_9049.inregistrari_linii "
                    "WHERE inregistrare_id IN (248,251) ORDER BY id")
        return {"articol": list(articole[0]), "miscari": [list(x) for x in miscari], "linii": [list(x) for x in linii]}

    def h8(pg):
        from core import stocuri_lant as sl
        istoric = istoric_f1(pg)
        db, f = efemer()
        try:
            with db.get_conn(f.SCH) as c:
                aid = f._sold(c, 10, 50)
                _na, ma, va = f._iesire(c, aid, f.Z3, 2, "Factură F1A nr. 2 din 15.10.2026")
                _nb, mb, vb = f._iesire(c, aid, f.Z4, 4, "Factură F1A nr. 3 din 20.10.2026")
                f._receptie(c, "5", f.Z2, 10, 80, "ciorna")
                with c.cursor() as cur:
                    cur.execute("SELECT m.valoare::text, l.suma::text, i.status FROM miscari_stoc m JOIN inregistrari_linii l ON l.inregistrare_id = m.inregistrare_id JOIN inregistrari i ON i.id = m.inregistrare_id "
                                "WHERE m.id IN (%s, %s) ORDER BY m.id", (ma, mb))
                    rd = cur.fetchall()
                    a_doua = sl.dupa_scriere(cur, f.SCH, [aid], None, "a doua rulare")
                c.rollback()
            return {"istoric_inainte": istoric, "istoric_dupa": istoric_f1(pg), "inainte": [str(va), str(vb)], "dupa": [x[0] for x in rd], "nota_egala_cu_miscarea": all(x[0] == x[1] for x in rd), "stari": [x[2] for x in rd],
                    "a_doua": json.loads(json.dumps(a_doua, default=str))}
        finally:
            sterge_efemer()

    def h9(pg):
        f1 = tid(pg, F1)
        pre = "/tenants/%d/stocuri" % f1
        aid, intrari = None, []
        for nr, (data, cant, pret) in enumerate((("2026-10-20", 17, 1), ("2026-10-20", 1, 2), ("2026-11-02", 2, 100)), 1):
            corp = {"data": data, "cantitate": cant, "pret_unitar": pret, "um": "buc", "document": "SF12-INV-%d" % nr}
            corp.update({"denumire": "Proba F12 inventar"} if aid is None else {"articol_id": aid})
            r = cerere(pg, "POST", pre + "/intrare", corp)
            intrari.append([r["status"], (r["date"] or {}).get("valoare")])
            aid = aid or (r["date"] or {}).get("articol_id")
        m = {"intrari": intrari, "articol": aid}
        if not aid:
            return m
        q_m = "SELECT data::text, tip, cantitate::text, valoare::text FROM " + SQ + ".miscari_stoc WHERE articol_id = %s AND document = 'inventar' ORDER BY id"
        q_n = ("SELECT i.data::text, i.status, l.cont_debit, l.cont_credit, l.suma::text FROM " + SQ + ".inregistrari i JOIN " + SQ + ".inregistrari_linii l ON l.inregistrare_id = i.id WHERE i.id IN "
               "(SELECT inregistrare_id FROM " + SQ + ".miscari_stoc WHERE articol_id = %s AND document = 'inventar') ORDER BY i.id, l.id")
        m["inventar"] = cerere(pg, "POST", pre + "/inventar", {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 35}]})
        m["miscare_inventar"] = [list(x) for x in sql(q_m, (aid,))]
        m["nota"] = [list(x) for x in sql(q_n, (aid,))]
        m["zero"] = cerere(pg, "POST", pre + "/inventar", {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 35}]})
        m["note_dupa_zero"] = len(sql(q_n, (aid,)))
        return m

    def h10(pg):
        f1 = tid(pg, F1)
        pre = "/tenants/%d/stocuri" % f1
        cui = sql("SELECT cui FROM " + SQ + ".firma_profil WHERE id = 1")[0][0]
        ra = cerere(pg, "POST", pre + "/intrare", {"denumire": "Proba F12 D406 A", "data": "2026-10-20", "cantitate": 10, "pret_unitar": 10, "um": "buc", "document": "SF12-D406-A0"})
        a = (ra["date"] or {}).get("articol_id")
        if not a:
            return {"pregatire": [ra["status"]], "raspuns": ra}
        r1 = cerere(pg, "POST", pre + "/intrare", {"articol_id": a, "data": "2026-10-21", "cantitate": 2, "pret_unitar": 20, "um": "buc", "document": "SF12-D406-A1"})
        sql("INSERT INTO " + SQ + ".miscari_stoc (articol_id, data, tip, cantitate, pret_unitar, valoare, document) VALUES (%s, '2026-10-21', 'ajustare', 0, NULL, 6, 'SF12-D406-AJ') RETURNING id", (a,))
        ri = cerere(pg, "POST", pre + "/iesire", {"articol_id": a, "data": "2026-10-31", "cantitate": 2, "document": "SF12-D406-A2"})
        r3 = cerere(pg, "POST", pre + "/intrare", {"articol_id": a, "data": "2026-11-01", "cantitate": 1, "pret_unitar": 1000, "um": "buc", "document": "SF12-D406-A3"})
        rb = cerere(pg, "POST", pre + "/intrare", {"denumire": "Proba F12 D406 B", "data": "2026-10-20", "cantitate": 3, "pret_unitar": 7, "um": "buc", "document": "SF12-D406-B0"})
        b = (rb["date"] or {}).get("articol_id")
        x = pg.evaluate("""async (c) => { const t = sessionStorage.getItem('iconta_token'); const r = await fetch(c, {headers: {Authorization: 'Bearer ' + t}, cache: 'no-store'});
          return {status: r.status, text: await r.text()}; }""", "/tenants/%d/d406-stocuri?data_start=2026-10-21&data_end=2026-10-31&cui=%s" % (f1, cui))
        m = {"pregatire": [ra["status"], r1["status"], ri["status"], r3["status"], rb["status"]], "iesire_valoare": (ri["date"] or {}).get("valoare"), "status": x["status"], "articole": [a, b]}
        for cheie, art in (("A", a), ("B", b)):
            m[cheie] = []
            for e in re.findall(r"<nsSAFT:PhysicalStockEntry>.*?</nsSAFT:PhysicalStockEntry>", x["text"] or "", re.S):
                if "<nsSAFT:ProductCode>%s</nsSAFT:ProductCode>" % art in e:
                    g = lambda t_: (re.search(r"<nsSAFT:%s>([^<]*)</nsSAFT:%s>" % (t_, t_), e) or [None, None])[1]
                    m[cheie].append({"um": g("UOMPhysicalStock"), "pret": g("UnitPrice"), "oq": g("OpeningStockQuantity"), "ov": g("OpeningStockValue"), "cq": g("ClosingStockQuantity"), "cv": g("ClosingStockValue")})
        return m

    def h11(pg):
        import threading
        import time
        from concurrent.futures import ThreadPoolExecutor
        from core import coada_api

        def cod(rol, r):
            if isinstance(r, dict) and "exceptie" in r:
                return next((k for k in ("CMP_LANT_VALIDAT", "CMP_PREFIX_IN_CIORNA") if k in r["exceptie"]), r["exceptie"][:80])
            if rol == "A":
                return "ok" if isinstance(r, dict) and r.get("ok") is True else str((r or {}).get("cod") or (r or {}).get("eroare"))[:80]
            return "ok"

        def pregateste():
            db, f = efemer()
            with db.get_conn(f.SCH) as c:
                _nr, aid, _ = f._receptie(c, "12", f.Z1, 10, 50, "validata")
                nota, _miscare, valoare = f._iesire(c, aid, f.Z3, 4, "F12-iesire")
                if str(valoare) != "200.00":
                    raise Neexecutat("cost inițial neașteptat: %s" % valoare)
                c.commit()
            return db, f, nota

        def operatii(f, nota):
            return {"A": lambda c: json.loads(json.dumps(coada_api.valideaza_documentul(c, f.SCH, nota), default=str)),
                    "B": lambda c: [str(x) for x in f._receptie(c, "13", f.Z2, 10, 80, "ciorna")]}

        def serial(ordine):
            db, f, nota = pregateste()
            try:
                ops, rez = operatii(f, nota), {}
                with db.get_conn(f.SCH) as c:
                    for rol in ordine:
                        try:
                            rez[rol] = ops[rol](c)
                            c.commit()
                        except Exception as e:   # noqa: BLE001 — refuzul lanțului vine ca excepție; tranzacția se anulează, ca în ruta aplicației
                            rez[rol] = {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:400])}
                            c.rollback()
                with db.get_conn(f.SCH) as c3:
                    fin, note = stare_efemer(c3)
                return {"coduri": {k: cod(k, v) for k, v in rez.items()}, "final": fin, "note": note}
            finally:
                sterge_efemer()

        def cursa(primul):
            db, f, nota = pregateste()
            try:
                ops, piduri, rez = operatii(f, nota), {}, {}
                al_doilea = "B" if primul == "A" else "A"
                tine, elibereaza = threading.Event(), threading.Event()

                def lucrator(rol, e_primul):
                    with db.get_conn(f.SCH) as c:
                        with c.cursor() as cur:
                            cur.execute("SELECT pg_backend_pid()")
                            piduri[rol] = cur.fetchone()[0]
                            cur.execute("SET LOCAL statement_timeout = '20s'")
                        try:
                            rez[rol] = ops[rol](c)
                        except Exception as e:   # noqa: BLE001
                            rez[rol] = {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:400])}
                            c.rollback()
                        if e_primul:
                            tine.set()
                            elibereaza.wait(15)
                        c.commit()
                blocat = None
                with ThreadPoolExecutor(max_workers=2) as ex:
                    f1_ = ex.submit(lucrator, primul, True)
                    if not tine.wait(15):
                        elibereaza.set()
                        raise Neexecutat("prima sesiune n-a ajuns la punctul de întâlnire")
                    f2_ = ex.submit(lucrator, al_doilea, False)
                    with db.get_conn() as c3:
                        for _ in range(100):
                            if al_doilea in piduri:
                                with c3.cursor() as cur:
                                    cur.execute("SELECT pg_blocking_pids(%s)", (piduri[al_doilea],))
                                    bl = cur.fetchone()[0]
                                c3.rollback()
                                if bl:
                                    blocat = list(bl)
                                    break
                            if f2_.done():
                                break
                            time.sleep(0.1)
                    elibereaza.set()
                    f1_.result(30)
                    f2_.result(30)
                with db.get_conn(f.SCH) as c3:
                    fin, note = stare_efemer(c3)
                return {"piduri": piduri, "blocat_de": blocat, "coduri": {k: cod(k, v) for k, v in rez.items()}, "final": fin, "note": note}
            finally:
                sterge_efemer()

        def atomic():
            db, f, nota = pregateste()
            try:
                out = {}
                with db.get_conn(f.SCH) as c:
                    inainte = stare_efemer(c)
                    c.commit()   # nu rollback: «SET search_path» al conexiunii împrumutate s-ar anula odată cu tranzacția
                    try:
                        f._receptie(c, "14", f.Z4, 1, 1, "ciorna")
                        raise RuntimeError("eroare injectată după prima scriere")
                    except RuntimeError:
                        c.rollback()
                    with db.get_conn(f.SCH) as c2:
                        out["dupa_injectie_egal"] = stare_efemer(c2) == inainte
                    r1 = coada_api.valideaza_documentul(c, f.SCH, nota)
                    c.commit()
                    r2 = coada_api.valideaza_documentul(c, f.SCH, nota)
                    c.commit()
                    out["validare_1"] = "ok" if (r1 or {}).get("ok") is True else str(r1)[:120]
                    out["validare_2"] = str((r2 or {}).get("eroare") or r2)[:120]
                    with c.cursor() as cur:
                        cur.execute("SELECT id, status FROM inregistrari ORDER BY id")
                        out["note"] = [list(x) for x in cur.fetchall()]
                        cur.execute("SELECT count(*) FROM miscari_stoc")
                        out["nr_miscari"] = cur.fetchone()[0]
                return out
            finally:
                sterge_efemer()
        return {"serial_AB": serial("AB"), "serial_BA": serial("BA"), "cursa_A": cursa("A"), "cursa_B": cursa("B"), "atomic": atomic()}

    def calcule():
        from core import consultanta_fiscala as cf_
        from core import decontari_asociati as da_
        from core import hotarare_dividende as hd_
        return masoara_calcule(hd_, cf_, da_)

    def h22(pg):
        t = (RAD / "core/test_lot10_rezumat_fix.py").read_text(encoding="utf-8")
        fj = (RAD / "static/js/ecrane/firme.js").read_text(encoding="utf-8")
        cls = lambda b: (re.search(r'<button class="(buton-[a-z]+)" id="%s"' % b, t) or [None, None])[1]
        return {"test": {b: cls(b) for b in ("aj-adauga", "rf-adauga", "bl-prec-salveaza")},
                "firme": {b: fj.count('<button class="buton-secundar" id="%s"' % b) for b in ("aj-adauga", "rf-adauga")}}

    def restanta(rid):
        return any(ln.startswith(rid + " |") for ln in (RAD / "scripts/poarta_e2e_restante.txt").read_text(encoding="utf-8").splitlines())

    def h23(pg):
        s_ = sursa_functiei("frontend_test/e2e/e2e_lot72_facturi.py", "test_def_305_nota_cotei_si_localitatea_din_vies")
        if not s_:
            return {"gasit": False}
        return {"gasit": True, "deschide_detalii": any("detalii" in ln and "click" in ln for ln in s_.splitlines()), "citeste_ascuns": "textContent" in s_ or "text_content" in s_,
                "verifica_vies": "#em-verifica" in s_, "dublin": "DUBLIN 2" in s_, "in_restante": restanta("R021")}

    def h24(pg):
        s_ = sursa_functiei("frontend_test/e2e/e2e_pozitii_validate.py", "test_pozitie_f081_termenul_d112_e_25_ale_lunii_urmatoare_pe_zi_lucratoare")
        if not s_:
            return {"gasit": False}
        return {"gasit": True, "date": [d_ for d_ in ("27.04.2026", "25.11.2026", "21.12.2026") if d_ in s_], "in_restante": restanta("R027")}

    def h25(pg):
        p = RAD / "frontend_test/e2e/e2e_fundatie_17_5_F8.py"
        s_ = p.read_text(encoding="utf-8")
        rd = [ln.split("\t") for ln in (RAD / "scripts/plasa_16_2.manifest").read_text(encoding="utf-8").splitlines() if ln.startswith("frontend_test/e2e/e2e_fundatie_17_5_F8.py\t")]
        return {"selector_vechi": s_.count("#pr-lista tbody tr td"), "rand_produs": ".pr-rand[data-id" in s_, "existent": "existent" in s_, "manifest_sha": len(rd) == 1 and rd[0][1] == sha(p.read_bytes())}

    def h26(pg):
        import subprocess
        import sys
        import tempfile
        p = RAD / "scripts/diagnostic_plasa.py"
        if not p.is_file():
            return {"exista": False}
        man = [ln.split("\t")[0].split("/")[-1] for ln in (RAD / "scripts/plasa_16_2.manifest").read_text(encoding="utf-8").splitlines() if ln.startswith("frontend_test/e2e/")]
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run([sys.executable, str(p), "--uscat", td + "/iesire"], cwd=str(RAD), capture_output=True, text=True, timeout=120)
            probe, iesire_proba = probe_diagnostic(p, td)
            gol = Path(td) / "gol.manifest"
            gol.write_text("# fără fișiere\n", encoding="utf-8")
            r2 = subprocess.run([sys.executable, str(p), "--uscat", "--manifest=" + str(gol), td + "/iesire2"], cwd=str(RAD), capture_output=True, text=True, timeout=120)
        return {"exista": True, "probe": probe, "iesire_proba": iesire_proba, "radacina": str(RAD), "iesire": td + "/iesire", "rc": r.returncode, "comenzi": [ln[len("COMANDA: "):] for ln in r.stdout.splitlines() if ln.startswith("COMANDA: ")], "stderr": r.stderr[-300:], "manifest": man,
                "rc_fara_manifest": r2.returncode}

    def h15(pg, z):
        firma(pg, F1, "#fa-operatiuni")
        pg.locator(TOP + "button[data-op='asociati']").first.click()
        pg.locator(TOP + "#op-operatie").wait_for(state="visible", timeout=30000)
        pg.locator(TOP + "#op-operatie").select_option("imprumut")
        pg.wait_for_timeout(600)
        stabil(pg)
        opt = "(id) => {" + SUS + " const e = top.querySelector(id); return e ? [...e.options].filter(o => o.value !== '').map(o => [o.value, o.textContent.trim()]) : null; }"
        e = {"optiuni_inainte": pg.evaluate(opt, "#op-fel")}
        if e["optiuni_inainte"] and "acordare" in [x[0] for x in e["optiuni_inainte"]]:
            pg.locator(TOP + "#op-fel").select_option("acordare")
            pg.wait_for_timeout(600)
            # [17.5-T] stabilizat: poarta 1 a lotului 17.5-L22 (plasa, 1366×768) a citit formularul înainte ca listele «Beneficiarul» și «Contul
            # creanței» (cerere asincronă) să fie desenate; izolat, pe același produs, h.15 trece. Măsura așteaptă întâi cele două câmpuri (cel
            # mult 15 s); dacă nu apar, verdictul le numește lipsă, ca înainte.
            for _id in ("#op-asociat", "#op-cont_creanta"):
                try:
                    pg.locator(TOP + _id).wait_for(state="attached", timeout=15000)
                except Exception:   # noqa: BLE001 — lipsa rămâne măsurată de JS_FORMULAR_H15
                    pass
            stabil(pg)
            e.update(pg.evaluate(JS_FORMULAR_H15))
            e["conturi"] = pg.evaluate("() => {" + SUS + " const s = top.querySelector('#op-cont_creanta'); return s && s.options ? [...s.options].map(o => o.value) : null; }")
            e["cont_initial"] = pg.evaluate("() => {" + SUS + " const s = top.querySelector('#op-cont_creanta'); return s ? s.value : null; }")
            e["text_4531"] = pg.evaluate("() => {" + SUS + " const s = top.querySelector('#op-cont_creanta'); const o = s && s.options ? [...s.options].find(x => x.value === '4531') : null; return o ? o.textContent.trim() : null; }")
        e["text"] = pg.evaluate("() => {" + SUS + TXT + " return txt(top.querySelector('.fereastra-corp')); }")
        return {"ecran": e, "calcule": CALC.get("h.15"), "captura": poza(pg, "h.15", z)}

    try:
        CALC = calcule()
    except Exception as e:   # noqa: BLE001 — modulul de produs nu se poate importa: probele de calcul sunt NEEXECUTATE, nu roșii
        CALC = {"_eroare": "%s: %s" % (type(e).__name__, str(e)[:300])}
    TEHNICE = {"h.8": h8, "h.9": h9, "h.10": h10, "h.11": h11, "h.22": h22, "h.23": h23, "h.24": h24, "h.25": h25, "h.26": h26}

    masuri = {i: {} for i in IDS}
    ECRAN = dict(zip(IDS_ECRAN, (h1, h2, h3, h4, h5, h7, h15, h20, h21, h27, h28)))
    for w, h in DIM:
        z = "%dx%d" % (w, h)
        ctx = browser.new_context(viewport={"width": w, "height": h})
        try:
            ctx.clock.set_fixed_time(MOMENT_REF)
            ctx.add_init_script(sesiune(CONT_PROBA))
            pg = ctx.new_page()
            pg.goto(BAZA + "/", wait_until="domcontentloaded")
            for i in IDS_ECRAN:
                try:
                    masuri[i][z] = ECRAN[i](pg, z)
                except Exception as e:   # noqa: BLE001 — un gest care nu se poate face nu e nici roșu, nici verde: NEEXECUTAT
                    masuri[i][z] = {"neexecutat": "%s: %s" % (type(e).__name__, str(e)[:300])}
                    try:
                        if not (d / nume_png(i, z)).exists():
                            masuri[i][z]["captura"] = poza(pg, i, z)
                        acasa(pg)
                    except Exception:   # noqa: BLE001
                        pg.goto(BAZA + "/", wait_until="domcontentloaded")
            if (w, h) == DIM[0]:   # probele tehnice care cer sesiunea aplicației (h.9, h.10) rulează o dată, în primul context, după probele de ecran
                for i in IDS_TEHNIC:
                    if i in TEHNICE:
                        try:
                            masuri[i][TEHNIC] = TEHNICE[i](pg)
                        except Exception as e:   # noqa: BLE001
                            masuri[i][TEHNIC] = {"neexecutat": "%s: %s" % (type(e).__name__, str(e)[:300])}
                    else:
                        masuri[i][TEHNIC] = {"neexecutat": CALC["_eroare"]} if "_eroare" in CALC else {"calcule": CALC.get(i)}
        finally:
            ctx.close()
    (d / "masuri.json").write_text(json.dumps(masuri, ensure_ascii=False, default=str), encoding="utf-8")
    (d / "capturi.json").write_text(json.dumps(capturi, ensure_ascii=False), encoding="utf-8")
    (d / "pregatire.json").write_text(json.dumps(pregatire, ensure_ascii=False), encoding="utf-8")
    record_property("f12_dovezi", amprenta_dovezi(d))
    record_property("f12_test", sha(Path(__file__).read_bytes()))
    rez = analiza(json.loads((d / "masuri.json").read_text(encoding="utf-8")))
    with capsys.disabled():
        for i in IDS:
            print("VERDICT", i, verdict(i, rez[i]), flush=True)
            print("MOTIVE", i, json.dumps(rez[i], ensure_ascii=False)[:1400], flush=True)
    if any(verdict(i, rez[i]) == "neexecutat" for i in IDS):
        raise Neexecutat("F12_NEEXECUTAT")
    if any(verdict(i, rez[i]) != "trece" for i in IDS):
        raise AssertionError("F12_FUNDATIE")
