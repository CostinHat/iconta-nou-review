# -*- coding: utf-8 -*-
"""core/jurnal_actiuni.py — jurnalul acțiunilor (17.5-L2, contractul J1: AC456 codul permanent al operatorului, AC457 ce se înregistrează).

UN SINGUR MECANISM DE SCRIERE. Ca autorul notelor (`core/autor_cerere`), evenimentul se ia din CERERE: middleware-ul pune contextul
(`porneste`), iar `db.get_conn` cheamă `la_commit(conn)` chiar înaintea COMMIT-ului. Dacă tranzacția cererii a scris ceva
(`pg_current_xact_id_if_assigned()` nenul) și ruta nu e în clasa I (stare personală de interfață), se adaugă un singur rând în
`public.jurnal_actiuni`, ÎN ACEEAȘI TRANZACȚIE cu modificarea: o anulare a tranzacției sau o scriere eșuată a jurnalului le pierde pe amândouă.
Un refuz (4xx) sau o cerere care n-a scris nimic nu produce eveniment; o cerere repetată care nu mai schimbă nimic (idempotentă) nici ea.

În afara HTTP: `inregistreaza(cur, …)` cu `autor="sistem"` (lucrările programate) sau `autor="asistent_ai"` cu mandantul (asistentul AI).
Clasa A · acces: intrarea și ieșirea din cont (`uc_auth`), exporturile (`EXPORTURI_A`) și refuzul unei acțiuni protejate pentru un
utilizator autentificat (`refuz`) — un rând fiecare. Intrările eșuate, linkurile invalide și cererile anonime nu produc rânduri (rămân în
jurnalul tehnic `public.audit_log` și în protecția S8).

Descrierea nu poartă nume de persoane, e-mailuri, CNP-uri, parole sau conținutul documentelor: tipul acțiunii și referința documentului.
Numele operatorului NU stă în eveniment: vederile îl caută în `public.operator_nume` la momentul evenimentului; după ștergerea contului
rămâne numai codul.
"""
import contextvars
import re

#: rolurile, cum le scrie evenimentul (rolul de atunci)
ROLURI = {"admin_firma": "administrator cabinet", "angajat": "asistent", "client": "client portal", "superadmin": "administrator platformă"}

#: [J1 pct.2, clasa I] gesturi de stare personală de interfață și salvare automată: zero evenimente (T/ = /tenants/{tenant_id}/)
CLASA_I = frozenset({
    ("POST", "/notificari/citit"), ("POST", "/notificari/{nid}/citit"), ("POST", "/raportari/{rid}/citit"),
    ("POST", "/cont/bun-venit-vazut"), ("POST", "/eu/educatie/patru-ochi/vazut"), ("POST", "/eu/inceput/firme-vazute"),
    ("POST", "/eu/inceput/lucrez-singur"), ("POST", "/eu/anunturi/{aid}/confirma"),
    ("GET", "/tenants/{tenant_id}/ciorne-formular/{formular}"), ("PUT", "/tenants/{tenant_id}/ciorne-formular/{formular}"),
    ("DELETE", "/tenants/{tenant_id}/ciorne-formular/{formular}"),
    ("GET", "/portal/{tenant_id}/ciorne-formular/factura"), ("PUT", "/portal/{tenant_id}/ciorne-formular/factura"), ("DELETE", "/portal/{tenant_id}/ciorne-formular/factura"),   # [17.5-Z24, AC1002.1]
    ("GET", "/tenants/{tenant_id}/rapoarte-salvate"), ("POST", "/tenants/{tenant_id}/rapoarte-salvate"),
    ("DELETE", "/tenants/{tenant_id}/rapoarte-salvate/{vid}"),
    # clasa C: reînnoirea sesiunii nu e o acțiune
    ("POST", "/auth/reinnoieste"),
})

