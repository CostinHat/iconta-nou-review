# -*- coding: utf-8 -*-
"""core/stocuri_lant.py — lanțul CMP al unui articol (comanda 17.5-F8 pct. 2, AC228 / AC229): starea rândurilor fișei, soldul validat,
refuzul validării unei ieșiri cât o intrare anterioară nu e în evidență, reevaluarea în cascadă a ieșirilor în ciornă și urma ștergerilor.

Metoda (decizia arhitectului, păstrată pentru stocul cantitativ-valoric): OMFP 1802/2014, anexa, pct. 96 alin. (1) lit. a) și alin. (2) —
costul mediu ponderat, calculat după fiecare recepție; pct. 287 alin. (1)–(2) — metoda se aplică cu consecvență. Ordinea mișcărilor e
strictă: (data, id). O ieșire se evaluează din PREFIXUL strict anterior ei (inclusiv în aceeași zi, cu id mai mic): valoarea = cantitate ×
(valoarea soldului anterior / cantitatea soldului anterior), cu Decimal și ROUND_HALF_UP la ban numai la final (`stocuri_cv.fisa_magazie`);
la epuizarea stocului ieșirea ia valoarea rămasă. Cele patru zecimale ale CMP-ului afișat nu intră în calcul.

Stocul FIZIC = toate mișcările înregistrate (inclusiv recepția documentată cu nota încă în ciornă); stocul ÎN EVIDENȚĂ = mișcările cu notă
validată și soldul preluat dovedit (mișcarea fără notă și fără document: importul soldului inițial). O mișcare a unui document (NIR, factură
primită) fără nicio notă e fizică, dar nu e în evidență: e „fără notă” și nu intră în totalul validat.
"""
import json
from decimal import Decimal

from psycopg2.extras import RealDictCursor

from core import erori as _erori
from core import pdf_util as _pu
from core import stocuri_cv as _m

TEMEI = "OMFP 1802/2014, anexa, pct. 96 alin. (1) lit. a) și alin. (2); pct. 287 alin. (1)–(2)"
COD_PREFIX = "CMP_PREFIX_IN_CIORNA"
COD_VALOARE = "CMP_VALOARE_NEJUSTIFICATA"
COD_LANT = "CMP_LANT_VALIDAT"

#: eticheta stării unui rând al fișei (contractul F8 pct. 2 e: valorile exacte)
STARI = {"validata": "validată", "ciorna": "ciornă", "fara_nota": "fără notă"}


class RefuzLant(_erori.Conflict, ValueError):
    """Schimbarea ar modifica istoricul de dinaintea unei ieșiri validate: refuz numit, fără efect parțial (tranzacția apelantului cade)."""


def _p(schema):
    return ('"%s".' % str(schema).strip('"')) if schema else ""


def _zi(d):
    return _pu.data_ro(d) if d not in (None, "") else ""


def _cheie(m):
    return (str(m["data"])[:10], int(m["id"]))


def e_sold_preluat(m):
    """Mișcarea fără notă și fără document legat (NIR, factură, Z): soldul preluat la import — dovedit prin documentul de preluare, nu prin notă."""
    return not m.get("nir_id") and not m.get("factura_id") and not m.get("inregistrare_id") and not m.get("z_inregistrare_id")


def origine_fara_nota(m):
    """De unde vine un rând „fără notă”, pentru contabil."""
    if e_sold_preluat(m):
        return "sold preluat (fără notă: intră în evidență prin balanța de preluare)"
    return "documentul nu are încă notă contabilă: marfa e în stocul fizic, nu și în evidență"


def miscari(cur, schema, articol_id):
    """Mișcările articolului în ordinea (data, id), cu legăturile lor (documentul, nota, Z-ul)."""
    cur.execute(f"""SELECT id, data, tip, cantitate, pret_unitar, valoare, document, anuleaza_id, inregistrare_id, nir_id, factura_id,
                           z_inregistrare_id FROM {_p(schema)}miscari_stoc WHERE articol_id = %s ORDER BY data, id""", (articol_id,))
    return [dict(r) for r in cur.fetchall()]


