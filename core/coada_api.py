# [patch_coada_user_id] fundatie user_id
"""
core/coada_api.py — coada de validare a declarațiilor (public.declaratii_coada).
Flux: asistent generează -> 'la_senior' -> senior aprobă/respinge -> depusă.

Separarea responsabilităților (RBAC în main): angajatul adaugă, admin_firma
aprobă/respinge/depune. Asta e controlul fiscal — nimic nu se depune nevalidat.

Tranzițiile de stare + hash-ul sunt PURE (testabile). Restul e DB.
Constrângerea ux_coada_activa din DB blochează o a doua intrare activă pentru
aceeași (tenant, tip, perioadă) — prindem eroarea și întoarcem mesaj clar.
"""
from __future__ import annotations
import hashlib
import json
import datetime as _dt

from core import scadente
from core import chei_unice as _chei   # [lotul 10, C73 / U3] numărul depunerii (MAX + 1) se reia la cursă

REGULI = "2026.1"
MODUL = "coada_api"

# acțiune -> (stare_necesară, stare_rezultată)
TRANZITII = {
    "aproba": ("la_senior", "aprobata"),
    "respinge": ("la_senior", "respinsa"),
    "depune": ("aprobata", "depusa"),
}

#: Stările pe care le poate avea un element din coadă — DERIVATE din tabela de mai sus, ca să
#: nu existe o a doua listă care rămâne în urmă. Filtrul din `GET /coada` se verifică pe ele.
STARI = tuple(sorted({s for t in TRANZITII.values() for s in t}))


# ============================================================
#  TRANZIȚII DE STARE — PURE
# ============================================================
def poate_tranzitiona(stare_curenta, actiune):
    """True dacă acțiunea e permisă din starea curentă. Pură."""
    t = TRANZITII.get(actiune)
    return bool(t) and stare_curenta == t[0]


def stare_dupa(actiune):
    """Starea rezultată după acțiune, sau None. Pură."""
    t = TRANZITII.get(actiune)
    return t[1] if t else None


# ============================================================
#  HASH payload — PUR (integritate)
# ============================================================
def calcul_hash(payload):
    """SHA256 din payload (serializat determinist). Pură."""
    s = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _chei_serializabile(x):
    """Recursiv: cheile care nu sunt `str` devin JSON (listă pentru tuplu, valoare altfel).

    De ce nu `str(cheie)`: `str(("C", 1))` dă `"('C', 1)"` — un text din care componentele nu se mai
    pot scoate fără să parsezi Python. Cu `json.dumps` cheia rămâne **citibilă înapoi**, iar cine
    confruntă două declarații poate întreba „ce tip de operațiune e" fără ghicit."""
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            if not isinstance(k, str):
                k = json.dumps(list(k) if isinstance(k, tuple) else k, default=str)
            out[k] = _chei_serializabile(v)
        return out
    if isinstance(x, (list, tuple)):
        return [_chei_serializabile(v) for v in x]
    return x


def randuri_din_res(res):
    """[F163v2] Serializează `res` (dataclass) -> dict JSON-safe (Decimal->str via default=str)
    pentru payload/jsonb (persistare în public.declaratii_depuse.randuri). PURĂ.

    **d112 NU mai e excepția, din 30.08.2026 (R105).** Textul de aici spunea, din 22.07.2026, că
    `d112.genereaza` întoarce `(xml, avertismente)` cu o LISTĂ pe poziția a doua, deci `randuri`
    rămâne NULL — și că refactorizarea *„e o decizie de arhitectură pe modulul validat DUK (F181),
    NU se face aici"*. **Amânarea era corectă și avea condiție scrisă; condiția s-a îndeplinit:**
    Costin a dat decizia pe 30.08.2026 — *„R105: motorul se schimbă"* — iar `_d112_genereaza`
    întoarce acum `RezultatD112`.

    **Efectul, scris fiindcă nu e evident:** de la commitul acela, D112 își persistă rândurile în
    `public.declaratii_depuse.randuri`, ca celelalte declarații. Depunerile de DINAINTE rămân cu
    `randuri` NULL — nu se completează retroactiv, fiindcă n-ar fi ce s-a depus, ci ce s-ar depune
    azi.

    **[02.09.2026] CHEILE TUPLU — un D394 cu operațiuni nu putea fi trimis în coadă deloc.**
    `Rezultat`-ul D394 ține `op1`, `rezumat1` și `detaliu` cu **chei tuplu**
    (`(tip, tip_partener, cota, cuiP, denP)`), iar `json.dumps` ridică pe orice cheie care nu e
    `str/int/float/bool/None`. Apelul din `main.py` (`POST /coada`) e negardat, deci cererea ieșea
    **500** — și se aprindea exact pe firmele care aveau ce declara, fiindcă pe `op1` gol
    serializarea trecea. *Un defect care tace pe firmele goale și lovește pe cele reale.*

    **Cheia tuplu devine un JSON de listă**, nu un șir lipit cu separator: componentele includ
    denumirea partenerului, iar orice separator ales ar putea apărea în ea. Așa cheia rămâne
    **reversibilă** (`json.loads(cheie)` întoarce componentele) și nu se poate ciocni.

    Ce rămâne adevărat din textul vechi: funcția e PURĂ, iar ce nu e dataclass -> None."""
    import dataclasses
    if not dataclasses.is_dataclass(res):
        return None
    return json.loads(json.dumps(_chei_serializabile(dataclasses.asdict(res)), default=str))


# ============================================================
#  ADĂUGARE în coadă — DB
# ============================================================
def adauga_in_coada(conn, cabinet_id, tenant_id, tip, an, payload,
                    creat_de, luna=None, trim=None, coerenta=None, creat_de_id=None,
                    inceput_la=None):  # [p15]
    """
    Pune o declarație generată în coadă, stare 'la_senior'.
    perioada = data scadenței (zz/ll/aaaa), calculată din tip+an+luna/trim.
    payload (jsonb) conține xml + avertismente + randuri (res serializat, F163v2; None la
    d112) + an/luna/trim pentru depunere ulterioară. Cheia `randuri` se persistă în
    public.declaratii_depuse la marcheaza_depusa (control D-vs-D fără reparsare XML).
    Întoarce {ok, coada_id, perioada} sau {ok:False, cod} dacă există deja o
    intrare activă (constrângerea ux_coada_activa).
    """
    import psycopg2
    import psycopg2.extras as _E
    # [R44] O declaratie legata de o firma care nu exista sta in coada fara ca nimic s-o
    # semnaleze — masurat: 1 din 3 elemente. `declaratii_coada` n-are cheie straina catre
    # `public.tenants` (firmele traiesc si ca scheme, iar tabela e partajata), deci refuzul
    # se scrie aici, unde e singura poarta de intrare in coada.
    with conn.cursor() as _cur:
        _cur.execute("SELECT 1 FROM public.tenants WHERE id = %s", (tenant_id,))
        if _cur.fetchone() is None:
            return {"ok": False, "cod": "FIRMA_INEXISTENTA",
                    "mesaj": ("Firma aleasă nu există (a fost ștearsă sau n-a fost creată), deci declarația nu poate "
                             "intra în coadă.")}
    # [C2/C11, 07.10.2026] `perioada` = scadența, când modulul de scadențe o are SURSATĂ. Un tip fără termen sursat (31 din 52 la
    # 07.10: bilanțul și declarațiile anuale cu formular) intra în coadă cu 500 („scadenta: lipsește luna sau trim”) — deci
    # nicio declarație anuală cu formular nu putea fi depusă prin aplicație. Nu se GHICEȘTE un termen: se pune perioada de
    # raportare („anul 2025”); termenul lipsă e datorie (`core/test_datorie.py`), nu o valoare inventată.
    perioada = (scadente.scadenta(tip, an, luna=luna, trim=trim) if scadente.are_termen(tip, an, luna=luna, trim=trim)
                else "anul %d" % an if (luna is None and trim is None)
                else "%s %d" % ("luna %02d" % luna if luna else "T%d" % trim, an))
    # asigurăm an/luna în payload pentru declaratii_depuse la depunere
    payload = {**(payload or {}), "_an": an, "_luna": luna, "_trim": trim}
    if not payload.get("_surse"):
        # [297] orice declarație intră în coadă cu amprenta documentelor perioadei ei — și pe drumurile care nu trec prin `coada_adauga`
        with conn.cursor() as _cur:
            _schema = schema_firmei(_cur, tenant_id)
            if _schema:
                _cur.execute("SELECT to_regclass(%s) IS NOT NULL AND to_regclass(%s) IS NOT NULL",
                             (_q(_schema) + "firma_profil", _q(_schema) + "factura_linii"))
                _schema = _schema if _cur.fetchone()[0] else None   # firma fără tabele (o schemă goală): nimic de amprentat
            if _schema:
                de_la, pana_la = fereastra_perioadei(_cur, _schema, tip, an, luna, trim)
                payload["_surse"] = {"de_la": de_la, "pana_la": pana_la, **amprente(_cur, _schema, tip, de_la, pana_la),
                                     "note": [], "mesaj": None}
    h = calcul_hash(payload)
    try:
        with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
            cur.execute(
                "INSERT INTO public.declaratii_coada "
                "(cabinet_id, tenant_id, tip, perioada, stare, coerenta, payload, hash, creat_de, creat_de_id, inceput_la) "  # [p15]
                "VALUES (%s,%s,%s,%s,'la_senior',%s,%s,%s,%s,%s,%s) RETURNING id",
                (cabinet_id, tenant_id, tip, perioada, coerenta,
                 _E.Json(payload), h, creat_de, creat_de_id, inceput_la))  # [p15]
            coada_id = cur.fetchone()["id"]
        return {"ok": True, "coada_id": coada_id, "perioada": perioada}
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
        return {"ok": False, "cod": "DEJA_IN_COADA",
                "mesaj": "există deja o declarație activă %s pentru perioada %s" % (tip, perioada)}


# ============================================================
#  NOTELE — coada extinsă (comanda Costin 06.10.2026, pct.1, varianta (a))
# ============================================================
#: cheia elementului unei note: o notă are cel mult UN element activ (indexul `ux_coada_activa` pe tenant, tip, perioadă)
TIP_NOTA = "nota"


def perioada_nota(nota_id):
    return "nota-%d" % int(nota_id)


#: [lotul 07.10 pct.4, comanda Costin 06.10.2026] „Retrimiterea nu e o pregătire nouă.” O PREGĂTIRE = un document pregătit:
#: declarația pe firma, tipul și perioada ei; nota pe documentul ei (`payload.grup`, vezi `grup_nota`) — oricâte rânduri a lăsat în
#: coadă (respinsă, retrimisă, validată). Expresia SQL e una, aici; o folosesc toate numărătorile de „pregătite” (calitatea
#: asistentului, Capacitate, Activitate cabinet, sinteza zilnică). Gard: `core/test_pregatiri.py`.
def sql_cheie_pregatire(alias=""):
    a = (alias + ".") if alias else ""
    return ("(%stenant_id::text || '|' || %sfel || '|' || %stip || '|' || CASE WHEN %sfel = 'nota' "
            "THEN COALESCE(%spayload->>'grup', %sperioada) ELSE %sperioada END)") % ((a,) * 7)


# [lotul 11, deficiența 458 — comanda Costin 11.3 pct.6: „regenerările automate ale aplicației apar ca greșeli ale administratorului”]
# „Generează din nou” / „Înlocuiește” (`uc_coada.coada_adauga` -> `inlocuieste`) scoate declarația veche din coadă cu
# `stare = 'respinsa'`, autorul = cine a generat-o din nou. Autorul n-o deosebește de o respingere; o deosebește urmașul: declarația
# nouă (aceeași firmă, tip, perioadă) e scrisă în ACEEAȘI tranzacție, deci `creat_la` al ei = `respins_la` al celei înlocuite
# (`now()` = ora tranzacției). Înlocuirea atinge numai declarații (`fel IS DISTINCT FROM 'nota'`, ca `inlocuieste`); respingerea
# omului e o cerere separată, fără urmaș în aceeași tranzacție. O folosesc TOATE numărătorile de respingeri (calitatea asistentului,
# Erori — echipa, centralizatorul, jurnalul, Capacitate, sinteza zilnică, tiparele). Gărzi: `core/test_lot11_a458_erori_echipa.py`
# (orice numărătoare de respingeri pe declarații o folosește), `core/test_lot11_t2_inlocuiri.py`.
def sql_inlocuita(a):
    """Expresia SQL (bool) „rândul `a` din `public.declaratii_coada` a fost înlocuit de declarația generată din nou, nu respins”.

    [lotul 13, deficiența 458.1 — „Administratorul are încă «Depășită, lipsește F1A5» numărată ca respingere, deși e regenerare automată;
    regenerările automate nu intră în calitatea echipei.”] Al doilea fel de înlocuire: autorul își RETRAGE singur declarația (cine o
    respinge e cine a pregătit-o, `respins_de_id = creat_de_id`) și o generează din nou el însuși, mai târziu (urmașul: aceeași firmă, tip,
    perioadă, creat de el după retragere). Nu e o greșeală prinsă de altcineva — e o refacere, ca „Generează din nou” (măsurat pe copia
    firmelor de test: rândul 11407, respins de 71507 pe propria D300 la 11:56:58, urmașul 11411 creat de 71507 la 11:58:51)."""
    return ("({a}.respins_la IS NOT NULL AND {a}.fel IS DISTINCT FROM 'nota' AND EXISTS (SELECT 1 FROM public.declaratii_coada u_ "
            "WHERE u_.tenant_id = {a}.tenant_id AND u_.tip = {a}.tip AND u_.perioada = {a}.perioada AND u_.id <> {a}.id "
            "AND u_.fel IS NOT DISTINCT FROM {a}.fel AND (u_.creat_la = {a}.respins_la "
            "OR ({a}.respins_de_id IS NOT NULL AND {a}.respins_de_id = {a}.creat_de_id AND u_.creat_de_id = {a}.respins_de_id "
            "AND u_.creat_la >= {a}.respins_la))))").format(a=a)


def grup_nota(nota_id, grup_doc=None):
    """[lotul 07.10 pct.9, comanda Costin 06.10.2026] Cheia DOCUMENTULUI pe care cabinetul îl validează: „O factură produce două
    note de validat separat (contare + ieșire stoc). Cabinetul validează sau respinge documentul o dată.” Cheia vine din
    `_GRUP_DOC` (SQL, o singură definiție): notele aceleiași facturi (contarea și ieșirile din stoc) -> `factura-<id>`; [lotul
    07.10 B, C8] cele 4 note ale unui NIR -> `nir-<id>`. Orice altă notă e propriul ei document (`nota-<id>`). Fiecare notă își
    păstrează rândul în coadă (triggerul de sincronizare cu jurnalul rămâne pe notă); cheia leagă rândurile în listă, la
    validare, la respingere și la numărare."""
    return str(grup_doc) if grup_doc else perioada_nota(nota_id)


def eticheta_element(fel, tip, perioada, payload):
    """PURĂ. Cum se numește un element din coadă oriunde apare (listă, notificare, Activitate cabinet) — o singură formă.
    Declarația: „D300 · <perioada declarată>” (ll/aaaa, Tn/aaaa sau aaaa; scadența numai când payload-ul n-are an).
    Nota: „Notă · <descriere> · <document>”."""
    if fel == "nota":
        p = payload or {}
        descr = [str(d or "").strip() or "fără descriere" for d in (p.get("descrieri") or [p.get("descriere")])]
        doc = (p.get("document_ref") or "").strip()
        if len(descr) > 1:
            # [retest 07.10 R2, comanda Costin] un document cu mai multe note se numește SCURT: „NIR nr 1 din 07.10.2026 · DANTE
            # INTERNATIONAL SA · 4 note” — documentul, partenerul, câte note. Descrierile (aceeași, repetată pe fiecare notă) nu
            # mai intră în titlu; notele se văd la „Vezi notele”.
            from core.common import cate as _cate   # [Retest 2 pct.14] acordul numeralului
            return " · ".join(x for x in [doc or "Document", (p.get("partener") or "").strip(), _cate(len(descr), "notă", "note")] if x)
        parti = ["Notă", descr[0]]
        # [lotul 07.10 pct.13] documentul nu se repetă când descrierea îl spune deja (fără diacritice, fără majuscule)
        if doc and _fara_diacritice(doc) not in _fara_diacritice(descr[0]) and _fara_diacritice(descr[0]) not in _fara_diacritice(doc):
            parti.append(doc)
        return " · ".join(parti)
    p = payload or {}
    if p.get("_an"):
        if p.get("_luna"):
            perioada = "%02d/%d" % (int(p["_luna"]), int(p["_an"]))
        elif p.get("_trim"):
            perioada = "T%d/%d" % (int(p["_trim"]), int(p["_an"]))
        else:
            perioada = str(int(p["_an"]))
    return "%s · %s" % ((tip or "").upper(), perioada or "")