#: [J1 pct.2, A(c)] exporturile care se înregistrează la reușită, deși nu scriu date
EXPORTURI_A = {
    ("GET", "/gdpr/export-cabinet"): "a descărcat exportul cabinetului",
    ("POST", "/tenants/{tenant_id}/plata-salarii-fisier"): "a descărcat fișierul de plată a salariilor",
    ("POST", "/tenants/{tenant_id}/facturi/export-saga"): "a descărcat exportul în masă SAGA",
    ("POST", "/tenants/{tenant_id}/facturi/export-winmentor"): "a descărcat exportul în masă WinMentor",
    ("GET", "/tenants/{tenant_id}/jurnal-actiuni/pdf"): "a descărcat PDF-ul jurnalului acțiunilor",
    ("GET", "/jurnal-actiuni/pdf"): "a descărcat PDF-ul jurnalului acțiunilor",
    ("GET", "/tenants/{tenant_id}/audit/dosar"): "a descărcat dosarul de audit",   # [AC378]
}

#: verbele acțiunii, după ultimul segment al rutei (`…/{id}/valideaza`) sau după metodă
_VERBE = {
    "valideaza": "a validat", "valideaza-tot": "a validat", "respinge": "a respins", "storneaza": "a stornat", "sterge": "a șters",
    "aproba": "a aprobat", "trimite": "a trimis", "depune": "a depus", "anuleaza": "a anulat", "emite": "a emis",
    "contabilizeaza": "a contabilizat", "importa": "a importat", "import": "a importat", "suspenda": "a suspendat",
    "reactiveaza": "a reactivat", "revoca": "a revocat", "invita": "a invitat", "permisiuni": "a schimbat permisiunile",
    "blocheaza": "a blocat", "deblocheaza": "a deblocat", "inchide": "a închis", "redeschide": "a redeschis", "genereaza": "a generat",
    "transforma": "a transformat", "plateste": "a plătit", "incaseaza": "a încasat", "reconciliaza": "a reconciliat",
    "tratat": "a tratat", "mesaj": "a scris un mesaj", "iesire": "a ieșit din cont",
}
_METODA = {"POST": "a înregistrat", "PUT": "a modificat", "PATCH": "a modificat", "DELETE": "a șters", "GET": "a cerut"}

_cerere = contextvars.ContextVar("iconta_jurnal_actiuni", default=None)


def porneste(scope, ctx):
    """Contextul cererii (middleware-ul `_autor_si_note_in_coada`): -> tokenul pentru `opreste`. `ctx` = contextul autentificat."""
    return _cerere.set({"scope": scope, "uid": ctx.get("uid"), "rol": ctx.get("rol"), "cabinet": ctx.get("firm"), "scris": False})


def opreste(token):
    _cerere.reset(token)


def document(tip, ref):
    """Documentul CREAT de cererea curentă (id-ul se află abia la INSERT): evenimentul cererii îl poartă ca referință. No-op în afara unei
    cereri; primul document numit rămâne (o acțiune care creează mai multe documente le are pe toate în detaliul ei)."""
    c = _cerere.get()
    if c is not None and ref is not None and not c.get("doc"):
        c["doc"] = (str(tip), str(ref))


def actiune(cabinet_id, descriere):
    """[17.5-Z25, AC1049] Acțiunea administratorului platformei asupra unui cabinet: evenimentul cererii poartă cabinetul și descrierea date aici,
    când ruta nu le spune (`/admin/facturare/{fid}/…`). No-op în afara unei cereri (jobul zilnic)."""
    c = _cerere.get()
    if c is not None:
        c["cabinet"], c["descriere"] = cabinet_id, descriere


def sablon(scope):
    """(metoda, șablonul rutei) din scope-ul cererii (FastAPI pune ruta potrivită în `scope["route"]`)."""
    r = scope.get("route") if scope else None
    return (scope or {}).get("method", ""), getattr(r, "path", None) or (scope or {}).get("path", "")


def document_din_ruta(cale, params):
    """PURĂ. (tip, referință) — ultimul parametru `{…_id}` / `{id}` al rutei, numit după segmentul dinaintea lui (`/facturi/{factura_id}`
    -> ("facturi", "12")); fără parametru de document -> (None, None). `tenant_id` și parametrii de cabinet nu sunt documente."""
    seg = [s for s in (cale or "").split("/") if s]
    tip = ref = None
    for i, s in enumerate(seg):
        m = re.fullmatch(r"\{(\w+)\}", s)
        if not m or m.group(1) in ("tenant_id", "firm_id", "cabinet_id"):
            continue
        val = (params or {}).get(m.group(1))
        if val is None or i == 0:
            continue
        tip, ref = seg[i - 1], str(val)
    return tip, ref


