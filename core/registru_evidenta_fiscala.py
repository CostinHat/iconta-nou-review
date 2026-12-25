# -*- coding: utf-8 -*-
"""Registrul de evidenta fiscala. Sunt DOUA registre distincte, nu unul.

Asta a fost si greseala: pe 30.08 am scris ca registrul „nu se poate construi, s-ar inventa un
model", dupa ce citisem art. 19 si art. 68 din Codul fiscal si vazusem ca art. 68 alin. (9) trimite
modelul la un ordin care nu era in corpus. **Concluzia era falsa pentru varianta pe profit**, al
carei continut e specificat INTEGRAL in normele art. 19 (HG 1/2016, pct. 8). Erau doua registre, si
numai al doilea avea nevoie de ordin. Lectia a urcat la METODA §30.

**A. PROFIT** — art. 19 alin. (7) CF + HG 1/2016 pct. 8. Sapte categorii numite in norma, plus
„orice informatie cuprinsa in declaratia fiscala". Totalizare **pe trimestru si/sau an fiscal**,
evidentiere **pe natura economica**. Se DERIVA: sursa e D101 (aceleasi campuri P din care iese
declaratia) plus contabilitatea, pentru desfacerea pe natura.

**B. PERSOANE FIZICE** — art. 68 alin. (8)-(9) CF + **OMFP 3254/2017**, adus in corpus pe 30.08.
Anual, pe fiecare sursa din fiecare categorie de venit: venit brut, cheltuieli deductibile, venit
net / pierdere neta.

CE NU ACOPERA, masurat: **lista de randuri a modelului din Anexa nr. 1 la OMFP 3254/2017 e ELIDATA
in corpus** — portalul pune `...` in locul tabelului, si la fel in .html, si la fel in .txt. Am
cautat a doua aparitie in acelasi fisier (regula din METODA §30, prima instanta): nu exista, e o
singura aparitie. Deci randurile variantei B se construiesc din **articolele 3-5**, care spun ce
intra si ce NU intra, iar `MODEL_ANEXA1_ELIDAT` tine constatarea vizibila in loc s-o piarda.
"""
from decimal import ROUND_HALF_UP, Decimal

from core.afirmatii import afirmatie
from core.common import Temei
from core.unde import Unde
from core import repo_registru_evidenta_fiscala as _repo
from core import chei_unice as _chei

MODUL = "registru_evidenta_fiscala"

#: Nomenclator INCHIS. Cele doua registre au temeiuri, contribuabili si continut diferite.
VARIANTE = ("profit", "venituri_pf")

#: Constatare, nu scuza — si ca OBIECT, nu ca proza: modelul variantei B nu se poate cita rand cu
#: rand din corpus. Campurile spun CE lipseste, DE UNDE, UNDE s-a cautat si CU CE s-a inlocuit; o
#: propozitie ar fi cerut cititorului sa le extraga din text, iar unei garzi sa caute cuvinte in ea.
MODEL_ANEXA1_ELIDAT = {
    "act": "OMFP 3254/2017",
    "unde": "Anexa nr. 1",
    "ce_lipseste": "lista de randuri a modelului (coloana «Elemente de calcul»)",
    "cum_apare": "elidata — trei puncte in locul tabelului",
    "fisiere_verificate": ("anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.txt",
                           "anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.html"),
    "aparitii_in_fisier": 1,   # cautata a doua aparitie (METODA §30, prima instanta): nu exista
    "de_unde_vine_continutul": "articolele 3-5 ale ordinului, care spun ce se inscrie si ce NU",
    "verificat_la": "2026-08-30",
}

TEMEI_PROFIT = Temei(
    "HG", 1, 2016, art="norme art.19", alin="pct. 8",
    data_in="2016-01-01", verificat_la="2026-08-30", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/hg_1_2016_norme_cod_fiscal.txt",
    text_citat=("In aplicarea prevederilor art. 19 alin. (7) din Codul fiscal, pentru calculul "
                "rezultatului fiscal contribuabilii sunt obligati sa intocmeasca un registru de "
                "evidenta fiscala, tinut in forma scrisa sau electronica, cu respectarea "
                "dispozitiilor Legii nr. 82/1991, republicata, referitoare la utilizarea sistemelor "
                "informatice de prelucrare automata a datelor. In registrul de evidenta fiscala "
                "trebuie inscrise veniturile si cheltuielile inregistrate conform reglementarilor "
                "contabile aplicabile, potrivit art. 19 alin. (1) din Codul fiscal, veniturile "
                "neimpozabile potrivit art. 23 din Codul fiscal, deducerile fiscale, elementele "
                "similare veniturilor, elementele similare cheltuielilor, cheltuielile "
                "nedeductibile, potrivit art. 25 din Codul fiscal, precum si orice informatie "
                "cuprinsa in declaratia fiscala, obtinuta in urma unor prelucrari ale datelor "
                "furnizate de inregistrarile contabile. Evidentierea veniturilor si a cheltuielilor "
                "aferente se efectueaza pe natura economica, prin totalizarea acestora pe trimestru "
                "si/sau an fiscal, dupa caz"))

