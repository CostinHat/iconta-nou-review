# -*- coding: utf-8 -*-
"""Conector WooCommerce: import comenzi -> facturi iConta.
Config per tenant in firma_profil (wc_url, wc_ck, wc_cs). Idempotent pe numar comanda."""
import requests
from decimal import Decimal, ROUND_HALF_UP
from psycopg2.extras import RealDictCursor


def comenzi(url, ck, cs, dupa=None, status="completed,processing"):
    """Citeste comenzile din WC REST API."""
    p = {"per_page": 100, "status": status}
    if dupa:
        p["after"] = dupa + "T00:00:00"
    r = requests.get(url.rstrip("/") + "/wp-json/wc/v3/orders",
                     auth=(ck, cs), params=p, timeout=30)
    r.raise_for_status()
    return r.json()


def _bani(x):
    try:
        return Decimal(str(x if x not in (None, "") else 0))
    except Exception:   # noqa: BLE001 — o sumă ilizibilă din magazin nu se ghicește: refuzul o numește
        raise ValueError("suma %r din comanda magazinului nu e un număr" % (x,))


def _ro(x):
    return "{:,.2f}".format(x).replace(",", " ").replace(".", ",").replace(" ", ".")


def reconciliaza(c):
    """[17.5-A5, AC744] PURĂ. Totalul facturii trebuie să fie totalul comenzii din magazin, înaintea emiterii. Transportul
    (`shipping_lines`) și taxele suplimentare (`fee_lines`) nu au loc justificat pe nicio linie de produs: o comandă care le are se
    refuză nominal (cu sumele), fără factură parțială pe produse; la fel o comandă al cărei total diferă de suma liniilor cu taxa lor.
    -> None sau motivul refuzului."""
    nr = str(c.get("number") or c.get("id"))
    transport = sum((_bani(s.get("total")) + _bani(s.get("total_tax")) for s in c.get("shipping_lines") or []), Decimal("0"))
    taxe = sum((_bani(f.get("total")) + _bani(f.get("total_tax")) for f in c.get("fee_lines") or []), Decimal("0"))
    produse = sum((_bani(l.get("total")) + _bani(l.get("total_tax")) for l in c.get("line_items") or []), Decimal("0"))
    if transport or taxe:
        ce = " și ".join(x for x in (("transport de %s" % _ro(transport)) if transport else "",
                                     ("taxe suplimentare de %s" % _ro(taxe)) if taxe else "") if x)
        return ("Comanda %s are %s %s, care nu e pe nicio linie de produs: factura ar ieși pe %s în loc de %s. "
                "Adaugă transportul ca produs în magazin sau emite factura manual; comanda nu se importă."
                % (nr, ce, c.get("currency") or "RON", _ro(produse), _ro(produse + transport + taxe)))
    if c.get("total") not in (None, "") and abs(_bani(c.get("total")) - produse) > Decimal("0.01"):
        return ("Comanda %s are totalul %s în magazin, dar liniile de produs însumează %s: totalurile nu se potrivesc. "
                "Corectează comanda în magazin; comanda nu se importă." % (nr, _ro(_bani(c.get("total"))), _ro(produse)))
    return None


def comanda_in_factura(c):
    """PURA: comanda WC -> dict factura iConta (linii cu preturi fara TVA din WC).
    [17.5-A5, AC744] Refuză (ValueError, cu motivul din `reconciliaza`) comanda al cărei total nu se reconciliază cu liniile."""
    motiv = reconciliaza(c)
    if motiv:
        raise ValueError(motiv)
    linii = []
    for l in c.get("line_items", []):
        cant = Decimal(str(l.get("quantity") or 1))
        total = Decimal(str(l.get("total") or 0))
        pret = (total / cant).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if cant else Decimal("0")
        linii.append({"descriere": l.get("name") or "produs",
                      "cantitate": float(cant), "pret_unitar": float(pret),
                      "cota_tva": None})
    b = c.get("billing") or {}
    nume = (b.get("company") or "").strip() or f'{b.get("first_name","")} {b.get("last_name","")}'.strip() or "client web"
    return {"sursa_numar": str(c.get("number") or c.get("id")),
            "data": str(c.get("date_created") or "")[:10],
            "tert_nume": nume, "tert_cui": None,
            "moneda": c.get("currency") or "RON",
            "total_wc": float(c.get("total") or 0),
            "linii": linii}


def deja_importata(conn, schema, sursa_numar):
    with conn.cursor() as cur:
        cur.execute(f"""SELECT id FROM {schema}.facturi
                        WHERE sursa_externa=%s LIMIT 1""",
                    ("WC-" + sursa_numar,))
        return cur.fetchone() is not None


def config(conn, schema):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"SELECT wc_url, wc_ck, wc_cs, wc_ultima_sinc FROM {schema}.firma_profil LIMIT 1")
        return cur.fetchone()


