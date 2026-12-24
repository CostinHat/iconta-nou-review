"""Comparația statului cu nota validată și perechea de corecții legată de nota înlocuită."""
from collections import defaultdict
from decimal import Decimal

from core import repo_contabilitate, salarii_contare


def blocheaza_luna(cur, schema, an, luna):
    cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s), %s)", (schema.strip('"'), an * 100 + luna))


def comparatie(cur, schema, nota, propunere):
    """Urmărește corecțiile validate; o pereche incompletă rămâne vizibilă până la validare."""
    while True:
        cur.execute(f"""SELECT id, numar, status FROM {schema}.inregistrari
            WHERE sursa='rectificare_stat' AND numar IN (%s,%s) ORDER BY numar""",
                    (f"STAT-N-{nota}", f"STAT-S-{nota}"))
        pereche = cur.fetchall()
        if not pereche:
            break
        if len(pereche) != 2 or any(status != 'validata' for _, _, status in pereche):
            return {"nota": nota, "in_validare": [i for i, _, _ in pereche]}
        nota = pereche[0][0]
    cur.execute(f"""SELECT cont_debit, cont_credit, centru_cost_id, sum(suma)
                      FROM {schema}.inregistrari_linii WHERE inregistrare_id=%s GROUP BY 1,2,3""", (nota,))
    vechi = {(d, c, cc): v for d, c, cc, v in cur.fetchall()}
    nou = defaultdict(Decimal)
    for n in propunere['note']:
        nou[n['debit'], n['credit'], n.get('centru_cost_id')] += Decimal(str(n['suma']))
    diferente = []
    for d, c, cc in sorted(vechi.keys() | nou.keys(), key=lambda k: (k[0], k[1], k[2] or 0)):
        a, b = vechi.get((d,c,cc), 0), nou.get((d,c,cc), 0)
        if a != b:
            diferente.append(dict(debit=d, credit=c, centru_cost_id=cc, jurnal=str(a), stat=str(b), diferenta=str(b-a)))
    return {"nota": nota, "diferente": diferente} if diferente else None


def scrie(cur, schema, an, luna, schimbare, note, baza_cam_stat=None):
    data, _, descr, document = salarii_contare.antet_nota(an, luna)
    veche = schimbare["nota"]
    def ciorna(litera, titlu):
        return repo_contabilitate.nota_cu_sursa_si_status(cur, data, f"STAT-{litera}-{veche}",
            titlu + " — " + descr, "rectificare_stat", "ciorna", document)[0]
    storno = ciorna("S", "Stornare")
    cur.execute(f"""INSERT INTO {schema}.inregistrari_linii
        (inregistrare_id,cont_debit,cont_credit,centru_cost_id,suma)
        SELECT %s,cont_debit,cont_credit,centru_cost_id,-suma FROM {schema}.inregistrari_linii
        WHERE inregistrare_id=%s""", (storno, veche))
    nou = ciorna("N", "Stat rectificat")
    for n in note:
        repo_contabilitate.adauga_linie_fara_schema(cur, nou, n["debit"], n["credit"], n["suma"], n.get("centru_cost_id"))
    if baza_cam_stat is not None:
        from core import repo_contracte_speciale
        cur.execute(f"SELECT baza_cam_stat FROM {schema}.inregistrari WHERE id=%s", (veche,))
        baza_veche = cur.fetchone()[0]
        if baza_veche is None:
            cur.execute(f"SELECT min(baza_stat_istoric) FROM {schema}.contracte_speciale_persoane WHERE stat_istoric_id=%s", (veche,))
            baza_veche = cur.fetchone()[0]
        if baza_veche is not None:
            repo_contracte_speciale.baza_stat(cur, schema, storno, -baza_veche)
        repo_contracte_speciale.baza_stat(cur, schema, nou, baza_cam_stat)
    return [storno, nou]
