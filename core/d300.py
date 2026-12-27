"""
Modul D300 — Decont de TVA (ANAF v12, conform OPANAF 174/2026 + Legea 141/2025).

REFĂCUT DE LA ZERO după structura ANAF a D300 v12.0.0 (fișierul structura_D300_v12.0.0_10022026, în afara corpusului; în corpus:
ANAF structura D300 A10.0.0 (anaf_surse/d300_struct_anaf.txt)).

Separare strictă:
  - CALCUL PUR : calcul_d300(prof, perioada, facturi, manual=None, reclasificari=None) -> Rezultat
  - VALIDARE   : valideaza(rezultat) -> listă erori (regulile ANAF)
  - XML        : build_xml(rezultat) -> str
  - CITIRE DB  : pull(conn, schema, an, luna) -> (prof, facturi)
  - ORCHESTRARE: genereaza(conn, schema, an, luna) -> (xml, rezultat)

COTE (de la 1 aug 2025, Legea 141/2025):
  - standard 21% -> R9  (livrări col1/col2), R22 (achiziții deductibile)
  - redusă  11% -> R10 (livrări), R24.1 (achiziții)
  - tranzitorie 9% locuințe -> R11 (livrări), R24.4 (achiziții)
  - 5% -> R24.5 deductibilă (livrări 5% R71 doar prin manual)
Cotele vechi (19/9/5) rămân pentru regularizări — suportate prin `manual`.

Maparea automată din facturi: emisă->colectată, primită->deductibilă, pe cotă.
Operațiunile speciale (intracomunitar, taxare inversă, regularizări, scutiri)
se pun prin dict-ul `manual` (rânduri introduse de contabil), nu derivate din facturi.
"""

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Decont de TVA'

from core.common import cate as _cate   # [Retest 2 pct.14]
from core.common import text_anaf as _t, LIMITE_TEXT_ANAF as _LIM  # limite text per-camp (03.08.2026)
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from core import common as c
from core.identitate import valideaza_cui   # validator partajat CUI (read-only) - T1 MARKER_T2_T1_WIRED

NS = "mfp:anaf:dgti:d300:declaratie:v12"
REGULI = "2026.1"
_NEDIGIT = re.compile(r"\D")
_TIP_COD = {"L": "301", "T": "302", "S": "303", "A": "304"}

# cotele tratate automat din facturi (col bază, col tva) -> rândul de livrare/achiziție
# livrări: 21->R9, 11->R10, 9->R11 ; achiziții deductibile: 21->R22(Rd.24), 11->R23(Rd.25), 9->R75(Rd.25.1)
_LIVRARE_RAND = {21: "R9", 11: "R10", 9: "R11"}
_ACHIZ_RAND = {21: "R22", 11: "R23"}   # R22=Rd.24(21%), R23=Rd.25(11%). 9% deductibil: fara rand DUK-valid (vezi mai jos)

# [B1 D300] Exigibilitatea in regim normal: faptul generator (art.282 alin.1 CF) =
# COALESCE(data_faptului_generator, data_emitere). Data faptului generator nu mai e cod mort.
# EXCEPTIA avansului — [lotul 6 pct.3b, 278, verificat la sursa: anaf_surse/cod_fiscal_227_2015_consolidat.txt] CF art.282 alin.(2):
# „exigibilitatea taxei intervine: a) la data emiterii unei facturi, înainte de data la care intervine faptul generator; [...] b) la data la
# care se încasează avansul, pentru plățile în avans efectuate înainte de data la care intervine faptul generator”. Factura de avans se poate
# emite DUPA incasare, pana la 15 ale lunii urmatoare (art.319 alin.(16)) -> exigibilitatea e cea mai devreme dintre emitere (lit.a) si
# PRIMA incasare legata de factura de avans (lit.b: nota de trezorerie 51x / 53x = 411x cu `factura_id`). Pana azi: numai emiterea, deci
# avansul incasat pe 28.08 si facturat pe 03.09 intra in D300 pe septembrie.
_INCASARE_AVANS = ("(SELECT MIN(ia.data) FROM inregistrari ia JOIN inregistrari_linii la ON la.inregistrare_id = ia.id "
                   "WHERE ia.factura_id = f.id AND la.cont_credit LIKE '411%%' AND (la.cont_debit LIKE '51%%' OR la.cont_debit LIKE '53%%'))")
_EXIG_NORMAL = ("(CASE WHEN f.tip_operatiune = 'avans' THEN LEAST(f.data_emitere, " + _INCASARE_AVANS + ") "
                "ELSE COALESCE(f.data_faptului_generator, f.data_emitere) END)")


def _exig_d300():
    """[A11 art.283/284 CF] Expresie de exigibilitate D300 constienta de IC. Pentru partenerii din UE
    (operatiuni intracomunitare), exigibilitatea urmeaza art.284 alin.(2) / art.283 alin.(1) - data
    emiterii facturii SAU a 15-a zi a lunii urmatoare faptului generator, oricare e mai devreme - prin
    ACEEASI expresie ca D390 (`d390.EXIG_IC`, SURSA UNICA, nu copiata), ca aceeasi factura IC sa cada pe
    aceeasi luna in ambele declaratii. Restul (RO / non-UE) ramane pe art.282 (_EXIG_NORMAL). art.283
    alin.(2): exceptia de avans (art.282 alin.2 lit.b) NU se aplica IC -> latura IC nu trece prin 'avans'.
    Lazy import ca restul referintelor d300->d390 din modul."""
    from core.d390 import TARI_UE, EXIG_IC
    ue = "(" + ",".join("'" + t + "'" for t in sorted(TARI_UE)) + ")"
    return ("(CASE WHEN COALESCE(f.tert_tara,'RO') IN " + ue +
            " THEN (" + EXIG_IC + ") ELSE " + _EXIG_NORMAL + " END)")


# [B1 D300] Facturi DECLARABILE in decont. Lista NU mai traieste aici: vine din
# `core/nomenclator_status_factura.py` — un adevar, un loc (P1). Pana la 22.08.2026 lista era scrisa
# textual in TREI locuri (aici, la :1095, si in d300_reconciliere:80), iar `de_preluat` era clasat
# staging DESI calea de emitere a aplicatiei il produce — 4 facturi emise, 3.052,00 lei TVA colectata,
# nu intrau in decont. Vezi decizia de interpretare din antetul nomenclatorului.
from core import nomenclator_status_factura as _nsf
from core import eticheta_nota as _et
from core import pdf_util as _pu

# Coloanele fiecarui rand de intrare, din structura ANAF (anaf_surse/d300_struct_anaf.txt: Rn_1 / Rn_2 inexistent).
# Un rand manual pe o coloana care nu exista ajungea in XML ca atribut necunoscut — DUK: „eroare atribut: R29_1:
# atribut necunoscut” (probat 03.10.2026). Sursa UNICA: d300_manual_api le importa de aici. Gardate pe structura de
# core/test_d300_r31_manual.py.
RANDURI_FARA_COL1 = frozenset({"R29", "R31", "R35", "R36", "R38", "R39", "R43", "R44"})   # doar TVA (col.2)
RANDURI_FARA_COL2 = frozenset({"R1", "R2", "R3", "R4", "R13", "R14", "R15", "R26"})       # doar baza (col.1)
# R31 (rd.34 „Ajustări conform pro-rata / ajustări de taxă”) e ADITIV: componenta calculata din pro-rata
# provizorie + ce introduce contabilul (ajustarea pentru bunuri de capital, CF art.305; ajustarea anuala pe pro-rata
# definitiva). OPANAF 174/2026, instructiuni rd.34: „diferenţele de taxă pe valoarea adăugată rezultate ca urmare a
# ajustării anuale pe bază de pro rata definitivă ... precum şi diferenţele de taxă pe valoarea adăugată rezultate ca
# urmare a ajustării taxei deductibile, cu semnul plus sau minus, după caz.” [Lot 19 defect 10, 03.10.2026]
RANDURI_ADITIVE = frozenset({"R31"})

from core.d300_randuri import RAND_FORMULAR, rand_formular   # noqa: F401 — [Retest 2 pct.2] sursa unică, modul neutru
from core import repo_d300 as _repo
_STATUS_FINAL = _nsf.clauza_sql("f")


def _esc(v):
    s = "" if v is None else str(v)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&apos;"))


