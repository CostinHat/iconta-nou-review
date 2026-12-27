"""Probele pozițiilor găsite la retestul lui 17.5-Z19 pe iconta.eu (25.12.2026), reparate în 17.5-Z21. Fiecare pică pe codul de dinainte."""
import json
from datetime import date
from decimal import Decimal

import pytest

from core import test_fluxuri_17_5_K56 as k
from core.test_fluxuri_17_5_K56 import caz, firma, profil_de_test  # noqa: F401
from core.test_regresii_17_5_Z19 import firma_z5  # noqa: F401

D = Decimal
BANCA = "RO12BANK0000000000000001"


def _nota(f, zi, linii, status="validata"):
    nid = k.rows(f, "INSERT INTO inregistrari(data,sursa,descriere,document_ref,status) VALUES (%s,'manual','Probă','DOC','ciorna') "
                    "RETURNING id", (zi,))[0][0]
    for d, c, s in linii:
        k.rows(f, "INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)", (nid, d, c, s))
    if status == "validata":
        k.rows(f, "UPDATE inregistrari SET status='validata' WHERE id=%s", (nid,))
    return nid


def _linii(f, nid):
    return {(d, c): s for d, c, s in k.rows(f, "SELECT cont_debit,cont_credit,suma FROM inregistrari_linii WHERE inregistrare_id=%s", (nid,))}


# ── AC917.1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC917_1_avansul_are_nota_si_cand_alta_nota_are_aceeasi_suma(caz):   # noqa: F811
    _nota(caz, "2026-11-05", [("4111", "704", 1000), ("4111", "4427", 210)])
    eid = k.extras(caz, 1210, "2026-11-12")
    k.ok(k.banca(caz, eid, tratament_rest="avans", cota_avans=21, partener=dict(cui=k.CLIENT, nume="Client dosar")))
    assert k.jurnal(caz, "2026-11-12") == {("5121", "4111"): 1210, ("4111", "419"): 1000, ("4111", "4427"): 210}


def test_AC917_1_alt_refuz_opreste_toata_operatiunea(caz, monkeypatch):   # noqa: F811
    from core import contare_facturi as cf

    def refuza(*a, **kw):
        raise cf.RefuzContare("ALT_MOTIV", "Motivul contării.")
    monkeypatch.setattr(cf, "contabilizeaza", refuza)
    eid = k.extras(caz, 1210, "2026-11-12")
    inainte = k.numere(caz)
    k.refuz(k.banca(caz, eid, tratament_rest="avans", cota_avans=21, partener=dict(cui=k.CLIENT, nume="Client dosar")), "Motivul contării")
    assert k.numere(caz) == inainte


# ── AC971.1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _importa(f, linii):
    from core.test_a1_valuta_pana_in_declaratie import _H
    k.rows(f, "INSERT INTO conturi_bancare(iban,cont_contabil) SELECT %s,'5121.01' WHERE NOT EXISTS (SELECT 1 FROM conturi_bancare WHERE iban=%s)",
           (BANCA, BANCA))
    text = ("IBAN;" + BANCA + "\nData;Detalii;Suma;IBAN beneficiar\n" + "\n".join(linii)).encode()
    r = k.ok(f["http"].post(f"/tenants/{f['tid']}/banca/reconciliere/import", headers=_H(f), files={"fisier": ("t.csv", text, "text/csv")},
                            data={"confirma_cont": "true"}))
    return [x["id"] for x in r["linii"]]


def _salarii(f, zi, cas, cass, imp, cam):
    _nota(f, zi, [("421", "4315", cas), ("421", "4316", cass), ("421", "444", imp), ("646", "436", cam)])


