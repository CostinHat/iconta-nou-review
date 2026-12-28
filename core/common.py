"""
core/common.py — STRAT COMUN MIC ȘI STABIL.

Singurul cod partajat între module. Conține:
  - normalizare bani (Decimal): _dec, _q
  - contractul de rezultat al verificărilor (ok/cod/mesaj/așteptat/găsit/temei/nivel)
  - dicționarul unic coduri -> (mesaj, temei) — nicio greșeală fără justificare
  - tabela de cote/plafoane cu DATĂ de valabilitate (din când e validă o valoare)

Reguli de dependență (graf aciclic, fără interferențe între module):
  - modulele importă DOAR din common
  - common NU importă din module
  - main.py importă din module; modulele NU știu de main.py
"""
from __future__ import annotations
import os
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from core.pdf_util import data_ro as _data_ro   # DS cap.4: data pentru om, sursa unică (pdf_util nu importă nimic din core)
from core.text_structurat import TextStructurat  # [C1, 07.10.2026] copierea păstrează structura

VERSIUNE_COMMON = "2026.1"


@dataclass(frozen=True)
class Perioada:
    """Obiect valoare pentru perioada unei declaratii (contract uniform A1, 31.07.2026).

    Inlocuieste params divergenti (an/trim/luna). Fiecare declaratie citeste ce-i trebuie:
    lunare -> luna; trimestriale (d100) -> trim; anuale (d101/d205) -> nici luna nici trim.
    pull() foloseste interval() pentru fereastra de date [inceput, sfarsit)."""
    an: int
    luna: int | None = None
    trim: int | None = None

    def interval(self):
        """(inceput, sfarsit) - fereastra semi-deschisa [inceput, sfarsit) pentru pull."""
        if self.luna is not None:
            inc = date(self.an, self.luna, 1)
            sf = date(self.an + 1, 1, 1) if self.luna == 12 else date(self.an, self.luna + 1, 1)
        elif self.trim is not None:
            m0 = (self.trim - 1) * 3 + 1
            inc = date(self.an, m0, 1)
            sf = date(self.an + 1, 1, 1) if self.trim == 4 else date(self.an, m0 + 3, 1)
        else:
            inc, sf = date(self.an, 1, 1), date(self.an + 1, 1, 1)
        return inc, sf


def perioada_tva_tip(prof):
    """Tipul perioadei fiscale TVA (L/T/S/A) din VECTORUL FISCAL al firmei
    (firma_profil.tip_decont). [06.08.2026, conditia Costin] FARA default tacit:
    lipsa/necunoscut -> eroare (NU 'L'). Decontul TVA (D300/D394) urmeaza aceasta perioada."""
    raw = str((prof or {}).get("tip_decont") or "").strip().lower()
    if not raw:
        raise ValueError(
            "Perioada fiscală TVA nu e completată în Vectorul fiscal — fără ea nu se poate ști la ce "
            "interval se depun decontul de TVA (D300/D394) și fișierul SAF-T (D406). Alege "
            "lunar sau trimestrial la Date firmă → Vector fiscal.")
    if raw in ("l", "t", "s", "a"):
        return raw.upper()
    if "trim" in raw:
        return "T"
    if "sem" in raw:
        return "S"
    if raw.startswith("an"):
        return "A"
    if raw.startswith("lun") or raw == "l":
        return "L"
    raise ValueError(
        "Perioada fiscală TVA din Vectorul fiscal are o valoare pe care nu o recunosc: %r. "
        "Alege lunar, trimestrial, semestrial sau anual la Date firmă → Vector fiscal." % raw)


DECONT_LUNG = {"L": "lunar", "T": "trimestrial", "S": "semestrial", "A": "anual"}


def tip_decont_lung(tip_decont):
    """Periodicitatea decontului TVA in forma LUNGA canonica ('lunar'/'trimestrial'/'semestrial'/'anual')
    pentru UI, din ORICE conventie stocata: litera legacy 'L'/'T' (seed transa2) SAU forma lunga.
    None la gol/necunoscut - FARA default tacit (DEFAULT_FISCAL_TACIT). Parsarea = perioada_tva_tip
    (sursa unica); normalizam la GRANITA UI (citeste/citeste_date/portal), unde frontendul compara pe
    forma lunga (decont==='lunar'). Motoarele fiscale NU folosesc asta - parseaza raw prin perioada_tva_tip."""
    if not (tip_decont or ""):
        return None
    try:
        return DECONT_LUNG.get(perioada_tva_tip({"tip_decont": tip_decont}))
    except ValueError:
        return None


def fereastra_d406(prof, an, luna):
    """(inceput, sfarsit) semi-deschis al RAPORTARII SAF-T, dupa perioada fiscala TVA.

    TEMEI (`anaf_surse/opanaf_1783_2021_saft_d406.txt`, Anexa 4):
      pct. 2 — D406 se transmite „lunar sau trimestrial, urmand perioada fiscala aplicabila
               pentru taxa pe valoarea adaugata"; cine are TVA semestrial sau anual depune
               D406 **trimestrial**;
      pct. 3 — cine NU e inregistrat in scopuri de TVA depune **trimestrial**.

    [R165, 05.09.2026] STA AICI, NU IN `d406.py`, si nu e o intamplare de asezare. Fereastra e
    o regula FISCALA, nu un detaliu al generatorului: o folosesc si generatorul, si oglinda de
    reconciliere (a doua cale), iar aceea **nu are voie sa importe generatorul** — garda
    `test_d406_reconciliere::test_non_tautologie` o spune, si are dreptate: o a doua cale care
    isi ia codul din prima nu mai verifica nimic. Dar nici doua definitii ale aceleiasi
    ferestre nu se pot scrie: divergenta lor tacuta E chiar defectul R165. Singura iesire e un
    al treilea loc, neutru, de unde o iau amandoua fara sa se atinga.

    Ajutoarele sunt cele ale decontului (`perioada_tva_tip` + `fereastra_tva`), pe care D300 le
    foloseste din 06.08.2026. Ce e propriu lui D406 e MAPAREA: S si A cad pe T.
    """
    return fereastra_tva(Perioada(an, luna=luna), perioada_d406_tip(prof))


def perioada_d406_tip(prof):
    """"L" / "T" — perioada de raportare SAF-T a firmei (OPANAF 1783/2021 anexa 4): pct. 2 — D406 se transmite „lunar sau trimestrial,
    urmând perioada fiscală aplicabilă pentru taxa pe valoarea adăugată”, iar cine are TVA pe semestru sau an „transmit Declaraţia
    informativă D406 trimestrial”; pct. 3 — „Contribuabilii care nu sunt înregistraţi în scopuri de TVA transmit Declaraţia informativă
    D406 trimestrial”. SURSA UNICĂ (deficiența C2, 10.10.2026): fereastra datelor (`fereastra_d406`) ȘI periodicitatea din selector și
    din dispecer (`declaratii_api.periodicitate_firma`) — până azi selectorul oferea D406 lunar neplătitorului. ValueError (vector TVA
    incomplet) la plătitorul fără perioadă fiscală, ca `perioada_tva_tip`."""
    if not (prof or {}).get("platitor_tva"):
        return "T"                     # pct. 3
    tip = perioada_tva_tip(prof)
    return "T" if tip in ("S", "A") else tip      # pct. 2, teza a doua


def fereastra_tva(perioada, tip):
    """(inceput, sfarsit) semi-deschis [inceput, sfarsit) pentru decontul TVA, functie de
    PERIOADA FISCALA (tip=L/T/S/A). Decupleaza ETICHETA (perioada.luna, pusa in XML: 3/6/9/12
    pentru trimestrial) de FEREASTRA DE DATE (trimestrul intreg). perioada.luna = ancora."""
    an, luna = perioada.an, perioada.luna
    if luna is None:
        raise ValueError("fereastra_tva cere perioada.luna (ancora)")  # invariant-intern-ok: argumentul apelantului, nu date introduse
    if tip == "L":
        sf = date(an + 1, 1, 1) if luna == 12 else date(an, luna + 1, 1)
        return date(an, luna, 1), sf
    if tip == "T":
        q = (luna - 1) // 3 + 1
        m0 = (q - 1) * 3 + 1
        sf = date(an + 1, 1, 1) if q == 4 else date(an, m0 + 3, 1)
        return date(an, m0, 1), sf
    if tip == "S":
        if luna <= 6:
            return date(an, 1, 1), date(an, 7, 1)
        return date(an, 7, 1), date(an + 1, 1, 1)
    if tip == "A":
        return date(an, 1, 1), date(an + 1, 1, 1)
    raise ValueError("tip perioada TVA necunoscut: %r" % tip)


def cheie_manual(manual, *permise):
    """Valideaza cheile unui dict `manual` contra listei PERMISE si intoarce dict-ul (sau {}).

    O cheie NECUNOSCUTA ridica eroare - nu se ignora tacut. Un typo ({"kota":"1"} in loc de
    {"cota":"1"}) altfel s-ar scurge in implicit si ar produce o cifra plauzibila si gresita -
    aceeasi clasa cu "or 21" / "NULL = absenta". Un dict deschis e groapa pentru greseli de tastare."""
    m = manual or {}
    necunoscute = [k for k in m if k not in permise]
    if necunoscute:
        raise ValueError("chei 'manual' necunoscute: %s (permise: %s)" % (
            sorted(necunoscute), sorted(permise)))
    return m


def cfg(cheie, default="", cast=str):
    """Config din env citită LA APEL, nu la import (item 5 DE_FACUT). Ordinea de
    import devine irelevantă (nu mai îngheață o valoare goală sub pytest), iar o
    valoare schimbată în env nu mai cere restart de proces ca să fie citită.
    `default` e string (ca env), `cast` îl convertește la tipul real (int/float)."""
    return cast(os.environ.get(cheie, default))


def cfg_secret(cheie):
    """Secret din env, citit LA APEL, cu EXCEPȚIE DURĂ la absență/gol — NICIODATĂ default,
    NICIODATĂ None tăcut. Un secret gol pe o cheie HMAC = bypass complet de autentificare
    (tokenuri forjabile cu cheie goală, publică). De aceea nu are default (vezi DECIZII 22.07).
    Se folosește pentru JWT_SECRET etc. — nu pentru config obișnuit (ăla e cfg())."""
    v = os.environ.get(cheie, "")
    if not v:
        raise RuntimeError(
            "secret obligatoriu absent din env: %s — refuz să semnez/verific cu cheie goală "
            "(ar face tokenurile forjabile). Setează %s în env." % (cheie, cheie))
    return v


# ── [R138, 04.09.2026] CE E O ADRESA DE EMAIL ────────────────────────────────
# Masurat, nu presupus: din cele SASE locuri care refuza cu `EMAIL_INVALID`, unul singur verifica
# formatul (`POST /auth/register`, prin regexul de mai jos). Patru se multumeau cu `"@" not in email`
# — iar toate patru CREEAZA UN CONT sau TRIMIT UN EMAIL: `/asistenti` (insereaza un `angajat` si
# trimite invitatia), `/tenants/{}/acces-client`, `/portal/acces-cont/email`, `/portal/acces-cont/acces`.
# Al saselea (`/facturi/{}/email`) cerea si un punct, undeva.
#
# Gasit apasand: sonda de ecran a umplut formularul «Adauga asistent» cu `«»@#$%` — care CONTINE un
# `@` —, deci refuzul n-ar fi cazut si aplicatia ar fi facut un cont de utilizator cu numele ala.
#
# Regexul nu e nou si nu l-am inventat aici: e cel care traia deja in `main.py` (`[email_valid_v1]`)
# si, copiat, in `core/notificari_scadenta.py`. Ce s-a schimbat e ca acum e UNUL. *Aceeasi aplicatie
# stia raspunsul intr-un loc si nu-l avea in altul — a patra instanta a clasei in doua zile.*
#
# CE NU AFIRMA: ca adresa EXISTA. Verifica forma, nu destinatarul — de-aia numele e `email_valid`,
# nu `email_bun`, si de-aia esecul trimiterii ramane tratat separat (R73).
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ── [R155, 05.09.2026] CE E O IMAGINE ────────────────────────────────────────
# Gasit apasand: un fisier TEXT numit `.png`, incarcat la «Adaugă document (pozează /
# încarcă)», ajungea la furnizorul de AI si se intorcea cu «nu am putut citi bonul; incearca
# o poza mai clara». Doua lucruri stricate intr-o propozitie: cauza numita gresit (fisierul nu
# era o poza neclara — nu era o poza) si o indrumare pe care omul o poate urma la nesfarsit.
# *Un instrument care intoarce «n-am putut» acolo unde ar trebui sa spuna «nu recunosc»
# ascunde chiar felul intrarii* — capcana 16 din predare, pe alt obiect.
#
# Tipul se ia din PRIMII OCTETI, nu din `content_type`-ul trimis de browser (care se deduce
# din extensie, deci minte exact in cazul asta) si nu din numele fisierului — METODA §23:
# structura, nu text. Mulțimea e cea pe care o accepta `ai_client.citeste_imagini`.
_MAGIE_IMAGINE = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
)


def tip_imagine(octeti):
    """Tipul MIME citit din octetii fisierului, sau None daca nu e o imagine cunoscuta."""
    b = bytes(octeti or b"")
    for magie, tip in _MAGIE_IMAGINE:
        if b.startswith(magie):
            return tip
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    return None


def email_valid(e):
    """True daca `e` are FORMA unei adrese de email. Nu spune ca adresa exista."""
    return bool(e) and bool(_EMAIL_RE.match(str(e).strip()))


# ── [R148, 05.09.2026] CE DATA DECIDE COTA, cand documentul are alta ────────────────────────
# Decizia lui Costin (`DECIZII.md` 33) spune ca legalitatea se citeste pe PERIOADA, si adauga:
# *„data operatiunii decide ce cote sunt legale — sau EXIGIBILITATEA, unde difera"*. Aici e locul
# unde difera, cu textul legii citit la sursa (`anaf_surse/cod_fiscal_227_2015_consolidat.txt`):
#
#   art. 291 alin. (8): *„Cota aplicabila pentru achizitii intracomunitare de bunuri este cota
#   aplicata pe teritoriul Romaniei pentru livrarea aceluiasi bun si care este in vigoare la data la
#   care intervine EXIGIBILITATEA taxei."*
#
#   art. 284 alin. (2): exigibilitatea AIC intervine *„la data emiterii facturii ... ori in cea de-a
#   15-a zi a lunii urmatoare celei in care a intervenit faptul generator, daca nu a fost emisa nicio
#   factura/autofactura pana la data respectiva."*
#
# Deci: exigibilitate = **MIN(data facturii, ziua 15 a lunii urmatoare faptului generator)**.
#
# REGULA EXISTA DEJA IN APLICATIE — dar numai in SQL, in `core/d390.py:491`, unde incadreaza
# operatiunea in perioada de declarare (`LEAST(f.data_emitere, ...)`). Aceeasi operatiune era asezata
# in declaratie pe exigibilitate si i se valida cota pe data facturii: **doua date pentru acelasi
# fapt**. Aici regula devine un fapt scris o data, in Python; expresia SQL din `d390` ramane, si e
# numita acolo, ca sa nu se creada ca sunt doua reguli.
def exigibilitate_aic(data_factura, data_fapt_generator=None):
    """Data la care devine exigibila taxa pentru o achizitie intracomunitara (art. 284 alin. 2).

    Fara `data_fapt_generator` nu se poate calcula termenul de 15 zile, deci ramane data facturii —
    exact ce face si `d390`. *Limita e declarata, nu ascunsa: cand faptul generator lipseste,
    exigibilitatea se PRESUPUNE a fi data facturii.*"""
    df = _ca_data(data_factura)
    if not data_fapt_generator:
        return df
    fg = _ca_data(data_fapt_generator)
    luna_urm = date(fg.year + (1 if fg.month == 12 else 0), 1 if fg.month == 12 else fg.month + 1, 15)
    return min(df, luna_urm)


def azi_ro(acum=None):
    """Data calendaristică în Europe/Bucharest, pentru VERDICTE de zi (la termen vs întârziat,
    fereastra UIT e-Transport, cron alerte) — robustă la fusul procesului, spre deosebire de
    date.today() care urmează OS TZ și ar sări ziua pe un server UTC. Se folosește DOAR unde ziua
    decide un verdict; restul (afișare/context) rămâne date.today(). `acum` (datetime aware) =
    hook de test determinist. Vezi DECIZII 22.07."""
    import datetime, zoneinfo
    buc = zoneinfo.ZoneInfo("Europe/Bucharest")
    acum = acum if acum is not None else datetime.datetime.now(buc)
    return acum.astimezone(buc).date()

_CENT = Decimal("0.01")

# nivelurile unei probleme semnalate
BLOCANT = "blocant"        # nu se poate depune/contabiliza
AVERTISMENT = "avertisment"  # legal, dar riscant (ex. sold peste plafon)


def stare_din_nivel(nivel):
    """Mapare UNICA nivel-motor -> stare de verdict. Randarea NU-si mai alege culoarea: deriva din
    nivelul DECLARAT de motor. BLOCANT -> rosu, AVERTISMENT -> galben, absent/necunoscut -> gri
    (nu inventa severitate la randare; lipsa nivelului la un motor = decizie de fond, nu default de
    culoare). NB: galbenul din pastila-firma (semafor de lista) e ALTA axa - nu se imprumuta cu asta.
    Vezi DECIZII 23.07 (doua axe: severitate constatare vs escaladare pastila)."""
    return {BLOCANT: "rosu", AVERTISMENT: "galben"}.get(nivel, "gri")


_RANG_STARE = {"verde": 1, "galben": 2, "rosu": 3}  # gri (necunoscut) = 0: NU escaladeaza pastila


