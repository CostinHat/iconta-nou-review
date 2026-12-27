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

from core import chei_unice   # [AC980]
from core.pdf_util import serie_nr as _serie_nr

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


def imparte_pe_factura(suma, cota):
    """PURĂ. [AC1010] Suma încasată -> (baza, tva, rotunjire), cu TVA-ul cum îl scrie factura (baza × cota, rotunjit o dată — `tva_calcul`). La
    unele sume nicio bază cu două zecimale nu dă exact totalul (100,00 la 21%: 82,64 + 17,35 = 99,99): factura ia cel mai mare total care nu
    trece de încasare, iar banul rămas e diferență de rotunjire."""
    from core.tva_calcul import tva_din_baza
    s = _d(suma)
    b, _t = imparte(s, cota)
    for x in (b + DOI, b, b - DOI):
        t = tva_din_baza(x, cota)
        if x + t <= s:
            return x, t, s - x - t
    raise ValueError("Suma avansului nu se poate împărți în bază și TVA.")


#: [AC1010] diferența de rotunjire a încasării față de factura de avans: OMFP 1802/2014, contul 7588 „Alte venituri din exploatare”
CONT_ROTUNJIRE = "7588"


def _tabele(numerar):
    return ("avansuri_numerar", "regularizari_avans_numerar", "casa_id") if numerar else (
        "avansuri_bancare_incasate", "regularizari_avans_bancar", "extras_id")


def disponibil(cur, schema, extras_id, blocheaza=False, numerar=False):
    """Avansul bancar al liniei de extras, cu factura lui și ce a rămas de consumat; None = linia nu e un avans încasat."""
    avansuri, _, cheie = _tabele(numerar)
    cur.execute(f"""SELECT a.{cheie}, a.factura_avans, a.baza, a.tva, a.baza_folosita, a.tva_folosita,
                           f.tert_cui, f.tert_nume, f.moneda, f.data_emitere, f.serie, f.numar
                      FROM {schema}.{avansuri} a JOIN {schema}.facturi f ON f.id = a.factura_avans
                     WHERE a.{cheie} = %s{" FOR UPDATE OF a" if blocheaza else ""}""", (extras_id,))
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


def _acelasi_client(cui_a, nume_a, cui_b, nume_b):
    """Același client: codul fiscal; persoana fizică fără cod, numele scris la fel (fără diferența de majuscule și spații)."""
    if _cui(cui_a) or _cui(cui_b):
        return _cui(cui_a) == _cui(cui_b)
    nume = [" ".join(str(n or "").split()).lower() for n in (nume_a, nume_b)]
    return bool(nume[0]) and nume[0] == nume[1]


def cota_numerar(conn, cota):
    """Firma neplătitoare de TVA nu alege cota: avansul ei se facturează cu 0."""
    from core.uc_comun import _platitor_tva_firma
    return cota if _platitor_tva_firma(conn) else 0


def motiv_regularizare(cur, schema, extras_id, baza, tva, tert_cui, moneda, data, numerar=False, tert_nume=None):
    """Refuzul alegerii «Regularizare avans» înaintea oricărei scrieri (AC793), sau None. Blochează rândul avansului (FOR UPDATE): două
    finale simultane pe același avans se așteaptă una pe alta, iar a doua vede disponibilul rămas."""
    try:
        baza, tva = _d(baza), _d(tva)
    except Exception:
        return "Suma avansului de regularizat nu e un număr."
    av = disponibil(cur, schema, extras_id, blocheaza=True, numerar=numerar)
    if av is None:
        return "Avansul ales nu e o încasare în avans documentată. Alege avansul clientului din lista avansurilor încasate."
    doc = _serie_nr(av["serie"], av["numar"])
    if not _acelasi_client(av["tert_cui"], av["tert_nume"], tert_cui, tert_nume):
        return ("Avansul din factura %s e al clientului %s (%s), nu al partenerului acestei facturi: se regularizează numai la factura "
                "aceluiași client." % (doc, av["tert_nume"] or "", av["tert_cui"] or "fără cod fiscal"))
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


def regularizare_pe_linii(linii, baza, tva):
    """Numai linia declarată pe 419 și reconciliată cu documentul ales stinge avansul pe factură."""
    from core import tva_calcul
    alese = [l for l in linii if (l.get("cont_venit") or "").strip() == "419"]
    if not alese:
        return False
    if any(tva_calcul.net_linie(l["cantitate"], l["pret_unitar"], l.get("valoare_neta")) >= 0 for l in alese):
        raise ValueError("Linia 419 de regularizare trebuie să scadă avansul ales.")
    cote = tva_calcul.pe_cote(alese)
    if -sum(b for b, _ in cote.values()) != _d(baza) or -sum(t for _, t in cote.values()) != _d(tva):
        raise ValueError("Baza și TVA de pe liniile 419 nu corespund documentului de avans ales.")
    return True