def clasa(cur, schema):
    from core import repo_stocuri
    return repo_stocuri.clasa_miscarilor(cur, schema)


def in_evidenta(m, cls):
    """Mișcarea intră în stocul validat: notă validată, sau sold preluat dovedit."""
    c = cls.get(m["id"], "fara_nota")
    return c == "validata" or (c == "fara_nota" and e_sold_preluat(m))


def sold_validat(mis, cls):
    """{"cantitate", "valoare"} al stocului ÎN EVIDENȚĂ (str), sau None dacă o ieșire validată ar trece peste stocul validat."""
    try:
        fv = _m.fisa_magazie([m for m in mis if in_evidenta(m, cls)])
    except ValueError:
        return None
    if not fv:
        return {"cantitate": "0", "valoare": "0.00"}
    return {"cantitate": str(fv[-1]["sold_cantitate"]), "valoare": str(fv[-1]["sold_valoare"])}


def blocheaza(cur, schema, articole):
    """Serializarea lanțului: rândurile articolelor, în ordine stabilă (id crescător), până la sfârșitul tranzacției."""
    ids = sorted({int(a) for a in articole if a is not None})
    if ids:
        cur.execute(f"SELECT id FROM {_p(schema)}articole WHERE id = ANY(%s) ORDER BY id FOR UPDATE", (ids,))


def _stornate(mis):
    return {m["anuleaza_id"] for m in mis if m.get("anuleaza_id")}


def _eticheta(m):
    doc, zi = (m.get("document") or "mișcarea %s" % m["id"]).strip(), _zi(m["data"])
    return "„%s”" % doc if zi and zi in doc else "„%s” din %s" % (doc, zi)


def _iesiri_notei(cur, schema, nota_id):
    cur.execute(f"""SELECT m.id, m.articol_id, a.denumire, a.um FROM {_p(schema)}miscari_stoc m JOIN {_p(schema)}articole a ON a.id = m.articol_id
                    WHERE m.inregistrare_id = %s AND m.tip = 'iesire' AND m.cantitate > 0 AND m.anuleaza_id IS NULL ORDER BY m.id""", (nota_id,))
    return [dict(r) for r in cur.fetchall()]


