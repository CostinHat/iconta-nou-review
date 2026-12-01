# -*- coding: utf-8 -*-
"""[17.5-F12, pct. 10] Calculele contractelor 501.1–501.4 și 502.1–502.4 (anexele arhitectului, ~/ghid_incoming/contracte_17_5_F12/ și
interfata_calcule_17_5_F12.txt): exemplele E, refuzurile R și lipsa datelor L ale fiecărui contract, cerute funcțiilor pure ale produsului.
Așteptările sunt cifrele scrise în contracte (verificate la sursă de arhitect), nu rezultatul funcțiilor testate; fără bază de date.
Pe lângă exemple: regula banului (suma bruturilor = brutul aprobat, net + impozit = brut), aniversarea calendaristică (Codul civil art. 2552,
29 februarie), dubla majoritate la prima și la a doua convocare, rezerva legală scăzută o singură dată, pragurile CASS la −0,01 / egal / +0,01,
plafonul voucherelor datat (iunie / iulie), marja micro cu semn, contribuțiile M5 pe prefix și conturile creanței la acordare (lista închisă).
MUTAȚII (fiecare pică un test de aici): cota PJ scoasă din registru; `rezultat_vot` cu `>=`; rezerva din an scăzută de două ori; pragul CASS
strict; plafonul voucherelor fără multiplicatorul datat; transferurile numărate de la primul; activul folosit eligibil; 4551 admis la acordare."""
import datetime as dt
from decimal import Decimal as D

import pytest

from core import consultanta_fiscala as cf
from core import decontari_asociati as da
from core import hotarare_dividende as hd


def _b(x):
    return None if x is None else format(D(str(x)).quantize(D("0.01")), ".2f")


# ───────────────────────── 501.1 · PJ rezidentă ─────────────────────────
def _ben(regim):
    return [{"cheie": "A", "procent": 60, "fel": "PF"}, {"cheie": "B", "procent": 40, "fel": "PJ", "regim_pj": regim}]


def _rand(r):
    return [[x["cheie"], _b(x["brut"]), _b(x["impozit"]), _b(x["net"]), x["stare"]] for x in r]


@pytest.mark.parametrize("brut, regim, zi, asteptat", [
    # E1: 10.000,00 la 16.03.2026, PF 60% (16%), PJ impozabilă 40% (16% din 2026): total impozit 1.600,00, net 8.400,00
    ("10000", "impozabil", dt.date(2026, 3, 16), [["A", "6000.00", "960.00", "5040.00", "definitiv"], ["B", "4000.00", "640.00", "3360.00", "definitiv"]]),
    # E2: aceeași PJ cu scutirea dovedită: 0,00 / 4.000,00
    ("10000", "scutire", dt.date(2026, 3, 16), [["A", "6000.00", "960.00", "5040.00", "definitiv"], ["B", "4000.00", "0.00", "4000.00", "definitiv"]]),
    # E3: 1.000,01 — 600,006 -> 600,01 (banul la cota cea mai mare), 400,00
    ("1000.01", "impozabil", dt.date(2026, 3, 16), [["A", "600.01", "96.00", "504.01", "definitiv"], ["B", "400.00", "64.00", "336.00", "definitiv"]]),
    # 2025: 10% PF și 10% PJ (OUG 156/2024)
    ("10000", "impozabil", dt.date(2025, 6, 30), [["A", "6000.00", "600.00", "5400.00", "definitiv"], ["B", "4000.00", "400.00", "3600.00", "definitiv"]]),
    # L: regimul PJ nestabilit -> impozit și net necunoscute, fără total definitiv
    ("10000", None, dt.date(2026, 3, 16), [["A", "6000.00", "960.00", "5040.00", "definitiv"], ["B", "4000.00", None, None, "lipsesc_date"]]),
])
def test_501_1_dividende_pe_beneficiari(brut, regim, zi, asteptat):
    r = hd.dividende_pe_beneficiari(D(brut), _ben(regim), zi)
    assert _rand(r) == asteptat
    assert sum(x["brut"] for x in r) == D(brut)                                   # regula banului: bruturile dau brutul aprobat
    assert all(x["net"] + x["impozit"] == x["brut"] for x in r if x["stare"] == "definitiv")


