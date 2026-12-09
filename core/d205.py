# -*- coding: utf-8 -*-
"""core/d205.py — D205 (Declaratie informativa privind impozitul retinut la sursa
si castigurile/pierderile realizate, pe beneficiari de venit).

REFACUT DE LA ZERO 16.07.2026, din ANAF structura D205 (OPANAF 102/2025)
(structura_D205_2025_120226.pdf, modif. 12.02.2026), citita INTEGRAL (461 linii,
dupa o prima incercare care citise doar primele ~180 si a ratat atributele reale
ale sect_II/benef - gasite mai departe in document).

Structura reala:
  <declaratie205 luna="12" an="AAAA" d_rec="0/1" cui="..." nume_declar="..."   (d_rec: core.rectificativa, C77)
                 prenume_declar="..." functie_declar="..." den="..." adresa="..."
                 totalPlata_A="...">
    <sect_II tip_venit="25" nrben="N" Tcastig="..." Tpierd="..." T_VB="..."
             T_GAR="..." Tbaza="..." Timp="...">   (1 per tip_venit, 1-n aparitii)
      <benef categ="1.a" nume1="..." rezid="1" cif="..." tip_plata="2"
             castig1/divid_D1="..." pierdere1/divid_P1="..." baza1="..."
             imp1="..."/>   (1-n aparitii)
    </sect_II>
  </declaratie205>

Reguli de calcul (din ANAF structura D205 (OPANAF 102/2025)):
  Tcastig = SUMA(castig1) pt. beneficiarii cu tip_venit1=25
  Tpierd  = SUMA(pierdere1) pt. beneficiarii cu tip_venit1=25
  Tbaza   = SUMA(baza1) pt. toti beneficiarii sectiunii
  Timp    = SUMA(imp1) pt. toti beneficiarii sectiunii
  nrben   = COUNT(beneficiari) din sectiune

tip_venit pt. DIVIDENDE = 08 (nomenclator ANAF "08 1.a) venituri din dividende"); codul emite
08. "25" (castiguri din aurul de investitie) intr-o versiune veche a acestui comentariu era
GRESIT (comentariu-credinta, infirmat la audit tura 25). Tcastig/Tpierd se aduna doar pt.
beneficiarii cu tip_venit1=25 (castiguri), deci = 0 pt. o declaratie de dividende.

DIVIDENDE distribuite vs. platite (col. 7.V divid_D / 8.V divid_P din structura ANAF, rand
39.a/39.b): contul 457 "Dividende de plata" e bifunctional. CREDIT 457 = dividend DISTRIBUIT
(se creeaza datoria: 117/121 = 457) -> divid_D. DEBIT 457 = dividend PLATIT (se stinge datoria:
457 = 5121/446) -> divid_P. [lotul 10, decizia Costin A, verbatim in DECIZII] „Varianta 2: D205 include și dividendele
distribuite neplătite la 31.12, pe anul distribuirii, cu impozitul datorat” — baza1/imp1 = distribuirile ANULUI cu impozitul
lor (platite sau nu la 31.12), divid_P = platile anului; un dividend distribuit intr-un an si platit in anul urmator apare in
anul platii numai la divid_P (baza si impozitul 0). Temeiul si incadrarea pe coloane: antetul `core/dividende_curs.py`
(OPANAF 179/2022 anexa 1 cap.II pct.9; CF art.97 alin.(7)). Supersedeaza regula veche „baza1 = platit, divid_D >= divid_P”.

Rezid (col. 2 Rezident/Nerezident, rand 32) se DERIVA din identitate: CNP romanesc valid ->
Rezid=1 (rezident); NIF strain / pasaport / cod invalid -> Rezid=2 (nerezident). Pentru
DIVIDENDE (tip_venit1=08) validatorul oficial admite DOAR Rezid=1 (DUK regula R32: Rezid=2 e
permis doar pentru tip_venit1 in (04,16,18,25,26,27,28,29,30)); dividendele catre nerezidenti
se declara pe D207, nu pe D205. Un beneficiar nerezident de dividende e REFUZAT la generare.
statR/cifS raman goale pentru rezidenti (cifS=null la Rezid=1); pentru un nerezident structura
cere Stat_R (DUK regula R33), camp inexistent în tabelul `asociati` (vezi build_xml).
"""
from __future__ import annotations

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Declarație informativă privind impozitul reținut la sursă și câștigurile/pierderile din investiții, pe beneficiari de venit'

from core.common import text_anaf as _t, cheie_manual, LIMITE_TEXT_ANAF as _LIM  # limite text per-camp (03.08.2026)
from core.identitate import valideaza_cui, valideaza_cnp  # T1: checksum CUI/CNP pre-DUK, read-only (LEAF, fara import circular)
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from datetime import date as _dt_date
from core import repo_d205 as _repo

NS = "mfp:anaf:dgti:d205:declaratie:v3"


def _esc(v):
    from xml.sax.saxutils import quoteattr
    return quoteattr(str(v if v is not None else ""))


def _i(x):
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _cnp_rezident(cif):
    """CNP romanesc de PERSOANA REZIDENTA (structural): exact 13 cifre, cu prima cifra (S = sex/
    secol) in 1..8. 1-6 = cetateni romani; 7,8 = persoane straine cu RESEDINTA in Romania (deci
    rezidenti fiscal). Prima cifra 9 = persoana fizica straina (nerezident); pasaport / NIF de
    nerezident = non-numeric sau lungime <> 13 -> NU e CNP de rezident.

    NU se verifica cifra de control aici INTENTIONAT: validarea cifR (checksum CNP/NIF) e treaba
    validatorului ANAF (structura: 'Verificare cifR ... ERR campul 4.CNP/NIF invalid'); pentru
    DERIVAREA rezidentei e nevoie doar de distinctia CNP-de-rezident vs. cod-de-nerezident, iar un
    checksum strict ar respinge inutil CNP-uri de test cu control fictiv (care oricum sunt prinse
    de DUK)."""
    d = "".join(ch for ch in str(cif or "") if ch.isdigit())
    return len(d) == 13 and d[0] in "12345678"


