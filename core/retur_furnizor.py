"""Ieșirea fizică documentată printr-o factură de corecție a furnizorului."""
from decimal import Decimal, ROUND_HALF_UP
from psycopg2.extras import RealDictCursor
from core import metoda_stoc, repo_facturi, sume_lei, stocuri_cv, stocuri_cv_api, stocuri_lant


def descarca(conn,schema,fid,nota,cont,alegere):
    from core import erori
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        if metoda_stoc.citeste(c,schema) != metoda_stoc.CV:
            return []
        c.execute(f"""SELECT f.data_emitere,f.numar,f.storno_din_id,l.descriere,l.cantitate,l.pret_unitar,l.um,l.valoare_neta,
                         coalesce(nullif(l.cont_cheltuiala,''),%s) AS cont FROM {schema}.facturi f JOIN {schema}.factura_linii l
                         ON l.factura_id=f.id WHERE f.id=%s AND l.cantitate<0 AND NOT coalesce(l.nivel_document,false)
                         ORDER BY l.id FOR UPDATE OF f""",(cont,fid))
        linii=[l for l in c.fetchall() if str(l["cont"]).startswith(("301","302","303","371"))]
        if not linii:
            return []
        if not isinstance(alegere,bool):
            raise erori.DateInvalide("Alege retur fizic sau corecție valorică pentru liniile de stoc cu minus.")
        if not alegere:
            return []
        if not nota:
            raise erori.DateInvalide("Returul fizic cere nota documentului de corecție.")
        c.execute(f"""SELECT 1 FROM {schema}.miscari_stoc m WHERE m.factura_id=%s AND m.intrare_retur_id IS NOT NULL
                      AND NOT EXISTS(SELECT 1 FROM {schema}.miscari_stoc r WHERE r.anuleaza_id=m.id)""",(fid,))
        if c.fetchone():
            raise erori.DateInvalide("Returul fizic al acestui document este deja înregistrat.")
        curs=sume_lei.curs_factura(repo_facturi.cursul_fixat(c,schema,fid) or {})
        miscari=[]
        for l in linii:
            c.execute(f"""SELECT m.id,m.articol_id,m.cantitate,a.cont_stoc,a.cont_cheltuiala,a.um FROM {schema}.miscari_stoc m
                          JOIN {schema}.articole a ON a.id=m.articol_id WHERE m.factura_id=%s AND m.tip='intrare' AND m.anuleaza_id IS NULL
                          AND NOT EXISTS(SELECT 1 FROM {schema}.miscari_stoc x WHERE x.anuleaza_id=m.id)
                          AND lower(trim(a.denumire))=lower(trim(%s)) AND a.cont_stoc=%s AND a.um=%s
                          ORDER BY m.id FOR UPDATE OF m,a""",(l["storno_din_id"],l["descriere"],l["cont"],l["um"]))
            intrari=c.fetchall()
            if len(intrari)!=1:
                raise erori.DateInvalide("Leagă returul de intrarea unică pentru articolul %s din factura furnizorului." % l["descriere"])
            a=intrari[0]; q=-l["cantitate"]
            c.execute(f"""SELECT coalesce(sum(m.cantitate),0) AS iesit FROM {schema}.miscari_stoc m WHERE m.intrare_retur_id=%s
                          AND NOT EXISTS(SELECT 1 FROM {schema}.miscari_stoc r WHERE r.anuleaza_id=m.id)""",(a["id"],))
            ramas=a["cantitate"]-c.fetchone()["iesit"]
            if q>ramas:
                raise erori.DateInvalide("Din recepție mai pot fi returnate %s %s." % (ramas,a["um"]))
            try:
                cost=stocuri_cv.valoare_iesire_la(stocuri_cv_api._miscari(c,schema,a["articol_id"]),None,q,l["data_emitere"],a["um"])["valoare"]
            except ValueError as exc:
                raise erori.DateInvalide(str(exc)) from exc
            document=abs((l["valoare_neta"] if l["valoare_neta"] is not None else l["cantitate"]*l["pret_unitar"])*curs).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
            diferenta=cost-document
            if diferenta:
                d,k=(a["cont_cheltuiala"],a["cont_stoc"]) if diferenta>0 else (a["cont_stoc"],a["cont_cheltuiala"])
                stocuri_cv_api.scrie_rand_stoc(c,schema,nota,d,k,abs(diferenta),a["articol_id"])
            c.execute(f"""INSERT INTO {schema}.miscari_stoc(articol_id,data,tip,cantitate,valoare,document,inregistrare_id,factura_id,intrare_retur_id)
                          VALUES(%s,%s,'iesire',%s,%s,%s,%s,%s,%s) RETURNING id""",(a["articol_id"],l["data_emitere"],q,cost,l["numar"],nota,fid,a["id"]))
            miscari.append({"id":c.fetchone()["id"],"valoare":str(cost),"diferenta_cost":str(diferenta)})
            stocuri_lant.dupa_scriere(c,schema,[a["articol_id"]],l["data_emitere"],"retur la furnizor")
        return miscari
