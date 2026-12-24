"""Ciornele rezervei legale și ale reportului, din soldurile validate."""
from datetime import date
from decimal import Decimal
from psycopg2.extras import RealDictCursor
from core.pdf_util import bani, data_ro
from core import bilant_api, common, d101, db, erori, inchidere_an, repo_contabilitate, uc_comun


def report(solduri):
    d,c=solduri.get("121",(0,0))
    rezultat=c-d
    if rezultat < 0:
        return [("1171","121",-rezultat)]
    d,c=solduri.get("129",(0,0))
    alocat=min(rezultat,max(0,d-c))
    return [(d,c,v) for d,c,v in [("121","129",alocat),("121","1171",rezultat-alocat)] if v]


def propune(tenant_id,an,fel,ctx):
    if fel not in ("rezerva","report") or not 2000 <= an < 2100 or not inchidere_an.an_incheiat(an):
        raise erori.DateInvalide("Alege un exercițiu încheiat și operațiunea de repartizare.")
    schema=uc_comun._schema_cabinet_sau_404(ctx,tenant_id)
    zi=date(an,12,31) if fel=="rezerva" else date(an+1,1,1)
    nr=f"{fel.upper()}-{an}"
    with db.get_conn(schema) as conn, conn.cursor(cursor_factory=RealDictCursor) as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(schema+nr,))
        c.execute("SELECT id,status FROM inregistrari WHERE sursa='repartizare_an' AND numar=%s AND status<>'validata'",(nr,))
        veche=c.fetchone()
        if veche:
            return dict(nota_id=veche["id"],mesaj="Ciorna de repartizare așteaptă validarea.")
        uc_comun._cere_luna_deschisa(conn,schema,zi)
        if fel=="rezerva":
            _,r=d101.pull(conn,schema,common.Perioada(an=an))
            profit=r["ven_expl"]+r["ven_fin"]-r["chelt_expl"]-r["chelt_fin"]
            suma=max(0,d101.plafon_rezerva(profit,r)-r["constituita"])
            linii=[("129","1061",suma)] if suma else []
        else:
            c.execute("SELECT 1 FROM perioade_blocate WHERE an=%s AND luna=12",(an,))
            if not c.fetchone():
                raise erori.DateInvalide("Închide luna decembrie înaintea reportului.")
            c.execute("SELECT 1 FROM inregistrari WHERE data BETWEEN %s AND %s AND status<>'validata' LIMIT 1",(date(an,1,1),date(an,12,31)))
            if c.fetchone():
                raise erori.DateInvalide("Validează întâi ciornele anului în Registrul jurnal.")
            sold=bilant_api.sold_la(c,schema,date(an,12,31))
            if sold is None or any(k.startswith(("6","7")) and v[0]!=v[1] for k,v in sold.items()):
                raise erori.DateInvalide("Validează închiderea conturilor de venituri și cheltuieli.")
            linii=report(sold)
            c.execute("""SELECT l.cont_debit,l.cont_credit,sum(l.suma) AS suma FROM inregistrari i JOIN inregistrari_linii l
                         ON i.id=l.inregistrare_id WHERE i.data=%s AND (l.cont_debit='121' OR l.cont_credit='121') GROUP BY 1,2""",(zi,))
            scrise={(v["cont_debit"],v["cont_credit"]):v["suma"] for v in c.fetchall()}
            if any(k not in {(d,c) for d,c,_ in linii} or v>next((s for d,c,s in linii if (d,c)==k),0) for k,v in scrise.items()):
                raise erori.DateInvalide("Mișcările existente pe 121 la 01.01 diferă de report. Verifică Registrul jurnal.")
            linii=[(d,k,s-scrise.get((d,k),0)) for d,k,s in linii if s>scrise.get((d,k),0)]
        if not linii:
            return {"nota_id":None,"mesaj":"Soldurile validate nu mai cer o repartizare."}
        c.execute("""INSERT INTO inregistrari(data,numar,descriere,sursa,status,document_ref) VALUES(%s,%s,%s,'repartizare_an','ciorna',%s) RETURNING id""",
                  (zi,nr,"Constituirea rezervei legale" if fel=="rezerva" else "Reportarea rezultatului",f"Închiderea exercițiului {an}"))
        nid=c.fetchone()["id"]
        for d,k,v in linii:
            repo_contabilitate.adauga_linie(c,schema,nid,d,k,v)
        conn.commit()
        return dict(nota_id=nid,mesaj="Ciorna din %s e în Registrul jurnal, de validat: %s." % (data_ro(zi),", ".join("%s = %s %s" % (d,k,bani(v,"lei")) for d,k,v in linii)))