def _rezid(cif):
    """Rezidenta beneficiarului DERIVATA din identitate (nu hardcodata): CNP romanesc de rezident
    -> '1' (rezident); orice altceva (CNP cu prima cifra 9, NIF strain, pasaport, cod cu lungime
    gresita) -> '2' (nerezident)."""
    return "1" if _cnp_rezident(cif) else "2"


@dataclass
class Beneficiar:
    categ: str
    nume1: str
    cif: str
    baza1: int = 0
    imp1: int = 0
    castig1: int = 0
    pierdere1: int = 0
    divid_d: int = 0   # 7.V divid_D dividend DISTRIBUIT (Σ credit 457)
    divid_p: int = 0   # 8.V divid_P dividend PLATIT (Σ debit 457)
    tip_plata: str = "2"
    rezid: str = "1"


@dataclass
class RezultatD205:
    an: int
    prof: dict = field(default_factory=dict)
    beneficiari: list = field(default_factory=list)
    total_plata_a: int = 0
    avertismente: list = field(default_factory=list)
    # [lotul 11, C77] rectificativa: `core.rectificativa.aplica` (d_rec în XML, textul de pe ecran, depunerea pe care s-a sprijinit)
    d_rec: int = 0
    rectificativa: object = None
    depunere_anterioara_nr: object = None


def calcul_d205(prof, an, beneficiari):
    """`beneficiari` = [{categ, nume, cif, baza?, imp?, castig?, pierdere?, divid_d?, divid_p?}].

    divid_d/divid_p = dividend distribuit/platit (tip_venit1=08). COMPAT: daca apelantul da doar
    castig/pierdere (forma dict veche, unde 'castig' purta suma bruta a dividendului), divid_d
    cade pe castig si divid_p pe pierdere - astfel golden vechi (divid_D=castig) ramane valid."""
    benef = []
    total_imp = 0
    for b in beneficiari or []:
        baza = _i(b.get("baza", 0))
        imp = _i(b.get("imp", 0))
        castig = _i(b.get("castig", 0))
        pierdere = _i(b.get("pierdere", 0))
        divid_d = _i(b.get("divid_d", b.get("castig", 0)))
        divid_p = _i(b.get("divid_p", b.get("pierdere", 0)))
        if (baza <= 0 and imp <= 0 and castig <= 0 and pierdere <= 0
                and divid_d <= 0 and divid_p <= 0):
            continue
        benef.append(Beneficiar(
            categ=str(b["categ"]), nume1=str(b.get("nume", "")).strip(),
            cif=str(b.get("cif", "")).strip(), baza1=baza, imp1=imp,
            castig1=castig, pierdere1=pierdere, divid_d=divid_d, divid_p=divid_p,
            tip_plata=str(b.get("tip_plata", "2"))))
        total_imp += imp
    # totalPlata_A = checksum ANAF (OPANAF 102/2025): nrben+Tcastig+Tpierd+T_VB+T_GAR+Tbaza+Timp.
    # La dividende (tip_venit 08) Tcastig/Tpierd/T_VB/T_GAR=0 (niciun tip_venit1=25), deci
    # checksum = nrben+Tbaza+Timp. SURSA UNICA (aliniat la d100 R11b): calcul_d205 il calculeaza,
    # build_xml il EMITE din res.total_plata_a - res.total_plata_a == totalPlata_A emis, mereu.
    _nrben = len(benef)
    _Tbaza = sum(b.baza1 for b in benef)
    _Timp = sum(b.imp1 for b in benef)
    _checksum = _nrben + _Tbaza + _Timp
    return RezultatD205(an=an, prof=prof, beneficiari=benef, total_plata_a=_checksum)


def erori_generare(prof):
    erori = []
    if not (prof.get("cui") or "").strip():
        erori.append("Lipsă CUI (obligatoriu).")
    if not (prof.get("nume") or "").strip():
        erori.append("Lipsă denumire firmă (obligatorie).")
    if not (prof.get("adresa") or "").strip():
        erori.append("Lipsă adresă domiciliu fiscal (obligatorie).")
    from core.firma_profil_api import erori_declarant as _ed   # [R101] sursa unica
    erori += _ed(prof)
    return erori


