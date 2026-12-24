"""Contracte speciale în D112. Structura 07/2026, secțiunile A/B și E3."""
from collections import defaultdict
from decimal import Decimal
from lxml import etree as ET

from core import contracte_speciale as cs
from core.pdf_util import data_ro


def include(calc, contracte, cota_cam):
    from core.d112 import AsiguratD112, _d112int, _nzl
    pe_cnp = defaultdict(list)
    for r in contracte:
        pe_cnp[r["cnp"]].append(r)
    cim = {s["cnp"]: i for i, s in enumerate(calc.asigurati_xml)}
    res, h = calc.rezultat, calc.antet
    oblig = {o.cod_oblig: o for o in res.obligatii}
    h.update(n_somaj_special=0, n_ci_special=0, n_cas_special=0)
    for cnp, note in pe_cnp.items():
        ref = note[0]
        if any((r["nume"].casefold(),r["prenume"].casefold()) !=
               (ref["nume"].casefold(),ref["prenume"].casefold()) for r in note):
            raise ValueError("D112: același CNP are nume diferite în operațiunile speciale. Verifică persoana.")
        if sum(s["cnp"] == cnp for s in calc.asigurati_xml) > 1:
            raise ValueError("D112: CNP-ul contractului special figurează în mai multe fișe salariale. Verifică identitatea.")
        tipuri = defaultdict(list)
        for r in note:
            tipuri[r["fel"]].append(r)
        if "zilier" in tipuri and (len(tipuri)>1 or cnp in cim):
            raise ValueError("D112: zilierul se declară exclusiv în secțiunea A. Verifică raporturile simultane ale persoanei.")
        rap = []
        for fel, plati in tipuri.items():
            r = min(plati, key=lambda p:p["data_intrare"]).copy()
            if any((p["nume"].casefold(),p["prenume"].casefold(),p["casa_sn"],p["norma"],p["pensionar"]) !=
                   (r["nume"].casefold(),r["prenume"].casefold(),r["casa_sn"],r["norma"],r["pensionar"]) for p in plati):
                raise ValueError("D112: date diferite ale aceleiași persoane în notele de contract special. Verifică fișele.")
            brut = sum(p["brut"] for p in plati)
            v = cs.nota(brut, fel, la_data=r["data"])
            cam = fel in ("mandat","director")
            # Zilele și orele sunt ale prestației remunerate de fiecare notă.
            r.update(tip=cs.TIP_D112[fel], brut=_d112int(brut), cas=int(v["cas"]), cass=int(v["cass"]),
                     imp=int(v["impozit"]), baza_cam=_d112int(brut) if cam else 0,
                     zile=sum(p["zile"] for p in plati), ore=sum(p["ore"] for p in plati))
            if r["zile"] > (25 if fel == "zilier" else _nzl(res.an,res.luna)):
                raise ValueError("D112: zilele însumate ale prestațiilor depășesc luna. Verifică notele.")
            rap.append(r)
            h["c1_11"] += r["brut"]
            h["sum_baza_cam"] += r["baza_cam"]
            for cod, k in (("602","imp"),("412","cas"),("432","cass")):
                oblig[cod].datorat += r[k]
        ref = rap[0]
        if cnp in cim:
            index = cim[cnp]
            s = calc.asigurati_xml[index]
            if (s["nume"].casefold(), s["prenume"].casefold()) != (ref["nume"].casefold(),ref["prenume"].casefold()):
                raise ValueError("D112: același CNP are nume diferite în statul de plată și în operațiunile speciale.")
            componenta = res.asigurati[index]
            if s["cas"] == 0:
                h["n_cas_special"] += int(any(r["cas"] for r in rap))
        else:
            componenta = AsiguratD112(ref["nume"]+" "+ref["prenume"],0,0,0,0,0)
            res.asigurati.append(componenta)
            h["n_ci_special"] += int(any(r["baza_cam"] for r in rap))
            h["n_somaj_special"] += int(any(r["baza_cam"] and not r["pensionar"] for r in rap))
            h["n_cas_special"] += int(any(r["cas"] for r in rap))
        for r in rap:
            componenta.brut += r["brut"]
            componenta.baza_cas += r["brut"]
            componenta.cas += r["cas"]
            componenta.cass += r["cass"]
            componenta.impozit += r["imp"]
        calc.contracte[cnp] = rap
    h["cam_total"] = _d112int(Decimal(str(h["sum_baza_cam"])) * Decimal(str(cota_cam)))
    oblig["480"].datorat = h["cam_total"]
    res.total_plata_a = sum(o.datorat for o in res.obligatii)
    from core.pdf_util import bani
    res.sinteza = ["D112 %02d/%s: impozit %s, CAS %s, CASS %s, CAM %s lei." % (
        res.luna, res.an, *(bani(oblig[cod].datorat) for cod in ("602", "412", "432")), bani(h["cam_total"]))]