#: descrierile rutelor pe care regula generală nu le spune bine
DESCRIERI = {
    ("POST", "/auth/iesire"): "a ieșit din cont",
    ("POST", "/auth/login"): "a intrat în cont",
    ("POST", "/securitate/factor"): "a schimbat factorul al doilea de autentificare",
    # [AC378] cardul «Audit»: documentul (exercițiul fișei, cererea) stă în referința evenimentului; numele auditorului și obiectul cererii
    # nu intră în descriere — dosarul de audit le citește din fișă la export (core/audit_statutar.dosar)
    ("PUT", "/tenants/{tenant_id}/audit/fise/{exercitiu}"): "a salvat fișa auditorului",
    ("POST", "/tenants/{tenant_id}/audit/cereri"): "a adăugat cererea auditorului",
    ("POST", "/tenants/{tenant_id}/audit/cereri/{cerere_id}/stare"): "a schimbat starea cererii auditorului",
}


#: [AC457] numele documentului în descriere, când segmentul rutei nu e cuvântul contabilului (tipul de document rămâne segmentul rutei)
_OBIECTE = {"jurnal": "nota"}


def descriere_din_ruta(metoda, cale, params):
    """PURĂ. Descrierea pentru contabil, din felul acțiunii și referința documentului (fără date personale): „a validat nota nr. 12”.
    [17.5-Z21, AC457.1] textul fiecărei rute stă în `jurnal_actiuni_texte`; o rută necunoscută se compune din segmentele ei."""
    from core import jurnal_actiuni_texte as _tx
    if (metoda, cale) in DESCRIERI:
        return DESCRIERI[(metoda, cale)]
    text = _tx.DESCRIERI_RUTE.get((metoda, cale))
    if text:
        _tip, ref = document_din_ruta(cale, params)
        return "%s nr. %s" % (text, ref) if ref and (metoda, cale) not in _tx.FARA_NUMAR else text
    return _compusa(metoda, cale, params)


def _compusa(metoda, cale, params):
    """PURĂ. Descrierea compusă din segmentele rutei (forma scrisă în jurnal până la 17.5-Z21; `lista` o recunoaște pe rândurile vechi)."""
    seg = [s for s in (cale or "").split("/") if s and not s.startswith("{")]
    ultim = seg[-1] if seg else ""
    verb = _VERBE.get(ultim) or _METODA.get(metoda, "a înregistrat")
    tip, ref = document_din_ruta(cale, params)
    obiect = tip or (seg[-2] if ultim in _VERBE and len(seg) > 1 else ultim) or "acțiunea"
    obiect = _OBIECTE.get(obiect, obiect)   # [AC457] documentul pe înțelesul contabilului: nota din Registrul jurnal, nu „jurnal”
    return ("%s %s nr. %s" % (verb, obiect.replace("-", " "), ref)) if ref else ("%s %s" % (verb, obiect.replace("-", " ")))


def _nivel(document_ref, tenant_id, cabinet_id):
    return "document" if document_ref else ("firma" if tenant_id else ("cabinet" if cabinet_id else "platforma"))


def inregistreaza(cur, *, felul, descriere, clasa="D", autor="om", uid=None, rol=None, cabinet_id=None, tenant_id=None,
                  document_tip=None, document_ref=None, mandant_uid=None):
    """Adaugă UN eveniment pe cursorul dat (tranzacția efectului). `autor`: „om” (`uid` = autorul), „sistem” (fără operator), „asistent_ai”
    (`mandant_uid` = operatorul în numele căruia a lucrat). Cabinetul se deduce din firmă când lipsește. -> id-ul evenimentului."""
    if tenant_id is not None and cabinet_id is None:
        cur.execute("SELECT accounting_firm_id FROM public.tenants WHERE id = %s", (tenant_id,))
        r = cur.fetchone()
        cabinet_id = r[0] if r else None
    cine = uid if autor == "om" else (mandant_uid if autor == "asistent_ai" else None)
    cur.execute(
        "INSERT INTO public.jurnal_actiuni (autor, cod_operator, rol, cabinet_id, firma_id, nivel, clasa, felul, document_tip, "
        "document_ref, descriere) VALUES (%s, (SELECT cod FROM public.operatori WHERE cont_id = %s), %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "RETURNING id",
        (autor, cine, ROLURI.get(rol, rol), cabinet_id, tenant_id, _nivel(document_ref, tenant_id, cabinet_id), clasa, felul[:200],
         document_tip, None if document_ref is None else str(document_ref), descriere[:500]))
    return cur.fetchone()[0]


