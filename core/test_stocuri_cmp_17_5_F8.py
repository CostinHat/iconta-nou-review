# -*- coding: utf-8 -*-
"""[17.5-F8 pct. 2, AC228 / AC229] CMP la ieșire și fișa de magazie: temeiul intrării prin NIR, calculul ieșirii din prefixul (data, id),
starea rândurilor fișei și totalul validat, refuzul validării unei ieșiri cât o intrare anterioară e în ciornă, reevaluarea în cascadă a
ieșirilor în ciornă, refuzul schimbării care ar rescrie istoricul de dinaintea unei ieșiri validate și urma durabilă a ștergerilor.
Schemă efemeră din template (firma cantitativ-valorică), ștearsă la ieșire. Sumele din aserțiuni sunt calculate de mână în comentarii.
MUTAȚII: `stocuri_lant.refuz_validare` întors None -> pică testele refuzului; `recalculeaza` fără scriere -> pică cascada; `in_evidenta`
care primește documentul fără notă -> pică totalul validat; `urma` scoasă din `sterge` -> pică urma."""
import datetime
import io
import json
from decimal import Decimal

import pytest

from core import coada_api as _cq
from core import db as _db
from core import stocuri as _st
from core import stocuri_cv as _m
from core import stocuri_cv_api as cv
from core import stocuri_lant as _sl
from core import tenant_provisioning as _tprov

SCH = "efemer_f8_cmp"
Z1, Z2, Z3, Z4 = (datetime.date(2026, 10, d) for d in (5, 10, 15, 20))


# ───────────────────────── motorul pur ─────────────────────────
def test_nir_cost_poarta_temeiul_intrarii_pe_toate_cele_cinci_note():
    """Marfă 10 × 100 (TVA 21%), transport 50 cu TVA 21% (factura transportatorului, 401), taxe 20 (446): cinci note, toate cu temeiul
    intrării la cost de achiziție (pct. 75 alin. (1) lit. a) și pct. 8 subpct. 6), cu aceleași conturi și sume ca înainte:
    371 = 401 1.000,00; 4426 = 401 210,00; 371 = 401 50,00; 4426 = 401 10,50; 371 = 446 20,00."""
    r = _st.nir_cost([{"denumire": "Marfa", "cantitate": 10, "pret_achizitie": 100, "cota_tva": 21}], transport=50, taxe=20,
                     cota_tva_transport=21)
    note = [(n["debit"], n["credit"], str(n["suma"]), n["temei"]) for n in r["note"]]
    t = "OMFP 1802/2014, pct. 75 alin. (1) lit. a) și pct. 8 subpct. 6 — intrarea la cost de achiziție"
    assert note == [("371", "401", "1000.00", t), ("4426", "401", "210.00", t), ("371", "401", "50.00", t),
                    ("4426", "401", "10.50", t), ("371", "446", "20.00", t)], note
    assert str(r["cost_total"]) == "1070.00"        # 1.000 + 50 + 20: TVA-ul nu intră în cost


def test_martorii_iesirii_isi_pastreaza_temeiul_lor():
    """Ieșirea la CMP (stocuri_cv) și global-valoricul își păstrează fiecare temeiul: nu iau temeiul intrării."""
    assert "pct. 96" in _m.TEMEI_CMP and "cost mediu ponderat" in _m.TEMEI_CMP
    assert _st.TEMEI_GV == "OMFP 1802/2014 - metoda prețului cu amănuntul"
    assert "pct. 96 alin. (1) lit. a)" in _st.TEMEI_IESIRE_CMP and "pct. 75" not in _st.TEMEI_IESIRE_CMP
    assert _st.nir_gv([{"denumire": "M", "cantitate": 1, "pret_achizitie": 10, "pret_vanzare": 20, "cota_tva": 21}])["note"][0]["temei"] == _st.TEMEI_GV