#: [R171, 06.09.2026] ȘASE citări, una per articol — nu una singură pe intervalul „1-6".
#:
#: **De ce s-a despicat.** `art="1-6"` nu e un articol: e un interval. `articol_in_act` caută
#: „Articolul 1-6", care nu există, deci perechea (act, articol) ieșea NEGĂSIT — singura rămasă
#: după ce instrumentul a învățat puncte și norme. *Verdictul era în direcția sigură, motivul era
#: fals: actul le conține pe toate șase.*
#:
#: **De ce nu s-a ales unul singur.** Varianta „articolul care poartă regula" ar fi fost o
#: INTERPRETARE — iar interpretările au produs jumătate din corecțiile ultimelor două săptămâni
#: (Costin, 06.09.2026). Fiecare articol își poartă propriul text, extras din corpus și verificat
#: verbatim, nu rescris din memorie.
TEMEIURI_PF = (
    Temei(
        "OMFP", 3254, 2017, art="1",
        data_in="2018-01-05", verificat_la="2026-08-30", de_cine="Code/Costin",
        nivel_sursa="MO", url="anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.txt",
        text_citat=("(1) Contribuabilii prevăzuți la titlul IV din Legea nr. 227/2015 privind Codul fiscal , cu "
                "modificările și completările ulterioare, denumită în continuare Codul fiscal, pentru care "
                "venitul net anual se stabilește în sistem real, în baza datelor din contabilitate, au "
                "obligația să completeze Registrul de evidență fiscală în conformitate cu prevederile "
                "prezentului ordin. Registrul de evidență fiscală se completează și de către contribuabilii "
                "prevăzuți la art. 60 pct. 1 lit. a) și d) din Codul fiscal .")),
    Temei(
        "OMFP", 3254, 2017, art="2",
        data_in="2018-01-05", verificat_la="2026-08-30", de_cine="Code/Costin",
        nivel_sursa="MO", url="anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.txt",
        text_citat=("(1) Registrul de evidență fiscală are ca scop înscrierea informațiilor care stau la baza "
                "determinării venitului net anual/pierderii nete anuale cuprins/cuprinse în Declarația "
                "privind venitul realizat din România.")),
    Temei(
        "OMFP", 3254, 2017, art="3",
        data_in="2018-01-05", verificat_la="2026-08-30", de_cine="Code/Costin",
        nivel_sursa="MO", url="anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.txt",
        text_citat=("(1) Registrul de evidență fiscală se completează anual cu totalul veniturilor și totalul "
                "cheltuielilor efectuate în scopul realizării acestora, în anul curent, pentru întreaga "
                "perioadă de activitate desfășurată în anul fiscal precedent, până la data depunerii "
                "Declarației privind venitul realizat din România, dar nu mai târziu de termenul de depunere "
                "stabilit de lege.")),
    Temei(
        "OMFP", 3254, 2017, art="4",
        data_in="2018-01-05", verificat_la="2026-08-30", de_cine="Code/Costin",
        nivel_sursa="MO", url="anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.txt",
        text_citat=("(1) Înregistrarea venitului brut anual în Registrul de evidență fiscală se efectuează în "
                "funcție de natura activității, pe fiecare sursă din cadrul fiecărei categorii de venit. (2) "
                "Constituie venit brut anual totalul veniturilor în bani și în natură realizate în cadrul "
                "unui an fiscal, altele decât cele prevăzute la art. 62 și, respectiv, la art. 68 alin. (3) "
                "din Codul fiscal .")),
    Temei(
        "OMFP", 3254, 2017, art="5",
        data_in="2018-01-05", verificat_la="2026-08-30", de_cine="Code/Costin",
        nivel_sursa="MO", url="anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.txt",
        text_citat=("(1) Cheltuielile deductibile anual se evidențiază în Registrul de evidență fiscală, după "
                "caz, în funcție de natura acestora, pe fiecare sursă din fiecare categorie de venit, astfel "
                "încât să corespundă cu cele înscrise în Declarația privind venitul realizat din România sau "
                "în Declarația anuală de venit pentru asocierile fără personalitate juridică și entități "
                "supuse regimului transparenței fiscale, după caz.")),
    Temei(
        "OMFP", 3254, 2017, art="6",
        data_in="2018-01-05", verificat_la="2026-08-30", de_cine="Code/Costin",
        nivel_sursa="MO", url="anaf_surse/omfp_3254_2017_registru_evidenta_fiscala_persoane_fizice.txt",
        text_citat=("Registrul de evidență fiscală se modifică ori de câte ori se constată diferențe cu privire "
                "la veniturile și/sau cheltuielile înregistrate inițial, până la data depunerii declarației "
                "rectificative.")),
)

def _citare_pf():
    """Citarea din PROZA refuzurilor, DERIVATĂ din cele șase — nu scrisă a doua oară.

    NU e un `Temei`: intervalul „art. 1-6" e adevărat ca trimitere (registrul e reglementat de toate
    șase), dar nu e un localizator — un `Temei` cu `art="1-6"` ar fi o afirmație structurată falsă.

    **De ce derivată, și nu un literal.** Prima formă era un șir scris de mână. Graful de consumatori
    (`core/consumatori_temei.py`) a arătat imediat ce înseamnă asta: cele șase citări structurate
    aveau **zero cititori**, deci consecința lor ieșea NECUNOSCUT — iar proza putea începe să spună
    altceva decât ele, fără ca nimic să cadă. *Două adevăruri despre același lucru, iar al doilea
    îmbătrânește singur.* Acum textul nu poate spune decât ce spun obiectele.
    """
    p, u = TEMEIURI_PF[0], TEMEIURI_PF[-1]
    return "%s %s/%s art.%s-%s" % (p.tip, p.nr, p.an, p.art, u.art)


#: Același șir ca înainte, caracter cu caracter — dar acum se citește din cele șase.
TEMEI_PF_CITARE = _citare_pf()

TEMEI = {"profit": TEMEI_PROFIT, "venituri_pf": TEMEIURI_PF}