def _int(x):
    # MASCA SCOASA 27.07.2026 (vezi core.common.numar_fiscal).
    from core.numere import numar_fiscal
    return int(numar_fiscal(x, "D300").quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _digits(x):
    return _NEDIGIT.sub("", x or "")


def _clean_bc(v):
    """Bancă/cont: ANAF interzice virgulă și #."""
    return ("" if v is None else str(v)).replace(",", " ").replace("#", " ").strip()


def tip_decont(prof):
    t = str(prof.get("tip_decont") or "").strip().lower()
    if t in ("l", "t", "s", "a"):
        return t.upper()
    if "trim" in t:
        return "T"
    if "sem" in t:
        return "S"
    if t.startswith("an"):
        return "A"
    return "L"


def nr_evidenta(an, luna, tip):
    """C(23) cu cifră de control. Poz.1-2=10, 3-5=cod tip, 6-7=01,
    8-11=LLAA, 12-17=ZZLLAA scadență, 18-21=0000, 22-23=sumă control."""
    cod = _TIP_COD.get(tip, "301")
    ll = "%02d" % luna
    aa = "%02d" % (an % 100)
    dm, dy = luna + 1, an
    if dm > 12:
        dm, dy = 1, dy + 1
    scad = "25" + "%02d" % dm + "%02d" % (dy % 100)
    s = "10" + cod + "01" + ll + aa + scad + "0000"
    return s + "%02d" % (sum(int(c) for c in s) % 100)


@dataclass
class Rezultat:
    an: int
    luna: int
    prof: dict
    R: dict = field(default_factory=dict)          # {"R9_1": int, "R9_2": int, ...}
    tva_de_plata: int = 0
    tva_de_recuperat: int = 0
    total_plata_a: int = 0
    # CANAL SEPARAT note_rezultat vs avertismente.
    # CONSTATARE = fapt NEUTRU despre rezultatul produs, fara nimic de facut de contabil
    #   (ex. "Rezultat TVA X lei.", decont nul asumat, operatiuni derivate automat net-zero).
    # AVERTISMENT = ceva ce contabilul TREBUIE sa verifice/corecteze (sub-declarare, clasificare
    #   manuala R14/R15, cota in afara 21/11/9 lipsa, reclasificare T/R neacoperita etc.).
    avertismente: list = field(default_factory=list)
    note_rezultat: list = field(default_factory=list)   # fapte neutre despre rezultat (fara actiune)
    nula_asumata: bool = False   # [B1 zero_base] decont nul ASUMAT explicit (nicio valoare declarata)
    z_fara_cote: list = field(default_factory=list)   # [lot 19 pct.4b] rapoarte Z validate fără defalcare -> refuz
    # [lotul 10, 428] secțiunea „Informații privind TVA neexigibilă sau nedeductibilă” (rd.A/A1/B/B1): {valoare_a: int, ...}, numai nenule
    neexigibil: dict = field(default_factory=dict)
    # [lotul 11, C76] componenta AUTOMATĂ a rd.34 (R31_2) din notele de ajustare a taxei (lipsa neimputabilă: 635 = 4427), în lei întregi,
    # și notele care o compun — reconcilierea (calea a doua) o confruntă cu propriul ei recalcul din carte
    ajustari_taxa: dict = field(default_factory=dict)
    note_ajustare: list = field(default_factory=list)
    # [17.5-Q7, FISC.2 / F031] facturile cu partener străin și cotă internă pozitivă, scoase din rd.9: [{id, eticheta, tara, baza, tva}], în
    # ordinea facturilor; avertismentul le numește, iar refuzul depunerii (`coada_api.cu_facturi_excluse`) le cere corectate înaintea depunerii
    excluse_strain: list = field(default_factory=list)
    motiv_cota_331_lipsa: str = ""


# ══════════════════════════════════════════════════════════════════ NOTELE CU TVA CARE NU VIN DIN FACTURI [lotul 11, C76]
# „Lipsa de la inventar trebuie să ajungă în D300” (comanda Costin 11.1 pct.3). Decontul se construia numai din facturi, decontări, rapoarte
# Z și chitanțe; o notă cu TVA din altă sursă (ajustarea lipsei neimputabile 635 = 4427, scrisă de inventar) intra în registru, iar decontul
# ieșea identic cu cel de dinainte de ea. Temeiul rândului:
#   * HG 1/2016 titlul VII pct.78 alin.(1): „Ajustarea reprezintă [...] anularea totală sau parțială a deducerii exercitate inițial în
#     situația în care persoana impozabilă pierde potrivit legii dreptul de deducere, denumită în continuare ajustare negativă. Ajustarea
#     se evidențiază în decontul de taxă aferent perioadei fiscale în care a intervenit evenimentul care a generat ajustarea.”
#   * HG 1/2016 titlul VII pct.78 alin.(6) lit.a): „persoana impozabilă realizează o ajustare pozitivă sau, după caz, trebuie să efectueze
#     o ajustare negativă a taxei deductibile în situații precum: a) bunuri lipsă în gestiune din alte cauze decât cele prevăzute la
#     art. 304 alin. (2) din Codul fiscal”.
#   * OPANAF 174/2026 (instrucțiunile D300), rândul 34 (XML R31): „se înscriu [...] diferenţele de taxă pe valoarea adăugată rezultate ca
#     urmare a ajustării taxei deductibile, cu semnul plus sau minus, după caz.” (anaf_surse/opanaf_174_2026_d300.txt)
# Deci 635 = 4427 / 635 = 4426 (TVA-ul dedus, anulat pe cheltuială) intră în rd.34 cu MINUS; o stornare (sumă negativă) îl întoarce.
#: (debit, credit) -> (rândul XML, semnul) pentru ajustările taxei deductibile scrise ca note
AJUSTARI_TAXA = {("635", "4427"): ("R31", -1), ("635", "4426"): ("R31", -1)}
#: închiderea TVA a perioadei (`motor.regularizare_tva`; OMFP 1802/2014, conturile 4423 / 4424): 4427 = 4426, 4427 = 4423, 4424 = 4426 —
#: rezultatul operațiunilor, nu o operațiune de declarat. NU și 4426 = 4427 (autolichidarea la taxarea inversă e o operațiune)
_INCHIDERE = {("4427", "4426"), ("4427", "4423"), ("4424", "4426")}


def _radacina(cont):
    return str(cont or "").split(".")[0].strip()


def clasifica_nota_tva(r):
    """PURĂ. Ce face D300 cu o linie de TVA dintr-o notă VALIDATĂ fără factură (`repo_d300.select_note_tva_fara_factura`):
    ("rand", rândul, semnul) — intră în decont (ajustările de taxă, `AJUSTARI_TAXA`);
    ("acoperit", motiv) — e declarată din altă sursă sau nu e operațiune (motivul o spune);
    ("nedeclarat", None) — nicio cale a decontului n-o duce în D300: se NUMEȘTE în avertismente, nu se pierde tăcut."""
    d, c = _radacina(r.get("debit")), _radacina(r.get("credit"))
    if (d, c) in AJUSTARI_TAXA:
        rand, semn = AJUSTARI_TAXA[(d, c)]
        return ("rand", rand, semn)
    if (d, c) in _INCHIDERE:
        return ("acoperit", "închiderea TVA a perioadei (4427 = 4426 / 4423, 4424 = 4426)")
    if "371" in (d, c) and "4428" in (d, c):
        return ("acoperit", "TVA cuprinsă în prețul de vânzare cu amănuntul al mărfii (371 / 4428), nu operațiune a perioadei")
    from core.raport_z import SURSE as _SURSE_Z
    if (r.get("sursa") or "") in _SURSE_Z:
        return ("acoperit", "raportul Z, declarat din defalcarea lui pe cote")
    if r.get("din_chitanta"):
        return ("acoperit", "chitanța de vânzare fără factură, declarată din chitanțe")
    if (r.get("sursa") or "") == "migrare":
        return ("acoperit", "sold inițial preluat la migrare, nu operațiune a perioadei")
    if (r.get("sursa") or "") == "stocuri" and d in ("4426", "4428") and c in ("401", "404", "408", "4428"):
        return ("acoperit", "TVA-ul NIR-ului, declarat din factura furnizorului")
    return ("nedeclarat", None)


def _segmente(f):
    """[(cota_int|None, baza_Decimal_LEI, destinatie, categorie_tva), ...] dintr-o factură.

    [A1, 17.09.2026] Baza e ÎN LEI: `cantitate × preț × curs` (RON→1). Cursul vine din SURSA UNICĂ
    `core.sume_lei.curs_factura`. O factură în valută FĂRĂ curs nu se poate exprima în lei — atunci
    `curs_factura` ridică `LipsaCurs`, iar `calcul_d300` o EXCLUDE și o semnalează (nu se ghicește 1)."""
    from core import sume_lei as _sl
    curs = _sl.curs_factura(f)
    linii = f.get("linii") or []
    if linii:
        out = []
        for lin in linii:
            cant, pret, cota = lin[0], lin[1], lin[2]
            # [A12 art.300] destinatia TVA a liniei (taxabil/scutit/mixt); tuplu vechi fara ea -> taxabil
            dest = lin[3] if len(lin) > 3 else "taxabil"
            cat = lin[4] if len(lin) > 4 else None   # [274b] categoria liniei cu 0% (tuplu vechi fără ea -> None)
            # [lotul 11, C82] valoarea netă a liniei de pe factură (BT-131, `factura_linii.valoare_neta`) când o are: prețul unitar la 2
            # zecimale × o cantitate neîntreagă nu o reface la ban
            vn = lin[5] if len(lin) > 5 else None
            baza = (Decimal(str(vn)) if vn is not None else Decimal(str(cant)) * Decimal(str(pret))) * curs
            ci = None if cota is None else int(round(float(cota)))  # ROTUNJIRE PE COTA (nu pe suma): cotele fiscale RO sunt intregi (21/11/9/5/0), bancar==aritmetic
            out.append((ci, baza, dest, cat))
        return out
    total_lei, tva_lei = _sl.antet_lei(f)
    baza = total_lei - tva_lei
    tva = tva_lei
    ci = int(round(float(tva) / float(baza) * 100)) if (baza and tva) else None  # ROTUNJIRE PE COTA (nu pe suma): cotele fiscale RO sunt intregi (21/11/9/5/0), bancar==aritmetic
    # factura fara linii (antet): destinatia nu e pe document -> taxabil (deducere integrala, comportament neschimbat)
    return [(ci, baza, "taxabil", None)]


def _cu_tva_facturii(segmente, tva_factura, f):
    """[lotul 11, C79] Segmentele unei facturi PRIMITE cu TVA-ul de pe factură: pe fiecare cotă, TVA-ul cotei de pe factura furnizorului
    în lei (`contare_facturi.tva_lei_facturii` — aceeași regulă ca nota: la valută, BT-111 împărțit pe cote, lotul 11, C81), împărțit pe
    segmentele cotei proporțional cu baza lor (destinația liniei — taxabil / mixt / scutit — rămâne pe segment). Temei: CF art.299
    alin.(1) lit.a — deducerea se face pe baza facturii emise conform art.319; CF art.319 alin.(20) lit.j — factura indică „suma taxei
    colectate, exprimate în lei, în funcție de cotele taxei”. Când cotele facturii nu sunt cele ale liniilor
    (`contare_facturi.cote_nepotrivite`), segmentele rămân pe recalcul — contarea o refuză oricum."""
    from core import contare_facturi as _cf
    lei = _cf.tva_lei_facturii(tva_factura, {Decimal(s[0]) for s in segmente if s[0] is not None}, f)
    if lei is None:
        return segmente
    pe_int = {int(c): t for c, t in lei.items()}   # cotele fiscale RO sunt întregi (21/11/9/5/0), ca `_segmente`
    baze = {}
    for s in segmente:
        baze[s[0]] = baze.get(s[0], Decimal(0)) + s[1]
    out = []
    for (ci, baza, tva, dest, cat) in segmente:
        if ci and ci in pe_int and baze[ci]:
            tva = pe_int[ci] * baza / baze[ci]
        out.append((ci, baza, tva, dest, cat))
    return out


def calcul_d300(prof, perioada, facturi, manual=None, reclasificari=None):
    """
    Calcul PUR al decontului după structura ANAF v12.
    manual: dict opțional {rând: valoare} pentru operațiuni speciale introduse
            de contabil (ex. {"R5_1": 1000, "R5_2": 210} pt achiziții intracom).
    reclasificari: SURSA UNICĂ partajată cu D390 (tabelul d390_reclasificare, scris prin panoul
            D390). Bun-vs-serviciu e proprietate a OPERAȚIUNII, nu a declarației: contabilul
            reclasifică O DATĂ, D300 și D390 CITESC amândouă. Cheie identică cu D390:
            (directie, tara, cod) derivate din PREFIXUL CUI via core.d390._clasifica_partener.
            Forme acceptate: {(an, luna, directie, tara, cod): tip} (per lună — necesar la
            trimestru, unde același partener poate fi reclasificat diferit în luni diferite) SAU
            {(directie, tara, cod): tip} (o singură lună). RECLASIFICĂ (mută), nu adaugă → fără
            dublă numărare. Emisă tip P -> rd.3 (R3_1 + R3_1_1) în loc de rd.1; primită tip S ->
            rd.7 colectat (R7_1/R7_2 + R7_1_1/R7_1_2) + oglindă rd.20 deductibil
            (R20_1/R20_2 + R20_1_1/R20_1_2), net zero, în loc de rd.5+rd.18. Vezi DECIZII 21.07 F125.
    """
    _f = lambda x: format(_int(x), ",").replace(",", ".")   # suma în lei întregi, cu punct la mii (mesajele și notele decontului)
    manual = manual or {}
    _bad = [k for k in manual if not str(k).startswith("R")]
    # FORMĂ — coloana inexistenta in structura ANAF (v. RANDURI_FARA_COL1/2): refuz vizibil, nu XML invalid
    _col = sorted(k for k in manual if manual[k] and (
        (k.endswith("_1") and k[:-2] in RANDURI_FARA_COL1) or (k.endswith("_2") and k[:-2] in RANDURI_FARA_COL2)))
    if _col:
        raise ValueError("D300: coloane care nu există în structura ANAF pentru rândurile lor: %s (col.1 = bază, "
                         "col.2 = TVA)." % _col)
    if _bad:
        raise ValueError("D300: chei 'manual' necunoscute (așteptate Rxx_y): %s" % sorted(_bad))
    an, luna = perioada.an, perioada.luna
    # [F125 reclasificare] Normalizez cheile in doua forme: per-luna {(an,luna): {(dir,tara,cod):tip}}
    # (trimestru) + flat {(dir,tara,cod):tip} (o luna). Import regula de tranzitie din D390 (SURSA
    # UNICA - NU o redefinesc): _reclasificare_tip valideaza tipul contra directiei (ca la scriere).
    from core.d390 import _reclasificare_tip as _recl_tip, _clasifica_partener as _clas_part
    _recl_by_luna = {}
    _recl_flat = {}
    for _k, _v in (reclasificari or {}).items():
        if len(_k) == 5:
            _a, _l, _d, _t, _c = _k
            _recl_by_luna.setdefault((_a, _l), {})[(_d, _t, _c)] = _v
        elif len(_k) == 3:
            _recl_flat[_k] = _v
        else:
            raise ValueError("D300: cheie 'reclasificări' invalidă %r - se așteaptă (an,luna,direcție,țară,cod) "
                             "sau (direcție,țară,cod)." % (_k,))

    def _recl_luna(an_f, luna_f):
        """Override-urile 3-tuple aplicabile unei facturi (luna ei de exigibilitate): flat +
        specificul lunii (specificul lunii are prioritate)."""
        m = dict(_recl_flat)
        m.update(_recl_by_luna.get((an_f, luna_f), {}))
        return m
    Z = lambda: [Decimal(0), Decimal(0)]
    # colectată pe cote (livrări taxabile)
    col = {21: Z(), 11: Z(), 9: Z()}
    # deductibilă pe cote (achiziții)
    ded = {21: Z(), 11: Z(), 9: Z()}
    # Linii cu cotă fără rând D300 auto. Separate: TAXABILE (cotă>0 => TVA dispare din decont,
    # SUB-DECLARARE) vs COTĂ-ZERO (scutit/export/neimpozabil, doar informativ). Cuantificate
    # (bază+TVA) si semnalate distinct jos - un contabil nu trebuie sa rateze o vanzare taxabila
    # scapata din decont (probat pe firma DELTA: livrare 19% cu TVA scapata tacit).
    drop_l_tax_b = drop_l_tax_t = Decimal(0); drop_l_tax_n = 0
    drop_a_tax_b = drop_a_tax_t = Decimal(0); drop_a_tax_n = 0
    # [A12 art.300] achizitii SCUTITE (destinatie exclusiv fara drept, alin.4) excluse din deducere;
    # TVA deductibila a achizitiilor MIXTE (alin.5) = singura baza pe care se aplica pro-rata (R31).
    drop_a_scutit_b = drop_a_scutit_t = Decimal(0); drop_a_scutit_n = 0
    ded_mixt_t = Decimal(0)
    ded_nedeductibil_298 = Decimal(0)   # [17.5-K1, AC504] partea nedeductibilă (50%) a TVA-ului liniilor «Deducere 50% – vehicul», art. 298
    # [Task1 10.08.2026 - cota ZERO, NU se arunca tacit]
    # Livrari 0%: natura scutirii (R14 scutit CU drept/export art.294 vs R15 scutit FARA drept) NU e
    #   capturata in factura -> per-linie avertisment (NU se inventeaza clasificarea; camp lipsa raportat).
    # Achizitii 0% CURATE (fara TVA orfan forfetar, fara categorie_331): scutite/neimpozabile -> DERIVATE
    #   la R26_1 (rd.26, informativ, fara TVA) - apar in decont, nu dispar tacit.
    # Achizitii 0% cu categorie_331 (art.331 taxare inversa cu rata pierduta): avertisment dedicat.
    zero_livr = []      # [Decimal] baze livrari 0% FĂRĂ categorie (facturi de dinainte de 274b; nu se clasifica auto)
    # [274b] livrări 0% pe categoria liniei: rândul din decont (core/categorii_tva.CATEGORII[...]["rand_d300"])
    from core import categorii_tva as _ctv
    _CAT_RAND = {k: v["rand_d300"] for k, v in _ctv.CATEGORII.items() if v["rand_d300"]}
    zero_pe_rand = {r: Decimal(0) for r in set(_CAT_RAND.values())}
    zero_fara_rand = Decimal(0)
    zero_achiz = []     # [Decimal] baze achizitii 0% scutite/neimpozabile -> R26_1
    achiz_331_0 = []    # [Decimal] baze achizitii 0% cu categorie art.331 (rata pierduta)

    # TVA la incasare (art.282 alin.3 CF, OUG 8/2026): pe facturile in sistem (regimul FACTURII la data ei, `tva_incasare.regim`),
    # exigibilitatea intervine la INCASARE (colectata) / PLATA (deductibila), proportional cu suma decontata (art.282 alin.8: suta
    # marita - fiecare decontare include TVA). Intrarile cu `decontari` vin din `_pull_la_incasare`; celelalte, pe emitere.
    # [lotul 10, 428] `tvai` = firma a aplicat sistemul in perioada (pro-rata, mai jos) — nu mai ruteaza facturile.
    tvai = bool(prof.get("tva_la_incasare"))
    # [B1 D300] IC/export via tert_tara (nu doar cota). Refoloseste TARI_UE din core/d390.
    from core.d390 import TARI_UE as _TARI_UE
    from datetime import date as _date_ic
    _cota_std_ic_dec, _ = c.cota("tva_standard", _date_ic(an, luna, 1))
    cota_std_ic = int(round(float(_cota_std_ic_dec) * 100))  # ROTUNJIRE PE COTA (procent intreg RO 21/11/9/5/0, nu pe suma): autolichidarea IC se face la cota interna standard
    ic_livr_bunuri = Decimal(0)          # rd.1 (R1): livrari IC de bunuri catre UE (0%, art.294 alin.2)
    export_livr = Decimal(0)             # rd.14 (R14): export catre non-UE (scutit cu drept de deducere)
    ic_ach_b = Decimal(0); ic_ach_t = Decimal(0); ic_ach_n = 0   # rd.5 colectat + rd.18 deductibil (taxare inversa IC, net zero)
    # [F125 reclasificare bun->serviciu, sursa unica D390] Servicii IC (reclasificate P/S in D390):
    #   emisa tip P -> rd.3 (R3_1 baza col.1, fara TVA) + sub-rand rd.3.1 (R3_1_1 "din care servicii IC").
    #   primita tip S -> rd.7 colectat (R7_1/R7_2 + R7_1_1/R7_1_2) + OGLINDA rd.20 deductibil
    #       (R20_1/R20_2 + R20_1_1/R20_1_2), autolichidare la cota interna, net zero (DUK V_13-V_16: R20=R7).
    ic_prest_serv = Decimal(0)                                    # rd.3 (R3_1) + rd.3.1: prestari servicii IC catre UE (emisa, tip P), 0%
    # [C43, 17.10.2026] serviciile catre clienti din AFARA UE (locul prestarii in afara RO) merg numai la rd.3: rd.3.1 e „prestate catre
    # persoane impozabile nestabilite in Romania, dar stabilite in Uniunea Europeana” (OPANAF 174/2026, instructiunile rd.3.1). Inainte
    # intrau si ele in rd.3.1 (R3_1_1 = toata baza rd.3).
    prest_serv_non_ue = Decimal(0)
    ic_serv_b = Decimal(0); ic_serv_t = Decimal(0); ic_serv_n = 0 # rd.7 colectat + rd.20 deductibil (achizitii servicii IC, tip S, net zero)
    tr_reclas = []                       # [(directie, tip)] operatiuni reclasificate T/R in D390 (triangulatie/regim) - NEACOPERIT D300, semnalat
    foreign_pos = []                     # [(tara, baza, tva)] factura straina cu cota interna pozitiva (probabil eroare) -> avertisment, nu R9
    axa_nedeclarata = []                 # [R186] facturi IC fara axa pe document -> cad pe implicit, SEMNALAT
    livrare_ti_base = Decimal(0)   # rd.13: baza livrarilor cu taxare inversa (furnizor art.331), fara TVA
    # [Task2 10.08.2026] beneficiar taxare inversa PRIMITA (art.331, masuri de simplificare): anterior
    # se arunca tacit (`continue`). Acum se DERIVA rd.12 colectat + rd.25 deductibil (net zero).
    ti_ben_baza = Decimal(0); ti_ben_tva = Decimal(0); ti_ben_n = 0
    # [C-4 T2] TVA din ANTETUL facturilor primite neacoperit de randurile pe cota (ex: compensatia
    # forfetara agricultor art.315^1 al.17). NU se auto-deduce (nu se forteaza - lipsa flag Registrul
    # agricultorilor), dar NU se pierde tacit -> se masoara si se semnaleaza cantitativ (avertisment jos).
    orphan_ded = Decimal(0)
    fara_curs = []                       # [A1] facturi in valuta fara curs -> EXCLUSE din decont, SEMNALAT (nu se ghiceste 1)
    from core import sume_lei as _sl
    z_fara_cote = []                     # [lot 19 pct.4b] rapoarte Z validate fără defalcare pe cote -> genereaza REFUZĂ
    aj_taxa, aj_note, note_nedecl = {}, [], []   # [lotul 11, C76] ajustările de taxă din note (rd.34) și notele cu TVA nedeclarate
    for f in facturi:
        if f.get("ajustare_taxa"):
            # [lotul 11, C76] HG 1/2016 titlul VII pct.78 alin.(1): „Ajustarea se evidențiază în decontul de taxă aferent perioadei fiscale
            # în care a intervenit evenimentul”; rândul ei: OPANAF 174/2026 rd.34 (antetul secțiunii „NOTELE CU TVA CARE NU VIN DIN FACTURI”)
            aj_taxa[f["rand"]] = aj_taxa.get(f["rand"], Decimal(0)) + Decimal(str(f["tva"]))
            aj_note.append(f)
            continue
        if f.get("nota_tva_nedeclarata"):
            note_nedecl.append(f)
            continue
        if f.get("raport_z"):
            # [lot 19 pct.4b] livrare cu bon fiscal (raport Z), pe cotă: aceleași rânduri ca livrarea facturată.
            if f.get("fara_cote"):
                z_fara_cote.append(f.get("numar"))
                continue
            _cz = Decimal(str(f["cota"]))
            ci = int(_cz) if _cz == _cz.to_integral_value() else None
            baza, tva = Decimal(str(f["baza"])), Decimal(str(f["tva"]))
            if ci in col:
                col[ci][0] += baza; col[ci][1] += tva
            elif ci == 0:
                zero_livr.append(baza)
            else:   # cotă taxabilă fără rând colectat auto: semnalată ca la facturi, nu pierdută tăcut
                drop_l_tax_b += baza; drop_l_tax_t += tva; drop_l_tax_n += 1
            continue
        # [A1, 17.09.2026] O factura in valuta fara `curs_bnr` nu se poate exprima in lei. Nu intra
        # tacit ca lei (asta e chiar greseala A1) si nici nu opreste tot decontul: se EXCLUDE si se
        # semnaleaza. Facturile RON / cu curs trec neatinse (curs_factura -> 1 / cursul lor).
        try:
            _sl.curs_factura(f)
        except _sl.LipsaCurs as _e:
            fara_curs.append(f.get("eticheta") or _e.eticheta or "o factură fără număr")   # [258] cum o vede omul, nu prin id
            continue
        emisa = (f.get("directie") == "emisa")
        ti = bool(f.get("taxare_inversa"))
        cat331 = f.get("categorie_331")   # [Task1] natura art.331 (taxare inversa) pt achizitii 0%
        f_zero_b = Decimal(0)             # [Task1] baza cotelor 0% pe ACEASTA factura primita
        # [B1] tara partenerului (INGHETATA pe factura): partener non-RO -> ruta IC/export, nu cota interna.
        tara = (f.get("tert_tara") or "RO").upper()
        strain = (tara != "RO")
        ue = (tara in _TARI_UE)
        # [F125 reclasificare bun->serviciu] Tipul operatiunii IC (default bunuri L/A) sau overridat prin
        # SURSA UNICA D390 (d390_reclasificare). CHEIE IDENTICA cu D390: (directie, tara, cod) derivate din
        # PREFIXUL CUI via core.d390._clasifica_partener (NU din tert_tara - ca lookup-ul sa coincida cu ce
        # a scris panoul D390). Doar partenerii clasificati "ic" au override; fara CUI IC valid ramane bunuri.
        directie = "emisa" if emisa else "primita"
        tip_def_ic = "L" if emisa else "A"
        # [R186, decizia lui Costin 16.09.2026] AXA DE PE DOCUMENT E SURSA, iar reclasificarea nu mai
        # e. Motivul lui: *cheia reclasificarii e (directie, tara, cod) — partener-luna —, deci nu
        # poate desparti doua operatiuni din aceeasi luna catre acelasi furnizor: una de bunuri si una
        # de servicii ar primi acelasi tip.* Axa se inregistreaza la introducere si nu se mai schimba.
        # Cele trei stari ale coloanei sunt tratate ca trei, nu ca doua: pe `NULL` (factura ISTORICA,
        # de dinainte de coloana) se pastreaza comportamentul de pana acum — implicit + reclasificare —
        # SI se semnaleaza, ca absenta sa se vada in loc sa treaca drept „bunuri".
        _axa = (f.get("axa_ic") or "").strip().lower() or None
        if _axa == "servicii":
            tip_ic = "P" if emisa else "S"
        elif _axa == "bunuri":
            tip_ic = "L" if emisa else "A"
        else:
            _cat_p, _ptara, _pcod, _motiv_p = _clas_part(f.get("cui"))
            if _cat_p == "ic":
                _an_f = f.get("an_exig", an); _luna_f = f.get("luna_exig", luna)
                tip_ic = _recl_tip(directie, _ptara, _pcod, _recl_luna(_an_f, _luna_f), tip_def_ic)
            else:
                tip_ic = tip_def_ic
            if strain and ue:
                axa_nedeclarata.append((f.get("id"), directie, tara))
        if "decontari" in f and not ti:
            # [lotul 10, 428] decontarile facturilor in sistem (`_pull_la_incasare`). Taxarea inversa nu ajunge aici (art.282 alin.6 CF:
            # exigibila la faptul generator), iar liniile cu 0% ale unei facturi in sistem s-au declarat la emitere (alin.6 lit.b) —
            # partea decontata care le revine nu mai poarta nimic aici.
            segmente = []
            for d in (f.get("decontari") or []):
                cd = d.get("cota")
                ci = None if cd is None else int(round(float(cd)))  # ROTUNJIRE PE COTA (nu pe suma): cotele fiscale RO sunt intregi (21/11/9/5/0), bancar==aritmetic
                gross = Decimal(str(d.get("suma") or 0))
                if gross == 0 or not ci:   # [A2] o decontare negativa (stornarea incasarii) reduce; zero exact / cota 0 nu poarta TVA
                    continue
                # CF art.282 alin.(8): suta marita (`tva_incasare.tva_din_incasare`, aceeasi formula ca nota); pe negativ (incasarea
                # stornata) aceeasi suma, cu semn
                from core import tva_incasare as _tvi
                tva = _tvi.tva_din_incasare(abs(gross), ci) * (1 if gross > 0 else -1)
                # [A12] decontarile (tva la incasare) NU poarta destinatia liniei (agregate pe cota) ->
                # dest=None; pro-rata pe mixt nu se poate izola in acest regim (limita declarata, vezi R31).
                segmente.append((ci, gross - tva, tva, None, None))   # (cota, baza exigibila, tva exigibil, destinatie, categorie)
        else:
            segmente = [(ci, baza, (baza * Decimal(ci) / Decimal(100) if ci else Decimal(0)), dest, cat)
                        for (ci, baza, dest, cat) in _segmente(f)]
            if f.get("tva_factura") and not emisa and not ti:
                # [lotul 11, C79] deductibilul e TVA-ul de pe factura furnizorului (CF art.299 alin.(1) lit.a; art.319 alin.(20) lit.j),
                # nu recalculul din baze — același ca pe nota facturii (`contare_facturi.tva_facturii_pe_cote`)
                segmente = _cu_tva_facturii(segmente, f["tva_factura"], f)
            _fr = f.get("fractie_exigibila")
            if _fr is not None:
                # [lotul 10, 428] stornarea unei facturi in sistem: CF art.282 alin.(10) lit.a) pct.2 — partea care anuleaza TVA neexigibil
                # nu intra in decont; numai „pentru diferenta exigibilitatea taxei intervine la data anularii operatiunii”
                segmente = [(ci, baza * _fr, tva * _fr, dest, cat) if ci else (ci, baza, tva, dest, cat)
                            for (ci, baza, tva, dest, cat) in segmente]
        # [274b] o factură emisă cu categorie pe linii (de la 274b încoace) se rutează LINIE CU LINIE: pe ea, taxarea inversă e numai pe
        # liniile „taxare_inversa”, iar celelalte (cota pozitivă, alte categorii) merg pe rândul lor. O factură de dinainte (nicio linie
        # cu categorie) rămâne cum era: taxarea inversă de pe antet acoperă toate liniile ei (rd.13).
        pe_categorie = emisa and any(s[4] for s in segmente)
        for (ci, baza, tva, dest, cat) in segmente:
            if ti and not (pe_categorie and cat != "taxare_inversa"):
                # [decizie Costin 06.08.2026 + Task2 10.08.2026] Taxare inversa art.331 (masuri de
                # simplificare): FURNIZORUL (emisa) raporteaza livrarea in rd.13 (baza, FARA TVA).
                # BENEFICIARUL (primita) declara rd.12 colectat + rd.25 deductibil (net zero) - ACUM
                # DERIVAT automat (inainte disparea tacit prin `continue`; cerinta Costin: fara drop tacit).
                if emisa:
                    livrare_ti_base += baza
                else:
                    ti_ben_baza += baza; ti_ben_tva += tva; ti_ben_n += 1
                continue
            if strain:
                # [B1] partener non-RO: rutare pe TARA, nu pe cota interna.
                if ci:   # cota interna POZITIVA pe factura straina = probabil eroare -> NU tacit in R9
                    foreign_pos.append((tara, baza, tva, f.get("eticheta"), f.get("id"))); continue
                if emisa:
                    if ue:
                        # [F125] tip din SURSA UNICA D390: L=bunuri->rd.1; P=servicii->rd.3; T/R=triangulatie
                        # /regim (NU axa bun-serviciu) -> ramane bunuri (rd.1) DAR se semnaleaza (limita declarata).
                        if tip_ic == "P":
                            ic_prest_serv += baza    # rd.3 prestari servicii IC (0%)
                        else:
                            ic_livr_bunuri += baza   # rd.1 livrare IC bunuri (0%) [L, sau T/R nemapate]
                            if tip_ic in ("T", "R"):
                                tr_reclas.append((directie, tip_ic))
                    else:
                        # [A5, 17.09.2026] non-UE: SERVICIILE prestate au locul in afara RO -> rd.3
                        # (prestari cu locul in afara RO, UE SAU non-UE — structD300 rd.3), NU rd.14.
                        # rd.14 e EXPORT de BUNURI (scutit cu drept). Pana azi orice emisa non-UE cadea
                        # la rd.14, indiferent de axa. Serviciile cer axa='servicii' pe document.
                        if tip_ic == "P":
                            prest_serv_non_ue += baza    # rd.3 (numai) prestari servicii cu locul in afara RO, client din afara UE
                        else:
                            export_livr += baza          # rd.14 export bunuri (scutit cu drept)
                else:
                    if ue:
                        # [F125] tip din SURSA UNICA D390: A=bunuri->rd.5+rd.18; S=servicii->rd.7+rd.20 (oglinda).
                        if tip_ic == "S":
                            ic_serv_b += baza                                      # rd.7 baza (taxare inversa servicii IC)
                            ic_serv_t += baza * Decimal(cota_std_ic) / Decimal(100)  # autolichidare la cota interna
                            ic_serv_n += 1
                        else:
                            ic_ach_b += baza             # rd.5 baza (taxare inversa IC bunuri)
                            ic_ach_t += baza * Decimal(cota_std_ic) / Decimal(100)  # autolichidare la cota interna
                            ic_ach_n += 1
                    else:
                        # [A5, 17.09.2026] non-UE: SERVICIILE primite pentru care beneficiarul RO e
                        # obligat la plata se autolichideaza -> rd.7 colectat + rd.20 deductibil (oglinda,
                        # net zero la deducere integrala), ca la serviciile IC. Pana azi orice primita
                        # non-UE 0% cadea la rd.26 (neimpozabil), iar TVA-ul autolichidat disparea.
                        # BUNURILE importate non-UE au TVA in vama (rd.21, TVA achitat la import) — NU e
                        # modelat aici; raman pe rd.26 si se semnaleaza ca axa nedeclarata mai sus.
                        if tip_ic == "S":
                            ic_serv_b += baza                                      # rd.7 baza (autolichidare servicii non-UE)
                            ic_serv_t += baza * Decimal(cota_std_ic) / Decimal(100)  # autolichidare la cota interna
                            ic_serv_n += 1
                        else:
                            f_zero_b += baza             # import non-UE 0% bunuri -> ruta scutite/neimpozabile (rd.26; vama rd.21 nemodelat)
                continue
            if emisa:
                if ci in col:
                    col[ci][0] += baza; col[ci][1] += tva
                elif ci:   # cotă taxabilă fără rând colectat auto (ex. 19/5%): TVA ar dispărea
                    drop_l_tax_b += baza; drop_l_tax_t += tva; drop_l_tax_n += 1
                elif cat in _CAT_RAND:
                    # [274b, decizia Costin 16.10.2026] categoria liniei decide rândul (core/categorii_tva, OPANAF 174/2026 D300)
                    zero_pe_rand[_CAT_RAND[cat]] += baza
                elif cat in ("in_afara_sferei", "neplatitor"):
                    zero_fara_rand += baza   # în afara sferei / bazei TVA: fără rând în decont (spus jos, ca fapt)
                else:      # cotă 0% fără categorie (factură de dinainte de 274b): clasificare manuala R14/R15
                    zero_livr.append(baza)
            else:
                if dest == "scutit":
                    # [A12 art.300 alin.4] achizitie destinata EXCLUSIV operatiunilor fara drept de
                    # deducere -> NU se deduce. Semnalat (jos), nu se pierde tacit din decont.
                    drop_a_scutit_b += baza; drop_a_scutit_t += tva; drop_a_scutit_n += 1
                elif ci in ded:
                    ded[ci][0] += baza; ded[ci][1] += tva
                    if dest == "mixt":
                        ded_mixt_t += tva   # [A12 art.300 alin.5] baza pro-rata = DOAR achizitiile mixte
                    elif dest == "vehicul_50":
                        from core import deducere_vehicul as _dv
                        ded_nedeductibil_298 += _dv.nedeductibil(tva)   # achiziția rămâne pe rândul ei; scade numai taxa dedusă (rd. 31)
                elif ci:   # cotă taxabilă fără rând deductibil auto (ex. 19/5%)
                    drop_a_tax_b += baza; drop_a_tax_t += tva; drop_a_tax_n += 1
                else:      # cotă 0% achizitie: se clasifica per-factura mai jos (R26 vs art.331 vs forfait)
                    f_zero_b += baza
        # [C-4 T2] TVA orfan: antetul facturii primite depaseste TVA-ul rezultat din cote (compensatie
        # forfetara agricultor art.315^1 al.17). Se masoara aici, se semnaleaza jos; nu se deduce tacit.
        if not emisa and not ti and "decontari" not in f and not f.get("cote_pozitive_la_incasare"):
            _antet = Decimal(str(f.get("tva") or 0))
            _linii_tva = sum((s[2] for s in segmente), Decimal(0))
            _orfan = _antet - _linii_tva
            if _orfan >= 1:
                orphan_ded += _orfan
            # [Task1] rutarea achizitiilor 0% de pe ACEASTA factura:
            if f_zero_b > 0:
                if cat331:
                    achiz_331_0.append(f_zero_b)       # art.331 taxare inversa, rata pierduta -> avertisment
                elif _orfan >= 1:
                    pass                                # forfait agricol (TVA orfan): semnalat de avert orfan, NU e scutit -> NU R26
                else:
                    zero_achiz.append(f_zero_b)         # scutit/neimpozabil curat -> R26_1

    R = {}
    def setr(name, val):
        v = _int(val)
        if v:
            R[name] = v

    # --- COLECTATĂ: livrări 21/11/9 ---
    setr("R9_1", col[21][0]);  setr("R9_2", col[21][1])     # 21%
    setr("R10_1", col[11][0]); setr("R10_2", col[11][1])    # 11%
    setr("R11_1", col[9][0]);  setr("R11_2", col[9][1])     # 9% tranzitoriu

    # rânduri manuale (intracomunitar, taxare inversă, regularizări, scutiri colectate)
    # [GARD CLASA] _aplicate = cheile manual chiar aplicate. Orice cheie manual care nu ajunge in _aplicate
    # produce eroare vizibila la final (vezi mai jos) - un rand introdus de contabil NU dispare tacit din
    # decont. Asta face allow-list-urile incomplete SA STRIGE, nu sa inghita (bug R12/R29/R30/R35/R36/R38/R39/R43/R44).
    _aplicate = set()
    for k, v in manual.items():
        if k.startswith(("R1_", "R2_", "R3_", "R4_", "R5_", "R6_", "R7_", "R8_",
                         "R12_",  # taxare inversa colectata (rd.12, auto-taxare beneficiar art.331) - se declara manual
                         "R13_", "R14_", "R15_", "R16_", "R64_", "R65_")):
            setr(k, v); _aplicate.add(k)

    # rd.13 = livrari cu taxare inversa (furnizor art.331): baza AUTO-derivata din facturi emise cu
    # taxare_inversa, FARA TVA (intra in R17_1 baza, nu in R17_2). [decizie Costin 06.08.2026]
    # Anti-dubla-numarare: daca vine SI manual R13_1 -> EROARE (nu insumare tacita).
    # [274b] liniile interne cu 0% clasificate pe categorie (taxare inversă -> rd.13; scutit cu drept / export -> rd.14; scutit fără
    # drept -> rd.15; livrare intracomunitară -> rd.1) se adună pe rândurile lor, cu aceleași gărzi anti-dublă-numărare
    livrare_ti_base += zero_pe_rand.get("R13", Decimal(0))
    ic_livr_bunuri += zero_pe_rand.get("R1", Decimal(0))
    _r13 = _int(livrare_ti_base)
    if _r13:
        if "R13_1" in manual:
            raise ValueError(
                "D300 rd.13 (livrări cu taxare inversă): calculat automat din facturile emise cu taxare "
                "inversă (%s lei) și introdus și manual pe rândul 13 - dublă numărare. Păstrează o singură "
                "sursă: șterge valoarea manuală de pe rândul 13 sau scoate taxarea inversă de pe facturi." % _f(_r13))
        R["R13_1"] = _r13

    # [Task2 10.08.2026] rd.12 colectat + rd.25 deductibil = beneficiar taxare inversa primita (art.331,
    # masuri de simplificare), DERIVAT din facturi primite cu flag taxare_inversa. Confruntat cu sursa
    # ANAF (anaf_surse/d300_struct_anaf.txt): rd.12 (R12_1/R12_2) "Achizitii de bunuri si servicii supuse
    # masurilor de simplificare pentru care beneficiarul este obligat la plata TVA (taxare inversa)" =
    # COLECTAT; rd.25 (R25_1/R25_2) acelasi text = DEDUCTIBIL. Net zero: R12_2 intra in R17_2 (colectata),
    # R25_2 in R27_2 (deductibila) -> se anuleaza pe rezultat. DUK-validat (net zero acceptat). rd.7 NU se
    # foloseste: DUK impune V13/V14 R20_x = R7_x (alta familie, achizitii altele decat masuri de simplificare).
    # Anti-dubla-numarare: daca vin SI manual (R12/R25) -> EROARE (o singura sursa), ca la rd.13.
    _tib = _int(ti_ben_baza); _tit = _int(ti_ben_tva)
    if _tib or _tit:
        _dbl = sorted(k for k in ("R12_1", "R12_2", "R25_1", "R25_2") if k in manual)
        if _dbl:
            raise ValueError(
                "D300 taxare inversă primită (rd.12/rd.26): calculată automat din facturile primite cu taxare "
                "inversă (baza %s lei, TVA %s lei) și introdusă și manual (%s) - dublă numărare. Păstrează o "
                "singură sursă: șterge valorile manuale sau scoate taxarea inversă de pe facturi."
                % (_f(_tib), _f(_tit), ", ".join(map(rand_formular, _dbl))))
        R["R12_1"] = _tib; R["R12_2"] = _tit   # colectat (rd.12)
        R["R25_1"] = _tib; R["R25_2"] = _tit   # deductibil (rd.25)

    # [B1 D300] IC/export derivate din tert_tara. Livrari IC bunuri -> rd.1 (0%); export non-UE -> rd.14;
    # achizitii IC bunuri -> rd.5 colectat + rd.18 deductibil (taxare inversa, net zero: R18=R5, DUK V_7/V_8).
    # Anti-dubla-numarare: derivat AUTOMAT + introdus manual pe acelasi rand -> EROARE (o singura sursa), ca la rd.13.
    _r1 = _int(ic_livr_bunuri)
    if _r1:
        if "R1_1" in manual:
            raise ValueError(
                "D300 rd.1 (livrări intracomunitare de bunuri): calculat automat din facturile emise către "
                "clienți din UE (%s lei) și introdus și manual pe rândul 1 - dublă numărare. Păstrează o singură sursă." % _f(_r1))
        R["R1_1"] = _r1
    _r14 = _int(export_livr + zero_pe_rand.get("R14", Decimal(0)))
    if _r14:
        if "R14_1" in manual:
            raise ValueError(
                "D300 rd.14 (export și livrări scutite cu drept de deducere): calculat automat din facturile "
                "emise (export către clienți din afara UE și linii „scutit cu drept de deducere”, %s lei) și introdus și manual pe "
                "rândul 14 - dublă numărare." % _f(_r14))
        R["R14_1"] = _r14
    # [274b] rd.15 = livrări scutite fără drept de deducere (art.292), din liniile cu categoria lor (OPANAF 174/2026 D300 rd.15)
    _r15 = _int(zero_pe_rand.get("R15", Decimal(0)))
    if _r15:
        if "R15_1" in manual:
            raise ValueError(
                "D300 rd.15 (livrări scutite fără drept de deducere): calculat automat din liniile facturilor emise cu categoria „scutit "
                "fără drept de deducere” (%s lei) și introdus și manual pe rândul 15 - dublă numărare." % _f(_r15))
        R["R15_1"] = _r15
    _r5b = _int(ic_ach_b); _r5t = _int(ic_ach_t)
    if _r5b or _r5t:
        _dbl_ic = sorted(k for k in ("R5_1", "R5_2", "R18_1", "R18_2") if k in manual)
        if _dbl_ic:
            raise ValueError(
                "D300 achiziții intracomunitare de bunuri (rd.5 colectat și rd.20 deductibil, taxare inversă): "
                "calculate automat din facturile primite din UE (baza %s lei, TVA %s lei) și introduse și "
                "manual (%s) - dublă numărare. Păstrează o singură sursă." % (_f(_r5b), _f(_r5t), ", ".join(map(rand_formular, _dbl_ic))))
        R["R5_1"] = _r5b; R["R5_2"] = _r5t     # colectat (rd.5)
        R["R18_1"] = _r5b; R["R18_2"] = _r5t   # deductibil (rd.18) - oglinda rd.5, net zero (DUK V_7/V_8)

    # [F125 reclasificare bun->serviciu, SURSA UNICA D390] Servicii IC reclasificate (MUTA, nu adauga).
    # rd.3 (emisa tip P): R3_1 baza (col.1, 0% fara TVA) + sub-rand rd.3.1 R3_1_1 "din care servicii IC".
    # rd.3/rd.3.1 sunt in allow-list-ul manual (colectata) -> gard anti-dubla auto+manual, ca la rd.1.
    _r3 = _int(ic_prest_serv + prest_serv_non_ue)
    _r31 = _int(ic_prest_serv)
    if _r3:
        _dbl_p = sorted(k for k in ("R3_1", "R3_1_1") if k in manual)
        if _dbl_p:
            raise ValueError(
                "D300 rd.3 (prestări de servicii intracomunitare): calculat automat din facturile emise către "
                "UE trecute la servicii în D390 (%s lei) și introdus și manual (%s) - dublă numărare. Păstrează "
                "o singură sursă: reclasifică în panoul D390 sau introdu manual, nu amândouă." % (_f(_r3), ", ".join(map(rand_formular, _dbl_p))))
        R["R3_1"] = _r3
        if _r31:
            R["R3_1_1"] = _r31                 # [C43] din care servicii IC — numai cele catre clienti stabiliti in UE
    # rd.7 colectat (primita tip S): R7_1/R7_2 + sub-rand rd.7.1 R7_1_1/R7_1_2, autolichidare la cota interna.
    # OGLINDA rd.20 deductibil: R20_1/R20_2 + R20_1_1/R20_1_2, net zero (DUK V_13-V_16: R20_x==R7_x, R20_1_x==R7_1_x).
    # rd.7/rd.20 sunt in allow-list-ul manual (colectata/deductibila) -> gard anti-dubla auto+manual, ca la rd.5/rd.18.
    _r7b = _int(ic_serv_b); _r7t = _int(ic_serv_t)
    if _r7b or _r7t:
        _dbl_s = sorted(k for k in ("R7_1", "R7_2", "R7_1_1", "R7_1_2",
                                    "R20_1", "R20_2", "R20_1_1", "R20_1_2") if k in manual)
        if _dbl_s:
            raise ValueError(
                "D300 achiziții intracomunitare de servicii (rd.7 colectat și rd.22 deductibil, taxare inversă): "
                "calculate automat din facturile primite din UE trecute la servicii în D390 (baza %s lei, TVA "
                "%s lei) și introduse și manual (%s) - dublă numărare. Păstrează o singură sursă." % (_f(_r7b), _f(_r7t), ", ".join(map(rand_formular, _dbl_s))))
        R["R7_1"] = _r7b; R["R7_2"] = _r7t         # colectat (rd.7)
        R["R7_1_1"] = _r7b; R["R7_1_2"] = _r7t     # din care servicii IC (rd.7.1)
        R["R20_1"] = _r7b; R["R20_2"] = _r7t       # deductibil (rd.20) - oglinda rd.7, net zero (DUK V_13/V_14)
        R["R20_1_1"] = _r7b; R["R20_1_2"] = _r7t   # din care servicii IC (rd.20.1) - oglinda rd.7.1 (DUK V_15/V_16)

    # R17 = TOTAL TAXĂ COLECTATĂ (formula oficială: sumă rd.1-18 cu excepții)
    # col.1 (bază) și col.2 (TVA) — pentru firma simplă: R9_1+R10_1+R11_1, R9_2+R10_2+R11_2
    r17_1 = sum(R.get(k, 0) for k in (
        "R1_1", "R2_1", "R3_1", "R4_1", "R5_1", "R6_1", "R7_1", "R8_1",
        "R9_1", "R10_1", "R11_1", "R12_1", "R13_1", "R14_1", "R15_1", "R16_1",
        "R64_1", "R65_1"))
    r17_2 = sum(R.get(k, 0) for k in (
        "R5_2", "R6_2", "R7_2", "R8_2", "R9_2", "R10_2", "R11_2", "R12_2",
        "R16_2", "R64_2", "R65_2"))
    if r17_1 or r17_2:
        R["R17_1"], R["R17_2"] = r17_1, r17_2

    # --- DEDUCTIBILĂ: achiziții 21/11/9 ---
    setr("R22_1", ded[21][0]); setr("R22_2", ded[21][1])    # 21% -> Rd.24 (DUK valid)
    setr("R23_1", ded[11][0]); setr("R23_2", ded[11][1])    # 11% -> Rd.25 (DUK valid; era gresit R74=19% legacy)
    # 9% deductibil: structura v12 il pune la Rd.25.1 (R75), dar validatorul DUK INSTALAT il RESPINGE
    # ("R75_1 nu trebuie sa exista aici"); R76 e taxare inversa (Rd.27.4, legat de R72). Nu emitem un
    # atribut care invalideaza intreaga declaratie - il semnalam pentru declarare manuala (avertisment mai jos).

    for k, v in manual.items():
        if k.startswith(("R18_", "R19_", "R20_", "R21_", "R23_", "R25_", "R26_",
                         "R29_", "R30_",  # ajustari/regularizari deductibila: R29 restituiri cumparatori straini, R30 regularizari taxa dedusa (feed R32)
                         "R31_",  # ajustari de taxa (art.305 bunuri de capital, pro-rata definitiva) - ADITIV la pro-rata calculata
                         "R35_", "R36_",  # regularizari rezultat: R35 sold reportat neachitat, R36 diferente inspectie fiscala (feed R37)
                         "R38_", "R39_",  # rezultat: R38 sold negativ reportat (fara rambursare), R39 diferente negative inspectie (feed R40)
                         "R43_", "R44_",  # ajustari deductibila incluse in totalul R27
                         "R72_", "R73_", "R75_")):
            setr(k, v); _aplicate.add(k)

    # [GARD CLASA] orice rand manual care nu s-a aplicat = EROARE VIZIBILA, nu drop tacit (cerinta Costin 03.08).
    _necunoscute = [k for k in manual if k not in _aplicate]
    if _necunoscute:
        raise ValueError(
            "D300: rânduri introduse manual neacceptate: %s. Un rând introdus de contabil care nu e printre "
            "rândurile completate manual se semnalează, nu dispare din decont fără să se spună (cauze: numele "
            "rândului e greșit, sau rândul se calculează automat și nu se introduce - de exemplu rândurile 17, 27, "
            "28, 32, 33, 34, 37, 40, 41, 42)." % ", ".join(sorted(_necunoscute)))

    # R27 = TOTAL TAXA DEDUCTIBILA (col.1 baza, col.2 TVA). Formula oficiala
    # (structura_D300_v12.0.0_10022026.pdf, randul 101-102):
    #   R27_1 = R18_1+R19_1+R20_1+R21_1+R22_1+R23_1+R24_1+R25_1+R74_1+R75_1
    #   R27_2 = R18_2+R19_2+R20_2+R21_2+R22_2+R23_2+R24_2+R25_2+R43_2+R44_2+R74_2+R75_2
    # LIPSEA COMPLET pana la 16.07.2026: modulul calcula R30/R31/R40 direct din R22,
    # sarind peste tot lantul R27->R32->R34->R37->R40 pe care validatorul il cere si
    # verifica formula cu formula. Descoperit prin audit pe date reale, nu pe XML gol.
    r27_1 = sum(R.get(k, 0) for k in (
        "R18_1", "R19_1", "R20_1", "R21_1", "R22_1", "R23_1", "R24_1", "R25_1",
        "R74_1", "R75_1"))
    r27_2 = sum(R.get(k, 0) for k in (
        "R18_2", "R19_2", "R20_2", "R21_2", "R22_2", "R23_2", "R24_2", "R25_2",
        "R43_2", "R44_2", "R74_2", "R75_2"))
    if r27_1 or r27_2:
        R["R27_1"], R["R27_2"] = r27_1, r27_2

    # R28_2 = SUB-TOTAL TAXA DEDUSA conform art.297/298 - la o firma simpla,
    # egal cu R27_2 (nimic de scazut la acest nivel: nu avem TVA restituita
    # cumparatori straini (R29) inca).
    r28_2 = r27_2
    # [17.5-K1, AC504 / AC523] OPANAF 174/2026, rd.31: „Nu se preia în acest rând taxa pentru care nu se permite exercitarea dreptului de
    # deducere conform art. 298” — partea nedeductibilă a liniilor vehicul / combustibil și corecțiile perioadei (`corectii_tva`, aceeași
    # perioadă, decont nedepus) scad subtotalul; corecțiile unei perioade declarate merg la regularizări (R30_2)
    _corectii = list((prof or {}).get("corectii_tva") or [])
    r28_2 = r27_2 - _int(ded_nedeductibil_298 + sum((Decimal(str(c["tva_nedeductibil"])) for c in _corectii if not c["regularizare"]),
                                                    Decimal(0)))
    _reg = _int(sum((Decimal(str(c["tva_nedeductibil"])) for c in _corectii if c["regularizare"]), Decimal(0)))
    if _reg:
        R["R30_2"] = R.get("R30_2", 0) - _reg
    if r28_2:
        R["R28_2"] = r28_2

    # pro-rata pe deductibila -> R31_2 (Ajustari conform pro-rata / ajustari de taxa).
    # NU e "taxa deductibila x pro-rata direct" (asa calcula gresit modulul vechi) -
    # e o AJUSTARE separata, aditionala la R28. La pro_rata=100% (cazul uzual),
    # ajustarea e 0 - nu exista de ajustat.
    # Pro-rata ABSENTA = 100% (cazul uzual, fara activitate mixta). Dar o valoare
    # PREZENTA si invalida nu mai devine tacit 100% - ar declara deducere integrala
    # acolo unde firma are drept partial. Absenta e legitima, invalidul e eroare.
    from core.numere import numar_fiscal
    _pr = prof.get("pro_rata")
    pro_rata = 100.0 if _pr is None or (isinstance(_pr, str) and not _pr.strip()) \
        else float(numar_fiscal(_pr, "pro_rata"))
    r31_2 = R.pop("R31_2", 0)   # partea introdusa de contabil (RANDURI_ADITIVE); pro-rata provizorie se adauga
    if pro_rata < 100:
        # [A12 art.300 alin.3/5/11] pro-rata se aplica DOAR pe achizitiile MIXTE (ded_mixt_t), NU pe tot
        # deductibilul: art.300 alin.3 - achizitiile destinate EXCLUSIV operatiunilor cu drept se deduc
        # INTEGRAL; alin.5 - doar cele cu destinatie mixta/necunoscuta se deduc pe pro-rata; alin.11 -
        # taxa de dedus = valoarea de la alin.5 x pro-rata. LIMITA DECLARATA (TVA la incasare): decontarile
        # se agrega pe cota si pierd destinatia liniei -> mixt nu se poate izola; pe acel regim baza ramane
        # r28_2 (comportament anterior), semnalat in avertismente.
        _baza_prorata = r28_2 if tvai else ded_mixt_t
        r31_2 += _int(Decimal(str(_baza_prorata)) * Decimal(str(100 - pro_rata)) / Decimal(100) * -1)
    # [lotul 11, C76] + ajustările taxei deductibile scrise ca note (lipsa neimputabilă: 635 = 4427, minus) — OPANAF 174/2026 rd.34:
    # „diferenţele de taxă [...] rezultate ca urmare a ajustării taxei deductibile, cu semnul plus sau minus, după caz”
    _aj_r31 = _int(aj_taxa.get("R31", 0))
    r31_2 += _aj_r31
    if r31_2:
        R["R31_2"] = r31_2

    # R32 = TOTAL TAXA DEDUSA (rd.31+rd.32+rd.33+rd.34 in numerotarea veche = R28+R29+R30+R31)
    r32_2 = r28_2 + R.get("R29_2", 0) + R.get("R30_2", 0) + r31_2
    if r32_2:
        R["R32_2"] = r32_2

    # --- REZULTAT: lantul complet R33->R42, formule oficiale exacte ---
    r17_2_val = R.get("R17_2", 0)
    r33_2 = max(r32_2 - r17_2_val, 0)          # Suma negativa TVA in perioada
    r34_2 = max(r17_2_val - r32_2, 0)          # Taxa de plata in perioada
    if r33_2:
        R["R33_2"] = r33_2
    if r34_2:
        R["R34_2"] = r34_2

    r35_2 = R.get("R35_2", 0)   # sold de plata reportat din perioada precedenta
    r36_2 = R.get("R36_2", 0)   # diferente stabilite de inspectie fiscala
    r37_2 = r34_2 + r35_2 + r36_2   # TVA de plata cumulat
    if r37_2:
        R["R37_2"] = r37_2

    r38_2 = R.get("R38_2", 0)   # sold suma negativa reportata, fara rambursare ceruta
    r39_2 = R.get("R39_2", 0)   # diferente negative stabilite de inspectie fiscala
    r40_2 = r33_2 + r38_2 + r39_2   # Suma negativa TVA cumulata
    if r40_2:
        R["R40_2"] = r40_2

    r41_2 = max(r37_2 - r40_2, 0)   # Sold TVA de plata la sfarsitul perioadei
    r42_2 = max(r40_2 - r37_2, 0)   # Soldul sumei negative la sfarsitul perioadei
    if r41_2:
        R["R41_2"] = r41_2
    if r42_2:
        R["R42_2"] = r42_2

    de_plata = r41_2
    de_recuperat = r42_2

    # [Task1 10.08.2026] rd.26 (R26_1) = "Achizitii de bunuri si servicii scutite de taxa sau
    # neimpozabile" (sursa ANAF anaf_surse/d300_struct_anaf.txt, nr.crt.99). Achizitiile 0% CURATE
    # (fara taxare inversa, fara categorie_331, fara TVA orfan forfetar) se DECLARA aici - informativ,
    # fara TVA, NU intra in R27 (deductibila) - apar in decont, nu dispar tacit. Anti-dubla cu manual R26.
    _r26 = _int(sum(zero_achiz, Decimal(0)))
    if _r26:
        if "R26_1" in manual:
            raise ValueError(
                "D300 rd.29 (achiziții scutite sau neimpozabile): calculat automat din achizițiile cu cota 0%% "
                "(%s lei) și introdus și manual pe rândul 26 - dublă numărare. Păstrează o singură sursă." % _f(_r26))
        R["R26_1"] = _r26

    res = Rezultat(an=an, luna=luna, prof=prof)
    # [lotul 11, C76] ajustările de taxă din note: componenta automată a rd.34 și notele ei (spuse în rezultat, confruntate de reconciliere)
    res.ajustari_taxa = {"R31_2": _aj_r31} if aj_note else {}
    res.note_ajustare = [{"nota_id": f["nota_id"], "eticheta": f["eticheta"], "linie": f["linie"]} for f in aj_note]
    if aj_note:
        res.note_rezultat.append(
            "Rândul 34 (ajustări de taxă) cuprinde %s lei din %s: %s (HG 1/2016 titlul VII pct.78 alin.(6) lit.a — ajustarea taxei "
            "deductibile pentru bunurile lipsă din gestiune)." % (_aj_r31, _cate(len(aj_note), "notă de ajustare", "note de ajustare"),
                                                                  "; ".join("%s (%s)" % (f["eticheta"], f["linie"]) for f in aj_note)))
        if any(k.startswith("R31_") for k in manual):
            res.avertismente.append(
                "Rândul 34 are și o valoare introdusă manual, iar ajustările de taxă din note (%s lei) intră acum automat: verifică să nu "
                "fie aceeași ajustare de două ori — dacă ai introdus manual lipsa de la inventar, scoate-o de pe rândul manual." % _aj_r31)
    if note_nedecl:
        # [lotul 11, C76 — generalizarea] o notă validată cu TVA pe care nicio cale a decontului n-o duce în D300 se NUMEȘTE: altfel
        # TVA-ul ei e în registru (balanța, 4427 / 4426), dar nu și în decont, fără să spună nimeni
        res.avertismente.append(
            "%s cu TVA nu intră în decont, fiindcă nu vin dintr-o factură, un raport Z, o chitanță sau o încasare legată de factură: %s. "
            "Dacă operațiunea are factură, înregistreaz-o ca factură (intră singură în decont); altfel declară rândul ei pe rândurile "
            "completate manual." % (_cate(len(note_nedecl), "notă validată", "note validate"),
                                    "; ".join("%s — %s (%s)" % (f["eticheta"], (f.get("descriere") or "")[:80], f["linie"])
                                              for f in note_nedecl)))
    # [lotul 10, 428] TVA rămas neexigibil / nededus la sfârșitul perioadei (adus de `pull` din `tva_incasare.neexigibile_la`)
    res.neexigibil = {k: _int(v) for k, v in sorted((prof.get("tva_neexigibila") or {}).items()) if _int(v)}
    res.z_fara_cote = z_fara_cote
    res.R = R
    res.tva_de_plata = de_plata
    res.tva_de_recuperat = de_recuperat
    # totalPlata_A = suma câmpurilor 27-124 (toate rândurile R emise)
    res.total_plata_a = sum(R.values())

    # [A1, 17.09.2026] Facturi in valuta EXCLUSE fiindca n-au curs BNR: nu intra tacit ca lei, dar
    # nici nu dispar in tacere. Semnalul NUMESTE facturile — corectia e sa li se puna cursul.
    if fara_curs:
        _ids = ", ".join(fara_curs)
        res.avertismente.append(
            "%s în valută fără curs BNR — în afara decontului (nu se pot exprima în lei): %s. "
            "Completează cursul pe fiecare (ultimul curs comunicat până la data facturii); altfel suma nu "
            "intră în declarație (A1, Cod fiscal art. 290)." % (_cate(len(fara_curs), "factură", "facturi"), _ids))
    # Livrări TAXABILE fără rând valid pentru perioadă (19/5% etc): TVA-ul lor DISPARE din decont
    # (sub-declarare). ANAF (DUK v12, 2026) RESPINGE rândurile 19/5% (colectat R69/R71) — probat —
    # deci NU sunt auto-emise si NU trebuie adaugate manual acolo (ar invalida declaratia).
    if drop_l_tax_n:
        res.avertismente.append(
            "%s de livrare cu altă cotă decât 21/11/9 (bază %s lei, TVA %s lei) — TVA colectată nedeclarată "
            "(sub-declarare). Cotele 19%% și 5%% nu au rând acceptat de ANAF în decontul de azi — nu le adăuga manual "
            "pe rândurile vechi (sunt respinse); corectează cota facturii sau tratează ca regularizare (rd.16)."
            % (_cate(drop_l_tax_n, "linie", "linii"), _f(drop_l_tax_b), _f(drop_l_tax_t)))
    if zero_fara_rand:
        res.note_rezultat.append(
            "Livrări în afara sferei sau a bazei de impozitare a TVA (bază %s lei, linii cu această categorie): nu au rând în decont."
            % _f(zero_fara_rand))
    for _b in zero_livr:
        res.avertismente.append(
            "Livrare cu cotă 0%% (bază %s lei) — nu se clasifică automat: decontul cere distincţia scutit "
            "cu drept de deducere (rd.14, de exemplu export, art.294) și scutit fără drept (rd.15), iar natura scutirii "
            "nu e înregistrată pe factură. Clasific-o manual la rd.14 sau rd.15 (altfel nu apare în decont)."
            % _f(_b))
    if drop_a_tax_n:
        res.avertismente.append(
            "%s de achiziție cu altă cotă decât 21/11/9 (bază %s lei, TVA %s lei) — deducere neinclusă. "
            "Cotele 19%% și 5%% nu au rând deductibil acceptat de ANAF în decontul de azi — nu le adăuga manual pe "
            "rândurile vechi (sunt respinse); corectează cota facturii sau tratează ca regularizare."
            % (_cate(drop_a_tax_n, "linie", "linii"), _f(drop_a_tax_b), _f(drop_a_tax_t)))
    if drop_a_scutit_n:
        res.avertismente.append(
            "%s de achiziție marcate «exclusiv scutit» (bază %s lei, TVA %s lei) — TVA nededusă "
            "(art.300 alin.4: achiziții destinate exclusiv operațiunilor fără drept de deducere). "
            "Dacă destinația e greșită, corectează «destinație TVA» pe linie."
            % (_cate(drop_a_scutit_n, "linie", "linii"), _f(drop_a_scutit_b), _f(drop_a_scutit_t)))
    if zero_achiz:
        res.avertismente.append(
            "%s cu cotă 0%% (bază %s lei) — raportate automat la rd.29 (scutite de taxă sau "
            "neimpozabile), fără impact pe TVA. Verifică: dacă sunt achiziţii intracomunitare, "
            "reclasifică-le la taxare inversă (rd.5 și rd.20)."
            % (_cate(len(zero_achiz), "achiziție", "achiziții"), _f(sum(zero_achiz, Decimal(0)))))
    if achiz_331_0:
        res.motiv_cota_331_lipsa = (
            "%s cu taxare inversă (art. 331), bază %s lei, nu au cota necesară pentru rândurile 12 și 26. "
            "Completează cota aplicabilă în documentele de achiziție și generează din nou."
            % (_cate(len(achiz_331_0), "achiziție", "achiziții"), _f(sum(achiz_331_0, Decimal(0)))))
        res.avertismente.append(res.motiv_cota_331_lipsa)
    if ti_ben_n:
        res.note_rezultat.append(
            "%s cu taxare inversă primită (bază %s lei, TVA %s lei) — derivate automat: rd.12 "
            "colectat + rd.26 deductibil (net zero, art.331)."
            % (_cate(ti_ben_n, "achiziție", "achiziții"), _f(ti_ben_baza), _f(ti_ben_tva)))
    if ded[9][0]:
        res.avertismente.append(
            "Achiziții deductibile 9%% (bază %s lei, TVA %s lei) — neincluse automat: rândul deductibil 9%% "
            "din structura ANAF e respins de validatorul instalat în 2026 (probat). Nu există rând "
            "deductibil 9%% valid pentru perioadă — nu-l declara manual (e respins); corectează cota sau "
            "tratează ca regularizare, altfel TVA de plată e supraevaluată." % (_f(ded[9][0]), _f(ded[9][1])))
    if orphan_ded >= 1:
        res.avertismente.append(
            "Achiziții cu TVA în antet neacoperit de rândurile pe cotă (%s lei) — ex. compensația "
            "forfetară agricultor (art.315^1 al.17 CF): nu se auto-deduce (regim special, lipsă flag "
            "Registrul agricultorilor), dar nu se pierde tacit. Declar-o manual la rândul deductibil, "
            "altfel TVA de plată e supraevaluată." % _f(orphan_ded))
    rez = ("de plată " + _f(de_plata)) if de_plata else (("de recuperat " + _f(de_recuperat)) if de_recuperat else "0")
    if axa_nedeclarata:
        # [R186] Nu e o eroare: e o NECUNOASTERE care pana azi trecea drept „bunuri". Se numeste,
        # cu facturile, ca sa poata fi completata — iar declaratia spune pe ce s-a sprijinit.
        _dir = sorted({x[1] for x in axa_nedeclarata})
        res.avertismente.append(
            "%s (%s) nu au axa bunuri/servicii înregistrată pe document "
            "(facturi: %s) — sunt tratate ca bunuri (rd.1/rd.5), așa cum se făcea înainte, iar "
            "reclasificarea D390 le mai poate schimba. Axa se înregistrează la introducere și se "
            "îngheață pe factură; pentru facturile vechi ea nu se poate deduce din nimic, "
            "deci nu s-a ghicit."
            % (_cate(len(axa_nedeclarata), "factură intracomunitară", "facturi intracomunitare"),
               "/".join({"emisa": "emise", "primita": "primite"}.get(x, x) for x in _dir),   # [Retest 2 pct.14] nu cheia din bază
               ", ".join(str(x[0]) for x in axa_nedeclarata[:12])
               + (" …" if len(axa_nedeclarata) > 12 else "")))

    if foreign_pos:
        _fpb = sum((x[1] for x in foreign_pos), Decimal(0))
        _fpt = sum((x[2] for x in foreign_pos), Decimal(0))
        # [17.5-Q7, FISC.2 / F031] fiecare factură scoasă din rd.9 e numită (nu doar numărată): „nu se scoate tacit din decont”
        _pe_factura = {}
        for _t, _b, _v, _et_f, _id in foreign_pos:
            x = _pe_factura.setdefault(_id, {"id": _id, "eticheta": _et_f or "factura fără număr", "tara": _t, "baza": Decimal(0), "tva": Decimal(0)})
            x["baza"] += _b; x["tva"] += _v
        res.excluse_strain = [dict(x, baza=str(x["baza"]), tva=str(x["tva"])) for x in _pe_factura.values()]
        res.avertismente.append(
            "%s cu partener străin (%s) dar cotă internă pozitivă (bază %s lei, TVA %s lei) — "
            "probabil eroare: o operațiune intracomunitară sau un export nu poartă cotă internă. Nu s-a inclus în rd.9: %s. "
            "Corectează cota (0%%) sau țara partenerului."
            % (_cate(len(_pe_factura), "factură", "facturi"),
               ", ".join(sorted({x[0] for x in foreign_pos})), _f(_fpb), _f(_fpt),
               "; ".join("%s (%s, TVA %s lei)" % (x["eticheta"], x["tara"], _f(x["tva"])) for x in _pe_factura.values())))
    if ic_livr_bunuri:
        res.avertismente.append(
            "Livrări intracomunitare de bunuri către UE (bază %s lei) — declarate la rd.1 (0%%, art.294 "
            "alin.2). Dacă sunt prestări de servicii intracomunitare, reclasifică operațiunea ca serviciu "
            "în panoul D390 (sursă unică) — se mută automat la rd.3." % _f(ic_livr_bunuri))
    if export_livr:
        res.note_rezultat.append(
            "Livrări către partener non-UE (export, bază %s lei) — declarate la rd.14 (scutite cu drept "
            "de deducere)." % _f(export_livr))
    if ic_ach_n:
        res.avertismente.append(
            "%s de bunuri din UE (bază %s lei, TVA autolichidat %s lei la %d%%) — "
            "declarate la rd.5 colectat + rd.20 deductibil (taxare inversă, net zero). Dacă sunt servicii, "
            "reclasifică operațiunea ca serviciu în panoul D390 (sursă unică) — se mută automat la rd.7 "
            "colectat + rd.22 deductibil."
            % (_cate(ic_ach_n, "achiziție intracomunitară", "achiziții intracomunitare"), _f(ic_ach_b), _f(ic_ach_t), cota_std_ic))
    # [F125] Servicii IC reclasificate prin SURSA UNICA D390 (MUTATE, nu adaugate).
    if ic_prest_serv:
        res.note_rezultat.append(
            "Prestări de servicii intracomunitare către UE (bază %s lei) — reclasificate ca serviciu (P) în "
            "D390, declarate la rd.3 + rd.3.1 (locul prestării în afara României, 0%%). Mutate din rd.1 "
            "(livrări de bunuri), nu adăugate — fără dublă numărare." % _f(ic_prest_serv))
    if ic_serv_n:
        res.note_rezultat.append(
            "%s de servicii intracomunitare din UE (bază %s lei, TVA autolichidat %s lei la %d%%) — "
            "reclasificate ca serviciu în D390, declarate la rd.7 colectat + rd.7.1 + oglindă rd.22 "
            "deductibil + rd.22.1 (taxare inversă, net zero). Mutate din rd.5 și rd.20, nu adăugate."
            % (_cate(ic_serv_n, "achiziție", "achiziții"), _f(ic_serv_b), _f(ic_serv_t), cota_std_ic))
    if tr_reclas:
        # LIMITA DECLARATA (marker ASCII intern MARKER_TR_D300_NEACOPERIT): T/R nu e axa bun-serviciu;
        # maparea D300 pt triangulatie (T)/regularizari-regim (R) NU e acoperita de acest lot. Operatiunea
        # ramane rutata numeric (bunuri, rd.1) DAR se semnaleaza explicit - limita declarata, nu tacere.
        _tipuri_tr = ", ".join(sorted({t for _d, t in tr_reclas}))
        res.avertismente.append(
            "%s T/R (%s) în D390 — maparea D300 pentru triangulație (T) / regim "
            "special (R) nu e acoperită de acest lot: rutarea rămâne numerică, ca bunuri (rd.1). Verifică "
            "manual încadrarea în decont — limită declarată, nu omisiune tacită."
            % (_cate(len(tr_reclas), "operațiune reclasificată", "operațiuni reclasificate"), _tipuri_tr))
    res.note_rezultat.append("Rezultat TVA %s lei." % rez)
    return res


def erori_generare(prof):
    """Campurile de PROFIL obligatorii pentru D300. Lista goala = se poate genera.

    Acelasi nume si aceeasi semnatura ca la d100/d101/d205/d710 - aceeasi situatie,
    aceeasi rezolvare. Verificarile EXISTAU de mult in `valideaza(res)`, dar valideaza()
    NU era chemata niciodata din genereaza(): XML-ul iesea cu banca="" si cont="", iar
    ANAF il respingea cu "atribut prezent dar vid nepermis". Contabilul primea eroarea
    criptica a validatorului in loc de "completeaza IBAN-ul". Dovedit 27.07.2026 pe tenant_002 si tenant_003 (2 din 3 firme).

    [T1 10.08.2026] Pe langa non-gol se verifica si CONTINUTUL, tot pre-DUK:
      - CUI: cifra de control (validator partajat core.identitate), nu doar prezenta;
      - CAEN: forma C(4) din structura ANAF (4 cifre);
      - pro_rata: interval [0,100] cand e prezent (absent = 100%, legitim).

    Sursa UNICA: valideaza() cheama tot functia asta, nu-si repeta verificarile.
    """
    erori = []
    _cui = prof.get("cui")
    if not _digits(_cui):
        erori.append("Lips\u0103 CUI firm\u0103.")
    else:
        _ok_cui, _motiv_cui = valideaza_cui(_cui)   # T1: cifra de control, pre-DUK
        if not _ok_cui:
            erori.append("CUI firm\u0103 invalid (%s): %s." % (_digits(_cui), _motiv_cui))
    if not str(prof.get("nume") or "").strip():
        erori.append("Lips\u0103 denumire firm\u0103.")
    if not _clean_bc(prof.get("banca")):
        erori.append("Lips\u0103 banc\u0103 \u2014 obligatorie la D300.")
    if not _clean_bc(prof.get("iban") or prof.get("cont")):
        erori.append("Lips\u0103 cont/IBAN \u2014 obligatoriu la D300.")
    _caen = _digits(prof.get("caen"))
    if not _caen:
        erori.append("Lips\u0103 CAEN \u2014 obligatoriu la D300.")
    elif len(_caen) != 4:
        erori.append("Cod CAEN invalid: '%s' \u2014 trebuie 4 cifre (structura ANAF caen C(4))." % _caen)
    _pr = prof.get("pro_rata")   # T1: pro_rata prezent trebuie in [0,100]; absent = 100% (legitim)
    if _pr is not None and str(_pr).strip():
        from core.numere import numar_fiscal
        try:
            _prv = float(numar_fiscal(_pr, "pro_rata"))
        except Exception:
            erori.append("Pro-rata din Date firmă e invalidă: %r \u2014 trebuie un număr între 0 și 100." % _pr)
        else:
            if not (0.0 <= _prv <= 100.0):
                erori.append("Pro-rata din Date firmă e în afara intervalului 0–100: %s (structura ANAF, N(7.2))." % _prv)
    from core.firma_profil_api import erori_declarant as _ed   # [R101] sursa unica
    erori += _ed(prof)
    return erori

def _blocante_pre_duk(res):
    """Motive care INVALIDEAZ\u0102 decontul, semnalate PRE-DUK ca ValueError (nu R18 brut la upload).
    Aici doar corela\u021bia tip_decont \u2194 luna (DUK regula R18); c\u00e2mpurile de profil sunt gardate
    de erori_generare (poarta din genereaza)."""
    prof = res.prof
    luna = res.luna
    tip = tip_decont(prof)
    erori = []
    if tip == "A" and luna != 12:
        erori.append("Decontul anual se depune pentru luna 12 (DUK regula R18).")
    if tip == "S" and luna not in (6, 12):
        erori.append("Decontul semestrial se depune pentru luna 06 sau 12 (DUK regula R18).")
    if tip == "T" and luna not in (2, 3, 5, 6, 8, 9, 11, 12):
        erori.append("Decontul trimestrial se depune pentru una din lunile 02, 03, 05, 06, 08, 09, 11, 12 (DUK regula R18).")
    return erori


def _avertismente_marja(res):
    """\u00b11% pe r\u00e2ndurile pe cot\u0103 cu valori. DUK doar ATEN\u021aIONEAZ\u0102 (decontul r\u0103m\u00e2ne
    uploadabil), deci se raporteaz\u0103 ca avertisment, NU blocheaz\u0103 generarea."""
    av = []
    cota_std_dec, _ = c.cota("tva_standard", date(res.an, res.luna, 1))
    cota_std = int(round(float(cota_std_dec) * 100))  # ROTUNJIRE PE COTA (nu pe suma): cotele fiscale RO sunt intregi (21/11/9/5/0), bancar==aritmetic

    def marja(baza_k, tva_k, cota):
        b = res.R.get(baza_k, 0)
        t = res.R.get(tva_k, 0)
        if b and t:
            lo = round((cota - 1) / 100 * b)  # round-ok: margine de verificare, nu suma persistata
            hi = round((cota + 1) / 100 * b)  # round-ok: margine de verificare
            if not (lo <= t <= hi):
                av.append("TVA %s (%d) nu se \u00eencadreaz\u0103 în %d%%\u00b11%% din baza %d (DUK: aten\u021bionare, uploadabil)."
                          % (tva_k, t, cota, b))
    marja("R9_1", "R9_2", cota_std)
    marja("R10_1", "R10_2", 11)
    marja("R11_1", "R11_2", 9)
    marja("R22_1", "R22_2", cota_std)
    return av


def _oglinda_r12_r25(res):
    """[Task4 CR-5/T8 10.08.2026] Cross-total: rd.12 (colectat, taxare inversa primita / masuri de
    simplificare art.331) TREBUIE oglindit integral de rd.25 (deductibil) -> net zero.

    Sursa oficiala (anaf_surse/d300_struct_anaf.txt): V_19 \"R25_1= R12_1\" (ERR: rd.25<>rd.12 col.1)
    si V_20 \"R25_2= R12_2\" (ERR: rd.25<>rd.12 col.2). Auto-derivarea din facturi cu flag taxare_inversa
    (calcul_d300) le seteaza deja egale; dar calea MANUALA poate pune R12 fara R25 (sau inegal/invers) ->
    colectat supra-declarat, net != 0, TVA de plata umflata. Validatorul DUK INSTALAT nu impune V19/V20
    (probat: R12 fara R25 = valid) si reconcilierea a-doua-cale SARE randurile manuale (limita 1) -> gard
    propriu, la aceeasi poarta ca reconcilierea, ridicat inainte de build_xml (iesire catre autoritati).
    Numeste AMBELE valori, nu repara tacit.
    """
    R = res.R
    r12_1 = R.get("R12_1", 0); r25_1 = R.get("R25_1", 0)
    r12_2 = R.get("R12_2", 0); r25_2 = R.get("R25_2", 0)
    if r12_1 != r25_1 or r12_2 != r25_2:
        raise ValueError(
            "D300, taxarea inversă (măsuri de simplificare): TVA colectată la rândul 12 trebuie oglindită "
            "integral de TVA dedusă la rândul 26. Coloana Valoare: rândul 12 = %d, rândul 26 = %d; "
            "coloana TVA: rândul 12 = %d, rândul 26 = %d. DUK regula V19/V20 (neimpusă de validatorul instalat)."
            % (r12_1, r25_1, r12_2, r25_2))


def valideaza(res):
    """Verific\u0103 regulile ANAF. \u00centoarce lista COMPLET\u0102 (blocante + avertismente marj\u0103) - compat.
    erori_generare(prof) r\u0103m\u00e2ne sursa unic\u0103 pentru c\u00e2mpurile de profil.
    genereaza() ruteaz\u0103 separat: blocantele -> ValueError, marja -> avertisment."""
    prof = res.prof
    erori = _blocante_pre_duk(res)
    erori.extend(erori_generare(prof))
    erori.extend(_avertismente_marja(res))
    return erori

def build_xml(res):
    prof = res.prof
    tip = tip_decont(prof)
    cui = _digits(prof.get("cui"))
    den = prof.get("nume") or ""
    adr = " ".join(x for x in [prof.get("adresa"), prof.get("oras"), prof.get("judet")] if x).strip() or den
    A = [
        'luna="%d"' % res.luna, 'an="%d"' % res.an,
        'depusReprezentant="0"', 'bifa_interne="0"', 'temei="0"',
        'nume_declar="%s"' % _esc(_t(prof.get("declarant_nume"), _LIM["d300"]["nume_declar"])),   # [C69] fără implicit: `erori_declarant` a blocat deja lipsa
        'prenume_declar="%s"' % _esc(_t(prof.get("declarant_prenume"), _LIM["d300"]["prenume_declar"])),
        'functie_declar="%s"' % _esc(_t(prof.get("declarant_functie"), _LIM["d300"]["functie_declar"])),
        'cui="%s"' % _esc(cui),
        'den="%s"' % _esc(_t(den, _LIM["d300"]["den"])),
        'adresa="%s"' % _esc(_t(adr, _LIM["d300"]["adresa"])),
        'banca="%s"' % _esc(_t(_clean_bc(prof.get("banca")), _LIM["d300"]["banca"])),
        'cont="%s"' % _esc(_t(_clean_bc(prof.get("iban") or prof.get("cont")), _LIM["d300"]["cont"])),
        # [lotul 10, C69] fără „or "0"”: CAEN-ul lipsă / altul decât 4 cifre OPREȘTE D300 în `erori_generare` (structura ANAF „17. caen
        # Cod CAEN C(4) DA”), deci pe drumul `genereaza` codul inventat nu se scria niciodată — era un fallback mort care, chemat direct,
        # ar fi pus un CAEN inexistent pe declarație.
        'caen="%s"' % _esc(_digits(prof.get("caen"))),
        'tip_decont="%s"' % tip,
        'pro_rata="%s"' % ("%.2f" % (float(prof.get("pro_rata")) if str(prof.get("pro_rata") or "").strip() else 100.0)),
        'bifa_cereale="N"', 'bifa_mob="N"', 'bifa_disp="N"', 'bifa_cons="N"',
        'solicit_ramb="N"',
        'nr_evid="%s"' % nr_evidenta(res.an, res.luna, tip),
        'totalPlata_A="%d"' % res.total_plata_a,
    ]
    for k in sorted(res.R.keys()):
        A.append('%s="%d"' % (k, res.R[k]))
    for k, v in sorted(res.neexigibil.items()):   # [lotul 10, 428] valoare_a/a1, tva_a/a1, valoare_b/b1, tva_b/b1 (structura D300 v12)
        A.append('%s="%d"' % (k, v))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<declaratie300 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xmlns="%s" xsi:schemaLocation="%s D300.xsd" ' % (NS, NS)
            + ' '.join(A) + '/>')


