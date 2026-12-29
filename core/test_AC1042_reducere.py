"""[AC1042] Diminuarea salariului de bază pierde facilitatea: stat/D112, a doua cale de control și adeverința."""
import os
from datetime import date
import psycopg2
import pytest
from core import d112_reconciliere as R, salariu_istoric as si, salarizare


@pytest.mark.parametrize("initial,nou,zi,an,luna,asteptat", [
    (5000, 4050, "2026-03-01", 2026, 3, 0), (5000, 4050, "2026-01-01", 2026, 5, 0), (5000, 4050, "2026-03-01", 2026, 2, None),
    (5000, 4325, "2027-01-01", 2027, 2, 0), (5000, 4325, "2026-12-01", 2027, 2, 200), (4050, 4325, "2026-07-01", 2026, 8, 200)])
def test_reducere(initial, nou, zi, an, luna, asteptat):
    assert os.environ["ICONTA_MEDIU"] == "test"
    c = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        q = c.cursor()
        q.execute("""insert into tenant_001.salariati(cnp,nume,prenume,data_angajare,part_time,ore_zi,functie_baza,tip_contract,
            scutit_contrib_minim,tichet_masa_valoare,copii_scolarizati,declaratie_copii,creat_la)
            values('1900101410017','Proba','Reducere','2025-01-05',false,8,true,'nedeterminata',false,0,0,false,now()) returning id""")
        sid = q.fetchone()[0]
        q.execute("insert into tenant_001.salariu_istoric(salariat_id,valabil_din,salariu_brut) values (%s,'2025-01-05',%s),(%s,%s,%s)",
                  (sid, initial, sid, zi, nou))
        if asteptat is None:   # luna dinaintea diminuării: salariul e peste minim, rămâne neatinsă
            assert not si.redus(q, "tenant_001", sid, an, luna, date(2025, 1, 5))
            return
        brut = nou
        n, z = si.zile_la_minim(q, "tenant_001", sid, an, luna, date(2025, 1, 5))
        r = salarizare.calcul_salariu(brut, la_data=date(an, luna, 1), facilitate_prorata=n / z)
        assert r["facilitate"] == asteptat
        g = [{"id": sid, "nume": "Proba", "cnp": "x", "cas": r["cas"], "cass": r["cass"]}]
        x = R.reconciliaza(c, "tenant_001", an, luna, g)
        assert sid in x["reconciliati"]
        assert not [d for d in x["divergente"] if d["salariat"] == sid]
    finally:
        c.rollback(); c.close()