def build_xml(res):
    prof = res.prof
    if not res.beneficiari:
        raise ValueError("D205 fără niciun beneficiar de venit - nu se generează "
                         "declarație fără conținut.")

    # c2 (T1 - CATALOG_INVALIDITATE.md): CUI platitor pre-validat pe CIFRA DE CONTROL, nu doar
    # non-gol (erori_generare verifica doar non-gol). Un CUI cu control gresit / lungime gresita
    # era emis TACIT si respins abia de DUK (atribut "cui: CUI invalid"; structura ANAF rând 9
    # "Verificare cui" -> "ERR - CIF platitor de venit invalid"). valideaza_cui = validatorul
    # canonic OFFLINE (core.identitate), refolosit read-only.
    _ok_cui, _motiv_cui = valideaza_cui(prof.get("cui"))
    if not _ok_cui:
        raise ValueError(
            "D205: CUI plătitor %s invalid (%s) - se corectează, nu se emite declarație respinsă "
            "de ANAF (validarea DUK de atribut 'cui: CUI invalid'; structura ANAF rând 9 "
            "'Verificare cui')." % (
                "".join(ch for ch in str(prof.get("cui") or "") if ch.isdigit()) or "-", _motiv_cui))

    # Campuri OBLIGATORII pe beneficiar in structura ANAF (anaf_surse/d205_struct_anaf.txt):
    # cifR "4.CNP/NIF din Romania" N(13) DA (rand 34, "ERR - ... necompletat"; DUK: "cifR:
    # atribut prezent dar vid nepermis") si den1 "1.Nume ... / Denumire" C(100) DA (rand 31).
    # Un asociat cu cota>0 si dividende dar fara CNP (asociati.cnp NULL) ar emite cifR="" ->
    # declaratie respinsa de ANAF. Refuzam la generare, nu producem un XML invalid.
    for b in res.beneficiari:
        if not any(ch.isdigit() for ch in (b.cif or "")):
            raise ValueError(
                "D205: beneficiarul %r are CNP/NIF (cifR) necompletat - câmp "
                "obligatoriu N(13) în structura ANAF; declarația ar fi respinsă "
                "de validator." % (b.nume1 or "necunoscut"))
        if not (b.nume1 or "").strip():
            raise ValueError(
                "D205: beneficiarul cu CNP %s are numele (den1) necompletat - "
                "câmp obligatoriu în structura ANAF."
                % "".join(ch for ch in b.cif if ch.isdigit()))
        # Rezid (rand 32) DERIVAT din identitate, NU hardcodat "1". Pentru dividende
        # (tip_venit1=08) validatorul admite DOAR Rezid=1 (DUK regula R32: Rezid=2 e permis
        # doar pentru tip_venit1 in (04,16,18,25,26,27,28,29,30)). Un beneficiar de dividende
        # fara CNP romanesc valid = nerezident -> se declara pe D207, NU pe D205. In plus,
        # DUK regula R33 cere Stat_R pentru Rezid=2 (camp inexistent în tabelul `asociati`).
        b.rezid = _rezid(b.cif)
        if b.rezid != "1":
            raise ValueError(
                "D205: beneficiarul %r (CNP/NIF %s) nu are CNP românesc valid, deci e nerezident. "
                "Dividendele plătite nerezidenților nu se declară pe D205 (DUK regula R32 admite "
                "nerezidenți numai la tipurile de venit 04, 16, 18, 25-30), ci pe D207. În plus, "
                "DUK regula R33 cere statul de rezidență, pe care fișa asociatului nu îl are." % (
                    b.nume1 or "necunoscut",
                    "".join(ch for ch in (b.cif or "") if ch.isdigit()) or "-"))

        # c1 (T1): beneficiar REZIDENT (CNP-shaped, rezid==1) - checksum CNP pre-validat. _rezid()
        # stabileste DOAR forma (13 cifre, prima 1-8); un CNP cu cifra de control gresita trecea
        # TACIT si era respins abia de DUK (R29: "cif1(...) este invalid"). valideaza_cnp =
        # validatorul canonic (core.identitate), refolosit read-only. NU inlocuieste refuzul de
        # nerezident de mai sus (prefix-9 / cod strain) - il COMPLETEAZA cu checksum-ul rezidentilor.
        _ok_cnp, _motiv_cnp = valideaza_cnp("".join(ch for ch in (b.cif or "") if ch.isdigit()))
        if not _ok_cnp:
            raise ValueError(
                "D205: beneficiarul %s are CNP invalid (%s: %s) - se corectează, nu se emite "
                "declarație respinsă de ANAF (DUK regula R29)." % (
                    b.nume1 or "necunoscut",
                    "".join(ch for ch in (b.cif or "") if ch.isdigit()), _motiv_cnp))

    # c3 (T1): (tip_venit1+cifR) trebuie UNIC (structura ANAF "Validari suplimentare" pct.2
    # "unicitate (tip_venit1+cifR) pt. tip_venit1#25"; DUK regula R41b: "combinatia 08_<cnp> nu
    # este unica"). Doi asociati cu acelasi CNP (toti tip_venit1=08) colapsau pe cheia cif in
    # reconciliere (dict pe cif) si scapau nedetectati -> respinsi abia de DUK. Hard-block care
    # numeste CNP-ul, inainte de emitere.
    _cifr_vazute = set()
    for _b in res.beneficiari:
        _cheie_cifr = "".join(ch for ch in (_b.cif or "") if ch.isdigit())
        if _cheie_cifr in _cifr_vazute:
            raise ValueError(
                "D205: beneficiarul cu CNP %s apare de 2 ori la același tip de venit "
                "(DUK regula R41b). Comasează rândurile sau corectează CNP-ul." % _cheie_cifr)
        _cifr_vazute.add(_cheie_cifr)

    # Tcastig/Tpierd, conform formulei oficiale, se calculeaza DOAR din
    # beneficiarii cu tip_venit1=25 ("Tcastig = suma(castig1) pt. tip_venit1=25").
    # La tip_venit=08 (dividende), NICIUN beneficiar nu are tip_venit1=25, deci
    # Tcastig/Tpierd raman 0.
    nrben = len(res.beneficiari)
    Tcastig = 0
    Tpierd = 0
    T_VB = 0
    T_GAR = 0
    Tbaza = sum(b.baza1 for b in res.beneficiari)
    Timp = sum(b.imp1 for b in res.beneficiari)
    # totalPlata_A = suma(nrben)+suma(Tcastig)+suma(Tpierd)+suma(T_VB)+
    # suma(T_GAR)+suma(Tbaza)+suma(Timp) - formula EXACTA din ANAF structura D205 (OPANAF 102/2025)
    # (nu doar Timp, cum pusesem prima data - DUK regula R15 respinsese exact asta:
    # cerea 11001, primea 1000).
    # SURSA UNICA: checksum-ul e calculat in calcul_d205 si tinut in res.total_plata_a;
    # aici il EMITEM din res (nu-l recalculam independent - capcana latenta d100). Gardul
    # golden test_total_plata_a_res_egal_checksum_emis leaga res == header == nrben+Tbaza+Timp.
    total_control = res.total_plata_a

    H = ['<?xml version="1.0" encoding="UTF-8"?>']
    hdr = ('<declaratie205 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
           'xmlns="%s" xsi:schemaLocation="%s D205.xsd" '
           'luna="12" an="%d" d_rec="%d" '
           'nume_declar=%s prenume_declar=%s functie_declar=%s '
           'cui="%s" den=%s adresa=%s totalPlata_A="%d">'
           % (NS, NS, res.an, int(getattr(res, "d_rec", 0) or 0),   # [lotul 11, C77]
              _esc(_t(prof.get("declarant_nume"), _LIM["d205"]["nume_declar"])),   # [C69] fără implicit: `erori_declarant` a blocat deja lipsa
              _esc(_t(prof.get("declarant_prenume"), _LIM["d205"]["prenume_declar"])),
              _esc(_t(prof.get("declarant_functie"), _LIM["d205"]["functie_declar"])),  # C(50) ANAF (DUK: 51 respins)
              "".join(ch for ch in str(prof.get("cui") or "") if ch.isdigit()),
              _esc(_t(prof.get("nume"), _LIM["d205"]["den"])), _esc(_t(prof.get("adresa"), _LIM["d205"]["adresa"])), total_control))  # den C(200)/adresa C(1000) ANAF (DUK 201/1001 respinse)
    H.append(hdr)
    # sect_II se INCHIDE (linia 26 din ANAF structura D205 (OPANAF 102/2025)) INAINTE de <benef>
    # (linia 27) - sunt elemente FRATI, ambele copii ai radacinii, nu benef in
    # interiorul lui sect_II. Gresit prima data: pusesem benef in interiorul lui
    # sect_II. "sectiunea benef este gresit pozitionata" - eroarea validatorului
    # spunea exact asta.
    # tip_venit "08" = dividende (categ 1.a), NU "25" (alta categorie, unde
    # baza1/imp1 sunt interzise - R44/R45 respinsesera exact asta). Confirmat
    # din ANAF structura D205 (OPANAF 102/2025): "08 1.a) venituri din dividende".
    H.append('  <sect_II tip_venit="08" nrben="%d" Tcastig="%d" Tpierd="%d" '
             'T_VB="%d" T_GAR="%d" Tbaza="%d" Timp="%d"/>'
             % (nrben, Tcastig, Tpierd, T_VB, T_GAR, Tbaza, Timp))
    # den1 (nu nume1), cifR (nu cif), Rezid cu majuscula, tip_venit1 pe FIECARE
    # beneficiar, id_inreg secvential. "categ" NU e atribut valid - respins ca
    # necunoscut de validator; categoria (1.a) e implicita in tip_venit1=08.
    # La tip_venit1=08 se completeaza divid_D (dividend DISTRIBUIT, Σ credit 457) si
    # divid_P (dividend PLATIT, Σ debit 457) pe langa baza1/imp1 - confirmat din structura
    # ANAF (rand 39.a/39.b) si din formatul oficial de import: "categ(1.a),...,2,divid_D,
    # divid_P,baza,imp". Rezid emis din b.rezid (derivat), nu hardcodat.
    for idx, b in enumerate(res.beneficiari, start=1):
        H.append('  <benef id_inreg="%d" den1=%s tip_venit1="08" '
                 'Rezid="%s" cifR="%s" tip_plata="%s" '
                 'divid_D="%d" divid_P="%d" baza1="%d" imp1="%d"/>'
                 % (idx, _esc(_t(b.nume1, _LIM["d205"]["den1"])),  # den1 C(100) ANAF (DUK: 101 respins)
                    b.rezid,
                    "".join(ch for ch in b.cif if ch.isdigit()),
                    b.tip_plata, b.divid_d, b.divid_p, b.baza1, b.imp1))
    H.append("</declaratie205>")
    return "\n".join(H)