#: Cele SAPTE categorii pe care norma le enumera pentru varianta pe profit, plus a opta („orice
#: informatie cuprinsa in declaratia fiscala"). Ordinea e cea din norma, nu una aleasa de mine.
#: Fiecare poarta campurile D101 din care se compune — aceleasi din care iese declaratia, ca sa nu
#: existe doua adevaruri despre acelasi an.
CATEGORII_PROFIT = (
    ("venituri_contabile", "Venituri înregistrate conform reglementărilor contabile",
     "CF art. 19 alin. (1)", ("P1", "P4")),
    ("cheltuieli_contabile", "Cheltuieli înregistrate conform reglementărilor contabile",
     "CF art. 19 alin. (1)", ("P2", "P5")),
    ("venituri_neimpozabile", "Venituri neimpozabile",
     "CF art. 23", ("P17", "P18", "P19", "P20")),
    ("deduceri_fiscale", "Deduceri fiscale",
     "CF art. 19 alin. (1), art. 26", ("P11", "P12", "P13", "P14", "P15")),
    ("elemente_similare_venituri", "Elemente similare veniturilor",
     "CF art. 19 alin. (1)", ("P8",)),
    ("elemente_similare_cheltuieli", "Elemente similare cheltuielilor",
     "CF art. 19 alin. (1)", ("P9",)),
    ("cheltuieli_nedeductibile", "Cheltuieli nedeductibile",
     "CF art. 25", tuple("P%d" % n for n in range(23, 34))),
    ("informatii_din_declaratie", "Informații cuprinse în declarația fiscală",
     "HG 1/2016 pct. 8, teza finală", ("P22", "P35", "P40", "P41")),
)

#: Perioadele de totalizare pe care norma le admite: *„pe trimestru si/sau an fiscal, dupa caz"*.
#: Nomenclator INCHIS — o totalizare lunara ar fi o invenție.
TOTALIZARI = ("trimestru", "an")


class RegistruNeconstruibil(ValueError):
    """Registrul nu se poate intocmi din ce exista. Poarta `motiv` si `temei` ca DATE.

    Nu e acelasi lucru cu „registru gol": gol inseamna ca s-a putut construi si n-are randuri.
    """

    def __init__(self, mesaj, motiv=None, temei=None):
        super().__init__(mesaj)
        self.motiv = motiv
        self.temei = temei


def _i(x):
    return int(x or 0)


def _dec(x):
    return Decimal(str(x or 0))


def compune_profit(P, totalizare="an", perioada=None):
    """Cele opt categorii, compuse din campurile D101 — PUR, fara baza de date.

    De ce din D101 si nu dintr-un calcul propriu: norma spune ca registrul cuprinde *„orice
    informatie cuprinsa in declaratia fiscala, obtinuta in urma unor prelucrari ale datelor
    furnizate de inregistrarile contabile"*. Un al doilea motor ar putea da alte cifre decat
    declaratia depusa — si atunci registrul, care exista tocmai ca sa justifice declaratia, ar
    contrazice-o.
    """
    if totalizare not in TOTALIZARI:
        raise ValueError("totalizare necunoscută %r; norma admite: %s"
                         % (totalizare, ", ".join(TOTALIZARI)))
    sectiuni = []
    for cod, eticheta, temei, campuri in CATEGORII_PROFIT:
        randuri = [{"camp": c, "valoare": _i(P.get(c))} for c in campuri]
        sectiuni.append({
            "cod": cod, "eticheta": eticheta, "temei": temei,
            "randuri": randuri,
            "total": sum(r["valoare"] for r in randuri),
        })
    return {"totalizare": totalizare, "perioada": perioada, "sectiuni": sectiuni}


# ─────────────────────────────────────────────────────────────────────────────────────────────
# B. VARIANTA PERSOANE FIZICE — CF art. 68 alin. (8)-(9) + OMFP 3254/2017
#
# Constatarea care a facut-o necesara nu e a mea, e scrisa in cod: `core/d212.py`, in `pull()` —
# *„D212 e MANUALA pe persoana fizica; firma nu are registru PF."* Venitul brut si cheltuielile
# deductibile se introduc direct in declaratie si NU se pastreaza nicaieri. Ori exact asta e rostul
# registrului (art. 2 din ordin): sa tina informatiile CARE STAU LA BAZA declaratiei. Fara el,
# declaratia n-are in spate niciun document care s-o justifice la control.
# ─────────────────────────────────────────────────────────────────────────────────────────────

#: Nomenclatorul OFICIAL de categorii, luat din structura formularului D220 (`anaf_surse/structura_D220_2017_09012018.txt`: categ_venit 1-7),
#: nu inventat aici. Registrul se tine *„pe fiecare sursa de venit din cadrul fiecarei categorii"*,
#: iar categoria trebuie sa fie aceeasi cu cea din declaratie — altfel registrul ar clasifica altfel
#: decat documentul pe care il justifica.
CATEGORII_VENIT_PF = {
    1: "venituri comerciale",
    2: "venituri din profesii liberale",
    3: "venituri din drepturi de proprietate intelectuala",
    4: "venituri din activitati agricole",
    5: "venituri din silvicultura",
    6: "venituri din piscicultura",
    7: "venituri din cedarea folosintei bunurilor",
}

#: Modul de stabilire a venitului net, tot din structura formularului D220 (`det_venit`, aceeași sursă). El decide CE PARTE din
#: registru se completeaza — nu o preferinta, ci art. 1 alin. (1)-(3) din ordin.
MOD_VENIT_NET = {1: "sistem real", 2: "cote forfetare", 3: "norma de venit"}