def _fara_diacritice(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", str(t or "")) if not unicodedata.combining(c)).lower().strip()


def e_validator(conn, user_id):
    """Are utilizatorul dreptul de validare? Cine îl are nu „pregătește pentru altcineva”: notele lui nu intră în coadă."""
    with conn.cursor() as cur:
        cur.execute("SELECT poate_valida FROM public.users WHERE id = %s", (user_id,))
        r = cur.fetchone()
    return bool(r and r[0])


def _payload_nota(n):
    """Documentul justificativ se DERIVĂ cu aceeași funcție ca în Registrul-jurnal (`jurnal_api.document_justificativ`:
    `document_ref`, altfel factura legată) — coada nu poate spune „fără document” despre o notă pe care jurnalul o arată cu
    document."""
    from core import jurnal_api as _j
    d = n["data"]
    doc = _j.document_justificativ(n["document_ref"], n.get("f_tip"), n.get("f_serie"), n.get("f_nr"), n.get("f_data"),
                                   n.get("sursa"), n.get("numar"))   # [deficiența 214] același document ca jurnalul
    p = {"inregistrare_id": n["id"], "data": d.isoformat(), "descriere": n["descriere"], "sursa": n["sursa"],
         "document_ref": doc, "total": str(n["total"]), "_an": d.year, "_luna": d.month,
         "rulaj": str(n.get("rulaj", n["total"])), "rulaj_storno": str(n.get("rulaj_storno") or 0),   # [Retest 2 pct.7]
         "partener": n.get("partener"), "stinge": n.get("stinge"),   # [08.10, U5]
         "grup": grup_nota(n["id"], n.get("grup_doc"))}
    # [retest 07.10 seara, S3] documentul notei, documentul pe care îl reface (NIR-ul refăcut: cel respins) și amprenta notei —
    # din ele cardul din coadă spune „retrimisă după respingere”, motivul anterior și dacă nota s-a schimbat
    p["doc"] = cheie_document(p)
    p["doc_anterior"] = ("nir-%d" % int(n["nir_refacut_din"])) if n.get("nir_refacut_din") else p["doc"]
    p["amprenta"] = n.get("amprenta")
    return p


def cheie_document(p):
    """[S3] Documentul unei note din coadă, din payload (o singură definiție; și migrarea o folosește): factura / NIR-ul
    (`grup`); o notă automată (`sursa`, ex. statul de plată) — documentul ei justificativ; altfel nota însăși."""
    g = str(p.get("grup") or "")
    if g.startswith(("factura-", "nir-")):
        return g
    if (p.get("sursa") or "manual") != "manual" and p.get("document_ref"):
        return "doc:%s:%s" % (p["sursa"], p["document_ref"])
    return perioada_nota(p.get("inregistrare_id")) if p.get("inregistrare_id") else g


def ciornele_documentului(cur, schema, grup):
    """[S3] Notele CIORNĂ ale unui document (cheia `_GRUP_DOC`, ex. `factura-12`), pe schema firmei."""
    cur.execute('SET LOCAL search_path TO "%s", public' % str(schema).strip('"'))
    cur.execute("SELECT i.id FROM " + _q(schema) + "inregistrari i WHERE (" + _GRUP_DOC + ") = %s AND i.status = 'ciorna' ORDER BY i.id", (grup,))
    return [(x[0] if not isinstance(x, dict) else x["id"]) for x in cur.fetchall()]


def notele_documentului(cur, schema, nota_id):
    """[lotul 12, clasa deficienței 80: „validarea contării NU a validat ieșirea din stoc”] Nota și celelalte ciorne ale documentului
    ei (cheia `_GRUP_DOC`: contarea facturii + ieșirile din stoc făcute de pe ea; notele unui NIR), nota cerută întâi. O notă care nu e
    a unui document cu mai multe note e singură în listă."""
    cur.execute('SET LOCAL search_path TO "%s", public' % str(schema).strip('"'))
    cur.execute("SELECT (" + _GRUP_DOC + ") FROM " + _q(schema) + "inregistrari i WHERE i.id = %s", (int(nota_id),))
    r = cur.fetchone()
    grup = (list(r.values())[0] if isinstance(r, dict) else r[0]) if r else None
    frati = ciornele_documentului(cur, schema, grup) if grup else []
    return [int(nota_id)] + [i for i in frati if i != int(nota_id)]


#: [lotul 12, deficiența 619, comanda Costin 12.2 pct.10, verbatim] „Validarea unui document se face împreună cu notele lui (contare, ieșire
#: din stoc, stornare, retur). Azi: stornarea/returul (−27,50) s-a validat înaintea documentului stornat, aflat în ciornă, deci 607 e
#: negativ în evidența validată”. Stornarea corectează cu minus operațiunea inițială (OMFP 1802/2014 pct.69: „corectarea cu semnul minus a
#: operațiunii inițiale (stornare în roșu)”), deci intră în evidența validată numai după ea. *INTERPRETARE CU TEMEI:* pct.69 nu spune
#: ordinea validării; o stornare validată peste o operațiune inițială încă ciornă face evidența validată să arate corecția fără ce corectează
#: (pe F1: returul 607 = 371 −27,50 validat, ieșirea F1A nr. 8 de +27,50 ciornă). Alternativa respinsă: stornarea aduce cu ea, validate
#: tacit, notele documentului stornat — validatorul ar valida un document pe care nu l-a deschis. De reconfirmat dacă apare o normă care
#: transează ordinea.
COD_STORNAT_IN_CIORNA = "DOCUMENT_STORNAT_IN_CIORNA"
MESAJ_STORNAT_IN_CIORNA = ("%s stornează %s, care are încă în ciornă %s. Stornarea intră în evidența validată numai după documentul "
                           "stornat: validează întâi %s, apoi stornarea.")
TEMEI_STORNAT_IN_CIORNA = "OMFP 1802/2014 pct.69"


def documentul_stornat_in_ciorna(cur, schema, nota_ids):
    """[619] Notele `nota_ids` (un document) stornează un document care are încă note în ciornă? -> {"stornare": eticheta documentului
    de stornare, "stornat": eticheta documentului stornat, "ciorne": [id]} sau None. Două legături, aceleași în toată aplicația:
      · factura / borderoul de stornare (`facturi.storno_din_id`) -> ciornele documentului stornat (cheia `_GRUP_DOC`, `factura-<id>`);
      · returul / stornarea unei mișcări de stoc (`miscari_stoc.anuleaza_id`) -> nota mișcării stornate, încă ciornă — în afară de
        stornarea la respingere (`stocuri_anulare.STORNARE_LA_RESPINGERE`, pe aceeași notă: aceea nu e o notă de corecție)."""
    from core import eticheta_nota as _et
    from core import stocuri_anulare as _sa
    ids = [int(i) for i in nota_ids or []]
    if not ids:
        return None
    # factura / borderoul de stornare al notelor: al contării lor (`factura_id`) sau al mișcării lor de stoc (returul) — ca `_GRUP_DOC`
    cur.execute(("SELECT DISTINCT f.id, f.storno_din_id FROM {s}facturi f WHERE f.storno_din_id IS NOT NULL AND f.id IN ("
                 "SELECT i.factura_id FROM {s}inregistrari i WHERE i.id = ANY(%s) AND i.sursa IN ('facturi', 'stocuri') UNION "
                 "SELECT m.factura_id FROM {s}miscari_stoc m JOIN {s}inregistrari i ON i.id = m.inregistrare_id "
                 "WHERE m.inregistrare_id = ANY(%s) AND i.sursa IN ('facturi', 'stocuri')) ORDER BY 1").format(s=_q(schema)), (ids, ids))
    for fid, orig in [tuple(x.values()) if isinstance(x, dict) else tuple(x) for x in cur.fetchall()]:
        ciorne = [i for i in ciornele_documentului(cur, schema, "factura-%d" % int(orig)) if i not in ids]
        if ciorne:
            return {"stornare": _et.factura(cur, schema, fid), "stornat": _et.factura(cur, schema, orig), "ciorne": ciorne}
    cur.execute(("SELECT DISTINCT o.inregistrare_id FROM {s}miscari_stoc r JOIN {s}miscari_stoc o ON o.id = r.anuleaza_id "
                 "JOIN {s}inregistrari io ON io.id = o.inregistrare_id WHERE r.inregistrare_id = ANY(%s) AND io.status = 'ciorna' "
                 "AND NOT (" + _sa.STORNARE_LA_RESPINGERE + ") AND NOT (o.inregistrare_id = ANY(%s)) ORDER BY 1").format(s=_q(schema)),
                (ids, ids))
    ciorne = [(list(x.values())[0] if isinstance(x, dict) else x[0]) for x in cur.fetchall()]
    if ciorne:
        return {"stornare": _et.nota(cur, schema, ids[0]), "stornat": _et.nota(cur, schema, ciorne[0]), "ciorne": ciorne}
    return None


def refuz_stornare_inaintea_documentului(cur, schema, nota_ids):
    """[619] Refuzul validării (afirmația `jurnal_api._refuz` + cod) sau None — sursa unică a regulii, pentru toate drumurile validării
    unui document (`valideaza_documentul`: Registrul jurnal, coada „De validat”, validarea în masă)."""
    from core import eticheta_nota as _et
    from core import jurnal_api as _jurnal
    d = documentul_stornat_in_ciorna(cur, schema, nota_ids)
    if not d:
        return None
    cur.execute("SELECT id, descriere FROM " + _q(schema) + "inregistrari WHERE id = ANY(%s)", (d["ciorne"],))
    descr = {(x["id"] if isinstance(x, dict) else x[0]): (x["descriere"] if isinstance(x, dict) else x[1]) for x in cur.fetchall()}
    note = ", ".join("%s (%s)" % (e, descr.get(i) or "fără descriere") for i, e in _et.note(cur, schema, d["ciorne"]))
    mesaj = MESAJ_STORNAT_IN_CIORNA % (d["stornare"][:1].upper() + d["stornare"][1:], d["stornat"],
                                       ("nota " if len(d["ciorne"]) == 1 else "notele ") + note, d["stornat"])
    return {**_jurnal._refuz(mesaj, TEMEI_STORNAT_IN_CIORNA), "cod": COD_STORNAT_IN_CIORNA, "ciorne_stornate": d["ciorne"]}


def valideaza_documentul(conn, schema, nota_id):
    """[lotul 12, clasa 80] Validarea unei note din Registrul jurnal validează DOCUMENTUL: aceeași regulă ca în coadă (`aproba`:
    „documentul se validează o dată, cu toate notele lui”). Pe drumul unic al validării (`jurnal_api.valideaza`), în tranzacția
    apelantului: la primul refuz se întoarce refuzul (cu nota numită, dacă e alta decât cea cerută) — ori toate notele documentului intră
    în evidență, ori niciuna. Întoarce rezultatul notei cerute, cu `validate` = notele validate.
    [lotul 12, 619] Drumul tuturor validărilor unui document: Registrul jurnal (`uc_tenants.jurnal_valideaza`), coada „De validat”
    (`aproba`, cu notele documentului regrupate ACUM, nu cele înghețate la intrarea în coadă) și validarea în masă (`uc_coada`, prin
    `aproba`). (a) Documentul de stornare (factura de stornare, returul în stoc) nu se validează înaintea documentului stornat aflat încă
    în ciornă (`refuz_stornare_inaintea_documentului`); (b) „ori toate, ori niciuna” e al funcției, nu al apelantului: un punct de
    salvare în jurul validărilor — coada se întoarce cu refuzul fără excepție, deci tranzacția ei se comitea cu notele validate până
    la refuz."""
    from core import eticheta_nota as _et
    from core import jurnal_api as _jurnal
    with conn.cursor() as cur:
        ids = notele_documentului(cur, schema, nota_id)
        refuz = refuz_stornare_inaintea_documentului(cur, schema, ids)
        if refuz:
            return refuz
        cur.execute("SAVEPOINT valideaza_documentul")
    rez = None
    try:
        for nid in ids:
            r = _jurnal.valideaza(conn, schema, nid)
            if nid != int(nota_id) and r and r.get("eroare"):
                with conn.cursor() as cur:
                    et = _et.nota(cur, schema, nid)
                r = {**r, "eroare": "Nota %s a aceluiași document nu se poate valida, iar notele unui document se validează împreună: %s"
                     % (et, r["eroare"])}
            if not r or r.get("eroare"):
                with conn.cursor() as cur:
                    cur.execute("ROLLBACK TO SAVEPOINT valideaza_documentul")
                return r
            rez = rez or r
        # [lotul 13, NOU-ops-1] reevaluarea validată urcă valoarea pe registru pe ORICE drum de validare (coada „De validat”, validarea în
        # masă), nu numai din Registrul jurnal: înainte, nota de reevaluare aprobată din coadă rămânea validată cu registrul neurcat.
        # Idempotent prin date (`aplicata_la IS NULL` + FOR UPDATE în `_aplica_reevaluarea`): apelul din `jurnal_valideaza` devine nul.
        from core import uc_tenants as _uct
        for nid in ids:
            _uct._aplica_reevaluarea(conn, schema, nid)
    except Exception:
        with conn.cursor() as cur:
            cur.execute("ROLLBACK TO SAVEPOINT valideaza_documentul")
        raise
    with conn.cursor() as cur:
        cur.execute("RELEASE SAVEPOINT valideaza_documentul")
    return {**rez, "validate": ids}


def ordinea_validarii(conn, coada_ids):
    """[lotul 12, 619] Elementele cozii alese pentru validarea în masă, în ordinea în care se pot valida: documentele de stornare (factura /
    borderoul de stornare, `facturi.storno_din_id`, cu returul lor) după celelalte — stornarea intră în evidență numai după documentul
    stornat (`valideaza_documentul`), deci aleasă înaintea lui ar fi refuzată. În rest, ordinea alegerii. Numai citire."""
    from core import db
    ids = [int(i) for i in coada_ids or []]
    stornari = set()
    with conn.cursor() as cur:
        cur.execute("SELECT c.id, c.payload->>'grup', t.schema_name FROM public.declaratii_coada c JOIN public.tenants t ON t.id = c.tenant_id "
                    "WHERE c.id = ANY(%s) AND c.fel = 'nota' AND c.payload->>'grup' LIKE 'factura-%%'", (ids,))
        for cid, grup, sch in [tuple(x.values()) if isinstance(x, dict) else tuple(x) for x in cur.fetchall()]:
            fid = grup.split("-", 1)[1]
            if not (sch and db.schema_valida(sch) and fid.isdigit()):
                continue
            cur.execute('SELECT storno_din_id IS NOT NULL FROM "%s".facturi WHERE id = %%s' % sch, (int(fid),))
            r = cur.fetchone()
            if r and (list(r.values())[0] if isinstance(r, dict) else r[0]):
                stornari.add(cid)
    return [i for i in ids if i not in stornari] + [i for i in ids if i in stornari]


def amprente_note(cur, nota_ids, schema=None):
    """[S3] Amprentele notelor (lista sortată). `schema` gol = schema din calea conexiunii."""
    ids = [int(i) for i in nota_ids or []]
    if not ids:
        return []
    a = _AMPRENTA if not schema else _AMPRENTA.replace("inregistrari_linii", '"%s".inregistrari_linii' % str(schema).strip('"'))
    cur.execute("SELECT " + a + " FROM %sinregistrari i WHERE i.id = ANY(%%s)" % (('"%s".' % str(schema).strip('"')) if schema else ""),
                (ids,))
    return sorted((x[0] if not isinstance(x, dict) else list(x.values())[0]) for x in cur.fetchall())


def motiv_respingere(cur, schema, nota_id):
    """[S3] Motivul ultimei respingeri a notei (elementul ei din coadă), pe firma schemei (gol = schema conexiunii)."""
    cur.execute("SELECT c.motiv_respingere FROM public.declaratii_coada c JOIN public.tenants t ON t.id = c.tenant_id "
                "WHERE t.schema_name = COALESCE(NULLIF(%s, ''), current_schema()) AND c.fel = 'nota' AND c.perioada = %s "
                "AND c.stare = 'respinsa' ORDER BY c.id DESC LIMIT 1", (str(schema or "").strip('"'), perioada_nota(nota_id)))
    r = cur.fetchone()
    return (r[0] if not isinstance(r, dict) else r["motiv_respingere"]) if r else None


COD_NESCHIMBATA = "NESCHIMBATA"
MESAJ_NESCHIMBATA = ("Nimic nu s-a schimbat de la respingere: nota scrisă acum e aceeași cu cea respinsă (motivul respingerii: „%s”). "
                     "Retrimiți totuși aceeași notă la validare?")


def avertisment_neschimbata(vechi, noi, motiv, confirmat):
    """[S3, comanda Costin] „dacă recontabilizarea produce aceeași notă ca cea respinsă, asistentul vede un avertisment («nimic nu
    s-a schimbat de la respingere», cu motivul alături) și confirmă explicit; nu se blochează.” Întoarce avertismentul (cererea
    de confirmare) sau None. `vechi` / `noi` = amprentele documentului respins și ale celui scris acum."""
    if confirmat or not vechi or sorted(vechi) != sorted(noi):
        return None
    return {"ok": False, "cod": COD_NESCHIMBATA, "cere_confirmare": True, "motiv": motiv,
            "mesaj": MESAJ_NESCHIMBATA % (motiv or "fără motiv")}


def retrimisa(cur, tenant_id, membri):
    """[S3] Pentru cardul din coadă: documentul acestor elemente reface unul RESPINS? -> {motiv, la, schimbata (True / False /
    None = necunoscut: nota respinsă n-avea amprentă)}; altfel None. `motiv_respingere` = același nume ca la `stari_note`. `membri` = [(coada_id, payload)]."""
    p0 = (membri[0][1] or {}) if membri else {}
    doc = p0.get("doc_anterior")
    if not doc:
        return None
    cur.execute("SELECT id, motiv_respingere, payload->>'amprenta', respins_la FROM public.declaratii_coada WHERE tenant_id = %s "
                "AND fel = 'nota' AND stare = 'respinsa' AND payload->>'doc' = %s AND id < %s ORDER BY respins_la DESC, id DESC",
                (tenant_id, doc, min(m[0] for m in membri)))
    rows = [tuple(x.values()) if isinstance(x, dict) else tuple(x) for x in cur.fetchall()]
    if not rows:
        return None
    ultima = [x for x in rows if (x[3], x[1]) == (rows[0][3], rows[0][1])]   # același act de respingere (tot documentul)
    vechi = [x[2] for x in ultima]
    noi = [(m[1] or {}).get("amprenta") for m in membri]
    schimbata = None if (None in vechi or None in noi) else (sorted(vechi) != sorted(noi))
    return {"motiv_respingere": ultima[0][1], "la": ultima[0][3].isoformat() if ultima[0][3] else None, "schimbata": schimbata}


def _insereaza_nota(cur, cabinet_id, tenant_id, n, uid):
    import psycopg2.extras as _E
    payload = _payload_nota(n)
    cur.execute(
        "INSERT INTO public.declaratii_coada (cabinet_id, tenant_id, tip, fel, perioada, stare, payload, hash, creat_de, "
        "creat_de_id) VALUES (%s,%s,%s,'nota',%s,'la_senior',%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",
        (cabinet_id, tenant_id, TIP_NOTA, perioada_nota(n["id"]), _E.Json(payload), calcul_hash(payload), str(uid), uid))
    r = cur.fetchone()
    if not r:
        return None
    return r["id"] if isinstance(r, dict) else r[0]


#: [lotul 07.10 B, C8] Documentul notei, o singură definiție (lista, retrimiterea și migrarea `migrare_grup_coada` o folosesc):
#:   · factura: contarea ei (`sursa='facturi'`, `inregistrari.factura_id`) și ieșirile din stoc făcute de pe ea (`miscari_stoc`);
#:     o PLATĂ legată de factură (bancă, casă) e alt document (extrasul, registrul de casă) — nu intră în grupul facturii;
#:   · NIR: notele lui (`nir.inregistrari_ids`) — 371=401, 4426=401, 371=378, 371=4428 sunt un singur document.
_GRUP_DOC = ("CASE WHEN i.sursa IN ('facturi', 'stocuri') AND COALESCE(i.factura_id, (SELECT ms.factura_id FROM miscari_stoc ms "
             "WHERE ms.inregistrare_id = i.id AND ms.factura_id IS NOT NULL ORDER BY ms.id LIMIT 1)) IS NOT NULL "
             "THEN 'factura-' || COALESCE(i.factura_id, (SELECT ms.factura_id FROM miscari_stoc ms WHERE ms.inregistrare_id = i.id "
             "AND ms.factura_id IS NOT NULL ORDER BY ms.id LIMIT 1)) "
             "ELSE (SELECT 'nir-' || n.id FROM nir n WHERE n.inregistrari_ids @> to_jsonb(i.id) ORDER BY n.id LIMIT 1) END")

#: [retest 07.10 R2] Partenerul documentului, pentru titlul elementului din coadă: al facturii (legată de notă sau de ieșirea din
#: stoc a notei), altfel furnizorul NIR-ului. O singură definiție (lista, notificarea, migrarea titlurilor existente).
_PARTENER = ("COALESCE(f.tert_nume, (SELECT f2.tert_nume FROM miscari_stoc ms JOIN facturi f2 ON f2.id = ms.factura_id "
             "WHERE ms.inregistrare_id = i.id ORDER BY ms.id LIMIT 1), (SELECT n.furnizor FROM nir n "
             "WHERE n.inregistrari_ids @> to_jsonb(i.id) ORDER BY n.id LIMIT 1))")

#: [retest 07.10 seara, S3] AMPRENTA notei: data + liniile (debit / credit / sumă), în ordine — „aceeași notă” înseamnă aceeași
#: amprentă. Se păstrează în payload-ul elementului, ca o notă respinsă și apoi ștearsă la înlocuire să poată fi comparată.
_AMPRENTA = ("md5(i.data::text || ':' || COALESCE((SELECT string_agg(l.cont_debit || '/' || l.cont_credit || '/' || l.suma::text, ';' "
             "ORDER BY l.cont_debit, l.cont_credit, l.suma) FROM inregistrari_linii l WHERE l.inregistrare_id = i.id), ''))")

_SELECT_NOTE = ("SELECT i.id, i.data, i.descriere, i.sursa, i.numar, i.document_ref, f.tip AS f_tip, f.serie AS f_serie, "
                "f.numar AS f_nr, f.data_emitere AS f_data, "
                + _GRUP_DOC + " AS grup_doc, " + _PARTENER + " AS partener, " + _AMPRENTA + " AS amprenta, "
                "(SELECT n.refacut_din_id FROM nir n WHERE n.inregistrari_ids @> to_jsonb(i.id) ORDER BY n.id LIMIT 1) AS nir_refacut_din, "
                "(SELECT COALESCE(SUM(l.suma), 0) FROM inregistrari_linii l WHERE l.inregistrare_id = i.id) AS total, "
                # [Retest 2, pct.7] rulajul notei pe cele două părți: stornarea (liniile cu minus) și înregistrarea (cu plus)
                "(SELECT COALESCE(SUM(-l.suma), 0) FROM inregistrari_linii l WHERE l.inregistrare_id = i.id AND l.suma < 0) AS rulaj_storno, "
                "(SELECT COALESCE(SUM(l.suma), 0) FROM inregistrari_linii l WHERE l.inregistrare_id = i.id AND l.suma > 0) AS rulaj "
                "FROM inregistrari i LEFT JOIN facturi f ON f.id = i.factura_id ")


def partida_simpla(cur):
    """[368] Firma (schema din calea cursorului) ține evidența în partidă simplă (PFA / II / IF) — `migrare_api.regim_contabil`, sursa
    unică a regimului."""
    from core import repo_firma_profil
    from core.migrare_api import regim_contabil
    pf = repo_firma_profil.profil_fiscal(cur)
    if not pf:
        return False
    return regim_contabil(pf["tip_firma"] if isinstance(pf, dict) else pf[0]) == "simpla"


def ciorne_din_cerere(cur, uid, de_la):
    """[368] Notele CIORNĂ scrise de `uid` de la `de_la` (începutul cererii) — notele cererii, oricine ar fi autorul (cu sau fără drept de
    validare; `uid=None` = notele fără autor, ale unui job de fundal). Cursorul e pe schema firmei."""
    cur.execute("SELECT id FROM inregistrari WHERE status = 'ciorna' AND creat_de_id IS NOT DISTINCT FROM %s AND creat_la >= %s "
                "ORDER BY data, id",
                (uid, de_la))
    return [r["id"] if isinstance(r, dict) else r[0] for r in cur.fetchall()]


def ciorne_dintre(cur, ids):
    """[368] Dintre notele date, cele încă CIORNĂ (în ordinea Registrului jurnal) — notele vechi de reîncercat la validarea internă."""
    if not ids:
        return []
    cur.execute("SELECT id FROM inregistrari WHERE status = 'ciorna' AND id = ANY(%s) ORDER BY data, id", (list(ids),))
    return [r["id"] if isinstance(r, dict) else r[0] for r in cur.fetchall()]


def conturi_note(cur, ids, schema=None):
    """[17.5-G, 824] Conturile notelor `ids` ale unei firme: {id notă: perechile distincte «debit = credit», în ordinea liniilor}.
    Coloana „Conturi” din De validat se scrie din ele, fără deschiderea rândului. `schema` = firma pe care se citesc liniile când
    conexiunea nu e pe schema ei (GET /coada rulează fără schema firmei): tabelul se numește calificat."""
    out = {}
    if not ids:
        return out
    from psycopg2 import sql as _sql
    tabel = _sql.SQL("{}.inregistrari_linii").format(_sql.Identifier(schema)) if schema else _sql.SQL("inregistrari_linii")
    cur.execute(_sql.SQL("SELECT inregistrare_id, cont_debit, cont_credit FROM {} WHERE inregistrare_id = ANY(%s) ORDER BY inregistrare_id, id")
                .format(tabel), (list(ids),))
    for r in cur.fetchall():
        rand = r["inregistrare_id"], "%s = %s" % (r["cont_debit"], r["cont_credit"])
        perechi = out.setdefault(rand[0], [])
        if rand[1] not in perechi:
            perechi.append(rand[1])
    return out


def ciorne_proprii(conn, tenant_id, uid):
    """[Retest 2 pct.12, comanda Costin 09.10.2026] „Ciornele proprii ale contabilului trebuie să fie vizibile undeva fără
    căutare.” Notele CIORNĂ scrise de `uid` pe firmă, cu starea lor în coadă (`la_senior` = trimisă la validare, `respinsa` +
    motivul, None = netrimisă: un validator nu-și trimite notele în coadă, le validează el). `conn` pe schema firmei.
    [lotul 11, deficiența 457] „ciornele făcute de contabil nu ajung în nicio coadă (182 nerezolvată)”: lista era numai de citit — ciorna
    netrimisă a celui care validează nu intra nicăieri unde să se lucreze; rândul are acum „Validează” / „Trimite la validare” / „Deschide
    nota” (validat.js `ciorneleMele`). Starea din coadă vine dintr-o singură citire (`stari_note`, aceeași sursă ca Registrul jurnal, Casa
    și Banca), nu dintr-o interogare pe notă."""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(_SELECT_NOTE + "WHERE i.status = 'ciorna' AND i.creat_de_id = %s ORDER BY i.data, i.id", (uid,))
        note = [dict(n) for n in cur.fetchall()]
        conturi = conturi_note(cur, [n["id"] for n in note])
    st = stari_note(conn, tenant_id, [n["id"] for n in note])
    for n in note:
        c = st.get(n["id"]) or {}
        n["in_coada"], n["motiv_respingere"] = c.get("stare_coada"), c.get("motiv_respingere")
    return [{"id": n["id"], "data": n["data"].isoformat(), "descriere": n["descriere"], "document_ref": n["document_ref"],
             "rulaj": float(n["rulaj"] or 0), "rulaj_storno": float(n["rulaj_storno"] or 0),
             "in_coada": n["in_coada"], "motiv_respingere": n["motiv_respingere"], "conturi": conturi.get(n["id"], [])} for n in note]


def pune_notele_in_coada(conn, cabinet_id, tenant_id, uid):
    """Notele CIORNĂ scrise de `uid` pe firmă care n-au încă niciun element în coadă intră acum, una câte una, `la_senior`.
    `conn` e pe schema firmei (`db.get_conn(schema)`, care are și `public` în cale). O notă respinsă NU se repune singură:
    revine numai prin `retrimite_nota` — altfel o respingere s-ar anula la următoarea apăsare a asistentului.
    Întoarce lista elementelor adăugate: [{coada_id, eticheta}]."""
    import psycopg2.extras as _E
    out = []
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(_SELECT_NOTE + "WHERE i.status = 'ciorna' AND i.creat_de_id = %s AND NOT EXISTS ("
                    "SELECT 1 FROM public.declaratii_coada c WHERE c.tenant_id = %s AND c.fel = 'nota' "
                    "AND c.perioada = 'nota-' || i.id) ORDER BY i.id", (uid, tenant_id))
        note = [dict(n) for n in cur.fetchall()]
        from core import jurnal_api as _j   # [08.10, U5] factura stinsă de chitanța notei, pe cardul din coadă
        _st = _j.facturi_stinse(cur, None, [n["id"] for n in note])
        for n in note:
            n["stinge"] = _st.get(n["id"])
        grupuri = {}
        for n in note:
            cid = _insereaza_nota(cur, cabinet_id, tenant_id, n, uid)
            if cid:
                pl = _payload_nota(n)
                grupuri.setdefault(pl["grup"], []).append((cid, pl))
        # [lotul 07.10 pct.9] un document = un element de anunțat (contarea + ieșirea din stoc a aceleiași facturi = unul)
        for membri in grupuri.values():
            out.append({"coada_id": membri[0][0], "eticheta": eticheta_element("nota", TIP_NOTA, None, _payload_grup(membri))})
    return out


def _payload_grup(membri):
    """Payload-ul unui document cu una sau mai multe note: [(coada_id, payload)] -> payload-ul primului + descrieri + total."""
    from decimal import Decimal as _D
    p = dict(membri[0][1])
    if len(membri) > 1:
        p["descrieri"] = [m[1].get("descriere") for m in membri]
        p["total"] = str(sum(_D(str(m[1].get("total") or 0)) for m in membri))
        # [deficiența 408] rulajul documentului = al tuturor notelor lui (cardul NIR 3 arăta „rulaj 1.000,00” — al primei note —, deși
        # notele însumau 1.310); payload-urile vechi, fără `rulaj`, cad pe total, ca în `_payload_nota`
        p["rulaj"] = str(sum(_D(str(m[1].get("rulaj", m[1].get("total")) or 0)) for m in membri))
        p["rulaj_storno"] = str(sum(_D(str(m[1].get("rulaj_storno") or 0)) for m in membri))
        p["note"] = [m[1] for m in membri]
    return p


def membri_grup(cur, coada_id, stare="la_senior"):
    """[lotul 07.10 pct.9] Rândurile documentului din care face parte elementul `coada_id` (inclusiv el), în `stare`, în
    ordinea id-ului: [(id, payload)]. Un element fără grup (declarație, notă singură) e singurul membru al documentului lui.
    `stare=None` = starea elementului însuși (conținutul unui document, oricare i-ar fi starea)."""
    cur.execute("SELECT tenant_id, fel, payload->>'grup' AS grup, stare FROM public.declaratii_coada WHERE id = %s", (coada_id,))
    r = cur.fetchone()
    if not r:
        return []
    tenant_id, fel, grup, st = (r["tenant_id"], r["fel"], r["grup"], r["stare"]) if isinstance(r, dict) else r
    stare = st if stare is None else stare
    if fel != "nota" or not grup:
        cur.execute("SELECT id, payload FROM public.declaratii_coada WHERE id = %s", (coada_id,))
    else:
        cur.execute("SELECT id, payload FROM public.declaratii_coada WHERE tenant_id = %s AND fel = 'nota' "
                    "AND payload->>'grup' = %s AND stare = %s ORDER BY id", (tenant_id, grup, stare))
    return [((x["id"], x["payload"]) if isinstance(x, dict) else (x[0], x[1])) for x in cur.fetchall()]


def retrimite_nota(conn, cabinet_id, tenant_id, nota_id, uid, confirma=False):
    """O notă RESPINSĂ, corectată, se trimite din nou la validare — act explicit al celui care a pregătit-o.
    [S3] Nota neschimbată față de cea respinsă (aceeași amprentă) cere confirmare explicită (`confirma`); nu se blochează."""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(_SELECT_NOTE + "WHERE i.id = %s", (nota_id,))
        n = cur.fetchone()
        if not n:
            return {"ok": False, "cod": "INEXISTENT", "mesaj": "Nota nu mai există: a fost ștearsă între timp."}
        cur.execute("SELECT status FROM inregistrari WHERE id = %s", (nota_id,))
        if cur.fetchone()["status"] != "ciorna":
            return {"ok": False, "cod": "STARE_GRESITA", "mesaj": "numai o notă ciornă se trimite la validare"}
        cur.execute("SELECT stare, payload->>'amprenta' AS amprenta, motiv_respingere FROM public.declaratii_coada "
                    "WHERE tenant_id = %s AND fel = 'nota' AND perioada = %s ORDER BY id DESC LIMIT 1", (tenant_id, perioada_nota(nota_id)))
        ultim = cur.fetchone()
        if ultim and ultim["stare"] != "respinsa":
            return {"ok": False, "cod": "DEJA_IN_COADA", "mesaj": "nota e deja la validare sau validată"}
        from core import stocuri_anulare as _sa   # [retest 07.10 R1] documentul cu stocul stornat se reface, nu se retrimite
        _st = _sa.document_stornat(cur, None, nota_id)
        if _st:
            return {"ok": False, "cod": _sa.COD_DOCUMENT_STORNAT, "mesaj": _sa.MESAJ_NOTA_STORNATA % _st}
        if ultim:
            _av = avertisment_neschimbata([ultim["amprenta"]] if ultim["amprenta"] else [], [n["amprenta"]],
                                          ultim["motiv_respingere"], confirma)
            if _av:
                return _av
        # [lotul 07.10 pct.9] documentul se retrimite ÎNTREG: celelalte ciorne ale aceleiași facturi, respinse odată cu ea
        grup = grup_nota(n["id"], n.get("grup_doc"))
        frati = [n]
        if grup != perioada_nota(n["id"]):
            cur.execute(_SELECT_NOTE + "WHERE i.status = 'ciorna' AND i.id <> %s ORDER BY i.id", (nota_id,))
            for x in cur.fetchall():
                if grup_nota(x["id"], x.get("grup_doc")) != grup:
                    continue
                cur.execute("SELECT stare FROM public.declaratii_coada WHERE tenant_id = %s AND fel = 'nota' AND perioada = %s "
                            "ORDER BY id DESC LIMIT 1", (tenant_id, perioada_nota(x["id"])))
                u = cur.fetchone()
                if not u or u["stare"] == "respinsa":
                    frati.append(x)
        # [deficiența 246] „Un asistent nu […] trimite la validare notele altui utilizator” — aceeași regulă ca în bază (`ciorna_altui`)
        cur.execute("SELECT id, ciorna_altui(creat_de_id, %s) AS autor, eticheta_nota(id) AS eticheta FROM inregistrari WHERE id = ANY(%s) "
                    "AND ciorna_altui(creat_de_id, %s) IS NOT NULL ORDER BY id LIMIT 1", (uid, [x["id"] for x in frati], uid))
        _alt = cur.fetchone()
        if _alt:
            from core import drepturi as _dr
            return {"ok": False, "cod": _dr.COD_CIORNA_ALTUI, "mesaj": _dr.MESAJ_CIORNA_ALTUI % (_alt["eticheta"], _alt["autor"], _alt["autor"])}
        membri = []
        for x in frati:
            cid = _insereaza_nota(cur, cabinet_id, tenant_id, x, uid)
            if cid:
                membri.append((cid, _payload_nota(x)))
    return {"ok": bool(membri), "coada_id": membri[0][0] if membri else None,
            "eticheta": eticheta_element("nota", TIP_NOTA, None, _payload_grup(membri) if membri else _payload_nota(n))}


#: [lotul 07.10 pct.6, comanda Costin 06.10.2026] „Cât timp nota e la validare, asistentul o poate edita sau șterge; cabinetul ar
#: valida altceva decât a văzut.” Nota la validare NU se modifică și NU se șterge, pe niciun drum (jurnal: editare, ștergere;
#: casa: ștergerea operațiunii cu nota ei; dezlegarea de factură). Calea de corectare: cabinetul o respinge cu motiv.
MESAJ_NOTA_LA_VALIDARE = ("Nota %s e la validare în cabinet: cât timp așteaptă, nu se modifică și nu se șterge — cabinetul "
                          "validează exact ce a văzut. Dacă trebuie corectată, cabinetul o respinge cu motiv, iar după "
                          "corectare o trimiți din nou.")
COD_NOTA_LA_VALIDARE = "NOTA_LA_VALIDARE"


def mesaj_nota_la_validare(cur, schema, nota_id):
    """[deficiența 258] `MESAJ_NOTA_LA_VALIDARE` cu nota numită cum o vede contabilul („nr. crt. 5 din 12.03.2026”), nu prin id."""
    from core import eticheta_nota as _et
    return MESAJ_NOTA_LA_VALIDARE % _et.nota(cur, schema, nota_id)


def nota_la_validare(cur, schema, nota_id):
    """Ultimul element din coadă al notei e `la_senior`? Pe schema firmei (orice cursor; `public` e calificat)."""
    cur.execute("SELECT c.stare FROM public.declaratii_coada c JOIN public.tenants t ON t.id = c.tenant_id "
                "WHERE t.schema_name = %s AND c.fel = 'nota' AND c.perioada = %s ORDER BY c.id DESC LIMIT 1",
                (str(schema).strip('"'), perioada_nota(nota_id)))
    r = cur.fetchone()
    st = (r["stare"] if isinstance(r, dict) else r[0]) if r else None
    return st == "la_senior"


def stari_note(conn, tenant_id, nota_ids):
    """{nota_id: {stare_coada, motiv_respingere, la}} — ultimul element din coadă al fiecărei note (jurnalul și statul de plată îl arată)."""
    ids = [int(i) for i in nota_ids or []]
    if not ids:
        return {}
    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT ON (perioada) perioada, stare, motiv_respingere, "
                    "COALESCE(respins_la, aprobat_la, creat_la) FROM public.declaratii_coada "
                    "WHERE tenant_id = %s AND fel = 'nota' AND perioada = ANY(%s) ORDER BY perioada, id DESC",
                    (tenant_id, [perioada_nota(i) for i in ids]))
        return {int(p.split("-", 1)[1]): {"stare_coada": st, "motiv_respingere": m, "la": la.isoformat() if la else None}
                for p, st, m, la in cur.fetchall()}


