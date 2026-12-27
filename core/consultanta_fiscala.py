# -*- coding: utf-8 -*-
"""core/consultanta_fiscala.py — funcția 502 (lotul 17.5-F5): „Consultanță fiscală” pe firmă, cinci măsuri M1–M5, în ordinea fixă.

Comanda 17.5-F5 pct.8–15. Fiecare măsură are: numele, starea exactă („Se aplică”, „Nu se aplică” cu motivul demonstrat, „Lipsesc date” cu
lista precisă și locul completării, „Lipsesc date — temei neverificat” când valoarea legală nu e în registrul datat), suma în lei cu sensul
ei economic și perioada, pașii de calcul, ipotezele, condițiile și temeiul (act, articol, alineat, citat scurt verificat, data de aplicare).
Nimic nu se scrie: nici note, nici salarii, plăți, declarații, cereri D177, regim ori profil (calculul își anulează operațiile până la propriul punct de revenire).
Cotele și plafoanele vin numai din registrul datat (`core.common.cota`); calculele monetare din motoarele existente
(`salarizare.calcul_salariu`, `sponsorizari.credit_sponsorizare`, `d101.genereaza`), cu Decimal și ROUND_HALF_UP.

„Aplicația semnalează și calculează; decizia și consilierea clientului aparțin contabilului.”

Limitele v1 (în afara ferestrei): PFA, nerezidenți, IMCA, holding, căutarea generală a cheltuielilor deductibile omise.
"""
import datetime as _dt
from decimal import Decimal, ROUND_HALF_UP

from core import common as _c
from core.pdf_util import bani, data_ro

FRAZA = "Aplicația semnalează și calculează; decizia și consilierea clientului aparțin contabilului."
MASURI = (("M1", "Salariu sau dividende"), ("M2", "Beneficii pentru salariați"), ("M3", "Sponsorizări"), ("M4", "Plafonul micro"),
          ("M5", "Profit reinvestit"))
SE_APLICA, NU_SE_APLICA, LIPSESC, LIPSESC_TEMEI = "Se aplică", "Nu se aplică", "Lipsesc date", "Lipsesc date — temei neverificat"
STARI = (SE_APLICA, NU_SE_APLICA, LIPSESC, LIPSESC_TEMEI)
#: sensurile sumelor; numai „economie de impozit a firmei” se adună în rezumatul cabinetului (pct.8: nu se adună economii incompatibile)
SENS_ECONOMIE_FIRMA = "economie de impozit pentru firmă"
SENS_NET_ASOCIAT = "net în plus pentru asociat"
SENS_NET_SALARIATI = "net în plus pentru salariați, la același cost"
SENS_MARJA = "marjă până la plafon"
#: [17.5-F6, corecția 1 pct.5] M5 nu e «Se aplică»: suma e numai o estimare, cu condiția scrisă (nu intră în economia cabinetului)
SENS_ESTIMARE_M5 = "estimare a economiei de impozit, numai dacă activele sunt noi, din lista specială și puse în funcțiune"
B = Decimal("0.01")


def _q(x):
    return Decimal(str(x)).quantize(B, rounding=ROUND_HALF_UP)


def _lei(x):
    return bani(x) + " lei"


class _Temei(Exception):
    """Valoarea legală nu are temei în registru la data cerută."""


def _cota(nume, la):
    try:
        v, t = _c.cota(nume, la)
    except (ValueError, KeyError) as e:
        raise _Temei("%s la %s: %s" % (_c.ETICHETE_COTE.get(nume, nume) if hasattr(_c, "ETICHETE_COTE") else nume, data_ro(la), e))
    return Decimal(str(v)), t


def _masura(cod, stare, motiv=None, suma=None, sens=None, perioada="", valori=None, pasi=(), ipoteze=(), conditii=(), temei=(),
            lipsuri=(), ce_poti=""):
    nume = dict(MASURI)[cod]
    assert stare in STARI
    return {"cod": cod, "nume": nume, "stare": stare, "motiv": motiv, "suma": None if suma is None else str(_q(suma)), "sens": sens,
            "perioada": perioada, "valori": valori or {}, "pasi": list(pasi), "ipoteze": list(ipoteze), "conditii": list(conditii),
            "temei": [dict(zip(("act", "articol", "citat", "aplicare"), t)) for t in temei], "lipsuri": [dict(zip(("ce", "unde"), x)) for x in lipsuri],
            "ce_poti_face": ce_poti}


# ───────────────────────── citirile ─────────────────────────
def _unu(cur):
    r = cur.fetchone()
    if r is None:
        return None
    return list(r.values())[0] if isinstance(r, dict) else r[0]


def profil(cur, schema):
    cur.execute('SELECT nume, cui, regim_fiscal, tip_firma, forma_juridica, capital_subscris FROM "%s".firma_profil WHERE id = 1' % schema)
    r = cur.fetchone()
    return dict(r) if r else {}


def _evidenta_intreaga(cur, schema, an):
    """Evidența anului e întreagă în aplicație (soldurile preluate sunt la cel mult 31.12 al anului precedent)."""
    from core import bilant_api as _ba
    ref = _ba.data_soldurilor(cur, schema)
    return ref is None or ref < _dt.date(an, 1, 1), ref


def _rulaj(cur, schema, prefix, parte, an, pana_la):
    col_plus, col_minus = ("cont_credit", "cont_debit") if parte == "credit" else ("cont_debit", "cont_credit")
    cur.execute('SELECT COALESCE(sum(CASE WHEN l.%s LIKE %%s THEN l.suma ELSE 0 END), 0) - COALESCE(sum(CASE WHEN l.%s LIKE %%s THEN l.suma '
                'ELSE 0 END), 0) FROM "%s".inregistrari_linii l JOIN "%s".inregistrari i ON i.id = l.inregistrare_id WHERE i.status = '
                '\'validata\' AND i.data BETWEEN %%s AND %%s' % (col_plus, col_minus, schema, schema),
                (prefix + "%", prefix + "%", _dt.date(an, 1, 1), pana_la))
    return Decimal(str(_unu(cur) or 0))


def _asociati(cur, schema):
    cur.execute('SELECT nume, cnp, cota FROM "%s".asociati ORDER BY id' % schema)
    return [dict(r) for r in cur.fetchall()]


def _salariati_activi(cur, schema, la):
    cur.execute('SELECT s.id, s.nume, s.prenume, s.part_time, s.functie_baza, (SELECT h.salariu_brut FROM "%s".salariu_istoric h WHERE '
                'h.salariat_id = s.id AND h.valabil_din <= %%s ORDER BY h.valabil_din DESC LIMIT 1) AS brut FROM "%s".salariati s WHERE '
                's.data_angajare <= %%s AND (s.data_incetare IS NULL OR s.data_incetare >= %%s) ORDER BY s.id' % (schema, schema), (la, la, la))
    return [dict(r) for r in cur.fetchall()]


def _curs_eur(cur, zi):
    cur.execute("SELECT curs FROM public.curs_bnr_zilnic WHERE moneda = 'EUR' AND data = %s", (zi,))
    v = _unu(cur)
    return Decimal(str(v)) if v is not None else None


def _regim(p):
    r = (p.get("regim_fiscal") or "").strip().lower()
    return "micro" if r.startswith("micro") else "profit" if r.startswith("profit") else r


# ───────────────────────── M1 · salariu sau dividende ─────────────────────────
def _cass_dividende(venit, sm):
    """CASS pe veniturile din dividende (CF art. 170): baza = plafonul atins (6 / 12 / 24 de salarii minime), cota din registru."""
    for k in (24, 12, 6):
        if venit >= sm * k:
            return sm * k, k
    return Decimal("0"), 0


