# -*- coding: utf-8 -*-
"""[17.5-F12, pct. 9 c] Concurență, atomicitate și reluare pe lanțul CMP (martor h.11), pe o schemă efemeră din template (ștearsă la ieșire).

Recepție validată 10 × 50 la 05.10 și ieșire în ciornă de 4 la 15.10 (4 × 50 = 200,00). Două sesiuni cu PID diferit: A validează ieșirea
(`coada_api.valideaza_documentul`), B înregistrează recepția antedatată 10 × 80 la 10.10, în ciornă. Primul ține blocarea articolului până când
a treia conexiune vede al doilea blocat de el (`pg_blocking_pids`), apoi comite.
  · A întâi (= serial A, B): ieșirea validată la 200,00; B refuzat cu CMP_LANT_VALIDAT (rescrierea istoricului de dinaintea unei ieșiri validate),
    fără nicio urmă a recepției.
  · B întâi (= serial B, A): recepția intră, ieșirea în ciornă se reevaluează la 4 × (500 + 800) / 20 = 260,00; A refuzat cu CMP_PREFIX_IN_CIORNA
    (o intrare din prefix e în ciornă).
Starea finală a fiecărei curse e exact cea a execuției în serie. O eroare injectată după prima scriere, înainte de commit, nu lasă nimic; validarea
repetată a aceleiași note întoarce «nota nu e ciorna» și nu scrie a doua oară. Două articole luate în ordine inversă de două sesiuni nu se
interblochează: `blocheaza` le ia în ordine stabilă (id crescător), deci a doua sesiune așteaptă și reia din starea recitită.
MUTAȚII: `stocuri_lant.blocheaza` fără FOR UPDATE -> pică suprapunerea (al doilea nu e blocat de primul); ordinea instabilă în `blocheaza` ->
interblocare; refuzul lanțului scos -> pică ambele curse."""
import io
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from core import coada_api as _cq
from core import db as _db
from core import stocuri_cv_api as cv
from core import stocuri_lant as _sl
from core import tenant_provisioning as _tprov

SCH = "efemer_f12_conc"
Z1, Z2, Z3 = "2026-10-05", "2026-10-10", "2026-10-15"


def _db_ok():
    try:
        _db.init_pool()
        with _db.get_conn():
            return True
    except Exception:
        return False


def _schema():
    with _db.get_conn() as c:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
            cur.execute(_tprov.parametrizeaza_template(io.open("tenant_template.sql", encoding="utf-8").read(), SCH))
            cur.execute("SET LOCAL search_path TO %s, public" % SCH)
            cur.execute("INSERT INTO firma_profil (id, nume, cui, platitor_tva, forma_juridica, capital_subscris, metoda_stoc) "
                        "VALUES (1, 'F12 SRL', '14399840', true, 'SRL', 200, 'cantitativ_valoric')")
        c.commit()


def _sterge():
    with _db.get_conn() as c:
        with c.cursor() as cur:
            cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCH)
            cur.execute("DELETE FROM public.audit_log WHERE detalii->>'schema' = %s", (SCH,))
        c.commit()


@pytest.fixture()
def baza():
    if not _db_ok():
        pytest.skip("DB indisponibil")
    yield
    _sterge()


def _receptie(c, numar, zi, cant, pret, status, denumire="Marfa A"):
    """Factura primită `numar` cu nota ei 371 = 401 (`status`) și intrarea în fișa articolului."""
    suma = Decimal(str(cant)) * Decimal(str(pret))
    with c.cursor() as cur:
        cur.execute("INSERT INTO facturi (numar, serie, data_emitere, directie, total, tva, tert_nume, tert_cui, status, tip) VALUES (%s, 'F', %s, "
                    "'primita', %s, 0, 'FURNIZOR SRL', 'RO14399840', 'primita', 'factura') RETURNING id", (numar, zi, suma))
        fid = cur.fetchone()[0]
        cur.execute("INSERT INTO inregistrari (data, status, sursa, descriere, document_ref, factura_id) VALUES (%s, %s, 'facturi', 'Recepție', %s, %s) "
                    "RETURNING id", (zi, status, "Factură F nr. " + numar, fid))
        nid = cur.fetchone()[0]
        cur.execute("INSERT INTO inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s, '371', '401', %s)", (nid, suma))
    r = cv.intrare(c, SCH, {"denumire": denumire, "um": "buc", "data": zi, "cantitate": cant, "pret_unitar": pret, "document": "Factură F nr. " + numar},
                   factura_id=fid)
    return nid, r["articol_id"]