def pastila_firma(base, constatari):
    """Pastila-firma (semafor de lista) = ESCALADARE: severitatea MAXIMA intre starea de baza (declaratii)
    si constatarile firmei. NU poate DEPASI max(constatari) - supra-escaladarea erodeaza increderea in
    semafor: un rosu pe lista care 'minte' (blocant afara, doar avertisment inauntru) invata contabilul ca
    rosul minte, si va ignora si rosurile reale. Un SINGUR loc, nu escaladari imprastiate cu literal per
    verificator. gri (necunoscut, 'nu pot verifica') NU escaladeaza - nu face firma necompletata; base 'gri'
    se pastreaza daca nimic confirmat nu escaladeaza. EXPLICIT, fiindca aici a fost indus in eroare
    cititorul (si codul, pana la 20.08): o constatare VERDE nu poate scoate firma din gri - doar una
    CONFIRMATA (galben/rosu) o poate. Verdele e o afirmatie; griul spune ca afirmatia nu se poate face. constatari = [{'stare': ...}, ...]. Vezi DECIZII 23.07."""
    # [deficiența 220, decizia Costin 10.10.2026: „Roșu înseamnă termen depășit.”] O constatare (neconcordanță, declarație nedepusă
    # înainte de termen, regim TVA divergent) urcă firma CEL MULT la galben; roșul vine numai din starea de bază — o restanță
    # (`control_fiscal_api._stare`: termen trecut, nedepusă). Gardat: `core/test_rosu_termen_depasit.py`.
    rang = max([_RANG_STARE.get(base, 0)] + [min(_RANG_STARE.get((c or {}).get("stare"), 0), _RANG_STARE["galben"]) for c in constatari])
    # [gri_nu_devine_verde 20.08.2026] VERDELE E O AFIRMATIE — „am verificat si e in regula". GRIUL spune
    # ca afirmatia NU SE POATE FACE. O afirmatie partial imposibila nu devine adevarata prin partea care
    # s-a putut face. Aceeasi propozitie ca la indicatorul de patru ochi: verdele e afirmatia ca lucrurile
    # functioneaza, nu decorul.
    # Gri si verde sunt pe AXE DIFERITE: verde/galben/rosu masoara GRAVITATEA, gri masoara CUNOASTEREA.
    # `max` peste amandoua e o eroare de categorie - gri avea rangul 0, deci orice constatare VERDE (rang 1)
    # il stergea, desi verdele nu escaladeaza nimic. O problema CONFIRMATA (galben/rosu) bate o necunoastere;
    # o absenta confirmata de problema (verde) NU o rezolva.
    # Efect masurat inainte de fix (cabinet 1968): pastila arata 2 firme verzi, AMANDOUA cu baza gri -
    # lista de firme curate a contabilului era falsa in intregime. Vezi DECIZII 20.08. Gardat:
    # core/test_pastila_gri.py.
    if base == "gri" and rang < _RANG_STARE["galben"]:
        return "gri"
    return base if rang == 0 else {1: "verde", 2: "galben", 3: "rosu"}[rang]


# ============================================================
#  BANI — Decimal, niciodată float
# ============================================================
def _dec(x) -> Decimal:
    """Normalizează la Decimal. Acceptă int/float/Decimal sau string RO ('1.234,56')."""
    if isinstance(x, Decimal):
        return x
    if isinstance(x, (int, float)):
        return Decimal(str(x))
    s = str(x).strip().replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return Decimal(s)


def _q(x) -> Decimal:
    """Rotunjește la 2 zecimale (ban)."""
    return _dec(x).quantize(_CENT, rounding=ROUND_HALF_UP)


def este_decimal(x) -> bool:
    """Gardă: un ban trebuie să fie Decimal, nu float. Folosit de teste."""
    return isinstance(x, Decimal)


# ============================================================
#  DICȚIONAR UNIC DE GREȘELI — cod -> (mesaj_șablon, temei legal)
#  Nicio eroare nu poate fi semnalată fără intrare aici.
# ============================================================
CODURI = {
    # — partidă dublă / note —
    "NOTA_NEECHILIBRATA": (
        "Notă neechilibrată: debit {debit} ≠ credit {credit}.",
        "OMFP 1802/2014 — principiul partidei duble"),
    "TREZORERIE_NEGATIVA": (
        # [17.5-F8 pct. 12 a, AC221] soldul creditor se spune fără dublă negație („sold creditor 20.000,00 lei”, nu „-20.000,00”): `sold` e mărimea lui
        "Cont de trezorerie {cont} cu sold creditor {sold} lei: nu poți avea bani negativi în casă sau în cont.",
        "OMFP 1802/2014 — conturi de trezorerie (clasa 5)"),
    # — TVA —
    "TVA_COTA_GRESITA": (
        "TVA declarat {gasit} lei, dar baza {baza} × {cota_pct}% = {asteptat} lei. Diferență {diferenta} lei.",
        "Legea 141/2025 — cota standard TVA 21% din 01.08.2025"),
    # [R33 b′′, 26.08.2026] BALANTA_INEGALA a fost SCOASA. Nu era o verificare: era o
    # tautologie. `verificatoare.balanta()` adauga ACEEASI suma pe rulaj_d[debit] si pe
    # rulaj_c[credit], deci totalul debitor si cel creditor sunt egale PRIN CONSTRUCTIE pe
    # intrarea pe care i-o da main._verificari_contabile. Masurat pe 2000 de seturi aleatoare
    # (inclusiv cu conturi NULL si goale): 0 in care ar putea diferi. Egalitatea Sigma debit =
    # Sigma credit se verifica acum unde se POATE rupe - pe liniile brute ale ledgerului, in
    # core/echilibru_perioada.py, cu LEDGER_DEZECHILIBRAT de mai jos.
    "LEDGER_DEZECHILIBRAT": (
        "Partidă dublă ruptă pe {perioada}: Σ debit {debit} ≠ Σ credit {credit} "
        "(diferență {diferenta} lei) — există linii cu o parte lipsă.",
        "OMFP 1802/2014 — principiul partidei duble"),
    "ORFANI_IN_LEDGER": (
        "{linii} la o înregistrare care nu există — referință ruptă.",   # linii = cate(n, "linie contabilă trimite", "linii contabile trimit")
        "OMFP 1802/2014 — înregistrările contabile se sprijină pe documente justificative"),
    "BALANTA_SI_DEZECHILIBRATA": (
        "Solduri inițiale dezechilibrate: diferența {diferenta_solduri} lei "
        "(SI debitoare ≠ SI creditoare) — verifică introducerea soldurilor.",
        "OMFP 1802/2014 — egalitatea balanței de verificare"),
    # — plafoane numerar (Legea 70/2015) —
    "PLAFON_SOLD_CASA": (
        "Sold casierie {gasit} lei la sfârșitul zilei {zi} > plafon {asteptat} lei.",
        "Legea 70/2015 art. 4^2 — plafon sold casierie"),
    "PLAFON_INCASARE_PJ": (
        "Încasare {gasit} lei de la persoana juridică {partener} > {asteptat} lei/zi.",
        "Legea 70/2015 art. 3 alin. (1) lit. a)"),
    "PLAFON_INCASARE_PJ_CC": (
        "Încasare {gasit} lei de la {partener} (magazin cash and carry) > {asteptat} lei/zi.",
        "Legea 70/2015 art. 3 alin. (1) lit. b)"),
    "PLAFON_PLATA_PJ": (
        "Plată {gasit} lei către persoana juridică {partener} > {asteptat} lei/zi.",
        "Legea 70/2015 art. 3 alin. (1) lit. c)"),
    "PLAFON_PLATA_PJ_TOTAL": (
        "Total plăți către persoane juridice {gasit} lei în ziua {zi} > {asteptat} lei.",
        "Legea 70/2015 art. 3 alin. (1) lit. c)"),
    "PLAFON_PLATA_CC_TOTAL": (
        "Total plăți către magazine cash and carry {gasit} lei în ziua {zi} > {asteptat} lei.",
        "Legea 70/2015 art. 3 alin. (1) lit. d)"),
    "PLAFON_PF": (
        "Operațiune {gasit} lei cu persoana fizică {partener} > {asteptat} lei.",
        "Legea 70/2015 art. 4 alin. (1)"),
    "PLAFON_AVANS": (
        "Avans spre decontare {gasit} lei pentru {partener} > {asteptat} lei/zi.",
        "Legea 70/2015 art. 3 alin. (1) lit. e) (OUG 115/2023)"),
    # — declarații / scadențe —
    "DECLARATIE_INTARZIATA": (
        "Declarația {tip} pentru {perioada} avea termen {scadenta} — depășit.",
        "Calendar ANAF — termen depunere"),
}


def problema(cod, nivel=BLOCANT, **campuri):
    """
    Construiește o problemă semnalată cu justificare completă.
    Niciodată doar 'False' sau []: întotdeauna ce e greșit, ce se aștepta, temeiul.
    """
    if cod not in CODURI:
        raise ValueError(f"cod de eroare neînregistrat în common.CODURI: {cod!r}")  # invariant-intern-ok: registrul de coduri, eroare de program
    sablon, temei = CODURI[cod]
    # Câmpurile MONETARE se formatează canonic (1.234,56) DOAR pentru mesaj — șabloanele CODURI au deja
    # sufixul „lei", deci bani() fără monedă. Valorile brute rămân în return (folosite programatic de
    # apelanți). Sursă unică de formatare: pdf_util.bani (DS cap.7). Orice câmp monetar NOU dintr-un
    # șablon TREBUIE adăugat aici, altfel se randează brut (garda .py nu vede șabloanele .format).
    from core.pdf_util import bani, data_ro
    MONEDA_CAMP = {"gasit", "asteptat", "baza", "diferenta", "diferenta_solduri", "debit", "credit", "sold"}
    # [17.5-Q10, F015] câmpurile de DATĂ ale șabloanelor („în ziua {zi}”, „termen {scadenta}”) se scriu ca restul ferestrei (zz.ll.aaaa,
    # pdf_util.data_ro — sursa unică), nu ISO („2026-11-25”); valoarea brută rămâne în return
    DATA_CAMP = {"zi", "scadenta"}
    afis = {k: (bani(v) if k in MONEDA_CAMP and v is not None else data_ro(v) if k in DATA_CAMP and v is not None else v)
            for k, v in campuri.items()}
    try:
        mesaj = sablon.format(**afis)
    except KeyError as e:
        raise ValueError(f"lipsește câmpul {e} pentru mesajul codului {cod!r}")
    return {"ok": False, "cod": cod, "nivel": nivel,
            "mesaj": mesaj, "temei": temei, **campuri}


def ok():
    """Rezultat pozitiv (fără problemă)."""
    return {"ok": True}


def nomenclator_cerut(camp, optiuni):
    """Mesajul de refuz cand un camp discriminator lipseste sau nu e din nomenclatorul lui.

    **DE CE EXISTA** (lotul 3 al campaniei, 04.09.2026). Treisprezece rute si unsprezece module
    refuzau cu `"operatie: dividend|regularizare|imprumut"` — o enumerare fara verb. Ea spune ce se
    accepta, dar nu spune ca ceva LIPSESTE, nici de ce campul nu poate avea o valoare implicita.
    Un contabil care primeste asta nu stie daca a gresit valoarea sau a uitat campul.

    **CE NU SPUNE, declarat:** ce s-a primit. Inlocuirea celor peste douazeci de locuri s-a facut
    MECANIC, iar numele variabilei care poarta valoarea difera de la un modul la altul (`op`, `fel`,
    `tip`, `moment`, `actiune`); a le lega pe toate ar fi cerut rescrierea fiecarui apel cu mana,
    cu riscul de a lega gresit unul. Valoarea trimisa e in cererea omului, iar campul si asteptarea
    sunt aici."""
    lista = optiuni if isinstance(optiuni, str) else "|".join(optiuni)
    return ("Câmpul `%s` lipsește sau nu e una dintre valorile pe care le cunoaște operațiunea: "
            "%s. Nu are valoare implicită — felul operațiunii se consemnează, nu se ghicește."
            % (camp, ", ".join(x for x in lista.split("|") if x)))


def cota_ceruta(corp):
    """Cota TVA dintr-un corp de cerere API, OBLIGATORIE — regula bazei nule.

    Absenta (cheie lipsa / None) = intrare INCOMPLETA -> ValueError; NU se ghiceste o cota
    implicita, nici macar cota standard (un default cu common.cota() ar fi tot o valoare
    inventata, doar actualizata). Apelantul (endpoint) prinde ValueError -> HTTP 422.

    0 (scutit / neplatitor TVA) e VALOARE VALIDA, nu absenta: se distinge None de 0 si se
    intoarce 0 ca atare.
    """
    c = corp.get("cota")
    if c is None:
        raise ValueError("cotă TVA obligatorie: operațiunea trebuie să declare explicit cota "
                         "(o operațiune fără cotă e intrare incompletă, nu cotă standard)")
    # [lotul 5, 04.09.2026] Pana azi se cerea doar sa EXISTE. Probat: `POST /achizitie-ic` cu
    # `cota=99` intorcea `200` si scria in evidenta TVA 990 la o baza de 1000 — o cota inventata,
    # cu taxare inversa, care intra in D300 si in D390. Aceeasi gaura pe cele 35 de operatiuni care
    # trec pe-aici. Data se ia DIN CORP (`data` e numele uniform la rutele de nota si de achizitie),
    # deci nu se schimba niciun apelant.
    #
    # **LIMITA RIDICATA [R146, 05.09.2026].** Pana azi scria aici: „un corp fara `data` nu se poate
    # verifica — cotele legii depind de perioada —, si atunci se pastreaza comportamentul de dinainte:
    # se cere sa existe, atat." Adica, exact cand verificarea era imposibila, se renunta la ea.
    #
    # Decizia lui Costin (05.09.2026) taie chiar aici: *„cota se valideaza fata de PERIOADA in care a
    # fost in vigoare, nu fata de o lista de cote acceptate. Data operatiunii decide ce cote sunt
    # legale. O cota istorica pe o factura din perioada ei e corecta; aceeasi cota pe o factura de azi
    # e o cifra valida si falsa care sub-declara."* Daca data decide legalitatea, atunci **fara data
    # nu exista legalitate de verificat** — deci nu se trece mai departe, se refuza.
    #
    # *Masurat inainte de a schimba: toate cele 17 locuri care valideaza o cota o compara deja cu
    # perioada, prin `cote_tva_in_vigoare(data)`. Nicaieri nu se compara cu o lista fixa de valori.
    # Singura gaura era asta: absenta datei, care oprea verificarea in loc s-o refuze.*
    _d = corp.get("data")
    if not _d:
        raise ValueError("Data operațiunii e obligatorie pentru a verifica cota de TVA: cotele "
                         "legale se schimbă în timp (art. 291 Cod fiscal), iar fără dată nu se "
                         "poate ști care erau în vigoare.")
    if _d:
        try:
            _dd = _d if hasattr(_d, "year") else date.fromisoformat(str(_d)[:10])
        except (ValueError, TypeError):
            return c            # data invalida se refuza in alta parte, cu mesajul ei
        _permise, _temeiuri = cote_tva_in_vigoare(_dd)
        if _permise is not None:
            try:
                _v = Decimal(str(c))
            except Exception:
                _v = None
            if _v is None or _v not in _permise:
                raise ValueError(
                    "Cota de TVA %s%% nu există în legea română (art. 291 Cod fiscal) la data "
                    "operațiunii (%s). Cotele "
                    "de atunci: %s. Temei: %s."
                    % (c, _data_ro(_dd), ", ".join("%s%%" % x for x in sorted(_permise)),
                       "; ".join(sorted({str(t) for t in _temeiuri}))))
    return c


class Temei(TextStructurat):
    """Temei fiscal STRUCTURAT si citabil mecanic (CLAUDE.md 3.1).

    Subclasa de str: se comporta ca string-ul de citare canonic (afisare, JSON, `in`, concatenare),
    dar poarta campurile structurate - tip/nr/an/art/alin/lit/data_in/data_out/url + verificat_la/de_cine.
    Roluri:
      - GREP la o schimbare de lege: gasesti TOATE locurile care citeaza un act.
      - data_out NU se scrie de mana - se DERIVA din succesor (_deriva_data_out): predecesorul primeste
        data_out = ziua dinaintea lui data_in a succesorului; valoarea CURENTA are data_out None (in
        vigoare). O lege spune de CAND intra, nu pana cand (Modelul de temei 01.08, pct.1).
      - verificat_la/de_cine: cand si de cine a fost confirmata valoarea la sursa. Semnalul de deriva e
        VECHIMEA CONFIRMARII (raport intern cote_neconfirmate), NU o expirare inventata (pct.2).
    """
    NIVELE_SURSA = ("MO", "REDARE", "INTERPRETARE_OFICIALA", "PRACTICA")

    @property
    def avertisment_forma(self):
        """[17.5-U757, AC668 — R5] Marcajul sursei la punctul normal de citire: `cota()` întoarce acest Temei, iar consumatorul găsește aici
        forma sursei (o formă la o dată) și nota de incompletitudine, citite leneș din corpus (`forma_sursei`); None fără marcaj."""
        f = forma_sursei(self)
        if not f:
            return None
        parti = []
        if f.get("tip_forma") == "forma_la_data":
            parti.append("sursa %s e forma actului la o dată (forma_la_data), nu o formă la zi" % f["fisier"])
        if f.get("nota"):
            parti.append("nota sursei %s: %s" % (f["fisier"], f["nota"]))
        if f.get("anexe_lipsa"):
            parti.append("act incomplet în corpus (%s)" % f["anexe_lipsa"])
        return "; ".join(parti) or None

    def __new__(cls, tip=None, nr=None, an=None, art=None, alin=None, lit=None,
                data_in=None, data_out=None, url=None, verificat_la=None, de_cine=None,
                nivel_sursa=None, text_citat=None, lant_acte=None, text=None):
        s = text if text is not None else _citare_temei(tip, nr, an, art, alin, lit)
        o = super().__new__(cls, s)
        o.tip, o.nr, o.an = tip, nr, an
        o.art, o.alin, o.lit = art, alin, lit
        o.data_in = _ca_data(data_in)
        o.data_out = _ca_data(data_out)   # de regula None; DERIVAT din succesor (_deriva_data_out)
        o.url = url
        o.verificat_la = _ca_data(verificat_la)
        o.de_cine = de_cine
        # nivel_sursa: MO (autoritativ) / REDARE (secundar) / INTERPRETARE_OFICIALA (pliant/ghid) /
        # PRACTICA. text_citat = fraza verbatim (proba verificarii; obligatorie doar la MO).
        # lant_acte = actul modificator/abrogat (ex: HG 146/2026 abroga HG 1506/2024).
        o.nivel_sursa = nivel_sursa
        o.text_citat = text_citat
        o.lant_acte = lant_acte
        return o


