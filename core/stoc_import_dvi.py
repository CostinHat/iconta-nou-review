"""Repartizarea costului documentat pe articole la importul cu DVI."""
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from psycopg2.extras import Json, RealDictCursor
from core import metoda_stoc, stocuri_cv_api


def repartizeaza(articole, vamala, accesorii):
    try:
        baze = [Decimal(str(a["valoare"])) for a in articole]
        cantitati = [Decimal(str(a["cantitate"])) for a in articole]
        if not baze or any(not v.is_finite() or v <= 0 for v in baze+cantitati) or sum(baze) != vamala:
            raise ValueError("Suma valorilor articolelor trebuie să fie egală cu valoarea în vamă. Cantitățile și valorile trebuie să fie pozitive.")
        if any(v!=v.quantize(Decimal(".01"),rounding=ROUND_HALF_UP) for v in baze) or any(v!=v.quantize(Decimal(".001"),rounding=ROUND_HALF_UP) for v in cantitati):
            raise ValueError("Valorile se introduc la ban și cantitățile la cel mult trei zecimale.")
    except (KeyError,InvalidOperation,TypeError):
        raise ValueError("Completează cantitatea și valoarea în vamă pentru fiecare articol.")
    anterior=cumulat=Decimal(0)
    costuri=[]
    for baza in baze:
        cumulat += baza
        acum = (accesorii*cumulat/vamala).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
        costuri.append(baza+acum-anterior)
        anterior=acum
    return costuri


def receptie(conn,schema,corp,cont,val,accesorii,doc,nid):
    if not cont.startswith(("301","302","303","371")):
        return None
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        if metoda_stoc.citeste(c,schema) != metoda_stoc.CV:
            return None
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(schema+doc+str(corp["furnizor_nume"]),))
        c.execute(f"SELECT id FROM {schema}.nir WHERE factura_ref=%s AND furnizor=%s", (doc,corp["furnizor_nume"]))
        if c.fetchone():
            raise ValueError("DVI-ul are deja un NIR legat. Verifică recepția existentă.")
        if corp.get("nir_id"):
            c.execute(f"SELECT * FROM {schema}.nir WHERE id=%s FOR UPDATE",(int(corp["nir_id"]),))
            n=c.fetchone()
            if not n or n["factura_id"] or n["factura_ref"] or n["inregistrari_ids"] or n["cost_total"]!=val+accesorii or n["furnizor"]!=corp["furnizor_nume"]:
                raise ValueError("NIR-ul trebuie să fie al aceluiași furnizor, disponibil și recepționat la același cost.")
            c.execute(f"SELECT sum(valoare) AS cost FROM {schema}.miscari_stoc WHERE nir_id=%s AND tip='intrare' AND anuleaza_id IS NULL",(n["id"],))
            if c.fetchone()["cost"] != n["cost_total"]:
                raise ValueError("Mișcările NIR-ului nu acoperă costul importului.")
            c.execute(f"UPDATE {schema}.nir SET factura_ref=%s,inregistrari_ids=%s WHERE id=%s",(doc,Json([nid]),n["id"]))
            return n["id"]
        articole=corp.get("articole") or []
        if not articole and corp.get("articole_dvi"):
            for linie in corp["articole_dvi"].split(";"):
                campuri=[v.strip() for v in linie.split("|")]
                if len(campuri)!=4:
                    raise ValueError("Pe fiecare linie DVI completează denumire | UM | cantitate | valoare.")
                den,um,q,v=campuri
                articole.append(dict(denumire=den,um=um,cantitate=q.replace(",","."),valoare=v.replace(",",".")))
        costuri=repartizeaza(articole,val,accesorii)
        c.execute(f"""INSERT INTO {schema}.nir(numar,data,furnizor,factura_ref,cost_total,inregistrari_ids,metoda_stoc)
                      VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id""",("NIR "+str(corp["numar_dvi"]),corp["data"],corp["furnizor_nume"],doc,val+accesorii,Json([nid]),metoda_stoc.CV))
        nir=c.fetchone()["id"]
        for a,cost in zip(articole,costuri):
            if not a.get("articol_id") and (not str(a.get("denumire") or "").strip() or not str(a.get("um") or "").strip()):
                raise ValueError("Completează articolul și unitatea de măsură.")
            if a.get("articol_id"):
                c.execute(f"SELECT cont_stoc FROM {schema}.articole WHERE id=%s",(a["articol_id"],))
                art=c.fetchone()
                if not art or art["cont_stoc"] != cont:
                    raise ValueError("Articolul nu aparține contului de stoc din DVI.")
            r=stocuri_cv_api.intrare(conn,schema,dict(a,data=corp["data"],cont_stoc=cont,document=doc,pret_unitar=cost/Decimal(str(a["cantitate"]))))
            if not r or r.get("eroare"):
                raise ValueError((r or {}).get("eroare","Articolul nu există."))
            c.execute(f"UPDATE {schema}.miscari_stoc SET nir_id=%s,inregistrare_id=%s WHERE id=%s",(nir,nid,r["id"]))
        return nir