def _aloca_pe_cote(gross, linii, total_tva):
    """Imparte suma DECONTATA pe cotele facturii — sursa unica in `core.tva_incasare.aloca_pe_cote` (aceeasi pentru D394)."""
    from core import tva_incasare as _tvi
    return _tvi.aloca_pe_cote(gross, linii, total_tva)


def _pull_la_incasare(cur, inceput, sfarsit):
    """[lotul 10, deficienta 428] Decontarile (incasare: credit 4111 / plata: debit 401) VALIDATE in perioada, pe facturile al caror TVA
    devine exigibil / deductibil la decontare: emise IN SISTEM la data lor (CF art.282 alin.(3), (7)) si primite cu deducerea AMANATA
    (CF art.297 alin.(2) furnizor in sistem, alin.(3) firma in sistem) — regimul FACTURII (`tva_incasare.regim`), nu bifa firmei de azi.
    Pentru fiecare, suma decontata alocata pe cote -> `decontari`. Sursa unica pentru D300 si D394 (tvaCol / tvaDed / tvaDedAI).
    Inlocuieste `_pull_incasare` (toate facturile, cand bifa firmei era pusa) si `_pull_furnizor_incasare` (numai furnizorul in sistem)."""
    from core import tva_incasare as _tvi
    settle = [r for r in _repo.select_inregistrari(cur, _STATUS_FINAL, inceput, sfarsit)
              if _tvi.regim(cur, None, r["fid"]) == _tvi.REGIM_INCASARE]
    if not settle:
        return []
    _repo.select_facturi(cur, [r["fid"] for r in settle])
    linii, totaluri = {}, {}
    for r in cur.fetchall():
        totaluri[r["fid"]] = (r["total"], r["tva"])
        if r["cantitate"] is not None and r["cota_tva"] is not None:
            linii.setdefault(r["fid"], []).append((r["cantitate"], r["pret_unitar"], r["cota_tva"], r.get("valoare_neta")))   # [lotul 11, C82] BT-131 al liniei importate
    out = []
    for r in settle:
        gross = Decimal(str(r["settled"] or 0))
        # [A2] o decontare NEGATIVA (stornarea incasarii) REDUCE, nu se pierde tacit. Doar zero-ul exact nu poarta informatie.
        if gross == 0:
            continue
        out.append({"directie": r["directie"], "decontari": _aloca_pe_cote(gross, linii.get(r["fid"]), totaluri.get(r["fid"])),
                    "exigibil_la_decontare": True, "factura_id": r["fid"],
                    "furnizor_tva_incasare": bool(r.get("furnizor_tva_incasare")),
                    "tert_tara": r.get("tert_tara"), "cui": r.get("cui"),
                    "axa_ic": r.get("axa_ic"), "categorie_331": r.get("categorie_331")})
    return out


