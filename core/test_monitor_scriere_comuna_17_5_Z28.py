# -*- coding: utf-8 -*-
"""[17.5-Z28, P20, AC1064] Scrierea comună a actului din portal (marcajul `portal_act`) și a alertelor lui (`portal_alerta`), pe baza de test, prin
`monitor_fiscal.ruleaza_portal` cu portalul și analiza simulate (nimic trimis în afară): o eroare la a doua scriere nu lasă marcajul — actul
rămâne necitit și se reia la rularea următoare; fără eroare, marcajul și alerta se scriu împreună. Datele de probă se șterg la capăt."""
import datetime as dt
import time

import pytest

from core import db


def _db_ok():
    try:
        db.init_pool()
        with db.get_conn():
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")


@pytest.fixture
def act(monkeypatch):
    from core import monitor_fiscal as m
    doc = "z28-%d" % (time.time() * 1000)
    monkeypatch.setattr(m, "PORTAL_EMITENTI", {"3": "Guvernul României"})
    monkeypatch.setattr(m, "acte_portal", lambda e, *a: [(doc, "")])
    monkeypatch.setattr(m, "text_act", lambda i: ("Ordonanță privind impozitul pe venit", "impozit"))
    monkeypatch.setattr(m, "analizeaza", lambda t: [{"titlu": "Alertă de probă %s" % doc, "rezumat": "impozit", "directie": "necunoscut"}])
    monkeypatch.setattr(m, "CADERI", [])
    yield m, doc
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("DELETE FROM public.alerte_fiscale WHERE titlu IN (%s, %s)", (m._marcaj(doc), "Alertă de probă %s" % doc))
        c.commit()


def _marcat(m, doc):
    from core import repo_monitor_fiscal as rp
    with db.get_conn() as c, c.cursor() as cur:
        r = rp.select_marcaj(cur, "portal_act", m._marcaj(doc))
        c.rollback()
    return bool(r)


def test_eroare_la_a_doua_scriere_nu_lasa_marcajul(act, monkeypatch):
    from core import repo_monitor_fiscal as rp
    m, doc = act
    original = rp.insert_public

    def insert(cur, sursa, *a, **k):
        if sursa == "portal_alerta":
            raise RuntimeError("cădere la a doua scriere (probă)")
        return original(cur, sursa, *a, **k)
    monkeypatch.setattr(rp, "insert_public", insert)
    with pytest.raises(RuntimeError):
        m.ruleaza_portal(azi=dt.date(2026, 12, 29))
    assert not _marcat(m, doc)


def test_fara_eroare_marcajul_si_alerta_se_scriu_impreuna(act):
    m, doc = act
    m.ruleaza_portal(azi=dt.date(2026, 12, 29))
    assert _marcat(m, doc)
    with db.get_conn() as c, c.cursor() as cur:
        cur.execute("SELECT count(*) FROM public.alerte_fiscale WHERE sursa = 'portal_alerta' AND titlu = %s", ("Alertă de probă %s" % doc,))
        assert cur.fetchone()[0] == 1
        c.rollback()
