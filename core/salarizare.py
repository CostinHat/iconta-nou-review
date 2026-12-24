"""
core/salarizare.py — calcul salariu brut→net + deduceri + monografie. Calcul PUR, fără DB.
Construit de la zero din Codul fiscal (art. 77, 78, 138, 156, 220^1) + OUG 156/2024.
Cotele (CAS/CASS/impozit/CAM, salariu minim, facilitate) vin din common cu DATĂ de valabilitate.

Conturi salarii (OMFP 1802):
  641 = 421 (brut) ; 421 = 4315 (CAS) ; 421 = 4316 (CASS) ; 421 = 444 (impozit)
  646 = 436 (CAM angajator) ; 421 = 5121 (plata net)
"""
from __future__ import annotations
from decimal import Decimal, ROUND_HALF_DOWN, ROUND_HALF_UP
from math import ceil

from core import common as c
from core.common import _dec, _q
from core.numere import leu_aritmetic

REGULI = "2026.1"
MODUL = "salarizare"

# deduceri (Cod fiscal art. 77)
# Deducere personala de baza — procent din salariul minim, dupa nr. persoanelor in
# intretinere (Cod fiscal art.77 alin.4). Cheia 4 = "4 sau mai multe persoane".
_PCT_DEDUCERE_BAZA = {
    0: Decimal("0.20"), 1: Decimal("0.25"), 2: Decimal("0.30"),
    3: Decimal("0.35"), 4: Decimal("0.45"),
}
PCT_TINERI = Decimal("0.15")                # +15% × salariu minim, tineri <26
DEDUCERE_COPIL_SCOALA = Decimal("100")      # +100 lei/copil la școală
PRAG_VENIT_DEDUCERE = c.ancoreaza("salarizare.PRAG_VENIT_DEDUCERE", Decimal("2000"), c.Temei(  # plafon = salariu_minim + 2000
    "CF", art="77", alin="3", data_in="2023-01-01", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html",
    text_citat=("Deducerea personală de bază se acordă pentru persoanele fizice care au un venit lunar brut de "
                "până la 2.000 de lei peste nivelul salariului de bază minim brut pe țară garantat în plată"),
    lant_acte="forma OG 16/2022 art.I pct.40 (art.IX: de la 01.01.2023)"))


def _nota(debit, credit, suma, temei=None):
    n = {"debit": debit, "credit": credit, "suma": _q(suma),
         "modul": MODUL, "reguli": REGULI}
    if temei:
        n["temei"] = temei
    return n


# ============================================================
#  DEDUCERE PERSONALĂ (art. 77)
# ============================================================
def _deducere_personala_2018(brut, persoane=0, sub_26=False, copii_scoala=0,
                             functie_baza=True, declaratie_copii=False, *, la_data):
    """Întoarce {baza, tineri, copii, total} — sume scăzute din baza impozitului.

    la_data e OBLIGATORIU (keyword-only): deducerea depinde de salariul minim din LUNA de
    realizare a venitului (pliant ANAF). Fara el nu se ghiceste luna curenta - se ridica.

    TEMEI: CF art.77 alin.(4) (scara degresiva 20/25/30/35/45%, prag salariu minim+2000) + alin.(10) lit.a (deducere 100 lei/copil scolarizat). nivel_sursa: REDARE (scara 45% pt 4+ din redare secundara noulcodfiscal, nu MO).
    """
    if la_data is None:
        raise ValueError("deducere_personala: la_data (luna de salarizare) e obligatoriu; "  # invariant-intern-ok: argumentul apelantului
                         "nu se ghiceste luna curentă - salariul minim depinde de luna venitului")
    if not functie_baza:
        return {"baza": _q(0), "tineri": _q(0), "copii": _q(0), "total": _q(0)}
    sm, _ = c.salariu_minim_luna(la_data)  # [#12] art.77(3): cea mai mica valoare din luna
    b = _dec(brut)
    plafon = sm + PRAG_VENIT_DEDUCERE

    # — de bază —
    if b > plafon:
        ded_baza = Decimal(0)
    else:
        pct = _PCT_DEDUCERE_BAZA[min(persoane, 4)]
        if b > sm:
            # [A7, 17.09.2026] Treapta se ROTUNJEȘTE ÎN SUS (ceil), nu în jos (floor). Art. 77 alin.(4)
            # CF: tranșa „sm+1 … sm+50" e prima treaptă de reducere (deducerea scade cu 0,5 puncte pe
            # fiecare 50 de lei sau fracție). Cu floor, un brut de sm+1 primea încă deducerea integrală
            # (20%) în loc de 19,50%; măsurat: greșit pe 49 din fiecare 50 de valori de brut între sm și
            # sm+2.000. `ceil((b-sm)/50)`: sm+1 → 1 treaptă (19,50%), sm+50 → 1, sm+51 → 2 (19,00%).
            trepte = ceil((b - sm) / 50)
            pct = max(Decimal(0), pct - Decimal("0.005") * trepte)
        ded_baza = pct * sm

    # — suplimentar tineri <26 (doar limita superioara: brut <= sm+2000, art.77 alin.10 lit.a) —
    tineri = PCT_TINERI * sm if (sub_26 and b <= plafon) else Decimal(0)
    # — suplimentar copii la școală (indiferent de venit) —
    # [#11 gard defensiv] art.77 alin.(12)-(13): deducerea de 100 lei/copil NU se acorda tacit - cere
    # declaratia parintelui (inscriere in invatamant + declaratie pe proprie raspundere; la mai multi
    # angajatori, ca nu beneficiaza la altul). FEATURE NECABLAT azi (copii_scoala nu e input real,
    # apelantii trec 0); cablarea completa = build-new (§PRODUS). Fara flag -> esec VIZIBIL, nu dublu.
    if _dec(copii_scoala) > 0 and not declaratie_copii:
        raise ValueError(
            "Deducerea de 100 lei/copil (CF art.77 alin.(10) lit.b) se acordă numai pe baza declarației "
            "prevăzute de art.77 alin.(12)-(13): document de înscriere în învățământ + declarația pe "
            "propria răspundere a părintelui (la mai mulți angajatori: și că nu beneficiază la altul). "
            "Câmpul „Declarația părintelui pentru copii” din fișa salariatului nu e bifat, deci deducerea nu se acordă.")
    copii = DEDUCERE_COPIL_SCOALA * _dec(copii_scoala)

    # [lotul 11, deficiența 453; PIVOT față de 205] Fiecare componentă a deducerii se ROTUNJEȘTE LA LEU, aritmetic (>= 0,50 -> +1), O
    # SINGURĂ DATĂ, aici, la sursă: calculul impozitului, fluturașul (`stat_plata_api.randuri_deducere`) și D112 (E3_121 / E3_1221 /
    # E3_1222, E3_12 = suma lor) citesc aceeași cifră. INTERPRETARE CU TEMEI: CF art.77 și HG 1/2016 pct.13 (normele art.77) NU spun
    # cum se rotunjește SUMA (alin.(8) rotunjește PERIOADA); sursa care transează e procedura ANAF a D112 (structura D112, antet,
    # `anaf_surse/d112_struct_anaf.txt`): „Toate valorile sunt numere intregi pozitive. Parametrii pot avea zecimale. Campurile
    # calculate cu ajutorul parametrilor vor avea valori intregi, pozitive obtinute prin rotunjire matematica” — deducerea e procent
    # × salariul minim (parametru), deci câmp calculat, declarat ca întreg (N(15)). Alternativa respinsă: 562,25 în calcul și pe
    # fluturaș, rotunjit numai în D112 — două cifre pentru aceeași deducere. De reconfirmat dacă apare o normă care transează suma.
    ded_baza = leu_aritmetic(ded_baza)
    tineri = leu_aritmetic(tineri)
    copii = leu_aritmetic(copii)
    total = ded_baza + tineri + copii
    return {"baza": _q(ded_baza), "tineri": _q(tineri),
            "copii": _q(copii), "total": _q(total)}


# Variante DATATE ale deducerii personale (tiparul cota() pe cod). O singura versiune azi (CF art.77 in
# vigoare din 2018, fara schimbare reala de scara in istoric); o modificare viitoare se adauga ca intrare
# noua cu data_in, iar deducerea pe o luna trecuta ramane calculata cu regula de atunci.
_VARIANTE_DEDUCERE = [
    ("2018-01-01", _deducere_personala_2018,
     c.Temei("CF", art="77", alin="4", data_in="2018-01-01", nivel_sursa="MO",
             de_cine="Code/Costin", verificat_la="2026-08-06",
             url="anaf_surse/cod_fiscal_227_2015_consolidat.html",
             text_citat="tabel art.77(4): 4 si peste persoane = 45,00% la 1 salariu minim (scara 20/25/30/35/45)")),
]


def _deducere_acordata(ded, venit_net):
    """[lotul 11, C91] Deducerea ACORDATĂ: cea calculată de `deducere_personala`, în limita venitului net al lunii.

    TEMEI: CF art.77 alin.(2): „Deducerea personală cuprinde deducerea personală de bază și deducerea personală suplimentară și se
    acordă în limita venitului impozabil lunar realizat.”; HG 1/2016 Titlul IV pct.13 alin.(1): „… numai pentru veniturile din salarii
    la locul unde se află funcția de bază, în limita venitului realizat.”; OPANAF 605/2026 anexa 1.2, D112 secțiunea E.1 rândul 4
    („deduceri personale acordate … în limita venitului impozabil lunar realizat”). Venitul net = cel din care se scade deducerea
    (CF art.78 alin.(2) lit.a: „venitul net din salarii calculat prin deducerea din venitul brut a contribuțiilor sociale obligatorii”),
    pe contribuțiile nerotunjite, ca baza impozitului.

    INTERPRETARE CU TEMEI (două puncte pe care textul nu le transează):
    - suma plafonată se rotunjește la leu, aritmetic, ca restul deducerii (453; structura D112, antet: „Campurile calculate cu ajutorul
      parametrilor vor avea valori intregi, pozitive obtinute prin rotunjire matematica”) — E3_12 e N(15); baza impozitului rămâne 0
      (fracțiunea de sub 50 de bani se neglijează, HG 1/2016 Titlul IV pct.4).
    - la plafonare, partea acordată se ia întâi din deducerea de bază, apoi din suplimentară (alin.(10) lit.a, apoi lit.b) — ordinea
      din alin.(2) și din alin.(10). Alternativa respinsă: împărțirea proporțională (resturi de rotunjire între componente, fără temei).
      DUKIntegrator verifică numai sumele (E3_12 = E3_121 + E3_122, E3_122 = E3_1221 + E3_1222).
    De reconfirmat dacă apare o normă care transează repartizarea. [482, lotul 12 — supersedează nota „deducerea pe indemnizație e GRI”]
    Venitul net primit aici cuprinde și netul indemnizației CM impozabile (CF art.76 alin.(1), vezi `_calcul_salariu_2018`)."""
    total = _dec(ded["total"])
    vn = max(_dec(venit_net), Decimal(0))
    if total <= vn:
        return ded
    rest = acordat = min(leu_aritmetic(vn), total)
    out = {}
    for k in ("baza", "tineri", "copii"):
        v = min(_dec(ded[k]), rest)
        out[k] = _q(v)
        rest -= v
    out["total"] = _q(acordat)
    return out


