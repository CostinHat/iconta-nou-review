"""
core/banca.py — contabilizare extras de cont. Calcul PUR, fără DB.
Generație nouă: import common, note cu urmă, o singură copie (fără dublarea din producție).

Surse oficiale (verificate):
- Conturi + monografii extras: OMFP 1802/2014 (plan de conturi, cap. trezorerie)

Direcția pe extras de cont:
  - 'credit' pe extras = bani INTRĂ (încasare)
  - 'debit'  pe extras = bani IES   (plată)
"""
from __future__ import annotations
import re
from decimal import Decimal

from core import common as c
from core.common import _dec, _q

REGULI = "2026.1"
MODUL = "banca"

# cuvinte-cheie din descrierea extrasului -> tip operațiune
# [17.5-K1, AC508 / AC509] ordinea contează (primul tip găsit câștigă): comisioanele băncii („Taxa lunara pachet ING FIX”, sesizarea 3576/9)
# înaintea plăților cu cardul; plata cu cardul înaintea furnizorului presupus; creditul bancar numai cu sursa lui scrisă („credit”, „rata”,
# „trageri”), iar „împrumut” singur nu mai e credit bancar (3576/10: „Împrumut firmă conform contract” e de la asociat sau de la bancă —
# se cere creditorul, `imprumut`).
CHEI = {
    "comision": ["comision", "taxa adm", "speze", "serviciu bancar", "taxa lunara", "taxă lunară", "pachet", "abonament cont",
                 "taxa administrare", "taxă administrare"],
    "dobanda": ["dobanda", "dobânda"],
    "card": ["cumparare pos", "cumpărare pos", "plata pos", "plată pos", "pos ", " pos", "plata card", "plată card", "tranzactie card",
             "tranzacție card", "card nr", "plata cu cardul", "plată cu cardul"],
    "credit": ["credit bancar", "rata credit", "rată credit", "trageri credit", "tragere credit", "rambursare credit", "linie de credit",
               "rambursare", "credit"],
    "imprumut": ["imprumut", "împrumut"],
    "salarii": ["salar", "avans salar"],
    "impozit_profit": ["impozit profit", "impozit pe profit"],
    "tva": ["tva", "t.v.a"],
    "numerar": ["retragere", "atm", "ridicare numerar", "depunere numerar", "alimentare"],
}

# [AC852 / AC868] datoriile bugetare și decontarea POS, recunoscute după cuvinte întregi (fără diacritice): „CAS” nu e „CASS”, „casa” nu e
# „CAS”; impozitul pe salarii înaintea plății salariilor (421), TVA specială (D301, art. 317) înaintea TVA de plată (4423), decontarea POS
# (încasarea din 5125) înaintea plății cu cardul (542). Se caută înaintea cuvintelor-cheie de mai sus; primul găsit câștigă.
DATORII = (
    ("decontare_pos", r"\bdecontare\s+(?:pos|card)|\bpos\b.*\bdecontare\b"),
    ("impozit_salarii", r"\bimpozit\w*\s+(?:pe\s+)?(?:venitu\w*\s+(?:din\s+)?)?salar"),
    ("impozit_micro", r"\bimpozit\w*\s+(?:pe\s+)?(?:venitu\w*\s+)?(?:\w+\s+)?micro"),
    ("tva_speciala", r"\btva\s+special|\bd\s?301\b"),
    ("cass", r"\bcass\b|\bcontributi\w*\s+(?:de\s+)?asigurari\w*\s+sociale\s+de\s+sanatate"),
    ("cas", r"\bcas\b|\bcontributi\w*\s+(?:de\s+)?asigurari\w*\s+sociale\b(?!\s+de\s+sanatate)"),
    ("cam", r"\bcam\b|\bcontributi\w*\s+asiguratori\w*\s+pentru\s+munca"),
)

# [AC859] încasările specifice unei entități fără scop patrimonial (OMFP 3103/2017, grupa 73), numai la firma cu norma «ONG»: cotizația
# (731), donația și sponsorizarea (733), sumele redirecționate prin formularul 230 (7388). La o societate comercială nu se propun.
VENITURI_ONG = (
    ("ong_230", r"\b230\b|\bredirection\w*", "7388"),
    ("ong_cotizatie", r"\bcotizati\w*", "731"),
    ("ong_donatie", r"\bdonati\w*", "733"),
    ("ong_sponsorizare", r"\bsponsoriza\w*", "733"),
)