def _neexigibil(cur, sfarsit):
    """[lotul 10, 428] D300 sectiunea „Informatii privind TVA neexigibila sau nedeductibila” (OPANAF 174/2026): rd.A — „livrarile [...]
    a caror taxa [...] a ramas neexigibila, existenta in sold la sfarsitul perioadei de raportare, ca urmare a aplicarii sistemului TVA la
    incasare”; rd.A1 — „realizate in perioada de raportare si in ultimele 5 luni anterioare acesteia, in cazul in care perioada fiscala
    este luna, sau [...] in trimestrul anterior acesteia, in cazul in care perioada fiscala este trimestrul” (= ultimele 6 luni pana la
    sfarsitul perioadei); rd.B / B1 — achizitiile „pentru care nu s-a exercitat dreptul de deducere [...] conform prevederilor art. 297
    alin. (2) si (3)”. Din `tva_incasare.neexigibile_la` (aceeasi lista ca la iesirea din sistem), pe decontarile VALIDATE, ca decontul.
    `sfarsit` = prima zi DUPA perioada. Intoarce {valoare_a, valoare_a1, tva_a, tva_a1, valoare_b, valoare_b1, tva_b, tva_b1}."""
    import datetime as _dt
    from core import tva_incasare as _tvi
    ultima = _dt.date.fromisoformat(str(sfarsit)[:10]) - _dt.timedelta(days=1)
    an, luna = ultima.year, ultima.month - 5
    while luna < 1:
        an, luna = an - 1, luna + 12
    prag_a1 = _dt.date(an, luna, 1)   # ultimele 6 luni calendaristice, inclusiv perioada (luna + 5 / trimestrul + trimestrul anterior)
    out = {k: Decimal(0) for k in ("valoare_a", "valoare_a1", "tva_a", "tva_a1", "valoare_b", "valoare_b1", "tva_b", "tva_b1")}
    for r in _tvi.neexigibile_la(cur, None, ultima, _STATUS_FINAL, doar_validate=True):
        lit = "a" if r["directie"] == "emisa" else "b"
        rest, baza = Decimal(r["rest_neexigibil"]), Decimal(r["baza_ramasa"])
        out["valoare_" + lit] += baza; out["tva_" + lit] += rest
        if _dt.date.fromisoformat(r["data_emitere"]) >= prag_a1:
            out["valoare_%s1" % lit] += baza; out["tva_%s1" % lit] += rest
    return out