def test_501_1_cota_pj_datata_si_refuzurile():
    assert [hd.cota_dividend_pj(dt.date(a, 6, 1)) for a in (2016, 2022, 2023, 2024, 2025, 2026)] == [D(5), D(5), D(8), D(8), D(10), D(16)]
    with pytest.raises(ValueError):
        hd.dividende_pe_beneficiari(D("10000"), [{"cheie": "A", "procent": 60, "fel": "PF"}, {"cheie": "A", "procent": 40, "fel": "PF"}], dt.date(2026, 3, 16))
    with pytest.raises(ValueError):   # drepturile nu însumează 100%
        hd.dividende_pe_beneficiari(D("10000"), [{"cheie": "A", "procent": 60, "fel": "PF"}, {"cheie": "B", "procent": 39, "fel": "PF"}], dt.date(2026, 3, 16))


@pytest.mark.parametrize("din, eveniment, procent, conditii, asteptat", [
    (dt.date(2025, 3, 15), dt.date(2026, 3, 16), 40, True, True),           # un an și o zi
    (dt.date(2025, 3, 16), dt.date(2026, 3, 16), 10, True, True),           # aniversarea, inclusiv; 10% exact
    (dt.date(2025, 3, 17), dt.date(2026, 3, 16), 40, True, False),          # R: o zi lipsă
    (dt.date(2025, 3, 15), dt.date(2026, 3, 16), D("9.99"), True, False),   # R: sub prag
    (dt.date(2025, 3, 15), dt.date(2026, 3, 16), 40, None, None),           # L: condițiile necunoscute
    (dt.date(2024, 2, 29), dt.date(2025, 2, 28), 10, True, True),           # 29 februarie -> ultima zi a lui februarie
    (dt.date(2025, 3, 15), dt.date(2026, 3, 16), 40, False, False),         # o condiție infirmată
    (None, dt.date(2026, 3, 16), 40, True, None),                           # L: deținerea fără dată
])
def test_501_1_scutirea_pj(din, eveniment, procent, conditii, asteptat):
    assert hd.scutire_pj_dovedita(din, eveniment, procent, conditii) is asteptat


# ───────────────────────── 501.2 · vot ─────────────────────────
def _v(parti, voturi):
    return [{"cheie": c, "parti": p, "vot": x} for c, p, x in zip("ABC", parti, voturi.split())]


@pytest.mark.parametrize("voturi, a_doua, regula, asteptat", [
    (_v((50, 30, 20), "pentru pentru impotriva"), False, "lege", [True, 2, 3, 80, 100]),       # E1
    (_v((50, 30, 20), "impotriva pentru pentru"), False, "lege", [False, 2, 3, 50, 100]),      # E2: exact 50/100 nu e majoritate
    (_v((60, 40), "pentru impotriva"), False, "lege", [False, 1, 2, 60, 100]),                 # E3
    (_v((60, 40), "pentru impotriva"), False, "capital", [True, 1, 2, 60, 100]),               # E3 cu clauza capitalului
    (_v((50, 30, 20), "absent pentru pentru"), True, "lege", [True, 2, 2, 50, 50]),            # E4: a doua convocare, prezenții
    (_v((50, 30, 20), "absent pentru pentru"), False, "lege", [False, 2, 3, 50, 100]),         # aceleași voturi la prima convocare
    (_v((50, 30, 20), "pentru abtinere absent"), True, "lege", [False, 1, 2, 50, 80]),         # abținerea rămâne la numitor
    (_v((50, 30, 20), "impotriva pentru pentru"), True, "lege", [False, 2, 3, 50, 100]),       # E5
    (_v((50, 30, 20), "absent absent absent"), True, "lege", [False, 0, 0, 0, 0]),             # niciun prezent: nicio hotărâre
])
def test_501_2_rezultatul_votului(voturi, a_doua, regula, asteptat):
    r = hd.rezultat_vot(voturi, a_doua_convocare=a_doua, regula=regula)
    assert [r["adoptata"], r["pentru_persoane"], r["total_persoane"], r["pentru_parti"], r["total_parti"]] == asteptat