def refuz_validare(conn, schema, nota_id):
    """[17.5-F8 pct. 2 b] Refuzul validării unei note care scoate marfă la CMP, sau None. Recitește sub blocare mișcările articolelor ei:
    (1) o intrare sau o ajustare cu efect în prefixul strict al ieșirii (data, id), care nu a intrat în evidență (notă în ciornă, sau
    documentul fără notă) — refuz cu documentul, data și pasul; soldul preluat dovedit nu blochează; o mișcare stornată în prefix împreună cu
    stornarea ei nu are efect; (2) cu prefixul în evidență, cantitatea și valoarea la ban a ieșirii se confruntă cu evidența de la aceeași
    poziție — o diferență (de pildă o ieșire anterioară încă în ciornă, cu altă valoare) e refuz identificabil.
    Numai la firma cantitativ-valorică. -> {"mesaj", "cod", "temei", "documente"} sau None."""
    from core import metoda_stoc as _ms
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        if _ms.citeste(cur, schema) != _ms.CV:
            return None
        iesiri = _iesiri_notei(cur, schema, nota_id)
        if not iesiri:
            return None
        blocheaza(cur, schema, [x["articol_id"] for x in iesiri])
        cls = clasa(cur, schema)
        for x in iesiri:
            mis = miscari(cur, schema, x["articol_id"])
            poz = next((i for i, m in enumerate(mis) if m["id"] == x["id"]), None)
            if poz is None:
                continue
            ies = mis[poz]
            prefix = mis[:poz]
            st = _stornate(prefix) & {m["id"] for m in prefix}
            blocante = [m for m in prefix
                        if m["tip"] in ("intrare", "ajustare") and not m.get("anuleaza_id") and m["id"] not in st
                        and not in_evidenta(m, cls)]
            if blocante:
                docs = "; ".join("%s (%s)" % (_eticheta(m), STARI.get(cls.get(m["id"], "fara_nota")) if cls.get(m["id"]) == "ciorna"
                                              else "fără notă contabilă") for m in blocante)
                return {"cod": COD_PREFIX, "temei": TEMEI, "documente": [m.get("document") for m in blocante],
                        "mesaj": ("Ieșirea %s (%s) nu se poate valida: înaintea ei, în fișa articolului, %s nu au intrat încă în evidență, "
                                  "iar valoarea ieșirii la costul mediu ponderat depinde de ele. Validează întâi aceste documente "
                                  "(Registru jurnal sau De validat), apoi ieșirea.") % (_eticheta(ies), x["denumire"], docs)}
            evid = [m for m in prefix if in_evidenta(m, cls)]
            ipot = {k: v for k, v in ies.items() if k not in ("id", "valoare")}
            try:
                f = _m.fisa_magazie(evid + [ipot], um=x["um"])
            except ValueError as e:
                return {"cod": COD_VALOARE, "temei": TEMEI, "documente": [ies.get("document")],
                        "mesaj": "Ieșirea %s (%s) nu se poate valida: în evidență, la poziția ei, %s. Validează întâi intrările dinaintea ei."
                                 % (_eticheta(ies), x["denumire"], str(e)[:1].lower() + str(e)[1:])}
            justa = Decimal(str(f[-1]["valoare"]))
            scrisa = Decimal(str(ies["valoare"] or 0))
            if justa != scrisa:
                ciorne = [m for m in prefix if m["tip"] == "iesire" and cls.get(m["id"]) == "ciorna"]
                cauza = (" Înaintea ei sunt ieșiri încă în ciornă: %s; validează-le întâi." % "; ".join(_eticheta(m) for m in ciorne)) if ciorne \
                    else " Reevaluează ieșirea (Reface nota din Registru jurnal) și valideaz-o din nou."
                return {"cod": COD_VALOARE, "temei": TEMEI, "documente": [ies.get("document")],
                        "mesaj": ("Ieșirea %s (%s) are valoarea %s lei, iar evidența de dinaintea ei o justifică la %s lei (costul mediu "
                                  "ponderat la acea poziție).%s") % (_eticheta(ies), x["denumire"], _pu.bani(scrisa), _pu.bani(justa), cauza)}
    return None


def _note_ciorna(cur, schema, ids):
    if not ids:
        return {}
    cur.execute(f"SELECT id, status FROM {_p(schema)}inregistrari WHERE id = ANY(%s)", (list(ids),))
    return {r["id"]: r["status"] for r in cur.fetchall()}


def recalculeaza(cur, schema, articol_id, de_la=None, motiv="recalculare"):
    """[17.5-F8 pct. 2 c] Reevaluarea cronologică a ieșirilor la CMP de după `de_la` (data; None = tot lanțul) ale articolului: fiecare ieșire
    încă în ciornă primește valoarea de la poziția ei (prefixul cu valorile NOI), iar mișcarea și rândul de cost al notei (aceleași conturi) se
    actualizează; o notă comună își schimbă numai rândul acelei ieșiri. O ieșire VALIDATĂ după `de_la` a cărei valoare justificată s-ar
    schimba = RefuzLant cu documentul ei (fără efect parțial: apelantul e în aceeași tranzacție). Apelantul a blocat articolul (`blocheaza`).
    Idempotentă: a doua rulare nu scrie nimic. -> [{miscare_id, nota_id, vechi, nou}]."""
    mis = miscari(cur, schema, articol_id)
    if not mis:
        return []
    cls = clasa(cur, schema)
    cur.execute(f"SELECT denumire, um, cont_stoc, cont_cheltuiala FROM {_p(schema)}articole WHERE id = %s", (articol_id,))
    a = dict(cur.fetchone())
    stare_note = _note_ciorna(cur, schema, {m["inregistrare_id"] for m in mis if m.get("inregistrare_id")})
    prag = str(de_la)[:10] if de_la not in (None, "") else ""
    cant, val = Decimal("0"), Decimal("0")
    schimbari = []
    for m in mis:
        c = Decimal(str(m["cantitate"]))
        reevaluabila = (m["tip"] == "iesire" and c > 0 and not m.get("anuleaza_id") and str(m["data"])[:10] >= prag
                        and (m.get("document") or "") != "inventar")
        if reevaluabila and cant > 0:
            justa = val if c == cant else _m._q(c * val / cant)
            scrisa = Decimal(str(m["valoare"] if m["valoare"] is not None else 0))
            nota = m.get("inregistrare_id")
            if justa != scrisa:
                if cls.get(m["id"]) == "validata" or stare_note.get(nota) == "validata":
                    raise RefuzLant({"mesaj": ("Schimbarea nu se poate face: ar modifica valoarea ieșirii validate %s (%s) de la %s la %s lei. "
                                               "Istoricul de dinaintea unei ieșiri validate nu se rescrie: fă corecția printr-un document "
                                               "distinct, la o dată de după ea.") % (_eticheta(m), a["denumire"], _pu.bani(scrisa), _pu.bani(justa)),
                                     "cod": COD_LANT, "temei": TEMEI, "document": m.get("document")})
                if nota and stare_note.get(nota) == "ciorna":
                    _rescrie_nota(cur, schema, nota, a, scrisa, justa)
                cur.execute(f"UPDATE {_p(schema)}miscari_stoc SET valoare = %s WHERE id = %s", (justa, m["id"]))
                schimbari.append({"miscare_id": m["id"], "nota_id": nota, "vechi": str(scrisa), "nou": str(justa), "motiv": motiv})
                m = {**m, "valoare": justa}
        cant, val = _avans(m, cant, val)
    return schimbari