def zile_contract_activ(la_data, data_angajare=None, data_incetare=None, suspendari=(), zile_cm=0):
    """[lotul 11, C99] Zilele lucrătoare din luna `la_data` în care contractul a fost ACTIV, pentru contribuția minimă (CF art.146
    alin.(5^6) / art.168 alin.(6^1)): în fereastra contractului (angajare, încetare), fără zilele suspendate (CFP / suspendare) și fără
    zilele concediului medical (`zile_cm` = zilele certificatelor lunii, ca `d112.pull`).

    TEMEI: CF art.146 alin.(5^6): contribuția „nu poate fi mai mică decât nivelul contribuției de asigurări sociale calculate prin aplicarea
    cotei […] asupra salariului de bază minim brut pe țară în vigoare în luna pentru care se datorează contribuția de asigurări sociale,
    corespunzător numărului zilelor lucrătoare din lună în care contractul a fost activ.” Legea 53/2003 (Codul muncii) art.50: „Contractul
    individual de muncă se suspendă de drept în următoarele situații: […] b) concediu pentru incapacitate temporară de muncă”; art.49
    alin.(2): „Suspendarea contractului individual de muncă are ca efect suspendarea prestării muncii de către salariat și a plății
    drepturilor de natură salarială de către angajator.” (`anaf_surse/legea_53_2003_codul_muncii.txt`). INTERPRETARE CU TEMEI (două acte
    combinate; CF nu definește „activ”): zilele de suspendare de drept nu sunt zile în care contractul a fost activ. Confirmată de arbitru:
    DUKIntegrator (DUK regula SP1B4_1) calculează suma limită pe zilele lucrate declarate (B4_1, fără concediul medical) — probat 22.10.2026:
    5.000 lei, 8 zile de CM din 22, „B4_5P(4025) diferit de suma calculata 2625” = ROUND(4.125 × 14 / 22). Alternativa respinsă: zilele
    de CM ca zile active (statul de dinainte: suprataxă 489 lei, D112: 0)."""
    from core import salariu_istoric as _si
    za = len(_si.zile_active(la_data.year, la_data.month, data_angajare, data_incetare, suspendari))
    return max(za - int(zile_cm or 0), 0)


def baza_minima_contributii(la_data, zile_activ):
    """[lotul 11, C99] UNICUL loc de calcul al bazei minime pentru CAS / CASS (CF art.146 alin.(5^6), art.168 alin.(6^1)), folosit de
    `calcul_salariu` (stat, fluturaș, notă) și, prin el, de `d112.pull` (B4_5P / B4_7P): salariul minim al lunii, diminuat cu suma
    netaxabilă (OUG 89/2025 art.III — nivelul de referință, vezi `d112.pull`, part-time-floor 20.08), × zilele lucrătoare active / zilele
    lucrătoare ale lunii, rotunjit la leu aritmetic. Structura D112: „part_time= ROUND(sm*zile_PT /NZL)”, „sm=sm-300”."""
    from core import scadente as _scad
    sm, _ = c.salariu_minim_luna(la_data)
    fac, _ = c.cota("facilitate_salariu_minim", la_data)
    nzl = _scad.zile_lucratoare_luna(la_data.year, la_data.month)
    if not nzl:
        return Decimal(0)
    return leu_aritmetic((_dec(sm) - _dec(fac)) * _dec(zile_activ) / _dec(nzl))


def sub_26_la(data_nastere, la_data):
    """True daca salariatul are SUB 26 de ani la `la_data` (CF art.77 alin.(10) lit.a: 'persoane cu
    varsta de pana la 26 de ani'). data_nastere None -> False (necunoscut, fara deducere - nu se acorda
    tacit). Accepta date sau ISO string."""
    if not data_nastere:
        return False
    import datetime as _dt
    if isinstance(data_nastere, str):
        data_nastere = _dt.date.fromisoformat(data_nastere[:10])
    ani = la_data.year - data_nastere.year - (
        1 if (la_data.month, la_data.day) < (data_nastere.month, data_nastere.day) else 0)
    return ani < 26


def deducere_personala(brut, persoane=0, sub_26=False, copii_scoala=0, functie_baza=True, declaratie_copii=False, *, la_data):
    """Deducerea personala, DISPECER pe la_data (varianta de formula valabila la data venitului).
    TEMEI: CF art.77 alin.(4) (scara degresiva 20/25/30/35/45%, prag salariu minim+2000) + alin.(10) lit.a
    (deducere 100 lei/copil scolarizat). nivel_sursa: REDARE (scara 45% pt 4+ din redare secundara
    noulcodfiscal, nu MO). Versionata in timp: o schimbare de scara -> varianta datata noua, nu 'if data'."""
    if la_data is None:
        raise ValueError("deducere_personala: la_data (luna de salarizare) e obligatoriu; "  # invariant-intern-ok: argumentul apelantului
                         "nu se ghiceste luna curentă - salariul minim depinde de luna venitului")
    fn, _ = c.alege_varianta(_VARIANTE_DEDUCERE, la_data)
    return fn(brut, persoane, sub_26, copii_scoala, functie_baza, la_data=la_data, declaratie_copii=declaratie_copii)