def test_501_2_lipsa_si_refuzul():
    assert hd.rezultat_vot([{"cheie": "A", "parti": None, "vot": "pentru"}]) == {"adoptata": None, "pentru_persoane": None, "total_persoane": None,
                                                                              "pentru_parti": None, "total_parti": None}   # L
    with pytest.raises(ValueError):   # R: vot nominal dublat
        hd.rezultat_vot(_v((50, 30, 20), "pentru pentru impotriva") + [{"cheie": "A", "parti": 50, "vot": "pentru"}])
    with pytest.raises(ValueError):
        hd.rezultat_vot(_v((50, 50), "pentru da"))


# ───────────────────────── 501.3 · T5 ─────────────────────────
def _t5(**k):
    b = dict(pn=D("50000"), baza_rezerva=D("58000"), capital_social=D("10000"), rezerva_anterioara=D("0"), rezerva_din_an=D("0"),
             pierdere_din_an=D("0"), rezerva_statutara=D("0"))
    b.update(k)
    r = hd.disponibil_t5(**b)
    return None if r is None else [_b(r["rt"]), _b(r["rd"]), _b(r["disponibil"])]


@pytest.mark.parametrize("k, asteptat", [
    ({}, ["2000.00", "2000.00", "48000.00"]),                                                                    # E1
    ({"rezerva_anterioara": D("2000"), "pierdere_din_an": D("12345.67")}, ["0.00", "0.00", "37654.33"]),          # E2
    ({"rezerva_anterioara": D("1500")}, ["500.00", "500.00", "49500.00"]),                                       # E3
    ({"rezerva_din_an": D("2000")}, ["2000.00", "0.00", "48000.00"]),                                            # E4: fără o nouă notă 129
    ({"rezerva_anterioara": D("2000")}, ["0.00", "0.00", "50000.00"]),                                           # E5: plafon atins
    ({"rezerva_anterioara": D("2000"), "pierdere_din_an": D("1000"), "rezerva_statutara": D("3000")}, ["0.00", "0.00", "46000.00"]),   # E6
    ({"rezerva_hotarata": D("3500")}, ["3500.00", "3500.00", "46500.00"]),                                       # peste minimul legal
])
def test_501_3_rezerva_si_disponibilul(k, asteptat):
    assert _t5(**k) == asteptat


def test_501_3_lipsa_si_dividendul_peste_disponibil():
    assert _t5(capital_social=None) is None                                       # L: capitalul necunoscut nu devine 0
    assert _t5(rezerva_statutara=None) is None
    disp = D(_t5()[2])
    assert D("48000.01") > disp and D("48000.00") <= disp                         # R: 48.000,01 depășește disponibilul de 48.000,00


# ───────────────────────── 501.4 · acordarea împrumutului ─────────────────────────
@pytest.mark.parametrize("cont", ["2671", "2673", "2675", "4511", "4531", "461"])
def test_501_4_nota_principalului_pe_contul_ales(cont):
    assert da.nota_imprumut_asociat(D("1000"), "acordare", cont_creanta=cont) == {"linii": [(cont, "5121", D("1000.00"))]}


@pytest.mark.parametrize("k", [{}, {"cont_creanta": "4551"}, {"cont_creanta": "5121"}, {"cont_creanta": "461", "dobanda": 10}])
def test_501_4_refuzurile_notei(k):
    with pytest.raises(ValueError):
        da.nota_imprumut_asociat(D("1000"), "acordare", **k)
    with pytest.raises(ValueError):
        da.nota_imprumut_asociat(D("0"), "acordare", cont_creanta="461")


