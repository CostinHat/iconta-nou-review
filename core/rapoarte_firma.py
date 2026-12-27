# -*- coding: utf-8 -*-
"""core/rapoarte_firma.py — [17.5-K62, AC609] «Rapoarte» din fereastra firmei: cele 11 rapoarte ale contabilului (balanță, fișa contului,
registru jurnal, cartea mare, jurnalul de vânzări, jurnalul de cumpărări, fișele de parteneri, scadențar, stocuri, salarii, mijloace fixe),
fiecare cu aceleași patru reglaje — perioada (de la / până la), filtrul, coloanele și gruparea —, variante numite (pe firmă sau pe cabinet),
Excel și PDF cu aceleași cifre ca ecranul (`rapoarte_export`) și, din orice cifră, documentele sursă care o compun.

O singură sursă pe raport: CONTRIBUȚIILE documentelor (o notă, o factură, o mișcare de stoc, un stat de plată, un mijloc fix), fiecare cu cheile
de grupare și valorile pe coloane. Rândurile raportului, exporturile și lista «Documente sursă» se calculează din aceleași contribuții, deci
cifra de pe ecran = suma documentelor ei = celula din Excel = rândul din PDF. Sursele refolosite: notele VALIDATE ale Registrului jurnal (ca
balanța, `documente_api`), facturile și soldul lor rămas (`reconciliere_api.facturi_deschise`, ca scadențarul), mișcările de stoc, statele de
plată și registrul mijloacelor fixe. Numai citire."""
import datetime as _dt
from decimal import Decimal

from psycopg2.extras import RealDictCursor

#: (cheie, titlu, descriere, grupări [(cheie, etichetă, fel)], coloane [(cheie, etichetă)], nota perioadei)
#: `fel` al grupării decide filtrul: «cont» = contul începe cu textul filtrului; «text» = eticheta conține textul (fără majuscule / minuscule)
RAPOARTE = (
    ("balanta", "Balanță", "Rulajele debitoare și creditoare ale conturilor, din notele validate",
     (("cont", "Cont", "cont"), ("sintetic", "Cont sintetic", "cont")),
     (("rulaj_debitor", "Rulaj debitor"), ("rulaj_creditor", "Rulaj creditor"), ("diferenta", "Diferență")), None),
    ("fisa", "Fișa contului", "Mișcările unui cont în perioadă: debit, credit, sold",
     (("cont", "Cont", "cont"), ("corespondent", "Cont corespondent", "cont")),
     (("debit", "Debit"), ("credit", "Credit"), ("sold", "Sold")), None),
    ("jurnal", "Registru jurnal", "Notele validate, pe contul debitor sau creditor",
     (("cont_debitor", "Cont debitor", "cont"), ("cont_creditor", "Cont creditor", "cont"), ("luna", "Lună", "text")),
     (("suma", "Sumă"), ("linii", "Linii de notă")), None),
    ("carte", "Cartea mare", "Debitul și creditul fiecărui cont, cu rulajul net",
     (("cont", "Cont", "cont"), ("sintetic", "Cont sintetic", "cont")),
     (("debit", "Debit"), ("credit", "Credit"), ("rulaj_net", "Rulaj net")), None),
    ("vanzari", "Jurnal de vânzări", "Facturile emise: bază, TVA și total",
     (("partener", "Partener", "text"), ("luna", "Lună", "text")),
     (("baza", "Bază"), ("tva", "TVA"), ("total", "Total")), None),
    ("cumparari", "Jurnal de cumpărări", "Facturile primite: bază, TVA și total",
     (("partener", "Partener", "text"), ("luna", "Lună", "text")),
     (("baza", "Bază"), ("tva", "TVA"), ("total", "Total")), None),
    ("parteneri", "Fișele de parteneri", "Clienți și furnizori: facturat, de încasat, de plătit",
     (("partener", "Partener", "text"),),
     (("de_incasat", "De încasat"), ("de_platit", "De plătit"), ("facturat", "Facturat")),
     "Sumele de încasat și de plătit sunt resturile de azi ale facturilor emise în perioadă, după notele validate: încasările, plățile și "
     "compensările în ciornă nu sunt scăzute."),
    ("scadentar", "Scadențar", "Facturile neîncasate și neplătite, pe partener și pe scadență",
     (("partener", "Partener", "text"), ("scadenta", "Luna scadenței", "text")),
     (("de_incasat", "De încasat"), ("de_platit", "De plătit"), ("restant", "Restant la data finală")),
     "Sumele de încasat și de plătit sunt resturile de azi ale facturilor emise în perioadă, după notele validate: încasările, plățile și "
     "compensările în ciornă nu sunt scăzute."),
    ("stocuri", "Stocuri", "Intrările și ieșirile de stoc, pe articol",
     (("articol", "Articol", "text"), ("luna", "Lună", "text")),
     (("valoare_intrari", "Valoare intrări"), ("cantitate_intrari", "Cantitate intrări"), ("valoare_iesiri", "Valoare ieșiri")), None),
    ("salarii", "Salarii", "Brutul din statele de plată, pe salariat și pe lună",
     (("salariat", "Salariat", "text"), ("luna", "Lună", "text")),
     (("brut", "Brut"), ("zile", "Zile lucrate")), None),
    ("mf", "Mijloace fixe", "Valoarea de intrare a mijloacelor fixe, pe cont",
     (("cont", "Cont", "cont"), ("mijloc", "Mijloc fix", "text")),
     (("valoare_intrare", "Valoare de intrare"), ("numar", "Număr")),
     "Valoarea de intrare cuprinde mijloacele fixe puse în funcțiune până la data finală (inclusiv cele dinaintea datei de început)."),
)
DUPA_CHEIE = {r[0]: r for r in RAPOARTE}
#: coloanele care numără (nu sunt sume de bani): se afișează ca număr întreg
NUMARATOARE = {"linii", "numar", "zile", "cantitate_intrari"}