def _miscari(cur, _sf):
    """Mișcările de dividende din note (`select_dividende_miscari`) plus [lotul 10, decizia A — generalizarea pe clasă] soldul
    creditor 457 din balanța de deschidere (`select_457_preluat`, cheia `preluat` din `dividende_curs._transe`), cronologic; la aceeași
    dată, soldul de deschidere înaintea notelor."""
    prel = [{"data": r["data"], "preluat": r["preluat"]} for r in _repo.select_457_preluat(cur, _sf)]
    return sorted(prel + list(_repo.select_dividende_miscari(cur, _sf)), key=lambda m: (m["data"], "preluat" not in m))


def pull(conn, schema, perioada):
    """Profil + asociatii cu cota>0 + dividende din note VALIDATE: anualele pe 457 si [lotul 10, deficienta 431] interimarele pe
    456 (din 463), atribuite FIFO plata->distribuire (`dividende_curs._transe`), in anul perioadei:
      total_distribuit = distribuirile anului (credit 457 / 463 = 456), fara partea compensata cu interimarele -> divid_D si baza1
      total_platit     = platile anului (debit 457 / 456 = 512x, 531x, 446) -> divid_P
      impozit_ponderat = impozitul pe distribuirile anului, cu cota de la data fiecareia -> imp1 ([lotul 10, decizia A])
    Intoarce (prof, asoc, total_distribuit, total_platit, impozit_ponderat)."""
    import psycopg2.extras as _E
    from core import common as _c
    from core import dividende_curs as _dc
    _inc, _sf = perioada.interval()
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        prof = _repo.select_firma_profil(cur) or {}
        if prof.get("oras"):
            prof["adresa"] = " ".join(x for x in
                (prof.get("adresa"), prof.get("oras"), prof.get("judet")) if x)
        asoc = _repo.select_asociati(cur)
        # [A6] Impozitul PONDERAT pe rata fiecărei distribuiri (cota după data distribuirii, art.VII Legea 141/2025), nu 16%
        # aplicat pe tot ce s-a plătit în an. Mișcările din tot registrul (inclusiv distribuiri din ani anteriori), atribuite
        # FIFO plată->distribuire în modulul neutru.
        miscari = _miscari(cur, _sf)
    impozit_ponderat, platit, distribuit = _dc.impozit_ponderat(
        miscari, perioada.an, lambda d: _c.cota("impozit_dividend", d)[0])
    return prof, asoc, _i(distribuit), _i(platit), impozit_ponderat