def test_501_4_primirea_si_restituirea_raman():
    assert da.nota_imprumut_asociat(D("1000"), "primire") == {"linii": [("5121", "4551", D("1000.00"))]}
    assert da.nota_imprumut_asociat(D("1000"), "restituire") == {"linii": [("4551", "5121", D("1000.00"))]}


@pytest.mark.parametrize("relatie, lung, dobanda, asteptat", [
    ("afiliata", True, True, ["2671"]), ("asociata", True, True, ["2673"]), ("alta", True, True, ["2675"]),
    ("afiliata", True, False, ["4511"]), ("asociata", False, True, ["4531"]), ("alta", False, False, ["461"]),
    (None, True, True, []), ("alta", None, True, []), ("alta", True, None, []), ("necunoscuta", True, True, []),
])
def test_501_4_conturile_compatibile_cu_situatia_documentata(relatie, lung, dobanda, asteptat):
    assert da.conturi_creanta_compatibile(relatie, lung, dobanda) == asteptat
    assert "în comun" in da.DENUMIRI_CREANTA["4531"] and da.DENUMIRI_CREANTA["4531"] == "Decontări cu entitățile asociate și entitățile controlate în comun"


@pytest.mark.parametrize("operatie, scadenta, lung", [
    ("2023-03-01", "2024-03-01", False),   # 366 de zile, dar exact un an: nu e termen lung
    ("2023-03-01", "2024-03-02", True),    # după aniversare
    ("2024-02-29", "2025-02-28", False),   # 29 februarie -> aniversarea e 28.02.2025
    ("2024-02-29", "2025-03-01", True),
    ("2026-11-30", "", None),
])
def test_501_4_aniversarea_de_un_an(operatie, scadenta, lung):
    from core import uc_tenants as uc
    assert uc._termen_lung(dt.date.fromisoformat(operatie), scadenta) is lung


def test_501_4_cheia_asociatului_nu_arata_codul():
    k = da.cheie_asociat("1850101400123")
    assert len(k) == 16 and "1850101400123" not in k and k == da.cheie_asociat("1850101400123") != da.cheie_asociat("1850101400124")


# ───────────────────────── 502.1 · M1 ─────────────────────────
def _a1(*x):
    return [{"cheie": c, "procent": p, "venituri_externe": e} for c, p, e in x]


def _m1(r):
    if r.get("stare") != "calculat":
        return [r.get("stare")]
    return ["calculat", [[x["cheie"], _b(x["dividende"]), _b(x["salariu"]), _b(x["mixt"])] for x in r["persoane"]],
            [_b(r["total"][k]) for k in ("dividende", "salariu", "mixt")]]


@pytest.mark.parametrize("buget, asociati, asteptat", [
    ("72000", _a1(("A", 100, D("0"))), ["calculat", [["A", "55620.00", "41345.64", "49014.96"]], ["55620.00", "41345.64", "49014.96"]]),     # E1
    ("150000", _a1(("A", 60, D("25000")), ("B", 40, D("0"))),
     ["calculat", [["A", "68310.00", "51491.58", "53084.35"], ["B", "45540.00", "34955.70", "47555.57"]], ["113850.00", "86447.28", "100639.92"]]),   # E2
    ("20000", _a1(("A", 100, D("24299.99"))), ["calculat", [["A", "14370.00", None, None]], ["14370.00", None, None]]),                     # E3
    ("150000", _a1(("A", 60, D("0")), ("B", 40, None)), ["lipsesc_date"]),                                                                 # L
])
def test_502_1_m1_pe_fiecare_asociat(buget, asociati, asteptat):
    assert _m1(cf.m1_comparatie(D(buget), asociati, 2026)) == asteptat