def catalog():
    """Lista rapoartelor, pentru fereastra «Rapoarte» (titlu, descriere, grupări, coloane)."""
    return [{"cheie": c, "titlu": t, "desc": d, "grupari": [{"cheie": g, "eticheta": e} for g, e, _f in gr],
             "coloane": [{"cheie": k, "eticheta": e} for k, e in co], "nota": n} for c, t, d, gr, co, n in RAPOARTE]


def _data(x, implicit):
    if not x:
        return implicit
    return x if isinstance(x, _dt.date) else _dt.date.fromisoformat(str(x)[:10])


def _d(x):
    return Decimal(str(x or 0))


def _luna(d):
    return "%02d/%d" % (d.month, d.year)


def _doc_nota(n):
    ref = (n["document_ref"] or "").strip() or (n["numar"] or "").strip() or "Nota %s" % n["id"]
    return {"ref": ref, "data": n["data"].isoformat(), "fel": "Notă contabilă",
            "descriere": n["descriere"] or "", "detalii": ["%s = %s" % (n["cont_debit"], n["cont_credit"])]}


def _note(cur, schema, de, pana):
    cur.execute(f"""SELECT i.id, i.data, i.numar, i.document_ref, i.descriere, l.cont_debit, l.cont_credit, l.suma
                    FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                    WHERE i.status = 'validata' AND i.data BETWEEN %s AND %s ORDER BY i.data, i.id, l.id""", (de, pana))
    return cur.fetchall()


def _contributii_note(cur, schema, cheie, de, pana):
    out = []
    for n in _note(cur, schema, de, pana):
        s, doc = _d(n["suma"]), _doc_nota(n)
        if cheie == "jurnal":
            out.append({"doc": doc, "chei": {"cont_debitor": n["cont_debit"],
                                             "cont_creditor": n["cont_credit"], "luna": _luna(n["data"])},
                        "valori": {"suma": s, "linii": Decimal(1)}})
            continue
        for cont, alt, e_debit in ((n["cont_debit"], n["cont_credit"], True), (n["cont_credit"], n["cont_debit"], False)):
            chei = {"cont": cont, "sintetic": str(cont).split(".")[0], "corespondent": alt}
            d, c = (s, Decimal(0)) if e_debit else (Decimal(0), s)
            if cheie == "balanta":
                val = {"rulaj_debitor": d, "rulaj_creditor": c, "diferenta": d - c}
            elif cheie == "fisa":
                val = {"debit": d, "credit": c, "sold": d - c}
            else:
                val = {"debit": d, "credit": c, "rulaj_net": d - c}
            out.append({"doc": doc, "chei": chei, "valori": val})
    return out


