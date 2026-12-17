# -*- coding: utf-8 -*-
"""Taxare inversa interna (art. 331 CF + norme pct. 109) - motor PUR.
- conditie: furnizor SI beneficiar inregistrati in scopuri TVA (art. 316);
  doar livrari/prestari in interiorul tarii (alin. 5);
- beneficiar: 4426 = 4427 (norme pct. 109 al. 1); furnizor factureaza FARA TVA,
  mentiune obligatorie "taxare inversa";
- prag 22.500 lei/factura (fara TVA) pt. telefoane/circuite/console-tablete-laptopuri;
- lit. c)-f), i)-l): valabile pana la 31.12.2026 (OUG 85/2022 + prelungiri);
- neaplicare corecta -> beneficiarul PIERDE dreptul de deducere (norme 109 al. 4)."""
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from core.pdf_util import bani, data_ro
from core.common import Temei, ancoreaza

B = Decimal("0.01")
PRAG_ELECTRONICE = ancoreaza("taxare_inversa.PRAG_ELECTRONICE", Decimal("22500"), Temei(
    "CF", art="331", alin="7", data_in="2016-01-03", verificat_la="2026-10-01", de_cine="Code/FiscalOS", nivel_sursa="MO", url="anaf_surse/cod_fiscal_227_2015_consolidat.html",
    text_citat=("Pentru livrarea bunurilor prevăzute la alin. (2) lit. i)-k) se aplică taxarea inversă numai dacă "
                "valoarea bunurilor livrate, exclusiv TVA, înscrise într-o factură, este mai mare sau egală cu "
                "22.500 lei."),
    lant_acte="alin.(7) introdus de Legea 358/2015 (OUG 50/2015 pct.36^3); lit.i)-k) aplicabile pana la 31.12.2026 (alin.6)"))
EXPIRA_2026 = date(2026, 12, 31)

#: [lotul 11] `eticheta` = denumirea bunului pe ecran (Produse, Operațiuni), cu diacritice; înainte ecranul Produse o scria din cheie
#: („masa lemnoasa”, „aur investitii”).
CATEGORII = {
    "deseuri":            {"lit": "a", "expira": None,        "prag": None, "eticheta": "Deșeuri"},
    "masa_lemnoasa":      {"lit": "b", "expira": None,        "prag": None, "eticheta": "Masă lemnoasă"},
    "cereale":            {"lit": "c", "expira": EXPIRA_2026, "prag": None, "eticheta": "Cereale"},
    "certificate_emisii": {"lit": "d", "expira": EXPIRA_2026, "prag": None, "eticheta": "Certificate emisii"},
    "energie_electrica":  {"lit": "e", "expira": EXPIRA_2026, "prag": None, "eticheta": "Energie electrică"},
    "certificate_verzi":  {"lit": "f", "expira": EXPIRA_2026, "prag": None, "eticheta": "Certificate verzi"},
    "cladiri_terenuri":   {"lit": "g", "expira": None,        "prag": None, "eticheta": "Clădiri/terenuri"},
    "aur_investitii":     {"lit": "h", "expira": None,        "prag": None, "eticheta": "Aur de investiții"},
    "telefoane":          {"lit": "i", "expira": EXPIRA_2026, "prag": PRAG_ELECTRONICE, "eticheta": "Telefoane"},
    "circuite_integrate": {"lit": "j", "expira": EXPIRA_2026, "prag": PRAG_ELECTRONICE, "eticheta": "Circuite integrate"},
    "console_tablete":    {"lit": "k", "expira": EXPIRA_2026, "prag": PRAG_ELECTRONICE, "eticheta": "Console/tablete"},
    "gaze_naturale":      {"lit": "l", "expira": EXPIRA_2026, "prag": None, "eticheta": "Gaze naturale"},
}

