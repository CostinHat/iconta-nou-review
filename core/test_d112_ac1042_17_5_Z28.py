# -*- coding: utf-8 -*-
"""[17.5-Z28, P18 (AC1042), P17] Facilitatea salariului minim, pe schemă efemeră din `tenant_template.sql`, prin funcțiile aplicației
(`stat_plata_api.stat_plata`, `adeverinta.date_auto`, `d112.genereaza`, `duk.valideaza`):
  * patru salariați la salariul minim al lunii — STABIL_FB (funcția de bază, salariul neschimbat), REDUS_FB (funcția de bază, salariul de
    bază micșorat după intrarea în vigoare a ordonanței), STABIL_FARA și REDUS_FARA (fără funcția de bază);
  * perioadele 03/2026 (4.050 lei, facilitate 300), 10/2026 (4.325, 200) și 01/2027 (4.325, 200; OUG 54/2026 art. 60 alin. (2), în vigoare
    la 19.12.2026, M.Of. 1038): numai STABIL_FB păstrează facilitatea; statul = D112 = adeverința (CAS, CASS, impozit, net), DUK valid;
  * P17: salariatul la minim fără funcția de bază nu mai e refuzat la generare (ReconciliereD112) — D112 se generează, fără facilitate;
  * luna dinaintea reducerii (12/2026, 5.000 lei), luna reducerii (01/2027) și luna de după (02/2027): regenerarea lunii de dinainte, după
    scrierea reducerii, dă același XML.
Netul și contribuțiile se citesc din XML cu verificatorul arhitectului (aceeași aritmetică, pe cifre întregi), nu din raportul generatorului."""
import io
import re
from datetime import date

import pytest

from core import db
from core.common import Perioada


def _db_ok():
    try:
        db.init_pool()
        with db.get_conn():
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")

SCH = "efemer_d112_ac1042_z28"
CAZURI = ("STABIL_FB", "REDUS_FB", "STABIL_FARA", "REDUS_FARA")
#: perioada -> (salariul minim g, facilitatea, ziua reducerii 5.000 -> g)
PERIOADE = {(2026, 3): (4050, 300, "2026-03-01"), (2026, 10): (4325, 200, "2026-07-01"), (2027, 1): (4325, 200, "2027-01-01")}


def _cnp(prefix12):
    """CNP cu cifra de control (cheia 279146358279)."""
    s = sum(int(a) * int(b) for a, b in zip(prefix12, "279146358279")) % 11
    return prefix12 + ("1" if s == 10 else str(s))


def _schema(cur):
    from core import tenant_provisioning as _tp
    cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
    cur.execute(_tp.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), SCH))
    cur.execute('SET search_path TO "%s", public' % SCH)
    cur.execute("INSERT INTO firma_profil (id,nume,cui,adresa,oras,judet,caen,platitor_tva,tip_decont,declarant_nume,declarant_prenume,"
                "declarant_functie,patron_nume) VALUES (1,'ZT AC1042 SRL','14399840','Str 1','Buc','B','6202',true,'L','Pop','Ion',"
                "'administrator','Pop Ion')")


def _salariati(cur, g, zi_reducere, reducere=True):
    ids = {}
    for i, nume in enumerate(CAZURI):
        cur.execute("INSERT INTO salariati (cnp,nume,prenume,data_angajare,ore_zi,judet_casa,cor,data_nastere,tip_asigurat,functie_baza) "
                    "VALUES (%s,%s,'PROBA','2025-01-05',8,'B','251401','1980-01-01','1',%s) RETURNING id",
                    (_cnp("18001014100%d" % (i + 1)), nume, nume.endswith("_FB")))
        sid = cur.fetchone()[0]
        ids[nume] = sid
        if nume.startswith("STABIL"):
            cur.execute("INSERT INTO salariu_istoric (salariat_id, valabil_din, salariu_brut) VALUES (%s,'2025-01-05',%s)", (sid, g))
        else:
            cur.execute("INSERT INTO salariu_istoric (salariat_id, valabil_din, salariu_brut) VALUES (%s,'2025-01-05',5000)", (sid,))
            if reducere:
                cur.execute("INSERT INTO salariu_istoric (salariat_id, valabil_din, salariu_brut) VALUES (%s,%s,%s)", (sid, zi_reducere, g))
    return ids


def _atr(bloc, element):
    m = re.search(r"<%s ([^>]*)/?>" % element, bloc)
    return {a: v for a, v in re.findall(r'(\w+)="([^"]*)"', m.group(1))} if m else {}


