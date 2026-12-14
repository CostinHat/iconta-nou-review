# -*- coding: utf-8 -*-
"""core/avans_bancar.py — [17.5-K56, AC794 / AC788 / AC793] avansul încasat prin bancă și consumul lui la factura finală.

AC794 (Bancă · încasare în avans): o încasare din extras fără factură (sau restul ei, AC788) devine avans de la client. În ACEEAȘI tranzacție
cu nota băncii: factura de avans a clientului, la data încasării (4111 = 419 baza, 4111 = 4427 TVA; CF art. 282 alin. (2) lit. b: exigibil la
încasarea avansului), nota încasării 5121 = 4111 legată de factura de avans (o stinge) și legătura extras – factură – notă
(`avansuri_bancare_incasate`, cu baza și TVA disponibile). Linia de extras se blochează FOR UPDATE înainte de orice scriere: o reluare sau două
cereri simultane găsesc linia contată și nu mai scriu nimic.

AC793 (Emitere · regularizare avans): factura finală a aceluiași client consumă avansul ales — nota finalei rămâne a ei (venit + TVA brută),
iar documentul de compensare se scrie în aceeași tranzacție, la data finalei: 419 = 4111 (baza) și 4427 = 4111 (TVA), legat de finală
(îi scade soldul). Limita comună (o singură alocare peste disponibil, TVA proporțională, același client, aceeași monedă, finala nu înaintea
avansului) o ține declanșatorul `consuma_avans_bancar` din schemă (migrarea K56); aici refuzurile vin înaintea oricărei scrieri, cu textul lor.
OMFP 1802/2014, funcțiunea contului 419: „În debitul contului 419 «Clienți - creditori» se înregistrează: avansurile decontate clienților” (411)."""
from decimal import Decimal, ROUND_HALF_UP

DOI = Decimal("0.01")
TRATAMENTE_REST = ("avans",)


def _d(x):
    return Decimal(str(x)).quantize(DOI, rounding=ROUND_HALF_UP)


def _cui(x):
    s = "".join(str(x or "").split()).upper()
    return s[2:] if s.startswith("RO") else s


def imparte(suma, cota):
    """PURĂ. Suma încasată (cu TVA) -> (baza, tva), la ban: baza = suma × 100 / (100 + cota), TVA = restul (suma se închide exact)."""
    s, c = _d(suma), Decimal(str(cota))
    baza = (s * 100 / (100 + c)).quantize(DOI, rounding=ROUND_HALF_UP)
    return baza, s - baza


def disponibil(cur, schema, extras_id, blocheaza=False):
    """Avansul bancar al liniei de extras, cu factura lui și ce a rămas de consumat; None = linia nu e un avans încasat."""
    cur.execute(f"""SELECT a.extras_id, a.factura_avans, a.baza, a.tva, a.baza_folosita, a.tva_folosita,
                           f.tert_cui, f.tert_nume, f.moneda, f.data_emitere, f.serie, f.numar
                      FROM {schema}.avansuri_bancare_incasate a JOIN {schema}.facturi f ON f.id = a.factura_avans
                     WHERE a.extras_id = %s{" FOR UPDATE OF a" if blocheaza else ""}""", (extras_id,))
    r = cur.fetchone()
    if r is None:
        return None
    r = dict(r)
    r["baza_ramasa"] = r["baza"] - r["baza_folosita"]
    r["tva_ramasa"] = r["tva"] - r["tva_folosita"]
    return r


def tva_cuvenita(av, baza):
    """TVA-ul care se regularizează pentru baza aleasă: TVA cumulată la ban, ultima alocare ia restul (aceeași regulă ca declanșatorul)."""
    return (av["tva"] * (av["baza_folosita"] + baza) / av["baza"]).quantize(DOI, rounding=ROUND_HALF_UP) - av["tva_folosita"]


def motiv_regularizare(cur, schema, extras_id, baza, tva, tert_cui, moneda, data):
    """Refuzul alegerii «Regularizare avans» înaintea oricărei scrieri (AC793), sau None. Blochează rândul avansului (FOR UPDATE): două
    finale simultane pe același avans se așteaptă una pe alta, iar a doua vede disponibilul rămas."""
    try:
        baza, tva = _d(baza), _d(tva)
    except Exception:
        return "Suma avansului de regularizat nu e un număr."
    av = disponibil(cur, schema, extras_id, blocheaza=True)
    if av is None:
        return "Avansul ales nu e o încasare în avans din Bancă. Alege avansul clientului din lista avansurilor încasate."
    doc = "%s%s" % (av["serie"] or "", av["numar"] or "")
    if _cui(av["tert_cui"]) != _cui(tert_cui):
        return ("Avansul din factura %s e al clientului %s (%s), nu al partenerului acestei facturi: se regularizează numai la factura "
                "aceluiași client." % (doc, av["tert_nume"] or "", av["tert_cui"] or ""))
    if (av["moneda"] or "RON") != (moneda or "RON"):
        return "Avansul din factura %s e în %s, iar factura finală în %s: alege un avans în aceeași monedă." % (doc, av["moneda"], moneda)
    if data is not None and str(data) < str(av["data_emitere"]):
        return "Factura finală nu poate fi înaintea facturii de avans %s (%s)." % (doc, av["data_emitere"])
    if baza <= 0:
        return ("Avansul din factura %s e consumat integral: disponibil 0,00 lei." % doc) if av["baza_ramasa"] <= 0 else \
            "Scrie baza avansului de regularizat (cel mult %s lei)." % _ro(av["baza_ramasa"])
    if baza > av["baza_ramasa"]:
        return ("Baza aleasă (%s lei) depășește avansul disponibil din factura %s: %s lei bază și %s lei TVA."
                % (_ro(baza), doc, _ro(av["baza_ramasa"]), _ro(av["tva_ramasa"])))
    cuvenit = tva_cuvenita(av, baza)
    if tva != cuvenit:
        return ("TVA-ul avansului regularizat pentru %s lei bază este %s lei (proporțional cu avansul din factura %s), nu %s lei."
                % (_ro(baza), _ro(cuvenit), doc, _ro(tva)))
    return None