def test_martorul_de_precizie_18_bucati_17_iesite():
    """18 buc. cu valoarea 1,00 leu; ieșirea de 17 buc. = 17 × (1,00 / 18) = 0,9444… -> 0,94 lei (rotunjirea la ban numai la final); CMP-ul
    afișat 0,0556 ar fi dat 17 × 0,0556 = 0,9452 -> 0,95. Ultima bucată descarcă valoarea rămasă 0,06, iar soldul devine zero."""
    f = _m.fisa_magazie([{"tip": "intrare", "cantitate": 18, "pret_unitar": Decimal("1") / 18, "data": "2026-10-01"},
                         {"tip": "iesire", "cantitate": 17, "data": "2026-10-02"},
                         {"tip": "iesire", "cantitate": 1, "data": "2026-10-03"}],
                        stoc_initial=None)
    assert str(f[0]["valoare"]) == "1.00"
    assert str(f[1]["valoare"]) == "0.94" and str(f[1]["cmp"]) == "0.0600"
    assert (str(f[2]["valoare"]), f[2]["sold_cantitate"], str(f[2]["sold_valoare"]), f[2]["cmp"]) == ("0.06", 0, "0.00", None)
    v = _m.valoare_iesire([{"tip": "intrare", "cantitate": 3, "pret_unitar": Decimal("10") / 3, "data": "2026-10-01"}], None, 3)
    assert str(v["valoare"]) == "10.00"               # epuizarea: valoarea rămasă, nu 3 × 3,3333 = 9,9999


# ───────────────────────── pe schema efemeră ─────────────────────────
def _db_ok():
    try:
        _db.init_pool()
        with _db.get_conn():
            return True
    except Exception:
        return False


@pytest.fixture()
def conn():
    if not _db_ok():
        pytest.skip("DB indisponibil")
    with _db.get_conn() as c:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
            cur.execute(_tprov.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), SCH))
            cur.execute("SET LOCAL search_path TO %s, public" % SCH)
            cur.execute("INSERT INTO firma_profil (id, nume, cui, platitor_tva, forma_juridica, capital_subscris, metoda_stoc) "
                        "VALUES (1, 'F8 SRL', '14399840', true, 'SRL', 200, 'cantitativ_valoric')")
        c.commit()
    with _db.get_conn(SCH) as c:
        yield c
        c.rollback()
    with _db.get_conn() as c:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
            cur.execute("DELETE FROM public.audit_log WHERE actiune = 'stoc_miscare_stearsa' AND detalii->>'schema' = %s", (SCH,))
        c.commit()


def _receptie(conn, numar, zi, cant, pret, status):
    """Factura primită `numar` cu nota ei 371 = 401 în starea `status` și intrarea ei în fișa articolului «Marfa A»."""
    suma = Decimal(str(cant)) * Decimal(str(pret))
    with conn.cursor() as cur:
        cur.execute("INSERT INTO facturi (numar, serie, data_emitere, directie, total, tva, tert_nume, tert_cui, status, tip) "
                    "VALUES (%s, 'F', %s, 'primita', %s, 0, 'FURNIZOR SRL', 'RO14399840', 'primita', 'factura') RETURNING id", (numar, zi, suma))
        fid = cur.fetchone()[0]
        cur.execute("INSERT INTO inregistrari (data, status, sursa, descriere, document_ref, factura_id) VALUES (%s, %s, 'facturi', 'Recepție', "
                    "%s, %s) RETURNING id", (zi, status, "Factură F nr. " + numar, fid))
        nid = cur.fetchone()[0]
        cur.execute("INSERT INTO inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s, '371', '401', %s)", (nid, suma))
    r = cv.intrare(conn, SCH, {"denumire": "Marfa A", "um": "buc", "data": zi.isoformat(), "cantitate": cant, "pret_unitar": pret,
                               "document": "Factură F nr. %s" % numar}, factura_id=fid)
    return nid, r["articol_id"], r["id"]


def _sold(conn, cant, pret, zi=Z1):
    """Soldul preluat (import, fără notă și fără document): intră în evidență."""
    return cv.intrare(conn, SCH, {"denumire": "Marfa A", "um": "buc", "data": zi.isoformat(), "cantitate": cant, "pret_unitar": pret,
                                  "document": "sold initial (import)"})["articol_id"]