# ============================================================
#  LISTĂ coadă — DB
# ============================================================
def lista_coada(conn, cabinet_id, stare=None):
    """Declarațiile din coadă pentru un cabinet, opțional filtrate pe stare."""
    import psycopg2.extras as _E
    cond, val = ["cabinet_id = %s"], [cabinet_id]
    if stare is not None:
        cond.append("stare = %s"); val.append(stare)
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(
            "SELECT c.id, c.tenant_id, c.tip, c.perioada, c.stare, c.coerenta, c.creat_de, "
            "c.creat_la, c.aprobat_de, c.respins_de, c.motiv_respingere, "
            # [perioada_declarata_v1] perioada DECLARATA (an/luna/trim din payload), separata de
            # c.perioada = data scadentei (termen). Consumatorii existenti ai lui `perioada` NU se strica.
            "(c.payload->>'_an')::int   AS p_an, "
            "(c.payload->>'_luna')::int AS p_luna, "
            "(c.payload->>'_trim')::int AS p_trim, "
            "COALESCE(u.nume, u.email) AS creat_de_nume, "  # [val_nume_v1] numele pregatitorului, nu UID brut
            # [R41 partea II] verdictul oficial ajunge in lista, ca ecranul sa nu-si mai
            # inventeze o eticheta. XML-ul NU se intoarce - doar amprenta lui, calculata aici.
            "c.verdict, c.verdict_erori, c.verdict_amprenta, c.verdict_la, c.verdict_versiune, "
            "c.trecere_motiv, c.trecut_la, c.fel, "
            "CASE WHEN c.fel = 'nota' THEN c.payload END AS nota, "
            "c.payload->>'xml' AS _xml, c.payload->'confirmare_atentionari' AS _conf, "
            "c.payload->'_surse' AS _surse, (c.payload ? '_cerere') AS _are_cerere, t.schema_name AS _schema, "
            # [lotul 10, 383] D318 își poartă perioada de rambursare în formular (`perioada_neincheiata`)
            "CASE WHEN c.tip = 'd318' THEN c.payload->'_cerere'->'manual' END AS _manual "
            "FROM public.declaratii_coada c "
            "LEFT JOIN public.users u ON u.id = c.creat_de_id "
            "LEFT JOIN public.tenants t ON t.id = c.tenant_id "
            "WHERE " + " AND ".join("c." + x for x in cond) +
            " ORDER BY c.creat_la DESC", val)
        out = []
        for r in cur.fetchall():
            d = dict(r)
            xml = d.pop("_xml", None)
            d["verdict_stare"] = verdict_din_rand(
                d.pop("verdict", None), d.pop("verdict_erori", None),
                d.pop("verdict_amprenta", None), d.pop("verdict_la", None),
                d.pop("verdict_versiune", None), xml, d.pop("_conf", None))
            _surse, _schema, _are_cerere = d.pop("_surse", None), d.pop("_schema", None), d.pop("_are_cerere", None)
            d["_sch"] = _schema   # numai până la `conturi` (mai jos); nu iese în răspuns
            if d["fel"] != "nota":
                # [297 + 298] declarația activă: depășită dacă documentele perioadei s-au schimbat după generare; sursele nevalidate numite
                activa = d["stare"] in STARI_ACTIVE and _schema
                d["depasita"] = depasire(cur, _schema, {"_surse": _surse}, d["tip"]) if activa else None
                # [329, 18.10.2026] documentele nevalidate ale perioadei ACUM, nu cele înghețate la intrare: după validarea notei,
                # avertismentul ei dispare (declarația rămâne „depășită”, cu motivul ei)
                if activa and (_surse or {}).get("de_la"):
                    _note, _f, _nev = nevalidate_acum(cur, _schema, d["tip"], _surse["de_la"], _surse["pana_la"])
                    d["surse_nevalidate"] = (_nev or {}).get("motiv")
                    d["surse_nevalidate_langa_note"] = (_nev or {}).get("motiv_langa_note")   # [lotul 11, 436] fără lista notelor, lângă butoane
                    d["surse_note"] = [{"nota_id": n["nota_id"], "data": n["data"], "eticheta": n["eticheta"]} for n in _note]
                else:
                    d["surse_nevalidate"], d["surse_nevalidate_langa_note"], d["surse_note"] = None, None, []
                # [324, 18.10.2026] „Generează din nou” se oferă numai unde serverul îl poate face (cererea păstrată, `coada_regenereaza`)
                d["se_poate_regenera"] = bool(_are_cerere)
            # [383, lotul 9] perioada neîncheiată: declarația nu se oferă spre depunere ([lotul 10] tipul și perioada D318 din formular)
            _manual = d.pop("_manual", None)
            d["perioada_neincheiata"] = (perioada_neincheiata(d.get("p_an"), d.get("p_luna"), d.get("p_trim"), tip=d["tip"], manual=_manual)
                                         if d["fel"] != "nota" else None)
            # [lotul 10, deficiența 436] declarația care ȘTIE că cifra ei nu cuprinde note nevalidate nu se depune până la validarea lor;
            # motivul stă pe rând, în locul butonului (o declarație intrată în coadă înainte de regulă, sau o notă trecută înapoi în ciornă)
            _bl = blocaj_note_nevalidate(d["tip"], d.get("surse_note")) if d["fel"] != "nota" else None
            # [17.5-W, AC184] D300 / D394: rapoartele Z cu nota în ciornă pe care decontul nu le cuprinde, citite ACUM, numai pe rândurile active
            if d["fel"] != "nota" and activa:
                _bl = blocaj_rapoarte_z(cur, _schema, d["tip"], d.get("p_an"), d.get("p_luna"), d.get("p_trim")) or _bl
            d["blocaj_depunere"] = d["perioada_neincheiata"] or (_bl or {}).get("mesaj")
            # [716, comanda 14.3] termenul legal al declarației și dacă a trecut: „depășită” se spune numai după termen, nu pentru o perioadă
            # neîncheiată (documentele ei se mai schimbă) — ecranul citește `termen_depasit`, nu `depasita` (care e „documente schimbate”)
            d["termen"], d["termen_depasit"] = _termen_cozii(d, activa=d["stare"] in STARI_ACTIVE)
            d["gata_de_depus"] = gata_de_depus(d["verdict_stare"]) and not d.get("depasita") and not d["blocaj_depunere"]
            out.append(d)
        # [17.5-G, 824] conturile fiecărei note, o interogare pe firmă (tabelul calificat: conexiunea nu e pe schema firmei)
        _pe_firma = {}
        for d in out:
            if d["fel"] == "nota" and d["_sch"] and (d.get("nota") or {}).get("inregistrare_id") is not None:
                _pe_firma.setdefault(d["_sch"], []).append(d["nota"]["inregistrare_id"])
        _conturi = {sch: conturi_note(cur, ids, sch) for sch, ids in _pe_firma.items()}
        for d in out:
            _sch = d.pop("_sch")
            if d["fel"] == "nota":
                d["conturi"] = _conturi.get(_sch, {}).get((d.get("nota") or {}).get("inregistrare_id"), [])
        # [lotul 07.10 pct.9-10] notele aceluiași document, în aceeași stare, sunt UN element (o validare, o cifră)
        grupate, vazute = [], {}
        for d in out:
            g = (d.get("nota") or {}).get("grup") if d["fel"] == "nota" else None
            cheie = (d["tenant_id"], g, d["stare"]) if g else None
            if cheie and cheie in vazute:
                vazute[cheie]["membri"].append(d)
                continue
            if cheie:
                d["membri"] = [d]
                vazute[cheie] = d
            grupate.append(d)
        for d in grupate:
            membri = d.pop("membri", None)
            # [09.10.2026, deficiența 199] notele membrilor se citesc ÎNAINTE ca elementul-cap (`d`, el însuși membru) să-și primească
            # payload-ul de grup — altfel, când capul nu e primul membru, amprenta lui era înlocuită cu a primului, iar „retrimisă:
            # schimbată?” compara greșit (ordinea notelor din aceeași tranzacție e arbitrară, deci greșeala apărea la întâmplare)
            # (aceeași clasă: și id-urile membrilor — capul e el însuși membru, iar `d["id"] = …` îi schimba id-ul în listă)
            note_membri = [(m["id"], m["nota"]) for m in sorted(membri, key=lambda m: m["id"])] if membri and len(membri) > 1 else None
            if note_membri:
                _cm = {m["id"]: m.get("conturi") or [] for m in membri}
                d["conturi"] = list(dict.fromkeys(c for i, _n in note_membri for c in _cm[i]))   # reuniunea, în ordinea notelor
                d["nota"] = _payload_grup(note_membri)
                d["id"] = note_membri[0][0]
                d["membri_ids"] = [i for i, _n in note_membri]
            d["eticheta"] = eticheta_element(d["fel"], d["tip"], d["perioada"],
                                             d.get("nota") if d["fel"] == "nota" else
                                             {"_an": d.get("p_an"), "_luna": d.get("p_luna"), "_trim": d.get("p_trim")})
            if d["fel"] == "nota" and d["stare"] == "la_senior":
                # [S3] „cardul unei note retrimise arată «retrimisă după respingere», motivul respingerii anterioare și dacă
                # nota s-a schimbat față de cea respinsă”
                _m = note_membri or [(d["id"], d.get("nota"))]
                d["retrimisa"] = retrimisa(cur, d["tenant_id"], _m)
        return grupate


