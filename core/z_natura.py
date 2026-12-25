"""[C479] Contul de venit al raportului Z se ia din ce s-a vândut, nu din CAEN și nu din total (OMFP 1802/2014, pct. 435 și 594).

Bonul Z poartă numai totaluri pe cote: natura o spune omul pe raport (mărfuri, servicii, produse proprii) sau o defalcă pe cote."""
from decimal import Decimal as D, ROUND_HALF_UP

from core import erori as _erori
from core import tva_calcul

CONTURI = {"marfuri": "707", "servicii": "704", "produse": "701"}
_BAN = D("0.01")


def la_cotele_zilei(defalcare, redusa, standard):
    """Ecranul numește cotele 11 și 21; raportul le poartă pe cele de la data lui (CF art. 291), deci defalcarea se citește la fel."""
    cote = {D("11"): redusa, D("21"): standard}
    linii = []
    for r in defalcare or []:
        try:
            cota = suma_lei(r["cota"])
        except (KeyError, TypeError, ArithmeticError):
            raise _erori.CerereGresita("Defalcarea cere felul vânzării, cota și suma.")
        linii.append({**r, "cota": cote.get(cota, cota)})
    return linii


def cu_scutite(pe_cote, incasat):
    """Completează cota zero după reconcilierea cu operațiunile scutite din antet."""
    diferenta = D(str(incasat)) - sum((D(str(v)) for _, v, _t in pe_cote), D("0"))
    if diferenta < 0:
        raise _erori.CerereGresita("Încasările din fișier sunt mai mici cu %s lei decât vânzările pe cote, deci vânzarea nu se poate defalca pe feluri." % -diferenta)
    if not diferenta:
        return list(pe_cote)
    zero = [i for i, (c, _v, _t) in enumerate(pe_cote) if str(c).replace("0", "").strip(".") == ""]
    if not zero:
        return list(pe_cote) + [("0", diferenta, D("0"))]
    return [(c, D(str(v)) + diferenta, t) if i == zero[0] else (c, v, t) for i, (c, v, t) in enumerate(pe_cote)]


def suma_lei(valoare):
    try:
        suma = D(str(valoare))
        if suma.is_finite() and suma >= 0 and suma == suma.quantize(_BAN, rounding=ROUND_HALF_UP):
            return suma
    except (ValueError, ArithmeticError):
        pass
    raise _erori.CerereGresita("Sumele raportului Z trebuie să fie pozitive sau zero, cu cel mult doi zecimali.")


def cote_amef(raport, incasat, bacsis, mixt):
    """Confruntă antetul, plățile și liniile înainte de a scrie detaliul pe cote."""
    from datetime import date
    from core import common

    brut = suma_lei(raport["total"])
    scutit = suma_lei(raport["scutite"])
    if suma_lei(raport["alte_taxe"]):
        raise _erori.CerereGresita("Fișierul include alte taxe. Verifică defalcarea înainte de a înregistra raportul.")
    vanzari = incasat - bacsis
    if brut not in (vanzari, incasat):
        raise _erori.CerereGresita("Totalul din antetul AMEF nu corespunde încasărilor și bacșișului declarat.")
    grupate = {}
    for rand in raport["cote"]:
        suma, tva = suma_lei(rand["valoare"]), suma_lei(rand["tva"])
        if not suma and not tva:
            continue
        if tva > suma:
            raise _erori.CerereGresita("TVA depășește valoarea rândului AMEF.")
        cota = rand["cota"]
        if cota in (None, ""):
            admise, _ = common.cote_tva_in_vigoare(date.fromisoformat(raport["data"]))
            posibile = [c for c in admise or () if tva_calcul.tva_din_total(suma, c) == tva]
            if mixt or len(posibile) != 1:
                raise _erori.CerereGresita("Lipsește cota de TVA a unui rând AMEF. Verifică raportul sau tastează-l pe cote.")
            cota = posibile[0]
        cota = suma_lei(cota)
        if cota > 100 or (not cota and tva):
            raise _erori.CerereGresita("Cota și TVA de pe rândul AMEF sunt incompatibile.")
        v, t = grupate.get(cota, (D(0), D(0)))
        grupate[cota] = (v + suma, t + tva)
    linii = [(c, v, t) for c, (v, t) in grupate.items()]
    if sum((t for _, _, t in linii), D(0)) != suma_lei(raport["total_tva"]):
        raise _erori.CerereGresita("TVA din antetul AMEF diferă de suma TVA pe cote.")
    lipsa = vanzari - sum((v for _, v, _ in linii), D(0))
    zero = grupate.get(D(0), (D(0), D(0)))[0]
    if lipsa < 0 or ((lipsa or scutit) and lipsa + zero != scutit):
        raise _erori.CerereGresita("Vânzările pe cote și operațiunile fără TVA declarate în fișier nu justifică încasările.")
    return cu_scutite(linii, vanzari)


