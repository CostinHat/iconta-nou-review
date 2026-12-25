# -*- coding: utf-8 -*-
"""Plan de conturi OMFP 1802/2014 - denumiri (fallback cand planul tenantului e gol, conturile de venit din Date firmă).

[deficiența 387, comanda Costin 9.1, 19.10.2026] Denumirile vin din `core.plan_conturi_omfp.PLAN` — GENERAT din textul ordinului (pct.594,
forma consolidată; `scripts/plan_conturi_omfp.py`). Aici era o copie scrisă de mână (188 de conturi, 13 denumiri prescurtate), a doua sursă
a aceluiași plan. Rămân numai conturile grupei 73 din planul entităților fără scop patrimonial (OMFP 3103/2017), care nu sunt în 1802."""
from core.plan_conturi_omfp import PLAN as _PLAN_1802

PLAN_OMFP = {c: d for c, (d, _f) in _PLAN_1802.items()}
PLAN_OMFP.update({
    # OMFP 3103/2017 - persoane juridice fara scop patrimonial (grupa 73, verificat la sursa)
    "731": "Venituri din cotizațiile membrilor, contribuțiile bănești sau în natură ale membrilor și simpatizanților, din cote-părți primite potrivit statutului",
    "732": "Venituri din taxele de înregistrare stabilite potrivit legislației în vigoare",
    "733": "Venituri din donații, sume sau bunuri primite prin sponsorizare și ajutoare",
    "734": "Venituri financiare rezultate din activitățile fără scop patrimonial",
    "736": "Venituri din subvenții de exploatare",
    "738": "Alte venituri din activitățile fără scop patrimonial",
})


def denumire_omfp(cont):
    """Denumirea OMFP pentru un simbol de cont; cadere pe sinteticul de 3 cifre; '' daca necunoscut."""
    c = str(cont or "").strip()
    if c in PLAN_OMFP:
        return PLAN_OMFP[c]
    if len(c) > 3 and c[:4] in PLAN_OMFP:
        return PLAN_OMFP[c[:4]]
    if len(c) >= 3 and c[:3] in PLAN_OMFP:
        return PLAN_OMFP[c[:3]]
    return ""


#: [AC859] Conturile proprii planului entităților fără scop patrimonial (OMFP 3103/2017, anaf_surse/omfp_3103_2017.txt, liniile
#: 3154–3160 și 3925–3985): rezultatul separat pe activități (1211 / 1212 / 1213), repartizarea lui (129x) și veniturile grupei 73.
#: Se adaugă în planul unei firme cu norma «ONG» (`firma_profil.baza_contabila`); sinteticele comune (121, 129) rămân cum sunt.
PLAN_ONG = {
    "1211": "Excedent sau deficit privind activitățile fără scop patrimonial",
    "1212": "Excedent sau deficit privind activitățile cu destinație specială",
    "1213": "Profit sau pierdere privind activitățile economice",
    "1291": "Repartizarea excedentului privind activitățile fără scop patrimonial",
    "1292": "Repartizarea profitului privind activitățile economice",
    "731": "Venituri din cotizațiile membrilor, contribuțiile bănești sau în natură ale membrilor și simpatizanților, din cote-părți primite potrivit statutului",
    "7311": "Venituri din cotizațiile și taxele de înscriere ale membrilor",
    "7312": "Venituri din contribuțiile bănești sau în natură ale membrilor și simpatizanților",
    "7313": "Venituri din cote-părți primite potrivit statutului",
    "732": "Venituri din taxele de înregistrare stabilite potrivit legislației în vigoare",
    "733": "Venituri din donații, sume sau bunuri primite prin sponsorizare și ajutoare",
    "7331": "Venituri din donații",
    "7332": "Venituri din sumele sau bunurile primite prin sponsorizare",
    "7333": "Venituri din ajutoare",
    "734": "Venituri financiare rezultate din activitățile fără scop patrimonial",
    "7341": "Venituri din dobânzile obținute din plasarea disponibilităților rezultate din activitățile fără scop patrimonial",
    "7342": "Venituri din dividendele obținute din plasarea disponibilităților rezultate din activitățile fără scop patrimonial",
    "7343": "Venituri din diferențe de curs valutar rezultate din activitățile fără scop patrimonial",
    "7344": "Venituri financiare din ajustări pentru pierdere de valoare",
    "7348": "Alte venituri de natură financiară",
    "735": "Venituri pentru care se datorează impozit pe spectacole",
    "736": "Venituri din subvenții de exploatare",
    "737": "Venituri din acțiuni ocazionale, utilizate în scop social sau profesional, potrivit statutului de organizare și funcționare",
    "738": "Alte venituri din activitățile fără scop patrimonial",
    "7381": "Venituri din despăgubiri",
    "7382": "Venituri din subvenții pentru investiții",
    "7383": "Venituri rezultate din vânzarea activelor corporale/necorporale",
    "7388": "Alte venituri din activitățile fără scop patrimonial",
}
NORMA_ONG = "ONG"


def e_ong(baza_contabila):
    """[AC859] Firma ține evidența după OMFP 3103/2017 (norma «ONG» din Date firmă)?"""
    return str(baza_contabila or "").strip().upper() == NORMA_ONG


def asigura_plan_ong(cur, schema=None):
    """[AC859] Conturile planului nonprofit (`PLAN_ONG`) intră în planul firmei, o singură dată: un cont deja existent își păstrează
    denumirea. Întoarce simbolurile adăugate. Nu face commit (tranzacția e a apelantului)."""
    p = ('"%s".' % str(schema).strip('"')) if schema else ""
    cur.execute("SELECT simbol FROM %splan_conturi WHERE simbol = ANY(%%s)" % p, (list(PLAN_ONG),))
    are = {(r["simbol"] if isinstance(r, dict) else r[0]) for r in cur.fetchall()}
    noi = [k for k in PLAN_ONG if k not in are]
    adaugate = []
    for k in noi:
        cur.execute("INSERT INTO %splan_conturi (simbol, denumire, tip) VALUES (%%s, %%s, 'Bifunctional') "
                    "ON CONFLICT (simbol) DO NOTHING" % p, (k, PLAN_ONG[k]))
        if cur.rowcount:
            adaugate.append(k)
    return adaugate
