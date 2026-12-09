# -*- coding: utf-8 -*-
"""core/test_migrare_17_5_k1.py — probele migrării unice 17.5-K1 (core/migrare_17_5_k1.py) și ale canalului ei (lista explicită a
diferențelor, scripts/reguli_publicare_migrare.py::ASTEPTARI; verificarea după aplicare, core/migrari_registru.py::_firme_k1).

Totul într-o tranzacție ANULATĂ la sfârșit (schemele de probă `ztest_k1_*` dispar odată cu ea): atomicitatea, reaplicarea fără dubluri,
izolarea între firme, conservarea datelor, aceeași structură pe firmele noi (șablonul) și pe cele migrate (șablonul de dinainte + migrarea),
starea așteptată înainte (lista exactă) și refuzurile (migrare parțială, obiect străin, altă migrare restantă, stare necunoscută, rând
discordant), apoi confirmarea după aplicare.
"""
import os
import re
import sys

import psycopg2
import pytest

from core import audit_schema as au
from core import migrare_17_5_k1 as mk
from core import migrari_registru as mr
from core import tenant_provisioning as tp

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAD, "scripts"))
import reguli_publicare_migrare as rg   # noqa: E402

FISIER = "core/migrare_17_5_k1.py"
CHEIE = ("17.5-K1", FISIER)


def _sablon():
    return open(os.path.join(RAD, "tenant_template.sql"), encoding="utf-8").read()


def _sablon_inainte():
    """Șablonul de dinainte de K1: același fișier, fără blocul K1 (marcajele lui)."""
    t = _sablon()
    i, j = t.index("-- [17.5-K1, sesizările 3575–3578]"), t.index("-- [17.5-K1] sfârșit")
    return t[:i] + t[j + len("-- [17.5-K1] sfârșit"):]


@pytest.fixture
def conn():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("fără DATABASE_URL")
    try:
        c = psycopg2.connect(url)
    except Exception as e:   # noqa: BLE001
        pytest.skip("baza de test indisponibilă: %s" % e)
    try:
        yield c
    finally:
        c.rollback()
        c.close()


def _schema(cur, nume, sablon):
    cur.execute(tp.parametrizeaza_template(sablon, nume))


def _structura(cur, s):
    """Coloane (tip, nulabil, implicit normalizat), constrângeri (definiție) și indexuri (definiție), fără numele schemei."""
    cur.execute("SELECT table_name, column_name, data_type, is_nullable, column_default FROM information_schema.columns "
                "WHERE table_schema = %s ORDER BY 1, 2", (s,))
    col = [(t, c, d, n, (x or "").replace(s + ".", "<s>.")) for t, c, d, n, x in cur.fetchall()]
    cur.execute("SELECT t.relname, c.conname, pg_get_constraintdef(c.oid) FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid "
                "JOIN pg_namespace n ON n.oid = t.relnamespace WHERE n.nspname = %s ORDER BY 1, 2", (s,))
    cons = [(t, c, d.replace(s + ".", "<s>.")) for t, c, d in cur.fetchall()]
    cur.execute("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = %s ORDER BY 1", (s,))
    ix = [(n, d.replace(s + ".", "<s>.")) for n, d in cur.fetchall()]
    return col, cons, ix


def _date_probe(cur, s, ibanuri, asociati):
    cur.execute(f'INSERT INTO "{s}".firma_profil (id, nume, cui, iban, banca) VALUES (1, %s, %s, %s, %s)',
                ("Probă K1 %s SRL" % s, "RO" + "1" * 6, ibanuri[0][0], "Banca Probă"))
    for iban, valuta, n in ibanuri:
        for i in range(n):
            cur.execute(f'INSERT INTO "{s}".extras_linii (data, descriere, suma, valuta, tip, status, cont_extras) '
                        "VALUES (%s, 'probă', 10, %s, 'plata', 'nou', %s)", ("2099-11-%02d" % (i + 1), valuta, iban))
    for i, (nume, cota) in enumerate(asociati):
        cur.execute(f'INSERT INTO "{s}".asociati (nume, cnp, cota) VALUES (%s, %s, %s)', (nume, str(i + 1) * 13, cota))