def _stare_curenta(cur, coada_id):
    cur.execute("SELECT stare FROM public.declaratii_coada WHERE id = %s", (coada_id,))
    r = cur.fetchone()
    return r[0] if r else None


# ============================================================
#  APROBARE / RESPINGERE — DB (verifică tranziția)
# ============================================================
def validatori_activi(conn, cabinet_id, exclude_id=None):
    """[po_efectiv_v1] SURSA UNICA a multimii „cine poate aproba in acest cabinet" -> lista de id-uri.

    Aceeasi intrebare era pusa in TREI locuri, cu trei interogari proprii (coada_api: count pentru
    aplicabilitate; asistenti_api._nr_validatori: count pentru educatie; notificari_api: lista de
    destinatari). Trei copii care puteau diverge tacit: educatia ar fi propus patru-ochi acolo unde
    enforcement-ul nu-l aplica, sau notificarea ar fi mers la cine nu poate aproba. Acum toate trei
    deriva de aici."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM public.users "
            " WHERE accounting_firm_id = %s AND activ = true AND poate_valida = true AND NOT este_ai",   # [17.5-Z6, AC927 C2] AI nu validează
            (cabinet_id,))
        ids = [r[0] for r in cur.fetchall()]
    if exclude_id is not None:
        ids = [i for i in ids if i != exclude_id]
    return ids


def patru_ochi_posibil(conn, cabinet_id):
    """APLICABILITATE (axa automata, calculata live): patru-ochi se poate aplica DOAR daca
    cabinetul are >=2 validatori activi.

    De ce >=2 VALIDATORI, si nu formula veche ">=1 pregatitor + >=1 validator + >=2 oameni"
    (pana la 20.08.2026): enforcement-ul (`aproba` mai jos) blocheaza EXCLUSIV auto-aprobarea
    (pregatitor == aprobator). Cu un SINGUR validator, orice lucrare pregatita chiar de el nu mai
    poate fi aprobata de nimeni -> DEADLOCK, fara iesire din aplicatie.
    Scenariul concret care il producea (cabinet 1968, audit tenant_006): patron singur validator,
    3 declaratii pregatite de el in coada; se angajeaza un asistent DOAR cu `poate_pregati` ->
    formula veche dadea posibil=True (1 pregatitor, 1 validator, 2 oameni) si cele 3 declaratii
    deveneau neaprobabile de oricine.
    Formula noua nu pierde nicio protectie: un al doilea om FARA drept de validare nu putea
    oricum aproba nimic, deci vechea conditie nu gardase niciodata vreo lucrare in plus.
    Vezi DECIZII 20.08.2026 (patru-ochi: politica explicita x aplicabilitate automata).
    """
    return len(validatori_activi(conn, cabinet_id)) >= 2


def patru_ochi_activ(conn, cabinet_id):
    """Patronul a activat patru-ochi pentru acest cabinet?"""
    with conn.cursor() as cur:
        cur.execute("SELECT patru_ochi_activ FROM public.accounting_firms WHERE id = %s",
                    (cabinet_id,))
        r = cur.fetchone()
    return bool(r[0]) if r and r[0] is not None else False


def patru_ochi_stare(conn, cabinet_id):
    """SURSA UNICA a starii patru-ochi - consumata SI de enforcement SI de UI (GET /eu/patru-ochi).

      activ   = POLITICA explicita a patronului (flag persistat, setat din UI)
      posibil = APLICABILITATEA aritmetica, calculata live (>=2 validatori activi)
      efectiv = activ AND posibil = ce se aplica DE FAPT

    Exista pentru ca UI-ul citea flagul brut `activ` si afisa "Validarea in doi ✓" pe un cabinet
    cu un singur validator, in timp ce `aproba` folosea deja `activ AND posibil` -> indicator
    MINCINOS (audit tenant_006 / cabinet Prisma 1968, 20.08.2026). Front si back nu mai pot
    diverge: amandoua citesc de aici.
    """
    activ = patru_ochi_activ(conn, cabinet_id)
    posibil = patru_ochi_posibil(conn, cabinet_id)
    return {"activ": activ, "posibil": posibil, "efectiv": bool(activ and posibil)}


def amprenta_xml(xml):
    """Amprenta continutului validat. [R41] Un verdict e despre UN XML, nu despre un moment."""
    import hashlib
    return hashlib.sha256((xml or "").encode("utf-8")).hexdigest()


def scrie_verdict(conn, coada_id, rez, versiune, xml):
    """Persista verdictul oficial: rezultat, erori, moment, versiunea validatorului, amprenta.

    [R41] Se cheama de acolo de unde DEJA se rula validatorul (`GET /coada/{id}/continut`). Nu se
    adauga o a doua rulare: se pastreaza cea care se facea si se arunca."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE public.declaratii_coada SET verdict=%s, verdict_erori=%s, verdict_la=now(), "
            "verdict_versiune=%s, verdict_amprenta=%s WHERE id=%s",
            ((rez or {}).get("stare"), (rez or {}).get("erori") or None,
             versiune, amprenta_xml(xml), coada_id))
    return {"ok": True}


def verdict_din_rand(verdict, erori, amp, la, versiune, xml, confirmare=None):
    """PURA. Starea verdictului pentru un rand deja citit: `proaspat` | `statut` | `lipsa`.

    `statut` = exista un verdict, dar pe ALT continut decat cel din coada acum. Se trateaza ca
    ABSENT, nu ca favorabil (P6: necunoscutul domina favorabilul). Fara distinctia asta, o
    regenerare tacuta ar pastra un verdict care nu mai e despre nimic.

    [R41 partea II] Extrasa ca functie pura fiindca o cheama DOUA locuri: poarta care refuza
    depunerea (`verdict_stare`) si lista pe care o vede omul (`lista_coada`). A doua
    implementare ar fi putut diverge tacit de prima - adica ecranul ar fi aratat verde exact
    acolo unde serverul refuza."""
    if not verdict or not amp:
        return {"stare": "lipsa", "motiv": "elementul ăsta nu are încă un verdict al validatorului",   # [lotul 13, clasa 571]
                "actiune": "deschide elementul în ecranul de validare — validatorul rulează și verdictul se păstrează"}
    acum = amprenta_xml(xml or "")
    if amp != acum:
        return {"stare": "statut", "verdict": verdict, "motiv":
                "verdictul e pe alt conținut decât cel din coadă (XML-ul s-a regenerat între timp)",
                "actiune": "redeschide elementul ca să fie validat conținutul curent",
                "amprenta_verdict": amp[:16], "amprenta_acum": acum[:16]}
    # [comanda Costin 07.10.2026, C3] „O atenționare DUK nu oprește coada: se afișează și cere confirmarea scrisă a contabilului.
    # O eroare DUK oprește.” DUK pune ORICE ieșire în `erori`; severitatea o dă `duk.severitate` (A: / E:, fail-safe spre
    # eroare). Confirmarea ține numai cât XML-ul e același: e legată de amprenta conținutului confirmat.
    from core import duk as _duk
    sev = _duk.severitate(erori) if verdict == "erori" else None
    conf = bool(confirmare and confirmare.get("amprenta") == acum)
    return {"stare": "proaspat", "verdict": verdict, "erori": erori, "la": la,
            "versiune": versiune, "severitate": sev, "atentionari_confirmate": conf,
            "confirmare": ({k: confirmare.get(k) for k in ("text", "de_id", "la")} if conf else None)}


def gata_de_depus(v):
    """PURA. Singura definitie a lui «gata de depus», folosita si de poarta, si de ecran.

    [R41 partea II] Pana azi ecranul isi alegea singur populatia listei „De depus"; poarta din
    server avea alta regula. Doua definitii ale aceleiasi propozitii = ecranul putea numi „de
    depus" ceva ce serverul refuza. Acum e una."""
    if not v or v.get("stare") != "proaspat":
        return False
    if v.get("verdict") == "valid":
        return True
    # [C3, 07.10.2026] atenționările (fără nicio linie de eroare), confirmate în scris pe ACEST conținut
    return v.get("verdict") == "erori" and v.get("severitate") == "atentionare" and bool(v.get("atentionari_confirmate"))