def _facturi(cur, schema, directie, de, pana, solduri=False):
    selectie = ("f.data_emitere <= %s AND coalesce(f.tip,'factura') IN ('factura','preluata')" if solduri else
                "f.data_emitere BETWEEN %s AND %s AND coalesce(f.tip,'factura')='factura'")
    parametri = (directie,pana) if solduri else (directie,de,pana)
    cur.execute(f"""SELECT f.id, f.tip, f.serie, f.numar, f.data_emitere, f.data_scadenta, f.tert_nume, f.tert_cui,
                           COALESCE(f.total_lei, f.total) AS total, COALESCE(f.tva_lei, f.tva) AS tva
                    FROM {schema}.facturi f
                    WHERE f.directie = %s AND {selectie} AND COALESCE(f.status,'') <> 'anulata' ORDER BY f.data_emitere, f.id""", parametri)
    return cur.fetchall()


def _doc_factura(f, directie):
    from core.pdf_util import serie_nr
    ref = serie_nr(f["serie"], f["numar"]) if f["serie"] else (f["numar"] or "Factura %s" % f["id"])
    return {"ref": ref, "data": f["data_emitere"].isoformat(), "fel": "Factură preluată" if f.get("tip") == "preluata" else ("Factură emisă" if directie == "emisa" else "Factură primită"),
            "descriere": "%s%s" % (f["tert_nume"] or "", (" · CUI " + f["tert_cui"]) if f["tert_cui"] else ""),
            "detalii": ["Total %s lei, din care TVA %s lei" % (_bani(f["total"]), _bani(f["tva"]))]}


def _bani(x):
    from core.pdf_util import bani
    return bani(x)


def _data_ro(d):
    from core.pdf_util import data_ro
    return data_ro(d)


def _contributii_facturi(conn, cur, schema, cheie, de, pana):
    out = []
    if cheie in ("vanzari", "cumparari"):
        directie = "emisa" if cheie == "vanzari" else "primita"
        for f in _facturi(cur, schema, directie, de, pana):
            t, v = _d(f["total"]), _d(f["tva"])
            out.append({"doc": _doc_factura(f, directie), "chei": {"partener": f["tert_nume"] or "", "luna": _luna(f["data_emitere"])},
                        "valori": {"baza": t - v, "tva": v, "total": t}})
        return out
    from core import reconciliere_api as _rec
    rest = {x["id"]: _d(x["sold"]) for x in _rec.facturi_deschise(conn, schema, la_data=pana, raport=True)}
    for directie in ("emisa", "primita"):
        for f in _facturi(cur, schema, directie, de, pana, solduri=True):
            r = rest.get(f["id"], Decimal(0))
            if not r and (cheie == "scadentar" or f["data_emitere"] < de or f["tip"] == "preluata"):
                continue
            inc, pl = (r, Decimal(0)) if directie == "emisa" else (Decimal(0), r)
            doc = _doc_factura(f, directie)
            doc["detalii"].append("Rest de %s la %s: %s lei" % ("încasat" if directie == "emisa" else "plătit", _data_ro(pana), _bani(r)))
            if cheie == "parteneri":
                val = {"de_incasat": inc, "de_platit": pl, "facturat": _d(f["total"]) if f["data_emitere"] >= de and f["tip"] != "preluata" else Decimal(0)}
                chei = {"partener": f["tert_nume"] or ""}
            else:
                scad = f["data_scadenta"] or f["data_emitere"]
                val = {"de_incasat": inc, "de_platit": pl, "restant": r if f["data_scadenta"] and scad < pana else Decimal(0)}
                chei = {"partener": f["tert_nume"] or "", "scadenta": _luna(scad)}
                doc["detalii"].append("Scadența: %s" % _data_ro(scad))
            out.append({"doc": doc, "chei": chei, "valori": val})
    return out