def test_aceeasi_structura_pe_firmele_noi_si_pe_cele_migrate(conn):
    with conn.cursor() as cur:
        _schema(cur, "ztest_k1_nou", _sablon())
        _schema(cur, "ztest_k1_vechi", _sablon_inainte())
        mk.aplica_firma(conn, "ztest_k1_vechi")
        nou, vechi = _structura(cur, "ztest_k1_nou"), _structura(cur, "ztest_k1_vechi")
    assert nou[0] == vechi[0], "coloanele diferă"
    assert nou[1] == vechi[1], "constrângerile diferă"
    assert nou[2] == vechi[2], "indexurile diferă"


def test_conversia_reaplicarea_si_conservarea(conn):
    with conn.cursor() as cur:
        _schema(cur, "ztest_k1_a", _sablon_inainte())
        _date_probe(cur, "ztest_k1_a", [("RO49 AAAA 1B31 0075 9384 0000", False, 2), ("RO78INGB0000999900000339", False, 3),
                                         ("RO11INGB0000999900000777", True, 1)], [("Asociat Unu", 60), ("Asociat Doi", 40)])
        cur.execute('INSERT INTO "ztest_k1_a".asociati_istoric (cnp, nume, cota, valabil_pana_la) VALUES (%s, %s, 50, DATE %s)',
                    ("1" * 13, "Asociat Unu", "2099-01-31"))
        cur.execute('SELECT id, cont_extras, suma, valuta FROM "ztest_k1_a".extras_linii ORDER BY id')
        linii_inainte = cur.fetchall()
        mk.aplica_firma(conn, "ztest_k1_a")
        cur.execute('SELECT iban, cont_contabil, valuta, de_clarificat, sursa, banca FROM "ztest_k1_a".conturi_bancare ORDER BY iban')
        conturi = cur.fetchall()
        # cele două IBAN-uri în lei au fost pe 5121 (de clarificat: împart contul); cel în valută pe 5124; banca numai la IBAN-ul firmei
        assert conturi == [("RO11INGB0000999900000777", "5124", "EUR", False, "migrare", None),
                           ("RO49AAAA1B31007593840000", "5121", "RON", True, "migrare", "Banca Probă"),
                           ("RO78INGB0000999900000339", "5121", "RON", True, "migrare", None)]
        cur.execute('SELECT l.id, l.cont_extras, l.suma, l.valuta FROM "ztest_k1_a".extras_linii l ORDER BY l.id')
        assert cur.fetchall() == linii_inainte, "liniile de extras (cont_extras, sume) se păstrează neschimbate"
        cur.execute('SELECT count(*) FROM "ztest_k1_a".extras_linii l JOIN "ztest_k1_a".conturi_bancare c ON c.id = l.cont_bancar_id '
                    "WHERE upper(replace(l.cont_extras, ' ', '')) = c.iban")
        assert cur.fetchone()[0] == 6
        cur.execute('SELECT nume, cota, cota_beneficii FROM "ztest_k1_a".asociati ORDER BY nume')
        assert [(n, float(c), float(b)) for n, c, b in cur.fetchall()] == [("Asociat Doi", 40, 40), ("Asociat Unu", 60, 60)]
        cur.execute('SELECT cota, cota_beneficii, valabil_pana_la FROM "ztest_k1_a".asociati_istoric')
        assert [(float(a), float(b), str(c)) for a, b, c in cur.fetchall()] == [(50, 50, "2099-01-31")]
        cur.execute('SELECT inchidere_lunara_121 FROM "ztest_k1_a".firma_profil')
        assert cur.fetchone()[0] is False, "opțiunea închiderii lunare pornește oprită"
        cur.execute('SELECT count(*) FROM "ztest_k1_a".vector_fiscal_perioade')
        assert cur.fetchone()[0] == 0, "nicio perioadă inventată a vectorului fiscal"
        stare = _numere(cur, "ztest_k1_a")
        mk.aplica_firma(conn, "ztest_k1_a")   # reaplicarea
        assert _numere(cur, "ztest_k1_a") == stare, "reaplicarea nu dublează nimic"