#: [17.5-A4, AC729] pregătirea făcută de echipă care intră în jurnalul echipei și în sinteza zilei, din evenimentele scrise la commit (deci numai
#: operațiile reușite: un refuz face rollback și nu scrie nimic): emiterea facturii și nota contabilă creată din Operațiuni
FELUL_FACTURA_EMISA = "POST /tenants/{tenant_id}/facturi/emite"
FELUL_NOTA_OPERATIUNI = "POST /tenants/{tenant_id}/nota-"


def sql_actiuni_echipa(a="j"):
    """Condiția SQL (fără parametri; `%%` pentru cererile cu parametri) a acțiunilor de pregătire ale echipei pe alias-ul `a` al tabelei."""
    return "(" + a + ".felul = '" + FELUL_FACTURA_EMISA + "' OR " + a + ".felul LIKE '" + FELUL_NOTA_OPERATIUNI + "%%')"


def actiuni_echipa(cur, cabinet_id, de=None, pana=None):
    """[17.5-A4, AC729] Acțiunile de pregătire ale cabinetului în intervalul [de, pana] (date ISO, incluse): emiterea facturilor și notele
    create, fiecare cu actorul, firma, momentul și documentul (numărul facturii emise). -> [dict], cele mai noi întâi."""
    cond, par = ["j.cabinet_id = %s", sql_actiuni_echipa("j")], [cabinet_id]
    if de:
        cond.append("j.moment >= %s::date"); par.append(de)
    if pana:
        cond.append("j.moment < (%s::date + 1)"); par.append(pana)
    cur.execute("SELECT j.id, j.moment, j.felul, j.document_tip, j.document_ref, j.descriere, j.firma_id, t.nume AS firma, t.schema_name, "
                "       u.prenume AS pre, u.nume AS num "
                "  FROM public.jurnal_actiuni j "
                "  LEFT JOIN public.tenants t ON t.id = j.firma_id "
                "  LEFT JOIN public.operatori o ON o.cod = j.cod_operator "
                "  LEFT JOIN public.users u ON u.id = o.cont_id "
                " WHERE " + " AND ".join(cond) + " ORDER BY j.moment DESC", tuple(par))
    cols = [c.name for c in cur.description]
    randuri = [dict(zip(cols, r)) if not isinstance(r, dict) else dict(r) for r in cur.fetchall()]
    for r in randuri:
        r["document"], r["document_fel"] = None, "Factura"
        if r["document_tip"] == "facturi" and r["document_ref"] and r["schema_name"]:
            cur.execute('SELECT serie, numar, tip FROM "%s".facturi WHERE id = %%s' % r["schema_name"], (int(r["document_ref"]),))
            f = cur.fetchone()
            # [17.5-Z21, AC1000] numărul facturii ca în restul aplicației: „RT nr. 114”, nu „RT-114”
            from core.pdf_util import serie_nr as _snr
            r["document"] = (_snr(f["serie"], f["numar"]) if isinstance(f, dict) else _snr(f[0], f[1])) if f else None
            tip = (f.get("tip") if isinstance(f, dict) else f[2]) if f else None
            r["document_fel"] = {"proforma": "Proforma", "aviz": "Avizul"}.get(tip, "Factura")   # [AC1020] aceeași rută emite și proforma, și avizul
    return randuri


def _tenant_din(params):
    try:
        return int((params or {}).get("tenant_id")) if (params or {}).get("tenant_id") is not None else None
    except (TypeError, ValueError):
        return None


