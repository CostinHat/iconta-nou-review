"""Persoana, nota justificativă și intervalul fiscal al contractelor speciale."""
from datetime import date
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from core import chei_unice, erori


# Sufixele scrise de nota_contract_special înaintea evidenței nominale.
ISTORIC = """n.sursa IN ('operatiuni','salarii') AND
             (right(n.descriere,11)=' - L52/2011' OR right(n.descriere,19)=' - art. 76(2)g/i CF')"""


def _baza_stat_vechi(cur, schema, nota_id):
    """Leagă baza de o dovadă. La lipsa acordului verificabil, validarea oprește nota."""
    from core import salarii_contare, salarii_rectificare
    s = sql.Identifier(schema)
    cur.execute(sql.SQL("""SELECT i.id, n.data FROM {}.inregistrari n JOIN {}.inregistrari i
            ON i.numar='SAL '||to_char(n.data,'MM/YYYY') AND i.sursa='salarii' AND i.status='validata'
            WHERE n.id=%s AND i.baza_cam_stat IS NULL ORDER BY i.id LIMIT 2""").format(s,s), (nota_id,))
    state = cur.fetchall()
    if len(state) != 1:
        return None,None
    stat, data = state[0]
    cur.execute(sql.SQL("SELECT DISTINCT baza_stat_istoric FROM {}.contracte_speciale_persoane WHERE stat_istoric_id=%s")
                .format(s), (stat,))
    existente = cur.fetchall()
    if existente:
        if len(existente)!=1:
            raise ValueError("Bazele documentate pe statul vechi sunt contradictorii.")
        return stat, existente[0][0]
    # Propunerea salarială folosește chiar D112 CIM, iar comparația confruntă toate conturile și centrele notei vechi.
    cur.execute("SELECT current_setting('search_path')")
    cale = cur.fetchone()[0]
    cur.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(s))
    prop = salarii_contare.propunere(cur.connection, schema, data.year, data.month)
    diferenta = salarii_rectificare.comparatie(cur,schema,stat,prop)
    cur.execute("SELECT set_config('search_path',%s,true)",(cale,))
    if diferenta:
        raise ValueError("Statul istoric diferă pe conturi de statul recalculat. Rezolvă diferența în Contabilizează statul.")
    return stat,prop["baza_cam_stat"]


def inscrie(cur, schema, nota_id, brut, persoana):
    cheia = sql.Identifier(schema)
    with cur.connection.cursor() as c:
        sid, baza = _baza_stat_vechi(c,schema,nota_id) if persoana["fel"] in ("mandat","director") else (None,None)
    with chei_unice.refuza_dublura(cur, ("contracte_speciale_persoane_pkey",), lambda cur, e: erori.Conflict(
            "Nota are deja persoana completată: altă salvare a înregistrat-o între timp. Reîncarcă ecranul.")):   # [AC980]
        cur.execute(sql.SQL("""INSERT INTO {}.contracte_speciale_persoane
            (nota_id,brut,fel,cnp,nume,prenume,casa_sn,data_intrare,zile,ore,norma,pensionar,stat_istoric_id,baza_stat_istoric)
            VALUES (%(nota)s,%(brut)s,%(fel)s,%(cnp)s,%(nume)s,%(prenume)s,%(casa_sn)s,
                    %(data_intrare)s,%(zile)s,%(ore)s,%(norma)s,%(pensionar)s,%(stat)s,%(baza)s)""").format(cheia),
                    dict(persoana, nota=nota_id, brut=brut,stat=sid,baza=baza))


def nota_veche(cur, schema, nota_id):
    cheia = sql.Identifier(schema)
    cur.execute(sql.SQL("""SELECT n.data,n.status,n.descriere FROM {}.inregistrari n WHERE n.id=%s
                        AND (""" + ISTORIC + """) AND NOT EXISTS(SELECT 1 FROM {}.contracte_speciale_persoane
                        WHERE nota_id=n.id) FOR UPDATE OF n""").format(cheia,cheia), (nota_id,))
    return cur.fetchone()