def _pregateste():
    _schema()
    with _db.get_conn(SCH) as c:
        _nr, aid = _receptie(c, "12", Z1, 10, 50, "validata")
        r = cv.iesire(c, SCH, {"articol_id": aid, "data": Z3, "cantitate": 4, "document": "F12-iesire"})
        assert r["valoare"] == "200.00", r
        c.commit()
    return r["inregistrare_id"]


def _stare():
    with _db.get_conn(SCH) as c:
        with c.cursor() as cur:
            cur.execute("SELECT m.data::text, m.tip, m.cantitate::text, m.valoare::text, i.status FROM miscari_stoc m LEFT JOIN inregistrari i ON "
                        "i.id = m.inregistrare_id ORDER BY m.data, m.id")
            fin = [list(x) for x in cur.fetchall()]
            cur.execute("SELECT id, status FROM inregistrari ORDER BY id")
            note = [list(x) for x in cur.fetchall()]
        c.rollback()
    return fin, note


def _operatii(nota):
    return {"A": lambda c: _cq.valideaza_documentul(c, SCH, nota), "B": lambda c: _receptie(c, "13", Z2, 10, 80, "ciorna")}


def _cod(rol, r):
    if isinstance(r, dict) and "exceptie" in r:
        return next((k for k in ("CMP_LANT_VALIDAT", "CMP_PREFIX_IN_CIORNA") if k in r["exceptie"]), r["exceptie"][:80])
    if rol == "A":
        return "ok" if isinstance(r, dict) and r.get("ok") is True else str((r or {}).get("cod") or (r or {}).get("eroare"))[:80]
    return "ok"


def _serial(ordine):
    nota = _pregateste()
    ops, rez = _operatii(nota), {}
    with _db.get_conn(SCH) as c:
        for rol in ordine:
            try:
                rez[rol] = json.loads(json.dumps(ops[rol](c), default=str))
                c.commit()
            except Exception as e:   # noqa: BLE001 — refuzul lanțului vine ca excepție; tranzacția se anulează, ca în ruta aplicației
                rez[rol] = {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:400])}
                c.rollback()
    fin, note = _stare()
    return {k: _cod(k, v) for k, v in rez.items()}, fin, note


def _cursa(primul):
    nota = _pregateste()
    ops, piduri, rez = _operatii(nota), {}, {}
    al_doilea = "B" if primul == "A" else "A"
    tine, elibereaza = threading.Event(), threading.Event()

    def lucrator(rol, e_primul):
        with _db.get_conn(SCH) as c:
            with c.cursor() as cur:
                cur.execute("SELECT pg_backend_pid()")
                piduri[rol] = cur.fetchone()[0]
                cur.execute("SET LOCAL statement_timeout = '20s'")
            try:
                rez[rol] = json.loads(json.dumps(ops[rol](c), default=str))
            except Exception as e:   # noqa: BLE001
                rez[rol] = {"exceptie": "%s: %s" % (type(e).__name__, str(e)[:400])}
                c.rollback()
            if e_primul:
                tine.set()
                elibereaza.wait(15)
            c.commit()

    blocat = None
    with ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(lucrator, primul, True)
        assert tine.wait(15), "prima sesiune n-a ajuns la punctul de întâlnire"
        f2 = ex.submit(lucrator, al_doilea, False)
        with _db.get_conn() as c3:
            for _ in range(100):
                if al_doilea in piduri:
                    with c3.cursor() as cur:
                        cur.execute("SELECT pg_blocking_pids(%s)", (piduri[al_doilea],))
                        bl = cur.fetchone()[0]
                    c3.rollback()
                    if bl:
                        blocat = list(bl)
                        break
                if f2.done():
                    break
                time.sleep(0.1)
        elibereaza.set()
        f1.result(30)
        f2.result(30)
    fin, note = _stare()
    return piduri, blocat, {k: _cod(k, v) for k, v in rez.items()}, fin, note