def la_commit(conn):
    """Chemată de `db.get_conn` înaintea COMMIT-ului: un eveniment pentru tranzacția care a scris, o dată pe cerere."""
    c = _cerere.get()
    if c is None or c["scris"] or not c.get("uid"):
        return
    metoda, cale = sablon(c["scope"])
    if metoda not in ("POST", "PUT", "PATCH", "DELETE") or (metoda, cale) in CLASA_I or (metoda, cale) in EXPORTURI_A:
        return
    with conn.cursor() as cur:
        cur.execute("SELECT pg_current_xact_id_if_assigned() IS NOT NULL")
        if not cur.fetchone()[0]:
            return
        params = c["scope"].get("path_params") or {}
        tip, ref = document_din_ruta(cale, params)
        descriere = descriere_din_ruta(metoda, cale, params)
        if ref is None and c.get("doc"):   # documentul creat de cerere (POST pe colecție)
            tip, ref = c["doc"]
            if (metoda, cale) not in DESCRIERI:   # [AC378] descrierea scrisă a rutei își numește singură documentul
                descriere = "%s nr. %s" % (descriere, ref)
        cabinet = c.get("cabinet")
        if params.get("firm_id") is not None and c.get("rol") == "superadmin":   # acțiunea platformei asupra unui cabinet
            try:
                cabinet = int(params["firm_id"])
            except (TypeError, ValueError):
                pass
        descriere = c.get("descriere") or descriere
        inregistreaza(cur, felul="%s %s" % (metoda, cale), descriere=descriere,
                      clasa="A" if cale.startswith(("/auth/", "/asistenti", "/admin/cabinete", "/admin/facturare", "/securitate/", "/anaf/oauth")) else "D",
                      uid=c["uid"], rol=c.get("rol"), cabinet_id=cabinet, tenant_id=_tenant_din(params), document_tip=tip, document_ref=ref)
    c["scris"] = True


def eveniment_separat(ctx, scope, felul, descriere, clasa="A"):
    """Un eveniment de acces (export reușit, refuz) într-o tranzacție proprie, după răspuns: nu are efect de date cu care să se lege."""
    from core import db
    params = (scope or {}).get("path_params") or {}
    with db.get_conn() as conn, conn.cursor() as cur:
        inregistreaza(cur, felul=felul, descriere=descriere, clasa=clasa, uid=ctx.get("uid"), rol=ctx.get("rol"),
                      cabinet_id=ctx.get("firm"), tenant_id=_tenant_din(params))


def dupa_raspuns(ctx, scope, status):
    """Middleware, după răspuns: exportul reușit (A(c)) sau refuzul unei acțiuni protejate (403) pentru un utilizator autentificat (A(d))."""
    metoda, cale = sablon(scope)
    if not ctx or not ctx.get("uid"):
        return
    if status == 403:
        eveniment_separat(ctx, scope, "REFUZ %s %s" % (metoda, cale),
                          "acțiune refuzată (fără drept): %s" % descriere_din_ruta(metoda, cale, (scope or {}).get("path_params")))
    elif status < 400 and (metoda, cale) in EXPORTURI_A:
        eveniment_separat(ctx, scope, "%s %s" % (metoda, cale), EXPORTURI_A[(metoda, cale)])


# ============================================================
#  CONSULTAREA: document, firmă, cabinet (cu drepturile cititorului)
# ============================================================
PE_PAGINA = 50

_SELECT = """SELECT j.id, j.moment, j.autor, j.cod_operator, j.rol, j.cabinet_id, j.firma_id AS tenant_id, t.nume AS firma, j.nivel, j.clasa, j.felul,
       j.document_tip, j.document_ref, j.descriere, n.nume AS nume_operator, c.nume AS cabinet
  FROM public.jurnal_actiuni j
  LEFT JOIN public.accounting_firms c ON c.id = j.cabinet_id
  LEFT JOIN public.tenants t ON t.id = j.firma_id
  LEFT JOIN public.operator_nume n ON n.cod = j.cod_operator AND j.moment >= n.valabil_de_la
                                  AND (n.valabil_pana_la IS NULL OR j.moment < n.valabil_pana_la)"""


def cod_afisat(cod):
    """PURĂ. OP-000001: seria numerică, cel puțin șase cifre (crește fără să schimbe codurile atribuite)."""
    return None if cod is None else "OP-%06d" % int(cod)