def fara_persoana(cur, schema):
    """[{id, eticheta, descriere}]: notele vechi de contract special fără persoană, numite ca în Registrul jurnal."""
    from core import eticheta_nota
    cheia = sql.Identifier(schema)
    cur.execute(sql.SQL("SELECT n.id, n.descriere FROM {}.inregistrari n WHERE (" + ISTORIC + ") AND NOT EXISTS("
                        "SELECT 1 FROM {}.contracte_speciale_persoane WHERE nota_id=n.id) ORDER BY n.data DESC, n.id DESC").format(cheia,cheia))
    randuri = [tuple(r.values()) if isinstance(r, dict) else r for r in cur.fetchall()]
    return [{"id": nid, "eticheta": eticheta_nota.nota(cur, schema, nid), "descriere": d} for nid, d in randuri]


def linii_nota(cur, schema, nota_id):
    cur.execute(sql.SQL("SELECT cont_debit,cont_credit,suma FROM {}.inregistrari_linii WHERE inregistrare_id=%s")
                .format(sql.Identifier(schema)), (nota_id,))
    return sorted(cur.fetchall())


def luna(conn, schema, an, luna):
    cheie = sql.Identifier(schema)
    start = date(an, luna, 1)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql.SQL("""SELECT n.id AS nota_id,{}.eticheta_nota(n.id) AS eticheta,n.data,n.status,p.cnp,p.nume,p.prenume,p.fel,p.brut,
                    p.casa_sn,p.data_intrare,p.zile,p.ore,p.norma,p.pensionar
                    FROM {}.inregistrari n LEFT JOIN {}.contracte_speciale_persoane p ON p.nota_id=n.id
                    WHERE n.data >= %s AND n.data < %s::date + interval '1 month'
                    AND (p.nota_id IS NOT NULL OR (""" + ISTORIC + """)) ORDER BY n.id""").format(cheie,cheie,cheie),
                    (start,start))
        return list(cur.fetchall())


def avertismente(note):
    mesaje = []
    for r in note:
        if not r["cnp"]:
            mesaje.append(f"Nota {r['eticheta']}: lipsește persoana contractului special. "
                          "În Operațiuni speciale › Contracte speciale, alege nota veche din listă și completează persoana.")
        elif r["status"] != "validata":
            mesaje.append(f"Nota {r['eticheta']} este ciornă pentru {r['nume']} {r['prenume']}. "
                          "Validează nota pentru includerea în D112.")
    return mesaje


def baza_stat(cur, schema, nota_id, baza):
    cur.execute(sql.SQL("UPDATE {}.inregistrari SET baza_cam_stat=%s WHERE id=%s").format(sql.Identifier(schema)),
                (baza,nota_id))

def exista_plata(cur, schema, prima):
    """Înainte de migrarea Z19 se păstrează criteriul de aplicabilitate din salarizare."""
    cur.execute("SELECT to_regclass(%s)", (schema + ".contracte_speciale_persoane",))
    if not cur.fetchone()[0]:
        return False
    s = sql.Identifier(schema)
    cur.execute(sql.SQL("""SELECT EXISTS(SELECT 1 FROM {}.inregistrari n LEFT JOIN {}.contracte_speciale_persoane p
                ON p.nota_id=n.id WHERE n.status='validata' AND n.data >= %s AND n.data < %s::date + interval '1 month'
                AND (p.nota_id IS NOT NULL OR (""" + ISTORIC + """)))""").format(s,s), (prima,prima))
    return cur.fetchone()[0]

def cam_stat(conn, schema, an, luna, baza_stat, cam_cim):
    """CAM aferentă notei de salarii după liniile speciale deja validate."""
    from core import d112
    from core.common import cota
    s = sql.Identifier(schema)
    prima = date(an, luna, 1)
    with conn.cursor() as c:
        c.execute(sql.SQL("""SELECT coalesce(sum(baza),0),coalesce(sum(cam),0) FROM (
                    SELECT round(sum(p.brut)) AS baza, sum((SELECT sum(l.suma) FROM {}.inregistrari_linii l
                      WHERE l.inregistrare_id=p.nota_id AND l.cont_credit='436' AND l.cont_debit IN ('646','6461','6462'))) AS cam
                    FROM {}.contracte_speciale_persoane p JOIN {}.inregistrari n ON n.id=p.nota_id
                    WHERE p.fel IN ('mandat','director') AND n.status='validata'
                      AND n.data >= %s AND n.data < %s::date+interval '1 month'
                    GROUP BY p.cnp,p.fel) nominal""").format(s,s,s), (prima,prima))
        baza, oblig = c.fetchone()
    if not baza:
        return cam_cim
    return d112._d112int((baza+baza_stat) * cota("cam", prima)[0]) - oblig
