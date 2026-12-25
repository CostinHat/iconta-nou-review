# -*- coding: utf-8 -*-
"""Registrul-inventar (cod 14-1-2), al doilea dintre cele trei registre obligatorii.

DE UNDE VINE, citit la sursa (lista 3, 30.08.2026). **Legea 82/1991, art. 20**: *„Registrele de
contabilitate obligatorii sunt: Registrul-jurnal, Registrul-inventar si Cartea mare."* Continutul
e la **OMFP 2634/2015, Anexa 2, cod 14-1-2**, specificat integral: sase coloane.

**Ce nu se poate deriva, si de ce registrul are formular.** Coloana 3 (*valoarea contabila*) e
soldul din balanta — se deriva. **Coloana 4 (*valoarea de inventar*) nu se deriva din nimic**:
norma spune ca registrul se completeaza *pe baza listelor de inventariere si a proceselor-verbale*,
adica pe baza numararii faptice. Aplicatia nu poate sti cate bucati sunt in magazie.

**Cel mai periculos default posibil.** Daca `valoare_inventar` s-ar completa implicit cu
`valoare_contabila`, registrul ar iesi PERFECT: zero diferente, pe toate conturile, in fiecare an.
Ar arata exact ca o inventariere facuta bine — si ar fi o inventariere care nu s-a facut deloc. E
acelasi defect ca „un necunoscut rotunjit la «stiu ca nu»", dar cu miza mai mare: aici minciuna e
semnata. De-aia `valoare_inventar` e CERUTA, si de-aia nu are default nicaieri.
"""
from decimal import Decimal

from core.afirmatii import afirmatie
from core.common import Temei
from core.unde import Unde
from core import repo_registru_inventar as _repo
from core import chei_unice as _chei   # [lotul 10, C73 / U2] numărul dat de aplicație: cursa se reia, nu dă 500

MODUL = "registru_inventar"

#: Nomenclator INCHIS. Norma numeste exact trei ocazii la care se intocmeste registrul; nu e o
#: enumerare exemplificativa, e lista lor.
from core.pdf_util import bani as _bani   # [Retest 2 pct.2]
MOMENTE = ("inceput_activitate", "sfarsit_exercitiu", "incetare_activitate")
#: [Retest 2 pct.2] momentul inventarierii în cuvinte (ecranul nu afișează cheia „sfarsit_exercitiu”)
ETICHETE_MOMENT = {"inceput_activitate": "la începutul activității", "sfarsit_exercitiu": "la sfârșitul exercițiului",
                   "incetare_activitate": "la încetarea activității"}

TEMEI_OBLIGATIE = Temei(
    "Lege", 82, 1991, art="20",
    data_in="1992-01-01", verificat_la="2026-08-30", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/legea_82_1991_consolidat.txt",
    text_citat=("Registrele de contabilitate obligatorii sunt: Registrul-jurnal, Registrul-inventar "
                "si Cartea mare. Intocmirea, editarea si pastrarea registrelor de contabilitate se "
                "efectueaza conform normelor elaborate de Ministerul Finantelor Publice"))

TEMEI_CONTINUT = Temei(
    "OMFP", 2634, 2015, art="anexa 2", lit="cod 14-1-2",
    data_in="2016-01-01", verificat_la="2026-08-30", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/omfp_2634_2015_anexa2_norme_specifice.txt",
    text_citat=("Registrul-inventar serveste ca document contabil obligatoriu de inregistrare a "
                "rezultatelor inventarierii elementelor de natura activelor, datoriilor si "
                "capitalurilor proprii. Registrul-inventar se intocmeste la inceputul activitatii, "
                "la sfarsitul exercitiului financiar sau cu ocazia incetarii activitatii, fara "
                "stersaturi si fara spatii libere, pe baza datelor cuprinse in listele de "
                "inventariere si, respectiv, in procesele-verbale de inventariere a elementelor de "
                "natura activelor, datoriilor si capitalurilor proprii, prin gruparea acestora pe "
                "conturi sau grupe de conturi, dupa caz. In coloana 1 se inscrie numarul curent al "
                "operatiunilor inregistrate in ordine cronologica, de la deschiderea registrului "
                "pana la sfarsitul exercitiului financiar, sau incetarea activitatii. In coloana 2 "
                "vor fi recapitulate elementele inventariate, detaliat pe fiecare cont de activ si "
                "de pasiv, conturile de valori materiale putand fi defalcate pe gestiuni. In "
                "coloana 3 se inscrie valoarea contabila a elementelor inventariate. In coloana 4 "
                "se inscrie valoarea de inventar a elementelor de natura activelor, datoriilor si "
                "capitalurilor proprii, stabilita cu ocazia evaluarii la inventariere (pe baza "
                "listelor de inventariere si a proceselor-verbale de inventariere). In coloana 5 se "
                "trec diferentele din evaluare, calculate ca diferenta intre valoarea contabila si "
                "valoarea de inventar. In coloana 6 se mentioneaza cauzele diferentelor (deprecieri, "
                "dezmembrari, dezasortari, calamitati, terti neidentificati etc.)"))

