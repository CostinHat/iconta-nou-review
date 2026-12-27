# -*- coding: utf-8 -*-
"""
core/control_incrucisat.py — verificare INCRUCISATA declaratie vs contabilitate.

Raspunde la intrebarea centrala a produsului: "ce declar la ANAF corespunde cu
ce am in evidenta?". Verificatoarele existente lucreaza IN INTERIORUL unei surse
(verificatoare.py pe balanta, control_fiscal_api pe termene); acesta compara INTRE surse.

PRINCIPII (stabilite 15.07.2026):
1. TREI stari, nu doua: verde (verificat, coerent), rosu (verificat, divergent),
   GRI (NU AM PUTUT verifica - lipsesc date). Un audit care nu poate spune "nu stiu"
   nu e audit; verdele tacit peste date lipsa e minciuna prin omisiune.
2. Fiecare constatare isi declara TEMEIUL si LIMITA (ce sursa, ce date, ce perioada).
3. Remediu in trei feluri:
   - executabil: cauza DOVEDITA mecanic -> se poate propune actiunea exacta
   - sugerat: cauza probabila -> omul verifica si confirma
   - investigatie: cauze multiple -> ce sa compare, FARA buton
   NICIODATA "ajusteaza contul ca sa dea verde": verdele se castiga prin adevar,
   nu prin cosmetizare. Un sistem care invata contabilul sa forteze semaforul e mai
   rau decat lipsa lui.

Regula fiscala: D300 se calculeaza pe FACTURILE lunii (fapt generator, art. 281 CF),
balanta pe INREGISTRARILE contabile. Divergenta apare cand facturi emise nu sunt
contabilizate. Nu e automat eroare - e semnal ca evidenta a ramas in urma.

Comparatie D112 (F162): totalurile DECLARATE se citesc din XML-ul generat
(angajatorA A_codOblig), NU dintr-o reagregare a salariatilor din pull(): generatorul
RECALCULEAZA cas/cass/impozit pe salariatii cu concediu medical (baza CM, OUG 158/2005)
si adauga suprataxa part-time separat. O reagregare ar fi o A TREIA cifra, care ar da
rosu fals exact pe cazurile grele. Ce parsam ESTE ce se depune.
  cod 602 (impozit)      <-> rulaj CREDIT 444
  cod 412 + 458 (CAS)    <-> rulaj CREDIT 4315   (458 = suprataxa part-time angajator,
  cod 432 + 459 (CASS)   <-> rulaj CREDIT 4316    contabilizata tot in 4315/4316 prin
  cod 480 (CAM)          <-> rulaj CREDIT 436     6451/6453 - vezi salarizare.py:161-163)
NEVERIFICAT: brutul (421). B_brutSalarii din D112 e baza de contributii, nu brut
contabil - pe lunile cu CM diverge legitim. Se declara ca limita, nu se falsifica.

Comparatie TVA:
  D300 R17_2 (colectata totala)      <->  rulaj CREDIT 4427 pe luna
  D300 R28_2 (deductibila dupa art.298; [17.5-K61] R27_2 numai la randurile fara R28)  <->  rulaj DEBIT  4426 pe luna

Regula EVIDENTA (15.07.2026): rulajele se citesc DOAR din note cu status='validata'.
Nota in ciorna e o PROPUNERE (nu a trecut patru-ochi), nu evidenta contabila. Daca ar
intra in rulaj, verdele ar fi IMPRUMUTAT: sistemul ar confirma coerenta pe baza a ceva
ce inca nu s-a intamplat. O factura cu nota ciorna ramane "necontabilizata" -> rosu, cu
remediu SUGERAT (asteapta validare), nu executabil (nota exista deja, nu se dubleaza).
"""
from core.common import Perioada  # [D1, lotul 07.10] d112.pull/genereaza(conn, schema, perioada)
from decimal import Decimal
from core.pdf_util import bani
from core import afirmatii as _af  # [P8] o constatare E o afirmatie, imbracata pentru ecran
from core import repo_control_incrucisat as _repo

TOLERANTA = Decimal("1")  # 1 leu: D300 rotunjeste la leu, contabilitatea are bani
MODUL = "control_incrucisat"



from core.common import cate as _cate   # [Retest 2 pct.14]
_FEL_1 = {"emise": "emisă", "primite": "primită"}   # „1 factură emisă” / „20 de facturi emise” (plural fix, 15.10.2026)

def _fara_eticheta(e):
    """Mesajul unei excepții, fără eticheta de protocol `PERIOADA_BLOCATA:` (o taie și handlerul global, main.py). [Retest 2 pct.2]
    [lotul 12] Prin sursa unică `perioada.text_exceptie` (refuzul de perioadă -> textul lui pentru contabil)."""
    from core.perioada import text_exceptie
    return text_exceptie(e)



def declara(tip, sursa_declarat):
    """[08.10.2026, decizia Costin U2] „Fără nicio declarație, mesajul e «nedeclarat», nu «diferă de contabilitate».”

    Verbul constatării, după CE s-a comparat: o declarație DEPUSĂ „declară”; una REGENERATĂ azi (nimic depus pe perioadă) nu
    declară nimic — „nedeclarat (generat azi) ar avea”. Sursa unică a formulării, pentru D300, D112 și D390."""
    return ("%s declară" % tip) if sursa_declarat == "depus" else ("%s nedeclarat (generat azi) ar avea" % tip)


#: D390 nu se persistă la depunere (vezi capul secțiunii F163): comparația e mereu cu declarația REGENERATĂ azi.
SURSA_D390 = "regenerat"
REGULI = "2026.2"


def _d(v):
    return Decimal(str(v or 0))


def _rand_formular(rand):
    from core.d300_randuri import rand_formular   # [Retest 2 pct.2] rândul din formular, nu atributul XML
    return rand_formular(rand)


def _lei(x):
    """Suma in format romanesc canonic + ' lei' (1.234,56 lei). Sursa unica: pdf_util.bani (DS cap.7)."""
    return bani(x, "lei")


def rulaje_interval(conn, schema, data_de, data_pana, conturi):
    """Rulaje DEBIT/CREDIT pe intervalul [data_de, data_pana) pentru conturile date, DOAR note
    validate (ciorna nu e evidenta - Regula EVIDENTA din capul modulului). GENERAL: rulaj pe cont,
    interval - refolosit de rulaje_luna SI de puntea fact-aware a semaforului (D205 anual). Datele =
    'YYYY-MM-DD'. Sursa UNICA de citit un rulaj pe cont (regula "nu construi paralel")."""
    out = {c: {"debit": Decimal("0"), "credit": Decimal("0")} for c in conturi}
    if not conturi:
        return out
    with conn.cursor() as cur:
        for cont, suma, sens in _repo.select_inregistrari_linii(cur, schema, data_de, data_pana, conturi):
            if cont in out:
                out[cont][sens] += _d(suma)
    return out


#: [deficiența 284] contul porții TVA -> coloana din `ciorne_pe_conturi_tva`: suma cu care o notă îl mișcă în sensul rulajului (`compara_tva`)
_SENS_CIORNA = {"4427": "credit_4427", "4426": "debit_4426"}


#: [17.5-W, AC185] conturile comparate cu decontul și sensul rulajului comparat (`compara_tva`): 4427 credit, 4426 debit, rezultatul — 4423 credit, 4424 debit
_SENS_COMPARAT = {"4427": "credit", "4426": "debit", "4423": "credit", "4424": "debit"}


def _explicatie_ciorne(nr, suma, cont, diferenta):
    """[17.5-W, AC185] Textul din rândul informativ de sub constatare: prima propoziție (cifrele) se vede fără deschiderea detaliilor
    (`ds_piese.textSemnal`), a doua explică. [17.5-X, 484] Fără note în ciornă pe cont, diferența nu se explică din note: UN singur mesaj,
    «Diferență neexplicată: X lei.» (X = diferența constatării, formatul aplicației), fără alt rând care să spună altceva despre aceeași diferență."""
    if not nr:
        return "Diferență neexplicată: %s. Nicio notă în ciornă nu atinge contul %s în perioadă." % (_lei(abs(_d(diferenta))), cont)
    return ("Note în ciornă pe contul %s în perioadă: %d, cu suma de %s. Balanța cuprinde numai note validate, deci diferența poate veni din %s; "
            "validează-%s și reia verificarea." % (cont, nr, _lei(suma), "ea" if nr == 1 else "ele", "o" if nr == 1 else "le"))


#: [17.5-Q12, F169 / F031] sursele notelor în ciornă care nu intră în decontul generat (motivul, pe grupe), în ordinea în care se spun
_MOTIV_IN_AFARA = (
    ("raport_z", "rapoarte Z nevalidate — intră în decont abia după validare"),
    ("exclusa", "facturi excluse din decont"),
    ("fara_document", "note fără factură sau raport Z (ex. liste de inventariere) — decontul se generează din facturi și rapoarte Z"),
)


def _fel_ciorna(r, excluse):
    """[17.5-Q12, F169] Unde stă nota în ciornă față de decontul generat: `in_decont` (nota unei facturi pe care decontul o cuprinde, deci
    validată ar închide diferența), `raport_z` (raportul Z în ciornă: decontul nu-l ia până la validare), `exclusa` (factura exclusă nominal din
    decont, ex. partener străin cu cotă internă: `d300.Rezultat.excluse_strain`), `fara_document` (altă sursă: inventar, notă manuală)."""
    if (r.get("sursa") or "") in ("horeca_z", "amef"):
        return "raport_z"
    if r.get("f_numar") is not None:
        return "exclusa" if r.get("_document") in excluse else "in_decont"
    return "fara_document"


def _reconciliere_ciorne(cont, diferenta, note):
    """[17.5-Q12, F169 / F031] Fraza care leagă notele în ciornă de diferența constatată, până la rest: suma notelor din decont închide diferența
    (restul sub 1 leu = rotunjirea decontului la leu întreg; peste = rest neexplicat de note, spus cu cifra), iar notele din afara decontului
    se spun separat, pe motive — de aceea suma tuturor ciornelor nu e egală cu diferența. PURĂ."""
    dif = _d(diferenta)
    din = [n for n in note if n["fel"] == "in_decont"]
    s_in = sum((_d(n["suma"]) for n in din), Decimal(0))
    total = sum((_d(n["suma"]) for n in note), Decimal(0))
    rest = dif - s_in
    parti = ["Diferența de %s pe contul %s: notele în ciornă ale documentelor din decont (%d, %s), validate, o închid" % (
        _lei(dif), cont, len(din), _lei(s_in))]
    if rest == 0:
        parti[0] += " exact."
    elif abs(rest) < TOLERANTA:
        parti[0] += "; rămân %s din rotunjirea decontului la leu întreg." % _lei(rest)
    else:
        parti[0] += " numai în parte; rest neexplicat de note: %s." % _lei(rest)
    afara = [(cheie, motiv, [n for n in note if n["fel"] == cheie]) for cheie, motiv in _MOTIV_IN_AFARA]
    afara = [(m, ns) for _c, m, ns in afara if ns]
    if afara:
        s_out = sum((_d(n["suma"]) for _m, ns in afara for n in ns), Decimal(0))
        parti.append("Celelalte note în ciornă pe cont (%s) nu intră în decont: %s. De aceea suma tuturor ciornelor (%s) nu e egală cu diferența (%s)." % (
            _lei(s_out), "; ".join("%s: %s" % (m, _lei(sum((_d(n["suma"]) for n in ns), Decimal(0)))) for m, ns in afara),
            _lei(total), _lei(dif)))
    return " ".join(parti)


def ciorne_care_explica(conn, schema, data_de, data_pana, constatari, excluse=()):
    """[deficiența 284, comanda Costin 16.10.2026, completarea 1 la lotul 6, verbatim în DECIZII] „refuzul [...] numește nota sau notele
    care explică diferența (aici nr. crt. 21, factura F1A4, 42 lei), cu link spre ele, nu doar «4 note nevalidate».”
    Pe fiecare constatare ROȘIE pe 4427 / 4426 pune `ciorne`: notele nevalidate din fereastră care mișcă acel cont, în sensul rulajului
    ({nota_id, nr_curent, data, document, descriere, suma}), și `ciorne_explica`: suma lor acoperă diferența (toleranța 1 leu) — adică,
    validate, ar închide constatarea. Notele se citesc din aceeași fereastră ca rulajul; ciorna nu intră în rulaj (Regula EVIDENTA)."""
    rosii_toate = [c for c in constatari if c.get("stare") == "rosu" and c.get("cont") in _SENS_COMPARAT]
    if not rosii_toate:
        return constatari
    # [17.5-W, AC185] pe fiecare constatare roșie a conturilor 4427 / 4426 / 4423 / 4424: câte note în ciornă ating contul (în sensul comparat) și suma lor
    with conn.cursor() as _cur:
        for c in rosii_toate:
            nr_ciorne, suma_ciorne = _repo.ciorne_pe_cont(_cur, schema, data_de, data_pana, c["cont"], _SENS_COMPARAT[c["cont"]])
            c["explicatie_ciorne"] = _explicatie_ciorne(nr_ciorne, suma_ciorne, c["cont"], c.get("diferenta"))
            reg = c.get("regularizare")
            if reg and not nr_ciorne:
                # [17.5-F154, F169 / F031] rezultatul fără regularizare: explicația lui (componentele, restul); neexplicat rămâne numai restul real
                c["explicatie_ciorne"] = c["explicatie_rezultat"]
                if abs(_d(reg["rest"])) > TOLERANTA:
                    c["diferenta_neexplicata"] = "Diferență neexplicată: %s" % _lei(abs(_d(reg["rest"])))
            elif not nr_ciorne:   # [17.5-X7, a.10] câmpul de date după care ecranul alege forma (nu textul afișat): fără note în ciornă diferența intră în rândul constatării
                c["diferenta_neexplicata"] = "Diferență neexplicată: %s" % _lei(abs(_d(c.get("diferenta"))))
    rosii = [c for c in rosii_toate if c["cont"] in _SENS_CIORNA]
    if not rosii:
        return constatari
    from core import jurnal_api as _j
    from psycopg2.extras import RealDictCursor
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        randuri = _repo.ciorne_pe_conturi_tva(cur, schema, data_de, data_pana)
    for c in rosii:
        col = _SENS_CIORNA[c["cont"]]
        note = []
        for r in randuri:
            suma = _d(r[col])
            if suma:
                note.append({"nota_id": r["id"], "nr_curent": r["nr_curent"], "eticheta_nota": r["eticheta_nota"], "data": r["data"].isoformat(),
                             "descriere": r["descriere"] or "", "suma": "%.2f" % suma,
                             "document": _j.document_justificativ(r["document_ref"], r["f_tip"], r["f_serie"], r["f_numar"], r["f_data"],
                                                                  r["sursa"], r["numar"])})
        # [17.5-Q12, F169 / F031] fiecare notă: sensul (al rulajului comparat), locul față de decont și motivul; apoi reconcilierea până la rest
        excl = set(excluse or ())
        for n, r in zip(note, [r for r in randuri if _d(r[col])]):
            n["sens"] = "credit 4427" if c["cont"] == "4427" else "debit 4426"
            n["fel"] = _fel_ciorna(dict(r, _document=n["document"]), excl)
            n["an"], n["luna"] = r["data"].year, r["data"].month
        c["ciorne"] = note
        c["ciorne_explica"] = bool(note) and abs(sum(_d(n["suma"]) for n in note) - _d(c["diferenta"])) <= TOLERANTA
        if note:
            c["reconciliere_ciorne"] = _reconciliere_ciorne(c["cont"], c["diferenta"], note)
    return constatari


def fata_de_balanta(conn, schema, res):
    """[17.5-Q12, F031] Pasul 2 al D300: cifrele decontului GENERAT ACUM (rd.19 colectată, rd.30 deductibilă, rezultatul) față de conturile lor
    în notele validate ale aceleiași perioade fiscale, citite în aceeași tranzacție (același moment) — aceeași comparație ca în Control fiscal
    (`compara_tva`), dar pe decontul de pe ecran, nu pe cel depus; fiecare diferență cu notele în ciornă numite și reconcilierea până la rest
    (`ciorne_care_explica`, cu facturile excluse nominal din decont). {perioada, constatari} sau None (fără rânduri / neplătitor)."""
    from core.common import Perioada, fereastra_tva, perioada_tva_tip
    R = res["R"] if isinstance(res, dict) else getattr(res, "R", None)
    an, luna = getattr(res, "an", None), getattr(res, "luna", None)
    if not R or not an or not luna:
        return None
    with conn.cursor() as cur:
        _row = _repo.select_firma_profil(cur, schema)
    prof = {"platitor_tva": _row[0], "tip_decont": _row[1] if len(_row) > 1 else None} if _row is not None else {}
    if prof.get("platitor_tva") is False:
        return None
    try:
        _inc, _sf = fereastra_tva(Perioada(an, luna=luna), perioada_tva_tip(prof))
    except ValueError:
        return None
    _de, _pana = (x.isoformat() for x in _zile_inregistrate(conn, schema, _inc, _sf))   # [17.5-K61, AC885] fereastra decontului
    necontate = facturi_necontabilizate(conn, schema, _de, _pana)
    rulaje = rulaje_interval(conn, schema, _de, _pana, ("4427", "4426", "4423", "4424", "4428"))
    with conn.cursor() as _c:
        _aj = _repo.select_ajustari_taxa_4427(_c, schema, _de, _pana)
    cs = compara_tva(R, rulaje, an, luna, necontate, sursa_declarat="regenerat", ajustari_4427=_aj, patru_ochi=_patru_ochi_activ(conn, schema))
    excl = [x.get("eticheta") for x in (getattr(res, "excluse_strain", None) or []) if isinstance(x, dict)]
    cs = ciorne_care_explica(conn, schema, _de, _pana, cs, excluse=excl)
    for c in cs:
        # pe pasul 2 rezultatul nu e „diferență neexplicată”: contul rezultatului se formează abia la închiderea lunii
        # [17.5-F154, F169 / F031] rezultatul fără regularizare se explică la fel ca în Control fiscal (`_rezultat_fara_regularizare`, același calcul pe
        # aceeași perioadă): componentele din note și restul efectiv; numai un rest nenul rămâne „diferență neexplicată”
        if c.get("cont") in ("4423", "4424") and c.get("stare") == "rosu" and c.get("regularizare"):
            c["explicatie_ciorne"] = c["explicatie_rezultat"]
    # [17.5-K5, AC442] intervalul trimestrului se afișează cu ultima zi inclusă („01.07.2026 – 30.09.2026”), nu cu limita tehnică semi-deschisă a
    # interogării („2026-07-01 – 2026-10-01”); interogarea rămâne pe [început, sfârșit)
    import datetime as _dtp
    from core.pdf_util import data_ro as _data_ro
    return {"perioada": "%02d/%d" % (luna, an) if _sf.month - _inc.month in (1, -11)
            else "%s – %s" % (_data_ro(_inc), _data_ro((_sf - _dtp.timedelta(days=1)))),
            "constatari": [c for c in cs if c.get("cont") in ("4427", "4426", "4423", "4424")]}


def _zile_inregistrate(conn, schema, inceput, sfarsit):
    """[17.5-K61, AC885] Fereastra decontului D300 pentru comparația cu contabilitatea: perioada fiscală strânsă la zilele înregistrării
    în scopuri de TVA, aceeași funcție ca generatorul (`vector_fiscal_perioade.fereastra_inregistrata`). Eticheta și cheia depunerii rămân
    pe perioada fiscală întreagă."""
    from core import vector_fiscal_perioade as _vfp
    with conn.cursor() as cur:
        return _vfp.fereastra_inregistrata(cur, schema, inceput, sfarsit)


def luna_primei_note(conn, schema):
    """[17.5-X, 484] (an, luna) a celei mai vechi note a firmei sau None — începutul selectorului «Luna comparată» din Control fiscal."""
    with conn.cursor() as cur:
        d = _repo.prima_data_nota(cur, schema)
    return (d.year, d.month) if d else None


def rulaje_luna(conn, schema, an, luna, conturi):
    """Rulaje DEBIT/CREDIT pe LUNA (nu cumulat) pentru conturile date. Deleaga la rulaje_interval
    (o singura sursa). Cumulatul din documente_api.balanta() NU se poate compara cu D300 (lunar)."""
    inceput = "%04d-%02d-01" % (an, luna)
    sfarsit = ("%04d-01-01" % (an + 1,)) if luna == 12 else ("%04d-%02d-01" % (an, luna + 1))
    return rulaje_interval(conn, schema, inceput, sfarsit, conturi)


# ---- fapte fiscale pentru puntea semaforului (D205, D301). Traiesc LANGA sursa faptelor;
#      control_fiscal_api le CHEAMA, nu le absoarbe (motoarele raman separate - DECIZII 18.07 B).

def dividende_distribuite(conn, schema, an):
    """(fapt, are_note) pentru anul `an`. `fapt` = AFIRMAȚIA tipată (fel „fapt”, pe an) de ce se datorează D205, sau None.
    [lotul 10, deciziile Costin A și B, verbatim în DECIZII] Faptul vine din ACEEAȘI citire ca generatorul (`d205.motiv_datorat`):
    dividendele distribuite în an — și cele neplătite la 31.12 („D205 include și dividendele distribuite neplătite la 31.12, pe
    anul distribuirii”) —, cele plătite în an și, la firma preluată în an, cele din balanța de deschidere („dividende plătite înainte
    de preluare, din balanța de deschidere — beneficiarii se completează manual în D205”). Înainte: numai debitul 457 din note, deci
    o distribuire neplătită și dividendele dinainte de preluare nu făceau D205 datorat. are_note = există MĂCAR o notă validată pe an
    - ca să distingem „nu s-au distribuit dividende” de „nu pot verifica, lipsesc note”."""
    from core import d205 as _d205
    de = "%04d-01-01" % an
    pana = "%04d-01-01" % (an + 1)
    motiv = _d205.motiv_datorat(conn, an)
    with conn.cursor() as cur:
        are_note = _repo.select_inregistrari(cur, schema, de, pana) is not None
    fapt = _af.afirmatie("fapt", "d205", motiv, an=an, luna=None,
                         temei_completitudine="notele validate pe %d (conturile 457 / 456) și balanța de deschidere" % an) if motiv else None
    return fapt, are_note


def d301_luni_operatiuni(conn, schema, an):
    """Set de luni (1-12) din anul `an` cu operatiuni IC inregistrate (tabelul d301_operatiuni,
    creat lazy de d301.py). Daca tabelul nu exista -> set gol. Faptul pe care se decide D301."""
    with conn.cursor() as cur:
        if _repo.select(cur, schema)[0] is None:
            return set()
        return {r[0] for r in _repo.select_d301_operatiuni(cur, schema, an)}


def d301_luni_facturi_ic(conn, schema, an):
    """Lunile (1-12) din `an` cu ACHIZITII intracomunitare inregistrate ca FACTURI (facturi IC primite).
    [ruptura D301<->facturi 14.08.2026] Faptul care declanseaza D301 la un neplatitor NU e doar tabelul
    manual d301_operatiuni: o achizitie IC inregistrata ca factura (fluxul normal de utilizator) datoreaza
    D301. Simetric cu D390 (d390_are_operatiuni citeste tot facturi_ic). Reutilizeaza clasificarea UE din
    facturi_ic (nu construieste una paralela).
    [lotul 12, C163, decizia Costin 12.3 pct.3: „serviciile primite din UE intră în D301”] și serviciile primite (axa „servicii”): până azi
    `facturi_ic` fără servicii le scotea, deci luna cu un serviciu primit de la un prestator din UE nu era lună D301. TEMEI: CF art.307
    alin.(2) — „Taxa este datorată de orice persoană impozabilă [...] care este beneficiar al serviciilor care au locul prestării în România
    conform art. 278 alin. (2) și care sunt furnizate de către o persoană impozabilă care nu este stabilită pe teritoriul României”; CF
    art.324 alin.(1) lit.d — decontul special se depune de persoanele neînregistrate conform art.316 „pentru operațiunile și de către
    persoanele obligate la plata taxei, conform art. 307 alin. (2)-(4) și (6)”."""
    import datetime as _dt
    fic = facturi_ic(conn, schema, _dt.date(an, 1, 1), _dt.date(an + 1, 1, 1), cu_servicii=True)
    return {r["data_emitere"].month for r in fic.get("primita", []) if r.get("data_emitere")}


