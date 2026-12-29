"""core/jurnal_actiuni_expirare.py — [17.5-Z28, P19, AC1049] expirarea jurnalului acțiunilor la 12 luni (Termeni și condiții §8: «Aceste
înregistrări se păstrează 12 luni, apoi se șterg automat»). Jurnalul rămâne numai-adăugare (triggerul `jurnal_actiuni_numai_adaugare`,
17.5-L2): ștergerea trece numai prin funcția `public.jurnal_actiuni_expira(12)` (marcajul tranzacției și dreptul de ștergere, date și retrase în ea) și
numai pe rândurile mai vechi de 12 luni (migrarea 17.5-Z28). Nicio ștergere de mână (DECIZII, 27.12.2026, «Jurnalul: nicio ștergere de mână; expirarea la 12 luni rămâne»).
Rulat zilnic din cron (linia din docs/dovezi/17_5_Z28/crontab_jurnal_expirare.txt, de instalat la publicare)."""
from core import db

LUNI = 12


def ruleaza(conn=None):
    """Șterge rândurile jurnalului mai vechi de 12 luni. -> {"sterse": n}. Cu `conn` dat (proba), nu face commit."""
    if conn is not None:
        return {"sterse": _sterge(conn)}
    try:
        db.pool()
    except Exception:
        db.init_pool()
    with db.get_conn() as c:
        n = _sterge(c)
        c.commit()
    return {"sterse": n}


def _sterge(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT public.jurnal_actiuni_expira(%s)", (LUNI,))   # migrarea 17.5-Z28: dreptul de ștergere numai în tranzacția funcției
        r = cur.fetchone()
    return int(next(iter(r.values())) if isinstance(r, dict) else r[0])


if __name__ == "__main__":
    import datetime
    import json
    from core import cron
    cron.ruleaza("jurnal_actiuni_expirare", lambda: print("%s jurnal_actiuni_expirare: %s" % (
        datetime.datetime.now().isoformat(timespec="seconds"), json.dumps(ruleaza()))))