def _pull_rapoarte_z(cur, inceput, sfarsit):
    """[lot 19 pct.4b, 02.10.2026] Livrările cu bon fiscal: rapoartele Z validate din perioadă, pe cote. Intră în
    rd.9/10/11 ca orice livrare taxabilă — CF art.282 alin.(1): exigibilitatea la faptul generator; instrucțiunile
    D300 (OPANAF 174/2026) rd.9/10: „informațiile preluate din jurnalul de vânzări pentru operațiuni a căror
    exigibilitate intervine în perioada de raportare”. Înainte decontul se construia NUMAI din facturi, iar TVA-ul
    din Z (creditat în 4427) lipsea din decont. Intrările poartă `raport_z=True`; `calcul_d300` le tratează primele.
    Valabil și pe TVA la încasare: bonul e încasat pe loc (HG 1/2016 pct.101 alin.(4): bonurile fiscale se
    înscriu în jurnal „potrivit informațiilor din rapoartele fiscale de închidere zilnică”)."""
    from core.raport_z import SURSE as _SURSE_Z
    out, fara = [], {}
    for r in _repo.select_rapoarte_z(cur, _SURSE_Z, inceput, sfarsit):
        if r["cota"] is None:
            fara[r["id"]] = r["numar"] or "fără număr, din %s" % _pu.data_ro(r["data"])   # [258] nu id-ul intern
            continue
        out.append({"raport_z": True, "id": r["id"], "numar": r["numar"], "cota": r["cota"],
                    "baza": r["baza"], "tva": r["tva"]})
    out += [{"raport_z": True, "fara_cote": True, "id": i, "numar": n} for i, n in fara.items()]
    return out