def repartizeaza(pe_cote, natura, defalcare, implicit):
    """`pe_cote`: [(cota, total cu TVA, TVA)] ale raportului. Întoarce porțiile [(cont, total cu TVA, TVA)], în ordinea conturilor;
    suma totalurilor și a TVA-ului porțiilor este exact cea a raportului. Fără alegere rămâne contul `implicit`."""
    natura = str(natura or "").strip()
    if not isinstance(defalcare or [], list):
        raise _erori.CerereGresita("Defalcarea trebuie să fie o listă de sume pe cotă și fel.")
    if natura and natura != "mixt" and natura not in CONTURI:
        raise _erori.CerereGresita("Alege ce s-a vândut: mărfuri, servicii, produse proprii sau mai multe feluri.")
    pe_cote = [(c, D(str(v)).quantize(_BAN, ROUND_HALF_UP), D(str(t))) for c, v, t in pe_cote if v or t]
    if natura != "mixt":
        if defalcare:
            raise _erori.CerereGresita("Defalcarea se trimite numai la «Mai multe feluri».")
        cont = CONTURI.get(natura, implicit)
        if not cont:
            raise _erori.CerereGresita("Alege ce s-a vândut sau configurează contul de venit în Date firmă.")
        if implicit and natura and implicit.split(".")[0] == cont:
            cont = implicit
        return [(cont, sum((v for _, v, _t in pe_cote), D("0")), sum((t for _, _v, t in pe_cote), D("0")))]
    try:
        pe_cote = [(D(str(c)), v, t) for c, v, t in pe_cote]
    except ArithmeticError:
        raise _erori.CerereGresita("Fișierul casei nu arată cota de TVA a unei sume, deci vânzarea nu se poate defalca pe feluri. Alege un singur fel sau tastează raportul.")
    parti = {}
    for r in defalcare or []:
        try:
            fel, cota, suma = r["natura"], suma_lei(r["cota"]), suma_lei(r["suma"])
            cont = CONTURI[fel]
            if implicit and implicit.split(".")[0] == cont:
                cont = implicit
        except (KeyError, TypeError, ArithmeticError):
            raise _erori.CerereGresita("Defalcarea cere felul vânzării, cota și suma.")
        if suma:
            parti.setdefault(cota, []).append((cont, suma))
    totaluri = {}
    for cota, total, tva in pe_cote:
        felii = parti.pop(cota, [])
        dat = sum((s for _, s in felii), D("0"))
        if dat != total:
            raise _erori.CerereGresita("La cota %s%% defalcarea pe feluri dă %s lei, iar raportul Z are %s lei." % (cota.normalize(), dat, total))
        brut_cumulat = tva_cumulat = D(0)
        for cont, suma in felii:
            brut_cumulat += suma
            cota_cumulata = (tva * brut_cumulat / total).quantize(_BAN, ROUND_HALF_UP)
            parte = cota_cumulata - tva_cumulat
            tva_cumulat = cota_cumulata
            v, t = totaluri.get(cont, (D("0"), D("0")))
            totaluri[cont] = (v + suma, t + parte)
    if parti:
        raise _erori.CerereGresita("Defalcarea are sume pe o cotă care nu e pe raportul Z.")
    return [(cont, v, t) for cont, (v, t) in sorted(totaluri.items(), reverse=True)]


def incasari_pe_conturi(portii, incasari):
    """`incasari`: [(cont de trezorerie, suma)] ale vânzărilor. Întoarce [(debit, credit, suma)]; fiecare cont de venit primește cât
    are în porția lui. Suma încasărilor trebuie să coincidă cu suma porțiilor."""
    incasari = [(cont, suma_lei(suma)) for cont, suma in incasari]
    if sum(s for _, s in incasari) != sum(s for _, s, _ in portii):
        raise _erori.CerereGresita("Încasările diferă de vânzările repartizate pe conturi.")
    linii = []
    i, ramas = 0, D(str(portii[0][1])) if portii else D("0")
    for trez, suma in incasari:
        suma = D(str(suma))
        while suma > 0:
            ultim = i == len(portii) - 1
            parte = suma if ultim else min(suma, ramas)
            if parte:
                linii.append((trez, portii[i][0], parte))
            suma -= parte
            ramas -= parte
            if not ultim and ramas <= 0:
                i += 1
                ramas = D(str(portii[i][1]))
    return linii