def pull_beneficiari(conn, schema, perioada):
    """[lot 19 pct.4e, 02.10.2026] (prof, beneficiari) — beneficiarii AUTOMAȚI ai D205, SURSA UNICĂ (generatorul și
    `control_incrucisat` o consumă; înainte derivarea era copiată în ambele). Fiecare tranșă plătită în an se împarte
    după structura asociaților de la DATA DISTRIBUIRII ei, nu după cotele de azi: Legea 31/1990 art.67 alin.(2) —
    „Dividendele se distribuie asociaților proporțional cu cota de participare la capitalul social vărsat”; alin.(6) —
    „Dividendele care se cuvin după data transmiterii acțiunilor aparțin cesionarului”. Structurile anterioare vin din
    `asociati_istoric` (cesiuni înregistrate cu data lor); fără istoric, rezultatul e cel de dinainte (total × cotă).
    Impozitul rămâne pe rata de la data distribuirii (A6, art.VII Legea 141/2025)."""
    import psycopg2.extras as _E
    from core import common as _c
    from core import dividende_curs as _dc
    prof, asoc, total_distribuit, total_platit, _imp = pull(conn, schema, perioada)
    if total_platit <= 0 and total_distribuit <= 0:   # [lotul 10, decizia A] și distribuitele neplătite la 31.12
        return prof, []
    _inc, _sf = perioada.interval()
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        istoric = _repo.select_asociati_istoric(cur)
        miscari = _miscari(cur, _sf)
    if not asoc and not istoric:
        return prof, []
    struct = _dc.structura_la([(a["nume"], a.get("cnp"), a.get("cota_beneficii", a["cota"])) for a in asoc],   # [17.5-K1, AC502]
                              [(r["cnp"], r["nume"], r.get("cota_beneficii", r["cota"]), r["valabil_pana_la"]) for r in istoric])
    pe = _dc.atribuie_pe_asociati(miscari, perioada.an, lambda d: _c.cota("impozit_dividend", d)[0], struct)
    ordine = [str(a.get("cnp") or "") for a in asoc]
    ordine += sorted((k for k in pe if k not in ordine), key=lambda k: str(pe[k]["nume"] or ""))
    beneficiari = []
    for cnp in ordine:
        r = pe.get(cnp)
        if not r:
            continue
        platit = _i(r["platit"])
        distribuit = _i(r["distribuit"])
        if platit > 0 or distribuit > 0:
            # [lotul 10, decizia Costin A] baza1/imp1 = distribuirile ANULUI cu impozitul datorat, plătite sau nu la 31.12 (OPANAF
            # 179/2022 anexa 1 cap.II pct.9: „Impozitul aferent dividendelor distribuite, dar care nu au fost plătite [...] se cuprinde în
            # declaraţia aferentă perioadei în care s-a aprobat distribuirea dividendelor”); divid_P = plățile anului. Un dividend
            # distribuit într-un an anterior și plătit acum: numai divid_P, baza și impozitul 0 (declarate în anul distribuirii).
            beneficiari.append({"categ": "1.a", "nume": r["nume"], "cif": cnp, "baza": distribuit,
                                "imp": _i(r["impozit"]), "castig": 0, "pierdere": 0,
                                "divid_d": distribuit, "divid_p": platit, "tip_plata": "2"})
    return prof, beneficiari


#: [lotul 10, deficiența 431] prefixul refuzului fără beneficiari (gardul `test_mutant_zero` îl caută: „beneficiar”)
FARA_BENEFICIARI = "D205 pe %d fără niciun beneficiar de venit"