def _iesire(conn, aid, zi, cant, doc):
    r = cv.iesire(conn, SCH, {"articol_id": aid, "data": zi.isoformat(), "cantitate": cant, "document": doc})
    assert "eroare" not in r, r
    return r["inregistrare_id"], r["id"], Decimal(r["valoare"])


def _valoare(conn, mid):
    with conn.cursor() as cur:
        cur.execute("SELECT m.valoare, l.suma FROM miscari_stoc m JOIN inregistrari_linii l ON l.inregistrare_id = m.inregistrare_id WHERE m.id = %s",
                    (mid,))
        v, s = cur.fetchone()
    assert v == s, (v, s)                              # mișcarea și rândul de cost al notei, aceeași valoare
    return v


def _validate(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM inregistrari WHERE status = 'validata'")
        return cur.fetchone()[0]


def test_fisa_spune_starea_fiecarui_rand_si_totalul_validat(conn):
    """Sold preluat 10 × 50 = 500 (fără notă, în evidență); recepția 1 validată 10 × 60 = 600; recepția 2 în ciornă 10 × 70 = 700;
    o mișcare a unui document fără notă (factura 3, 5 × 80 = 400) e numai în stocul fizic. Totalul validat = 20 buc., 1.100,00 lei, egal
    în fișă și în Stocuri; fizic 35 buc., 2.200,00 lei."""
    aid = _sold(conn, 10, 50)
    _receptie(conn, "1", Z1, 10, 60, "validata")
    _receptie(conn, "2", Z2, 10, 70, "ciorna")
    with conn.cursor() as cur:
        cur.execute("INSERT INTO facturi (numar, serie, data_emitere, directie, total, tva, tert_nume, status, tip) "
                    "VALUES ('3', 'F', %s, 'primita', 400, 0, 'FURNIZOR SRL', 'primita', 'factura') RETURNING id", (Z2,))
        f3 = cur.fetchone()[0]
    cv.intrare(conn, SCH, {"articol_id": aid, "data": Z2.isoformat(), "cantitate": 5, "pret_unitar": 80, "document": "Factură F nr. 3"},
               factura_id=f3)
    f = cv.fisa(conn, SCH, aid)
    assert [l["stare"] for l in f["linii"]] == ["fără notă", "validată", "ciornă", "fără notă"], f["linii"]
    assert f["linii"][0]["origine"].startswith("sold preluat") and f["linii"][3]["origine"].startswith("documentul nu are")
    assert f["total_validat"] == {"cantitate": "20.000", "valoare": "1100.00"}, f["total_validat"]
    assert f["total_fizic"] == {"cantitate": "35.000", "valoare": "2200.00"}, f["total_fizic"]
    a = next(x for x in cv.articole(conn, SCH) if x["id"] == aid)
    assert a["validat"] == f["total_validat"]


def test_iesirea_nu_se_valideaza_cat_receptia_anterioara_e_in_ciorna_apoi_se_valideaza(conn):
    """Sold 10 × 50 = 500; recepția 1 (05.10) 10 × 60 = 600, în ciornă; ieșirea de 4 buc. din 10.10: 4 × 1.100 / 20 = 220,00. Validarea
    ieșirii e refuzată și numește factura 1 și data ei; nicio notă nu se validează. După validarea recepției, ieșirea se validează la
    valoarea justificată 220,00. O recepție din aceeași zi cu id mai mare (10.10, după ieșire) nu blochează."""
    aid = _sold(conn, 10, 50)
    nr1, _a, _m1 = _receptie(conn, "1", Z1, 10, 60, "ciorna")
    nota, mid, val = _iesire(conn, aid, Z2, 4, "Factură F1A nr. 1 din 10.10.2026")
    assert val == Decimal("220.00")
    _receptie(conn, "9", Z2, 1, 1000, "ciorna")          # aceeași zi, după ieșire: nu intră în prefixul ei
    inainte = _validate(conn)
    r = _cq.valideaza_documentul(conn, SCH, nota)
    assert r.get("cod") == _sl.COD_PREFIX, r
    assert "Factură F nr. 1" in r["eroare"] and "05.10.2026" in r["eroare"] and "nr. 9" not in r["eroare"], r["eroare"]
    assert "Validează întâi" in r["eroare"]
    assert _validate(conn) == inainte
    assert _cq.valideaza_documentul(conn, SCH, nr1).get("ok")
    r = _cq.valideaza_documentul(conn, SCH, nota)
    assert r.get("ok"), r
    assert _valoare(conn, mid) == Decimal("220.00")


def test_intrarea_antedatata_reevalueaza_lantul_de_ciorne_o_singura_data(conn):
    """Lanț liber de două ciorne: sold 10 × 50; ieșirea A 15.10, 2 buc. = 100,00; ieșirea B 20.10, 4 buc. = 200,00. O recepție antedatată
    10.10 de 10 × 80 = 800 (CMP 1.300 / 20 = 65): A = 2 × 65 = 130,00; după A: 18 buc., 1.170,00; B = 4 × 65 = 260,00. Mișcarea și rândul
    notei se actualizează amândouă; a doua reevaluare nu mai scrie nimic."""
    aid = _sold(conn, 10, 50)
    _na, ma, va = _iesire(conn, aid, Z3, 2, "Factură F1A nr. 2 din 15.10.2026")
    _nb, mb, vb = _iesire(conn, aid, Z4, 4, "Factură F1A nr. 3 din 20.10.2026")
    assert (va, vb) == (Decimal("100.00"), Decimal("200.00"))
    _receptie(conn, "5", Z2, 10, 80, "ciorna")
    assert (_valoare(conn, ma), _valoare(conn, mb)) == (Decimal("130.00"), Decimal("260.00"))
    with conn.cursor() as cur:
        assert _sl.dupa_scriere(cur, SCH, [aid], None, "a doua rulare") == []


def test_doua_miscari_in_aceeasi_zi_in_ambele_ordini(conn):
    """Aceeași zi (10.10), sold 10 × 50: (a) recepția 10 × 80 ÎNAINTEA ieșirii de 5 -> ieșirea la CMP 65: 325,00; (b) ieșirea de 5 ÎNAINTEA
    recepției -> 250,00 (recepția cu id mai mare nu intră în prefixul ieșirii)."""
    aid = _sold(conn, 10, 50)
    _receptie(conn, "6", Z2, 10, 80, "validata")
    _n, m1, v1 = _iesire(conn, aid, Z2, 5, "Ieșire a")
    assert v1 == Decimal("325.00")
    with conn.cursor() as cur:
        cur.execute("SELECT max(id) FROM miscari_stoc")
        assert cur.fetchone()[0] == m1
    _n2, m2, v2 = _iesire(conn, aid, Z3, 5, "Ieșire b")
    _receptie(conn, "7", Z3, 10, 100, "ciorna")           # aceeași zi cu b, după ea
    assert _valoare(conn, m2) == v2 == Decimal("325.00")


def test_schimbarea_inaintea_unei_iesiri_validate_e_refuzata_fara_efect(conn):
    """Sold 10 × 50; ieșirea din 15.10 (2 buc., 100,00) VALIDATĂ. O recepție antedatată 10.10 la 80 ar schimba valoarea ei (130,00): refuz
    care numește ieșirea validată; nicio mișcare și nicio notă noi (tranzacția apelantului cade întreagă)."""
    aid = _sold(conn, 10, 50)
    nota, _mid, _v = _iesire(conn, aid, Z3, 2, "Factură F1A nr. 4 din 15.10.2026")
    assert _cq.valideaza_documentul(conn, SCH, nota).get("ok")
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM miscari_stoc"); m0 = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM inregistrari"); n0 = cur.fetchone()[0]
    with pytest.raises(_sl.RefuzLant) as e:
        _receptie(conn, "8", Z2, 10, 80, "ciorna")
    assert "F1A nr. 4" in e.value.detaliu["mesaj"] and "validate" in e.value.detaliu["mesaj"]
    conn.rollback()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM miscari_stoc"); assert cur.fetchone()[0] == m0
        cur.execute("SELECT count(*) FROM inregistrari"); assert cur.fetchone()[0] == n0
    # aceeași recepție la data permisă (după ieșirea validată) trece pe circuitul normal
    _receptie(conn, "8", Z4, 10, 80, "ciorna")