#: Cine completeaza NUMAI partea de venituri. Art. 1 alin. (2): la norma de venit; alin. (3):
#: drepturile de proprietate intelectuala POT completa numai partea de venituri.
DOAR_VENITURI = (3,)  # `det_venit` = norma de venit


def cheltuielile_se_inscriu(mod_venit_net, categorie):
    """Regula conditionala din art. 1. Scrisa ca FUNCTIE, nu ca un `if` ingropat in validare, ca sa
    poata fi probata direct: la norma de venit nu se inscriu cheltuieli, iar la drepturi de
    proprietate intelectuala inscrierea e OPTIONALA (alin. (3) zice „pot completa numai partea
    referitoare la venituri")."""
    if mod_venit_net in DOAR_VENITURI:
        return "nu"
    if categorie == 3:
        return "optional"
    return "da"


def valideaza_pf(date):
    """Refuza inscrierea incompleta sau pe o clasificare din afara nomenclatorului.

    `cheltuieli_deductibile` NU primeste niciodata default din `venit_brut` si nici zero tacut:
    zero inseamna *„nu s-au avut cheltuieli"*, iar lipsa inseamna *„nu s-a stabilit inca"*. Intr-un
    registru din care iese venitul net, cele doua duc la aceeasi cifra si la doua adevaruri diferite.
    """
    if date.get("categorie") not in CATEGORII_VENIT_PF:
        raise InregistrareIncompletaPF(
            "categorie de venit necunoscută %r; categoriile din D220 sunt: %s"
            % (date.get("categorie"), ", ".join(str(k) for k in sorted(CATEGORII_VENIT_PF))),
            camp="categorie", temei=TEMEI_PF_CITARE)
    if date.get("mod_venit_net") not in MOD_VENIT_NET:
        raise InregistrareIncompletaPF(
            "mod de stabilire a venitului net necunoscut %r" % date.get("mod_venit_net"),
            camp="mod_venit_net", temei=TEMEI_PF_CITARE)
    for c in ("sursa_venit", "venit_brut"):
        if date.get(c) is None or (isinstance(date.get(c), str) and not date[c].strip()):
            raise InregistrareIncompletaPF(
                "Registrul cere «%s», iar câmpul e gol. Norma: %s" % (c, TEMEI_PF_CITARE),
                camp=c, temei=TEMEI_PF_CITARE)
    cer = cheltuielile_se_inscriu(date["mod_venit_net"], date["categorie"])
    ch = date.get("cheltuieli_deductibile")
    if cer == "da" and (ch is None or (isinstance(ch, str) and not ch.strip())):
        raise InregistrareIncompletaPF(
            "venitul net se stabilește în sistem real, deci cheltuielile deductibile se inscriu. "
            "Zero e un răspuns valid («nu s-au avut cheltuieli»); gol nu e. Norma: %s" % TEMEI_PF_CITARE,
            camp="cheltuieli_deductibile", temei=TEMEI_PF_CITARE)
    if cer == "nu" and ch not in (None, "", 0, "0"):
        raise InregistrareIncompletaPF(
            "la norma de venit nu se înscriu cheltuieli în registru (art. 1 alin. (2)); a fost data "
            "valoarea %r" % ch, camp="cheltuieli_deductibile", temei=TEMEI_PF_CITARE)
    return cer


class InregistrareIncompletaPF(ValueError):
    """Refuz la inscrierea in registrul PF. Poarta `camp` si `temei` ca DATE."""

    def __init__(self, mesaj, camp=None, temei=None):
        super().__init__(mesaj)
        self.camp = camp
        self.temei = temei


def venit_net(venit_brut, cheltuieli_deductibile):
    """Venitul net anual / pierderea neta anuala. Se CALCULEAZA — stocat, ar putea contrazice
    randurile din care iese. Poate fi NEGATIV: «pierdere neta anuala» e chiar termenul ordinului,
    deci taierea la zero ar sterge o informatie pe care declaratia o cere."""
    return _dec(venit_brut) - _dec(cheltuieli_deductibile or 0)


def adauga_pf(conn, schema, an, date):
    """Inscrie un rand. `nr_crt` se DERIVA, pe (an, categorie, sursa) — registrul se tine pe fiecare
    sursa din fiecare categorie, deci si numerotarea curge acolo, nu global."""
    valideaza_pf(date)
    with conn.cursor() as cur:
        def _scrie():
            nr = _repo.select_s(cur, schema, an, date)[0]
            return _repo.insert_s(cur, schema, an, nr, date)[0], nr

        # [lotul 13, C73] numărul îl dă APLICAȚIA (`MAX + 1`): două rânduri simultane pe aceeași sursă citeau același număr, iar al doilea
        # cădea cu 500 pe `registru_fiscal_pf_ordine_unica`. Cursa nu e a omului — se reia cu numărul următor, sub savepoint.
        iid, nr = _chei.reincearca_la_dublura(cur, ("registru_fiscal_pf_ordine_unica",), _scrie, lambda cur, e: _chei.CheieDublata(
            "Registrul a primit în același timp prea multe înregistrări pe aceeași sursă și numărul nu s-a putut aloca. Nimic nu s-a "
            "scris: salvează din nou."))
    conn.commit()
    return {"id": iid, "nr_crt": nr}


def randuri_pf(conn, schema, an):
    from psycopg2.extras import RealDictCursor
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        return [dict(r) for r in _repo.select_s_2(cur, schema, an)]


#: [17.5-Z4, AC873] categoriile de venit pe care le are o firmă în partidă simplă (PFA / II / IF): venitul din activități independente
#: (D212, subsecțiunea I.1.1); etichetele, în cuvintele declarației
CATEGORII_PARTIDA_SIMPLA = {1: "activități independente — venituri comerciale",
                            2: "activități independente — profesii liberale",
                            3: "activități independente — drepturi de proprietate intelectuală"}


