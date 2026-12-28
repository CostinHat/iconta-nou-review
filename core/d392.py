# -*- coding: utf-8 -*-
"""core/d392.py — D392A / D392B, declarația informativă anuală a firmelor cu cifra de afaceri sub 300.000 lei. [17.5-Z25, AC1043]

Temeiul: Codul fiscal art. 324 alin. (4) (392A, firma înregistrată în scopuri de TVA la 31 decembrie) și alin. (5) (392B, firma neînregistrată);
formularele: OPANAF 522/2016, anexele 1 și 2. Pragul din lege e 300.000 lei (OG 6/2020 art. I pct. 13); instrucțiunile din 2016 spun încă 220.000,
iar legea are întâietate. Termen: 25 februarie a anului următor. Depunerea a fost suspendată până la 31.12.2026 (OUG 115/2023 art. LXII).

Sumele vin din aceleași documente ca D394: facturile emise și primite, rapoartele Z și chitanțele de vânzare; partenerul e «înregistrat» după
statutul înghețat pe factură (`d394.clasifica_partener`). Numai operațiunile din țară: partenerii străini rămân în afară. Contabilul poate scrie
altă sumă pe oricare rând; ce scrie el se folosește, iar diferența se spune. Structura XML: D392Validator (declaratie:v1), un singur element plat."""
import datetime as _dt
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP

from core import d394 as _d4, sume_lei as _sl
from core import repo_d394 as _repo
from core.d393 import _cif, _esc
from core.pdf_util import bani

DENUMIRE_OFICIALA = "Declarație informativă privind livrările de bunuri, prestările de servicii și achizițiile efectuate în an (392A / 392B)"
NS = "mfp:anaf:dgti:d392:declaratie:v1"
PLAFON = Decimal("300000")
#: probat pe validator: 1 = 392A, 2 = 392B; suma de control = cifra de afaceri (DUK regula R30)
TIP_XML = {"A": 1, "B": 2}
SUME_A = ("val1_L", "tva1_L", "val2_L", "tva2_L")
SUME_B = ("val1_L", "val2_L", "val1_A", "tva1_A", "val2_A")
ETICHETE = {"cifra_afaceri": "cifra de afaceri", "val1_L": "livrări către persoane înregistrate în scopuri de TVA",
            "tva1_L": "TVA la livrările către persoane înregistrate", "val2_L": "livrări către persoane neînregistrate",
            "tva2_L": "TVA la livrările către persoane neînregistrate", "val1_A": "achiziții de la persoane înregistrate",
            "tva1_A": "TVA la achizițiile de la persoane înregistrate", "val2_A": "achiziții de la persoane neînregistrate"}


@dataclass
class Rezultat392:
    an: int
    tip: str
    sume: dict
    total_plata_a: int = 0
    avertismente: list = field(default_factory=list)
    sinteza: list = field(default_factory=list)      # sumele declarate, pentru rezumatul de pe ecran