def m1(cur, schema, p, la):
    regim = _regim(p)
    tip = (p.get("tip_firma") or "").strip().lower()
    if not tip:
        return _masura("M1", LIPSESC, "Tipul firmei nu e completat: simularea privește asociații unui SRL.",
                       lipsuri=[("tipul firmei", "Date firmă → Profil")])
    if tip != "srl":
        return _masura("M1", NU_SE_APLICA, "Simularea privește asociații unui SRL; firma e «%s» (PFA și celelalte forme sunt în afara "
                       "acestei versiuni)." % tip)
    if regim not in ("micro", "profit"):
        return _masura("M1", NU_SE_APLICA, "Regimul fiscal al firmei («%s») nu e micro sau impozit pe profit." % (regim or "necompletat"))
    toti = [a for a in _asociati(cur, schema) if Decimal(str(a.get("cota") or 0)) > 0]
    if len(toti) > 1:
        # [17.5-F6, corecția 1 pct.4, decizia lui Costin 28.11.2026] simularea e pe un singur asociat: cu mai mulți asociați nu se arată o
        # sumă (împărțirea pe fiecare, pragurile CASS / D212 ale fiecăruia și salariul minim pe lună nu sunt calculate) — limita F6b
        return _masura("M1", LIPSESC, "Firma are %d asociați: aplicația face simularea salariu / dividende numai pentru un asociat unic. Cu mai "
                       "mulți asociați nu calculează partea fiecăruia, pragurile CASS și declarația unică (D212) ale fiecăruia și salariul "
                       "minim pe fiecare lună, deci nu arată o sumă. Fă simularea pentru fiecare asociat în afara aplicației." % len(toti),
                       lipsuri=[("simularea pentru fiecare asociat (pragurile CASS și D212, salariul minim pe fiecare lună)", "verificare manuală")])
    asoc = [a for a in toti if a.get("cnp")]
    if not asoc:
        return _masura("M1", LIPSESC, "Firma nu are asociați persoane fizice înregistrați: simularea salariu / dividende se face pe asociat. "
                       "Adaugă asociații și cotele lor în Date firmă → Asociați.", lipsuri=[("asociații persoane fizice, cu CNP și cotă",
                                                                                            "Date firmă → Asociați")])
    from core import salarizare as _s, hotarare_dividende as _hd, decontari_asociati as _da
    # [17.5-F6] regula de disponibilitate a funcției 501, una singură (`hotarare_dividende.profit_disponibil`): 117 / 1171 la zi minus
    # dividendele deja propuse în note nevalidate, inclusiv reclasificarea 117 = 1171
    disponibil = _hd.profit_disponibil(cur, schema, la)
    if disponibil is None or disponibil <= 0:
        return _masura("M1", LIPSESC, "Profitul disponibil pentru distribuire la %s nu e pozitiv în evidență (conturile 117 / 1171): "
                       "simularea pornește de la bugetul disponibil al firmei." % data_ro(la),
                       lipsuri=[("profitul nerepartizat (117 / 1171) la zi", "Registru jurnal (nota de închidere a anului) sau Import date → Solduri inițiale")])
    try:
        cota_div, t_div = _cota("impozit_dividend", la)
        sm, t_sm = _cota("salariu_minim", _dt.date(la.year, 1, 1))
        cass, _ = _cota("cass", la)
        cam, _ = _cota("cam", la)
    except _Temei as e:
        return _masura("M1", LIPSESC_TEMEI, "Valoare legală fără temei în registru: %s." % e)
    a = asoc[0]
    procent_asociat = Decimal(str(a["cota"]))
    buget = _q(disponibil * procent_asociat / 100)   # partea asociatului din distribuirea către toți asociații, conform propunerii 501 (proporțional)
    # varianta dividende
    imp_div = _q(buget * cota_div)
    net_div = buget - imp_div
    baza_cass, k = _cass_dividende(net_div, sm)
    cass_div = _q(baza_cass * cass)
    net_final_div = net_div - cass_div
    # varianta salariu: costul firmei = bugetul; brutul anual = buget / (1 + CAM), pe 12 luni
    brut_luna = _q(buget / (1 + cam) / 12)
    r = _s.calcul_salariu(brut_luna, la_data=la, cm_impozabil=None)
    net_sal = _q(Decimal(str(r["net"])) * 12)
    cost_sal = _q(Decimal(str(r["cost_angajator"])) * 12)
    # varianta mixtă: salariul minim + restul ca dividende
    r_min = _s.calcul_salariu(sm, la_data=la, cm_impozabil=None)
    cost_min = _q(Decimal(str(r_min["cost_angajator"])) * 12)
    variante = [("dividende", net_final_div, buget, imp_div + cass_div), ("salariu", net_sal, cost_sal, cost_sal - net_sal)]
    if buget >= cost_min:
        rest = buget - cost_min
        imp_r = _q(rest * cota_div)
        b2, _k2 = _cass_dividende(rest - imp_r, sm)
        net_mixt = _q(Decimal(str(r_min["net"])) * 12) + rest - imp_r - _q(b2 * cass)
        variante.append(("salariu minim + dividende", net_mixt, buget, buget - net_mixt))
    best = max(variante, key=lambda v: v[1])
    dif = best[1] - net_final_div
    # [17.5-F6, corecția 1 pct.6, C246] cota prin funcția de format a cotelor (`decontari_asociati.procent_text`): „60%”, nu „6E+1%”
    pasi = ["Bugetul asociatului %s: %s × %s = %s (profitul nerepartizat la %s, sursa: contul 117 / 1171)." % (
        a["nume"], _lei(disponibil), _da.procent_text(a["cota"]), _lei(buget), data_ro(la))]
    pasi += ["Varianta %s: net %s, taxe %s, cost firmă %s." % (n, _lei(net), _lei(tx), _lei(cost)) for n, net, cost, tx in variante]
    if buget < cost_min:
        pasi.append("Varianta salariu minim + dividende nu e fezabilă: costul anual al salariului minim (%s) depășește bugetul." % _lei(cost_min))
    return _masura("M1", SE_APLICA, suma=dif, sens=SENS_NET_ASOCIAT, perioada="anul %d" % la.year,
                   valori={"buget": str(buget), "varianta_maxima": best[0], "net_dividende": str(net_final_div)},
                   pasi=pasi,
                   ipoteze=["Asociatul nu are alte venituri extrasalariale (pentru pragurile CASS 6 / 12 / 24 de salarii minime, CF art. 170).",
                            "Bugetul vine din profitul deja impozitat (117 / 1171): impozitul pe profit nu se mai socotește a doua oară.",
                            "Salariul se simulează pe 12 luni, normă întreagă, funcție de bază, fără deduceri personale."],
                   conditii=["Asociatul poate deveni salariat (contract individual de muncă real, cu atribuții); un drept salarial deja "
                             "datorat nu se înlocuiește cu dividende.", "Distribuirea respectă profitul legal disponibil și cota asociatului (funcția 501)."],
                   temei=[("Codul fiscal", "art. 43, art. 97 alin. (7)", "cota impozitului pe dividende %s" % _c.cota("impozit_dividend", la)[1], "de la 01.01.2026"),
                          ("Codul fiscal", "art. 170", "CASS pe veniturile din dividende, plafoanele de 6, 12 și 24 de salarii minime", "anul %d" % la.year),
                          ("Codul fiscal", "art. 78, 138, 156, 220³", "impozitul pe salarii, CAS, CASS, CAM", "anul %d" % la.year)],
                   ce_poti="Discută cu asociatul varianta cu netul cel mai mare; decizia e a contabilului și a clientului.")