def automat_pf(conn, schema, an):
    """[17.5-Z4, AC873] Rândul activității din registrul-jurnal de încasări și plăți (OMFP 3254/2017 art. 3–5): venitul brut = încasările
    validate din activitate, cheltuielile deductibile = plățile validate deductibile + amortizarea fiscală a anului din inventarul mijloacelor
    fixe (aceeași sumă ca fișa D212, `rip_api.amortizare_fiscala_an`), fiecare cu documentele-sursă. O firmă fără operații are totalurile zero,
    nu un venit fictiv."""
    from core import rip_api
    with conn.cursor() as cur:
        cur.execute(f"""SELECT id, data_operatiune, COALESCE(NULLIF(btrim(document_numar), ''), explicatie), explicatie, suma, tip
                        FROM {schema}.rip_operatiuni
                        WHERE EXTRACT(YEAR FROM data_operatiune) = %s AND status = 'validata'
                          AND ((tip = 'incasare' AND categorie = 'activitate') OR (tip = 'plata' AND categorie = 'cheltuiala_deductibila'))
                        ORDER BY data_operatiune, id""", (an,))
        ops = cur.fetchall()
    amort = rip_api.amortizare_fiscala_an(conn, schema, an)
    venit = sum((Decimal(str(o[4])) for o in ops if o[5] == "incasare"), Decimal("0"))
    platite = sum((Decimal(str(o[4])) for o in ops if o[5] == "plata"), Decimal("0"))
    ded = platite + amort["total"]
    return {"categorie_eticheta": "activități independente", "sursa": "activitatea firmei (registrul de încasări și plăți)",
            "venit_brut": float(venit), "cheltuieli_platite": float(platite), "amortizare": float(amort["total"]),
            "cheltuieli_deductibile": float(ded), "venit_net": float(venit - ded),
            "documente": [{"id": o[0], "data": o[1].isoformat(), "document": o[2], "explicatie": o[3], "suma": float(o[4]),
                           "fel": "venit" if o[5] == "incasare" else "cheltuială"} for o in ops],
            "mijloace": [{"id": m["id"], "denumire": m["denumire"], "data_pif": m["data_pif"].isoformat(), "valoare": float(m["valoare"]),
                          "amortizare_an": float(m["amortizare_an"])} for m in amort["mijloace"]]}