def filtre_sql(f):
    """PURĂ. (condiții, valori) pentru filtrele unei vederi: perioada (de_la / pana_la, zile întregi), operatorul (cod), felul (text din
    descriere / fel), documentul (tip + referință). Firma și cabinetul le pune apelantul, din drepturi — nu din cerere."""
    cond, val = [], []
    if f.get("de_la"):
        cond.append("j.moment >= %s::date"); val.append(f["de_la"])
    if f.get("pana_la"):
        cond.append("j.moment < %s::date + 1"); val.append(f["pana_la"])
    if f.get("operator"):
        m = re.fullmatch(r"(?:OP-)?0*(\d{1,12})", str(f["operator"]).strip().upper())
        cond.append("j.cod_operator = %s"); val.append(int(m.group(1)) if m else -1)
    if f.get("fel"):
        cond.append("(j.descriere ILIKE %s OR j.felul ILIKE %s)"); val += ["%%%s%%" % f["fel"]] * 2
    if f.get("document_tip") and f.get("document_ref"):
        cond.append("j.document_tip = %s AND j.document_ref = %s"); val += [f["document_tip"], str(f["document_ref"])]
    return cond, val


def lista(cur, perimetru, f, dupa=None, limita=PE_PAGINA):
    """Evenimentele vederii, cele mai noi întâi, pe pagini (cursor = id-ul ultimului rând citit). `perimetru` = (condiții, valori) ale
    drepturilor (firma, firmele permise, cabinetul). -> {randuri, total, urmatorul}."""
    cond, val = filtre_sql(f)
    pc, pv = perimetru
    cond, val = pc + cond, pv + val
    unde = (" WHERE " + " AND ".join(cond)) if cond else ""
    cur.execute("SELECT j.clasa, count(*) FROM public.jurnal_actiuni j" + unde + " GROUP BY j.clasa", val)
    pe_clasa = dict(cur.fetchall())
    total = sum(pe_clasa.values())
    pag = list(val)
    unde_p = unde
    if dupa:
        unde_p = (unde + " AND " if unde else " WHERE ") + "j.id < %s"
        pag.append(int(dupa))
    cur.execute(_SELECT + unde_p + " ORDER BY j.id DESC LIMIT %s", pag + [int(limita) + 1])
    cols = [d[0] for d in cur.description]
    randuri = [dict(zip(cols, r)) for r in cur.fetchall()]
    urm = randuri[limita - 1]["id"] if len(randuri) > limita else None
    out = []
    _texte_afisate(cur, randuri[:limita])
    for r in randuri[:limita]:
        out.append({"id": r["id"], "moment": r["moment"].isoformat(), "autor": r["autor"], "operator": cod_afisat(r["cod_operator"]),
                    "nume_operator": r["nume_operator"], "rol": r["rol"], "cabinet": r["cabinet"], "firma": r["firma"], "tenant_id": r["tenant_id"],
                    "nivel": r["nivel"], "clasa": r["clasa"], "felul": r["felul"], "document_tip": r["document_tip"],
                    "document_ref": r["document_ref"], "descriere": r["descriere"]})
    return {"randuri": out, "total": total, "pe_clasa": pe_clasa, "urmatorul": urm}


def text_afisat(r, etichete=None):
    """PURĂ. [17.5-Z21, AC457.1] Descrierea unui eveniment, cum o citește contabilul: rândul vechi, compus din segmentele rutei, primește
    textul rutei; referința din text e id-ul intern, deci se înlocuiește cu numărul documentului (`etichete`: {(firma, tip, ref): „RT nr. 114”})
    sau, când documentul nu are unul, se scoate. Un text scris anume (exporturi, refuzuri, alegeri) rămâne cum e."""
    text, ref = r["descriere"] or "", r.get("document_ref")
    metoda, _, cale = str(r.get("felul") or "").partition(" ")
    if (metoda, cale) in DESCRIERI or not cale.startswith("/"):
        return text
    capat = " nr. %s" % ref if ref else ""
    fara = text[:-len(capat)] if capat and text.endswith(capat) else text
    par = {k: "0" for k in re.findall(r"\{(\w+)\}", cale)}
    if fara in {re.sub(r" nr\. 0$", "", _compusa(metoda, cale, p)) for p in (par, {})}:
        from core import jurnal_actiuni_texte as _tx
        fara = _tx.DESCRIERI_RUTE.get((metoda, cale), fara)
    else:
        from core import jurnal_actiuni_texte as _tx
        if fara != _tx.DESCRIERI_RUTE.get((metoda, cale)) or (metoda, cale) in _tx.FARA_NUMAR:
            return text
    et = (etichete or {}).get((r.get("tenant_id"), r.get("document_tip"), str(ref))) if ref else None
    return "%s %s" % (fara, et) if et else fara


