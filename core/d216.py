"""core/d216.py - D216: Declaratie privind impozitul special pe bunurile imobile si mobile de valoare mare.

Declaratie ANUALA (Legea 296/2023, impozit special pe bunuri de valoare mare). Contribuabilul declara
bunurile imobile rezidentiale cu valoare peste plafon si autovehiculele/bunurile mobile de valoare mare,
platind un impozit special. Aplicatia NU are registru de bunuri de valoare mare al contribuabilului -
toate datele bunurilor (valoare impozabila, cota de deținere, coduri SIRUTA) vin din `manual` (input contabil).

SURSA STRUCTURII = VALIDATORUL OFICIAL ANAF (arbitrul, DUKIntegrator). Namespace declaratie:v1,
pachet d216validator/v0 - structura CITITA din bytecode-ul D216Validator.jar (numele campurilor pe
clasele D216 / Bun_imobil / Bun_mobil) si PROBATA camp cu camp pe validator:
  - Antet D216: luna, an, d_rec, nume, cif, domiciliuFiscal, impozit_imobile, impozit_mobile,
    totalPlata_A, nume_intocmit, functia_intocmit (toate obligatorii; imputernicit optional:
    nume_imputernicit + cif_imputernicit conditionati reciproc).
  - bun_imobil (repetabil, tag XML minuscul): judet_imobil, cod_judet_imobil, localitate_imobil,
    cod_localitate_imobil, strada_imobil, cod_strada_imobil, nr_cadastral, valoare_impozabila_imobil,
    cota, plafon_imobil, baza_imobil, impozit_imobil (optional: nr_strada).
  - bun_mobil (repetabil, tag XML minuscul): an_detinere, niv, valoare_impozabila_mobil, plafon_mobil,
    baza_mobil, impozit_mobil.

Reguli citite din validator si PROBATE pe DUK (D216Validator.jar):
  - R4: totalPlata_A = suma cifrelor din cif (regula de control a validatorului - literala, nu economica).
  - impozit_imobile = suma tuturor impozit_imobil; impozit_mobile = suma tuturor impozit_mobil.
  - d_rec=0 => valoare_impozabila_imobil > plafon_imobil; valoare_impozabila_mobil > plafon_mobil.
  - R28.1: baza_imobil = (valoare_impozabila_imobil - plafon_imobil) * cota / 100.
  - impozit_imobil = ROUND(baza_imobil * cota_impozit); R36.1: baza_mobil = valoare_impozabila_mobil - plafon_mobil;
    impozit_mobil = ROUND(baza_mobil * cota_impozit). Validatorul are AMBELE formule (DUK regula R29 / R37):
    „ROUND(baza * 0.3 / 100)” și „ROUND(baza * 0.9 / 100)”, alese după an — probat 02.10.2026: același XML cu 0,3%
    e valid pe 2025 și respins pe 2026.
  - cod_judet_imobil in lista codurilor de judet (1..52); 0 < cota <= 100; niv este text (C250, rândul 32).

COTA IMPOZITULUI SPECIAL (02.10.2026, comanda Costin, pct.4a): vine din registrul `COTE`, cheia
`impozit_special_valoare_mare`, pe ANUL declarat — CF art.500^2 lit.a)-b): 0,3% pentru 2024-2025 (Legea 296/2023
art.III pct.65), 0,9% din 01.01.2026 (Legea 239/2025 art.XII pct.51, în vigoare conform art.XIII alin.(1) lit.a)).
Impozitul e datorat pentru întregul an fiscal (CF art.500^3 alin.(1)) -> cota la 01.01 a anului. Înainte, un
`COTA_IMPOZIT = 0.3` fix (crezut „constantă a validatorului”, cu actul declarat absent din corpus) dădea pentru 2026
o treime din impozit. Plafoanele sunt stabilite legal. Valorile impozabile și cota-parte de proprietate sunt introduse de contabil în
`manual`. Totalurile de antet = sumele/regulile aritmetice ale listelor.
d_rec: 1 daca anul are o depunere inregistrata sau e bifat, cu index_corectie (core.rectificativa, C77); altfel 0.

Contract dXXX: pull/erori_generare/calcul_d216/build_xml/genereaza(conn, schema, perioada, manual).
"""

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Declarație privind impozitul special pe bunurile imobile și mobile de valoare mare'
from dataclasses import dataclass, field
from datetime import date
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from core import common
from core.pdf_util import bani