def regularizeaza(cur, schema, factura_finala, extras_id, baza, tva, data, cui, nume, numerar=False, nota_facturii=None):
    """Documentul de compensare al finalei (419 = 4111, 4427 = 4111), legat de finală, și legătura cu avansul (declanșatorul verifică
    limita). Se cheamă după `motiv_regularizare` fără refuz, în aceeași tranzacție cu finala. -> id-ul notei."""
    _, regularizari, cheie = _tabele(numerar)
    nid = nota_facturii
    if nid is None:
        av = disponibil(cur, schema, extras_id, numerar=numerar)
        doc = _serie_nr(av["serie"], av["numar"])
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                        VALUES (%s, %s, %s, 'regularizare_avans', 'ciorna', %s) RETURNING id""",
                    (data, factura_finala, "Regularizare avans încasat (factura de avans %s)" % doc, "Regularizare avans %s" % doc))
        r = cur.fetchone()
        nid = r["id"] if isinstance(r, dict) else r[0]
        for deb, suma in (("419", _d(baza)), ("4427", _d(tva))):
            if suma > 0:
                cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                                VALUES (%s, %s, '4111', %s, %s, %s)""", (nid, deb, suma, cui, nume))
    cur.execute(f"""INSERT INTO {schema}.{regularizari} ({cheie}, factura_finala, nota_id, baza, tva)
                    VALUES (%s, %s, %s, %s, %s)""", (extras_id, factura_finala, nid, _d(baza), _d(tva)))
    return nid


def _pe_firma(conn, schema):
    """Emiterea facturii citește tabelele firmei necalificat: calea schemei, numai în tranzacția curentă (SET LOCAL)."""
    from psycopg2 import sql
    with conn.cursor() as cur:
        cur.execute(sql.SQL("SET LOCAL search_path TO {}, public").format(sql.Identifier(schema)))


def motiv_avans(conn, l, rest, cota, partener, schema=None, numerar=False):
    """Refuzul tratării restului ca avans de la client (AC794 / AC788), înaintea oricărei scrieri, sau None."""
    if l["tip"] != "incasare":
        return "Avansul de la client se alege numai pe o încasare. O plată în avans către furnizor se înregistrează din Casă sau din Registru jurnal."
    if l.get("valuta"):
        return "Avansul încasat în valută nu se tratează automat: înregistrează-l din Registru jurnal."
    if rest <= 0:
        return "Nu rămâne nimic de tratat ca avans: suma liniei e alocată integral facturilor."
    p = partener or {}
    if numerar and not _cui(p.get("cui")):   # persoana fizică fără cod fiscal: factura de avans se emite pe numele ei
        if not str(p.get("nume") or "").strip():
            return "Scrie numele clientului care a plătit avansul: factura de avans se emite pe numele lui."
    elif not _cui(p.get("cui")):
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


def _avans_dublat(cur, e):
    """[AC980] A doua salvare simultană a aceluiași avans: refuz numit, iar tranzacția ei (factura, nota) se anulează întreagă."""
    from core import erori
    return erori.Conflict("Avansul acestei încasări are deja factura lui: altă salvare l-a înregistrat între timp. Reîncarcă ecranul.")


def _conteaza_avansul(conn, factura):
    """[AC917.1] Factura de avans se naște din încasarea ei, deci „posibila dublare” (altă notă cu aceeași sumă în lună) nu oprește nota
    4111 = 419 / 4427: se scrie ca la butonul «Contabilizează». Orice alt motiv oprește toată operațiunea, cu textul lui."""
    from core import contare_facturi as cf
    contare = factura.get("contare") or {}
    if contare.get("stare") in ("contata", "deja_contata"):
        return
    if contare.get("cod") != "POSIBILA_DUBLARE":
        raise ValueError((contare.get("afirmatie") or {}).get("motiv") or "Nu s-a scris nota facturii de avans.")
    try:
        with cf.cursor_dict(conn) as cur:
            factura["contare"] = cf.contabilizeaza(cur, "", factura["factura_id"], automat=False)
    except cf.RefuzContare as e:
        raise ValueError(e.mesaj) from e


def _emite(conn, linii, *, platitor_tva, **date):
    """[AC981] Factura de avans, cu refuzul emiterii (serie lipsă, capital, client) spus contabilului: toată operațiunea se anulează, nimic
    nu rămâne scris."""
    from core import erori, facturi_api
    try:
        factura = facturi_api.emite_factura(conn, linii, platitor_tva=platitor_tva, **date)
        if factura.get("ok") is False:
            raise ValueError(factura["mesaj"])
        _conteaza_avansul(conn, factura)
        return factura
    except ValueError as e:
        raise erori.DateInvalide("Factura de avans nu s-a emis, iar încasarea nu s-a înregistrat. %s" % e) from e


