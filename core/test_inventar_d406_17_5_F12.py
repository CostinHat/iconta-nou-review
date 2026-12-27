# -*- coding: utf-8 -*-
"""[17.5-F12, pct. 8 și 9 b] Inventarul la dată și D406 Stocuri, pe o schemă efemeră din template (ștearsă la ieșire).

Pct. 8 (defect măsurat pe E_F11): stocul scriptic, costul mediu și valoarea diferenței se iau din prefixul (data, id) al mișcărilor fizice de până
la data inventarului inclusiv, cu media nerotunjită; mișcarea de inventar și nota în ciornă poartă data inventarului; al doilea inventar la
aceeași dată, cu același faptic, dă diferență 0 și nu scrie notă; mișcările de după dată se reevaluează prin `stocuri_lant.dupa_scriere`
(lanțul își păstrează regulile). Sumele așteptate sunt calculate de mână în comentarii.
Pct. 9 b (martor): D406 Stocuri pe 21–31.10.2026 — deschidere, ajustarea de preț cu cantitate zero, ieșirea la CMP, intrarea din afara perioadei.
MUTAȚII: `sold_la_data` întors pe toată fișa (ultimul rând) -> pică plusul (15 / 164,25 în loc de 17 / 17,94); media rotunjită la 1,0556 -> pică
17,94 (ar ieși 17,95); `dupa_scriere` scos din inventar -> pică reevaluarea ieșirii de după dată."""
import datetime
import io
from decimal import Decimal

import pytest

from core import db as _db
from core import d406_stocuri as _d406
from core import repo_stocuri as _rs
from core import stocuri_cv_api as cv
from core import tenant_provisioning as _tprov

SCH = "efemer_f12_inventar"


def _db_ok():
    try:
        _db.init_pool()
        with _db.get_conn():
            return True
    except Exception:
        return False


def _schema(metoda):
    with _db.get_conn() as c:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
            cur.execute(_tprov.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), SCH))
            cur.execute("SET LOCAL search_path TO %s, public" % SCH)
            cur.execute("INSERT INTO firma_profil (id, nume, cui, platitor_tva, forma_juridica, capital_subscris, metoda_stoc, regim_fiscal) "
                        "VALUES (1, 'F12 SRL', '14399840', true, 'SRL', 200, %s, 'profit')", (metoda,))
        c.commit()


def _sterge():
    with _db.get_conn() as c:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
            cur.execute("DELETE FROM public.audit_log WHERE detalii->>'schema' = %s", (SCH,))
        c.commit()


@pytest.fixture()
def conn():
    if not _db_ok():
        pytest.skip("DB indisponibil")
    _schema("cantitativ_valoric")
    try:
        with _db.get_conn(SCH) as c:
            yield c
            c.rollback()
    finally:
        _sterge()


def _intrare(conn, zi, cant, pret, doc, aid=None):
    corp = {"data": zi, "cantitate": cant, "pret_unitar": pret, "um": "buc", "document": doc}
    corp.update({"articol_id": aid} if aid else {"denumire": "Proba F12 inventar"})
    r = cv.intrare(conn, SCH, corp)
    assert "eroare" not in r, r
    return r["articol_id"]


def _pregatire(conn):
    """17 × 1,00 și 1 × 2,00 la 20.10.2026; 2 × 100,00 la 02.11.2026 (recepția de după dată nu intră în inventarul din 25.10)."""
    aid = _intrare(conn, "2026-10-20", 17, 1, "SF12-INV-1")
    _intrare(conn, "2026-10-20", 1, 2, "SF12-INV-2", aid)
    _intrare(conn, "2026-11-02", 2, 100, "SF12-INV-3", aid)
    return aid


def _note_inventar(conn, aid):
    with conn.cursor() as cur:
        cur.execute("SELECT i.data::text, i.status, l.cont_debit, l.cont_credit, l.suma::text FROM inregistrari i JOIN inregistrari_linii l ON "
                    "l.inregistrare_id = i.id WHERE i.id IN (SELECT inregistrare_id FROM miscari_stoc WHERE articol_id = %s AND document = 'inventar') "
                    "ORDER BY i.id, l.id", (aid,))
        return [list(x) for x in cur.fetchall()]


def _miscari_inventar(conn, aid):
    with conn.cursor() as cur:
        cur.execute("SELECT data::text, tip, cantitate::text, valoare::text FROM miscari_stoc WHERE articol_id = %s AND document = 'inventar' ORDER BY id", (aid,))
        return [list(x) for x in cur.fetchall()]