def sincronizeaza(schema):
    """Import comenzi noi -> facturi emise (status de_preluat). Idempotent pe numar WC-<nr>.

    [P5 val 3, 11.09.2026] NU mai primeste o conexiune. Citirea magazinului are termen de 30 s, iar
    forma dinainte o facea cu conexiunea firmei in mana — impreuna cu toata bucla de emitere.
    Acum: config (faza 1) -> HTTP fara conexiune -> tranzactie scurta cu REVALIDARE (faza 2).
    """
    from core import db, facturi_api
    # ── FAZA 1: configul, fara nimic extern ─────────────────────────────────────────────
    with db.get_conn(schema) as conn:
        with conn.cursor() as _c:
            _c.execute(f"SET search_path TO {schema}")  # [wc_searchpath_v1] emite_factura/produse_api asteapta schema pe conexiune
        cfg = config(conn, schema)
    if not (cfg and cfg["wc_url"] and cfg["wc_ck"] and cfg["wc_cs"]):
        return {"eroare": "WooCommerce neconfigurat"}
    dupa = str(cfg["wc_ultima_sinc"]) if cfg["wc_ultima_sinc"] else None
    # ── I/O EXTERN, fara nicio conexiune (termen 30 s) ──────────────────────────────────
    lista_c = comenzi(cfg["wc_url"], cfg["wc_ck"], cfg["wc_cs"], dupa=dupa)
    # [P5 val 3] Cursul BNR, INAINTE de tranzactia de emitere: monedele sunt deja in comenzile
    # aduse mai sus, iar `curs_pentru` decide pe cache — deci descarcarea trebuie sa se fi facut.
    from core import uc_curs_bnr as _uc_cb
    import datetime as _dt
    for _c in lista_c:
        try:
            _f = comanda_in_factura(_c)
            _uc_cb.asigura_cursul(_f["moneda"], _dt.date.fromisoformat(_f["data"]))
        except Exception:      # noqa: BLE001 — pre-incalzirea nu poate strica importul (refuzul comenzii îl scrie `_importa`)
            pass
    # [R193, comanda Costin 10.10.2026 pct.2] Modelul AI, tot INAINTE de tranzactia de emitere: o citire scurta spune ce linii cer
    # raspunsul lui (produs nou, cont de venit nedecis din denumire), apoi intrebarea se pune cu pool-ul liber.
    from core import cote_tva, uc_comun as _uc
    with db.get_conn(schema) as conn:
        platitor = _uc._platitor_tva_firma(conn)
        de_intrebat = [(str(_c.get("id") or _c.get("number") or ""), facturi_api.intrebari_model(conn, comanda_in_factura(_c)["linii"], platitor))
                        for _c in lista_c if not reconciliaza(_c)]
    from core import consum_ai
    raspunsuri_ai = {}
    for document, intrebari in de_intrebat:
        with consum_ai.lucrare(schema, "comanda_magazin", document):
            cote_tva.intreaba(intrebari, platitor, raspunsuri=raspunsuri_ai)
    # ── FAZA 2: tranzactie scurta, cu REVALIDARE ────────────────────────────────────────
    importate, sarite = [], 0
    # [368] începutul scrierii, pe același ceas și cu aceeași marjă ca middleware-ul (`main._autor_si_note_in_coada`)
    from core import uc_coada as _uc_coada_ni
    de_la = _uc_coada_ni.inceputul_scrierii()
    with db.get_conn(schema) as conn:
        with conn.cursor() as _c:
            _c.execute(f"SET search_path TO {schema}")
        # REVALIDARE: magazinul mai e configurat? Daca a fost deconfigurat in cele 30 s, nu se
        # scrie nimic — acelasi raspuns ca atunci cand n-a fost niciodata.
        if not config(conn, schema):
            return {"eroare": "WooCommerce neconfigurat"}
        rez = _importa(conn, schema, lista_c, facturi_api, importate, sarite, raspunsuri_ai)
    if rez["importate"]:
        _note_interne(schema, de_la, rez)
    return rez


def _note_interne(schema, de_la, rez):
    """[deficiența 368, decizia Costin 19.10.2026 „Se validează automat”] Cronul de la 07:30 nu trece prin middleware-ul care validează
    notele unei firme în partidă simplă, deci notele facturilor importate se validează aici, ca note interne, după commitul importului
    (conexiunea lui e închisă). Notele cronului n-au autor (`creat_de_id` NULL), deci numai ele se iau aici; pe ruta
    `/tenants/…/woocommerce/sincronizeaza` notele poartă autorul cererii și le validează middleware-ul (apelul de aici nu le găsește). Un
    refuz nu strică importul: nota rămâne ciornă, iar refuzul intră în rezultat (jurnalul jobului, tipărit de `_main`)."""
    from core import observare as _obs, uc_coada as _uc_coada
    try:
        ni = _uc_coada.note_interne_schema(schema, None, de_la)
    except Exception as e:  # noqa: BLE001 — facturile sunt importate, notele rămân ciornă; eșecul nu e tăcut
        _obs.esec_secundar("validarea notelor interne (partidă simplă, WooCommerce %s)" % schema, e)
        return
    if ni["interne"] or ni["refuzate"]:
        rez["note_interne"] = ni