def _numere(cur, s):
    cur.execute(f'''SELECT (SELECT count(*) FROM "{s}".conturi_bancare), (SELECT count(*) FROM "{s}".extras_linii),
                           (SELECT count(*) FROM "{s}".asociati), (SELECT count(*) FROM "{s}".asociati_istoric),
                           (SELECT string_agg(id || ':' || coalesce(cont_bancar_id::text, '-'), ',' ORDER BY id) FROM "{s}".extras_linii)''')
    return cur.fetchone()


def test_izolarea_intre_firme(conn):
    with conn.cursor() as cur:
        _schema(cur, "ztest_k1_a", _sablon_inainte())
        _schema(cur, "ztest_k1_b", _sablon_inainte())
        _date_probe(cur, "ztest_k1_a", [("RO49AAAA1B31007593840000", False, 1)], [])
        _date_probe(cur, "ztest_k1_b", [("RO78INGB0000999900000339", False, 1)], [])
        mk.aplica_firma(conn, "ztest_k1_a")
        mk.aplica_firma(conn, "ztest_k1_b")
        cur.execute('SELECT iban FROM "ztest_k1_a".conturi_bancare')
        assert cur.fetchall() == [("RO49AAAA1B31007593840000",)]
        cur.execute('SELECT iban FROM "ztest_k1_b".conturi_bancare')
        assert cur.fetchall() == [("RO78INGB0000999900000339",)]
        # o singură firmă, un singur IBAN: contul nu e de clarificat
        cur.execute('SELECT de_clarificat FROM "ztest_k1_b".conturi_bancare')
        assert cur.fetchone()[0] is False


def test_atomicitatea(conn):
    """O schemă care nu poate primi migrarea oprește tot: nimic din ce s-a aplicat înainte în aceeași tranzacție nu rămâne."""
    with conn.cursor() as cur:
        _schema(cur, "ztest_k1_a", _sablon_inainte())
        _schema(cur, "ztest_k1_b", _sablon_inainte())
        cur.execute('DROP TABLE "ztest_k1_b".asociati_istoric')
        cur.execute("SAVEPOINT k1")
        with pytest.raises(psycopg2.Error):
            for s in ("ztest_k1_a", "ztest_k1_b"):
                mk.aplica_firma(conn, s)
        cur.execute("ROLLBACK TO SAVEPOINT k1")
        cur.execute("SELECT to_regclass('ztest_k1_a.conturi_bancare')")
        assert cur.fetchone()[0] is None


# ---------- canalul: lista explicită ----------
def _plan(digest="a" * 64):
    return rg.Plan("17.5-K1", "c" * 40, "e" * 40, FISIER, digest, "asociati", "cota_beneficii")


def _drift_inainte(conn, scheme):
    rap, _ref = au.auditeaza(conn, scheme, _sablon())
    return {s: d for s, d in rap.items() if au.are_drift_hard(d)}