def d390_luni_neplatitor(conn, schema, an, azi=None):
    """[lotul 12, C155] Lunile (1-12) din `an` în care NEplătitorul înregistrat art.317 datorează D390: cele cu operațiuni în chiar D390-ul
    lunii (`d390.d390_are_operatiuni`, faptul pe care îl întreabă semaforul și la plătitor: facturile intracomunitare emise și primite,
    bunuri și servicii, pe exigibilitate, plus liniile adăugate manual) și cele cu operațiuni în ecranul D301 (`d301_luni_operatiuni`).
    Înainte, faptul pe facturi era `d301_luni_facturi_ic` — faptul D301: numai achizițiile de bunuri primite —, deci luna cu servicii
    prestate intracomunitar (D390 cu P) nu apărea datorată.
    TEMEI: CF art.325 alin.(1) — „Orice persoană impozabilă înregistrată în scopuri de TVA conform art. 316 sau 317” declară și „c)
    prestările de servicii prevăzute la art. 278 alin. (2) efectuate în beneficiul unor persoane impozabile nestabilite în România, dar
    stabilite în Uniunea Europeană” și „e) achizițiile de servicii prevăzute la art. 278 alin. (2)”; alin.(2): „Declarația se întocmește
    pentru fiecare lună calendaristică în care ia naștere exigibilitatea taxei pentru operațiunile prevăzute la alin. (1)”."""
    from core import d390 as _d390
    luni = set(d301_luni_operatiuni(conn, schema, an))
    for m in range(1, 13):
        if m not in luni and _d390.d390_are_operatiuni(conn, schema, an, m, azi) is True:
            luni.add(m)
    return luni


def are_salariat_activ_luna(conn, schema, an, luna):
    """[#6 D112 per-luna] Firma avea >=1 salariat ACTIV in (an, luna)? True/False.
    Activ = data_angajare <= ultima zi a lunii SI (data_incetare IS NULL OR data_incetare >= prima zi a lunii).
    (data_angajare NULL = tratat ca dintotdeauna angajat, ca in stat_plata_api / lista_salariati.)
    Tabelul salariati lipsa -> False (firma fara payroll ramane neaplicabila). Faptul pe care se datoreaza
    D112 LUNAR - inlocuieste snapshot-ul are_salariati pe CURRENT_DATE aplicat la toate lunile (bug #6:
    firma cu primul salariat angajat la mijloc de an primea D112 restant pe lunile de dinainte de angajare)."""
    import calendar as _cal, datetime as _dt
    prima = _dt.date(an, luna, 1)
    ultima = _dt.date(an, luna, _cal.monthrange(an, luna)[1])
    with conn.cursor() as cur:
        if _repo.select_2(cur, schema)[0] is None:
            return False
        if _repo.select_salariati(cur, schema, ultima, prima) is not None:
            return True
        from core import repo_contracte_speciale
        return repo_contracte_speciale.exista_plata(cur, schema, prima)


def existenta_firma_an(conn, schema, an):
    """[#existenta - regula 4] Firma are ACTIVITATE reala demonstrabila in anul `an`? True/False.
    Activitate = macar o OPERATIUNE DATATA in an: factura (emisa/primita), salariat activ candva in an,
    inregistrare contabila, achizitie intracomunitara (d301_operatiuni), operatiune de casa, linie de extras
    bancar, bon, chitanta, sau mijloc fix pus in functiune. Tabelele lipsa -> se sar. Faptul pe care se decide
    daca o RESTANTA D100/D101/D406(neplatitor) pe un an trecut are premisa (firma exista/era activa) - simetric
    cu are_salariat_activ_luna. NU dovedeste inexistenta (o firma poate exista fara activitate); absenta
    activitatii -> 'necunoscut', decis in motor (control_fiscal_api._existenta_fapt, care combina cu creat_la).
    Nomenclatoarele (articole/furnizori/plan) si soldurile initiale (pot preceda existenta firmei) NU sunt
    activitate -> EXCLUSE. Aceeasi logica ca audit_restante.existenta_an."""
    import datetime as _dt
    with conn.cursor() as cur:
        _repo.select_3(cur, schema)
        if cur.fetchone()[0]:
            if _repo.select_facturi(cur, schema, an):
                return True
        _repo.select_4(cur, schema)
        if cur.fetchone()[0]:
            if _repo.select_salariati_2(cur, schema, an, _dt):
                return True
        _repo.select_5(cur, schema)
        if cur.fetchone()[0]:
            if _repo.select_inregistrari_2(cur, schema, an):
                return True
        # [#existenta d301/casa/banca - audit tenant_006, 18.08.2026] Activitatea reala NU trece doar prin
        # facturi/salariati/note: un NEPLATITOR cu achizitii intracomunitare isi inregistreaza operatiunile
        # in d301_operatiuni (din care se naste CHIAR restanta D301 - vezi control_fiscal_api obligatii), iar
        # casa/banca/bonuri/chitante/mijloace fixe sunt tot operatiuni DATATE. Fara ele, semaforul afisa
        # simultan "operatiuni IC in iun 2026" (restanta D301) SI "nu pot demonstra ca firma era activa in
        # 2026" (D100/D406) -> contradictie pe acelasi ecran (Regula 14 pct.2). Criteriu: tabel de OPERATIUNI
        # datate, autor firma. Nomenclatoarele si soldurile_initiale/parteneri (pot preceda existenta) EXCLUSE.
        for _tab, _unde in (("d301_operatiuni", "an = %s"),
                            ("casa_operatiuni", "EXTRACT(year FROM data) = %s"),
                            ("extras_linii", "EXTRACT(year FROM data) = %s"),
                            ("bonuri", "EXTRACT(year FROM data) = %s"),
                            ("chitante", "EXTRACT(year FROM data) = %s"),
                            ("mijloace_fixe", "EXTRACT(year FROM data_pif) = %s")):
            _repo.select_6(cur, _tab, schema)
            if cur.fetchone()[0]:
                if _repo.select_7(cur, schema, _tab, _unde, an):
                    return True
    return False


def facturi_necontabilizate(conn, schema, inceput, sfarsit):
    """Facturile din fereastra fiscala [inceput, sfarsit) FARA nota VALIDATA care ATINGE contul de
    TVA (4427 credit pt emise, 4426 debit pt primite) - cauza dovedibila a divergentei D300<->cont.
    inceput/sfarsit = 'YYYY-MM-DD', interval semi-deschis; fereastra = perioada fiscala TVA (trimestrul
    intreg pt trimestriali), ACEEASI ca a D300 (vezi verifica_tva) - altfel D300=trimestru vs rulaj=luna
    dadea rosu fals.
    O DECONTARE (incasare 5311/4111, plata 5311/401) leaga factura_id dar NU atinge 4427/4426 -> nu mai
    bifeaza factura drept contabilizata (bug: nota de vanzare/achizitie lipsa, mascata de incasare).
    Facturile FARA TVA (tva=0) sau cu taxare inversa (fara TVA pe vanzare, nu au 4427/4426 de atins):
    orice nota validata le contabilizeaza.
    are_ciorna=True -> nota exista dar asteapta patru-ochi: NU se recontabilizeaza."""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        return [dict(r) for r in _repo.select_inregistrari_3(cur, schema, inceput, sfarsit)]





def _patru_ochi_activ(conn, schema):
    """Starea REALA four-eyes a cabinetului care deține schema tenantului (nu o presupunere).
    Fail-open pe True (formularea prudentă "al doilea utilizator") dacă maparea nu se poate citi."""
    try:
        with conn.cursor() as cur:
            r = _repo.select_public(cur, schema)
            if not r or r[0] is None:
                return True
            r2 = _repo.select_public_2(cur, r)
        return bool(r2[0]) if r2 and r2[0] is not None else False
    except Exception:
        return True


def _actiune_valideaza(patru_ochi):
    """Textul remediului "validează nota", condiționat de four-eyes REAL. Activat -> un al doilea
    utilizator (patru ochi); neactivat -> același user își validează propria notă (bara de sus încă
    oferă activarea, dar deocamdată e un singur pas)."""
    if patru_ochi:
        return ("Un al doilea utilizator validează notele (patru ochi). "
                "Până atunci operațiunile nu sunt în evidență.")
    return "Validează nota (din ciornă în evidență)."


def _rezultat_fara_regularizare(cont, decl, rulaje, ajustari_4427, an, luna, sursa_declarat, diferente):
    """[17.5-F154, F169 / F031] Contul rezultatului (4423 / 4424) fără nicio notă validată în perioadă: regularizarea TVA (4427 = 4426 + 4423 /
    4424 + 4427 = 4426) nu s-a făcut. Componentele semnate ale rezultatului din notele validate — 4427 credit (din care ajustările de la rd.34),
    4426 debit —, ce ar pune regularizarea în cont, partea venită din diferențele rândurilor 4427 / 4426 (`diferente`, spuse și explicate pe
    rândurile lor, deci nenumărate a doua oară) și restul efectiv față de D300 (depus sau regenerat). PURĂ -> {regularizare, explicatie_rezultat}."""
    c4427 = _d(rulaje.get("4427", {}).get("credit", 0))
    d4426 = _d(rulaje.get("4426", {}).get("debit", 0))
    aj = _d(ajustari_4427)
    semn = 1 if cont == "4423" else -1
    din_note = semn * (c4427 - d4426)
    din_randuri = semn * (_d(diferente.get("4427", 0)) - _d(diferente.get("4426", 0)))
    rest = decl - din_note - din_randuri
    sursa = "depus" if sursa_declarat == "depus" else "regenerat din evidență"
    formula = ("4427 credit %s%s − 4426 debit %s" % (_lei(c4427), (" (din care ajustări rd.34: %s)" % _lei(aj)) if aj else "", _lei(d4426))) if cont == "4423" \
        else ("4426 debit %s − 4427 credit %s%s" % (_lei(d4426), _lei(c4427), (" (din care ajustări rd.34: %s)" % _lei(aj)) if aj else ""))
    randuri = (" Diferențele rândurilor 4427 (%s) și 4426 (%s), explicate pe rândurile lor, dau %s din diferență." % (
        _lei(_d(diferente.get("4427", 0))), _lei(_d(diferente.get("4426", 0))), _lei(din_randuri))) if din_randuri else ""
    text = ("Luna %02d/%d, D300 %s: regularizarea TVA a perioadei nu e făcută (nicio notă validată pe contul %s), deci rezultatul de %s nu e încă "
            "în cont. Din notele validate, regularizarea ar pune în cont %s = %s.%s %s" % (
                luna, an, sursa, cont, _lei(decl), formula, _lei(din_note), randuri,
                ("Rest efectiv: %s (rotunjirea decontului la leu întreg)." % _lei(rest)) if abs(rest) <= TOLERANTA
                else "Rest efectiv %s, neexplicat de note." % _lei(rest)))
    return {"regularizare": {"executata": False, "credit_4427": c4427, "debit_4426": d4426, "ajustari_4427": aj,
                             "din_note": din_note, "din_randuri": din_randuri, "rest": rest}, "explicatie_rezultat": text}


#: rândurile lanțului rezultatului D300 (după rd.28): prezența lor arată un decont calculat întreg, în care rd.28 lipsă înseamnă zero
_LANT_DUPA_R28 = ("R29_2", "R30_2", "R31_2", "R32_2", "R33_2", "R34_2", "R35_2", "R36_2", "R37_2", "R38_2", "R39_2", "R40_2", "R41_2",
                  "R42_2")


def decont_d300_regenerat(conn, schema, an, luna):
    """[17.5-K61, AC885] (xml, rezultat) al decontului D300 al perioadei care se încheie în (an, luna), regenerat din evidență pentru o
    comparație (nu se depune): calea a doua a controlului încrucișat, folosită și de Închidere lună (`inchidere_an.diferenta_tva_decont`),
    ca ambele să compare același decont, pe aceleași zile ale înregistrării în scopuri de TVA."""
    from core import d300 as _d300
    from core.common import Perioada
    return _d300.genereaza(conn, schema, Perioada(an, luna=luna))


def tva_dedusa_comparabila(R):
    """PURĂ. [17.5-K61, AC885] (atributul, suma) TVA-ului deductibil comparabil cu rulajul debitor 4426: R28_2, sub-totalul taxei deduse
    (după limitarea art. 298, CF art. 298 alin. (1): vehiculul cu utilizare mixtă, 50%), nu R27_2, totalul taxei deductibile (taxa
    facturată). Un decont calculat întreg (are lanțul rezultatului) fără R28_2 are R28_2 = 0: o taxă nedeductibilă nu devine dedusă pentru
    că atributul zero lipsește din XML. Rândurile agregate fără lanț (martorii istorici, numai R17_2 / R27_2) rămân pe R27_2."""
    R = R or {}
    if "R28_2" in R or (R.get("R27_2") and any(k in R for k in _LANT_DUPA_R28)):
        return "R28_2", _d(R.get("R28_2", 0))
    return "R27_2", _d(R.get("R27_2", 0))


def compara_tva(d300_R, rulaje, an, luna, necontate=None, patru_ochi=True,
                sursa_declarat="regenerat", ajustari_4427=0):
    """PURA: compara randurile D300 cu rulajele contabile.

    [P8, 21.08.2026] `an`/`luna` sunt OBLIGATORII. Prima forma le-a pus optionale, „ca sa nu ating
    testele pure" - si ramura contului 4428 cadea cu AfirmatieIncompleta, fiindca un fapt fara
    perioada nu se poate construi. Niciun test n-o atingea (`_rulaje()` nu pune 4428), deci suita era
    verde peste o cadere. A doua oara azi cand un default comod ascunde o cale netestata: un FAPT
    despre datele firmei ARE o perioada, iar semnatura trebuie s-o ceara, nu s-o spere.
    necontate: facturi FARA nota validata, fiecare cu are_ciorna (nota propusa, nevalidata).
    Ciorna nu intra in rulaj si NU inchide constatarea: verdele vine dupa patru-ochi."""
    necontate = necontate or []
    # [interdictia 32] DIN CE s-a comparat, spus o data si folosit in ambele temeiuri de mai jos.
    _de_unde = ("din rândurile salvate la depunere" if sursa_declarat == "depus"
                else "comparat cu decontul generat azi din evidență, nu cu cel depus")   # [lotul 13, 571] nu „nu s-a păstrat” (citit ca pierdere)
    # TVA deductibilă = R27_2 (TOTAL taxă deductibilă), NU R31_2 (care e doar AJUSTAREA
    # pro-rata, goala la pro_rata 100%). Bug dovedit 16.07.2026: pe tenant_002 D300
    # declara corect R27_2=210 (achizitie ORANGE), dar comparatia pe R31_2=0 vs 4426=210
    # dadea ROSU FALS pe orice firma cu achizitii deductibile normale. R17_2 (colectata)
    # e corect - totalul colectat, simetric cu R27_2 pe deductibila.
    # [17.5-K61, AC885] deductibila comparată cu 4426 = taxa cu drept de deducere (R28_2, după art. 298: FC-2 210 facturat, 105 dedus),
    # nu taxa facturată (R27_2); rândurile salvate fără R28_2 și fără lanțul rezultatului rămân pe R27_2 (`tva_dedusa_comparabila`)
    perechi = (
        ("TVA colectată", "R17_2", "4427", "credit", "emisa", "emise"),
        ("TVA deductibilă", tva_dedusa_comparabila(d300_R)[0], "4426", "debit", "primita", "primite"),
    )
    rez = []
    for eticheta, rand, cont, sens, directie, fel in perechi:
        decl = _d(d300_R.get(rand, 0))
        contabil = _d(rulaje.get(cont, {}).get(sens, 0))
        if cont == "4427":
            # [lotul 11, C76] 635 = 4427 (ajustarea taxei deductibile a lipsei neimputabile) creditează 4427, dar D300 o declară la
            # rd.34 (R31), nu la TVA colectată (rd.17): scăzută din rulaj, altfel comparația arată o diferență egală cu ajustarea
            contabil -= _d(ajustari_4427)
        dif = decl - contabil
        grup = [f for f in necontate if f.get("directie") == directie]
        fara_nota = [f for f in grup if not f.get("are_ciorna")]
        cu_ciorna = [f for f in grup if f.get("are_ciorna")]
        tva_grup = sum(_d(f.get("tva")) for f in grup)
        temei = (f"D300 {_rand_formular(rand)} ({_de_unde}; facturi {fel} în lună, art. 281 CF) față de "
                 f"rulaj {sens} cont {cont} pe lună, numai note validate "
                 f"(ciorna e propunere, nu evidență).")
        mesaj = (f"{eticheta}: {declara('D300', sursa_declarat)} {_lei(decl)}, contul {cont} are {_lei(contabil)} "
                 f"(diferență {_lei(dif)}).")
        baza = {"eticheta": eticheta, "declarat": decl, "contabil": contabil, "cont": cont, "rand": rand,   # [08.10] poarta cozii
                "diferenta": dif, "temei": temei, "sursa_declarat": sursa_declarat}
        if abs(dif) <= TOLERANTA:
            # [R35, 28.08.2026] NECUNOSCUTUL DOMINA FAVORABILUL (P6, interdictia 10).
            # Pana azi ramura asta dadea VERDE fara sa se uite deloc la `necontate` - desi lista
            # aia e chiar in apelul curent. Cand ambii termeni sunt ZERO (factura neinregistrata
            # nu intra nici in rulaj, nici in decontul REGENERAT din evidenta), egalitatea se
            # producea prin ABSENTA amandurora, iar ecranul spunea „D300 si contul coincid" pe o
            # luna in care o factura emisa statea in afara conturilor. Masurat pe 27 de perechi
            # (schema x luna cu facturi): 6 verzi peste un necunoscut din propriul payload.
            # Nu devine ROSU: nu se stie ca cifrele sunt gresite - se stie ca nu se poate afirma
            # ca sunt bune. Deci GRI, cu domeniul necunoasterii numit.
            if grup:
                _tva_txt = (f"TVA-ul lor ({_lei(tva_grup)})" if tva_grup
                            else "TVA-ul lor e 0,00 sau nu se cunoaste")
                # [DS cap.13 / clichet 50] necunoscutul e un OBIECT cu atribute, nu un sir:
                # cate facturi si ce TVA. `tva=None` inseamna „0 sau nu se cunoaste" - cele doua
                # NU se pot deosebi azi, fiindca o valoare absenta si un zero arata la fel in
                # `f.get("tva")` (aceeasi clasa cu interdictia 32). Textul il compune ecranul;
                # cifrele nu se pot compune inapoi dintr-o fraza.
                rez.append(dict(baza, stare="gri",
                    necunoscut={"cate": len(grup), "tva": (tva_grup if tva_grup else None),
                                "fara_nota": len(fara_nota), "cu_ciorna": len(cu_ciorna)},
                    mesaj=(f"{eticheta}: D300 și contul {cont} coincid ({_lei(decl)}), dar "
                           f"{_cate(len(grup), 'factură ' + _FEL_1[fel] + ' din lună nu e', 'facturi ' + fel + ' din lună nu sunt')} "
                           f"în evidență — "
                           f"{_tva_txt}. Coincidența nu spune nimic despre ele."),
                    remediu={"fel": "investigatie",
                             "cauza": ("Egalitatea se poate produce și prin absența ambilor "
                                       "termeni: o factură necontabilizată lipsește deopotrivă "
                                       "din rulaj și din decontul regenerat."),
                             "actiune": ("Contabilizează facturile listate, apoi reia "
                                         "verificarea — abia atunci egalitatea afirmă ceva."),
                             "facturi": [f["id"] for f in fara_nota]}))
            else:
                # [17.5-Q8, FISC.7 / F169, 484] verdictul arată cifrele ambelor părți și când coincid
                rez.append(dict(baza, stare="verde",
                                mesaj=f"{eticheta}: D300 și contul {cont} coincid. D300: {_lei(decl)} · contul {cont}: {_lei(contabil)}.",
                                remediu=None))
            continue
        # cauza DOVEDITA: diferenta se explica exact prin facturile fara nota validata
        if tva_grup and abs(dif - tva_grup) <= TOLERANTA:
            if fara_nota:
                cauza = _cate(len(fara_nota), "factură " + _FEL_1[fel] + " nu e contabilizată",
                              "facturi " + fel + " nu sunt contabilizate")
                if cu_ciorna:
                    cauza += f", iar {_cate(len(cu_ciorna), 'factură are notă', 'facturi au note')} în ciornă, neconfirmate"
                cauza += f"; TVA-ul lor ({_lei(tva_grup)}) explică exact diferența."
                rez.append(dict(baza, stare="rosu", mesaj=mesaj, remediu={
                    "fel": "executabil", "cod": "contabilizeaza_facturi", "cauza": cauza,
                    "actiune": "Contabilizează facturile listate.",
                    "facturi": [f["id"] for f in fara_nota],
                }))
            else:
                rez.append(dict(baza, stare="rosu", mesaj=mesaj, remediu={
                    "fel": "sugerat",
                    "cauza": (f"{_cate(len(cu_ciorna), 'notă ciornă creată', 'note ciornă create')}, așteaptă validare; "
                              f"TVA-ul lor ({_lei(tva_grup)}) explică exact diferența."),
                    "actiune": _actiune_valideaza(patru_ochi),
                    "facturi": [],
                }))
            continue
        # cauza NEDOVEDITA: nu propunem ajustari - spunem ce sa verifice
        rez.append(dict(baza, stare="rosu", mesaj=mesaj, remediu={
            "fel": "investigatie",
            "cauza": "Diferența nu se explică integral prin facturi necontabilizate.",
            "actiune": ("Verifică: note manuale pe cont, storno neînregistrat, "
                        "TVA la încasare (exigibilitate decalată), regularizări, "
                        "facturi cu data în altă lună decât înregistrarea."),
            "facturi": [],
        }))

    # REZULTATUL decontului, nu doar cele doua totaluri: sold de plata (rd.41) <-> 4423,
    # de recuperat (rd.42) <-> 4424. Note validate, pe fereastra fiscala. Ambele 0 -> tacut
    # (nu orice luna are nota de inchidere TVA - nu producem zgomot).
    for eticheta, rand, cont, sens in (
        ("TVA de plată (rezultat decont)", "R41_2", "4423", "credit"),
        ("TVA de recuperat (rezultat decont)", "R42_2", "4424", "debit"),
    ):
        decl = _d(d300_R.get(rand, 0))
        contabil = _d(rulaje.get(cont, {}).get(sens, 0))
        if decl == 0 and contabil == 0:
            continue
        dif = decl - contabil
        temei = (f"D300 {_rand_formular(rand)} ({_de_unde}; rezultatul decontului, sold la sfârșitul perioadei fiscale) față de "
                 f"rulaj {sens} cont {cont}, numai note validate. Reconciliază rezultatul, nu doar "
                 f"totalurile colectată/deductibilă.")
        baza = {"eticheta": eticheta, "declarat": decl, "contabil": contabil, "cont": cont,   # [17.5-W, AC185] contul, ca la totalurile de mai sus
                "diferenta": dif, "temei": temei, "sursa_declarat": sursa_declarat}
        if abs(dif) <= TOLERANTA:
            rez.append(dict(baza, stare="verde",
                            mesaj=f"{eticheta}: D300 și contul {cont} coincid ({_lei(decl)}).",
                            remediu=None))
        else:
            if contabil == 0:
                # [17.5-F154, F169 / F031] rezultatul fără regularizare: componentele lui, din notele validate ale aceleiași perioade (pe ambele trasee —
                # Control fiscal și pasul 2 —, cu sursa declarației numită), și restul efectiv; numai restul rămâne „diferență neexplicată”
                baza.update(_rezultat_fara_regularizare(cont, decl, rulaje, ajustari_4427, an, luna, sursa_declarat,
                                                        {x["cont"]: x["diferenta"] for x in rez if x.get("cont") in ("4427", "4426")}))
            rez.append(dict(baza, stare="rosu",
                mesaj=(f"{eticheta}: {declara('D300', sursa_declarat)} {_lei(decl)}, contul {cont} are {_lei(contabil)} "
                       f"(diferență {_lei(dif)})."),
                # [694.1 b, comanda 14.3] acțiunea potrivită e regularizarea TVA a perioadei (688: nota 4427 = 4426, diferența în 4423 / 4424),
                # nu „Contabilizează facturile”: ecranul deschide Închidere lună pe luna de sfârșit a perioadei fiscale
                remediu={"fel": "regularizare_tva", "cod": "regularizeaza_tva",
                         "cauza": "Rezultatul decontului nu coincide cu nota de închidere TVA.",
                         "actiune": (f"Regularizează TVA-ul perioadei: nota 4427 = 4426, iar diferența în {cont}; apoi verifică soldul reportat "
                                     f"din perioada precedentă."),
                         "facturi": [], "an": an, "luna": luna}))

    # SEMNAL pe 4428 (TVA neexigibilă): exigibilitate decalată (TVA la încasare / taxare inversă),
    # fără rând D300 corespondent direct. Dacă soldul net s-a mișcat în perioadă -> gri (informativ,
    # NU roșu: nu are contrapartidă declarată), ca să nu treacă tăcut.
    _nx = rulaje.get("4428")
    if _nx:
        _net = _d(_nx.get("credit", 0)) - _d(_nx.get("debit", 0))
        if abs(_net) > TOLERANTA:
            _c4428 = _fapt_liber(
                "d300", "TVA neexigibilă (cont 4428)",
                ("Cont 4428 (TVA neexigibilă) — exigibilitate decalată (TVA la încasare / "
                 "taxare inversă). Fără rând D300 corespondent direct."),
                (f"Cont 4428 (TVA neexigibilă) are sold net {_lei(_net)} în perioadă — "
                 f"exigibilitate decalată, încă nedeclarată în acest decont."),
                an, luna,
                "rulajele contabile ale perioadei pe contul 4428",
                # GRI, nu verde: e informativ (nu are contrapartida declarata), dar ramane un FAPT.
                stare="gri",
                remediu={"fel": "investigatie",
                         "cauza": "TVA neexigibilă în sold — devine exigibilă la încasare/plată.",
                         "actiune": ("Verifică dacă TVA neexigibilă trebuia să devină exigibilă "
                                     "în perioadă (încasări/plăți efectuate)."),
                         "facturi": []})
            _c4428.update({"declarat": Decimal(0), "contabil": _net, "diferenta": _net})
            rez.append(_c4428)
    return rez