def _avans(m, cant, val):
    """Soldul de după mișcarea `m` (aceleași reguli ca `stocuri_cv.fisa_magazie`, pe valorile scrise)."""
    c = Decimal(str(m["cantitate"]))
    v = Decimal(str(m["valoare"])) if m.get("valoare") is not None else None
    if m["tip"] == "ajustare":
        return cant, _m._q(val + (v or 0))
    if m.get("anuleaza_id") and c < 0:
        if m["tip"] == "intrare":
            cant, val = cant + c, val + (v or 0)
        else:
            cant, val = cant - c, val - (v or 0)
        return cant, (Decimal("0.00") if cant == 0 else _m._q(val))
    if m["tip"] == "intrare":
        v = v if v is not None else _m._q(c * Decimal(str(m.get("pret_unitar") or 0)))
        return cant + c, _m._q(val + v)
    if m["tip"] == "iesire":
        if v is None:
            v = val if c == cant else (_m._q(c * val / cant) if cant > 0 else Decimal("0"))
        cant -= c
        return cant, (Decimal("0.00") if cant <= 0 else _m._q(val - v))
    return cant, val


def _rescrie_nota(cur, schema, nota_id, a, vechi, nou):
    """Rândul de cost al ieșirii în nota ei (ciornă): contul de cheltuială = contul de stoc, cu suma veche -> suma nouă. La o notă comună cu mai
    multe rânduri pe aceleași conturi se schimbă un singur rând (cel cu suma veche), deci totalul notei se reconstruiește din rânduri."""
    cur.execute(f"""SELECT id FROM {_p(schema)}inregistrari_linii WHERE inregistrare_id = %s AND cont_debit = %s AND cont_credit = %s
                    AND suma = %s ORDER BY id LIMIT 1""", (nota_id, a["cont_cheltuiala"], a["cont_stoc"], vechi))
    r = cur.fetchone()
    if r:
        cur.execute(f"UPDATE {_p(schema)}inregistrari_linii SET suma = %s WHERE id = %s", (nou, r["id"]))


def dupa_scriere(cur, schema, articole, data=None, motiv="scriere"):
    """Chemată după ORICE scriere în fișa unui articol (adăugare antedatată, editare, ștergere, ajustare, respingere / stornare, refacerea NIR-ului):
    blochează articolele în ordine stabilă și reevaluează ieșirile în ciornă de după `data`. Numai la firma cantitativ-valorică."""
    from core import metoda_stoc as _ms
    with cur.connection.cursor(cursor_factory=RealDictCursor) as c:
        if _ms.citeste(c, schema) != _ms.CV:
            return []
        blocheaza(c, schema, articole)
        out = []
        for art in sorted({int(x) for x in articole if x is not None}):
            out += recalculeaza(c, schema, art, data, motiv)
        return out