def verdict_stare(conn, coada_id):
    """Starea verdictului pentru un element din coada. Citeste randul si deleaga calculul."""
    with conn.cursor() as cur:
        cur.execute("SELECT verdict, verdict_erori, verdict_amprenta, verdict_la, verdict_versiune, "
                    "payload->>'xml', payload->'confirmare_atentionari' FROM public.declaratii_coada WHERE id=%s", (coada_id,))
        r = cur.fetchone()
    if r is None:
        return {"stare": "lipsa", "motiv": "element inexistent",
                "actiune": "verifică id-ul elementului din coadă"}
    return verdict_din_rand(*r)


def confirma_atentionari(conn, coada_id, motiv, cine_id):
    """[C3, 07.10.2026] Confirmarea scrisă a atenționărilor DUK, legată de amprenta XML-ului din coadă: textul, cine, când.
    Un XML regenerat (altă amprentă) nu mai e confirmat — se citește din nou."""
    with conn.cursor() as cur:
        cur.execute("SELECT payload->>'xml' FROM public.declaratii_coada WHERE id=%s", (coada_id,))
        r = cur.fetchone()
        # textul confirmării = act al omului (cine, când), nu o afirmație despre datele firmei
        conf = {"text": str(motiv).strip()[:500], "de_id": cine_id, "la": _dt.datetime.now().isoformat(timespec="seconds"),
                "amprenta": amprenta_xml((r or [""])[0] or "")}
        cur.execute("UPDATE public.declaratii_coada SET payload = jsonb_set(payload, '{confirmare_atentionari}', %s::jsonb, true) "
                    "WHERE id=%s", (json.dumps(conf, ensure_ascii=False), coada_id))
    return conf


def _poarta_verdict(conn, coada_id, actiune, motiv, cine_id):
    """Refuza actiunea daca verdictul lipseste, e statut, sau nu e `valid` - afara de cazul in care
    se trece EXPLICIT, cu motiv, si trecerea se CONSEMNEAZA.

    [R41] «gata de depus» nu se poate defini fara verdict pastrat. Un buton care confirma depunerea
    a ceva nevalidat nu e o scurtatura, e o afirmatie falsa despre starea lucrului."""
    st = verdict_stare(conn, coada_id)
    # [R41 partea II] Aceeasi functie pe care o foloseste lista pe care o vede omul.
    # Poarta si ecranul nu pot diverge fiindca nu exista doua conditii, ci una.
    if gata_de_depus(st):
        return None
    if st.get("stare") == "proaspat" and st.get("verdict") == "erori":
        if st.get("severitate") != "atentionare":
            # [C3, 07.10.2026] „O eroare DUK oprește.” Fără portiță: motivul scris nu mai trece peste un verdict cu erori.
            return {"ok": False, "cod": "ERORI_DUK",
                    "mesaj": "nu pot %s: validatorul oficial ANAF a găsit erori — declarația ar fi respinsă la depunere" % actiune,
                    "actiune": "corectează ce semnalează validatorul și generează din nou", "verdict": st}
        if not motiv or not str(motiv).strip():
            return {"ok": False, "cod": "ATENTIONARI_NECONFIRMATE",
                    "mesaj": "nu pot %s: validatorul oficial a semnalat atenționări, pe care nu le-a confirmat nimeni în scris" % actiune,
                    "actiune": "citește atenționările și confirmă-le în scris (de ce declarația e corectă așa)", "verdict": st}
        confirma_atentionari(conn, coada_id, motiv, cine_id)
        return None
    if not motiv or not str(motiv).strip():
        return {"ok": False, "cod": "FARA_VERDICT",
                "mesaj": "nu pot %s: %s" % (
                    actiune, st.get("motiv") or "validatorul a raportat '%s'" % st.get("verdict")),
                "actiune": st.get("actiune") or "deschide elementul ca să fie validat, sau treci peste explicit, cu motiv scris",
                "verdict": st}
    with conn.cursor() as cur:
        cur.execute("UPDATE public.declaratii_coada SET trecere_motiv=%s, trecut_de_id=%s, "
                    "trecut_la=now() WHERE id=%s", (str(motiv).strip()[:500], cine_id, coada_id))
    return None


def aproba(conn, coada_id, aprobat_de, aprobat_de_id=None, motiv_trecere=None, cabinet_id_apelant=None, schema_nota=None):
    """la_senior -> aprobata. Refuză dacă starea nu permite SAU dacă
    aprobatorul e chiar pregătitorul (control „patru ochi").

    [B1, 17.09.2026] APARTENENȚA PE OBIECT: `cabinet_id_apelant` = cabinetul care cere acțiunea
    (`ctx["firm"]`). Dacă elementul aparține ALTUI cabinet, se refuză cu `ALT_CABINET` — mapat la 404
    în stratul HTTP, ca elementul altui cabinet să nu-și dezvăluie nici existența. Până azi doar
    `_are_permisiune` verifica DREPTUL apelantului, nu PROPRIETATEA elementului, iar `GET /continut`
    era singura rută scoped; aproba/respinge/depune lucrau pe orice `coada_id`."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT stare, creat_de, creat_de_id, cabinet_id, fel, payload FROM public.declaratii_coada WHERE id = %s",  # [p54_4ochi]
            (coada_id,))
        r = cur.fetchone()
        if r is None:
            return {"ok": False, "cod": "INEXISTENT",
                    "mesaj": "declarația nu mai e în coadă (id %s): a fost ștearsă, depusă de altcineva, sau id-ul e greșit" % (coada_id,)}
        st, creat_de, creat_de_id, _cabinet_id = r[0], r[1], r[2], r[3]  # [p54_4ochi]
        if cabinet_id_apelant is not None and _cabinet_id != cabinet_id_apelant:
            return {"ok": False, "cod": "ALT_CABINET",  # [B1] apartenenta pe OBIECT
                    "mesaj": "element de coadă negăsit (sau alt cabinet)"}
        if not poate_tranzitiona(st, "aproba"):
            return {"ok": False, "cod": "STARE_GRESITA",
                    "mesaj": "nu se poate aproba din starea '%s'" % st}
        # [patch_coada_user_id] patru-ochi pe ID (fallback pe text)
        _vinovat = (
            (creat_de_id is not None and aprobat_de_id is not None
             and creat_de_id == aprobat_de_id)
            or (creat_de_id is None and creat_de is not None
                and str(creat_de) == str(aprobat_de))
        )
        # [p54_4ochi] patru-ochi se aplica doar daca patronul l-a activat SI e posibil pe competente
        if _vinovat and patru_ochi_stare(conn, _cabinet_id)["efectiv"]:
            return {"ok": False, "cod": "PATRU_OCHI",
                    "mesaj": "nu poți aproba o declarație pe care ai pregătit-o tu însuți "
                             "(control intern: pregătirea și validarea se fac de persoane diferite)"}
        if r[4] == "nota":
            # [validare_note] Aprobarea unei note = VALIDAREA ei în jurnal, în ACEEAȘI tranzacție (conn e pe schema firmei).
            # Poarta de verdict DUK e a declarațiilor (XML); nota n-are XML. Triggerul de sincronizare vede elementul deja
            # trecut mai jos și nu-l mai atinge.
            if not schema_nota:
                return {"ok": False, "cod": "INEXISTENT", "mesaj": "firma notei nu e accesibilă"}
            membri = membri_grup(cur, coada_id)   # [lotul 07.10 pct.9] documentul se validează o dată, cu toate notele lui
            # [lotul 12, 619] „la F1A nr. 8 și F1A nr. 14 validarea contării lasă ieșirea de stoc în ciornă”: grupul din coadă e cel
            # înghețat la intrarea în ea, iar ieșirea scrisă de altcineva / altă dată nu era în el. Notele documentului se regrupează ACUM
            # (`valideaza_documentul`, același drum ca Registrul jurnal), cu regula stornării (619) și cu „ori toate, ori niciuna”.
            cur.execute("SAVEPOINT aproba_documentul")
            validate = set()
            for _mid, _pl in membri:
                nid = int((_pl or {}).get("inregistrare_id") or 0)
                if nid in validate:
                    continue
                rv = valideaza_documentul(conn, schema_nota, nid)
                if not rv or rv.get("eroare"):
                    cur.execute("ROLLBACK TO SAVEPOINT aproba_documentul")
                    return {"ok": False, "cod": "STARE_GRESITA", "motiv_cod": (rv or {}).get("cod"),
                            "mesaj": "nota nu se poate valida: %s" % ((rv or {}).get("eroare") or "nu mai există în jurnal")}
                validate.update(int(i) for i in rv.get("validate") or [nid])
            cur.execute("RELEASE SAVEPOINT aproba_documentul")
            cur.execute(
                "UPDATE public.declaratii_coada SET stare='aprobata', "
                "aprobat_de=%s, aprobat_de_id=%s, aprobat_la=now() WHERE id = ANY(%s)",
                (aprobat_de, aprobat_de_id, [m[0] for m in membri]))
            return {"ok": True, "stare": "aprobata", "membri": [m[0] for m in membri]}
        else:
            # [R41] Poarta pe verdict vine DUPA patru-ochi: ordinea conteaza, ca mesajul primit sa
            # numeasca primul obstacol real, nu pe al doilea.
            refuz = _poarta_verdict(conn, coada_id, "aproba", motiv_trecere, aprobat_de_id)
            if refuz:
                return refuz
            refuz = refuz_depasita(cur, coada_id)   # [297] datele-sursă schimbate după generare: nu se validează cifre vechi
            if refuz:
                return refuz
        cur.execute(
            "UPDATE public.declaratii_coada SET stare='aprobata', "
            "aprobat_de=%s, aprobat_de_id=%s, aprobat_la=now() WHERE id=%s",
            (aprobat_de, aprobat_de_id, coada_id))
    return {"ok": True, "stare": "aprobata"}


def auto_aproba_daca_e_cazul(conn, coada_id, aprobat_de, aprobat_de_id=None, motiv_trecere=None,
                             cabinet_id_apelant=None):
    """`la_senior` -> `aprobata`, **numai** cand patru-ochi nu e efectiv. Altfel nu atinge nimic.

    **DE CE EXISTA (02.09.2026, defect gasit apasand).** Inlantuirea „aproba + depune" traia in
    CLIENT: ecranul chema `POST /aproba`, apoi `POST /depune`. Poarta confirmarii traieste in
    `depune` — deci aproba trecea, si poarta cadea **dupa**. Masurat in `uvicorn.log`:

        POST /coada/8052/aproba  -> 200 OK
        POST /coada/8052/depune  -> 409          (constatare CERTA neconfirmata)
        POST /coada/8052/aproba  -> 409          (a doua apasare: "nu pot aproba din starea 'aprobata'")

    **Ce lasa in urma un refuz al portii, in forma veche:** elementul ramane `aprobata`. Din starea
    aia **nu se mai poate RESPINGE** (`respinge` cere `la_senior`), deci refuzul portii ingusta
    optiunile omului — iar contractul spune, scris, ca supervizorul *nu blocheaza niciodata*. Si un
    client care si-a pastrat starea veche re-cheama `aproba` si moare inainte sa ajunga la `depune`.

    **Acum aprobarea e a serverului, si vine DUPA poarta.** Un refuz nu mai misca nimic: elementul
    ramane `la_senior`, respingerea ramane pe masa, iar a doua apasare se comporta ca prima.

    Intoarce `{"ok": True, "sarit": True}` cand n-avea ce aproba — un „n-am facut nimic" explicit,
    nu un `True` care se citeste ca „am aprobat"."""
    with conn.cursor() as cur:
        cur.execute("SELECT stare, cabinet_id FROM public.declaratii_coada WHERE id = %s", (coada_id,))
        r = cur.fetchone()
    if r is None:
        return {"ok": False, "cod": "INEXISTENT",
                "mesaj": "declarația nu mai e în coadă (id %s): a fost ștearsă, depusă de altcineva, sau id-ul e greșit" % (coada_id,)}
    stare, cabinet_id = r[0], r[1]
    if cabinet_id_apelant is not None and cabinet_id != cabinet_id_apelant:
        return {"ok": False, "cod": "ALT_CABINET",  # [B1] apartenenta pe OBIECT
                "mesaj": "element de coadă negăsit (sau alt cabinet)"}
    if stare != "la_senior":
        return {"ok": True, "sarit": True, "stare": stare}
    if patru_ochi_stare(conn, cabinet_id)["efectiv"]:
        # Validarea in doi NU se ocoleste de aici: cand e efectiva, aprobarea e actul altcuiva.
        return {"ok": False, "cod": "CERE_APROBARE",
                "mesaj": "declarația e încă la validare: cu patru-ochi activ, o aprobă un coleg "
                         "înainte de depunere"}
    return aproba(conn, coada_id, aprobat_de, aprobat_de_id, motiv_trecere,
                  cabinet_id_apelant=cabinet_id_apelant)


def respinge(conn, coada_id, respins_de, motiv, respins_de_id=None, cabinet_id_apelant=None, schema_nota=None):
    """la_senior -> respinsa + motiv. Refuză dacă starea nu permite.
    [B1] Apartenența pe obiect: `cabinet_id_apelant` = cabinetul care cere; alt cabinet -> ALT_CABINET.
    [retest 07.10 R1] O NOTĂ respinsă își stornează documentul în fișa de magazie (`stocuri_anulare.storneaza`, pe `schema_nota`),
    în aceeași tranzacție; dacă marfa a ieșit deja, respingerea se refuză (STOC_IESIT) și nu se scrie nimic."""
    # [motiv_obligatoriu_v1] respingerea fără motiv lasă contabilul fără explicație
    if motiv is None or not str(motiv).strip():
        return {"ok": False, "cod": "MOTIV_LIPSA",
                "mesaj": "respingerea necesită un motiv (contabilul trebuie să știe ce să corecteze)"}
    with conn.cursor() as cur:
        cur.execute("SELECT stare, cabinet_id FROM public.declaratii_coada WHERE id = %s", (coada_id,))
        _row = cur.fetchone()
        st = _row[0] if _row else None
        if st is None:
            return {"ok": False, "cod": "INEXISTENT",
                    "mesaj": "declarația nu mai e în coadă (id %s): a fost ștearsă, depusă de altcineva, sau id-ul e greșit" % (coada_id,)}
        if cabinet_id_apelant is not None and _row[1] != cabinet_id_apelant:
            return {"ok": False, "cod": "ALT_CABINET",  # [B1] apartenenta pe OBIECT
                    "mesaj": "element de coadă negăsit (sau alt cabinet)"}
        if not poate_tranzitiona(st, "respinge"):
            return {"ok": False, "cod": "STARE_GRESITA",
                    "mesaj": "nu se poate respinge din starea '%s'" % st}
        membri = membri_grup(cur, coada_id) or []
        ids = [m[0] for m in membri] or [coada_id]   # [lotul 07.10 pct.9] tot documentul
        note_ids = [int((p or {}).get("inregistrare_id") or 0) for _i, p in membri if (p or {}).get("inregistrare_id")]
        if note_ids and schema_nota:
            from core import stocuri_anulare as _sa
            grup = (membri[0][1] or {}).get("grup")
            st = _sa.storneaza(conn, schema_nota, grup, note_ids, motiv)
            if st.get("eroare"):
                # [lotul 10, C73 / U2] codul stornării (DEJA_RESPINS la cursa dintre două respingeri), altfel STOC_IESIT, ca până acum
                return {"ok": False, "cod": st.get("cod") or "STOC_IESIT", "mesaj": st["eroare"]}
        cur.execute(
            "UPDATE public.declaratii_coada SET stare='respinsa', "
            "respins_de=%s, respins_de_id=%s, respins_la=now(), motiv_respingere=%s WHERE id = ANY(%s)",
            (respins_de, respins_de_id, motiv, ids))
    return {"ok": True, "stare": "respinsa", "membri": ids}


# ============================================================
#  DEPUNERE — DB (aprobata -> depusa + jurnal declaratii_depuse)
# ============================================================
def perioada_din_payload(payload):
    """`(an, luna)` pentru jurnal: lunar -> luna; trimestrial -> **luna finală a trimestrului**;
    anual -> 12.

    **SURSĂ UNICĂ, din 02.09.2026.** Derivarea asta trăia doar în `marcheaza_depusa`. De când poarta
    confirmării trebuie să știe *pe ce perioadă se depune* ÎNAINTE de depunere, ar fi existat două
    locuri care răspund la aceeași întrebare — iar al doilea se învechește. *Regula „nu construi
    paralel", aplicată înainte ca paralela să apară.*"""
    p = payload or {}
    an = p.get("_an")
    if p.get("_luna"):
        luna = p["_luna"]
    elif p.get("_trim"):
        luna = p["_trim"] * 3
    else:
        luna = 12
    return an, luna


#: [lotul 10, deficiența 383, comanda Costin 10.2 pct.1: „O declarație pe o perioadă neîncheiată se refuză la generare, cu motivul scris, la
#: toate declarațiile.”] EXCEPȚIILE, numai cu temei: formularele în care anul NU e o perioadă de raportare, ci anul unui eveniment (sau al
#: estimării pentru anul în curs), și care se depun legal ÎN CURSUL lui — o perioadă „neîncheiată” n-are sens pentru ele. Cheia = tipul,
#: valoarea = temeiul citat (sursa: `anaf_surse/`). Gard: `core/test_lot10b_383_perioada_neincheiata.py` (fiecare temei e în corpus).
DECLARATII_IN_CURSUL_PERIOADEI = {
    "d216": ("CF art. 500^3 alin. (2) lit. a) și b): „până la data de 30 septembrie inclusiv a anului fiscal curent” "
             "și „până la data de 31 decembrie inclusiv a anului fiscal curent”"),
    "d213": ("OPANAF 216/2023 anexa nr.1 (instrucțiunile formularului 213) pct.I.5.1: „Declaraţia se depune la organul fiscal central "
             "competent în maximum 10 zile de la data transferului” și pct.II.1: „În rubrica «Anul» se înscrie anul în care a avut loc "
             "înstrăinarea”"),
    "d214": ("OPANAF 216/2023 anexa nr.2 (instrucțiunile formularului 214) pct.II.1: „În rubrica «Anul» se înscrie anul în care a avut loc "
             "înstrăinarea, prin hotărâre judecătorească”"),
    "d169": ("Legea 129/2019 art.57^1 alin.(1): fiduciarii „au obligația de a declara, la înregistrarea contractului de fiducie, informații "
             "corecte și complete despre beneficiarul real”; alin.(3): „în termen de 30 de zile de la data la care a survenit modificarea”"),
    "d169n": ("Legea 129/2019 art.19 alin.(7^1): „Entitățile raportoare, după consultarea registrelor centrale [...], informează autoritățile "
              "care gestionează aceste registre cu privire la orice neconcordanță”"),
}  # [lotul 13, 660] D220 / D223 ieșite: formulare înlocuite de Declarația unică (`declaratii_api.FORMULARE_INLOCUITE`)