COD_CONT_D112 = (
    ("Impozit pe venit", ("602",), "444"),
    ("CAS", ("412", "458"), "4315"),
    ("CASS", ("432", "459"), "4316"),
    ("CAM", ("480",), "436"),
)


def totaluri_d112_din_xml(xml):
    """Totalurile DECLARATE, citite din XML (angajatorA). Lipsa unui cod = declarat 0
    (add_oblig sare peste val=0), nu 'nu stiu'."""
    import re
    out = {}
    for m in re.finditer(r'A_codOblig="([^"]+)"[^>]*?A_datorat="([-0-9]+)"', xml):
        out[m.group(1)] = out.get(m.group(1), 0) + int(m.group(2))
    return out


def toleranta_d112(nr_salariati):
    """D112 rotunjeste la leu (_d112int pe TOTAL), contabilitatea tine bani per salariat.
    Diferenta legitima de rotunjire creste cu efectivul: pana la ~0.5 lei/salariat.
    O toleranta fixa de 1 leu ar da rosu fals pe orice firma cu peste ~2 salariati."""
    return max(TOLERANTA, Decimal("0.5") * Decimal(str(nr_salariati or 0)))


def compara_d112(totaluri, rulaje, note_ciorna=0, nr_salariati=0, patru_ochi=True,
                 sursa_declarat="regenerat"):
    """PURA: totaluri declarate (din XML) vs rulaj CREDIT pe conturile de datorii.

    `note_ciorna` are TREI valori, nu doua: un numar (se stie cate note in ciorna sunt), `0` (se
    stie ca nu e niciuna) si **`None` = NU SE POATE STI**. A treia exista fiindca filtrul care le
    numara se sprijina pe `inregistrari.document_ref`, o coloana pe care nu o scrie nicio cale de
    INSERT (R39). Un `0` de acolo n-ar fi o observatie, ci o constanta - iar o cauza afirmata pe el
    ar fi interdictia 10.
    """
    rez = []
    tol = toleranta_d112(nr_salariati)
    for eticheta, coduri, cont in COD_CONT_D112:
        decl = sum(_d(totaluri.get(c, 0)) for c in coduri)
        contabil = _d(rulaje.get(cont, {}).get("credit", 0))
        dif = decl - contabil
        cod_txt = "+".join(coduri)
        de_unde = ("din declarația depusă, salvată la depunere" if sursa_declarat == "depus"
                   else "comparată cu declarația generată azi din evidență, nu cu cea depusă")   # [lotul 13, 571]
        temei = (f"D112, obligațiile angajatorului cu codul {cod_txt} ({de_unde}), față de "
                 f"rulaj credit cont {cont} pe lună, numai note validate. "
                 f"Toleranță {_lei(tol)}: D112 rotunjește la leu, evidența ține bani "
                 f"({_cate(nr_salariati, 'salariat', 'salariați')} × 0,5 lei).")
        # [interdictia 32] DIN CE s-a comparat e un FAPT despre constatare, deci e camp - nu doar o
        # fraza in temei. Un consumator (ecran, gard, raport) trebuie sa poata intreba structura,
        # nu sa caute un cuvant intr-o proza destinata omului.
        baza = {"eticheta": eticheta, "declarat": decl, "contabil": contabil,
                "diferenta": dif, "temei": temei, "sursa_declarat": sursa_declarat}
        if abs(dif) <= tol:
            rez.append(dict(baza, stare="verde",
                            mesaj=f"{eticheta}: D112 și contul {cont} coincid. D112: {_lei(decl)} · contul {cont}: {_lei(contabil)}.",   # [17.5-Q8, FISC.7 / F162]
                            remediu=None))
            continue
        mesaj = (f"{eticheta}: {declara('D112', sursa_declarat)} {_lei(decl)}, contul {cont} are {_lei(contabil)} "
                 f"(diferență {_lei(dif)}).")
        if contabil == 0 and decl > 0 and note_ciorna is None:
            # [R39/interdictia 10] NU se afirma cauza: nu se stie daca statul e necontabilizat sau
            # doar lasat in ciorna, fiindca `document_ref` nu se scrie de nicaieri (0 din 48 de cai
            # de INSERT). Se spune ce se vede, se declara ce nu se stie, si se numesc AMANDOUA
            # actiunile - un verdict care alege una din ele ar fi ghicit.
            rez.append(dict(baza, stare="rosu", mesaj=mesaj, remediu={
                "fel": "investigatie",
                "cauza": (f"Contul {cont} nu are rulaj în lună — se numără doar notele validate. "
                          f"Dacă statul de plată e înregistrat și lăsat în ciornă nu se poate ști: "
                          f"nota nu poartă documentul justificativ care ar deosebi cele două "
                          f"situații."),
                "actiune": ("Verifică dacă statul de plată e contabilizat. Dacă nu este, "
                            "contabilizează-l; dacă este și a rămas în ciornă, "
                            + _actiune_valideaza(patru_ochi)),
                "facturi": [],
            }))
        elif contabil == 0 and decl > 0 and not note_ciorna:
            rez.append(dict(baza, stare="rosu", mesaj=mesaj, remediu={
                "fel": "executabil", "cod": "contabilizeaza_stat",
                "cauza": f"Statul de plată nu este contabilizat: contul {cont} nu are rulaj în lună.",
                "actiune": "Contabilizează statul de plată.", "facturi": [],
            }))
        elif note_ciorna:
            rez.append(dict(baza, stare="rosu", mesaj=mesaj, remediu={
                "fel": "sugerat",
                "cauza": f"{_cate(note_ciorna, 'notă de salarii', 'note de salarii')} în ciornă, așteaptă validare.",
                "actiune": _actiune_valideaza(patru_ochi),
                "facturi": [],
            }))
        else:
            rez.append(dict(baza, stare="rosu", mesaj=mesaj, remediu={
                "fel": "investigatie",
                "cauza": "Diferența nu se explică prin lipsa totală a notei de salarii.",
                "actiune": (f"Verifică: salariați adăugați/șterși după contabilizare, "
                            f"note manuale pe {cont}, corecții de lună anterioară, "
                            f"concedii medicale înregistrate diferit față de D112."),
                "facturi": [],
            }))
    return rez


def _document_ref_populat(conn, schema):
    """Coloana `document_ref` e scrisa VREODATA pe schema asta?

    [R39/interdictia 32] Daca nu e, orice filtru pe ea nu poate deosebi nimic, iar un 0 din el nu e
    o observatie - e o constanta. Masurat 24.08.2026: 0 din 48 de cai de INSERT o ating."""
    with conn.cursor() as cur:
        return bool(_repo.select_inregistrari_4(cur, schema)[0])


def note_salarii_ciorna(conn, schema, an, luna):
    """DOAR statul de plata (numărul / documentul „SAL LL/AAAA”, `salarii_contare.ciorne_stat`). nota_contract_special
    (zilieri/cenzori) scrie tot sursa='salarii' - nu e stat de plata, nu se numara."""
    # [R39] Necunoscutul se DECLARA, nu se rotunjeste la 0: daca nimeni n-a scris niciodata
    # `document_ref`, filtrul de mai jos nu poate distinge statul de plata de restul, iar cifla lui
    # ar fi 0 indiferent de realitate. P6: ce nu se poate sti se spune, nu se presupune favorabil.
    if not _document_ref_populat(conn, schema):
        return None
    # [17.5-A4, AC694] identitatea notei statului o dă scriitorul ei (`salarii_contare.antet_nota`): numărul „SAL LL/AAAA” și documentul
    # justificativ extins; căutarea numai după document_ref = „SAL LL/AAAA” rata ciorna scrisă de „Contabilizează statul”
    from core import salarii_contare as _sc
    return _sc.ciorne_stat(conn, schema, an, luna)


def _d112_depus_xml(conn, schema, an, luna):
    """XML-ul D112 EFECTIV DEPUS pentru (an, luna), sau None daca nu s-a pastrat.

    [interdictia 32] O pozitie de declaratie nu se poate desface pana la document daca nici
    declaratia nu se pastreaza. Calea de coada (`coada_api`) persista `xml`; importul istoric
    (`istoric_declaratii_import_api`) NU - el consemneaza CA s-a depus, nu CE s-a depus.
    Masurat 24.08.2026: 0 din 54 de depuneri au xml, fiindca toate cele 54 sunt importuri.

    Aceeasi disciplina cu `_d300_depus_randuri`: trei valori, nu doua - aici None inseamna
    "nu se poate sti ce s-a depus", si NU se rotunjeste la "s-a depus ce as genera eu acum"."""
    with conn.cursor() as cur:
        row = _repo.select_public_3(cur, schema)
        if not row:
            return None
        r = _repo.select_public_4(cur, an, luna, row)
    return r[0] if r and r[0] else None


def _d112_nedatorata(an, luna):
    """Fără salariați, D112 nu se datorează -> NU producem verdict. Verdele pe 0-vs-0 ar fi minciuna („am verificat, coincide” despre un
    subiect inexistent) - absent, nu verde. DECIZII 23.07."""
    return {"an": an, "luna": luna, "stare": "verde", "constatari": [],
            "limita": "Fără salariați în lună — D112 nu se datorează, nimic de verificat.",
            "modul": MODUL, "reguli": REGULI}


def verifica_d112(conn, schema, an, luna):
    """F162: D112 vs contabilitate. Gri daca declaratia nu se poate genera."""
    from core import d112 as _d112
    # [lotul 10] Întâi faptul care decide dacă D112 se datorează (salariat activ în lună), apoi generarea: generatorul cere acum
    # profilul complet (CAEN, C69 / 427), iar o firmă fără salariați primea „nu se poate verifica — lipsește CAEN-ul” în loc de
    # „nu se datorează”.
    if not are_salariat_activ_luna(conn, schema, an, luna):
        return _d112_nedatorata(an, luna)
    # [interdictia 32] Intai ce s-a DEPUS. Daca s-a pastrat, aia e declaratia care traieste la ANAF
    # si aia trebuie confruntata cu evidenta. Regenerarea e a doua alegere, si se spune in temei.
    sursa_declarat = "regenerat"
    try:
        # Generarea ramane PRIMA, ca semantica erorilor sa nu se schimbe: "gri daca declaratia nu se
        # poate genera" e contractul functiei, si el se decide inainte de orice preferinta de sursa.
        xml, _av = _d112.genereaza(conn, schema, Perioada(an=an, luna=luna))
        lipsa = getattr(_av, "contracte_fara_persoana", ())
        if lipsa:
            constatari = [_gri_liber("d112", "Contract special", "D112, evidența nominală.", mesaj, an, luna,
                           {"fel":"investigatie", "cauza":mesaj, "actiune":"Completează persoana în Operațiuni speciale.", "facturi":[]})
                           for mesaj in lipsa]
            return {"an":an,"luna":luna,"stare":"gri","constatari":constatari,
                    "limita":"D112 incompletă: lipsesc identități în notele istorice.","modul":MODUL,"reguli":REGULI}
        depus = _d112_depus_xml(conn, schema, an, luna)
        if depus:
            xml, sursa_declarat = depus, "depus"
    except Exception as e:
        from core.perioada import PerioadaNeconfirmata
        if isinstance(e, PerioadaNeconfirmata):
            cauza = _fara_eticheta(e)
            actiune = "Confirmă pontajul lunii (o face administratorul firmei)."
        elif isinstance(e, ValueError):
            # [cauza_precisa] eroare de business din d112.genereaza (CAEN out-of-enum, CUI invalid):
            # mesajul ei E deja explicatia utila; nu-l acoperi cu genericul care CONTRAZICE (profil complet).
            cauza = str(e)
            actiune = "Corectează în Date firmă ce indică mesajul, apoi reîncearcă."
        else:
            cauza = "Date lipsă sau profil incomplet."
            actiune = "Completează profilul firmei și salariații, apoi reîncearcă."
        return {"an": an, "luna": luna, "stare": "gri", "constatari": [_gri_liber(
                    "d112", "Salarii", "D112 nu s-a putut genera.",
                    f"Nu se pot verifica salariile: declarația nu se poate calcula ({_fara_eticheta(e)}).", an, luna,
                    {"fel": "investigatie", "cauza": cauza, "actiune": actiune, "facturi": []})],
                "limita": "Verificarea D112 nu a fost efectuată — riscul rămâne neacoperit.",
                "modul": MODUL, "reguli": REGULI}
    totaluri = totaluri_d112_din_xml(xml)
    import re as _re
    _m = _re.search(r'angajatorB[^>]*B_sal="(\d+)"', xml)
    totaluri["_nr_salariati"] = int(_m.group(1)) if _m else 0
    rulaje = rulaje_luna(conn, schema, an, luna, ("444", "4315", "4316", "436"))
    ciorne = note_salarii_ciorna(conn, schema, an, luna)
    nr_sal = int(totaluri.get("_nr_salariati", 0))
    if nr_sal == 0 and not getattr(_av, "asigurati", ()):
        return _d112_nedatorata(an, luna)
    constatari = compara_d112(totaluri, rulaje, ciorne, nr_sal,
                              sursa_declarat=sursa_declarat,
                              patru_ochi=_patru_ochi_activ(conn, schema))
    stare = "rosu" if any(c["stare"] == "rosu" for c in constatari) else "verde"
    return {"an": an, "luna": luna, "stare": stare, "constatari": constatari,

            "limita": ("Verificat: totalurile D112 (impozitul pe venit, CAS, CASS și contribuția asiguratorie pentru muncă) față de "
                       "conturile 444/4315/4316/436, numai note validate. "
                       "Neverificat: brutul (421) — D112 raportează baza de contribuții, "
                       "nu brutul contabil; pe lunile cu concedii medicale diverg legitim. "
                       "Neverificat: dacă D112 depus efectiv la ANAF coincide cu cel calculat aici."),
            "modul": MODUL, "reguli": REGULI}


def _verifica_tva_dupa_vector(conn, schema, an, luna, pv):
    """[17.5-K1, AC510] Verificarea TVA a lunii (an, luna) pe perioada decontului care o cuprinde, după vectorul valabil atunci (`pv` =
    `vector_fiscal_perioade.periodicitate_la`): pauza înregistrării -> fără decont; decontul perioadei nedepus -> lipsa lui, spusă; depus ->
    comparația obișnuită, pe perioada aceea (verifica_tva cu periodicitatea perioadei, ancorată pe ultima ei lună)."""
    periodicitate, perioada = pv
    if periodicitate == "pauza":
        return {"an": an, "luna": luna, "perioada": "%02d/%d" % (luna, an), "stare": "verde", "constatari": [], "facturi_necontabilizate": [],
                "limita": "Luna %02d/%d e în pauza înregistrării în scopuri de TVA (istoricul vectorului fiscal): nu are decont D300." % (luna, an),
                "nu_se_aplica": ["D300 pentru %02d/%d: nu se datorează — în luna aceasta firma nu era înregistrată în scopuri de TVA "
                                 "(istoricul vectorului fiscal)." % (luna, an)],
                "modul": MODUL, "reguli": REGULI}
    luni, _de, _pana, eticheta = _fereastra_tva(periodicitate, an, luna)
    gasit, _rand = _d300_depus_randuri(conn, schema, an, luni[-1])
    if not gasit:
        sursa = ("după vectorul fiscal: TVA %s din %s" % (periodicitate, _pu_data(perioada["de_la"]))
                 if perioada else "după periodicitatea TVA din Date firmă")
        return {"an": an, "luna": luni[-1], "perioada": eticheta, "stare": "gri", "facturi_necontabilizate": [],
                "constatari": [_gri_liber("d300", "TVA", "D300 %s nedepus." % eticheta,
                                          "Lipsește decontul D300 %s (luna %02d/%d e în %s, %s): comparația "
                                          "declarației cu contabilitatea se face după depunerea lui." % (
                                              eticheta, luna, an, eticheta, sursa), an, luni[-1],
                                          {"fel": "investigatie", "cauza": "decontul perioadei nu e încă depus",
                                           "actiune": "Generează și depune D300 %s din Declarații." % eticheta, "facturi": []})],
                "limita": "Perioada comparată: %s (%s). Decontul ei nu e depus: nu se compară cu altă perioadă." % (eticheta, sursa),
                "modul": MODUL, "reguli": REGULI}
    return verifica_tva(conn, schema, an, luni[-1], _periodicitate=periodicitate)


def _pu_data(iso):
    from core import pdf_util as _pu
    return _pu.data_ro(iso)


def verifica_tva(conn, schema, an, luna, _periodicitate=None):
    """Verificare TVA: D300 vs contabilitate + cauza + remediu.
    Conexiunea trebuie pozitionata pe schema: get_conn(schema) (ca la declaratii).
    Intoarce si starea GRI daca D300 nu se poate genera (nu ascunde necunoscutul)."""
    from core import d300 as _d300
    from core.common import Perioada, fereastra_tva, perioada_tva_tip
    # gardă subiect (analog cu d112 pe salariati): neplatitor de TVA -> D300 nu se aplica, NU producem verdict.
    # Verdele pe 0-vs-0 ar afirma o verificare fara subiect. platitor_tva==True cu luna goala e legitim (decont
    # nul coincide) -> ramane verde. None (vector incomplet) -> lasat sa ruleze; D300-declaratie e deja gri. DECIZII 23.07.
    with conn.cursor() as cur:
        _row = _repo.select_firma_profil(cur, schema)
    _prof = {}
    if _row is not None:
        _prof["platitor_tva"] = _row[0]
        if len(_row) > 1:
            _prof["tip_decont"] = _row[1]
    if _periodicitate is not None:   # [17.5-K1, AC510] perioada vine din istoricul vectorului (a trecut deja prin el)
        _prof["tip_decont"], _prof["platitor_tva"] = _periodicitate, True
    # [17.5-K1, AC510, sesizarea 3576/11] firma cu istoricul vectorului fiscal: perioada decontului e cea care CUPRINDE luna analizată, după
    # periodicitatea valabilă atunci (TVA trimestrial din 12.11.2026 -> noiembrie e în T4/2026, nu T3); decontul ei nedepus încă se spune
    # („lipsește T4”), nu se înlocuiește cu trimestrul dinainte; o lună din pauza înregistrării n-are decont. Fără istoric se folosește profilul trimestrial cunoscut.
    from core import vector_fiscal_perioade as _vfp
    with conn.cursor() as _c_v:
        _pv = _vfp.periodicitate_la(_c_v, schema, "tva", an, luna) if _periodicitate is None else None
    # În prima lună după trimestru, controlul de scadență (694) privește trimestrul
    # încheiat. În a doua lună, acea scadență a trecut: analizăm trimestrul lunii alese.
    if _pv is None and _periodicitate is None and luna % 3 == 2 and _prof.get("platitor_tva") is True:
        tip = str(_prof.get("tip_decont") or "").strip().lower()
        if tip == "t" or "trim" in tip:
            _pv = ("trimestrial", None)  # AC539: periodicitate cunoscută, fără dată istorică inventată
    if _pv is not None:
        return _verifica_tva_dupa_vector(conn, schema, an, luna, _pv)
    # [lotul 14, 694] comparația e pe perioada fiscală COMPLETĂ care se depune (T3 în octombrie), nu pe fereastra în curs (T4)
    an, luna, _perioada_txt = perioada_comparata(_prof.get("tip_decont"), an, luna)
    if _prof.get("platitor_tva") is False:
        return {"an": an, "luna": luna, "stare": "verde", "constatari": [], "facturi_necontabilizate": [],
                "limita": "Firmă neplătitoare de TVA — D300 nu se datorează, nimic de verificat.",
                # [Retest 2 pct.9] spus pe ecran, nu tăcut
                "nu_se_aplica": ["D300 față de contabilitate: nu se aplică — firma nu e plătitoare de TVA, deci nu depune decontul D300."],
                "modul": MODUL, "reguli": REGULI}
    try:
        # [Retest 2, 09.10.2026] Decontul se generează pe perioada LUI, nu pe luna evaluată: la trimestrial, luna 10 e în T4, al cărui
        # decont poartă eticheta 12 (DUK regula R18: „Decontul trimestrial se depune pentru una din lunile …”). Generat pe luna 10, cădea
        # în R18 și firma trimestrială apărea „nu se poate verifica” în fiecare lună din mijlocul trimestrului.
        from datetime import timedelta as _td
        try:
            _inc, _sf = fereastra_tva(Perioada(an, luna=luna), perioada_tva_tip(_prof))
            _per_decont = Perioada((_sf - _td(days=1)).year, luna=(_sf - _td(days=1)).month)
        except ValueError:
            _inc = _sf = None                      # tipul decontului necompletat: generarea spune ea de ce nu se poate
            _per_decont = Perioada(an, luna=luna)
        _xml, res = _d300.genereaza(conn, schema, _per_decont)
        if _inc is None:
            _inc, _sf = fereastra_tva(Perioada(an, luna=luna), perioada_tva_tip(_prof))
        _ult = _sf - _td(days=1)
    except Exception as e:
        from core.perioada import PerioadaNeconfirmata
        if isinstance(e, PerioadaNeconfirmata):
            cauza = _fara_eticheta(e)
            actiune = "Confirmă perioada lunii (o face administratorul firmei)."
        elif isinstance(e, ValueError):
            # [cauza_precisa] eroare de business precisa - nu o acoperi cu genericul
            cauza = str(e)
            actiune = "Corectează în Date firmă ce indică mesajul, apoi reîncearcă."
        else:
            cauza = "Date lipsă sau profil fiscal incomplet."
            actiune = "Completează profilul firmei și reîncearcă."
        return {"an": an, "luna": luna, "perioada": _perioada_txt, "stare": "gri",
                "constatari": [_gri_liber(
                    "d300", "TVA", "D300 nu s-a putut genera.",
                    f"Nu se poate verifica TVA-ul: decontul nu se poate calcula ({_fara_eticheta(e)}).", an, luna,
                    {"fel": "investigatie", "cauza": cauza, "actiune": actiune, "facturi": []})],
                "facturi_necontabilizate": [],
                "limita": "Verificarea TVA nu a fost efectuată — riscul rămâne neacoperit."}

    R = res["R"] if isinstance(res, dict) else getattr(res, "R", {})
    # FEREASTRA FISCALA (3a): rulajele si facturile se compara pe ACEEASI fereastra ca D300 - pentru
    # trimestriali D300 agrega tot trimestrul (fereastra_tva), deci comparatia cu O luna calendaristica
    # dadea rosu fals garantat. Foloseste perioada fiscala TVA din vectorul firmei (tip_decont).
    # (fereastra `_inc`/`_sf` și ultima ei lună `_ult` sunt calculate mai sus, odată cu generarea)
    _de, _pana = (x.isoformat() for x in _zile_inregistrate(conn, schema, _inc, _sf))   # [17.5-K61, AC885] fereastra decontului
    # [interdictia 32 / R40] Intai ce s-a DEPUS. Cheia depunerii NU e luna curenta, ci ULTIMA LUNA A
    # FERESTREI TVA: pentru trimestriali, coada scrie luna 3/6/9/12 (eticheta decontului), nu luna
    # calendaristica. Fereastra e semi-deschisa [inceput, sfarsit), deci ultima luna e sfarsit-1 zi.
    # Fara corectia asta, cautarea ar rata sistematic exact firmele trimestriale - si ar rata TACUT.
    _gasit_dep, _randuri_dep = _d300_depus_randuri(conn, schema, _ult.year, _ult.month)
    sursa_declarat = "regenerat"
    if _gasit_dep and _randuri_dep:
        _R_dep = (_randuri_dep or {}).get("R") or {}
        if _R_dep:
            R, sursa_declarat = _R_dep, "depus"
    necontate = facturi_necontabilizate(conn, schema, _de, _pana)
    # [08.10.2026, decizia Costin pct.1 la §6 S6] TVA-ul din prețul de raft stă pe analiticul lui (`stocuri.CONT_TVA_STOC`), deci
    # semnalul „exigibilitate decalată” citește sinteticul 4428 EXACT: numai TVA-ul la încasare / taxarea inversă
    rulaje = rulaje_interval(conn, schema, _de, _pana, ("4427", "4426", "4423", "4424", "4428"))
    with conn.cursor() as _c_aj:
        _aj_4427 = _repo.select_ajustari_taxa_4427(_c_aj, schema, _de, _pana)   # [lotul 11, C76]
    constatari = compara_tva(R, rulaje, an, luna, necontate,
                             sursa_declarat=sursa_declarat, ajustari_4427=_aj_4427,
                             patru_ochi=_patru_ochi_activ(conn, schema))
    # [deficiența 284]; [17.5-Q12, F169] cu facturile pe care decontul le exclude nominal (eticheta lor, aceeași cu documentul justificativ al notei)
    _excluse = [x.get("eticheta") for x in (getattr(res, "excluse_strain", None) or []) if isinstance(x, dict)]
    constatari = ciorne_care_explica(conn, schema, _de, _pana, constatari, excluse=_excluse)
    # [R35, 28.08.2026] A DOUA INSTANTA, in aceeasi functie, si nu se vede din prima: agregarea
    # era `rosu if any(rosu) else verde` - fara ramura de GRI. Orice constatare gri (semnalul pe
    # 4428 exista de dinainte, iar de azi si verdele-peste-necunoscut) se COLAPSA in verde la
    # nivelul de sus. Fara randul asta, reparatia de mai sus ar fi aratat facuta si n-ar fi fost.
    # Aceeasi forma pe care o au deja `verifica_d390` si `verifica_d112`.
    if any(c["stare"] == "rosu" for c in constatari):
        stare = "rosu"
    elif any(c["stare"] == "gri" for c in constatari):
        stare = "gri"
    else:
        stare = "verde"
    return {
        "an": an, "luna": luna, "perioada": _perioada_txt, "stare": stare, "constatari": constatari,
        "facturi_necontabilizate": necontate,

        "limita": (("Perioada comparată: %s. " % _perioada_txt) +
                   ("Verificat: D300 depus (rândurile salvate la depunere) față de conturile "
                    "4427/4426. " if sursa_declarat == "depus" else
                    "Verificat: D300 generat azi din facturile perioadei, nu cel depus — față de "   # [lotul 13, 571]
                    "conturile 4427/4426. ") +
                   "Evidența = note validate; ciornele nu intră în rulaj. "
                   "Neverificat: dacă D300 depus efectiv la ANAF coincide cu cel calculat aici "
                   "(necesită SPV)."),
        "modul": MODUL, "reguli": REGULI,
    }