def _ro(x):
    from core import pdf_util as _pu   # funcția unică de format a sumelor (1.210,00)
    return _pu.bani(x)


def regularizeaza(cur, schema, factura_finala, extras_id, baza, tva, data, cui, nume):
    """Documentul de compensare al finalei (419 = 4111, 4427 = 4111), legat de finală, și legătura cu avansul (declanșatorul verifică
    limita). Se cheamă după `motiv_regularizare` fără refuz, în aceeași tranzacție cu finala. -> id-ul notei."""
    av = disponibil(cur, schema, extras_id)
    doc = "%s%s" % (av["serie"] or "", av["numar"] or "")
    cur.execute(f"""INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                    VALUES (%s, %s, %s, 'regularizare_avans', 'ciorna', %s) RETURNING id""",
                (data, factura_finala, "Regularizare avans încasat prin bancă (factura de avans %s)" % doc, "Regularizare avans %s" % doc))
    r = cur.fetchone()
    nid = r["id"] if isinstance(r, dict) else r[0]
    for deb, suma in (("419", _d(baza)), ("4427", _d(tva))):
        if suma > 0:
            cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                            VALUES (%s, %s, '4111', %s, %s, %s)""", (nid, deb, suma, cui, nume))
    cur.execute(f"""INSERT INTO {schema}.regularizari_avans_bancar (extras_id, factura_finala, nota_id, baza, tva)
                    VALUES (%s, %s, %s, %s, %s)""", (extras_id, factura_finala, nid, _d(baza), _d(tva)))
    return nid


def _pe_firma(conn, schema):
    """Emiterea facturii citește tabelele firmei necalificat: calea schemei, numai în tranzacția curentă (SET LOCAL)."""
    from psycopg2 import sql
    with conn.cursor() as cur:
        cur.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(schema)))


def motiv_avans(conn, l, rest, cota, partener, schema=None):
    """Refuzul tratării restului ca avans de la client (AC794 / AC788), înaintea oricărei scrieri, sau None."""
    if l["tip"] != "incasare":
        return "Avansul de la client se alege numai pe o încasare. O plată în avans către furnizor se înregistrează din Casă sau din Registru jurnal."
    if l.get("valuta"):
        return "Avansul încasat în valută nu se tratează automat: înregistrează-l din Registru jurnal."
    if rest <= 0:
        return "Nu rămâne nimic de tratat ca avans: suma liniei e alocată integral facturilor."
    p = partener or {}
    if not _cui(p.get("cui")):
        return "Alege clientul care a plătit avansul (codul fiscal): factura de avans se emite pe numele lui."
    if l.get("cui_detectat") and _cui(l["cui_detectat"]) != _cui(p.get("cui")):
        return ("Clientul ales (%s) nu e plătitorul din extras (%s): avansul se emite pe numele celui care a plătit."
                % (p.get("cui"), l["cui_detectat"]))
    try:
        c = Decimal(str(cota))
    except Exception:
        return "Alege cota de TVA a avansului."
    from core.uc_comun import _platitor_tva_firma
    if schema:
        _pe_firma(conn, schema)
    if not _platitor_tva_firma(conn):
        if c != 0:
            return "Firma nu e plătitoare de TVA: avansul se facturează fără TVA (cota 0)."
    elif c not in (Decimal(21), Decimal(11), Decimal(0)):
        return "Cota avansului poate fi 21%, 11% sau 0% (operațiune scutită)."
    return None


def incaseaza_avans(conn, schema, l, rest, cota, partener, doc, banca):
    """Factura de avans, nota încasării ei (`banca` = 4111) și legătura, toate în tranzacția apelantului. -> (id factură, id notă)."""
    from core import facturi_api
    from core.uc_comun import _platitor_tva_firma
    _pe_firma(conn, schema)
    baza, tva = imparte(rest, cota)
    p = partener or {}
    nume = (p.get("nume") or "").strip() or p.get("cui")
    r = facturi_api.emite_factura(conn, [dict(descriere="Avans încasat prin bancă la %s" % l["data"], cantitate=1, um="buc",
                                              pret_unitar=baza, cota_tva=int(Decimal(str(cota))), cont_venit="419")],
                                  tert_nume=nume, tert_cui=p.get("cui"), data_emitere=str(l["data"]), data_scadenta=str(l["data"]),
                                  moneda="RON", platitor_tva=_platitor_tva_firma(conn), tip_operatiune="avans", tert_tara="RO")
    fid = r["factura_id"]
    with conn.cursor() as cur:
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                        VALUES (%s, %s, %s, 'banca', 'ciorna', %s) RETURNING id""",
                    (l["data"], fid, ((l.get("descriere") or "")[:160] or "încasare avans") + " — avans", doc))
        nid = cur.fetchone()[0]
        cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                        VALUES (%s, %s, '4111', %s, %s, %s)""", (nid, banca, _d(rest), p.get("cui"), nume))
        cur.execute(f"""INSERT INTO {schema}.avansuri_bancare_incasate (extras_id, factura_avans, nota_incasare, baza, tva)
                        VALUES (%s, %s, %s, %s, %s)""", (l["id"], fid, nid, baza, tva))
    return fid, nid