def _pull_chitante_i2(cur, inceput, sfarsit):
    """[D394 Î2, 03.10.2026] Vânzările încasate pe chitanță fără factură (firmă exceptată de la AMEF, OUG 28/1999
    art.2): livrări taxabile pe cotă, ca rapoartele Z — CF art.282 alin.(1), exigibilitatea la faptul generator; nota
    lor creditează 4427. Defalcarea e `activitati_amef.defalcare`, aceeași cu nota și cu D394 Î2. Citite după cotă, NU
    după bifa de pe profil: o chitanță de vânzare emisă rămâne livrare și dacă exceptarea se scoate ulterior."""
    from core.activitati_amef import defalcare
    out = []
    for r in _repo.select_chitante_cu_cota(cur, inceput, sfarsit):
        baza, tva = defalcare(r["suma"], r["cota_tva"])
        out.append({"raport_z": True, "sursa": "chitanta", "id": r["id"], "numar": "%s-%s" % (r["serie"], r["numar"]),
                    "cota": r["cota_tva"], "baza": baza, "tva": tva})
    return out


def _pull_note_tva(cur, inceput, sfarsit):
    """[lotul 11, C76] Notele VALIDATE cu TVA care nu vin din facturi, clasificate (`clasifica_nota_tva`): ajustările de taxă intră în decont
    (`ajustare_taxa`, cu suma cu semn pe rândul lor), cele pe care nicio cale nu le duce în D300 se numesc (`nota_tva_nedeclarata`), cele
    declarate din altă sursă nu produc nimic. Intrările merg în lista lui `calcul_d300`, ca rapoartele Z."""
    out = []
    for r in _repo.select_note_tva_fara_factura(cur, inceput, sfarsit):
        cl = clasifica_nota_tva(r)
        if cl[0] == "rand":
            out.append({"ajustare_taxa": True, "rand": cl[1], "tva": cl[2] * Decimal(str(r["suma"])), "nota_id": r["id"],
                        "eticheta": r.get("eticheta") or "nota din %s" % _pu.data_ro(r["data"]),
                        "linie": "%s = %s %s" % (r["debit"], r["credit"], _pu.bani(r["suma"]))})
        elif cl[0] == "nedeclarat":
            out.append({"nota_tva_nedeclarata": True, "nota_id": r["id"], "descriere": r.get("descriere"),
                        "eticheta": r.get("eticheta") or "nota din %s" % _pu.data_ro(r["data"]),
                        "linie": "%s = %s %s" % (r["debit"], r["credit"], _pu.bani(r["suma"]))})
    return out