# ============================================================
#  CALCUL SALARIU BRUT → NET
# ============================================================
def _calcul_salariu_2018(brut, persoane=0, sub_26=False, copii_scoala=0,
                   functie_baza=True, la_data=None,
                   norma_intreaga=True, venit_brut_total=None,
                   exceptat_suprataxare=False,
                   tichet_valoare=0, tichet_zile=0, tichet_vacanta=0, data_angajare=None, data_incetare=None,
                   facilitate_prorata=None, tichet_vacanta_exces=0, tichet_cultural=0, tichet_cresa=0,
                   cadou_taxabil=0, declaratie_copii=False, suspendari=(), elemente_variabile=0, venit_cm=0, zile_cm=0,
                   cm_impozabil=None, exces_diurna=0):
    """Întoarce breakdown complet: facilitate, CAS, CASS, deducere, impozit, net, CAM, cost.

    Parametri noi (OUG 89/2025 art.III + art.146 Cod fiscal):
    - norma_intreaga: False pentru part-time. Afecteaza FACILITATEA (HG 146/2026
      o da doar la norma intreaga). NU afecteaza suprataxarea: art. 146(5^6) o
      cere pentru contract "cu norma intreaga SAU cu timp partial".
    - venit_brut_total: venit brut lunar contractual (default = brut), pt plafon facilitate
    - exceptat_suprataxare: elev/student <26, pensionar, multi-contract cu declarație

    TEMEI: CF art.77 (deducere personala), art.146 alin.(5^6)/(5^7) (contributia minima / exceptari
    suprataxare), OUG 89/2025 art.III (facilitate salariu minim); cotele CAS/CASS/impozit/CAM din
    common.COTE (CF art.138/156/78/220^1). nivel_sursa: REDARE.
    NB constructii/agricultura/alimentar: facilitatea sectoriala (scutire impozit art.60 pct.5,
    CAS redus art.138^1) NU se aplica - art.60 pct.5 si art.60^1 ABROGATE de la 01-01-2025 prin
    OUG 156/2024 pct.7-8 art.LXIV (MO 1334/31.12.2024). Din 2025 salariatul din constructii se
    trateaza standard (cote intregi). De aceea NU exista ramura de CAEN aici. nivel_sursa: MO.
    """
    b = _dec(brut)
    sm, temei_sm = c.salariu_minim_luna(la_data)  # [#12] art.77(3)
    cota_cas, _ = c.cota("cas", la_data)
    cota_cass, _ = c.cota("cass", la_data)
    cota_imp, _ = c.cota("impozit_venit", la_data)
    cota_cam, _ = c.cota("cam", la_data)
    facilitate_val, _ = c.cota("facilitate_salariu_minim", la_data)
    plafon_fac, _ = c.cota("plafon_facilitate_salariu_minim", la_data)

    # FACILITATE (OUG 89/2025 art.III) - conditii CUMULATIVE:
    #   (a) norma intreaga  (b) functie de baza  (c) salariul de baza CONTRACTUAL = salariul minim
    #   (d) venit brut total (fara tichete) <= plafon (4300 S1 / 4600 S2)
    # (c) se judeca pe brutul CONTRACTUAL (vbt), NU pe `brut` (= brut_lucrat la apelantii care
    # proratesc CM). OUG 156/2024 art.LXVI lit.a: "salariul de baza brut lunar STABILIT POTRIVIT
    # CONTRACTULUI ... EGAL cu ... salariul minim". Un salariat pe minim cu zile de CM are
    # brut_lucrat < sm dar contractual = sm -> pastreaza facilitatea INTREAGA (reparat 29.07; inainte
    # `b == sm` rula pe brut_lucrat si o pierdea complet pe orice luna cu CM).
    # ATENTIE daca se adauga SPORURI in model: (c) cere salariul de baza FARA sporuri, (d) cere
    # venitul brut TOTAL (cu sporuri). Azi coincid (o singura coloana salariu_brut, fara sporuri) ->
    # ambele pe vbt. Cu sporuri separate diverg: (c) ramane pe baza, (d) trece pe baza+sporuri, iar
    # venit_brut_total trebuie redefinit + un parametru nou pentru baza contractuala.
    vbt = _dec(venit_brut_total) if venit_brut_total is not None else b
    # [retest 07.10 seara, S1] ELEMENTELE VARIABILE (prime, sporuri, ore suplimentare — `core/elemente_salariale.py`) sunt
    # venit din salarii (CF art.76 alin.(1): „toate veniturile în bani … indiferent de … denumirea veniturilor”): intră în
    # brutul plătit și în bazele CAS / CASS / impozit. Condiția (c) rămâne pe salariul de bază FĂRĂ ele (OUG 89/2025 art.III
    # alin.(1) lit.a: „fără a include sporuri și alte adaosuri”), iar condiția (d) trece pe VENITUL BRUT REALIZAT — lit.b:
    # „venitul brut realizat din salarii … astfel cum este definit la art. 76 alin. (1)-(3) … fără a include contravaloarea
    # tichetelor de masă, voucherelor de vacanță … nu depășește nivelul de 4.300 lei inclusiv” -> salariul lucrat + elementele
    # variabile + cadoul taxabil + indemnizația de concediu medical (art.76 alin.(1): „inclusiv indemnizațiile pentru
    # incapacitate temporară de muncă”). Până azi (d) se judeca pe brutul contractual și lipsea pe ramura `facilitate_prorata`.
    var = _dec(elemente_variabile) if _dec(elemente_variabile) > 0 else Decimal(0)
    # [lotul 13, 670 b] EXCEDENTUL DE DIURNĂ (`core/diurna_salariat.py`): venit asimilat salariilor — CF art.76 alin.(2) lit.k): „… pentru
    # partea care depășește plafonul neimpozabil” —, deci și în venitul realizat al condiției (d) (art.76 alin.(1)-(3)). Intră în brutul
    # impozabil și în bazele CAS (art.139 alin.(1) lit.j), CASS (art.157 alin.(1) lit.m), CAM (art.220^4 alin.(1) lit.h) și impozit, dar NU
    # în netul în bani: s-a plătit deja prin decont (625 = 542 / 5311); din salariu se rețin numai contribuțiile și impozitul lui.
    exc_diurna = _dec(exces_diurna) if _dec(exces_diurna) > 0 else Decimal(0)
    venit_realizat = (b + var + (_dec(cadou_taxabil) if _dec(cadou_taxabil) > 0 else Decimal(0)) + _dec(venit_cm or 0)
                      + exc_diurna)
    sub_plafon = venit_realizat <= plafon_fac
    # PRORATA luna de ANGAJARE (zile lucrate / zile lucratoare din luna, fara sarbatori), pentru FACILITATE (forma clasica, fara
    # `facilitate_prorata`). 1 daca nu e luna de angajare (contract activ tot). [lotul 11, C99] Pragul de suprataxare NU mai trece pe aici:
    # `baza_minima_contributii` + `zile_contract_activ` (unicul loc, citit si de `d112.pull`).
    _prorata = Decimal(1)
    if la_data is not None:
        from datetime import date as _date
        import calendar as _cal
        from core import scadente as _scad
        def _pd(v):
            if v is None:
                return None
            if isinstance(v, _date):
                return v
            try:
                return _date.fromisoformat(str(v)[:10])
            except (ValueError, TypeError):
                return None
        _da, _di = _pd(data_angajare), _pd(data_incetare)
        _prima = _date(la_data.year, la_data.month, 1)
        _ultima = _date(la_data.year, la_data.month, _cal.monthrange(la_data.year, la_data.month)[1])
        # fereastra ACTIVA din luna: [max(prima, angajare), min(ultima, incetare)]. Prorata DOAR daca
        # contractul a fost activ o fractiune (angajare dupa prima zi SAU incetare inainte de ultima).
        _start = _da if (_da is not None and _da > _prima) else _prima
        _end = _di if (_di is not None and _di < _ultima) else _ultima
        if _start > _prima or _end < _ultima or suspendari:
            # [lot 19 pct.4c] zilele SUSPENDATE (CFP / suspendare fără drepturi) nu sunt zile „în care contractul a fost
            # activ” — CF art.146 alin.(5^6): minimul se ia „corespunzător numărului zilelor lucrătoare din lună în care
            # contractul a fost activ”; Codul muncii art.49 alin.(2): suspendarea oprește prestarea muncii și plata.
            from core import salariu_istoric as _si
            _zl = _scad.zile_lucratoare_luna(la_data.year, la_data.month)
            _za = len(_si.zile_active(la_data.year, la_data.month, _da, _di, suspendari))
            if _zl:
                _prorata = _dec(_za) / _dec(_zl)
    if facilitate_prorata is not None:
        # PASUL 2a (lit.a) - TEXT EXPLICIT (OUG 156/2024 art.LXVI alin.(4) lit.a): "suma de 300/200 lei SE
        # DIMINUEAZA in functie de perioada din luna in care salariul de baza este MENTINUT la nivelul
        # minim". Apelantul (fiscal) a calculat din salariu_istoric fractia de zile ACTIVE si LA MINIM ->
        # facilitate = facilitate_val x acea fractie. Inlocuieste si eligibilitatea (vbt==sm) si proratarea
        # pe fereastra activa (alin.4 lit.b/c/d): pe zilele la minim, minimul <= plafon automat. Norma
        # intreaga ramane conditie (HG 146/2026). Vezi core/salariu_istoric.py.
        facilitate = facilitate_val * _dec(facilitate_prorata) if (norma_intreaga and functie_baza and sub_plafon) else Decimal(0)
    else:
        # Forma clasica (fara istoric): eligibilitate vbt==sm + proratare pe fereastra activa (alin.4
        # lit.b) angajare / lit.d) incetare). TEXT EXPLICIT (spre deosebire de prag - vezi baza_minima_contributii).
        facilitate = facilitate_val if (
            # interpretare: incadrat_la_minim
            # Egalitatea stricta NU e in textul legii - e alegerea noastra, declarata in
            # core/registru_interpretari.py cu varianta respinsa (prag_maxim) si cu motivul.
            norma_intreaga and functie_baza and vbt == sm and sub_plafon
        ) else Decimal(0)
        facilitate = facilitate * _prorata
    # [D3 02.08.2026] excesul de tichete de vacanta peste plafonul anual (6 sal.minime) = venit
    # SALARIAL integral (CAS+CASS+impozit), in BAZA de contributii - NU linie separata de tichet
    # (31.07: DUK respinge CAS pe exces ca linie separata via B4_7; baza recalc din salariu S731/S74).
    # Cele 3 scutiri sunt conditionate de aceeasi formula 'acordate potrivit legii' (OUG 8/2009 art.1)
    # -> peste plafon cad toate trei (varianta i, DECIZII 31.07). Plafonul (cumulat anual) se verifica
    # de apelant -> aici primim doar portiunea de EXCES a lunii.
    exces_vac = _dec(tichet_vacanta_exces) if _dec(tichet_vacanta_exces) > 0 else Decimal(0)
    # [D3 02.08] excesul intra in VENITUL BRUT impozabil (b_imp), declarat in D112 (S731) - regula DUK
    # S74 recalc B4 din brutul declarat. Atinge tot ce deriva din brut: deducere, CAM, contributii,
    # suprataxare. NET-ul ramane pe CASH (b), excesul e avantaj in natura (tichet), nu numerar.
    # [cadou 16.08] cadou TAXABIL (excedent >300 la eveniment legal / integral la nelegal, CF art.76(4)a
    # + art.142) = venit salarial COMPLET: intra in b_imp ca exces_vac -> CAS/CASS (baza_contrib), CAM, impozit.
    cadou_tax = _dec(cadou_taxabil) if _dec(cadou_taxabil) > 0 else Decimal(0)
    b_imp = b + var + exces_vac + cadou_tax + exc_diurna   # [670 b] excedentul de diurnă: venit salarial, plătit prin decont
    baza_contrib = b_imp - facilitate

    cas = baza_contrib * cota_cas
    cass = baza_contrib * cota_cass

    # [482, lotul 12] În luna cu concediu medical, indemnizația IMPOZABILĂ e venit din salarii (CF art.76 alin.(1): „inclusiv
    # indemnizațiile pentru incapacitate temporară de muncă”), deci intră în venitul brut după care se stabilește deducerea (CF art.77
    # alin.(4): „Pentru contribuabilii care realizează venituri brute lunare din salarii de până la nivelul prevăzut la alin. (3)
    # inclusiv […]”) și în limita ei (alin.(2): „se acordă în limita venitului impozabil lunar realizat”); impozitul lunii se calculează
    # „asupra veniturilor totale din luna respectivă” (HG 1/2016 Titlul IV pct.16 alin.(3)) — cum face deja D112 (baza impozitului =
    # salariu + indemnizația impozabilă − contribuțiile lor − deducerea). Până la 23.10.2026 deducerea se judeca numai pe salariul
    # lucrat. `cm_impozabil` = (brutul, netul de contribuții) indemnizației impozabile, din `cm_impozabil_luna`. INTERPRETARE CU TEMEI:
    # indemnizațiile neimpozabile (CF art.62 lit.c — maternitate, îngrijire copil, risc maternal, oncologic) nu intră nici în venitul
    # brut al deducerii, nici în limita ei (alternativa respinsă: brutul lor în pragul deducerii — ar micșora o deducere pe un venit pe
    # care nu se calculează impozit); de reconfirmat dacă apare o normă care transează.
    # [F133] TICHETE DE MASA: CASS 10% + impozit 10% pe valoarea nominala; FARA CAS, FARA CAM,
    # FARA deducere personala scăzută din ele (aceea e pe salariu; [17.5-A4, AC736] dar intră în venitul brut al treptei, mai jos). Contributia (CASS) e deductibila din baza
    # impozitului (regula Cod fiscal: impozit pe venit-contributii) -> impozit pe (nominal-cass).
    # Nr tichete = zile efectiv lucrate (0 fara pontaj - decis 20.07). Valoarea plafonata la
    # maximul legal (siguranta; inputul e deja validat 0..plafon in salariati_api).
    tv = _dec(tichet_valoare)
    # [lotul 12, C159] plafonul se cere numai când salariatul are tichete: o lună fără plafon verificat în registru (10/2025) nu mai
    # blochează statul unei firme care nu dă tichete
    tv = min(tv, c.cota("tichet_masa_plafon", la_data)[0]) if tv > 0 else Decimal(0)
    tichete_nominal = tv * _dec(tichet_zile)                      # tichete de masa
    # [F133 Faza 2a] tichete de vacanta: suma one-off, ACELASI tratament fiscal ca masa
    # (CASS 10% + impozit 10%, fara CAS/CAM/deducere). Plafonul anual (6 sal.minime) se
    # verifica de apelant (are total_an); calculul taxeaza suma primita.
    tichete_vac = _dec(tichet_vacanta) if _dec(tichet_vacanta) > 0 else Decimal(0)
    # [TICHETE CULTURALE] Legea 165/2018 cap.V. Impozit 10% pe valoarea nominala INTEGRALA; FARA CASS
    # (art.157(2) excepteaza NUMAI masa+vacanta -> culturalul NU intra in CASS, verdict 11), FARA CAS
    # (art.142 lit.r, verdict 10), FARA CAM (art.220^4(2), verdict 12). NU intra in plafonul 33% (verdict 14).
    tichete_cult = _dec(tichet_cultural) if _dec(tichet_cultural) > 0 else Decimal(0)
    # [TICHETE DE CRESA] Legea 165/2018 art.19. Acelasi tratament ca CULTURAL: impozit 10% pe nominal
    # INTEGRAL, FARA CAS/CASS/CAM (art.142 lit.r / 157(2) / 220^4(2)).
    tichete_cresa = _dec(tichet_cresa) if _dec(tichet_cresa) > 0 else Decimal(0)
    _cm_b, _cm_n = (_dec(cm_impozabil[0]), _dec(cm_impozabil[1])) if cm_impozabil else (Decimal(0), Decimal(0))
    # [17.5-A4, AC736] Biletele de valoare acordate potrivit legii (tichete de masă, vouchere de vacanță în plafon, tichete culturale și de
    # creșă) sunt avantaje incluse în veniturile din salarii (CF art.76 alin.(3) lit.h)), deci în „venitul lunar brut” după care se alege
    # treapta deducerii de bază (art.77 alin.(3)–(4); tabelul alin.(4): salariul minim + 1.451…1.500 lei -> 5,00% fără persoane în
    # întreținere). O singură dată: excesul de vacanță și cadoul taxabil sunt deja în b_imp. Deducerea se scade tot din salariu (mai jos).
    bilete_in_venitul_brut = tichete_nominal + tichete_vac + tichete_cult + tichete_cresa
    ded = deducere_personala(b_imp + _cm_b + bilete_in_venitul_brut, persoane, sub_26, copii_scoala, functie_baza,
                             la_data=la_data, declaratie_copii=declaratie_copii)
    # [lotul 11, C91] deducerea ACORDATĂ = cea calculată, în limita venitului net (salariul realizat minus contribuții, plus netul
    # indemnizației impozabile — 482)
    ded = _deducere_acordata(ded, baza_contrib - cas - cass + _cm_n)

    baza_imp = baza_contrib - cas - cass - _dec(ded["total"])
    if baza_imp < 0:
        baza_imp = Decimal(0)
    # [1c · CF art.64, HG 1/2016 tit.IV pct.4] baza de calcul a impozitului se stabileste prin
    # rotunjire la leu: fractiunile <= 50 bani se neglijeaza, > 50 bani se majoreaza (ROUND_HALF_DOWN).
    baza_imp = baza_imp.quantize(Decimal("1"), rounding=ROUND_HALF_DOWN)

    bilete_taxabile = tichete_nominal + tichete_vac
    cass_tichete = bilete_taxabile * cota_cass
    baza_imp_tichete = bilete_taxabile - cass_tichete
    if baza_imp_tichete < 0:
        baza_imp_tichete = Decimal(0)
    baza_imp_tichete += tichete_cult + tichete_cresa  # cultural + cresa: fara cass de dedus -> nominal INTEGRAL
    # [1c · CF art.64, HG 1/2016 tit.IV pct.4] baza impozitului pe tichete se rotunjeste la leu.
    baza_imp_tichete = baza_imp_tichete.quantize(Decimal("1"), rounding=ROUND_HALF_DOWN)
    impozit_tichete = baza_imp_tichete * cota_imp

    # impozitul returnat = TOTAL (salariu + tichete), ca sa fie corect pt net/monografie/D112
    impozit = baza_imp * cota_imp + impozit_tichete
    # [lot 06.10 pct.11, comanda Costin] SUMELE RETINUTE SUNT CELE DECLARATE. D112 declara pe salariat CAS, CASS si
    # impozitul in lei intregi, rotunjite aritmetic (structura D112: „Contributiile se rotunjesc aritmetic”), iar nota
    # le crediteaza din D112 (salarii_contare, R34). Netul cu bani (6.810,24 pe F5 10/2026) lasa 421 nesoldat cu
    # diferenta de rotunjire (6.809,45). Rotunjirea se face O SINGURA DATA, pe valoarea nerotunjita (nu dupa _q la bani:
    # dubla rotunjire), si DUPA baza impozitului - aceea ramane pe contributiile nerotunjite, cu rotunjirea ei proprie
    # (HG 1/2016 Norme Titlul IV pct.4: 4.254,54 -> 4.255 -> impozit 425,50 -> declarat 426).
    cas = leu_aritmetic(cas)
    cass = leu_aritmetic(cass)
    cass_tichete = leu_aritmetic(cass_tichete)
    impozit = leu_aritmetic(impozit)
    impozit_tichete = leu_aritmetic(impozit_tichete)
    net = b + var - cas - cass - cass_tichete - impozit   # [S1] elementele variabile se plătesc în bani

    # [lot 06.10 pct.11] CAM pe BAZA CONTRIBUTIVA, fara suma neimpozabila de la salariul minim: OUG 89/2025 art.III
    # alin.(1) „Prin derogare de la prevederile art. 78, art. 139 alin. (1), art. 140, art. 157 alin. (1) și ale
    # art. 220^4 alin. (1) din Legea nr. 227/2015 … pentru suma de 300 lei/lună … respectiv … 200 lei/lună … nu se
    # datorează impozit pe venit și contribuții sociale obligatorii”. D112 (`sum_bazac`) o scadea deja; cartela nu.
    # Ramane cu bani pe salariat: D112 rotunjeste CAM-ul pe TOTAL (cod 480), iar statul il imparte (stat_plata_api).
    cam = baza_contrib * cota_cam

    # SUPRATAXARE SUB SALARIUL MINIM (art. 146 alin. (5^6) si art. 168 alin. (6^1)
    # Cod fiscal). Verificat la sursa 15.07.2026 (mfinante.gov.ro, text oficial):
    # "in baza unui contract individual de munca CU NORMA INTREAGA SAU CU TIMP PARTIAL
    # ... nu poate fi mai mica decat nivelul contributiei ... asupra salariului de baza
    # minim brut pe tara". CONDITIA LEGALA E VENITUL SUB MINIM, NU NORMA.
    # CORECTIE 15.07.2026: conditia cerea `not norma_intreaga` -> un salariat cu norma
    # intreaga si brut sub minim NU era suprataxat in statul de plata, dar ERA declarat
    # suprataxat in D112 (d112.pull:336 aplica pragul indiferent de norma). Doua cifre
    # diferite pentru acelasi salariat. Divergenta descoperita mecanic, prin control
    # incrucisat nota-vs-declaratie (salarii_contare.control_coerenta).
    # Exceptiile sunt cele de la alin. (5^7): elev/student <26, pensionar, multi-contract
    # cu declaratie pe propria raspundere -> parametrul exceptat_suprataxare.
    # norma_intreaga ramane conditie pentru FACILITATE (HG 146/2026 cere norma intreaga),
    # nu pentru suprataxare.
    # Pragul de suprataxare = nivelul de referinta DIMINUAT, proratat pe luna de angajare cu ACEEASI
    # _prorata ca facilitatea. TEMEI (verificat la sursa 29.07.2026): OUG 156/2024 art.LXVI alin.(5) =
    # OUG 89/2025 art.III - derogarea "NIVELUL... SE DIMINUEAZA cu 300 lei" REDEFINESTE nivelul (3750 in
    # S1 / 4125 in S2); OMF 1855/2022 pct.2 prorateaza "nivelul aferent zilelor lucrate" = nivelul DEJA
    # diminuat. OMF e din 2022, dinaintea facilitatii, si NU tranzeaza combinatia -> aleg B (nivelul
    # diminuat, proratat). Argument: alin.(4) prorateaza EXPLICIT facilitatea (vezi mai sus), alin.(5) doar
    # redefineste nivelul - daca voia 300 intregi peste un prag proratat, ar fi scris-o (ca la alin.4).
    # Alternativa A (sm intreg proratat, apoi 300 intreg) e mai putin fidela literei. De reconfirmat la o
    # norma/ghid ANAF explicit.
    # DIFERENTA DE TEMEI: pragul (alin.5) se prorateaza prin INTERPRETARE; facilitatea (alin.4 lit.b) prin
    # TEXT EXPLICIT. [lot 19, 02.10.2026] Incetarea (data_incetare) si suspendarile (CFP/suspendare); [lotul 11, C99] si zilele de CM ies
    # din zilele active (`zile_contract_activ`).
    # [lotul 11, C99] baza minimă din `baza_minima_contributii` (unicul loc, citit și de `d112.pull`), pe zilele în care contractul a fost
    # ACTIV — fără zilele de concediu medical (`zile_contract_activ`, Codul muncii art.50 lit.b). Până la 22.10.2026 zilele de CM intrau
    # în prorata de mai sus: statul arăta suprataxă (489 lei la 5.000 lei cu 10 zile de CM), iar D112 — 0. Comparația e pe baza întreagă
    # (B2_5, ca DUK: „Daca baza>0 si baza<part_time”).
    podea = baza_minima_contributii(la_data, zile_contract_activ(la_data, data_angajare, data_incetare, suspendari, zile_cm))
    cas_suprataxa = Decimal(0)
    cass_suprataxa = Decimal(0)
    baza_minima_pt = cas_min_pt = cass_min_pt = Decimal(0)
    if (not exceptat_suprataxare) and 0 < leu_aritmetic(baza_contrib) < podea:
        # [lot 06.10 pct.11] ca D112 (B4_8P = ROUND(prag x cota), topup = B4_8P - CAS-ul declarat): diferenta
        # suportata de angajator e contributia minima rotunjita minus contributia retinuta rotunjita.
        baza_minima_pt = podea
        cas_min_pt, cass_min_pt = leu_aritmetic(podea * cota_cas), leu_aritmetic(podea * cota_cass)
        cas_suprataxa = max(cas_min_pt - cas, Decimal(0))
        cass_suprataxa = max(cass_min_pt - cass, Decimal(0))

    return {
        "brut": _q(b_imp),   # [D3] gross impozabil (cu exces vacanta) - declarat in D112
        "facilitate": _q(facilitate),
        "cas": _q(cas),
        "cass": _q(cass),
        "deducere": ded,
        "baza_impozabila": _q(baza_imp),
        # [lotul 11, 453] baza impozitului pe bilete (rotunjită la leu, ca mai sus): D112 E3_14 „Venit baza de calcul al impozitului”
        # = baza salariului + baza biletelor — cea pe care s-a calculat impozitul TOTAL de mai jos (E3_15)
        "baza_impozabila_tichete": _q(baza_imp_tichete),
        "impozit": _q(impozit),
        "net": _q(net),
        "cam": _q(cam),
        "cas_suprataxa": _q(cas_suprataxa),
        "cass_suprataxa": _q(cass_suprataxa),
        # [lotul 11, C99] baza minimă și contribuțiile minime declarate (D112 B4_5P / B4_7P, B4_6P, B4_8P), 0 când nu se aplică
        "baza_minima_pt": _q(baza_minima_pt), "cas_min_pt": _q(cas_min_pt), "cass_min_pt": _q(cass_min_pt),
        # [F133] tichete (0 daca nu primeste / fara pontaj). cass/impozit = pe masa + vacanta
        "tichete_nominal": _q(tichete_nominal),    # tichete de MASA (valoare x zile)
        "tichete_vacanta": _q(tichete_vac),        # tichete de VACANTA in plafon (one-off) - Faza 2a
        "tichete_vacanta_exces": _q(exces_vac),    # [D3] exces peste 6 sm -> venit salarial in baza
        "tichete_cadou": _q(cadou_tax),            # [cadou] partea taxabila -> venit salarial (E3_73)
        "cass_tichete": _q(cass_tichete),          # CASS pe masa + vacanta (inclus in baza CASS D112)
        "impozit_tichete": _q(impozit_tichete),    # impozit pe masa + vacanta + cultural (inclus in "impozit")
        "tichete_cultural": _q(tichete_cult),      # [cultural] valoare nominala; impozit 10%, FARA CASS
        "tichete_cresa": _q(tichete_cresa),        # [cresa] valoare nominala; impozit 10%, FARA CASS
        # angajatorul suporta valoarea nominala a biletelor (le cumpara) - cost real
        "elemente_variabile": _q(var),            # [S1] prime + sporuri + ore suplimentare (în brut și în baze)
        "exces_diurna": _q(exc_diurna),            # [670 b] excedentul de diurnă (în brut și în baze, plătit prin decont, nu în net)
        "cost_angajator": _q(b + var + cam + cas_suprataxa + cass_suprataxa + tichete_nominal + tichete_vac + tichete_cult + tichete_cresa),
    }


