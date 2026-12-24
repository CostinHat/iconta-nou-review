# -*- coding: utf-8 -*-
"""D112 - generator VALIDAT DUKIntegrator (portat din monolit /opt/iconta 04.07.2026).
Include CM: asiguratB3 + asiguratD + angajatorC2 (OUG 158/2005).
pull() citeste salariati + concedii_medicale din schema tenantului.

CONTRACT UNIFORM A1 — pasul D1 EXECUTAT 06.10.2026 (lotul 07.10) (decizia Costin 04.10: „la prima modificare reala a fisierului, in
acelasi commit”; declansat de ziua de diminuare): pull(conn, schema, perioada) -> erori_generare(prof) ->
calcul_d112(prof, salariati, an, luna) -> build_xml(calc) -> genereaza(conn, schema, perioada). Extragerea s-a probat prin
XML identic byte cu byte pe toate testele care genereaza D112 (DECIZII 06.10.2026, lotul 07.10)."""

#: [07.09.2026] denumirea OFICIALA (cu diacritice) - se afiseaza pe ecranul public,
#: derivata de scripts/genereaza_declaratii_lista.py. Corectura ORTOGRAFICA peste
#: denumirea deja consemnata in modul; NU o re-verificare la ANAF.
DENUMIRE_OFICIALA = 'Declarație privind obligațiile de plată a contribuțiilor sociale, impozitului pe venit și evidența nominală a persoanelor asigurate'

from core.common import text_anaf as _t, cere_coloane_cursor, LIMITE_TEXT_ANAF as _LIM  # limite text per-camp (03.08.2026)
from core.common import cate as _cate
from dataclasses import dataclass, field
from core.cache_declarat import Declaratie as _Dec
import re
from core import scadente as _scad
from core import pontaj as _pontaj
from core import perioada as _per
from core import beneficii_api as _ben
from core.pdf_util import bani
import os as _os
from core.identitate import valideaza_cnp as _vcnp_id, valideaza_cui as _vcui_id  # T1: checksum CUI/CNP pre-DUK (read-only)

_D112_XSD = _os.path.join(_os.path.dirname(__file__), "..", "anaf_surse", "d112_06082026.xsd")
_ENUM_XSD_CACHE = {}
_ENUM_XSD_CACHE_DECLARATIE = _Dec(
    rol="valorile enumerate ale unui `xs:simpleType` din XSD-ul D112, ca să nu se reia căutarea cu "
        "expresie regulată prin tot XSD-ul la fiecare verificare de CAEN sau de nomenclator",
    sursa="anaf_surse/d112_06082026.xsd — artefact ADUS, cu amprentă în registrul de proveniență; "
          "nimic din aplicație nu-l scrie",
    motiv="`re.search` peste textul întreg al XSD-ului, pe calea unei validări",
    invalidare="la repornirea procesului. Un XSD nou de la ANAF intră ca FIȘIER NOU, cu alt nume "
               "și altă amprentă, deci nu poate schimba răspunsul cheii vechi — cache-ul nu are "
               "cum să rămână în urma unei surse care nu se modifică în loc",
    dovada="core/test_cache_declarat.py::test_enum_xsd_se_reconstruieste_identic",
)
from core import nomenclator_cm as _ncm
from core import repo_d112 as _repo


@dataclass
class ObligatieD112:
    """Un rand `angajatorA` — creanta care pleaca la buget. Aceeasi forma ca la D100."""
    cod_oblig: str
    cod_bugetar: str
    datorat: int


@dataclass
class AsiguratD112:
    """Contributiile UNUI asigurat, exact cifrele care intra in XML pentru el.

    CNP-ul NU e aici, si e o alegere: componentele cerute de lista 5 raspund la „din ce e facuta
    cifra", iar CNP-ul nu compune nicio suma. Iar `coada_api.randuri_din_res` serializeaza obiectul
    asta in `public.declaratii_depuse.randuri` — deci ce se pune aici se si PASTREAZA. LIMITA
    DECLARATA: cine cauta asiguratul dupa CNP nu-l gaseste din componente; il gaseste in statul de
    plata, unde ii e locul.
    """
    nume: str
    brut: int
    baza_cas: int
    cas: int
    cass: int
    impozit: int


@dataclass
class RezultatD112:
    """[R105, 30.08.2026] Obiectul de rezultat pe care D112 nu l-a avut niciodata.

    DE CE ACUM. Pana azi `_d112_genereaza` intorcea `(xml, avertismente)` — un sir si o lista de
    texte. Consecinta masurata la 1c: din cele noua declaratii, D112 era SINGURA care nu-si putea
    desface cifra, fiindca nu exista nimic structurat de citit; pozitiile se scriau in XML si nu mai
    existau nicaieri dupa aceea.

    DECIZIA CARE SE ANULEAZA, cu locul ei: `coada_api.randuri_din_res` scria, din 22.07.2026, ca
    refactorizarea „e o decizie de arhitectura pe modulul validat DUK (F181), NU se face aici".
    Amanarea era corecta atunci — avea si conditie, si loc. Costin a dat decizia pe 30.08.2026:
    *„R105: motorul se schimba."* Deci nu se ocoleste, se schimba.

    DOUA EFECTE care nu sunt evidente si se scriu:
      1. `main.py` citea `getattr(res, "avertismente", None)` — pe o LISTA, asta da `None`. Deci
         avertismentele D112 se calculau si **se aruncau**. De acum ajung la contabil.
      2. `randuri_din_res` intoarce `None` pe ce nu e dataclass. De acum D112 isi persista randurile
         in `public.declaratii_depuse.randuri`, ca celelalte.
    """
    an: int
    luna: int
    prof: dict = field(default_factory=dict)
    obligatii: list = field(default_factory=list)
    asigurati: list = field(default_factory=list)
    total_plata_a: int = 0
    avertismente: list = field(default_factory=list)
    # [08.10.2026, decizia Costin V5] „Rezumatele corecte (ex. D112, D394) apar în caseta galbenă «Avertisment». Un rezumat nu e
    # avertisment.” Sinteza cifrelor stă pe canalul ei.
    sinteza: list = field(default_factory=list)
    # [lotul 11, C77] rectificativa: `core.rectificativa.aplica` (d_rec în XML, textul de pe ecran, depunerea pe care s-a sprijinit)
    d_rec: int = 0
    rectificativa: object = None
    depunere_anterioara_nr: object = None
    # [17.5-K61, AC856] salariații cu CIM fără nicio zi lucrătoare rămasă în lună, cu alegerea confirmată (sau None) și istoricul ei
    cim_fara_zile: list = field(default_factory=list)


def _cod_boala_acceptat(cod):
    """Poarta pe care o probeaza garda `core/test_cod_boala_nomenclator.py`. Sursa e NOMENCLATORUL,
    nu enumerarea XSD - vezi motivul la locul folosirii."""
    return _ncm.accepta(cod)


#: [P5 val 3, 11.09.2026] XSD-ul se citeste ODATA, la INCARCAREA modulului — nu pe calea cererii.
#: Forma dinainte il deschidea lenes, la primul apel, iar acel prim apel putea cadea in interiorul
#: unei rute care tinea o conexiune din pool. Fisierul e in repo, are cativa zeci de KB si nu se
#: schimba in timpul unui proces. Pe lipsa lui, `_XSD_TEXT` ramane gol si fiecare `_enum_xsd`
#: intoarce multime goala — exact fallback-ul de dinainte, pastrat.
try:
    with open(_D112_XSD, encoding="utf-8") as _fh_xsd:
        _XSD_TEXT = _fh_xsd.read()
except Exception:      # noqa: BLE001 — lipsa fisierului NU opreste modulul, ca si pana acum
    _XSD_TEXT = ""


def _enum_xsd(tip):
    """Valorile enumerate ale unui xs:simpleType din XSD-ul D112 (anaf_surse/d112_06082026.xsd,
    autoritatea in-repo pt nomenclatoarele inchise). Extrage <xs:enumeration value=...> din blocul
    simpleType; cache la prima citire. La lipsa fisierului intoarce set gol (caller-ul cade pe fallback)."""
    if tip in _ENUM_XSD_CACHE:
        return _ENUM_XSD_CACHE[tip]
    vals = set()
    _m = re.search(r'<xs:simpleType name="%s">(.*?)</xs:simpleType>' % re.escape(tip),
                   _XSD_TEXT, re.S) if _XSD_TEXT else None
    if _m:
        vals = set(re.findall(r'<xs:enumeration value="([^"]*)"', _m.group(1)))
    _ENUM_XSD_CACHE[tip] = vals
    return vals

def caen_in_nomenclator(caen):
    """[Q1] True daca CAEN-ul e acceptat de D112 (enumerare inchisa Str_caenListSType). Gol ->
    True (lipsa CAEN e camp obligatoriu, alt tip de problema, nu 'prezent-dar-invalid'). [lotul 10, 427] '0000' nu mai e
    sentinela de lipsa a generatorului: scris de om, e un cod in afara nomenclatorului, ca oricare altul. Folosit de
    ecranul Date firma ca sa NU pretinda 'toate declaratiile se pot genera' cand CAEN-ul ar face D112
    respins de ANAF. Aceeasi regula ca poarta din genereaza - o singura sursa a nomenclatorului."""
    caen_f = str(caen or "").strip()
    if not caen_f:
        return True
    _caene = _enum_xsd("Str_caenListSType")
    return (caen_f in _caene) if _caene else (len(caen_f) == 4 and caen_f not in ("0000", "9999"))

def _nzl(an, luna):
    # Zile lucratoare din luna, FARA sarbatori legale (OUG 158/2005 art.10). Sursa UNICA
    # scadente.zile_lucratoare_luna - inainte erau tabele hardcodate _D112_NZL_2025/2026
    # (corecte, dar a doua sursa de adevar + drift pe 2027+) SI un weekday<5 gresit.
    return _scad.zile_lucratoare_luna(an, luna)

def _sal_minim(an, luna):
    """Salariul minim brut pe economie, din registrul unic de cote.

    29.07.2026: era hardcodat aici (4050/4325 + fallback 4325 pentru 2027+), desi
    common.COTE il tine cu perioada si temei (HG 1510/2024, HG 146/2026). A doua sursa de
    adevar: la urmatoarea majorare se schimba in doua locuri, iar fallback-ul ar fi dat
    tacit o valoare care nu mai e a nimanui.

    Registrul RIDICA daca nu exista valoare pentru data ceruta - preferabil unei cifre
    plauzibile si gresite intr-o declaratie depusa la ANAF."""
    from datetime import date as _date
    from core.common import salariu_minim_luna
    valoare, _temei = salariu_minim_luna(_date(an, luna, 1))  # [#12] art.77(3): cea mai mica din luna
    return int(valoare)
_D112_NS = "mfp:anaf:dgti:declaratie_unica:declaratie:v7"
def _cm_media6(brut, data_ang, an, luna):  # cm_media6_v1
    """Media zilnica reala pe ultimele 6 luni (OUG 158). Returneaza (d17, d18, media).
    Presupune brut constant pe ferestra (istoric variabil/mariri -> deferat)."""
    from core.numere import numar_fiscal
    brut = float(numar_fiscal(brut, "brut concediu medical"))
    ay = al = None
    if data_ang:
        try:
            _p = str(data_ang)[:10].split("-")
            ay, al = int(_p[0]), int(_p[1])
        except Exception:
            ay = al = None
    d17 = 0.0
    d18 = 0
    cap = 0
    for k in range(1, 7):
        m = luna - k
        y = an
        while m <= 0:
            m += 12
            y -= 1
        if ay is not None and (y, m) < (ay, al):
            continue
        d17 += brut
        d18 += _nzl(y, m)
        cap += 12 * _sal_minim(y, m)
    if d18 <= 0:
        d17 = brut
        d18 = 21
    if cap and d17 > cap:
        d17 = float(cap)
    media = round(d17 / d18, 2) if d18 else 0.0  # round-ok: medie (rație), nu suma persistata
    return round(d17, 2), d18, media  # round-ok: d17 = suma de brute deja la 2 zecimale (no-op)
_D112_CASA = {
    "bucuresti": "_B", "alba": "AB", "arad": "AR", "arges": "AG", "bacau": "BC", "bihor": "BH",
    "bistrita-nasaud": "BN", "bistrita nasaud": "BN", "botosani": "BT", "brasov": "BV", "braila": "BR",
    "buzau": "BZ", "caras-severin": "CS", "caras severin": "CS", "cluj": "CJ", "constanta": "CT",
    "covasna": "CV", "calarasi": "CL", "dambovita": "DB", "dolj": "DJ", "galati": "GL", "giurgiu": "GR",
    "gorj": "GJ", "harghita": "HR", "hunedoara": "HD", "ialomita": "IL", "iasi": "IS", "ilfov": "IF",
    "maramures": "MM", "mehedinti": "MH", "mures": "MS", "neamt": "NT", "olt": "OT", "prahova": "PH",
    "satu mare": "SM", "satu-mare": "SM", "salaj": "SJ", "sibiu": "SB", "suceava": "SV", "teleorman": "TR",
    "timis": "TM", "tulcea": "TL", "vaslui": "VS", "valcea": "VL", "vrancea": "VN",
}
def _d112esc(v):
    s = "" if v is None else str(v)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&apos;"))
def _d112_casa(judet):
    j = (judet or "").strip().lower()
    j = (j.replace("\u0103", "a").replace("\u00e2", "a").replace("\u00ee", "i")
          .replace("\u015f", "s").replace("\u0219", "s").replace("\u0163", "t").replace("\u021b", "t"))
    return _D112_CASA.get(j, "_B")
# [lotul 11, C92] codul certificatului -> (atributul D112, ce e, eticheta câmpului de pe ecran). Câmpul e `concedii_medicale.cod_urgenta`
# (`flux_concediu.js`, `CAMP_URGENTA`, aceleași coduri); structura D112: D_11 „D_9 =06”, D_12 „D_9= (05,51)”, D_13 „D_9 = 10”.
#: [C97] motivul exceptării de la contribuția minimă (secțiunea E, pct.12 din instrucțiunile D112, OPANAF 605/2026 anexa 2): „"4" - pentru
#: persoana fizică prevăzută la art.146 alin. (5^7) lit.d) din Codul fiscal, respectiv, pentru salariaţii care au calitatea de pensionari
#: pentru limită de vârstă în sistemul public de pensii” — de aici se deduce B1_2 „Pensionar”.
MOTIV_EXCEPTARE_PENSIONAR = 4

_CAMP_COD_CM = {
    "06": ("D_11", "codul de urgență medico-chirurgicală", "Cod urgență medico-chirurgicală"),
    "05": ("D_12", "codul bolii infecto-contagioase", "Cod boală infecto-contagioasă"),
    "51": ("D_12", "codul bolii infecto-contagioase", "Cod boală infecto-contagioasă"),
    "10": ("D_13", "numărul avizului medicului expert", "Numărul avizului medicului expert"),
}


def _dec_pt(x):
    from decimal import Decimal
    return Decimal(str(x or 0))


def _venituri_adaugate(s):
    """[retest 07.10 seara, S1] Veniturile din salarii PESTE salariul lucrat, declarate în brut (B1_sal2, E3_8) și în baza
    contributivă (B2_5 / B4_7, deci și B1_5 / B1_10 / B4_3): excesul de tichete de vacanță [D3], partea taxabilă a cadoului, elementele variabile (prime,
    sporuri, ore suplimentare — CF art.76 alin.(1)). O SINGURĂ definiție pentru ambele (înainte, două rânduri care adunau
    aceleași componente separat), aceeași cu `salarizare.calcul_salariu` (`b_imp`)."""
    # [lotul 13, 670 b] + excedentul de diurnă (CF art.76 alin.(2) lit.k; bazele: art.139 alin.(1) lit.j, art.157 alin.(1) lit.m, art.220^4
    # alin.(1) lit.h) — `core/diurna_salariat.py`
    return (_d112int(s.get("exces_vacanta", 0)) + _d112int(s.get("e83_cadou", 0)) + _d112int(s.get("elemente_variabile", 0))
            + _d112int(s.get("exces_diurna", 0)))