def _pull_regularizari_avans(cur, inceput, sfarsit):
    """[17.5-K56, AC793] Avansul încasat prin bancă și regularizat la factura finală (`regularizari_avans_bancar`): finala intră în decont cu
    baza și TVA-ul ei întregi (factura), iar avansul deja declarat la încasare (CF art. 282 alin. (2) lit. b) se scade în aceeași perioadă,
    pe cota avansului, cu semn minus — ca o regularizare de avans pe factură (CF art. 287 lit. d nu se aplică: nu e o reducere de preț).
    Fără tabelă (schema de dinainte de K56): nimic."""
    randuri = []
    for regul, avans, cheie in (("regularizari_avans_bancar", "avansuri_bancare_incasate", "extras_id"),
                                ("regularizari_avans_numerar", "avansuri_numerar", "casa_id")):
        cur.execute("SELECT to_regclass(%s) AS t", (regul,))
        if cur.fetchone()["t"] is None:
            continue
        cur.execute(f"""SELECT r.factura_finala, r.baza, r.tva, f.data_emitere, f.tert_cui, f.tert_tara, f.serie, f.numar,
                         (SELECT max(l.cota_tva) FROM factura_linii l WHERE l.factura_id=a.factura_avans) AS cota
                     FROM {regul} r JOIN {avans} a USING ({cheie})
                     JOIN facturi f ON f.id=r.factura_finala JOIN inregistrari i ON i.id=r.nota_id
                    WHERE i.sursa='regularizare_avans' AND f.data_emitere >= %s AND f.data_emitere < %s AND """
                    + _STATUS_FINAL + " ORDER BY r.factura_finala", (inceput, sfarsit))
        randuri.extend(cur.fetchall())
    out = []
    for r in randuri:
        b, t = Decimal(str(r["baza"])), Decimal(str(r["tva"]))
        out.append({"directie": "emisa", "taxare_inversa": False, "categorie_331": None, "tert_tara": r["tert_tara"] or "RO",
                    "cui": (r["tert_cui"] or "").strip(), "an_exig": r["data_emitere"].year, "luna_exig": r["data_emitere"].month,
                    "axa_ic": None, "id": r["factura_finala"],
                    "eticheta": "Regularizarea avansului pe factura %s" % _pu.serie_nr(r["serie"], r["numar"]),
                    "moneda": "RON", "curs_bnr": None, "total_lei": -(b + t), "tva_lei": -t, "total": -(b + t), "tva": -t,
                    "linii": [(Decimal(1), -b, r["cota"], "taxabil", None, -b)], "tva_factura": None})
    return out


def _tva_pe_cote(randuri):
    """{cotă: TVA} din rândurile `repo_efactura.tva_cote` ale unei facturi (cota, tva, sursa, categorie, baza), sau None."""
    if not randuri:
        return None
    out = {}
    for cota, tva, *_rest in randuri:
        c = Decimal(str(cota))
        out[c] = out.get(c, Decimal(0)) + Decimal(str(tva))
    return out