# Formula brut->net (prorata + plafonare facilitate + suprataxare + split zi5-6 + tichete) e stabila azi;
# cotele CAS/CASS/impozit/CAM + salariul minim + facilitatea vin period-aware din COTE. O schimbare de
# ALGORITM (nu de cota) -> varianta datata noua, iar o adeverinta/rectificativa pe o luna trecuta o
# recalculeaza cu regula de ATUNCI (bugul campaniei). Azi o singura varianta: comportament neschimbat.
_VARIANTE_CALCUL_SALARIU = [
    ("2018-01-01", _calcul_salariu_2018,
     c.Temei("CF", art="78", data_in="2018-01-01", nivel_sursa="REDARE",
             de_cine="Code/Costin", verificat_la="2026-07-31",
             lant_acte="CF art.77 (deducere), art.146 alin.(5^6)/(5^7) (suprataxare), OUG 89/2025 art.III (facilitate)")),
]


def calcul_salariu(brut, persoane=0, sub_26=False, copii_scoala=0,
                   functie_baza=True, la_data=None,
                   norma_intreaga=True, venit_brut_total=None,
                   exceptat_suprataxare=False,
                   tichet_valoare=0, tichet_zile=0, tichet_vacanta=0, data_angajare=None, data_incetare=None,
                   facilitate_prorata=None, tichet_vacanta_exces=0, tichet_cultural=0, tichet_cresa=0,
                   cadou_taxabil=0, declaratie_copii=False, suspendari=(), elemente_variabile=0, venit_cm=0, zile_cm=0,
                   cm_impozabil=None, exces_diurna=0):
    """Calcul salariu brut->net, DISPECER pe la_data (varianta de formula valabila la luna venitului).
    Dispecer subtire care forwardeaza toti parametrii catre varianta datata; NU duplica corpul.
    TEMEI: CF art.77 (deducere personala), art.146 alin.(5^6)/(5^7) (contributia minima / exceptari
    suprataxare), OUG 89/2025 art.III (facilitate salariu minim); cotele CAS/CASS/impozit/CAM din
    common.COTE (CF art.138/156/78/220^1). nivel_sursa: REDARE. Versionata in timp: o schimbare de
    ALGORITM -> varianta datata noua, nu 'if data' - trecutul (adeverinte/rectificative) ramane corect."""
    from datetime import date as _dt
    fn, _ = c.alege_varianta(_VARIANTE_CALCUL_SALARIU, la_data or _dt.today())
    return fn(brut, persoane=persoane, sub_26=sub_26, copii_scoala=copii_scoala,
              functie_baza=functie_baza, la_data=la_data, norma_intreaga=norma_intreaga,
              venit_brut_total=venit_brut_total, exceptat_suprataxare=exceptat_suprataxare,
              tichet_valoare=tichet_valoare, tichet_zile=tichet_zile, tichet_vacanta=tichet_vacanta,
              data_angajare=data_angajare, data_incetare=data_incetare, facilitate_prorata=facilitate_prorata,
              tichet_vacanta_exces=tichet_vacanta_exces, tichet_cultural=tichet_cultural,
              tichet_cresa=tichet_cresa, cadou_taxabil=cadou_taxabil, declaratie_copii=declaratie_copii,
              suspendari=suspendari, elemente_variabile=elemente_variabile, venit_cm=venit_cm, zile_cm=zile_cm,
              cm_impozabil=cm_impozabil, exces_diurna=exces_diurna)