def test_502_1_refuz_si_dividendul_extern():
    with pytest.raises(ValueError):   # R: 60 + 39
        cf.m1_comparatie(D("150000"), _a1(("A", 60, D("0")), ("B", 39, D("0"))), 2026)
    for an_d, an_i, suma in ((2017, 2026, "-750.00"), (2018, 2026, "1680.00"), (2018, 2027, "-750.00")):   # E4
        p = _a1(("A", 100, D("23350")))
        p[0]["dividende_externe"] = [{"an_distribuire": an_d, "an_incasare": an_i, "net": D("950")}]
        assert _m1(cf.m1_comparatie(D("2000"), p, 2026)) == ["calculat", [["A", suma, None, None]], [suma, None, None]]
    p = _a1(("A", 100, D("23350")))
    p[0]["dividende_externe"] = [{"an_distribuire": None, "an_incasare": 2026, "net": D("950")}]
    assert _m1(cf.m1_comparatie(D("2000"), p, 2026)) == ["lipsesc_date"]


@pytest.mark.parametrize("venit, asteptat", [
    ("24299.99", "0.00"), ("24300", "2430.00"), ("24300.01", "2430.00"),     # 6 salarii minime (S = 4.050 la 01.01.2026)
    ("48599.99", "2430.00"), ("48600", "4860.00"), ("48600.01", "4860.00"),
    ("97199.99", "4860.00"), ("97200", "9720.00"), ("97200.01", "9720.00"),
])
def test_502_1_pragurile_cass_la_minus_un_ban_egal_plus_un_ban(venit, asteptat):
    assert _b(cf.cass_anual_dividende(D(venit), D("4050"), 2026)) == asteptat


def test_502_1_minimul_lunii_iunie_iulie():
    assert cf._minime(2026)[5:7] == (D("4050"), D("4325"))


# ───────────────────────── 502.2 · M2 ─────────────────────────
def _m2(r):
    if r.get("stare") == "refuz":
        return ["refuz", _b(r["depasire"])]
    if r.get("stare") != "calculat":
        return [r.get("stare")]
    return ["calculat"] + [_b(r[k]) for k in ("ramas", "net_a", "brut_b", "net_b", "cost_a", "cost_b", "diferenta")]


@pytest.mark.parametrize("luna, anterior, vacanta, zile, k, asteptat", [
    (6, D("23300"), D("1000"), 0, {}, ["calculat", "0.00", "4490.00", "8977.99", "5251.99", "9180.00", "9179.99", "238.01"]),     # E1
    (7, D("24300"), D("600"), 10, {}, ["calculat", "1050.00", "4480.00", "9026.89", "5279.89", "9230.00", "9230.00", "250.11"]),  # E2
    (6, D("0"), D("300"), 0, {}, ["calculat", "24000.00", "4623.00", "8293.40", "4852.40", "8480.00", "8480.00", "70.60"]),         # E3
    (6, D("23300"), D("1000.01"), 0, {}, ["refuz", "0.01"]),                                                                    # R
    (7, None, D("600"), 10, {}, ["lipsesc_date"]),                                                                              # L
    (6, D("400"), D("101"), 0, {"drept_aprobat": D("500")}, ["refuz", "1.00"]),                                                 # dreptul aprobat
    (6, D("12050"), D("101"), 0, {"factor_eligibil": D("0.5")}, ["refuz", "1.00"]),                                             # perioada parțială
])
def test_502_2_vouchere_si_tichete(luna, anterior, vacanta, zile, k, asteptat):
    assert _m2(cf.m2_vouchere(2026, luna, D("8000"), anterior, vacanta, zile, **k)) == asteptat


def test_502_2_plafonul_datat():
    assert (cf.plafon_vouchere(2026, 6), cf.plafon_vouchere(2026, 7)) == (D("24300.00"), D("25950.00"))
    from core import common as C
    # multiplicatorul vine din registru, cu temeiul lui (OUG 8/2009 art. 1 alin. (4)); o lege spune de când intră, nu până când (fără data_out)
    v, t = C.cota("vouchere_vacanta_salarii_minime", dt.date(2026, 6, 1))
    assert v == D("6") and "OUG 8/2009" in str(t)


