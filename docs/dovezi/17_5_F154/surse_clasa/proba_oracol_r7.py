"""Calibrări ale etalonului r7. Datele generate aici sunt exclusiv cazuri de probă."""
import copy
import sys
from pathlib import Path
from criterii_brute_F15 import CRITERII
from oracol_pilot_r7 import contract, prescribed, valid_rule


def example(key, target, bad=False):
    facts = {"sursa":"DOM / contract în calibrare"}
    for index,(field, mode, operand) in enumerate(CRITERII[key]):
        if mode == "egal": v = operand
        elif mode == "camp":
            v = "martor"
            facts[operand] = v
        elif mode == "nevid": v = "motiv"
        elif mode == "max": v = 0
        elif mode == "tinta": v = target[operand]
        elif mode == "numar_principal": v = 0 if "exceptie_ds" in target else 1
        elif mode == "coloana":
            v = 41
            facts["tip_tinta"] = "date"
        elif mode == "bani":
            v = "−1.234,56 lei"
            facts.update(valoare_document="-1234.56", unitate="lei")
        if bad and index == 0:
            v = (not v if type(v) is bool else v+7 if isinstance(v,int) else "" if mode=="nevid" else "eroare")
        facts[field] = v
    return {"selector_univers":"suprafață de probă", "elemente":{"martor":facts}}


def sample(spec, pos, rule):
    if rule in pos["exceptii"]:
        return {"verdict":"NEAPLICABIL","temei":pos["exceptii"][rule],
                "sursa_contract":"contract_pilot_17_5_F15.txt#" + rule,"conditie_observata":"martor nominal"}
    obj = {"verdict":"TRECE", "masuri":[]}
    for key, (op, target, counted) in prescribed(spec, pos, rule).items():
        trace = {"subregula":key,"regula":rule,"gest":"gest recunoscut","sha256_traseu":"sha-traseu",
                 "observatie_bruta":{"element":"martor al calibrării"},"valoare":target}
        if counted:
            trace.update(controale_examinate=["martor"],abateri=[], observatie_bruta=example(key,pos["tinte"].get(rule,{})))
        else:
            if key == "ids_ajutor": raw = {"selector_titlu":"h2", "ids_dupa_clic":target.split(",")}
            elif key in ("principal","numar_primare"): raw = {"selector_bara":"footer", "etichete_primare_in_bara":[target] if key=="principal" else []}
            elif key == "entitate": raw = {"selector_antet":"header", "text_entitate_antet":target}
            elif key == "continua_activ": raw = {"disabled":not target, "aria_disabled":False}
            trace["observatie_bruta"] = raw
        obj["masuri"].append({"cheie":key, "op":op,"asteptat":target,"observat":target,
                             "selector_sau_gest":"gest recunoscut","sursa_asteptarii":"contract_pilot_17_5_F15.txt#"+rule,
                             "trace":trace})
    return obj


def check(obj, spec, pos, rule):
    valid_rule(obj, spec, pos, rule, "sha-traseu", lambda b:b["trace"])


def refuse(obj, spec, pos, rule):
    try:
        check(obj, spec, pos, rule)
    except (ValueError, KeyError, TypeError):
        return
    raise AssertionError("Acceptare falsă " + rule + " " + str(obj)[:100])


def main():
    spec, routes = contract()
    seen = red = 0
    states = {}
    for key, pos in spec["pozitii"].items():
        states[pos["stare"]] = states.get(pos["stare"], 0) + 1
        for rule in spec["reguli"]:
            obj = sample(spec, pos, rule)
            check(obj, spec, pos, rule)
            seen += 1
            if rule not in pos["exceptii"]:
                b = obj["masuri"][0]
                b["observat"] = 1
                b["trace"]["valoare"] = 1
                b["trace"]["abateri"] = ["martor"]
                b["trace"]["observatie_bruta"] = example(b["cheie"], pos["tinte"].get(rule,{}), bad=True)
                obj["verdict"] = "PICĂ"
                check(obj, spec, pos, rule)
                obj["verdict"] = "TRECE"
                refuse(obj, spec, pos, rule)
                red += 1
    print(len(routes), "trasee;", len(spec["pozitii"]), "poziții;",seen,"cazuri admise;",red,"abateri numărate și tot atâtea verdicte false refuzate;", states)
    pos = spec["pozitii"]["catalog_superadmin_panou_admin_analytics|603x590"]
    assert pos["tinte"]["A5"]["ids_ajutor"] == "F289"
    def variant(name, change):
        obj = sample(spec, pos, "A5")
        change(obj)
        refuse(obj, spec, pos, "A5")
        print("REFUZ", name)
    def first(k, v):
        return lambda o:o["masuri"][0].update({k:v})
    def trace(k, v):
        return lambda o:o["masuri"][0]["trace"].update({k:v})
    variant("subregulă străină", first("cheie","aleasă_de_candidat"))
    variant("operator schimbat",first("op","cel_putin"))
    variant("valoare slăbită",first("asteptat",1))
    variant("bool drept întreg",first("asteptat",False))
    variant("sursă diferită",first("sursa_asteptarii","codul candidatului"))
    variant("subregulă omisă",lambda o:o["masuri"].pop())
    variant("subregulă în plus",lambda o:o["masuri"].append(copy.deepcopy(o["masuri"][0])))
    variant("subregulă duplicată",lambda o:o["masuri"].__setitem__(1,o["masuri"][0]))
    variant("NA autoatribuit",lambda o:o.update(verdict="NEAPLICABIL"))
    variant("NEEXECUTAT",lambda o:o.update(verdict="NEEXECUTAT"))
    variant("alt RAW",trace("sha256_traseu","alte date"))
    variant("dovadă absentă",trace("observatie_bruta",{}))
    variant("recensământ gol",trace("controale_examinate",[]))
    variant("control străin",trace("abateri",["străin"]))
    variant("control duplicat",trace("controale_examinate",["martor","martor"]))
    variant("diferență fără abatere",trace("valoare",1))
    variant("F289 înlocuit cu F291",lambda o:o["masuri"][-1].update(asteptat="F291",observat="F291"))
    variant("verdict verde contrazis de DOM brut",trace("observatie_bruta",example("semn_dupa_redesenare",{},bad=True)))
    print("TRECE")


if __name__ == "__main__":
    main()