def _termen_cozii(d, activa):
    """(termen ISO | None, depășit: bool) — termenul legal al declarației din coadă (`scadente.scadenta_data`), pe perioada ei; depășit = termenul a
    trecut (ziua României) și declarația nu e depusă. Declarațiile fără termen sursat (anuale fără termen, pe eveniment) și notele: (None, False)."""
    from core import scadente
    from core.common import azi_ro
    if d["fel"] == "nota" or not d.get("p_an"):
        return None, False
    try:
        t = scadente.scadenta_data(d["tip"], int(d["p_an"]), luna=d.get("p_luna"), trim=d.get("p_trim"))
    except ValueError:
        return None, False
    return t.isoformat(), bool(activa and azi_ro() > t)


def perioada_neincheiata(an, luna, trim=None, azi=None, tip=None, manual=None):
    """[deficiența 383, retestul 19.10.2026, verbatim în DECIZII „Comanda 9.1”] „O declarație nu se oferă spre depunere înainte de încheierea
    perioadei.” -> motivul (text pentru om) dacă perioada declarată (luna, trimestrul sau anul: `perioada_din_payload`) nu s-a încheiat
    încă (ziua României), altfel None. Fără perioadă (declarații pe eveniment) -> None.
    [lotul 10, 383, comanda 10.2 pct.1] „se refuză la generare, cu motivul scris, la toate declarațiile” — SURSA UNICĂ pentru generare
    (`declaratii_api.genereaza`: Declarații, „Trimite în coadă”, „Generează din nou”, API), lista cozii (butonul nu se oferă) și ruta de
    depunere (refuz). `tip`: la un tip ANUAL perioada e anul (o lună trimisă pe API nu o scurtează); tipurile din
    `DECLARATII_IN_CURSUL_PERIOADEI` nu au perioadă de raportare (None). `manual`: D318 își poartă perioada de rambursare în formular
    (`an`, `luna_sfarsit`; DUK regula R5.2: „annual=0 => lunaInceput<>1 sau lunaSfarsit<>12”) — perioada ei se încheie la luna de sfârșit."""
    import calendar as _cal
    from core.common import azi_ro
    from core.pdf_util import data_ro
    if tip == "d216" and an and int(an) > (azi or azi_ro()).year:
        return f"Anul {an} nu a început. Alege anul fiscal pentru care se datorează impozitul special."
    if not an or tip in DECLARATII_IN_CURSUL_PERIOADEI:
        return None
    if tip:
        from core import declaratii_api as _da
        if tip == "d318" and isinstance(manual, dict) and str(manual.get("an") or "").isdigit() \
                and str(manual.get("luna_sfarsit") or "").isdigit() and 1 <= int(manual["luna_sfarsit"]) <= 12:
            an, luna, trim = int(manual["an"]), int(manual["luna_sfarsit"]), None
        elif _da.periodicitate(tip) == "anual":
            luna = trim = None
    an, luna_f = int(an), int(luna or (int(trim) * 3 if trim else 12))
    sfarsit = _dt.date(an, luna_f, _cal.monthrange(an, luna_f)[1])
    if (azi or azi_ro()) > sfarsit:
        return None
    per = ("Perioada %02d/%d" % (int(luna), an)) if luna else ("Perioada T%d/%d" % (int(trim), an)) if trim else ("Anul %d" % an)
    return ("%s nu s-a încheiat: declarația se generează și se depune după %s, când toate operațiunile perioadei sunt înregistrate."
            % (per, data_ro(sfarsit)))


def firma_si_perioada(conn, coada_id):
    """`(tenant_id, an, luna)` pentru un element din coadă, sau `None` dacă nu există.

    Ce citește poarta confirmării ca să știe **pe ce firmă și pe ce perioadă** se depune — exact
    întrebarea pusă de Costin (02.09): *„o constatare CERTĂ pe firma și perioada care se depune"*."""
    with conn.cursor() as cur:
        cur.execute("SELECT tenant_id, payload FROM public.declaratii_coada WHERE id = %s",
                    (coada_id,))
        r = cur.fetchone()
    if not r:
        return None
    an, luna = perioada_din_payload(r[1])
    return r[0], an, luna
def marcheaza_depusa(conn, coada_id, spv_index=None, depus_de=None, depus_de_id=None,
                     motiv_trecere=None, cabinet_id_apelant=None):
    """
    aprobata -> depusa. Scrie și în declaratii_depuse (jurnal final).
    an/luna se iau din payload (_an/_luna; pt trim/anual: luna finală/12).
    [B1] Apartenența pe obiect: alt cabinet -> ALT_CABINET (nu scrie în declaratii_depuse al altei firme).
    """
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        # [lotul 10, C73 / U3] rândul se citește CU LACĂT: două „Confirmă depunerea” simultane pe același element citeau amândouă
        # „aprobata”, iar a doua scria o a doua depunere (nr_depunere 2) a aceleiași declarații. Acum a doua așteaptă, recitește
        # „depusa” și e refuzată de tranziție („nu se poate depune din starea 'depusa'”).
        cur.execute("SELECT stare, tenant_id, tip, payload, cabinet_id FROM public.declaratii_coada "
                    "WHERE id = %s FOR UPDATE", (coada_id,))
        r = cur.fetchone()
        if not r:
            return {"ok": False, "cod": "INEXISTENT",
                    "mesaj": "declarația nu mai e în coadă (id %s): a fost ștearsă, depusă de altcineva, sau id-ul e greșit" % (coada_id,)}
        if cabinet_id_apelant is not None and r["cabinet_id"] != cabinet_id_apelant:
            return {"ok": False, "cod": "ALT_CABINET",  # [B1] apartenenta pe OBIECT
                    "mesaj": "element de coadă negăsit (sau alt cabinet)"}
        if (r["payload"] or {}).get("inregistrare_id") is not None or r["tip"] == TIP_NOTA:
            return {"ok": False, "cod": "STARE_GRESITA", "mesaj": "o notă contabilă nu se depune; se validează"}
        if not poate_tranzitiona(r["stare"], "depune"):
            return {"ok": False, "cod": "STARE_GRESITA",
                    "mesaj": "nu se poate depune din starea '%s'" % r["stare"]}
        # [R41] Depunerea e tranzitia IREVERSIBILA - `depusa` n-are nicio iesire in TRANZITII.
        # Poarta e cu atat mai necesara aici: dupa ea nu se mai poate reveni prin nicio ruta.
        refuz = _poarta_verdict(conn, coada_id, "depune", motiv_trecere, depus_de_id)
        if refuz:
            return refuz
        refuz = refuz_depasita(cur, coada_id)   # [297] „«Confirmă depunerea» oprit pe o declarație depășită”
        if refuz:
            return refuz
        p = r["payload"] or {}
        if str(r["tip"]).lower()=="d300" and p.get("xml"):
            from core import d300_report
            cur.execute("SELECT schema_name FROM public.tenants WHERE id=%s",(r["tenant_id"],))
            firma=cur.fetchone()
            if firma:
                motiv=d300_report.refuz(conn,firma["schema_name"],int(p["_an"]),int(p["_luna"]),p["xml"])
                if motiv:
                    return {"ok":False,"cod":"REPORT_TVA_SCHIMBAT","mesaj":motiv}
        # [383, lotul 9] „O declarație nu se oferă spre depunere înainte de încheierea perioadei.” — tranziția ireversibilă o refuză și ea,
        # pe orice drum ar veni (ecranul nu mai oferă butonul: `lista_coada`, „perioada_neincheiata”)
        neinch = perioada_neincheiata(p.get("_an"), p.get("_luna"), p.get("_trim"), tip=r["tip"],
                                      manual=(p.get("_cerere") or {}).get("manual"))
        if neinch:
            return {"ok": False, "cod": "PERIOADA_NEINCHEIATA", "mesaj": neinch}
        # [lotul 10, deficiența 436] „când declarația știe că are cifra greșită din note nevalidate, depunerea se blochează până la
        # validare” — pe orice drum (ecranul nu oferă butonul: `lista_coada`, „blocaj_depunere”)
        refuz = refuz_note_nevalidate(cur, r["tenant_id"], r["tip"], p)
        if refuz:
            return refuz
        an, luna = perioada_din_payload(p)
        # [lotul 11, C77] o depunere apărută pe perioadă după generare (marcare „depusă în afara iConta.eu”, altă depunere): declarația
        # generată ca inițială ar pleca a doua oară ca inițială -> refuz, cu „generează din nou” (iese rectificativă)
        from core import rectificativa as _rect
        refuz = _rect.refuz_la_depunere(cur, r["tenant_id"], (r["tip"] or "").lower(), an, luna, p)
        if refuz:
            return refuz
        cur.execute(
            "UPDATE public.declaratii_coada SET stare='depusa', depus_la=now(), "
            "spv_index=%s, depus_de=%s, depus_de_id=%s WHERE id=%s",
            (spv_index, depus_de, depus_de_id, coada_id))
        # [F163v2 varianta A] persistăm xml + randuri (res serializat, din payload) cu VERSIONARE:
        # nr_depunere = MAX(existente)+1 calculat în ACEEAȘI instrucțiune. Fiecare depunere (inclusiv
        # rectificativa de același tip) = rând nou, cu xml/randuri proprii; "curenta" = nr_depunere
        # maxim (vederea declaratii_depuse_curente). NU mai e ON CONFLICT DO NOTHING (first-write-wins
        # devenea fals fiscal odată ce persistăm valori — vezi DECIZII F163v2). PK-ul
        # (tenant,an,luna,tip,nr_depunere) e garda la cursă: două depuneri concurente care calculează
        # același nr_depunere -> a doua pică pe PK (conflictul NU se înghite tăcut). randuri = jsonb
        # (None la d112 -> SQL NULL).
        randuri = p.get("randuri")
        tip_c = (r["tip"] or "").lower()   # [tip_lowercase] canonic la stocare (cheie de join); CHECK il impune

        def _scrie():
            cur.execute(
                "INSERT INTO public.declaratii_depuse (tenant_id, an, luna, tip, xml, randuri, nr_depunere) "
                "SELECT %s,%s,%s,%s,%s,%s, COALESCE(MAX(nr_depunere),0)+1 "
                "FROM public.declaratii_depuse WHERE tenant_id=%s AND an=%s AND luna=%s AND tip=%s",
                (r["tenant_id"], an, luna, tip_c, p.get("xml"),
                 _E.Json(randuri) if randuri is not None else None,
                 r["tenant_id"], an, luna, tip_c))
        # [lotul 10, C73 / U3] `nr_depunere` îl dă APLICAȚIA (MAX + 1): o marcare „depusă extern” sau un istoric scris în aceeași clipă pe
        # aceeași perioadă lua același număr, iar PK-ul refuza depunerea cu 500. Cursa nu e a omului: se reia cu numărul următor.
        from core import repo_control_fiscal_api as _rcf
        _chei.reincearca_la_dublura(cur, ("declaratii_depuse_pkey",), _scrie, _rcf.refuz_nr_depunere)
    return {"ok": True, "stare": "depusa", "an": an, "luna": luna}


# ============================================================
#  [deficiențele 297 + 298, comanda Costin 17.10.2026 7.2 pct.3, verbatim în DECIZII] DATELE-SURSĂ ALE DECLARAȚIEI
#  „D300 din «De depus» se regenerează sau se marchează depășită după validarea unei note din perioadă [...]; «Confirmă depunerea»
#  oprit pe o declarație depășită” și „declarațiile se fac numai din notele validate sau numesc explicit notele nevalidate pe care se
#  bazează; garda nu se limitează la TVA”.
#  La intrarea în coadă declarația poartă amprenta documentelor perioadei ei (notele, cu starea și liniile; facturile, cu sumele,
#  partenerul, categoria și liniile). Orice validare, respingere, notă nouă sau factură schimbată în perioadă schimbă amprenta: elementul
#  activ devine DEPĂȘIT, iar aprobarea și depunerea îl refuză până la regenerare.
# ============================================================
#: stările în care o declarație din coadă încă urmează să fie depusă
STARI_ACTIVE = ("la_senior", "aprobata")


def _q(schema):
    return '"%s".' % str(schema).strip('"')


#: declarațiile care se fac din facturi și din TVA-ul perioadei fiscale (fereastra TVA a firmei, nu luna calendaristică)
_TIPURI_FEREASTRA_TVA = ("d300", "d394", "d390", "d406")