def test_502_2_acoperirea_multiplicatorului_se_incheie_la_31_12_2026():
    """[17.5-F14, pct. 3 c; contractul 502.2 pct. d)] Frontiera acoperirii verificate a multiplicatorului (01.01–31.12.2026): la 31.12.2026 el e
    disponibil, la 01.01.2027 calculul 502.2 întoarce lipsa temeiului verificat, nu valoarea 6. Celelalte date ale calculului rămân valabile la
    01.01.2027 (salariul minim, plafonul tichetului de masă, cotele statului), deci refuzul ține numai de multiplicator."""
    from core import common as C
    for cheie in ("salariu_minim", "tichet_masa_plafon", "cas", "cass", "impozit_venit", "cam"):
        C.cota(cheie, dt.date(2027, 1, 1))   # nu ridică: datele de calcul ale lui 2027 sunt valabile
    assert C.cota("vouchere_vacanta_salarii_minime", dt.date(2026, 12, 31))[0] == D("6")
    assert cf.plafon_vouchere(2026, 12) == D("25950.00")
    assert _m2(cf.m2_vouchere(2026, 12, D("8000"), D("0"), D("300"), 0))[0] == "calculat"
    with pytest.raises(cf._Temei, match="verificat pentru anul 2026, nu pentru 2027"):
        cf.plafon_vouchere(2027, 1)
    with pytest.raises(cf._Temei, match="voucherelor de vacanță"):
        cf.m2_vouchere(2027, 1, D("8000"), D("0"), D("300"), 0)
    # simularea ecranului: aceeași propunere în decembrie 2026 se calculează, în ianuarie 2027 dă «temei neverificat», cu motivul la multiplicator
    campuri = {"salariati": [{"cheie": "s1", "nume": "Salariat Probă", "brut": "8000"}]}
    dosar = lambda zi: {"sector": "privat", "data": zi, "salariati": {"s1": {"drept": "eligibil", "anterior": "0", "vac": "300", "zile": "0"}}}
    assert cf.simulare_m2(dosar("2026-12-31"), campuri, dt.date(2026, 12, 31))["stare"] == cf.SE_APLICA
    r = cf.simulare_m2(dosar("2027-01-01"), campuri, dt.date(2027, 1, 1))
    assert r["stare"] == cf.LIPSESC_TEMEI and r["text"] == "Lipsesc date — temei neverificat: plafonul voucherelor de vacanță în 2027."
    assert "voucherelor de vacanță" in r["motiv"] and "2027" in r["motiv"]


# ───────────────────────── 502.3 · M4 ─────────────────────────
def _m4(r):
    return [r.get("stare")] + ([_b(r[k]) for k in ("plafon", "total", "marja")] if r.get("stare") == "calculat" else [])


@pytest.mark.parametrize("ca, legate, k, asteptat", [
    ("300000", [("L", D("100000"))], {}, ["calculat", "509850.00", "400000.00", "109850.00"]),
    ("390000", [("L", D("125000"))], {}, ["calculat", "509850.00", "515000.00", "-5150.00"]),
    ("405000", [("L", D("104850"))], {}, ["calculat", "509850.00", "509850.00", "0.00"]),
    ("405000", [("L", D("104850.01"))], {}, ["calculat", "509850.00", "509850.01", "-0.01"]),
    ("480000", [], {"transferuri": [("2.1", D("12000"))]}, ["calculat", "509850.00", "480000.00", "29850.00"]),
    ("480000", [], {"transferuri": [("2.1", D("12000")), ("2.1", D("20000"))]}, ["calculat", "509850.00", "512000.00", "-2150.00"]),
    ("480000", [], {"transferuri": [("2.1", D("12000")), ("2.2", D("20000"))]}, ["calculat", "509850.00", "480000.00", "29850.00"]),
    ("500000", [], {"norma_anuala": D("40000")}, ["calculat", "509850.00", "510000.00", "-150.00"]),
    ("500000", [("L", None)], {}, ["lipsesc_date"]),                                                                    # L
    ("480000", [], {"transferuri": [(None, D("12000")), (None, D("20000"))]}, ["lipsesc_date"]),
])
def test_502_3_marja_micro(ca, legate, k, asteptat):
    assert _m4(cf.m4_marja(D("5.0985"), D(ca), legate, **k)) == asteptat


