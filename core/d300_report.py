"""Soldul reportat al ultimului decont și confirmarea lui pentru depunere."""
from datetime import timedelta
from decimal import Decimal
import re
from xml.etree import ElementTree as ET
from psycopg2.extras import RealDictCursor,Json
from core import common, db, erori, uc_comun


def propunere(conn,schema,an,luna):
    from core import d300
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        c.execute(f"SELECT tip_decont FROM {schema}.firma_profil WHERE id=1")
        profil=c.fetchone()
        if not profil or not profil["tip_decont"]:
            return None
        inceput,_=common.fereastra_tva(common.Perioada(an,luna=luna),common.perioada_tva_tip(profil))
        prev=inceput-timedelta(days=1)
        c.execute("""SELECT d.xml,d.randuri,d.nr_depunere FROM public.declaratii_depuse_curente d
                    JOIN public.tenants t ON t.id=d.tenant_id WHERE t.schema_name=%s AND d.tip='d300' AND d.an=%s AND d.luna=%s""",
                  (schema.strip('"'),prev.year,prev.month))
        depusa=c.fetchone()
        c.execute(f"SELECT sursa,suma,motiv FROM {schema}.d300_confirmari_report WHERE an=%s AND luna=%s",(an,luna))
        veche=c.fetchone()
        din_sold=None
        if not depusa:
            from core import bilant_api
            sold=bilant_api.sold_la(c,schema,prev) or {}
            din_sold=max(Decimal(0),sum((k-d for cont,(d,k) in sold.items() if cont.split(".")[0]=="4423"),Decimal(0)))
        if not depusa and not veche and not din_sold:
            return None
        depusa = depusa or {"xml":None, "randuri":{}, "nr_depunere":None}
        valori=(depusa["randuri"] or {}).get("R") or {}
        format_cunoscut=True
        if depusa["xml"]:
            try:
                root=ET.fromstring(depusa["xml"])
                format_cunoscut=root.tag == "{%s}declaratie300" % d300.NS
                if format_cunoscut:
                    valori=root.attrib
            except ET.ParseError:
                format_cunoscut=False
        if not format_cunoscut:
            valori={}
        precedent=din_sold if din_sold is not None else Decimal(str(valori.get("R41_2",0)))
        if not precedent and not veche and format_cunoscut and (depusa["xml"] or valori):
            return None
        c.execute(f"""SELECT i.id,i.data,i.document_ref,i.descriere,sum(l.suma) AS suma FROM {schema}.inregistrari i
                   JOIN {schema}.inregistrari_linii l ON l.inregistrare_id=i.id
                   WHERE i.status='validata' AND i.data BETWEEN %s AND %s AND (l.cont_debit='4423' OR l.cont_debit LIKE '4423.%%')
                   AND (l.cont_credit LIKE '512%%' OR l.cont_credit LIKE '531%%') GROUP BY i.id ORDER BY i.id""",(inceput,common.azi_ro()))
        et=f"{prev.month:02d}/{prev.year}"
        plati=[]; nealocate=[]
        for r in c.fetchall():
            descr=" ".join(str(r[k] or "") for k in ("document_ref","descriere"))
            if re.search(r"\bD\s*300\b",descr,re.I) and re.search(r"(?<!\d)"+re.escape(et)+r"(?!\d)",descr):
                plati.append([r["id"],str(r["suma"])])
            else:
                perioada_platii = re.search(r"\bD\s*300\s*[:/-]?\s*(0?[1-9]|1[0-2])/(\d{4})\b", descr, re.I)
                if din_sold is not None and perioada_platii:
                    luna_platii, anul_platii = map(int, perioada_platii.groups())
                    if (anul_platii, luna_platii) > (prev.year, prev.month):
                        continue
                nealocate.append([r["id"],str(r["suma"])])
        suma=max(0,precedent-sum((Decimal(v) for _,v in plati),Decimal(0)))
        sursa=dict(precedent=str(precedent),perioada=et,versiune=depusa["nr_depunere"],plati=plati,
                   nealocate=nealocate,formular_cunoscut=bool(format_cunoscut and (depusa["xml"] or valori)))
        if din_sold is not None:   # [AC964.1] decontul precedent nu e în aplicație: suma vine din contul 4423, iar contabilul o confirmă
            sursa["din_sold"]=True
            suma=max(0,suma-sum((Decimal(v) for _,v in nealocate),Decimal(0)))
            if not suma and not veche:
                return None
        return dict(propunere=d300._int(suma),
                    sursa=sursa,confirmata=bool(veche and veche["sursa"]==sursa),
                    anterioara=veche["suma"] if veche else None,motiv=veche["motiv"] if veche else None)


def confirma(tenant_id,an,luna,corp,ctx):
    schema=uc_comun._schema_cabinet_sau_404(ctx,tenant_id)
    with db.get_conn(schema) as conn,conn.cursor() as c:
        p=propunere(conn,schema,an,luna)
        if not p or corp.get("sursa")!=p["sursa"]:
            raise erori.DateInvalide("Propunerea s-a schimbat. Recitește rd.38 înainte de confirmare.")
        try:
            suma=int(str(corp["suma"]))
        except (ValueError,TypeError,KeyError):
            raise erori.DateInvalide("Completează rd.38 în lei întregi.")
        motiv=str(corp.get("motiv") or "").strip()
        if suma<0 or ((suma!=p["propunere"] or p["sursa"]["nealocate"] or not p["sursa"]["formular_cunoscut"]) and not motiv):
            raise erori.DateInvalide("Precizează sursa sumei și documentele pentru alocări, tranziția formularului sau excepții.")
        c.execute(f"""INSERT INTO {schema}.d300_confirmari_report(an,luna,sursa,suma,motiv) VALUES(%s,%s,%s,%s,%s)
                      ON CONFLICT(an,luna) DO UPDATE SET sursa=excluded.sursa,suma=excluded.suma,motiv=excluded.motiv""",
                  (an,luna,Json(p["sursa"]),suma,motiv))
        conn.commit()
        return {"suma":suma}


def refuz(conn,schema,an,luna,xml):
    p=propunere(conn,schema,an,luna)
    if not p:
        return None
    if p["sursa"].get("din_sold") and not p["confirmata"] and p["anterioara"] is None:
        return None   # [AC964.1] fără decontul precedent, soldul contului e numai semnal: nu oprește depunerea
    suma=int(ET.fromstring(xml).get("R35_2","0"))
    if not p["confirmata"] or suma!=p["anterioara"]:
        return ("D300 rd.38: documentul conține %s lei; propunerea curentă este %s lei. "
                "Deschide rândurile D300, confirmă valoarea și regenerează documentul." % (suma,p["propunere"]))
    return None
