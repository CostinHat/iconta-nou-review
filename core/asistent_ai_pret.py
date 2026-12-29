# -*- coding: utf-8 -*-
"""core/asistent_ai_pret.py — [17.5-Z6, AC927 C8] funcția de calcul VERSIONATĂ a documentelor pregătite de asistentul AI. PURĂ.

O singură funcție pentru contor, plafon și factură (C8): pentru N documente «peste noapte» și I «imediat» ale unei firme într-o lună,
    baza  = 20 bani × max(0, N + I − 30)      (cele 30 incluse; unitatea imediată ocupă și ea un loc)
    adaos = 20 bani × I
Totalul cabinetului = suma firmelor, fiecare calculată separat (nimic nu trece între firme ori între luni). Gratuitatea contractuală a
documentelor (Termeni §11, `abonament.gratuitatea`) se aplică o singură dată, aici: luna gratuită dă 0 pe bază și pe adaos.
Calculul e în bani întregi; lei = bani / 100 (`lei`), fără float și fără round()."""
from decimal import ROUND_HALF_UP, Decimal

VERSIUNE = "ai_v1-2027"
INCLUSE = 30
PRET_BANI = 20
ADAOS_IMEDIAT_BANI = 20


def calcul(noapte, imediat, gratuit=False, versiune=VERSIUNE):
    """-> {"baza": bani, "adaos": bani, "total": bani, "peste": nr peste limită}. Refuză o versiune necunoscută (o lună veche se recalculează
    cu versiunea ei, nu cu ce e azi)."""
    if versiune != VERSIUNE:
        raise ValueError("Versiunea de calcul %r nu e cunoscută." % (versiune,))
    n, i = int(noapte), int(imediat)
    if n < 0 or i < 0:
        raise ValueError("Numărul documentelor nu poate fi negativ.")
    peste = max(0, n + i - INCLUSE)
    if gratuit:
        return {"baza": 0, "adaos": 0, "total": 0, "peste": peste}
    baza, adaos = PRET_BANI * peste, ADAOS_IMEDIAT_BANI * i
    return {"baza": baza, "adaos": adaos, "total": baza + adaos, "peste": peste}


def cost_urmatoarei(noapte, imediat, nivel, gratuit=False, versiune=VERSIUNE):
    """Cât adaugă, în bani, încă o unitate de `nivel` peste (noapte, imediat) deja finalizate și rezervate."""
    dupa = calcul(noapte + (nivel == "noapte"), imediat + (nivel == "imediat"), gratuit, versiune)
    return dupa["total"] - calcul(noapte, imediat, gratuit, versiune)["total"]


def cabinet(pe_firma, gratuit=False, versiune=VERSIUNE):
    """{firma: (N, I)} -> totalul cabinetului, firma cu firma, apoi adunat (C8: «Agregă după calculul pe firmă»)."""
    parti = {f: calcul(n, i, gratuit, versiune) for f, (n, i) in pe_firma.items()}
    return {"firme": parti, "noapte": sum(n for n, _ in pe_firma.values()), "imediat": sum(i for _, i in pe_firma.values()),
            "peste": sum(p["peste"] for p in parti.values()), "baza": sum(p["baza"] for p in parti.values()),
            "adaos": sum(p["adaos"] for p in parti.values()), "total": sum(p["total"] for p in parti.values())}


def lei(bani):
    """Bani întregi -> Decimal în lei, cu două zecimale exacte."""
    return (Decimal(int(bani)) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def bani_din_lei(valoare):
    """Plafonul scris de șef, în lei (cu cel mult două zecimale) -> bani întregi. Refuză negativul și a treia zecimală."""
    text = str(valoare if valoare is not None else "").strip().replace(",", ".")
    if not text:   # [17.5-Z28, P15.3] câmpul gol: spunem ce lipsește, nu o eroare fără motiv
        raise ValueError("Scrie plafonul în lei (de exemplu 25 sau 25,50); 0 înseamnă numai cele 30 de documente incluse.")
    try:
        d = Decimal(text)
    except ArithmeticError:
        raise ValueError("Plafonul se scrie ca număr, în lei (de exemplu 25 sau 25,50).")
    if not d.is_finite() or d < 0 or d.as_tuple().exponent < -2:
        raise ValueError("Plafonul se scrie în lei, cu cel mult două zecimale, fără minus.")
    return int(d * 100)