def test_AC971_1_plata_lunii_precedente_se_potriveste_cu_luna_curenta_inregistrata(caz):   # noqa: F811
    _salarii(caz, "2026-10-31", 3250, 1300, 767, 293)
    _salarii(caz, "2026-11-24", 3000, 1200, 700, 270)
    unic, cam = _importa(caz, ["25.11.2026;Contributii salariale;-5317;RO01TREZ5503XXXXXXXXXXXX", "25.11.2026;CAM;-293;RO01TREZ20470300XXXXXXXX"])
    [n1] = k.ok(k.banca(caz, unic))["inregistrari"]
    [n2] = k.ok(k.banca(caz, cam))["inregistrari"]
    assert _linii(caz, n1) == {("4315", "5121.01"): 3250, ("4316", "5121.01"): 1300, ("444", "5121.01"): 767}
    assert _linii(caz, n2) == {("436", "5121.01"): 293}


def test_AC971_1_contabilul_scrie_detaliul_ordinelor(caz):   # noqa: F811
    _salarii(caz, "2026-10-31", 3250, 1300, 767, 293)
    [eid] = _importa(caz, ["25.11.2026;Plata impozit si contributii salarii;-5000;"])
    [linie] = [x for x in k.ok(k.req(caz, "GET", "banca/reconciliere"))["linii"] if x["id"] == eid]
    assert linie["imparte_taxe"] is True
    inainte = k.numere(caz)
    k.refuz(k.banca(caz, eid), "detaliul ordinelor")
    for parti, cuvant in (({"4315": "3000", "4316": "1300"}, "diferența e 700,00"), ({"4315": "4990", "401": "10"}, "numai pe conturile"),
                          ({"4315": "-1", "4316": "5001"}, "4315"), ({"4315": "5000"}, "4315"), ({"4315": "abc"}, "4315")):
        k.refuz(k.banca(caz, eid, repartizare_taxe=parti), cuvant)
    assert k.numere(caz) == inainte
    [nid] = k.ok(k.banca(caz, eid, repartizare_taxe={"4315": "3000", "4316": "1300", "444": "700", "436": ""}))["inregistrari"]
    assert _linii(caz, nid) == {("4315", "5121.01"): 3000, ("4316", "5121.01"): 1300, ("444", "5121.01"): 700}


# ── AC964.1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC964_1_tva_preluata_neachitata_e_semnalata(caz):   # noqa: F811
    from core import d300, d300_report
    from core.common import Perioada
    k.rows(caz, "UPDATE firma_profil SET tip_decont='L' WHERE id=1")
    assert d300_report.propunere(caz["conn"], k.SCH, 2026, 11) is None
    _nota(caz, "2026-10-31", [("4427", "4423", 1200)])
    p = d300_report.propunere(caz["conn"], k.SCH, 2026, 11)
    assert (p["propunere"], p["sursa"]["din_sold"], p["confirmata"]) == (1200, True, False)
    xml, res = d300.genereaza(caz["conn"], k.SCH, Perioada(2026, luna=11))
    assert 'R35_2="1200"' not in xml and any("4423 arată 1.200,00" in a and "10/2026" in a for a in res.avertismente)
    assert d300_report.refuz(caz["conn"], k.SCH, 2026, 11, xml.encode()) is None   # semnalul nu oprește depunerea
    k.rows(caz, "INSERT INTO d300_confirmari_report VALUES(2026,11,%s,1200,'extras')", (json.dumps(p["sursa"]),))
    xml, res = d300.genereaza(caz["conn"], k.SCH, Perioada(2026, luna=11))
    assert 'R35_2="1200"' in xml and not any("4423 arată" in a for a in res.avertismente)
    k.rows(caz, "DELETE FROM d300_confirmari_report")
    _nota(caz, "2026-11-20", [("4423", "5121", 1200)])
    assert d300_report.propunere(caz["conn"], k.SCH, 2026, 11) is None   # plătită