# ───────────────────────── M2 · beneficii pentru salariați ─────────────────────────
def m2(cur, schema, p, la):
    from core import salarizare as _s, scadente as _sc   # simulările nu au concediu medical în lună: cm_impozabil=None, explicit
    sal = _salariati_activi(cur, schema, la)
    if not sal:
        return _masura("M2", NU_SE_APLICA, "Firma nu are salariați activi la %s: beneficiile se acordă salariaților." % data_ro(la))
    try:
        plafon_t, t_tichet = _cota("tichet_masa_plafon", la)
        plafon_cadou, t_cadou = _cota("plafon_cadou_ocazie", la)
        cam, _ = _cota("cam", la)
    except _Temei as e:
        return _masura("M2", LIPSESC_TEMEI, "Valoare legală fără temei în registru: %s." % e)
    zile = _sc.zile_lucratoare_luna(la.year, la.month)
    fara_brut = [s for s in sal if s.get("brut") is None]
    if fara_brut:
        return _masura("M2", LIPSESC, "Salariul brut nu e completat la %s: efectul se calculează pe statul de plată al fiecărui salariat."
                       % ", ".join(("%s %s" % (s["nume"], s["prenume"] or "")).strip() for s in fara_brut),
                       lipsuri=[("salariul brut", "Salarizare → Salariați")])
    total, pasi = Decimal("0"), []
    for s in sal:
        brut = Decimal(str(s["brut"]))
        a = _s.calcul_salariu(brut, la_data=la, cm_impozabil=None, tichet_valoare=plafon_t, tichet_zile=zile)
        cost_a = Decimal(str(a["cost_angajator"]))
        b = _s.calcul_salariu(brut, la_data=la, cm_impozabil=None)
        # majorarea de brut la același cost pentru firmă: brutul crește cu valoarea tichetelor împărțită la (1 + CAM)
        brut_maj = _q(brut + (cost_a - Decimal(str(b["cost_angajator"]))) / (1 + cam))
        m = _s.calcul_salariu(brut_maj, la_data=la, cm_impozabil=None)
        net_a = Decimal(str(a["net"])) + Decimal(str(a["tichete_nominal"]))
        dif = net_a - Decimal(str(m["net"]))
        total += dif
        pasi.append("%s %s, %s: tichete %d × %s = %s; net în numerar %s + tichete %s, față de majorarea brutului la %s cu net %s; "
                    "diferență %s pe lună." % (s["nume"], s["prenume"] or "", data_ro(la), zile, _lei(plafon_t), _lei(a["tichete_nominal"]),
                                               _lei(a["net"]), _lei(a["tichete_nominal"]), _lei(brut_maj), _lei(m["net"]), _lei(dif)))
    pasi.append("Cadouri: %s pe persoană și ocazie (Paște, Crăciun și sărbători similare, 1 iunie pentru copiii minori, 8 martie pentru "
                "angajate) sunt neimpozabile și fără contribuții; depășirea se impune ca salariu." % _lei(plafon_cadou))
    return _masura("M2", SE_APLICA, suma=total * 12, sens=SENS_NET_SALARIATI, perioada="estimare anuală pe luna %02d/%d" % (la.month, la.year),
                   valori={"zile_lucratoare_luna": zile, "plafon_tichet": str(plafon_t), "plafon_cadou": str(plafon_cadou)},
                   pasi=pasi,
                   ipoteze=["Tichetele se acordă pentru toate zilele lucrătoare ale lunii (zilele efectiv lucrate pot fi mai puține).",
                            "Estimarea anuală = diferența lunii × 12.", "Estimarea de bază privește tichetele de masă. Pentru voucherele de vacanță, completează dosarul M2 al salariatului."],
                   conditii=["Tichetele și voucherele se acordă potrivit legii speciale și contractului / regulamentului intern.",
                             "Cadourile se acordă numai la ocaziile din Codul fiscal art. 76 alin. (4) lit. a)."],
                   temei=[("Codul fiscal", "art. 76 alin. (4) lit. a)", "cadourile ... nu depășește %s" % _lei(plafon_cadou), "regimul anului %d" % la.year),
                          ("Legea 165/2018, Legea 201/2025", "art. I", "tichet de masă cel mult %s (%s)" % (_lei(plafon_t), t_tichet), "de la 01.11.2025"),
                          ("Codul fiscal", "art. 76, 142, 157, 220⁴–220⁵", "tichetele: impozit și CASS, în afara bazelor CAS și CAM", "anul %d" % la.year)],
                   ce_poti="Compară cu clientul tichetele / cadourile cu o majorare de salariu la același cost.")


# ───────────────────────── M3 · sponsorizări ─────────────────────────
def _d101_an(conn, schema, an):
    """Rezultatul D101 al anului prin `d101.genereaza` (aceeași cale ca declarația): (impozit, cifra_afaceri) sau mesajul refuzului."""
    from core import d101 as _d1
    from core.common import Perioada
    try:
        _xml, res = _d1.genereaza(conn, schema, Perioada(an))
    except Exception as e:   # noqa: BLE001 — orice refuz al generatorului e o lipsă de date, spusă cu textul lui
        return None, str(e)
    return res, None


def m3(conn, cur, schema, p, la):
    regim = _regim(p)
    if regim == "micro":
        return _masura("M3", NU_SE_APLICA, "Microîntreprinderea nu mai poate scădea sponsorizarea din impozit începând cu 2024: art. 56 "
                       "alin. (1¹) din Codul fiscal a fost abrogat prin OUG 115/2023; ultimul an cu această facilitate este 2023. "
                       "Sponsorizarea rămâne doar cheltuială.",
                       temei=[("OUG 115/2023", "art. III (CF art. 56 alin. (1¹) abrogat)", "facilitatea micro pentru sponsorizare, eliminată", "de la 01.01.2024")])
    if regim != "profit":
        return _masura("M3", NU_SE_APLICA, "Regimul fiscal al firmei («%s») nu e impozit pe profit." % (regim or "necompletat"))
    from core import sponsorizari as _sp
    res, err = _d101_an(conn, schema, la.year)
    if res is None:
        return _masura("M3", LIPSESC, "Impozitul pe profit al anului %d nu se poate calcula din D101: %s" % (la.year, err),
                       lipsuri=[("rezultatul fiscal al anului (D101)", "Declarații → D101")])
    impozit = Decimal(str(res.P.get("P41", 0) or 0))
    intreg, _ = _evidenta_intreaga(cur, schema, la.year)
    if not intreg:
        return _masura("M3", LIPSESC, "Evidența anului %d nu e întreagă în aplicație (soldurile preluate sunt din cursul anului): cifra de "
                       "afaceri și impozitul anului nu se cunosc." % la.year, lipsuri=[("rulajele anului dinaintea preluării", "Import date → Balanță")])
    ca = _rulaj(cur, schema, "70", "credit", la.year, la)
    sp = _rulaj(cur, schema, "6582", "debit", la.year, la)
    if impozit <= 0:
        return _masura("M3", NU_SE_APLICA, "Fără impozit pe profit datorat în %d (D101 rd. 41 = 0): creditul de sponsorizare nu are din ce se scădea."
                       % la.year)
    r = _sp.credit_sponsorizare(ca, impozit, sp, la_data=la)
    ramas = Decimal(str(r["plafon"])) - Decimal(str(r["credit"]))
    stare = SE_APLICA if ramas > 0 else NU_SE_APLICA
    return _masura("M3", stare, None if stare == SE_APLICA else "Plafonul anului %d e consumat de sponsorizările deja înregistrate." % la.year,
                   suma=ramas, sens=SENS_ECONOMIE_FIRMA, perioada="anul %d, până la %s" % (la.year, data_ro(la)),
                   valori={"plafon": str(r["plafon"]), "credit": str(r["credit"]), "ramas": str(ramas), "cifra_afaceri": str(ca),
                           "impozit": str(impozit)},
                   pasi=["Plafon = min(0,75%% × %s; 20%% × %s) = %s." % (_lei(ca), _lei(impozit), _lei(r["plafon"])),
                         "Sponsorizări înregistrate (6582): %s; credit utilizat %s." % (_lei(sp), _lei(r["credit"])),
                         "Rămâne de folosit: %s (scade impozitul; ieșirea de bani prin sponsorizare e separată)." % _lei(ramas)],
                   conditii=["Beneficiarul entitate nonprofit / unitate de cult e înscris în Registrul entităților la data contractului.",
                             "Suma nefolosită se poate redirecționa prin D177 până la termenul D101 (OPANAF 3562/2024); redirecționarea nu "
                             "aduce economie suplimentară de numerar firmei."],
                   temei=[("Codul fiscal", "art. 25 alin. (4) lit. i)", "minimul dintre 0,75% din cifra de afaceri și 20% din impozitul pe profit datorat",
                           "forma în vigoare de la 01.01.2024"), ("OPANAF 3562/2024", "D177", "redirecționarea impozitului", "de la 2024")],
                   ce_poti="Propune clientului sponsorizarea până la plafon; nicio cerere nu se transmite din această fereastră.")