# ============================================================
#  F163 — D390 (operațiuni intracomunitare de BUNURI) vs EVIDENȚA contabilă validată.
#
#  NU e control declarație-vs-declarație (D390↔D300). Verificat la sursă (19.07.2026,
#  vezi DECIZII.md): rândurile intracom ale D300 (R1_1 livrări, R5_1 achiziții) sunt
#  MANUAL-ONLY (d300.calcul_d300 le ia doar din `manual`, transmis prin body la generare,
#  declaratii_api.py) și NEPERSISTATE — public.declaratii_depuse (coada_api.py) e jurnal gol
#  (tenant/an/lună/tip/dată, fără valori de rânduri, fără XML depus). Un D300 regenerat de
#  aici ar avea mereu R1_1=R5_1=0 -> roșu pe orice firmă cu IC (zgomot); iar reconstruit din
#  aceleași facturi ca D390 -> verde trivial (aceeași sursă). Deci a doua sursă REALĂ e
#  evidența contabilă validată, nu a doua declarație. Când se vor persista rândurile
#  declarațiilor depuse -> abia atunci D-vs-D real (v2, prerechizit comun mai multor controale).
#
#  Regula direcțională (VIES = sursă mai autoritară pentru IC — partenerul a raportat pe latura
#  lui): declarat la VIES DAR absent din evidența validată = ROȘU (semnal tare + risc ANAF);
#  invers (în evidență, neraportat la VIES) = GRI (poate fi decalaj de perioadă); cifre diferite
#  = GRI (decalaj exigibilitate art.284, regularizări, rotunjire = legitim); ambele 0 = tăcut.
#  Remediu roșu = SUGERAT (corecția e în contabilitate SAU în recapitulativă — o confirmă omul,
#  nu e mecanică). DOAR BUNURI (auto-maparea D390: emisă->L, primită->A); serviciile IC (P/S)
#  rămân v2 (D390 le ia manual, iar d300 nu expune R3_1_1/R7_1_1).

D390_PERECHI = (
    ("Livrări intracomunitare de bunuri", "L", "emisa",
     "art. 294 alin.(2) lit.a) și d) Cod fiscal (livrări scutite cu drept de deducere)"),
    ("Achiziții intracomunitare de bunuri", "A", "primita",
     "art. 278 Cod fiscal (locul) / taxare inversă"),
)


def _fereastra_tva(tip_dec, an, luna):
    """Fereastra de comparație = perioada fiscală TVA după tip_decont. D390 e MEREU lunar; pentru
    firmă trimestrială se însumează cele 3 luni ale trimestrului și se compară cu o singură fereastră.
    Întoarce (luni, data_de, data_pana, eticheta). Datele = 'YYYY-MM-DD', interval [de, pana)."""
    t = str(tip_dec or "").strip().lower()
    if t == "t" or "trim" in t:
        tri = (luna - 1) // 3
        luni = [tri * 3 + 1, tri * 3 + 2, tri * 3 + 3]
        from core.control_fiscal_api import perioada_canonica   # forma ecranelor, „T4/2026” (DS cap.4; detectorul de text, 10.10)
        eticheta = perioada_canonica(an, luni[-1], "trim")   # luna de ancoră a trimestrului (ultima)
    elif t == "s" or "sem" in t:
        sem = (luna - 1) // 6
        luni = list(range(sem * 6 + 1, sem * 6 + 7))
        eticheta = "semestrul %d/%d" % (sem + 1, an)
    elif t == "a" or t.startswith("an"):
        luni = list(range(1, 13))
        eticheta = "anul %d" % an
    else:
        luni = [luna]
        eticheta = "%02d/%d" % (luna, an)
    data_de = "%04d-%02d-01" % (an, luni[0])
    lm = luni[-1]
    data_pana = ("%04d-01-01" % (an + 1,)) if lm == 12 else ("%04d-%02d-01" % (an, lm + 1))
    return luni, data_de, data_pana, eticheta


def perioada_comparata(tip_dec, an, luna):
    """[lotul 14, deficiența 694, comanda Costin 14.1, verbatim: „Fiecare comparație își arată perioada, iar la scadență compară perioada
    care se depune.”] Luna de ancoră (an, luna) a ULTIMEI PERIOADE FISCALE TVA COMPLETE până la luna `luna` inclusiv: lunar — luna însăși;
    trimestrial — trimestrul încheiat (3 / 6 / 9 / 12; într-o lună din mijlocul unui trimestru, trimestrul dinainte), semestrial și anual la
    fel. Comparația declarație–contabilitate pe perioada neîncheiată (T4 în octombrie: 12.705 / 105 / 12.600) compara un decont care încă nu
    se depune cu o evidență pe jumătate. Returnează (an, luna, eticheta perioadei: „09/2026”, „T3/2026”, „semestrul 1/2026”, „2025”)."""
    luni, _de, _pana, eticheta = _fereastra_tva(tip_dec, an, luna)
    if luni[-1] != luna:
        an, luna = (an, luni[0] - 1) if luni[0] > 1 else (an - 1, 12)
        _l, _d, _p, eticheta = _fereastra_tva(tip_dec, an, luna)
    return an, luna, eticheta


def facturi_ic(conn, schema, data_de, data_pana, cu_servicii=False):
    """Facturile IC (partener UE, non-RO) în [data_de, data_pana), grupate pe directie, fiecare cu
    starea de contabilizare (are notă VALIDATĂ) și are_ciorna. Clasificarea UE = ACEEAȘI ca d390
    (refolosesc _CUI_UE + TARI_UE, nu construiesc paralel): emisă->livrări (L), primită->achiziții (A),
    doar BUNURI (auto-maparea D390). CUI-ul: întâi clientul din nomenclator, altfel tert_cui (ca d390.pull:
    facturile PRIMITE n-au niciodată client_id)."""
    import psycopg2.extras as _E
    from core.d390 import _CUI_UE, TARI_UE
    out = {"emisa": [], "primita": []}
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        for r in _repo.select_inregistrari_6(cur, schema, data_de, data_pana):
            cui = (r["c_cui"] or r["tert_cui"] or "").strip().upper().replace(" ", "").replace("-", "")
            m = _CUI_UE.match(cui)
            if not m:
                continue
            tara = m.group(1)
            if tara == "RO" or tara not in TARI_UE:
                continue
            # [F3 etapa 7] doar BUNURI IC: D390 cod A e bunuri, serviciile IC (cod S, manual)
            # sunt NEVERIFICATE aici (limita declarata). axa_ic='servicii' se exclude; bunuri +
            # legacy NULL raman - altfel o factura de servicii IC umfla comparatia de bunuri.
            # [deficiența 300, 17.10.2026] `cu_servicii`: sonda de FAPT a selectorului (există operațiuni IC?) le numără și pe ele — D390
            # se datorează și pentru prestările de servicii intracomunitare (CF art.325 alin.(1) lit.c)
            if (r.get("axa_ic") or "").strip().lower() == "servicii" and not cu_servicii:
                continue
            if r["directie"] in out:
                out[r["directie"]].append(dict(r))
    return out


def compara_d390(baze, ic_facturi, patru_ochi=True):
    """PURA: bazele IC declarate în D390 (din facturi) vs evidența contabilă VALIDATĂ a acelorași
    facturi IC. baze = {"L": int, "A": int} (din res.rezumat D390); ic_facturi = {"emisa":[...],
    "primita":[...]} de la facturi_ic(). Regula direcțională documentată în capul secțiunii F163."""
    rez = []
    for eticheta, cheie, directie, art in D390_PERECHI:
        decl = _d(baze.get(cheie, 0))
        facturi = ic_facturi.get(directie, [])
        necontate = [f for f in facturi if not f.get("contabilizata")]
        contab = sum(_d(f.get("total")) - _d(f.get("tva")) for f in facturi if f.get("contabilizata"))
        dif = decl - contab
        temei = (f"D390 baza {cheie} (facturi intracomunitare, auto — art. 325 Cod fiscal, declarația "
                 f"recapitulativă) vs evidența contabilă validată a acelorași facturi ({art}; "
                 f"OMFP 1802/2014). Numai note validate — ciorna e propunere, nu dovadă. "
                 f"Limită: numai bunuri intracomunitare, nu servicii; nu se compară cu D300 depus.")
        baza = {"eticheta": eticheta, "declarat": decl, "contabil": contab,
                "diferenta": dif, "temei": temei, "sursa_declarat": SURSA_D390}
        # ambele 0 -> nimic de raportat
        if decl == 0 and contab == 0:
            continue
        # coerent (inclusiv toleranța de rotunjire la leu)
        if abs(dif) <= TOLERANTA:
            rez.append(dict(baza, stare="verde",
                mesaj=f"{eticheta}: D390 și evidența validată coincid ({_lei(decl)}).", remediu=None))
            continue
        # ROȘU: declarat la VIES, dar NIMIC în evidența validată (semnal tare)
        if decl > 0 and contab == 0:
            cioarna = [f for f in necontate if f.get("are_ciorna")]
            cauza = (f"{declara('D390', SURSA_D390)} {_lei(decl)} operațiuni intracomunitare la VIES, dar nicio factură IC "
                     f"nu are notă validată în evidența contabilă")
            if cioarna:
                cauza += f" ({len(cioarna)} au note în ciornă, neconfirmate)"
            cauza += "."
            rez.append(dict(baza, stare="rosu",
                mesaj=(f"{eticheta}: {declara('D390', SURSA_D390)} {_lei(decl)}, evidența validată are {_lei(contab)} "
                       f"(diferență {_lei(dif)})."),
                remediu={"fel": "sugerat", "cauza": cauza,
                    "actiune": ("Verifică operațiunile: fie contabilizează facturile IC (%s), "
                                "fie corectează declarația recapitulativă dacă au fost "
                                "raportate greșit la VIES. Corecția o confirmă omul — nu e mecanică."
                                % ("notă validată, patru ochi" if patru_ochi else "notă validată")),
                    "facturi": [f["id"] for f in necontate]}))
            continue
        # GRI invers: evidență validată > declarat (în contabilitate, neraportat la VIES) — mai puțin sigur
        if dif < -TOLERANTA:
            rez.append(dict(baza, stare="gri",
                mesaj=(f"{eticheta}: evidența validată are {_lei(contab)}, {declara('D390', SURSA_D390)} {_lei(decl)} "
                       f"(diferență {_lei(dif)})."),
                remediu={"fel": "investigatie",
                    "cauza": ("Operațiuni IC în evidența validată care nu apar în D390 — mai puțin sigur "
                              "decât inversul (poate fi decalaj de perioadă: nota validată în această "
                              "fereastră, recapitulativă cu altă cadență, sau operațiune neraportată încă)."),
                    "actiune": ("Verifică dacă operațiunile trebuie raportate la VIES pentru această "
                                "perioadă sau au fost/urmează a fi raportate în altă recapitulativă."),
                    "facturi": []}))
            continue
        # GRI: ambele > 0, cifre diferite — NICIODATĂ roșu pe diferență de cifre
        rez.append(dict(baza, stare="gri",
            mesaj=(f"{eticheta}: {declara('D390', SURSA_D390)} {_lei(decl)}, evidența validată are {_lei(contab)} "
                   f"(diferență {_lei(dif)})."),
            remediu={"fel": "investigatie",
                "cauza": ("Ambele au valori, dar diferite — nu se declară roșu pe diferență de cifre "
                          "(decalaj de exigibilitate art. 284, regularizări, rotunjire = legitime)."),
                "actiune": ("Verifică: facturi IC încă necontabilizate, storno, corecții de perioadă, "
                            "operațiuni cu data în altă fereastră decât înregistrarea."),
                "facturi": [f["id"] for f in necontate]}))
    return rez


# ============================================================
#  F163 D-vs-D REAL (deblocat de F198) — A TREIA sursă: D390 vs D300 DEPUS.
#  Nu înlocuiește compara_d390 (evidența validată rămâne); o completează. Citește randurile
#  intracom ale D300 EFECTIV DEPUS din public.declaratii_depuse_curente.randuri (persistate la
#  depunere, F198). R1_1 (livrări IC) / R5_1 (achiziții IC) se DERIVĂ din facturile cu partener din
#  UE (`core/d300.py`) și pot fi completate manual când nu există astfel de facturi; cheie absentă
#  => 0, dar temeiul spune de ce (contabilul vede CAUZA).
#
#  [02.09.2026] Textul de aici spunea, din naștere, „MANUAL-ONLY". **Fals, și contrazis de chiar
#  funcția de dedesubt**, al cărei mesaj `absent_txt` scrie că rândul „se derivă AUTOMAT din
#  facturile cu partener din UE". Măsurat pe portofoliu, nu dedus: pe `tenant_004`, o achiziție IC
#  de 12.000 lei înregistrată după depunere a produs `R5_1 = 12000` în rectificativă, fără nicio
#  intrare manuală. *A doua instanță a aceleiași clase în două zile — un text fals despre rândurile
#  IC —, iar prima a fost reparată în altă parte, unde o citea contabilul.*
# ============================================================
D390_D300_PERECHI = (
    ("Livrări IC — D390 vs D300 depus", "L", "R1_1"),
    ("Achiziții IC — D390 vs D300 depus", "A", "R5_1"),
)


#: Tipul de constatare al SINGUREI perechi orizontale care exista azi (declaratie contra
#: declaratie, nu declaratie contra propriei surse). Masurat 01.09.2026: din tot ce confrunta
#: aplicatia, asta e singura pereche orizontala. `core/supervizor.py` o culege dupa eticheta asta.
TIP_D390_VS_D300 = "D390_VS_D300_IC"


def _stampileaza(constatari, tip):
    """Pune `tip_constatare` pe fiecare constatare. INVELIS, nu editare pe fiecare `return`: functia
    de mai jos are patru cai de iesire, iar una ratata ar fi lasat o constatare fara tip — iar
    supervizorul ar fi sarit-o TACUT, adica exact felul de tacere care arata ca un raspuns."""
    for c in constatari:
        if isinstance(c, dict):
            c["tip_constatare"] = tip
    return constatari


def compara_d390_vs_d300(baze, gasit, randuri, perioada=None):
    """Invelis: cheama comparatia si stampileaza tipul. Corpul e in `_compara_d390_vs_d300`."""
    return _stampileaza(_compara_d390_vs_d300(baze, gasit, randuri, perioada), TIP_D390_VS_D300)


def _compara_d390_vs_d300(baze, gasit, randuri, perioada=None):
    """PURA. baze = {"L": int, "A": int} (bazele IC din D390, recalculate pe ACEEAȘI perioadă ca D300
    depus). gasit = există D300 depus (bool). randuri = dict-ul `randuri` persistat al D300 depus (sau
    None = depus fără rânduri). perioada = eticheta perioadei evaluate (ex. "06/2026", "trimestrul
    2/2026") — se afișează explicit, fiindcă e alta decât restul ecranului (luna curentă).
    Reguli (cap secțiune F163 + regula direcțională VIES): zero depus -> GRI; randuri NULL -> GRI;
    D390>0 & D300 nu declară -> ROȘU (sugerat); ambele>0 diferite (sau D300>0 & D390=0) -> GRI (decalaj
    exigibilitate, NICIODATĂ roșu pe cifre); ambele 0 -> tăcut."""
    per_sufix = (", perioada %s" % perioada) if perioada else ""
    if not gasit:
        return [_absenta_libera(
            "d390", "D390 vs D300 depus" + per_sufix,
            ("Declarație față de declarație: baza intracomunitară din D390 față de D300 depus (rândurile salvate la depunere). "
             "Niciun D300 nu e depus prin aplicație în perioada TVA, deci nu e nimic de comparat. E o absență, nu o "
             "diferență — de aceea nu e semnalată cu roșu."),
            "Nu există D300 depus în fereastră — nu se poate compara declarația recapitulativă (D390) cu decontul.",
            "declarațiile D300 depuse prin aplicație, în fereastra TVA")]
    if randuri is None:
        return [_absenta_libera(
            "d390", "D390 vs D300 depus" + per_sufix,
            ("D300 din perioadă a fost depus fără rândurile salvate (o depunere de dinainte ca aplicația să le "
             "păstreze, sau un import). Lipsa datelor nu e o diferență — de aceea nu e semnalată cu roșu."),
            "D300 depus fără rândurile salvate — nu se poate compara.",
            "rândurile salvate ale D300 depus în perioadă")]
    R = (randuri or {}).get("R") or {}
    rez = []
    for eticheta, cheie, rand in D390_D300_PERECHI:
        _rand_om = "rândul " + rand[1:].replace("_", ".")   # „R5_1” -> „rândul 5.1” (retest 08.10 pct.14: nu codul intern)
        eticheta = eticheta + per_sufix
        decl = _d(baze.get(cheie, 0))
        prezent = rand in R
        d300 = _d(R.get(rand, 0))
        if decl == 0 and d300 == 0:
            continue                                   # tăcut
        dif = decl - d300
        baza = {"eticheta": eticheta, "declarat_d390": int(decl), "declarat_d300": int(d300),
                "diferenta": int(dif)}
        absent_txt = ("" if prezent else
                      f" Atenție: {_rand_om} lipsește din D300 depus. Rândul se derivă automat din facturile "
                      "cu partener din UE și se scrie doar dacă existau astfel de "
                      "facturi la generare; în lipsa lor poate fi introdus manual, dar nu peste cel "
                      "derivat (dublă numărare, refuzată). Absența lui înseamnă că la generare nu "
                      "erau facturi IC înregistrate — nu că n-au existat operațiuni.")
        temei = (f"Declarație față de declarație: D390 bază {cheie} față de D300 depus, {_rand_om} "
                 f"(rândurile salvate la depunere). D390 = declarația recapitulativă VIES, sursă mai autoritară.{absent_txt}")
        if abs(dif) <= TOLERANTA:
            rez.append(dict(baza, stare="verde",
                mesaj=f"{eticheta}: D390 și D300 depus coincid ({_lei(decl)}).", temei=temei, remediu=None))
        elif decl > 0 and d300 == 0:
            rez.append(dict(baza, stare="rosu",
                mesaj=(f"{eticheta}: {declara('D390', SURSA_D390)} {_lei(decl)}, D300 depus declară {_lei(d300)} "
                       f"(diferență {_lei(dif)})."),
                temei=temei,
                remediu={"fel": "sugerat",
                    "cauza": (f"D390 raportează {_lei(decl)} operațiuni intracomunitare la VIES, dar D300 depus "
                              f"nu le declară pe rândul {rand}"
                              + ("" if prezent else " (rândul lipsește din decontul depus)") + "."),
                    "actiune": ("Verifică: fie completează rândul intracomunitar în D300 (rectificativă), fie "
                                "corectează D390 dacă a fost raportat greșit la VIES. Corecția o confirmă omul."),
                    "facturi": []}))
        else:
            rez.append(dict(baza, stare="gri",
                mesaj=(f"{eticheta}: D390 {_lei(decl)} vs D300 depus {_lei(d300)} (diferență {_lei(dif)})."),
                temei=temei + " Cifre diferite = decalaj de exigibilitate (art. 284), regularizări sau rotunjire — legitim, nu eroare.",
                remediu=None))
    return rez


def _d300_depus_randuri(conn, schema, an, luna):
    """(gasit, randuri) pentru D300 DEPUS CURENT (public.declaratii_depuse_curente) al firmei, în
    perioada (an, luna = ultima lună a ferestrei TVA). gasit=False -> niciun D300 depus; randuri=None
    -> depus fără rânduri persistate (pre-F198). Citește public.* calificat (conn e poziționat pe schema
    tenantului). tip='d300' = depunere prin app (importurile istorice sunt 'D300' uppercase, randuri NULL)."""
    with conn.cursor() as cur:
        row = _repo.select_public_5(cur, schema)
        if not row:
            return False, None
        r = _repo.select_public_6(cur, an, luna, row)
    return (r is not None), (r[0] if r else None)


def _d300_depus_recent(conn, schema):
    """(an, luna, randuri) pentru CEA MAI RECENTĂ depunere D300 prin aplicație (tip='d300',
    public.declaratii_depuse_curente) a firmei — luna = ultima lună a perioadei TVA (cf. coada_api:
    lunar->luna, trim->trim*3, anual->12). None dacă firma n-a depus niciun D300 prin aplicație.
    randuri poate fi None (depunere pre-F198). AICI e reparat gri-ul permanent al D-vs-D: fereastra NU
    e luna curentă (D300 se depune în luna URMĂTOARE -> mereu gri), ci ultima perioadă efectiv depusă;
    baza D390 se recalculează pe ACEA perioadă (apelantul), ca ambele laturi să fie aceeași perioadă."""
    with conn.cursor() as cur:
        row = _repo.select_public_7(cur, schema)
        if not row:
            return None
        r = _repo.select_public_8(cur, row)
    return (r[0], r[1], r[2]) if r else None


