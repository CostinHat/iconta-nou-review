# -*- coding: utf-8 -*-
"""
core/d100_reconciliere.py — A DOUA CALE D100 (gard de continut, pas 4/4 lant reconciliere).

DE CE EXISTA: DUK valideaza STRUCTURA D100, nu SEMANTICA. O declaratie cu suma_dat
GRESITA dar structural valida (obligatie prezenta, cod_bugetar corect, nr_evid 23c,
cota=1 la micro) trece azi la DUKIntegrator. Golden dintr-o declaratie ANAF completata
cu cifre nu se poate (anaf_surse/ nu are nicio declaratie completata - vezi memoria
"anaf-surse-fara-exemple-completate"). Deci gardul de continut = recalcul INDEPENDENT al
obligatiei din SURSA (registrul contabil), confruntat cu generatorul.

GAPUL DIN CATALOG PE CARE-L INCHIDE (CATALOG_INVALIDITATE.md "### D100" #31, aggregation-loss):
suma_dat iese gresita pentru ca agregarea veniturilor din pull-ul generatorului difera de
sursa reala (fereastra gresita, filtru status/cont gresit, rand scapat din SUM, obligatie
dublata/lipsa) -> azi XML emis + DUK-valid, NIMENI nu prinde. Calea 2 il face divergenta.

CE RECONCILIAZA (sursa -> declaratie):
  Baza impozabila D100 = veniturile CONTABILIZATE pe cont 70x, note status='validata', in
  fereastra trimestrului (perioada.interval()). Obligatia = baza x cota (micro 121 -> 1%,
  profit 103 -> 16%). Calea 2 isi trage SINGURA din inregistrari_linii suma pe 70x (SQL
  PROPRIU), o inmulteste cu cota din REGISTRU (core.common.cota, NU literal inline) si
  confrunta suma_dat rezultata cu res.obligatii[cod_oblig].suma_dat al generatorului.

CE PRINDE: venit scapat din agregarea pull a generatorului (fereastra/status/cont gresit,
           drop de rand din SUM), obligatie lipsa sau dublata, suma_dat != baza x cota -
           orice face suma_dat a generatorului sa difere de recalculul independent din 70x.

CE NU PRINDE (LIMITE DECLARATE, GARZI cat.4 "Iesire catre autoritati"):
  1. COTA (rata impozit) e INTRARE PARTAJATA: ambele cai o iau din acelasi registru COTE
     (sau din acelasi `manual={'cota':...}`). O cota gresita in registru/manual NU produce
     divergenta (nu se compara cu ea insasi) - raspunderea sursei, nu a acestui gard.
  2. MIS-BOOKING la sursa (blind spot PARTAJAT): venit inregistrat pe cont != 70x, sau nota
     status != 'validata', sau necontabilizat -> ambele cai il rateaza IDENTIC. Gardul prinde
     o AGREGARE gresita a generatorului fata de aceleasi randuri sursa, NU o postare gresita a
     contabilului (input partajat gresit = raspunderea contabilului, CLAUDE.md §8).
  3. REGIMURI in afara micro(121)/profit(103): generatorul nu emite obligatie pentru ele ->
     NEACOPERIT explicit (return acoperit=False, nu alarma falsa).
  4. Obligatii ALTE decat impozitul pe venit/profit din 70x (accize, alte impozite adaugate
     manual) - in afara scopului; calea 2 recalculeaza doar impozitul pe baza 70x.
  5. Ajustari pe baza impozabila anuala (chelt. nedeductibile la profit, scutiri la micro)
     apartin D101 (anual), NU D100 (plata pe venit brut trimestrial) - in afara scopului.

NON-TAUTOLOGIE (probata prin cod - vezi test_d100_reconciliere.test_non_tautologie_*):
acest modul NU importa `core.d100` si NU foloseste `calcul_d100`, `pull` sau `_i` din
generator. SQL propriu pe inregistrari_linii + cota din core.common + Decimal. Cele doua
cai NU impart codul de agregare, deci un bug in pull-ul generatorului (venit scapat,
fereastra gresita, filtru gresit) apare ca divergenta, nu ca acord tautologic.

PRECONDITIE: conn e pozitionat pe schema tenantului (acelasi contract ca `d100.pull`, care
nu seteaza search_path - conn vine din db.get_conn(tenant)).
"""

from core.pdf_util import diferenta as _dif, bani as _bani   # [Retest 2 pct.2] diferența în cuvinte
from core import afirmatii as _af  # [P8] necunoasterea isi poarta domeniul
from decimal import Decimal, ROUND_HALF_UP