# ============================================================
#  MONOGRAFIE SALARII — note cu urmă
# ============================================================
def monografie_salariu(calc):
    """Generează notele din rezultatul calcul_salariu."""
    # [F133] CASS retinut = salariu + tichete (tichetele intra in baza CASS); impozitul
    # returnat e deja TOTAL (salariu+tichete). Reteneri suportate din salariul cash (421).
    cass_total = _dec(calc["cass"]) + _dec(calc.get("cass_tichete", 0))
    # [comanda Costin 06.10.2026 pct.2 — 421 la ban] Pe 641 = 421 intră salariul in BANI. `calc["brut"]` e brutul IMPOZABIL:
    # cuprinde și excesul de tichete de vacanță peste plafon și partea taxabilă a cadoului — venit salarial pentru impozit,
    # contribuții și D112, dar dat în TICHETE, nu prin 421. OMFP 1802/2014, contul 642: „În debitul contului 642 … se
    # înregistrează: … valoarea tichetelor acordate salariaților (532)”. Cu forma veche, 421 rămânea cu excesul nesoldat
    # (tenant_001 06/2026: 5.700 lei). Cadoul (integral) îl pune pe 642 = 5328 `salarii_contare.note_lunare`.
    exces_vac = _dec(calc.get("tichete_vacanta_exces", 0))
    # [lotul 13, 670 b] excedentul de diurnă e venit salarial (în brut, pentru contribuții și impozit), dar s-a plătit și s-a înregistrat
    # prin decont (625 = 542 / 5311): pe 641 = 421 nu intră, altfel cheltuiala ar apărea de două ori și 421 ar rămâne nesoldat
    brut_bani = (_dec(calc["brut"]) - exces_vac - _dec(calc.get("tichete_cadou", 0))
                 - _dec(calc.get("exces_diurna", 0)))
    note = [
        _nota("641", "421", brut_bani),          # cheltuială salarii brute (în bani)
        _nota("421", "4315", calc["cas"]),        # CAS reținut (angajat)
        _nota("421", "4316", cass_total),         # CASS reținut (salariu + tichete)
        _nota("421", "444", calc["impozit"]),     # impozit pe venit (salariu + tichete)
        _nota("646", "436", calc["cam"]),         # CAM angajator
    ]
    # [F133] acordarea biletelor de valoare (masa + vacanta): cheltuiala (642) din biletele
    # de valoare (5328). Achizitia biletelor (5328=5121/401) e tranzactie separata.
    tichete_nom = _dec(calc.get("tichete_nominal", 0)) + _dec(calc.get("tichete_vacanta", 0)) + exces_vac
    if tichete_nom > 0:
        note.append(_nota("642", "5328", tichete_nom))  # cheltuiala tichete (masa + vacanta, inclusiv excesul) acordate
    # suprataxare part-time (art.146 Cod fiscal): diferența CAS/CASS suportată
    # de angajator peste venitul real, până la baza-podea (minim - facilitate)
    cas_supra = calc.get("cas_suprataxa", 0)
    cass_supra = calc.get("cass_suprataxa", 0)
    if _dec(cas_supra) > 0:
        note.append(_nota("6451", "4315", cas_supra))   # CAS suprataxa (cheltuială unitate)
    if _dec(cass_supra) > 0:
        note.append(_nota("6453", "4316", cass_supra))  # CASS suprataxa (cheltuială unitate)
    return note


def monografie_plata(net, cont_trezorerie="5121"):
    """421 = 5121/5311 (plata salariului net)."""
    return _nota("421", cont_trezorerie, net)

# ============================================================
#  CONCEDII MEDICALE — OUG 158/2005 + Legea 141/2025 + OUG 91/2025
#  + Ordinul 506/1030/2026 (diminuare 1 zi PER EPISOD, nu per certificat)
#  Verificat la sursa: legislatie.just.ro, MOF 507/19.06.2026
# ============================================================
def _procent_cm_l141_2025(cod, zile_episod, procent_accident=100):
    """Procent indemnizatie dupa cod (nomenclator Legea 125/2006, art. 17-31 OUG 158/2005).
    01=55/65/75 progresiv (Legea 141/2025); 02/03/04=80 sau 100 (FAAMBP, param);
    05/06/07/12/14/51=100 (07 carantina: art.20(3) OUG 158/2005, 100% permanent prin Legea 136/2020); 13/15=75; 08/09=85. Cod 10 (reducere timp munca) NU are
    procent - formula speciala art. 19 (diferenta venit, max 25% din baza) -> ValueError.
    TEMEI: OUG 158/2005 art.17(1) (progresiv 55/65/75, forma Legea 141/2025); art.20(3) + Legea 136/2020 (carantina 07=100%); art.25(1) (maternitate 08=85%); art.30(1) (ingrijire copil 09=85%). nivel_sursa: REDARE (OUG 158/2005 citita, verbatim necapturat)."""
    cod = str(cod or "01").zfill(2)
    if cod == "01":
        # OUG 158/2005 art.17(1) forma Legea 141/2025 (verbatim: anaf_surse/oug_158_2005_consolidat.html):
        # a) pana la 7 zile = 55%; b) intre 8 si 14 zile = 65%; c) "peste 15 zile" = 75%.
        if zile_episod <= 7: return Decimal("0.55")    # lit.a
        if zile_episod <= 14: return Decimal("0.65")   # lit.b
        # GOL DE REDACTARE: lit.b se opreste la 14, lit.c zice "peste 15" -> ziua 15 nu e acoperita
        # explicit de text. DECIZIE arhitect 02.08.2026: ziua 15 = 75% (favorabil asiguratului). Vezi
        # DECIZII.md (ziua 15) + GARZI.md. Gard: test_cm_ziua15_este_75pct.
        if zile_episod >= 15: return Decimal("0.75")   # lit.c + ziua 15 (decizie 02.08)
        return Decimal("0.75")                          # plasa (zile_episod >= 1)
    if cod == "10":
        raise ValueError("cod 10 (reducere timp munca): formula speciala art. 19 - "  # invariant-intern-ok: ramura de calcul aleasă de apelant
                         "folosește calcul_cm_cod10")
    if cod in CODURI_ACCIDENT:
        # [17.5-Z4, AC891] accident de muncă / boală profesională: procentul îl dă avizul casei teritoriale de pensii / DSP (Legea 346/2002
        # art. 32 alin. (2)); cu aviz, art. 33 alin. (1) 80% și alin. (3) 100% la urgență (procentul vine de la apelant), fără aviz regimul bolii
        # obișnuite al codului 01 (Normele OUG 158/2005, OMS 15/2018 art. 67 alin. (1)). Numai codul și durata nu dovedesc nici avizul, nici urgența.
        if procent_accident is None:
            raise ValueError(MESAJ_ACCIDENT_FARA_AVIZ)
        return Decimal(str(procent_accident)) / 100
    if cod in ("05", "06", "07", "12", "14", "51"): return Decimal("1.00")  # infectocontagioase A/urgente/carantina/TBC/neoplazii-SIDA/izolare
    if cod in ("08", "09"): return Decimal("0.85")  # maternitate / ingrijire copil
    return Decimal("0.75")  # 13 cardiovasculare, 15 risc maternal, rest