def orizontal_d390_vs_d300(conn, schema, tip_dec, an, luna):
    """AXA ORIZONTALA a lui F163, cu O SINGURA iesire — invelis peste corpul de mai jos.

    **DE CE EXISTA ca functie, si nu ca bloc in `verifica_d390` (01.09.2026).** Comparatia
    declaratie-contra-declaratie avea CINCI cai de iesire, nu patru. Patru sunt in functia PURA
    `compara_d390_vs_d300` si aveau gard
    (`core/test_supervizor.py::test_perechea_orizontala_e_stampilata_pe_TOATE_caile`). A cincea —
    *nicio depunere D300 prin aplicatie* — traia un nivel mai sus, in corpul lui `verifica_d390`, si
    chema `_absenta_libera` DIRECT, fara `_stampileaza`. Constatarea iesea fara `tip_constatare`,
    iar `core/supervizor.constatari_firma` o SAREA tacut, socotind-o verticala.

    **MASURAT 01.09.2026, pe cele 19 firme ale portofoliului:** supervizorul vedea **3** constatari
    orizontale si pierdea tacut **13** — cele 13 firme fara nicio depunere D300. Tacerea arata exact
    ca un raspuns: pe ele supervizorul raporta *zero constatari*, care se citeste „n-am ce semnala",
    cand adevarul era „comparatia nici nu e posibila".

    **DE CE INVELIS, si nu inca un `_stampileaza` pe ramura care lipsea.** Peticirea ramurii ar fi
    lasat clasa in picioare: a sasea cale s-ar fi nascut la fel de tacut. Cu o singura iesire,
    ORICE cale noua din corp iese stampilata prin constructie. Aceeasi alegere ca la
    `compara_d390_vs_d300` (vezi `_stampileaza`), aplicata cu un nivel mai sus."""
    return _stampileaza(_orizontal_d390_vs_d300(conn, schema, tip_dec, an, luna),
                        TIP_D390_VS_D300)


def _orizontal_d390_vs_d300(conn, schema, tip_dec, an, luna):
    """CORPUL. Mutat VERBATIM din `verifica_d390` (01.09.2026) — comparatia nu s-a schimbat, doar
    locul ei si invelisul. `an`/`luna` raman perioada de RAPORTARE a constatarii (luna evaluata),
    nu perioada comparata: aia e a D300-ului depus si se afiseaza in eticheta."""
    from core import d390 as _d390   # local, ca in `verifica_d390` de unde a fost mutat blocul
    constatari = []
    rec_d300 = _d300_depus_recent(conn, schema)
    if rec_d300 is None:
        constatari.append(_absenta_libera(
            "d390", "D390 vs D300 depus",
            ("Declarație față de declarație: baza D390 a operațiunilor intracomunitare față de rândurile intracomunitare ale "
             "D300 efectiv depus (salvate la depunere). Niciun D300 nu e încă depus prin aplicație, deci comparația devine "
             "posibilă după prima depunere. E o absență, nu o diferență — de aceea nu e semnalată cu roșu."),
            "Nicio depunere D300 prin aplicație — declarația recapitulativă (D390) nu are cu ce se compara.",
            "depunerile D300 prin aplicație, cu rândurile salvate"))
    else:
        an_d, luna_d, randuri_d = rec_d300
        luni_d, _de_d, _pana_d, eticheta_d = _fereastra_tva(tip_dec, an_d, luna_d)
        try:
            baze_d = {"L": 0, "A": 0}
            for m in luni_d:
                res_d = _d390.calculeaza(conn, schema, an_d, m)
                rez_d = res_d["rezumat"] if isinstance(res_d, dict) else getattr(res_d, "rezumat", {})
                baze_d["L"] += int(rez_d.get("L", 0))
                baze_d["A"] += int(rez_d.get("A", 0))
            constatari += compara_d390_vs_d300(baze_d, True, randuri_d, perioada=eticheta_d)
        except Exception as e:
            constatari += _stampileaza([_gri_liber(
                "d390", "D390 vs D300 depus, perioada %s" % eticheta_d,
                "Declarație față de declarație: baza D390 se recalculează pe perioada D300 depus; recalcularea a eșuat.",
                "Nu se poate recalcula D390 pe perioada depusă (%s) pentru comparație (%s)." % (eticheta_d, e),
                an, luna)], TIP_D390_VS_D300)
    return constatari


def verifica_d390(conn, schema, an, luna):
    """F163: D390 (bunuri IC) vs evidența contabilă validată a facturilor IC. Fereastra = luna calendaristică
    confruntată, pentru orice periodicitate TVA (D390 se depune lunar). Gri dacă D390 nu se poate genera. Vezi capul
    secțiunii F163 pentru filozofie (NU e D-vs-D)."""
    from core import d390 as _d390
    with conn.cursor() as cur:
        row = _repo.select_firma_profil_2(cur, schema)
    tip_dec = row[0] if row else None
    # [17.5-M, AC036] D390 se depune lunar, pe luna calendaristică (art. 325 alin. (2) Cod fiscal), indiferent de periodicitatea TVA:
    # fereastra e luna confruntată însăși, fără pasul înapoi al lui perioada_comparata (acela rămâne pentru D300 / TVA).
    luni, data_de, data_pana, fereastra = _fereastra_tva("lunar", an, luna)
    _perioada_txt = fereastra
    # [Retest 2, pct.9] „unde D300 nu se aplică, afișează «nu se aplică».” Neplătitorul (art.317) nu depune D300: confruntarea nu rulează.
    # [deficiența 195, proba blocului F: „pe o firmă fără declarant, rândul «D390 față de D300: nu se aplică» lipsește; în locul lui apare
    # «D390 nu se poate genera: lipsă declarant»”] neaplicarea nu depinde de generarea D390 — se stabilește înaintea ei și se spune
    # și când D390 nu se poate calcula
    with conn.cursor() as cur:
        _rp = _repo.select_firma_profil(cur, schema)
    nu_se_aplica = []
    if _rp is not None and _rp[0] is False:
        nu_se_aplica.append("D390 față de D300 depus: nu se aplică — firma nu e plătitoare de TVA, deci nu depune decontul D300.")
    try:
        baze = {"L": 0, "A": 0}
        for m in luni:
            # calculeaza(), NU genereaza(): la VERIFICARE zero operatiuni e baza 0, nu eroare.
            # genereaza() are poarta fiscala (D390 nu se depune pe zero) - corecta la emitere,
            # gresita aici: ar face verificatorul gri pe orice luna fara operatiuni.
            res = _d390.calculeaza(conn, schema, an, m)
            rezumat = res["rezumat"] if isinstance(res, dict) else getattr(res, "rezumat", {})
            baze["L"] += int(rezumat.get("L", 0))
            baze["A"] += int(rezumat.get("A", 0))
    except Exception as e:
        from core.perioada import PerioadaNeconfirmata
        if isinstance(e, PerioadaNeconfirmata):
            _cauza = _fara_eticheta(e)
            _actiune = "Confirmă perioada lunii (o face administratorul firmei)."
        elif isinstance(e, ValueError):
            _cauza = str(e)  # [cauza_precisa] eroare de business - nu o acoperi cu genericul
            _actiune = "Corectează în Date firmă ce indică mesajul, apoi reîncearcă."
        else:
            _cauza = "Date lipsă sau profil incomplet."
            _actiune = "Completează profilul firmei și facturile, apoi reîncearcă."
        return {"an": an, "luna": luna, "perioada": _perioada_txt, "fereastra": fereastra, "stare": "gri",
                # [01.09.2026] IESIRE TIMPURIE: comparatia ORIZONTALA nu s-a atins. Se DECLARA,
                # ca supervizorul sa nu citeasca „n-am verificat" drept „n-am ce semnala".
                "orizontal_rulat": False, "constatari": [_gri_liber(
                    "d390", "Intracomunitar", "D390 nu s-a putut genera.",
                    f"Nu se pot verifica operațiunile intracomunitare: D390 nu se poate calcula ({_fara_eticheta(e)}).",
                    an, luna,
                    {"fel": "investigatie", "cauza": _cauza, "actiune": _actiune, "facturi": []})],
                "limita": "Verificarea D390 nu a fost efectuată — riscul rămâne neacoperit.",
                "nu_se_aplica": nu_se_aplica, "modul": MODUL, "reguli": REGULI}
    ic_facturi = facturi_ic(conn, schema, data_de, data_pana)
    constatari = compara_d390(baze, ic_facturi, patru_ochi=_patru_ochi_activ(conn, schema))
    # [F163 D-vs-D real, deblocat F198] A TREIA sursă: D390 vs D300 DEPUS (randuri persistate).
    # Fereastra PROPRIE (nu luna curentă — D300 se depune în luna următoare, altfel permanent gri):
    # cea mai recentă perioadă cu D300 depus. Baza D390 se RECALCULEAZĂ pe acea perioadă, ca ambele
    # laturi să fie ACEEAȘI perioadă (comparație reală, nu perioade diferite). Perioada = afișată explicit.
    # [Retest 2, pct.9] „firma depune D301, deci pare neplătitoare de TVA, iar verificarea D390 față de D300 n-are sens pentru ea.”
    if not nu_se_aplica:
        constatari += orizontal_d390_vs_d300(conn, schema, tip_dec, an, luna)
    if any(c["stare"] == "rosu" for c in constatari):
        stare = "rosu"
    elif any(c["stare"] == "gri" for c in constatari):
        stare = "gri"
    else:
        stare = "verde"
    necontate_tot = sum(1 for d in ("emisa", "primita")
                        for f in ic_facturi.get(d, []) if not f.get("contabilizata"))
    return {"an": an, "luna": luna, "perioada": _perioada_txt, "fereastra": fereastra, "stare": stare,
            "orizontal_rulat": not nu_se_aplica, "constatari": constatari, "nu_se_aplica": nu_se_aplica,

            "limita": ("Verificat: D390 bunuri IC (livrări L / achiziții A, automat din facturi) față de (1) evidența "
                       f"contabilă validată a acelorași facturi pe perioada comparată ({fereastra}) și (2) D300 "
                       "depus (rândurile salvate la depunere), pe cea mai recentă perioadă efectiv depusă (afișată în "
                       "verdict, alta decât luna curentă — D300 se depune în luna următoare), cu baza D390 "
                       "recalculată pe acea perioadă. Ce se confruntă, exact: rândurile 1.1 și 5.1 ale D300 depus se "
                       "derivă din aceleași facturi IC ca baza D390 — deci nu sunt două surse "
                       "independente. Ce prinde comparația e diferența dintre ce s-a depus atunci și ce arată "
                       "evidența acum; nu prinde o eroare pe care ambele calcule o fac la fel. Gri dacă "
                       "rândurile lipsesc, dacă D300 e depus fără rânduri, sau dacă nu există nicio depunere. "
                       "Nu se verifică: serviciile IC (P/S — D390 le ia manual, iar D300 nu le separă pe "
                       "rândurile 3.1.1 și 7.1.1); triangulația (T/R)."),
            "modul": MODUL, "reguli": REGULI}


# ============================================================
#  F184 — Conformitate cota TVA pe facturile EMISE vs cota standard valabila LA DATA facturii.
#
#  NU e declaratie-vs-contabilitate, ci CONFORMITATE a facturilor emise (grup separat in ecran).
#  Puntea legislatie->re-verificare (v1): conecteaza un check VALUE-AWARE la push-ul F164. Cotele
#  fiscale traiesc parametrizate cu DATA in common.COTE; cota() e period-aware. Cand cota standard se
#  schimba (ex. 19%->21% de la 01.08.2025, Legea 141/2025), o factura emisa la cota VECHE dupa schimbare
#  e neconforma - dar declaratie-vs-contabilitate NU prinde asta (ambele laturi folosesc aceeasi cota).
#
#  Reutilizeaza PRIMITIVA verificatoare.verifica_tva_pe_cota (per-tranzactie, orfana pana acum), NU o
#  rescrie. Wrapper la nivel de firma: itereaza liniile facturilor emise ale lunii, cheama primitiva.
#  GARD anti-fals-pozitiv: se verifica DOAR liniile la o cota din FAMILIA STANDARD (istoricul tva_standard,
#  ex. {19,21}); cotele REDUSE (9/5) si scutit (0) NU depind de schimbarea cotei standard -> se ignora
#  (altfel 9% ar aparea mereu "gresit" fata de 21%). Rosu doar pe cota clar gresita pentru perioada; gri
#  daca nu pot citi facturile; verde/tacit daca toate liniile standard au cota corecta.

def _gri_cota_tva(an, luna, motiv):
    return {"an": an, "luna": luna, "stare": "gri", "constatari": [_gri_liber(
                "d300", "Cotă TVA facturi emise",
                "Conformitatea cotei TVA nu s-a putut evalua.",
                f"Nu se poate verifica cota TVA a facturilor emise: {motiv}", an, luna,
                {"fel": "investigatie", "cauza": "Date lipsă sau necitibile.",
                 "actiune": "Verifică facturile emise ale lunii, apoi reîncearcă.",
                 "facturi": []})],
            "limita": "Verificarea cotei TVA nu a fost efectuată — riscul rămâne neacoperit.",
            "modul": MODUL, "reguli": REGULI}


def verifica_cota_tva(conn, schema, an, luna):
    """F184: cota TVA a facturilor EMISE ale lunii vs cota standard valabila LA DATA facturii.
    Vezi capul sectiunii F184. Conexiunea pozitionata pe schema. Citeste liniile, delega la
    constatare_cota_tva (PURA - testabila fara DB)."""
    import psycopg2.extras as _E
    inceput = "%04d-%02d-01" % (an, luna)
    sfarsit = ("%04d-01-01" % (an + 1,)) if luna == 12 else ("%04d-%02d-01" % (an, luna + 1))
    try:
        with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
            linii = [dict(r) for r in _repo.select_facturi_2(cur, schema, inceput, sfarsit)]
    except Exception as e:
        return _gri_cota_tva(an, luna, f"nu se pot citi facturile emise ({e}).")
    return constatare_cota_tva(linii, an, luna)


def constatare_cota_tva(linii, an, luna):
    """PURA (fara DB): din liniile facturilor EMISE {id, numar, data_emitere, cantitate, pret_unitar,
    cota_tva}, verifica DOAR liniile la cota-familie-standard vs cota standard valabila la data facturii
    (verificatoare.verifica_tva_pe_cota, period-aware). Cote reduse/scutit -> ignorate."""
    from core import verificatoare as _vf
    from core import common as _c
    # familia cotelor standard = toate valorile istorice tva_standard (ex. {19, 21})
    try:
        standard_family = {int(round(float(v) * 100)) for _, v, _ in _c.COTE["tva_standard"]}
    except Exception as e:
        return _gri_cota_tva(an, luna, f"nu se poate citi nomenclatorul cotelor ({e}).")

    verificate = 0
    nedeterminabile = 0   # linii cu cota neparsabila: SARITE, dar declarate in limita - nu ascunse tacit.
    gresite = {}   # factura_id -> {numar, cota_gasita, cota_corecta}
    for l in linii:
        try:
            cota_int = int(round(float(l["cota_tva"])))
        except Exception:
            nedeterminabile += 1   # skip la nivel de LINIE (nu gri global - ar ascunde verdele real pe rest)
            continue
        if cota_int not in standard_family:
            continue   # cota redusa/scutit -> in afara scopului (nu depinde de cota standard)
        baza = _d(l["cantitate"]) * _d(l["pret_unitar"])
        tva_linie = baza * _d(cota_int) / _d(100)
        rez = _vf.verifica_tva_pe_cota(baza, tva_linie, l["data_emitere"])  # PRIMITIVA, nerescrisa
        verificate += 1
        if not rez.get("ok", True) and l["id"] not in gresite:
            gresite[l["id"]] = {"numar": l["numar"], "cota_gasita": cota_int,
                                "cota_corecta": rez.get("cota_pct")}

    temei = ("Cota TVA de pe fiecare factură emisă trebuie să fie cota standard valabilă la data facturii "
             "(registrul de parametri fiscali, cu dată de valabilitate). Legea 141/2025: cota standard 21% din "
             "01.08.2025. Limită: se verifică doar liniile la cotă standard; cota redusă (11%) și scutit "
             "nu depind de schimbarea cotei standard. Nu se verifică dacă produsul necesită cota standard "
             "(clasificare de produs), doar coerența de perioadă.")
    limita = ("Verificat: cota liniilor la cotă standard de pe facturile emise ale lunii vs cota standard "
              "valabilă la data facturii. Neverificat: cotele reduse/scutit (legitim neschimbate); "
              "clasificarea de produs (dacă produsul chiar cere cota standard).")
    if nedeterminabile:
        # linia sarita nu se ascunde: verdictul ramane pe ce s-a putut verifica, dar spune ce n-a intrat.
        limita += (" %s (verdictul acoperă doar liniile cu cotă citibilă)."
                   % _cate(nedeterminabile, "linie cu o cotă care nu se poate citi — neverificată",
                           "linii cu o cotă care nu se poate citi — neverificate"))

    if not gresite:
        constatari = [] if verificate == 0 else [_fapt_liber(
            "d300", "Cotă TVA facturi emise", temei,
            "Toate facturile emise folosesc cota TVA corectă pentru perioadă.", an, luna,
            "linia cu cotă citibilă din facturile emise ale lunii" if verificate == 1
            else "cele %s cu cotă citibilă din facturile emise ale lunii" % _cate(verificate, "linie", "linii"))]
        return {"an": an, "luna": luna, "stare": "verde", "constatari": constatari,
                "limita": limita, "modul": MODUL, "reguli": REGULI}

    ids = sorted(gresite)
    n = len(ids)
    ex = gresite[ids[0]]
    mesaj = (f"{_cate(n, 'factură emisă', 'facturi emise')} cu cotă TVA greșită pentru "
             f"perioadă (ex. {ex['cota_gasita']}% în loc de {ex['cota_corecta']}%).")
    constatare = _neconform_liber(
        "d300", "Cotă TVA facturi emise", temei, mesaj,
        unde="facturile emise %s" % ", ".join(str(i) for i in ids[:6]),
        regula="cota_tva_neconforma_perioadei",
        remediu={"fel": "sugerat",
                 "cauza": (f"{_cate(n, 'factură emisă are', 'facturi emise au')} cotă TVA neconformă perioadei "
                           f"(cotă veche folosită după schimbarea cotei standard)."),
                 "actiune": ("Verifică și corectează cota (stornare + reemitere sau factură de "
                             "corecție). Cota o confirmă omul, nu se ajustează automat."),
                 "facturi": ids})
    return {"an": an, "luna": luna, "stare": "rosu", "constatari": [constatare],
            "limita": limita, "modul": MODUL, "reguli": REGULI}


# ============================================================
#  RECONCILIERE SURSA <-> DECLARATIE, VIZIBILA IN CONTROL FISCAL (Tura 4, 10.08.2026)
#
#  CE E: ACEEASI reconciliere care ruleaza ca POARTA la generare (dXXX.genereaza cheama
#  dXXX_reconciliere.verifica_reconciliere, care RIDICA pe divergenta) - expusa AICI ca verdict
#  cu trei stari, ca sa se VADA in Control fiscal. NU un mecanism duplicat: refolosim FORMA care
#  NU ridica (dXXX_reconciliere.reconciliaza), identica cu ce cheama poarta; recalculul independent
#  din sursa NU se reimplementeaza - traieste o singura data, in dXXX_reconciliere.
#
#  res se produce prin functiile GENERATORULUI, read-only, pe calea GATE-FREE (pull + calcul_*,
#  ori d390.calculeaza / d112._d112_genereaza / d406.construieste) - exact ce face genereaza INAINTE
#  de poarta. NU chemam genereaza insasi, fiindca poarta ei ar RIDICA pe divergenta INAINTE sa
#  intoarca res, iar noi vrem raportul STRUCTURAT (care numeste AMBELE valori), nu o exceptie-string
#  colapsata (regula verificator VERDICT_COLAPSAT).
#
#  ANTI-"D300 mort" (lectia core/test_control_incrucisat_wiring.py): un apel rupt prin deriva de
#  semnatura / bug de cod NU trebuie inghitit tacit intr-un gri (acolo a murit tacit cross-check-ul
#  TVA: except Exception -> gri, verdict permanent gri). Distingem MECANIC, in doi pasi separati:
#    1. res nu se poate PRODUCE fiindca lipsesc date/profil -> generatorul ridica ValueError
#       ("nu se poate genera") -> GRI genuin ("nu pot verifica"), cu temei.
#    2. reconciliaza (recalculul) RIDICA ORICE -> contractul ei e sa NU ridice, deci e RUPTA
#       (deriva/bug) -> ROSU ZGOMOTOS "verificare intrerupta", NICIODATA gri.
#    Orice ALTA exceptie la producerea res (TypeError/AttributeError = deriva) -> tot ROSU rupt.
#  Divergenta reala (recalcul != generator) -> ROSU care NUMESTE AMBELE VALORI.
# ============================================================

class _SkipSubiect(Exception):
    """Semnal INTERN: declaratia nu are subiect in perioada (D100 pe zero, D205 fara dividende,
    D301 fara operatiuni) -> nimic de reconciliat, se SARE tacut (nu verde fara subiect, nu gri)."""


# ---- producere res GATE-FREE + thunk de reconciliere (aceeasi reconciliaza ca poarta) ------------
def _thunk_d300(conn, schema, an, luna):
    from core import d300 as _g, d300_reconciliere as _r
    from core.common import Perioada
    per = Perioada(an, luna=luna)
    prof, facturi = _g.pull(conn, schema, per)
    res = _g.calcul_d300(prof, per, facturi, None)
    return lambda: _r.reconciliaza(conn, per, res, None)


def _thunk_d394(conn, schema, an, luna):
    from core import d394 as _g, d394_reconciliere as _r
    from core.common import Perioada
    per = Perioada(an, luna=luna)
    prof, date = _g.pull(conn, schema, per)
    res = _g.calcul_d394(prof, per, date, None)
    return lambda: _r.reconciliaza(conn, per, res, None)


def _thunk_d301(conn, schema, an, luna):
    from core import d301 as _g, d301_reconciliere as _r
    from core.common import Perioada
    per = Perioada(an, luna=luna)
    prof, ops = _g.pull(conn, schema, per)
    res = _g.calcul_d301(prof, per, ops)
    return lambda: _r.reconciliaza(conn, per, res)


def _thunk_d390(conn, schema, an, luna):
    from core import d390 as _g, d390_reconciliere as _r
    res = _g.calculeaza(conn, schema, an, luna)   # calculeaza = gate-free (fara poarta zero, prin design)
    return lambda: _r.reconciliaza(conn, schema, an, luna, res)


def _thunk_d406(conn, schema, an, luna):
    from core import d406 as _g, d406_reconciliere as _r
    pulled = _g.pull(conn, schema, an, luna)
    prof, conturi, clienti, furnizori, note, fv, fc, plati = pulled[:8]
    res = _g.construieste(prof, an, luna, conturi, clienti, furnizori, note=note,
                          facturi_vanzare=fv, facturi_cumparare=fc, plati=plati)
    return lambda: _r.reconciliaza(conn, schema, an, luna, res)


def _thunk_d112(conn, schema, an, luna):
    from core import d112 as _g, d112_reconciliere as _r
    prof, salariati = _g.pull(conn, schema, Perioada(an=an, luna=luna))
    _g.calcul_d112(prof, salariati, an, luna)   # scrie contributiile EMISE inapoi in salariati (fara XML)
    return lambda: _r.reconciliaza(conn, schema, an, luna, salariati)