from core.common import cota as _cota, cheie_manual as _cheie_manual
from core import repo_d100_reconciliere as _repo

# Nomenclator regim -> (cod_oblig XML, nume cota in registrul COTE). RE-DECLARAT aici (NU
# importat din d100) ca sa nu existe cod comun cu calea 1: micro=poz.5 cod_oblig 121 (impozit
# pe veniturile microintreprinderilor), profit=poz.2 cod_oblig 103 (impozit pe profit PJ).
_REGIM_OBLIG = {
    "micro":  ("121", "impozit_micro"),
    "profit": ("103", "impozit_profit"),
}


class ReconciliereD100(ValueError):
    """Obligatia generatorului nu se reconciliaza cu recalculul din sursa (70x). Poarta AMBELE valori."""


def _q(x):
    """Rotunjire fiscala ARITMETICA la intreg (ROUND_HALF_UP), ca in CLAUDE.md 'Rotunjire fiscala'.
    NU se importa `_i` din d100 - calea 2 e autonoma inclusiv pe rotunjire."""
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _venituri_independent(conn, perioada, fereastra=None):
    """Venituri din ORICE sursa (70x+75x+76x) minus 709, note VALIDATE, in fereastra.
    SQL PROPRIU - aceeasi REGULA ca `repo_d100.select_inregistrari_linii` (A8, art. 53(1)), dar
    agregare INDEPENDENTA (nu se cheama pull). [A8, 17.09.2026] Inainte lua doar 70x, deci diverge de
    generator care include acum 75x/76x si scade 709 -> gardul bloca generarea D100.
    `fereastra=(inc, sf)` suprascrie perioada.interval() (folosit de reconcilierea PROFIT pentru
    ferestrele CUMULATIVE de la 01.01, art.41 - vezi reconciliaza)."""
    inc, sf = fereastra if fereastra is not None else perioada.interval()
    # [C119] rulajul NET al veniturilor (credit − debit pe 70x / 75x / 76x; 709 și debitul 707 = 4427 al notei Z se scad)
    q = ("SELECT COALESCE(SUM(CASE WHEN (l.cont_credit LIKE '70%%' OR l.cont_credit LIKE '75%%' "
         "        OR l.cont_credit LIKE '76%%') THEN l.suma ELSE 0 END),0) "
         "     - COALESCE(SUM(CASE WHEN (l.cont_debit LIKE '70%%' OR l.cont_debit LIKE '75%%' "
         "        OR l.cont_debit LIKE '76%%') THEN l.suma ELSE 0 END),0) "
         "FROM inregistrari_linii l "
         "JOIN inregistrari i ON i.id = l.inregistrare_id "
         "WHERE i.status='validata' AND i.data >= %s AND i.data < %s "
         "AND l.cont_debit NOT LIKE '121%%' AND l.cont_credit NOT LIKE '121%%'")   # [C15] fără închiderea în 121
    with conn.cursor() as cur:
        return Decimal(str(_repo.sql(cur, q, inc, sf)[0] or 0))


def _cheltuieli_independent(conn, perioada, fereastra=None):
    """SUM(l.suma) pe cont_debit 6xx (cheltuieli), note VALIDATE, in fereastra. SQL PROPRIU.
    Pentru regim PROFIT: profit contabil = venituri(70x) - cheltuieli(6xx) (baza impozitului pe profit).
    `fereastra=(inc, sf)` suprascrie perioada.interval() (ferestrele CUMULATIVE ale reconcilierii profit)."""
    inc, sf = fereastra if fereastra is not None else perioada.interval()
    q = ("SELECT COALESCE(SUM(CASE WHEN l.cont_debit LIKE '6%%' THEN l.suma ELSE 0 END),0) "   # [C119] rulajul net: debit − credit
         "  - COALESCE(SUM(CASE WHEN l.cont_credit LIKE '6%%' THEN l.suma ELSE 0 END),0) FROM inregistrari_linii l "
         "JOIN inregistrari i ON i.id = l.inregistrare_id "
         "WHERE i.status='validata' "
         "AND i.data >= %s AND i.data < %s AND l.cont_debit NOT LIKE '121%%' AND l.cont_credit NOT LIKE '121%%'")   # [C15] fără închiderea în 121
    with conn.cursor() as cur:
        return Decimal(str(_repo.sql_2(cur, q, inc, sf)[0] or 0))