def _contributii_stocuri(cur, schema, de, pana):
    cur.execute(f"""SELECT m.id, m.data, m.tip, m.cantitate, m.valoare, m.document, a.denumire
                    FROM {schema}.miscari_stoc m JOIN {schema}.articole a ON a.id = m.articol_id
                    WHERE m.data BETWEEN %s AND %s ORDER BY m.data, m.id""", (de, pana))
    out = []
    for m in cur.fetchall():
        intrare = str(m["tip"] or "").startswith("intrare")
        v, q = _d(m["valoare"]), _d(m["cantitate"])
        doc = {"ref": (m["document"] or "").strip() or "Mișcarea %s" % m["id"], "data": m["data"].isoformat(),
               "fel": "Intrare în stoc" if intrare else "Ieșire din stoc", "descriere": m["denumire"] or "",
               "detalii": ["Cantitate %s, valoare %s lei" % (q.normalize(), _bani(v))]}
        out.append({"doc": doc, "chei": {"articol": m["denumire"] or "", "luna": _luna(m["data"])},
                    "valori": {"valoare_intrari": v if intrare else Decimal(0), "cantitate_intrari": q if intrare else Decimal(0),
                               "valoare_iesiri": Decimal(0) if intrare else abs(v)}})
    return out


def _contributii_salarii(cur, schema, de, pana):
    # [17.5-Z4, AC609] zilele lucrate din documentul emis (`date.zile_lucrate`): exemplarele istorice țin în coloană zilele de tichete;
    # coloana rămâne sursa numai pentru un exemplar fără document
    cur.execute(f"""SELECT DISTINCT ON (p.salariat_id, p.luna) p.id, p.luna, p.venit_brut,
                           COALESCE(NULLIF(p.date->>'zile_lucrate', '')::numeric, p.zile_lucrate) AS zile_lucrate,
                           TRIM(CONCAT_WS(' ', s.nume, s.prenume)) AS salariat
                    FROM {schema}.state_plata p JOIN {schema}.salariati s ON s.id = p.salariat_id
                    WHERE p.luna BETWEEN date_trunc('month', %s::date)::date AND %s
                    ORDER BY p.salariat_id, p.luna, p.exemplar DESC NULLS LAST, p.id DESC""", (de, pana))
    out = []
    for p in cur.fetchall():
        luna = _luna(p["luna"])
        doc = {"ref": luna, "data": p["luna"].isoformat(), "fel": "Stat de plată", "descriere": "Statul de plată %s — %s" % (luna, p["salariat"]),
               "detalii": ["Brut %s lei, %s zile lucrate" % (_bani(p["venit_brut"]), p["zile_lucrate"] or 0)]}
        out.append({"doc": doc, "chei": {"salariat": p["salariat"], "luna": luna},
                    "valori": {"brut": _d(p["venit_brut"]), "zile": _d(p["zile_lucrate"])}})
    return out


def _contributii_mf(cur, schema, de, pana):
    cur.execute(f"""SELECT id, cod, denumire, cont_imobilizare, valoare, data_pif FROM {schema}.mijloace_fixe
                    WHERE data_pif <= %s ORDER BY data_pif, id""", (pana,))
    out = []
    for m in cur.fetchall():
        doc = {"ref": (m["cod"] or "").strip() or "Mijlocul fix %s" % m["id"], "data": m["data_pif"].isoformat(),
               "fel": "Mijloc fix", "descriere": "%s · cont %s" % (m["denumire"] or "", m["cont_imobilizare"] or ""),
               "detalii": ["Pus în funcțiune la %s, valoare de intrare %s lei" % (_data_ro(m["data_pif"]), _bani(m["valoare"]))]}
        out.append({"doc": doc, "chei": {"cont": m["cont_imobilizare"] or "", "mijloc": m["denumire"] or ""},
                    "valori": {"valoare_intrare": _d(m["valoare"]), "numar": Decimal(1)}})
    return out