# tip -> (cont la plată/debit-extras, cont la încasare/credit-extras)
# None = nu se aplică în acel sens
MONOGRAFIE = {
    "client":         (None,   "4111"),   # credit extras: 5121 = 4111
    "furnizor":       ("401",  None),      # debit extras:  401  = 5121
    "comision":       ("627",  None),      # 627 = 5121
    "dobanda":        ("666",  "766"),     # plată 666=5121 / încasare 5121=766
    "credit":         ("5191", "5191"),    # rambursare 5191=5121 / primit 5121=5191
    # [17.5-K1, AC508] plata cu cardul fără factură pe firmă: avans de trezorerie al titularului cardului, decontat cu bonurile (OMFP 1802/2014,
    # funcțiunea contului 542); o plată potrivită pe o factură rămâne 401 (potrivirea, nu regula)
    "card":           ("542",  "542"),
    # [17.5-K1, AC509] „împrumut” fără sursă certă: nicio notă propusă, contabilul alege creditorul (4551 asociat / 5191 bancă)
    "imprumut":       (None,   None),
    "salarii":        ("421",  None),      # 421 = 5121
    "impozit_profit": ("4411", None),      # 4411 = 5121 (corectat: NU 441)
    "tva":            ("4423", None),      # 4423 = 5121
    "numerar":        ("581",  "581"),     # viramente interne
    # [AC852] datoriile bugetare (OMFP 1802/2014, grupa 43–44): fiecare plată stinge contul datoriei ei
    "impozit_salarii": ("444", None),     # 444 = 5121
    "tva_speciala":   ("446",  None),      # 446 = 5121 (TVA plătită de neplătitor, D301)
    "cas":            ("4315", None),      # 4315 = 5121
    "cass":           ("4316", None),      # 4316 = 5121
    "cam":            ("436",  None),      # 436 = 5121
    "impozit_micro":  ("4418", None),      # 4418 = 5121
    # [AC868] încasarea decontării POS: banca primește suma aflată în curs de decontare (5121 = 5125)
    "decontare_pos":  (None,   "5125"),
}


def _nota(debit, credit, suma, temei=None):
    n = {"debit": debit, "credit": credit, "suma": _q(suma),
         "modul": MODUL, "reguli": REGULI}
    if temei:
        n["temei"] = temei
    return n


def _fara_diacritice(text):
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))


def detecteaza_tip(descriere):
    """Detectează tipul operațiunii din descrierea liniei de extras. Default: client/furnizor."""
    d = (descriere or "").lower()
    simplu = _fara_diacritice(d).replace("ş", "s").replace("ţ", "t")
    for tip, model in DATORII:
        if re.search(model, simplu):
            return tip
    for tip, chei in CHEI.items():
        if any(k in d for k in chei):
            return tip
    return None   # necunoscut -> tratat ca client/furnizor după sens


def extrage_cui(text):
    """Extrage CUI/CIF din descriere (RO opțional + 2-10 cifre). Întoarce str sau None."""
    if not text:
        return None
    m = re.search(r'\bRO\s?(\d{2,10})\b', text, re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r'\b(?:CUI|CIF)[:\s]*(\d{2,10})\b', text, re.IGNORECASE)
    return m.group(1) if m else None


def _datorii_precedente(context, zi):
    """PURĂ. [AC971.1] {cont: datoria la sfârșitul lunii dinaintea plății, minus stingerile de după} din `context["miscari_taxe"]`
    [(cont, data, credit, debit)] — salariile lunii curente, înregistrate deja, nu intră în plata celei precedente."""
    from datetime import date
    if isinstance(zi, str):
        try:
            zi = date.fromisoformat(zi[:10])
        except ValueError:
            zi = None
    if zi is None:
        return {}
    inceput, solduri = date(zi.year, zi.month, 1), {}
    for cont, data, credit, debit in (context or {}).get("miscari_taxe") or []:
        if data is None or data <= zi:
            solduri[cont] = solduri.get(cont, 0) + (credit if data is None or data < inceput else 0) - debit
    return solduri


#: [AC971.1] conturile pe care se împarte o plată de taxe pe salarii (contul unic 5503 și contul CAM)
CONTURI_TAXE_SALARII = ("4315", "4316", "444", "436")
#: propunerea care nu se potrivește: ecranul oferă împărțirea (`reconciliere_api.lista`, `imparte_taxe`)
CERE_DETALIUL_TAXELOR = ("Verifică destinația și detaliul ordinelor pentru contribuții, impozit și CAM. Totalul trebuie să corespundă plății.")