def test_stergerea_lasa_urma_iar_rollbackul_nu(conn):
    """Ștergerea unei mișcări (prin `stocuri_lant.sterge`, calea comună a ștergerilor) lasă urma: articolul, mișcarea, data, tipul,
    documentul, cantitatea, valoarea cu semn și motivul; urma se citește după dispariția rândului. Într-un rollback nu rămâne nimic."""
    aid = _sold(conn, 10, 50)
    _n, mid, _v = _iesire(conn, aid, Z3, 2, "Bon proba")
    conn.commit()
    with conn.cursor() as cur:
        _sl.sterge(cur, SCH, [mid], "proba de rollback")
    conn.rollback()
    with conn.cursor() as cur:
        assert _sl.urma_stergerilor(cur, SCH) == []
        cur.execute("UPDATE inregistrari SET status = 'ciorna'")
        _sl.sterge(cur, SCH, [mid], "proba F8")
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM miscari_stoc WHERE id = %s", (mid,))
        assert cur.fetchone()[0] == 0
        u = _sl.urma_stergerilor(cur, SCH, aid)
    assert len(u) == 1, u
    assert (u[0]["miscare_id"], u[0]["tip"], u[0]["document"], u[0]["cantitate"], u[0]["valoare_cu_semn"], u[0]["motiv"], u[0]["data"]) == \
        (mid, "iesire", "Bon proba", "2.000", "-100.00", "proba F8", "2026-10-15"), json.dumps(u, ensure_ascii=False, default=str)