NS = "mfp:anaf:dgti:d216:declaratie:v1"
_NEDIGIT = re.compile(r"\D")
_Q = chr(34)


def permite_cladiri(tip_firma):
    """CF art. 500^1 alin. (1) lit. a): numai persoanele fizice declară clădiri."""
    from core.migrare_api import regim_contabil
    return regim_contabil(tip_firma) == "simpla"


def cota_impozit(an):
    """Cota impozitului special pentru anul fiscal `an` (fracție: 0.003 / 0.009), din `COTE`. Ridică pentru un an
    dinaintea impozitului (2024): nu există cotă de aplicat — nu se inventează una."""
    return common.cota("impozit_special_valoare_mare", date(int(an), 1, 1))[0]


def _impozit(baza, cota):
    """ROUND(baza * cota) aritmetic (ROUND_HALF_UP), ca formula validatorului."""
    return int((Decimal(baza) * cota).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _cif(x):
    return _NEDIGIT.sub("", str(x or ""))


def _suma_cifre(cif):
    """R4: totalPlata_A = suma cifrelor din cif (regula de control literala a validatorului)."""
    return sum(int(d) for d in _cif(cif))


def _esc(s, lim=None):
    t = ("" if s is None else str(s)).replace("&", "&amp;").replace("<", "&lt;") \
        .replace(">", "&gt;").replace(_Q, "&quot;").strip()
    return t[:lim] if lim else t


def _int(x):
    try:
        return (int(Decimal(str(str(x).replace(",", "."))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))) if x not in (None, "") else 0
    except (TypeError, ValueError):
        return 0


def _cota(x):
    """„Cota de deţinere” (broșura ANAF D216, rd.3: „cota-parte deţinută din imobil”), 0 < cota <= 100. Vine din manual."""
    try:
        procent = Decimal(str(x).replace(",", "."))
    except InvalidOperation:
        return Decimal(0)
    return procent if procent.is_finite() else Decimal(0)


def cota_detinere_valida(x):
    """Structura D216, rândul 25.1: N(3.2), strict pozitivă, cel mult 100%."""
    procent = _cota(x)
    return 0 < procent <= 100 and procent == procent.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _cota_str(c):
    return format(c.normalize(), "f")


# CF art. 500^1 alin. (1) și structura D216, rândurile 27 și 35. Valorile sunt în lei.
PLAFOANE = {"plafon_imobil": 2_500_000, "plafon_mobil": 375_000}


def _plafon(bun, camp):
    legal = PLAFOANE[camp]
    try:
        primit = Decimal(str(bun.get(camp)).replace(",", "."))
    except InvalidOperation:
        primit = None
    if primit is None or not primit.is_finite() or primit != legal:
        raise ValueError("D216: plafonul legal este de %s lei." % bani(legal))
    return legal


def _calc_imobil(b, an, d_rec=0):
    """baza_imobil = (val - plafon)*cota/100 (R28.1); impozit_imobil = ROUND(baza * cota_impozit(an)).
    [lotul 11, C77] La rectificativă, un bun care a coborât sub plafon: DUK D216 v0 „Daca d_rec=1 si valoare_impozabila_imobil -
    plafon_imobil <0, atunci impozit_imobil trebuie sa fie 0” -> baza și impozitul 0."""
    val = _int(b.get("valoare_impozabila_imobil"))
    plafon = _plafon(b, "plafon_imobil")
    if int(d_rec or 0) == 1 and val - plafon < 0:
        return 0, 0
    cota = _cota(b.get("cota"))
    baza = int(((val - plafon) * cota / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return baza, _impozit(baza, cota_impozit(an))


def _eroare_an_mobil(bun, an):
    predare = _int(bun.get("an_detinere"))
    if predare <= 0:
        return "an_detinere invalid."
    if an is not None and not predare <= an < predare + 5:
        return f"Impozitul se datorează din anul predării ({predare}) până în {predare + 4} inclusiv, nu pe {an}."
    return None


def _calc_mobil(b, an, d_rec=0):
    """baza_mobil = val - plafon (R36.1); impozit_mobil = ROUND(baza * cota_impozit(an)).
    [lotul 11, C77] La rectificativă, sub plafon: DUK D216 v0 „Daca d_rec=1 si valoare_impozabila_mobil - plafon_mobil <0, atunci
    impozit_mobil trebuie sa fie 0” -> baza și impozitul 0."""
    eroare_an = _eroare_an_mobil(b, an)
    if eroare_an:
        raise ValueError(eroare_an)
    val = _int(b.get("valoare_impozabila_mobil"))
    plafon = _plafon(b, "plafon_mobil")
    if int(d_rec or 0) == 1 and val - plafon < 0:
        return 0, 0
    baza = val - plafon
    return baza, _impozit(baza, cota_impozit(an))


@dataclass
class Rezultat216:
    an: int
    luna: int
    impozit_imobile: int = 0
    impozit_mobile: int = 0
    total_plata_a: int = 0
    nr_imobile: int = 0
    nr_mobile: int = 0
    avertismente: list = field(default_factory=list)
    # [lotul 11, C77] rectificativa: `core.rectificativa.aplica` (d_rec în XML, textul de pe ecran, depunerea pe care s-a sprijinit)
    d_rec: int = 0
    rectificativa: object = None
    depunere_anterioara_nr: object = None


def previzualizare(manual, an):
    """Sumele fiecărui bun și totalurile, calculate prin aceleași reguli ca în XML."""
    d_rec = _int(manual.get("d_rec"))
    imobile = [_calc_imobil(b, an, d_rec)[1] for b in manual.get("imobile") or []]
    mobile = [_calc_mobil(b, an, d_rec)[1] for b in manual.get("mobile") or []]
    return {"imobile": imobile, "mobile": mobile, "total_imobile": sum(imobile),
            "total_mobile": sum(mobile), "procent": format((100 * cota_impozit(an)).normalize(), "f")}


def calcul_d216(manual, an):
    sume = previzualizare(manual, an)
    return {"impozit_imobile": sume["total_imobile"], "impozit_mobile": sume["total_mobile"],
            "totalPlata_A": _suma_cifre(manual.get("cif"))}


def pull(conn, schema, perioada):
    """D216 e MANUALA (bunuri de valoare mare ale contribuabilului); firma nu are registru. Contractul cere pull."""
    return {}


def erori_generare(prof, manual, an=None):
    er = []
    if not str(manual.get("nume") or "").strip():
        er.append("Lipsă nume contribuabil (nume).")
    if not (2 <= len(_cif(manual.get("cif"))) <= 13):
        er.append("CIF/CNP contribuabil (cif) invalid.")
    if not str(manual.get("domiciliuFiscal") or "").strip():
        er.append("Lipsă domiciliu fiscal (domiciliuFiscal).")
    if not str(manual.get("nume_intocmit") or "").strip():
        er.append("Lipsă nume întocmit (nume_intocmit) - obligatoriu.")
    if not str(manual.get("functia_intocmit") or "").strip():
        er.append("Lipsă funcția întocmit (functia_intocmit) - obligatoriu.")
    imob = manual.get("imobile") or []
    mob = manual.get("mobile") or []
    if not imob and not mob:
        er.append("Cel puțin un bun (imobil sau mobil) trebuie declarat.")
    for i, b in enumerate(imob, 1):
        for camp in ("judet_imobil", "cod_judet_imobil", "localitate_imobil", "cod_localitate_imobil",
                     "strada_imobil", "cod_strada_imobil", "nr_cadastral"):
            if not str(b.get(camp) or "").strip():
                er.append("Bun imobil %d: lipsă %s." % (i, camp))
        if _int(b.get("valoare_impozabila_imobil")) <= 0:
            er.append("Bun imobil %d: valoare_impozabila_imobil invalidă." % i)
        if not cota_detinere_valida(b.get("cota")):
            er.append("Bun imobil %d: cota trebuie 0 < cota <= 100, cu cel mult două zecimale." % i)
        if _int(b.get("plafon_imobil")) <= 0:
            er.append("Bun imobil %d: plafon_imobil invalid." % i)
        if _int(manual.get("d_rec")) == 0 and _int(b.get("valoare_impozabila_imobil")) <= _int(b.get("plafon_imobil")):
            er.append("Bun imobil %d: valoare_impozabila_imobil trebuie > plafon_imobil (d_rec=0)." % i)
    for i, b in enumerate(mob, 1):
        eroare_an = _eroare_an_mobil(b, an)
        if eroare_an:
            er.append(f"Bun mobil {i}: {eroare_an}")
        if not str(b.get("niv") or "").strip():
            er.append("Bun mobil %d: lipsă NIV." % i)
        elif len(str(b["niv"]).strip()) > 250:
            er.append("Bun mobil %d: NIV depășește cele 250 de caractere prevăzute de structura D216." % i)
        if _int(b.get("valoare_impozabila_mobil")) <= 0:
            er.append("Bun mobil %d: valoare_impozabila_mobil invalidă." % i)
        if _int(b.get("plafon_mobil")) <= 0:
            er.append("Bun mobil %d: plafon_mobil invalid." % i)
        if _int(manual.get("d_rec")) == 0 and _int(b.get("valoare_impozabila_mobil")) <= _int(b.get("plafon_mobil")):
            er.append("Bun mobil %d: valoare_impozabila_mobil trebuie > plafon_mobil (d_rec=0)." % i)
    # [lotul 11, C77] rectificativa cere indexul de depunere al declarației inițiale (structura XML D216 v1.0.0 rândul 1.1
    # index_corectie: „IF d_rec eq. 1 THEN index MUST EXISTS”; DUK D216 v0: „index_corectie>0 daca si numai daca este d216 rectificativa”)
    if _int(manual.get("d_rec")) == 1:
        index = str(manual.get("index_corectie") or "").strip()
        if not index:
            er.append("Declarația rectificativă D216 cere indexul de depunere al declarației inițiale (de pe recipisa ANAF), pe care iConta.eu nu îl "
                      "are: scrie-l în „Index declarație inițială”.")
        elif not re.fullmatch(r"[0-9]{1,15}", index) or int(index) == 0:
            er.append("D216: indexul de depunere trebuie să fie pozitiv și să conțină cel mult 15 cifre.")
    return er


def build_xml(prof, an, luna, manual):
    imob = manual.get("imobile") or []
    mob = manual.get("mobile") or []
    tot = calcul_d216(manual, an)
    d_rec = _int(manual.get("d_rec"))

    def at(name, value):
        return name + "=" + _Q + value + _Q

    h = [
        at("luna", str(int(luna))),
        at("an", str(int(an))),
        at("d_rec", str(d_rec)),
    ]
    if d_rec == 1:   # [lotul 11, C77] structura XML D216 v1.0.0 rândul 1.1 (vezi erori_generare)
        h.append(at("index_corectie", str(manual["index_corectie"]).strip()))
    h += [
        at("nume", _esc(manual.get("nume"), 75)),
        at("cif", _cif(manual.get("cif"))),
        at("domiciliuFiscal", _esc(manual.get("domiciliuFiscal"), 200)),
        at("impozit_imobile", str(tot["impozit_imobile"])),
        at("impozit_mobile", str(tot["impozit_mobile"])),
        at("totalPlata_A", str(tot["totalPlata_A"])),
        at("nume_intocmit", _esc(manual.get("nume_intocmit"), 75)),
        at("functia_intocmit", _esc(manual.get("functia_intocmit"), 75)),
    ]
    if str(manual.get("nume_imputernicit") or "").strip() and _cif(manual.get("cif_imputernicit")):
        h.append(at("nume_imputernicit", _esc(manual.get("nume_imputernicit"), 75)))
        h.append(at("cif_imputernicit", _cif(manual.get("cif_imputernicit"))))
    rows = []
    for b in imob:
        baza, imp = _calc_imobil(b, an, d_rec)
        a = [
            at("judet_imobil", _esc(b.get("judet_imobil"), 60)),
            at("cod_judet_imobil", _cif(b.get("cod_judet_imobil"))),
            at("localitate_imobil", _esc(b.get("localitate_imobil"), 60)),
            at("cod_localitate_imobil", _cif(b.get("cod_localitate_imobil"))),
            at("strada_imobil", _esc(b.get("strada_imobil"), 100)),
            at("cod_strada_imobil", _cif(b.get("cod_strada_imobil"))),
            at("nr_cadastral", _esc(b.get("nr_cadastral"), 40)),
            at("valoare_impozabila_imobil", str(_int(b.get("valoare_impozabila_imobil")))),
            at("cota", _cota_str(_cota(b.get("cota")))),
            at("plafon_imobil", str(_int(b.get("plafon_imobil")))),
            at("baza_imobil", str(baza)),
            at("impozit_imobil", str(imp)),
        ]
        if str(b.get("nr_strada") or "").strip():
            a.insert(6, at("nr_strada", _esc(b.get("nr_strada"), 40)))
        rows.append("  <bun_imobil " + " ".join(a) + "/>")
    for b in mob:
        baza, imp = _calc_mobil(b, an, d_rec)
        a = [
            at("an_detinere", str(_int(b.get("an_detinere")))),
            at("niv", _esc(b.get("niv"))),
            at("valoare_impozabila_mobil", str(_int(b.get("valoare_impozabila_mobil")))),
            at("plafon_mobil", str(_int(b.get("plafon_mobil")))),
            at("baza_mobil", str(baza)),
            at("impozit_mobil", str(imp)),
        ]
        rows.append("  <bun_mobil " + " ".join(a) + "/>")
    body = ("\n" + "\n".join(rows)) if rows else ""
    return ('<?xml version=' + _Q + '1.0' + _Q + ' encoding=' + _Q + 'UTF-8' + _Q + '?>\n'
            '<D216 xmlns=' + _Q + NS + _Q + ' ' + " ".join(h) + '>' + body + '\n</D216>\n')


def genereaza(conn, schema, perioada, manual=None):
    manual = dict(manual or {})
    an = int(getattr(perioada, "an", 0) or manual.get("an") or 0)
    luna = int(getattr(perioada, "luna", 0) or manual.get("luna") or 12)
    prof = pull(conn, schema, perioada)
    # [lotul 11, C77] rectificativă dacă anul are o depunere înregistrată (oricare sursă) sau dacă e bifată în formular; indexul
    # inițialei: cel scris în formular, altfel cel cunoscut al depunerii (indexul SPV / recipisa)
    from core import rectificativa as _rect
    _st = _rect.stabileste(conn, schema, "d216", an, bifata=_rect.bifata(manual))
    manual["d_rec"] = _st.d_rec
    if _st.d_rec and not str(manual.get("index_corectie") or "").strip():
        _prima = ((_st.dep or {}).get("toate") or [None])[0]
        manual["index_corectie"] = _rect.index_depunere(_prima) or ""
    er = erori_generare(prof, manual, an)
    if er:
        raise ValueError("D216 nu se poate genera: " + " ".join(er))
    tot = calcul_d216(manual, an)
    xml = build_xml(prof, an, luna, manual)
    res = Rezultat216(an=an, luna=luna, impozit_imobile=tot["impozit_imobile"],
                      impozit_mobile=tot["impozit_mobile"], total_plata_a=tot["totalPlata_A"],
                      nr_imobile=len(manual.get("imobile") or []),
                      nr_mobile=len(manual.get("mobile") or []))
    _rect.aplica(res, _st)
    return xml, res