def _importa(conn, schema, lista_c, facturi_api, importate, sarite, raspunsuri_ai=None):
    """Bucla de emitere, pe conexiunea fazei a doua. `deja_importata` ramane REVALIDAREA per
    comanda: una intrata intre timp de alta rulare se sare, ca inainte. Statutul de platitor TVA se RECITESTE aici, din profilul
    firmei: pana pe 10.10.2026 emiterea nu-l primea deloc, deci lua implicitul `True` — o firma neplatitoare ar fi facturat cu TVA
    (CF art.310 alin.(10) lit.b), aceeasi clasa reparata la lot 19 pct.4d pe ruta din ecran."""
    from core import uc_comun as _uc
    platitor = _uc._platitor_tva_firma(conn)
    refuzate = []
    from core import migrare_api as _mig
    for c in lista_c:
        try:
            f = comanda_in_factura(c)
        except ValueError as e:
            # [17.5-A5, AC744] totalul nereconciliat (transport, taxe, diferență): refuz nominal, nicio factură; reîncercată după corectare
            nr = str(c.get("number") or c.get("id"))
            if deja_importata(conn, schema, nr):
                sarite += 1
                continue
            refuzate.append(_mig.respinge("woocommerce", "comanda %s" % nr, "emitere_refuzata", str(e), comanda=nr))
            continue
        if not f["linii"]:
            sarite += 1
            continue
        if deja_importata(conn, schema, f["sursa_numar"]):
            sarite += 1
            continue
        # `tert_pf=True` DECLARAT, nu deduc: o comanda din magazinul online vine de la o persoana
        # fizica fara cod fiscal. Daca WooCommerce incepe sa trimita si CUI de firma, aici se
        # citeste codul si se scoate exceptia - pana atunci, tacerea ar fi fost o presupunere.
        try:
            rez = facturi_api.emite_factura(conn, f["linii"],
                                            tert_nume=f["tert_nume"],
                                            data_emitere=f["data"],
                                            moneda=f["moneda"],
                                            tert_pf=True, platitor_tva=platitor, raspunsuri_ai=raspunsuri_ai)
        except ValueError as e:
            # [10.10.2026] Refuzul emiterii (cota sau contul nedeterminat, o linie incompleta) iesea ca „eroare 500” si oprea
            # sincronizarea la prima comanda refuzata. Acum comanda ramane neimportata, cu motivul pe ecran, iar celelalte merg mai
            # departe. Rollback-ul anuleaza si SET-ul schemei facut in tranzactia lui, deci se reface.
            conn.rollback()
            with conn.cursor() as cur:
                cur.execute(f"SET search_path TO {schema}")
            from core import migrare_api as _mig
            refuzate.append(_mig.respinge("woocommerce", "comanda %s" % f["sursa_numar"], "emitere_refuzata", str(e),
                                          comanda=f["sursa_numar"]))
            continue
        with conn.cursor() as cur:
            cur.execute(f"UPDATE {schema}.facturi SET sursa_externa=%s WHERE id=%s",
                        ("WC-" + f["sursa_numar"], rez["factura_id"]))
        conn.commit()
        importate.append({"comanda": f["sursa_numar"], "factura_id": rez["factura_id"],
                          "total": rez.get("total")})
    if not refuzate:   # o comanda refuzata se reincearca la sincronizarea urmatoare: data citirii nu trece peste ea
        _marcheaza_citirea(conn, schema)
    conn.commit()
    return {"importate": importate, "sarite": sarite, "refuzate": refuzate}


def _marcheaza_citirea(conn, schema):
    """Data ultimei citiri a magazinului (filtrul `after` al citirii urmatoare)."""
    import datetime
    with conn.cursor() as cur:
        cur.execute(f"UPDATE {schema}.firma_profil SET wc_ultima_sinc=%s",
                    (datetime.date.today().isoformat(),))


def _main():
    """Cron: sincronizeaza toti tenantii cu WC configurat."""
    from core import db
    db.init_pool()
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT schema_name FROM public.tenants ORDER BY id")
        scheme = [r[0] for r in cur.fetchall()]
    for schema in scheme:
        try:
            with db.get_conn(schema) as conn:
                cfg = config(conn, schema)
            if not (cfg and cfg["wc_url"]):
                continue
            # [P5 val 3] conexiunea de mai sus s-a inchis; `sincronizeaza` si le deschide pe ale ei
            r = sincronizeaza(schema)
            print(f"{schema}: {len(r.get('importate', []))} importate, {r.get('sarite', 0)} sarite")
            for _n in (r.get("note_interne") or {}).get("refuzate", []):   # [368] refuzul validării interne, în jurnalul jobului
                print(f"{schema}: nota {_n['eticheta']} a rămas ciornă: {_n['motiv']}")
        except Exception as e:
            print(f"{schema}: EROARE {e}")


if __name__ == "__main__":
    from core import cron
    cron.ruleaza("woocommerce", _main)