def motiv_neaplicare(furnizor_tva, beneficiar_tva, furnizor_cui="", la_data_ro=""):
    """[17.5-G1, AC718] De ce nu se aplică taxarea inversă după statutul părților (CF art. 331 alin. (1): ambele înregistrate în scopuri de
    TVA conform art. 316): cine nu îndeplinește condiția, cum se tratează factura și unde se înregistrează. None = ambele înregistrate.
    Statutul necunoscut al furnizorului (None: ANAF n-a răspuns, CUI negăsit) rămâne distinct de „neînregistrat”: nu se presupune nimic."""
    if furnizor_tva and beneficiar_tva:
        return None
    furnizor = "Furnizorul" + (f" {furnizor_cui}" if furnizor_cui else "")
    la = f" la {la_data_ro} (data facturii)" if la_data_ro else " la data facturii"
    # trimiterea rămâne în forma «art. 331 al. 1» citită de test_taxare_inversa.py::test_fara_tva_beneficiar (în afara listei lotului)
    regula = "Taxarea inversă se aplică numai când ambele părți sunt înregistrate în scopuri de TVA (Codul fiscal, art. 331 al. 1)."
    if beneficiar_tva and furnizor_tva is None:
        return (f"Statutul de TVA al furnizorului{(' ' + furnizor_cui) if furnizor_cui else ''}{la} nu s-a putut afla de la ANAF, deci taxarea inversă "
                f"nu se aplică din presupunere. {regula} Reîncearcă după ce serviciul ANAF răspunde; dacă furnizorul nu e înregistrat, "
                "factura lui se înregistrează în Facturi primite, ca achiziție obișnuită.")
    if beneficiar_tva:
        return (f"{furnizor} nu era înregistrat în scopuri de TVA{la}. {regula} Înregistrează factura în Facturi primite, ca achiziție "
                "obișnuită, fără TVA de dedus (furnizorul nu facturează TVA).")
    if furnizor_tva or furnizor_tva is None:   # firma neînregistrată ajunge singură ca motiv; statutul necunoscut al furnizorului se spune, nu se presupune
        nesigur = (" Statutul de TVA al furnizorului nu s-a putut afla de la ANAF." if furnizor_tva is None else "")
        return (f"Firma nu era înregistrată în scopuri de TVA{la}. {regula}{nesigur} Înregistrează factura furnizorului în Facturi primite, ca "
                "achiziție obișnuită, cu TVA-ul facturat inclus în cost (firma nu deduce TVA).")
    return (f"Nici firma, nici furnizorul{(' ' + furnizor_cui) if furnizor_cui else ''} nu erau înregistrați în scopuri de TVA{la}. {regula} "
            "Înregistrează factura în Facturi primite, ca achiziție obișnuită, fără TVA (furnizorul nu facturează TVA).")


def se_aplica(categorie, valoare_fara_tva, furnizor_tva, beneficiar_tva, la_data=None):
    """Returneaza (True, mentiune_factura) sau ridica ValueError cu motivul."""
    ref = la_data or date.today()
    c = CATEGORII.get(categorie)
    if not c:
        raise ValueError(f"categorie necunoscută ({'|'.join(CATEGORII)})")
    motiv = motiv_neaplicare(furnizor_tva, beneficiar_tva, la_data_ro=data_ro(ref) if la_data else "")
    if motiv:
        raise ValueError(motiv)
    if c["expira"] and ref > c["expira"]:
        raise ValueError(f"taxarea inversă pentru lit. {c['lit']}) a expirat la {c['expira']} - regim normal")
    if c["prag"] and Decimal(str(valoare_fara_tva)) < c["prag"]:
        raise ValueError(f"sub pragul de {bani(c['prag'], 'lei')}/factura (lit. {c['lit']}) - regim normal cu TVA")
    return True, f"taxare inversă - art. 331 alin. (2) lit. {c['lit']}) Cod fiscal"

def tva_beneficiar(valoare_fara_tva, cota=None):
    """TVA simultan colectata si deductibila la beneficiar: 4426 = 4427."""
    if cota is None:
        raise ValueError("Cota de TVA nu s-a dat. Nu se folosește o valoare implicită: o cotă scrisă în cod se rupe tăcut de lege la prima schimbare, iar o operațiune veche are altă cotă decât una de azi. Declară cota operațiunii.")
    v = Decimal(str(valoare_fara_tva))
    if v <= 0:
        raise ValueError("Valoarea introdusă e invalidă (trebuie un număr pozitiv).")
    return (v * Decimal(str(cota)) / 100).quantize(B, rounding=ROUND_HALF_UP)