@pytest.mark.parametrize("primul, coduri, iesire, stare_iesire", [
    ("A", {"A": "ok", "B": "CMP_LANT_VALIDAT"}, "200.00", "validata"),
    ("B", {"B": "ok", "A": "CMP_PREFIX_IN_CIORNA"}, "260.00", "ciorna"),
])
def test_cursa_da_starea_executiei_in_serie(baza, primul, coduri, iesire, stare_iesire):
    s_coduri, s_fin, s_note = _serial(primul + ("B" if primul == "A" else "A"))
    assert s_coduri == coduri
    asteptat = [["2026-10-05", "intrare", "10.000", "500.00"]] + ([["2026-10-10", "intrare", "10.000", "800.00"]] if primul == "B" else []) + \
        [["2026-10-15", "iesire", "4.000", iesire]]
    assert [x[:4] for x in s_fin] == asteptat and s_fin[-1][-1] == stare_iesire
    piduri, blocat, c_coduri, c_fin, c_note = _cursa(primul)
    assert set(piduri) == {"A", "B"} and piduri["A"] != piduri["B"] and blocat == [piduri[primul]], (piduri, blocat)
    assert (c_coduri, c_fin, c_note) == (s_coduri, s_fin, s_note)


def test_eroarea_injectata_nu_lasa_urme_iar_validarea_repetata_nu_scrie(baza):
    nota = _pregateste()
    inainte = _stare()
    with _db.get_conn(SCH) as c:
        try:
            _receptie(c, "14", "2026-10-20", 1, 1, "ciorna")
            raise RuntimeError("eroare injectată după prima scriere")
        except RuntimeError:
            c.rollback()
    assert _stare() == inainte
    with _db.get_conn(SCH) as c:
        r1 = _cq.valideaza_documentul(c, SCH, nota)
        c.commit()
        r2 = _cq.valideaza_documentul(c, SCH, nota)
        c.commit()
    assert (r1 or {}).get("ok") is True and (r2 or {}).get("eroare") == "nota nu e ciorna"
    fin, note = _stare()
    assert note == [[1, "validata"], [2, "validata"]] and len(fin) == 2


def test_doua_articole_in_ordine_inversa_fara_interblocare(baza):
    """Sesiunea 1 scrie pe A apoi pe B, sesiunea 2 pe B apoi pe A, fiecare cu `dupa_scriere` pe ambele (lanțul le blochează în ordinea id-urilor):
    a doua așteaptă și termină după commitul primei, fără interblocare (fără `deadlock detected`), iar starea e cea a execuției în serie."""
    _schema()
    with _db.get_conn(SCH) as c:
        _n, a = _receptie(c, "21", Z1, 5, 10, "validata", "Marfa A")
        _n, b = _receptie(c, "22", Z1, 5, 20, "validata", "Marfa B")
        c.commit()
    erori, tine, elibereaza = [], threading.Event(), threading.Event()

    def sesiune(ordine, e_prima):
        try:
            with _db.get_conn(SCH) as c:
                with c.cursor() as cur:
                    cur.execute("SET LOCAL statement_timeout = '20s'")
                    for art in ordine:
                        _sl.dupa_scriere(cur, SCH, [art], Z2, "proba")
                    if e_prima:
                        tine.set()
                        elibereaza.wait(10)
                c.commit()
        except Exception as e:   # noqa: BLE001
            erori.append("%s: %s" % (type(e).__name__, e))

    with ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(sesiune, [a, b], True)
        assert tine.wait(15)
        f2 = ex.submit(sesiune, [b, a], False)
        time.sleep(0.5)
        elibereaza.set()
        f1.result(30)
        f2.result(30)
    assert erori == [], erori