def _element(tag, **atribute):
    return ET.Element(tag, {k:str(v) for k,v in atribute.items()})


def _plus(e, **atribute):
    for k,v in atribute.items():
        e.set(k, str(int(e.get(k,0)) + v))


def rand_persoana(rap, id_asig=None, xml_cim=None):
    """Un nod de identitate, E2 cumulat și câte un E3 pe raport."""
    r = min(rap, key=lambda x:x["data_intrare"])
    mandat = any(t["baza_cam"] for t in rap)
    a = ET.fromstring(xml_cim.encode()) if xml_cim else _element("asigurat", idAsig=id_asig, cnpAsig=r["cnp"],
        numeAsig=r["nume"], prenAsig=r["prenume"], dataAng=data_ro(r["data_intrare"]),
        casaSn=r["casa_sn"], asigCI=1 if mandat else 2, asigSO=1 if mandat and not r["pensionar"] else 2,
        asigExc=0,Timp_E3=0)
    simplu = xml_cim is None and len(rap)==1
    for r in rap:
        g, cas, cass, imp = (r[k] for k in ("brut","cas","cass","imp"))
        baza_cass = 0 if r["fel"] == "zilier" else g
        cam = r["baza_cam"]
        somaj = cam if not r["pensionar"] else 0
        if simplu:
            a.append(_element("asiguratA", A_1=r["tip"], A_2=int(r["pensionar"]), A_3="N", A_4=r["norma"],
                              A_5=cam,A_6=r["ore"],A_8=r["zile"],A_9=somaj,A_11=baza_cass,A_12=cass,
                              A_13=g,A_14=cas,A_sal1=0,A_sal2=g))
        else:
            b1 = _element("asiguratB1", B1_1=r["tip"], B1_2=int(r["pensionar"]),B1_3="N",B1_4=r["norma"],
                          B1_5=cam,B1_6=r["ore"],B1_10=somaj,B1_15=r["zile"],B1_sal1=0,B1_sal2=g)
            a.insert(len(a.findall("asiguratB1")), b1)
            for tag in ("asiguratB2", "asiguratB4"):
                if a.find(tag) is None:
                    a.append(_element(tag))
            b2,b4 = a.find("asiguratB2"),a.find("asiguratB4")
            b2.set("B2_2",str(max(int(b2.get("B2_2",0)),r["zile"])))
            b4.set("B4_1",b2.get("B2_2"))
            _plus(b2, B2_5=g)
            _plus(b4, B4_3=somaj, B4_5=baza_cass, B4_6=cass, B4_7=g, B4_8=cas, B4_14=cam)
        e2 = a.find("asiguratE2")
        if e2 is None:
            e2 = _element("asiguratE2")
            e3 = a.find("asiguratE3")
            a.insert(a.index(e3) if e3 is not None else len(a),e2)
        _plus(e2, E2_1=g, E2_2=cas+cass,E2_3=g-cas-cass,E2_4=imp)
        a.append(_element("asiguratE3", E3_1="A" if simplu else "B", E3_2=r["tip"], E3_3=2,E3_4="P",
                          E3_8=g,E3_59=g,E3_9=cas+cass,E3_14=g-cas-cass,E3_15=imp,E3_16=0))
        _plus(a, Timp_E3=imp)
    return ET.tostring(a,encoding="unicode")
