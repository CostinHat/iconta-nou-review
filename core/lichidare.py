# -*- coding: utf-8 -*-
"""Lichidare/radiere societate - motor PUR (OMFP 897/2015 + L31/1990 art. 227+
+ L85/2014; impozit pe castigul din lichidare la asociat PF = 10% FIX, impozit final,
CF art.97 alin.(5) - NU regimul dividendelor, care e alin.(7), 16% din 2026).
Etape dupa aprobarea lichidarii:
1. valorificare active: vanzare 461 = 7583 + 4427, descarcare 6583 + 28xx = 21x,
   stocuri 4111 = 707 + 4427 si 607 = 371; incasare creante; plata datorii;
2. inchidere TVA/impozite curente; rezultatul lichidarii pe 121;
3. PARTAJ (dupa bilantul de lichidare):
   - restituire capital social: 1012 = 456 (neimpozabil la asociat);
   - rezerve/profituri: 106x/117x/121 = 456 - CASTIG impozabil la asociat
     cu cota de lichidare (10% FIX, art.97 alin.5): 456 = 446;
   - rezerva legala 1061 dedusa fiscal se impoziteaza si la firma (16% profit);
   - plata neta: 456 = 5121."""
from decimal import Decimal, ROUND_HALF_UP
from datetime import date

from core.common import alege_varianta as _av, Temei as _Tm

B = Decimal("0.01")

# Cota impozit pe castigul din lichidare la asociat PF, versionata pe data (tiparul _VARIANTE_SCADENTA din
# d101): Temei INLINE -> sursat pt scanul de constante. 10% FIX, impozit final, CF art.97 alin.(5) - DISTINCT
# de dividende (alin.7, 16% din 2026). Alineatul (5) neschimbat din Legea 227/2015 (fara nota de modificare in
# codul consolidat). Verificat: anaf_surse/cod_fiscal_227_2015_consolidat art.97 alin.5 + ghid calcul-venit-lichidare-societate.md.
_VARIANTE_COTA_LICHIDARE = [
    ("2016-01-01", Decimal("0.10"), _Tm("Legea", 227, 2015, art="97", alin="5", nivel_sursa="MO", de_cine="Code/Costin", verificat_la="2026-09-23")),
]

def _d(x):
    return Decimal(str(x or 0)).quantize(B, rounding=ROUND_HALF_UP)

def _cota_lichidare(la_data=None):
    """Cota impozit pe castigul din lichidare la asociat PF = 10% FIX, impozit final (CF art.97 alin.5,
    PROCENT). NU e regimul dividendelor (alin.7, 16% din 2026) - articol si cota DISTINCTE. Alineatul (5)
    e neschimbat din Legea 227/2015. Versionata pe data din _VARIANTE_COTA_LICHIDARE (Temei inline;
    alege_varianta trateaza intern la_data=None -> data curenta, deci fara date.today() explicit aici)."""
    return _av(_VARIANTE_COTA_LICHIDARE, la_data)[0] * 100

def nota_vanzare_activ(pret, valoare_bruta, amortizare_cumulata,
                       cont_imobilizare="2131", cont_amortizare="2813", cota_tva=None):
    """Vanzare in lichidare: 461=7583+4427 + descarcare 6583+28xx=21x."""
    if cota_tva is None:
        raise ValueError("Cota de TVA nu s-a dat. Nu se folosește o valoare implicită: o cotă scrisă în cod se rupe tăcut de lege la prima schimbare, iar o operațiune veche are altă cotă decât una de azi. Declară cota operațiunii.")
    p, vb, am = _d(pret), _d(valoare_bruta), _d(amortizare_cumulata)
    if p <= 0 or vb <= 0 or am < 0 or am > vb:
        raise ValueError("Una sau mai multe valori sunt invalide. Verifică sumele și cantitățile introduse.")
    tva = (p * Decimal(str(cota_tva)) / 100).quantize(B, rounding=ROUND_HALF_UP)
    linii = [("461", "7583", p)]
    if tva > 0:
        linii.append(("461", "4427", tva))
    if am > 0:
        linii.append((cont_amortizare, cont_imobilizare, am))
    if vb - am > 0:
        linii.append(("6583", cont_imobilizare, vb - am))
    return {"linii": linii, "tva": tva}