def motiv_fara_beneficiari(conn, schema, perioada):
    """[lotul 10, deficiența 431] De ce D205 n-are beneficiari — cauza reală, în ordinea comenzii Costin („mesajul de refuz trimite
    la ce lipsește”): (1) firma n-are asociați -> Date firmă → Asociați; (2) note de dividende nevalidate în an -> le numește, cu
    data și suma, și trimite la Registrul jurnal; (3) niciun dividend distribuit sau plătit în an. [lotul 10, decizia Costin A] Fostul
    caz „distribuite și neplătite în an” nu mai e motiv de refuz: D205 le cuprinde pe anul distribuirii, cu impozitul datorat. Textul
    nu conține coduri interne. Întoarce `RefuzGenerare` (textul + notele de deschis / ecranul „date_firma”), pe care `genereaza` îl
    ridică."""
    import psycopg2.extras as _E
    from core import eticheta_nota as _et
    from core.pdf_util import bani as _bani
    an = perioada.an
    cap = FARA_BENEFICIARI % an
    _inc, _sf = perioada.interval()
    _p, asoc, _dist, _pl, _imp = pull(conn, schema, perioada)
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        istoric = _repo.select_asociati_istoric(cur)
        ciorne = _repo.select_note_dividende_nevalidate(cur, _inc, _sf)
        etichete = dict(_et.note(cur, "", [r["id"] for r in ciorne]))
    from core.erori import RefuzGenerare
    if not asoc and not istoric:
        return RefuzGenerare(cap + ": firma nu are asociați înregistrați. Adaugă asociații și cotele lor în Date firmă → Asociați; nota "
                             "de dividende împarte dividendul pe asociați, iar D205 preia dividendele din notele validate.", ecran="date_firma",
                             camp_ecran="as-adauga")
    if ciorne:
        lista = "; ".join("nota de dividende %s (%s lei) e %s" % (
            etichete.get(r["id"]) or "", _bani(r["suma"]), "ciornă" if r["status"] == "ciorna" else "nevalidată")
            for r in ciorne)
        return RefuzGenerare(cap + ": %s. D205 preia numai notele validate: %s în Registrul jurnal, apoi generează din nou."
                             % (lista, "valideaz-o" if len(ciorne) == 1 else "validează-le"),
                             note=[{"nota_id": r["id"], "eticheta": etichete.get(r["id"]) or "", "data": str(r["data"])[:10]}
                                   for r in ciorne])
    return RefuzGenerare(cap + ": în %d nu există dividende distribuite sau plătite în notele validate (conturile 457 / 456). Dacă firma "
            "a distribuit dividende, înregistrează nota din Operațiuni speciale → Decontări asociați." % an)


def dividende_preluate(conn, an):
    """[lotul 10, decizia Costin B, verbatim în DECIZII] „Da, cu completare manuală” — la o firmă preluată în cursul anului `an`,
    dividendele plătite (rulajul DEBITOR al lui 457) sau distribuite (rulajul CREDITOR) între 1 ianuarie și data preluării există numai
    în balanța de deschidere (`rulaje_preluate.preluate`, rulajele anului fără soldul inițial), fără note și fără beneficiari.
    {"ref": data preluării, "platit": Decimal, "distribuit": Decimal} sau None (nicio mișcare 457 preluată pe `an`)."""
    from core import rulaje_preluate as _rp
    with conn.cursor() as cur:
        p = _rp.preluate(cur, "", an)
    if not p:
        return None
    pl = sum((v["rul_d"] for c, v in p["conturi"].items() if str(c).startswith("457")), Decimal(0))
    di = sum((v["rul_c"] for c, v in p["conturi"].items() if str(c).startswith("457")), Decimal(0))
    return {"ref": p["ref"], "platit": pl, "distribuit": di} if (pl > 0 or di > 0) else None


def _ce_preluate(prel):
    """„dividende plătite înainte de preluare (5.000,00 lei) [și dividende distribuite înainte de preluare (… lei)]”."""
    from core.pdf_util import bani as _bani
    ce = []
    if prel["platit"] > 0:
        ce.append("dividende plătite înainte de preluare (%s lei)" % _bani(prel["platit"]))
    if prel["distribuit"] > 0:
        ce.append("dividende distribuite înainte de preluare (%s lei)" % _bani(prel["distribuit"]))
    return " și ".join(ce)


def motiv_preluate(an, prel):
    """Textul faptului „D205 datorat” pentru dividendele din balanța de deschidere (`dividende_preluate`), în cuvintele comenzii
    Costin: „dividende plătite înainte de preluare, din balanța de deschidere — beneficiarii se completează manual în D205”."""
    return "%s, din balanța de deschidere — beneficiarii se completează manual în D205" % _ce_preluate(prel)


def motiv_datorat(conn, an):
    """[lotul 10, deciziile Costin A și B] De ce se datorează D205 pe `an` — textul faptului pentru controlul fiscal
    (`control_incrucisat.dividende_distribuite`), din ACEEAȘI citire ca generatorul (`_miscari` + `dividende_curs`), sau None.
    Se datorează pentru dividendele distribuite în an (plătite sau nu la 31.12 — decizia A), pentru cele plătite în an (și cele
    distribuite într-un an anterior: rândul lor de „plătite”) și, la firma preluată în an, pentru dividendele din balanța de
    deschidere (decizia B, `dividende_preluate`)."""
    import psycopg2.extras as _E
    from core import common as _c
    from core import dividende_curs as _dc
    from core.pdf_util import bani as _bani
    _sf = _dt_date(an + 1, 1, 1)
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        miscari = _miscari(cur, _sf)
    _imp, platit, distribuit = _dc.impozit_ponderat(miscari, an, lambda d: _c.cota("impozit_dividend", d)[0])
    ce = []
    if _i(distribuit) > 0:
        ce.append("dividende distribuite în %d (%s lei)" % (an, _bani(distribuit)))
    if _i(platit) > 0:
        ce.append("dividende plătite în %d (%s lei)" % (an, _bani(platit)))
    prel = dividende_preluate(conn, an)
    if prel:
        ce.append(motiv_preluate(an, prel))
    return "; ".join(ce) or None