def _d112int(x):
    """Rotunjire ARITMETICA (nu bancara): daca partea zecimala >= 0.5, se adauga 1
    - regula explicita din ANAF structura D112 v7 (anaf_surse/structura_D112_0726_030826.txt) ("Contributiile se rotunjesc
    aritmetic"). round() din Python foloseste rotunjire bancara (half-to-even:
    112.5 -> 112), care contrazice regula ANAF (112.5 -> 113) - dovedit prin
    validator: CAM calculat 112, cerut 113 (DUK regula A91b)."""
    from decimal import Decimal, ROUND_HALF_UP
    from core.numere import numar_fiscal
    # MASCA SCOASA 27.07.2026: `except: return 0` facea ca o valoare stricata sa
    # devina tacit 0 lei in declaratie. Rotunjirea ramane NESCHIMBATA (aritmetica).
    return int(numar_fiscal(x, "D112").quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _sectiunea_e(s, bimp_cm, bazac, cas_sal, cass_sal, cas, cass):
    """[lotul 11, deficiența 453] Cifrele secțiunii E (impozitul) pentru un asigurat (E3_3=1 / E1 la funcția de bază, 2 / E2 în afara ei — C90), din ACELEAȘI sume din
    care iese impozitul declarat (E3_15) — deducerea vine din `salarizare.deducere_personala`, rotunjită la leu acolo (sursa unică,
    aceeași cifră pe fluturaș).

    Până la 22.10.2026 secțiunea declara deducerea 0 (E1_4="0", E3_12 lipsă) și punea în rândurile ei alte cifre: E3_9 / E1_2
    („Contribuții sociale obligatorii”) primeau BAZA CAS, iar E3_14 / E1_6 („Venit baza de calcul al impozitului”) primeau IMPOZITUL.
    TEMEI: OPANAF 605/2026 anexa 1.2 (instrucțiunile D112), secțiunea E: „Rândul 2 «Contribuţii sociale obligatorii» — se completează
    cu suma totală reprezentând contribuţii sociale obligatorii datorate potrivit legii”; „Rândul 4 «Deducere personală, din care:» —
    se completează cu suma reprezentând deduceri personale acordate persoanei fizice, potrivit legii”; „Rândul 6 «Venit bază de calcul
    al impozitului» — se completează cu suma reprezentând diferenţa dintre venitul net din salarii, calculat prin deducerea din venitul
    brut a contribuţiilor sociale obligatorii aferente unei luni şi alte deduceri, potrivit legii, cum sunt: deducerea personală
    acordată pentru luna respectivă”. Structura D112 (`anaf_surse/d112_struct_anaf.txt`): E3_12=E3_121+E3_122,
    E3_122=E3_1221+E3_1222, E1_3=max(E3_11), E1_4=E1_41+E1_42, E1_41=ΣE3_121, E1_6=ΣE3_14 (pentru E3_3=1).

    `bimp_cm` = baza salariului calculată în ramura cu concediu medical (None în afara ei); altfel baza vine din calcul
    (`baza_impozabila`, rotunjită la leu după HG 1/2016 Titlul IV pct.4). Biletele de valoare au baza lor (`baza_impozabila_tichete`),
    inclusă în impozitul declarat, deci și în E3_14."""
    # [lotul 11, C90] E3_3 din funcția de bază a salariatului (până la 22.10.2026 build_xml scria E3_3="1" fix). Structura D112, E3_3:
    # „=1, pentru functia de baza / =2, pentru venit in afara functiei de baza”; E3_11 / E3_12 / E3_1221 / E3_1222 / E3_13: „Daca E3_3=1
    # atunci … >=0 / Altfel … =0”; sumele merg în E1 „pentru E3_3=1” sau în E2 „pentru E3_3=2”. CF art.77 alin.(1): deducerea „numai pentru
    # veniturile din salarii la locul unde se află funcția de bază” -> în afara ei deducerea și persoanele în întreținere sunt 0.
    functie_baza = s.get("functie_baza", True) is not False
    ded = _d112int(s.get("deducere") or 0) if functie_baza else 0
    tineri = _d112int(s.get("deducere_tineri") or 0) if functie_baza else 0
    copii = _d112int(s.get("deducere_copii") or 0) if functie_baza else 0
    baza_ded = (_d112int(s["deducere_baza"]) if s.get("deducere_baza") is not None else max(ded - tineri - copii, 0)) if functie_baza else 0
    if bimp_cm is not None:
        baza_sal = _d112int(bimp_cm)
    elif s.get("baza_impozabila") is not None:
        baza_sal = _d112int(s["baza_impozabila"])
    else:   # salariat construit fără calcul (apelanți direcți ai lui calcul_d112): definiția rândului 6, pe sumele declarate
        baza_sal = max(bazac - cas_sal - cass_sal - ded, 0)
    return {"e3_3": 1 if functie_baza else 2, "contributii": int(cas) + int(cass),
            "persoane": int(s.get("persoane_intretinere") or 0) if functie_baza else 0,
            "ded": baza_ded + tineri + copii, "ded_baza": baza_ded, "ded_supl": tineri + copii,
            "ded_tineri": tineri, "ded_copii": copii,
            "baza_imp": baza_sal + _d112int(s.get("baza_impozabila_tichete") or 0)}


def _c2_rd11(cod, cod_boala, data_acordare):
    """[17.5-A5, AC648] Certificatul intră în Rd.1.1 al secțiunii C2 („Incapacitate temporară urmare a unei boli infectocontagioase pentru
    care se impune măsura izolării”, C2_111–C2_116)? Structura D112 (anaf_surse/d112_struct_anaf.txt, câmpurile 40a–45a), verbatim:
    „(D_9=05 si D_12=35 si (D_5<=02.11.2020 sau D_5>=24.10.2023)) sau (D_9=51 si D_5>=30.10.2020)”; D_5 = data acordării.
    Rd.1.1 e subrând al Rd.1 (cazul rămâne și în C2_11–C2_16). `data_acordare` „ZZ.LL.AAAA” sau „AAAA-LL-ZZ”; necitibilă -> False."""
    import datetime as _dt
    c = str(cod or "01").zfill(2)
    if c not in ("05", "51"):
        return False
    s = str(data_acordare or "").strip()
    try:
        d = _dt.datetime.strptime(s, "%d.%m.%Y").date() if "." in s else _dt.date.fromisoformat(s[:10])
    except ValueError:
        return False
    if c == "05":
        return str(cod_boala or "").strip().lstrip("0") == "35" and (d <= _dt.date(2020, 11, 2) or d >= _dt.date(2023, 10, 24))
    return d >= _dt.date(2020, 10, 30)


def _d112_data(s):
    """ISO 'AAAA-LL-ZZ' -> 'ZZ.LL.AAAA'. Daca nu se potriveste, intoarce ca atare."""
    s = (s or "").strip()
    p = s.split("-")
    if len(p) == 3 and len(p[0]) == 4:
        return "%s.%s.%s" % (p[2], p[1], p[0])
    return s
@dataclass
class CalculD112:
    """[D1, lotul 07.10, 06.10.2026] Ce intoarce `calcul_d112` si citeste `build_xml` (contractul uniform A1).

    `rezultat` e obiectul care se PERSISTA (`coada_api.randuri_din_res` il serializeaza in
    `public.declaratii_depuse.randuri`) — de aceea detaliul XML sta ALATURI, nu in el: `asigurati_xml` poarta
    CNP-uri (si CNP-ul persoanei ingrijite), pe care `AsiguratD112` le exclude deliberat."""
    rezultat: RezultatD112
    antet: dict
    asigurati_xml: list
    c2: dict | None = None
    contracte: dict = field(default_factory=dict)
    c3: dict | None = None   # [17.5-Z4, AC891] accidentele de muncă confirmate (angajatorC3)


def _accidente_confirmate(cur, schema):
    """[17.5-Z4, AC891] id-urile certificatelor firmei cu avizul accidentului (public.cm_avize, cheia tenant_id + concediu_id)."""
    cur.execute("SELECT a.concediu_id AS id FROM public.cm_avize a JOIN public.tenants t ON t.id = a.tenant_id "
                "WHERE t.schema_name = %s", (schema,))
    return {(r["id"] if isinstance(r, dict) else r[0]) for r in cur.fetchall()}


def calcul_d112(prof, salariati, an, luna, contracte=()):
    """D112: structura + angajator (impozit + CAS/CASS/CAM + C1) + asigurat grup B
    (contributii) + E1 (agregat impozit) + E3 (impozit). Intoarce `CalculD112`; XML-ul il scrie `build_xml`.
    Refuzurile (CUI/CAEN/CNP/certificat invalid) raman AICI, inainte de orice XML."""
    import re
    from core import salarizare as _sz
    from datetime import date as _d112date
    ref = _d112date(an, luna, 1)
    # [baze contributii] cotele salariale PERIOD-AWARE din COTE (nu literale): CAS CF art.138, CASS art.156,
    # impozit art.78, CAM art.220^3 (cota 2.25%). Valori 25/10/10/2.25% verificate la sursa (anaf_surse/cod_fiscal).
    from core.common import cota as _cota112
    _cota_cas = float(_cota112("cas", ref)[0]); _cota_cass = float(_cota112("cass", ref)[0])
    _cota_imp = float(_cota112("impozit_venit", ref)[0]); _cota_cam = float(_cota112("cam", ref)[0])
    av = []
    nzl = _nzl(an, luna)
    perioada = "%02d.%04d" % (luna, an)
    cui_f = re.sub(r"\D", "", (prof.get("cui") or ""))
    den_f = prof.get("nume") or ""
    # [lotul 10, deficiența 427] fără „or "0000"”: CAEN-ul lipsă OPREȘTE D112 (`erori_generare`), nu pleacă un cod inventat
    caen_f = re.sub(r"\D", "", (prof.get("caen") or ""))
    casa_ang = _d112_casa(prof.get("judet"))
    # nume_declar/prenume_declar: campul asteapta NUMELE PERSOANEI care depune, nu
    # denumirea firmei. Fallback-ul pe den_f (cand declarant_nume lipseste din profil)
    # putea depasi limita de 75 caractere a validatorului ANAF - dovedit 15.07.2026:
    # "nume_declar: sir mai lung de 75 caractere" pe o denumire de cabinet de 117.
    # Trunchiem defensiv la 74 (sub limita), pentru orice firma cu denumire lunga -
    # solutia corecta ramane completarea declarant_nume in profil (ecranul Date firma).
    # [:74] local inlocuit cu _t (common.text_anaf) - aceeasi regula, un singur loc.
    # [C69] fără implicit („ADMINISTRATOR” / „-”): `erori_declarant` blochează lipsa înainte de build_xml (genereaza:1074)
    nume_d = _t(prof.get("declarant_nume"), _LIM["d112"]["nume_declar"])
    pren_d = _t(prof.get("declarant_prenume"), _LIM["d112"]["prenume_declar"])
    func_d = _t(prof.get("declarant_functie"), _LIM["d112"]["functie_declar"])   # structura D112: functie_declar C(50)
    if not cui_f:
        av.append("CUI firmă lipsă — completează Profil firmă.")
    # [T1 identitate firma, 10.08.2026] CUI prezent-dar-invalid (cifra de control / lungime) pleca TACIT ->
    # DUK "CUI invalid". Pre-validam cu core.identitate.valideaza_cui (checksum offline). Golul ramane
    # avertisment / poarta erori_generare; blocam doar valoarea PREZENTA si gresita.
    if cui_f:
        _ok_cui, _mot_cui = _vcui_id(cui_f)
        if not _ok_cui:
            raise ValueError(
                "D112: CUI firmă %s invalid (%s) — se corectează în Profil firmă (ecran Date firmă), "
                "nu se emite D112 respins de DUK." % (cui_f, _mot_cui))
    # [caen out-of-enum, 10.08.2026] CAEN prezent-dar-neenumerat (ex '9999') pleca TACIT -> XSD reject
    # (caen type=Str_caenListSType, enumerare INCHISA in d112_06082026.xsd). Lipsa o opreste `erori_generare` [lotul 10, 427].
    # Validam contra enumerarii din XSD (autoritatea in-repo); fallback pe forma daca XSD lipseste.
    if caen_f:
        _caene = _enum_xsd("Str_caenListSType")
        _caen_ok = (caen_f in _caene) if _caene else (len(caen_f) == 4 and caen_f not in ("0000", "9999"))
        if not _caen_ok:
            raise ValueError(
                "Codul CAEN al firmei, '%s', nu e în nomenclatorul CAEN pe care îl acceptă D112. "
                "Corectează-l în Profil firmă — un D112 trimis cu el ar fi respins de ANAF." % caen_f)
    sum_imp = sum_cas = sum_cass = sum_bazac = sum_baza_cam = 0
    cas_ang_dif = cass_ang_dif = 0  # d112_b4p_v2
    _c2_cazuri = []  # [D112 C2 pe rand] (cod, d16, d14=za, d15=zf, d20, d21) per certificat
    _c3_cazuri = []  # [17.5-Z4, AC891] accidentele confirmate: (zile, suma totală, suma din fond) pe certificat
    c1_12 = 0
    sum_s51 = 0   # [lotul 11, C93] Σ B2_5S (suma netaxabilă a tipului 1.11.2) — intră în C1_11 / C1_T1
    AS = []
    asigurati = []   # [R105] componentele, stranse in acelasi loc in care se scrie XML-ul
    idx = 0
    for s in salariati:
        idx += 1
        # [T1 CNP angajat + numeAsig/dataAng obligatorii, 10.08.2026] Passthrough per-salariat: CNP gresit
        # (lungime/format/leading-zero/alpha = XSD CnpSType pattern; cifra de control = DUK), numeAsig gol
        # (DUK: vid nepermis) sau data_angajare NULL (dataAng lipsa, XSD) plecau TACIT la ANAF. Refuz la
        # radacina care NUMESTE salariatul - aceeasi clasa ca hard-block-ul D_8/asiguratD (nu se trunchiaza).
        _cnp_s = str(s.get("cnp") or "").strip()
        _nume_s = str(s.get("nume") or "").strip()
        _ok_cnp, _mot_cnp = _vcnp_id(_cnp_s)
        if not _ok_cnp:
            raise ValueError(
                "D112: salariatul %s (CNP %s) are CNP invalid (%s) - se corectează în fisa salariatului, "
                "nu se emite D112 invalid." % (_nume_s or "(nume necompletat)", _cnp_s or "(gol)", _mot_cnp))
        if not _nume_s:
            raise ValueError(
                "D112: salariatul cu CNP %s are numeAsig gol - numele e obligatoriu (DUK: vid nepermis). "
                "Completează-l în fisa salariatului, nu se emite D112 invalid." % _cnp_s)
        if not str(s.get("data_angajare") or "").strip():
            raise ValueError(
                "D112: salariatul %s (CNP %s) nu are data angajării completată, iar ANAF o cere în "
                "D112. Completeaz-o în fișa salariatului; declarația nu se generează fără ea." % (_nume_s, _cnp_s))
        brut = _d112int(s.get("brut")) + _venituri_adaugate(s)  # [D3] exces vacanta + [cadou 16.08] cadou taxabil + [S1] elemente variabile in brutul declarat (S731)
        facil = _d112int(s.get("facilitate"))
        bazac = brut - facil
        if bazac < 0:
            bazac = 0
        cas = _d112int(s.get("cas"))
        cass = _d112int(s.get("cass"))
        _cas_w = cas; _cass_w = cass  # worked-only pt topup part-time+CM - d112_ptcm_v1
        # [F133] tichete: CASS + impozit pe tichete se adauga peste salariu(+CM), uniform mai jos.
        # imp din s = TOTAL (salariu+tichete) -> il reducem la salariu-only aici (in ramura CM
        # imp se recalculeaza oricum fara tichete). Tichetele n-au CAS.
        cass_tichete = _d112int(s.get("cass_tichete", 0))
        impozit_tichete = _d112int(s.get("impozit_tichete", 0))
        tichete_nom = _d112int(s.get("tichete_nominal", 0))
        imp = _d112int(s.get("impozit")) - impozit_tichete
        # [lotul 11, C96] norma salariatului. OPANAF 605/2026 anexa 2, B.1 rândul 3: „se completează cu N (norma întreagă 6, 7, 8) sau
        # Pn (parţial P1, P2, ..., P7), unde "N" reprezintă numărul de ore zilnice de contract parţial”; rândul 4 (B1_4): „programul normal
        # de lucru specific locului de muncă al asiguratului […] programul prevăzut la art. 112 alin. (1) din Legea nr. 53/2003 […] sau
        # programul normal de lucru sub 8 ore […] Norma zilnică poate să fie de 8, 7 sau 6 ore.” Structura: „B1_3 … Valori : N,P1,…,P7 unde
        # i<B1_4”, „daca B1_3= ‘Pi ‘atunci B1_6 <= NZL* i”, „B1_7<= NZL* i - B1_6”. Până la 22.10.2026 B1_3 era „N” fix și orele lucrate
        # (B1_6) se socoteau cu 8 ore pe zi și la normă parțială. INTERPRETARE CU TEMEI: la normă parțială, B1_4 = 8 — programul normal din
        # Codul muncii art.112 alin.(1); aplicația nu ține un program al locului de muncă mai scurt pentru salariatul cu normă parțială.
        # [lotul 12, decizia Costin (a)] Textele, recitite la sursă: Legea 53/2003 art.112 alin.(1) „Pentru salariații angajați cu normă
        # întreagă durata normală a timpului de muncă este de 8 ore pe zi și de 40 de ore pe săptămână.” (anaf_surse/
        # legea_53_2003_codul_muncii.txt); OPANAF 605/2026 anexa 2, B.1 rândul 4 „Ore normă zilnică a locului de muncă […] Prin program normal
        # de lucru se înţelege programul prevăzut la art. 112 alin. (1) din Legea nr. 53/2003 […] Norma zilnică poate să fie de 8, 7 sau 6
        # ore.” Alternativa respinsă: B1_4 = orele contractului parțial (4) — B1_4 e norma LOCULUI DE MUNCĂ, nu a contractului, iar
        # structura cere „i<B1_4” la Pi (cu B1_4 = i, orice Pi ar fi respins). De reconfirmat dacă apare o normă care transează programul
        # locului de muncă al salariatului cu timp parțial (sau dacă aplicația ajunge să țină programul de 7 / 6 ore, Legea 31/1991).
        _part = bool(s.get("part_time"))
        _ore_c = float(s.get("ore_zi") or 0) if _part else float(s.get("ore_zi") or 8)
        if _part:
            if not (_ore_c == int(_ore_c) and 1 <= _ore_c <= 7):
                raise ValueError(
                    "D112: salariatul %s (CNP %s) are normă parțială cu %s pe zi, dar D112 declară norma parțială în ore întregi, "
                    "de la 1 la 7 (tipul de contract P1–P7). Corectează orele pe zi în fișa salariatului."
                    % (_nume_s, _cnp_s, _cate(_ore_c if _ore_c != int(_ore_c) else int(_ore_c), "oră", "ore")))
            ore = 8                     # B1_4: programul normal al locului de muncă
            ore_contract = int(_ore_c)  # i din P1–P7: orele zilnice ale contractului
            b1_3 = "P%d" % ore_contract
        else:
            ore = int(_ore_c) if _ore_c in (6, 7, 8) else 8
            ore_contract = ore
            b1_3 = "N"
        cms = s.get("cm") or []
        # [17.5-Z4, AC891] accidentul de muncă confirmat de casa de pensii / DSP (aviz în public.cm_avize) nu e indemnizație OUG 158/2005:
        # nu intră în secțiunea D (D_9, observația structurii D112 despre accidentul confirmat) și nici în B3_6 / B3_7 / B3_12 / B3_13, ci în
        # B3_8 (zile), B3_4 (zile din fond), B3_9 (suma din fond), B3_10 (angajator, Legea 346/2002 art. 34), B3_11 (total) și în C3.
        cms_acc = [x for x in cms if x.get("accident_confirmat")]
        cms = [x for x in cms if not x.get("accident_confirmat")]
        zile_cm = int(s.get("zile_cm") or 0)
        _cu_cm = bool(cms or cms_acc) and zile_cm > 0
        _acc_zile = sum(int(x.get("zile_ang") or 0) + int(x.get("zile_fnuass") or 0) for x in cms_acc)
        _acc_ang = sum(_d112int(x.get("brut_ang")) for x in cms_acc)
        _acc_fond = sum(_d112int(x.get("brut_fnuass")) for x in cms_acc)
        _b3 = []
        _dl = []
        brute = brut
        b4base = bazac
        cass_base_cm = bazac   # [UNIFICARE CM] baza CASS (salariu + CM doar 01/07/10); default = salariu
        if _cu_cm:
            # [d112_cm_baza_realizata_v1, 05.08.2026] CF art.139(1): baza CAS/CASS = castigul brut REALIZAT din
            # salarii; in luna cu concediu medical salariul realizat = zile LUCRATE (brut_lucrat), NU brutul
            # contractual (care ramane informativ in B1_sal1). Structura D112: B4_7=B2_5+B3_7 (baza salariala
            # REALIZATA + baza indemnizatiei CM, aditive; B4_8=ROUND(B4_7*25%)). Fara asta B2_5/B4_7/B4_5/B4_14
            # emiteau brutul INTREG = supra-declarare CAS/CASS/CAM la ANAF + divergenta fata de fluturas
            # (calcul_salariu pe brut_lucrat). Gard: test_pull_declaratii.
            # test_d112_cm_baza_salariala_realizata_nu_brut_intreg. (Rotunjirea Sigma(round) vs round(total) = 2b,
            # datorie separata in GARZI 05.08 - neatinsa aici.)
            bazac = _d112int(s.get("brut_lucrat", s.get("brut"))) + _venituri_adaugate(s) - facil
            if bazac < 0:
                bazac = 0
            zile = int(s.get("zile_active", nzl)) - zile_cm   # [lot 19] zilele din contract, nu toată luna
            if zile < 0:
                zile = 0
            # [d112_cm_suma_din_media_v1, 10.08.2026] Indemnizatia CM (D_20/D_21 = brut angajator/FNUASS)
            # se ia din certificatul stocat (salariati_api.salveaza_concediu o calculeaza cu
            # salarizare.calcul_cm). DAR d112 RECALCULEAZA deja media pe 6 luni (D_17/D_18/D_19 via
            # _cm_media6) la generare: un certificat cu media>0 si zile>0 dar brut_ang=brut_fnuass=0
            # (stocare incompleta) producea XML AUTO-CONTRADICTORIU (media X lei/zi x N zile, dar
            # indemnizatie 0) -> DUKIntegrator V47/V52 ('baza CAS ptr indemnizatii OUG158=0 si exista
            # zile prestatii<>0'; spec anaf_surse/d112_struct_anaf.txt asiguratB3 B3_7: 'ERR daca B3_7=0
            # si B3_6>0'). Completam suma DOAR cand lipseste, din ACEEASI formula OUG 158/2005 art.17
            # (Ci = media_zilnica x procent x zile), cu procentul canonic salarizare.procent_cm si
            # split-ul angajator/FNUASS stocat (za/zf). Certificatele cu suma stocata (fluxul de salvare)
            # raman NEATINSE (productia neschimbata). GARD: test_pull_declaratii.
            # test_d112_cm_suma_lipsa_din_stocare_recalc_din_media.
            for _c in cms:
                if _d112int(_c.get("brut_ang")) or _d112int(_c.get("brut_fnuass")):
                    continue
                _za = int(_c.get("zile_ang") or 0); _zf = int(_c.get("zile_fnuass") or 0)
                if _za + _zf <= 0:
                    continue
                _mm17, _mm18, _mmedia = _cm_media6(_c.get("baza"), s.get("data_angajare"), an, luna)
                if _mmedia <= 0:
                    continue
                _cod_pct = str(_c.get("cod") or "01").zfill(2)
                _cod_pct = "01" if _cod_pct in _sz.CODURI_ACCIDENT else _cod_pct   # [17.5-Z4, AC891] neconfirmat = regimul codului 01
                _pct = float(_sz.procent_cm(_cod_pct, _za + _zf, la_data=ref))
                # [lotul 11, C89] ca la sursă (`salarizare._calcul_cm_core`): indemnizația (totalul) se rotunjește O DATĂ, partea
                # angajatorului la fel, iar FNUASS = diferența — nu două rotunjiri adunate (un leu diferență față de `calcul_cm`).
                # Normele OUG 158/2005 art.62: „Ci = Mzbci x.... % x NZLCM = … 2.028,68 lei, rotunjit la 2.029 lei conform legii”.
                from decimal import Decimal as _Dcm
                _mz_pct = _Dcm(str(_mmedia)) * _Dcm(str(_pct))
                _c["brut_ang"] = _d112int(_mz_pct * _za)
                _c["brut_fnuass"] = _d112int(_mz_pct * (_za + _zf)) - _c["brut_ang"]
            cm_ang = sum(_d112int(x.get("brut_ang")) for x in cms)
            cm_fnuass = sum(_d112int(x.get("brut_fnuass")) for x in cms)
            cm_base = cm_ang + cm_fnuass
            b3z = sum(int(x.get("zile_ang") or 0) + int(x.get("zile_fnuass") or 0) for x in cms)
            total_base = bazac + cm_base
            # [UNIFICARE CM 31.07.2026] contributiile pe indemnizatia CM prin functia canonica
            # salarizare.taxe_cm, apelata PER CERTIFICAT (cod): CAS 25% UNIFORM (CF art.139(1)(o)+140),
            # CASS doar 01/07/10 (OUG 34/2024). Salariul (bazac) isi pastreaza 25%/10%. Fluturasul (la
            # salvare) si D112 (aici) consuma ACEEASI functie - divergenta celor doua lanturi dispare.
            cm_cas = 0
            cm_cass = 0
            cm_cass_base = 0
            cm_base_imp = 0   # [impozit CF art.62 lit.c] baza CM IMPOZABILA (exclude 08/09/15/17/91/92 - salarizare._CM_COD_NEIMPOZABIL)
            cm_cas_imp = 0    # [impozit] CAS pe CM impozabila (simetrie scazaminte - vezi bimp)
            cm_cass_imp = 0   # [impozit] CASS pe CM impozabila
            for _x in cms:
                _cod = str(_x.get("cod") or "01").zfill(2)
                _xb = _d112int(_x.get("brut_ang")) + _d112int(_x.get("brut_fnuass"))
                _xt = _sz.taxe_cm(_xb, _cod, la_data=ref)
                _xcas = _d112int(_xt["cas"]); _xcass = _d112int(_xt["cass"])
                cm_cas += _xcas
                cm_cass += _xcass
                if _xcass > 0:
                    cm_cass_base += _xb
                if _cod not in _sz._CM_COD_NEIMPOZABIL:   # indemnizatie IMPOZABILA -> intra in baza impozit + scazamintele ei
                    cm_base_imp += _xb
                    cm_cas_imp += _xcas
                    cm_cass_imp += _xcass
                _cza = int(_x.get("zile_ang") or 0); _czf = int(_x.get("zile_fnuass") or 0)
                _c2_cazuri.append((str(_x.get("cod") or "01").zfill(2), _cza + _czf, _cza, _czf,
                                   _d112int(_x.get("brut_ang")), _d112int(_x.get("brut_fnuass")),
                                   _c2_rd11(_x.get("cod"), _x.get("cod_urgenta"), _x.get("da"))))
            for _x in cms_acc:   # [17.5-Z4, AC891] fără CAS / CASS (vezi salarizare.taxe_cm), impozabilă ca venit din salarii
                cm_base_imp += _d112int(_x.get("brut_ang")) + _d112int(_x.get("brut_fnuass"))
                _c3_cazuri.append((int(_x.get("zile_ang") or 0) + int(_x.get("zile_fnuass") or 0),
                                   _d112int(_x.get("brut_ang")) + _d112int(_x.get("brut_fnuass")), _d112int(_x.get("brut_fnuass"))))
            cas = _d112int(bazac * _cota_cas) + cm_cas
            cass = _d112int(bazac * _cota_cass) + cm_cass
            cass_base_cm = bazac + cm_cass_base
            ded = float(s.get("deducere") or 0)
            # [impozit CM, CF art.62 lit.c] indemnizatiile de maternitate(08)/ingrijire copil(09/91/92)/risc maternal(15)/
            # oncologic(17) sunt NEIMPOZABILE. Baza impozit = salariu REALIZAT + CM IMPOZABILA; se scad DOAR CAS/CASS pe
            # partea IMPOZABILA (SIMETRIE - altfel CAS 25% pe indemnizatia neimpozabila ar cobori bimp = sub-declarare).
            # cas/cass EMISE (B4_8/B4_6) raman pe TOATE codurile (CAS art.139(1)(o) uniform); doar baza impozit exclude.
            _cas_imp = _d112int(bazac * _cota_cas) + cm_cas_imp
            _cass_imp = _d112int(bazac * _cota_cass) + cm_cass_imp
            bimp = (bazac + cm_base_imp) - _cas_imp - _cass_imp - ded
            if bimp < 0:
                bimp = 0
            imp = _d112int(bimp * _cota_imp)
            # [lotul 12, venitul brut al lunii cu concediu medical] E3_8 / E1_1 = salariul REALIZAT (zilele lucrate, ca B2_5) + indemnizația
            # CM. Până la 24.10.2026: `brut` (salariul întreg al prezenței, cu zilele de CM) + indemnizația — zilele de CM numărate de două
            # ori (7.000 + 1.092 = 8.092 în loc de 4.455 + 1.092 = 5.547), deși deducerea și baza impozitului (E3_14) erau pe 5.547.
            # OPANAF 605/2026 anexa 2, E.3 rândul 8 „Total venit brut”: „venitul brut realizat […] suma totală a veniturilor din salarii şi
            # asimilate salariilor, prevăzute la art. 76 alin. (1) - (41) din Codul fiscal”; CF art.76 alin.(1): „inclusiv indemnizațiile
            # pentru incapacitate temporară de muncă”.
            brute = _d112int(s.get("brut_lucrat", s.get("brut"))) + _venituri_adaugate(s) + cm_base + _acc_ang + _acc_fond
            b4base = total_base
            _b3.append({"b3_zile": b3z, "b3_7": cm_base, "b3_12": cm_ang, "b3_13": cm_fnuass,
                        "b3_8": _acc_zile, "b3_4": sum(int(x.get("zile_fnuass") or 0) for x in cms_acc),
                        "b3_9": _acc_fond, "b3_10": _acc_ang, "b3_11": _acc_ang + _acc_fond})
            for x in cms:
                za = int(x.get("zile_ang") or 0)
                zf = int(x.get("zile_fnuass") or 0)
                d16 = za + zf
                d20 = _d112int(x.get("brut_ang"))
                d21 = _d112int(x.get("brut_fnuass"))
                _m17, _m18, media = _cm_media6(x.get("baza"), s.get("data_angajare"), an, luna)  # cm_media6_v1
                d18 = _m18
                d17 = _d112int(_m17)
                if d17 == 0:  # d112_s107_v1: S107.1 - fara medie => si d18=0
                    d18 = 0
                d19 = round(d17 / d18, 2) if d18 else 0  # round-ok: medie (rație)
                # [d112 asiguratD zero-base v1] D_1/D_2/D_5/D_6/D_7 sunt use="required" in AsiguratDType
                # (d112_06082026.xsd l.665-671; struct rd.90-96 D_1..D_7). Un certificat cu vreunul gol =>
                # XML respins de ANAF ("D_1: atributul trebuie sa exista"). REFUZ pe gol la radacina (aceeasi
                # clasa ca hard-block-ul D_8 de mai jos si ca D205 cifR): nu se emite D112 invalid. Campurile
                # NU se mai omit (comportamentul vechi masca certificatele corupte).
                _obl = (("D_1", "serie certificat", _d112esc(x.get("serie"))),
                        ("D_2", "număr certificat", _d112esc(x.get("numar"))),
                        ("D_5", "data acordarii", x.get("da") or ""),
                        ("D_6", "data început valabilitate", x.get("di") or ""),
                        ("D_7", "data incetare", x.get("ds") or ""))
                _lipsa = ["%s (%s)" % (_a, _lbl) for _a, _lbl, _v in _obl if not str(_v).strip()]
                if _lipsa:
                    raise ValueError(
                        "D112: certificatul de concediu medical (salariat CNP %s) are câmpuri obligatorii goale: %s. "
                        "ANAF le cere pe toate, iar o declarație cu ele goale e respinsă. "
                        "Completează-le în certificat (ecranul Concedii medicale)."
                        % (s.get("cnp"), ", ".join(_lipsa)))
                # [lotul 11, C92] câmpul cerut de codul certificatului, purtat de `cod_urgenta` (un singur câmp pe ecran, eticheta după cod):
                # 06 -> D_11 „Daca D_9 =06 si D_11 is null : Nu s-a completat codul de urgenta medico-chirurgicala”; 05 / 51 -> D_12 „Daca D_9 =
                # (05,51) si D_12= null : Nu s-a completat codul de boli infeco-contagioase”; 10 -> D_13 „Daca D_9 = 10 si D_13 null : Pentru
                # reducerea cu 1/4 a duratei normale de lucru se completeaza numarul avizului medicului expert” (structura D112; DUK regula S102
                # la D_13). Până la 22.10.2026 atributul se omitea tăcut (D_12 nu se emitea deloc) și declarația pica abia la DUK.
                _camp_cod = _CAMP_COD_CM.get(str(x.get("cod") or "01").zfill(2))
                if _camp_cod and not x.get("cod_urgenta"):
                    raise ValueError(
                        "D112: certificatul de concediu medical %s/%s (salariat CNP %s) are codul %s, dar nu are %s, pe care D112 îl cere "
                        "la acest cod. Completează-l în certificat (ecranul Concediu medical, „%s”)."
                        % (_d112esc(x.get("serie")), _d112esc(x.get("numar")), s.get("cnp"), str(x.get("cod")).zfill(2), _camp_cod[1],
                           _camp_cod[2]))
                # [cod boala D_9, sursa = NOMENCLATORUL 9, 22.08.2026] Pana azi se valida contra
                # enumerarii din XSD ('01'..'15'), cu fallback pe un interval GHICIT (1..15) cand
                # XSD-ul nu se putea citi. Amandoua erau gresite: XSD-ul e mai INGUST decat
                # validatorul insusi. Probat la arbitru pe declaratie generata - D_9=91 iese VALID,
                # iar 51 si 17 primesc reguli de FOND (S101.1, S97), deci sunt coduri cunoscute.
                # Efectul de pana azi: un certificat cu cod 16/17/51/91 - coduri legale, pe care
                # ecranul le OFERA - bloca depunerea D112, cu motivul fals „nu e in nomenclator".
                # Vezi core/nomenclator_cm.py si registru_interpretari:nomenclator_cm_sursa.
                _cod_b = _ncm.normalizeaza(x.get("cod") or "01")
                if not _cod_boala_acceptat(_cod_b):
                    raise ValueError(
                        "Certificatul de concediu medical al salariatului cu CNP %s are codul de "
                        "indemnizație '%s', care nu există în Nomenclatorul 9 (coduri 01-17, plus "
                        "51, 91, 92). Corectează codul în certificat (ecran Concedii medicale) — "
                        "un D112 trimis cu el ar fi respins." % (s.get("cnp"), _cod_b))
                # [T6 passthrough NETRUNCHIAT, 10.08.2026] serie(D_1)/numar(D_2)/diagnostic(D_23) sunt
                # identificatori de certificat - NU se trunchiaza tacit (spre deosebire de nume/den prin _t):
                # o serie/numar trunchiat = alt certificat la ANAF. Overflow lungime (XSD Str5/Str10/Str3)
                # -> hard-block care numeste campul + limita. (Golul e deja blocat mai sus.)
                _diag = "RM" if _cod_b == "15" else str(x.get("diagnostic") or "999")
                _t6 = (("D_1 (serie)", str(x.get("serie") or ""), 5),
                       ("D_2 (număr)", str(x.get("numar") or ""), 10),
                       ("D_23 (diagnostic)", _diag, 3))
                _ovf = ["%s = %s (max %d)" % (_lbl, _cate(len(_v), "caracter", "caractere"), _lim) for _lbl, _v, _lim in _t6 if len(_v) > _lim]
                if _ovf:
                    raise ValueError(
                        "D112: certificatul de concediu medical (salariat CNP %s) are câmpuri care depășesc "
                        "lungimea admisă de ANAF: %s. Se corectează în certificat (ecranul Concedii medicale); "
                        "aplicația nu scurtează singură seria sau numărul certificatului."
                        % (s.get("cnp"), ", ".join(_ovf)))
                # [D1, lotul 07.10, 06.10.2026] atributele de identificare ale certificatului, IN ORDINEA din XML: (atribut, valoare)
                _opt = [(_a, _v) for _a, _lbl, _v in _obl]
                # [D_11] cod urgență (06), [lotul 11, C92] D_12 cod boală infecto-contagioasă (05 / 51), [cod10] D_13 aviz medic expert (10) —
                # câte unul (structura: „D_11 si D_12 nu pot fi completate simultan”), în ordinea XSD D_11, D_12, D_13
                if _camp_cod and x.get("cod_urgenta"):
                    _opt.append((_camp_cod[0], int(x.get("cod_urgenta"))))
                # [D_8/D_8a, regula DUK S97] cod 09/91/92 cer CNP copil (D_8), cod 17 cere CNP pacient oncologic
                # (D_8a) - N(13), verificare CNP. Lipsa/invalid -> HARD-BLOCK (regula bazei nule): nu se emite
                # D112 invalid, se semnaleaza. Certificatele existente fara CNP opresc generarea explicit.
                _cod_c = str(x.get("cod") or "01").zfill(2)
                if _cod_c in ("09", "91", "92", "17"):
                    from core.salariati_import_api import valideaza_cnp as _vcnp
                    _cnp_i = str(x.get("cnp_ingrijit") or "").strip()
                    _ok_c, _mot_c = _vcnp(_cnp_i)
                    if not _ok_c:
                        _camp = "D_8a (CNP pacient oncologic)" if _cod_c == "17" else "D_8 (CNP copil)"
                        raise ValueError(
                            "D112: certificatul de concediu medical cod %s (salariat CNP %s) cere %s conform "
                            "regulii DUK S97, dar CNP-ul persoanei îngrijite lipsește sau e invalid (%s). "
                            "Completează-l în certificat (ecran Concedii medicale) - nu se emite D112 invalid."
                            % (_cod_c, s.get("cnp"), _camp, _mot_c))
                    _opt.append(("D_8a" if _cod_c == "17" else "D_8", _cnp_i))
                # [d112 v1.03-072026] Ordin comun 605/95/928/2314/2026 (D112_A7.2.6 v7, se aplica din 07/2026):
                # D_14a/D_15a = "Zile prestatii (zile lucratoare) suportate de angajator/FNUASS"
                # (structura_D112_0726_030826.pdf rd.103a/104a); D_16a = D_14a+D_15a (rd.105a, formula VERBATIM).
                # Pentru un certificat inițial 01, integral în intervalul angajatorului,
                # ziua diminuată intră în prestații. D_14 și D_16 rămân zilele plătite.
                _da = []
                if (an, luna) >= (2026, 7):
                    prestatii_ang = za
                    zile_certificat = x.get("zile")
                    if (_cod_c == "01" and x.get("diminuare") and x.get("este_continuare") is False
                            and zf == 0 and zile_certificat == za + 1 and zile_certificat <= 5):
                        prestatii_ang = zile_certificat
                    _da = [("D_14a", prestatii_ang), ("D_15a", zf), ("D_16a", prestatii_ang + zf)]
                    if x.get("program_national"):  # [D_9a] N(1): =1 pt CM acordate pacientilor inclusi in programe nationale de sanatate
                        _da.append(("D_9a", 1))
                _dl.append({"opt": _opt, "d_9": (x.get("cod") or "01"), "d_10": int(x.get("loc_prescriere") or 1),
                            "d_14": za, "d_15": zf, "d_16": d16, "da": _da, "d_17": d17, "d_18": d18, "d_19": d19,
                            "d_20": d20, "d_21": d21,
                            "d_23": ("RM" if _cod_c == "15" else (x.get("diagnostic") or "999"))})  # [cod15] D_23="RM" (risc maternal)
            c1_12 += cm_base
        else:
            zile = int(s.get("zile_active", nzl))   # [lot 19] B1_15/B2_2/B4_1 = zilele lucrate în contract
        # [F133] adauga tichetele uniform (dupa ambele ramuri): CASS + impozit pe tichete,
        # baza CASS include nominalul; baza CAS (b4base) NU se atinge (tichetele n-au CAS).
        cass += cass_tichete
        imp += impozit_tichete
        baza_cass = cass_base_cm + tichete_nom   # [UNIFICARE CM] baza CASS exclude CM ne-eligibil (08/09 etc.)
        # [B poarta pe valori EMISE, 05.08.2026] scrie contributiile EMISE (B4_8=cas / B4_6=cass, dupa tichete)
        # inapoi in salariat, ca verifica_reconciliere (chemat DUPA _d112_genereaza) sa reconcilieze ce PLEACA la
        # ANAF, nu pre-emisia din pull. Cazul simplu: emis==_d112int(pull s[cas]) -> mutatiile existente pica la fel.
        # CM: emisul (salariu realizat + cm_cas) devine vizibil portii (inainte vedea salariul-only pre-emisie).
        s["cas"] = cas
        s["cass"] = cass
        # [lotul 11, C96] B1_6 „Ore lucrate efectiv în lună”: zilele lucrate × orele contractului (structura: „B1_6 <= NZL* i” la Pi), plus
        # zilele de concediu medical plătite de angajator — OPANAF 605/2026 anexa 2, B.1 rândul 5: „perioada suportată de angajator potrivit
        # legii se consideră perioadă lucrată (orele din programul de lucru în care raporturile de muncă […] sunt suspendate pentru
        # incapacitate temporară de muncă şi plata indemnizaţiei se suportă de angajator potrivit legii şi sunt considerate ore efectiv
        # lucrate)”. Zilele angajatorului = D_14 (`zile_ang` al certificatului); ziua de diminuare nu e plătită, deci nu intră.
        _zile_cm_ang = sum(int(x.get("zile_ang") or 0) for x in cms + cms_acc) if _cu_cm else 0
        # [482, lotul 12] baza CAM a salariatului (B1_5 / B4_14) = salariul realizat + indemnizația CM SUPORTATĂ DE ANGAJATOR. CF art.220^4
        # alin.(1): „Baza lunară de calcul al contribuției asiguratorii pentru muncă o reprezintă suma câștigurilor brute realizate din
        # salarii și venituri asimilate salariilor”; CF art.76 alin.(1): veniturile din salarii, „inclusiv indemnizațiile pentru
        # incapacitate temporară de muncă”; CF art.220^5: „Contribuția asiguratorie pentru muncă nu se datorează pentru prestațiile
        # suportate din bugetul asigurărilor sociale de stat, bugetul asigurărilor pentru șomaj, precum și din Fondul național unic de
        # asigurări sociale de sănătate.” — excepția e NUMAI partea FNUASS; partea angajatorului (OUG 158/2005 art.12 lit.A: „de către
        # angajator, din prima zi până în a 5-a zi de incapacitate temporară de muncă”) intră. Instrucțiunile D112 (OPANAF 605/2026 anexa
        # 2, secțiunea B, rândul 4) o spun pe nume: „sumele suportate de angajator, primele 5 zile de incapacitate temporară de muncă, pentru
        # concedii medicale conform prevederilor O.U.G. nr. 158/2005 […] pentru care angajatorul datorează contribuţia asiguratorie pentru
        # muncă”. Până la 23.10.2026 baza CAM excludea toată indemnizația (și partea angajatorului), citând art.220^5.
        _cam_cm = (cm_ang + _acc_ang) if _cu_cm else 0   # [17.5-Z4, AC891] partea angajatorului din accident: nu e din BASS (art.220^5)
        baza_cam = bazac + _cam_cm
        sum_baza_cam += baza_cam
        ore_lucr = (zile + _zile_cm_ang) * ore_contract
        casa_sn = _d112_casa(s.get("judet_casa") or prof.get("judet"))
        dataang = _d112_data(s.get("data_angajare"))
        sum_imp += imp
        sum_cas += cas
        sum_cass += cass
        sum_bazac += bazac
        # [lotul 11, C93] tipul de asigurat după facilitatea ACORDATĂ în lună (aceeași cifră scăzută din baza de mai sus: `facil` =
        # `calcul_salariu["facilitate"]`, criteriul unic din `salarizare`). OPANAF 605/2026 anexa 2, secțiunea B.1 rândul 1: „În cazul unui
        # salariat care desfăşoară activitatea în baza unui contract individual de muncă cu normă întreagă, la locul unde se află funcţia de
        # bază […] beneficiar al prevederilor art. III alin. (1) din O.U.G. nr. 89/2025 […] se va alege tipul de asigurat 1.11.2”; structura
        # D112, nomenclatorul 5: „51 1.11.2 Salariat (are CIM cu norma intreaga), beneficiar al masurii '200 300 de lei din sal.minim, suma
        # netaxabila'”. Până la 22.10.2026 B1_1 / E3_2 erau „1” fix. Tipul 1.11.3 (52, asigurat în sisteme proprii de pensii) nu e modelat:
        # aplicația nu ține asigurarea în sisteme proprii pe salariat.
        tip_asig = 51 if facil > 0 else 1
        if tip_asig == 51:
            sum_s51 += facil
        pt_ap = bool(s.get("pt_aplica"))  # part-time se aplica si cu CM (topup proratat) - d112_ptcm_v1
        b4_5p = b4_6p = b4_7p = b4_8p = b4_6d = b4_8d = 0
        asigexc = 0
        if bool(s.get("scutit")) and _d112int(s.get("motiv_exceptare")) in (1, 2, 3, 4, 5):  # d112_motivexc_v1
            asigexc = 1
        if pt_ap and not s.get("part_time"):
            # [17.5-Z17, AC953] același tratament ca statul de plată (semnul «sub minim», `stat_plata_api`): normă întreagă cu salariul de bază sub
            # minim = contribuțiile la baza minimă (CF art.146 alin.(5^6), art.168 alin.(6^1)); declarația se generează, cu avertismentul
            av.append("D112 %02d/%d: %s %s are normă întreagă cu salariul de bază %s sub salariul minim: CAS și CASS se declară la baza minimă "
                      "(%s), diferența o plătește angajatorul. Salariul din contract e sub minim: verifică-l înainte de depunere."
                      % (luna, an, _nume_s, str(s.get("prenume") or "").strip(), bani(_d112int(s.get("brut_contractual", s.get("brut"))), "lei"),
                         bani(_d112int(s.get("baza_minim_pt")), "lei")))
        if pt_ap:
            b4_5p = b4_7p = _d112int(s.get("baza_minim_pt"))
            b4_6p = _d112int(s.get("cass_min_pt"))
            b4_8p = _d112int(s.get("cas_min_pt"))
            b4_6d = b4_6p - _cass_w
            b4_8d = b4_8p - _cas_w
            if b4_6d < 0:
                b4_6d = 0
            if b4_8d < 0:
                b4_8d = 0
            asigexc = 2
            cass_ang_dif += b4_6d
            cas_ang_dif += b4_8d
        # [lot 19 pct.4c] B1_sal1 = salariul de bază din CONTRACT (câmpul 29a); B1_sal2 = venitul brut REALIZAT (29b);
        # B1_7 = „Ore suspendate/libere în lună” (câmpul 35) — CFP/suspendare, emis doar când există.
        # [lotul 12, d112b] B1_sal2 = `brute`, aceeași cifră cu E3_8 „Total venit brut” (build_xml). Până la 24.10.2026 B1_sal2 era
        # brutul PREZENȚEI: în luna cu concediu medical purta și salariul zilelor de concediu, pe care angajatorul nu-l plătește —
        # Legea 53/2003 art.49 alin.(2): „Suspendarea contractului individual de muncă are ca efect suspendarea prestării muncii de către
        # salariat și a plății drepturilor de natură salarială de către angajator”, art.50 lit.b) (se suspendă de drept la „concediu pentru
        # incapacitate temporară de muncă”). INTERPRETARE CU TEMEI pentru indemnizația CM din B1_sal2: OPANAF 605/2026 anexa 2 descrie
        # A_sal2 și B1_sal2 cu același text („venitul brut realizat de persoana fizică în baza contractului individual de muncă”), iar
        # structura D112 îl formalizează la A_sal2: „A_sal2=E3_8-E3_69” (E3_69 = venituri neimpozabile art.76 alin.(4), neemise de
        # aplicație); E3_8 cuprinde veniturile art.76 alin.(1), „inclusiv indemnizațiile pentru incapacitate temporară de muncă”.
        # Alternativa respinsă: numai salariul zilelor lucrate (B2_5 fără suma netaxabilă) — indemnizația are temei OUG 158/2005 și stă
        # în B.3, dar textul nu o scoate din „venitul brut din salarii”. De reconfirmat dacă ANAF dă o regulă pentru B1_sal2.
        _b1_sal1 = _d112int(s.get("brut_contractual", s.get("brut")))
        _b1_7 = int(s.get("zile_suspendate") or 0) * ore_contract   # [lotul 11, C96] „B1_7<= NZL* i - B1_6” la Pi
        # [8.3 avantaje] bilete de valoare defalcate pe tip: E3_10 masa / E3_75 vacanta / E3_74 cultural /
        # E3_72 cresa / E3_73 cadou (partea taxabila); E3_60 = suma (structura D112: E3_60 >= E3_10+E3_72+E3_73+E3_74+E3_75). [lotul 13, C174]
        # E3_8 le CUPRINDE (rândul 8 „Total venit brut, din care” — temeiul mai jos); E1_1 = Suma(E3_8) (DUK S111) le urmează.
        # Emise DOAR cand exista avantaje (salariatii fara bilete raman neschimbati).
        # Probat DUK 04.08.2026. Cadou (E3_73): partea TAXABILA (excedent >300 la eveniment legal / integral la nelegal, CF art.76(4)a + art.142) intra in brut + E3_73 (16.08 - inainte era neinclus).
        _m = _d112int(s.get("e83_masa", 0)); _vc = _d112int(s.get("e83_vacanta", 0))
        _cu = _d112int(s.get("e83_cultural", 0)); _cr = _d112int(s.get("e83_cresa", 0))
        _cd = _d112int(s.get("e83_cadou", 0))   # [cadou] E3_73
        # [lotul 13, C174 — decizia Costin 13.1 pct.4: „verifică la sursă, în instrucțiunile D112 în vigoare, dacă tichetele de masă intră în
        # E3_8; aplică ce scrie acolo”] DA, intră. OPANAF 605/2026 anexa 2, E.3: „Rândul 8 «Total venit brut, din care:» - se completează,
        # cu suma reprezentând venitul brut realizat, potrivit legii şi care reprezintă suma totală a veniturilor din salarii şi asimilate
        # salariilor, prevăzute la art. 76 alin. (1) - (41) din Codul fiscal”; „Rândul 8.3. «Avantaje în bani şi în natură, din care» - se
        # completează cu totalul avantajelor impozabile […]”; „Rândul 8.3.1. «Contravaloarea tichetelor de masă, acordate potrivit legii» - se
        # completează cu valoarea tichetelor de masă, acordate salariaţilor potrivit legii, la funcţia de bază.” (8.3.1.1 creșă, 8.3.1.3
        # culturale, 8.3.1.4 vouchere de vacanță, la fel). Structura D112 (`anaf_surse/structura_D112_0726_070926.txt`, rândul 129): „E3_8>=
        # E3_61 + E3_59 + E3_60 + E3_69+E3_90”, iar „E3_60>= E3_10 + E3_72 + E3_73+ E3_74 + E3_75+…”. Deci E3_8 („din care”) cuprinde E3_60
        # întreg; până la 25.10.2026 cuprindea numai cadoul taxabil (E3_73, prin `_venituri_adaugate`), iar masa, vacanța (în plafon),
        # culturalele și creșa rămâneau afară — E3_8 mai mic decât baza impozitului (E3_14 = salariu + bilete). E1_1 / E2_1 = ΣE3_8 („E1_1 =
        # ∑E3_8 pentru E3_3=1”) și B1_sal2 = E3_8 (A_sal2 = E3_8 − E3_69, interpretarea C173) urmează aceeași cifră.
        brute = brute + _m + _vc + _cu + _cr
        # [R105] Se strange AICI, nu se recalculeaza altundeva: `brute`, `b4base`, `imp`, `cas` si
        # `cass` sunt chiar valorile pe care build_xml le scrie in E3/B4. `int()` face ce face si `%d`
        # din formatul XML, deci componenta nu poate diverge de declaratie printr-o rotunjire.
        asigurati.append(AsiguratD112(
            nume=("%s %s" % (s.get("nume") or "", s.get("prenume") or "")).strip(),
            brut=int(brute), baza_cas=int(b4base),
            cas=int(cas), cass=int(cass), impozit=int(imp)))
        # [D1, lotul 07.10, 06.10.2026] toate valorile pe care build_xml le scrie pentru acest asigurat
        AS.append({
            "idx": idx, "cnp": s.get("cnp"), "nume": s.get("nume"), "prenume": s.get("prenume"),
            "cim_fara_zile": bool(s.get("cim_fara_zile")),   # [17.5-K61, AC856] cazul cu alegerea contabilului (avertismentul lui e altul)
            "dataang": dataang, "casa_sn": casa_sn, "asigexc": asigexc,
            "motiv_exc": _d112int(s.get("motiv_exceptare")) if asigexc == 1 else None,   # d112_motivexc_v1
            "pensionar": asigexc == 1 and _d112int(s.get("motiv_exceptare")) == MOTIV_EXCEPTARE_PENSIONAR,   # [C97] B1_2
            "imp": imp, "ore": ore, "b1_3": b1_3, "bazac": bazac, "baza_cam": baza_cam, "ore_lucr": ore_lucr, "b1_7": _b1_7, "brut": brut, "zile": zile,
            "b1_sal1": _b1_sal1, "b3": _b3, "baza_cass": baza_cass, "cass": cass, "b4base": b4base, "cas": cas,
            "b4_5p": b4_5p, "b4_6p": b4_6p, "b4_7p": b4_7p, "b4_8p": b4_8p, "b4_8d": b4_8d, "b4_6d": b4_6d,
            "d": _dl, "brute": brute, "tip_asig": tip_asig, "s51": facil if tip_asig == 51 else 0,
            "e83": {"masa": _m, "vacanta": _vc, "cultural": _cu, "cresa": _cr, "cadou": _cd,
                    "total": _m + _vc + _cu + _cr + _cd},
            "e3": _sectiunea_e(s, bimp if _cu_cm else None, bazac, _cas_w, _cass_w, cas, cass),
            # [670 b] E3_59 „Venituri asimilate salariilor” >= E3_52 „Indemnizații de delegare impozabile” (excedentul de diurnă)
            "e3_52": _d112int(s.get("exces_diurna", 0))})
    n = len(salariati)
    # round() Python (bancar) se aplica ICI, INAINTE ca _d112int() sa poata
    # rotunji aritmetic - 112.5 devenea deja 112 prin round() inainte sa ajunga
    # la _d112int. Eliminat round() exterior, _d112int face rotunjirea corecta.
    # [482, 23.10.2026 — SUPERSEDEAZĂ nota de mai jos] baza CAM = Σ baza_cam (salariul realizat + indemnizația CM a angajatorului; partea
    # FNUASS rămâne afară, CF art.220^5). Nota veche, păstrată ca istoric al citării:
    # [CAM baza, citare corectata 05.08.2026] sum_bazac = DOAR salariul REALIZAT (bazac), EXCLUDE indemnizatia
    # CM (cm_base): CAM nu se datoreaza pe prestatiile suportate din FNUASS - CF art.220^5 (Exceptii specifice
    # contributiei asiguratorii pentru munca), NU art.220^3 (=cota 2.25%). Valoarea nu se schimba, doar temeiul.
    cam_total = _d112int(sum_baza_cam * _cota_cam)
    obligatii = []   # [R105] randurile angajatorA, in forma citibila de om
    def add_oblig(cod, cb, val):
        # [d112 v1.03-072026] sectiunea angajatorA ("Creante") e OBLIGATORIE minim 1 (XSD d112_06082026.xsd:
        # angajatorA minOccurs implicit=1, maxOccurs=29; structura_D112_0726_030826.pdf: "1-41 aparitii"). Se
        # emite si la obligatii zero - garda `if val > 0` scoasa (altfel A ramane [] -> 0 angajatorA -> DUK:
        # "ACreante: sectiunea Creante este obligatorie pt cif <> cif AJPIS"). Continut la zero confirmat empiric
        # pe validatorul J27.0.1 (autoritatea).
        obligatii.append(ObligatieD112(cod_oblig=cod, cod_bugetar=cb, datorat=int(val)))
    add_oblig("602", "5503XXXXXX", sum_imp)
    add_oblig("412", "5503XXXXXX", sum_cas)
    add_oblig("432", "5503XXXXXX", sum_cass)
    add_oblig("480", "20470300XX", cam_total)
    add_oblig("458", "5503XXXXXX", cas_ang_dif)
    add_oblig("459", "5503XXXXXX", cass_ang_dif)
    total_plata = sum_imp + sum_cas + sum_cass + cam_total + cas_ang_dif + cass_ang_dif
    _C2_RD1 = ("01", "02", "03", "04", "05", "06", "12", "13", "14", "16", "51")
    def _c2row(coduri, doar_rd11=False):
        _f = [c for c in _c2_cazuri if c[0] in coduri and (not doar_rd11 or c[6])]
        return (len(_f), sum(c[1] for c in _f), sum(c[2] for c in _f), sum(c[3] for c in _f),
                sum(c[4] for c in _f), sum(c[5] for c in _f))  # count, d16, d14, d15, d20, d21
    c2 = None
    if _c2_cazuri:
        # [cod07] carantina in agregatul Rd.2 (prevenire) + sub-rand propriu C2_211-216 (vezi build_xml)
        c2 = {"r1": _c2row(_C2_RD1), "r2": _c2row(("07", "10", "11")), "r3": _c2row(("08",)),
              "r4": _c2row(("09", "91", "92")), "r41": _c2row(("17",)), "r5": _c2row(("15",)),
              "r07": _c2row(("07",)),   # [cod07] carantina - rand C2 propriu (prevenire imbolnavire, FNUASS)
              "r11": _c2row(("05", "51"), doar_rd11=True)}   # [17.5-A5, AC648] Rd.1.1 (subrând al Rd.1), vezi `_c2_rd11`
        # carantina e deja in r2[5]=C2_26 (nu se dubleaza)
        c2["t6"] = sum(c2[k][5] for k in ("r1", "r2", "r3", "r4", "r41", "r5"))
    # [17.5-K60, AC856] CIM început în ultima zi nelucrătoare a lunii (30.11.2026, sărbătoare legală): zero ore lucrate, zero ore
    # suspendate, zero venit. Persoana rămâne nominal, cu data reală a CIM, iar DUK (J27.0.8) o refuză cu S35.2 („daca baza_AJAS=true,
    # atunci B1_6 + B1_7 > 0”). Încadrarea lunară (asigSO „2” = neasigurat obligatoriu în luna de raportare, OPANAF 605/2026 anexa 2,
    # caseta 9) nu e demonstrată de corpus pentru un CIM început în zi nelucrătoare; nu se schimbă nici pontajul, nici data. Contabilul
    # primește cazul numit, înainte de depunere (verdict PARȚIAL, DECIZII 17.5-K60).
    for x in AS:
        if x["cim_fara_zile"]:   # [17.5-K61, AC856] CIM fără zi lucrătoare rămasă: alegerea contabilului (`genereaza`), nu avertismentul general
            continue
        if not x["ore_lucr"] and not x["b1_7"] and not x["zile"] and not x["brute"]:
            av.append("D112 %02d/%d: %s %s (CIM din %s) nu are nicio oră lucrată sau suspendată și niciun venit în lună. Validatorul ANAF "
                      "refuză persoana asigurată la șomaj fără ore (DUK regula S35.2). Verifică încadrarea lunii cu documentele "
                      "contractului înainte de depunere; aplicația nu schimbă data CIM sau pontajul."
                      % (luna, an, x["nume"] or "", x["prenume"] or "", x["dataang"]))
    # [17.5-C9, decizia D2 / F028] luna rezumatului la sursă în forma listei: „luna 09/2026” (titlul pasului 2: «septembrie 2026 (09/2026)», D1)
    sinteza = ["D112: %s - impozit %s, CAS %s, CASS %s, CAM %s lei (luna %02d/%d)."
               % (_cate(n, "salariat", "salariați"), bani(sum_imp), bani(sum_cas), bani(sum_cass), bani(cam_total), luna, an)]   # [08.10, V5] nu e avertisment
    calc = CalculD112(
        rezultat=RezultatD112(an=an, luna=luna, prof=prof, obligatii=obligatii, asigurati=asigurati,
                              total_plata_a=int(total_plata), avertismente=av, sinteza=sinteza),
        antet={"nume_declar": nume_d, "prenume_declar": pren_d, "functie_declar": func_d, "cif": cui_f,
               "caen": caen_f, "den": den_f, "casa_ang": casa_ang, "perioada": perioada, "n": n,
               "sum_bazac": sum_bazac, "sum_baza_cam": sum_baza_cam, "c1_12": c1_12, "cam_total": cam_total,
               # [lotul 11, C93] structura D112: „C1_11= ΣA_13 + ΣB2_5 + ΣB1_16 + ΣA_13S + ΣB2_5S”, „C1_T1=C1_11+ C1_21+ C1_31”
               "c1_11": sum_bazac + sum_s51},
        asigurati_xml=AS, c2=c2,
        c3=({"cazuri": len(_c3_cazuri), "zile": sum(c[0] for c in _c3_cazuri), "total": sum(c[1] for c in _c3_cazuri),
             "fond": sum(c[2] for c in _c3_cazuri)} if _c3_cazuri else None))
    if contracte:
        from core import d112_contracte
        d112_contracte.include(calc, contracte, _cota_cam)
    return calc


def build_xml(calc):
    """[D1, lotul 07.10, 06.10.2026] XML-ul D112 din `CalculD112` — numai formatare, nicio cifra noua.

    Ordinea elementelor si formatul fiecarui atribut sunt cele din forma veche, in care calculul si XML-ul
    erau impletite in aceeasi bucla (dovada: XML identic byte cu byte pe toate testele care genereaza D112,
    vezi DECIZII 06.10.2026, lotul 07.10)."""
    res, h = calc.rezultat, calc.antet
    an, luna, n = res.an, res.luna, h["n"]
    H = ['<?xml version="1.0" encoding="UTF-8"?>']
    # [lotul 11, C77] d_rec=1 (tip_rec absent = „null”) dacă pe lună e înregistrată o depunere — structura D112: „d_rec=1 pt. tip_rec>0
    # sau null”; OPANAF 605/2026 anexa 2 pct.2.3-2.4 (rectificativa se completează integral, ca aici)
    H.append('<declaratieUnica xmlns="%s" luna_r="%d" an_r="%d" d_rec="%d" '
             'nume_declar="%s" prenume_declar="%s" functie_declar="%s">'
             % (_D112_NS, luna, an, int(getattr(res, "d_rec", 0) or 0), _d112esc(h["nume_declar"]), _d112esc(h["prenume_declar"]), _d112esc(h["functie_declar"])))
    H.append('  <angajator cif="%s" caen="%s" den="%s" casaAng="%s" datCAM="1" bifa_CAM="0" '
             'totalPlata_A="%d">' % (h["cif"], h["caen"], _d112esc(_t(h["den"], _LIM["d112"]["den"])), h["casa_ang"],
                                     res.total_plata_a))
    # angajatorA ("sectiunea Creante" in mesajul validatorului; tag-ul real e
    # "angajatorA"). Structura ANAF a D112, versiunea 0126_030226 (structura_D112_0126_030226.pdf, în afara corpusului,
    # confirmat prin lista completa de elemente <angajatorX>) o pozitioneaza
    # PRIMA, inaintea lui angajatorB - nu dupa cum presupusesem gresit prima
    # data (mutand-o dupa C4 a produs aceeasi eroare "gresit pozitionata",
    # semn ca directia era inversa). Codurile (602/412/432/480/458/459) erau
    # deja corecte in add_oblig() - problema era doar pozitia in XML.
    for o in res.obligatii:
        H.append('    <angajatorA A_codOblig="%s" A_codBugetar="%s" A_datorat="%d" '
                 'A_deductibil="0" A_scutit="0" A_plata="%d"/>' % (o.cod_oblig, o.cod_bugetar, o.datorat, o.datorat))
    # [C97] rândul 1 „Număr de asigurați șomaj” (B_cnp) = asigurații cu baza_AJS (structura D112: „B_cnp = … COUNT(asiguratB(cnp_asig))
    # cu baza_AJS=true”, „baza_AJS=true daca asigSO=1 si B1_2=0 si B1_1=(1,…,51,…)”): pensionarul (B1_2 = 1) nu intră
    n_somaj = sum(1 for x in calc.asigurati_xml if not x["pensionar"])
    # [17.5-K60, AC856] rândul 3 „Număr de asiguraţi care datorează CAS” (B_pensie): structura ANAF 07.09.2026, câmpul 26 — „COUNT
    # asiguratA(cnp_asig)+ COUNT asiguratB(cnp_asig) pentru cnp_asig UNIC si pentru A_14>0, B4_8>0, B4_20>0”; DUK regula V90 (ERR) refuză
    # B_pensie mai mare decât acest număr. Aplicația scrie numai secțiunea B (B4_8 = CAS emisă; B4_20 nu se emite), deci se numără o
    # singură dată fiecare CNP cu CAS > 0. Până la 17.5-K60 rândul lua toți asigurații (6 în loc de 5 la CIM-ul din 30.11 și la CFP).
    n_pensie = len({x["cnp"] for x in calc.asigurati_xml if x["cas"] > 0})
    # [lotul 12, C134] rândul 4 „Total fond de salarii brute” = baza CAM a asiguraților (salariul realizat + indemnizația CM suportată de
    # angajator), nu numai salariul. OPANAF 605/2026 anexa 2, secțiunea B: „Rândul 4 «Total fond de salarii brute» - se completează cu suma
    # câştigurilor brute realizate de asiguraţii înscrişi la «Rândul 2» (venituri de natură salarială, venituri asimilate salariilor, precum
    # şi sumele suportate de angajator, primele 5 zile de incapacitate temporară de muncă, pentru concedii medicale conform prevederilor
    # O.U.G. nr. 158/2005 şi sumele suportate de angajator, primele 3 zile, pentru concediile medicale conform Legii nr. 346/2002 […]),
    # pentru care angajatorul datorează contribuţia asiguratorie pentru muncă.” Aceeași sumă ca baza CAM (`sum_baza_cam`, 482): o singură
    # sursă. Până la 23.10.2026 rândul lua `sum_bazac` (fără indemnizația angajatorului).
    H.append('    <angajatorB B_cnp="%d" B_sanatate="%d" B_pensie="%d" B_brutSalarii="%d" B_sal="%d"/>'
             % (n_somaj+h.get("n_somaj_special",0), n+h.get("n_ci_special",0), n_pensie+h.get("n_cas_special",0), h["sum_baza_cam"], n))
    H.append('    <angajatorC1 C1_11="%d" C1_12="%d" C1_T1="%d" C1_T2="%d" C1_T="0"/>'
             % (h["c1_11"], h["c1_12"], h["c1_11"], h["c1_12"]))
    c2 = calc.c2
    if c2:
        _r1, _r2, _r3, _r4, _r41, _r5, _r07 = (c2[k] for k in ("r1", "r2", "r3", "r4", "r41", "r5", "r07"))
        _c2a = ['C2_11="%d" C2_12="%d" C2_13="%d" C2_14="%d" C2_15="%d" C2_16="%d"' % _r1[:6]]
        _r11 = c2["r11"]
        if _r11[0]:   # [17.5-A5, AC648] Rd.1.1 infectocontagioase cu izolare (C2_111–C2_116 = COUNT D_9, Σ D_16, D_14, D_15, D_20, D_21)
            _c2a.append('C2_111="%d" C2_112="%d" C2_113="%d" C2_114="%d" C2_115="%d" C2_116="%d"' % _r11[:6])
        if _r2[0]:
            _c2a.append('C2_21="%d" C2_22="%d" C2_23="%d" C2_24="%d" C2_25="%d" C2_26="%d"' % _r2[:6])
        if _r3[0]:  # Rd.3 sarcina/lauzie: doar FNUASS (fara angajator)
            _c2a.append('C2_31="%d" C2_32="%d" C2_34="%d" C2_36="%d"' % (_r3[0], _r3[1], _r3[3], _r3[5]))
        if _r4[0]:  # Rd.4 ingrijire copil
            _c2a.append('C2_41="%d" C2_42="%d" C2_44="%d" C2_46="%d"' % (_r4[0], _r4[1], _r4[3], _r4[5]))
        if _r41[0]:  # Rd.4.1 ingrijire pacient oncologic (cod 17)
            _c2a.append('C2_41a="%d" C2_42a="%d" C2_44a="%d" C2_46a="%d"' % (_r41[0], _r41[1], _r41[3], _r41[5]))
        if _r5[0]:  # Rd.5 risc maternal
            _c2a.append('C2_51="%d" C2_52="%d" C2_54="%d" C2_56="%d"' % (_r5[0], _r5[1], _r5[3], _r5[5]))
        if _r07[0]:  # carantina (cod 07): rand propriu C2_211-216 (Rd2.2) - TOATE 6 coloanele.
            # C2_211=nr cazuri, C2_212=Sum D_16 (total zile), C2_213=Sum D_14 (zile suportate de angajator,
            # struct rd.49c l.1684), C2_214=Sum D_15 (zile FNUASS, rd.49d), C2_215=Sum D_20 (suma angajator,
            # rd.49e l.1699), C2_216=Sum D_21 (suma FNUASS, rd.49f). Carantina 07 NU e FNUASS-integral
            # (salarizare._CM_COD_FNUASS_INTEGRAL: angajatorul suporta primele zile) -> C2_213/C2_215 > 0 si
            # OBLIGATORII. Omiterea lor => DUK A49c (C2_213 lipsa), A43d.2 (C2_212=C2_213+C2_214), A49e (C2_215 lipsa).
            _c2a.append('C2_211="%d" C2_212="%d" C2_213="%d" C2_214="%d" C2_215="%d" C2_216="%d"'
                        % (_r07[0], _r07[1], _r07[2], _r07[3], _r07[4], _r07[5]))
        _c2a.append('C2_T6="%d" C2_10="%d" C2_140="%d"' % (c2["t6"], c2["t6"], c2["t6"]))
        H.append('    <angajatorC2 %s/>' % " ".join(_c2a))
    c3 = calc.c3
    if c3:   # [17.5-Z4, AC891] Rd.1 incapacitate temporară (accidente de muncă și boli profesionale) și Rd.5 totalul; C3_total = Σ(B3_9 + B3_10)
        H.append('    <angajatorC3 C3_11="%d" C3_12="%d" C3_13="%d" C3_14="%d" C3_total="%d" C3_suma="%d"/>'
                 % (c3["cazuri"], c3["zile"], c3["total"], c3["fond"], c3["total"], c3["fond"]))
    H.append('    <angajatorC4 C4_baza="%d" C4_ct="%d"/>' % (h["sum_baza_cam"], h["cam_total"]))
    H.append('  </angajator>')
    for x in calc.asigurati_xml:
        a = []
        _mx = (' motivExc="%d"' % x["motiv_exc"]) if x["asigexc"] == 1 else ""  # d112_motivexc_v1
        a.append('  <asigurat idAsig="%d" cnpAsig="%s" numeAsig="%s" prenAsig="%s" dataAng="%s" '
                 'casaSn="%s" asigCI="1" asigSO="1" asigExc="%d"%s Timp_E3="%d">'
                 % (x["idx"], _d112esc(x["cnp"]), _d112esc(_t(x["nume"], _LIM["d112"]["numeAsig"])),
                    _d112esc(_t(x["prenume"], _LIM["d112"]["prenAsig"])),   # C(75)
                    _d112esc(x["dataang"]), x["casa_sn"], x["asigexc"], _mx, x["imp"]))
        # [C97, decizia Costin (b), lotul 12] B1_2 „Pensionar”: OPANAF 605/2026 anexa 2, B.1 rândul 2 — „se completează cu "1" în cazul
        # asiguraţilor care au şi statutul de pensionar şi "0" pentru celelalte situaţii”. Aplicația nu ține calitatea de pensionar pe
        # salariat (câmpul vine după pilot, decizia (a)); o deduce din motivul exceptării 4 (pct.12 al secțiunii E: „"4" - pentru persoana
        # fizică prevăzută la art.146 alin. (5^7) lit.d) din Codul fiscal, respectiv, pentru salariaţii care au calitatea de pensionari
        # pentru limită de vârstă în sistemul public de pensii”). INTERPRETARE CU TEMEI: pensionarul care nu e exceptat de la contribuția
        # minimă (alt fel de pensie, sau fără motivul 4) rămâne declarat „0” — aplicația n-are de unde ști; alternativa respinsă: „1” la orice
        # salariat scutit (motivele 1–3 și 5 nu sunt pensionari). De reconfirmat când există câmpul „pensionar” pe salariat.
        # Pensionarul nu are baza_AJS (structura: „baza_AJS=true daca asigSO=1 si B1_2=0 si …”), deci B1_10 = 0 („daca baza_AJS = false
        # atunci B1_10=0”, ERR) și B4_3 = ΣB1_10 = 0.
        # [lotul 12, d112b] B1_10 / B4_3 „Baza de calcul al indemnizaţiei de şomaj” = baza CAM a salariatului (B1_5 / B4_14), nu brutul
        # prezenței. OPANAF 605/2026 anexa 2, B.1 rândul 11: „veniturile care constituie baza de calcul al indemnizaţiei de şomaj, conform
        # art. 39 alin. (21) din Legea nr. 76/2002”; Legea 76/2002 art.39 alin.(2^1): „se stabilesc prin normele metodologice”; HG 174/2002
        # (normele) art.19^1 alin.(1): „Veniturile care constituie baza de calcul al indemnizației de șomaj prevăzute la art. 39 alin.
        # (2^1) din lege sunt veniturile care constituie baza de calcul al contribuției asiguratorii pentru muncă.” Tot rândul 11: la
        # tipul 1.11.2 „nu este inclusă suma de 200 lei”. Până la 24.10.2026: brutul prezenței — în luna cu concediu medical cu salariul
        # zilelor de concediu (F5, Ionescu 10/2026: 5.497 în loc de 5.077), la 1.11.2 cu suma netaxabilă.
        _somaj = 0 if x["pensionar"] else x["baza_cam"]
        a.append('    <asiguratB1 B1_1="%d" B1_2="%d" B1_3="%s" B1_4="%d" B1_5="%d" B1_6="%d"%s '
                 'B1_10="%d" B1_15="%d" B1_sal1="%d" B1_sal2="%d"/>'
                 % (x["tip_asig"], 1 if x["pensionar"] else 0, x["b1_3"], x["ore"], x["baza_cam"], x["ore_lucr"],
                    (' B1_7="%d"' % x["b1_7"]) if x["b1_7"] else "", _somaj, x["zile"], x["b1_sal1"], x["brute"]))
        # [lotul 11, C93] tipul 1.11.2 (51): rândul 5.2 „Suma de 200 lei/lună, netaxabilă …” (B2_5S) și rândul 5.3 „Câştig brut realizat” =
        # rândul 5 + rândul 5.2 (B2_5C) — OPANAF 605/2026 anexa 2, secțiunea B.2; structura: „0<=B2_5S<=300 pt.B1_1=51 / Altfel B2_5S=0”,
        # „B2_5C= B2_5+ B2_5S pt.B1_1=51” (DUK regula S2b)
        _s51 = (' B2_5S="%d" B2_5C="%d"' % (x["s51"], x["bazac"] + x["s51"])) if x["tip_asig"] == 51 else ""
        a.append('    <asiguratB2 B2_2="%d" B2_5="%d" B2_5P="%d"%s/>' % (x["zile"], x["bazac"], x["b4_7p"], _s51))  # d112_b4p_v3
        for b3 in x["b3"]:
            # [lotul 11, C93] tipul 51 cu concediu medical: structura „0<=B3_7S<= 300 pt.B1_1=51”, „B3_7C= B3_7+ B3_7S pt.B1_1=51”
            # (DUK regula S2b1). B3_7S = 0: rândul 8.2 din B.3 „se completează doar pentru tipurile de asiguraţi 3.9 şi 3.10” (OPANAF
            # 605/2026 anexa 2) — suma netaxabilă a salariatului stă în B2_5S
            _s51b3 = (' B3_7S="0" B3_7C="%d"' % b3["b3_7"]) if x["tip_asig"] == 51 else ""
            # [17.5-Z4, AC891] structura D112: B3_1 + B3_2 + B3_3 = B3_6 + B3_8 (V88); B3_11 = B3_9 + B3_10; B3_4 / B3_9 numai cu zile din fond
            _acc = ('' if not b3.get("b3_8") else ' B3_4="%d" B3_8="%d" B3_9="%d" B3_10="%d"'
                    % (b3["b3_4"], b3["b3_8"], b3["b3_9"], b3["b3_10"]))
            a.append('    <asiguratB3 B3_1="%d" B3_6="%d" B3_7="%d"%s B3_11="%d" B3_12="%d" B3_13="%d"%s/>'
                     % (b3["b3_zile"] + b3.get("b3_8", 0), b3["b3_zile"], b3["b3_7"], _acc, b3.get("b3_11", 0), b3["b3_12"], b3["b3_13"],
                        _s51b3))
        a.append('    <asiguratB4 B4_1="%d" B4_3="%d" B4_5="%d" B4_6="%d" B4_7="%d" B4_8="%d" B4_14="%d" '
                 'B4_5P="%d" B4_6P="%d" B4_7P="%d" B4_8P="%d" B4_7S="%d" B4_7C="%d" B4_8D="%d" B4_6D="%d"/>'
                 % (x["zile"], _somaj, x["baza_cass"], x["cass"], x["b4base"], x["cas"], x["baza_cam"], x["b4_5p"],
                    x["b4_6p"], x["b4_7p"], x["b4_8p"],
                    # [lotul 11, C93] rândul 5.4 (B4_7S = B2_5S + B2_6S + B2_7S + B3_7S) și rândul 5.5 „Câştig brut realizat” (structura:
                    # „Daca B4_7S>0 atunci B4_7C = B4_7 + B4_7S / Altfel B4_7C=0”, DUK regula SB4_7S.2)
                    x["s51"], (x["b4base"] + x["s51"]) if x["s51"] > 0 else 0, x["b4_8d"], x["b4_6d"]))
        for d in x["d"]:
            a.append('    <asiguratD%s D_9="%s" D_10="%d" '
                     'D_14="%d" D_15="%d" D_16="%d"%s D_17="%d" D_18="%d" D_19="%.2f" D_20="%d" D_21="%d" D_23="%s"/>'
                     % ("".join(' %s="%s"' % av_ for av_ in d["opt"]), d["d_9"], d["d_10"],
                        d["d_14"], d["d_15"], d["d_16"], "".join(' %s="%s"' % av_ for av_ in d["da"]),
                        d["d_17"], d["d_18"], d["d_19"], d["d_20"], d["d_21"], _d112esc(d["d_23"])))
        e3 = x["e3"]   # [lotul 11, 453] secțiunea E din `_sectiunea_e` (un asigurat = un E1 sau un E2: sumele lor sunt chiar cele E3)
        if e3["e3_3"] == 1:   # [lotul 11, C90] E1 = Σ E3 „pentru E3_3=1” (funcția de bază)
            a.append('    <asiguratE1 E1_1="%d" E1_2="%d" E1_3="%d" E1_4="%d" E1_5="0" E1_6="%d" E1_7="%d" '
                     'E1_41="%d" E1_42="%d" E1_421="%d" E1_422="%d"/>'
                     % (x["brute"], e3["contributii"], e3["persoane"], e3["ded"], e3["baza_imp"], x["imp"],
                        e3["ded_baza"], e3["ded_supl"], e3["ded_tineri"], e3["ded_copii"]))
        else:                 # E2 „Alte venituri din salarii” = Σ E3_8 / E3_9 / E3_14 / E3_15 „pentru E3_3=2”
            a.append('    <asiguratE2 E2_1="%d" E2_2="%d" E2_3="%d" E2_4="%d"/>'
                     % (x["brute"], e3["contributii"], e3["baza_imp"], x["imp"]))
        e = x["e83"]
        _e83 = ""
        if e["total"] > 0:   # [8.3 avantaje] emise DOAR cand exista avantaje
            _e83 = ' E3_60="%d"' % e["total"]
            if e["masa"]:     _e83 += ' E3_10="%d"' % e["masa"]
            if e["cresa"]:    _e83 += ' E3_72="%d"' % e["cresa"]
            if e["cadou"]:    _e83 += ' E3_73="%d"' % e["cadou"]
            if e["cultural"]: _e83 += ' E3_74="%d"' % e["cultural"]
            if e["vacanta"]:  _e83 += ' E3_75="%d"' % e["vacanta"]
        # [lotul 11, C93] E3_2 = tipul din secțiunea B (structura: „tip asigurat din sectiunea A/B/C trebuie sa fie = cu tip asigurat
        # declarat in E3 si reciproc”)
        # [lotul 11, C94] E3_4 = „P”, fără E3_5 / E3_6: veniturile declarate sunt ale lunii raportate. OPANAF 605/2026 anexa 2, E.3 rândul 4:
        # „"P" - se utilizează pentru veniturile realizate în perioada de raportare (cea pentru care se completează declaraţia); "A" - se
        # utilizează pentru veniturile primite în perioada de raportare fără desfăşurarea efectivă a unei activităţi în această perioadă”;
        # rândurile 5-6: „Se completează doar dacă la rândul 4 […] a fost utilizată opţiunea "A"”. Structura: „E3_5=null daca E3_4=’P’”.
        # Până la 22.10.2026: E3_4="A" cu E3_5 = E3_6 = luna raportării (DUK nu o respinge, dar e alt fel de venit).
        # [lotul 13, 670 b] OPANAF 605/2026 anexa 2, E.3 rândul 8.2.1 „Indemnizaţii de delegare impozabile” - „partea care depăşeşte plafonul
        # neimpozabil stabilit în Codul fiscal”; rândul 8.2 (E3_59) le cuprinde. Emise numai când există excedent.
        _e82 = (' E3_59="%d" E3_52="%d"' % (x["e3_52"], x["e3_52"])) if x.get("e3_52") else ""
        a.append('    <asiguratE3 E3_1="B" E3_2="%d" E3_3="%d" E3_4="P" E3_8="%d" '
                 'E3_9="%d" E3_11="%d" E3_12="%d" E3_121="%d" E3_122="%d" E3_1221="%d" E3_1222="%d" '
                 'E3_14="%d" E3_15="%d" E3_16="0" E3_19="0" E3_21="0"%s%s/>'
                 % (x["tip_asig"], e3["e3_3"], x["brute"], e3["contributii"], e3["persoane"], e3["ded"], e3["ded_baza"],
                    e3["ded_supl"], e3["ded_tineri"], e3["ded_copii"], e3["baza_imp"], x["imp"], _e82, _e83))
        a.append('  </asigurat>')
        text = "\n".join(a)
        if x["cnp"] in calc.contracte:
            from core.d112_contracte import rand_persoana
            text = rand_persoana(calc.contracte[x["cnp"]], xml_cim=text)
        H.append(text)
    if calc.contracte:
        from core.d112_contracte import rand_persoana
        cnp_cim = {s["cnp"] for s in calc.asigurati_xml}
        libere = (r for cnp,r in calc.contracte.items() if cnp not in cnp_cim)
        for idx,r in enumerate(libere, start=len(calc.asigurati_xml)+1):
            H.append(rand_persoana(r, idx))
    H.append('</declaratieUnica>')
    return "\n".join(H)


def _d112_genereaza(prof, salariati, an, luna):
    """(xml, RezultatD112) — compunerea `calcul_d112` + `build_xml`, pentru apelantii care au deja profilul si
    salariatii (statul de plata, controlul incrucisat, coada). Nu calculeaza nimic in plus."""
    calc = calcul_d112(prof, salariati, an, luna)
    return build_xml(calc), calc.rezultat


# Coloanele din `salariati` pe care D112 le CITESTE efectiv (vezi maparea de la finalul
# lui pull). Lista e un CONTRACT cu schema: daca una dispare, generarea se opreste zgomotos
# in loc sa declare zero.
# [punctul 4, 04.10.2026] fără `salariu_brut`: coloana s-a retras, salariul vine din salariu_istoric (salariu_la)
_COLOANE_SALARIAT = ("id", "nume", "prenume", "cnp", "data_angajare",
                     "ore_zi", "judet_casa", "part_time", "persoane_intretinere",
                     "scutit_contrib_minim", "motiv_exceptare", "tichet_masa_valoare", "data_incetare",
                     "functie_baza")


class SalariatiLuna(list):
    """Înregistrările CIM cu notele din operațiuni speciale ale aceleiași luni."""


def pull(conn, schema, perioada):
    """(prof, salariati) pentru luna `perioada` (contract uniform A1: `Perioada(an=, luna=)`)."""
    an, luna = _an_luna(perioada)
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        prof = dict(_repo.select_firma_profil(cur, schema) or {})
        from datetime import date as _dsal
        # [fix data-angajare 06.08.2026] salariat activ IN luna = angajat pana la sfarsitul lunii SI
        # neincetat inainte de inceputul ei. Fara gardul pe data_angajare, D112 pe o luna anterioara angajarii
        # includea salariatul -> DUK S7 (dataAng > data raportare). Aceeasi clasa ca migrarea date-aware pe jumatate.
        sal = [dict(r) for r in _repo.select_salariati(cur, schema, _dsal, an, luna)]
        # GARDA COLOANE (27.07.2026): SELECT * nu crapa cand o coloana dispare din schema -
        # randul iese fara cheia aceea, s.get() da None, iar None e absenta legitima ->
        # valoarea devine TACIT 0. Dovedit: cu salariu_brut redenumita, D112 emitea o
        # declaratie cu salarii ZERO, fara niciun semnal.
        # Pe CURSOR, nu pe randuri: asa prinde si firma FARA salariati (tabela goala are
        # cur.description complet). Verificam PREZENTA coloanei; valoarea 0 ramane legitima
        # (salariat in concediu medical toata luna).
        cere_coloane_cursor(cur, _COLOANE_SALARIAT, "salariati")
        cms = [dict(r) for r in _repo.select_concedii_medicale(cur, schema, an, luna)]
        _acc_confirmate = _accidente_confirmate(cur, schema)   # [17.5-Z4, AC891]
    # [F133 Faza 2a] tichete de vacanta acordate in luna (one-off, din beneficii_lunare)
    vac_luna = _ben.lista_luna(conn, schema, an, luna, "vacanta")
    cult_luna = _ben.lista_luna(conn, schema, an, luna, "cultural")  # [tichete culturale]
    cresa_luna = _ben.lista_luna(conn, schema, an, luna, "cresa")  # [tichete de cresa]
    cadou_tax = _ben.cadou_taxabil_luna(conn, schema, an, luna)  # [cadou] suma taxabila (CF art.76(4)a)
    pe_sal = {}
    for c in cms:
        pe_sal.setdefault(c["salariat_id"], []).append({
            "serie": c.get("serie"), "numar": c.get("numar"),
            "da": _d112_data(str(c.get("data_acordare") or "")),
            "di": _d112_data(str(c.get("data_inceput") or "")),
            "ds": _d112_data(str(c.get("data_sfarsit") or "")),
            "cod": c.get("cod") or "01",
            "cod_urgenta": c.get("cod_urgenta"),
            "cnp_ingrijit": c.get("cnp_ingrijit"),   # [D_8/D_8a] CNP persoana ingrijita (copil 09/91/92 / pacient oncologic 17)
            "program_national": bool(c.get("program_national")),   # [D_9a] pacient in program national de sanatate
            "loc_prescriere": c.get("loc_prescriere") or 1,
            "zile": int(c.get("zile") or 0),   # zilele lucrătoare ale CERTIFICATULUI (cu ziua de diminuare)
            "diminuare": c.get("diminuare"),
            "este_continuare": c.get("este_continuare"),
            "zile_ang": c.get("zile_ang") or 0,
            "zile_fnuass": c.get("zile_fnuass") or 0,
            "brut_ang": c.get("brut_ang") or 0,
            "brut_fnuass": c.get("brut_fnuass") or 0,
            "baza": c.get("baza") or 0,
            "diagnostic": c.get("diagnostic") or "",
            "accident_confirmat": c.get("id") in _acc_confirmate,   # [17.5-Z4, AC891] avizul din public.cm_avize
        })
    salariati = []
    for s in sal:
        cm = pe_sal.get(s["id"], [])
        salariati.append({
            "id": s.get("id"),
            "nume": s.get("nume"), "prenume": s.get("prenume") or "-",
            "cnp": s.get("cnp"), "brut": None,   # [punctul 4] completat mai jos din salariu_istoric (brutul cuvenit)
            "data_angajare": str(s.get("data_angajare") or ""),
            "data_incetare": s.get("data_incetare"),
            "ore_zi": s.get("ore_zi") or 8,
            "judet_casa": s.get("judet"),
            "part_time": bool(s.get("part_time")),
            "functie_baza": bool(s.get("functie_baza", True)),   # [3c] CF art.77(1)
            "persoane_intretinere": s.get("persoane_intretinere") or 0,
            "data_nastere": s.get("data_nastere"),                       # [deducere suplimentara] tineri <26
            "copii_scolarizati": s.get("copii_scolarizati") or 0,        # [deducere suplimentara] 100 lei/copil
            "declaratie_copii": bool(s.get("declaratie_copii")),         # [deducere suplimentara] declaratia parintelui
            "scutit_pt": bool(s.get("scutit_contrib_minim")),
            "scutit": bool(s.get("scutit_contrib_minim")),
            "motiv_exceptare": s.get("motiv_exceptare"),
            "tichet_masa_valoare": s.get("tichet_masa_valoare") or 0,  # [F133]
            "tichet_vacanta": vac_luna.get(s["id"], 0),  # [F133 Faza 2a]
            "tichet_cultural": cult_luna.get(s["id"], 0),  # [tichete culturale] impozit only, NU in baza CASS
            "tichet_cresa": cresa_luna.get(s["id"], 0),  # [tichete de cresa] impozit only, NU in baza CASS
            "cm": cm,
            # [lotul 07.10, 06.10.2026 — decizia Costin „DA”] zilele de concediu medical = zilele CERTIFICATULUI, nu cele
            # plătite. Pe certificatul inițial, ziua de diminuare (OUG 91/2025 art.II alin.(1); Ordinul 506/1030/2026: indemnizația
            # „se calculează și se plătesc prin diminuarea cu o zi”) e zi de concediu, fără salariu și fără indemnizație: nu se
            # proratează ca salariu realizat, nu e zi lucrată (B1_15/B2_2/B4_1), nu dă tichet și nu intră în pragul part-time.
            # Statul de plată numără la fel (`stat_plata_api`: `cm_zile` = SUM(zile)). Zilele PLĂTITE (zile_ang/zile_fnuass)
            # rămân ale secțiunilor B3/D (D_14/D_15: „se va scădea 1 zi (prima zi)”, structura D112 0726).
            "zile_cm": sum(x["zile"] for x in cm),
            # calcul din core.salarizare (facilitate/deducere/contributii pe brut)
        })
    from core import salarizare as _sz
    from core import common as _cm
    from datetime import date as _dt
    import calendar as _cal
    ref = _dt(an, luna, 1)
    sm, _t1 = _cm.cota("salariu_minim", ref)
    # [lotul 11, C99] baza minimă NU se mai calculează aici: `salarizare.baza_minima_contributii` (unicul loc, citit prin `calcul_salariu`
    # mai jos), cu regula nivelului de referință de mai jos neschimbată.
    # [part-time-floor 20.08.2026 — REVENIRE la sm-facilitate, decizia „urmeaza arbitrul"] Nivelul de
    # referinta pentru baza minima part-time (CAS art.146 alin.(5^6) / CASS art.168 alin.(6^1)) e salariul
    # minim DIMINUAT cu facilitatea, NU cel integral.
    #   TEMEI: OUG 156/2024 art.LXVI alin.(5) = OUG 89/2025 art.III — derogarea „NIVELUL ... SE DIMINUEAZA
    #   cu 300 lei" REDEFINESTE nivelul de referinta (3750 in S1 2026 / 4125 in S2), nu acorda o facilitate.
    #   Structura ANAF o pune INAUNTRUL formulei part_time (structura_D112_0726_030826.txt l.3128-3129
    #   pentru B4_7P si l.3157-3158 pentru B4_5P: „sm=4050 ... sm=sm-300 ... part_time=ROUND(sm*zile_PT/NZL)").
    #   ARBITRUL: DUKIntegrator, DUK regula SP1B4_1, calculeaza 3750 si semnala 4050/4325 ca atentionare.
    # Pe 06.08.2026 scaderea fusese scoasa de aici (rationament: facilitatea e doar pentru norma intreaga)
    # SI din core/d112_reconciliere.py, dar NU si din core/salarizare.py:309 — care ramasese pe forma
    # corecta si isi cita temeiul. Rezultat: fluturasul si D112 declarau sume diferite pentru acelasi
    # salariat si aceeasi luna (70,25 lei/luna pe PARTTIME SUBFLOOR, august 2026). Vezi DECIZII 20.08.
    # ALINIERE la stat_plata_api:36-38 (15.07.2026). pull() chema calcul_salariu(brut,
    # la_data) GOL: fara persoane / norma_intreaga / venit_brut_total, si pe brutul
    # INTREG, nu pe cel lucrat. Statul de plata le paseaza pe toate patru -> acelasi
    # salariat primea deducere personala, facilitate si plafon DIFERITE in D112 fata de
    # fluturas. Sursa unica de adevar: statul de plata (stat_plata_api).
    #  - persoane: deducerea personala (art. 77) reduce impozitul declarat
    #  - norma_intreaga: facilitatea (HG 146/2026 o da doar la norma intreaga)
    #  - venit_brut_total: plafonul facilitatii se judeca pe brutul CONTRACTUAL
    #  - brut_lucrat: pe zilele de CM salariul nu se plateste de angajator
    from core import salariu_istoric as _si  # salariul contractual DATE-AWARE (sursa unica: salariu_istoric)
    _ultima_luna = _dt(an, luna, _cal.monthrange(an, luna)[1])
    _cs_sal = conn.cursor()
    # [S1] elementele variabile ale lunii (prime, sporuri, ore suplimentare) — aceeași citire ca statul de plată
    from core import elemente_salariale as _es
    _elem = _es.lista_luna(conn, schema, an, luna)
    # [lotul 13, 670 b] excedentul de diurnă al lunii (venit asimilat salariilor) — aceeași citire ca statul de plată
    from core import diurna_salariat as _dsal
    with conn.cursor() as _cdz:
        _diurna = _dsal.excedente_luna(_cdz, schema, an, luna)
    for s in salariati:
        _sal_luna = float(_si.salariu_la(_cs_sal, schema, s["id"], _ultima_luna) or 0)
        # [lot 19 pct.4c] prezența în contract (angajare/încetare, CFP/suspendare, schimbare de salariu) — ACEEAȘI
        # funcție ca statul de plată (salariu_istoric), ca fluturașul și D112 să nu poată diverge.
        _susp = _si.suspendari_luna(_cs_sal, schema, s["id"], an, luna)
        _za = len(_si.zile_active(an, luna, s.get("data_angajare"), s.get("data_incetare"), _susp))
        _zs = _si.zile_suspendate(an, luna, s.get("data_angajare"), s.get("data_incetare"), _susp)
        _brut_cuv = float(_si.brut_cuvenit(_cs_sal, schema, s["id"], an, luna, s.get("data_angajare"),
                                           s.get("data_incetare"), _susp))
        _zlm, _zll = _si.zile_la_minim(_cs_sal, schema, s["id"], an, luna, s.get("data_angajare"), s.get("data_incetare"), _susp)
        _fac_prorata = (_zlm / _zll) if _zll else 0.0  # lit.a): fractia de zile ACTIVE si LA MINIM
        brut_int = _sal_luna
        zile_cm_s = int(s.get("zile_cm") or 0)
        brut_lucrat = (_brut_cuv * max(_za - zile_cm_s, 0) / _za if _za else 0.0) if zile_cm_s else _brut_cuv
        # [D2 02.08] tichete pe zile EFECTIV lucrate (HG 1045/2018 art.10(3)): nzl - CM - CO/deleg/absente/invoire (pontaj)
        # [D2/cap.23] tichetele cer pontaj CONFIRMAT
        if float(s.get("tichet_masa_valoare") or 0) > 0 and not _per.e_confirmat(conn, schema, an, luna, "pontaj")["confirmat"]:
            raise _per.PerioadaNeconfirmata("D112 (tichetele de masă)", an, luna, "pontaj", "HG 1045/2018 art.10(3)")
        _fara_t = _pontaj.zile_fara_tichet(conn, schema, s["id"], an, luna) if float(s.get("tichet_masa_valoare") or 0) > 0 else 0
        tichet_zile = max(_za - zile_cm_s - _fara_t, 0)   # [lot 19] pe zilele ACTIVE ale contractului
        # [D3 02.08] exces tichete vacanta peste plafonul ANUAL (6 sm) -> venit salarial in brut (cumulat an)
        _vac_l = float(s.get("tichet_vacanta") or 0)
        _plaf_van = 6.0 * float(sm)
        _cum_c = float(_ben.total_an(conn, schema, s["id"], an, "vacanta", pana_luna=luna) or 0)
        _cum_a = float(_ben.total_an(conn, schema, s["id"], an, "vacanta", pana_luna=luna - 1) or 0) if luna > 1 else 0.0
        _exces_van = _ben.exces_vacanta_luna(_cum_c, _cum_a, _plaf_van)
        _var = _es.total(_elem.get(s["id"]))
        # [S1] indemnizația CM a lunii (art.76 alin.(1): „inclusiv indemnizațiile pentru incapacitate temporară de muncă”), din
        # certificatele stocate — aceeași sumă pe care o citește statul de plată (`concedii_medicale.brut_ang + brut_fnuass`)
        _venit_cm = float(sum(float(x.get("brut_ang") or 0) + float(x.get("brut_fnuass") or 0) for x in (s.get("cm") or [])))
        r = _sz.calcul_salariu(brut_lucrat,
                               functie_baza=bool(s.get("functie_baza", True)),   # [3c] CF art.77(1)
                               persoane=s.get("persoane_intretinere") or 0,
                               la_data=ref,
                               norma_intreaga=not s.get("part_time"),
                               venit_brut_total=brut_int,
                               data_angajare=s.get("data_angajare"),
                               data_incetare=s.get("data_incetare"),
                               facilitate_prorata=_fac_prorata,
                               tichet_valoare=float(s.get("tichet_masa_valoare") or 0),
                               tichet_zile=tichet_zile,
                               tichet_vacanta=max(_vac_l - _exces_van, 0.0),
                               tichet_vacanta_exces=_exces_van,
                               tichet_cultural=float(s.get("tichet_cultural") or 0),
                               tichet_cresa=float(s.get("tichet_cresa") or 0),
                               cadou_taxabil=float(cadou_tax.get(s["id"], 0) or 0),
                               sub_26=_sz.sub_26_la(s.get("data_nastere"), ref),   # [deducere suplimentara]
                               copii_scoala=(int(s.get("copii_scolarizati") or 0) if s.get("declaratie_copii") else 0),
                               declaratie_copii=bool(s.get("declaratie_copii")),
                               suspendari=_susp,
                               elemente_variabile=_var, venit_cm=_venit_cm,
                               # [lotul 11, C99] zilele de CM (zile active pentru contribuția minimă) și excepția de la ea, ca statul
                               zile_cm=zile_cm_s, exceptat_suprataxare=bool(s.get("scutit_pt")),
                               # [482] aceeași intrare ca statul de plată: indemnizația CM impozabilă în deducerea personală
                               cm_impozabil=_sz.cm_impozabil_luna(s.get("cm") if zile_cm_s else None, ref),
                               exces_diurna=_dsal.total(_diurna.get(s["id"])))
        s["exces_diurna"] = float(_dsal.total(_diurna.get(s["id"])))   # [670 b] în brut și baze (`_venituri_adaugate`), E3_52; și contarea
        s["brut_lucrat"] = brut_lucrat   # consumat de salarii_contare (o singura cifra)
        s["elemente_variabile"] = float(_var)   # [S1] în brutul declarat și în bază (`_venituri_adaugate`); și pentru contare
        s["elemente"] = _elem.get(s["id"], [])
        s["venit_cm"] = _venit_cm               # [S1] în venitul realizat al facilității (OUG 89/2025 art.III alin.(1) lit.b)
        # [lot 19 pct.4c] ce consumă generatorul + contarea: zilele active, cele suspendate (B1_7), suspendările
        # (aceeași prorata a pragului în contare), fracția facilitații (contarea n-o recalcula — a doua cifră).
        s["zile_active"] = _za
        s["zile_suspendate"] = _zs
        s["suspendari"] = _susp
        s["facilitate_prorata"] = _fac_prorata
        s["brut_contractual"] = brut_int   # B1_sal1 = salariul de bază din CONTRACT (structura D112, câmpul 29a)
        # [fix salariu-la-data 06.08.2026] brutul DECLARAT (B4_3/B1_sal1) si baza non-CM = salariul LUNII
        # (date-aware _sal_luna=brut_int), NU salariati.salariu_brut (contractual CURENT, stale). Migrarea 29.07
        # mutase doar CONTRIBUTIILE pe date-aware; brutul/baza ramasesera stale -> B4_7 vs B4_8 divergente
        # (DUK S74d) pt orice salariat cu schimbare de salariu in an. Consumat de d112.build + salarii_contare.
        # [lot 19 pct.4c] brutul REALIZAT pentru prezența în contract (= salariul lunii pe lună întreagă fără schimbări).
        # Structura D112: B1_sal2 = „venitul brut din salarii … REALIZAT în baza contractului”; B1_sal1 (contractual) e
        # `brut_contractual` de mai sus. Înainte, o angajare pe 16 declara toată luna (B1_sal2, B2_5, B4_7, E1_1).
        s["brut"] = _brut_cuv
        s["facilitate"] = r.get("facilitate", 0)
        s["cas"] = r.get("cas", 0)
        s["cass"] = r.get("cass", 0)
        # [R85, 28.08.2026] A PATRA CONTRIBUTIE, pusa inapoi ca celelalte trei.
        # Pana azi `cam` era singura care nu se scria pe salariat, si fara motiv scris. Cine suma
        # `s.get("cam")` peste salariatii intorsi de `pull` primea 0, TACUT - o cheie absenta e
        # indistincta de valoarea zero. E chiar bugul nr.1 din antetul lui `core/salarii_contare.py`,
        # dovedit pe 15.07.2026 pe versiunea veche (`_sum("cam") = 0` -> contul 436 ramanea gol), pe
        # care reconstructia l-a OCOLIT, nu desfiintat. Aceeasi clasa cu intrarile de tichete (R86/RR1).
        #
        # CE ESTE, si de ce nu se poate folosi in locul declaratiei: CAM-ul salariatului calculat pe
        # brutul LUI INTREG, valoare PRE-EMISIE - la fel ca `cas` si `cass` de mai sus. Obligatia
        # DECLARATA (codul 480) se calculeaza altfel: `_d112_genereaza` o scoate o singura data, din
        # `sum_bazac` - baza contributiva, din care facilitatea de la salariul minim e SCAZUTA - si o
        # rotunjeste la leu pe TOTAL, nu per salariat.
        # MASURAT pe cele 30 de perechi (28.08.2026): suma per salariat difera de codul 480 cu cel
        # mult **6,78 lei pe 12 salariati** - adica 2,25% x 300 (facilitatea) + rotunjire; pe lunile
        # cu facilitate de 200 devine 4,54-4,69; pe firmele fara salariat la minim, doar rotunjire
        # (sub 0,5 lei). Aceeasi diferenta structurala ca la R86-B: brut realizat vs baza contributiva.
        # DECI: cine are nevoie de cifra DECLARATA foloseste `d112.obligatii(...)["480"]`, nu suma
        # asta. Iar diferenta ei fata de `cas`/`cass` e ca alea sunt REscrise de `_d112_genereaza` cu
        # valorile emise, pe cand `cam` nu are corespondent per salariat acolo - deci ramane pre-emisie.
        s["cam"] = r.get("cam", 0)

        s["exces_vacanta"] = _exces_van   # [D3] intra in brutul declarat (B4 base)
        # [R86/RR1, 28.08.2026] INTRARILE de tichete, puse inapoi in salariat.
        # Pana azi pull() punea inapoi doar IESIRILE lui calcul_salariu (cas, cass, impozit,
        # tichete_nominal, e83_*). Cine chema calcul_salariu a doua oara pe acelasi salariat -
        # si `salarii_contare.note_lunare` chiar asta face - n-avea de unde sa ia zilele cu
        # tichet, excesul de vacanta si cadoul taxabil: alea se CALCULEAZA aici, din pontaj si
        # din plafonul anual. Rezultatul era ca nota contabila iesea cu `tichete_nominal = 0`,
        # deci FARA linia 642=5328: cheltuiala cu biletele de valoare nu intra deloc in
        # evidenta, desi declaratia o poarta (masurat: 800/800/25.140/920/840 pe tenant_001).
        # Aceeasi clasa cu R85 (`cam` lipsa din dictionar), alta instanta: ce nu se pune inapoi
        # nu se poate reciti, iar absenta unei chei e indistincta de valoarea zero.
        s["tichet_zile"] = tichet_zile
        s["tichet_vacanta_net"] = max(_vac_l - _exces_van, 0.0)
        s["cadou_taxabil"] = float(cadou_tax.get(s["id"], 0) or 0)
        s["impozit"] = r.get("impozit", 0)          # TOTAL (salariu + tichete)
        s["deducere"] = (r.get("deducere") or {}).get("total", 0)
        # [lotul 11, 453] componentele deducerii (E3_121 / E3_1221 / E3_1222) și baza impozitului (E3_14), din același calcul
        s["deducere_baza"] = (r.get("deducere") or {}).get("baza", 0)
        s["deducere_tineri"] = (r.get("deducere") or {}).get("tineri", 0)
        s["deducere_copii"] = (r.get("deducere") or {}).get("copii", 0)
        s["baza_impozabila"] = r.get("baza_impozabila", 0)
        s["baza_impozabila_tichete"] = r.get("baza_impozabila_tichete", 0)
        s["cass_tichete"] = r.get("cass_tichete", 0)        # [F133] CASS pe tichete
        s["impozit_tichete"] = r.get("impozit_tichete", 0)  # impozit pe tichete
        # [F133] baza CASS D112 = valoarea TOTALA a biletelor (masa + vacanta)
        s["tichete_nominal"] = r.get("tichete_nominal", 0) + r.get("tichete_vacanta", 0)
        # [8.3 avantaje] nominalele PER TIP pt sectiunea 8.3 D112 (E3_10 masa / E3_75 vacanta /
        # E3_74 cultural / E3_72 cresa). Separate de tichete_nominal (baza CASS, masa+vacanta) - aici
        # e defalcarea informativa. Cadou (E3_73) nu apare: nu e in pipeline-ul de impozit al calcul_salariu.
        s["e83_masa"] = r.get("tichete_nominal", 0)
        s["e83_vacanta"] = r.get("tichete_vacanta", 0)
        s["e83_cultural"] = r.get("tichete_cultural", 0)
        s["e83_cresa"] = r.get("tichete_cresa", 0)
        s["e83_cadou"] = r.get("tichete_cadou", 0)   # [cadou] E3_73 (partea taxabila)
        # [lotul 11, C99] contribuția minimă (CF art.146 alin.(5^6) / 168 alin.(6^1); structura D112: „part_time= ROUND(sm*zile_PT /NZL)”,
        # „Daca baza>0 si baza<part_time atunci B4_7P =part_time”) vine din ACELAȘI calcul ca statul / fluturașul (`calcul_salariu`, unicul
        # loc: `salarizare.baza_minima_contributii` pe `salarizare.zile_contract_activ`, fără zilele de CM). Până la 22.10.2026 se calcula
        # aici a doua oară, pe altă bază (brutul cuvenit, cu zilele de CM) — statul arăta suprataxă, D112 nu. Exceptați: scutit (motiv 1-5).
        s["pt_aplica"] = _dec_pt(r.get("baza_minima_pt")) > 0
        if s["pt_aplica"]:
            s["baza_minim_pt"] = _d112int(r["baza_minima_pt"])
            s["cas_min_pt"] = _d112int(r["cas_min_pt"])
            s["cass_min_pt"] = _d112int(r["cass_min_pt"])
    _cs_sal.close()
    from core import repo_contracte_speciale
    salariati = SalariatiLuna(salariati)
    salariati.contracte = repo_contracte_speciale.luna(conn, schema, an, luna)
    return prof, salariati


def obligatii(conn, schema, perioada, xml=None):
    """Cele sase obligatii ale angajatorului (sectiunea `angajatorA`), pe cod de obligatie.

    `{"602": impozit, "412": CAS retinut, "432": CASS retinut, "480": CAM,
      "458": CAS angajator part-time, "459": CASS angajator part-time}` — in LEI INTREGI,
    exact valorile care pleaca la ANAF.

    [R34, 28.08.2026] Exista fiindca `salarii_contare` are nevoie de valorile DECLARATE, nu de
    o a doua socoteala a lor. Nu recalculeaza nimic: citeste artefactul emis. `xml` se poate
    pasa cand a fost deja generat, ca sa nu se genereze de doua ori pe acelasi apel.
    """
    if xml is None:
        xml, _av = genereaza(conn, schema, perioada)
    from core import control_incrucisat as _ci   # lazy: _ci importa d112
    return _ci.totaluri_d112_din_xml(xml)


def erori_generare(prof):
    """Poarta bazei nule: profil incomplet -> STOP cu mesaj clar, nu XML respins de ANAF."""
    erori = []
    if not str(prof.get("cui") or "").strip():
        erori.append("Lipsă CUI firmă.")
    if not str(prof.get("nume") or "").strip():
        erori.append("Lipsă denumire firmă.")
    # [lotul 10, deficiența 427] structura ANAF D112 (anaf_surse/d112_struct_anaf.txt): „6 caen Cod CAEN N(4) DA  Nomenclator 1 –
    # coduri CAEN si tarife de risc […] ERR caen ‘Cod caen inexistent in nomenclator’”. Generatorul punea „0000” (inventat, în afara
    # nomenclatorului) și doar avertiza; acum lipsa oprește D112, ca pe celelalte declarații din OBLIGATORII["caen"].
    if not re.sub(r"\D", "", str(prof.get("caen") or "")):
        erori.append("Lipsă cod CAEN firmă (obligatoriu în D112: structura ANAF îl cere, din nomenclatorul CAEN). "
                     "Completează-l în Date firmă.")
    from core.firma_profil_api import erori_declarant as _ed   # [R101] sursa unica
    erori += _ed(prof)
    return erori


def _an_luna(perioada):
    """D112 e lunara: perioada trebuie sa poarte luna (nu se ghiceste una)."""
    if getattr(perioada, "luna", None) is None:
        raise ValueError("D112 e o declarație lunară: perioada trebuie să aibă luna (primit %r)." % (perioada,))
    return int(perioada.an), int(perioada.luna)


# ============================================================
#  [17.5-K61, AC856] CIM fără nicio zi lucrătoare rămasă în luna raportată: alegerea contabilului
# ============================================================
#: cele două alegeri, cu textele de pe ecran (numele accesibile ale butoanelor radio)
ALEGERI_CIM = {"exclude": "nu intră în declarația lunii; apare din luna următoare", "include": "rămâne în declarație"}
DOCUMENT_ALEGERE = "d112_alegere"   # `jurnal_actiuni.document_tip`; referința = „AAAA-LL/<id salariat>”
COD_ALEGERE = "D112_ALEGERE_CIM"
#: [temei_17_5_K61.md] OPANAF 605/2026, instrucțiunile anexei 1.2: începuturile secțiunilor A și B (anaf_surse/opanaf_605_2026_d112.txt:2489,
#: :2696), citate pe ecran; niciuna nu tranșează explicit cazul CIM-ului activ numai într-o zi nelucrătoare, fără ore și fără venit
SECTIUNEA_A = ("Se completează cu datele pentru asiguraţii care realizează în luna de raportare numai venituri din salarii şi/sau "
               "asimilate salariilor")
SECTIUNEA_B = "Se completează numai dacă salariatul nu se încadrează la secţiunea A"
#: DUK J27.0.8 (rularea validatorului, temei_17_5_K61.md): regula care respinge persoana asigurată la șomaj fără ore lucrate sau suspendate
REGULA_S352 = "S35.2: dacă baza_AJAS=true, atunci B1_6 + B1_7 > 0"
#: bani de orice fel care fac din lună una cu drept salarial: oricare nenul scoate persoana din caz (statul și D112 o tratează obișnuit)
_DREPTURI_SALARIALE = ("brut", "cas", "cass", "impozit", "cam", "elemente_variabile", "exces_diurna", "venit_cm", "tichet_vacanta",
                       "tichet_cultural", "tichet_cresa", "cadou_taxabil", "exces_vacanta")


def _ref_alegere(an, luna, sid):
    return "%04d-%02d/%d" % (int(an), int(luna), int(sid))


def cim_fara_zile(salariati, an, luna):
    """PURĂ. [17.5-K61, AC856] Salariații din `pull` al căror CIM începe în luna raportată și care nu mai au nicio zi lucrătoare în lună după
    programul lor (calendarul aplicației: luni–vineri, fără sărbătorile legale — 30.11.2026, Codul muncii art. 139 alin. (1)), fără zile
    suspendate, fără concediu medical și fără niciun ban cuvenit în lună (salariu, elemente variabile, diurnă, tichete, contribuții).
    -> [{id, nume, prenume, data_angajare (ISO), data_ro, zile_lucratoare_ramase: 0}]. Orice zi lucrătoare rămasă sau orice drept
    salarial scoate persoana din caz: declarația o tratează ca până acum, fără întrebare."""
    prefix = "%04d-%02d-" % (int(an), int(luna))
    out = []
    for s in salariati or []:
        da = str(s.get("data_angajare") or "")[:10]
        if not da.startswith(prefix) or s.get("id") is None:
            continue
        if int(s.get("zile_active") or 0) or int(s.get("zile_suspendate") or 0) or int(s.get("zile_cm") or 0) or s.get("cm"):
            continue
        if any(float(s.get(k) or 0) for k in _DREPTURI_SALARIALE):
            continue
        out.append({"id": int(s["id"]), "nume": s.get("nume") or "", "prenume": s.get("prenume") or "", "data_angajare": da,
                    "data_ro": _d112_data(da), "zile_lucratoare_ramase": 0})
    return out


def _tenant_al_schemei(cur, schema):
    cur.execute("SELECT id FROM public.tenants WHERE schema_name = %s", (schema,))
    r = cur.fetchone()
    return (r["id"] if isinstance(r, dict) else r[0]) if r else None


def alegeri_confirmate(conn, schema, an, luna):
    """[17.5-K61, AC856] Alegerile confirmate pentru luna (an, luna), din jurnalul acțiunilor firmei (`document_tip` d112_alegere): pe id-ul
    salariatului (text) -> {alegere: „exclude” / „include” (ultima confirmare), istoric: evenimentele în ordine, cu operatorul și momentul}.
    Firma fără rând în `public.tenants` (schemele probelor) n-are alegeri."""
    from core import jurnal_actiuni as _ja
    with conn.cursor() as cur:
        tid = _tenant_al_schemei(cur, schema)
        if tid is None:
            return {}
        ev = _ja.evenimente_document(cur, tid, DOCUMENT_ALEGERE, "%04d-%02d/" % (int(an), int(luna)))
    out = {}
    for e in ev:
        sid = str(e["document_ref"]).split("/", 1)[1]
        fel = str(e["felul"] or "").replace("d112_", "", 1)
        if fel not in ALEGERI_CIM:
            continue
        x = out.setdefault(sid, {"alegere": None, "istoric": []})
        x["alegere"] = fel
        x["istoric"].append({"moment": e["moment"], "alegere": fel, "text": ALEGERI_CIM[fel], "operator": e["operator"],
                             "nume_operator": e["nume_operator"]})
    return out


def confirma_alegeri(conn, schema, tenant_id, an, luna, alegeri, ctx):
    """[17.5-K61, AC856] Consemnează alegerile contabilului (`manual.alegeri_cim_fara_zile` = {id salariat (text): „exclude” / „include”})
    în jurnalul acțiunilor firmei, pe conexiunea dată (tranzacția cererii): salariatul trebuie să fie al firmei și să fie, acum, în cazul CIM-ului fără zile
    lucrătoare rămase (eligibilitatea se recalculează, nu se ia de pe ecran). Confirmările pe aceeași cheie (firmă, lună, salariat) se
    serializează (zăvor de tranzacție); o alegere identică cu ultima confirmată nu mai scrie nimic. -> numărul evenimentelor scrise."""
    from core import erori as _erori, jurnal_actiuni as _ja
    from core.common import Perioada
    if not isinstance(alegeri, dict) or not alegeri:
        raise _erori.DateInvalide("Alegerea D112 e goală: alege, pentru fiecare salariat numit, una dintre cele două variante.")
    norm = {}
    for k, v in alegeri.items():
        if not re.fullmatch(r"[0-9]{1,12}", str(k)) or v not in ALEGERI_CIM:
            raise _erori.DateInvalide("Alegerea D112 nu se înțelege: pentru fiecare salariat se trimite „exclude” sau „include”.")
        norm[int(k)] = v
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM salariati WHERE id = ANY(%s)", (sorted(norm),))
        ai_firmei = {(r["id"] if isinstance(r, dict) else r[0]) for r in cur.fetchall()}
    straini = sorted(set(norm) - ai_firmei)
    if straini:
        raise _erori.DateInvalide("Alegerea D112 privește un salariat care nu e al acestei firme (nr. %s): nu se consemnează nimic."
                                  % ", ".join(str(x) for x in straini))
    _prof, sal = pull(conn, schema, Perioada(an=int(an), luna=int(luna)))
    elig = {e["id"]: e for e in cim_fara_zile(sal, an, luna)}
    nu = sorted(sid for sid in norm if sid not in elig)
    if nu:
        nume = {s["id"]: ("%s %s" % (s.get("nume") or "", s.get("prenume") or "")).strip() for s in sal}
        raise _erori.DateInvalide("Alegerea D112 %02d/%d nu se consemnează: %s nu mai are un CIM început în lună fără nicio zi lucrătoare "
                                  "rămasă (are zile lucrătoare, ore sau un drept salarial în lună, ori nu e activ în lună). Reia "
                                  "declarația: aplicația recalculează cine trebuie ales." % (
                                      int(luna), int(an), ", ".join(nume.get(x) or ("salariatul nr. %d" % x) for x in nu)))
    scrise = 0
    with conn.cursor() as cur:
        for sid in sorted(norm):
            ref = _ref_alegere(an, luna, sid)
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("%s:%s:%s" % (DOCUMENT_ALEGERE, tenant_id, ref),))
            cur.execute("SELECT felul FROM public.jurnal_actiuni WHERE firma_id = %s AND document_tip = %s AND document_ref = %s "
                        "ORDER BY id DESC LIMIT 1", (tenant_id, DOCUMENT_ALEGERE, ref))
            r = cur.fetchone()
            if r and (r["felul"] if isinstance(r, dict) else r[0]) == "d112_" + norm[sid]:
                continue
            _ja.inregistreaza(cur, felul="d112_" + norm[sid],
                              descriere="D112 %02d/%d, salariatul nr. %d (CIM fără zile lucrătoare rămase în lună): %s — alegerea contabilului"
                                        % (int(luna), int(an), sid, ALEGERI_CIM[norm[sid]]),
                              uid=(ctx or {}).get("uid"), rol=(ctx or {}).get("rol"), tenant_id=tenant_id,
                              document_tip=DOCUMENT_ALEGERE, document_ref=ref)
            scrise += 1
    return scrise