#: Cele SASE coloane ale formularului, in ordinea din norma. `nr_curent` si `diferenta` NU se
#: primesc de la om: prima se deriva, a doua se calculeaza.
COLOANE = ("nr_curent", "element", "valoare_contabila", "valoare_inventar", "diferenta", "cauza")

#: Luna de referinta a soldurilor propuse. NU e un default de conveniență: registrul se intocmeste
#: *„la sfarsitul exercitiului financiar"*, iar exercitiul se incheie la 31 decembrie — deci luna e
#: o alegere din norma, si poarta temeiul ei lipit de valoare, nu ca o cheie-sora.
LUNA_SFARSIT_EXERCITIU = (12, Temei(
    "Lege", 82, 1991, art="27",
    data_in="1992-01-01", verificat_la="2026-08-30", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/legea_82_1991_consolidat.txt",
    text_citat="Exercitiul financiar incepe la 1 ianuarie si se incheie la 31 decembrie"))

#: Temeiul care ÎNCHIDE nomenclatorul momentelor. Norma nu spune «de exemplu la sfârșitul
#: exercițiului» — le enumeră pe toate trei. Un moment inventat („trimestrial") nu e o valoare
#: greșită, e un registru ținut altfel decât cere norma.
TEMEI_MOMENTE = Temei(
    "OMFP", 2634, 2015, art="anexa 2", lit="cod 14-1-2",
    data_in="2016-01-01", verificat_la="2026-08-31", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/omfp_2634_2015_anexa2_norme_specifice.txt",
    text_citat=("Registrul-inventar se intocmeste la inceputul activitatii, la sfarsitul "
                "exercitiului financiar sau cu ocazia incetarii activitatii, fara stersaturi si "
                "fara spatii libere"))

#: Ce se cere la INSCRIERE. `cauza` lipseste de aici fiindca e ceruta CONDITIONAT — vezi
#: `valideaza`. `cont` nu e o coloana a formularului, dar norma cere elementele *detaliat pe fiecare
#: cont de activ si de pasiv*, deci contul e ce face randul identificabil, nu o eticheta in plus.
CAMPURI_CERUTE = ("cont", "element", "valoare_contabila", "valoare_inventar")
#: [Retest 2 pct.2] numele coloanelor registrului, cum le citește contabilul (mesajul nu arată cheia câmpului)
ETICHETE_CAMP = {"cont": "contul", "element": "elementul inventariat", "valoare_contabila": "valoarea contabilă",
                 "valoare_inventar": "valoarea de inventar", "cauza": "cauza diferenței"}


class InregistrareIncompleta(ValueError):
    """Un camp cerut de norma lipseste. Poarta `camp` si `temei` ca DATE, nu doar in mesaj."""

    def __init__(self, mesaj, camp=None, temei=None):
        super().__init__(mesaj)
        self.camp = camp
        self.temei = temei


def _gol(v):
    return v is None or (isinstance(v, str) and not v.strip())


def _dec(v):
    return Decimal(str(v))


def diferenta(valoare_contabila, valoare_inventar):
    """Coloana 5, prin definitia din norma: *diferenta intre valoarea contabila si valoarea de
    inventar*. Se CALCULEAZA — stocata, ar putea sa le contrazica pe amandoua."""
    return _dec(valoare_contabila) - _dec(valoare_inventar)


def valideaza(date):
    """Ridica `InregistrareIncompleta` la primul camp cerut care lipseste.

    Doua reguli care nu sunt evidente din formular:

    1. **`valoare_inventar` e ceruta, si nu are default.** Completata implicit cu valoarea
       contabila, ar produce o inventariere perfecta care nu s-a facut.
    2. **`cauza` e ceruta CAND EXISTA o diferenta.** Norma zice *„in coloana 6 se mentioneaza
       cauzele diferentelor"* — o diferenta fara cauza e un minus pe care nu-l explica nimeni.
    """
    for c in CAMPURI_CERUTE:
        if _gol(date.get(c)):
            raise InregistrareIncompleta(
                "Registrul-inventar cere %s, iar câmpul e gol. Norma: %s" % (ETICHETE_CAMP.get(c, c), TEMEI_CONTINUT),
                camp=c, temei=str(TEMEI_CONTINUT))
    if date.get("momentul") not in MOMENTE:
        raise InregistrareIncompleta(
            "Momentul inventarierii nu e unul din cele trei prevăzute de normă: %s."
            % ", ".join(ETICHETE_MOMENT[m] for m in MOMENTE), camp="momentul",
            # `TEMEI_MOMENTE`, nu `TEMEI_CONTINUT`: aici nu se refuza un camp din CONTINUTUL
            # registrului, ci un moment pe care norma nu-l prevede. Doua refuzuri diferite, doua
            # temeiuri diferite — iar cel gresit ar trimite cititorul la alt paragraf.
            temei=str(TEMEI_MOMENTE))
    d = diferenta(date["valoare_contabila"], date["valoare_inventar"])
    if d != 0 and _gol(date.get("cauza")):
        raise InregistrareIncompleta(
            "Rândul are o diferență de %s lei, iar coloana 6 cere cauza ei. O diferență fără cauză e un "
            "plus sau un minus pe care nu-l explică nimeni. Norma: %s" % (_bani(d), TEMEI_CONTINUT),
            camp="cauza", temei=str(TEMEI_CONTINUT))
    return d