def contributii(conn, schema, cheie, de, pana):
    """Contribuțiile documentelor raportului `cheie` pe perioada [de, pana]."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        if cheie in ("balanta", "fisa", "jurnal", "carte"):
            return _contributii_note(cur, schema, cheie, de, pana)
        if cheie in ("vanzari", "cumparari", "parteneri", "scadentar"):
            return _contributii_facturi(conn, cur, schema, cheie, de, pana)
        if cheie == "stocuri":
            return _contributii_stocuri(cur, schema, de, pana)
        if cheie == "salarii":
            return _contributii_salarii(cur, schema, de, pana)
        return _contributii_mf(cur, schema, de, pana)


def _potriveste(fel, eticheta, filtru):
    f = " ".join(str(filtru or "").split())
    if not f:
        return True
    if fel == "cont":
        return str(eticheta or "").startswith(f)
    return f.casefold() in str(eticheta or "").casefold()


def reglaje(cheie, de=None, pana=None, filtru=None, grupare=None, coloane=None):
    """Reglajele cerute, validate: (definiția, de, pana, filtru, grupare, coloanele vizibile). Refuz explicat (ValueError)."""
    if cheie not in DUPA_CHEIE:
        raise ValueError("Raport necunoscut: %r." % cheie)
    _c, _t, _d_, grupari, coloane_def, _n = DUPA_CHEIE[cheie]
    azi = _dt.date.today()
    de = _data(de, _dt.date(azi.year, 1, 1))
    pana = _data(pana, azi)
    if pana < de:
        raise ValueError("Data finală (%s) e înaintea datei de început (%s)." % (_data_ro(pana), _data_ro(de)))
    grupare = grupare or grupari[0][0]
    if grupare not in {g for g, _e, _f in grupari}:
        raise ValueError("Gruparea %r nu există la acest raport." % grupare)
    toate = [k for k, _e in coloane_def]
    alese = set(coloane) if isinstance(coloane, (list, tuple, set)) else set(str(coloane or "").split(","))
    vizibile = [k for k in toate if k in alese] if coloane else toate
    if not vizibile:
        raise ValueError("Alege cel puțin o coloană.")
    return DUPA_CHEIE[cheie], de, pana, " ".join(str(filtru or "").split()), grupare, vizibile


def calculeaza(conn, schema, cheie, de=None, pana=None, filtru=None, grupare=None, coloane=None, grup=None, coloana=None):
    """Raportul: {raport, titlu, de, pana, filtru, grupare, grupari, coloane, randuri [{grup, valori}], total, nota}; cu `grup` (și
    `coloana`), documentele sursă ale celulei: {documente: [{ref, data, fel, descriere, detalii, valoare}], grup, coloana, total}."""
    d, de, pana, filtru, grupare, vizibile = reglaje(cheie, de, pana, filtru, grupare, coloane)
    _c, titlu, _desc, grupari, coloane_def, nota = d
    fel = {g: f for g, _e, f in grupari}[grupare]
    contr = [c for c in contributii(conn, schema, cheie, de, pana) if _potriveste(fel, c["chei"].get(grupare), filtru)]
    if grup is not None:
        col = coloana or vizibile[0]
        docs = {}
        for c in contr:
            if c["chei"].get(grupare) != grup or not c["valori"].get(col):
                continue
            k = (c["doc"]["ref"], c["doc"]["data"])
            x = docs.setdefault(k, dict(c["doc"], valoare=Decimal(0)))
            x["valoare"] += c["valori"][col]
        lista = [dict(x, valoare=float(x["valoare"])) for x in docs.values()]
        return {"raport": cheie, "titlu": titlu, "grup": grup, "coloana": col,
                "coloana_eticheta": dict(coloane_def)[col], "documente": lista, "total": float(sum((Decimal(str(x["valoare"])) for x in lista), Decimal(0)))}
    randuri = {}
    for c in contr:
        g = c["chei"].get(grupare) or ""
        r = randuri.setdefault(g, {k: Decimal(0) for k, _e in coloane_def})
        for k, v in c["valori"].items():
            r[k] += v
    rows = [{"grup": g, "valori": {k: float(v[k]) for k in vizibile}} for g, v in sorted(randuri.items(), key=lambda x: x[0])]
    total = {k: float(sum((Decimal(str(r["valori"][k])) for r in rows), Decimal(0))) for k in vizibile}
    return {"raport": cheie, "titlu": titlu, "de": de.isoformat(), "pana": pana.isoformat(), "filtru": filtru, "grupare": grupare,
            "grupare_eticheta": {g: e for g, e, _f in grupari}[grupare],
            "grupari": [{"cheie": g, "eticheta": e} for g, e, _f in grupari],
            "coloane": [{"cheie": k, "eticheta": e, "vizibila": k in vizibile, "numaratoare": k in NUMARATOARE} for k, e in coloane_def],
            "randuri": rows, "total": total, "nota": nota}


# ── variantele salvate: pe firmă (schema firmei) sau pe cabinet (citite din toate firmele cabinetului) ──────────────────────────────────────
#: [17.5-K62, AC609] reprezentarea durabilă, fără DDL: rândul `rapoarte_salvate` (tipul «comercial», tiparul F145) poartă în `filtru`
#: raportul și domeniul (`raport`, `domeniu`: «firma» | «cabinet») și reglajele; varianta de cabinet stă în firma în care s-a salvat și se
#: citește din toate firmele aceluiași cabinet (`public.tenants.accounting_firm_id`), niciodată din alt cabinet.
DOMENII = {"firma": "Firma", "cabinet": "Cabinetul"}
TIP_VARIANTA = "comercial"


def variante_raport(conn, schema, tenant_id, cheie):
    """Variantele raportului `cheie` vizibile pe firma `tenant_id`: ale firmei (domeniu «firma») și cele de cabinet ale oricărei firme din
    același cabinet. -> [{id, nume, domeniu, filtru, autor, a_firmei}]."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("""SELECT t.id, t.schema_name FROM public.tenants t
                       WHERE t.accounting_firm_id = (SELECT accounting_firm_id FROM public.tenants WHERE id = %s)
                       ORDER BY t.id""", (tenant_id,))
        firme = cur.fetchall()
        out = []
        for f in firme:
            proprie = f["id"] == tenant_id
            cur.execute("SELECT to_regclass(%s) AS t", ("%s.rapoarte_salvate" % f["schema_name"],))
            if not cur.fetchone()["t"]:
                continue
            cur.execute(f"""SELECT r.id, r.nume, r.filtru,
                                   COALESCE(NULLIF(TRIM(CONCAT_WS(' ', u.prenume, u.nume)), ''), u.email) AS autor
                            FROM {f["schema_name"]}.rapoarte_salvate r LEFT JOIN public.users u ON u.id = r.creat_de
                            WHERE r.tip_raport = %s AND r.filtru->>'raport' = %s
                              AND (r.filtru->>'domeniu' = 'cabinet' OR %s)""", (TIP_VARIANTA, cheie, proprie))
            for r in cur.fetchall():
                fl = r["filtru"] or {}
                out.append({"id": r["id"], "nume": r["nume"], "domeniu": fl.get("domeniu") or "firma", "filtru": fl,
                            "autor": r["autor"] or "(necunoscut)", "a_firmei": proprie})
    out.sort(key=lambda v: (v["domeniu"] != "firma", v["nume"].casefold()))
    return out


def salveaza_varianta(conn, schema, tenant_id, cheie, nume, domeniu, reglaje_, creat_de):
    """Salvează varianta raportului (perioada, filtrul, gruparea, coloanele). -> {ok, id} sau {ok: False, mesaj}."""
    from core import rapoarte_comerciale_api as _rc
    nume = " ".join(str(nume or "").split())
    if domeniu not in DOMENII:
        return {"ok": False, "mesaj": "Alege pentru cine e varianta: firma sau cabinetul."}
    if not nume:
        return {"ok": False, "mesaj": "Scrie numele variantei."}
    try:
        _d0, de, pana, filtru, grupare, vizibile = reglaje(cheie, *(reglaje_.get(k) for k in ("de", "pana", "filtru", "grupare", "coloane")))
    except ValueError as e:
        return {"ok": False, "mesaj": str(e)}
    if any(v["nume"].casefold() == nume.casefold() for v in variante_raport(conn, schema, tenant_id, cheie)):
        return {"ok": False, "mesaj": "Există deja o variantă „%s” la acest raport. Alege alt nume." % nume}
    filtru_json = {"raport": cheie, "domeniu": domeniu, "de": de.isoformat(), "pana": pana.isoformat(), "filtru": filtru,
                   "grupare": grupare, "coloane": vizibile}
    r = _rc.salveaza_varianta(conn, schema, TIP_VARIANTA, nume, filtru_json, creat_de)
    if not r.get("ok"):
        return {"ok": False, "mesaj": "Există deja o variantă cu acest nume în firmă. Alege alt nume."}
    return {"ok": True, "id": r["id"]}
