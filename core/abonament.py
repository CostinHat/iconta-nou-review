# -*- coding: utf-8 -*-
"""core/abonament.py — prețul abonamentului iConta.eu (Termeni și condiții §11). [17.5-Z25, AC1031, AC1048]

Funcții pure: fără bază de date, fără ceas. SURSA UNICĂ a prețurilor; cardul, Termenii și factura se compară cu ea.
O luna = prima ei zi (date). Sumele sunt Decimal, rotunjite aritmetic la ban.
"""
from collections import namedtuple
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

Trepte = namedtuple("Trepte", "de_la trepte")                 # trepte: ((până la firma n sau None, lei pe firmă), ...)
Gratuitate = namedtuple("Gratuitate", "de_la pana_la documente_gratuite")   # pana_la None = fără termen
PlataAnuala = namedtuple("PlataAnuala", "prima_luna firme")

#: §11.1 — grilele publicate, în ordinea datei
GRILE = (Trepte(date(2026, 1, 1), ((20, Decimal(10)), (50, Decimal(8)), (None, Decimal(6)))),)
#: §11.9 — indexările anuale hotărâte: (de la data, rata); gol cât nu s-a hotărât niciuna
INDEXARI = ()
DOCUMENTE_INCLUSE = 30            # §11.3, pe firmă și lună
PRET_DOCUMENT = Decimal("0.20")   # §11.3
REDUCERE_ANUALA = Decimal("0.15")  # §11.6
LUNI_STABILE, LUNI_STABILE_PRIMELE, PRIMELE_CABINETE = 12, 24, 20   # §11.8


def bani(x):
    return Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP)


def prima_zi(d):
    return d.replace(day=1)


def plus_luni(d, n):
    """Aceeași zi peste n luni; ziua inexistentă (31) devine ultima zi a lunii."""
    import calendar
    k = d.year * 12 + d.month - 1 + n
    an, luna = divmod(k, 12)
    return date(an, luna + 1, min(d.day, calendar.monthrange(an, luna + 1)[1]))


def suma_trepte(firme, trepte):
    """Trepte PROGRESIVE: fiecare firmă la prețul treptei în care cade ea."""
    if firme < 0:
        raise ValueError("Numărul firmelor nu poate fi negativ.")
    total, de_la = Decimal(0), 0
    for limita, pret in trepte:
        pana_la = firme if limita is None else min(firme, limita)
        total += max(0, pana_la - de_la) * pret
        de_la = limita if limita is not None else firme
    return total


def trepte_aplicabile(inscriere, loc, luna, propriu=None, grile=GRILE, indexari=INDEXARI):
    """Treptele lunii. Tariful propriu (Trepte) are întâietate de la data lui; altfel grila de la înscriere cât ține stabilitatea,
    apoi grila în vigoare. Indexarea se aplică și grilei protejate (§11.9), nu și tarifului propriu."""
    if propriu and propriu.de_la <= luna:
        return propriu.trepte
    stabile = LUNI_STABILE_PRIMELE if loc is not None and loc <= PRIMELE_CABINETE else LUNI_STABILE
    reper = inscriere if luna < plus_luni(inscriere, stabile) else luna
    valabile = [g for g in grile if g.de_la <= reper]
    if not valabile:
        raise ValueError("Nu există o grilă de preț la %s." % reper.isoformat())
    grila = valabile[-1]
    factor = Decimal(1)
    for de_la, rata in indexari:
        if grila.de_la < de_la <= luna and de_la > prima_zi(inscriere):
            factor *= 1 + Decimal(rata)
    return tuple((lim, bani(pret * factor)) for lim, pret in grila.trepte) if factor != 1 else grila.trepte


def gratuitatea(luna, gratuitati):
    """Gratuitatea care acoperă luna: prima ei zi cade în perioadă. 15.03 acoperă tot martie."""
    for g in gratuitati or ():
        if prima_zi(g.de_la) <= luna and (g.pana_la is None or luna <= g.pana_la):
            return g
    return None


def documente_peste(pe_firma):
    """Pe fiecare firmă separat: ce nu folosește una nu trece la alta (§11.3)."""
    return sum(max(0, n - DOCUMENTE_INCLUSE) for n in pe_firma.values())


def _luna_anuala(anual, luna):
    return anual is not None and anual.prima_luna <= luna < plus_luni(anual.prima_luna, 12)


def factura(luna, inscriere, firme, documente, loc=None, propriu=None, gratuitati=(), anual=None, de_test=False,
            grile=GRILE, indexari=INDEXARI):
    """Rândurile facturii emise la 1 ale lunii: abonamentul lunii și documentele peste limită din luna încheiată.
    `documente` = {firma: câte s-au fotografiat în luna încheiată}. Listă goală = nu se emite factură."""
    if luna.day != 1:
        raise ValueError("Factura se emite pentru prima zi a lunii.")
    if de_test or inscriere >= luna:     # §11.4: înscris chiar pe 1 = plătește de la următorul 1
        return []
    rand, g = [], gratuitatea(luna, gratuitati)
    if g is None:
        trepte = trepte_aplicabile(inscriere, loc, luna, propriu, grile, indexari)
        suma, fel = suma_trepte(firme, trepte), "abonament"
        if _luna_anuala(anual, luna):    # §11.6: numai firmele adăugate după plata anuală
            suma, fel = max(Decimal(0), suma - suma_trepte(anual.firme, trepte)), "firme adăugate în anul plătit"
        if suma:
            rand.append({"fel": fel, "luna": luna, "cantitate": firme, "suma": bani(suma)})
    incheiata = plus_luni(luna, -1)
    g_doc = gratuitatea(incheiata, gratuitati)
    peste = 0 if g_doc and g_doc.documente_gratuite else documente_peste(documente)
    if peste:
        rand.append({"fel": "documente peste limită", "luna": incheiata, "cantitate": peste, "suma": bani(peste * PRET_DOCUMENT)})
    return rand


def total(randuri):
    return bani(sum((r["suma"] for r in randuri), Decimal(0)))


def plata_anuala(firme, trepte):
    return bani(suma_trepte(firme, trepte) * 12 * (1 - REDUCERE_ANUALA))


def restituire_anuala(platit, luni_incepute, firme, trepte):
    """§11.6: lunile începute se socotesc la tariful lunar întreg; ce depășește plata nu se cere înapoi."""
    if not 0 <= luni_incepute <= 12:
        raise ValueError("Lunile începute sunt între 0 și 12.")
    return max(Decimal("0.00"), bani(Decimal(platit) - luni_incepute * suma_trepte(firme, trepte)))
