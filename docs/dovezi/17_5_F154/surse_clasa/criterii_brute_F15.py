"""Condiții elementare aplicate de cititor fiecărui control din recensământul poziției."""
import math
from decimal import Decimal
from numara_clase_17_5_F15 import require

# În fiecare tuplu: câmpul observat, operația, operandul fix sau numele celuilalt câmp brut.
# Diferența dintre referința operației (server/DS/câmp sursă) și UI este măsurată în aceeași stare.
CRITERII = {
    "motiv_ascuns": (("afisat", "egal", True), ("id_actiune_explicitata", "camp", "id_actiune"),
                     ("text_lizibil", "nevid", None), ("zona_observata", "camp", "zona_controlului")),
    "inactiv_fara_motiv": (("text_sau_metadate_motiv", "nevid", None),),
    "inactiv_cu_efect": (("cereri_de_scriere", "egal", 0), ("navigari", "egal", 0)),
    "obligatorii_neconcordante": (("obligatoriu_ui", "camp", "obligatoriu_contract"),
                                  ("eticheta_in_motiv", "camp", "lipseste_din_operatie")),
    "activare_gresita": (("activ_ui", "camp", "operatie_eligibila"),),
    "salvare_neschimbata": (("numar_scrieri_fara_schimbare", "egal", 0), ("activ_dupa_revenire", "egal", False)),
    "efect_gresit": (("identitate_raspuns", "camp", "identitate_gest"), ("efect_observat", "camp", "efect_contract")),
    "efect_acoperit": (("depășire_x_px", "max", 1), ("depășire_y_px", "max", 1), ("hit_in_tinta", "egal", True)),
    "semn_dupa_redesenare": (("semne_in_titlu", "egal", 1), ("semne_dupa_redesenare", "egal", 1)),
    "destinatie_ajutor": (("status_http", "egal", 200), ("ids_deschise", "tinta", "ids_ajutor"),
                          ("corp_deschis_sha256", "camp", "corp_catalog_sha256")),
    "ierarhie_gresita": (("principale_in_bara", "numar_principal", None), ("principale_in_corp_nepermise", "egal", 0)),
    "actiune_secundara_promovata": (("principale_secundare_in_contract", "egal", 0),),
    "semantica_gresita": (("butoane_imbricate", "egal", 0), ("rol_observat", "camp", "rol_dupa_efect")),
    "activare_incorecta": (("operatii_la_clic", "camp", "operatii_contract"), ("operatii_la_tasta", "camp", "operatii_contract")),
    "actiuni_lipsa": (("accesibil", "egal", True),),
    "cadrare_gresita": (("taiat_x_px", "max", 1), ("taiat_y_px", "max", 1), ("hit_in_tinta", "egal", True),
                        ("latime_coloana_date", "coloana", None)),
    "derulare_exterioara": (("scrollWidth_minus_clientWidth", "max", 1),),
    "revenire_gresita": (("id_dupa", "camp", "id_destinatie_istoric"), ("stare_dupa", "camp", "stare_asteptata_inainte")),
    "identitate_gresita": (("entitate_antet", "camp", "entitate_ceruta"), ("titlu", "camp", "titlu_destinatie")),
    "text_gresit": (("text_interfata", "camp", "text_dictionar_sau_document"),),
    "suma_gresita": (("text_suma", "bani", None),),
    "redesenare_gresita": (("motive_in_bara", "egal", 1), ("ajutor_dupa", "camp", "ajutor_inainte")),
}


def abateri_din_fapte(key, raw, target):
    require(isinstance(raw, dict) and isinstance(raw.get("selector_univers"), str) and raw["selector_univers"].strip(),
            "Lipsește suprafața examinată " + key)
    items = raw["elemente"]
    require(isinstance(items, dict), "Lipsesc observațiile individuale " + key)
    failures = []
    for ident, facts in items.items():
        require(isinstance(facts, dict) and isinstance(facts.get("sursa"), str) and facts["sursa"].strip(),
                "Origine brută lipsă " + key)
        valid = True
        for field, mode, operand in CRITERII[key]:
            v = facts[field]
            if mode == "egal":
                good = type(v) is type(operand) and v == operand
            elif mode == "camp":
                other = facts[operand]
                require(other is not None and type(other) in (str, bool, int)
                        and (not isinstance(other, str) or other.strip()), "Referință lipsă " + operand)
                good = type(v) is type(other) and v == other
            elif mode == "nevid":
                require(isinstance(v, str), "Text nemăsurat")
                good = bool(v.strip())
            elif mode == "max":
                require(type(v) in (int, float) and math.isfinite(v), "Geometrie nemăsurată")
                good = v <= operand
            elif mode == "tinta":
                good = isinstance(v, str) and v == target[operand]
            elif mode == "numar_principal":
                # Stările speciale se identifică prin temei nominal, inclusiv confirmările DS.
                n = 0 if "exceptie_ds" in target else 1
                good = type(v) is int and v == n
            elif mode == "coloana":
                require(facts["tip_tinta"] in ("date","indicator","control","rand-card","text","actiune"), "Tip țintă A8")
                require(type(v) in (float,int) and math.isfinite(v) and v >= 0, "Lățime nemăsurată")
                good = facts["tip_tinta"] != "date" or v >= 40
            elif mode == "bani":
                amount = Decimal(str(facts["valoare_document"]))
                require(amount.is_finite() and isinstance(v,str) and isinstance(facts["unitate"],str), "Sumă nemăsurată")
                correct = format(amount, ",.2f").translate(str.maketrans({",":".",".":",","-":"−"}))
                good = v.replace("\u00a0"," ").strip() == (correct+" "+facts["unitate"]).strip()
            else:
                raise ValueError("Operator necunoscut " + mode)
            valid = valid and good
        if not valid:
            failures.append(ident)
    return set(failures)