def _aplica_alegerile(conn, schema, salariati, an, luna):
    """[17.5-K61, AC856] (salariații declarației, cazurile cu alegerea lor): persoanele cu alegerea confirmată „exclude” ies din declarația
    lunii (statul, contractul și pontajul rămân neschimbate); celelalte rămân, marcate ca să nu primească și avertismentul general."""
    elig = cim_fara_zile(salariati, an, luna)
    if not elig:
        return salariati, []
    alegeri = alegeri_confirmate(conn, schema, an, luna)
    cazuri = []
    for e in elig:
        a = alegeri.get(str(e["id"])) or {}
        cazuri.append(dict(e, alegere=a.get("alegere"), istoric=a.get("istoric") or [], optiuni=dict(ALEGERI_CIM), regula=REGULA_S352,
                           sectiunea_a=SECTIUNEA_A, sectiunea_b=SECTIUNEA_B))
    excluse = {c["id"] for c in cazuri if c["alegere"] == "exclude"}
    ids = {e["id"] for e in elig}
    for s in salariati:
        if s.get("id") in ids:
            s["cim_fara_zile"] = True
    return [s for s in salariati if s.get("id") not in excluse], cazuri


def mesaj_alegere_lipsa(cazuri, an, luna):
    """[17.5-K61, AC856] Fraza refuzului când lipsesc alegeri: cine, ce dată, de ce (S35.2) și ce are de făcut contabilul."""
    cine = "; ".join("%s %s (CIM din %s, 0 zile lucrătoare rămase în lună)" % (c["nume"], c["prenume"], c["data_ro"]) for c in cazuri)
    return ("D112 %02d/%d nu se generează și nu se validează până nu alegi pentru %s: fără ore lucrate sau suspendate, validatorul ANAF "
            "respinge declarația cu %s. Alege «%s» sau «%s» și apasă „Confirmă alegerea”." % (
                int(luna), int(an), cine, REGULA_S352, ALEGERI_CIM["exclude"], ALEGERI_CIM["include"]))