def sterge(cur, schema, ids, motiv):
    """[17.5-F8 pct. 2 d] Ștergerea efectivă a unor mișcări, cu urma lor (`urma`) în aceeași tranzacție. Întoarce rândurile șterse."""
    rows = urma(cur, schema, ids, motiv)
    if rows:
        cur.execute(f"DELETE FROM {_p(schema)}miscari_stoc WHERE id = ANY(%s)", ([r["id"] for r in rows],))
    return rows


def urma(cur, schema, ids, motiv):
    """[17.5-F8 pct. 2 d] Urma durabilă a ștergerii unor mișcări, scrisă ÎNAINTE de ștergere, în `public.audit_log` (aceeași tranzacție: un
    rollback nu lasă urma unei ștergeri care n-a avut loc): firma, articolul, id-ul și data mișcării, tipul, documentul și nota, cantitatea,
    valoarea cu semn, autorul (`iconta.utilizator`), momentul și motivul / operația. Întoarce rândurile."""
    ids = [int(i) for i in ids or []]
    if not ids:
        return []
    with cur.connection.cursor(cursor_factory=RealDictCursor) as c:
        c.execute(f"""SELECT m.id, m.articol_id, a.denumire, m.data, m.tip, m.cantitate, m.valoare, m.document, m.inregistrare_id, m.nir_id,
                             m.factura_id, m.anuleaza_id FROM {_p(schema)}miscari_stoc m LEFT JOIN {_p(schema)}articole a ON a.id = m.articol_id
                      WHERE m.id = ANY(%s) ORDER BY m.id""", (ids,))
        rows = [dict(r) for r in c.fetchall()]
        c.execute("SELECT id FROM public.tenants WHERE schema_name = %s", (str(schema).strip('"'),))
        t = c.fetchone()
        c.execute("SELECT NULLIF(current_setting('iconta.utilizator', true), '')")
        autor = list(c.fetchone().values())[0]
        for r in rows:
            semn = -1 if r["tip"] == "iesire" else 1
            det = {"schema": str(schema).strip('"'), "articol_id": r["articol_id"], "articol": r["denumire"], "miscare_id": r["id"],
                   "data": str(r["data"]), "tip": r["tip"], "document": r["document"], "nota_id": r["inregistrare_id"], "nir_id": r["nir_id"],
                   "factura_id": r["factura_id"], "anuleaza_id": r["anuleaza_id"], "cantitate": str(r["cantitate"]),
                   "valoare_cu_semn": str(semn * Decimal(str(r["valoare"] or 0))), "motiv": motiv}
            c.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s, %s, %s, %s, %s, %s::jsonb)",
                      (int(autor) if autor and str(autor).isdigit() else None, t["id"] if t else None, "stoc_miscare_stearsa", "miscari_stoc",
                       r["id"], json.dumps(det, ensure_ascii=False)))
    return rows


def urma_stergerilor(cur, schema, articol_id=None):
    """Urma ștergerilor de mișcări ale firmei (opțional: ale unui articol), cele mai noi întâi — citirea contabilului autorizat."""
    q = ("SELECT l.id, l.user_id, u.email AS autor, l.created_at, l.detalii FROM public.audit_log l LEFT JOIN public.users u ON u.id = l.user_id "
         "WHERE l.actiune = 'stoc_miscare_stearsa' AND l.detalii->>'schema' = %s")
    par = [str(schema).strip('"')]
    if articol_id is not None:
        q += " AND (l.detalii->>'articol_id')::int = %s"
        par.append(int(articol_id))
    cur.execute(q + " ORDER BY l.id DESC", par)
    out = []
    for r in cur.fetchall():
        r = dict(r) if isinstance(r, dict) else dict(zip(("id", "user_id", "autor", "created_at", "detalii"), r))
        out.append({"id": r["id"], "autor": r["autor"], "moment": str(r["created_at"]), **(r["detalii"] or {})})
    return out