# ───────────────────────── M4 · plafonul micro ─────────────────────────
def m4(cur, schema, p, la):
    regim = _regim(p)
    if regim != "micro":
        return _masura("M4", NU_SE_APLICA, "Firma e plătitoare de impozit pe %s: plafonul veniturilor privește microîntreprinderile."
                       % ("profit" if regim == "profit" else "«%s»" % (regim or "necompletat")))
    an = la.year
    try:
        eur, t = _cota("plafon_micro_eur", _dt.date(an, 1, 1))
    except _Temei as e:
        return _masura("M4", LIPSESC_TEMEI, "Plafonul micro al anului %d nu are temei în registru: %s." % (an, e),
                       valori={"an": an})
    zi_curs = _dt.date(an - 1, 12, 31)
    curs = _curs_eur(cur, zi_curs)
    if curs is None:
        return _masura("M4", LIPSESC, "Lipsește cursul BNR EUR din %s (închiderea exercițiului precedent, CF art. 52 alin. (5)): echivalentul "
                       "în lei al plafonului nu se poate calcula." % data_ro(zi_curs), lipsuri=[("cursul BNR EUR din %s" % data_ro(zi_curs),
                                                                                             "Setări → Cursuri BNR (actualizarea cursurilor)")])
    plafon = _q(eur * curs)
    intreg, ref = _evidenta_intreaga(cur, schema, an)
    ca = _rulaj(cur, schema, "70", "credit", an, la)
    valori = {"plafon_eur": str(eur), "curs": str(curs), "plafon_lei": str(plafon), "an": an, "cifra_afaceri": str(ca),
              "marja": str(plafon - ca) if intreg else None}
    pasi = ["Plafonul anului %d: %s euro × %s (cursul BNR din %s) = %s." % (an, bani(eur), str(curs).replace(".", ","), data_ro(zi_curs), _lei(plafon))]
    conditii = ["Veniturile întreprinderilor legate (art. 47 alin. (1¹), art. 52 alin. (5¹)) se adună la plafon; nu sunt în aplicație.",
                "Transferurile de active din aceeași subgrupă și de terenuri (art. 54 alin. (1)) intră în baza plafonului la ieșirea în cursul anului.",
                "Celelalte condiții ale art. 47 (capital deținut, salariat, activități) rămân de verificat de contabil."]
    temei = [("Codul fiscal", "art. 52 alin. (1) și (5)", "venituri mai mari de 100.000 euro … cursul … la închiderea exercițiului financiar precedent",
              "de la 01.01.2026 (OUG 156/2024, OUG 89/2025, OUG 8/2026 art. 6)")]
    if not intreg:
        pasi.append("Veniturile din aplicație (cont 70x) de la preluare (%s) până la %s: %s." % (data_ro(ref), data_ro(la), _lei(ca)))
        return _masura("M4", LIPSESC, "Veniturile de la 01.01.%d până la preluarea în aplicație (%s) nu sunt în evidență, iar veniturile "
                       "întreprinderilor legate nu se pot introduce: marja până la plafon nu se poate calcula." % (an, data_ro(ref)),
                       perioada="plafonul anului %d" % an, valori=valori, pasi=pasi, conditii=conditii, temei=temei,
                       lipsuri=[("rulajele anului dinaintea preluării", "Import date → Balanță"), ("veniturile întreprinderilor legate", "verificare manuală")])
    marja = plafon - ca
    pasi.append("Cifra de afaceri contabilă (70x) de la 01.01.%d până la %s: %s; marja: %s." % (an, data_ro(la), _lei(ca), _lei(marja)))
    if marja < 0:
        tr = (la.month - 1) // 3 + 1
        pasi.append("Plafonul e depășit: impozitul pe profit se datorează din trimestrul în care s-a depășit (art. 52 alin. (1), (6)); "
                    "continuarea în micro nu mai e o opțiune legală.")
        valori["trimestru"] = tr
    return _masura("M4", LIPSESC, "Veniturile întreprinderilor legate nu sunt în aplicație: marja e calculată numai pe veniturile firmei.",
                   suma=marja, sens=SENS_MARJA, perioada="plafonul anului %d" % an, valori=valori, pasi=pasi, conditii=conditii, temei=temei,
                   lipsuri=[("veniturile întreprinderilor legate", "verificare manuală")])


# ───────────────────────── M5 · profit reinvestit ─────────────────────────
#: subgrupa 2.1 și clasa 2.2.9 din Catalogul HG 2139/2004 (CF art. 22 alin. (1)); programele informatice se judecă pe cont (208)
_ELIGIBIL = ("2.1.", "2.2.9")


def m5(conn, cur, schema, p, la):
    regim = _regim(p)
    if regim == "micro":
        return _masura("M5", NU_SE_APLICA, "Scutirea profitului reinvestit (CF art. 22) se aplică plătitorilor de impozit pe profit; firma e "
                       "microîntreprindere.", temei=[("Codul fiscal", "art. 22 alin. (1)", "profitul investit … este scutit de impozit",
                                                      "contribuabilii plătitori de impozit pe profit")])
    if regim != "profit":
        return _masura("M5", NU_SE_APLICA, "Regimul fiscal al firmei («%s») nu e impozit pe profit." % (regim or "necompletat"))
    cur.execute('SELECT denumire, cod_catalog, valoare, data_pif, cont_imobilizare FROM "%s".mijloace_fixe WHERE data_pif BETWEEN %%s AND %%s '
                'ORDER BY data_pif' % schema, (_dt.date(la.year, 1, 1), la))
    mf = [dict(r) for r in cur.fetchall()]
    elig = [m for m in mf if str(m.get("cod_catalog") or "").startswith(_ELIGIBIL) or str(m.get("cont_imobilizare") or "").startswith("208")]
    if not elig:
        return _masura("M5", NU_SE_APLICA, "Niciun activ din subgrupa 2.1, clasa 2.2.9 sau program informatic nu a fost pus în funcțiune în "
                       "%d până la %s (registrul mijloacelor fixe)." % (la.year, data_ro(la)),
                       ipoteze=["Un cod din catalog sau un cont singure nu confirmă eligibilitatea; activele second-hand nu sunt eligibile."])
    res, err = _d101_an(conn, schema, la.year)
    if res is None:
        return _masura("M5", LIPSESC, "Profitul contabil și impozitul anului %d nu se pot calcula din D101: %s" % (la.year, err),
                       lipsuri=[("rezultatul anului (D101)", "Declarații → D101")])
    try:
        cota, _ = _cota("impozit_profit", la)
    except _Temei as e:
        return _masura("M5", LIPSESC_TEMEI, "Valoare legală fără temei în registru: %s." % e)
    from core import decontari_asociati as _da
    investit = sum((Decimal(str(m["valoare"])) for m in elig), Decimal("0"))
    profit = max(Decimal(str(res.P.get("P38a", 0) or res.P.get("P38", 0) or 0)), Decimal("0"))
    scutit = min(investit, profit)
    impozit_ec = _q(scutit * cota)
    # [17.5-F6, corecția 1 pct.5, decizia lui Costin 28.11.2026] aplicația nu știe dacă activele sunt noi (nu second-hand), din lista specială
    # și puse în funcțiune: M5 nu e «Se aplică», ci «Lipsesc date», iar suma apare numai ca estimare, cu condiția scrisă (sensul
    # SENS_ESTIMARE_M5 nu intră în economia compatibilă a cabinetului) — limita F6b
    estimare = impozit_ec > 0
    return _masura("M5", LIPSESC if estimare else NU_SE_APLICA,
                   ("Aplicația nu știe dacă activele sunt noi (nu second-hand), din lista specială a echipamentelor tehnologice și puse în "
                    "funcțiune: suma de mai jos e numai o estimare, valabilă dacă activele îndeplinesc toate aceste condiții.") if estimare
                   else "Fără profit impozabil în %d: scutirea nu economisește impozit." % la.year,
                   suma=impozit_ec, sens=SENS_ESTIMARE_M5 if estimare else SENS_ECONOMIE_FIRMA,
                   perioada="anul %d, până la %s" % (la.year, data_ro(la)),
                   valori={"investit": str(investit), "profit": str(profit), "scutit": str(scutit)},
                   pasi=["Active puse în funcțiune: %s (%s)." % (", ".join(m["denumire"] for m in elig), _lei(investit)),
                         # [17.5-F6, corecția 1 pct.6, C247] cota prin funcția de format a cotelor: „16%”, nu „0.16”
                         "Profit scutit = min(investiția, profitul) = %s; impozit economisit estimat = %s × %s." % (
                             _lei(scutit), _lei(scutit), _da.procent_text(cota * 100))],
                   lipsuri=[("activele sunt noi (nu second-hand), din lista specială a echipamentelor tehnologice și puse în funcțiune",
                             "verificare manuală (documentele de achiziție și procesul-verbal de punere în funcțiune)")] if estimare else [],
                   conditii=["Activele sunt noi, puse în funcțiune și folosite în activitatea economică; se păstrează cel puțin durata legală.",
                             "Profitul scutit se repartizează la rezerve; în 2026 rezervele au restricțiile art. 26 alin. (9¹).",
                             "Amortizarea accelerată e permisă; amortizarea super-accelerată (art. 22 alin. (9)) e o excepție distinctă."],
                   temei=[("Codul fiscal", "art. 22", "profitul investit în echipamente tehnologice … este scutit de impozit", "anul %d" % la.year)],
                   ce_poti="Verifică cu clientul dovezile punerii în funcțiune și rezerva.")


# ───────────────────────── fereastra ─────────────────────────
def masuri(conn, schema, la=None, dosar=None):
    """Cele cinci măsuri, în ordinea M1–M5, pentru firma din `schema`, la data `la` (implicit azi). Numai citiri.
    [17.5-F12] `dosar` = {"M1" | "M2" | "M4" | "M5": câmpurile dosarului documentat}: fiecare măsură primește și simularea ei (`simulare`), iar
    fereastra primește datele formularelor (`dosar_campuri`: asociații fără CNP, salariații, activele candidate)."""
    import psycopg2.extras as _E
    la = la or _dt.date.today()
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        # Conexiunea poate aparține lucrătorului, care continuă cu soldurile aceleiași firme.
        cur.execute("SAVEPOINT masuri_consultanta")
        try:
            cur.execute('SET LOCAL search_path TO "%s", public' % schema)
            pr = profil(cur, schema)
            out = [m1(cur, schema, pr, la), m2(cur, schema, pr, la), m3(conn, cur, schema, pr, la), m4(cur, schema, pr, la), m5(conn, cur, schema, pr, la)]
            campuri = campuri_dosar(cur, schema, la)
            sim = simulari(cur, schema, pr, la, dosar) if dosar else {}
        finally:
            cur.execute("ROLLBACK TO SAVEPOINT masuri_consultanta")
            cur.execute("RELEASE SAVEPOINT masuri_consultanta")
    for m in out:
        if m["cod"] in sim:
            m["simulare"] = sim[m["cod"]]
    return {"firma": {"nume": pr.get("nume"), "cui": pr.get("cui"), "regim": _regim(pr)}, "data": la.isoformat(), "an": la.year,
            "masuri": out, "fraza": FRAZA, "dosar_campuri": campuri}