def test_plusul_la_data_inventarului_ia_prefixul_si_media_nerotunjita(conn):
    """Scripticul la 25.10.2026 = 18 buc. / 19,00 lei; faptic 35 -> plus 17 buc. la 19 / 18 = 1,0555… -> 17 × 19 / 18 = 17,944… = 17,94 lei
    (cu CMP-ul rotunjit 1,0556 ar ieși 17,95; pe E_F11 ieșea plus 15 buc. = 164,25 lei, cu recepția din 02.11 în scriptic)."""
    aid = _pregatire(conn)
    r = cv.inventar(conn, SCH, {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 35}]})["rezultate"]
    assert len(r) == 1 and Decimal(r[0]["diferenta"]) == 17 and r[0]["valoare"] == "17.94" and r[0]["nota"] == "371=607" and r[0]["inregistrare_id"]
    assert _miscari_inventar(conn, aid) == [["2026-10-25", "intrare", "17.000", "17.94"]]
    assert _note_inventar(conn, aid) == [["2026-10-25", "ciorna", "371", "607", "17.94"]]
    # al doilea inventar la aceeași dată, cu același faptic: diferență 0, nicio notă nouă
    z = cv.inventar(conn, SCH, {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 35}]})["rezultate"]
    assert z == [{"articol_id": aid, "denumire": "Proba F12 inventar", "diferenta": "0"}]
    assert len(_note_inventar(conn, aid)) == 1


def test_minusul_documentat_la_data_cu_incadrarea_lipsei(conn):
    """Scripticul la 25.10 = 18 / 19,00; faptic 12 -> minus 6 buc. = 6 × 19 / 18 = 6,333… = 6,33 lei, lipsă neimputabilă la plătitorul de TVA:
    nota lipsei (607 = 371) cu ajustarea TVA (635 = 4427, 21% din 6,33 = 1,33), la data inventarului."""
    aid = _pregatire(conn)
    r = cv.inventar(conn, SCH, {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 12, "lipsa": "neimputabila", "cota_tva": 21}]})["rezultate"]
    assert len(r) == 1 and Decimal(r[0]["diferenta"]) == -6 and r[0]["valoare"] == "6.33", r
    note = _note_inventar(conn, aid)
    assert note[0] == ["2026-10-25", "ciorna", "607", "371", "6.33"] and ["2026-10-25", "ciorna", "635", "4427", "1.33"] in note, note
    assert _miscari_inventar(conn, aid) == [["2026-10-25", "iesire", "6.000", "6.33"]]


def test_lipsa_fara_incadrare_nu_scrie_nimic(conn):
    aid = _pregatire(conn)
    r = cv.inventar(conn, SCH, {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 12}]})["rezultate"]
    assert r[0].get("eroare") and r[0]["camp"] == "cvi-a%d-lipsa" % aid
    assert _note_inventar(conn, aid) == [] and _miscari_inventar(conn, aid) == []


def test_mutarile_de_dupa_data_trec_prin_lantul_cmp(conn, monkeypatch):
    """Inventarul antedatat (25.10) cheamă reevaluarea lanțului (`stocuri_lant.dupa_scriere`) de la data lui, pe articolul inventariat; ieșirea în
    ciornă de după dată rămâne cu valoarea justificată de prefixul ei: 2 × 19 / 18 = 2,11 înainte, iar după plusul de 18 buc. (19,00 lei, la
    media zilei) 2 × 38 / 36 = 2,11 — o diferență la media prefixului nu schimbă media, deci nici ieșirea."""
    from core import stocuri_lant as _sl
    aid = _pregatire(conn)
    r = cv.iesire(conn, SCH, {"articol_id": aid, "data": "2026-10-28", "cantitate": 2, "document": "SF12-INV-IES"})
    assert "eroare" not in r and r["valoare"] == "2.11", r
    chemari = []
    original = _sl.dupa_scriere
    monkeypatch.setattr(_sl, "dupa_scriere", lambda cur, schema, art, data=None, motiv="scriere": chemari.append((list(art), str(data), motiv))
                        or original(cur, schema, art, data, motiv))
    inv = cv.inventar(conn, SCH, {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 36}]})["rezultate"]
    assert inv[0]["valoare"] == "19.00" and Decimal(inv[0]["diferenta"]) == 18
    assert chemari == [([aid], "2026-10-25", "inventar")]
    with conn.cursor() as cur:
        cur.execute("SELECT valoare::text FROM miscari_stoc WHERE id = %s", (r["id"],))
        assert cur.fetchone()[0] == "2.11"


def test_reincarcarea_fisei_dupa_inventar(conn):
    aid = _pregatire(conn)
    cv.inventar(conn, SCH, {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 35}]})
    f = cv.fisa(conn, SCH, aid)
    assert [(x["data"], x["tip"], x["cantitate"], x["valoare"], x["sold_cantitate"]) for x in f["linii"]] == [
        ("2026-10-20", "intrare", "17.000", "17.00", "17.000"), ("2026-10-20", "intrare", "1.000", "2.00", "18.000"),
        ("2026-10-25", "intrare", "17.000", "17.94", "35.000"), ("2026-11-02", "intrare", "2.000", "200.00", "37.000")]
    assert f["total_fizic"] == {"cantitate": "37.000", "valoare": "236.94"}   # 17 + 2 + 17,94 + 200