def _texte_afisate(cur, randuri):
    """Descrierile paginii (`text_afisat`), cu numerele facturilor și ale notelor citite din firmele lor (o interogare pe firmă și fel)."""
    pe = {}
    for r in randuri:
        if r["document_tip"] in ("facturi", "jurnal", "note") and r["tenant_id"] and str(r["document_ref"] or "").isdigit():
            pe.setdefault((r["tenant_id"], r["document_tip"]), set()).add(int(r["document_ref"]))
    etichete = {}
    if pe:
        from core import eticheta_nota as _et
        from core.pdf_util import serie_nr as _snr
        cur.execute("SELECT id, schema_name FROM public.tenants WHERE id = ANY(%s) AND schema_name IN (SELECT nspname FROM pg_namespace)",
                    (sorted({t for t, _k in pe}),))
        scheme = {x[0]: x[1] for x in cur.fetchall()}
        for (tid, tip), ids in pe.items():
            sch = scheme.get(tid)
            if not sch:
                continue
            if tip == "facturi":
                cur.execute('SELECT id, serie, numar FROM "%s".facturi WHERE id = ANY(%%s)' % sch, (sorted(ids),))
                gasite = [(x[0], _snr(x[1], x[2])) for x in cur.fetchall()]
            else:
                gasite = _et.note(cur, sch, ids)
            etichete.update({(tid, tip, str(i)): e for i, e in gasite if e})
    for r in randuri:
        r["descriere"] = text_afisat(r, etichete)


def evenimente_document(cur, tenant_id, document_tip, prefix_ref):
    """[17.5-K61, AC856] Evenimentele unei firme pe un fel de document, cu referința care începe cu `prefix_ref`, în ordinea în care s-au
    scris (cel mai vechi întâi), cu operatorul (codul și numele valabil atunci) și momentul. -> [dict] (aceleași chei ca `lista`)."""
    pref = str(prefix_ref).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    cur.execute(_SELECT + " WHERE j.firma_id = %s AND j.document_tip = %s AND j.document_ref LIKE %s ORDER BY j.id",
                (tenant_id, document_tip, pref))
    cols = [d[0] for d in cur.description]
    out = []
    for r in cur.fetchall():
        r = dict(r) if isinstance(r, dict) else dict(zip(cols, r))
        out.append({"id": r["id"], "moment": r["moment"].isoformat(), "autor": r["autor"], "operator": cod_afisat(r["cod_operator"]),
                    "nume_operator": r["nume_operator"], "felul": r["felul"], "document_tip": r["document_tip"],
                    "document_ref": r["document_ref"], "descriere": r["descriere"]})
    return out


def toate(cur, perimetru, f, plafon=5000):
    """Selecția întreagă (PDF-ul): aceleași filtre și drepturi, fixate la începutul descărcării (o singură interogare)."""
    out, dupa = [], None
    while True:
        p = lista(cur, perimetru, f, dupa=dupa, limita=500)
        out += p["randuri"]
        dupa = p["urmatorul"]
        if not dupa or len(out) >= plafon:
            return out[:plafon], p["total"]


def autor_afisat(r):
    """PURĂ. Cine apare în vedere: „sistem”, „asistent AI (în numele OP-…)”, altfel codul cu numele valabil atunci (fără nume, numai codul)."""
    if r["autor"] == "sistem":
        return "sistem"
    cine = r["operator"] or "—"
    if r.get("nume_operator"):
        cine = "%s (%s)" % (cine, r["nume_operator"])
    return ("asistent AI, în numele %s" % cine) if r["autor"] == "asistent_ai" else cine