def _reconciliaza(rand, auto):
    """[17.5-Z4, AC873] Un rând înscris de om în activitățile independente, în sistem real, care repetă o sumă preluată automat (amortizarea
    anului ori a unui mijloc fix, un document din registru, ori rândul întreg) nu se mai adună: motivul, sau None când rândul e o sumă nouă."""
    if not auto or int(rand.get("categorie_venit") or 0) not in CATEGORII_PARTIDA_SIMPLA:
        return None
    vb, ch = _dec(rand.get("venit_brut") or 0), _dec(rand.get("cheltuieli_deductibile") or 0)
    bani = lambda x: _dec(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if vb == 0 and ch > 0 and (bani(ch) == bani(auto["amortizare"]) or any(bani(ch) == bani(m["amortizare_an"]) for m in auto["mijloace"])):
        return "repetă amortizarea fiscală preluată din inventarul mijloacelor fixe: e deja în cheltuielile deductibile ale activității"
    if (bani(vb), bani(ch)) == (bani(auto["venit_brut"]), bani(auto["cheltuieli_deductibile"])):
        return "repetă rândul activității preluat din registrul de încasări și plăți"
    if any((vb == 0 and bani(ch) == bani(d["suma"]) and d["fel"] == "cheltuială") or (ch == 0 and bani(vb) == bani(d["suma"]) and d["fel"] == "venit")
           for d in auto["documente"]):
        return "repetă un document preluat din registrul de încasări și plăți"
    return None


def registru_pf(conn, schema, an, partida_simpla=False):
    """Registrul PF, ca afirmatie, grupat pe sursa din cadrul categoriei — cum cere art. 3 alin. (3).
    [17.5-Z4, AC873] La firma în partidă simplă rândul activității se preia din registrul de încasări și plăți și din inventar (`automat`),
    iar rândurile înscrise de om care îl repetă se arată, dar nu se mai adună (`reconciliat`)."""
    import datetime

    def _s(v):
        if isinstance(v, Decimal):
            return float(v)
        if isinstance(v, (datetime.date, datetime.datetime)):
            return v.isoformat()
        return v

    auto = automat_pf(conn, schema, an) if partida_simpla else None
    grupe = {}
    for r in randuri_pf(conn, schema, an):
        r = {k: _s(v) for k, v in r.items()}
        r["venit_net"] = float(venit_net(r["venit_brut"], r["cheltuieli_deductibile"]))
        r["reconciliat"] = _reconciliaza(r, auto)
        cheie = (r["categorie_venit"], r["sursa_venit"])
        grupe.setdefault(cheie, []).append(r)

    sectiuni = []
    for (cat, sursa), rs in sorted(grupe.items()):
        try:
            eticheta = CATEGORII_VENIT_PF[int(cat)]
        except (ValueError, KeyError):
            eticheta = None   # o categorie iesita din nomenclator NU se boteaza la loc din cod
        if partida_simpla:
            eticheta = CATEGORII_PARTIDA_SIMPLA.get(int(cat), eticheta) if str(cat).isdigit() else eticheta
        de_adunat = [x for x in rs if not x.get("reconciliat")]
        sectiuni.append({
            "categorie": cat, "categorie_eticheta": eticheta, "sursa": sursa,
            "randuri": rs,
            "total_venit_brut": sum(x["venit_brut"] for x in de_adunat),
            "total_cheltuieli": sum(x["cheltuieli_deductibile"] for x in de_adunat),
            "venit_net": sum(x["venit_net"] for x in de_adunat),
        })
    if auto is not None:
        adaugate = [x for sec in sectiuni for x in sec["randuri"] if not x.get("reconciliat")]
        auto["total"] = {"venit_brut": auto["venit_brut"] + sum(x["venit_brut"] for x in adaugate),
                         "cheltuieli_deductibile": auto["cheltuieli_deductibile"] + sum(x["cheltuieli_deductibile"] for x in adaugate),
                         "venit_net": auto["venit_net"] + sum(x["venit_net"] for x in adaugate)}

    return afirmatie(
        "fapt", tip="registru_evidenta_fiscala_pf",
        motiv="Registrul de evidență fiscală pentru persoane fizice, CF art. 68 alin. (8)-(9)",
        temei_completitudine=((
            "anul %d, grupat pe sursă din cadrul categoriei, cum cere art. 3 alin. (3). Rândul activității independente se preia din "
            "registrul de încasări și plăți (încasările din activitate, plățile deductibile) și din inventarul mijloacelor fixe "
            "(amortizarea fiscală a anului) — aceeași bază ca fișa D212. Rândurile înscrise de mână care repetă o sumă preluată se "
            "arată, dar nu se adună a doua oară." % an) if partida_simpla else (
            "toate rândurile înscrise pentru anul %d, grupate pe sursă din cadrul categoriei, cum "
            "cere art. 3 alin. (3). Registrul cuprinde ce s-a înscris." % an)),
        an=an, luna=None, unde=Unde("registru", "evidenta_fiscala_pf"),
        **{
        "varianta": "venituri_pf",
        "temei": TEMEI_PF_CITARE,
        "model_elidat": dict(MODEL_ANEXA1_ELIDAT),
        "categorii": {str(k): v for k, v in (CATEGORII_PARTIDA_SIMPLA if partida_simpla else CATEGORII_VENIT_PF).items()},
        "automat": auto,
        "partida_simpla": partida_simpla,
        "moduri_venit_net": {str(k): v for k, v in MOD_VENIT_NET.items()},
        "sectiuni": sectiuni,
        })


#: [17.5-K62, AC886] Totalizarea pe TRIMESTRU (HG 1/2016 pct. 8: „prin totalizarea acestora pe trimestru si/sau an fiscal”) se construieste
#: dintr-o COMPUNERE TRIMESTRIALA PROPRIE, nu prin rularea formulelor anuale D101 pe trei luni: categoriile contabile din notele validate
#: ale trimestrului (`d101.rulaje_fereastra`, aceeasi baza ca D101), iar ajustarile fiscale (nedeductibile, neimpozabile, deduceri, elemente
#: similare) din registrul ajustarilor, pe trimestrul lor, fiecare cu descrierea ei (`ajustari_fiscale.lista`, numai cele in calcul).
#: „Informatiile din declaratia fiscala” (rezerva legala, pierderea reportata, rezultatul fiscal) raman ANUALE: se stabilesc in D101 si
#: nu se prezinta pe trimestru.
TRIMESTRU_NECONSTRUIT = None
INFORMATII_ANUALE = ("Rezerva legală deductibilă, pierderea fiscală reportată și rezultatul fiscal se stabilesc anual, în D101; pe un "
                     "trimestru sau pe un interval nu se prezintă.")

def poate_totaliza(totalizare):
    """`(da, motiv)` — se poate produce registrul pe totalizarea ceruta?

    Extrasa din `registru_profit` dupa ce RED-proof-ul a aratat ca proba de acolo era pe FORMA
    («functia contine un raise»), iar functia mai avea unul, pentru totalizarea necunoscuta: mutatia
    care stergea refuzul trecea verde. O decizie care se poate chema direct se poate si proba direct.
    """
    if totalizare not in TOTALIZARI:
        raise ValueError("totalizare necunoscută %r; norma admite: %s"
                         % (totalizare, ", ".join(TOTALIZARI)))
    return True, None


def refuz_totalizare(an, totalizare, motiv=None):
    """Refuzul, ca AFIRMAtIE. `eroare` e obligatorie la `verificare_rupta` fiindca fara ea nimeni nu
    poate incepe s-o repare — aici spune exact ce lipseste: o compunere trimestriala proprie."""
    _da, motiv_nomenclator = poate_totaliza(totalizare)
    motiv = motiv or motiv_nomenclator or "totalizarea cerută nu se poate întocmi pe datele firmei"
    return afirmatie(
        "verificare_rupta", tip="registru_evidenta_fiscala_profit",
        motiv="Registrul de evidență fiscală nu se poate întocmi pe totalizarea cerută",
        eroare=motiv,
        an=an, luna=None, unde=Unde("registru", "evidenta_fiscala_profit"),
        **{"varianta": "profit", "totalizare": totalizare, "temei": str(TEMEI_PROFIT),
           "totalizari_admise": list(TOTALIZARI)})


def registru_profit(conn, schema, an, totalizare="an"):
    """Registrul variantei PROFIT, ca afirmatie, pe datele firmei.

    Trece prin `d101.genereaza` — acelasi drum din care iese declaratia, inclusiv portile lui de
    reconciliere. Costa mai mult decat un calcul propriu si CADE cand cade si D101; amandoua sunt
    intentionate: un registru care se construieste cand declaratia nu se poate genera ar afirma
    despre un an ceva ce nu se poate depune.
    """
    from core import d101 as _d
    from core.common import Perioada
    poate_totaliza(totalizare)   # nomenclatorul închis (refuză totalizarea inventată)
    if totalizare == "trimestru":
        # [17.5-K62, AC886] trimestrul NU trece prin formulele anuale D101: are compunerea lui (`registru_profit_perioada`)
        raise RegistruNeconstruibil("Pe trimestru, registrul se compune din datele trimestrului (registru_profit_perioada), nu din "
                                    "formulele anuale ale D101.", motiv="trimestru_compunere_proprie", temei=str(TEMEI_PROFIT))
    _xml, rez = _d.genereaza(conn, schema, Perioada(an))
    P = rez.P
    corp = compune_profit(P, totalizare, perioada=str(an))
    return afirmatie(
        "fapt", tip="registru_evidenta_fiscala_profit",
        motiv="Registrul de evidență fiscală (impozit pe profit), art. 19 alin. (7) din Codul fiscal",
        temei_completitudine=(
            "cele opt categorii pe care le enumeră HG 1/2016 pct. 8, compuse din **aceleași câmpuri "
            "din care iese D101** pe anul %d — nu dintr-un al doilea calcul. **Ce nu acoperă:** "
            "desfacerea pe natură economică dincolo de câmpul D101; norma o cere, iar aici fiecare "
            "categorie se oprește la rândul de declarație." % an),
        an=an, luna=None, unde=Unde("registru", "evidenta_fiscala_profit"),
        **{
        "varianta": "profit",
        "temei": str(TEMEI_PROFIT),
        "totalizari_admise": list(TOTALIZARI),
        "corp": corp,
        })


#: [17.5-K62, AC886] grupa ajustărilor fiscale (`ajustari_fiscale.RANDURI`) -> categoria registrului
GRUPA_CATEGORIE = {"neimpozabile": "venituri_neimpozabile", "deduceri": "deduceri_fiscale", "nedeductibile": "cheltuieli_nedeductibile"}


def compune_interval(conn, schema, an, inceput, sfarsit, trimestre, eticheta):
    """[17.5-K62, AC886] Registrul variantei PROFIT pe un trimestru sau pe un interval al anului [inceput, sfarsit] (inclusiv): aceleași opt
    categorii, din notele validate ale intervalului și din ajustările fiscale ale trimestrelor lui (fiecare ajustare numită separat, cu
    descrierea ei, o singură dată). -> {totalizare, perioada, de, pana, sectiuni, ajustari}."""
    import datetime as _dt
    import psycopg2.extras as _E
    from core import ajustari_fiscale as _aj, d101 as _d101
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        bc = _d101.rulaje_fereastra(cur, schema, inceput, sfarsit + _dt.timedelta(days=1))
        ajustari = [a for a in _aj.lista(cur, schema, an) if a["in_calcul"] and a["trim"] in trimestre]
    scrise = {a["rand"] for a in ajustari}
    din_conturi = [{"rand": k, "eticheta": _aj.RANDURI[k][0], "descriere": "din " + _aj.DIN_CONTURI[k][1], "suma": str(v), "trim": None}
                   for k, v in _aj.din_conturi(bc).items() if k not in scrise]
    toate = ajustari + din_conturi
    valori = {"venituri_contabile": [("P1", bc["ven_expl"]), ("P4", bc["ven_fin"])],
              "cheltuieli_contabile": [("P2", bc["chelt_expl"]), ("P5", bc["chelt_fin"])]}
    for cod, _e, _t, campuri in CATEGORII_PROFIT:
        if cod in valori or cod == "informatii_din_declaratie":
            continue
        grupa = next((g for g, c in GRUPA_CATEGORIE.items() if c == cod), None)
        rand_similar = {"elemente_similare_venituri": "P8", "elemente_similare_cheltuieli": "P9"}.get(cod)
        valori[cod] = [(c, sum((Decimal(str(a["suma"])) for a in toate
                                if a["rand"] == c and (_aj.RANDURI.get(a["rand"], ("", ""))[1] == grupa or a["rand"] == rand_similar)),
                               Decimal(0))) for c in campuri]
    sectiuni = []
    for cod, eticheta_cat, temei, campuri in CATEGORII_PROFIT:
        if cod == "informatii_din_declaratie":
            sectiuni.append({"cod": cod, "eticheta": eticheta_cat, "temei": temei, "randuri": [], "total": None, "nota": INFORMATII_ANUALE})
            continue
        randuri = [{"camp": c, "valoare": float(v)} for c, v in valori[cod]]
        sectiuni.append({"cod": cod, "eticheta": eticheta_cat, "temei": temei, "randuri": randuri,
                         "total": float(sum((Decimal(str(r["valoare"])) for r in randuri), Decimal(0)))})
    return {"totalizare": "trimestru" if len(trimestre) == 1 else "interval", "perioada": eticheta, "de": inceput.isoformat(),
            "pana": sfarsit.isoformat(), "sectiuni": sectiuni,
            "ajustari": [{"rand": a["rand"], "eticheta": a.get("eticheta") or _aj.RANDURI.get(a["rand"], (a["rand"],))[0],
                          "descriere": a.get("descriere") or "", "suma": str(a["suma"]), "trim": a.get("trim")} for a in toate]}


def acoperire_an(conn, schema, an):
    """[17.5-K62, AC886] Anul acoperit de evidență: None când anul e întreg în iConta.eu (sau rulajele dinainte de preluare au fost
    importate); altfel {"de", "pana"} intervalul acoperit (de după data preluării până la 31.12) și {"lipsa_de", "lipsa_pana"} — perioada
    fără rulaje (de la 1 ianuarie sau de la înființare, până la data preluării)."""
    import datetime as _dt
    import psycopg2.extras as _E
    from core import bilant_api as _ba, rulaje_preluate as _rp
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        ref = _ba.data_soldurilor(cur, schema)
        infiintare = _ba.data_infiintare(cur, schema)
        if ref is None or ref.year != int(an) or _rp.are_rulaje(cur, schema, an):
            return None
    inceput = max(_dt.date(int(an), 1, 1), infiintare or _dt.date(int(an), 1, 1))
    if ref < inceput:
        return None
    return {"de": ref + _dt.timedelta(days=1), "pana": _dt.date(int(an), 12, 31), "lipsa_de": inceput, "lipsa_pana": ref}


def registru_profit_perioada(conn, schema, an, totalizare="an", trim=None):
    """[17.5-K62, AC886] Registrul variantei PROFIT pe perioada aleasă: trimestrul `trim` (compunerea trimestrială proprie) sau anul.
    Anul cu preluare incompletă (rulajele dinainte de preluare lipsesc) NU se prezintă ca an complet: se întoarce situația pe intervalul
    acoperit, cu perioada lipsă numită (`incomplet`); D101 pe acel an rămâne refuzat de generatorul lui. Anul întreg -> `registru_profit`."""
    import datetime as _dt
    from core.pdf_util import data_ro
    if totalizare not in TOTALIZARI:
        raise ValueError("totalizare necunoscută %r; norma admite: %s" % (totalizare, ", ".join(TOTALIZARI)))
    if totalizare == "trimestru":
        if trim not in (1, 2, 3, 4):
            raise ValueError("Alege trimestrul (1–4).")
        inceput = _dt.date(int(an), 3 * trim - 2, 1)
        sfarsit = (_dt.date(int(an) + (trim == 4), (3 * trim) % 12 + 1, 1) - _dt.timedelta(days=1))
        acop = acoperire_an(conn, schema, an)
        if acop and inceput <= acop["lipsa_pana"]:
            raise RegistruNeconstruibil("Trimestrul %d/%d cuprinde zile dinaintea preluării (%s – %s), fără rulaje în evidență: alege un "
                                        "trimestru de după preluare sau importă rulajele (Import date › Solduri inițiale)."
                                        % (trim, an, data_ro(acop["lipsa_de"]), data_ro(acop["lipsa_pana"])), motiv="trimestru_inainte_de_preluare",
                                        temei=str(TEMEI_PROFIT))
        corp = compune_interval(conn, schema, int(an), inceput, sfarsit, (trim,), "T%d/%d" % (trim, an))
        return afirmatie(
            "fapt", tip="registru_evidenta_fiscala_profit",
            motiv="Registrul de evidență fiscală (impozit pe profit), art. 19 alin. (7) din Codul fiscal, totalizat pe trimestru",
            temei_completitudine=("trimestrul %d/%d (%s – %s): categoriile contabile din notele validate ale trimestrului și ajustările fiscale "
                                  "ale trimestrului, fiecare numită; informațiile din declarație rămân anuale (D101)."
                                  % (trim, an, data_ro(inceput), data_ro(sfarsit))),
            an=an, luna=None, unde=Unde("registru", "evidenta_fiscala_profit"),
            **{"varianta": "profit", "temei": str(TEMEI_PROFIT), "totalizari_admise": list(TOTALIZARI), "corp": corp, "trim": trim})
    acop = acoperire_an(conn, schema, an)
    if not acop:
        return registru_profit(conn, schema, an, "an")
    trimestre = tuple(q for q in (1, 2, 3, 4) if _dt.date(int(an), 3 * q, 1) >= _dt.date(acop["de"].year, acop["de"].month, 1))
    corp = compune_interval(conn, schema, int(an), acop["de"], acop["pana"], trimestre,
                            "%s – %s" % (data_ro(acop["de"]), data_ro(acop["pana"])))
    return afirmatie(
        "fapt", tip="registru_evidenta_fiscala_profit",
        motiv="Registrul de evidență fiscală pe intervalul acoperit de evidență, nu pe anul întreg",
        temei_completitudine=("anul %d e incomplet în evidență: rulajele de la %s până la %s lipsesc (preluare fără rulajele anului). Situația "
                              "de mai jos cuprinde numai intervalul acoperit, %s – %s; nu e registrul anului și nu se confruntă cu D101."
                              % (an, data_ro(acop["lipsa_de"]), data_ro(acop["lipsa_pana"]), data_ro(acop["de"]), data_ro(acop["pana"]))),
        an=an, luna=None, unde=Unde("registru", "evidenta_fiscala_profit"),
        **{"varianta": "profit", "temei": str(TEMEI_PROFIT), "totalizari_admise": list(TOTALIZARI), "corp": corp,
           "incomplet": {"acoperit_de": acop["de"].isoformat(), "acoperit_pana": acop["pana"].isoformat(),
                         "lipsa_de": acop["lipsa_de"].isoformat(), "lipsa_pana": acop["lipsa_pana"].isoformat(),
                         # trimestrele (totalizarea normei): complete = întregi după preluare; incomplete = cu zile fără rulaje
                         "trimestre_complete": [q for q in trimestre if _dt.date(int(an), 3 * q - 2, 1) >= acop["de"]],
                         "trimestre_incomplete": [q for q in (1, 2, 3, 4) if _dt.date(int(an), 3 * q - 2, 1) < acop["de"]]}})