def _refuz_alegere_cls():
    from core.erori import RefuzGenerare

    class RefuzAlegereCim(RefuzGenerare):
        """[17.5-K61, AC856] Refuzul generării / validării / intrării în «De depus» cât lipsește alegerea pentru un CIM fără zile lucrătoare:
        ecranul primește persoanele, datele și regula, ca să arate alegerea înaintea oricărui XML."""
        TIP = "D112"

        def __init__(self, cazuri, an, luna):
            super().__init__(mesaj_alegere_lipsa(cazuri, an, luna))
            self.cazuri, self.an, self.luna = cazuri, int(an), int(luna)

        def detaliu(self):
            d = dict(super().detaliu())
            d.update(cod=COD_ALEGERE, an=self.an, luna=self.luna, regula=REGULA_S352, sectiunea_a=SECTIUNEA_A, sectiunea_b=SECTIUNEA_B,
                     optiuni=dict(ALEGERI_CIM), persoane=[{k: c.get(k) for k in ("id", "nume", "prenume", "data_angajare", "data_ro",
                                                                                  "zile_lucratoare_ramase", "alegere", "istoric")}
                                                          for c in self.cazuri])
            return d
    return RefuzAlegereCim


def refuz_alegere_lipsa(res):
    """[17.5-K61, AC856] Refuzul (excepție de ridicat) când rezultatul D112 are cazuri fără alegere confirmată; None altfel."""
    lipsa = [c for c in (getattr(res, "cim_fara_zile", None) or []) if not c.get("alegere")]
    if not lipsa:
        return None
    return _refuz_alegere_cls()(getattr(res, "cim_fara_zile", None) or lipsa, res.an, res.luna)