def _citare_temei(tip, nr, an, art, alin, lit):
    """Formatul canonic §3.1: <TIP> <nr>/<an> [art.<art> | pct.<pct>] [alin.(<alin>)] [lit.<lit>].
    CF/CPF sunt coduri (fara nr/an) -> se trece direct la art.
    [lotul 11, F] Prefixul se pune numai unde câmpul e ce spune: „art.” în fața unui număr de articol (arab / roman), „alin.(…)” în jurul
    unui număr, „lit.” în fața unei litere. Altfel câmpul e o diviziune scrisă întreagă și trece ca atare — normele OMFP pe puncte
    („pct.22”), anexa („anexa 2”, „cod 14-1-2”), normele HG la un articol din Cod („norme art.321”); înainte ieșea „OMFP 1802/2014
    art.pct.22”, „OMFP 2634/2015 art.anexa 2 lit.14-1-2”. „pct. N” se scrie „pct.N”. Garda: `core/test_lot11_f_citare_temei.py`."""
    def _div(x):
        return re.sub(r"\bpct\.\s+", "pct.", str(x))
    p = []
    if tip:
        p.append(str(tip))
    if nr and an:
        p.append("%s/%s" % (nr, an))
    if art:
        p.append("art.%s" % art if re.match(r"(?:\d|[IVXLCDM]+\b)", str(art)) else _div(art))
    if alin:
        p.append("alin.(%s)" % alin if re.match(r"\d", str(alin)) else _div(alin))
    if lit:
        p.append("lit.%s" % lit if re.fullmatch(r"[a-z]{1,2}", str(lit)) else _div(lit))
    return " ".join(p)


def _ca_data(x):
    if x is None or isinstance(x, date):
        return x
    return date.fromisoformat(str(x))


def ancoreaza(nume, valoare, temei):
    """Intoarce `valoare` NESCHIMBATA si o scrie in registrul unic `COTE`, sub `"<modul>.<NUME>"`, cu temeiul ei.

    Comanda Costin 08.10.2026 (registrul unic, pct.1, verbatim in DECIZII): „Registrul existent COTE devine acest registru (se
    extinde, nu se face unul paralel); mecanismul `ancoreaza` se pliaza pe el.” Pana la R1 (10.10.2026) constantele ancorate
    stateau intr-un al doilea dictionar (`CONSTANTE_ANCORATE`, Pachet FiscalOS §2, 01.10.2026), pe motiv ca n-au istoric si ca
    mutarea in registru le-ar schimba tipul la consumatori. Niciunul nu tine: o intrare de registru are si fara istoric o data de la
    care e valabila (`temei.data_in`), iar `ancoreaza` intoarce tot valoarea, deci consumatorul o vede la fel.

    Forma de folosire (temeiul SCRIS IN ACEEASI EXPRESIE, ca scanerele AST sa-l vada ca stramos al literalului):
    `PLAFON_PF = c.ancoreaza("casa.PLAFON_PF", Decimal("10000"), c.Temei(..., data_in="2023-12-15"))`.
    Refuza (fail-loud): temeiul care nu e `Temei`; temeiul fara `data_in` (o intrare de registru fara data de la care e valabila nu
    se poate selecta dupa data operatiunii); un nume deja in registru cu alta valoare (doua surse de adevar)."""
    if not isinstance(temei, Temei):
        raise TypeError("ancoreaza(%s): temeiul trebuie sa fie Temei, nu %s" % (nume, type(temei).__name__))
    if temei.data_in is None:   # refuz de FORMĂ, fără temei legal: intrarea de registru are nevoie de data ei (eroare de program)
        raise ValueError("%s: temeiul nu spune de când e valabilă valoarea (data intrării în vigoare)" % nume)
    vechi = COTE.get(nume)
    if vechi is not None and any(v != valoare for _d, v, _t in vechi):
        raise ValueError("%s: e deja în registru cu %r, acum %r — două surse de adevăr" % (nume, vechi[0][1], valoare))
    COTE[nume] = [(temei.data_in, valoare, temei)]
    return valoare


def ancorata(nume):
    """(valoare, temei) ale unei constante ancorate, din registru (KeyError daca nu e in registru - nu se inventeaza)."""
    if "." not in nume:
        raise KeyError(nume)
    _d, v, t = COTE[nume][-1]
    return v, t


def temei_ancorat(nume):
    """Temeiul unei constante ancorate (KeyError daca nu e ancorata - nu se inventeaza)."""
    return ancorata(nume)[1]


def ancorate():
    """{"<modul>.<NUME>": (valoare, temei)} - intrarile registrului scrise de `ancoreaza` (cheia lor are punct; cheile istorice nu)."""
    return {k: ancorata(k) for k in COTE if "." in k}


