"""Reclasificări documentate ale notelor validate de facturare și compensare."""
from decimal import Decimal
from psycopg2.extras import RealDictCursor
from core import contare_facturi, eticheta_nota, repo_contabilitate, uc_comun
from core.pdf_util import serie_nr


def propuneri(conn, schema, nota_id=None):
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        c.execute(f"""SELECT i.id AS nota,i.data,f.id AS factura,f.serie,f.numar,f.tert_nume,f.tert_cui,
                      CASE WHEN z.id IS NULL THEN 'avans' ELSE 'compensare' END AS fel
                      FROM {schema}.inregistrari i LEFT JOIN {schema}.compensari z ON z.inregistrare_id=i.id
                      JOIN {schema}.facturi f ON f.id=coalesce(z.factura_primita_id,i.factura_id)
                      WHERE i.status='validata' AND (z.id IS NOT NULL OR
                          (i.sursa='facturi' AND f.directie='emisa' AND f.tip_operatiune='regularizare_avans'))
                        AND (%s::int IS NULL OR i.id=%s) ORDER BY i.id""", (nota_id,nota_id))
        out = []
        for x in c.fetchall():
            if x["fel"] == "compensare":
                c.execute(f"""SELECT DISTINCT l.cont_credit FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l
                    ON l.inregistrare_id=i.id WHERE i.factura_id=%s AND i.sursa='facturi' AND i.status='validata'
                    AND l.cont_credit IN ('401','404')""", (x["factura"],))
                if {r["cont_credit"] for r in c.fetchall()} != {"404"}:
                    continue
                c.execute(f"SELECT sum(suma) AS suma FROM {schema}.inregistrari_linii WHERE inregistrare_id=%s AND cont_debit='401' AND cont_credit='4111'",(x["nota"],))
                s = c.fetchone()["suma"]
                linii = {"401":s} if s and s>0 else {}
                debit = "404"
            else:
                c.execute(f"SELECT * FROM {schema}.facturi WHERE id=%s", (x["factura"],))
                factura=c.fetchone()
                if not contare_facturi._linii_facturii(c,schema,x["factura"]):
                    continue
                # Limitează corecția la livrările al căror cont este documentat pe linie.
                c.execute(f"""SELECT bool_and(cont_venit IS NOT NULL AND cont_venit<>'') AS documentat
                              FROM {schema}.factura_linii WHERE factura_id=%s""",(x["factura"],))
                if not c.fetchone()["documentat"]:
                    continue
                try:
                    _, note=contare_facturi.note_propuse(c,schema,factura)
                except (ValueError,contare_facturi.RefuzContare):
                    continue
                c.execute(f"""SELECT sum(suma) AS suma FROM {schema}.inregistrari_linii WHERE inregistrare_id=%s
                              AND cont_debit='4111' AND cont_credit LIKE '7%%'""",(x["nota"],))
                if c.fetchone()["suma"]:
                    continue
                c.execute(f"""SELECT coalesce(sum(suma) FILTER (WHERE suma>0),0) AS fond FROM {schema}.inregistrari_linii
                              WHERE inregistrare_id=%s AND cont_debit='4111' AND cont_credit='419'""",(x["nota"],))
                pe_avans = c.fetchone()["fond"]
                linii={}
                for n in note:
                    if n["debit"]=="4111" and n["credit"].startswith("7"):
                        linii[n["credit"]] = linii.get(n["credit"],Decimal(0))+n["suma"]
                if sum(linii.values()) > pe_avans:
                    continue
                debit = "419"
            referinta = "Z19-" + str(x["nota"])
            c.execute(f"""SELECT l.cont_credit,l.suma FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l
                          ON l.inregistrare_id=i.id WHERE l.cont_debit=%s AND
                          (i.sursa='reclasificare' AND i.numar=%s)""",(debit,referinta))
            for r in c.fetchall():
                if r["cont_credit"] in linii:
                    linii[r["cont_credit"]] -= r["suma"]
            if x["fel"] == "avans":
                c.execute(f"""SELECT l.cont_credit,sum(l.suma) AS suma FROM {schema}.inregistrari i
                          JOIN {schema}.inregistrari_linii l ON l.inregistrare_id=i.id
                          WHERE i.factura_id=%s AND l.cont_debit='419' AND i.sursa IS DISTINCT FROM 'reclasificare'
                          GROUP BY l.cont_credit""",(x["factura"],))
                for r in c.fetchall():
                    if r["cont_credit"] in linii:
                        linii[r["cont_credit"]] -= r["suma"]
            if x["fel"] == "compensare" and linii:
                # O corecție manuală legată doar de factură consumă o singură dată erorile ei, în ordinea notelor.
                c.execute(f"""SELECT coalesce(sum(l.suma),0) AS manual FROM {schema}.inregistrari i
                        JOIN {schema}.inregistrari_linii l ON l.inregistrare_id=i.id
                        WHERE i.factura_id=%s AND l.cont_debit='404' AND l.cont_credit='401'
                        AND i.sursa IS DISTINCT FROM 'reclasificare'""",(x["factura"],))
                manual = c.fetchone()["manual"]
                c.execute(f"""SELECT coalesce(sum(greatest(v.eroare - coalesce(corectie.suma,0),0)),0) AS anterioare
                       FROM (SELECT i.id,sum(l.suma) AS eroare FROM {schema}.compensari z
                       JOIN {schema}.inregistrari i ON i.id=z.inregistrare_id JOIN {schema}.inregistrari_linii l ON l.inregistrare_id=i.id
                       WHERE z.factura_primita_id=%s AND i.id<%s AND i.status='validata' AND l.cont_debit='401' AND l.cont_credit='4111'
                       GROUP BY i.id) v LEFT JOIN LATERAL (SELECT sum(l.suma) AS suma FROM {schema}.inregistrari i
                       JOIN {schema}.inregistrari_linii l ON l.inregistrare_id=i.id WHERE i.sursa='reclasificare' AND i.numar='Z19-'||v.id
                       AND l.cont_debit='404' AND l.cont_credit='401') corectie ON true""",(x["factura"],x["nota"]))
                linii["401"] -= max(0,manual-c.fetchone()["anterioare"])
            linii = [[debit,k,str(v)] for k,v in linii.items() if v>0]
            if linii:
                out.append(dict(x,linii=linii,nota_eticheta=eticheta_nota.nota(c,schema,x["nota"])))
        return out