def adauga(conn, schema, exercitiu, date):
    """Inscrie un rand. `nr_curent` se DERIVA — norma il cere *in ordine cronologica, de la
    deschiderea registrului*, nu tastat."""
    valideaza(date)
    campuri = list(CAMPURI_CERUTE) + [c for c in ("gestiune", "cauza", "data_inventariere",
                                                  "document") if not _gol(date.get(c))]
    with conn.cursor() as cur:
        def _scrie():
            nr = _repo.select_s(cur, schema, exercitiu, date)[0]
            return _repo.insert_s(cur, schema, campuri, exercitiu, nr, date)[0], nr
        # [lotul 10, C73 / U2] `nr_curent` îl dă APLICAȚIA (`MAX + 1`): două înscrieri simultane citeau același număr, iar a doua cădea
        # cu 500 pe `registru_inventar_ordine_unica`. Cursa se reia cu numărul următor, sub savepoint.
        iid, nr = _chei.reincearca_la_dublura(cur, ("registru_inventar_ordine_unica",), _scrie, lambda cur, e: _chei.CheieDublata(
            "Registrul-inventar a primit în același timp prea multe înscrieri și numărul curent nu s-a putut aloca. Nimic nu s-a "
            "scris: salvează din nou."))
    conn.commit()
    return {"id": iid, "nr_curent": nr}


def randuri(conn, schema, exercitiu, momentul):
    from psycopg2.extras import RealDictCursor
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        return [dict(r) for r in _repo.select_s_2(cur, schema, exercitiu, momentul)]


def _simplu(v):
    import datetime
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime.date, datetime.datetime)):
        return v.isoformat()
    return v


def solduri_de_pornire(conn, schema, an, luna=LUNA_SFARSIT_EXERCITIU[0]):
    """Coloana 3 PROPUSA, din balanta: contul, denumirea si soldul lui la finalul lunii.

    E o PROPUNERE pentru completare, nu un rand de registru. Nu atinge coloana 4 si nu creeaza
    nimic: valoarea de inventar ramane a omului care a numarat. Un ajutor care ar completa si
    coloana 4 ar transforma registrul in oglinda balantei — adica exact in documentul care nu
    dovedeste nimic.
    """
    from core import documente_api
    out = []
    for r in documente_api.balanta(conn, schema, an, luna):
        if str(r["cont"])[:1] in ("6", "7"):
            continue   # [AC978] inventarul cuprinde active, datorii și capitaluri (Legea 82/1991 art. 7), nu venituri și cheltuieli
        d, c = _dec(r.get("sf_d") or 0), _dec(r.get("sf_c") or 0)
        if d == 0 and c == 0:
            continue
        # `sens` merge alaturi de marime, nu se pierde in `abs()`: valoarea contabila a unei datorii
        # e un sold CREDITOR, iar un registru care arata doar cifra il face sa arate ca un activ.
        out.append({"cont": r["cont"], "element": r.get("denumire") or "",
                    "sens": "D" if d else "C",
                    "valoare_contabila": float(d if d else c)})
    return out


def registru(conn, schema, exercitiu, momentul="sfarsit_exercitiu"):
    """Registrul-inventar, ca AFIRMATIE — cu temeiul lui si cu ce NU acopera."""
    if momentul not in MOMENTE:
        raise ValueError("moment necunoscut: %r; norma numește exact trei: %s. %s"
                         % (momentul, ", ".join(MOMENTE), TEMEI_MOMENTE))
    rs = []
    for r in randuri(conn, schema, exercitiu, momentul):
        r = {k: _simplu(v) for k, v in r.items()}
        r["diferenta"] = float(diferenta(r["valoare_contabila"], r["valoare_inventar"]))
        rs.append(r)
    return afirmatie(
        "fapt", tip="registru_inventar",
        motiv="Registrul-inventar (cod 14-1-2), ținut potrivit art. 20 din Legea 82/1991",
        temei_completitudine=(
            "Toate rândurile înscrise în registru pentru exercițiul %d, inventarierea %s, în "
            "ordinea numărului curent. Coloana 4 (valoarea de inventar) vine din numărarea "
            "faptică, nu din balanță."
            % (exercitiu, ETICHETE_MOMENT.get(momentul, momentul))),
        an=exercitiu, luna=None, unde=Unde("registru", "inventar"),
        **{
        "momentul": momentul,
        "randuri": rs,
        "temei_obligatie": str(TEMEI_OBLIGATIE),
        "temei": str(TEMEI_CONTINUT),
        "coloane": list(COLOANE),
        "campuri_cerute": list(CAMPURI_CERUTE),
        "total_valoare_contabila": float(sum(_dec(r["valoare_contabila"]) for r in rs)),
        "total_valoare_inventar": float(sum(_dec(r["valoare_inventar"]) for r in rs)),
        "randuri_cu_diferenta": sum(1 for r in rs if r["diferenta"] != 0),
        })