def _thunk_d100(conn, schema, an, luna):
    from core import d100 as _g, d100_reconciliere as _r
    from core.common import Perioada
    per = Perioada(an, trim=(luna - 1) // 3 + 1)
    a2, l2 = per.an, per.trim * 3
    # derivarea obligatiei NU se re-implementeaza aici - o CHEAMA pe cea din generator (`d100.obligatii_perioada`, sursa unica: micro pe
    # venituri, profit pe rezultatul fiscal cumulat [376–378]) -> thunk-ul nu poate drifta de generator.
    prof, venituri, cheltuieli = _g.pull(conn, schema, per)
    if (prof.get("regim_fiscal") or "").lower() == "micro" and _g.lipsa_venituri_micro(conn, schema, per):
        return lambda: {"acoperit": False, "divergente": [], "neacoperit": _af.necunoastere_pe_luna(
            "d100", "Lipsesc veniturile documentate din evidența veche pentru confruntarea trimestrului.", a2, l2)}
    if (prof.get("regim_fiscal") or "").lower() == "profit" and per.trim == 4:
        raise _SkipSubiect("D100 pe impozitul pe profit nu se depune pe T4 (se definitivează în D101, CF art.41 alin.(1)).")
    obligatii, detaliu = _g.obligatii_perioada(conn, schema, per, prof, venituri, cheltuieli)
    if not obligatii:
        raise _SkipSubiect("D100 fără obligație (venituri cont 70x = 0) - nimic de reconciliat.")
    res = _g.calcul_d100(prof, a2, l2, obligatii)
    if detaliu.get("profit"):
        res.profit = detaliu["profit"]
    return lambda: _r.reconciliaza(conn, per, res, None)


def _thunk_d101(conn, schema, an, luna):
    from core import d101 as _g, d101_reconciliere as _r
    from core.common import Perioada
    per = Perioada(an)
    prof, r = _g.pull(conn, schema, per)
    intrari = {"P1": r.get("ven_expl", 0), "P2": r.get("chelt_expl", 0),
               "P4": r.get("ven_fin", 0), "P5": r.get("chelt_fin", 0)}
    res = _g.calcul_d101(prof, per.an, intrari,
                         rezerva={"capital": r.get("capital", 0),
                                  "rezerva_existenta": r.get("rezerva_existenta", 0),
                                  "chelt_impozit": r.get("chelt_impozit", 0)})
    return lambda: _r.reconciliaza(conn, schema, per, res, None)


def _thunk_d205(conn, schema, an, luna):
    from core import d205 as _g, d205_reconciliere as _r
    from core.common import Perioada
    per = Perioada(an)
    # [A6, 18.09.2026] pull intoarce si impozit_ponderat (cota dupa DATA DISTRIBUIRII, art.VII Legea
    # 141/2025). Replica derivarea din d205.genereaza: impozitul per asociat = ponderat x cota, NU
    # single-rate 31.12 (altfel thunk-ul ar diverge FALS de reconcilierea FIFO pe un dividend distribuit
    # in anul anterior si platit acum).
    # [lot 19 pct.4e] derivarea beneficiarilor din SURSA UNICĂ a generatorului (`d205.pull_beneficiari`), nu o replică:
    # replica de aici împărțea după cotele actuale și ar fi divergit FALS de generator pe orice firmă cu o cesiune.
    prof, beneficiari = _g.pull_beneficiari(conn, schema, per)
    if not beneficiari:
        raise _SkipSubiect("D205 fără dividende distribuite sau plătite (conturile 457 / 456) - nimic de reconciliat.")
    res = _g.calcul_d205(prof, per.an, beneficiari)
    return lambda: _r.reconciliaza(conn, schema, per, res, None)


# ---- descriere STRUCTURATA a divergentei (numeste AMBELE valori, prin _lei) ----------------------
def _descrie_div(d):
    """Un rand de divergenta de reconciliere -> propozitie care NUMESTE ambele valori (declarat vs
    recalcul din sursa). Acopera formele tuturor celor 9 reconciliatoare (rand/camp/cont/beneficiar...)."""
    ce = (d.get("eticheta") or d.get("camp") or d.get("rand") or d.get("sectiune"))
    # [484] pe ecran se numește rândul din formular și salariatul, nu atributul XML / câmpul intern
    if d.get("salariat") is not None and d.get("camp"):
        ce = "salariatul %s, %s" % (d.get("cine") or d.get("salariat"), str(d["camp"]).upper())
    elif d.get("rand") and d.get("eticheta") and _rand_formular(d["rand"]) != str(d["rand"]):
        ce = "%s (%s)" % (_rand_formular(d["rand"]), d["eticheta"])
    elif d.get("cota") is not None and d.get("eticheta"):
        ce = "cota %s%%, %s" % (d["cota"], d["eticheta"])
    if not ce and d.get("cont"):
        ce = "cont %s %s" % (d.get("cont"), d.get("latura"))
    if not ce and d.get("salariat") is not None:
        ce = "salariat %s" % d.get("salariat")
    if not ce and d.get("beneficiar"):
        ce = "beneficiar %s" % d.get("beneficiar")
    ce = ce or "valoare"   # [484] textele de aici ajung pe ecran (Control fiscal -> „Declarație vs contabilitate”): cu diacritice
    gen = d.get("generator")
    if gen is None:
        gen = d.get("saft")
    c2 = d.get("cale2")
    if c2 is None:
        c2 = d.get("cale2_imp")
    if gen is not None and c2 is not None:
        # [123, aceeași clasă] reconcilierea compară declarația GENERATĂ acum cu recalculul — nu o declarație depusă: nu se spune „declarat”
        return "%s: declarația generată are %s, recalculul din documente %s (diferența %s)." % (
            ce, _lei(gen), _lei(c2), _lei(_d(gen) - _d(c2)))
    if d.get("cale2_baza") is not None:
        return "%s: lipsește din declarația generată; recalculul din documente: baza %s, impozit %s." % (
            ce, _lei(d.get("cale2_baza")), _lei(d.get("cale2_imp") or 0))
    return "%s: declarația generată și recalculul din documente nu se potrivesc." % ce


# ---- constructori de constatare (anatomia control_incrucisat: stare + eticheta + mesaj + temei) --
# [P8, 21.08.2026] O CONSTATARE E O AFIRMATIE, imbracata pentru ecran. Pana azi era proza intr-un
# dictionar: `mesaj` purta tot - ce s-a constatat, pe ce perioada, pe ce se sprijina - iar cine randa
# trebuia sa ghiceasca. Acum textul vine din afirmatie (`motiv`), iar felul e DECLARAT, nu dedus.
#
# `mesaj` ramane, cu ACEEASI valoare ca `motiv`, fiindca randorul il citeste. NU sunt doua texte:
# `_imbraca` il deriva, si `test_control_incrucisat` asertaza ca nu pot diverge. Ziua in care randorul
# citeste `motiv` e ziua in care `mesaj` dispare - dar aia atinge ecranul, deci e alta decizie.
def _imbraca(eticheta, temei, stare, remediu, a, cheie=None):
    """Afirmatia -> constatarea pe care o asteapta ecranul. Textul are o singura sursa.

    Campurile se pun UNUL CATE UNUL, nu printr-un al doilea dictionar-literal: un `{... "mesaj": ...}`
    aici ar fi numarat de `core/scan_afirmatii` drept inca o afirmatie netipata, iar constructorul
    afirmatiilor ar aparea pe vecie in clichet ca datorie. Nu e cosmetica - e adevarat ca nu exista
    doua dictionare, ci unul singur, imbogatit."""
    c = dict(a)
    c["stare"] = stare
    c["eticheta"] = eticheta
    c["mesaj"] = a["motiv"]
    c["temei"] = temei
    c["remediu"] = remediu
    if cheie is not None:
        c["declaratie"] = cheie
    return c


def _c_verde(cheie, eticheta, temei, an=None, luna=None):
    """FAPT: recalculul independent din sursa confirma valorile declarate.

    `temei_completitudine` numeste PE CE se sprijina afirmatia - aici, faptul ca recalculul a pornit
    din sursa, nu din declaratie. Fara el, „se reconciliaza" ar fi o absenta bine imbracata."""
    return _imbraca(eticheta, temei, "verde", None, cheie=cheie, a=_af.afirmatie(
        "fapt", cheie,
        "Recalculul din documentele perioadei confirmă cifrele declarației generate.",
        an=an, luna=luna,
        temei_completitudine="recalculul independent al declarației %s din datele sursă" % cheie.upper()))


def _c_rosu(cheie, eticheta, temei, mesaj, an=None, luna=None):
    """CONTRADICTIE: declaratia si recalculul independent spun lucruri incompatibile.

    NU e „declaratia e gresita" - gardul nu alege singur cine are dreptate, si `sursele` le numeste pe
    amandoua tocmai ca sa se poata arbitra."""
    return _imbraca(eticheta, temei, "rosu", cheie=cheie,
                    remediu={"fel": "investigatie",
                     "cauza": "Recalculul din documentele perioadei nu confirmă cifra din declarația generată.",
                     "actiune": ("Verifică documentele și notele perioadei pe rândul numit — aplicația nu alege singură care "
                                 "cifră e corectă. Aceeași verificare oprește generarea declarației până se lămurește."),
                     "facturi": []},
                    a=_af.afirmatie("contradictie", cheie, mesaj,
                                    sursele="valoarea din %s, generată de aplicație; recalculul din documentele perioadei"
                                            % eticheta))


def _c_gri(cheie, eticheta, temei, motiv, an=None, luna=None):
    """NECUNOASTERE: nu pot reconcilia, si spun pe ce perioada nu pot.

    Domeniul e LUNA evaluata, nu „toate perioadele": o necunoastere fara capete se citeste peste sase
    luni ca fapt permanent."""
    dom = ("%04d-%02d" % (an, luna)) if (an and luna) else (str(an) if an else None)
    return _imbraca(eticheta, temei, "gri", cheie=cheie,
                    remediu={"fel": "investigatie", "cauza": "Date sau profil fiscal incomplet.",
                             "actiune": "Completează datele firmei și reîncearcă.", "facturi": []},
                    a=_af.afirmatie("necunoastere", cheie,
                                    "Nu se poate verifica %s: %s" % (eticheta, motiv),
                                    domeniu_de=dom, domeniu_pana=dom))


#: [17.5-F154, AC325] ecranul fișei partenerului numit de un refuz de generare -> rolul lui în eticheta butonului
_FISA_PARTENERULUI = {"clienti": "clientului", "furnizori": "furnizorului"}


def _cu_destinatia_refuzului(c, e):
    """[17.5-F154, AC325] Refuzul generatorului care știe unde se repară (`erori.RefuzGenerare`: `ecran` + `camp_ecran`, ex. D394 fără
    județul unui partener fără cod -> fișa lui în Clienți / Furnizori, câmpul județ) își păstrează destinația în remediul constatării, în
    locul remediului generic „Completează datele firmei”. Fără destinație, sau cu Date firmă (profilul propriu), remediul rămâne cel existent."""
    rol = _FISA_PARTENERULUI.get(getattr(e, "ecran", None))
    if not rol:
        return c
    c["remediu"] = {"fel": "investigatie", "cauza": "Lipsește o dată din fișa partenerului numit în refuz.",
                    "actiune": "Deschide fișa %s, completează câmpul cerut și verifică din nou." % rol, "facturi": [],
                    "ecran": e.ecran, "camp_ecran": getattr(e, "camp_ecran", None), "eticheta_ecran": "Deschide fișa %s" % rol}
    return c


def _c_rupt(cheie, eticheta, e, an=None, luna=None):
    """ANTI-"D300 mort": verificarea s-a RUPT (bug/deriva de semnatura), NU e "nu pot verifica" (gri).
    Se semnaleaza ROSU ZGOMOTOS, ca sa nu redevina un verdict permanent gri, ascuns.

    [P8] Felul e `verificare_rupta`, nu `necunoastere` - pe ecran arata la fel, in date NU mai arata:
    cine numara „cate nu pot fi verificate" nu mai inghite si rupturile."""
    # [484] eticheta și textele ajung pe ecran: limba contabilului, fără nume de funcții și fișiere (eroarea brută stă în `eroare`)
    return _imbraca(
        eticheta + " — verificare întreruptă",
        ("Verificarea s-a oprit cu o eroare a aplicației, nu din cauza datelor firmei. Se arată, nu se ascunde ca "
         "„nu se poate verifica”: altfel ar rămâne așa pentru totdeauna."),
        "rosu",
        cheie=cheie,
        remediu={"fel": "investigatie", "cauza": "Eroare a aplicației la verificare.",
                 "actiune": "Semnalează eroarea (Raportează); verificarea celorlalte declarații a continuat.",
                 "facturi": []},
        a=_af.afirmatie("verificare_rupta", cheie,
                      ("Verificarea %s s-a oprit cu o eroare a aplicației (%s) — nu e o lipsă de date."
                       % (eticheta, e)),
                      eroare="%s: %s" % (type(e).__name__, e)))


def _interpreteaza(cheie, eticheta, temei, rap, an=None, luna=None):
    """Raportul (non-raising) al reconciliatorului -> constatare cu trei stari. Rosu numeste AMBELE valori."""
    div = list(rap.get("divergente") or [])
    susp = list(rap.get("suspecte") or [])     # D112: date corupte pe angajat emis (loud, nu tacut)
    dez = rap.get("dezechilibru")              # D406: dubla partida dezechilibrata
    if div or susp or dez:
        parti = [_descrie_div(d) for d in div[:6]]
        for s in susp[:6]:
            parti.append("salariat %s: %s (date de verificat, nu un caz fiscal)." % (s.get("cine") or s.get("salariat"), s.get("motiv")))
        if dez:
            parti.append("dubla înregistrare dezechilibrată în declarație: debit %s, credit %s (diferența %s)."
                         % (_lei(dez["debit"]), _lei(dez["credit"]), _lei(dez["diferenta"])))
        return _c_rosu(cheie, eticheta, temei, eticheta + ": " + " ".join(parti), an, luna)
    if rap.get("acoperit") is False and rap.get("neacoperit"):
        # Reconcilierea nu se APLICA (limita declarata). Afirmatia vine GATA de la reconciliator, cu
        # domeniul ei - nu se reconstruieste aici, ca sa nu existe doua surse ale perioadei.
        return _imbraca(eticheta, temei, "gri", cheie=cheie,
                        remediu={"fel": "investigatie",
                                 "cauza": "Date sau profil fiscal incomplet.",
                                 "actiune": "Completează datele firmei și reîncearcă.",
                                 "facturi": []},
                        a=rap["neacoperit"])
    return _c_verde(cheie, eticheta, temei, an, luna)

# [P8] Constatari produse in AFARA caii de reconciliere (verificarile incrucisate). Aceleasi feluri,
# alta imbracaminte: unele locuri n-au `declaratie`, altele n-au remediu. Nu un al doilea nomenclator.
def _gri_liber(tip, eticheta, temei, mesaj, an=None, luna=None, remediu=None):
    """NECUNOASTERE: nu pot verifica, si spun PE CE PERIOADA nu pot. O necunoastere fara capete se
    citeste peste sase luni ca fapt permanent."""
    dom = ("%04d-%02d" % (an, luna)) if (an and luna) else (str(an) if an else None)
    return _imbraca(eticheta, temei, "gri", remediu,
                    _af.afirmatie("necunoastere", tip, mesaj, domeniu_de=dom, domeniu_pana=dom))


def _absenta_libera(tip, eticheta, temei, mesaj, surse):
    """ABSENTA_OBSERVATIE: n-am inregistrari intr-o sursa NUMITA. Deosebita de necunoastere fiindca
    aici stim unde ne-am uitat - iar „nicio depunere D300 persistata" nu inseamna „nu stiu"."""
    return _imbraca(eticheta, temei, "gri", None,
                    _af.afirmatie("absenta_observatie", tip, mesaj, surse_consultate=surse))


def _fapt_liber(tip, eticheta, temei, mesaj, an, luna, temei_completitudine, remediu=None,
                stare="verde"):
    """FAPT pe o perioada anume. `temei_completitudine` spune pe ce se sprijina - fara el, un fapt
    negativ e o absenta bine imbracata.

    `stare` e parametru, nu ceva de pus dupa. Prima forma o suprascria la apel
    (`c["stare"] = "gri"`) si verificatorul a prins-o (VERDICT_COLAPSAT, stare-literal): un verdict
    carpit dupa constructie e un verdict cu doua surse. Un fapt poate fi VERDE (confirma) sau GRI
    (informativ, fara contrapartida declarata) - amandoua sunt fapte."""
    return _imbraca(eticheta, temei, stare, remediu,
                    _af.afirmatie("fapt", tip, mesaj, an=an, luna=luna,
                                  temei_completitudine=temei_completitudine))


def _neconform_liber(tip, eticheta, temei, mesaj, unde, regula, remediu=None):
    """NECONFORMITATE: valori care nu satisfac o regula. `unde` le NUMESTE (id-uri), `regula` spune
    de ce nu tin - altfel e un repros fara adresa."""
    return _imbraca(eticheta, temei, "rosu", remediu,
                    _af.afirmatie("neconformitate", tip, mesaj, unde=unde, regula=regula))


def _ruleaza_una(conn, schema, cheie, eticheta, thunk_builder, an, luna):
    """Ruleaza O reconciliere cu clasificarea anti-"D300 mort" (vezi capul sectiunii). Nu ridica."""
    temei = ("%s recalculată independent din documentele și notele perioadei, față de declarația generată de aplicație; aceeași "
             "verificare oprește generarea declarației când cifrele nu se potrivesc." % eticheta)
    # PASUL 1 - producerea res (functiile generatorului, read-only). ValueError = "nu se poate genera"
    # (date/profil) -> gri genuin; orice altceva = deriva/bug -> ROSU rupt (nu gri).
    try:
        thunk = thunk_builder(conn, schema, an, luna)
    except _SkipSubiect:
        return None
    except ValueError as e:
        # [lotul 12] textul pentru contabil, fără codul PERIOADA_BLOCATA („Nu se poate verifica D112 (salarii): PERIOADA_BLOCATA: …”)
        return _cu_destinatia_refuzului(_c_gri(cheie, eticheta, temei, _fara_eticheta(e), an, luna), e)
    except Exception as e:
        return _c_rupt(cheie, eticheta, e, an, luna)
    # PASUL 2 - recalculul independent (reconciliaza). Contractul ei e sa NU ridice: ORICE exceptie aici
    # e o RUPTURA (deriva de semnatura = exact bug-ul D300 mort) -> ROSU, NICIODATA gri.
    try:
        rap = thunk()
    except Exception as e:
        return _c_rupt(cheie, eticheta, e, an, luna)
    return _interpreteaza(cheie, eticheta, temei, rap, an, luna)


def _vector_firma(conn, schema):
    """Vectorul fiscal (regim/platitor/decont/IC/partida) + are_salariati - o singura citire, calificata
    pe schema. FARA default fiscal inline (fiecare camp e citit ca FAPT; partida din regim_contabil)."""
    from core.migrare_api import regim_contabil
    vector = {}
    with conn.cursor() as cur:
        row = _repo.select_8(cur, schema)
        if row:
            vector = {"regim_fiscal": row[0], "platitor_tva": row[1], "tip_decont": row[2],
                      "operatiuni_ic": row[3], "tip_firma": row[4],
                      "partida_simpla": regim_contabil(row[4]) == "simpla"}
        _repo.select_9(cur, schema)
        are_sal = False
        if cur.fetchone()[0]:
            are_sal = _repo.select_10(cur, schema)[0] > 0
    return vector, are_sal


def _d301_are_ops(conn, schema, an, luna):
    """D301 se reconciliaza doar daca luna are operatiuni IC inregistrate (altfel n-are subiect)."""
    try:
        return luna in d301_luni_operatiuni(conn, schema, an)
    except Exception:
        return False


def reconciliaza_declaratii(conn, schema, an, luna):
    """SUPRAFATA UNIFICATA: reconciliere SURSA <-> DECLARATIE pentru toate declaratiile APLICABILE firmei,
    cu trei stari (verde/rosu/gri), refolosind ACEEASI reconciliere ca poarta de generare (vezi capul
    sectiunii). Nu ridica. Perioadele: lunare/TVA pe (an, luna); D100 pe trimestrul lunii; D101/D205 pe
    anul `an`. Intoarce {an, luna, stare, constatari:[...structurate...], limita, modul, reguli}.

    [21.08.2026] `explicatie` SCOASA din container: camp mort. Nu-l citea nimeni - nici
    control_verdict.js (randeaza `limita`), nici firme.js (il declara IGNORAT), nici vreun modul
    Python; nu iesea prin /api/v1 (firme/facturi/kpi/balanta), nu se persista, nu ajungea in PDF.
    Sapte din douasprezece erau sirul gol; cinci calculau o fraza pe care n-o vedea nimeni.
    Daca vreodata containerul chiar are ce explica, se construieste atunci - cu un consumator real."""
    vector, are_sal = _vector_firma(conn, schema)
    platitor = vector.get("platitor_tva")
    regim = (vector.get("regim_fiscal") or "").strip().lower()
    partida_simpla = vector.get("partida_simpla")
    operatiuni_ic = vector.get("operatiuni_ic")

    plan = []   # (cheie, eticheta, thunk_builder) - DOAR declaratiile aplicabile pe vector/fapt
    if platitor is True:
        plan.append(("d300", "D300 (decont TVA)", _thunk_d300))
        plan.append(("d394", "D394 (declarația informativă)", _thunk_d394))
        if operatiuni_ic is True:
            plan.append(("d390", "D390 (declarația recapitulativă)", _thunk_d390))
    if platitor is False and _d301_are_ops(conn, schema, an, luna):
        plan.append(("d301", "D301 (TVA neînregistrați)", _thunk_d301))
    if are_sal:
        plan.append(("d112", "D112 (salarii)", _thunk_d112))
    if not partida_simpla:
        plan.append(("d406", "D406 (SAF-T)", _thunk_d406))
        if regim in ("micro", "profit"):
            plan.append(("d100", "D100 (impozit micro/profit)", _thunk_d100))
        if regim == "profit":
            plan.append(("d101", "D101 (impozit pe profit)", _thunk_d101))
        plan.append(("d205", "D205 (impozitul pe dividende)", _thunk_d205))

    constatari = []
    for cheie, eticheta, tb in plan:
        c = _ruleaza_una(conn, schema, cheie, eticheta, tb, an, luna)
        if c is not None:
            constatari.append(c)

    if any(c["stare"] == "rosu" for c in constatari):
        stare = "rosu"
    elif any(c["stare"] == "gri" for c in constatari):
        stare = "gri"
    else:
        stare = "verde"

    return {"an": an, "luna": luna, "stare": stare, "constatari": constatari,
            # [484] limita se vede pe ecran, sub declarații: limba contabilului, fără nume de module
            "limita": ("Fiecare declarație datorată de firmă e recalculată independent din documentele și notele perioadei "
                       "și comparată cu declarația pe care o generează aplicația — aceeași verificare care oprește generarea. Nu apar "
                       "declarațiile fără obiect în perioadă (fără venituri, fără dividende, fără operațiuni). "
                       "Perioade: TVA, salarii și SAF-T pe lună; D100 pe trimestru; D101 și D205 pe an. "
                       "Nu compar cu ce s-a depus efectiv la ANAF."),
            "modul": MODUL, "reguli": REGULI}


# ============================================================
#  AXA ORIZONTALĂ, PERECHILE ANUALE ALE D101 (02.09.2026, la comanda lui Costin)
#
#  DE CE EXISTĂ, spus de el: *„perechea de azi nu o face, și tu ai scris de ce"*. D390 și D300 se
#  derivă amândouă din aceleași facturi IC — deci verdele lor înseamnă „cele două motoare sunt de
#  acord", nu „declarația se potrivește cu realitatea". Perechile de mai jos confruntă surse care
#  NU se derivă una din alta.
#
#  FIECARE IDENTITATE E VERIFICATĂ LA SURSĂ, ÎN CORPUS, ÎNAINTE DE A FI SCRISĂ AICI.
# ============================================================

#: Codurile de obligație din D100 care sunt impozit pe profit / plăți anticipate în contul lui.
#: `d100.COD_BUGETAR` emite azi doar `103`; `102`/`105` sunt tratate ca aceeași familie de
#: `d100._scadenta` (v. `if cod in ("102", "103", "105")`), deci intră aici ca să nu se rateze
#: tăcut o depunere veche sau una făcută în afara aplicației. **`121` (impozit micro) NU intră** —
#: e altă taxă, iar amestecul ei ar produce divergență falsă pe firmele cu trecere micro->profit.
COD_OBLIG_PROFIT = frozenset(("102", "103", "105"))

#: Perioadele de raportare D100 pe care le are un an întreg, pentru obligațiile de impozit pe
#: profit. **Citite la sursă, nu presupuse:** `core/d100.py` (care citează `d100_struct_anaf.txt`)
#: spune că pentru codurile 102/103/105 luna 12 e „luna de sfârșit de an fiscal" cu scadență proprie
#: (25.12), iar **restul sunt trimestrele I/II/III** — adică lunile 3, 6 și 9.
#:
#: **La ce folosesc:** ca să pot spune dacă VĂD tot anul. Dacă lipsește un trimestru, nu știu dacă
#: n-a fost datorat sau dacă s-a depus pe altă cale — iar în cazul ăsta perechea **nu are voie să
#: acuze**. *Regula, dată de Costin: tăria descrie identitatea, nu calitatea datelor noastre; unde
#: nu poți stabili că vezi tot, spui gri.*
PERIODICITATE_D100_TRIMESTRE = (3, 6, 9)

#: Contul în care se înregistrează impozitul pe profit. **OMFP 1802/2014, verbatim:**
#: „691. Cheltuieli cu impozitul pe profit". NU se folosește rândul 35 al F20 — acolo
#: `core/bilant.py` pune `691 + 698`, iar 698 e, tot verbatim, „Cheltuieli cu impozitul pe venit
#: și cu alte impozite care nu apar în elementele de mai sus": **altă taxă**. Pe o firmă cu trecere
#: micro->profit în același an, sumarea celor două ar produce o divergență falsă. În plus, antetul
#: lui `core/bilant.py` își declară singur sursa formulelor de rând ca „VERSIUNE NECUNOSCUTĂ" —
#: deci numerotarea F20 n-ar fi un temei, ci o presupunere.
CONT_IMPOZIT_PROFIT = "691"

#: Luna sub care se tine in jurnal o declaratie ANUALA. Nu e o valoare fiscala, e o conventie de
#: STOCARE — aceeasi cu cea din `coada_api.perioada_din_payload` («anual -> 12»). Numele o declara
#: ca periodicitate, ca sa nu fie citita ca prag.
PERIODICITATE_JURNAL_ANUAL = 12

TIP_D101_VS_D100 = "D101_VS_D100_PLATI_ANTICIPATE"
TIP_D101_VS_691 = "D101_VS_CONT_691"


def _depuneri(conn, schema, tip, an):
    """[(an, luna, randuri)] — TOATE depunerile de tipul dat, pe anul dat, prin aplicație.

    Spre deosebire de `_d300_depus_randuri` (care ia o perioadă anume), aici se adună **anul
    întreg**: identitatea D101↔D100 e pe an, iar D100 se depune trimestrial."""
    with conn.cursor() as cur:
        row = _repo.select_public_9(cur, schema)
        if not row:
            return []
        return [(r[0], r[1], r[2]) for r in _repo.select_public_10(cur, tip, an, row)]


def _plati_anticipate_din_d100(depuneri):
    """PURĂ. Suma „Suma de plată" a obligațiilor de impozit pe profit din D100-urile depuse.

    Întoarce `(suma, nr_depuneri_cu_obligatie, nr_depuneri_fara_randuri)`. A treia cifră contează:
    o depunere fără rânduri persistate **nu e** o depunere cu zero — iar dacă le-aș aduna la fel,
    aș produce un total mai mic decât realitatea și l-aș numi divergență."""
    total = Decimal("0")
    cu = 0
    fara_randuri = 0
    for _an, _luna, randuri in depuneri:
        if not randuri:
            fara_randuri += 1
            continue
        obligatii = (randuri or {}).get("obligatii") or []
        gasit = False
        for o in obligatii:
            if str((o or {}).get("cod_oblig") or "") in COD_OBLIG_PROFIT:
                total += _d((o or {}).get("suma_plata") or 0)
                gasit = True
        if gasit:
            cu += 1
    return total, cu, fara_randuri


def orizontal_d101(conn, schema, an):
    """ÎNVELIȘ: o singură ieșire, și fiecare constatare își poartă tipul ei.

    **De ce NU `_stampileaza` ca la perechea D390.** Acolo toate constatările au ACELAȘI tip, deci
    un înveliș care pune un tip fix e corect. Aici sunt **două** tipuri; un înveliș cu tip fix ar
    pune tipul greșit pe jumătate dintre ele, **tăcut** — adică exact clasa pe care învelișul o
    apăra. Deci învelișul verifică, nu atribuie."""
    cs = _orizontal_d101(conn, schema, an)
    fara = [c for c in cs if not (isinstance(c, dict) and c.get("tip_constatare"))]
    if fara:
        raise AssertionError(
            "%d constatări ale perechilor D101 au ieșit fără `tip_constatare` — supervizorul le-ar "
            "sări tăcut, iar firma ar părea curată" % len(fara))
    return cs


def _d101_depus_recent(conn, schema):
    """Anul CELUI MAI RECENT D101 depus prin aplicație, sau None.

    **De ce nu se evaluează anul curent.** D101 se depune pentru anul ÎNCHEIAT, deci pe anul curent
    nu există niciodată — iar o pereche ancorată pe el ar fi GRI PERMANENT prin construcție. Aceeași
    capcană pe care perechea D390 a rezolvat-o cu `_d300_depus_recent`; se refolosește tiparul."""
    with conn.cursor() as cur:
        row = _repo.select_public_11(cur, schema)
        if not row:
            return None
        r = _repo.select_public_12(cur, row)
    return r[0] if (r and r[0]) else None


def _orizontal_d101(conn, schema, _an_curent):
    """CORPUL. Cele două perechi anuale ale D101, pe surse independente.

    `_an_curent` NU e anul evaluat — v. `_d101_depus_recent`. Se primește ca să nu se schimbe
    semnătura culegerii, și se ignoră deliberat; numele îl spune."""
    rez = []
    an = _d101_depus_recent(conn, schema)
    if an is None:
        for tip, et in ((TIP_D101_VS_D100, "D101 vs D100 depuse (plăți anticipate)"),
                        (TIP_D101_VS_691, "D101 vs contabilitate (cont 691)")):
            rez += _stampileaza([_absenta_libera(
                "d101", et,
                ("Confruntarea declarației cu o sursă independentă, pe an. Niciun D101 nu e depus prin "
                 "aplicație, pe niciun an: comparația devine posibilă după prima depunere. Absența unei "
                 "depuneri nu e o divergență, deci nu e semnalată cu roșu."),
                ("Niciun D101 depus prin aplicație — nu se poate confrunta nimic cu D100 (plățile anticipate)."
                 if tip == TIP_D101_VS_D100 else
                 "Niciun D101 depus prin aplicație — nu se poate confrunta nimic cu contul 691."),
                "declarațiile D101 depuse prin aplicație")], tip)
        return rez
    d101 = _depuneri(conn, schema, "d101", an)
    cu_randuri = [(a, l, r) for (a, l, r) in d101 if r]

    if not d101:
        for tip, et in ((TIP_D101_VS_D100, "D101 vs D100 depuse (plăți anticipate)"),
                        (TIP_D101_VS_691, "D101 vs contabilitate (cont 691)")):
            rez += _stampileaza([_absenta_libera(
                "d101", "%s — %d" % (et, an),
                ("Confruntarea declarației cu o sursă independentă, pe anul %d. Niciun D101 nu e depus prin "
                 "aplicație pe anul ăsta, deci nu există ce confrunta. Lipsa unei depuneri nu e o diferență — de "
                 "aceea nu e semnalată cu roșu." % an),
                ("Niciun D101 depus prin aplicație pe %d — nu se poate confrunta nimic cu D100 (plățile anticipate)."
                 if tip == TIP_D101_VS_D100 else
                 "Niciun D101 depus prin aplicație pe %d — nu se poate confrunta nimic cu contul 691.") % an,
                "declarațiile D101 depuse prin aplicație, pe anul %d" % an)], tip)
        return rez
    if not cu_randuri:
        for tip, et in ((TIP_D101_VS_D100, "D101 vs D100 depuse (plăți anticipate)"),
                        (TIP_D101_VS_691, "D101 vs contabilitate (cont 691)")):
            rez += _stampileaza([_absenta_libera(
                "d101", "%s — %d" % (et, an),
                "D101 depus fără rândurile salvate (o depunere de dinainte ca aplicația să le păstreze, sau un "
                "import). Lipsa datelor nu e o diferență — de aceea nu e semnalată cu roșu.",
                "D101 depus pe %d, dar fără rândurile salvate — nu se poate confrunta." % an,
                "rândurile salvate ale D101 depus pe %d" % an)], tip)
        return rez

    _a, _l, r101 = cu_randuri[-1]
    P = (r101 or {}).get("P") or {}
    d_grup = int((r101 or {}).get("d_grup") or 0)
    p48 = _d(P.get("P48") or 0)
    p50 = _d(P.get("P50") or 0)

    rez += _stampileaza(_pereche_p50(conn, schema, an, p50, d_grup), TIP_D101_VS_D100)
    rez += _stampileaza(_pereche_691(conn, schema, an, p48, d_grup), TIP_D101_VS_691)
    return rez


def _pereche_p50(conn, schema, an, p50, d_grup):
    """D101 rd.50 vs suma „Suma de plată" din D100-urile depuse pe an.

    **IDENTITATEA, VERBATIM (OPANAF 206/2025, instrucțiunile formularului 101):** *„Rândul 50 - se
    înscriu, pentru anul de raportare, după caz, sumele reprezentând impozit pe profit, impozit pe
    profit la nivelul impozitului minim pe cifra de afaceri sau plăți anticipate în contul
    impozitului pe profit, declarate trimestrial prin formularul 100, la rândul «Suma de plată»."*

    **SURSE INDEPENDENTE, și de-aia perechea are rost:** rândul 50 e o valoare pe care o pune
    contabilul în D101; suma din dreapta e ce s-a **declarat efectiv** trimestrial. Niciuna nu se
    derivă din cealaltă.

    **EXCEPȚIA DE GRUP, tot verbatim:** *„În cazul membrilor unui grup fiscal în domeniul
    impozitului pe profit, rândurile 41.2, 48, 50, 52 și 53 din formular nu se completează."* Deci
    pe `d_grup=1` perechea **tace** — nu e verde, nu e gri: nu se aplică."""
    from core.control_fiscal_api import perioada_canonica as _pc   # „T1/2025” (DS cap.4), nu „trim 1” / „trimestrul 1”
    eticheta = "D101 rd.50 vs D100 depuse — %d" % an
    temei = ("OPANAF 206/2025, instrucțiunile formularului 101, rândul 50: sumele declarate "
             "trimestrial prin formularul 100, la rândul «Suma de plată». Confruntă ce a scris "
             "contabilul în D101 cu ce s-a declarat efectiv în D100 — două surse independente.")
    if d_grup:
        return []                      # membru de grup: rândul nu se completează -> fără subiect
    dep = _depuneri(conn, schema, "d100", an)
    if not dep:
        if p50 == 0:
            return []                  # nimic declarat, nimic depus: tăcut, fără subiect
        return [_gri_liber(
            "d101", eticheta,
            temei + " Niciun D100 depus prin aplicație pe anul ăsta.",
            "D101 declară plăți anticipate de %s, dar niciun D100 nu e depus prin aplicație pe %d — "
            "nu se poate confrunta. Absența depunerii prin aplicație nu dovedește că n-a fost depusă."
            % (_lei(p50), an), an, 12)]
    suma, cu, fara = _plati_anticipate_din_d100(dep)
    vazute = {l for (_a, l, r) in dep if r}
    lipsa = [l for l in PERIODICITATE_D100_TRIMESTRE if l not in vazute]
    if lipsa and not fara:
        # LIPSA DE VIZIBILITATE, nu divergență. Un trimestru pe care aplicația nu l-a văzut poate
        # să nu fi fost datorat, sau să fi fost depus pe altă cale — nu pot deosebi. Deci nu acuz.
        return [_gri_liber(
            "d101", eticheta,
            temei + " Trimestre fără depunere D100 văzută de aplicație: %s."
            % ", ".join(_pc(an, l, "trim") for l in lipsa),
            "Nu se poate confrunta: aplicația nu vede depunerea D100 pe %s. Un trimestru pe care aplicația "
            "nu l-a văzut poate să nu fi fost datorat, sau să fi fost depus pe altă cale — iar "
            "diferența ar fi atunci a măsurătorii, nu a declarației."
            % ", ".join(_pc(an, l, "trim") for l in lipsa), an, 12)]
    if fara:
        return [_gri_liber(
            "d101", eticheta,
            temei + " Rândurile salvate lipsesc la %d din %s." % (fara, _cate(len(dep), "depunere D100", "depuneri D100")),
            "Nu se poate confrunta: rândurile salvate lipsesc la %d din %s pe %d, deci suma "
            "lor nu se poate citi. O depunere fără rânduri nu e o depunere cu zero."
            % (fara, _cate(len(dep), "depunere D100", "depuneri D100"), an), an, 12)]
    dif = p50 - suma
    baza = {"eticheta": eticheta, "declarat_d101": int(p50), "declarat_d100": int(suma),
            "diferenta": int(dif), "nr_d100": cu, "an": an,
            "luna": PERIODICITATE_JURNAL_ANUAL}
    if p50 == 0 and suma == 0:
        return []
    if abs(dif) <= TOLERANTA:
        return [dict(baza, stare="verde", temei=temei, remediu=None,
                     mesaj="%s: rândul 50 și suma «de plată» din %s coincid (%s)."
                           % (eticheta, _cate(cu, "D100 depus", "D100 depuse"), _lei(p50)))]
    return [dict(baza, stare="rosu", temei=temei,
                 mesaj="%s: D101 rândul 50 = %s, iar D100 depuse însumează %s (diferență %s)."
                       % (eticheta, _lei(p50), _lei(suma), _lei(dif)),
                 remediu={"fel": "sugerat",
                          "cauza": "Rândul 50 din D101 trebuie să fie suma «de plată» declarată "
                                   "trimestrial prin D100 pe anul %d; %s "
                                   "însumează %s." % (an, _cate(cu, "depunere D100", "depuneri D100"), _lei(suma)),
                          "actiune": "Verifică dacă rândul 50 a fost completat din alt an, dacă "
                                     "lipsește un trimestru, sau dacă o depunere s-a făcut în afara "
                                     "aplicației. Corecția o confirmă omul.",
                          "facturi": []})]


def _ciorna_pe_cont(conn, schema, an, cont):
    """Exista note NEVALIDATE care ating contul, in anul dat? `rulaje_interval` numara doar
    `status='validata'` — deci fara intrebarea asta, o nota in ciorna arata identic cu absenta ei."""
    with conn.cursor() as cur:
        return (_repo.select_inregistrari_linii_3(cur, schema, cont, an) or [0])[0] > 0


def _pereche_691(conn, schema, an, p48, d_grup):
    """D101 rd.48 vs rulajul debitor al contului 691 pe an.

    **IDENTITATEA:** rd.48 e, verbatim (OPANAF 206/2025), *„impozitul pe profit anual datorat"*
    (prin rd.48.1) sau impozitul la nivelul impozitului minim pe cifra de afaceri (rd.48.2).
    Contabil, acesta se înregistrează în contul **691** — OMFP 1802/2014, verbatim: *„691.
    Cheltuieli cu impozitul pe profit"*.

    **SURSE INDEPENDENTE:** stânga e calculul fiscal al declarației, dreapta e ce s-a înregistrat
    efectiv în contabilitate. Costin: *„Doar impozitul; baza diferă legitim prin cheltuieli
    nedeductibile"* — de-aia se compară impozitul, nu profitul.

    **NU se compară cu rândul 35 al F20**, care adună `691 + 698`; 698 e „Cheltuieli cu impozitul pe
    venit și cu alte impozite" — altă taxă. Vezi `CONT_IMPOZIT_PROFIT`.

    **Pe membrii de grup, rd.48 nu se completează** (verbatim, aceeași frază ca la rd.50), iar
    impozitul din decontările de grup merge în contul 694, nu 691 — deci perechea nu se aplică."""
    eticheta = "D101 rd.48 vs cont 691 — %d" % an
    temei = ("OPANAF 206/2025 rd.48 («impozitul pe profit anual datorat») față de contul 691 "
             "(«Cheltuieli cu impozitul pe profit», OMFP 1802/2014), rulaj debitor pe anul %d, "
             "numai note validate. Declarația față de evidență — surse independente. Nu se "
             "folosește rândul 35 al F20: acolo 691 e adunat cu 698 (impozit pe venit), iar "
             "numerotarea F20 stă pe o sursă declarată de modul ca versiune necunoscută." % an)
    if d_grup:
        return []
    rulaje = rulaje_interval(conn, schema, "%d-01-01" % an, "%d-01-01" % (an + 1),
                             [CONT_IMPOZIT_PROFIT])
    contabil = _d(rulaje.get(CONT_IMPOZIT_PROFIT, {}).get("debit") or 0)
    # [lotul 10, deficiența 425] plus rulajul debitor PRELUAT al lui 691 (01.01 .. data preluării, din balanța de deschidere): la o firmă
    # preluată în cursul anului, impozitul trimestrelor dinainte de preluare e în balanța importată, nu în note
    import datetime as _dt
    from core import rulaje_preluate as _rp
    with conn.cursor() as cur:
        prel = _rp.rulaje(cur, schema, _dt.date(an, 1, 1), _dt.date(an + 1, 1, 1), fara_inchidere_121=True)
    contabil += prel.get(CONT_IMPOZIT_PROFIT, (Decimal("0"), Decimal("0")))[0]   # același cont ca `rulaje_interval` (exact)
    dif = p48 - contabil
    # O nota de regularizare inca in CIORNA explica LEGITIM diferenta — iar o explicatie legitima
    # strica definitia unei constatari CERTE (criteriul lui Costin). Se inchide numind-o: cat timp
    # exista ciorna pe 691, perechea nu afirma o eroare, spune ca nu poate inca sa se pronunte.
    if abs(dif) > TOLERANTA and _ciorna_pe_cont(conn, schema, an, CONT_IMPOZIT_PROFIT):
        return [_gri_liber(
            "d101", eticheta,
            temei + " Există note nevalidate pe contul 691 în anul evaluat.",
            "Verificarea așteaptă: D101 declară %s, contul 691 are %s validat, dar există note în "
            "ciornă pe 691 în %d. Diferența se poate închide la validarea lor, deci nu e o eroare "
            "constatată." % (_lei(p48), _lei(contabil), an), an, 12)]
    baza = {"eticheta": eticheta, "declarat_d101": int(p48), "inregistrat_691": int(contabil),
            "diferenta": int(dif), "an": an, "luna": PERIODICITATE_JURNAL_ANUAL}
    if p48 == 0 and contabil == 0:
        return []
    if abs(dif) <= TOLERANTA:
        return [dict(baza, stare="verde", temei=temei, remediu=None,
                     mesaj="%s: impozitul declarat și cel înregistrat în 691 coincid (%s)."
                           % (eticheta, _lei(p48)))]
    return [dict(baza, stare="rosu", temei=temei,
                 mesaj="%s: D101 declară %s, iar contul 691 are rulaj debitor %s (diferență %s)."
                       % (eticheta, _lei(p48), _lei(contabil), _lei(dif)),
                 remediu={"fel": "sugerat",
                          "cauza": "Impozitul pe profit anual datorat (rd.48) diferă de cheltuiala "
                                   "înregistrată în contul 691 pe %d." % an,
                          "actiune": "Verifică nota de regularizare a impozitului la închiderea "
                                     "anului, și dacă impozitul micro (cont 698) n-a fost "
                                     "înregistrat din greșeală în 691. Corecția o confirmă omul.",
                          "facturi": []})]


# ============================================================
#  D300 ↔ D394 — VERIFICARE DE DERIVĂ ÎNTRE DOUĂ DEPUNERI (02.09.2026, la comanda lui Costin)
#
#  **MOTIVUL E ROȘUL, NU VERDELE** *(el, verbatim)*: „două declarații depuse care nu se potrivesc
#  între ele e expunere reală la ANAF, iar corelația e una dintre cele pe care ANAF le rulează".
#
#  **CE PRINDE:** intervalul dintre cele două depuneri — facturile se pot schimba între ele — plus
#  intervenția manuală în una din ele (D300 acceptă rânduri `manual`).
#
#  **CE NU PRINDE, și temeiul o spune, ca la D390:** o eroare pe care ambele motoare o fac la fel.
#  `core/d394.py` și `core/d300.py` citesc **amândouă `FROM facturi`**, cu **același** flag
#  `taxare_inversa`. Deci VERDELE e slab: înseamnă „cele două depuneri sunt de acord", nu „declarația
#  se potrivește cu realitatea".
# ============================================================

TIP_D300_VS_D394_TI = "D300_VS_D394_TAXARE_INVERSA"

#: Tipul de operațiune D394 pentru ACHIZIȚII cu taxare inversă (art. 331 CF). Nomenclator, din
#: `d394.tip_operatiune`: pe direcția „primită", `taxare_inversa` -> "C", altfel "A".
TIP_OP_D394_ACHIZITIE_TAXARE_INVERSA = "C"


def _baza_taxare_inversa_d394(randuri):
    """PURĂ. Σ bazei operațiunilor de tip „C" din `op1` — achizițiile cu taxare inversă.

    **Cheile lui `op1` sunt tupluri serializate ca JSON** (v. `coada_api._chei_serializabile`), deci
    se citesc înapoi cu `json.loads`, nu prin despicare pe separator: componenta a cincea e
    denumirea partenerului, iar orice separator ales ar putea apărea în ea.

    Întoarce `(baza, n_operatiuni, chei_necitibile)`. A treia cifră NU se ascunde: o cheie pe care
    n-o pot citi înseamnă că **nu văd tot**, iar atunci perechea nu are voie să afirme (regula lui
    Costin: tăria descrie identitatea, nu vederea noastră)."""
    import json as _json
    op1 = (randuri or {}).get("op1") or {}
    baza = Decimal("0")
    n = 0
    necitibile = 0
    for cheie, val in op1.items():
        try:
            comp = _json.loads(cheie)
            tip = comp[0]
        except Exception:
            necitibile += 1
            continue
        if tip != TIP_OP_D394_ACHIZITIE_TAXARE_INVERSA:
            continue
        try:
            baza += _d(val[1])
            n += 1
        except Exception:
            necitibile += 1
    return baza, n, necitibile


def _perioada_cu_ambele(conn, schema):
    """Cea mai recentă perioadă în care s-au depus prin aplicație AMÂNDOUĂ, cu rânduri persistate.

    **De ce nu luna curentă**: aceeași capcană ca la D390 și la D101 — declarațiile se depun în luna
    următoare, deci o pereche ancorată pe luna curentă e gri prin construcție."""
    with conn.cursor() as cur:
        row = _repo.select_public_13(cur, schema)
        if not row:
            return None
        r = _repo.select_public_14(cur, row)
    return (r[0], r[1], r[2], r[3]) if r else None


def orizontal_d300_vs_d394(conn, schema):
    """ÎNVELIȘ: o singură ieșire, ștampilată o dată — tiparul din `orizontal_d390_vs_d300`."""
    return _stampileaza(_orizontal_d300_vs_d394(conn, schema), TIP_D300_VS_D394_TI)


def _orizontal_d300_vs_d394(conn, schema):
    """CORPUL. D300 rd.12 (bază, taxare inversă primită) față de D394 lit. C, achizițiile de tip «C»."""
    per = _perioada_cu_ambele(conn, schema)
    if per is None:
        return [_absenta_libera(
            "d394", "D300 vs D394 (taxare inversă)",
            ("Verificarea dintre două declarații depuse, pe aceeași perioadă. Nu există nicio perioadă în care "
             "D300 și D394 să fie amândouă depuse prin aplicație, cu rândurile salvate, deci comparația devine "
             "posibilă după prima astfel de pereche. E o absență, nu o diferență — de aceea nu e semnalată cu roșu."),
            "Nu există o perioadă cu ambele declarații depuse prin aplicație — nu se poate compara.",
            "perechile D300 și D394 depuse prin aplicație, cu rândurile salvate")]

    an, luna, r300, r394 = per
    eticheta = "D300 rd.12 vs D394 taxare inversă — %02d/%d" % (luna, an)
    temei = (
        "Verificare de derivă între două declarații depuse pe aceeași perioadă. D394 lit. C pct. 17 "
        "(OPANAF 2194/2025): «valoarea totală a bazei impozabile aferentă achizițiilor … pentru care "
        "se aplică taxarea inversă … conform art. 331 din Codul fiscal», față de D300 rd.12 (bază "
        "colectată din taxare inversă primită). Atenție la ce înseamnă verdele aici: cele două "
        "declarații se derivă din aceleași facturi (D300 și D394 citesc amândouă facturile, cu "
        "același indicator de taxare inversă), deci coincidența înseamnă «cele două depuneri sunt de "
        "acord», nu «declarația se potrivește cu realitatea». Ce prinde comparația e intervalul "
        "dintre cele două depuneri — facturile se pot schimba între ele — și intervenția manuală în "
        "una dintre ele. Corelația e una dintre cele pe care ANAF le rulează.")

    baza394, n_op, necitibile = _baza_taxare_inversa_d394(r394)
    if necitibile:
        return [_gri_liber(
            "d394", eticheta,
            temei + " %s." % _cate(necitibile, "operațiune din D394 depus n-a putut fi citită",
                                   "operațiuni din D394 depus n-au putut fi citite"),
            "Nu se poate compara: %s care nu se pot citi, deci nu "
            "se vede toată latura. O comparație pe o parte din operațiuni ar numi divergență propria "
            "mea vedere incompletă." % _cate(necitibile, "operațiune din D394 depus are chei", "operațiuni din D394 depus au chei"),
            an, luna)]

    baza300 = _d(((r300 or {}).get("R") or {}).get("R12_1") or 0)
    if baza300 == 0 and baza394 == 0:
        return []                       # niciuna n-are taxare inversă: tăcut, fără subiect
    dif = baza300 - baza394
    baza = {"eticheta": eticheta, "declarat_d300": int(baza300), "declarat_d394": int(baza394),
            "diferenta": int(dif), "operatiuni_d394": n_op, "an": an, "luna": luna,
            # STRUCTURAL, nu doar in proza: cine randeaza poate spune ca verdele e slab fara sa
            # citeasca mesajul, iar o garda poate asertata pe fapt, nu pe formulare (METODA §23).
            "verde_slab": True}
    if abs(dif) <= TOLERANTA:
        return [dict(baza, stare="verde", temei=temei, remediu=None,
                     mesaj="%s: cele două declarații depuse coincid (%s). Coincidența spune că "
                           "depunerile sunt de acord între ele, nu că se potrivesc cu evidența."
                           % (eticheta, _lei(baza300)))]
    return [dict(baza, stare="rosu", temei=temei,
                 mesaj="%s: D300 depus declară %s, D394 depus declară %s (diferență %s)."
                       % (eticheta, _lei(baza300), _lei(baza394), _lei(dif)),
                 remediu={"fel": "sugerat",
                          "cauza": "Două declarații depuse la ANAF pentru %02d/%d nu se potrivesc "
                                   "între ele pe taxarea inversă. Cauzele obișnuite: facturile s-au "
                                   "schimbat între cele două depuneri, sau o valoare a fost "
                                   "introdusă manual într-una dintre ele." % (luna, an),
                          "actiune": "Compară cele două depuneri pe perioada asta și stabilește care "
                                     "reflectă evidența. Corecția se face prin rectificativă, și o "
                                     "confirmă omul.",
                          "facturi": []})]


# ============================================================
#  e-FACTURA ↔ D394 — SINGURA PERECHE PE SURSE CU ADEVĂRAT INDEPENDENTE (02.09.2026)
#
#  **De ce e altfel decât celelalte patru** *(Costin)*: „e singura pereche care confruntă surse
#  independente: ce a plecat la ANAF prin e-Factura față de ce s-a declarat în D394. **Verdele ei ar
#  însemna ceva**, spre deosebire de cele patru existente."
#
#  Stânga e **fapt de transmisie** — o recipisă de la ANAF (`efactura_trimiteri.stare='ok'`, mediu
#  `prod`). Dreapta e **ce a declarat generatorul** (`facturi_incluse`, expus de `d394` din R119).
#  Niciuna nu se derivă din cealaltă: una spune „a plecat", cealaltă „am declarat-o".
#
#  **NU SE REIMPLEMENTEAZĂ ELIGIBILITATEA** *(cerut explicit)*: cine decide ce intră în D394 rămâne
#  generatorul; aici se citește doar ce a spus el. *Două motoare care se despart în tăcere e chiar
#  clasa care produce cifra validă și falsă.*
# ============================================================

TIP_EFACTURA_VS_D394 = "EFACTURA_VS_D394"

#: Cate facturi se ENUMERA intr-o constatare. Nu e o valoare fiscala, e un plafon de citibilitate.
#: **Cifra `nedeclarate` ramane INTREAGA** — se plafoneaza doar lista, ca o constatare cu mii de
#: id-uri sa nu devina necitibila. *Un plafon tacut ar fi fost chiar o cifra valida si falsa: aici
#: numarul spune adevarul, iar lista spune ca e o lista.*
LIMITE_FACTURI_ENUMERATE = 50


def _facturi_transmise(conn, schema, data_de, data_pana):
    """Id-urile facturilor cu transmisie ACCEPTATĂ de ANAF, emise în fereastră.

    `stare='ok'` = recipisa ANAF a confirmat; `mediu='prod'` = trimitere reală, nu validare pe TEST.
    Amândouă contează: o trimitere pe „test" n-a plecat nicăieri."""
    with conn.cursor() as cur:
        if not _repo.select_11(cur, schema)[0]:
            return None                     # tabela nu există pe schema asta -> nu pot ști
        return {r[0] for r in _repo.select_efactura_trimiteri(cur, schema, data_de, data_pana)}


def _d394_depus_recent_cu_facturi(conn, schema):
    """(an, luna, randuri) pentru cel mai recent D394 depus care ȘI-A EXPUS facturile.

    Depunerile de dinainte de R119 n-au cheia `facturi_incluse` — și absența ei **nu** înseamnă
    „nicio factură", înseamnă „nu pot ști"."""
    with conn.cursor() as cur:
        row = _repo.select_public_15(cur, schema)
        if not row:
            return None
        r = _repo.select_public_16(cur, row)
    return (r[0], r[1], r[2]) if r else None


def orizontal_efactura_vs_d394(conn, schema):
    """ÎNVELIȘ: o singură ieșire, ștampilată o dată."""
    return _stampileaza(_orizontal_efactura_vs_d394(conn, schema), TIP_EFACTURA_VS_D394)


def _orizontal_efactura_vs_d394(conn, schema):
    rec = _d394_depus_recent_cu_facturi(conn, schema)
    if rec is None:
        return [_absenta_libera(
            "d394", "e-Factura vs D394",
            ("Confruntare între ce a plecat la ANAF prin e-Factura și ce s-a declarat în D394 — "
             "singura pereche pe surse independente. Niciun D394 nu e depus prin aplicație cu facturile "
             "incluse salvate, deci comparația devine posibilă de la prima astfel de depunere. E o absență, "
             "nu o diferență — de aceea nu e semnalată cu roșu."),
            "Niciun D394 depus care să-și expună facturile — nu se poate confrunta.",
            "declarațiile D394 depuse prin aplicație, cu facturile incluse expuse")]

    an, luna, randuri = rec
    eticheta = "e-Factura vs D394 — %02d/%d" % (luna, an)
    temei = (
        "Ce a plecat efectiv la ANAF prin e-Factura (recipisă acceptată, mediu prod) față de ce a "
        "declarat D394 că a inclus (lista facturilor incluse, păstrată la generare). Surse "
        "independente: una spune «a plecat», cealaltă «am declarat-o»; niciuna nu se derivă din "
        "cealaltă. Eligibilitatea nu se recalculează aici — cine decide ce intră în D394 rămâne "
        "generatorul. O factură transmisă și nedeclarată poate avea totuși o explicație legitimă "
        "(exclusă de generator cu avertisment: cotă nedeclarabilă, partener fără CUI valid, "
        "achiziție intracomunitară care merge în D390), de-aia e semnal, nu verdict.")

    manuale = int((randuri or {}).get("manuale_fara_factura") or 0)
    if manuale:
        return [_gri_liber(
            "d394", eticheta,
            temei + " Declarația conține %s fără factură în spate (manuale)." % _cate(manuale, "operațiune", "operațiuni"),
            "Nu se poate confrunta: D394 depus pe %02d/%d are %s, fără factură în "
            "spate. O factură transmisă ar putea fi acoperită de una dintre ele, iar eu n-aș avea "
            "cum să știu — deci un «transmisă și nedeclarată» ar fi al vederii mele."
            % (luna, an, _cate(manuale, "operațiune manuală", "operațiuni manuale")), an, luna)]

    with conn.cursor() as cur:
        row = _repo.select_firma_profil_3(cur, schema)
    _luni, data_de, data_pana, _fer = _fereastra_tva(row[0] if row else None, an, luna)
    transmise = _facturi_transmise(conn, schema, data_de, data_pana)
    if transmise is None:
        return [_gri_liber(
            "d394", eticheta,
            temei + " Evidența trimiterilor e-Factura nu există la această firmă.",
            "Nu se poate confrunta: firma n-are evidența trimiterilor e-Factura, deci nu se poate ști ce a "
            "plecat la ANAF.", an, luna)]

    declarate = set()
    for ids in ((randuri or {}).get("facturi_incluse") or {}).values():
        declarate.update(ids or [])
    lipsa = sorted(transmise - declarate)
    baza = {"eticheta": eticheta, "transmise": len(transmise), "declarate_din_facturi": len(declarate),
            "nedeclarate": len(lipsa),
            "facturi_nedeclarate": lipsa[:LIMITE_FACTURI_ENUMERATE],
            "an": an, "luna": luna}
    if not transmise:
        return []                           # nimic transmis in fereastra: tacut, fara subiect
    if not lipsa:
        return [dict(baza, stare="verde", temei=temei, remediu=None,
                     mesaj=("%s: factura transmisă la ANAF prin e-Factura apare și în D394 depus." % eticheta
                            if len(transmise) == 1 else
                            "%s: toate cele %s la ANAF prin e-Factura apar și în D394 depus."
                            % (eticheta, _cate(len(transmise), "factură transmisă", "facturi transmise"))))]
    return [dict(baza, stare="rosu", temei=temei,
                 mesaj="%s: în D394 depus lipsesc %d din %s la ANAF prin e-Factura." % (
                     eticheta, len(lipsa), _cate(len(transmise), "factură transmisă", "facturi transmise")),
                 remediu={"fel": "sugerat",
                          "cauza": "Facturi cu recipisă acceptată de la ANAF care nu se regăsesc "
                                   "printre cele incluse în D394 depus pe %02d/%d: %s."
                                   % (luna, an, ", ".join(str(i) for i in lipsa[:LIMITE_FACTURI_ENUMERATE])),
                          "actiune": "Verifică avertismentele declarației: generatorul spune când "
                                     "exclude o factură (cotă nedeclarabilă, CUI invalid, achiziție "
                                     "intracomunitară). Dacă nu e exclusă motivat, D394 se "
                                     "rectifică. Corecția o confirmă omul.",
                          "facturi": [str(i) for i in lipsa[:LIMITE_FACTURI_ENUMERATE]]})]


# ============================================================
#  R191 — AMORTIZAREA DECLARATĂ ↔ AMORTIZAREA ÎNREGISTRATĂ (16.09.2026)
#
#  **De unde vine.** `CONFORMITATE.md` R191: *„amortizarea se calculează de DOUĂ ori, din surse
#  diferite, și nimic nu confruntă cifrele"*. Secțiunea **Assets** a D406/SAF-T își calculează
#  singură amortizarea, din registrul `mijloace_fixe`; nota lunară (`6811 = 28xx`) e un calcul
#  independent, care ajunge în evidență. Pentru D300 și D394 repo-ul are „a doua cale"; pentru
#  Assets n-avea — iar `core/d406_reconciliere.py` își declară asta ca limită, verbatim:
#  *„NU acopera sub-sectiunile … Assets"*.
#
#  **CE CONFRUNTĂ, și de ce identitatea asta:** amortizarea CUMULATĂ declarată pe fiecare cont de
#  amortizare (Σ `AccumulatedDepreciation`) față de **soldul creditor** al aceluiași cont în
#  evidența validată. E identitatea cumulativă, nu cea a anului, dinadins: ea prinde și o lună de
#  amortizare niciodată înregistrată, și o ELIMINARE de la reevaluare mai mare decât ce s-a
#  înregistrat vreodată (**R192**) — pe care comparația cheltuielii anului n-ar vedea-o, fiindcă
#  eliminarea e un DEBIT, nu un credit al lui 6811.
#
#  **SURSE INDEPENDENTE, și e chiar rostul perechii:** stânga e **registrul de imobilizări** trecut
#  prin motorul care hrănește declarația; dreapta e **evidența contabilă**, citită cu
#  `rulaje_interval` — sursa unică de rulaje pe cont din repo, nu un SQL paralel. Niciuna nu se
#  derivă din cealaltă. *Spre deosebire de D390↔D300, verdele ăsteia afirmă ceva.*
#
#  **MĂSURAT ÎNAINTE DE A FI SCRISĂ** (16.09.2026, portofoliul viu, tranzacție anulată): din 20 de
#  scheme, **trei conturi diverg** — t003 `2808` 666,72 declarat / 0,00 înregistrat · t003 `2813`
#  927,96 / 0,00 · t013 `2813` 3.500,00 / 2.600,00. *Deci perechea nu se naște ca precauție: se
#  naște peste o divergență care există.*
# ============================================================

TIP_D406_ASSETS_VS_28X = "D406_ASSETS_VS_CONT_28X"

#: Limita constatarii, ca **dată**, nu ca proză de căutat: fiecare constatare roșie o poartă pe
#: `limita`, iar o probă o cere prin EGALITATE cu constanta asta. *O aserțiune pe sub-șir ar păzi
#: formularea; una pe constantă păzește faptul că limita chiar călătorește cu constatarea.*
#: [R115, Costin 17.09.2026] Tăria e CERTA — dar constatarea trebuie să spună, de la prima frază,
#: că numește CONTUL, nu activul. Altfel cine o citește ar căuta un activ pe care nu-l poate numi.
LIMITA_D406_ASSETS = ("Constatarea numește CONTUL, nu activul: amortizarea se ține pe cont (nota "
                      "lunară scrie `6811 = 28xx`, fără mijlocul fix), deci divergența e sigură, "
                      "dar originea ei nu se poate localiza de aici.")

#: Prefixul conturilor de amortizare a imobilizărilor (OMFP 1802/2014, grupa 28 „Amortizări privind
#: imobilizările"). Nu e un prag și nu e o cotă — e apartenența la grupă, citită din planul de
#: conturi general.
GRUPA_AMORTIZARI = "28"


def _amortizare_declarata(conn, schema, an, la_data=None):
    """({cont: cumulat_declarat}, [active refuzate], {toate conturile 28xx din registru}).

    Stânga perechii: registrul de imobilizări, trecut prin chiar motorul care emite secțiunea
    Assets. Un activ pe care motorul îl refuză (metodă nepermisă pe categorie, date invalide) NU se
    sare: se întoarce, fiindcă atunci suma din stânga e INCOMPLETĂ, iar o comparație pe o sumă
    incompletă ar acuza evidența pentru o lipsă a registrului.

    [17.5-Z2, AC597] `la_data` (sfârșitul lunii evaluate): cumulul la aceeași dată ca soldul din dreapta (`d406_active.amortizat_la_data`,
    același motor — la 31.12 coincide cu `calc_asset(...)["accum_depr"]`); fără ea, cumulul la 31.12.<an>, ca până acum.
    """
    from core import d406_active as _d406
    from core import repo_mijloace_fixe as _rmf
    with conn.cursor() as cur:
        randuri = _rmf.active_pentru_d406(cur, schema, an)
        cols = [d[0] for d in cur.description]
    cumulat, refuzate, conturi = {}, [], set()
    for r in randuri:
        mf = dict(zip(cols, r))
        cont = mf.get("cont_amortizare") or ""
        if not cont.startswith(GRUPA_AMORTIZARI):
            continue
        # Contul se retine INAINTE de a incerca calculul, si asta e o reparatie ceruta de propria
        # garda: cand motorul refuza TOATE activele unui cont, `cumulat` ramane gol, iar o pereche
        # care itereaza numai peste conturile calculate ar TACE exact cand stanga e ilizibila —
        # adica felul de tacere care arata ca un raspuns.
        conturi.add(cont)
        try:
            v = _d406.amortizat_la_data(mf, la_data)["amortizat"] if la_data else _d406.calc_asset(mf, an)["accum_depr"]
        except ValueError as e:
            refuzate.append("%s (%s)" % (mf.get("cod") or mf.get("id"), str(e)[:80]))
            continue
        cumulat[cont] = cumulat.get(cont, Decimal("0")) + _d(v)
    return cumulat, refuzate, conturi


def _amortizare_inregistrata(conn, schema, an, conturi, la_data=None):
    """{cont: sold_creditor} la 31.12.<an>, din evidența VALIDATĂ.

    Dreapta perechii. Se cere de la `rulaje_interval` — **sursa unică de rulaje pe cont** din repo
    —, nu dintr-un SQL scris încă o dată aici: o a doua definiție a aceleiași citiri e începutul
    unei divergențe tăcute. Soldul e `credit - debit`, iar debitele contează: ele sunt chiar
    ELIMINĂRILE de la reevaluare și ieșirile din evidență.

    [17.5-Z2, AC597] `la_data`: soldul la sfârșitul lunii evaluate (rulajele până în ziua de după ea), aceeași dată ca stânga.
    """
    if not conturi:
        return {}
    import datetime as _dt
    dupa = (la_data + _dt.timedelta(days=1)) if la_data else _dt.date(an + 1, 1, 1)
    r = rulaje_interval(conn, schema, "1900-01-01", dupa.isoformat(), sorted(conturi))
    # [lotul 10, deficiența 425 — generalizarea pe clasă] plus soldul PRELUAT al contului (balanța de deschidere,
    # `rulaje_preluate.sold_preluat`): la o firmă preluată, amortizarea cumulată de dinainte de preluare e în soldul de deschidere, nu
    # în note — fără el, perechea ieșea „roșie, divergență certă” pe o evidență corectă
    from core import rulaje_preluate as _rp
    with conn.cursor() as cur:
        prel = {c: _rp.sold_preluat(cur, schema, c, dupa) for c in r}
    return {c: _d(v.get("credit")) - _d(v.get("debit")) + prel[c][1] - prel[c][0] for c, v in r.items()}


def _cu_motiv(motiv, constatare):
    """Pune `motiv_gri` pe o constatare gri. Doua griuri diferite trebuie sa se poata deosebi din
    DATE, nu dupa un cuvant din mesaj."""
    constatare["motiv_gri"] = motiv
    return constatare


def _pereche_amortizare(conn, schema, an, luna=None):
    """Amortizarea cumulată DECLARATĂ (registrul de imobilizări) ↔ soldul conturilor 28xx (evidența).

    **IDENTITATEA:** `AccumulatedDepreciation` al unui activ e amortizarea lui cumulată la sfârșitul
    perioadei; contabil, ea e chiar soldul creditor al contului de amortizare care îi corespunde
    (OMFP 1802/2014, grupa 28 — *„Amortizări privind imobilizările"*). Deci, pe fiecare cont, suma
    declarată pe activele care îl folosesc trebuie să fie soldul lui.

    **EXPLICAȚIA LEGITIMĂ pe care criteriul o cere căutată** — note încă în CIORNĂ pe contul de
    amortizare — e închisă în cod: cât timp există, perechea spune GRI și numește motivul, în loc să
    afirme o eroare. La fel dacă motorul refuză vreun activ: atunci stânga e incompletă, și se spune.
    """
    # [17.5-Z2, AC597] cu luna evaluată, ambele părți se iau la sfârșitul ei (în noiembrie fără rata din decembrie, în decembrie cu ea),
    # iar perioada e scrisă în eticheta constatării; fără lună, la 31.12.<an>, ca până acum
    from core.migrare_api import regim_contabil
    with conn.cursor() as cur:   # [AC999] partida simplă nu ține conturi: registrul bunurilor nu are cu ce sold să se compare
        cur.execute(f"SELECT tip_firma FROM {schema}.firma_profil WHERE id = 1")
        r = cur.fetchone()
    if r and regim_contabil(r["tip_firma"] if isinstance(r, dict) else r[0]) == "simpla":
        return []
    import calendar as _cal
    import datetime as _dt
    from core.pdf_util import data_ro as _data_ro
    la_data = _dt.date(an, luna, _cal.monthrange(an, luna)[1]) if luna else None
    declarat, refuzate, conturi = _amortizare_declarata(conn, schema, an, la_data)
    if not conturi:
        return []                                   # firmă fără imobilizări amortizabile: fără subiect
    inregistrat = _amortizare_inregistrata(conn, schema, an, conturi, la_data)
    out = []
    for cont in sorted(conturi | set(inregistrat)):
        eticheta = ("Amortizare declarată vs cont %s — %02d/%d" % (cont, luna, an)) if luna else ("Amortizare declarată vs cont %s — %d" % (cont, an))
        temei = ("Amortizarea cumulată a activelor din registrul de imobilizări (secțiunea Assets a "
                 "D406/SAF-T, amortizarea cumulată) față de soldul creditor al contului %s din "
                 "evidența contabilă validată, la %s (OMFP 1802/2014, grupa 28 — «Amortizări "
                 "privind imobilizările»). Registrul față de evidență — surse independente."
                 % (cont, _data_ro(la_data) if la_data else "31.12.%d" % an))
        d = _d(declarat.get(cont))
        i = _d(inregistrat.get(cont))
        if refuzate:
            # `motiv_gri` face MOTIVUL unui gri citibil mecanic. Fara el, singurul fel de a deosebi
            # cele doua griuri ar fi cautarea unui cuvant in mesaj — o garda pe TEXT, care pazeste
            # formularea de langa lucru, nu lucrul (METODA §23).
            out.append(_cu_motiv("registru_incomplet", _gri_liber(
                "d406", eticheta,
                temei + " Calculul amortizării refuză %s din registru." % _cate(len(refuzate), "activ", "active"),
                "Nu se poate compara: suma declarată e incompletă — calculul amortizării refuză %s. Comparația ar "
                "acuza evidența pentru o lipsă a registrului."
                % "; ".join(refuzate[:3]), an, PERIODICITATE_JURNAL_ANUAL)))
            continue
        if abs(d - i) > TOLERANTA and _ciorna_pe_cont(conn, schema, an, cont):
            out.append(_cu_motiv("ciorna_pe_cont", _gri_liber(
                "d406", eticheta,
                temei + " Există note nevalidate pe contul %s în anul evaluat." % cont,
                "Verificarea așteaptă: registrul declară %s, contul %s are sold %s validat, dar "
                "există note în ciornă pe %s în %d. Diferența se poate închide la validarea lor."
                % (_lei(d), cont, _lei(i), cont, an), an, PERIODICITATE_JURNAL_ANUAL)))
            continue
        baza = {"eticheta": eticheta, "cont": cont, "declarat_registru": int(d),
                "inregistrat_contabil": int(i), "diferenta": int(d - i), "an": an,
                "luna": PERIODICITATE_JURNAL_ANUAL}
        if d == 0 and i == 0:
            continue                                # niciun activ, niciun rulaj: fără subiect
        if abs(d - i) <= TOLERANTA:
            out.append(dict(baza, stare="verde", temei=temei, remediu=None,
                            mesaj="%s: amortizarea cumulată din registru și soldul contului %s "
                                  "coincid (%s)." % (eticheta, cont, _lei(d))))
            continue
        out.append(dict(baza, stare="rosu", temei=temei,
                        limita=LIMITA_D406_ASSETS,
                        mesaj="%s: registrul de imobilizări declară o amortizare cumulată de %s, iar "
                              "contul %s are sold %s (diferență %s). Divergența e certă — cele două "
                              "cifre trebuie să coincidă prin construcție —, dar se poate numi doar "
                              "contul, nu activul: amortizarea nu se ține pe mijloc fix."
                              % (eticheta, _lei(d), cont, _lei(i), _lei(d - i)),
                        remediu={"fel": "sugerat",
                                 "cauza": "Amortizarea pe care o declară registrul de imobilizări "
                                          "nu se regăsește în contul %s. Cel mai des: nota lunară "
                                          "de amortizare n-a fost generată pe una sau mai multe "
                                          "luni." % cont,
                                 "actiune": "Verifică pe ce luni din %d lipsește nota de "
                                            "amortizare și generează-le. Dacă diferența rămâne, "
                                            "compară activ cu activ: o ieșire din evidență sau o "
                                            "reevaluare poate să fi debitat contul. Corecția o "
                                            "confirmă omul." % an,
                                 "facturi": []}))
    return out


def orizontal_d406_amortizare(conn, schema, an, luna=None):
    """ÎNVELIȘ: o singură ieșire, ștampilată o dată — tiparul din `orizontal_d390_vs_d300`. [17.5-Z2, AC597] `luna`: perioada evaluată."""
    return _stampileaza(_pereche_amortizare(conn, schema, an, luna), TIP_D406_ASSETS_VS_28X)