def test_502_3_refuz_legata_dublata():
    with pytest.raises(ValueError):
        cf.m4_marja(D("5.0985"), D("0"), [("L", D("100000")), ("L", D("100000"))])


# ───────────────────────── 502.4 · M5 ─────────────────────────
def _act(i, val, **k):
    return dict(dict(id=i, valoare=D(str(val)), cod=None, nou=True, pif=True, utilizare=None, software=False, metoda="liniara"), **k)


def _m5(r):
    if r.get("stare") != "calculat":
        return [r.get("stare")]
    return ["calculat", _b(r["baza"]), _b(r["economie"]), sorted([str(k), _b(x)] for k, x in r["contributii"].items())]


@pytest.mark.parametrize("active, pc, pf, ic, if_, asteptat", [
    ([_act("utilaj", 50000, cod="2.1.1"), _act("program", 10000, software=True), _act("folosit", 20000, cod="2.1.1", nou=False),
      _act("nepornit", 30000, cod="2.1.1", pif=False)], 80000, 0, 12800, 0,
     ["calculat", "60000.00", "9600.00", [["folosit", "0.00"], ["nepornit", "0.00"], ["program", "1600.00"], ["utilaj", "8000.00"]]]),   # E1
    ([_act("hala", 80000, cod="1.1.2", utilizare=True)], 70000, 20000, 12000, 3200, ["calculat", "50000.00", "8000.00", [["hala", "8000.00"]]]),   # E2
    ([_act("hala", 80000, cod="1.1.2", utilizare=False)], 70000, 20000, 12000, 3200, ["calculat", "0.00", "0.00", [["hala", "0.00"]]]),
    ([_act("hala", 80000, cod="1.1.2", utilizare=None)], 70000, 20000, 12000, 3200, ["lipsesc_date"]),                  # L: utilizarea nedovedită
    ([_act("drept", 40000, software=True)], 30000, 0, 1500, 0, ["calculat", "30000.00", "1500.00", [["drept", "1500.00"]]]),     # E3
    ([_act("x", 20000, cod="2.10.1", utilizare=True)], 80000, 0, 12800, 0, ["calculat", "0.00", "0.00", [["x", "0.00"]]]),       # 2.10 nu e 2.1
    ([_act("x", 20000, cod="1.2.6", utilizare=True)], 80000, 0, 12800, 0, ["calculat", "0.00", "0.00", [["x", "0.00"]]]),        # 1.2.6 lipsește din ordin
    ([_act("utilaj", 50000, cod="2.1.1")], 80000, 0, None, 0, ["lipsesc_date"]),                                         # L: impozitul necunoscut
    ([_act("b", 30000, cod="2.1", data_pif=dt.date(2026, 6, 15)), _act("a", 10000, cod="2.1", data_pif=dt.date(2026, 6, 1))], 30000, 0, 1500, 0,
     ["calculat", "30000.00", "1500.00", [["a", "1500.00"], ["b", "0.00"]]]),                                            # ordinea (data PIF, ID)
])
def test_502_4_profit_reinvestit(active, pc, pf, ic, if_, asteptat):
    assert _m5(cf.m5_scutire(active, pc, pf, ic, if_, dt.date(2026, 6, 30))) == asteptat


@pytest.mark.parametrize("camp", ["nou", "pif", "cod"])
def test_502_4_statut_necunoscut_lipsesc_date(camp):
    a = _act("t", 50000, cod="2.1.1")
    a[camp] = None
    assert _m5(cf.m5_scutire([a], 80000, 0, 12800, 0, dt.date(2026, 6, 30))) == ["lipsesc_date"]


@pytest.mark.parametrize("active", [[_act("u", 10000, cod="2.1"), _act("u", 10000, cod="2.1")], [_act("u", 10000, cod="2.1", metoda="superaccelerata")]])
def test_502_4_refuzurile(active):
    with pytest.raises(ValueError):
        cf.m5_scutire(active, 30000, 0, 1500, 0, dt.date(2026, 6, 30))