def module_care_ancoreaza():
    """Modulele din `core/` care CHEAMA `ancoreaza` (din arborele sintactic: un apel `ancoreaza(...)`, `c.ancoreaza(...)` sau printr-un
    alias `ancoreaza as _anc`), nu cele care doar il pomenesc. Derivate din sursa, nu enumerate."""
    import ast as _ast
    import glob as _glob
    import os as _os
    d = _os.path.dirname(_os.path.abspath(__file__))
    out = []
    for f in sorted(_glob.glob(_os.path.join(d, "*.py"))):
        m = _os.path.basename(f)[:-3]
        if m.startswith("test_") or m == "common":
            continue
        src = open(f, encoding="utf-8").read()
        if "ancoreaza" not in src:
            continue
        arb = _ast.parse(src)
        nume = {"ancoreaza"} | {a.asname for n in _ast.walk(arb) if isinstance(n, _ast.ImportFrom)
                                for a in n.names if a.name == "ancoreaza" and a.asname}
        if any(isinstance(n, _ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", None)) in nume for n in _ast.walk(arb)):
            out.append(m)
    return out


def registru_complet():
    """`COTE` cu TOATE intrarile, oricare ar fi ordinea importurilor: constantele ancorate intra in registru la importul modulului lor,
    deci un cititor al registrului intreg care ruleaza inaintea acelui import le-ar rata."""
    import importlib as _importlib
    for m in module_care_ancoreaza():
        _importlib.import_module("core." + m)
    return COTE


# ============================================================
#  COTE / PLAFOANE CU VALABILITATE — codul știe nu doar CÂT, ci DIN CÂND
# ============================================================
# fiecare valoare: (valabil_din, valoare, temei)
COTE = {
    # [3d] Chirii platite unei PERSOANE FIZICE de un platitor PJ (cedarea folosintei, CF art.84^1):
    # venit net = brut - cheltuiala forfetara 20% (alin.3); impozit final 10% retinut la sursa (alin.5).
    "chirie_pf_forfait": [
        (date(2026, 1, 1), Decimal("0.20"), Temei("CF", art="84^1", alin="3", data_in="2026-01-01", verificat_la="2026-09-29", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="prin deducerea din venitul brut a cheltuielilor determinate prin aplicarea cotei de 20% asupra acestuia", lant_acte="CF art.84^1 alin.(3) cedarea folosintei catre platitor PJ; forma data de Legea 239/2025 de la 01.01.2026")),
    ],
    "chirie_pf_impozit": [
        (date(2026, 1, 1), Decimal("0.10"), Temei("CF", art="84^1", alin="5", data_in="2026-01-01", verificat_la="2026-09-29", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="Impozitul se calculează prin aplicarea cotei de 10% asupra venitului net și se reține la sursă", lant_acte="CF art.84^1 alin.(5) impozit final retinut la sursa; forma data de Legea 239/2025 de la 01.01.2026")),
    ],
    # data_out NU se scrie aici - se DERIVA din succesor (_deriva_data_out): valoarea CURENTA (cea mai
    # recenta) ramane in vigoare (data_out None), predecesorul primeste ziua dinaintea succesorului.
    # verificat_la/de_cine = cand/de cine confirmata la sursa (semnal de deriva = vechimea confirmarii).
    "tva_standard": [
        # [R3b, 11.10.2026] citatul verbatim al noului art.291 alin.(1), din textul Legii 141/2025 (art.II pct.42), în locul parafrazei
        # „Art.II pct.42 (modifica art.291 alin.1 CF): cota standard TVA 21%” — la contopirea cu `cote_tva.COTA_STANDARD` (dublura scoasă,
        # care purta citatul verificabil) rămâne citarea care se verifică mecanic. Actul rămâne Legea 141/2025: pe el își iau consecința
        # (reverificarea) și `tva_redusa_9` / `tva_redusa_5`, care citează același articol.
        (date(2025, 8, 1), Decimal("0.21"), Temei("Legea", 141, 2025, art="291", alin="1", data_in="2025-08-01", verificat_la="2026-10-11", de_cine="Code", url="anaf_surse/legea_141_2025_consolidat.html", text_citat="Cota standard se aplică asupra bazei de impozitare pentru operațiunile impozabile care nu sunt scutite de taxă sau care nu sunt supuse cotei reduse, iar nivelul acesteia este 21%.", lant_acte="Legea 141/2025 art.II pct.42 modifica art.291 CF; cota 19% (Legea 227/2015) abrogata la 31.07.2025", nivel_sursa="MO")),
        (date(2017, 1, 1), Decimal("0.19"), Temei("Legea", 227, 2015, art="291", alin="1", data_in="2017-01-01", verificat_la="2026-08-09", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/cf_2015_forma_initiala.html", text_citat="art.291 alin.(1) lit.b): 19% incepand cu data de 1 ianuarie 2017 (forma initiala Legea 227/2015, MO 688/2015)")),
    ],
    "tva_redusa": [
        (date(2025, 8, 1), Decimal("0.11"), Temei("Legea", 141, 2025, art="291", alin="2", data_in="2025-08-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", url="anaf_surse/legea_141_2025_consolidat.html", text_citat="Art.II pct.42 (art.291 alin.2 CF): Cota redusa de 11% se aplica asupra bazei de impozitare", nivel_sursa="MO")),
    ],
    # Cotele reduse ISTORICE 9% si 5%, coexistente pana la 31.07.2025, comasate in 11% de Legea 141/2025
    # (decizia lui Costin 03.08: doua chei separate, fiecare cu temeiul ei). Intrarea de la 01.08.2025 (0.11)
    # e COMASAREA: fara ea, cota() ar intoarce 9/5 ca "in vigoare azi" (data_out None pe ultima intrare) - fals.
    # TEMEI operatiuni: verificat (art.291 alin.2 = 9%, alin.3 = 5%). SFARSIT: verificat (Legea 141/2025 pct.42/43,
    # efect 01.08.2025). DATA DE INCEPUT: NEDOCUMENTATA in codul fiscal consolidat (nota istorica de introducere nu
    # e pastrata); ancorata la 2017-01-01 = inceputul erei standard 19% (in toata acea era reducerile erau 9%/5%).
    # INTERPRETARE CU TEMEI (§3): de reconfirmat la MO pentru perioade < 2017; pana atunci cota() refuza (fail-loud).
    # [FiscalOS §2 task4] ETICHETA: cheia pastreaza istoricul cotei reduse de 9% (CF art.291 alin.2 lit.a-n,
    # 2016-07.2025). De la 01.08.2025 cota de 9% a fost COMASATA in cota redusa UNICA de 11% (Legea 141/2025):
    # valoarea CURENTA a acestei chei e 0.11 (identica cu tva_redusa), iar 0.09 e ISTORIC (data_out 31.07.2025,
    # exclus de la reconfirmare). Nu e o cota "9% curenta".
    "tva_redusa_9": [
        (date(2025, 8, 1), Decimal("0.11"), Temei("Legea", 141, 2025, art="291", alin="2", data_in="2025-08-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/legea_141_2025_consolidat.html", text_citat="Art.II pct.42 (art.291 alin.2 CF): cota redusa unica de 11% (comaseaza fostele operatiuni de 9%)", lant_acte="Legea 141/2025 pct.42 comaseaza cota redusa de 9% (CF art.291 alin.2) in 11% de la 01.08.2025")),
        (date(2016, 1, 1), Decimal("0.09"), Temei("Legea", 227, 2015, art="291", alin="2", data_in="2016-01-01", verificat_la="2026-08-07", de_cine="Code+cercetare", nivel_sursa="MO", url="anaf_surse/cf_art291_2016_forma_initiala.txt", text_citat="cota redusa de 9% pt operatiunile CF art.291 alin.(2) lit.a-n (medicamente, alimente, apa/canalizare, irigatii, ingrasaminte/pesticide, carti/manuale/ziare, acces cultural, lemn de foc, energie termica, locuinte sociale, cazare, restaurant/catering)", lant_acte="cota 9% in vigoare de la 01.01.2016 (Legea 227/2015, MO 688/2015; verificat 03.08.2026 - anaf_surse/cf_art291_2016_forma_initiala.txt). Comasata in 11% de Legea 141/2025 de la 01.08.2025. Nota: apa/ingrasaminte (g/h) adaugate de Legea 175/2018 din 01.01.2019")),
    ],
    "tva_redusa_5": [
        (date(2025, 8, 1), Decimal("0.11"), Temei("Legea", 141, 2025, art="291", alin="2", data_in="2025-08-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/legea_141_2025_consolidat.html", text_citat="Legea 141/2025 pct.42: CF art.291 alin.(2) lit.g) manuale/carti/ziare + lit.h) acces cultural (castele/muzee/monumente) = cota redusa 11%. NOTA (rationament): locuintele sociale (fost alin.3 lit.c) NU apar in lista alin.2 -> trec la 21% standard; categoria 5% s-a SPLIT.", lant_acte="Legea 141/2025 pct.43 abroga alin.3 (5%); carti/cultural->11% (alin.2 g/h), locuinte sociale->21% standard, de la 01.08.2025")),
        (date(2016, 1, 1), Decimal("0.05"), Temei("Legea", 227, 2015, art="291", alin="3", data_in="2016-01-01", verificat_la="2026-08-07", de_cine="Code+cercetare", nivel_sursa="MO", url="anaf_surse/cf_art291_2016_forma_initiala.txt", text_citat="cota redusa de 5% CF art.291 alin.(3) (locuinte sociale sub 600.000 lei lit.c pct.3, carti, acces evenimente culturale/sportive)", lant_acte="cota 5% ca alin.(3) art.291 in vigoare de la 01.01.2016 (Legea 227/2015; verificat 03.08.2026 - anaf_surse/cf_art291_2016_forma_initiala.txt): carti/manuale (a), acces cultural (b), locuinte sociale (c). Locuinte la 5% au continuitate din vechiul cod (OUG 200/2008). Abrogata de Legea 141/2025 de la 01.08.2025")),
    ],
    # impozit pe DIVIDENDE, CF art.97 alin.(7). (Castigul din LICHIDARE e SEPARAT - art.97 alin.5, 10% fix -
    # v. core/lichidare._VARIANTE_COTA_LICHIDARE; NU se mai foloseste cota dividendelor pentru lichidare.) Cote istorice VERIFICATE
    # 5% (2016-2022), 8% (2023-2024, OG 16/2022), 10% (2025, OUG 156/2024), 16% (de la 01.01.2026, Legea 141/2025).
    # Se aplica dupa data DISTRIBUIRII. [CORECTAT 16.08.2026] Anterior lipsea 2025->10% (registrul returna 8% pt 2025
    # = sub-declarare 20%); nota/comentariul care ziceau "10% e GRESIT (e cota art.78)" au confundat DATA - peticul
    # 10% era pe 2024-01-01 (gresit: 2024=8%) si a fost aruncat in loc sa fie mutat la 2025. Sursa bate memoria:
    # OUG 156/2024 art.LXIV+LXV (dividende 10% de la 01.01.2025) + d205_struct_anaf.txt:6 "8%/2024, 10%/2025, 16%/2026".
    "impozit_dividend": [
        (date(2026, 1, 1), Decimal("0.16"), Temei("CF", art="97", alin="7", data_in="2026-01-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="Veniturile sub formă de dividende, inclusiv câștigul obținut ca urmare a deținerii de titluri de participare definite de legislația în materie la organisme de plasament colectiv, se impozitează cu o cotă de 16% din suma acestora, impozitul fiind final.", lant_acte="CF art.97 alin.(7) = dividende catre PERSOANE FIZICE - consumatorii cotei in iConta sunt D205 si decontari_asociati (beneficiari PF). Forma 16% din Legea 141/2025 art.II pct.5 (art.97 alin.(7), PF), aplicata dividendelor distribuite de la 01.01.2026 (art.VII alin.(1) lit.c)); interimarele din 2025 raman la 10%% la regularizare (art.VII alin.(2)) [17.5-C9, C-ghid pct.3: corectat de la pct.1, care e art.43 PJ]. ACEEASI cota 16% pt dividende catre PJ romana la CF art.43 alin.(2) (Legea 141/2025 art.II pct.1, art.VII alin.(1) lit.a)) (Impozitul pe dividende se stabileste prin aplicarea unei cote de impozit de 16% asupra dividendului brut platit unei persoane juridice romane) - temei paralel, nu al acestei chei")),
        (date(2025, 1, 1), Decimal("0.10"), Temei("OUG", 156, 2024, art="97", alin="7", data_in="2025-01-01", verificat_la="2026-08-16", de_cine="Code+campanie-D300", nivel_sursa="MO", url="anaf_surse/oug_156_2024.txt", text_citat="Veniturile sub forma de dividende se impoziteaza cu o cota de 10%% din suma acestora, impozitul fiind final (art.LXIV pct.9); Art.LXV: intra in vigoare la 1 ianuarie 2025", lant_acte="OUG 156/2024 majoreaza cota de la 8%% la 10%%, dividende distribuite de la 01.01.2025 (art.LXV alin.(1) si (4)); art.LXIV pct.9 = art.97 alin.(7) PF, pct.1 = art.43 alin.(2) PJ [17.5-C9, C-ghid pct.3: corectat de la pct.1]; interimarele din 2024 raman la 8%% fara recalculare (art.LXV alin.(5)); confirmat de d205_struct_anaf.txt:6; ramas pana la Legea 141/2025 (16%% de la 2026)")),
        (date(2023, 1, 1), Decimal("0.08"), Temei("OG", 16, 2022, art="97", alin="7", data_in="2023-01-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/og_16_2022_consolidat.html", text_citat="OG 16/2022 pct.44 modifica art.97 alin.(7) CF: Veniturile sub formă de dividende, inclusiv câștigul obținut ca urmare a deținerii de titluri de participare definite de legislația în materie la organisme de plasament colectiv se impozitează cu o cotă de 8% din suma acestora, impozitul fiind final", lant_acte="OG 16/2022 (MO 716/15.07.2022) majoreaza cota de la 5% la 8%, dividende distribuite de la 01.01.2023 (pct.44 art.97 alin.7 PF; pct.3 art.43 alin.2 PJ - acelasi 8%); aprobata prin Legea 370/2022")),
        (date(2016, 1, 1), Decimal("0.05"), Temei("OUG", 50, 2015, art="97", alin="8", data_in="2016-01-01", verificat_la="2026-08-09", de_cine="Code+cercetare", nivel_sursa="MO", url="anaf_surse/oug_50_2015_consolidat.html", text_citat="OUG 50/2015 (introduce art.97 alin.8 CF): Cota de impozit de 5% se aplica asupra veniturilor din dividende distribuite incepand cu data de 1 ianuarie 2016", lant_acte="OUG 50/2015 (MO 817/2015) accelereaza data 5% din Legea 227/2015 (era 2017) la 01.01.2016; aprobata prin Legea 358/2015")),
    ],
    # [17.5-F12, contractul 501.1 pct. d)] impozitul pe dividendele plătite unei PERSOANE JURIDICE române (CF art. 43 alin. (2)), cheie distinctă de
    # `impozit_dividend` (art. 97 alin. (7), persoane fizice): aceleași praguri de dată (cota distribuirii), temeiul propriu al fiecărei forme.
    # [17.5-F14] fiecare temei numește punctul actului modificator care dă forma art. 43 alin. (2) (verificat în corpus): fără punct, «OUG 156/2024
    # art. LXIV» se confunda cu pct. 15 al aceluiași articol (art. 224 alin. (4) lit. b), nerezidenții, verificare_bun_simt) — scan_registru.dubluri
    "impozit_dividend_pj": [
        (date(2026, 1, 1), Decimal("0.16"), Temei("Legea", 141, 2025, art="II", alin="pct.1", data_in="2026-01-01", verificat_la="2026-11-30", de_cine="Code", nivel_sursa="MO", url="anaf_surse/legea_141_2025_consolidat.txt", text_citat="Impozitul pe dividende se stabilește prin aplicarea unei cote de impozit de 16% asupra dividendului brut plătit unei persoane juridice române", lant_acte="Legea 141/2025 art.II pct.1 (art.43 alin.(2)), aplicat dividendelor distribuite de la 01.01.2026 (art.VII alin.(1) lit.a)); interimarele 2025 raman la 10%% la regularizare (art.VII alin.(2))")),
        (date(2025, 1, 1), Decimal("0.10"), Temei("OUG", 156, 2024, art="LXIV", alin="pct.1", data_in="2025-01-01", verificat_la="2026-11-30", de_cine="Code", nivel_sursa="MO", url="anaf_surse/oug_156_2024_forma_initiala.txt", text_citat="Impozitul pe dividende se stabilește prin aplicarea unei cote de impozit de 10% asupra dividendului brut plătit unei persoane juridice române", lant_acte="OUG 156/2024 art.LXIV pct.1 (art.43 alin.(2)), dividende distribuite de la 01.01.2025 (art.LXV)")),
        (date(2023, 1, 1), Decimal("0.08"), Temei("OG", 16, 2022, art="I", alin="pct.3", data_in="2023-01-01", verificat_la="2026-11-30", de_cine="Code", nivel_sursa="MO", url="anaf_surse/og_16_2022_consolidat.txt", text_citat="Impozitul pe dividende se stabilește prin aplicarea unei cote de impozit de 8% asupra dividendului brut plătit unei persoane juridice române", lant_acte="OG 16/2022 art.I pct.3 (art.43 alin.(2)), dividende distribuite de la 01.01.2023")),
        (date(2016, 1, 1), Decimal("0.05"), Temei("OUG", 50, 2015, art="I", alin="pct.2", data_in="2016-01-01", verificat_la="2026-11-30", de_cine="Code", nivel_sursa="MO", url="anaf_surse/oug_50_2015_consolidat.txt", text_citat="Impozitul pe dividende se stabileşte prin aplicarea unei cote de impozit de 5% asupra dividendului brut plătit unei persoane juridice române", lant_acte="OUG 50/2015 art.I pct.2 (art.43 alin.(2)), dividende distribuite de la 01.01.2016")),
    ],
    # plafon TVA la incasare (fost petic 3-tier plafon_la). OUG 8/2026: 5M de la 03.2026, 5.5M de la 2027.
    # 4.5M = Legea 296/2020 (majorare 2,25M->4,5M de la 01.01.2021), ramas pana la OUG 8/2026.
    "plafon_tva_incasare": [
        (date(2027, 1, 1), Decimal("5500000"), Temei("OUG", 8, 2026, art="282", alin="3", lit="b", data_in="2027-01-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_8_2026.html", text_citat="art.282 alin.(3) lit.b) CF: Plafonul pentru aplicarea sistemului TVA la incasare este de 5.500.000 lei, incepand cu data de 1 ianuarie 2027")),
        (date(2026, 3, 1), Decimal("5000000"), Temei("OUG", 8, 2026, art="282", alin="3", lit="a", data_in="2026-03-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_8_2026.html", text_citat="art.282 alin.(3) lit.a) CF: Plafonul pentru aplicarea sistemului TVA la incasare este de 5.000.000 lei, in perioada 1 martie-31 decembrie 2026")),
        (date(2021, 1, 1), Decimal("4500000"), Temei("Legea", 296, 2020, data_in="2021-01-01", verificat_la="2026-08-09", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/legea_296_2020_consolidat.html", text_citat="Legea 296/2020 (modifica CF): a caror cifra de afaceri in anul calendaristic precedent nu a depasit plafonul de 4.500.000 lei (TVA la incasare)", lant_acte="Legea 296/2020 (MO 1269/21.12.2020) majoreaza plafonul TVA la incasare 2.250.000->4.500.000 de la 01.01.2021; ramas 4,5M pana la OUG 8/2026 (5M de la 01.03.2026). Confirmat secundar - CF consolidat a inlocuit tier-ul la OUG 8/2026")),
    ],
    # [AC848] plafonul regimului special de scutire (CF art.310 alin.(1)): cifra de afaceri anuală a micii întreprinderi, verificată în corpus
    # (anaf_surse/cod_fiscal_227_2015_consolidat.txt, rândul 7785: 395.000 lei de la 01.09.2025, OG 22/2025). Valoarea dinainte nu e în corpus:
    # pentru o dată anterioară `cota` refuză motivat (nu se presupune un plafon).
    "plafon_scutire_tva": [
        (date(2025, 9, 1), Decimal("395000"), Temei("OG", 22, 2025, art="310", alin="1", data_in="2025-09-01", verificat_la="2026-12-22", de_cine="Code", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.txt", text_citat="CF art.310 alin.(1): persoana impozabilă ... a cărei cifră de afaceri anuală, declarată sau realizată, nu depășește plafonul de 395.000 lei, poate aplica scutirea de taxă (regim special de scutire); modificat de OG 22/2025 (MO 806/29.08.2025), de la 01.09.2025")),
    ],
    "plafon_mijloc_fix": [
        (date(2026, 1, 1), Decimal("5000"), Temei("OUG", 8, 2026, art="28", alin="2", lit="b", data_in="2026-01-01", verificat_la="2026-09-25", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_8_2026.html", text_citat="art.28 alin.(2) lit.b) CF: la data intrarii in patrimoniul contribuabilului, are o valoare fiscala egala sau mai mare decat suma de 5.000 lei; aceasta limita se actualizata anual, in functie de indicele de inflatie, prin hotarare a Guvernului", lant_acte="DATA APLICARII 01.01.2026: OUG 8/2026 art. 10 alin. (2) prevede ca art. 6 pct. 1-14 (pct. 7 = pragul MF, CF art. 28 alin. 2 lit. b) se aplica INCEPAND CU ANUL FISCAL 2026 (anaf_surse/oug_8_2026.txt: «Prevederile art. 6 pct. 1-14 se aplica incepand cu anul fiscal 2026»). Corectie 25.09.2026: registrul scria 25-02-2026 (data modificarii textului), confundata cu data aplicarii; marcajul de consolidare din CF spune «(la 25-02-2026, Litera b), Alineatul (2), Articolul 28 ... a fost modificata de Punctul 7., Articolul 6 din OUG 8/2026)». Anterior 2.500 lei (HG 276/2013). Mijloacele fixe existente la 31.12.2025 cu valoare 2.500-5.000 se amortizeaza pe durata ramasa (CF art. 45 alin. 21^3) - NU se reclasifica")),
        (date(2015, 1, 1), Decimal("2500"), Temei("HG", 276, 2013, data_in="2015-01-01", verificat_la="2026-08-09", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/hg_276_2013.html", text_citat="HG 276/2013: valoarea de intrare a mijloacelor fixe (Legea 15/1994) este de 2.500 lei (MO 313/30.05.2013); CF art.28 trimite la HG. Corectie temei: era citat Legea 227/2015")),
    ],
    # Pragul Intrastat, mutat in registru la 01.09.2026 (Costin): *„cat timp e afara, «clichetul nu
    # creste» are o exceptie pe care o cunoaste un singur raport — exceptia nedeclarata e clasa
    # inchisa azi de patru ori."* Statea ca literal in `core/intrastat.py`, invizibil pentru orice
    # regula de domeniu ancorata pe registru.
    #
    # CE S-A VERIFICAT SI CE NU, scris ca sa nu para mai solid decat e: actul EXISTA si a fost ADUS
    # (`scripts/portal_legislativ.py adu 303985`), cu amprenta — titlul „ORDIN 1604 27/10/2025"
    # confirmat pe portal. Dar pagina servita e un CIOT de 5.416 caractere, care NU contine pragul;
    # valoarea ramane cea din antetul modulului, neconfruntata la sursa. Vezi R110.
    "plafon_intrastat": [
        (date(2026, 1, 1), Decimal("1000000"), Temei("Ordin", 1604, 2025, art="1", data_in="2026-02-01", verificat_la="2026-09-01", de_cine="Code (R110)", nivel_sursa="MO", url="anaf_surse/ordin_1604_2025_intrastat_mo.txt", text_citat="art.1: Se aproba urmatoarele praguri valorice Intrastat pentru colectarea informatiilor statistice de comert intra-UE cu bunuri pentru anul de referinta 2026: 1.000.000 lei pentru expedieri de bunuri si, respectiv, 1.000.000 lei pentru introduceri de bunuri", lant_acte="ADUS 01.09.2026 DE LA EMITENT, nu de pe portal: INS isi publica ordinul pe portalul propriu Intrastat (intrastat.ro/doc/OPINS_PRAGURI_1604_2026.pdf), ca scan al paginii din MO Partea I nr. 1022/5.XI.2025. Documentul se autentifica prin CONTINUT (antet MO + numar + semnatar + data), nu prin gazda: adresa e HTTP, iar insse.ro serveste un lant de certificate incomplet (openssl `num=21 unable to verify the first certificate`, si cu magazinul certifi). DOUA DATE, amandoua adevarate: art. 6 spune ca ordinul INTRA IN VIGOARE la 01.02.2026 (de-aia data_in), iar art. 1 aproba pragul pentru ANUL DE REFERINTA 2026, aplicat la cumulatul de la 01.01.2026 (art. 3) — care e cheia din registru. Pentru ianuarie 2026 actul in vigoare era Ordinul INS 2353/2024 (MO 1101/04.11.2024), abrogat de art. 5 la 01.02.2026 si NEADUS: R112. Pagina de portal (ordin_1604_2025_intrastat.html) ramane in corpus ca PROBA ca portalul nu poarta textul.")),
    ],
    "plafon_sold_casa": [
        (date(2015, 5, 9), Decimal("50000"), Temei("Legea", 70, 2015, data_in="2015-05-09", verificat_la="2026-08-09", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/legea_70_2015_consolidat.html", text_citat="Legea 70/2015 art.3: incasarile/platile in numerar ... se pot efectua in limita unui plafon zilnic de 50.000 lei/tranzactie")),
    ],
    "plafon_avans_decontare": [
        (date(2023, 12, 15), Decimal("5000"), Temei("OUG", 115, 2023, data_in="2023-12-15", verificat_la="2026-08-09", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_115_2023_consolidat.html", text_citat="OUG 115/2023 modifica Legea 70/2015 art.4 lit.e): plati din avansuri spre decontare, in limita unui plafon zilnic de 5.000 lei")),
    ],
    # impozit micro (1% standard) / profit (16%) - rata DEFAULT (contabilul o poate da explicit prin manual).
    # Mutate din literalele hardcodate din d100 (dependenta ascunsa V2) -> vizibile in graf.
    "impozit_micro": [
        (date(2023, 1, 1), Decimal("0.01"), Temei("CF", art="51", alin="1", data_in="2023-01-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="Cota de impozit pe veniturile microîntreprinderilor este de 1%.", lant_acte="ANCORAT pe forma art.51 alin.(1) IN VIGOARE DIN 01.01.2026 (modificat de Punctul 4, Articolul I din OUG 89/2025, MO 1203/24.12.2025): 1% forma UNICA, fara split 1%/3% si fara pragul 60.000 EUR. Cota de 1% aplicabila de la 01.01.2023 (data_in), confirmata pe forma consolidata adusa la 01.10.2026")),
    ],
    # Impozitul special pe bunurile imobile și mobile de valoare mare (D216). Datorat pentru ÎNTREGUL an fiscal (CF
    # art.500^3 alin.(1)) -> consumatorul cere cota la 01.01 a anului declarat. Aceeași cotă pentru clădiri (lit.a) și
    # autoturisme (lit.b). Adăugat 02.10.2026 (lot 19 pct.4a): d216.COTA_IMPOZIT = 0.3 fix producea pentru 2026 o
    # treime din impozit, iar DUK respingea (R29/R37: „ROUND(baza * 0.9 / 100)”).
    "impozit_special_valoare_mare": [
        (date(2026, 1, 1), Decimal("0.009"), Temei("CF", art="500^2", lit="a", data_in="2026-01-01", verificat_la="2026-10-02", de_cine="Code", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="prin aplicarea unei cote de 0,9% asupra diferenței dintre valoarea impozabilă a clădirii comunicată de către organul fiscal local și plafonul de 2.500.000 lei", lant_acte="lit.a) (clădiri) și lit.b) (autoturisme: „prin aplicarea unei cote de 0,9% asupra diferenței dintre valoarea de achiziție și plafonul de 375.000 lei”) modificate de Legea 239/2025 art.XII pct.51; în vigoare la 01.01.2026 conform Legea 239/2025 art.XIII alin.(1) lit.a) („prevederile pct. … 51 și 52 intră în vigoare la data de 1 ianuarie 2026”)")),
        (date(2024, 1, 1), Decimal("0.003"), Temei("Legea", 296, 2023, art="III", data_in="2024-01-01", verificat_la="2026-10-02", de_cine="Code", nivel_sursa="MO", url="anaf_surse/legea_296_2023_masuri_fiscal_bugetare_asigurarea_sustenabilitatii.html", text_citat="prin aplicarea unei cote de 0,3% asupra diferenței dintre valoarea impozabilă a clădirii comunicată de către organul fiscal local prin decizia de impunere și plafonul de 2.500.000 lei", lant_acte="Legea 296/2023 art.III pct.65 introduce Titlul X^1 (art.500^1-500^3) în Codul fiscal, de la 01.01.2024 (nota portalului din forma consolidată a CF); lit.b) autoturisme tot 0,3%")),
    ],
    # [R3a, 11.10.2026] De la 2016-01-01, nu 2018: Codul fiscal (Legea 227/2015) e în vigoare de la 01.01.2016 (art.501), iar art.17 are
    # același text în forma inițială (anaf_surse/cf_2015_forma_initiala.html) și în cea consolidată. Era și data constantei
    # `d101.COTA_STANDARD`, dublura scoasă la R3 — D101 nu pierde 2016–2017.
    "impozit_profit": [
        (date(2016, 1, 1), Decimal("0.16"), Temei("CF", art="17", data_in="2016-01-01", verificat_la="2026-10-11", de_cine="Code", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="Cota de impozit pe profit care se aplică asupra profitului impozabil este de 16%.", lant_acte="Legea 227/2015 art.501: „Prezentul cod intră în vigoare la data de 1 ianuarie 2016”; art.17 nemodificat de atunci (același text în forma inițială)")),
    ],
    "cas": [
        (date(2018, 1, 1), Decimal("0.25"), Temei("CF", art="138", data_in="2018-01-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="art.138 lit.a): 25% datorata de persoanele fizice care au calitatea de angajati")),
    ],
    "cass": [
        (date(2018, 1, 1), Decimal("0.10"), Temei("CF", art="156", data_in="2018-01-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="art.156: Cota de contributie de asigurari sociale de sanatate este de 10%")),
    ],
    "impozit_venit": [
        (date(2018, 1, 1), Decimal("0.10"), Temei("CF", art="78", alin="2", lit="a", data_in="2018-01-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="art.78 alin.(2) lit.a): la locul unde se află funcția de bază, prin aplicarea cotei de 10% asupra bazei de calcul determinată ca diferență între venitul net din salarii calculat prin deducerea din venitul brut", lant_acte="consumatorii cotei sunt salariile (salarizare, D112) -> temeiul SPECIFIC e art.78 alin.(2) lit.a); cota GENERALA de 10% e art.64 alin.(1) (forma OUG 79/2017, de la 01.01.2018). Citatul vechi era din art.64 pe un Temei art.78 fara alineat - aliniat 01.10.2026")),
    ],
    # [R3c, 11.10.2026] CF art.64 alin.(1): cota pe venitul fiecărei surse din fiecare categorie (activități independente, DPI, cedarea
    # folosinței, investiții, agricole, alte surse — și bacșișul, venit din alte surse). Era scrisă de două ori (`d212.COTA_IMPOZIT_VENIT`,
    # `bacsis.COTA_IMPOZIT`). Istoricul, verbatim în corpus: 16% în forma inițială, 10% de la 01.01.2018 (OUG 79/2017 art.I pct.15).
    "impozit_venit_categorii": [
        (date(2018, 1, 1), Decimal("0.10"), Temei("CF", art="64", alin="1", data_in="2018-01-01", verificat_la="2026-10-11", de_cine="Code", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="Cota de impozit este de 10% și se aplică asupra venitului impozabil corespunzător fiecărei surse din fiecare categorie pentru determinarea impozitului pe veniturile din", lant_acte="partea introductivă a alin.(1) modificată de OUG 79/2017 art.I pct.15 (MO 885/10.11.2017), în vigoare la 01.01.2018 (nota formei consolidate)")),
        (date(2016, 1, 1), Decimal("0.16"), Temei("Legea", 227, 2015, art="64", alin="1", data_in="2016-01-01", verificat_la="2026-10-11", de_cine="Code", nivel_sursa="MO", url="anaf_surse/cf_2015_forma_initiala.html", text_citat="Cota de impozit este de 16% și se aplică asupra venitului impozabil corespunzător fiecărei surse din fiecare categorie pentru determinarea impozitului pe veniturile din", lant_acte="forma inițială a Codului fiscal, în vigoare la 01.01.2016 (art.501)")),
    ],
    "cam": [
        (date(2018, 1, 1), Decimal("0.0225"), Temei("CF", art="220^3", alin="1", data_in="2018-01-01", verificat_la="2026-08-16", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="art.220^3 alin.(1): Cota contributiei asiguratorii pentru munca este de 2,25%")),
    ],
    "salariu_minim": [
        (date(2026, 7, 1), Decimal("4325"), Temei("HG", 146, 2026, data_in="2026-07-01", url="anaf_surse/hg_146_2026_salariu_minim.html", verificat_la="2026-08-07", de_cine="Code/Costin", text_citat="Articolul 1: Incepand cu data de 1 iulie 2026 ... la suma de 4.325 lei lunar", lant_acte="HG 146/2026 art.2 abroga HG 1506/2024 de la 01.07.2026", nivel_sursa="MO")),
        (date(2025, 1, 1), Decimal("4050"), Temei("HG", 1506, 2024, data_in="2025-01-01", url="anaf_surse/hg_1506_2024_salariu_minim.html", verificat_la="2026-08-07", de_cine="Code/Costin", text_citat="Articolul 1: Incepand cu data de 1 ianuarie 2025 ... la suma de 4.050 lei lunar", lant_acte="HG 1506/2024 abroga HG 598/2024 (=3700)", nivel_sursa="MO")),
    ],
    "facilitate_salariu_minim": [
        # [17.5-Z25, AC1042] OUG 54/2026 art. 60 (MO 1038/19.12.2026): 200 lei în ianuarie–iunie 2027, 100 lei în iulie–decembrie 2027. Alin. (6) oprește
        # articolul la veniturile lunii decembrie 2027, deci din 2028 facilitatea e zero până la un act nou, nu cea veche dusă mai departe.
        (date(2028, 1, 1), Decimal("0"), Temei("OUG", 54, 2026, art="60", alin="6", data_in="2028-01-01", verificat_la="2026-12-27", de_cine="Claude (arhitect)", nivel_sursa="MO", url="anaf_surse/oug_54_2026.html", text_citat="Prevederile prezentului articol se aplică veniturilor aferente lunilor ianuarie-decembrie 2027 inclusiv")),
        (date(2027, 7, 1), Decimal("100"), Temei("OUG", 54, 2026, art="60", alin="1", data_in="2027-07-01", verificat_la="2026-12-27", de_cine="Claude (arhitect)", nivel_sursa="MO", url="anaf_surse/oug_54_2026.html", text_citat="pentru suma de 100 lei/lună, din veniturile din salarii și asimilate salariilor aferente perioadei 1 iulie-31 decembrie 2027")),
        (date(2027, 1, 1), Decimal("200"), Temei("OUG", 54, 2026, art="60", alin="1", data_in="2027-01-01", verificat_la="2026-12-27", de_cine="Claude (arhitect)", nivel_sursa="MO", url="anaf_surse/oug_54_2026.html", text_citat="pentru suma de 200 lei/lună din veniturile din salarii și asimilate salariilor aferente perioadei 1 ianuarie-30 iunie 2027")),
        (date(2026, 7, 1), Decimal("200"), Temei("OUG", 89, 2025, art="III", data_in="2026-07-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_89_2025.html", text_citat="art.III alin.(1): pentru suma de 200 lei/luna din veniturile din salarii aferente perioadei 1 iulie-31 decembrie 2026 nu se datoreaza impozit pe venit si contributii sociale obligatorii")),
        (date(2025, 1, 1), Decimal("300"), Temei("OUG", 156, 2024, art="LXVI", data_in="2025-01-01", verificat_la="2026-08-09", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_156_2024.pdf", text_citat="art.LXVI alin.(1): suma de 300 lei/luna, reprezentand venituri din salarii, nu se cuprinde in baza lunara de calcul al contributiilor sociale obligatorii (venit brut <= 4.300 lei); OUG 115/2023 citata anterior NU contine valoarea")),
    ],
    "plafon_facilitate_salariu_minim": [
        (date(2027, 7, 1), Decimal("4800"), Temei("OUG", 54, 2026, art="60", alin="1", lit="b", data_in="2027-07-01", verificat_la="2026-12-27", de_cine="Claude (arhitect)", nivel_sursa="MO", url="anaf_surse/oug_54_2026.html", text_citat="nu depășește nivelul de 4.800 lei inclusiv în perioada cuprinsă între 1 iulie 2027-31 decembrie 2027")),
        (date(2027, 1, 1), Decimal("4600"), Temei("OUG", 54, 2026, art="60", alin="1", lit="b", data_in="2027-01-01", verificat_la="2026-12-27", de_cine="Claude (arhitect)", nivel_sursa="MO", url="anaf_surse/oug_54_2026.html", text_citat="nu depășește nivelul de 4.600 lei inclusiv în perioada cuprinsă între 1 ianuarie 2027-30 iunie 2027")),
        (date(2026, 7, 1), Decimal("4600"), Temei("OUG", 89, 2025, art="III", alin="1", lit="b", data_in="2026-07-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_89_2025.html", text_citat="art.III alin.(1) lit.b): venitul brut din salarii (fara tichete masa/vouchere vacanta/indemnizatie hrana) nu depaseste nivelul de 4.600 lei inclusiv in perioada 1 iulie-31 decembrie 2026")),
        (date(2026, 1, 1), Decimal("4300"), Temei("OUG", 89, 2025, art="III", alin="1", lit="b", data_in="2026-01-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_89_2025.html", text_citat="art.III alin.(1) lit.b): venitul brut din salarii (fara tichete masa/vouchere vacanta/indemnizatie hrana) nu depaseste nivelul de 4.300 lei inclusiv in perioada 1 ianuarie-30 iunie 2026")),
        (date(2025, 1, 1), Decimal("4300"), Temei("OUG", 156, 2024, art="LXVI", data_in="2025-01-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/oug_156_2024.pdf", text_citat="art.LXVI alin.(1) lit.b: venitul brut (fara tichete masa/vouchere vacanta/indemnizatie hrana) nu depaseste 4.300 lei inclusiv; veniturile aferente lunilor ianuarie-decembrie 2025")),
    ],
    "tichet_masa_plafon": [
        # [17.5-F12, contractul 502.2 pct. d)] din octombrie 2026 aceeași valoare de 45 lei, prin ordinul de indexare a semestrului II 2026
        (date(2026, 10, 1), Decimal("45"), Temei("Ordin", "1254/1188", 2026, art="1", data_in="2026-10-01", verificat_la="2026-11-30", de_cine="Code", nivel_sursa="MO", url="anaf_surse/ordin_mf_mmftss_1254_1188_2026_tichet_masa.txt", text_citat="nu poate depăși cuantumul de 45 lei", lant_acte="Ordinul MF/MMFTSS 1.254/1.188/2026 (MO 830/30.09.2026) art.1: începând cu luna octombrie 2026; art.2: se aplică și pentru februarie și martie 2027")),
        (date(2025, 11, 1), Decimal("45"), Temei("Legea", 201, 2025, art="I", data_in="2025-11-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/legea_201_2025.html", text_citat="art.I pct.1: valoarea nominala a unui tichet de masa nu poate depasi suma de 45 lei; art.II alin.(1): se aplica incepand cu drepturile aferente lunii noiembrie 2025")),
        (date(2025, 4, 1), Decimal("40.18"), Temei("Ordin", "484", 2025, data_in="2025-04-01", data_out="2025-09-30", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/anaf_limite_2025.pdf", text_citat="Ordinul MF 484/2025: tichet masa 40,18 lei, semestrul I 2025 din aprilie + august si septembrie 2025; octombrie 2025 neacoperit -> gol motivat (data_out explicit 30 sep)")),
        (date(2025, 1, 1), Decimal("40.04"), Temei("Ordin", "4679", 2024, data_in="2025-01-01", verificat_la="2026-08-07", de_cine="Code/Costin", nivel_sursa="MO", url="anaf_surse/anaf_limite_2025.pdf", text_citat="Ordinul MF 4.679/2024: tichet masa 40,04 lei, semestrul II 2024 din octombrie + februarie si martie 2025")),
    ],
    # [17.5-F5, funcția 502, M4] plafonul veniturilor microîntreprinderii, în euro; echivalentul în lei în cursul anului se face la cursul de
    # la închiderea exercițiului precedent (CF art. 52 alin. (5), forma OUG 89/2025), la verificarea anuală la cursul de la închiderea
    # exercițiului în care s-au înregistrat veniturile (art. 47 alin. (1) lit. c)); 2025 (250.000 euro) nu e în registru: anii fără valoare
    # dau „temei neverificat”, nu o cifră
    # [17.5-F5, funcția 502, M2] cadoul neimpozabil și fără contribuții, pe persoană și ocazie (CF art. 76 alin. (4) lit. a), art. 142 lit. b));
    # forma consolidată verificată în corpus la 27.11.2026, înscrisă de la 01.01.2026 (anii anteriori: „temei neverificat”)
    # [17.5-F12, contractul 502.2 pct. d)] voucherele de vacanță la angajatorul privat: plafonul anual = acest multiplicator × salariul minim brut
    # în vigoare la acordare; acoperirea verificată e anul 2026 (01.01–31.12.2026): alt an cere reverificarea formei ordonanței. [17.5-F14, pct. 3 c]
    # Valoarea curentă nu poartă data_out (garda core/test_expirare_cote_de_baza.py::test_data_out_curenta_None_istorica_derivata o refuză);
    # acoperirea o aplică consumatorul, consultanta_fiscala.plafon_vouchere: anul fiscal al lui verificat_la, iar la 01.01.2027 «temei neverificat»
    "vouchere_vacanta_salarii_minime": [
        (date(2026, 1, 1), Decimal("6"), Temei("OUG", 8, 2009, art="1", alin="4", data_in="2026-01-01", verificat_la="2026-11-30", de_cine="Code", nivel_sursa="MO", url="anaf_surse/oug_8_2009_tichete_vacanta_consolidat.txt", text_citat="contravaloarea a maximum șase salarii de bază minime brute pe țară, garantate în plată, pentru un salariat, în decursul unui an fiscal", lant_acte="OUG 8/2009 art.1 alin.(4), forma OUG 46/2017 (de la 30.06.2017); normele HG 215/2009 art.12 alin.(2)-(3), modificate prin HG 400/2025; regimul instituțiilor publice (art.1 alin.(2), Legea 141/2025 art.XLIV) e separat")),
    ],
    "plafon_cadou_ocazie": [
        (date(2026, 1, 1), Decimal("300"), Temei("CF", art="76", alin="4", lit="a", data_in="2026-01-01", verificat_la="2026-11-27", de_cine="Code", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="În cazul cadourilor în bani și/sau în natură, inclusiv tichetele cadou, oferite de angajatori, veniturile sunt neimpozabile, în măsura în care valoarea acestora pentru fiecare persoană în parte, cu fiecare ocazie din cele de mai jos, nu depășește 300 lei")),
    ],
    "plafon_micro_eur": [
        (date(2026, 1, 1), Decimal("100000"), Temei("CF", art="52", alin="1", data_in="2026-01-01", verificat_la="2026-11-27", de_cine="Code", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html", text_citat="Dacă în cursul unui an fiscal o microîntreprindere realizează venituri mai mari de 100.000 euro, aceasta datorează impozit pe profit începând cu trimestrul în care s-a depășit această limită.", lant_acte="OUG 156/2024 art.I (art.47 alin.(1) lit.c): 100.000 euro începând cu 1 ianuarie 2026; art.52 alin.(5) cursul de la închiderea exercițiului financiar precedent (OUG 89/2025 art.I pct.6); OUG 8/2026 art.6 pct.20 și art.10 alin.(5): calculul plafonului din trimestrul I 2026")),
    ],
}


# Valori care se ACTUALIZEAZA PERIODIC prin act normativ nou (HG, OUG, lege).
# Pentru ele, lipsa unei valori pentru anul urmator NU inseamna ca cea veche ramane -
# inseamna ca nimeni n-a actualizat registrul. Diferenta conteaza: prima interpretare
# produce declaratii gresite IN TACERE.
#
# 29.07.2026: cota() intorcea tacit ultima valoare cunoscuta pentru orice data viitoare.
# In ianuarie 2027, D112 ar fi folosit salariul minim din iulie 2026 fara niciun semnal.
# {nume: luni_de_valabilitate_de_la_ultima_intrare}
from datetime import timedelta as _timedelta


def _deriva_data_out(cote=None):
    """data_out se DERIVA din succesor (Modelul de temei 01.08, pct.1): predecesorul (dupa data_in)
    primeste data_out = ziua dinaintea lui data_in a succesorului; valoarea CURENTA ramane None (in
    vigoare). Rulat o data la incarcarea modulului - data_out nu se scrie de mana, e fapt derivat."""
    _c = cote if cote is not None else COTE
    for _nume, _intrari in _c.items():
        _sortate = sorted(_intrari, key=lambda r: r[0])   # crescator dupa data_in
        for _idx in range(len(_sortate) - 1):
            _succ_din = _sortate[_idx + 1][0]
            if _sortate[_idx][2].data_out is None:   # RESPECTA data_out EXPLICIT (sfarsit de
                _sortate[_idx][2].data_out = _succ_din - _timedelta(days=1)  # acoperire fara succesor
                # confirmat -> gol motivat); DERIVA doar cand lipseste. Verificat: nicio valoare
                # existenta n-are data_out explicit -> comportament identic pt cele existente.
        if _sortate[-1][2].data_out is None:
            _sortate[-1][2].data_out = None   # valoarea curenta ramane in vigoare


_deriva_data_out()


# Cea mai devreme perioada pentru care sistemul are date de calcul salarial: salariu_minim si
# facilitate_salariu_minim au fost populate incepand cu 2025-01-01 (pentru adeverinte/rectificative 2025).
# O cota de REGULA cu data_in DUPA aceasta podea (ex. plafon_facilitate/tichet incep 2026-01-01) rupe un
# calcul pentru o perioada [podea, data_in) in care functia are ALTFEL date -> blocaj MOTIVAT, nu exceptie bruta.
DATA_START_SISTEM = date(2025, 1, 1)


# Eticheta umana pentru fiecare cheie din COTE. Acoperirea (ETICHETE == chei COTE) e pazita de test:
# o valoare noua fara eticheta ar produce un mesaj sarac; o eticheta ramasa fara cheie = drift.
ETICHETE_COTE = {
    "impozit_micro": "Cota impozit micro (1%)",
    "impozit_special_valoare_mare": "Cota impozit special bunuri de valoare mare (D216: 0,3% 2024-2025, 0,9% din 2026)",
    "chirie_pf_forfait": "Cota cheltuieli forfetare chirie PF (20%, CF art.84^1 alin.3)",
    "chirie_pf_impozit": "Cota impozit chirie PF reținut la sursă (10%, CF art.84^1 alin.5)",
    "impozit_profit": "Cota impozit pe profit (16%)",
    "tva_standard": "Cota standard TVA",
    "tva_redusa": "Cota redusă TVA",
    "tva_redusa_9": "Cota redusă TVA pentru fostele operațiuni de 9% - azi 11% (CF art.291 alin.2, comasare Legea 141/2025 de la 01.08.2025); 9% e doar istoric, nu se reconfirmă",
    "tva_redusa_5": "Cota redusă TVA pentru fostele operațiuni de 5% (cărți, acces cultural) - azi 11% (CF art.291 alin.2 lit.g-h, Legea 141/2025 de la 01.08.2025); 5% e doar istoric, nu se reconfirmă",
    "impozit_dividend": "Cota impozit pe dividende (CF art.97 alin.7)",
    "impozit_dividend_pj": "Cota impozit pe dividendele plătite unei persoane juridice române (CF art.43 alin.2)",
    "vouchere_vacanta_salarii_minime": "Plafonul anual al voucherelor de vacanță, în salarii minime brute (angajator privat)",
    "plafon_tva_incasare": "Plafonul TVA la încasare",
    "plafon_scutire_tva": "Plafonul regimului special de scutire de TVA (CF art.310 alin.(1))",
    "plafon_mijloc_fix": "Plafonul de încadrare ca mijloc fix",
    "plafon_sold_casa": "Plafonul soldului de casă",
    "plafon_avans_decontare": "Plafonul avansului de decontare",
    "cas": "Cota CAS (pensie)",
    "cass": "Cota CASS (sănătate)",
    "impozit_venit": "Cota impozit pe venit",
    "impozit_venit_categorii": "Cota impozitului pe venitul fiecărei surse din fiecare categorie (CF art.64 alin.1: independente, DPI, cedarea folosinței, investiții, agricole, alte surse — inclusiv bacșișul)",
    "cam": "Cota CAM (asiguratorie pentru muncă)",
    "salariu_minim": "Salariul minim brut",
    "facilitate_salariu_minim": "Facilitatea la salariul minim (partea neimpozabilă)",
    "plafon_facilitate_salariu_minim": "Plafonul facilității la salariul minim",
    "tichet_masa_plafon": "Valoarea maximă a tichetului de masă",
    "plafon_micro_eur": "Plafonul veniturilor microîntreprinderii (euro)",
    "plafon_cadou_ocazie": "Cadoul neimpozabil pe persoană și ocazie",
    "plafon_intrastat": "Pragul Intrastat (expedieri / introduceri, separat pe flux)",
    # constantele ancorate (`ancoreaza`, cheia „<modul>.<NUME>”), în registru din R1 (10.10.2026); eticheta spune ce e, din citatul ei
    "casa.PLAFON_INCASARE_PJ": "Plafonul zilnic de încasare în numerar de la o persoană juridică (5.000 lei)",
    "casa.PLAFON_INCASARE_PJ_CC": "Plafonul zilnic de încasare în numerar al magazinelor cash and carry (10.000 lei)",
    "casa.PLAFON_PF": "Plafonul zilnic de încasare / plată în numerar către / de la o persoană fizică (10.000 lei)",
    "casa.PLAFON_PLATA_CC_TOTAL": "Plafonul zilnic total de plăți în numerar către magazinele cash and carry (10.000 lei)",
    "casa.PLAFON_PLATA_PJ": "Plafonul zilnic de plată în numerar către o persoană juridică (5.000 lei)",
    "casa.PLAFON_PLATA_PJ_TOTAL": "Plafonul zilnic total de plăți în numerar către persoane juridice (10.000 lei)",
    "casa.PLAFON_SOLD_ZI_CC": "Plafonul soldului de casă la sfârșitul zilei, cash and carry (500.000 lei)",
    "salariati_import_api.ORE_NORMA_INTREAGA": "Norma întreagă în ore pe zi (8; minimul la normă parțială, la importul salariaților)",
    "common.PLAFON_CRESA_BAZA": "Nivelul maxim lunar al tichetelor de creșă, fără indexare (450 lei/copil)",
    "d100_pozitia_116.PRAG_BRENT_USD": "Pragul prețului Brent peste care se datorează contribuția de solidaritate (70 USD/baril)",
    "d101.PRAG_IMCA_EUR": "Pragul cifrei de afaceri pentru impozitul minim pe cifra de afaceri (50.000.000 euro)",
    "d212.COTA_FORFETARA_CEDARE": "Cota cheltuielilor forfetare la cedarea folosinței bunurilor, D212 (20%)",
    "d212.COTA_FORFETARA_DPI": "Cota cheltuielilor forfetare la drepturile de proprietate intelectuală, D212 (40%)",
    "d212.COTA_IMPOZIT_NORMA": "Cota impozitului pe norma de venit, D212 (10%)",
    "d212.COTA_MOSTENIRE": "Cota impozitului la dezbaterea succesiunii după termen (1%)",
    "d212.COTA_PREMII": "Cota impozitului pe premii (10%)",
    "d212.COTA_TRANSFER_PANA_3_ANI": "Cota impozitului la transferul imobilelor deținute până la 3 ani (3%)",
    "d212.COTA_TRANSFER_PESTE_3_ANI": "Cota impozitului la transferul imobilelor deținute peste 3 ani (1%)",
    "verificare_bun_simt.COTA_DIVIDENDE_NEREZIDENTI_2025": "Cota impozitului pe dividendele plătite nerezidenților, distribuite în 2025 (10%)",
    "verificare_bun_simt.COTA_DIVIDENDE_NEREZIDENTI_2026": "Cota impozitului pe dividendele plătite nerezidenților, distribuite din 2026 (16%)",
    "verificare_bun_simt.COTA_ALTE_VENITURI_NEREZIDENTI": "Cota impozitului pe celelalte venituri ale nerezidenților din România (16%)",
    "verificare_bun_simt.COTA_VENITURI_NEREZIDENTI_PF_UE": "Cota impozitului pe veniturile persoanelor fizice nerezidente din UE / stat cu convenție (10%)",
    "verificare_bun_simt.COTA_VENITURI_FARA_SCHIMB_INFORMATII": "Cota impozitului pe veniturile plătite într-un stat fără schimb de informații (50%)",
    "verificare_bun_simt.PRAG_D318_EUR_PERIOADA": "Pragul minim al cererii de rambursare a TVA din alt stat UE, perioadă sub un an (400 euro)",
    "verificare_bun_simt.PRAG_D318_EUR_AN": "Pragul minim al cererii de rambursare a TVA din alt stat UE, pe an sau rest de an (50 euro)",
    "d212.PENSIE_NEIMPOZABIL_LUNAR": "Suma neimpozabilă lunară din pensie (3.000 lei)",
    "d212.PLAFON_JOCURI_NEIMPOZABIL": "Suma neimpozabilă a câștigurilor din jocuri de noroc (66.750 lei)",
    "d212.PREMIU_NEIMPOZABIL": "Suma neimpozabilă a unui premiu (600 lei)",
    "d212.PROCENT_COMPENSARE_INVESTITII": "Limita de recuperare a pierderii din investiții din câștigurile anilor următori (70%)",
    "d212.PROCENT_COMPENSARE_PIERDERE": "Limita de compensare a pierderii fiscale din veniturile anilor următori (70%)",
    "ajustari_fiscale.PRAG_RECUPERARE_PIERDERE": "Limita de recuperare a pierderii fiscale din anii anteriori la impozitul pe profit (70%)",
    "d212.ZILE_AN_NORMA": "Numărul de zile al anului la proratarea normei de venit (365)",
    "d394.COTE": "Cotele de TVA acceptate în D394",
    "salarizare.PRAG_VENIT_DEDUCERE": "Pragul venitului peste salariul minim până la care se acordă deducerea personală de bază (2.000 lei)",
    "taxare_inversa.PRAG_ELECTRONICE": "Pragul de la care se aplică taxarea inversă la telefoane mobile, circuite integrate, console, tablete și laptopuri (22.500 lei)",
}


def cate(n, singular, plural):
    """„1 linie”, „3 linii”, „20 de linii” — numeralul cu substantivul acordat (româna cere „de” de la 20 în sus, cu excepția
    numerelor care se termină în 01–19). [Retest 2, pct.14] „«1 parteneri» în Rezumat D394”.
    Un număr cu zecimale (cum le arată aplicația, o zecimală: „12,5 zile”) ia pluralul fără „de” — se citește după ultima cifră
    („doisprezece virgulă cinci zile”). Oglinda: `static/js/plural.js::cate`, pe aceeași tabelă (`core/test_plural_dupa_numar.py`)."""
    if float(n) != int(float(n)):
        return "%s %s" % (str(float(n)).replace(".", ","), plural)
    n = int(float(n))
    if n == 1:
        return "1 %s" % singular
    r = n % 100
    return "%d %s%s" % (n, "de " if n and (r == 0 or r >= 20) else "", plural)


class PerioadaIndisponibila(ValueError):
    """Blocaj MOTIVAT (nu exceptie bruta): o cota ceruta de un calcul nu e definita pentru perioada ceruta
    (data ceruta e inainte de prima valoare cunoscuta a cotei). NU e defect de sistem - e LIMITA DECLARATA:
    valoarea nu a fost verificata la sursa pentru perioade anterioare (o lege spune de CAND intra, nu se
    inventeaza retroactiv - Modelul de temei 01.08). Mesajul poarta cele 4 elemente (ce s-a oprit / de ce /
    ce se poate face / cine decide) + tag-ul PERIOADA_BLOCATA, ca handler-ul global (main.py) sa-l arate
    utilizatorului ca mesaj (423), nu ca traceback (500). Subclasa de ValueError -> `except ValueError`
    existent ramane valabil."""
    def __init__(self, nume, la_data, prima_data, gol=None):
        self.nume = nume
        self.la_data = _ca_data(la_data)
        self.prima_data = _ca_data(prima_data)
        self.gol = gol
        if gol:
            # [lotul 12, C159] GOLUL dintre două valori (`gol` = (valabilă până la, următoarea de la)): același blocaj motivat, cu
            # aceeași etichetă (423, nu 500) — până azi un `ValueError` simplu, cu cheia tehnică și o instrucțiune de programator
            pana, urm = gol
            det = ("Calculul pentru %s nu se poate face: valoarea „%s” e verificată la sursă până la %s și din nou de la %s, iar "
                   "pentru perioada dintre ele registrul de parametri fiscali n-are nicio valoare (nu se inventează). Pentru "
                   "perioada aceasta, valoarea se adaugă în registru, după verificarea la sursă."
                   % (_data_ro(self.la_data), ETICHETE_COTE.get(nume, nume), _data_ro(pana), _data_ro(urm)))
        else:
            det = ("Calculul pentru %s nu se poate face: valoarea „%s” nu e definită înainte de %s (nu a fost verificată "
                   "la sursă pentru perioadele anterioare, deci nu se inventează retroactiv). Calculul e disponibil de "
                   "la %s; pentru o perioadă anterioară, valoarea se adaugă în registrul de parametri fiscali, după "
                   "verificarea la sursă." % (_data_ro(self.la_data), ETICHETE_COTE.get(nume, nume),   # [retest 08.10 pct.14] eticheta omului, nu cheia
                                                                      _data_ro(self.prima_data), _data_ro(self.prima_data)))
        super().__init__("PERIOADA_BLOCATA: " + det)


# ============================================================
#  TICHETE CULTURALE — plafoane semestriale indexate (Legea 165/2018 art.22, indexat prin ordine MF/MC).
#  Temeiuri VERDE: anaf_surse/RAPORT_verificare_temeiuri.md (verdict 15 valoare nominala; verdict 16 ferestre).
#  Ferestrele CONFIRMATE la sursa primara; fereastra oct.2025-mar.2026 (S2 2025) = GRI (ordinul de mijloc
#  1.574/3.246/2025 e stub pe just.ro) -> BLOCAJ MOTIVAT, NU 240/470 tacit (GARD OBLIGATORIU).
# ============================================================
class PlafonCulturalIndisponibil(ValueError):
    """Blocaj MOTIVAT: plafonul tichetelor culturale nu e confirmat la sursa primara pentru luna ceruta
    (fereastra GRI sau semestru fara ordin de indexare descarcat). Mesaj cu 4 elemente + tag
    PERIOADA_BLOCATA (handler global main.py -> 423, nu traceback 500). Subclasa de ValueError."""
    def __init__(self, la_data, motiv):
        self.la_data = _ca_data(la_data)
        super().__init__("PERIOADA_BLOCATA: Tichete culturale - plafon indisponibil pentru %s: %s"
                         % (_data_ro(self.la_data), motiv))


# (start, end_inclusiv, lunar, eveniment, sursa) - valori CONFIRMATE la sursa primara (anaf_surse/).
_FERESTRE_CULTURAL = [
    (date(2025, 4, 1), date(2025, 9, 30), Decimal("220"), Decimal("450"),
     "Ordin MF/MC 361/2.680/2025, MO 244/20.03.2025 (anaf_surse/ordin_361_2680_2025.html)"),
    # CONFIRMATA la PRIMAR 04.08.2026 (fosta GRI verdict 16): textul operativ al Ordinului MF/MC 1.574/3.246/2025
    # (anaf_surse/ordin_1574_3246_2025_cultural.pdf, sha256): "Pentru semestrul II al anului 2025 ... maximum 240
    # lei/luna, respectiv maximum 470 lei/eveniment ... se aplica si pentru primele 2 luni ale semestrului I 2026"
    # (feb-mar 2026). Publicat MO nr. 900 din 01.10.2025. Acopera oct.2025 - mar.2026.
    (date(2025, 10, 1), date(2026, 3, 31), Decimal("240"), Decimal("470"),
     "Ordin MF/MC 1.574/3.246/2025, MO 900/01.10.2025 (anaf_surse/ordin_1574_3246_2025_cultural.pdf)"),
    (date(2026, 4, 1), date(2026, 9, 30), Decimal("250"), Decimal("490"),
     "Ordin MF/MC 369/2.624/2026, MO 258/01.04.2026 (anaf_surse/ordin_369_2624_2026.html)"),
]
# Fereastra oct.2025-mar.2026 a fost CONFIRMATA la primar 04.08.2026 (mai sus) - nu mai e GRI. Nicio fereastra GRI
# ramasa; perioadele neacoperite de un ordin descarcat raman blocate prin fallback-ul generic din plafon_cultural.
_CULTURAL_GRI = None


def plafon_cultural(la_data, ocazional=False):
    """Plafonul maxim al unui tichet cultural pentru luna la_data: (Decimal, sursa).
    ocazional=False -> plafon LUNAR ; True -> plafon pe EVENIMENT. Ridica PlafonCulturalIndisponibil
    (blocaj motivat) pentru ferestre neconfirmate la sursa (GRI sau semestru fara ordin descarcat)."""
    d = _ca_data(la_data)
    for start, end, lunar, eveniment, sursa in _FERESTRE_CULTURAL:
        if start <= d <= end:
            return (eveniment if ocazional else lunar), sursa
    if _CULTURAL_GRI is not None and _CULTURAL_GRI[0] <= d <= _CULTURAL_GRI[1]:
        raise PlafonCulturalIndisponibil(d, "fereastra GRI (semestru fara ordin confirmat).")
    raise PlafonCulturalIndisponibil(d,
        "niciun ordin de indexare confirmat la sursa pentru semestrul acestei luni. Ce se poate face: descarca "
        "ordinul MF/MC de indexare a tichetelor culturale pentru semestrul respectiv la MO si adauga fereastra. "
        "Cine decide: Costin.")


# ============================================================
#  TICHETE DE CRESA — Legea 165/2018 art.19. Baza legala: 450 lei/luna/COPIL (art.19(1)); valoare nominala
#  10/multiplu/max 100 (art.19(2)). Tratament fiscal = ca tichetul cultural (impozit 10%, FARA CAS/CASS/CAM:
#  cresa e in CF art.142 lit.r + exceptata din CASS art.157(2) care lasa doar masa+vacanta). Suma lunara se
#  INDEXEAZA semestrial prin ordin comun MF/MMSS (Normele HG 1045/2018 art.33).
#
#  FERESTRELE (01.10.2026 — PIVOT peste blocajul din 04.08, DECIZII 01.10.2026). Forma consolidata OFICIALA a HG
#  1045/2018 (legislatie.just.ro, forma 314229, consolidare 30.09.2026 = anaf_surse/hg_1045_2018_norme_consolidat.html)
#  reproduce VERBATIM, sub art.33, art.1 si art.2 ale fiecarui ordin de indexare, cu numarul MO — exact conditia de
#  deblocare scrisa pe 04.08 („ordin obtinut la MO + fereastra datata"). Art.1: „Pentru semestrul I/II ..., incepand
#  cu luna aprilie/octombrie ..., valoarea sumei lunare ... este de N lei"; art.2: „se aplica si pentru primele 2 luni
#  ale semestrului [urmator], respectiv august si septembrie / februarie si martie" -> ferestre CONTIGUE apr–sep /
#  oct–mar. In afara lor (inainte de apr.2024; dupa mar.2027 pana la ordinul urmator) -> baza legala 450, cu motivul
#  spus (cap conservator, ca inainte). Ultima valoare NU se prelungeste tacit peste fereastra ei.
# ============================================================
_ART33 = (", stabilită potrivit prevederilor art. 33 din Normele metodologice de aplicare a Legii nr. 165/2018 "
          "privind acordarea biletelor de valoare, aprobate prin Hotărârea Guvernului nr. 1.045/2018 , cu "
          "modificările ulterioare, este de ")


def _citat_cresa(sem, luna, an, valoare):
    """Art.1 al ordinului de indexare, VERBATIM din forma consolidata a HG 1045/2018 (gardat: citatul trebuie
    sa se regaseasca in document - test_ferestrele_cresa_contigue_si_citate_verbatim)."""
    return ("Pentru semestrul %s al anului %d, începând cu luna %s %d, valoarea sumei lunare care se acordă sub "
            "formă de tichete de creșă%s%s lei" % (sem, an, luna, an, _ART33, valoare))   # cifra din lege, nu suma UI


_HG1045_CRESA = dict(art="1", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO",
                     url="anaf_surse/hg_1045_2018_norme_consolidat.html")

# (start, end_inclusiv, valoare/luna/copil, Temei) — cronologic, contigue. Temeiul = art.1 al ordinului;
# extinderea (art.2) e in lant_acte.
_FERESTRE_CRESA = [
    (date(2024, 4, 1), date(2024, 9, 30), Decimal("640"), Temei(
        "Ordin", "497/660", 2024, text_citat=_citat_cresa("I", "aprilie", 2024, 640), **_HG1045_CRESA,
        lant_acte="MO 268/28.03.2024; art.2: se aplică și pentru august 2024 și septembrie 2024")),
    (date(2024, 10, 1), date(2025, 3, 31), Decimal("660"), Temei(
        "Ordin", "5339/2025", 2024, text_citat=_citat_cresa("II", "octombrie", 2024, 660), **_HG1045_CRESA,
        lant_acte="MO 975/27.09.2024; art.2: se aplică și pentru februarie 2025 și martie 2025")),
    (date(2025, 4, 1), date(2025, 9, 30), Decimal("670"), Temei(
        "Ordin", "486/287", 2025, text_citat=_citat_cresa("I", "aprilie", 2025, 670), **_HG1045_CRESA,
        lant_acte="MO 275/28.03.2025; art.2: se aplică și pentru august 2025 și septembrie 2025")),
    (date(2025, 10, 1), date(2026, 3, 31), Decimal("710"), Temei(
        "Ordin", "1602/2007", 2025, text_citat=_citat_cresa("II", "octombrie", 2025, 710), **_HG1045_CRESA,
        lant_acte="MO 899/01.10.2025; art.2: se aplică și pentru februarie 2026 și martie 2026")),
    (date(2026, 4, 1), date(2026, 9, 30), Decimal("740"), Temei(
        "Ordin", "368/179", 2026, text_citat=_citat_cresa("I", "aprilie", 2026, 740), **_HG1045_CRESA,
        lant_acte="MO 249/31.03.2026; art.2: se aplică și pentru august 2026 și septembrie 2026")),
    (date(2026, 10, 1), date(2027, 3, 31), Decimal("770"), Temei(
        "Ordin", "1255/1187", 2026, text_citat=_citat_cresa("II", "octombrie", 2026, 770), **_HG1045_CRESA,
        lant_acte="MO 830/30.09.2026; art.2: se aplică și pentru februarie 2027 și martie 2027")),
]
# baza legala, inainte de indexare (si cap-ul in afara ferestrelor documentate)
# data_in 2019-01-01: Legea 165/2018 art.34, verbatim in corpus (`anaf_surse/legea_165_2018_consolidat.txt`): „Prezenta lege intră
# în vigoare la data de 1 ianuarie 2019”; art.19 alin.(1) n-are nicio modificare consemnată în forma consolidată (citit 10.10.2026).
PLAFON_CRESA_BAZA = ancoreaza("common.PLAFON_CRESA_BAZA", Decimal("450"), Temei(
    "Legea", 165, 2018, art="19", alin="1", data_in="2019-01-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS",
    nivel_sursa="MO",
    url="anaf_surse/legea_165_2018_consolidat.txt",
    text_citat=("Nivelul maxim al sumelor acordate sub forma tichetelor de creșă nu poate depăși suma de 450 de lei "
                "pentru o lună, pentru fiecare copil aflat la creșă.")))


def plafon_cresa(la_data, nr_copii=1):
    """Plafonul maxim lunar al tichetelor de cresa pentru LUNA la_data: (Decimal, sursa) = valoare x nr_copii.

    `la_data` e OBLIGATORIU (luna beneficiului, nu azi): plafonul se schimba de doua ori pe an, deci un apel fara
    data ar valida o luna veche pe valoarea de azi (interdictia 3). Fereastra datata -> valoarea indexata a
    ordinului; in afara ferestrelor -> baza 450, cu motivul spus."""
    if la_data is None:
        raise ValueError("Plafonul tichetelor de creșă depinde de lună (se indexează semestrial): "
                         "dă luna beneficiului.")
    d = _ca_data(la_data)
    n = int(nr_copii) if nr_copii else 1
    if n < 1:
        n = 1
    for start, end, val, t in _FERESTRE_CRESA:
        if start <= d <= end:
            return val * n, "%s (%s), HG 1045/2018 art.33" % (t, t.lant_acte.split(";")[0])
    return PLAFON_CRESA_BAZA * n, ("Legea 165/2018 art.19 alin.(1) - baza 450 lei/lună/copil: nicio indexare "
                                   "documentată în corpus pentru %s" % d.strftime("%m.%Y"))


PRAG_VOLATIL_LUNI = 18  # Corpus (2) garda 3: fereastra +/- fata de azi in care o valoare curenta e "recenta"


def _luni_distanta(d1, d2):
    """Numar de luni intre doua date (valoare absoluta), aproximat pe an*12+luna. Robust la viitor/trecut."""
    return abs((d2.year - d1.year) * 12 + (d2.month - d1.month))


def cote_volatile_fara_mo(la_data=None):
    """Corpus (2) garda 3 (semnal la generare, NU zgomot): cotele a caror VALOARE CURENTA (ultima intrare)
    nu are nivel_sursa='MO' SI e volatila (cota are >=2 intrari datate) SAU recenta (data_in in +/-18 luni
    fata de la_data). Valorile REDARE stabile-vechi cu o singura intrare NU apar -> semnalul e util doar
    unde conteaza (act de sursat sau de decis). Intoarce lista sortata de nume de cota."""
    if la_data is None:
        la_data = date.today()
    out = []
    for nume, intrari in registru_complet().items():   # R1: și constantele ancorate, oricare ar fi importurile
        if not intrari:
            continue
        d, _v, t = max(intrari, key=lambda iv: iv[0])  # valoarea CURENTA = data_in cea mai mare (COTE e ordonat descrescator, dar nu ne bazam pe ordine)
        if getattr(t, "nivel_sursa", None) == "MO":
            continue
        volatila = len(intrari) >= 2
        recenta = _luni_distanta(d, la_data) <= PRAG_VOLATIL_LUNI
        if volatila or recenta:
            out.append(nume)
    return sorted(out)


def avertizeaza_cote_volatile_fara_mo(la_data=None, logger=None):
    """Hook apelabil la generarea unei declaratii: emite UN warning agregat cu cotele volatile fara sursa MO
    (folosind cota curenta). Nu blocheaza generarea - doar semnaleaza ce e de sursat. Intoarce lista."""
    import logging
    lst = cote_volatile_fara_mo(la_data)
    if lst:
        (logger or logging.getLogger("iconta.corpus")).warning(
            "Corpus: %d cote au valoarea curenta fara sursa MO (de sursat/decis): %s",
            len(lst), ", ".join(lst))
    return lst


def cota(nume, la_data=None, strict=True):
    """Intoarce (valoare, temei) valabila la data ceruta (implicit azi).

    RIDICA (strict) DOAR cand valoarea selectata are un data_out REAL (derivat din succesor) si data
    ceruta e dupa el - adica un GOL intre valori sau o valoare istorica ceruta in afara valabilitatii.
    Valoarea CURENTA are data_out None -> NU expira niciodata prin cota() (o lege spune de cand, nu pana
    cand - Modelul de temei 01.08). Semnalul ca o valoare curenta n-a mai fost confirmata de mult e
    VECHIMEA CONFIRMARII (cote_neconfirmate), raport INTERN, nu blocaj la calcul. strict=False intoarce
    valoarea oricum (rapoarte istorice)."""
    if nume not in COTE:
        raise ValueError(f"cotă necunoscută: {nume!r}")
    la_data = la_data or date.today()
    intrari = sorted(COTE[nume], key=lambda r: r[0], reverse=True)
    urmatoarea = None   # data de început a valorii de după (intrările merg de la cea mai nouă la cea mai veche)
    for din, valoare, temei in intrari:
        if la_data >= din:
            _out = getattr(temei, "data_out", None)
            if strict and _out is not None and la_data > _out:
                raise PerioadaIndisponibila(nume, la_data, din, gol=(_out, urmatoarea))   # [lotul 12, C159] gol motivat, nu 500
            return valoare, temei
        urmatoarea = din
    # la_data e inainte de PRIMA valoare cunoscuta (intrari sortate descrescator -> ultima = cea mai veche).
    # NU exceptie bruta: blocaj MOTIVAT (valoarea nu e verificata la sursa pentru perioade anterioare).
    raise PerioadaIndisponibila(nume, la_data, intrari[-1][0])


# [17.5-U757, AC667 / AC668 — CONFORMITATE R4, R5] FORMA SURSEI LA FOLOSIRE. Fiecare Temei cu `url` spre corpus are o formă declarată
# (`anaf_surse/gen_index.py::TIP_FORMA`: consolidat_la_zi / forma_la_data) și poate avea o notă de incompletitudine (`INDEX.json`: notele
# scrise de om, actele cu anexe parțiale). `cota()` nu se schimbă (citirile istorice și curente de azi rămân). Două căi noi, opt-in:
#   - `cota_curenta(nume, la_data)` = modul STRICT din R4: o valoare CURENTĂ (fără succesor la data cerută) dintr-o sursă marcată
#     `forma_la_data` sau cu notă se REFUZĂ (`ValoareCurentaNeconfirmata`) — o formă la o dată nu dovedește că valoarea e la zi; o valoare
#     ISTORICĂ (cu succesor) trece, fiindcă forma la data ei e chiar sursa potrivită;
#   - `citire_cu_forma(nume, la_data)` = citirea admisă, cu AVERTISMENTUL la consumator: sursa, forma și data ei, limita efectivă.
# Formele se citesc LENEȘ, o singură dată pe proces (`_forme_corpus`): importul modulului nu atinge discul.
_FORME_CORPUS = None


def _forme_corpus():
    """{fișier: {"tip_forma", "nota", "anexe_lipsa"}} — TIP_FORMA (citit cu `ast` din gen_index.py, care la import ar regenera INDEX-ul)
    și notele / anexele parțiale din INDEX.json. Cache pe proces; un fișier lipsă dă dicționar gol (fără formă declarată)."""
    global _FORME_CORPUS
    if _FORME_CORPUS is not None:
        return _FORME_CORPUS
    import ast
    import json
    rad = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "anaf_surse")
    forme = {}
    try:
        arbore = ast.parse(open(os.path.join(rad, "gen_index.py"), encoding="utf-8").read())
        for n in arbore.body:
            if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "TIP_FORMA" for t in n.targets):
                for f, tip in ast.literal_eval(n.value).items():
                    forme.setdefault(f, {})["tip_forma"] = tip
    except (OSError, SyntaxError, ValueError):
        pass
    try:
        idx = json.load(open(os.path.join(rad, "INDEX.json"), encoding="utf-8"))
        for f, m in (idx.get("fisiere") or {}).items():
            if m.get("nota"):
                forme.setdefault(f, {})["nota"] = m["nota"]
        for act, a in ((idx.get("anexe") or {}).get("acte") or {}).items():
            if a.get("stare") != "complet":
                for f in a.get("fisiere_actului", []):
                    forme.setdefault(f, {})["anexe_lipsa"] = "%s: %s" % (act, ", ".join(a.get("lipsa", [])))
    except (OSError, ValueError):
        pass
    _FORME_CORPUS = forme
    return forme


def forma_sursei(temei):
    """{"fisier", "tip_forma", "nota", "anexe_lipsa"} pentru un Temei cu `url` în corpus; None fără url local."""
    url = getattr(temei, "url", None) or ""
    if not url.startswith("anaf_surse/"):
        return None
    f = url.split("/", 1)[1]
    m = _forme_corpus().get(f, {})
    return {"fisier": f, "tip_forma": m.get("tip_forma"), "nota": m.get("nota"), "anexe_lipsa": m.get("anexe_lipsa")}


class ValoareCurentaNeconfirmata(ValueError):
    """Modul strict R4: valoarea curentă a cotei vine dintr-o formă la o dată (sau dintr-o sursă cu notă), nu dintr-o formă la zi."""

    def __init__(self, nume, la_data, forma):
        self.nume, self.la_data, self.forma = nume, la_data, forma
        motiv = ("sursa %s e o formă la o dată (forma_la_data)" % forma["fisier"] if forma.get("tip_forma") == "forma_la_data"
                 else "sursa %s poartă nota: %s" % (forma["fisier"], forma.get("nota") or forma.get("anexe_lipsa")))
        super().__init__("Valoarea curentă «%s» la %s nu e confirmată pe o formă la zi: %s. Se cere sursa valabilă la această dată "
                         "(forma consolidată la zi sau actul care o stabilește pentru perioada cerută), adusă și declarată în corpus."
                         % (nume, _data_ro(la_data), motiv))


def _e_curenta(nume, la_data, din):
    """True dacă intrarea care începe la `din` n-are succesor în registru: valoarea e CURENTĂ (intervalul ei nu e închis). O intrare cu
    succesor are intervalul închis [din, succesor), iar forma actului la data lui e sursa potrivită pentru o citire în acel interval."""
    return not any(d > din for d, _v, _t in COTE[nume])


def cota_curenta(nume, la_data):
    """Modul STRICT din R4: ca `cota(nume, la_data)`, dar valoarea curentă dintr-o formă la o dată / cu notă se refuză."""
    valoare, temei = cota(nume, la_data, strict=True)
    din = next(d for d, v, t in COTE[nume] if t is temei and v == valoare)
    forma = forma_sursei(temei)
    if forma and _e_curenta(nume, la_data, din) and (forma.get("tip_forma") == "forma_la_data" or forma.get("nota") or forma.get("anexe_lipsa")):
        raise ValoareCurentaNeconfirmata(nume, la_data, forma)
    return valoare, temei


def citire_cu_forma(nume, la_data):
    """Citirea admisă, cu avertismentul la consumator: (valoare, temei, avertisment | None). Avertismentul spune sursa, forma și data ei și
    limita: o valoare curentă dintr-o formă la o dată e valabilă pentru perioada actului, nu confirmată la zi; nota / anexele lipsă se dau
    întocmai. O formă la zi sau o valoare istorică din forma ei nu poartă avertisment."""
    valoare, temei = cota(nume, la_data, strict=True)
    din = next(d for d, v, t in COTE[nume] if t is temei and v == valoare)
    forma = forma_sursei(temei)
    if not forma:
        return valoare, temei, None
    parti = []
    if forma.get("tip_forma") == "forma_la_data" and _e_curenta(nume, la_data, din):
        parti.append("sursa %s e forma actului la data lui (în vigoare din %s); valoarea e valabilă de la %s, dar nu e confirmată "
                     "pe o formă la zi la %s" % (forma["fisier"], getattr(temei, "data_in", None) or _data_ro(din), _data_ro(din),
                                                 _data_ro(la_data)))
    if forma.get("nota"):
        parti.append("nota sursei %s: %s" % (forma["fisier"], forma["nota"]))
    if forma.get("anexe_lipsa"):
        parti.append("act incomplet în corpus (%s)" % forma["anexe_lipsa"])
    return valoare, temei, ("; ".join(parti) or None)


#: NUMEROTAREA SECVENȚIALĂ a documentelor financiar-contabile. Verificat la sursă 03.09.2026,
#: în corpus, nu din memorie: `anaf_surse/omfp_2634_2015_anexa1_norme_generale.txt`, pct. 24 —
#: textul citat mai jos e verbatim de acolo. Stă AICI, cu celelalte temeiuri, nu în modulul care îl
#: citează: `core/facturi_api.py` refuză în 17 locuri fără temei, iar norma 77 cere ca un modul care
#: începe să citeze legea să nu aibă niciunul. *Cifra e scrisă, nu ascunsă — v. CONFORMITATE.md §77.*
#: [lotul 11] Citarea e scrisă întreagă în `text`: anexa și PUNCTUL ei nu încap în `art.` / `lit.` din CLAUDE.md §3.1 (normele OMFP
#: se citează pe puncte), iar `lit="pct. 24"` ajungea la contabil ca „OMFP 2634/2015 art.anexa 1 lit.pct. 24”. `art` rămâne
#: anexa (cheia de reverificare a temeiului, `core/reverificare.categorie`).
NUMEROTARE_SECVENTIALA = Temei(
    "OMFP", 2634, 2015, art="anexa 1", text="OMFP 2634/2015 anexa 1 pct.24",
    verificat_la="2026-09-03", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/omfp_2634_2015_anexa1_norme_generale.txt",
    text_citat="fiecare document va avea un număr de ordine sau o serie, după caz, număr sau "
               "serie ce trebuie să fie secvențial(ă), stabilit(ă) de entitate")

#: CHEILE din `COTE` care sunt cote de TVA. Nu e o a doua listă de valori — sunt numai numele
#: intrărilor; valoarea și temeiul vin din registrul de mai sus, cu perioada cu tot. O listă de
#: valori scrisă aici ar fi exact `cote_valide()`, ștearsă pe 20.08.2026 fiindcă, fiind oarbă la
#: perioadă, respingea cota corectă a unei facturi din trecut (`core/test_granite_cota.py`).
_CHEI_COTE_TVA = ("tva_standard", "tva_redusa", "tva_redusa_9", "tva_redusa_5")


def cote_tva_in_vigoare(la_data):
    """Cotele de TVA (în PROCENTE) pe care legea le cunoștea la data dată, plus temeiurile lor.

    Întoarce `(cote, temeiuri)`. **`cote is None` înseamnă „nu se poate ști", nu „niciuna"**:
    pentru o dată dinaintea primei valori din registru, `cota()` ridică `PerioadaIndisponibila`
    pe fiecare cheie, iar un apelant care ar citi mulțimea vidă ca pe un răspuns ar respinge
    ORICE cotă pe o factură veche. Deosebirea e chiar clasa pe care lotul 1 a scos-o din
    `firma_verificari`: *„e invalid" nu e același lucru cu „n-am putut verifica"*.

    Cele patru chei se cer separat fiindcă au istorii diferite: în era 19% coexistau 9% și 5%,
    comasate în 11% de la 01.08.2025. Pentru 2026 mulțimea iese {0, 11, 21}; pentru 2024,
    {0, 5, 9, 19} — fără ca vreo cifră să fie scrisă aici.

    **`la_data` e OBLIGATORIU, și n-a fost din prima.** Prima formă avea `la_data=None → today()`,
    iar `core/test_data_curenta.py` a respins-o: o funcție fiscală care cade pe data curentă e un
    generator latent de cifră validă și falsă — primul apelant care uită data o declanșează. Aici
    ar fi fost chiar cotele unei facturi din trecut, verificate contra legii de azi."""
    cote, temeiuri = set(), []
    for nume in _CHEI_COTE_TVA:
        try:
            valoare, temei = cota(nume, la_data, strict=True)
        except ValueError:      # PerioadaIndisponibila e subclasa: cheia n-are valoare atunci
            if nume == "tva_standard":
                # PRINS LA CALIBRARE (03.09.2026), si era o supra-respingere, nu o scapare:
                # pentru 01.06.2016 registrul dadea {0, 5, 9} — fara cota standard, care atunci
                # era 20% si nu e in registru (prima intrare e 19% din 2017). O factura corecta
                # de-atunci ar fi fost refuzata. Daca lipseste chiar cota STANDARD, tabloul
                # perioadei e INCOMPLET, nu gol: se raspunde „nu pot sti".
                return None, []
            continue
        cote.add(Decimal(valoare) * 100)
        temeiuri.append(temei)
    if not cote:
        return None, []
    # 0 = scutit, sau firmă neplătitoare. Nu vine din registrul de cote fiindcă nu e o cotă
    # stabilită de o normă, ci absența taxei; `common.cota_ceruta` o tratează deja ca VALOARE
    # validă, nu ca absență, iar `creeaza_factura` cere cota explicit tocmai ca 0 să se poată
    # deosebi de „n-a completat nimeni".
    cote.add(Decimal(0))
    return cote, temeiuri


def salariu_minim_luna(la_data=None, strict=True):
    """CF art.77 alin.(3) teza finala: cand in cursul ACELEIASI luni se utilizeaza mai multe valori ale
    salariului minim brut pe tara, se ia in calcul valoarea CEA MAI MICA (acelasi principiu la plafonul de
    20% facilitate). Intoarce (valoare, temei) = cea mai mica valoare a salariului minim ACTIVA in luna lui
    la_data (implicit azi). O luna cu o singura valoare = identic cu cota(). Period-aware.
    TEMEI verificat verbatim in anaf_surse/cod_fiscal_227_2015_consolidat.html (art.77 alin.3)."""
    la_data = la_data or date.today()
    prima = date(la_data.year, la_data.month, 1)
    urm = _adauga_luni(prima, 1)
    active = []
    for din, val, temei in COTE["salariu_minim"]:
        out = getattr(temei, "data_out", None)
        if din < urm and (out is None or out >= prima):
            active.append((val, temei))
    if not active:
        return cota("salariu_minim", prima, strict=strict)
    return min(active, key=lambda vt: vt[0])


def alege_varianta(variante, la_data=None):
    """Alege varianta de FORMULA valabila la la_data - tiparul cota() dar pe COD. variante = [(data_in,
    functie, temei), ...]; intoarce (functie, temei) pentru cea mai recenta cu data_in <= la_data.
    Cotele sunt period-aware prin cota(); formulele (scara, prorata, plafonare, split) devin period-aware
    prin acest dispecer - o schimbare de regula se adauga ca varianta datata, NU ca 'if data' (trecutul
    ramane calculabil: adeverinte/rectificative pe o luna trecuta folosesc regula de ATUNCI). Ridica pe gol."""
    la_data = la_data or date.today()
    for din, fn, temei in sorted(variante, key=lambda r: _ca_data(r[0]), reverse=True):
        if la_data >= _ca_data(din):
            return fn, temei
    # [R147] Mesajul vechi era pentru cine scrie codul. Pentru contabil faptul e altul: la data
    # aceea aplicația nu cunoaște regula de calcul — nu că a greșit el ceva.
    raise ValueError("Pentru data %s nu există nicio regulă de calcul cunoscută de aplicație. "
                     "Verifică data operațiunii: cel mai des e o dată din afara perioadelor "
                     "pentru care regula e scrisă." % _data_ro(la_data))


def _adauga_luni(d, luni):
    """Data + N luni, cu ultima zi a lunii daca ziua nu exista (31 ian + 1 luna = 28/29 feb)."""
    an = d.year + (d.month - 1 + luni) // 12
    luna = (d.month - 1 + luni) % 12 + 1
    zi = d.day
    while zi > 1:
        try:
            return date(an, luna, zi)
        except ValueError:
            zi -= 1
    return date(an, luna, 1)


def cote_neconfirmate(luni=6, la_data=None, prag_pentru=None):
    """RAPORT INTERN (Modelul de temei 01.08, pct.2): valorile CURENTE care n-au mai fost confirmate la
    sursa de peste pragul lor (verificat_la vechi sau lipsa). NU e in interfata contabilului - e alerta
    catre dezvoltator. Inlocuieste expirarea inventata (EXPIRA_DUPA_LUNI, scoasa): legea n-a spus ca
    valoarea expira, dar confirmarea imbatraneste - dezvoltatorul verifica periodic MO. Fereastra intre
    publicarea in MO si actualizarea in aplicatie NU se poate inchide automat (nu exista API legislativ RO).

    PRAG PER COTA (R109, 01.09.2026). `prag_pentru(nume, temei) -> luni | None` da pragul fiecarei
    valori; `None` inseamna *nu se poate calcula pentru asta*. Fara argument, comportamentul e
    IDENTIC cu cel dinainte: un singur prag pentru tot.

    CELE DOUA REGULI ALE LUI COSTIN, implementate literal:

      1. *„Nicio cota nu se reconfirma mai rar decat azi."* Pragul per cota se ia doar daca e **mai
         mic sau egal** cu cel global. Unul mai mare ar slabi supravegherea, iar asta cere o decizie
         scrisa, nu un tabel — deci se ignora si se raporteaza in `prag_sursa`.
      2. *„Orice implicit minte."* O cota FARA prag calculabil **nu iese din monitorizare**: ramane
         pe pragul global, dar randul ei o SPUNE (`prag_sursa="global (prag necunoscut)"`). Daca ar
         iesi, s-ar reconfirma NICIODATA — adica exact incalcarea regulii 1, pe usa din dos.

    Fiecare rand poarta `prag_luni` (cel aplicat) si `prag_sursa`, ca cine citeste raportul sa stie
    daca cifra vine din clasificare sau din podeaua globala.
    """
    la_data = la_data or date.today()
    rez = []
    for nume in registru_complet():   # R1: și constantele ancorate, oricare ar fi importurile
        din, valoare, temei = sorted(COTE[nume], key=lambda r: r[0], reverse=True)[0]
        prag_luni, sursa = luni, "global"
        if prag_pentru is not None:
            p = prag_pentru(nume, temei)
            if p is None:
                sursa = "global (prag necunoscut)"
            elif p <= luni:
                prag_luni, sursa = p, "per articol"
            else:
                # Mai larg decat azi: se IGNORA, si se spune de ce. Regula 1 de mai sus.
                sursa = "global (per articol ar fi fost %s, mai larg — ignorat)" % cate(p, "lună", "luni")
        prag = _adauga_luni(la_data, -prag_luni)
        vl = getattr(temei, "verificat_la", None)
        if vl is None or vl <= prag:
            rez.append({"nume": nume, "valoare": valoare, "temei": temei,
                        "din": din, "verificat_la": vl,
                        "prag_luni": prag_luni, "prag_sursa": sursa,
                        "luni_de_la_confirmare": None if vl is None else
                        (la_data.year - vl.year) * 12 + (la_data.month - vl.month)})
    return sorted(rez, key=lambda r: (r["verificat_la"] or date.min))


# ============================================================
#  PRIMITIVĂ DE POSTARE — agregare note pe conturi (rulaje + sold)
#  Fundație partajată: o folosesc și balanța (verificare) și închiderea (motor).
# ============================================================
def agrega_conturi(note, solduri_initiale=None):
    """
    Din lista de note {debit, credit, suma} construiește {cont: {debit, credit, sold}}.
    sold = sold_inițial + rulaj_debitor - rulaj_creditor.
    """
    rd = defaultdict(Decimal)
    rc = defaultdict(Decimal)
    for n in note:
        s = _dec(n["suma"])
        rd[n["debit"]] += s
        rc[n["credit"]] += s
    si = {k: _dec(v) for k, v in (solduri_initiale or {}).items()}
    conturi = set(rd) | set(rc) | set(si)
    out = {}
    for ct in sorted(conturi):
        sold = si.get(ct, Decimal(0)) + rd[ct] - rc[ct]
        out[ct] = {"debit": _q(rd[ct]), "credit": _q(rc[ct]), "sold": _q(sold)}
    return out


def cere_coloane(rand, chei, unde=""):
    """Verifica CA EXISTA cheile intr-un rand citit din DB. Cheie lipsa -> ValueError.

    DE CE (27.07.2026): `SELECT *` NU crapa cand o coloana dispare din schema - query-ul
    reuseste si randul iese pur si simplu fara cheia aceea. Apoi `s.get("x")` da None, iar
    None e o absenta LEGITIMA pentru un camp optional. Rezultatul: valoarea devine tacit 0.

    Dovedit pe D112: cu `salariu_brut` redenumita, generarea a scos o declaratie de 1333
    caractere cu suma 0, in loc de 1890 cu 5000. Depunere la ANAF cu salarii zero, fara
    niciun semnal. Gaura apare exact intre doua comportamente CORECTE: SELECT * tolerant
    si absenta tratata ca zero.

    CE VERIFICA: PREZENTA cheii, nu valoarea. `salariu_brut = 0` e legitim (salariat in
    concediu medical toata luna); `salariu_brut` INEXISTENT nu e.
    """
    lipsa = [c for c in chei if c not in rand]
    if lipsa:
        raise ValueError(
            "coloane lipsa%s: %s. Randul citit din baza nu are aceste campuri - schema "
            "nu se potriveste cu ce asteapta codul (SELECT * nu semnaleaza asta singur)."
            % ((" în %s" % unde) if unde else "", ", ".join(lipsa)))
    return rand


def cere_coloane_cursor(cur, chei, unde=""):
    """Ca `cere_coloane`, dar verifica pe CURSOR - deci prinde si tabela GOALA.

    DE CE (27.07.2026): `cere_coloane` verifica randurile CITITE. Pe zero randuri n-are ce
    verifica si trece - o coloana disparuta pe o firma fara salariati nu se semnala. Limita
    reala, consemnata cand a fost gasita.

    `cur.description` descrie ce a intors query-ul indiferent cate randuri sunt: pe tabela
    goala da tot lista completa de coloane (dovedit pe tenant_003.salariati: 0 randuri, 20 de
    coloane). Zero cost - nu e query in plus, e metadata pe care driverul o are deja.

    Se cheama IMEDIAT dupa `cur.execute`, inainte de fetch.
    """
    col = {d[0] for d in (cur.description or ())}
    if not col:
        raise ValueError("cursorul nu a întors coloane%s - query-ul n-a rulat?"
                         % ((" la %s" % unde) if unde else ""))
    lipsa = [c for c in chei if c not in col]
    if lipsa:
        raise ValueError(
            "coloane lipsa%s: %s. Query-ul a reusit dar schema nu are aceste campuri - "
            "SELECT * nu semnaleaza asta singur, iar valorile ar deveni tacit zero."
            % ((" în %s" % unde) if unde else "", ", ".join(lipsa)))
    return True


# LIMITE_TEXT_ANAF = sursa UNICA a limitelor de text pentru XML-ul declaratiilor: lungimea
# oficiala C(n) a fiecarui camp din structura ANAF (anaf_surse/dNNN_struct*), CONFIRMATA
# boundary-cu-boundary pe validatorul DUK (len==C(n) -> valid, len==C(n)+1 -> respins).
#
# ISTORIC (corectat 03.08.2026): pana aici se folosea o limita GLOBALA 74, pe premisa "ANAF
# respinge orice text >75". Premisa a fost INFIRMATA de proba DUK: fiecare camp are C(n) propriu
# (den 200, adresa 1000, functie_declar 50, nume/prenume 75, functie_reprez 100, den1 100, ...).
# Limita 74 OVER-trunchia den/adresa/nume/prenume (pierdere de date pe denumiri/adrese reale) SI
# sub-trunchia functie_declar (74 > C(50) => ANAF respingea functii de 51-74 car.). Vezi
# DECIZII.md 03.08 (audit limita text) + GARZI.md. Orice limita noua se adauga AICI, dupa ce e
# probata pe DUK; codul NU are voie sa treaca o limita literala (garda de clasa test_limita_text).
LIMITE_TEXT_ANAF = {
    "d100": {"den": 200, "adresa": 1000, "functie_declar": 50, "nume_declar": 75, "prenume_declar": 75, "telefon": 15},
    "d101": {"denumire": 200, "adresa": 1000, "functie_declar": 50, "nume_declar": 75, "prenume_declar": 75, "telefon": 15},
    "d112": {"den": 200, "numeAsig": 75, "prenAsig": 75, "nume_declar": 75, "prenume_declar": 75, "functie_declar": 50},
    "d205": {"den": 200, "adresa": 1000, "functie_declar": 50, "nume_declar": 75, "prenume_declar": 75, "den1": 100},
    "d300": {"den": 200, "adresa": 1000, "functie_declar": 50, "nume_declar": 75, "prenume_declar": 75, "banca": 50, "cont": 50},
    "d301": {"denumire": 200, "adresa": 1000, "functia_declarant": 50, "nume_declarant": 75, "prenume_declarant": 75, "banca": 50, "cont": 50},
    "d390": {"den": 200, "adresa": 1000, "functie_declar": 50, "nume_declar": 75, "prenume_declar": 75, "mail": 200, "denO": 200},
    "d394": {"den": 200, "adresa": 1000, "denR": 200, "functie_reprez": 100, "adresaR": 1000, "den_intocmit": 75, "calitate_intocmit": 75, "denP": 200},
    "d710": {"den": 200, "adresa": 1000, "functie_declar": 50, "nume_declar": 75, "prenume_declar": 75},
    # d406 = SAF-T: limitele sunt tipurile din XSD (d406_schema_anaf.xlsx, foaia SimpleTypes):
    # SAFshorttextType=18, SAFmiddle1textType=35, SAFmiddle2textType=70, SAFlongtextType=256.
    "d406": {"CompanyName": 256, "StreetName": 70, "City": 35, "PostalCode": 18, "ContactLastName": 70,
             "PartnerName": 70, "AccountDescription": 256, "Description": 256, "PaymentMethod": 18,
             # [lotul 10, C69] antetul nu mai scrie valori fixe: FirstName (S.PN.2) SAFmiddle1textType, Telephone (S.CTH.2)
             # SAFshorttextType, IBANNumber (S.BA.1) SAFmiddle1textType — XSD /opt/duk/saft/saft.xsd
             "ContactFirstName": 35, "Telephone": 18, "IBANNumber": 35},
}


def text_anaf(v, limita):
    """Text pentru un atribut/element XML de declaratie: normalizeaza spatiile si TRUNCHIAZA la
    `limita`. `limita` este OBLIGATORIE = lungimea oficiala C(n) a campului, din LIMITE_TEXT_ANAF
    (nu exista limita globala - fiecare camp are C(n) propriu, confirmat pe DUK). Un apel fara
    limita e o eroare (TypeError), tocmai ca sa fie imposibil sa emiti text cu o limita ne-oficiala."""
    t = " ".join(str(v or "").split())      # normalizeaza spatiile multiple
    return t[:limita]


def sintetic_saft(simbol):
    """Contul sub care SAF-T (D406) declară un simbol din plan: sinteticul, fără analiticul de după punct ('4428.01' -> '4428').
    Nomenclatorul oficial (anaf_surse/d406_nomenclatoare_anaf.properties) are numai sintetice, iar AccountID cu punct e respins
    („numar intreg eronat”). Stă aici, neutru, ca `fereastra_d406`: generatorul (`d406`) și a doua cale (`d406_reconciliere`) o
    folosesc amândouă fără ca a doua să importe din prima (`test_non_tautologie`)."""
    simbol = str(simbol or "")
    return simbol.split(".")[0] if "." in simbol else simbol


def dir_bonuri():
    """[comanda Costin 09.10.2026 pct.7, „director separat pentru bonuri” — deficiența 9] Directorul pozelor bonurilor: SURSA UNICĂ (era
    scris de patru ori: gdpr_export, gdpr_sterge, tenant_stergere, uc_comun). Producția: `~/iconta_date/bonuri/<schema>/`. Plasa își
    are directorul ei (`ICONTA_BON_DIR`, pus de `scripts/e2e_poarta.py`): schemele firmelor de test (`tenant_NNN`) se pot suprapune
    cu ale producției, deci poza unei probe nu are voie să cadă lângă bonurile reale. Pe un mediu care nu se dovedește de test,
    cheia e refuzată."""
    d = os.environ.get("ICONTA_BON_DIR")
    if d:
        from core import mediu_test
        m = mediu_test.motive()
        if m:
            raise RuntimeError("ICONTA_BON_DIR e setat pe un mediu care nu e de test (%s)"
                               % ", ".join(x.cod for x in m))
        return d
    return os.path.expanduser("~/iconta_date/bonuri")



def nume_de_salut(prenume, nume):
    """[269, Lotul 5: „salutul ia ultimul cuvânt din nume («Salut, 253» pentru «Test 253»)”] Numele dintr-un salut (email): prenumele,
    DOAR dacă a fost scris separat (Setări › Profil); altfel numele întreg, așa cum e scris — niciodată „ultimul cuvânt” din nume.
    Perechea din ecrane e `numeDeSalut` (static/js/ecrane/salut.js). PURĂ."""
    return str(prenume or "").strip() or str(nume or "").strip()


def esc(v):
    """[C39, 15.10.2026] Text scris de om (nume, mesaj, email, denumire) pus în HTML-ul unui email: escapat — altfel un nume de firmă
    cu `<` sau un mesaj al cabinetului cu etichete devin markup în emailul destinatarului. Gard: core/test_email_html_escapat.py."""
    import html as _h
    return _h.escape("" if v is None else str(v), quote=True)