def test_17_5_F12_reconstituirea_iesirii_echivalente_cu_53(conn):
    """[17.5-F12, pct. 9 a] Lanțul reconstituit al constatării F8 (ieșirea 53 a «Marfa A»; pe copia E_F11 perechile istorice lipsesc, deci regula se
    probează aici, pe schema efemeră, fără nicio scriere pe datele firmelor): sold 10 × 50 = 500; recepțiile anterioare 05.10 (10 × 60 = 600) și
    10.10 (10 × 80 = 800), ambele în ciornă; ieșirea echivalentă cu 53 la 15.10, 6 buc. = 6 × 1.900 / 30 = 380,00.
      · refuz cât o recepție anterioară e în ciornă (prima numită, apoi a doua după validarea primei);
      · după validarea ambelor recepții, ieșirea se validează la suma din prefix, 380,00;
      · după validare, o intervenție anterioară (o recepție antedatată 08.10, 1 × 1.000) se refuză fără efect: nicio mișcare, nicio notă."""
    aid = _sold(conn, 10, 50)
    r1, _a1, _m1 = _receptie(conn, "51", Z1, 10, 60, "ciorna")
    r2, _a2, _m2 = _receptie(conn, "52", Z2, 10, 80, "ciorna")
    nota, mid, val = _iesire(conn, aid, Z3, 6, "Factură F1A nr. 53 din 15.10.2026")
    assert val == Decimal("380.00")
    r = _cq.valideaza_documentul(conn, SCH, nota)
    assert r.get("cod") == _sl.COD_PREFIX and "nr. 51" in r["eroare"], r
    assert _cq.valideaza_documentul(conn, SCH, r1).get("ok")
    r = _cq.valideaza_documentul(conn, SCH, nota)
    assert r.get("cod") == _sl.COD_PREFIX and "nr. 52" in r["eroare"] and "nr. 51" not in r["eroare"], r
    assert _cq.valideaza_documentul(conn, SCH, r2).get("ok")
    r = _cq.valideaza_documentul(conn, SCH, nota)
    assert r.get("ok"), r
    assert _valoare(conn, mid) == Decimal("380.00")
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM miscari_stoc"); m0 = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM inregistrari"); n0 = cur.fetchone()[0]
    with pytest.raises(_sl.RefuzLant) as e:
        _receptie(conn, "54", datetime.date(2026, 10, 8), 1, 1000, "ciorna")
    assert "F1A nr. 53" in e.value.detaliu["mesaj"]
    conn.rollback()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM miscari_stoc"); assert cur.fetchone()[0] == m0
        cur.execute("SELECT count(*) FROM inregistrari"); assert cur.fetchone()[0] == n0
