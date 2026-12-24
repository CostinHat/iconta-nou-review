"""[17.5-Z4, AC647] Clasificarea celor 1.492 de aserțiuni cu literal numeric din inventarul livrat (candidati_AC647_17_5_Z4.tsv): fiscală
(constanta din registrul `core.common.COTE` sau regula citată lângă aserțiune, cu data și temeiul) ori nefiscală (sumă / numărătoare /
stare a probei). Nicio aserțiune nu se schimbă. Rulare din rădăcina depozitului:
    ./venv/bin/python docs/dovezi/17_5_Z4/clasifica_AC647.py ~/ghid_incoming/candidati_AC647_17_5_Z4.tsv docs/dovezi/17_5_Z4/clasificare_AC647.tsv
"""
import csv
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation

sys.path.insert(0, ".")
from core.common import COTE          # noqa: E402
from core.ceas_proba import DATA_REF  # noqa: E402

#: cuvântul din expresie -> cheile registrului pe care le poate numi (constantele citite indirect, prin nume)
CUVINTE = [
    (r"tva|\bcote\b", ("tva_standard", "tva_redusa", "tva_redusa_9", "tva_redusa_5")),
    (r"\bcass\b", ("cass",)), (r"\bcas\b", ("cas",)), (r"\bcam\b", ("cam",)),
    (r"micro", ("impozit_micro",)), (r"profit", ("impozit_profit",)), (r"dividend", ("impozit_dividend", "impozit_dividend_pj")),
    (r"salariu_minim|salariul_minim|sal_min", ("salariu_minim",)), (r"tichet", ("tichet_masa_plafon",)), (r"cadou", ("plafon_cadou_ocazie",)),
    (r"impozit", ("impozit_venit", "impozit_venit_categorii")),
]
RE_CHEIE = re.compile(r"""(?:cota\(\s*|COTE\[\s*)['"]([\w.]+)['"]""")
RE_DATA = re.compile(r"date\((20\d\d),\s*(\d{1,2}),\s*(\d{1,2})\)")
RE_CITARE = re.compile(r"((?:CF|Cod(?:ul)? fiscal|OUG \d+/\d{4}|Legea \d+/\d{4}|HG \d+/\d{4}|OPANAF \d+/\d{4}|OMFP \d+/\d{4}|Normele[^,;]{0,30})?"
                       r"[\s,]*art\.?\s*\d+(?:\^\d+)?(?:\s*alin\.?\s*\(?\d+\)?)?(?:\s*lit\.?\s*\w\))?)", re.I)
RE_NUMAR = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])")


def versiunea(cheie, la):
    for data_in, valoare, temei in COTE[cheie]:   # registrul ține versiunile de la cea mai nouă
        if date.fromisoformat(str(data_in)) <= la:
            return str(data_in), valoare, temei
    data_in, valoare, temei = COTE[cheie][-1]
    return str(data_in), valoare, temei


def literali(text):
    out = set()
    for m in RE_NUMAR.finditer(text):
        try:
            out.add(Decimal(m.group(1)))
        except InvalidOperation:
            pass
    return out


def fiscal_din_registru(cheie, linie, la_text):
    la = date(*map(int, la_text.groups())) if la_text else DATA_REF
    data_in, valoare, temei = versiunea(cheie, la)
    return {"categorie": "fiscală", "data": "%s (versiunea registrului în vigoare la %s)" % (data_in, la.isoformat()),
            "temei": "%s; registrul core.common.COTE[%r] = %s" % (temei, cheie, valoare),
            "decizie": "păstrată: constanta fiscală e citită din registru, cu data și temeiul versiunii",
            "motiv": "aserțiunea judecă valoarea %r a registrului la data probei; literalul e chiar constanta fiscală" % cheie}


def clasifica(r):
    e, l = r["expresie"], r["linie sursă"]
    la = RE_DATA.search(l)
    m = RE_CHEIE.search(e)
    if m and m.group(1) in COTE:
        return fiscal_din_registru(m.group(1), l, la)
    nums = literali(e)
    for rx, chei in CUVINTE:
        if re.search(rx, e, re.I):
            for cheie in chei:
                vals = {Decimal(str(v)) for _, v, _ in COTE[cheie]}
                if re.search(r"cota|cote|procent|pct|%", e, re.I):   # cota scrisă în procente numai lângă numele ei
                    vals |= {v * 100 for v in vals if v < 1}
                if nums & vals:
                    return fiscal_din_registru(cheie, l, la)
    comentariu = l.split("#", 1)[1] if "#" in l else ""
    rest = l.replace(e, "") if e in l else l
    citari = [c.strip(" ,") for c in RE_CITARE.findall(comentariu or rest) if not re.search(re.escape(c.strip(" ,")), e)]
    if citari:
        zi = date(*map(int, la.groups())) if la else DATA_REF
        return {"categorie": "fiscală", "data": "%s (regula citată, în vigoare la data probei)" % zi.isoformat(),
                "temei": "; ".join(dict.fromkeys(("CF " + c) if c.lower().startswith("art") else c for c in citari)),
                "decizie": "păstrată: rezultatul unei reguli fiscale numite lângă aserțiune",
                "motiv": "literalul e efectul regulii citate (constantă indirectă), pe datele probei"}
    if re.search(r"LIMITA_|PLAFON_RANDURI|MAX_", e):
        return {"categorie": "nefiscală", "data": "", "temei": "",
                "decizie": "păstrată: limită tehnică a aplicației sau a formularului",
                "motiv": "constanta numită e o limită de format (rânduri, pagini, lungime), nu o valoare din lege"}
    if any(re.search(rx, e, re.I) for rx, _ in CUVINTE):
        return {"categorie": "nefiscală", "data": "", "temei": "",
                "decizie": "păstrată: sumă așteptată a calculului pe datele probei",
                "motiv": "literalul e rezultatul calculului pe datele de probă, nu o constantă; cotele din care rezultă se citesc din registru (core.common.COTE)"}
    return {"categorie": "nefiscală", "data": "", "temei": "",
            "decizie": "păstrată: valoare de stare sau de calcul a probei",
            "motiv": "număr de rânduri, cod de răspuns, identificator, sumă sau dată de test: niciun conținut fiscal"}


def main(intrare, iesire):
    with open(intrare, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    coloane = ["cale", "nod", "linie U756", "expresie", "decizie", "motiv", "categorie", "data", "temei", "asertiune_schimbata",
               "junit_mutatie", "junit_candidat"]
    with open(iesire, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=coloane, delimiter="\t")
        w.writeheader()
        for r in rows:
            c = clasifica(r)
            w.writerow({"cale": r["cale"], "nod": r["nod"], "linie U756": r["linie U756"], "expresie": r["expresie"], **c,
                        "asertiune_schimbata": "nu", "junit_mutatie": "", "junit_candidat": ""})
    return rows


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