def pull(conn, schema, perioada):
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        prof = _repo.select_firma_profil(cur) or {}
        # [06.08.2026] Fereastra de date urmeaza PERIOADA FISCALA TVA (tip_decont din vectorul
        # firmei), nu luna-ancora: un platitor trimestrial agrega TOT trimestrul. Eticheta XML
        # (perioada.luna) ramane separata (build_xml). Fara default tacit: tip_decont lipsa -> eroare.
        _inc, _sf = c.fereastra_tva(perioada, c.perioada_tva_tip(prof))
        # [17.5-K61, AC885] numai zilele în care firma e înregistrată în scopuri de TVA (data de început inclusivă): o firmă înregistrată la
        # 12.11 nu deduce și nu colectează în decontul T4 operațiunile din regimul de scutire (CF art. 310 alin. (10)); exigibilitatea și
        # deducerea rămân regulile de mai jos, numai fereastra se strânge (`vector_fiscal_perioade.fereastra_inregistrata`)
        from core import vector_fiscal_perioade as _vfp
        _inc, _sf = _vfp.fereastra_inregistrata(cur, schema, _inc, _sf)
        inceput = _inc.isoformat()
        sfarsit = _sf.isoformat()
        # [lotul 10, deficienta 428] Regimul TVA la incasare e al FACTURII, la data ei — nu al firmei azi. Calea de emitere aduce toate
        # facturile; cele in sistem (emise) / cu deducerea amanata (primite) lasa aici numai liniile cu 0% (declarate la emitere, CF
        # art.282 alin.(6) lit.b), iar TVA-ul lor vine din decontarile perioadei (`_pull_la_incasare`). `tva_la_incasare` din profil
        # devine „firma a aplicat sistemul in perioada” (D394 sistemTVA, pro-rata, reconcilierea).
        from core import tva_incasare as _tvi
        prof = dict(prof)
        prof["tva_la_incasare"] = _tvi.firma_in_sistem_in(cur, None, inceput, sfarsit)
        rows = _repo.select_facturi_4(cur, _STATUS_FINAL, _exig_d300(), inceput, sfarsit)  # [A11] IC pe art.284
        # [lotul 11, C79] TVA-ul de pe factura furnizorului, pe cote (BG-23, `factura_tva_cote`): sursa deductibilului facturilor primite
        from core import repo_efactura as _ref
        tva_facturi = _ref.tva_cote(cur, None, sorted({r["id"] for r in rows if r["directie"] == "primita"}))
        la_incasare = _pull_la_incasare(cur, inceput, sfarsit)
        rapoarte_z = _pull_rapoarte_z(cur, inceput, sfarsit) + _pull_chitante_i2(cur, inceput, sfarsit)
        note_tva = _pull_note_tva(cur, inceput, sfarsit)   # [lotul 11, C76] ajustările de taxă (rd.34) și notele cu TVA nedeclarate
        note_tva += _pull_regularizari_avans(cur, inceput, sfarsit)   # [17.5-K56, AC793] avansul bancar regularizat la finală
        regimuri = {fid: _tvi.regim(cur, None, fid) for fid in {r["id"] for r in rows}}
        fractii = {}
        for fid, rg in regimuri.items():
            if rg == _tvi.REGIM_STORNO:
                from core import repo_tva_incasare as _rti
                _fs = _rti.factura(cur, None, fid)
                _neex, _exig = _tvi.anulare_storno(cur, None, _fs)
                fractii[fid] = (_exig / (_neex + _exig)) if (_neex + _exig) else Decimal(0)
        prof["tva_neexigibila"] = _neexigibil(cur, sfarsit)
    fmap = {}
    for r in rows:
        _exig = r.get("exig")
        f = fmap.setdefault(r["id"], {"directie": r["directie"],
                                      "taxare_inversa": r["taxare_inversa"],
                                      "categorie_331": r["categorie_331"],
                                      "tert_tara": r["tert_tara"],
                                      # [F125] CUI partener: cheia reclasificarii (directie,tara,cod) se
                                      # deriva din PREFIXUL CUI via d390._clasifica_partener, identic cu D390.
                                      "cui": (r.get("tert_cui") or "").strip(),
                                      # [F125] luna de exigibilitate (potrivirea reclasificarii per-luna)
                                      "an_exig": (_exig.year if _exig is not None else None),
                                      "luna_exig": (_exig.month if _exig is not None else None),
                                      # [R186] AXA de pe document, si ID-ul facturii (numit in
                                      # avertismentul axei nedeclarate). Dictul se construieste
                                      # cu chei ENUMERATE, deci o coloana noua nu ajunge aici doar
                                      # fiindca a fost selectata — prima forma a reparatiei a
                                      # uitat-o si serviciile IC au continuat sa intre la rd.5.
                                      # *Un SELECT largit nu e o citire largita.*
                                      #
                                      # [lotul 10, 428] TVA la incasare: o factura IC / din
                                      # afara tarii nu e niciodata in sistem (art.282 alin.(6),
                                      # art.297 alin.(3)), deci trece mereu pe aici, cu axa ei.
                                      "axa_ic": r.get("axa_ic"),
                                      "id": r["id"],
                                      "eticheta": _et.factura_din_rand(r),   # [258] „Factură FCT12 din 05.10.2026”
                                      # [A1] cursul si sumele in lei calatoresc cu factura: _segmente
                                      # exprima baza in lei (cantitate x pret x curs), iar o factura
                                      # in valuta fara curs se EXCLUDE (calcul_d300).
                                      "moneda": r.get("moneda"), "curs_bnr": r.get("curs_bnr"),
                                      "total_lei": r.get("total_lei"), "tva_lei": r.get("tva_lei"),
                                      "total": r["total"] if r["total"] is not None else 0,
                                      "tva": r["tva"] if r["tva"] is not None else 0, "linii": [],
                                      # [lotul 11, C79] {cotă: TVA} de pe factura primită (moneda ei); absent = factura n-a venit din XML
                                      "tva_factura": _tva_pe_cote(tva_facturi.get(r["id"]))})
        if r["cantitate"] is not None and r["pret_unitar"] is not None:
            # [A12] destinatia TVA per linie (art.300) calatoreste in segment pentru pro-rata/scutit
            f["linii"].append((r["cantitate"], r["pret_unitar"], r["cota_tva"],
                               r.get("destinatie_tva") or "taxabil", r.get("categorie_tva"),   # [274b] categoria liniei cu 0%
                               r.get("valoare_neta")))   # [lotul 11, C82] BT-131 de pe factura importată
    emitere = []
    for f in fmap.values():
        rg = regimuri.get(f["id"])
        if rg == _tvi.REGIM_INCASARE:
            # [428] TVA-ul (liniile cu cota pozitiva) e exigibil / deductibil la decontare; pe emitere raman numai liniile cu 0%. O factura
            # fara linii (antet) n-are ce lasa aici.
            f["linii"] = [l for l in f["linii"] if not (l[2] is not None and Decimal(str(l[2])) > 0)]
            if not f["linii"]:
                continue
            f["cote_pozitive_la_incasare"] = True
        elif rg == _tvi.REGIM_STORNO:
            f["fractie_exigibila"] = fractii[f["id"]]   # [428] CF art.282 alin.(10): partea exigibila la data anularii
        emitere.append(f)
    return prof, emitere + la_incasare + rapoarte_z + note_tva


def _incarca_reclasificari(conn, schema, prof, perioada):
    """[F125] SURSA UNICA partajata cu D390: incarca override-urile de tip (d390_reclasificare) pentru
    TOATE lunile din fereastra fiscala D300 (la trimestru: 3 luni) si le cheiaza per-luna
    {(an,luna,directie,tara,cod): tip}. NU dubleaza loaderul - refoloseste d390.pull_reclasificari
    (acelasi tabel scris de panoul D390). Mirror pe d390.calculeaza (incarca daca None)."""
    from core import d390 as _d390
    _inc, _sf = c.fereastra_tva(perioada, c.perioada_tva_tip(prof))
    out = {}
    _y, _m = _inc.year, _inc.month
    while (_y, _m) < (_sf.year, _sf.month):
        for (d, t, cod), tip in _d390.pull_reclasificari(conn, schema, _y, _m).items():
            out[(_y, _m, d, t, cod)] = tip
        _m += 1
        if _m > 12:
            _m = 1; _y += 1
    return out


def corectii_tva_perioada(conn, schema, perioada):
    """[17.5-K1, AC523] Corecțiile TVA (`corectii_tva`) declarate în fereastra decontului: [{tva_nedeductibil, regularizare}]. Fereastra =
    lunile perioadei fiscale (lunar: luna; trimestrial: cele trei). Fără tabelă (schema de dinainte de K1): nicio corecție."""
    from core.common import fereastra_tva, perioada_tva_tip
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT to_regclass(%s) AS t", ("%s.corectii_tva" % schema,))
        if cur.fetchone()["t"] is None:
            return []
        cur.execute(f"SELECT tip_decont FROM {schema}.firma_profil WHERE id = 1")
        r = cur.fetchone()
        try:
            inc, sf = fereastra_tva(perioada, perioada_tva_tip({"tip_decont": r["tip_decont"] if r else None}))
        except ValueError:
            return []
        cur.execute(f"""SELECT tva_nedeductibil, regularizare FROM {schema}.corectii_tva
                        WHERE make_date(an_declarare, luna_declarare, 1) >= %s AND make_date(an_declarare, luna_declarare, 1) < %s""",
                    (inc, sf))
        return [dict(x) for x in cur.fetchall()]


def genereaza(conn, schema, perioada, manual=None, reclasificari=None):
    if perioada.luna is None or not (1 <= perioada.luna <= 12):
        raise ValueError("D300 lunar: luna invalidă: %r" % perioada.luna)
    prof, facturi = pull(conn, schema, perioada)
    if conn is not None:   # [17.5-K1, AC523] corecțiile TVA (limitarea 50%) care intră în decontul acestei perioade
        prof = dict(prof, corectii_tva=corectii_tva_perioada(conn, schema, perioada))
    # [F125] SURSA UNICA D390: daca nu s-a dat explicit, se incarca din d390_reclasificare (via
    # d390.pull_reclasificari) pentru lunile ferestrei D300 - ca D300 si D390 sa CITEASCA aceeasi
    # clasificare bun/serviciu (fara loader paralel). Param explicit are prioritate (preview/test).
    if reclasificari is None and conn is not None:
        reclasificari = _incarca_reclasificari(conn, schema, prof, perioada)
    # [B2/B3 10.08.2026] Randurile manuale PERSISTATE (tabel d300_manual) sunt sursa pe calea de
    # DEPUNERE: pas3 /coada regenereaza server-side FARA body.manual (manual=None). Le incarcam din
    # DB ca XML-ul de depunere sa fie IDENTIC cu preview-ul (paritate preview<->depunere). Cand
    # `manual` vine prin PARAM (preview programatic / test), param-ul are PRIORITATE integrala si NU
    # se combina cu DB (deterministic; frontendul NU trimite manual, deci ambele cai citesc din DB).
    sold_neconfirmat = None   # [AC964.1]
    if manual is None and conn is not None:
        from core import d300_manual_api as _dm
        manual = _dm.incarca_manual(conn, schema, perioada.an, perioada.luna)
        from core import d300_report
        report=d300_report.propunere(conn,schema,perioada.an,perioada.luna)
        if report and not manual.get("R38_2"):
            if report["confirmata"]:
                manual["R35_2"] = report["anterioara"]
            elif report["sursa"].get("din_sold"):
                sold_neconfirmat = report
            elif "R35_2" not in manual:
                manual["R35_2"] = report["propunere"]
    # POARTA (27.07.2026): profil incomplet -> STOP cu mesaj clar, nu XML respins de ANAF.
    erori = erori_generare(prof)
    if erori:
        raise ValueError("D300 nu se poate genera: " + " ".join(erori))
    res = calcul_d300(prof, perioada, facturi, manual, reclasificari)
    if sold_neconfirmat and not (manual or {}).get("R35_2"):
        from core import pdf_util as _pu
        res.avertismente.append(
            "Contul 4423 arată %s TVA de plată din perioada precedentă (%s), iar decontul ei nu e în aplicație: rândul 38 e gol. Dacă suma nu "
            "e plătită până la depunere, confirm-o în «Rânduri manuale D300», la «Sold TVA de plată reportat», și generează din nou."
            % (_pu.bani(sold_neconfirmat["propunere"], "lei"), sold_neconfirmat["sursa"]["perioada"]))
    # [T2 10.08.2026] valideaza(res) era COD MORT: genereaza chema doar erori_generare(prof).
    # Cablam verificarile prietenoase aici, rutate pe severitate:
    #  - blocante (tip_decont <-> luna, DUK regula R18) -> ValueError cu motiv EXACT, pre-DUK
    #    (contabilul nu mai primeste eroarea bruta a validatorului la upload);
    #  - marja +-1% pe rand pe cota -> DUK doar atentioneaza => avertisment, nu blocaj.
    _blocante = _blocante_pre_duk(res)
    if res.z_fara_cote:
        # [lot 19 pct.4b] un raport Z validat al cărui TVA nu se știe pe cote nu poate intra în rd.9/10 — și nici nu se
        # sare tăcut (ar fi exact defectul reparat). Se numește, iar remediul e al contabilului.
        _blocante.append("Rapoarte Z validate în perioadă fără defalcare pe cote (bază + TVA pe cotă): %s. TVA-ul lor "
                         "nu se poate declara pe rândurile 9/10. Reintrodu raportul Z (import AMEF sau ruta "
                         "Raport Z), ca defalcarea să fie înregistrată." % ", ".join(str(x) for x in res.z_fara_cote))
    if _blocante:
        raise ValueError("D300 nu se poate genera: " + " ".join(_blocante))
    res.avertismente.extend(_avertismente_marja(res))
    # POARTA A DOUA CALE (gard de continut, 05.08.2026): reconciliere pe totaluri dintr-un
    # recalcul INDEPENDENT al liniilor brute. Divergenta = eroare vizibila care numeste ambele
    # valori; NU repara tacit. Vezi core/d300_reconciliere.py + GARZI cat.4 (limita declarata).
    # [Task4 CR-5/T8] OGLINDA rd.12<->rd.25 (DUK V19/V20, neimpusa de validatorul instalat; reconcilierea
    # a-doua-cale sare randurile manuale) - poarta pe totaluri inainte de reconciliere si build_xml.
    _oglinda_r12_r25(res)
    # [17.5-W, AC184] rapoartele Z cu nota în ciornă NU intră în decont (regula de calcul rămâne: numai Z validat); decontul spune ce îi lipsește,
    # ca PRIM avertisment (textul și fereastra: `coada_api`, aceleași ca la refuzul depunerii)
    from core import coada_api as _coada
    _av_z = _coada.avertisment_rapoarte_z_decont(conn, schema, perioada)
    if _av_z:
        res.avertismente.insert(0, _av_z)
    from core.d300_reconciliere import verifica_reconciliere
    verifica_reconciliere(conn, perioada, res, manual)
    _xml = build_xml(res)
    from core.reconciliere_emis import verifica_total_plata_a as _vte
    _vte("d300", _xml, res.total_plata_a)   # poarta pe ARTEFACT: totalPlata_A parsat din emis == res
    # [zero_base_v1 10.08.2026] Decont pe zero care POATE fi defect != nil legal: R tot zero DAR facturi in
    # perioada (necontabilizate / TVA la incasare nedecontata) -> semnaleaza (NU blocheaza; nil-ul e legal).
    if not any(res.R.values()):
        from core import common as _c
        _inc, _sf = _c.fereastra_tva(perioada, _c.perioada_tva_tip(prof))
        with conn.cursor() as _cur:
            _nf = _repo.select_facturi_5(_cur, _nsf, _inc, _sf)[0]
        # [zero_base_v1 extins B1] Decont complet gol -> NU XML gol tacit: afirmatie EXPLICITA surfatata
        # (flag res.nula_asumata + mesaj). Acopera si cazul FARA nicio factura (un platitor depune nul pe
        # luna fara activitate) - depunerea NU se refuza, dar nulul e ASUMAT explicit.
        res.nula_asumata = True
        if _nf:
            res.avertismente.append(
                "Declarație nulă asumată: niciun rând declarat, dar există %s (rezultat TVA zero) în "
                "perioadă (posibil necontabilizate sau TVA la încasare nedecontată) — confirmă că nu lipsesc date." % _cate(_nf, "factură contabilizabilă", "facturi contabilizabile"))
        else:
            res.note_rezultat.append(
                "Declarație nulă asumată: nicio factură în perioadă și niciun rând declarat. Un plătitor "
                "depune nul pe luna fără activitate — depunerea nu se refuză, dar nulul e afirmat explicit.")
    return _xml, res