def _lei(x):
    return int(Decimal(x).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pull(conn, schema, perioada):
    """{prof, inregistrat, sume, documente}: sumele anului, din documentele aplicației."""
    import psycopg2.extras as _E
    from core import facturi_api, vector_fiscal_perioade as _v
    an = int(perioada.an)
    inceput, sfarsit = "%d-01-01" % an, "%d-01-01" % (an + 1)
    s = {k: Decimal(0) for k in ETICHETE}
    doc = {"facturi": 0, "straine": 0, "rapoarte_z": 0, "chitante": 0}
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        _repo.select_firma_profil(cur)
        prof = dict(cur.fetchone() or {})
        ultima = _dt.date(an, 12, 31)
        intervale = _v.intervale_tva(cur, schema)
        inregistrat = (any(a <= ultima and (b is None or ultima < b) for a, b in intervale) if intervale else bool(prof.get("platitor_tva")))
        for r in _repo.select_facturi(cur, inceput, sfarsit):
            tip, _cui = _d4.clasifica_partener(r["tert_cui"] or r["c_cui"] or "", r["tert_platitor_tva"])
            if tip == _d4.P_INVALID:
                raise ValueError("D392 nu se poate genera: codul fiscal «%s» de pe factura %s nu e valid. Corectează-l pe factură." % (r["tert_cui"], r.get("numar")))
            if tip in (_d4.P_UE, _d4.P_NONUE):
                doc["straine"] += 1
                continue
            try:
                total, tva = _sl.antet_lei(r)
            except _sl.LipsaCurs:
                raise ValueError("D392 nu se poate genera: factura %s este în valută și nu are curs. Completează cursul pe factură." % r.get("numar"))
            rand, sens = ("1" if tip == _d4.P_TVA_RO else "2"), ("L" if r["directie"] == "emisa" else "A")
            s["val%s_%s" % (rand, sens)] += total - tva
            if "tva%s_%s" % (rand, sens) in s:
                s["tva%s_%s" % (rand, sens)] += tva
            elif tva:                          # furnizorul e trecut ca neînregistrat, dar documentul are TVA: suma plătită intră întreagă
                s["val2_A"] += tva
            doc["facturi"] += 1
        # vânzările cu bon: rapoartele Z, fără facturile emise pe baza unui bon (sunt deja mai sus)
        cu_amanuntul = Decimal(0)
        baze_z = {}
        for z in _d4._pull_rapoarte_z(cur, inceput, sfarsit):
            doc["rapoarte_z"] += 1
            if not z["cote"]:
                raise ValueError("D392: raportul Z %s nu are defalcarea pe cote." % z["numar"])
            for _cota, baza, tva in z["cote"]:
                cheie = (str(z["data"])[:7], int(_cota))
                baze_z[cheie] = baze_z.get(cheie, Decimal(0)) + Decimal(baza)
                cu_amanuntul += Decimal(baza); s["val2_L"] += Decimal(baza); s["tva2_L"] += Decimal(tva or 0)
        for f in _d4._pull_facturi_din_bon(cur, inceput, sfarsit):
            if f.get("fara_curs") or not f["cote"]:
                raise ValueError("D392: factura %s, emisă pe bon: verifică încadrarea TVA și cursul." % f["numar"])   # [17.5-Z25, C507] numărul facturii, nu o cantitate
            for cota, (baza, tva) in f["cote"].items():
                cheie = (str(f["data"])[:7], int(cota))
                if cheie not in baze_z:
                    raise ValueError("D392: lipsește raportul Z validat cu cota %s%% în luna %s pentru factura %s." %
                                     (cota, cheie[0], f["numar"]))
                baze_z[cheie] -= baza
                cu_amanuntul -= baza; s["val2_L"] -= baza; s["tva2_L"] -= tva
        for (luna, cota), ramas in baze_z.items():
            if ramas <= -1:          # sub un leu e rotunjirea dintre baza de pe bon și liniile facturii; declarația e în lei întregi
                raise ValueError("D392: baza rămasă în rapoartele Z este negativă în luna %s la cota %s%%. Verifică bonurile și facturile." %
                                 (luna, cota))
        for c in _repo.select_chitante_fara_factura(cur, inceput, sfarsit):
            if c["cota_tva"] is None:
                continue                      # încasare de creanță, nu vânzare
            baza = (Decimal(c["suma"]) * 100 / (100 + Decimal(c["cota_tva"]))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            doc["chitante"] += 1
            cu_amanuntul += baza; s["val2_L"] += baza; s["tva2_L"] += Decimal(c["suma"]) - baza
        s["cifra_afaceri"] = facturi_api.cifra_afaceri_scutire(cur, ultima) + cu_amanuntul
        preluata = facturi_api.cifra_afaceri_preluata(cur, ultima)
        if preluata:
            s["cifra_afaceri"] += preluata[0]
            doc["preluata_la"] = preluata[1]
    return {"prof": prof, "inregistrat": inregistrat, "sume": s, "documente": doc}


def calcul_d392(date, manual):
    """(tipul formularului, sumele în lei întregi, avertismentele). Suma scrisă de contabil câștigă, iar diferența se spune."""
    tip = "A" if date["inregistrat"] else "B"
    sume, av = {}, []
    for k in ("cifra_afaceri",) + (SUME_A if tip == "A" else SUME_B):
        calc, scris = _lei(date["sume"][k]), manual.get(k)
        if str(scris if scris is not None else "").strip():
            try:
                sume[k] = _lei(Decimal(str(scris).replace(" ", "").replace(",", ".")))
            except ArithmeticError:
                raise ValueError("D392 nu se poate genera: suma de la «%s» nu e un număr." % ETICHETE[k])
            if sume[k] != calc:
                av.append("%s: ai scris %s, din documente rezultă %s." % (ETICHETE[k][0].upper() + ETICHETE[k][1:], bani(sume[k], "lei"), bani(calc, "lei")))
        else:
            sume[k] = calc
    if date["documente"].get("preluata_la"):
        av.append("Firma a fost preluată în cursul anului: documentele dinaintea preluării nu sunt în aplicație. Completează sumele întregului an.")
    if date["documente"]["straine"]:
        av.append("Operațiunile cu parteneri străini nu intră în declarație: %d." % date["documente"]["straine"])
    return tip, sume, av


def erori_generare(prof, manual, tip, sume):
    er = []
    if not (2 <= len(_cif(manual.get("cif"))) <= 10):
        er.append("CUI-ul firmei lipsește sau nu e valid.")
    for k, et in (("cod_CAEN", "codul CAEN principal"), ("nume1", "denumirea firmei"), ("adresa1", "adresa firmei"), ("nume_declarant", "numele declarantului"),
                  ("prenume_declarant", "prenumele declarantului"), ("functia_declarant", "funcția declarantului")):
        if not str(manual.get(k) or "").strip():
            er.append("Lipsește %s." % et)
    if sume["cifra_afaceri"] >= PLAFON:
        er.append("Cifra de afaceri este %s. D392 se depune numai sub %s (Codul fiscal, art. 324 alin. (4) și (5))." % (bani(sume["cifra_afaceri"], "lei"), bani(PLAFON, "lei")))
    if any(v < 0 for v in sume.values()):
        er.append("Un total este negativ. Verifică stornările anului și scrie suma corectă.")
    operatii = [v for k, v in sume.items() if k.startswith("val")]
    if not any(operatii):
        er.append("Firma nu are livrări%s în țară în anul ales, deci D392%s nu se depune." % ("" if tip == "A" else " sau achiziții", tip))
    return er


def build_xml(an, manual, tip, sume):
    camp = lambda k, lim: '%s="%s"' % (k, _esc(manual.get(k), lim))   # noqa: E731
    a = ['an="%d"' % an, 'luna="12"', 'd_rec="%s"' % (_cif(manual.get("d_rec")) or "0"), 'tip_AB="%d"' % TIP_XML[tip], camp("nume_declarant", 75),
         camp("prenume_declarant", 75), camp("functia_declarant", 75), 'totalPlata_A="%d"' % suma_control(sume), 'cif="%s"' % _cif(manual.get("cif")),
         'cod_CAEN="%s"' % _cif(manual.get("cod_CAEN")), camp("nume1", 200), camp("adresa1", 200)]
    a += [camp(k, lim) for k, lim in (("telefon1", 15), ("email1", 250)) if str(manual.get(k) or "").strip()]
    a += ['%s="%d"' % (k, v) for k, v in sume.items()]
    return '<?xml version="1.0" encoding="UTF-8"?>\n<d392 xmlns="%s" %s/>\n' % (NS, " ".join(a))


def suma_control(sume):
    return sume["cifra_afaceri"]


def genereaza(conn, schema, perioada, manual=None):
    manual, an = dict(manual or {}), int(perioada.an)
    date = pull(conn, schema, perioada)
    tip, sume, av = calcul_d392(date, manual)
    er = erori_generare(date["prof"], manual, tip, sume)
    if er:
        raise ValueError("D392 nu se poate genera: " + " ".join(er))
    fel = ("înregistrată" if tip == "A" else "neînregistrată", an)
    sinteza = ["Formularul 392%s: firma era %s în scopuri de TVA la 31.12.%d." % ((tip,) + fel)]
    sinteza += ["%s: %s." % (ETICHETE[k][0].upper() + ETICHETE[k][1:], bani(v, "lei")) for k, v in sume.items()]
    return build_xml(an, manual, tip, sume), Rezultat392(sinteza=sinteza, an=an, tip=tip, sume=sume, total_plata_a=suma_control(sume), avertismente=av)