def _rezultat_contabil_independent(conn, fereastra):
    """Rezultatul contabil al ferestrei, ca rândul 7 din D101: (venituri de exploatare − cheltuieli de exploatare) + (venituri financiare
    76x − cheltuieli financiare 66x), fiecare componentă rotunjită la leu înainte de adunare (ca rândurile 1, 2, 4, 5). Note VALIDATE, fără
    închiderea în 121. SQL PROPRIU: calea 2 nu cheamă `d101.pull`.

    [lotul 10, deficiența 425] Plus rulajele PRELUATE din balanța de deschidere care intră în fereastră (`rulaje_preluate.rulaje`, fără
    închiderea în 121), adunate aici pe aceeași regulă 76/66 — intrarea e partajată (§8), agregarea e a acestei căi."""
    from core import rulaje_preluate as _rp
    inc, sf = fereastra
    # [C119] fiecare componentă pe rulajul NET al clasei ei (venituri: credit − debit; cheltuieli: debit − credit)
    q = ("SELECT COALESCE(SUM(CASE WHEN l.cont_credit LIKE '7%%' AND l.cont_credit NOT LIKE '76%%' THEN l.suma ELSE 0 END),0) "
         "  - COALESCE(SUM(CASE WHEN l.cont_debit LIKE '7%%' AND l.cont_debit NOT LIKE '76%%' THEN l.suma ELSE 0 END),0), "
         "COALESCE(SUM(CASE WHEN l.cont_debit LIKE '6%%' AND l.cont_debit NOT LIKE '66%%' THEN l.suma ELSE 0 END),0) "
         "  - COALESCE(SUM(CASE WHEN l.cont_credit LIKE '6%%' AND l.cont_credit NOT LIKE '66%%' THEN l.suma ELSE 0 END),0), "
         "COALESCE(SUM(CASE WHEN l.cont_credit LIKE '76%%' THEN l.suma ELSE 0 END),0) "
         "  - COALESCE(SUM(CASE WHEN l.cont_debit LIKE '76%%' THEN l.suma ELSE 0 END),0), "
         "COALESCE(SUM(CASE WHEN l.cont_debit LIKE '66%%' THEN l.suma ELSE 0 END),0) "
         "  - COALESCE(SUM(CASE WHEN l.cont_credit LIKE '66%%' THEN l.suma ELSE 0 END),0) "
         "FROM inregistrari_linii l JOIN inregistrari i ON i.id = l.inregistrare_id "
         "WHERE i.status='validata' AND i.data >= %s AND i.data < %s "
         "AND l.cont_debit NOT LIKE '121%%' AND l.cont_credit NOT LIKE '121%%'")
    with conn.cursor() as cur:
        r = _repo.sql(cur, q, inc, sf)
        prel = _rp.rulaje(cur, None, inc, sf, fara_inchidere_121=True)
    r = list(r.values()) if isinstance(r, dict) else list(r)
    for cont, (d, c) in prel.items():
        k = str(cont)
        i, v = ((2, c - d) if k.startswith("76") else (0, c - d) if k.startswith("7") else (3, d - c) if k.startswith("66") else (1, d - c)
                if k.startswith("6") else (None, None))   # [C119] net (balanța preluată fără închidere are oricum numai latura funcțiunii)
        if i is not None:
            r[i] = (r[i] or 0) + v
    ve, ce, vf, cf = (_q(x or 0) for x in r)
    return Decimal((ve - ce) + (vf - cf))


def _cota_procent(regim, nume_cota, an, luna, manual):
    """Cota ca PROCENT (1/16), la fel ca in generator: `manual['cota']` daca dat (contabilul o
    poate suprascrie), altfel din REGISTRU (cota()[0]*100). NU literal inline (interdictie
    verificator default_fiscal_tacit). manual e INTRARE PARTAJATA - vezi LIMITA 1."""
    m = _cheie_manual(manual, "cota", "venituri_evidenta_veche")
    if m.get("cota") is not None:
        return Decimal(str(m["cota"]))
    from datetime import date as _date
    return _cota(nume_cota, _date(an, luna, 1))[0] * Decimal(100)