# Progresivul 55/65/75 (cod 01) e forma Legea 141/2025; scala pre-141 nu e verificata la sursa -> daca
# difera, se adauga o varianta datata cu data_in = intrarea in vigoare a formei vechi (tiparul nu duplica
# logica, o dateaza). Azi o singura varianta: comportament identic pt orice data >= 2018 (fara regresie).
def _procent_cm_pre_141(cod, zile_episod, procent_accident=100):
    """OUG 158/2005 art.17(1) forma ANTERIOARA Legii 141/2025 (valabila pana la 1 august 2025; selectata
    dupa data certificatului INITIAL al episodului - art.XI L141/2025). Cod 01 = 75% UNIFORM (procent unic,
    fara diferentiere pe durata; nu exista lit. a/b/c). alin.(2) si celelalte coduri NU au fost atinse de
    L141/2025 -> identice cu forma post-141 (delegare). Verbatim (anaf_surse/oug_158_2005_pre_L141.html,
    art.17(1)): "se determina prin aplicarea procentului de 75% asupra bazei de calcul stabilite conform art. 10"."""
    if str(cod or "01").zfill(2) == "01":
        return Decimal("0.75")
    return _procent_cm_l141_2025(cod, zile_episod, procent_accident)


# Doua forme DATATE ale art.17(1) (art.XI L141/2025: forma dupa data certificatului INITIAL al episodului):
# pana la 1 august 2025 = 75% uniform (pre-141); de la 1 august 2025 = 55/65/75 progresiv (Legea 141/2025
# art.IX, MOF 699 din 25 iulie 2025, in vigoare la 1 august 2025 conform art.X). Ambele verificate verbatim la MO.
_VARIANTE_PROCENT_CM = [
    ("2018-01-01", _procent_cm_pre_141,
     c.Temei("OUG", 158, 2005, art="17", alin="1", data_in="2018-01-01", nivel_sursa="MO",
             de_cine="Code/Costin", verificat_la="2026-08-07",
             url="anaf_surse/oug_158_2005_pre_L141.html",
             text_citat="art.17(1) pre-141: aplicarea procentului de 75% asupra bazei de calcul stabilite conform art. 10 (procent unic, fara diferentiere pe durata); alin.(2) 100% tuberculoza/SIDA/neoplazii/infectocontagioase grupa A/urgente/arsuri",
             lant_acte="Forma consolidata valabila la 7 martie 2025, ultima inainte de Legea 141/2025")),
    ("2025-08-01", _procent_cm_l141_2025,
     c.Temei("OUG", 158, 2005, art="17", alin="1", data_in="2025-08-01", nivel_sursa="MO",
             de_cine="Code/Costin", verificat_la="2026-08-07",
             url="anaf_surse/oug_158_2005_consolidat.html",
             text_citat="art.17(1) post-141: 55% pana la 7 zile, 65% 8-14 zile, 75% peste 15 zile; (1^1) cardiovascular 75%",
             lant_acte="Legea 141/2025 art.IX (MOF 699 din 25 iulie 2025) in vigoare la 1 august 2025 (art.X)")),
]


def procent_cm(cod, zile_episod, procent_accident=None, la_data=None):
    """Procent indemnizatie CM, DISPECER pe la_data (varianta de formula valabila la data certificatului).
    TEMEI: OUG 158/2005 art.17(1) (progresiv 55/65/75, forma Legea 141/2025); art.20(3)+Legea 136/2020
    (carantina 07=100%); art.25(1) (maternitate 08=85%); art.30(1) (ingrijire copil 09=85%). nivel_sursa:
    REDARE. Versionata in timp: o schimbare de scara -> varianta datata noua, nu 'if data' in corp."""
    from datetime import date as _dt
    from core import nomenclator_cm as _ncm
    # [lotul 4, 04.09.2026] Codul se confrunta cu NOMENCLATORUL inainte de a alege formula. Pana
    # azi, `cod="99"` sau `cod="ABC"` cadeau pe `return Decimal("0.75")` — plasa scrisa pentru
    # codurile 13/15 si celelalte cinci din nomenclator — si primeau o cota fiscala pe care n-o
    # ceruse nicio norma. *Un cod care nu exista nu e „restul", e o intrare gresita.*
    _c = _ncm.normalizeaza(cod) if cod not in (None, "") else "01"
    if _c not in _ncm.CODURI:
        raise ValueError(
            "Codul de indemnizație %r nu există în nomenclatorul concediilor medicale. "
            "Codurile cunoscute: %s." % (cod, ", ".join(sorted(_ncm.CODURI))))
    fn, _ = c.alege_varianta(_VARIANTE_PROCENT_CM, la_data or _dt.today())
    return fn(_c, zile_episod, procent_accident)


def _calcul_cm_cod10_2018(baza_lunara, venit_realizat):
    """Cod 10 - reducere timp munca cu 1/4 (art. 19 OUG 158/2005):
    indemnizatia = baza de calcul - venitul realizat in noua situatie,
    plafonata la 25% din baza de calcul.
    TEMEI: OUG 158/2005 art.19 (reducere timp munca cod 10; plafon 25% din baza de calcul). nivel_sursa: REDARE."""
    b, v = _dec(baza_lunara), _dec(venit_realizat)
    if b <= 0 or v < 0:
        raise ValueError("baza/venit invalide")
    # [lotul 11, C89] indemnizația se rotunjește la leu O DATĂ, aici (ca `_calcul_cm_core`), ca statul / fluturașul (citește suma stocată)
    # și D112 (D_21, B3_7) să poarte aceeași cifră; până la 22.10.2026 se întorcea cu bani și o rotunjea numai D112 (`_d112int`).
    # TEMEI: Normele OUG 158/2005 (Ordinul MS 15/2018 / CNAS 1.311/2017) art.63 Exemplul nr.1: „Bmax = 2.499,59 lei x 25% = 624,89 lei,
    # rotunjit la 625 lei conform legii; Ci = 2.499,59 lei - 1.875 lei = 624,59 lei, rotunjit la 625 lei conform legii”. Modul (>= 0,50
    # -> +1): INTERPRETARE CU TEMEI — exemplele normelor nu au jumătatea; structura D112, antet: „Campurile calculate cu ajutorul
    # parametrilor vor avea valori intregi, pozitive obtinute prin rotunjire matematica”. Rotunjirea e monotonă: min(rotunjit) =
    # rotunjit(min), deci comparația cu plafonul din exemplu dă același rezultat.
    return _q(leu_aritmetic(min(max(b - v, Decimal("0")), b * Decimal("0.25"))))


_VARIANTE_CALCUL_CM_COD10 = [
    ("2018-01-01", _calcul_cm_cod10_2018,
     c.Temei("OUG", 158, 2005, art="19", data_in="2018-01-01", nivel_sursa="REDARE",
             de_cine="Code/Costin", verificat_la="2026-07-31")),
]


def calcul_cm_cod10(baza_lunara, venit_realizat, la_data=None):
    """Cod 10 (reducere timp munca), DISPECER pe la_data.
    TEMEI: OUG 158/2005 art.19 (reducere timp munca cod 10; plafon 25% din baza de calcul). nivel_sursa:
    REDARE. Versionata in timp: o schimbare de plafon -> varianta datata noua, nu 'if data' in corp."""
    from datetime import date as _dt
    fn, _ = c.alege_varianta(_VARIANTE_CALCUL_CM_COD10, la_data or _dt.today())
    return fn(baza_lunara, venit_realizat)

# Coduri accident 02/03/04 (Nomenclator 9 D_9): "neconfirmat de casa de pensii" = G1 (incapacitate temporara,
# OUG 158) cat timp sunt neconfirmate. Legea 319/2006 art.5 lit.g) defineste accidentul de munca (si include
# accidentul de traseu); Legea 346/2002 (FAAMBP) le acopera DUPA confirmarea casei de pensii - atunci ies din
# sistemul CM. Cat timp sunt neconfirmate (asa cum apar in D112) se platesc ca OUG 158/G1 -> SE DIMINUEAZA ca
# orice cod G1 (decizie Costin 09.08.2026 tura 8: propunere aplicata; Legea 319/2006 adusa in corpus).
# Exceptii de la diminuare, Legea 64/2026 alin.(4)/(5) -> art.2(1) OUG 158 lit c)=08 maternitate, d^1)=17
# oncologic, e)=15 risc maternal + programe nationale 12/13/14. Se aplica DE LA 01.06.2026 (Legea 64
# art.VI(4)); spitalizarea (flag) la fel. Izolare 51 NU e aici: SE DIMINUEAZA (decizie Costin 09.08.2026 -
# Ordin 506 alin.(2^1)/(2^2) NU listeaza izolarea; norma de calcul prevaleaza asupra formatului D112).
_CM_COD_EXCEPT_L64 = ("08", "12", "13", "14", "15", "17")
# [17.5-Z4, AC891] codurile de accident de muncă / boală profesională și regimul lor după aviz. Confirmat (aviz «Da»): Legea 346/2002 art. 33
# alin. (1) 80% din media veniturilor din ultimele 6 luni, alin. (3) 100% la urgență medico-chirurgicală; fără diminuarea de o zi (OUG 91/2025
# art. II privește indemnizațiile OUG 158/2005); art. 34: angajatorul suportă primele 3 zile, din a 4-a zi bugetul asigurărilor pentru
# accidente de muncă. Neconfirmat (aviz «Nu»): regimul bolii obișnuite OUG 158/2005 (OMS 15/2018 art. 67 alin. (1)): procentul, diminuarea
# și cota angajatorului ale codului 01.
CODURI_ACCIDENT = ("02", "03", "04")
ZILE_ANGAJATOR_ACCIDENT = 3
MESAJ_ACCIDENT_FARA_AVIZ = ("La codurile 02, 03 și 04 (accident de muncă, accident pe traseu, boală profesională) procentul depinde de avizul "
                            "casei teritoriale de pensii sau al direcției de sănătate publică: cu aviz, Legea 346/2002 art. 33 (80%, 100% la "
                            "urgență medico-chirurgicală); fără aviz, regimul bolii obișnuite (OUG 158/2005, codul 01). Alege dacă există avizul.")