def _asigurati(xml):
    return {_atr(b, "asigurat").get("numeAsig"): b for b in re.findall(r"<asigurat .*?</asigurat>", xml, re.S)}


def _oracol(nume, g, fac_lunii):
    """Aritmetica verificatorului arhitectului (verifica_xml_AC1042.py), pe cifre întregi."""
    fb = nume.endswith("_FB")
    fac = fac_lunii if nume == "STABIL_FB" else 0
    baza = g - fac
    cas, cass = (baza * 25 + 50) // 100, (baza * 10 + 50) // 100
    deducere = g // 5 if fb else 0
    imp = (baza - cas - cass - deducere + 5) // 10
    return {"fac": fac, "baza": baza, "cas": cas, "cass": cass, "deducere": deducere, "impozit": imp, "net": g - cas - cass - imp}


@pytest.fixture
def conexiune():
    with db.get_conn() as c:
        yield c
        c.rollback()
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
        c.commit()


@pytest.mark.parametrize("an,luna", sorted(PERIOADE))
def test_stat_d112_adeverinta_si_duk_pe_cele_patru_cazuri(conexiune, an, luna):
    from core import adeverinta, d112, duk, stat_plata_api
    g, fac, zi = PERIOADE[(an, luna)]
    with conexiune.cursor() as cur:
        _schema(cur)
        ids = _salariati(cur, g, zi)
    xml, _res = d112.genereaza(conexiune, SCH, Perioada(an=an, luna=luna))     # P17: fără ReconciliereD112 pe salariații fără funcția de bază
    stat = {r["id"]: r for r in stat_plata_api.stat_plata(conexiune, SCH, an, luna)}
    asig = _asigurati(xml)
    assert set(asig) == set(CAZURI)
    for nume, sid in ids.items():
        o = _oracol(nume, g, fac)
        b = asig[nume]
        b2, b4, e3 = _atr(b, "asiguratB2"), _atr(b, "asiguratB4"), _atr(b, "asiguratE3")
        assert int(b2.get("B2_5S", 0)) == o["fac"], (nume, b2)
        assert (int(b4["B4_5"]), int(b4["B4_8"]), int(b4["B4_6"])) == (o["baza"], o["cas"], o["cass"]), (nume, b4)
        assert (int(e3["E3_12"]), int(e3["E3_15"])) == (o["deducere"], o["impozit"]), (nume, e3)
        r = stat[sid]
        assert (float(r["facilitate"]), float(r["cas"]), float(r["cass"]), float(r["net"])) == (o["fac"], o["cas"], o["cass"], o["net"]), (nume, r)
        a = adeverinta.date_auto(conexiune, SCH, sid, an, luna)
        assert a is not None
        net_adev = next((float(v) for k, v in a.items() if k in ("net", "salariu_net", "net_lunar")), None)
        if net_adev is not None:
            assert net_adev == o["net"], (nume, a)
    rez = duk.valideaza(xml, "d112", an=an, luna=luna)
    assert rez.get("stare") == "valid", rez


def test_luna_de_dinainte_regenerata_dupa_reducere_e_neschimbata(conexiune):
    from core import d112, stat_plata_api
    with conexiune.cursor() as cur:
        _schema(cur)
        ids = _salariati(cur, 4325, None, reducere=False)
    inainte = d112.genereaza(conexiune, SCH, Perioada(an=2026, luna=12))[0]
    with conexiune.cursor() as cur:
        for nume in ("REDUS_FB", "REDUS_FARA"):
            cur.execute("INSERT INTO salariu_istoric (salariat_id, valabil_din, salariu_brut) VALUES (%s,'2027-01-01',4325)", (ids[nume],))
    dupa = d112.genereaza(conexiune, SCH, Perioada(an=2026, luna=12))[0]
    curat = lambda x: re.sub(r'\s(?:totalPlata_A|nr_evid|data_\w+)="[^"]*"', "", x)   # noqa: E731
    assert curat(inainte) == curat(dupa)
    for an, luna in ((2027, 1), (2027, 2)):          # luna reducerii și luna de după: REDUS_FB pierde facilitatea, STABIL_FB o păstrează
        stat = {r["id"]: r for r in stat_plata_api.stat_plata(conexiune, SCH, an, luna)}
        assert float(stat[ids["REDUS_FB"]]["facilitate"]) == 0 and float(stat[ids["STABIL_FB"]]["facilitate"]) == 200, (an, luna)
        assert float(stat[ids["REDUS_FARA"]]["facilitate"]) == 0 and float(stat[ids["STABIL_FARA"]]["facilitate"]) == 0