def genereaza(conn, schema, perioada, *, doar_cim=False):
    """(xml, RezultatD112) — contractul uniform A1: pull -> erori_generare -> calcul_d112 -> build_xml."""
    an, luna = _an_luna(perioada)
    prof, salariati = pull(conn, schema, perioada)
    # [C69, lotul 10] structura ANAF D112 (anaf_surse/d112_struct_anaf.txt:3167): „prenume Prenume C(75) DA  ERR : daca cnp is not null :
    # prenume” — prenumele asiguratului e cerut; generatorul punea „-” (inventat). Lipsa oprește D112 și numește salariatul.
    _fara_pren = [s for s in salariati if not str(s.get("prenume") or "").strip()]
    if _fara_pren:
        raise ValueError("D112 nu se poate genera: %s fără prenume în fișa salariatului (structura ANAF îl cere la fiecare asigurat). "
                         "Completează-l cu „Corectează datele”, în Stat de plată: %s." % (
                             "un salariat e" if len(_fara_pren) == 1 else _cate(len(_fara_pren), "salariat", "salariați") + " sunt",
                             ", ".join("%s (CNP %s)" % (x.get("nume") or "?", x.get("cnp") or "?") for x in _fara_pren)))
    # [lotul 12, C133] OPANAF 605/2026 anexa 2, secțiunea „Date de identificare ale asiguratului”, pct.12: „Motivul exceptării - se
    # completează în cazul în care caseta de la pct.11 a fost completată cu valoarea «1»”. Salariatul scutit fără motiv ieșea cu `asigExc`
    # 0 (neexceptat), deși statul nu-i calcula contribuția minimă — declarația contrazicea statul, tăcut. Lipsa oprește D112 și numește
    # salariatul (fișele vechi și cele importate fără motiv; motivul se alege în Stat de plată, la „De verificat”).
    _fara_motiv = [s for s in salariati if s.get("scutit") and str(s.get("motiv_exceptare") or "").strip() not in ("1", "2", "3", "4", "5")]
    if _fara_motiv:
        raise ValueError("D112 nu se poate genera: %s scutit de contribuția minimă fără motivul scutirii (D112 îl declară, OPANAF 605/2026 "
                         "anexa 2, pct.12). Alege-l în Stat de plată, la „De verificat”: %s." % (
                             "un salariat e" if len(_fara_motiv) == 1 else _cate(len(_fara_motiv), "salariat", "salariați") + " sunt",
                             ", ".join("%s (CNP %s)" % (x.get("nume") or "?", x.get("cnp") or "?") for x in _fara_motiv)))
    _er = erori_generare(prof)
    if _er:
        raise ValueError("D112 nu se poate genera: " + " ".join(_er))
    # POARTA A DOUA CALE pe valorile EMISE (B, 05.08.2026): generam XML INTAI (_d112_genereaza scrie
    # contributiile emise B4_8/B4_6 inapoi in salariati), apoi reconciliem ce PLEACA la ANAF. Inainte poarta
    # vedea PRE-emisia din pull (blind-spot pe layerul de emisie - descoperit pe CM). Divergenta = HARD-BLOCK
    # care numeste ambele valori. Vezi core/d112_reconciliere.py.
    # [17.5-K61, AC856] CIM fără nicio zi lucrătoare rămasă: alegerea confirmată a contabilului decide dacă persoana intră în luna aceasta
    speciale = [] if doar_cim else getattr(salariati, "contracte", ())
    salariati, _cazuri = _aplica_alegerile(conn, schema, salariati, an, luna)
    calc = calcul_d112(prof, salariati, an, luna)
    if speciale:
        from core import repo_contracte_speciale, d112_contracte
        validate = [r for r in speciale if r["cnp"] and r["status"] == "validata"]
        if validate:
            from datetime import date
            from core.common import cota
            d112_contracte.include(calc, validate, cota("cam", date(an, luna, 1))[0])
        calc.rezultat.avertismente.extend(repo_contracte_speciale.avertismente(speciale))
        calc.rezultat.contracte_fara_persoana = repo_contracte_speciale.avertismente([r for r in speciale if not r["cnp"]])
    calc.rezultat.cim_fara_zile = _cazuri
    for c in _cazuri:
        if c["alegere"] == "include":
            calc.rezultat.avertismente.append(
                "D112 %02d/%d: %s %s (CIM din %s, 0 zile lucrătoare rămase) rămâne în declarație, cum a ales contabilul: validatorul ANAF "
                "respinge declarația cu %s, deci nu se poate pune în «De depus». Poți schimba alegerea din Declarații › D112."
                % (luna, an, c["nume"], c["prenume"], c["data_ro"], REGULA_S352))
    from core import rectificativa as _rect
    _rect.aplica(calc.rezultat, _rect.stabileste(conn, schema, "d112", an, luna))   # [C77]
    xml = build_xml(calc)
    from core.d112_reconciliere import verifica_reconciliere
    verifica_reconciliere(conn, schema, an, luna, salariati)
    from core.reconciliere_emis import verifica_d112 as _vd112
    _vd112(xml)   # poarta pe ARTEFACT: totalPlata_A == suma A_datorat emise (self-consistency lossless)
    return xml, calc.rezultat