def _calcul_cm_core(venituri_6_luni, zile_lucratoare_6_luni, zile_lucratoare_cm,
                    cod="01", zile_episod=None, prima_zi_din_episod=True,
                    spitalizare=False, la_data=None, exceptat_prima_zi=False,
                    procent_accident=100, venituri_lunare=None, data_episod_initial=None,
                    *, diminuare_activa, exceptii_active=True, program_national=False, zile_ang_deja=None,
                    accident_confirmat=False):
    """
    Ci = Mzbci x procent x (NZLCM - diminuare)
    - Mzbci = suma venituri 6 luni / total zile lucratoare 6 luni
    - diminuare 1 zi: certificate 01.02.2026-31.12.2027, O DATA per episod,
      exceptii (de la 01.06.2026): spitalizare, maternitate 08, oncologic 17, risc maternal 15, PNS 12/13/14;
      accidentele 02/03/04 si izolarea 51 SE diminueaza (G1/OUG 158)
    - rotunjire la leu (norme CNAS)
    TEMEI: OUG 158/2005 (indemnizatie CM: Ci = Mzbci x procent x zile); Ordinul 506/1030/2026
    (MOF 507/2026, diminuare 1 zi certificate 2026-2027); Norme OUG 158/2005 (angajatorul suporta
    zilele 2-6 = primele 5 zile platite, FNUASS din ziua 7). nivel_sursa: REDARE (OUG 158/2005 + Ordinul 506/1030/2026 MOF 507/2026).
    """
    # CM4 - PLAFON 12 salarii minime (OUG 158/2005 art.10 alin.(1), verdict 1 VERDE; OMS 15/2018
    # ART.61 + Exemplul nr.5, verdict 4 VERDE): fiecare venit LUNAR se capeaza la 12 x salariul minim
    # IN LUNA respectiva INAINTE de mediere. Regula "sm in luna" = BLOCAJ MOTIVAT (claim 5 GRI: norma
    # foloseste "an", nu "luna") -> GARZI.md. venituri_lunare = [(venit, zile, data_luna), ...];
    # cand lipseste, comportament vechi (fara plafon, apelanti pe suma).
    if venituri_lunare is not None:
        _suma = Decimal("0"); _zile = 0
        for _venit, _zl, _luna in venituri_lunare:
            _sm, _ = c.salariu_minim_luna(_luna)  # [#12] art.77(3) pe fiecare luna
            _suma += min(_dec(_venit), Decimal("12") * _dec(_sm))
            _zile += int(_zl)
        venituri_6_luni = _suma
        zile_lucratoare_6_luni = _zile
    mz = _dec(venituri_6_luni) / _dec(zile_lucratoare_6_luni or 1)
    ze = zile_episod if zile_episod is not None else zile_lucratoare_cm
    # [CM-episod] art.XI L141/2025: forma art.17(1) se alege dupa data certificatului INITIAL al
    # episodului (data_episod_initial), nu dupa data certificatului curent.
    # [17.5-Z4, AC891] accidentul confirmat ia procentul avizului (80 / 100), cel neconfirmat procentul codului 01 (OMS 15/2018 art. 67)
    _cz_acc = str(cod).zfill(2)
    _confirmat = _cz_acc in CODURI_ACCIDENT and bool(accident_confirmat)
    _cod_regim = "01" if (_cz_acc in CODURI_ACCIDENT and not _confirmat) else cod
    pct = procent_cm(_cod_regim, ze, (procent_accident or 80) if _confirmat else None, la_data=data_episod_initial or la_data)
    # Diminuarea de 1 zi (OUG 91/2025 art.II; Ordin 506/1030/2026 art.78^4(4): NZLCM-1 = prima zi
    # LUCRATOARE), O DATA pe episod (prima_zi_din_episod). Doua categorii de exceptii:
    # SINGURELE exceptii = Legea 64/2026 alin.(4)/(5): 08/15/17 (art.2(1) lit c/d^1/e) + programe nationale
    # 12/13/14 + spitalizare, DOAR de la 01.06.2026 (exceptii_active; art.VI(4)). Accidentele 02/03/04
    # "neconfirmate" (G1/OUG 158, Legea 319/2006 + Nomenclator) si izolarea 51 SE DIMINUEAZA ca orice cod G1.
    diminuare = 0
    if diminuare_activa and prima_zi_din_episod and not exceptat_prima_zi and not _confirmat:
        _cz = str(cod).zfill(2)
        # [D_9a] pacient in program national de sanatate: exceptat de la diminuare (Ordin 506/1030/2026
        # art.78^4 alin.(2^1): "bolnavilor inclusi in programele nationale de sanatate"), fazat 01.06.2026.
        _exceptat_l64 = exceptii_active and (spitalizare or program_national or _cz in _CM_COD_EXCEPT_L64)
        if not _exceptat_l64:
            diminuare = 1
    zile_platite = max(zile_lucratoare_cm - diminuare, 0)
    brut = (mz * pct * zile_platite).quantize(Decimal("1"), rounding=ROUND_HALF_UP)  # rotunjit la leu
    # split angajator/FNUASS (Norme OUG 158/2005): angajatorul suporta zilele 2-6 ale
    # concediului = primele 5 zile lucratoare din cele PLATITE (prima zi diminuata e
    # neplatita, nu reduce plafonul de 5 al angajatorului); FNUASS suporta din ziua 7.
    # [D112 D-field] codurile 100% FNUASS nu au portie de angajator (D_20=0); restul: primele 5 zile angajator
    # [CM-episod] Norme OUG 158/2005: angajatorul suporta zilele 2-6 ale EPISODULUI (nu ale fiecarui
    # certificat) -> pe certificatele de CONTINUARE (not prima_zi_din_episod) portia angajator = 0.
    # [validare_note 06.10.2026, verificat la sursă] Norme OUG 158/2005 (Ordinul 15/1311/2006) art.35 alin.(1): indemnizația se
    # suportă „pentru zilele lucrătoare din duratele … de incapacitate temporară de muncă, socotite din prima zi de
    # incapacitate”; art.36: numai concediile „acordate cu întrerupere între ele … se iau în considerare separat, durata lor nu
    # se cumulează”. Deci pe CONTINUARE cota angajatorului e cea RĂMASĂ din episod (`zile_ang_deja` = zilele pe care le-a
    # suportat deja în certificatele anterioare ale episodului), nu 0: forma veche muta pe FNUASS zile ale angajatorului
    # ori de câte ori certificatul inițial nu acoperise cota (ex. inițial 1 zi, continuare 3 zile -> 0 angajator).
    # `zile_ang_deja=None` = episod NECUNOSCUT apelantului (calcul izolat): continuarea păstrează forma de dinainte (cota
    # considerată consumată pe inițial); `salariati_api.salveaza_concediu` cunoaște episodul și trimite cifra exactă.
    _plafon_ang = ZILE_ANGAJATOR_ACCIDENT if _confirmat else 5   # [17.5-Z4, AC891] Legea 346/2002 art. 34: primele 3 zile
    if zile_ang_deja is None:
        zile_ang_deja = 0 if prima_zi_din_episod else _plafon_ang
    zile_ang = 0 if str(cod).zfill(2) in _CM_COD_FNUASS_INTEGRAL else min(zile_platite, max(_plafon_ang - int(zile_ang_deja), 0))
    zile_fnuass = zile_platite - zile_ang
    brut_ang = (mz * pct * zile_ang).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    brut_fnuass = brut - brut_ang
    return {
        "baza": _q(venituri_6_luni),
        "media_zilnica": _q(mz), "procent": _q(pct * 100),
        "zile_platite": zile_platite, "diminuare": diminuare,
        "zile_ang": zile_ang, "zile_fnuass": zile_fnuass,
        "brut": _q(brut), "brut_ang": _q(brut_ang), "brut_fnuass": _q(brut_fnuass),
    }


def _calcul_cm_2018(*a, **k):
    return _calcul_cm_core(*a, diminuare_activa=False, exceptii_active=False, **k)


def _calcul_cm_2026_fara_exceptii(*a, **k):
    # 01.02.2026-31.05.2026: diminuare activa, dar exceptiile Legea 64 alin.(4)/(5) INCA nu se aplica
    # (Legea 64 art.VI(4): de la 01.06.2026). Accidentele 02/03/04 raman excepate independent de data.
    return _calcul_cm_core(*a, diminuare_activa=True, exceptii_active=False, **k)


def _calcul_cm_2026(*a, **k):
    return _calcul_cm_core(*a, diminuare_activa=True, exceptii_active=True, **k)


def _calcul_cm_2028(*a, **k):
    return _calcul_cm_core(*a, diminuare_activa=False, exceptii_active=False, **k)


# Diminuarea de 1 zi (OUG 91/2025 art.II(1)) e pe FEREASTRA certificatelor eliberate 01.02.2026-31.12.2027;
# exceptiile Legea 64/2026 alin.(4)/(5) intra abia de la 01.06.2026 (art.VI(4)). Patru variante datate:
# fara diminuare < 02.2026; diminuare FARA exceptii 02-05.2026; diminuare CU exceptii 06.2026-12.2027; fara
# diminuare de la 2028. Dispecerul alege pe DATA ELIBERARII certificatului. Nimic hardcodat pe data in corp.
_VARIANTE_CALCUL_CM = [
    ("2018-01-01", _calcul_cm_2018, c.Temei("OUG", 158, 2005, nivel_sursa="REDARE", de_cine="Code/Costin", verificat_la="2026-07-31")),
    ("2026-02-01", _calcul_cm_2026_fara_exceptii, c.Temei("OUG", 158, 2005, nivel_sursa="REDARE", de_cine="Code/Costin", verificat_la="2026-08-09", lant_acte="OUG 91/2025 art.II(1): diminuare 1 zi de la 01.02.2026; exceptiile Legea 64 abia de la 01.06.2026")),
    ("2026-06-01", _calcul_cm_2026, c.Temei("OUG", 158, 2005, nivel_sursa="REDARE", de_cine="Code/Costin", verificat_la="2026-08-09", lant_acte="Legea 64/2026 art.VI(4): exceptiile alin.(4)/(5) (08/15/17 + programe nationale + spitalizare) de la 01.06.2026; Ordin 506/1030/2026 art.78^4")),
    ("2028-01-01", _calcul_cm_2028, c.Temei("OUG", 158, 2005, nivel_sursa="REDARE", de_cine="Code/Costin", verificat_la="2026-07-31")),
]


def calcul_cm(venituri_6_luni, zile_lucratoare_6_luni, zile_lucratoare_cm,
              cod="01", zile_episod=None, prima_zi_din_episod=True,
              spitalizare=False, la_data=None, exceptat_prima_zi=False,
              procent_accident=100, venituri_lunare=None, data_episod_initial=None, data_eliberare=None,
              program_national=False, zile_ang_deja=None, accident_confirmat=False):
    """Indemnizatia de concediu medical, DISPECER pe DATA ELIBERARII certificatului (data_eliberare;
    OUG 91/2025 art.II(1) "certificatele ... eliberate in perioada"). Fallback pe la_data daca lipseste.
    TEMEI: OUG 158/2005 (indemnizatie CM: Ci = Mzbci x procent x zile); Ordinul 506/1030/2026 (MOF
    507/2026, diminuare 1 zi 2026-2027); Norme OUG 158/2005 (angajator zilele 2-6 = primele 5 platite,
    FNUASS din ziua 7). nivel_sursa: REDARE (OUG 158/2005 + Ordinul 506/1030/2026 MOF 507/2026)."""
    from datetime import date as _dt
    fn, _ = c.alege_varianta(_VARIANTE_CALCUL_CM, data_eliberare or la_data or _dt.today())
    return fn(venituri_6_luni, zile_lucratoare_6_luni, zile_lucratoare_cm, cod, zile_episod,
              prima_zi_din_episod, spitalizare, la_data, exceptat_prima_zi, procent_accident,
              venituri_lunare=venituri_lunare, data_episod_initial=data_episod_initial,
              program_national=program_national, zile_ang_deja=zile_ang_deja,
              accident_confirmat=accident_confirmat)