def reconciliaza(conn, perioada, res, manual=None, venituri_vechi=None, de_la=None):
    """Recalculeaza independent obligatia si o confrunta cu res. NU ridica - intoarce raportul.
    {"acoperit": bool, "neacoperit": afirmatie|None, "divergente": [...]}

    [17.5-Z21, AC948] `venituri_vechi` = veniturile lunilor dinaintea preluării, scrise de contabil (intrare partajată, ca `manual`).
    [P8, 21.08.2026] `motiv` (sir) -> `neacoperit` (afirmatie `necunoastere`, cu domeniul ei)."""
    if conn is None:
        return {"acoperit": False, "divergente": [], "neacoperit": _af.necunoastere_pe_luna(
            "d100", "fără conexiune DB (recompute independent indisponibil)", res.an, res.luna)}
    regim = (res.prof.get("regim_fiscal") or "").lower()
    if regim not in _REGIM_OBLIG:
        return {"acoperit": False, "divergente": [], "neacoperit": _af.necunoastere_pe_luna(
            "d100", "regim '%s' în afara micro(121)/profit(103) - generatorul nu emite obligație "
                    "D100 pentru el (limita 3)." % regim, res.an, res.luna)}

    cod_oblig, nume_cota = _REGIM_OBLIG[regim]
    # micro 121 pe venituri, ACEEASI baza ca generatorul -> reconcilierea nu da fals-pozitiv; profitul 103 are ramura lui, mai jos.
    if regim == "profit":
        # [deficiențele 376–378, 18.10.2026] impozitul pe profit se calculează pe REZULTATUL FISCAL cumulat, cu aritmetica D101
        # (`calcul_d101`, păzită de testele D101) și ajustările scrise de contabil; aici se confruntă ce poate greși agregarea
        # generatorului: rezultatul contabil cumulat 01.01–sfârșitul trimestrului (rd.7 = toate creditările 7x − toate debitările 6x,
        # definiția D101), din SQL propriu. Ajustările și ce s-a declarat sunt intrări partajate (limita 1 și 5).
        import datetime as _dt
        _inc, _sf = perioada.interval()
        rez2 = int(_rezultat_contabil_independent(conn, (_dt.date(res.an, 1, 1), _sf)))
        gen = int((res.profit.get("P") or {}).get("P7", 0)) if getattr(res, "profit", None) else 0
        divergente = []
        if gen != rez2:
            divergente.append({"cod_oblig": cod_oblig, "eticheta": "rezultatul contabil cumulat de la 01.01 (baza impozitului pe profit)",
                               "generator": gen, "cale2": rez2, "diferenta": gen - rez2})
        return {"acoperit": True, "neacoperit": None, "divergente": divergente}
    fereastra = (de_la, perioada.interval()[1]) if de_la else None
    suma_note = _venituri_independent(conn, perioada, fereastra) if fereastra else _venituri_independent(conn, perioada)
    baza = suma_note + Decimal(str(venituri_vechi or 0))
    procent = _cota_procent(regim, nume_cota, res.an, res.luna, manual)
    suma_cale2 = _q(baza * procent / Decimal(100))

    # suma_dat a generatorului pentru ACEST cod_oblig (0 daca obligatia lipseste din res -
    # atunci un venit nenul la sursa = obligatie SCAPATA = divergenta, nu tacere).
    gen = 0
    for o in res.obligatii or []:
        if str(o.cod_oblig) == cod_oblig:
            gen += int(o.suma_dat)

    divergente = []
    if gen != suma_cale2:
        divergente.append({
            "cod_oblig": cod_oblig,
            "eticheta": "impozitul %s (codul %s), baza %s × cota %s%%" % (
                regim, cod_oblig, _bani(_q(baza), "lei"), ("%s" % Decimal(procent).normalize()).replace(".", ",")),
            "generator": gen, "cale2": suma_cale2, "diferenta": gen - suma_cale2})
    return {"acoperit": True, "neacoperit": None, "divergente": divergente}


def verifica_reconciliere(conn, perioada, res, manual=None, venituri_vechi=None, de_la=None):
    """POARTA (hard-block): ridica ReconciliereD100 daca obligatia generatorului nu se leaga de
    recalculul independent din sursa (70x). Numeste AMBELE valori. NU repara tacit nici una din
    cai (tipar DECIZII 05.08). Intoarce raportul cand e curat/neacoperit."""
    rap = reconciliaza(conn, perioada, res, manual, venituri_vechi, de_la)
    if rap["divergente"]:
        linii = "; ".join(
            _dif(d["eticheta"], d["generator"], d["cale2"], d["diferenta"])
            for d in rap["divergente"])
        raise ReconciliereD100(
            "D100: impozitul din declarație nu se potrivește cu recalculul făcut separat din veniturile "
            "din conturile 70x (note validate). Diferențe: %s. Declarația nu se generează: aplicația nu alege singură care dintre cele două calcule e corect. Verifică datele perioadei; dacă sunt corecte, anunță echipa iConta." % linii)
    return rap