def economie_compatibila(rez):
    """Suma economiilor compatibile (numai sumele de bază cu sensul „economie de impozit pentru firmă” din măsurile „Se aplică”) — rezumatul cabinetului."""
    return sum((Decimal(m["suma"]) for m in rez["masuri"] if m["stare"] == SE_APLICA and m["sens"] == SENS_ECONOMIE_FIRMA and m["suma"]),
               Decimal("0"))


def rezumat_cabinet(conn, schema, la=None):
    """[17.5-F6, Cabinet 3 b)] Rezumatul pe firmă al funcției 502 pentru secțiunea «Consultanță» a cabinetului: firma intră în lista
    «Consultanță fiscală» când are cel puțin o măsură în starea «Se aplică». Economia arătată adună numai economiile compatibile
    (`economie_compatibila`: suma de bază a măsurilor aplicabile cu sensul de economie de impozit a firmei); măsurile «Lipsesc date» se arată cu starea lor. Firmele în partidă
    simplă (PFA) sunt în afara v1, ca în meniul firmei (cardul are regimul «dubla»). Numai citiri."""
    from core import migrare_api as _ma
    r = masuri(conn, schema, la)
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        pr = profil(cur, schema)
    if _ma.regim_contabil(pr.get("tip_firma")) != "dubla":
        return {"eligibil": False, "motiv": "partidă simplă (PFA): măsurile se calculează numai la partida dublă", "data": r["data"], "se_aplica": [], "lipsesc": [],
                "economie": "0.00"}
    se = [{"cod": m["cod"], "nume": m["nume"], "suma": m["suma"], "sens": m["sens"]} for m in r["masuri"] if m["stare"] == SE_APLICA]
    lips = [{"cod": m["cod"], "nume": m["nume"], "stare": m["stare"]} for m in r["masuri"] if m["stare"] in (LIPSESC, LIPSESC_TEMEI)]
    return {"eligibil": bool(se), "motiv": None if se else "nicio măsură în starea «Se aplică»", "data": r["data"], "se_aplica": se,
            "lipsesc": lips, "economie": str(_q(economie_compatibila(r)))}


# ───────────────────────── 17.5-F12: calculele contractelor 502.1–502.4 (funcții pure: datele vin ca argumente) ─────────────────────────
# Interfața e cea din anexa arhitectului (interfata_calcule_17_5_F12.txt). Ecranul, API-ul și cabinetul cheamă aceste funcții; ele nu citesc
# baza și nu scriu nimic. Sumele: Decimal, la ban, ROUND_HALF_UP; o valoare necunoscută (None) dă «lipsesc_date», nu zero.
from functools import lru_cache as _lru


def _dz(x):
    return Decimal(str(x))


@_lru(maxsize=None)
def _stat_luna(an, luna, brut, masa=Decimal(0), zile=0, vacanta=Decimal(0)):
    """Statul simulat al unei luni prin motorul salarial (normă întreagă, funcție de bază, fără deduceri pentru persoane, fără concediu
    medical): (net în numerar, cost angajator), cu rotunjirile motorului."""
    from core import salarizare as _s
    r = _s.calcul_salariu(Decimal(brut), la_data=_dt.date(an, luna, 1), tichet_valoare=masa, tichet_zile=zile, tichet_vacanta=vacanta,
                          cm_impozabil=None)
    return _q(r["net"]), _q(r["cost_angajator"])


def _stat_an(an, plan):
    """Netul și costul anual al unui plan salarial lunar (12 bruturi, ianuarie–decembrie)."""
    net = cost = Decimal(0)
    for luna, b in enumerate(plan, 1):
        n, c = _stat_luna(an, luna, _q(b))
        net, cost = net + n, cost + c
    return net, cost


def _minime(an):
    """Salariul minim brut al fiecărei luni a anului (registrul datat, cheia `salariu_minim`)."""
    return tuple(_dz(_c.cota("salariu_minim", _dt.date(an, l, 1))[0]) for l in range(1, 13))


def cass_anual_dividende(venit, s, an):
    """CF art. 170 alin. (2)–(3): CASS anuală pe veniturile din art. 155 lit. c)–h) = 10% din baza plafonului atins (6 / 12 / 24 de salarii
    minime), 0 sub 6 salarii minime; pragul atins se socotește inclusiv. `s` = salariul minim la 1 ianuarie al anului `an` (art. 135¹ alin. (3)),
    cota CASS = cea a anului `an`."""
    cota = _dz(_c.cota("cass", _dt.date(an, 1, 1))[0])
    for n in (24, 12, 6):
        if _dz(venit) >= n * _dz(s):
            return _q(n * _dz(s) * cota)
    return Decimal("0.00")


def _imparte_buget(total, procente):
    """Bugetul împărțit pe drepturi, la ban, cu regula nativă a dividendelor (`decontari_asociati.imparte_dividend`); ordinea primită."""
    from core import decontari_asociati as _da
    if _dz(total) == 0:
        return [Decimal("0.00") for _ in procente]
    chei = [str(i) for i in range(len(procente))]
    rand = _da.imparte_dividend(_dz(total), [(k, k, p) for k, p in zip(chei, procente)], Decimal(0))
    pe = {r["cnp"]: r["brut"] for r in rand}
    return [pe[k] for k in chei]


def _x_eligibil(a, an):
    """Cumulul extern X al persoanei pentru CASS (art. 170 alin. (4) lit. d)): veniturile eligibile atestate + netul dividendelor externe
    încasate în `an` și distribuite din 01.01.2018; None când un dividend extern relevant nu are anul distribuirii, al încasării sau netul."""
    x = _dz(a["venituri_externe"])
    for d in a.get("dividende_externe") or ():
        if d.get("an_incasare") is None:
            return None
        if d["an_incasare"] != an:
            continue
        if d.get("an_distribuire") is None or d.get("net") is None:
            return None
        if d["an_distribuire"] >= 2018:
            x += _dz(d["net"])
    return x


def m1_comparatie(buget, asociati, an):
    """[17.5-F12, contractul 502.1] M1 pe fiecare asociat: la buget constant (profit deja impozitat), netul anual al fiecărei persoane în trei
    variante — dividende, salariu (CIM nou ianuarie–decembrie, normă întreagă), salariu minim + dividende. Bugetul se împarte pe drepturi la ban.
    Dividende: impozit q(brut × cota PF), apoi diferența CASS H(X + net) − H(X) (art. 170). Salariu: cel mai mare supliment uniform peste minimul
    fiecărei luni care păstrează costul anual în bugetul persoanei, apoi câte un ban de la ultima lună spre prima; None = nefezabil. Mixt: minimele
    lunare ale fiecărei persoane, restul firmei ca dividend pe drepturi. `asociati` = [{"cheie", "procent", "venituri_externe", ["dividende_externe"]}].
    Procente care nu însumează 100 → ValueError; venituri externe necunoscute → {"stare": "lipsesc_date"}."""
    from core import decontari_asociati as _da
    if not asociati:
        raise ValueError("Simularea cere cel puțin un asociat.")
    chei = [str(a.get("cheie") or "") for a in asociati]
    if "" in chei or len(set(chei)) != len(chei):
        raise ValueError("Fiecare asociat are o cheie proprie: cheie lipsă sau repetată.")
    if sum(_dz(a["procent"]) for a in asociati) != 100:
        raise ValueError("Drepturile asociaților însumează %s, nu 100%%." % _da.procent_text(sum(_dz(a["procent"]) for a in asociati)))
    b = _dz(buget)
    if b <= 0:
        raise ValueError("Bugetul simulării trebuie să fie un număr pozitiv.")
    if any(a.get("venituri_externe") is None for a in asociati):
        return {"stare": "lipsesc_date"}
    xs = [_x_eligibil(a, an) for a in asociati]
    if any(x is None for x in xs):
        return {"stare": "lipsesc_date"}
    minime = _minime(an)
    s = minime[0]
    cota_impozit = _dz(_da.cota_dividend(_dt.date(an + 1, 1, 1) - _dt.timedelta(days=1)))   # cota dividendelor distribuite în ultima zi a anului
    net_min, cost_min = _stat_an(an, minime)
    proc = [a["procent"] for a in asociati]
    bug = _imparte_buget(b, proc)
    rest = b - len(asociati) * cost_min
    mix = _imparte_buget(rest, proc) if rest >= 0 else None

    def net_div(brut, x):
        platit = brut - _q(brut * cota_impozit / 100)
        return platit - (cass_anual_dividende(x + platit, s, an) - cass_anual_dividende(x, s, an))

    def salariu(bp):
        if cost_min > bp:
            return None
        lo, hi = 0, int(bp * 100)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _stat_an(an, tuple(m + Decimal(mid) / 100 for m in minime))[1] <= bp:
                lo = mid
            else:
                hi = mid - 1
        plan = [m + Decimal(lo) / 100 for m in minime]
        for i in reversed(range(12)):
            plan[i] += B
            if _stat_an(an, tuple(plan))[1] > bp:
                plan[i] -= B
        return _stat_an(an, tuple(plan))[0]

    pers = []
    for i, (a, bp, x) in enumerate(zip(asociati, bug, xs)):
        pers.append({"cheie": chei[i], "dividende": net_div(bp, x), "salariu": salariu(bp),
                     "mixt": (net_min + net_div(mix[i], x)) if mix is not None else None})
    total = {k: (sum((p[k] for p in pers), Decimal(0)) if all(p[k] is not None for p in pers) else None) for k in ("dividende", "salariu", "mixt")}
    return {"stare": "calculat", "persoane": pers, "total": total}