def regula_cont(linie, context=None):
    """
    linie: {sens: 'debit'|'credit', suma, descriere?}
    context (opțional, [AC852]): {"platitor_tva": bool, "art317": bool, "solduri": {cont: sold creditor}} — profilul firmei și soldurile
      datoriilor; decide contul plății „TVA” (4423 sau 446) și cere alegerea când amândouă sunt posibile.
    Întoarce {nota, tip, cui}. Contul de bancă: 5124 dacă valuta=True, altfel 5121.
    """
    sens = linie["sens"]
    suma = _q(linie["suma"])
    banca = "5124" if linie.get("valuta") else "5121"
    text = _fara_diacritice(linie.get("descriere") or "").lower()
    conturi = set((context or {}).get("ibanuri_proprii") or [])
    antet = str(linie.get("cont_extras") or "").replace(" ","").upper()
    contrapartida = str(linie.get("cont_partener") or "").replace(" ","").upper()
    if not contrapartida:
        ibanuri = set(re.findall(r"\bRO[0-9]{2}[A-Z]{4}[A-Z0-9]{16}\b", text.upper())) - {antet}
        if len(ibanuri) == 1:
            contrapartida = ibanuri.pop()
    intern = bool(antet and antet != contrapartida and antet in conturi and contrapartida in conturi)
    explicit = re.search(r"\b(?:transfer|virament) (?:intern|intre conturi(?:le)? proprii)\b",text)
    if intern or (explicit and not contrapartida and not re.search(r"\b(?:furnizor|factur\w*)\b",text)):
        d,k = ("581",banca) if sens=="debit" else (banca,"581")
        return {"nota":_nota(d,k,suma),"tip":"transfer_intern","cui":None,"tip_detectat":True,"sigur":True}
    destinatie = (contrapartida + " " + text).upper()
    unic = bool(re.search(r"\bRO[0-9]{2}TREZ[A-Z0-9]{0,4}5503|\b(?:CONT(?:UL)? UNIC|TREZORERIE)\s+5503\b",destinatie))
    cam = bool(re.search(r"\bRO[0-9]{2}TREZ[A-Z0-9]{0,4}20470300|\b(?:CAM|TREZORERIE)\s+20470300\b",destinatie))
    destinatie_salvata = linie.get("destinatie_taxe")
    if destinatie_salvata:
        cam, unic = destinatie_salvata == "cam", destinatie_salvata == "unic"
    if sens == "debit" and (destinatie_salvata or cam or unic or re.search(r"(?:impozit.*contribut|contribut.*impozit|contribut.*salar)",text)):
        conturi_taxe = ("436",) if cam else ("4315","4316","444")
        context = context or {}
        datorii = (_datorii_precedente(context, linie.get("data")) if "miscari_taxe" in context else context.get("solduri", {}))
        alocate = {k: str(_q(datorii[k])) for k in conturi_taxe if _q(datorii.get(k, 0)) > 0}
        destinatie_taxe = ("cam" if cam else "unic") if cam != unic else "neprecizata"
        if cam == unic or suma != sum((_q(v) for v in alocate.values()), _q(0)) or not alocate:
            return {"nota": None, "tip": "taxe_salarii", "cui": None, "tip_detectat": True, "sigur": False,
                    "destinatie_taxe": destinatie_taxe, "cere": CERE_DETALIUL_TAXELOR}
        nota = _nota(next(iter(alocate)), banca, suma)
        nota["repartizare_taxe"] = alocate
        return {"nota": nota, "tip": "taxe_salarii", "cui": None, "tip_detectat": True, "sigur": True, "destinatie_taxe": destinatie_taxe}
    tip = detecteaza_tip(linie.get("descriere"))
    cui = extrage_cui(linie.get("descriere"))
    detectat = tip is not None   # [05.10.2026] fals = tipul e PRESUPUS din sens; istoricul învățat poate propune altceva
    if sens == "credit" and context and context.get("ong") and tip is None:
        simplu = _fara_diacritice((linie.get("descriere") or "").lower())
        for tip_ong, model, cont_ong in VENITURI_ONG:
            if re.search(model, simplu):
                return {"nota": _nota(banca, cont_ong, suma), "tip": tip_ong, "cui": cui, "tip_detectat": True, "sigur": True}
    if tip == "tva" and sens == "debit" and context:
        tip = _cont_tva(context)
        if tip is None:   # [AC852] TVA de plată și TVA specială au amândouă sold: contabilul alege, nimic nu se propune
            return {"nota": None, "tip": "tva", "cui": cui, "tip_detectat": True, "sigur": False,
                    "cere": "Alege contul TVA plătite: 4423 (TVA de plată, decontul D300) sau 446 (TVA specială, D301)."}

    if tip is None:
        tip = "client" if sens == "credit" else "furnizor"

    cont_plata, cont_incasare = MONOGRAFIE[tip]
    if tip == "imprumut":   # [AC509] fără notă: creditorul se identifică înainte de contare
        return {"nota": None, "tip": tip, "cui": cui, "tip_detectat": True, "sigur": False,
                "cere": "Identifică creditorul: asociatul (4551, cu contractul de împrumut) sau banca (5191, creditul pe termen scurt)."}
    sens_invers = (sens == "credit" and cont_incasare is None) or (sens == "debit" and cont_plata is None)
    if sens == "credit":          # bani intră: 5121 = cont
        cont = cont_incasare or cont_plata
        nota = _nota(banca, cont, suma)
    elif sens == "debit":          # bani ies: cont = 5121
        cont = cont_plata or cont_incasare
        nota = _nota(cont, banca, suma)
    else:
        raise ValueError(f"sens necunoscut: {sens!r}")

    # [17.5-K1, AC525] „sigur”: tipul recunoscut din descriere (comision, dobândă, numerar, card…) se contează direct pe nota propusă;
    # partenerul PRESUPUS din sens (client / furnizor, fără factură potrivită) nu: contabilul alege contul corespondent (și partenerul)
    if tip == "card":
        nota["titular"] = titular_card(linie.get("descriere"))
    return {**({"sens_invers": True} if sens_invers else {}), "nota": nota, "tip": tip, "cui": cui, "tip_detectat": detectat,
            "sigur": detectat}