def test_asteptarile_sunt_exact_diferentele_migrarii(conn):
    """Lista fixată în scripts/reguli_publicare_migrare.py = ce lipsește unei firme de dinainte față de șablonul K1, iar lipsurile
    publice = ce raportează verificarea pe o schemă public fără coloanele K1."""
    with conn.cursor() as cur:
        _schema(cur, "ztest_k1_a", _sablon_inainte())
        d = _drift_inainte(conn, ["ztest_k1_a"])["ztest_k1_a"]
        a = rg.ASTEPTARI[CHEIE]
        assert d["tabele_lipsa"] == a["tabele_lipsa"] and d["coloane_lipsa"] == a["coloane_lipsa"]
        assert not (d["tip_dif"] or d["nullable_dif"] or d["triggere_lipsa"])
        for col in ("acoperita_de", "acoperita_la", "alerta_escaladare_la"):
            cur.execute("ALTER TABLE public.raportari DROP COLUMN IF EXISTS %s" % col)
        assert mr._public_k1(cur) == a["public_lipsa"]
        mk.aplica_public(conn)
        assert mr._public_k1(cur) == []


def test_situatia_lista_asteapta_numai_starea_exacta():
    a = rg.ASTEPTARI[CHEIE]
    p = _plan()
    lipsa = [(FISIER, p.digest)]
    rap = dict(tabele_lipsa=list(a["tabele_lipsa"]), coloane_lipsa=dict(a["coloane_lipsa"]), tip_dif=[], nullable_dif=[],
               triggere_lipsa=[], tabele_extra=[], coloane_extra={})
    drift = {"tenant_001": rap, "tenant_002": dict(rap)}
    scheme = ["tenant_001", "tenant_002"]
    assert rg.situatie_lista(p, lipsa, drift, scheme, a["public_lipsa"]) == "asteapta_migrare"
    assert rg.situatie_lista(p, [], {}, scheme, []) == "pregatit"
    refuzuri = {
        "migrare parțială (o schemă deja migrată)": (lipsa, {"tenant_001": rap}, scheme, a["public_lipsa"]),
        "migrare parțială (public)": (lipsa, drift, scheme, a["public_lipsa"][1:]),
        "obiect străin (altă coloană)": (lipsa, {"tenant_001": rap, "tenant_002": dict(rap, coloane_lipsa=dict(
            a["coloane_lipsa"], clienti=["x"]))}, scheme, a["public_lipsa"]),
        "obiect străin (tabelă prezentă)": (lipsa, {"tenant_001": rap, "tenant_002": dict(rap, tabele_lipsa=["vector_fiscal_perioade"])},
                                            scheme, a["public_lipsa"]),
        "derivă independentă": (lipsa, {"tenant_001": rap, "tenant_002": dict(rap, tip_dif=[("asociati", "cota", "a", "b")])},
                                scheme, a["public_lipsa"]),
        "altă migrare restantă": (lipsa + [("core/migrare_alta.py", "b" * 64)], drift, scheme, a["public_lipsa"]),
        "alt digest": ([(FISIER, "b" * 64)], drift, scheme, a["public_lipsa"]),
        "stare necunoscută": (None, drift, scheme, a["public_lipsa"]),
        "public necunoscută": (lipsa, drift, scheme, None),
    }
    for motiv, args in refuzuri.items():
        with pytest.raises(rg.Refuz):
            rg.situatie_lista(p, *args)
            pytest.fail(motiv)
    # celelalte planuri nu au listă: rămân pe regula unei singure coloane
    with pytest.raises(rg.Refuz):
        rg.situatie_lista(rg.Plan("17.5-X", "c" * 40, "e" * 40, "core/migrare_x.py", "a" * 64, "t", "c"), lipsa, drift, scheme, [])


def _ev(conn, p, scheme, randuri, rulat_la):
    with conn.cursor() as cur:
        public = mr._public_k1(cur)
        schema = public + mr._firme_k1(cur, scheme, rulat_la)
    rap, _ref = au.auditeaza(conn, scheme, _sablon())
    drift = {s: d for s, d in rap.items() if au.are_drift_hard(d)}
    lipsa = [] if randuri else [(FISIER, p.digest)]
    return dict(lipsa=lipsa, drift=drift, randuri=randuri, schema=schema, scheme=scheme, public=public, motiv=None)