def plafon_vouchere(an, luna):
    """[17.5-F12, contractul 502.2] Plafonul anual al voucherelor de vacanță la angajatorul privat (OUG 8/2009 art. 1 alin. (3)):
    multiplicatorul datat (`vouchere_vacanta_salarii_minime`) × salariul minim brut în vigoare la data acordării.
    [17.5-F14, pct. 3 c; contractul 502.2 pct. d)] Acoperirea verificată a multiplicatorului e anul fiscal al confirmării temeiului la sursă
    (`verificat_la`; azi 01.01–31.12.2026): plafonul e anual («în decursul unui an fiscal»), iar alt an cere reverificarea formei ordonanței.
    În afara ei → `_Temei` (lipsa temeiului verificat), nu valoarea 6. Acoperirea nu se scrie ca `data_out` pe valoarea curentă: garda
    registrului `core/test_expirare_cote_de_baza.py::test_data_out_curenta_None_istorica_derivata` refuză `data_out` pe o valoare curentă."""
    zi = _dt.date(an, luna, 1)
    mult, t = _cota("vouchere_vacanta_salarii_minime", zi)
    if getattr(t, "verificat_la", None) is None or zi.year > t.verificat_la.year:
        raise _Temei("%s la %s: temeiul %s e verificat pentru anul %s, nu pentru %d" % (
            _c.ETICHETE_COTE.get("vouchere_vacanta_salarii_minime"), data_ro(zi), t,
            t.verificat_la.year if getattr(t, "verificat_la", None) else "—", zi.year))
    return _q(mult * _cota("salariu_minim", zi)[0])


def m2_vouchere(an, luna, brut, acordat_anterior, vacanta, zile_masa, *, drept_aprobat=None, factor_eligibil=1):
    """[17.5-F12, contractul 502.2] Voucherele de vacanță și tichetele de masă ale unui salariat al unui angajator privat, într-o lună.
    Dreptul rămas = max(0, min(plafon datat × factorul documentat, dreptul aprobat) − acordările anterioare); propunerea peste dreptul rămas →
    {"stare": "refuz", "depasire"}. Statul A (masă + vacanță) față de statul B (majorare în bani, fără bilete) la același cost: cel mai mare brut B
    cu costul cel mult costul lui A, la ban. Diferența = net numerar A + nominalul biletelor − net B. Acordări anterioare necunoscute →
    {"stare": "lipsesc_date"}."""
    if acordat_anterior is None:
        return {"stare": "lipsesc_date"}
    vac, brut, fact = _dz(vacanta), _q(brut), _dz(factor_eligibil)
    if vac < 0 or zile_masa < 0 or brut <= 0 or fact < 0 or fact > 1:
        raise ValueError("Propunerea, zilele de masă, brutul și fracția perioadei eligibile trebuie să fie pozitive (fracția cel mult 1).")
    drept = _q(plafon_vouchere(an, luna) * fact)
    if drept_aprobat is not None:
        drept = min(drept, _q(drept_aprobat))
    ramas = max(Decimal(0), drept - _dz(acordat_anterior))
    if vac > ramas:
        return {"stare": "refuz", "depasire": _q(vac - ramas)}
    masa = _dz(_c.cota("tichet_masa_plafon", _dt.date(an, luna, 1))[0])
    nominal = vac + zile_masa * masa
    net_a, cost_a = _stat_luna(an, luna, brut, masa, int(zile_masa), vac)
    lo, hi = int(brut * 100), int((brut + nominal * 2 + 1) * 100)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _stat_luna(an, luna, Decimal(mid) / 100, masa=Decimal(0), zile=0, vacanta=Decimal(0))[1] <= cost_a:   # statul B: fără bilete
            lo = mid
        else:
            hi = mid - 1
    brut_b = Decimal(lo) / 100
    net_b, cost_b = _stat_luna(an, luna, brut_b, masa=Decimal(0), zile=0, vacanta=Decimal(0))
    return {"stare": "calculat", "ramas": _q(ramas - vac), "net_a": net_a, "brut_b": _q(brut_b), "net_b": net_b, "cost_a": cost_a,
            "cost_b": cost_b, "diferenta": _q(net_a + nominal - net_b)}


def m4_marja(curs, ca_proprie, legate, transferuri=(), norma_anuala=0, plafon_eur=100000):
    """[17.5-F12, contractul 502.3] Plafonul micro cu întreprinderile legate (CF art. 47 alin. (1¹), art. 52 alin. (5)–(5²), art. 54 alin. (1)).
    Plafon = plafon_eur × curs (cursul nerotunjit), la ban; total = CA proprie + venitul fiecărei legate + veniturile transferurilor din
    subgrupele (sau «teren») cu cel puțin două transferuri + o pătrime din norma anuală a unei PFA / II / IF legate; marja = plafon − total, cu
    semn. Venit necunoscut (None) al firmei sau al unei legate, ori clasificarea necunoscută a unui transfer care poate schimba totalul →
    {"stare": "lipsesc_date"}; identificator repetat → ValueError.
    Plafonul implicit: plafon_eur = 100.000 de euro (CF art. 52 alin. (1), valoarea registrului `plafon_micro_eur` din 2026); apelantul dă plafonul datat.
    """
    ids = [k for k, _ in legate or ()]
    if len(set(ids)) != len(ids):
        raise ValueError("Aceeași întreprindere legată apare de două ori.")
    if ca_proprie is None or any(v is None for _, v in legate or ()) or curs is None or norma_anuala is None:
        return {"stare": "lipsesc_date"}
    tr = list(transferuri or ())
    if any(v is None for _, v in tr):
        return {"stare": "lipsesc_date"}
    if any(k is None for k, _ in tr) and len(tr) >= 2:
        return {"stare": "lipsesc_date"}
    from collections import Counter
    pe = Counter(k for k, _ in tr if k is not None)
    din_transfer = sum((_dz(v) for k, v in tr if k is not None and pe[k] >= 2), Decimal(0))
    total = _dz(ca_proprie) + sum((_dz(v) for _, v in legate or ()), Decimal(0)) + din_transfer + _dz(norma_anuala) / 4
    plafon = _q(_dz(plafon_eur) * _dz(curs))
    return {"stare": "calculat", "plafon": plafon, "total": _q(total), "marja": _q(plafon - total)}


#: [17.5-F12, contractul 502.4] OMF 4636/2022 art. 1: clasele și subgrupele din lista specială, eligibile numai cu utilizarea dovedită
_CATEG_LISTA_4636 = tuple(("1", "1", str(i)) for i in range(1, 5)) + tuple(("1", "2", str(i)) for i in (1, 2, 3, 4, 5, 7, 8, 9, 10))


def _segmente(cod):
    return tuple(x for x in str(cod or "").strip().split(".") if x)


def activ_eligibil_m5(a):
    """True / False / None (necunoscut) pentru eligibilitatea unui activ la scutirea profitului reinvestit (CF art. 22 alin. (1), OMF 4636/2022):
    subgrupa 2.1 și clasa 2.2.9 pe segmente de catalog (2.10 nu e 2.1), programele și drepturile de utilizare; clasele 1.1.1–1.1.4,
    1.2.1–1.2.5, 1.2.7–1.2.10 și subgrupele 2.2, 2.4 numai cu utilizarea dovedită; niciodată un activ folosit sau nepus în funcțiune."""
    if a.get("nou") is False or a.get("pif") is False:
        return False
    if a.get("nou") is None or a.get("pif") is None:
        return None
    if a.get("software"):
        return True
    p = _segmente(a.get("cod"))
    if not p:
        return None
    if p[:2] == ("2", "1") or p[:3] == ("2", "2", "9"):
        return True
    if p[:2] in (("2", "2"), ("2", "4")) or p[:3] in _CATEG_LISTA_4636:
        u = a.get("utilizare")
        return None if u is None else bool(u)
    return False