# Coduri indemnizatie pt care NU se retine CASS (verif. la sursa: art.17(2) OUG 34/2024,
# aplicabil dupa 12.04.2024). CASS se retine DOAR pt 01 (boala obisnuita), 07 (carantina),
# 10 (reducere program). CAS 25% se retine UNIFORM pe indemnizatia CM (CF art.139(1)(o)+140). Impozit 10% mereu.
# Coduri 100% FNUASS (D112 spec, linia 5664: daca D_9 in (08,09,91,92,10,15,17) atunci D_20=0):
# angajatorul NU suporta primele 5 zile - toata indemnizatia din FNUASS. Maternitate/ingrijire/
# risc maternal/reducere program.
_CM_COD_FNUASS_INTEGRAL = ("08", "09", "10", "15", "17", "91", "92")
_CM_COD_CU_CASS = ("01", "07", "10")
# Coduri de indemnizatie NEIMPOZABILE (CF art.62 lit.c, in vigoare 2022+): indemnizatiile pentru risc
# maternal, maternitate, cresterea/ingrijirea copilului si ingrijirea pacientului cu afectiuni oncologice.
# Mapare cod->categorie = structura D112 C2-rows (anaf_surse/d112_struct_anaf.txt): Rd.3 "Sarcina"=08 (l.1712);
# Rd.4 ingrijire copil=09/91/92 (l.5452 "D_9=09,91,92"); Rd.4.1 oncologic=17 (l.5464 "D_9=17"); Rd.5 risc
# maternal=15 (l.5695 "D_9=15,D_23=RM"). Cod 10 (reducere timp munca) e FNUASS-integral DAR IMPOZABIL
# (inlocuitor de salariu, NU e in art.62 lit.c) -> EXCLUS din set. nivel_sursa: MO (CF art.62) + REDARE (D112 struct).
_CM_COD_NEIMPOZABIL = ("08", "09", "15", "17", "91", "92")


def cm_impozabil_luna(certificate, la_data=None):
    """[482, lotul 12] (brutul, netul de contribuții) indemnizațiilor CM IMPOZABILE ale lunii unui salariat — intrarea `cm_impozabil` a
    lui `calcul_salariu`. Pe certificat, ca D112 (`d112.calcul_d112`, ramura CM): brutul = partea angajatorului + partea FNUASS, fiecare la
    leu; contribuțiile din `taxe_cm` (funcția unică); codurile neimpozabile (CF art.62 lit.c, `_CM_COD_NEIMPOZABIL`) nu intră.
    `certificate` = [{"cod", "brut_ang", "brut_fnuass"}]."""
    brut = net = Decimal(0)
    for x in certificate or ():
        cod = str(x.get("cod") or "01").zfill(2)
        if cod in _CM_COD_NEIMPOZABIL:
            continue
        xb = leu_aritmetic(_dec(x.get("brut_ang") or 0)) + leu_aritmetic(_dec(x.get("brut_fnuass") or 0))
        t = taxe_cm(xb, cod, la_data)
        brut += xb
        net += xb - _dec(t["cas"]) - _dec(t["cass"])
    return (brut, net) if brut > 0 else None


def _taxe_cm_2018(brut, cod="01", la_data=None):
    """Retineri pe indemnizatia de concediu medical (OUG 158/2005 + Cod fiscal).
    - CAS 25% UNIFORM pe toate codurile (CF art.139(1)(o)+140; se aplica si maternitate/copil - ghid ANAF)
    - CASS 10% DOAR pentru codurile 01/07/10; scutit pentru rest (08 maternitate,
      15/16/17, 09 ingrijire copil, 05/06/51/91/92/12/13/14 etc.)
    - impozit 10% pe (brut - cass), fara deducere personala pe indemnizatie
    TEMEI: CF art.139(1)(o)+140 (CAS 25% pe indemnizatie); art.155(1) lit.i (CASS 10% cod 01/07/10); art.78 (impozit 10%). nivel_sursa: INTERPRETARE_OFICIALA (CAS 25% pe maternitate/copil = ghid ANAF, nu litera actului).
    Intoarce {cas, cass, impozit, net}."""
    from core import common as _c
    b = _dec(brut)
    cota_cas, _ = _c.cota("cas", la_data)
    cota_cass, _ = _c.cota("cass", la_data)
    cota_imp, _ = _c.cota("impozit_venit", la_data)
    cas = (b * cota_cas).quantize(Decimal("1"), rounding=ROUND_HALF_UP)   # CAS 25% UNIFORM pe toate codurile (CF art.139(1)(o)+140)
    cass = (b * cota_cass).quantize(Decimal("1"), rounding=ROUND_HALF_UP) if str(cod).zfill(2) in _CM_COD_CU_CASS else Decimal(0)
    # [CF art.62 lit.c] indemnizatiile de maternitate/ingrijire copil/risc maternal/oncologic = NEIMPOZABILE
    impozit = (Decimal(0) if str(cod).zfill(2) in _CM_COD_NEIMPOZABIL
               else ((b - cas - cass) * cota_imp).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    net = b - cas - cass - impozit
    return {"cas": _q(cas), "cass": _q(cass), "impozit": _q(impozit), "net": _q(net)}


_VARIANTE_TAXE_CM = [
    ("2018-01-01", _taxe_cm_2018,
     c.Temei("CF", art="139", alin="1", lit="o", data_in="2018-01-01", nivel_sursa="INTERPRETARE_OFICIALA",
             de_cine="Code/Costin", verificat_la="2026-07-31",
             lant_acte="OUG 34/2024 art.17(2) (CASS doar cod 01/07/10, dupa 12.04.2024)")),
]


def taxe_cm(brut, cod="01", la_data=None, accident_confirmat=False):
    """Retineri pe indemnizatia de concediu medical, DISPECER pe la_data.
    [17.5-Z4, AC891] indemnizația accidentului confirmat (Legea 346/2002) nu e indemnizație OUG 158/2005: nu intră în baza CAS a
    indemnizațiilor (structura D112: B3_7 „Baza calcul cas aferenta indemnizatiilor (OUG 158/2005)” = B3_12 + B3_13) și nu e printre
    codurile cu CASS (CF art.155 alin.(1) lit.i: 01, 07, 10); se impozitează ca venit din salarii (CF art.76 alin.(1)).
    TEMEI: CF art.139(1)(o)+140 (CAS 25% pe indemnizatie); art.155(1) lit.i (CASS 10% cod 01/07/10);
    art.78 (impozit 10%). nivel_sursa: INTERPRETARE_OFICIALA (CAS 25% pe maternitate/copil = ghid ANAF,
    nu litera actului). Versionata in timp: o schimbare de regula -> varianta datata noua, nu 'if data'."""
    from datetime import date as _dt
    fn, _ = c.alege_varianta(_VARIANTE_TAXE_CM, la_data or _dt.today())
    if accident_confirmat and str(cod).zfill(2) in CODURI_ACCIDENT:
        _cota_imp, _ = c.cota("impozit_venit", la_data)
        b = _dec(brut)
        impozit = (b * _cota_imp).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        return {"cas": _q(Decimal(0)), "cass": _q(Decimal(0)), "impozit": _q(impozit), "net": _q(b - impozit)}
    return fn(brut, cod, la_data)



# ============================================================
#  REGISTRU TRATAMENT FISCAL — bilete de valoare (Legea 165/2018 + CF). GARD (test_bilete_valoare_declara_
#  toate_tratamentele): fiecare bilet de valoare acordabil (beneficii_api.TIPURI + "masa") declara EXPLICIT
#  cele 4 tratamente (impozit/CAS/CASS/CAM) + sursa plafonului semestrial/anual. Adaugarea unui bilet nou
#  fara declaratie -> testul pica. Impiedica "copierea tacita" a tratamentului de la alt bilet (ex. CASS de
#  la masa la cultural, care ar fi GRESIT - art.157(2) excepteaza NUMAI masa+vacanta).
# ============================================================
BILETE_VALOARE_TRATAMENT = {
    # [17.5-A5, AC646] citate reconfirmate literal în forma consolidată a Portalului Legislativ (anaf_surse/cod_fiscal_227_2015_consolidat.txt,
    # sha256 dc5b2b06…, istoric consolidări până la 08.08.2026): art.25 alin.(3) lit.c) „cheltuielile reprezentând tichetele de masă și vouchere
    # de vacanță acordate de angajatori, potrivit legii” (deductibilitate limitată la profit; NU lit.b), care e a cheltuielilor sociale de 5%, cu
    # tichetele cadou / culturale / de creșă la pct.3); art.78 alin.(2) lit.a) „... venitul net din salarii calculat prin deducerea din venitul
    # brut a contribuțiilor sociale obligatorii aferente unei luni, datorate potrivit legii ...” — textul literal NU numește tichetele sau CASS;
    # deducerea CASS din baza impozitului pe tichete e CONCLUZIE (CASS pe tichete e contribuție obligatorie, art.157 alin.(2)).
    "masa":     {"impozit": "10% pe (nominal - cass)", "cas": False, "cass": "10%", "cam": False,
                 "plafon_sursa": "tichet_masa_plafon (COTE; Legea 201/2025)",
                 "temei": "CF art.76(3)h / 142 lit.r / 157(2); art.78(2)a (baza: brut minus contribuțiile obligatorii); art.25(3)c (deductibilitate la profit)"},
    "vacanta":  {"impozit": "10% pe (nominal - cass)", "cas": False, "cass": "10%", "cam": False,
                 "plafon_sursa": "nivel maxim 6 sm/an (OUG 8/2009 art.1); excesul = venit salarial",
                 "temei": "CF art.76(3)h / 142 lit.r / 157(2); art.78(2)a (baza: brut minus contribuțiile obligatorii); art.25(3)c (deductibilitate la profit)"},
    "cadou":    {"impozit": "neimpozabil <=300/eveniment legal; peste = salarial", "cas": "peste plafon",
                 "cass": "peste plafon", "cam": "peste plafon",
                 "plafon_sursa": "300 lei/eveniment (CF art.76(4) lit.a)",
                 "temei": "CF art.76(4) lit.a / 142 lit.b"},
    "cresa":    {"impozit": "10% pe valoarea nominala INTEGRALA", "cas": False, "cass": False, "cam": False,
                 "plafon_sursa": "450/luna/copil (L165 art.19(1)); indexare GRI verdict 17 - neaplicata",
                 "temei": "CF art.76(3)h / 142 lit.r / 157(2) / 220^4(2); L165/2018 art.19"},
    "cultural": {"impozit": "10% pe valoarea nominala INTEGRALA", "cas": False, "cass": False, "cam": False,
                 "plafon_sursa": "plafon_cultural() - semestrial indexat prin ordine MF/MC (Legea 165/2018 art.22)",
                 "temei": "CF art.76(3)h(v13)/142 lit.r(v10)/157(2)(v11)/220^4(2)(v12); art.25(3)b pct.3 (deductibil 5% angajator)"},
}