def refuz_preluate(an, prel):
    """[lotul 10, decizia Costin B] Refuzul generării automate a D205 pe anul preluării când balanța de deschidere are mișcări pe 457:
    iConta.eu nu are notele lor, deci nici beneficiarii; o declarație generată numai din notele de după preluare ar fi incompletă."""
    from core.erori import RefuzGenerare
    from core.pdf_util import data_ro as _dr
    return RefuzGenerare(
        "D205 pe %d: %s, din balanța de deschidere la %s. iConta.eu nu are notele acestor dividende, deci nici împărțirea lor pe "
        "asociați. Completează beneficiarii manual în D205 — pentru fiecare asociat: numele, CNP-ul, dividendele distribuite și plătite "
        "în %d, baza și impozitul — inclusiv dividendele din notele de după preluare." % (an, _ce_preluate(prel), _dr(prel["ref"]), an))


#: [lotul 11, decizia Costin 10.3, verbatim în DECIZII „Comanda 10.3” pct.4] „D205 pe anii depuși după regula veche: fără
#: rectificative.” Regula nouă (lotul 10, decizia A: dividendele distribuite și neplătite la 31.12 intră pe anul distribuirii, cu
#: impozitul lor) a intrat în aplicație la publicarea lotului 10 — restartul din 21.10.2026 16:24:12, ora României (DECIZII „Comanda
#: 10.3” pct.1, commitul 22c71846). O D205 depusă prin iConta.eu înainte de clipa asta e făcută după regula veche („baza1 = plătit”).
REGULA_DISTRIBUIT_PUBLICATA_LA = "2026-10-21T16:24:12+03:00"


def depusa_regula_veche(conn, schema, an):
    """Data primei D205 pe `an` depuse prin iConta.eu înainte de `REGULA_DISTRIBUIT_PUBLICATA_LA` (deci după regula veche), sau None."""
    from datetime import datetime as _dtm
    if conn is None or not schema:
        return None
    with conn.cursor() as cur:
        prima = _repo.select_prima_depunere_iconta(cur, schema, an)
    return prima if (prima is not None and prima < _dtm.fromisoformat(REGULA_DISTRIBUIT_PUBLICATA_LA)) else None


def refuz_regula_veche(an, depusa_la):
    """Refuzul oricărei D205 noi pe un an depus după regula veche (decizia Costin 10.3: fără rectificative), cu motivul numit."""
    from core.erori import RefuzGenerare
    from core.pdf_util import data_ro as _dr
    from zoneinfo import ZoneInfo as _ZI
    return RefuzGenerare(
        "D205 pe %d e depusă prin iConta.eu la %s, după regula de atunci: baza și impozitul pe dividendele plătite în an. Regula de acum "
        "(dividendele distribuite în an, plătite sau nu la 31.12, cu impozitul lor) se aplică numai anilor nedepuși: pentru anii "
        "depuși după regula veche nu se face rectificativă (decizia din 21.10.2026), deci iConta.eu nu mai generează D205 pe %d."
        % (an, _dr(depusa_la.astimezone(_ZI("Europe/Bucharest")) if getattr(depusa_la, "tzinfo", None) else depusa_la), an))


def completata_manual(conn, schema, an):
    """[lotul 11, decizia Costin 10.3 „Semaforul D205 numără 457 preluat ca incomplet până la completarea manuală”] D205 pe `an` e
    completată: depusă (orice sursă) sau în coadă cu beneficiarii scriși manual (`repo_d205.select_d205_completata`)."""
    from core.coada_api import STARI_ACTIVE
    with conn.cursor() as cur:
        return _repo.select_d205_completata(cur, schema, an, STARI_ACTIVE)


def motiv_incomplet_preluate(an, prel):
    """Textul semaforului pentru D205 datorată pe anul preluării, din balanța de deschidere, încă necompletată manual."""
    return ("D205 pe %d — incompletă până la completarea manuală: %s, din balanța de deschidere. iConta.eu nu are notele lor, deci "
            "nici beneficiarii; se completează manual în D205." % (an, _ce_preluate(prel)))


_CAMPURI_BENEF = ("den1", "tip_plata", "divid_D", "divid_P", "baza1", "imp1")


def pozitii_depuse(xmls):
    """[lotul 11, C77] Pozițiile D205 în vigoare după depunerile anului, în ordinea lor: {(tip_venit1, cifR): {den1, tip_plata, divid_D,
    divid_P, baza1, imp1}}. Prima depunere e completă; o rectificativă cuprinde numai pozițiile corectate (OPANAF 179/2022 anexa 3
    pct.I.5.2), deci fiecare o suprascrie pe a ei. O poziție adusă la zero rămâne în stare, cu zero."""
    import xml.etree.ElementTree as _ET
    stare = {}
    for x in xmls:
        root = _ET.fromstring(x.encode("utf-8") if isinstance(x, str) else x)
        for el in root.iter():
            if el.tag.rsplit("}", 1)[-1] != "benef":
                continue
            a = el.attrib
            stare[(a.get("tip_venit1", ""), "".join(ch for ch in a.get("cifR", "") if ch.isdigit()))] = {
                k: (a.get(k, "") if k in ("den1", "tip_plata") else int(a.get(k) or 0)) for k in _CAMPURI_BENEF}
    return stare