def m5_scutire(active, profit_cumulat, profit_folosit, impozit_cumulat, impozit_folosit, la_data):
    """[17.5-F12, contractul 502.4] Scutirea profitului reinvestit (CF art. 22): baza = min(valoarea activelor eligibile, profitul disponibil),
    economia = min(q(baza × cota impozitului pe profit), impozitul disponibil); contribuția fiecărui activ, în ordinea (data PIF, ID), pe
    diferențele totalurilor de prefix. Profit sau impozit necunoscut, ori un activ al cărui statut necunoscut ar schimba rezultatul →
    {"stare": "lipsesc_date"}; tranșă repetată sau metodă superaccelerată propusă → ValueError."""
    ids = [a.get("id") for a in active or ()]
    if len(set(ids)) != len(ids):
        raise ValueError("Aceeași tranșă de activ apare de două ori.")
    if None in (profit_cumulat, profit_folosit, impozit_cumulat, impozit_folosit):
        return {"stare": "lipsesc_date"}
    for a in active or ():
        if a.get("metoda") == "superaccelerata" and a.get("nou") is not False and a.get("pif") is not False:
            raise ValueError("Amortizarea superaccelerată nu e permisă pentru activul «%s» (CF art. 22 alin. (9))." % a.get("id"))
    elig = []
    for a in active or ():
        e = activ_eligibil_m5(a)
        if e is None:
            return {"stare": "lipsesc_date"}
        if e:
            elig.append(a)
    if any("data_pif" in a for a in elig):
        if not all(a.get("data_pif") for a in elig):
            return {"stare": "lipsesc_date"}
        elig = sorted((a for a in elig if a["data_pif"] <= la_data), key=lambda a: (a["data_pif"], str(a["id"])))
    cota = _dz(_c.cota("impozit_profit", la_data)[0])
    profit = max(Decimal(0), _dz(profit_cumulat) - _dz(profit_folosit))
    impozit = max(Decimal(0), _dz(impozit_cumulat) - _dz(impozit_folosit))
    contrib = {a["id"]: Decimal("0.00") for a in active or ()}
    cum_v = cum_e = Decimal(0)
    for a in elig:
        cum_v += _dz(a["valoare"])
        e = min(_q(min(cum_v, profit) * cota), impozit)
        contrib[a["id"]] = _q(e - cum_e)
        cum_e = e
    baza = _q(min(cum_v, profit))
    return {"stare": "calculat", "baza": baza, "economie": _q(min(_q(baza * cota), impozit)), "contributii": contrib}


# ───────────────────────── 17.5-F12: dosarul documentat al fiecărei măsuri (Detalii) ─────────────────────────
# Contractele 502.1–502.4: în «Detalii», contabilul completează dosarul documentat al măsurii (câmpurile `#cs-m<n>-…`); fereastra cere măsurile cu
# dosarul (`GET …/consultanta-fiscala?dosar=<json>`), iar serverul calculează simularea cu funcția pură a contractului (`m1_comparatie`,
# `m2_vouchere`, `m4_marja`, `m5_scutire`) — aceeași funcție pentru ecran și API. Fără dosar măsurile rămân cele de până acum (martorul plasei
# e2e_fundatie_17_5_F6.py). Un câmp gol rămâne necunoscut, nu zero; nimic nu se scrie (simularea nu se păstrează: limita v1, spusă în fereastră).
TEXT_LIPSA_PASTRARE = "Simularea nu se păstrează: economia ei nu intră în rezumatul cabinetului."


def _dec(v):
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    try:
        d = Decimal(str(v).strip().replace(" ", ""))
    except Exception:   # noqa: BLE001 — o valoare care nu e număr e un refuz pe câmp
        raise ValueError("valoare nenumerică: %r" % v)
    if not d.is_finite():
        raise ValueError("valoare nenumerică: %r" % v)
    return d


def _data_dosar(v):
    try:
        return _dt.date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def campuri_dosar(cur, schema, la):
    """Ce are nevoie fereastra ca să deseneze formularele dosarelor: asociații (cheia stabilă, fără CNP), salariații activi, mijloacele fixe
    candidate (inclusiv cele fără dată PIF), cu datele din evidență."""
    from core import asociati_api as _aa, decontari_asociati as _da
    cur.execute('SET LOCAL search_path TO "%s", public' % schema)
    asoc = [{"cheie": _da.cheie_asociat(c), "nume": n, "procent": str(q), "fel": "PJ" if _da.persoana_juridica(c) else "PF"}
            for c, n, q in _aa.structura_la(cur, la)]
    sal = [{"cheie": str(s["id"]), "nume": ("%s %s" % (s["nume"], s.get("prenume") or "")).strip(), "brut": None if s.get("brut") is None else str(s["brut"])}
           for s in _salariati_activi(cur, schema, la)]
    cur.execute('SELECT id, denumire, cod_catalog, valoare, data_pif, cont_imobilizare FROM "%s".mijloace_fixe WHERE data_pif IS NULL OR '
                'data_pif BETWEEN %%s AND %%s ORDER BY data_pif NULLS LAST, id' % schema, (_dt.date(la.year, 1, 1), la))
    mf = [{"cheie": str(r["id"]), "denumire": r["denumire"], "cod": r.get("cod_catalog"), "valoare": str(r["valoare"]),
           "data_pif": str(r["data_pif"]) if r.get("data_pif") else None, "cont": r.get("cont_imobilizare")} for r in cur.fetchall()]
    return {"asociati": asoc, "salariati": sal, "active": mf}


def simulare_m1(d, campuri, la):
    asoc = campuri["asociati"]
    if not asoc:
        return {"stare": NU_SE_APLICA, "text": "Nu se aplică. Firma nu are asociați persoane fizice eligibili pentru comparația salarială."}
    pf = [a for a in asoc if a["fel"] == "PF"]
    if not pf:
        return {"stare": NU_SE_APLICA, "text": "Nu se aplică. Firma nu are asociați persoane fizice eligibili pentru comparația salarială."}
    buget = _dec(d.get("buget"))
    if buget is None or buget <= 0:
        return {"stare": LIPSESC, "text": "Lipsesc date: bugetul simulării (#cs-m1-buget).", "camp": "cs-m1-buget"}
    lips, lista = [], []
    for a in pf:
        x = (d.get("asociati") or {}).get(a["cheie"]) or {}
        ven = _dec(x.get("venituri"))
        if ven is None:
            lips.append("%s — veniturile eligibile CASS din anul %d (#cs-m1-venituri)" % (a["nume"], la.year))
        if x.get("complet") not in ("da",):
            lips.append("%s — dosarul complet (#cs-m1-complet)" % a["nume"])
        lista.append({"cheie": a["cheie"], "procent": _dec(a["procent"]), "venituri_externe": ven})
    if sum(p["procent"] for p in lista) != 100:
        return {"stare": LIPSESC, "text": "Lipsesc date: un beneficiar e persoană juridică — partea lui urmează regimul 501.1; varianta salarială nu i se "
                                          "aplică unei persoane juridice."}
    if lips:
        return {"stare": LIPSESC, "text": "Lipsesc date: %s." % "; ".join(lips)}
    r = m1_comparatie(buget, lista, la.year)
    if r.get("stare") != "calculat":
        return {"stare": LIPSESC, "text": "Lipsesc date: veniturile unei persoane."}
    tot = r["total"]
    cost_min = _stat_an(la.year, _minime(la.year))[1]
    variante = [(n, tot[k]) for n, k in (("salariu", "salariu"), ("salariu minim + dividende", "mixt")) if tot[k] is not None]
    best = max(variante, key=lambda v: v[1]) if variante else None
    dif = (best[1] - tot["dividende"]) if best and best[1] > tot["dividende"] else Decimal("0.00")
    text = ("Se aplică. %s aduce %s lei net în plus față de dividende, pentru asociații din simulare." % (best[0].capitalize(), bani(dif))
            if best and dif > 0 else "Se aplică. Dividendele aduc cel mai mare net: %s lei net în plus față de dividende." % bani(Decimal("0")))
    nefezabil = [] if all(tot[k] is not None for k in ("salariu", "mixt")) else ["Nefezabil la bugetul disponibil: cost minim %s lei." % bani(cost_min)]
    nume = {a["cheie"]: a["nume"] for a in asoc}
    return {"stare": SE_APLICA, "text": text, "nefezabil": nefezabil, "sens": SENS_NET_ASOCIAT, "suma": str(_q(dif)),
            "persoane": [{"nume": nume[p["cheie"]], "dividende": str(p["dividende"]), "salariu": None if p["salariu"] is None else str(p["salariu"]),
                          "mixt": None if p["mixt"] is None else str(p["mixt"])} for p in r["persoane"]],
            "total": {k: None if v is None else str(v) for k, v in tot.items()}}