# ── AC993.1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC993_1_documentul_cu_minus_nu_e_achitat(caz):   # noqa: F811
    for nr, total in (("P1", 100), ("P2", -40)):
        k.rows(caz, "INSERT INTO facturi(numar,data_emitere,directie,status,tip,total,tva,tert_nume,tert_cui) "
                    "VALUES (%s,'2026-11-10','primita','importata','factura',%s,0,'Furnizor',%s)", (nr, total, k.FURN))
    r = k.ok(k.req(caz, "GET", "rapoarte-comerciale/fisa", params=dict(cui=k.FURN, de="2026-01-01", pana="2026-12-31")))
    assert {f["numar"]: f["stare"] for f in r["facturi"]} == {"P1": "deschisa", "P2": "in_minus"}


# ── AC1001.1 ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
AIC = dict(data="2026-11-18", data_faptului_generator="2026-11-18", valoare=5000, moneda="RON", cont_destinatie="214", cota=21, tip="bunuri",
           cod_tva_furnizor="DE123456788", furnizor_nume="Lieferant", numar="DE-1", descriere="Mașină de birou")
IMPORT = dict(data="2026-11-18", numar_dvi="DV1", furnizor_nume="Exportator", valoare_vamala=5000, procent_taxa_vamala=10, cota=21,
              cont_destinatie="214", descriere="Mașină de birou")


def _cod():
    from core import mf_registru
    return next((c, v) for c, v in mf_registru.catalog().items() if v["ani_min"] >= 1)


@pytest.mark.parametrize("ruta,corp,valoare", [("achizitie-ic", AIC, 5000), ("import-extracomunitar", IMPORT, 5500)])
def test_AC1001_1_mijlocul_fix_intra_in_registru(caz, ruta, corp, valoare):   # noqa: F811
    cod, plaja = _cod()
    inainte = k.numere(caz)
    r = k.req(caz, "POST", ruta, corp)
    k.refuz(r, "Catalogul")
    assert {"op-mf_cod_catalog", "op-mf_dnf_luni", "op-mf_data_pif", "op-mf_metoda"} <= {e["camp"] for e in r.json()["detail"]["erori_campuri"]}
    assert k.numere(caz) == inainte
    r = k.ok(k.req(caz, "POST", ruta, dict(corp, mf_cod_catalog=cod, mf_dnf_luni=plaja["ani_min"] * 12, mf_data_pif="2026-11-18",
                                           mf_metoda="liniara")))
    assert k.rows(caz, "SELECT valoare, activ FROM mijloace_fixe") == [(valoare, False)]
    k.ok(k.req(caz, "POST", f"jurnal/{r['inregistrare_id']}/valideaza"))
    assert k.rows(caz, "SELECT activ FROM mijloace_fixe") == [(True,)]


def test_AC1001_1_marfa_nu_cere_fisa(caz):   # noqa: F811
    r = k.ok(k.req(caz, "POST", "achizitie-ic", dict(AIC, cont_destinatie="628", tip="servicii")))
    assert r["mijloace_fixe"] == [] and r["avertisment"] is None


# ── AC975.1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_AC975_1_a_doua_nota_de_inchidere_spune_soldul_anului(caz):   # noqa: F811
    from core.test_regresii_17_5_Z19 import _nota_veche_z19  # noqa: F401
    _nota(caz, "2025-06-30", [("4111", "704", 1000)])
    _nota(caz, "2025-12-31", [("704", "121", 1000)])
    _nota(caz, "2025-12-31", [("6811", "2813", 300)])
    r = k.ok(k.req(caz, "POST", "bilant-inchidere-propunere", params=dict(an=2025)))
    assert "închide în 121: pierdere 300,00 lei" in r["mesaj"] and "contului 121 devine profit 700,00 lei" in r["mesaj"]


def test_datoriile_precedente_fara_data_nu_se_potrivesc():
    from core import banca
    ctx = {"miscari_taxe": [("436", None, D(10), D(0)), ("436", date(2026, 10, 31), D(20), D(0)), ("436", date(2026, 11, 5), D(7), D(12))]}
    assert banca._datorii_precedente(ctx, "2026-11-25") == {"436": 18}
    assert banca._datorii_precedente(ctx, None) == {}