def fereastra_perioadei(cur, schema, tip, an, luna, trim):
    """[deficiențele 297 + 298] [de_la, pana_la) — documentele pe care se sprijină declarația: la TVA (D300 / D394 / D390) și D406
    fereastra fiscală a TVA-ului (`common.fereastra_d406`: trimestrul întreg la plătitorul trimestrial), altfel perioada declarată
    (luna, trimestrul, anul). Șiruri ISO. O singură definiție (intrarea în coadă și `uc_coada.surse_declaratiei`)."""
    from core.common import fereastra_d406 as _fd
    ancora = luna or (int(trim) * 3 if trim else None)
    if tip in _TIPURI_FEREASTRA_TVA and ancora:
        cur.execute("SELECT platitor_tva, tip_decont FROM " + _q(schema) + "firma_profil LIMIT 1")
        r = cur.fetchone()
        r = (list(r.values()) if isinstance(r, dict) else r) if r else None
        di, ds = _fd({"platitor_tva": r[0], "tip_decont": r[1]} if r else {}, an, ancora)
        return di.isoformat(), ds.isoformat()
    if tip == "d100" and trim and int(trim) in (1, 2, 3):   # T4 la profit se definitivează în D101 (CF art.41 alin.(1))
        # [deficiența 382, lotul 9] D100 pe impozitul pe profit se calculează CUMULAT de la 01.01 (CF art.41, OPANAF 587/2016 anexa 4
        # pct.3.1.2): documentele lui sunt ale întregii ferestre cumulate — o notă din ianuarie validată acum o face depășită
        cur.execute("SELECT regim_fiscal FROM " + _q(schema) + "firma_profil LIMIT 1")
        r = cur.fetchone()
        r = (list(r.values()) if isinstance(r, dict) else r) if r else None
        if r and str(r[0] or "").lower() == "profit":
            k = int(trim) * 3
            return _dt.date(an, 1, 1).isoformat(), _dt.date(an + k // 12, k % 12 + 1, 1).isoformat()
    if luna:
        de, n = (an, int(luna)), 1
    elif trim:
        de, n = (an, int(trim) * 3 - 2), 3
    else:
        de, n = (an, 1), 12
    k = de[1] - 1 + n
    return _dt.date(de[0], de[1], 1).isoformat(), _dt.date(de[0] + k // 12, k % 12 + 1, 1).isoformat()


def amprenta_surse(cur, schema, de_la, pana_la):
    """md5 al documentelor din [de_la, pana_la) pe care se sprijină o declarație: notele (id, stare, data, liniile) și facturile (id,
    stare, sumele, partenerul, categoria IC, liniile). Starea SPV a facturii NU intră: ea nu schimbă cifrele declarației."""
    from core import nomenclator_status_factura as _nsf_sp
    q = _q(schema)
    cur.execute(
        "SELECT md5(COALESCE((SELECT string_agg(concat_ws(':', i.id, i.status, i.data, (SELECT string_agg(concat_ws('/', l.cont_debit, "
        "l.cont_credit, l.suma), ',' ORDER BY l.id) FROM " + q + "inregistrari_linii l WHERE l.inregistrare_id = i.id)), ';' ORDER BY i.id) "
        "FROM " + q + "inregistrari i WHERE i.data >= %s AND i.data < %s), '') || '#' || COALESCE((SELECT string_agg(concat_ws(':', f.id, "
        "f.status, f.data_emitere, f.data_faptului_generator, f.directie, f.tip, f.total, f.tva, f.total_lei, f.tva_lei, f.tert_cui, "
        "f.tert_tara, f.taxare_inversa, f.axa_ic, f.tip_operatiune, f.categorie_331, (SELECT string_agg(md5(fl::text), ',' ORDER BY fl.id) "
        "FROM " + q + "factura_linii fl WHERE fl.factura_id = f.id)), ';' ORDER BY f.id) FROM " + q + "facturi f "
        # [lotul 12, 252] factura deschisă preluată nu e o sursă a declarațiilor perioadei (soldul ei e în soldurile inițiale)
        "WHERE f.data_emitere >= %s AND f.data_emitere < %s AND " + _nsf_sp.clauza_fara_sold_preluat("f") + "), ''))",
        (de_la, pana_la, de_la, pana_la))
    r = cur.fetchone()
    return list(r.values())[0] if isinstance(r, dict) else r[0]


#: [lotul 12, C194] declarațiile făcute din datele salariaților (fișa, salariul, concediile, pontajul), nu din note și facturi: la ele
#: amprenta perioadei are și componenta `amprenta_salarii`. Până la 25.10.2026 o D112 din coadă rămânea „proaspătă” după corectarea fișei
#: salariatului (ex. „Scutit” / „Motiv”, C133), fiindcă `amprenta_surse` cuprinde numai notele și facturile.
DECLARATII_DIN_SALARII = ("d112",)

#: [C194] tabelele firmei pe care D112 le citește la generare (`d112.pull`), cu fereastra lunii pe fiecare; `%(de_la)s` / `%(pana_la)s` /
#: `%(an)s` / `%(luna)s` sunt parametrii lunii. `firma_profil` lipsește cu intenție: e profilul firmei, nu al salariaților, și se schimbă
#: din motive care nu ating D112 (adresa, setările). Gard: `core/test_lot12_int3_c194_d112_depasita.py` citește din statisticile
#: tranzacției (`pg_stat_xact_user_tables`) ce tabele citește `d112.pull` și pică dacă apare unul care nu e aici.
SURSE_SALARII = (
    ("salariati", "(t.data_incetare IS NULL OR t.data_incetare >= %(de_la)s) AND (t.data_angajare IS NULL OR t.data_angajare < %(pana_la)s)"),
    ("salariu_istoric", "TRUE"),
    ("suspendari_contract", "t.data_inceput < %(pana_la)s AND t.data_sfarsit >= %(de_la)s"),
    ("concedii_medicale", "t.an = %(an)s AND t.luna = %(luna)s"),
    ("pontaj", "t.zi >= %(de_la)s AND t.zi < %(pana_la)s"),
    ("perioada_confirmata", "t.an = %(an)s AND t.luna = %(luna)s"),
    ("elemente_salariale", "t.an = %(an)s AND t.luna = %(luna)s"),
    ("beneficii_lunare", "t.an = %(an)s AND t.luna <= %(luna)s"),   # plafonul anual al tichetelor de vacanță se cumulează pe an
    # [lotul 13, 670 b] excedentul de diurnă al lunii (venit salarial, `core/diurna_salariat.py`): un decont refăcut schimbă D112
    ("diurna_excedent", "t.an = %(an)s AND t.luna = %(luna)s"),
)
#: [17.5-Z19, AC988] contractele speciale ale lunii (persoana și nota ei, cu starea: ciorna nu intră în D112). Se adaugă la amprentă numai când
#: există, ca o D112 aflată deja în coadă fără astfel de contracte să nu devină «depășită» fără nicio schimbare. `{q}` = schema firmei.
SURSE_CONTRACTE = (
    ("contracte_speciale_persoane", "EXISTS (SELECT 1 FROM {q}inregistrari n WHERE n.id = t.nota_id AND n.data >= %(de_la)s AND n.data < %(pana_la)s)"),
    ("inregistrari", "t.data >= %(de_la)s AND t.data < %(pana_la)s AND EXISTS (SELECT 1 FROM {q}contracte_speciale_persoane p WHERE p.nota_id = t.id)"),
)


def amprenta_salarii(cur, schema, de_la, pana_la):
    """[C194] md5 al rândurilor întregi din `SURSE_SALARII` pentru luna [de_la, pana_la): orice corectură a fișei salariatului, a salariului,
    a unui concediu medical, a pontajului sau a elementelor lunii o schimbă. Un tabel care lipsește din schemă intră ca „lipsă” (nu crapă
    și nu dispare tăcut din amprentă)."""
    from datetime import date as _d
    q = _q(schema)
    d0 = de_la if isinstance(de_la, _d) else _d.fromisoformat(str(de_la)[:10])
    # coloanele au NUME: pe cursorul-dicționar al listei cozii opt expresii fără alias se numesc toate „?column?”, cheia se suprascrie și
    # amprenta ar cuprinde un singur tabel (D112 „depășită” imediat după intrarea în coadă — găsit de e2e-ul C194, 25.10.2026)
    cur.execute("SELECT " + ", ".join("to_regclass(%%s) IS NOT NULL AS e%d" % i for i in range(len(SURSE_SALARII))),
                [q + t for t, _ in SURSE_SALARII])
    r = cur.fetchone()
    exista = list(r.values()) if isinstance(r, dict) else list(r)
    parti = [("COALESCE((SELECT md5(string_agg(t::text, ';' ORDER BY t::text)) FROM " + q + tab + " t WHERE " + cond + "), '')")
             if e else "'%s lipsă'" % tab for (tab, cond), e in zip(SURSE_SALARII, exista)]
    cur.execute("SELECT to_regclass(%s) IS NOT NULL AS e", (q + "contracte_speciale_persoane",))
    r = cur.fetchone()
    contracte = "".join(" || COALESCE((SELECT '#' || md5(string_agg(t::text, ';' ORDER BY t::text)) FROM " + q + tab + " t WHERE " + cond.replace("{q}", q)
                        + "), '')" for tab, cond in SURSE_CONTRACTE) if (list(r.values())[0] if isinstance(r, dict) else r[0]) else ""
    cur.execute("SELECT md5(" + " || '#' || ".join(parti) + contracte + ")",
                {"de_la": str(de_la)[:10], "pana_la": str(pana_la)[:10], "an": d0.year, "luna": d0.month})
    r = cur.fetchone()
    return list(r.values())[0] if isinstance(r, dict) else r[0]


def amprente(cur, schema, tip, de_la, pana_la):
    """{amprenta[, amprenta_salarii]} ale declarației `tip` pe [de_la, pana_la) — ce păstrează `_surse` la intrarea în coadă (o singură
    definiție, pentru `uc_coada.surse_declaratiei` și pentru drumurile care intră direct în coadă)."""
    a = {"amprenta": amprenta_surse(cur, schema, de_la, pana_la)}
    if tip in DECLARATII_DIN_SALARII:
        a["amprenta_salarii"] = amprenta_salarii(cur, schema, de_la, pana_la)
    return a


def note_nevalidate(cur, schema, de_la, pana_la):
    """[{nota_id, data, eticheta, suma}] — notele NEvalidate din [de_la, pana_la), numite ca în Registrul jurnal (`eticheta_nota`)."""
    q = _q(schema)
    # [18.10.2026] coloanele au NUME: pe un cursor dict (lista cozii) două `COALESCE` fără alias se numesc amândouă „coalesce”, cheia se
    # suprascrie, iar `tuple(x.values())` ieșea mai scurt (IndexError -> 500 pe `GET /coada`)
    cur.execute("SELECT i.id, i.data, " + q + "eticheta_nota(i.id) AS eticheta, COALESCE(i.document_ref, i.descriere) AS document, "
                "COALESCE((SELECT SUM(l.suma) FROM " + q + "inregistrari_linii l WHERE l.inregistrare_id = i.id), 0) AS suma "
                "FROM " + q + "inregistrari i WHERE i.status <> 'validata' AND i.data >= %s AND i.data < %s ORDER BY i.data, i.id",
                (de_la, pana_la))
    return [{"nota_id": r[0], "data": r[1].isoformat(), "eticheta": r[2], "document": r[3], "suma": "%.2f" % r[4]}
            for r in (tuple(x.values()) if isinstance(x, dict) else x for x in cur.fetchall())]


#: declarațiile făcute din facturi: la ele se numesc și facturile fără notă validată (`uc_coada.DECLARATII_TVA`, aceeași listă)
DECLARATII_DIN_FACTURI = ("d300", "d394", "d390")
#: [368, 19.10.2026] declarațiile care nu se fac din note: D212 se face din registrul de încasări și plăți (`d212.py` citește
#: `rip_operatiuni`, nu `inregistrari`) — notele nevalidate nu-i schimbă cifrele, deci nu se numesc („validează-le înainte de depunere”
#: era fals). Gard: `core/test_pfa_note_interne.py` (D212 nu citește `inregistrari`; dacă începe s-o facă, iese de aici).
DECLARATII_FARA_NOTE = ("d212",)
#: câte documente nevalidate se numesc într-un mesaj; restul se numără („și încă 4”)
MAX_NUMITE = 8


def _numite(etichete):
    return "; ".join(etichete[:MAX_NUMITE]) + ("; și încă %d" % (len(etichete) - MAX_NUMITE) if len(etichete) > MAX_NUMITE else "")


def nevalidate_acum(cur, schema, tip, de_la, pana_la):
    """[deficiențele 298 + 329] (note, facturi, afirmația „documente_nevalidate” | None) — notele nevalidate ale perioadei și, la declarațiile
    din facturi, facturile fără notă validată, ACUM. O singură definiție: la intrarea în coadă (`uc_coada.surse_declaratiei`) și la
    fiecare listare a cozii — [329, 18.10.2026] avertismentul nu mai e cel înghețat la intrare („F1A6 nevalidată” rămânea după validare)."""
    from core import afirmatii as _af
    from core import control_incrucisat as _ci
    from core.common import cate as _cate
    from core.pdf_util import bani as _bani
    note = [] if tip in DECLARATII_FARA_NOTE else note_nevalidate(cur, schema, de_la, pana_la)
    # [328, 18.10.2026] „ciornă, nevalidată”, ca în Registrul jurnal: o ciornă nu e neapărat „la validare” (nota scrisă de un validator
    # nu intră în coadă); „la validare” spunea mai mult decât știe interogarea
    facturi = ([{"factura_id": f["id"], "eticheta": "factura %s (%s, %s lei%s)" % (
                    f["numar"], "emisă către " + (f.get("tert_nume") or "client") if f["directie"] == "emisa"
                    else "primită de la " + (f.get("tert_nume") or "furnizor"), _bani(f["total"]),
                    ", nota ei e ciornă, nevalidată" if f.get("are_ciorna") else ", fără notă")}
                for f in _ci.facturi_necontabilizate(cur.connection, '"%s"' % str(schema).strip('"'), de_la, pana_la)]
               if tip in DECLARATII_DIN_FACTURI else [])
    for n in note:   # [302] nota nevalidată n-are număr: „nota din 17.10.2026 — F1A5, 1.000,00 lei”
        n["eticheta"] = "nota %s — %s, %s lei" % (n["eticheta"], n.get("document") or "fără document", _bani(n["suma"]))
    parti, parti_langa_note = [], []
    if facturi:
        parti.append("Declarația cuprinde %s fără notă validată, deci încă în afara evidenței: %s." % (
            _cate(len(facturi), "factură", "facturi"), _numite([f["eticheta"] for f in facturi])))
        parti_langa_note.append(parti[-1])   # facturile n-au butoane lângă paragraf: lista lor rămâne
    if note:
        fraza = "În perioadă %s %s, pe care evidența nu %s cuprinde până nu %s validează un om" % (
            "este" if len(note) == 1 else "sunt", _cate(len(note), "notă nevalidată", "note nevalidate"),
            "o" if len(note) == 1 else "le", "o" if len(note) == 1 else "le")
        parti.append("%s: %s." % (fraza, _numite([n["eticheta"] for n in note])))
        # [lotul 11, 436 afișare — clasa „paragraful repetă ce arată butoanele”] lângă butoanele „Deschide nota …” (`legaturiNote`) fraza
        # fără lista notelor: butoanele le numesc deja (ca `uc_coada.MESAJ_CIORNE_*_LANGA_NOTE`)
        parti_langa_note.append(fraza + ".")
    _coda = " Validează-le înainte de depunere: după validare declarația devine depășită și se generează din nou."
    nevalidate = (_af.afirmatie(
        "fapt", "documente_nevalidate",
        " ".join(parti) + _coda,
        motiv_langa_note=" ".join(parti_langa_note) + _coda,
        unde="perioada declarației %s – %s" % (de_la, pana_la),
        temei_completitudine="toate notele perioadei din Registrul jurnal care nu sunt validate"
                             + (", și toate facturile perioadei fără notă validată" if tip in DECLARATII_DIN_FACTURI else ""))
                  if parti else None)
    return note, facturi, nevalidate


#: [lotul 10, deficiența 436, comanda Costin 10.2 pct.6, verbatim în DECIZII: „Decizie: când declarația știe că are cifra greșită din note
#: nevalidate, depunerea se blochează până la validare, cu motivul lângă buton, la toate declarațiile.”] Declarațiile care ȘTIU: cele calculate
#: din evidența VALIDATĂ a ferestrei lor (`fereastra_perioadei`), al căror generator spune ce note nevalidate nu cuprinde
#: (`d101.avertismente_evidenta`: D100 — profit cumulat și micro —, D101, bilanțul). La TVA (D300 / D394 / D390) și D406 cunoașterea e
#: poarta balanței (`uc_coada.decizie_poarta`: o diferență blochează, ciornele fără diferență avertizează — decizia Costin R36, neatinsă).
#: Gard: `core/test_lot10b_436_note_nevalidate_blocheaza.py::test_lista_e_exact_a_generatoarelor_care_numesc_notele` (un generator nou care
#: numește notele nevalidate fără să intre aici -> roșu).
DECLARATII_DIN_EVIDENTA = ("d100", "d101", "s1005", "s1003")
MESAJ_NOTE_NEVALIDATE = ("Declarația nu se depune până la validarea notelor: cifra ei nu cuprinde %s din perioada ei — %s. Validează-le în "
                         "Registrul jurnal, apoi generează din nou.")
#: [lotul 11, 436 afișare] aceeași frază fără lista notelor — afișată lângă butoanele „Deschide nota …”, care le numesc deja
MESAJ_NOTE_NEVALIDATE_LANGA_NOTE = ("Declarația nu se depune până la validarea notelor: cifra ei nu cuprinde %s din perioada ei. Validează-le "
                                    "în Registrul jurnal, apoi generează din nou.")


def blocaj_note_nevalidate(tip, note):
    """[lotul 10, 436] Refuzul depunerii (dict cu `cod`, `mesaj`, `note` [{nota_id, data, eticheta}]) când declarația `tip` e calculată din
    evidența validată și `note` (notele nevalidate ale ferestrei ei, numite ca în `nevalidate_acum`) nu e gol; altfel None. PURĂ — o
    singură frază pentru pasul 2 din Declarații, intrarea în coadă, rândul din „De depus” și ruta de depunere."""
    if tip not in DECLARATII_DIN_EVIDENTA or not note:
        return None
    from core.common import cate as _cate
    return {"ok": False, "cod": "NOTE_NEVALIDATE",
            "mesaj": MESAJ_NOTE_NEVALIDATE % (_cate(len(note), "notă nevalidată", "note nevalidate"), _numite([n["eticheta"] for n in note])),
            "mesaj_langa_note": MESAJ_NOTE_NEVALIDATE_LANGA_NOTE % _cate(len(note), "notă nevalidată", "note nevalidate"),
            "note": [{"nota_id": n["nota_id"], "data": n["data"], "eticheta": n["eticheta"]} for n in note]}


#: [17.5-W, AC184] declarațiile al căror decont nu cuprinde rapoartele Z cu nota în ciornă (D300 și D394 citesc numai rapoartele Z VALIDATE);
#: NU intră în `DECLARATII_DIN_EVIDENTA` (poarta lor rămâne balanța, decizia R36, `uc_coada.decizie_poarta`): refuzul Z e separat și mai îngust
TIPURI_RAPOARTE_Z = ("d300", "d394")
COD_RAPOARTE_Z = "RAPOARTE_Z_NEVALIDATE"


def fereastra_decontului(cur, schema, an, luna, trim):
    """[17.5-W, AC184] Fereastra decontului TVA al firmei (`common.fereastra_tva` pe `perioada_tva_tip`, ca în d300.pull și d394.pull) pentru
    perioada declarației: ancora e luna sau, la trimestru, trimestrul × 3. NU `fereastra_perioadei` (urmează fereastra D406: semestrul și anul cad
    pe trimestru). Șiruri ISO; None când firma n-are tip_decont (nu se știe fereastra decontului: nici refuz, nici excepție)."""
    from core import common as _c
    ancora = luna or (int(trim) * 3 if trim else None)
    if not an or not ancora:
        return None
    cur.execute("SELECT tip_decont FROM " + (_q(schema) if schema else "") + "firma_profil LIMIT 1")
    r = cur.fetchone()
    r = (list(r.values()) if isinstance(r, dict) else r) if r else None
    try:
        tip_t = _c.perioada_tva_tip({"tip_decont": r[0] if r else None})
    except ValueError:
        return None
    di, ds = _c.fereastra_tva(_c.Perioada(an=int(an), luna=int(ancora)), tip_t)
    # [17.5-Z4, AC897] aceeași intersecție cu înregistrarea în scopuri de TVA ca generatoarele K61 (`fereastra_inregistrata`: [început,
    # sfârșit), vectorul înaintea datei din profil); istoricul absent ori discontinuu păstrează fereastra perioadei (comportamentul de până acum)
    from core import vector_fiscal_perioade as _vfp
    try:
        di, ds = _vfp.fereastra_inregistrata(cur, schema, di, ds)
    except ValueError:
        pass
    return di.isoformat(), ds.isoformat()


def rapoarte_z_in_ciorna(cur, schema, de_la, pana_la):
    """[17.5-W, AC184] Rapoartele Z cu nota în ciornă din [de_la, pana_la), în ordinea datei apoi a numărului: [{nota_id, data (ISO), data_ro,
    numar, cote: [(cota, tva)] în ordinea crescătoare a cotei, tva (suma pe cote | None fără defalcare), eticheta («nota …», începe cu «nota»,
    ca la 436: `eticheta_nota`)}]. Schema = a firmei (conexiunea cozii nu e pe ea), sau None pe conexiunea firmei (generatoarele)."""
    from decimal import Decimal as _D
    from core import repo_d300 as _repo
    from core.pdf_util import bani as _bani, data_ro as _data_ro
    from core.raport_z import SURSE as _SURSE_Z
    out = {}
    for r in _repo.select_rapoarte_z_ciorna(cur, _SURSE_Z, de_la, pana_la, schema=schema):
        z = out.setdefault(r["id"], {"nota_id": r["id"], "data": r["data"].isoformat(), "data_ro": _data_ro(r["data"]),
                                     "numar": r["numar"] or "fără număr", "cote": [], "_eticheta_nota": r["eticheta_nota"]})
        if r["cota"] is not None:
            z["cote"].append((_D(str(r["cota"])), _D(str(r["tva"] or 0))))
    lista = list(out.values())
    for z in lista:
        z["tva"] = sum((t for _c, t in z["cote"]), _D(0)) if z["cote"] else None
        z["eticheta"] = "nota %s — %s%s" % (z.pop("_eticheta_nota"), z["numar"], ", TVA %s lei" % _bani(z["tva"]) if z["cote"] else "")
    return lista


def _cota_text(cota):
    return "%s%%" % (int(cota) if cota == cota.to_integral_value() else str(cota.normalize()).replace(".", ","))


def _tva_pe_cote(rapoarte):
    """[(cota, TVA total)] în ordinea crescătoare a cotei, pe rapoartele cu defalcare; (total, cote)."""
    pe_cota = {}
    for z in rapoarte:
        for cota, tva in z["cote"]:
            pe_cota[cota] = pe_cota.get(cota, 0) + tva
    return sorted(pe_cota.items())


def _total_lipsa(rapoarte):
    """TVA colectată lipsă din decont (suma pe rapoartele cu defalcare) ca Decimal; 0 când niciun raport n-are defalcare."""
    from decimal import Decimal as _D
    return sum((t for _c, t in _tva_pe_cote(rapoarte)), _D(0))


def avertisment_rapoarte_z(rapoarte, tip="d300"):
    """[17.5-W, AC184] Primul avertisment din pasul 2 al lui D300 / D394 (și din rezultatul generării): numește rapoartele Z cu nota în ciornă pe care
    decontul nu le cuprinde, cu TVA-ul fiecăruia pe cote, și TVA colectată lipsă; None când nu există niciunul. Formele (singular, fără defalcare,
    total 0,00 lei) le impune comanda 17.5-W."""
    if not rapoarte:
        return None
    from core.common import cate as _cate
    from core.pdf_util import bani as _bani
    n = len(rapoarte)
    de_ce = []
    for z in rapoarte:
        if z["cote"]:
            de_ce.append("%s din %s (%s)" % (z["numar"], z["data_ro"], "; ".join("TVA %s: %s" % (_cota_text(c), _bani(t, "lei")) for c, t in z["cote"])))
        else:
            de_ce.append("%s din %s (fără defalcare pe cote: TVA-ul lui nu se cunoaște)" % (z["numar"], z["data_ro"]))
    total = _total_lipsa(rapoarte)
    document = "declarație" if tip == "d394" else "decont"
    lipsa = (f" TVA colectată lipsă din {document}: %s (%s)." % (_bani(total, "lei"), "; ".join("%s: %s" % (_cota_text(c), _bani(t, "lei")) for c, t in _tva_pe_cote(rapoarte)))
             if total else "")
    return f"Din {document} lipsește TVA din rapoarte Z în ciornă: %s nu intră în calcul până la validare — %s.%s Validează-%s în Raport Z după descărcarea pe articol sau confirmarea «Fără marfă din stoc», apoi generează din nou." % (
        _cate(n, "raport Z nevalidat", "rapoarte Z nevalidate"), "; ".join(de_ce), lipsa, "l" if n == 1 else "le")


def mesaj_refuz_rapoarte_z(rapoarte, cu_lista=True, tip="d300"):
    """[17.5-W, AC184] Refuzul depunerii. `cu_lista`: rapoartele numite în text (locurile fără butoane: «De depus», API); fără ea, textul de lângă
    butoanele «Deschide nota …», care le numesc deja. «, în total … lei» numai când se cunoaște TVA-ul lipsă (cel puțin un raport cu defalcare)."""
    from core.common import cate as _cate
    from core.pdf_util import bani as _bani
    n = len(rapoarte)
    total = _total_lipsa(rapoarte)
    lista = " (%s)" % "; ".join("%s din %s" % (z["numar"], z["data_ro"]) for z in rapoarte) if cu_lista else ""
    document = "declarație" if tip == "d394" else "decont"
    return f"Declarația nu se depune până la validarea %s: din {document} lipsește TVA din %s în ciornă%s%s. Validează-%s în Raport Z după descărcarea pe articol sau confirmarea «Fără marfă din stoc», apoi generează din nou." % (
        "raportului Z" if n == 1 else "rapoartelor Z", _cate(n, "raport Z", "rapoarte Z"), lista,
        ", în total %s" % _bani(total, "lei") if total else "", "l" if n == 1 else "le")


def blocaj_rapoarte_z_din(rapoarte, tip="d300"):
    """[17.5-W, AC184] Refuzul (dict cu `cod`, `mesaj`, `mesaj_langa_note`, `note` [{nota_id, data, eticheta}], ca la 436) | None fără rapoarte.
    PURĂ: o singură frază pentru pasul 2, intrarea în coadă, rândul din «De depus» și marcarea ca depusă."""
    if not rapoarte:
        return None
    return {"ok": False, "cod": COD_RAPOARTE_Z, "mesaj": mesaj_refuz_rapoarte_z(rapoarte, tip=tip), "mesaj_langa_note": mesaj_refuz_rapoarte_z(rapoarte, cu_lista=False, tip=tip),
            "note": [{"nota_id": z["nota_id"], "data": z["data"], "eticheta": z["eticheta"]} for z in rapoarte]}


#: [17.5-Q7, FISC.2] codul refuzului când decontul a scos din rd.9 facturi cu partener străin și cotă internă pozitivă
COD_FACTURI_STRAINE = "FACTURI_STRAINE_COTA_INTERNA"


def mesaj_facturi_excluse(excluse):
    """[17.5-Q7, FISC.2 / F031] Fraza care numește fiecare factură scoasă din rd.9 (partener străin, cotă internă pozitivă). PURĂ."""
    from decimal import Decimal as _D
    from core.pdf_util import bani as _bani
    lista = "; ".join("%s (partener din %s, TVA %s lei pe cotă internă)" % (x["eticheta"], x["tara"], _bani(_D(str(x["tva"])))) for x in excluse)
    return ("Declarația nu se depune cu %s în afara decontului: %s. O operațiune intracomunitară sau un export nu poartă cotă internă; "
            "corectează cota (0%%) sau țara partenerului pe factură, apoi generează din nou."
            % ("factura" if len(excluse) == 1 else "%d facturi" % len(excluse), lista))


def cu_facturi_excluse(blocaj, excluse):
    """[17.5-Q7, FISC.2 / F031] „Decontul și blocajul au aceeași bază”: refuzul depunerii D300 (`blocaj`, al rapoartelor Z sau None) primește
    și facturile pe care decontul le scoate din rd.9 (partener străin, cotă internă pozitivă: `facturi_straine_cota_interna`, aceeași regulă ca
    `d300.calcul_d300` / `Rezultat.excluse_strain`), numite, cu `documente` [{factura_id, eticheta}] pentru legături. PURĂ."""
    if not excluse:
        return blocaj
    fraza = mesaj_facturi_excluse(excluse)
    documente = [{"factura_id": x["id"], "eticheta": x["eticheta"]} for x in excluse]
    if not blocaj:
        return {"ok": False, "cod": COD_FACTURI_STRAINE, "mesaj": fraza, "mesaj_langa_note": fraza, "note": [], "documente": documente}
    return dict(blocaj, mesaj=blocaj["mesaj"] + " " + fraza, mesaj_langa_note=blocaj.get("mesaj_langa_note", blocaj["mesaj"]) + " " + fraza,
                documente=documente)


def avertisment_rapoarte_z_decont(conn, schema, perioada, tip="d300"):
    """[17.5-W, AC184] Avertismentul rapoartelor Z în ciornă pentru generatoarele D300 și D394 (conexiunea e pe schema firmei; `perioada.luna` e ancora
    decontului): același text și aceeași fereastră ca refuzul. None fără rapoarte în ciornă (sau fără tip_decont)."""
    with conn.cursor() as cur:
        fer = fereastra_decontului(cur, schema, perioada.an, perioada.luna, None)
        return avertisment_rapoarte_z(rapoarte_z_in_ciorna(cur, None, *fer), tip) if fer else None


def facturi_straine_cota_interna(cur, schema, de_la, pana_la):
    """[17.5-Q7, FISC.2 / F031] Facturile din fereastra decontului pe care D300 le scoate din rd.9 (`d300.calcul_d300`, `foreign_pos`): partener
    din alt stat, fără taxare inversă, cu o linie pe cotă internă pozitivă; aceleași filtre de stare, document fiscal, bon și exigibilitate ca
    `repo_d300.select_facturi_4`. Schema = a firmei (conexiunea cozii nu e pe ea), sau None pe conexiunea firmei. -> [{id, eticheta, tara, tva}]."""
    from core import d300 as _d300, eticheta_nota as _et, repo_d300 as _repo
    rows = _repo.select_facturi_straine_cota_interna(cur, _d300._STATUS_FINAL, _d300._exig_d300(), de_la, pana_la, _q(schema) if schema else "")
    out = []
    for r in rows:
        r = r if isinstance(r, dict) else dict(zip(("id", "tip", "serie", "numar", "data_emitere", "tert_tara", "tva"), r))
        out.append({"id": r["id"], "eticheta": _et.factura_din_rand(r) or "factura fără număr", "tara": r["tert_tara"], "tva": str(r["tva"] or 0)})
    return out


def blocaj_rapoarte_z(cur, schema, tip, an, luna, trim):
    """[17.5-W, AC184] `blocaj_rapoarte_z_din` pentru D300 / D394 pe perioada declarației, ACUM din baza de date (nu din ce s-a înghețat la
    intrarea în coadă, ca la 329), pe fereastra decontului (`fereastra_decontului`). Alt tip, sau firmă fără tip_decont -> None.
    [17.5-Q7, FISC.2] la D300 și facturile scoase din rd.9 (`cu_facturi_excluse`): pasul 2, intrarea în coadă, rândul din «De depus» și depunerea
    citesc același refuz."""
    if (tip or "").lower() not in TIPURI_RAPOARTE_Z:
        return None
    fer = fereastra_decontului(cur, schema, an, luna, trim)
    if not fer:
        return None
    blocaj = blocaj_rapoarte_z_din(rapoarte_z_in_ciorna(cur, schema, *fer), tip.lower())
    if (tip or "").lower() == "d300":
        blocaj = cu_facturi_excluse(blocaj, facturi_straine_cota_interna(cur, schema, *fer))
    return blocaj


def blocaj_declaratie(cur, schema, tip, an, luna, trim, surse=None):
    """[lotul 10, 436] `blocaj_note_nevalidate` pentru declarația `tip` pe perioada ei, ACUM: fereastra din `surse` (`_surse` al elementului
    din coadă) sau din perioadă (`fereastra_perioadei`, aceeași definiție), notele din `nevalidate_acum`. Tipurile care nu sunt calculate
    din evidență -> None fără citire. Pasul 2 din Declarații (`uc_declaratii`) și depunerea (`refuz_note_nevalidate`) o cheamă."""
    refuz_z = blocaj_rapoarte_z(cur, schema, tip, an, luna, trim)   # [17.5-W, AC184] înaintea ieșirii timpurii: D300 / D394 nu sunt «din evidență»
    if refuz_z or tip not in DECLARATII_DIN_EVIDENTA:
        return refuz_z
    s = surse or {}
    de_la, pana_la = (s["de_la"], s["pana_la"]) if s.get("de_la") else fereastra_perioadei(cur, schema, tip, an, luna, trim)
    note, _f, _nev = nevalidate_acum(cur, schema, tip, de_la, pana_la)
    return blocaj_note_nevalidate(tip, note)


def refuz_note_nevalidate(cur, tenant_id, tip, payload):
    """[lotul 10, 436] `blocaj_declaratie` pentru un element din coadă (firma lui, perioada și fereastra din payload)."""
    if tip not in DECLARATII_DIN_EVIDENTA and (tip or "").lower() not in TIPURI_RAPOARTE_Z:   # [17.5-W] D300 / D394: refuzul rapoartelor Z
        return None
    schema = schema_firmei(cur, tenant_id)
    p = payload or {}
    return blocaj_declaratie(cur, schema, tip, p.get("_an"), p.get("_luna"), p.get("_trim"), p.get("_surse")) if schema else None


def stari_note_numite(cur, schema, ids):
    """{nota_id: stare} pentru notele numite la intrarea în coadă (o notă ștearsă lipsește)."""
    ids = [int(i) for i in ids or []]
    if not ids:
        return {}
    cur.execute("SELECT id, status FROM " + _q(schema) + "inregistrari WHERE id = ANY(%s)", (ids,))
    return {r[0]: r[1] for r in (tuple(x.values()) if isinstance(x, dict) else x for x in cur.fetchall())}


def schema_firmei(cur, tenant_id):
    cur.execute("SELECT schema_name FROM public.tenants WHERE id = %s", (tenant_id,))
    r = cur.fetchone()
    return (list(r.values())[0] if isinstance(r, dict) else r[0]) if r else None


def element_declaratie(cur, coada_id):
    """(cabinet_id, tenant_id, tip, stare, payload) al elementului, sau None."""
    cur.execute("SELECT cabinet_id, tenant_id, tip, stare, payload, fel FROM public.declaratii_coada WHERE id = %s", (coada_id,))
    r = cur.fetchone()
    return (tuple(r.values()) if isinstance(r, dict) else tuple(r)) if r else None


def element_activ(cur, tenant_id, tip, perioada):
    """(id, stare, an, luna, trim, pregatit_de) — elementul activ al (firmă, declarație, termen), sau None."""
    cur.execute("SELECT c.id, c.stare, (c.payload->>'_an')::int AS an, (c.payload->>'_luna')::int AS luna, (c.payload->>'_trim')::int AS trim, "
                "COALESCE(u.nume, u.email) AS pregatit_de FROM public.declaratii_coada c LEFT JOIN public.users u ON u.id = c.creat_de_id "
                "WHERE c.tenant_id = %s AND c.tip = %s AND c.perioada = %s AND c.stare = ANY(%s)", (tenant_id, tip, perioada,
                                                                                                  list(STARI_ACTIVE)))
    r = cur.fetchone()
    return (tuple(r.values()) if isinstance(r, dict) else tuple(r)) if r else None


def inlocuieste(cur, coada_id, cabinet_id, uid, motiv):
    """Elementul activ (`la_senior` / `aprobata`) iese din coadă, înlocuit de declarația generată din nou. Întoarce True dacă a ieșit."""
    cur.execute("UPDATE public.declaratii_coada SET stare = 'respinsa', motiv_respingere = %s, respins_de = %s, respins_de_id = %s, "
                "respins_la = now() "
                "WHERE id = %s AND cabinet_id = %s AND stare = ANY(%s) AND fel IS DISTINCT FROM 'nota'",
                (motiv, str(uid), int(uid), coada_id, cabinet_id, list(STARI_ACTIVE)))
    return cur.rowcount == 1


#: [C194] motivul „depășită” când s-au schimbat datele salariaților (`amprenta_salarii`), nu documentele perioadei
MOTIV_SALARII_SCHIMBATE = ("după generare s-au schimbat datele salariaților lunii (fișa unui salariat, salariul, un concediu medical, o "
                           "suspendare, pontajul, elementele variabile sau tichetele)")


def depasire(cur, schema, payload, tip):
    """None dacă datele-sursă ale declarației `tip` sunt cele de la generare; altfel {mesaj, note_validate} — DEPĂȘITĂ. Fail-closed: o
    declarație intrată în coadă fără amprentă (înainte de 17.10.2026) nu se poate confrunta, deci e depășită; la fel [C194] o declarație
    din `DECLARATII_DIN_SALARII` intrată fără `amprenta_salarii` (înainte de 25.10.2026)."""
    from core import afirmatii as _af
    s = (payload or {}).get("_surse")
    if not s or (tip in DECLARATII_DIN_SALARII and not s.get("amprenta_salarii")):
        _m = ("Declarația a intrat în coadă înainte ca aplicația să-i păstreze datele-sursă, deci nu se poate ști dacă cifrele ei mai sunt "
              "cele din evidență. Generează-o din nou.")
        return dict(_af.afirmatie("verificare_rupta", "declaratie_depasita", _m, eroare="declarația nu păstrează documentele din care s-a generat",
                                  mesaj=_m, note_validate=[]))
    if amprenta_surse(cur, schema, s["de_la"], s["pana_la"]) == s["amprenta"]:
        if tip not in DECLARATII_DIN_SALARII or amprenta_salarii(cur, schema, s["de_la"], s["pana_la"]) == s["amprenta_salarii"]:
            return None
        _m = "Declarația e depășită: %s. Cifrele ei nu mai sunt cele din evidență; generează-o din nou." % MOTIV_SALARII_SCHIMBATE
        return dict(_af.afirmatie("contradictie", "declaratie_depasita", _m, mesaj=_m, note_validate=[],
                                  sursele=["datele salariaților lunii %s – %s la generare (amprenta %s)" % (
                                      s["de_la"], s["pana_la"], s["amprenta_salarii"]), "datele salariaților lunii acum, în evidență"]))
    numite = [n for n in (s.get("note") or [])]
    stari = stari_note_numite(cur, schema, [n["nota_id"] for n in numite])
    validate = [n for n in numite if stari.get(n["nota_id"]) == "validata"]
    motiv = ("după generare s-a validat %s" % ", ".join(n["eticheta"] for n in validate) if validate
             else "după generare s-au schimbat documentele perioadei (o notă validată, respinsă sau nouă, o factură nouă sau modificată)")
    _m = "Declarația e depășită: %s. Cifrele ei nu mai sunt cele din evidență; generează-o din nou." % motiv
    return dict(_af.afirmatie("contradictie", "declaratie_depasita", _m, mesaj=_m, note_validate=validate,
                              sursele=["documentele perioadei %s – %s la generare (amprenta %s)" % (s["de_la"], s["pana_la"], s["amprenta"]),
                                       "documentele perioadei acum, în evidență"]))


def depasire_element(cur, coada_id):
    """[323, 18.10.2026] `depasire` pentru un element din coadă (declarația activă), citit după id; None dacă nu e activă sau nu e
    depășită. Fereastra conținutului o arată (cuvântul „depășită” lipsea din ea)."""
    cur.execute("SELECT t.schema_name, c.payload->'_surse', c.stare, c.tip FROM public.declaratii_coada c JOIN public.tenants t ON t.id = c.tenant_id "
                "WHERE c.id = %s AND c.fel IS DISTINCT FROM 'nota'", (coada_id,))
    r = cur.fetchone()
    r = tuple(r.values()) if isinstance(r, dict) else r
    if not r or r[2] not in STARI_ACTIVE:
        return None
    return depasire(cur, r[0], {"_surse": r[1]}, r[3])


def refuz_depasita(cur, coada_id):
    """{ok: False, cod: DEPASITA, mesaj, coada_id} dacă declarația activă din coadă e depășită (`depasire`), altfel None."""
    el = element_declaratie(cur, coada_id)
    if not el or el[5] == "nota" or el[3] not in STARI_ACTIVE:
        return None
    schema = schema_firmei(cur, el[1])
    dep = depasire(cur, schema, el[4], el[2]) if schema else None
    return {"ok": False, "cod": "DEPASITA", "mesaj": dep["mesaj"], "coada_id": coada_id} if dep else None