def simulare_m2(d, campuri, la):
    if d.get("sector") != "privat":
        if d.get("sector") in ("public", "altul"):
            return {"stare": NU_SE_APLICA, "text": "Regimul privat al voucherelor nu se aplică acestui angajator: %s." % d.get("sector")}
        return {"stare": LIPSESC, "text": "Lipsesc date: felul angajatorului (#cs-m2-sector).", "camp": "cs-m2-sector"}
    zi = _data_dosar(d.get("data")) or la
    sal = campuri["salariati"]
    if not sal:
        return {"stare": NU_SE_APLICA, "text": "Nu se aplică. Firma nu are salariați eligibili la %s." % data_ro(zi)}
    rez, lips, total = [], [], Decimal("0.00")
    for s in sal:
        x = (d.get("salariati") or {}).get(s["cheie"]) or {}
        if x.get("drept") == "neeligibil":   # neeligibil documentat: fără vouchere, fără lipsă
            continue
        if x.get("drept") != "eligibil" or s.get("brut") is None:
            lips.append("%s — dreptul la vouchere și salariul brut (#cs-m2-drept)" % s["nume"])
            continue
        anterior = _dec(x.get("anterior"))
        if anterior is None:
            lips.append("%s — acordările anterioare din anul %d (#cs-m2-anterior)" % (s["nume"], zi.year))
            continue
        try:
            r = m2_vouchere(zi.year, zi.month, _dec(s["brut"]), anterior, _dec(x.get("vac")) or Decimal("0"), int(_dec(x.get("zile")) or 0),
                            drept_aprobat=_dec(x.get("plafon_intern")), factor_eligibil=_dec(x.get("cim")) or Decimal("1"))
        except _Temei as e:   # [17.5-F14, pct. 3 c] plafonul anului fără temei verificat: eșecul se arată (starea, textul și motivul), ca la M4
            return {"stare": LIPSESC_TEMEI, "text": "Lipsesc date — temei neverificat: plafonul voucherelor de vacanță în %d." % zi.year, "motiv": str(e)}
        if r["stare"] == "refuz":
            return {"stare": "refuz", "text": "Propunerea depășește cu %s lei dreptul rămas de %s lei." % (bani(r["depasire"]), bani(_dec(x.get("vac")) - r["depasire"])),
                    "camp": "cs-m2-vac-%s" % s["cheie"]}
        total += r["diferenta"]
        rez.append({"nume": s["nume"], **{k: str(v) for k, v in r.items() if k != "stare"}})
    if lips:
        return {"stare": LIPSESC, "text": "Lipsesc date: %s." % "; ".join(lips), "salariati": rez}
    return {"stare": SE_APLICA, "text": "Se aplică. Avantaj net pentru salariați la același buget: %s lei în %02d/%d." % (bani(total), zi.month, zi.year),
            "suma": str(_q(total)), "sens": SENS_NET_SALARIATI, "salariati": rez}


def simulare_m4(d, campuri, la):
    try:
        eur = _cota("plafon_micro_eur", _dt.date(la.year, 1, 1))[0]
    except _Temei as e:   # eșecul se arată (starea, textul și motivul), nu se ambalează în succes
        return {"stare": LIPSESC_TEMEI, "text": "Lipsesc date — temei neverificat: plafonul aplicabil în %d." % la.year, "motiv": str(e)}
    curs, ca = _dec(d.get("curs")), _dec(d.get("ca"))
    lips = [x for x, v in (("cursul BNR de referință (#cs-m4-curs)", curs), ("cifra de afaceri proprie (#cs-m4-ca)", ca)) if v is None]
    if d.get("legate") not in ("niciuna", "exista"):
        lips.append("declarația privind întreprinderile legate (#cs-m4-legate)")
    legate = []
    if d.get("legate") == "exista":
        for k, x in sorted((d.get("relatii") or {}).items()):
            if not (x.get("relatie") and x.get("doc")):
                lips.append("legata %s — relația și documentul (#cs-m4-relatie, #cs-m4-doc)" % k)
            legate.append((k, _dec(x.get("venit"))))
        if not legate:
            lips.append("întreprinderile legate (#cs-m4-relatii)")
    if lips:
        return {"stare": LIPSESC, "text": "Lipsesc date: %s." % "; ".join(lips)}
    r = m4_marja(curs, ca, legate, norma_anuala=_dec(d.get("norma")) or Decimal("0"), plafon_eur=eur)
    if r["stare"] != "calculat":
        return {"stare": LIPSESC, "text": "Lipsesc date: venitul unei întreprinderi legate (#cs-m4-venit); fără marjă de grup certă."}
    if r["marja"] < 0:
        return {"stare": SE_APLICA, "text": "Plafon depășit în trimestrul %d cu %s lei. Verifică trecerea la impozit pe profit." % ((la.month - 1) // 3 + 1, bani(-r["marja"])),
                "suma": str(r["marja"]), "sens": SENS_MARJA, "plafon": str(r["plafon"]), "total": str(r["total"])}
    return {"stare": SE_APLICA, "text": "Se aplică. Venit cumulat %s lei; marjă %s lei până la plafonul %s lei." % (bani(r["total"]), bani(r["marja"]), bani(r["plafon"])),
            "suma": str(r["marja"]), "sens": SENS_MARJA, "plafon": str(r["plafon"]), "total": str(r["total"])}


def simulare_m5(d, campuri, la, regim):
    if regim == "micro":
        return {"stare": NU_SE_APLICA, "text": "Nu se aplică. Firma este microîntreprindere în perioada analizată."}
    profit, impozit = _dec(d.get("profit")), _dec(d.get("impozit"))
    folosit_p, folosit_i = _dec(d.get("scutiri_profit")), _dec(d.get("scutiri_impozit"))
    active = []
    for a in campuri["active"]:
        x = (d.get("active") or {}).get(a["cheie"]) or {}
        tri = lambda v: {"da": True, "nu": False}.get(v)   # noqa: E731
        active.append({"id": a["cheie"], "valoare": _dec(a["valoare"]), "cod": x.get("categorie") or a.get("cod"), "nou": tri(x.get("nou")),
                       "pif": tri(x.get("pif")), "utilizare": tri(x.get("utilizare")), "software": x.get("categorie") == "software",
                       "metoda": x.get("metoda") or None})   # metoda nealeasă: necunoscută (contează numai superaccelerata, refuzată)
    r = m5_scutire(active, profit, folosit_p, impozit, folosit_i, la)
    if r["stare"] != "calculat":
        return {"stare": LIPSESC, "text": "Lipsesc date: profitul, impozitul, scutirile anterioare sau statutul unui activ (nou, pus în funcțiune, "
                                          "categoria, utilizarea), document. Estimarea nu intră în economia cabinetului."}
    if r["economie"] <= 0:
        return {"stare": NU_SE_APLICA, "text": "Nu se aplică. Niciun activ eligibil, fără profit disponibil sau fără impozit disponibil.",
                "contributii": {k: str(v) for k, v in r["contributii"].items()}}
    return {"stare": SE_APLICA, "text": "Se aplică. Economie de impozit pentru firmă: %s lei în anul %d, până la %s." % (bani(r["economie"]), la.year, data_ro(la)),
            "suma": str(r["economie"]), "sens": SENS_ECONOMIE_FIRMA, "baza": str(r["baza"]), "contributii": {k: str(v) for k, v in r["contributii"].items()}}


def simulari(cur, schema, p, la, dosar):
    """Simularea fiecărei măsuri cu dosarul ei (cheile M1, M2, M4, M5); o valoare nenumerică = refuz pe câmp (ValueError)."""
    campuri = campuri_dosar(cur, schema, la)
    out = {}
    if "M1" in dosar:
        out["M1"] = simulare_m1(dosar["M1"] or {}, campuri, la)
    if "M2" in dosar:
        out["M2"] = simulare_m2(dosar["M2"] or {}, campuri, la)
    if "M4" in dosar:
        out["M4"] = simulare_m4(dosar["M4"] or {}, campuri, la)
    if "M5" in dosar:
        out["M5"] = simulare_m5(dosar["M5"] or {}, campuri, la, _regim(p))
    for v in out.values():
        v.setdefault("limita", TEXT_LIPSA_PASTRARE)
    return out