def partaj(capital_social, rezerve=0, profituri=0, la_data=None):
    """Partajul final: capitalul = neimpozabil; rezerve+profituri = castig
    impozabil cu cota de lichidare (10% fix, CF art.97 alin.5). Returneaza liniile + impozitul."""
    cs, rz, pf = _d(capital_social), _d(rezerve), _d(profituri)
    if cs < 0 or rz < 0 or pf < 0 or (cs + rz + pf) <= 0:
        raise ValueError("Una sau mai multe valori sunt invalide. Verifică sumele și cantitățile introduse.")
    cota = _cota_lichidare(la_data)
    castig = rz + pf
    impozit = (castig * cota / 100).quantize(B, rounding=ROUND_HALF_UP)
    linii = []
    if cs > 0:
        linii.append(("1012", "456", cs))
    if rz > 0:
        linii.append(("1061", "456", rz))
    if pf > 0:
        linii.append(("1171", "456", pf))
    if impozit > 0:
        linii.append(("456", "446", impozit))
    net = cs + castig - impozit
    linii.append(("456", "5121", net))
    return {"linii": linii, "castig_impozabil": castig, "impozit": impozit,
            "net_asociat": net, "cota": str(cota)}


def consemneaza_etapa(conn, schema, corp):
    """Începutul și bilanțul rămân documente distincte, cu situația de la data semnării."""
    from psycopg2.extras import Json, RealDictCursor
    from core import bilant, bilant_api

    etapa = corp["operatie"]
    zi = date.fromisoformat(corp["data"])
    acte = {k: str(corp.get(k) or "").strip() for k in ("document", "inventar", "evaluare")}
    if not all(acte.values()):
        raise ValueError("Completează documentul etapei, inventarul și raportul de evaluare.")
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"LOCK TABLE {schema}.lichidare_etape IN SHARE ROW EXCLUSIVE MODE")
        cur.execute(f"SELECT * FROM {schema}.lichidare_etape ORDER BY data")
        vechi = {r["etapa"]: r for r in cur.fetchall()}
        if etapa in vechi:
            r = vechi[etapa]
            if r["data"] != zi or any(r[k] != v for k, v in acte.items()):
                raise ValueError("Etapa are deja un document diferit.")
            return dict(r)
        if etapa == "bilant" and ("incepere" not in vechi or vechi["incepere"]["data"] > zi):
            raise ValueError("Consemnează întâi începerea lichidării, la data ei.")
        situatie = {}
        if etapa == "bilant":
            solduri = bilant_api.sold_la(cur, schema, zi)
            if solduri is None:
                raise ValueError("Soldurile nu sunt cunoscute la data bilanțului.")
            if any(k.startswith(("6", "7")) and d != c for k, (d, c) in solduri.items()):
                raise ValueError("Închide conturile de venituri și cheltuieli înaintea bilanțului.")
            r = bilant.f10_din_balanta(solduri, rotunjit=False)
            active = r[4] + r[9] + r[10]
            datorii = r.get(13, 0) + r.get(16, 0)
            alte_pasive = r.get(17, 0) + r[18]
            situatie = {k: str(_d(v)) for k, v in dict(active=active, datorii=datorii,
                        alte_pasive=alte_pasive, activ_net=active-datorii-alte_pasive).items()}
        cur.execute(f"""INSERT INTO {schema}.lichidare_etape(etapa,data,document,inventar,evaluare,situatie)
                        VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
                    (etapa, zi, acte["document"], acte["inventar"], acte["evaluare"], Json(situatie)))
        return dict(cur.fetchone())