def pozitii_corectate(stare, beneficiari):
    """[lotul 11, C77] Rectificativa D205 față de pozițiile în vigoare (`pozitii_depuse`): pozițiile noi sau cu altă valoare, plus
    pozițiile declarate care nu mai există, cu col. 7-10 pe zero (OPANAF 179/2022 anexa 3 pct.I.5.3 lit.a): „se vor înscrie datele de
    identificare ale beneficiarului de venit din declaraţia iniţială, iar la col. 7 - 10 se va înscrie cifra "0" (zero)”). [Beneficiar]."""
    noi, vazute = [], set()
    for b in beneficiari:
        cheie = ("08", "".join(ch for ch in (b.cif or "") if ch.isdigit()))
        vazute.add(cheie)
        acum = {"den1": b.nume1, "tip_plata": b.tip_plata, "divid_D": b.divid_d, "divid_P": b.divid_p, "baza1": b.baza1, "imp1": b.imp1}
        vechi = stare.get(cheie)
        if vechi is None or any(vechi[k] != acum[k] for k in ("divid_D", "divid_P", "baza1", "imp1", "tip_plata")):
            noi.append(b)
    for cheie, v in stare.items():
        if cheie not in vazute and cheie[0] == "08" and any(v[k] for k in ("divid_D", "divid_P", "baza1", "imp1")):
            noi.append(Beneficiar(categ="1.a", nume1=v["den1"], cif=cheie[1], tip_plata=v["tip_plata"] or "2"))
    return noi


def _rectificativa_d205(conn, schema, an, res, bifata):
    """[lotul 11, C77] Peste o D205 înregistrată pe an, declarația devine rectificativă cu numai pozițiile corectate. Fără conținutul
    depunerilor (marcată „în afara iConta.eu” / de contabilul anterior / din istoric) pozițiile corectate nu se pot afla -> refuz numit
    (nu se trimite lista întreagă ca rectificativă). Bifată fără depunere înregistrată: lista din formular sunt pozițiile corectate."""
    from core import rectificativa as _rect
    from core.erori import RefuzGenerare
    st = _rect.stabileste(conn, schema, "d205", an, bifata=bifata)
    _rect.aplica(res, st)
    if not st.d_rec or st.dep is None:
        return res
    deps = st.dep["toate"]
    fara = [d for d in deps if not d.get("xml")]
    if fara:
        raise RefuzGenerare(
            "D205 pe %d e deja înregistrată: %s. Declarația rectificativă D205 cuprinde numai pozițiile corectate față de declarația inițială "
            "(OPANAF 179/2022, instrucțiunile formularului 205, pct.I.5.2), iar conținutul acelei declarații nu e în iConta.eu, deci "
            "pozițiile corectate nu se pot afla. Declarația rectificativă se completează manual în D205, numai cu beneficiarii corectați, bifând "
            "„rectificativă”." % (an, _rect.descriere_depunere(fara[-1])))
    noi = pozitii_corectate(pozitii_depuse([d["xml"] for d in deps]), res.beneficiari)
    if not noi:
        raise RefuzGenerare("D205 pe %d: nicio poziție nu diferă de %s — nu e nimic de rectificat." % (
            an, _rect.descriere_depunere(st.dep)))
    res.beneficiari = noi
    res.total_plata_a = len(noi) + sum(b.baza1 for b in noi) + sum(b.imp1 for b in noi)   # checksum-ul din calcul_d205, pe poziții
    return res


def genereaza(conn, schema, perioada, manual=None):
    """D205 anual (contract uniform A1). `manual` cu cheia 'beneficiari' suprascrie lista calculata
    automat din dividendele asociatilor (cota din tabelul `asociati`, sume din notele VALIDATE pe
    contul 457: divid_D=distribuit credit 457, divid_P=platit debit 457; impozit pe dividende
    PERIOD-AWARE - cota("impozit_dividend"): 10% pana in 2025, 16% de la 01.01.2026 (Legea
    141/2025, CF art.97). Foloseste perioada.an."""
    manual = dict(cheie_manual(manual, "beneficiari", "d_rec"))
    from core import rectificativa as _rect
    _bifata = _rect.bifata({"d_rec": manual.pop("d_rec", 0)})   # [lotul 11, C77] bifa „rectificativă” din formular
    # [lotul 11, decizia Costin 10.3] anul depus după regula veche: nicio D205 nouă (nici automată, nici manuală) = nicio rectificativă
    _veche = depusa_regula_veche(conn, schema, perioada.an)
    if _veche:
        raise refuz_regula_veche(perioada.an, _veche)
    prof, beneficiari_auto = pull_beneficiari(conn, schema, perioada)

    erori = erori_generare(prof)
    if erori:
        raise ValueError(" ".join(erori))

    beneficiari = manual.get("beneficiari")
    if beneficiari is None:
        # [lotul 10, decizia Costin B] anul preluării cu dividende în balanța de deschidere -> numai beneficiari completați manual
        prel = dividende_preluate(conn, perioada.an)
        if prel:
            raise refuz_preluate(perioada.an, prel)
        beneficiari = beneficiari_auto

    if not beneficiari and manual.get("beneficiari") is None:
        # [lotul 10, deficiența 431] refuzul spune CAUZA și unde se repară, nu doar „fără beneficiar”
        raise motiv_fara_beneficiari(conn, schema, perioada)
    res = calcul_d205(prof, perioada.an, beneficiari)
    # POARTA A DOUA CALE (gard continut, 05.08.2026, pas 6/6): recalcul INDEPENDENT al bazei/
    # impozitului pe dividende din 457 (NU cross-check cu D100 = same-source trap).
    from core.d205_reconciliere import verifica_reconciliere as _vr205
    _vr205(conn, schema, perioada, res, manual)
    _rectificativa_d205(conn, schema, perioada.an, res, _bifata)   # [lotul 11, C77] după reconciliere: ea privește anul întreg
    xml = build_xml(res)
    from core.reconciliere_emis import verifica_total_plata_a as _vte
    _vte("d205", xml, res.total_plata_a)   # poarta pe ARTEFACT: totalPlata_A parsat din emis == res
    return xml, res