def scrie(tenant_id, nota_id, data, ctx):
    from core import db, erori as erori
    schema=uc_comun._schema_cabinet_sau_404(ctx,tenant_id)
    with db.get_conn(schema) as conn, conn.cursor() as c:
        uc_comun._cere_luna_deschisa(conn,schema,data)
        c.execute(f"SELECT id FROM {schema}.inregistrari WHERE id=%s FOR UPDATE",(nota_id,))
        p=propuneri(conn,schema,nota_id)
        if not p:
            raise erori.DateInvalide("Nota nu mai are o diferență documentată de corectat.")
        x=p[0]
        if str(data)<str(x["data"]):
            raise erori.DateInvalide("Data corecției precedă nota inițială.")
        nid=repo_contabilitate.nota_cu_sursa_si_status(c,data,"Z19-"+str(nota_id),"Reclasificare "+x["fel"],
                "reclasificare","ciorna","Factura %s · nota %s" % (serie_nr(x["serie"],x["numar"]),x["nota_eticheta"]))[0]
        for d,k,v in x["linii"]:
            repo_contabilitate.adauga_linie_partener(c,schema,nid,d,k,Decimal(v),x["tert_cui"],x["tert_nume"])
        conn.commit()
        return {"nota_id":nid,"nota_eticheta":eticheta_nota.nota(c,schema,nid),"linii":x["linii"]}