def _cont_tva(context):
    """[AC852] Tipul plății „TVA” după soldul datoriei și profil: numai 4423 cu sold -> «tva»; numai 446 -> «tva_speciala»; amândouă -> None
    (se cere alegerea); niciunul -> după profil (neplătitor înregistrat art. 317 -> 446, altfel 4423)."""
    solduri = context.get("solduri") or {}
    are_4423, are_446 = _dec(solduri.get("4423") or 0) > 0, _dec(solduri.get("446") or 0) > 0
    if are_4423 and are_446:
        return None
    if are_4423 or are_446:
        return "tva" if are_4423 else "tva_speciala"
    return "tva_speciala" if (context.get("platitor_tva") is False and context.get("art317")) else "tva"


def titular_card(descriere):
    """[AC508] Titularul cardului din descrierea plății („… titular POPESCU ION”, „… detinator card: Ion Popescu”), sau None."""
    m = re.search(r"(?:titular|detinator|deținător)(?:\s+card)?\s*[:\-]?\s*([A-ZĂÂÎȘȚŞŢ][A-Za-zĂÂÎȘȚăâîșțŞŢşţ\.\- ]{2,60})", descriere or "",
                  re.IGNORECASE)
    return " ".join(m.group(1).split()).strip(" .-").title() if m else None


#: [17.5-K1, AC525] sugestiile editabile ale contului corespondent la «Contează» (sesizarea 3578/1): contul, ce înseamnă, sensul în care se aplică
SUGESTII_CONT = (
    ("627", "Comisioane bancare", "plata"),
    ("581", "Transfer între conturile proprii ale firmei", "ambele"),
    ("542", "Avans spre decontare (plată cu cardul, retragere de numerar)", "ambele"),
    ("473", "Operațiune în curs de clarificare", "ambele"),
    ("4551", "Împrumut de la asociat", "ambele"),
    ("5191", "Credit bancar pe termen scurt", "ambele"),
    ("401", "Furnizor (cu partenerul ales)", "plata"),
    ("4111", "Client (cu partenerul ales)", "incasare"),
)
#: conturile corespondente care cer partenerul (analiticul se închide pe partener / asociat / titular)
CU_PARTENER = ("401", "4111", "4551", "542", "462", "461")


def contabilizeaza_extras(linii):
    """Aplică regula_cont pe toate liniile. Întoarce listă de rezultate."""
    return [regula_cont(l) for l in linii]