def test_scripticul_la_data_in_lista_articolelor(conn):
    aid = _pregatire(conn)
    a = next(x for x in cv.articole(conn, SCH, "2026-10-25") if x["id"] == aid)
    assert {k: a["la_data"][k] for k in ("data", "cantitate", "valoare")} == {"data": "2026-10-25", "cantitate": "18.000", "valoare": "19.00"} and a["stoc"] == "20.000"
    assert "la_data" not in next(x for x in cv.articole(conn, SCH) if x["id"] == aid)


def test_martorul_firmei_global_valorice_nu_ia_fisa_cantitativa():
    """Martor: la o firmă cu altă metodă de stoc, inventarul pe un articol al ei urmează aceeași regulă de dată (prefixul), fără să reevalueze
    lanțul CMP (`dupa_scriere` lucrează numai la firma cantitativ-valorică)."""
    if not _db_ok():
        pytest.skip("DB indisponibil")
    _schema("global_valoric")
    try:
        with _db.get_conn(SCH) as c:
            aid = _intrare(c, "2026-10-20", 10, 3, "SF12-GV-1")
            _intrare(c, "2026-11-02", 5, 4, "SF12-GV-2", aid)
            r = cv.inventar(c, SCH, {"data": "2026-10-25", "linii": [{"articol_id": aid, "faptic": 10}]})["rezultate"]
            assert r == [{"articol_id": aid, "denumire": "Proba F12 inventar", "diferenta": "0"}]   # la 25.10 scripticul e 10, nu 15
            c.rollback()
    finally:
        _sterge()


# ───────────────────────── pct. 9 b · D406 Stocuri (martor) ─────────────────────────
def test_d406_stocuri_perioada_21_31_octombrie(conn):
    """A: 10 × 10,00 la 20.10 (deschidere 10 / 100,00); 2 × 20,00 la 21.10; ajustare +6,00 cu cantitate 0 la 21.10; ieșire de 2 la CMP la 31.10
    = 2 × 146 / 12 = 24,333… = 24,33; intrare la 01.11 în afara perioadei -> închidere 10 / 146 − 24,33 = 121,67, UnitPrice 121,67 / 10 = 12,1670.
    B: 3 × 7,00 la 20.10, fără mișcări în perioadă -> 3 / 21,00 la ambele capete, UnitPrice 7,0000."""
    a = _intrare(conn, "2026-10-20", 10, 10, "SF12-D406-A0")
    _intrare(conn, "2026-10-21", 2, 20, "SF12-D406-A1", a)
    with conn.cursor() as cur:
        cur.execute("INSERT INTO miscari_stoc (articol_id, data, tip, cantitate, pret_unitar, valoare, document) VALUES (%s, '2026-10-21', 'ajustare', 0, "
                    "NULL, 6, 'SF12-D406-AJ')", (a,))
    r = cv.iesire(conn, SCH, {"articol_id": a, "data": "2026-10-31", "cantitate": 2, "document": "SF12-D406-A2"})
    assert r["valoare"] == "24.33", r
    _intrare(conn, "2026-11-01", 1, 1000, "SF12-D406-A3", a)
    b = cv.intrare(conn, SCH, {"denumire": "Proba F12 D406 B", "data": "2026-10-20", "cantitate": 3, "pret_unitar": 7, "um": "buc",
                               "document": "SF12-D406-B0"})["articol_id"]
    with conn.cursor() as cur:
        rows = _rs.miscari_pentru_d406(cur, SCH, datetime.date(2026, 10, 31))
    grupat = {}
    for aid, den, um, cont, data, tip, cant, val in rows:
        grupat.setdefault(aid, ({"id": aid, "denumire": den, "um": um, "cont_stoc": cont}, []))[1].append(
            {"data": data, "tip": tip, "cantitate": cant, "valoare": val})
    xml = _d406.xml_physical_stock(list(grupat.values()), datetime.date(2026, 10, 21), datetime.date(2026, 10, 31), "14399840")
    import re

    def intrarea(art):
        e = next(x for x in re.findall(r"<nsSAFT:PhysicalStockEntry>.*?</nsSAFT:PhysicalStockEntry>", xml, re.S)
                 if "<nsSAFT:ProductCode>%s</nsSAFT:ProductCode>" % art in x)
        g = lambda t: re.search(r"<nsSAFT:%s>([^<]*)</nsSAFT:%s>" % (t, t), e).group(1)   # noqa: E731
        return [g(t) for t in ("UnitPrice", "OpeningStockQuantity", "OpeningStockValue", "ClosingStockQuantity", "ClosingStockValue")]
    assert intrarea(a) == ["12.1670", "10.000", "100.00", "10.000", "121.67"]
    assert intrarea(b) == ["7.0000", "3.000", "21.00", "3.000", "21.00"]