@chei_unice.operatiune_atomica
def incaseaza_avans(conn, schema, l, rest, cota, partener, doc, banca):
    """Factura de avans, nota încasării ei (`banca` = 4111) și legătura, toate în tranzacția apelantului. -> (id factură, id notă)."""
    from core import facturi_api
    from core.uc_comun import _platitor_tva_firma
    _pe_firma(conn, schema)
    baza, tva, rotunjire = imparte_pe_factura(rest, cota)
    p = partener or {}
    nume = (p.get("nume") or "").strip() or p.get("cui")
    r = _emite(conn, [dict(descriere="Avans încasat prin bancă la %s" % l["data"], cantitate=1, um="buc",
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
                        VALUES (%s, %s, '4111', %s, %s, %s)""", (nid, banca, _d(rest) - rotunjire, p.get("cui"), nume))
        if rotunjire:
            cur.execute(f"INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s, %s, %s, %s)",
                        (nid, banca, CONT_ROTUNJIRE, rotunjire))
        with chei_unice.refuza_dublura(cur, ("avansuri_bancare_incasate_pkey", "avansuri_bancare_incasate_factura_avans_key"), _avans_dublat):
            cur.execute(f"""INSERT INTO {schema}.avansuri_bancare_incasate (extras_id, factura_avans, nota_incasare, baza, tva)
                            VALUES (%s, %s, %s, %s, %s)""", (l["id"], fid, nid, baza, tva))
    return fid, nid


def lista(conn, cui, moneda, zi, nume=None):
    from core import cui_forma
    if cui_forma.stocare(cui):
        client, valoare = cui_forma.SQL.format(c="f.tert_cui") + "=%s", cui_forma.stocare(cui)
    else:
        client = cui_forma.SQL.format(c="f.tert_cui") + "='' AND lower(regexp_replace(btrim(f.tert_nume), '\\s+', ' ', 'g'))=%s"
        valoare = " ".join(str(nume or "").split()).lower()
        if not valoare:
            return []
    from psycopg2.extras import RealDictCursor
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        rezultat = []
        for numerar in (False, True):
            tabel, _, cheie = _tabele(numerar)
            cur.execute(f"""SELECT a.{cheie}, f.serie, f.numar, f.moneda, f.data_emitere,
                              (a.baza-a.baza_folosita)::text AS baza, (a.tva-a.tva_folosita)::text AS tva
                       FROM {tabel} a JOIN facturi f ON f.id=a.factura_avans
                       WHERE """ + client +
                    " AND f.moneda=%s AND f.data_emitere<=%s AND a.baza>a.baza_folosita ORDER BY f.data_emitere,f.id",
                    (valoare, moneda, zi))
            rezultat.extend(cur.fetchall())
        return rezultat


@chei_unice.operatiune_atomica
def documenteaza_numerar(conn, schema, op, incasare):
    """Factura și TVA la data încasării, în tranzacția chitanței."""
    from core import facturi_api, casa_api
    from core.uc_comun import _platitor_tva_firma
    cota = cota_numerar(conn, op.get("cota_avans"))
    client = dict(nume=op.get("partener"), cui=op.get("cui"))
    motiv = motiv_avans(conn, dict(tip="incasare"), _d(incasare["suma"]), cota, client, schema, numerar=True)
    if motiv:
        raise ValueError(motiv)
    baza, tva, rotunjire = imparte_pe_factura(incasare["suma"], cota)
    r = _emite(conn, [dict(descriere="Avans în numerar",cantitate=1,um="buc",
                           pret_unitar=baza,cota_tva=int(Decimal(str(cota))),cont_venit="419")],
                           tert_nume=client["nume"], tert_cui=client["cui"], data_emitere=str(op["data"]),
                           data_scadenta=str(op["data"]), moneda="RON", platitor_tva=_platitor_tva_firma(conn),
                           tip_operatiune="avans", tert_tara=op.get("tert_tara") or "RO",
                           tert_pf=not _cui(client["cui"]))
    fid = r["factura_id"]
    if rotunjire:
        with conn.cursor() as c:
            c.execute(f"""UPDATE {schema}.inregistrari_linii SET suma = suma - %s
                           WHERE inregistrare_id = %s AND cont_debit = '5311' AND cont_credit = '4111' RETURNING id""",
                      (rotunjire, incasare["inregistrare_id"]))
            if len(c.fetchall()) != 1:
                raise ValueError("Nota încasării nu are rândul 5311 = 4111: diferența de rotunjire nu se poate scrie.")
            c.execute(f"INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s, '5311', %s, %s)",
                      (incasare["inregistrare_id"], CONT_ROTUNJIRE, rotunjire))
    legatura = casa_api.leaga(conn, schema, incasare["id"], fid, rotunjire=rotunjire)
    if not legatura or not legatura.get("ok"):
        raise ValueError((legatura or {}).get("eroare","Încasarea nu se poate lega de factura de avans."))
    with conn.cursor() as c, chei_unice.refuza_dublura(
            c, ("avansuri_numerar_pkey", "avansuri_numerar_cerere_key", "avansuri_numerar_factura_avans_key"), _avans_dublat):
        c.execute(f"""INSERT INTO {schema}.avansuri_numerar(cerere,casa_id,factura_avans,nota_incasare,baza,tva)
                      VALUES (%s,%s,%s,%s,%s,%s)""", (op.get("cerere_avans"),incasare["id"],fid,incasare["inregistrare_id"],baza,tva))
    incasare["factura_id"] = fid
    incasare["factura_avans"] = {"id": fid, "serie": r.get("serie"), "numar": r.get("numar")}   # [AC1013] numită pe ecran după salvare