def test_decizia_inainte_si_dupa_aplicare(conn, monkeypatch):
    """Înainte: «asteapta_migrare»; un rând discordant în registru = refuz. După: «pregatit» numai cu rândul exact și cu toate
    obiectele și datele migrate; o legătură lipsă sau date neconvertite = refuz."""
    import datetime
    p = _plan()
    # schemele de probă țin locul firmelor; public pornește fără coloanele K1
    monkeypatch.setattr(au, "_schemele_tenant", lambda cur: ["ztest_k1_a", "ztest_k1_b"])
    with conn.cursor() as cur:
        for s in ("ztest_k1_a", "ztest_k1_b"):
            _schema(cur, s, _sablon_inainte())
        _date_probe(cur, "ztest_k1_a", [("RO49AAAA1B31007593840000", False, 2)], [("Asociat Unu", 100)])
        for col in ("acoperita_de", "acoperita_la", "alerta_escaladare_la"):
            cur.execute("ALTER TABLE public.raportari DROP COLUMN IF EXISTS %s" % col)
    scheme = ["ztest_k1_a", "ztest_k1_b"]
    ev = _ev(conn, p, scheme, [], None)
    ev["drift"] = {("tenant_00%d" % i): d for i, d in enumerate(ev["drift"].values(), 1)}   # forma numelor reale de firmă
    ev["scheme"] = sorted(ev["drift"])
    assert mr.decizie_plan(ev, p) == ("asteapta_migrare", "")
    discordant = dict(ev, randuri=[(FISIER, "b" * 64, "rulata", "x")])
    assert mr.decizie_plan(discordant, p)[0] == "refuz"
    with conn.cursor() as cur:
        mk.aplica_public(conn)
        for s in scheme:
            mk.aplica_firma(conn, s)
        cur.execute("SELECT now() + interval '1 second'")
        rulat_la = cur.fetchone()[0]
    exact = [(FISIER, p.digest, "rulata", p.e)]
    ev = _ev(conn, p, scheme, exact, rulat_la)
    assert ev["schema"] == [] and not ev["drift"]
    assert mr.decizie_plan(ev, p) == ("pregatit", "")
    assert mr.decizie_plan(dict(ev, randuri=[(FISIER, p.digest, "rulata", "f" * 40)]), p)[0] == "refuz"
    with conn.cursor() as cur:
        cur.execute("SAVEPOINT k1d")
        cur.execute('UPDATE "ztest_k1_a".asociati SET cota_beneficii = NULL, creat_la = %s', (rulat_la - datetime.timedelta(days=1),))
        ev2 = _ev(conn, p, scheme, exact, rulat_la)
        assert mr.decizie_plan(ev2, p)[0] == "refuz" and any("cota de beneficii" in m for m in ev2["schema"])
        cur.execute("ROLLBACK TO SAVEPOINT k1d")
        cur.execute('ALTER TABLE "ztest_k1_b".extras_linii DROP CONSTRAINT extras_linii_cont_bancar_fk')
        ev3 = _ev(conn, p, scheme, exact, rulat_la)
        assert mr.decizie_plan(ev3, p)[0] == "refuz" and any("extras_linii_cont_bancar_fk" in m for m in ev3["schema"])


def test_declaratia_lotului_numeste_migrarea_si_un_martor_real():
    import json
    d = json.load(open(os.path.join(RAD, "docs/dovezi/17_5_K1/migrare_asteptata.json"), encoding="utf-8"))
    assert set(d) == rg.CHEI_DECLARATIE and d["lot"] == "17.5-K1" and d["fisier"] == FISIER
    import hashlib
    assert d["digest"] == hashlib.sha256(open(os.path.join(RAD, FISIER), "rb").read()).hexdigest()
    assert (d["tabel"], d["coloana"]) in mr.K1_COLOANE
    assert re.search(r"ADD COLUMN IF NOT EXISTS %s\b" % d["coloana"], open(os.path.join(RAD, FISIER), encoding="utf-8").read())
