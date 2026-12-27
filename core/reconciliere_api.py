# -*- coding: utf-8 -*-
"""Reconciliere bancară — strat API (tipar stat_plata_api: funcții conn+schema).

Motorul de matching e în core/reconciliere.py (pur, testat)."""
# [E2b, 15.09.2026] Tranzactia e a APELANTULUI: `db.get_conn` comite la iesirea din bloc, iar un
# `commit` aici ar taia tranzactia lui in doua (P4). Depozitul primeste conexiunea si scrie; nu
# deschide, nu comite.
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from psycopg2.extras import RealDictCursor
from core import chei_unice
from core import afirmatii as _af
from core import reconciliere as _m
from core.unde import Unde as _Unde
from core.common import cate as _cate
from core.pdf_util import serie_nr as _serie_nr   # [17.5-Z17, AC845.1] seria și numărul, o singură dată (sursa unică a afișării)

CONT_CLIENTI, CONT_FURNIZORI = "4111", "401"


def _data_iso(v):
    """z.l.aaaa / zz.ll.aa (cu . / -) -> aaaa-ll-zz; lasă neschimbat ce e deja ISO / date. [16.10.2026, 277] Înainte numai forma de
    exact 10 caractere cu punct: `1.8.2026` ajungea la Postgres așa cum era, care o citea lună-zi (DateStyle MDY) — 8 ianuarie."""
    import re
    m = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{2}|\d{4})", v.strip()) if isinstance(v, str) else None
    if m:
        z, l, a = m.groups()
        return "%s-%02d-%02d" % (a if len(a) == 4 else "20" + a, int(l), int(z))
    return v


def _text_cheie(v):
    """Referința / descrierea în cheia mișcării: fără spațiile în plus, fără deosebire de majuscule."""
    return " ".join(str(v or "").split()).lower()


def cheie_miscare(data, suma, tip, cont, referinta, descriere):
    """[16.10.2026, lotul 6 pct.1a, 277, verbatim în DECIZII] „o linie e duplicat numai dacă aceeași mișcare (dată, sumă, sens,
    referință/descriere, cont) există deja.” Contul necunoscut (extrasele în tabel, liniile de dinainte) rămâne `None` și nu se
    socotește egal cu un cont cunoscut."""
    return (str(data), Decimal(str(suma)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), tip, (cont or "").strip() or None,
            _text_cheie(referinta), _text_cheie(descriere))


def _cont_banca(valuta):
    return "5124" if valuta else "5121"


def probabil_aceeasi_miscare(noua, veche):
    """PURĂ. [lotul 12, deficiența 479 (grav), Costin: „Linie dublă importată; notă 5121=5121 propusă”] Limita declarată la 277 (DECIZII
    „Lotul 6, comanda 1”): „aceeași mișcare venită o dată din tabel (fără cont) și o dată din MT940 (cu cont) nu se recunoaște ca aceeași”
    — linia se adăuga a doua oară și se propunea la contat. `noua` / `veche` = {data, suma, tip, cont}. Aceeași dată, sumă și sens, iar
    contul e cunoscut pe EXACT una din ele (extrasul în tabel nu-l are) -> probabil aceeași mișcare. Regula lui 277 rămâne neatinsă: cu
    contul cunoscut pe amândouă (egal sau nu) ori necunoscut pe amândouă, numai cheia întreagă (`cheie_miscare`) hotărăște."""
    def _c(x):
        return (x.get("cont") or "").strip() or None
    if (str(noua["data"]), noua["tip"]) != (str(veche["data"]), veche["tip"]):
        return False
    if Decimal(str(noua["suma"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) != \
            Decimal(str(veche["suma"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
        return False
    return (_c(noua) is None) != (_c(veche) is None)


def motiv_dublura(veche):
    """Textul de pe rândul liniei puse deoparte (479): ce linie pare, de unde și ce poate face contabilul."""
    from core import pdf_util as _pu
    fis = (" din «%s»" % veche["fisier_sursa"]) if veche.get("fisier_sursa") else ""
    return ("pare aceeași mișcare ca linia din %s importată deja%s (aceeași dată, sumă și sens; un extras are contul băncii, celălalt nu): "
            "n-am pus-o la contat, ca să nu se înregistreze de două ori. Dacă e altă mișcare, apasă «readu»."
            % (_pu.data_ro(veche["data"]), fis))


def facturi_deschise(conn, schema, cu_asteptare=False, la_data=None, raport=False):
    """Facturi cu sold > 0. Sold = total_lei(±total) - sume decontate prin
    inregistrari legate cu factura_id (credit 4111 la emise / debit 401 la primite).
    [17.10.2026, lotul 6, 278] Nota unei chitanțe de dinainte de 278 n-are `factura_id` (atunci nu se punea), iar o notă validată nu se
    mai modifică (`regula_nota`) — legătura ei cu factura se citește din chitanța neanulată (`chitante.inregistrare_id` ->
    `chitante.factura_id`), ca la `jurnal_api`. Fără ea, factura încasată cu chitanță rămânea „deschisă” la reconcilierea bancară.
    [lotul 10, 428, decizia Costin „Construiesc acum”] „fiecare compensare stinge cele două facturi”: nota compensării (401 = 4111, fără
    `factura_id`) stinge ambele facturi prin `compensari` (`compensari_api.nota_de_compensare`) — altfel banca și casa ar mai încasa o dată
    partea compensată."""
    from core import compensari_api as _cz, nomenclator_status_factura as _nsf
    from core import facturi as _fc_tp   # [lotul 13, 546] totalul de plată: factura primită cu taxare inversă, fără TVA-ul beneficiarului
    stinge = _cz.nota_stinge_factura("i", "f.id", f"{schema}.")   # [lotul 12, C153] condiția unică: nota legată, chitanța veche, compensarea
    pana = " AND i.data <= %(zi)s" if la_data is not None else ""
    if raport:
        pana += " AND i.status='validata'"
    filtre = {"zi": la_data, "client": CONT_CLIENTI, "furnizor": CONT_FURNIZORI}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""
            SELECT f.id, f.tert_cui, f.tert_nume, f.directie, f.data_emitere, f.data_scadenta, f.tip, f.serie, f.numar, f.moneda,
                   -- [17.5-K57, AC799] contul datoriei / creanței documentului: 404 la factura de imobilizări (nota ei), altfel 401 / 4111
                   CASE WHEN f.directie = 'emisa' THEN '4111'
                        WHEN EXISTS (SELECT 1 FROM {schema}.inregistrari i4 JOIN {schema}.inregistrari_linii l4 ON l4.inregistrare_id = i4.id
                                      WHERE i4.factura_id = f.id AND i4.sursa = 'facturi' AND l4.cont_credit = '404') THEN '404'
                        ELSE '401' END AS cont_tert,
                   {_fc_tp.SQL_TOTAL_DE_PLATA_LEI.format(a='f')} AS total,
                   COALESCE((SELECT SUM(l.suma)
                             FROM {schema}.inregistrari i
                             JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                             WHERE {stinge} {pana}
                               AND ((f.directie='emisa'   AND l.cont_credit=%(client)s)
                                 OR (f.directie='primita' AND l.cont_debit IN (%(furnizor)s, '404')))), 0) AS decontat,
                   (SELECT array_agg(DISTINCT i.id ORDER BY i.id)
                      FROM {schema}.inregistrari i
                      JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                     WHERE {stinge} {pana} AND i.status <> 'validata'
                       AND ((f.directie='emisa' AND l.cont_credit=%(client)s) OR (f.directie='primita' AND l.cont_debit IN (%(furnizor)s, '404')))) AS note_nevalidate,
                   COALESCE((SELECT SUM(l.suma)
                             FROM {schema}.inregistrari i
                             JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                             WHERE {stinge} {pana} AND i.status <> 'validata'
                               AND ((f.directie='emisa'   AND l.cont_credit=%(client)s)
                                 OR (f.directie='primita' AND l.cont_debit IN (%(furnizor)s, '404')))), 0) AS decontat_nevalidat,
                   COALESCE((SELECT SUM(COALESCE(st.total_lei, st.total))
                             FROM {schema}.facturi st
                             WHERE st.storno_din_id = f.id AND st.status<>'anulata'
                               {"AND st.data_emitere <= %(zi)s" if la_data is not None else ""}), 0) AS storno
            FROM {schema}.facturi f
            WHERE f.status NOT IN ('anulata','storno')
              AND f.storno_din_id IS NULL
              {"AND f.data_emitere <= %(zi)s" if la_data is not None else ""}
              AND {_nsf.clauza_tip_cu_incasare("f")}
              AND {_fc_tp.clauza_nu_din_bon("f")}
        """, filtre)   # [17.5-Q8, FISC.6 / F073] factura emisă pe bon fiscal e încasată la casa de marcat: nu se mai propune la alocare   # [lotul 12, C144] numai documentele cu încasare (nu proforme, avize)
        rez = []
        for r in cur.fetchall():
            sold = Decimal(r["total"] or 0) - Decimal(r["decontat"] or 0) + Decimal(r["storno"] or 0)
            if (sold != 0 if raport else sold > Decimal("0.01")):
                # [480] seria și numărul: potrivirea după numărul facturii scris în descrierea liniei (`reconciliere.facturi_dupa_numar`)
                rez.append({"id": r["id"], "tert_cui": r["tert_cui"], "tert_nume": r["tert_nume"],   # [17.5-Z4, AC872] numit la ambiguitate
                            "directie": r["directie"],
                            "data_emitere": r["data_emitere"], "sold": sold, "serie": r["serie"], "numar": r["numar"],
                            "data_scadenta": r["data_scadenta"], "preluata": r["tip"] == "preluata", "moneda": r["moneda"], "cont": r["cont_tert"]})
            elif cu_asteptare and sold + Decimal(r["decontat_nevalidat"] or 0) > Decimal("0.01"):
                # [deficiența 310] stinsă numai de o încasare / plată a cărei notă e încă la validare: nu e deschisă, dar se spune de ce
                rez.append({"id": r["id"], "tert_cui": r["tert_cui"], "directie": r["directie"], "data_emitere": r["data_emitere"],
                            "sold": sold, "in_asteptare": True, "note_nevalidate": list(r["note_nevalidate"] or []),
                            "sold_validat": sold + Decimal(r["decontat_nevalidat"] or 0)})
        return rez


def _cont_norm(v):
    return re.sub(r"\s+", "", str(v or "")).upper() or None


def cont_alta_firma(conn, schema, cont):
    """[lotul 12, deficiența C121 (găsită de pachetul migr): „extrasul altei firme intră fără întrebare”] Contul extrasului (MT940 `:25:`,
    IBAN-ul din antetul tabelului) față de contul bancar al firmei (Date firmă, IBAN). None când se potrivesc sau când unul din ele nu e
    cunoscut (nimic de comparat); altfel contradicția celor două conturi (`core/afirmatii.py`, cu ambele surse), cu `cod`, `mesaj`,
    `intrebare`, `cont_extras`, `cont_firma` pentru ecran — importul nu scrie nimic până nu confirmă contabilul (aceeași formă ca 599,
    firma din fișier la importurile de migrare)."""
    ce = _cont_norm(cont)
    with conn.cursor() as cur:
        cur.execute(f"SELECT iban FROM {schema}.firma_profil LIMIT 1")
        r = cur.fetchone()
    cf = _cont_norm(r[0] if r else None)
    if not ce or not cf or ce == cf:
        return None
    mesaj = ("Extrasul pare al altui cont: în el scrie contul %s, iar contul firmei (Date firmă) e %s. Verifică dacă ai încărcat "
             "extrasul firmei potrivite; liniile intră numai după ce confirmi." % (ce, cf))
    return _af.afirmatie("contradictie", "cont_extras", mesaj, sursele=["extrasul: contul %s" % ce, "Date firmă: IBAN %s" % cf],
                         cod=COD_CONT_ALTA_FIRMA, cont_extras=ce, cont_firma=cf, mesaj=mesaj,
                         intrebare="Liniile extrasului contului %s intră la această firmă. Confirmi că e extrasul ei?" % ce)


COD_CONT_ALTA_FIRMA = "EXTRAS_ALT_CONT"


def importa_extras(conn, schema, tranzactii, fisier="", continut=None, cont=None, cont_confirmat=False, cont_bancar=None):
    """Persistă liniile NOI ale extrasului + rulează matching-ul pe ele. Întoarce `{"linii": [noi], "deja": [găsite], "rezumat"}`.

    [16.10.2026, lotul 6 pct.1, 277 — PIVOT peste C5 (DECIZII „Lotul 6, comanda 1”)] Duplicatul e MIȘCAREA, nu fișierul:
    `cheie_miscare` (dată, sumă, sens, cont, referință, descriere). O linie e găsită deja numai dacă aceeași mișcare există în
    `extras_linii`, socotită cu multiplicitatea ei: două comisioane identice în același extras rămân două, iar la reimport amândouă
    se găsesc. Înainte, hash-ul fișierului întreg hotăra tot: un fișier cu aceiași octeți ca unul vechi era respins în întregime
    („Extras deja importat: 2 linii”, F1, 16.10 13:18), iar un extras care se suprapunea cu unul vechi îi dubla liniile.
    Importurile pe aceeași firmă se serializează (`pg_advisory_xact_lock`), ca un dublu-clic să nu insereze de două ori.
    `extras_import` rămâne registrul fișierelor (hash, nume, număr de linii), nu mai decide nimic.
    [17.5-K1, AC506 / AC527] `cont_bancar` = rândul din `conturi_bancare` (core/conturi_bancare.py) pe care intră extrasul: fiecare linie îl
    păstrează (`cont_bancar_id`), iar nota propusă se face pe analiticul lui (5121.02), nu pe sinteticul 5121. [AC507] soldul intermediar
    al liniei (extrasul ING) se păstrează în `alocari.sold_extras`.
    """
    import hashlib
    from core import repo_banca
    if not cont_confirmat:   # [C121] contul altei firme: nimic scris până la confirmarea contabilului
        alt = cont_alta_firma(conn, schema, cont)
        if alt:
            return {"linii": [], "deja": [], "cere_confirmare": alt,
                    "rezumat": {"total": len(tranzactii), "noi": 0, "deja": 0, "potrivite": 0, "fara_potrivire": 0}}
    linii = [{"suma": Decimal(str(abs(t.get("suma", 0)))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
              "tip": "incasare" if t.get("suma", 0) > 0 else "plata",
              "sens_invers": bool(t.get("sens_invers")), "cui": t.get("cui"), "descriere": t.get("detalii", ""),
              "referinta": (t.get("referinta") or "").strip() or None, "valuta": bool(t.get("valuta")),
              "data": _data_iso(t.get("data"))} for t in tranzactii]
    cb_id, cb_cont = (cont_bancar or {}).get("id"), (cont_bancar or {}).get("cont")
    rezumat = {"total": len(tranzactii), "noi": 0, "deja": 0, "potrivite": 0, "fara_potrivire": 0}
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("extras_import:" + schema,))
        cur.execute(f"SELECT id, data, suma, tip, cont_extras, referinta, descriere, fisier_sursa FROM {schema}.extras_linii "
                    f"WHERE data = ANY(%s::date[]) ORDER BY id", (sorted({str(ln["data"]) for ln in linii}),))
        vechi = [{"id": r[0], "data": r[1], "suma": r[2], "tip": r[3], "cont": r[4], "fisier_sursa": r[7],
                  "cheie": cheie_miscare(*r[1:7])} for r in cur.fetchall()]
        folosite = set()   # liniile vechi găsite deja (o linie veche răspunde pentru o singură linie nouă: multiplicitatea)
        noi, deja = [], []
        for t, ln in zip(tranzactii, linii):
            k = cheie_miscare(ln["data"], ln["suma"], ln["tip"], cont, ln["referinta"], ln["descriere"])
            v = next((x for x in vechi if x["id"] not in folosite and x["cheie"] == k), None)
            if v is not None:
                folosite.add(v["id"])
                deja.append({"data": str(ln["data"]), "suma": str(ln["suma"]), "tip": ln["tip"], "descriere": ln["descriere"]})
            else:
                noi.append((t, ln))
        # [479] a doua trecere, după ce cheia întreagă și-a luat liniile: mișcarea venită din alt format (tabel <-> MT940) se adaugă
        # VIZIBIL, dar deoparte („Ignorată”, cu motivul și «readu»), fără potrivire și fără notă propusă — nici pierdută, nici dublată
        dubluri = {}
        for i, (t, ln) in enumerate(noi):
            v = next((x for x in vechi if x["id"] not in folosite
                      and probabil_aceeasi_miscare(dict(ln, cont=cont), x)), None)
            if v is not None:
                folosite.add(v["id"])
                dubluri[i] = v
        probabile = [noi[i] for i in sorted(dubluri)]
        noi = [x for i, x in enumerate(noi) if i not in dubluri]
        rezumat["noi"], rezumat["deja"] = len(noi), len(deja)
        if probabile:   # [479] numai când există (forma rezumatului de până azi rămâne aceeași pentru importurile fără dubluri)
            rezumat["probabil_deja"] = len(probabile)
        if continut is not None:
            h = hashlib.sha256(continut if isinstance(continut, bytes)
                               else str(continut).encode("utf-8")).hexdigest()
            repo_banca.inregistreaza_import(cur, schema, h, fisier, len(tranzactii))
        tranzactii = [t for t, _ln in noi]
        linii = [ln for _t, ln in noi]
        rezultate = _m.potriveste_extras(linii, facturi_deschise(conn, schema)) if linii else []
        asociati = None
        out = []
        for t, ln, rez in zip(tranzactii, linii, rezultate):
            if t.get("tip") == "imprumut" and not t.get("nota"):   # [AC509] creditorul identificat: asociatul numit în descriere
                if asociati is None:
                    cur.execute(f"SELECT nume, cnp FROM {schema}.asociati WHERE coalesce(btrim(nume), '') <> '' ORDER BY id")
                    asociati = cur.fetchall()
                a = asociat_in_descriere(asociati, ln["descriere"])
                if a:
                    banca_ = cb_cont or _cont_banca(t.get("valuta"))
                    t["nota"] = ({"debit": banca_, "credit": "4551"} if ln["tip"] == "incasare" else {"debit": "4551", "credit": banca_})
                    t["nota"].update(suma=str(ln["suma"]), partener_nume=a[0], partener_cui=a[1])
                    t["sigur"], t["cere"] = True, None
            np_ = t.get("nota")
            if np_ and cb_cont:   # [AC527] nota pe analiticul contului bancar al extrasului
                for k in ("debit", "credit"):
                    if str(np_.get(k) or "") in ("5121", "5124"):
                        np_[k] = cb_cont
            if np_ is not None:
                np_["sigur"] = bool(t.get("sigur", True))
            elif t.get("cere"):
                t["nota"] = {"sigur": False, "cere": t["cere"]}
            if t.get("destinatie_taxe"):
                t["nota"]["destinatie_taxe"] = t["destinatie_taxe"]
            # [P8] `rez` E DEJA o afirmatie tipata (potriveste_linie); se duce mai departe intreaga,
            # nu se re-extrage `motiv` - altfel ar exista doua surse ale aceluiasi text.
            aloc = dict(rez, status_match=rez["status"],
                        alocari=[{"factura_id": a["factura_id"], "suma": str(a["suma"])}
                                 for a in rez["alocari"]])
            aloc.pop("status", None)
            # ai_sugestie_v1: linie fara facturi -> sugestie din istoricul invatat. [05.10.2026] Condiția veche cerea „fără
            # notă”, dar `banca.regula_cont` pune mereu una (client/furnizor PRESUPUS din sens) -> ramura nu rula niciodată.
            # Acum rulează când tipul NU s-a recunoscut din descriere; un tip recunoscut (comision, TVA…) rămâne al regulii.
            if rez["status"] == "rosu" and not t.get("tip_detectat"):
                try:
                    from core import ai_incredere as _ai
                    sug = _ai.sugestie(conn, schema, ln.get("descriere") or "")
                    # [479] o sugestie pe contul de trezorerie ar da nota 5121 = 5121: nu se propune (`ai_incredere.sugestie` le sare deja)
                    if sug and not _ai.e_trezorerie(sug["cont"]):
                        cont_banca = cb_cont or _cont_banca(t.get("valuta"))
                        if ln["tip"] == "plata":
                            t["nota"] = {"debit": sug["cont"], "credit": cont_banca}
                        else:
                            t["nota"] = {"debit": cont_banca, "credit": sug["cont"]}
                        aloc["incredere"] = sug["incredere"]
                        aloc["motiv"] = aloc["motiv"] + f"; sugestie învățată: {sug['cont']} ({sug['incredere']}, {_cate(sug['validari'], 'validare', 'validări')})"
                except Exception as _e:
                    from core import observare as _obs
                    _obs.esec_secundar("sugestie invatata la importul extrasului", _e)   # înghițit, dar nu tăcut
            if t.get("sold") is not None:   # [AC507] soldul intermediar de după linie, din extras
                aloc["sold_extras"] = str(t["sold"])
            if rez["status"] == "galben":
                rezumat["partiale"] = rezumat.get("partiale", 0) + 1
            status = "potrivit" if rez["status"] in ("verde", "galben") else "nou"
            rezumat["potrivite" if status == "potrivit" else "fara_potrivire"] += 1
            # [17.5-Q8, FINAL.1 / F011] dintre liniile fără potrivire pe o factură, cele cu nota propusă a unei operațiuni a băncii (comision 627 = 5121;
            # nicio parte pe 4111 / 401) se numără și separat, ca cipul ferestrei („· N operațiuni ale băncii”); cheia apare numai când există
            _np = t.get("nota") or {}
            if status == "nou" and _np.get("debit") and _np.get("credit") and not any(
                    str(_np.get(k) or "").startswith(("4111", "401")) for k in ("debit", "credit")):
                rezumat["operatiuni_banca"] = rezumat.get("operatiuni_banca", 0) + 1
            cur.execute(f"""
                INSERT INTO {schema}.extras_linii
                  (data, descriere, suma, valuta, tip, cui_detectat, status,
                   alocari, nota_propusa, fisier_sursa, cont_extras, referinta, cont_bancar_id)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
            """, (ln["data"], ln["descriere"], ln["suma"], bool(t.get("valuta")),
                  ln["tip"], ln["cui"], status, json.dumps(aloc),
                  json.dumps(t.get("nota"), default=str) if t.get("nota") else None, fisier,
                  (cont or "").strip() or None, ln["referinta"], cb_id))
            # [lotul 12, găsit la 479] câmpurile liniei DUPĂ afirmația potrivirii: afirmația are și ea o cheie „tip” („reconciliere extras”),
            # care suprascria sensul liniei (încasare / plată) în răspunsul importului
            out.append({**aloc, "id": cur.fetchone()[0], "data": str(ln["data"]),
                        "descriere": ln["descriere"], "suma": str(ln["suma"]),
                        "tip": ln["tip"], "cui": ln["cui"], "status": status})
        puse_deoparte = []
        for i in sorted(dubluri):
            t, ln = probabile.pop(0)
            v = dubluri[i]
            # afirmația potrivirii, ca la liniile de mai sus (`reconciliere.potriveste_linie`): aici, linia pare una importată deja
            aloc = dict(_af.afirmatie("fapt", "reconciliere extras", motiv_dublura(v),
                                      unde=_Unde("linie_extras", v["id"], "importată deja, suma %s" % ln["suma"]),
                                      temei_completitudine="liniile extraselor importate în aceeași zi, cu aceeași sumă și același "
                                                           "sens, iar contul băncii cunoscut pe exact una din ele"),   # `probabil_aceeasi_miscare`
                        status_match="rosu", alocari=[], dublura_de=v["id"])
            cur.execute(f"""
                INSERT INTO {schema}.extras_linii
                  (data, descriere, suma, valuta, tip, cui_detectat, status,
                   alocari, nota_propusa, fisier_sursa, cont_extras, referinta, cont_bancar_id)
                VALUES (%s,%s,%s,%s,%s,%s,'ignorat',%s,NULL,%s,%s,%s,%s) RETURNING id
            """, (ln["data"], ln["descriere"], ln["suma"], bool(t.get("valuta")), ln["tip"], ln["cui"], json.dumps(aloc), fisier,
                  (cont or "").strip() or None, ln["referinta"], cb_id))
            puse_deoparte.append({"id": cur.fetchone()[0], "data": str(ln["data"]), "suma": str(ln["suma"]), "tip": ln["tip"],
                                  "descriere": ln["descriere"], "dublura_de": v["id"]})
    rez_cb = {"cont_bancar": {k: cont_bancar.get(k) for k in ("id", "cont", "iban_mascat", "banca")}} if cont_bancar else {}
    return {"linii": out, "deja": deja, "probabil_deja": puse_deoparte, "rezumat": rezumat, **rez_cb}


def _fara_diacritice(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", str(s or "")) if not unicodedata.combining(c)).upper()


def asociat_in_descriere(asociati, descriere):
    """PURĂ. [17.5-K1, AC509] Asociatul firmei numit în descrierea liniei („Imprumut asociat Popescu Ion conform contract”): numele lui
    întreg (toate cuvintele, în orice ordine, fără diacritice) -> (nume, cnp); niciunul sau mai mulți -> None (creditorul nu e cert)."""
    text = set(re.findall(r"[A-Z0-9]+", _fara_diacritice(descriere)))
    gasiti = [(n, c) for n, c in asociati if set(re.findall(r"[A-Z0-9]+", _fara_diacritice(n))) <= text and len(str(n).split()) >= 2]
    return gasiti[0] if len(gasiti) == 1 else None


def compara_solduri(conn, schema, sold_initial, sold_final, cont=None):
    """[16.10.2026, lotul 6 pct.2b, 276] Soldurile din extras (MT940 `:60F:` / `:62F:`) față de contul băncii din contabilitate (5121, la
    valută 5124, cu analiticele) la aceeași zi: soldul de preluare + notele VALIDATE până la acea zi (`bilant_api.sold_la`). Liniile
    extrasului încă necontate apar ca diferență la soldul final — de-aia se arată amândouă. `None` la extrasele fără solduri (tabele).
    Contabilul vede `contabil = None` dacă ziua e dinaintea soldurilor de preluare (aplicația nu știe soldul de atunci)."""
    import datetime
    from psycopg2.extras import RealDictCursor as _RD
    from core import bilant_api as _ba
    if not (sold_initial or sold_final):
        return None
    valuta = (sold_initial or sold_final).get("valuta") or "RON"
    cont = cont or _cont_banca(valuta != "RON")   # [17.5-K1, AC507] analiticul ales al extrasului (5121.02), altfel sinteticul
    out = {"cont": cont, "valuta": valuta}
    with conn.cursor(cursor_factory=_RD) as cur:
        for nume, s in (("initial", sold_initial), ("final", sold_final)):
            if not s:
                out[nume] = None
                continue
            sl = _ba.sold_la(cur, schema, datetime.date.fromisoformat(s["data"]))
            contabil = (None if sl is None else
                        sum((d - c for k, (d, c) in sl.items() if k == cont or k.startswith(cont + ".")), Decimal("0")))
            extras = Decimal(str(s["suma"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            out[nume] = {"data": s["data"], "extras": str(extras), "contabil": None if contabil is None else str(contabil),
                         "diferenta": None if contabil is None else str(extras - contabil)}
    return out


#: [deficiența 309] motivele scrise la importul extrasului înainte de 7d718193 (engleză, fără diacritice) stau în `extras_linii.alocari`;
#: se spun ca acum, la citire — linia importată atunci nu se reimportă
_MOTIVE_VECHI = (("match exact pe o factura", "potrivire exactă pe o factură"), ("match exact pe ", "potrivire exactă pe "),
                 ("alocare partiala FIFO", "alocare parțială, pe facturile cele mai vechi întâi"), ("sugestie invatata", "sugestie învățată"))


def motiv_pe_romaneste(motiv):
    for vechi, nou in _MOTIVE_VECHI:
        motiv = motiv.replace(vechi, nou)
    return motiv


def stare_note_linie(ids, stari, coada):
    """PURĂ. [lotul 11, deficiența 457] Starea notelor unei linii contate, în forma rândului de Casă (`nota_status`, `stare_coada`,
    `motiv_respingere` — câmpurile pe care ecranul le citește cu o singură funcție, `stareNotaCasa`): `stari` = {id: status din Registrul
    jurnal}, `coada` = `coada_api.stari_note`. Toate validate -> `validata`; altfel `ciorna`, iar coada se spune NUMAI cum e: o notă
    respinsă -> `respinsa` (cu motivul); `la_senior` numai dacă TOATE nevalidatele sunt în coadă; altfel fără stare de coadă (ciornă
    netrimisă). None când linia n-are note."""
    ids = [i for i in ids or [] if i in stari]
    if not ids:
        return None
    nev = [i for i in ids if stari[i] != "validata"]
    if not nev:
        return {"nota_status": "validata", "stare_coada": None, "motiv_respingere": None, "nevalidate": 0}
    sc = [(coada.get(i) or {}).get("stare_coada") for i in nev]
    resp = [coada[i] for i in nev if (coada.get(i) or {}).get("stare_coada") == "respinsa"]
    st = "respinsa" if resp else ("la_senior" if all(s == "la_senior" for s in sc) else None)
    return {"nota_status": "ciorna", "stare_coada": st, "motiv_respingere": resp[0].get("motiv_respingere") if resp else None,
            "nevalidate": len(nev)}


def lista(conn, schema, status=None):
    """Liniile de extras cu detaliile facturilor alocate (pentru UI)."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # [17.5-Z2, AC818] proiecție explicită: rândul liniei pe care îl citește ecranul Bancă (toate câmpurile extrasului), plus contul băncii
        q = (f"SELECT l.id, l.data, l.descriere, l.suma, l.valuta, l.tip, l.cui_detectat, l.status, l.alocari, l.nota_propusa, "
             f"l.fisier_sursa, l.creat_la, l.cont_extras, l.referinta, l.cont_bancar_id, "
             f"c.cont_contabil AS cont_bancar, c.iban AS cont_bancar_iban FROM {schema}.extras_linii l "
             f"LEFT JOIN {schema}.conturi_bancare c ON c.id = l.cont_bancar_id")   # [17.5-K1, AC527] analiticul contului bancar al liniei
        # [05.10.2026, comanda Costin pct.8] liniile noi ale extrasului apar primele, nu sub cele vechi
        ordine = " ORDER BY l.data DESC, l.creat_la DESC, l.id DESC"
        if status:
            cur.execute(q + " WHERE l.status=%s" + ordine, (status,))
        else:
            cur.execute(q + ordine)
        linii = cur.fetchall()
        ids = set()
        for l in linii:
            for a in (l.get("alocari") or {}).get("alocari", []):
                if a.get("factura_id") is not None:   # [AC868] alocările decontării POS poartă nota (inregistrare_id), nu factura
                    ids.add(a["factura_id"])
        facturi = {}
        if ids:
            cur.execute(f"""SELECT id, numar, serie, data_emitere, tert_nume, tert_cui,
                            COALESCE(total_lei, total) AS total
                            FROM {schema}.facturi WHERE id = ANY(%s)""", (list(ids),))
            facturi = {f["id"]: f for f in cur.fetchall()}
        # [deficiența 309, comanda Costin 17.10.2026 7.2] „linia contată arată «Contat ✓» cât nota e încă la validare”: starea notelor
        # liniei (`alocari.inregistrari_ids`) se citește aici; ecranul nu spune „Contat ✓” până la validare
        note_ids = {i for l in linii for i in ((l.get("alocari") or {}).get("inregistrari_ids") or [])}
        stari, coada = {}, {}
        if note_ids:
            cur.execute(f"SELECT id, status FROM {schema}.inregistrari WHERE id = ANY(%s)", (list(note_ids),))
            stari = {r["id"]: r["status"] for r in cur.fetchall()}
            # [lotul 11, deficiența 457] „după contarea din bancă, rândul spune «la validare» deși nota e ciornă”: o notă nevalidată nu e
            # neapărat în coada de validare (nota scrisă de cine validează rămâne ciornă, n-o trimite nimeni). Starea din coadă se citește
            # (`coada_api.stari_note`, aceeași sursă ca Registrul jurnal și Casa), nu se presupune din „nevalidată”.
            from core import coada_api as _coada
            cur.execute("SELECT id FROM public.tenants WHERE schema_name = %s", (str(schema).strip('"'),))
            t = cur.fetchone()
            coada = _coada.stari_note(conn, t["id"], list(note_ids)) if t else {}
        # [17.5-Z2, AC779] nota ACTIVĂ a liniei contate cu o singură notă, citită din Registrul jurnal după legătura liniei (`inregistrari_ids`,
        # mutată de corecturi pe nota corectă): rândul băncii al notei. O corectură veche care n-a adus la zi `nota_contata` (scrisă înainte de
        # K55) se vede așa corect, fără rescrierea datelor
        unice = {ids[0] for ids in (((l.get("alocari") or {}).get("inregistrari_ids") or []) for l in linii if l["status"] == "contat")
                 if len(ids) == 1}
        activa = {}
        if unice:
            cur.execute(f"SELECT inregistrare_id, cont_debit, cont_credit FROM {schema}.inregistrari_linii WHERE inregistrare_id = ANY(%s) "
                        "ORDER BY id", (sorted(unice),))
            for r in cur.fetchall():
                if r["inregistrare_id"] not in activa and (str(r["cont_debit"]).startswith("512") or str(r["cont_credit"]).startswith("512")):
                    activa[r["inregistrare_id"]] = {"debit": r["cont_debit"], "credit": r["cont_credit"]}
        from core import conturi_bancare as _cbk
        _legate = _note_legate(cur, schema) if any(l["status"] == "nou" for l in linii) else set()
        _ctx = None
        from core import banca as _bk_taxe
        if any(l["status"] == "nou" for l in linii):
            from core import repo_banca as _rb
            _ctx = _rb.context_regula(cur, schema)
        for l in linii:
            if l["status"] == "nou":
                l["nota_propusa"] = propunere_la_zi(l, _ctx)   # [17.5-Z21, AC868.1] regulile de azi, și pe liniile importate mai demult
                # [AC861] nota deja înregistrată pe care o acoperă linia; [AC868] notele raportului Z ale decontării POS
                l["note_existente"] = note_existente(cur, schema, l, _legate)
                np_ = l.get("nota_propusa") or {}
                l["imparte_taxe"] = l["tip"] == "plata" and np_.get("cere") == _bk_taxe.CERE_DETALIUL_TAXELOR   # [AC971.1]
                if l["tip"] == "incasare" and str(np_.get("credit") or "").split(".")[0] == "5125":
                    l["note_pos"] = note_pos(cur, schema, l, _legate)
            _ids = (l.get("alocari") or {}).get("inregistrari_ids") or []
            l["nota_activa"] = activa.get(_ids[0]) if l["status"] == "contat" and len(_ids) == 1 else None
            l["suma"] = str(l["suma"])
            l["data"] = str(l["data"])
            l["creat_la"] = str(l["creat_la"])
            l["cont_bancar_iban"] = _cbk.iban_mascat(l.get("cont_bancar_iban")) if l.get("cont_bancar_iban") else None
            ids_l = (l.get("alocari") or {}).get("inregistrari_ids") or []
            l["note_de_validat"] = sum(1 for i in ids_l if stari.get(i) not in (None, "validata"))
            l["nota_stare"] = stare_note_linie(ids_l, stari, coada)
            al = l.get("alocari") or {}
            if al.get("motiv"):
                al["motiv"] = motiv_pe_romaneste(al["motiv"])
            for a in (l.get("alocari") or {}).get("alocari", []):
                f = facturi.get(a.get("factura_id"))
                if f:
                    a["factura"] = {"numar": f["numar"], "serie": f["serie"],
                                    "data": str(f["data_emitere"]),
                                    "tert": f["tert_nume"], "total": str(f["total"])}
        return linii


def _partener_facturii(cur, schema, factura_id):
    cur.execute(f"SELECT tert_cui, tert_nume FROM {schema}.facturi WHERE id = %s", (factura_id,))
    r = cur.fetchone()
    return (r["tert_cui"], r["tert_nume"]) if r else (None, None)


def _cont_corespondent(np_, tip):
    return str(np_.get("debit") if tip == "plata" else np_.get("credit") or "")


def nota_aleasa(conn, schema, l, cont=None, partener=None):
    """[17.5-K1, AC525 / AC526 / AC509] Nota unei linii fără facturi: contul corespondent ales de contabil (sau cel propus, când propunerea e
    sigură) pe sensul liniei, cu analiticul contului bancar al extrasului, și partenerul (cerut la 401 / 4111 / 4551 / 542: analiticul se
    închide pe partener, pe asociat sau pe titularul cardului). -> (nota, None) sau (None, motivul refuzului)."""
    from core import banca as _bk, cont_valid as _cv
    banca = l.get("cont_bancar") or _cont_banca(l["valuta"])
    np_ = dict(l.get("nota_propusa") or {})
    if cont not in (None, ""):
        cont = _cv.normalizeaza(cont)
        if not re.fullmatch(r"[0-9]{3,4}(\.[0-9A-Za-z]{1,8})*", cont):
            return None, "Contul corespondent „%s” nu e un simbol de cont (de exemplu 627, 581, 4551)." % cont
        if cont.split(".")[0] in ("5121", "5124", "5125") or cont == banca:
            return None, "Contul corespondent nu poate fi tot un cont de bancă (%s): pentru transferul între conturile proprii alege 581." % cont
        if not _cv.exista(conn, schema, cont) and not _cv.exista(conn, schema, cont.split(".")[0]):
            return None, "Contul %s nu e în planul de conturi al firmei." % cont
        np_ = ({"debit": cont, "credit": banca} if l["tip"] == "plata" else {"debit": banca, "credit": cont}) | {
            k: v for k, v in np_.items() if k in ("titular", "partener_cui", "partener_nume")}
    else:
        if np_.get("sigur") is False or not (np_.get("debit") and np_.get("credit")):
            return None, np_.get("cere") or "Alege contul corespondent al liniei: partenerul nu e cert (nicio factură potrivită)."
        for k in ("debit", "credit"):   # o propunere veche, pe sinteticul băncii, trece pe analiticul contului extrasului
            if str(np_.get(k)) in ("5121", "5124") and l.get("cont_bancar"):
                np_[k] = l["cont_bancar"]
    corespondent = _cont_corespondent(np_, l["tip"])
    if l["tip"] == "incasare" and corespondent.split(".")[0] == "419":
        return None, "Înregistrează avansul de la client cu documentul, destinația și cota de TVA a operațiunii. Alege tratamentul de avans pentru suma nestinsă."
    p = dict(partener or {})
    if not (p.get("cui") or p.get("nume")):
        if np_.get("partener_nume") or np_.get("partener_cui"):
            p = {"cui": np_.get("partener_cui"), "nume": np_.get("partener_nume")}
        elif corespondent.split(".")[0] == "542" and np_.get("titular"):
            p = {"cui": None, "nume": np_["titular"]}
    if corespondent.split(".")[0] in _bk.CU_PARTENER and not (p.get("cui") or p.get("nume")):
        ce = {"401": "furnizorul", "4111": "clientul", "4551": "asociatul care a împrumutat firma", "542": "titularul avansului (al cardului)"}
        return None, "Alege %s: pe contul %s analiticul se ține pe partener." % (ce.get(corespondent.split(".")[0], "partenerul"), corespondent)
    np_["partener_cui"], np_["partener_nume"] = (p.get("cui") or None), (p.get("nume") or None)
    return np_, None


def nota_taxe(l, repartizare):
    """PURĂ. [AC971.1] Plata taxelor pe salarii împărțită de contabil pe 4315 / 4316 / 444 / 436. -> (nota, None) sau (None, motivul)."""
    from core import banca as _bk, pdf_util as _pu
    if l["tip"] != "plata":
        return None, "Împărțirea pe contribuții și impozit e numai pentru plăți."
    if not isinstance(repartizare, dict) or set(repartizare) - set(_bk.CONTURI_TAXE_SALARII):
        return None, "Împarte plata numai pe conturile %s." % ", ".join(_bk.CONTURI_TAXE_SALARII)
    parti = {}
    for cont in _bk.CONTURI_TAXE_SALARII:
        scris = str(repartizare.get(cont) or "").strip()
        if not scris:
            continue
        try:
            suma = Decimal(scris)
        except ArithmeticError:
            suma = None
        if suma is None or not suma.is_finite() or suma < 0 or suma.normalize().as_tuple().exponent < -2:
            return None, "Suma de pe contul %s se scrie în lei, cu cel mult două zecimale." % cont
        if suma:
            parti[cont] = suma
    total, plata = sum(parti.values(), Decimal(0)), Decimal(str(l["suma"]))
    if total != plata:
        return None, "Sumele împărțite dau %s, iar plata e de %s: diferența e %s." % (
            _pu.bani(total, "lei"), _pu.bani(plata, "lei"), _pu.bani(abs(plata - total), "lei"))
    return {"debit": next(iter(parti)), "credit": l.get("cont_bancar") or _cont_banca(l["valuta"]), "suma": str(plata), "sigur": True,
            "repartizare_taxe": {k: str(v) for k, v in parti.items()}}, None


def propunere_la_zi(l, context):
    """PURĂ. [17.5-Z21, AC868.1] Propunerea unei linii neconate, după regulile de azi: o linie importată înaintea unei reguli (decontarea POS pe
    5125, datoriile bugetare pe contul lor) păstra propunerea de la import („5121 = 542” la o decontare POS). Se înlocuiește numai când tipul se
    recunoaște din descriere (atunci regula hotărăște, nu istoricul învățat) și contul corespondent diferă; împrumutul rămâne cel identificat la
    import. Propunerea din bază nu se rescrie. -> nota propusă de folosit."""
    from core import banca as _bk
    veche = l.get("nota_propusa")
    if l.get("status") != "nou" or (l.get("alocari") or {}).get("alocari"):
        return veche
    # IBAN-ul propriu și identificarea creditorului sunt informații de la import.
    if _cont_corespondent(veche or {}, l["tip"]).split(".")[0] in ("581", "4551", "5191"):
        return veche
    destinatie = (veche or {}).get("destinatie_taxe")
    if not destinatie and (veche or {}).get("repartizare_taxe"):
        destinatie = "cam" if set(veche["repartizare_taxe"]) == {"436"} else "unic"
    r = _bk.regula_cont({"destinatie_taxe": destinatie, "data": l.get("data"), "sens": "debit" if l["tip"] == "plata" else "credit", "suma": l["suma"], "descriere": l.get("descriere") or "",
                         "valuta": bool(l.get("valuta"))}, context)
    if r.get("tip") == "taxe_salarii":
        if not r.get("nota"):
            return {"sigur": False, "cere": r["cere"], "destinatie_taxe": r["destinatie_taxe"]}
        return dict(r["nota"], sigur=True, credit=l.get("cont_bancar") or r["nota"]["credit"], destinatie_taxe=r["destinatie_taxe"])
    if not r.get("tip_detectat") or r.get("tip") in ("imprumut", "transfer_intern"):
        return veche
    noua = r.get("nota")
    if not noua:
        return veche if veche and veche.get("sigur") is False else {"sigur": False, "cere": r.get("cere")}
    v = veche or {}
    if _cont_corespondent(v, l["tip"]).split(".")[0] == _cont_corespondent(noua, l["tip"]).split(".")[0]:
        return veche
    noua = dict(noua, sigur=bool(r.get("sigur", True)))
    if l.get("cont_bancar"):
        for k in ("debit", "credit"):
            if str(noua.get(k) or "") in ("5121", "5124"):
                noua[k] = l["cont_bancar"]
    return noua


def _linie_cu_cont(cur, schema, linie_id, blocheaza=False):
    # [17.5-Z2, AC818] proiecție explicită: rândul complet al liniei (îl citesc conteaza / corecteaza și ajutoarele lor), plus contul băncii
    cur.execute(f"""SELECT l.id, l.data, l.descriere, l.suma, l.valuta, l.tip, l.cui_detectat, l.status, l.alocari, l.nota_propusa,
                           l.fisier_sursa, l.creat_la, l.cont_extras, l.referinta, l.cont_bancar_id, c.cont_contabil AS cont_bancar
                    FROM {schema}.extras_linii l
                    LEFT JOIN {schema}.conturi_bancare c ON c.id = l.cont_bancar_id WHERE l.id = %s{" FOR UPDATE OF l" if blocheaza else ""}""",
                (linie_id,))
    l = cur.fetchone()
    if l and l["status"] == "nou":   # [17.5-Z21, AC868.1] aceeași propunere ca pe ecran
        from core import repo_banca as _rb
        l["nota_propusa"] = propunere_la_zi(l, _rb.context_regula(cur, schema))
    return l


@chei_unice.operatiune_atomica
def conteaza(conn, schema, linie_id, alocari=None, cont=None, partener=None, tratament_rest=None, cota_avans=None, nota_noua=False,
             repartizare=None):
    """Contează o linie: câte o înregistrare per factură alocată.
    incasare: 5121/5124 = 4111; plata: 401 = 5121/5124.
    alocari=None → folosește alocările din matching.
    [17.5-K1] contul băncii e analiticul contului bancar al extrasului (AC527, 5121.02); la facturi, partenerul notei e al facturii (AC526);
    fără facturi, `cont` = contul corespondent ales (AC525) și `partener` = {cui, nume} (AC526 / AC509), prin `nota_aleasa`.
    [17.5-K56, AC788 / AC794] O încasare nu se contează cu o parte nealocată: restul (toată suma, fără facturi) se tratează explicit —
    `tratament_rest="avans"` + `cota_avans` + `partener` = avans de la client (factura de avans, nota încasării, legătura: `avans_bancar`);
    fără alegere, refuz înaintea oricărei scrieri, iar linia rămâne necontată.
    [17.5-Z17, AC861.1] Fără facturi, o linie a cărei sumă are deja o notă în evidență (`note_existente`: Operațiuni speciale, nota manuală) nu
    scrie a doua notă: refuz care numește nota, linia rămâne «nou»; contabilul o asociază notei sau confirmă că e altă operațiune (`nota_noua`)."""
    from core import avans_bancar as _ab
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        if not l:
            return None
        if l["status"] == "contat":
            return {"eroare": "linia e deja contată"}
        aloc = alocari or (l.get("alocari") or {}).get("alocari", [])
        if tratament_rest not in (None, "") and tratament_rest not in _ab.TRATAMENTE_REST:
            return {"eroare": "Tratamentul restului „%s” nu e cunoscut: alege «Avans de la client»." % tratament_rest}
        rest = None
        if l["tip"] == "incasare" and (aloc or tratament_rest):
            rest = Decimal(str(l["suma"])) - sum((Decimal(str(a["suma"])) for a in aloc), Decimal(0))
            if tratament_rest == "avans":
                motiv = _ab.motiv_avans(conn, l, rest, cota_avans, partener, schema)
                if motiv:
                    return {"eroare": motiv}
            elif rest > 0:
                from core import pdf_util as _pu0
                return {"eroare": "Rămân %s lei din încasare nealocați facturilor (restul liniei): alege ce faci cu restul — de exemplu "
                                  "«Avans de la client» — înainte de contare. Linia rămâne necontată." % _pu0.bani(rest)}
        # [05.10.2026, comanda Costin pct.6] fiecare notă din extras poartă extrasul ca document justificativ
        from core import pdf_util as _pu
        doc = ("Extras bancar %s din %s" % (l["fisier_sursa"], _pu.data_ro(l["data"])) if l.get("fisier_sursa")
               else "Extras bancar din %s" % _pu.data_ro(l["data"]))
        if not aloc and tratament_rest == "avans":   # [AC794] toată încasarea e avans: factura de avans, nota încasării, legătura
            fid, nid = _ab.incaseaza_avans(conn, schema, l, rest, cota_avans, partener, doc, l.get("cont_bancar") or _cont_banca(l["valuta"]))
            cur.execute(f"UPDATE {schema}.extras_linii SET status='contat', alocari=%s WHERE id=%s",
                        (json.dumps({**(l.get("alocari") or {}), "alocari": [], "inregistrari_ids": [nid],
                                     "avans": {"factura_id": fid, "suma": str(rest)}}), linie_id))
            return {"inregistrari": [nid], "nota": "%s=4111" % (l.get("cont_bancar") or _cont_banca(l["valuta"])), "factura_avans": fid}
        if not aloc:
            if not nota_noua:
                existente = note_existente(cur, schema, l)
                if existente:
                    return {"eroare": refuz_nota_existenta(cur, schema, l, existente), "note_existente": existente}
            scris_de_contabil = repartizare is not None
            if scris_de_contabil:   # [AC971.1] detaliul ordinelor de plată
                np, motiv = nota_taxe(l, repartizare)
                cont = None
            else:
                np, motiv = nota_aleasa(conn, schema, l, cont, partener)
            if motiv:
                return {"eroare": motiv}
            if str(np["debit"]).split(".")[0] == str(np["credit"]).split(".")[0]:
                # [479] o notă cu același cont pe debit și pe credit nu mișcă nimic (propusă înainte de reparație: 5121 = 5121)
                return {"eroare": "Nota propusă are același cont pe debit și pe credit (%s = %s): nu înregistrează nimic. Alege facturile "
                                  "sau scrie nota în Registru jurnal." % (np["debit"], np["credit"])}
            cur.execute(f"""
                INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                VALUES (%s,%s,'banca','ciorna',%s) RETURNING id
            """, (l["data"], (l["descriere"] or "")[:200] or "operatiune bancara", doc))
            iid = cur.fetchone()["id"]
            repartizare = np.get("repartizare_taxe") if not cont else None   # propusă sau scrisă
            if repartizare:
                from core import banca, erori, ops_sold, repo_banca
                cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(schema+":taxe_salarii",))
                if sum(Decimal(v) for v in repartizare.values()) != l["suma"]:
                    raise erori.DateInvalide("Repartizarea obligațiilor nu corespunde sumei extrasului.")
                # propunerea automată stinge numai lunile precedente; împărțirea scrisă de contabil poate plăti și luna curentă (plata înainte de
                # termen, obișnuită în decembrie), până la soldul validat la data plății, fără ce au rezervat ciornele (`cere_sold`)
                datorii = None if scris_de_contabil else banca._datorii_precedente(repo_banca.context_regula(cur, schema), l["data"])
                for debit, valoare in repartizare.items():
                    if datorii is not None:
                        rezerve = ops_sold.ciorne_care_misca(cur, schema, debit, "debit")["sting"]
                        if Decimal(valoare) > datorii.get(debit, 0) - sum(s for _, s in rezerve):
                            raise erori.DateInvalide("Plata depășește datoria disponibilă pe contul %s din lunile precedente, după plăți și ciornele rezervate." % debit)
                    ops_sold.cere_sold(cur,schema,debit,l["data"],valoare,"creditor","Plata obligațiilor salariale",partener=None)   # bugetul, nu partenerul liniei
                    cur.execute(f"INSERT INTO {schema}.inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,%s,%s,%s)",
                                (iid,debit,np["credit"],valoare))
            else:
                cur.execute(f"""
                    INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (iid, np["debit"], np["credit"], Decimal(str(np.get("suma") or l["suma"])), np.get("partener_cui"), np.get("partener_nume")))
            cur.execute(f"UPDATE {schema}.extras_linii SET status='contat', alocari=%s WHERE id=%s",
                        (json.dumps({**(l.get("alocari") or {}), "inregistrari_ids": [iid],
                                     "nota_contata": {k: np.get(k) for k in ("debit", "credit", "partener_cui", "partener_nume")}}), linie_id))
            # [05.10.2026, comanda Costin pct.8] se OPREȘTE aici. Înainte cădea în ramura alocărilor: fără alocări nu
            # scria nimic, rescria `inregistrari_ids` cu [] (legătura notei pierdută) și răspundea cu nota din tipul
            # liniei („Nota 401=5121 — 0 înregistrări create”) deși se crease 627=5121.
            return {"inregistrari": [iid], "nota": "%s=%s" % (" + ".join(repartizare) if repartizare else np["debit"], np["credit"])}
        banca = l.get("cont_bancar") or _cont_banca(l["valuta"])
        debit, credit = (banca, CONT_CLIENTI) if l["tip"] == "incasare" else (CONT_FURNIZORI, banca)
        create = []
        conturi_plata = set()
        for a in aloc:
            if l["tip"] != "incasare":   # [17.5-K57, AC799] plata stinge datoria pe contul documentului: 404 la imobilizări, altfel 401
                debit = cont_furnizor_factura(cur, schema, a["factura_id"])
                conturi_plata.add(debit)
            cur.execute(f"""
                INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                VALUES (%s,%s,%s,'banca','ciorna',%s) RETURNING id
            """, (l["data"], a["factura_id"],
                  (l["descriere"] or "")[:200] or "operatiune bancara", doc))
            iid = cur.fetchone()["id"]
            p_cui, p_nume = _partener_facturii(cur, schema, a["factura_id"])   # [17.5-K1, AC526] partenerul facturii stinse
            cur.execute(f"""
                INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (iid, debit, credit, Decimal(str(a["suma"])), p_cui, p_nume))
            # [lotul 10, deficiența 428] TVA la încasare: partea încasată / plătită trece 4428 -> 4427 (emisă, CF art.282 alin.(3), (8)) /
            # 4428 -> 4426 (primită, CF art.297 alin.(2)-(3)), pe regimul FACTURII la data ei — punctul unic, același cu casa. Înainte:
            # bifa firmei de azi, cota primei linii (o factură cu două cote ieșea greșit) și nimic pentru furnizorul în sistem.
            from core import tva_incasare as _tv
            for _deb, _cred, _tva in _tv.linii_la_incasare(cur, schema, a["factura_id"], a["suma"]):
                cur.execute(f"""INSERT INTO {schema}.inregistrari_linii
                                (inregistrare_id, cont_debit, cont_credit, suma)
                                VALUES (%s,%s,%s,%s)""", (iid, _deb, _cred, _tva))
            create.append(iid)
        avans = None
        if tratament_rest == "avans":   # [AC788] restul încasării, peste facturile alocate, devine avans de la client
            fid, nid = _ab.incaseaza_avans(conn, schema, l, rest, cota_avans, partener, doc, banca)
            create.append(nid)
            avans = {"factura_id": fid, "suma": str(rest)}
        cur.execute(f"UPDATE {schema}.extras_linii SET status='contat', alocari=%s WHERE id=%s",
                    (json.dumps({**(l.get("alocari") or {}),
                                 "alocari": [{"factura_id": a["factura_id"], "suma": str(a["suma"])}
                                             for a in aloc],
                                 "inregistrari_ids": create, **({"avans": avans} if avans else {})}), linie_id))
    nota = "; ".join("%s=%s" % (d, credit) for d in sorted(conturi_plata)) if len(conturi_plata) > 1 else f"{debit}={credit}"
    return {"inregistrari": create, "nota": nota, **({"factura_avans": avans["factura_id"]} if avans else {})}


def cont_furnizor_factura(cur, schema, factura_id):
    """[17.5-K57, AC799] Contul datoriei facturii primite: 404 când nota facturii o pune la „Furnizori de imobilizări”, altfel 401."""
    cur.execute(f"""SELECT 1 FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                     WHERE i.factura_id = %s AND i.sursa = 'facturi' AND l.cont_credit = '404' LIMIT 1""", (factura_id,))
    return "404" if cur.fetchone() else CONT_FURNIZORI


def _reclasificare_manuala(cur, schema, data, vechi, nou, suma, tenant_id=None):
    """[AC525] O notă manuală (nu din bancă) din aceeași lună care mută deja suma de pe contul propus pe cel ales (nou = vechi, sau invers):
    corectarea din bancă ar dubla-o. -> eticheta notei sau None.
    [17.5-K60, AC832] Nu se mai numără notele neutralizate documentat (`jurnal_api.note_neutralizate`): originalul cu stornarea lui validată
    și legată, stornarea însăși și perechea istorică original / inversă confirmată de contabil. Altă notă de aceeași sumă (alt partener, o
    inversă nelegată, o stornare doar propusă, a doua reclasificare egală) nu ridică garda."""
    from core import jurnal_api as _j
    neutre = _j.note_neutralizate(cur, schema, tenant_id) if tenant_id is not None else set()
    cur.execute(f"""SELECT i.id FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii x ON x.inregistrare_id = i.id
                    WHERE coalesce(i.sursa, '') <> 'banca' AND date_trunc('month', i.data) = date_trunc('month', %s::date)
                      AND x.suma = %s AND ((x.cont_debit = %s AND x.cont_credit = %s) OR (x.cont_debit = %s AND x.cont_credit = %s))
                      AND NOT (i.id = ANY(%s))
                    ORDER BY i.id LIMIT 1""", (data, suma, nou, vechi, vechi, nou, sorted(neutre)))
    r = cur.fetchone()
    if not r:
        return None
    cur.execute(f"SELECT {schema}.eticheta_nota(%s) AS e", (r["id"],))
    return cur.fetchone()["e"]


def corecteaza(conn, schema, tenant_id, linie_id, user_id, cont=None, partener=None):
    """[17.5-K1, AC525 / AC526] Corectarea din Bancă a notei unei linii contate: contul corespondent și / sau partenerul (sesizarea 3578/1–2:
    „notele create din extras nu se pot edita … se corectează numai din Bancă”; „notele 401 = 5121 din extras nu au partener”).
    Nota încă ciornă se modifică pe loc; nota validată nu se atinge (OMFP 1802/2014 pct. 69): se stornează și se scrie nota corectă, ambele
    cu documentul și suma ei, în luna ei (o lună închisă refuză). Fiecare corectare lasă urma în public.audit_log (cine, ce, de la ce la ce).
    Nu rescrie notele în bloc (o singură linie) și nu dublează o reclasificare manuală deja făcută. -> {inregistrari, mesaj} sau {eroare}."""
    from core import contare_facturi as _cf
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        if not l:
            return None
        ids = (l.get("alocari") or {}).get("inregistrari_ids") or []
        if l["status"] != "contat" or len(ids) != 1:
            return {"eroare": "Se corectează numai o linie contată, cu o singură notă." if l["status"] == "contat" else
                    "Linia nu e contată: alege contul la «Contează»."}
        nid = ids[0]
        cur.execute(f"SELECT id, data, status, descriere, document_ref, factura_id FROM {schema}.inregistrari WHERE id = %s", (nid,))
        n = cur.fetchone()
        if not n:
            return {"eroare": "Nota liniei nu mai există în Registrul jurnal."}
        if _cf.luna_blocata(cur, schema, n["data"]):
            return {"eroare": "Luna notei (%s) e închisă: nota nu se mai corectează direct. Redeschide luna, cu motiv, sau înregistrează "
                              "corectura în luna curentă." % n["data"].strftime("%m/%Y")}
        cur.execute(f"SELECT id, cont_debit, cont_credit, suma, partener_cui, partener_nume FROM {schema}.inregistrari_linii "
                    "WHERE inregistrare_id = %s ORDER BY id", (nid,))
        linii = cur.fetchall()
        banca = l.get("cont_bancar") or _cont_banca(l["valuta"])
        princ = next((x for x in linii if banca in (x["cont_debit"], x["cont_credit"]) or str(x["cont_debit"]).startswith("512")
                      or str(x["cont_credit"]).startswith("512")), None)
        if princ is None:
            return {"eroare": "Nota liniei nu are rândul băncii: se corectează în Registru jurnal."}
        e_plata = str(princ["cont_credit"]).startswith("512")
        vechi = princ["cont_debit"] if e_plata else princ["cont_credit"]
        nou = vechi if cont in (None, "") else str(cont).strip()
        p = dict(partener or {})
        if not (p.get("cui") or p.get("nume")):
            p = {"cui": princ["partener_cui"], "nume": princ["partener_nume"]}
        l2 = dict(l, nota_propusa={"debit": nou if e_plata else princ["cont_debit"], "credit": princ["cont_credit"] if e_plata else nou,
                                   "sigur": True}, tip="plata" if e_plata else "incasare")
        np_, motiv = nota_aleasa(conn, schema, l2, nou, p)
        if motiv:
            return {"eroare": motiv}
        if (nou, np_.get("partener_cui"), np_.get("partener_nume")) == (vechi, princ["partener_cui"], princ["partener_nume"]):
            return {"eroare": "Nimic de corectat: nota are deja contul %s și partenerul ales." % vechi}
        if nou != vechi:
            dubla = _reclasificare_manuala(cur, schema, n["data"], vechi, nou, princ["suma"], tenant_id)
            if dubla:
                from core import pdf_util as _pu   # [17.5-K62, AC908] suma în forma românească (1.234,50), ca peste tot în ecran
                return {"eroare": "Nota manuală %s mută deja %s lei de pe %s pe %s: corectarea din Bancă ar dubla reclasificarea. Păstrează "
                                  "nota manuală sau stornează-o întâi din Registrul jurnal (detaliul notei › Stornează, apoi validează "
                                  "stornarea); dacă ai scris deja de mână nota inversă, confirm-o acolo ca stornare a notei."
                                  % (dubla, _pu.bani(princ["suma"]), vechi, nou)}
        cd, cc = (np_["debit"], np_["credit"])
        if n["status"] != "validata":
            cur.execute(f"UPDATE {schema}.inregistrari_linii SET cont_debit = %s, cont_credit = %s, partener_cui = %s, partener_nume = %s "
                        "WHERE id = %s", (cd, cc, np_.get("partener_cui"), np_.get("partener_nume"), princ["id"]))
            create, fel = [nid], "nota_ciorna_modificata"
        else:
            create = []
            for sens, (deb, cred, pc, pn) in (("storno", (princ["cont_debit"], princ["cont_credit"], princ["partener_cui"], princ["partener_nume"])),
                                               ("corecta", (cd, cc, np_.get("partener_cui"), np_.get("partener_nume")))):
                cur.execute(f"""INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                                VALUES (%s,%s,%s,'banca','ciorna',%s) RETURNING id""",
                            (n["data"], n["factura_id"], ("Stornare: " if sens == "storno" else "Corectură: ") + (n["descriere"] or "")[:180],
                             n["document_ref"]))
                iid = cur.fetchone()["id"]
                cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                                VALUES (%s,%s,%s,%s,%s,%s)""", (iid, deb, cred, -princ["suma"] if sens == "storno" else princ["suma"], pc, pn))
                create.append(iid)
            fel = "nota_validata_stornata_si_corectata"
        cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                    (user_id, tenant_id, "corectura_nota_banca", "extras_linie", linie_id, json.dumps(dict(
                        fel=fel, nota=nid, note_noi=create, cont_vechi=vechi, cont_nou=nou, partener_vechi=[princ["partener_cui"], princ["partener_nume"]],
                        partener_nou=[np_.get("partener_cui"), np_.get("partener_nume")], suma=str(princ["suma"])), ensure_ascii=False)))
        al = dict(l.get("alocari") or {})
        al["inregistrari_ids"] = [create[-1]] if n["status"] == "validata" else ids
        al.setdefault("corecturi", []).append({"de_la": vechi, "la": nou, "note": create})
        # [17.5-K54, AC537] linia redeschisă arată nota salvată după corectare (contul și partenerul noi), nu pe cea de la contare
        al["nota_contata"] = {"debit": cd, "credit": cc, "partener_cui": np_.get("partener_cui"), "partener_nume": np_.get("partener_nume")}
        cur.execute(f"UPDATE {schema}.extras_linii SET alocari = %s WHERE id = %s", (json.dumps(al, default=str), linie_id))
    return {"inregistrari": create, "nota": "%s=%s" % (cd, cc),
            "mesaj": ("Nota a fost corectată pe %s = %s." % (cd, cc)) if fel == "nota_ciorna_modificata" else
            ("Nota validată a rămas neschimbată: s-au scris stornarea ei și nota corectă %s = %s, de validat." % (cd, cc))}


# ── [AC861] Încasarea / plata deja înregistrată printr-o notă (Operațiuni ONG, nota manuală) ─────────────────────────────────────────────
# Linia nouă a extrasului care corespunde unei note existente (același cont de bancă 512x pe latura încasării / plății, aceeași sumă, data în
# fereastra de 5 zile) nu se mai contează: se ASOCIAZĂ notei, fără o a doua notă. La mai multe note posibile contabilul alege. Legătura stă
# structurat în `extras_linii.alocari` (`inregistrari_ids`: exact nota aleasă), în aceeași tranzacție; reimportul nu o schimbă.
FEREASTRA_ASOCIERE_ZILE = 5


def _note_legate(cur, schema):
    cur.execute(f"SELECT alocari FROM {schema}.extras_linii WHERE alocari IS NOT NULL")
    out = set()
    for r in cur.fetchall():
        al = r["alocari"] if isinstance(r, dict) else r[0]
        for i in ((al or {}).get("inregistrari_ids") or []):
            try:
                out.add(int(i))
            except (TypeError, ValueError):
                pass
        for a in ((al or {}).get("alocari") or []):
            if isinstance(a, dict) and a.get("inregistrare_id") is not None:
                out.add(int(a["inregistrare_id"]))
    return out


def note_existente(cur, schema, l, legate=None):
    """[AC861] Notele existente (validate sau ciorne, nescrise din Bancă) pe care le poate acoperi linia `l` a extrasului: [{id, data,
    document, descriere, debit, credit, suma}]. Numai citire."""
    import datetime as _dtn
    legate = _note_legate(cur, schema) if legate is None else legate
    data = _dtn.date.fromisoformat(str(l["data"])[:10])
    latura = "l.cont_debit" if l["tip"] == "incasare" else "l.cont_credit"
    cur.execute(f"""SELECT i.id, i.data, i.document_ref, i.descriere, l.cont_debit, l.cont_credit, l.suma
                      FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                     WHERE split_part({latura}, '.', 1) IN ('5121', '5124') AND l.suma = %s AND i.data BETWEEN %s AND %s
                       AND COALESCE(i.sursa, '') <> 'banca' AND i.status IN ('validata', 'ciorna')
                     ORDER BY i.data, i.id""", (abs(Decimal(str(l["suma"]))), data - _dtn.timedelta(days=FEREASTRA_ASOCIERE_ZILE),
                                                 data + _dtn.timedelta(days=FEREASTRA_ASOCIERE_ZILE)))
    return [{"id": r["id"], "data": str(r["data"]), "document": r["document_ref"], "descriere": r["descriere"], "debit": r["cont_debit"],
             "credit": r["cont_credit"], "suma": str(r["suma"])} for r in cur.fetchall() if r["id"] not in legate]


def refuz_nota_existenta(cur, schema, l, existente):
    """[17.5-Z17, AC861.1] Refuzul contării unei linii a cărei sumă are deja nota (notele `existente`): numește nota cum o arată Registrul jurnal
    și spune cele două ieșiri. Nimic nu se scrie."""
    from core import eticheta_nota as _et
    from core import pdf_util as _pu
    n = existente[0]
    numita = "nota %s (%s = %s)" % (_et.nota(cur, schema, n["id"]) or "din " + _pu.data_ro(n["data"]), n["debit"], n["credit"])
    if len(existente) > 1:
        numita = "%d note; prima e %s" % (len(existente), numita)
    return ("Pentru suma de %s lei există deja în evidență %s: contarea ar dubla suma. Alege «Asociază nota existentă» sau, dacă e altă "
            "operațiune, «E altă operațiune, scrie nota». Linia rămâne necontată." % (_pu.bani(abs(Decimal(str(l["suma"])))), numita))


def asociaza_nota(conn, schema, tenant_id, linie_id, user_id, nota_id):
    """[AC861] Leagă linia nouă a extrasului de nota existentă aleasă, fără o a doua notă. -> {inregistrari: [], asociata, mesaj} / {eroare}."""
    try:
        nota_id = int(nota_id)
    except (TypeError, ValueError):
        return {"eroare": "Alege nota existentă din listă."}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        if not l:
            return None
        if l["status"] != "nou":
            return {"eroare": "Linia nu mai e nouă: a fost deja contată, asociată sau pusă deoparte."}
        cand = {c["id"]: c for c in note_existente(cur, schema, l)}
        if nota_id not in cand:
            return {"eroare": "Nota aleasă nu corespunde liniei (contul băncii, suma, data) sau e deja legată de altă linie de extras."}
        c = cand[nota_id]
        al = dict(l.get("alocari") or {})
        al["inregistrari_ids"] = [nota_id]
        al["asociata"] = {"nota_id": nota_id, "document": c["document"]}
        al["nota_contata"] = {"debit": c["debit"], "credit": c["credit"]}
        cur.execute(f"UPDATE {schema}.extras_linii SET status = 'contat', alocari = %s WHERE id = %s", (json.dumps(al, default=str), linie_id))
        cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                    (user_id, tenant_id, "asociere_nota_banca", "extras_linie", linie_id, json.dumps(dict(nota=nota_id), ensure_ascii=False)))
    return {"inregistrari": [], "asociata": nota_id,
            "mesaj": "Linia e asociată notei existente%s: nicio notă nouă." % ((" (" + c["document"] + ")") if c.get("document") else "")}


# ── [AC868] Decontarea POS: o linie a extrasului, împărțită între vânzări și bacșiș ─────────────────────────────────────────────────────────
# Încasarea decontării cardurilor (5121 = 5125) poate cuprinde și bacșișul încasat prin POS (5121 = 461, OMFP 1802/2014). Contabilul împarte suma
# liniei; totalul trebuie să fie exact suma extrasului (altfel refuz, nimic scris). Rezultatul: O singură notă cu două linii, legată de linia
# extrasului (`inregistrari_ids`) și, prin `alocari`, de notele anterioare ale raportului Z (rolul «vanzari» pe 5125, «bacsis» pe 461).
def note_pos(cur, schema, l, legate=None):
    """[AC868] Notele raportului Z de decontat: {"vanzari": [{id, suma, data}], "bacsis": [...]}, nelegate de alte linii de extras."""
    import datetime as _dtn
    legate = _note_legate(cur, schema) if legate is None else legate
    data = _dtn.date.fromisoformat(str(l["data"])[:10])
    out = {}
    for rol, deb, cre in (("vanzari", "5125", None), ("bacsis", "461", "462")):
        cur.execute(f"""SELECT i.id, i.data, l.suma FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii l ON l.inregistrare_id = i.id
                         WHERE split_part(l.cont_debit, '.', 1) = %s AND (%s::text IS NULL OR split_part(l.cont_credit, '.', 1) = %s)
                           AND i.data BETWEEN %s AND %s AND i.status IN ('validata', 'ciorna') ORDER BY i.data, i.id""",
                    (deb, cre, cre, data - _dtn.timedelta(days=31), data))
        out[rol] = [{"id": r["id"], "suma": str(r["suma"]), "data": str(r["data"])} for r in cur.fetchall() if r["id"] not in legate]
    return out


def decontare_pos(conn, schema, tenant_id, linie_id, user_id, vanzari, bacsis):
    """[AC868] -> {inregistrari, mesaj} / {eroare}. Totalul greșit se refuză înaintea oricărei scrieri."""
    from core import pdf_util as _pu
    try:
        v = Decimal(str(vanzari).replace(",", ".")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        b = Decimal(str(bacsis or 0).replace(",", ".")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:  # noqa: BLE001 — textul care nu e sumă
        return {"eroare": "Scrie suma vânzărilor și pe cea a bacșișului (în lei)."}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        if not l:
            return None
        if l["status"] != "nou" or l["tip"] != "incasare":
            return {"eroare": "Se împarte numai o încasare nouă a extrasului (decontarea POS)."}
        total = Decimal(str(l["suma"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if v < 0 or b < 0 or v + b != total:
            return {"eroare": "Suma împărțirii nu e suma extrasului: vânzări %s + bacșiș %s = %s lei, extrasul are %s lei (diferență %s lei). "
                              "Corectează sumele; nimic nu s-a scris." % (_pu.bani(v), _pu.bani(b), _pu.bani(v + b), _pu.bani(total),
                                                                          _pu.bani(total - v - b))}
        from core import contare_facturi as _cf
        if _cf.luna_blocata(cur, schema, l["data"]):
            return {"eroare": "Luna extrasului (%s) e blocată: redeschide-o, cu motiv, înainte de decontare." % str(l["data"])[:7]}
        cand = note_pos(cur, schema, l)
        def _nota_pentru(rol, suma):
            return next((c["id"] for c in cand.get(rol, []) if Decimal(c["suma"]) == suma), None)
        legaturi = []
        for rol, suma in (("vanzari", v), ("bacsis", b)):
            if suma == 0:
                continue
            nid = _nota_pentru(rol, suma)
            if nid is None:
                return {"eroare": "Nu găsesc nota raportului Z pentru %s de %s lei (%s): înregistrează întâi raportul Z, apoi decontarea."
                                  % ("vânzări" if rol == "vanzari" else "bacșiș", _pu.bani(suma),
                                     "5125 = 701/707" if rol == "vanzari" else "461 = 462")}
            legaturi.append({"inregistrare_id": nid, "suma": str(suma), "rol": rol})
        banca = l.get("cont_bancar") or _cont_banca(l["valuta"])
        doc = ("Extras bancar %s din %s" % (l["fisier_sursa"], _pu.data_ro(l["data"])) if l.get("fisier_sursa")
               else "Extras bancar din %s" % _pu.data_ro(l["data"]))
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                        VALUES (%s,%s,'banca','ciorna',%s) RETURNING id""",
                    (l["data"], ("Decontare POS: vânzări %s, bacșiș %s — %s" % (_pu.bani(v), _pu.bani(b), l["descriere"] or ""))[:200], doc))
        iid = cur.fetchone()["id"]
        for cont, suma in (("5125", v), ("461", b)):
            if suma:
                cur.execute(f"INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s,%s,%s,%s)",
                            (iid, banca, cont, suma))
        al = dict(l.get("alocari") or {})
        al.update({"inregistrari_ids": [iid], "alocari": legaturi, "decontare_pos": {"vanzari": str(v), "bacsis": str(b)},
                   "nota_contata": {"debit": banca, "credit": "5125"}})
        cur.execute(f"UPDATE {schema}.extras_linii SET status = 'contat', alocari = %s WHERE id = %s", (json.dumps(al, default=str), linie_id))
    return {"inregistrari": [iid], "nota": "%s=5125; %s=461" % (banca, banca),
            "mesaj": "Decontarea POS e contată: %s lei vânzări (5121 = 5125) și %s lei bacșiș (5121 = 461), o singură notă." % (_pu.bani(v), _pu.bani(b))}


# ── [AC845] Schimbarea facturii alocate unei încasări / plăți contate ───────────────────────────────────────────────────────────────────
# Contabilul a alocat linia altei facturi decât cea plătită (chiar cu același partener și pe același 4111 / 401). Corectarea mută alocarea și
# exigibilitatea TVA la încasare (4428) pe factura aleasă, în aceeași tranzacție: nota ciornă se corectează pe loc; nota validată nu se
# atinge (OMFP 1802/2014 pct. 69) — se scriu, validate, stornarea ei (legată de factura veche) și nota nouă (legată de factura aleasă).
# Luna blocată refuză fără nicio scriere; a doua cerere pentru aceeași factură nu mai scrie nimic.
def realoca_factura(conn, schema, tenant_id, linie_id, user_id, factura_id, poate_debloca=True):
    """-> {inregistrari, mesaj} sau {eroare, deja?}. `poate_debloca`: contul care cere are dreptul de a redeschide luna (administratorul
    cabinetului); altfel refuzul lunii blocate spune că luna o deblochează administratorul."""
    from core import contare_facturi as _cf, tva_incasare as _tv, jurnal_api as _j
    from core import pdf_util as _pu
    try:
        factura_id = int(factura_id)
    except (TypeError, ValueError):
        return {"eroare": "Alege factura căreia îi aparține încasarea."}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        if not l:
            return None
        al = dict(l.get("alocari") or {})
        aloc, ids = al.get("alocari") or [], al.get("inregistrari_ids") or []
        if l["status"] != "contat" or len(aloc) != 1 or len(ids) != 1:
            return {"eroare": "Factura se schimbă numai pe o linie contată pe o singură factură, cu o singură notă."}
        vechea, suma = int(aloc[0]["factura_id"]), Decimal(str(aloc[0]["suma"]))
        if factura_id == vechea:
            return {"eroare": "Linia e deja alocată acestei facturi: nimic de schimbat.", "deja": True}
        directie = "emisa" if l["tip"] == "incasare" else "primita"
        cur.execute(f"""SELECT id, serie, numar, tert_cui, tert_nume FROM {schema}.facturi WHERE id = %s AND directie = %s
                         AND storno_din_id IS NULL AND COALESCE(status, 'emisa') NOT IN ('ciorna', 'anulata')""", (factura_id, directie))
        f = cur.fetchone()
        if not f:
            return {"eroare": "Factura aleasă nu e o factură %s a firmei, emisă și neanulată." % ("emisă" if directie == "emisa" else "primită")}
        nid = int(ids[0])
        cur.execute(f"SELECT id, data, status, descriere, document_ref FROM {schema}.inregistrari WHERE id = %s", (nid,))
        n = cur.fetchone()
        if not n:
            return {"eroare": "Nota liniei nu mai există în Registrul jurnal."}
        if _cf.luna_blocata(cur, schema, n["data"]):
            if poate_debloca:
                return {"eroare": "Luna notei (%s) e blocată: factura alocată nu se mai schimbă. Redeschide luna, cu motiv, apoi schimbă factura."
                                  % n["data"].strftime("%m/%Y")}
            return {"eroare": "Luna notei (%s) e blocată: factura alocată nu se mai schimbă. Luna o deblochează administratorul cabinetului "
                              "(redeschiderea, cu motiv); după deblocare confirmi factura aleasă din același formular." % n["data"].strftime("%m/%Y")}
        cur.execute(f"SELECT id, cont_debit, cont_credit, suma, partener_cui, partener_nume FROM {schema}.inregistrari_linii "
                    "WHERE inregistrare_id = %s ORDER BY id", (nid,))
        linii = cur.fetchall()
        banca = l.get("cont_bancar") or _cont_banca(l["valuta"])
        princ = next((x for x in linii if str(x["cont_debit"]).startswith("512") or str(x["cont_credit"]).startswith("512")), None)
        if princ is None:
            return {"eroare": "Nota liniei nu are rândul băncii: se corectează în Registrul jurnal."}
        p_cui, p_nume = _partener_facturii(cur, schema, factura_id)
        tva_noua = _tv.linii_la_incasare(cur, schema, factura_id, suma)
        nr_f = _serie_nr(f["serie"], f["numar"])   # [17.5-Z17, AC845.1] seria o singură dată («INC-2», nu «INC- INC-2»)
        if n["status"] != "validata":
            cur.execute(f"UPDATE {schema}.inregistrari SET factura_id = %s WHERE id = %s", (factura_id, nid))
            cur.execute(f"UPDATE {schema}.inregistrari_linii SET partener_cui = %s, partener_nume = %s WHERE id = %s", (p_cui, p_nume, princ["id"]))
            cur.execute(f"DELETE FROM {schema}.inregistrari_linii WHERE inregistrare_id = %s AND id <> %s", (nid, princ["id"]))
            for _d, _c, _s in tva_noua:
                cur.execute(f"INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s,%s,%s,%s)",
                            (nid, _d, _c, _s))
            create, fel = [nid], "nota_ciorna_realocata"
        else:
            cur.execute(f"""INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                            VALUES (%s,%s,%s,'banca','ciorna',%s) RETURNING id""",
                        (n["data"], vechea, ("Stornare: " + (n["descriere"] or ""))[:200], n["document_ref"]))
            sid = cur.fetchone()["id"]
            for x in linii:
                cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                                VALUES (%s,%s,%s,%s,%s,%s)""", (sid, x["cont_debit"], x["cont_credit"], -Decimal(str(x["suma"])),
                                                                 x["partener_cui"], x["partener_nume"]))
            cur.execute(f"""INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                            VALUES (%s,%s,%s,'banca','ciorna',%s) RETURNING id""",
                        (n["data"], factura_id, ("Corectură: încasarea e a facturii %s — %s" % (nr_f, n["descriere"] or ""))[:200],
                         n["document_ref"]))
            nn = cur.fetchone()["id"]
            cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                            VALUES (%s,%s,%s,%s,%s,%s)""", (nn, princ["cont_debit"], princ["cont_credit"], Decimal(str(princ["suma"])), p_cui, p_nume))
            for _d, _c, _s in tva_noua:
                cur.execute(f"INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma) VALUES (%s,%s,%s,%s)",
                            (nn, _d, _c, _s))
            create, fel = [sid, nn], "nota_validata_stornata_si_realocata"
        al["alocari"] = [{"factura_id": factura_id, "suma": str(suma)}]
        al["inregistrari_ids"] = [create[-1]]
        al.setdefault("realocari", []).append({"de_la": vechea, "la": factura_id, "note": create})
        cur.execute(f"UPDATE {schema}.extras_linii SET alocari = %s WHERE id = %s", (json.dumps(al, default=str), linie_id))
        cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                    (user_id, tenant_id, "realocare_factura_banca", "extras_linie", linie_id, json.dumps(dict(
                        fel=fel, nota=nid, note_noi=create, factura_veche=vechea, factura_noua=factura_id, suma=str(suma)), ensure_ascii=False)))
    if fel == "nota_validata_stornata_si_realocata":
        for x in create:
            r = _j.valideaza(conn, schema, x)
            if not r or r.get("eroare"):
                raise ValueError("Nota %s a realocării nu s-a putut valida: %s" % (x, (r or {}).get("eroare") or "notă inexistentă"))
    return {"inregistrari": create, "factura": nr_f,
            "mesaj": ("Încasarea de %s lei e acum a facturii %s: " % (_pu.bani(suma), nr_f))
                     + ("nota ciornă s-a corectat pe loc." if fel == "nota_ciorna_realocata" else
                        "nota validată a rămas neschimbată; s-au scris și validat stornarea ei și nota nouă, cu exigibilitatea TVA mutată pe factura aleasă.")}


# ── [17.5-K62, AC886] Plata cu cardul fără document justificativ ─────────────────────────────────────────────────────────────────────
# Plata POS recunoscută se contează 542 = 5121 (avans de trezorerie, pe titular; OMFP 1802/2014, funcțiunea contului 542). Când titularul nu
# aduce niciun document (bon, factură), clarificarea avansului are starea «fără document justificativ»: contabilul confirmă, cu motiv, nota
# 6588 = 542 pe titular (ciornă, cu documentul extrasului), fără TVA deductibilă; cheltuiala intră O SINGURĂ DATĂ la nedeductibile (D101 rd.33,
# CF art.25 alin.(1): cheltuiala nedovedită nu e efectuată în scopul activității — OMFP 2634/2015, documentul justificativ), printr-o
# ajustare automată legată de notă: în calcul numai cu nota validată, ștearsă odată cu nota (`ajustari_fiscale.lista`). Contul 6588 nu se
# reclasifică în bloc. Un document adus ulterior merge pe traseul justificat (bonul decontat pe 542), iar nota de aici se stornează din jurnal.
CONT_FARA_DOCUMENT = "6588"
RAND_FARA_DOCUMENT = "P33"


def fara_document(conn, schema, tenant_id, linie_id, user_id, motiv):
    """[17.5-K62, AC886] Linia contată 542 = 512x -> nota 6588 = 542 (ciornă) + ajustarea P33 legată de ea. -> {inregistrari, mesaj} sau {eroare}."""
    from core import ajustari_fiscale as _aj, contare_facturi as _cf
    from core import pdf_util as _pu
    motiv = " ".join(str(motiv or "").split())
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        if not l:
            return None
        al = dict(l.get("alocari") or {})
        ids = al.get("inregistrari_ids") or []
        if al.get("fara_document"):
            return {"eroare": "Plata e deja trecută la cheltuielile fără document justificativ (nota %s)." % al["fara_document"].get("eticheta", "")}
        if l["status"] != "contat" or len(ids) != 1:
            return {"eroare": "Se clarifică numai o plată cu cardul contată pe 542 (avans de trezorerie)."}
        cur.execute(f"""SELECT i.id, i.data, i.status, i.document_ref, x.cont_debit, x.cont_credit, x.suma, x.partener_cui, x.partener_nume
                        FROM {schema}.inregistrari i JOIN {schema}.inregistrari_linii x ON x.inregistrare_id = i.id
                        WHERE i.id = %s AND x.cont_debit LIKE '542%%' AND x.cont_credit LIKE '512%%' ORDER BY x.id LIMIT 1""", (ids[0],))
        n = cur.fetchone()
        if not n:
            return {"eroare": "Nota liniei nu e un avans de trezorerie (542 = 5121): plata nu se clarifică aici."}
        if len(motiv) < 5:
            return {"eroare": "Scrie motivul: de ce plata rămâne fără document justificativ (de exemplu «titularul nu a predat bonul»)."}
        if _cf.luna_blocata(cur, schema, n["data"]):
            return {"eroare": "Luna plății (%s) e închisă: redeschide-o, cu motiv, înainte de clarificare." % n["data"].strftime("%m/%Y")}
        titular = n["partener_nume"] or ""
        descriere = ("Plată cu cardul fără document justificativ%s: %s" % ((" — titular " + titular) if titular else "", motiv))[:240]
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                        VALUES (%s,%s,'banca','ciorna',%s) RETURNING id""", (n["data"], descriere, n["document_ref"]))
        iid = cur.fetchone()["id"]
        cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                        VALUES (%s,%s,'542',%s,%s,%s)""", (iid, CONT_FARA_DOCUMENT, n["suma"], n["partener_cui"], n["partener_nume"]))
        aid = _aj.adauga(cur, schema, n["data"].year, _aj.trimestrul(n["data"].isoformat()), RAND_FARA_DOCUMENT, n["suma"],
                         ("Plată cu cardul fără document justificativ, %s lei%s, extrasul din %s: %s (CF art.25 alin.(1))"
                          % (_pu.bani(n["suma"]), (", titular " + titular) if titular else "", _pu.data_ro(n["data"]), motiv))[:500],
                         n["document_ref"], user_id, iid)
        cur.execute(f"SELECT {schema}.eticheta_nota(%s) AS e", (iid,))
        eticheta = cur.fetchone()["e"]
        cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                    (user_id, tenant_id, "fara_document_banca", "extras_linie", linie_id, json.dumps(dict(
                        nota=iid, nota_avans=n["id"], ajustare=aid, suma=str(n["suma"]), titular=titular, motiv=motiv), ensure_ascii=False)))
        al["fara_document"] = {"nota": iid, "eticheta": eticheta, "ajustare": aid, "motiv": motiv, "suma": str(n["suma"])}
        cur.execute(f"UPDATE {schema}.extras_linii SET alocari = %s WHERE id = %s", (json.dumps(al, default=str), linie_id))
    return {"inregistrari": [iid], "nota": "%s=542" % CONT_FARA_DOCUMENT,
            "mesaj": ("Nota %s, 6588 = 542 de %s lei, e scrisă ca ciornă, fără TVA deductibilă. După validarea ei în Registrul jurnal, "
                      "suma intră o singură dată la cheltuielile nedeductibile (D101 rd.33) din registrul de evidență fiscală."
                      % (eticheta, _pu.bani(n["suma"])))}


# ── [17.5-K63, AC886] Documentul justificativ al avansului de trezorerie, legat explicit de linia plății ───────────────────────────────
# Avansul (542 = 512x, pe titular) se stinge numai printr-o alegere a contabilului, niciodată prin simpla coincidență a sumei:
#  • bonul adus de titular se contează din «Bonuri și chitanțe» cu «Plata din extras» = linia plății: nota bonului are creditul 542 (nu 5311),
#    iar linia extrasului păstrează legătura (`alocari.decont_document`); bonul plătit din casă rămâne pe 5311;
#  • factura adusă DUPĂ ce plata a fost trecută la «fără document justificativ» (6588 = 542, P33): «Document justificativ adus ulterior» pe
#    rândul liniei din Bancă scrie, cu motiv, stornarea notei 6588 = 542 și decontul 401 = 542 pe furnizorul facturii, ciorne legate de linia
#    extrasului și de nota inițială (`alocari.corectie_justificata`); nota inițială rămâne neschimbată, iar ajustarea P33 a ei iese din calcul o
#    singură dată, la validarea stornării (cheltuiala are acum document — OMFP 2634/2015, anexa 1 pct.2; motivul nedeductibilității din CF art.25 alin.(1) a căzut).
def _avans_deschis(cur, schema, l):
    """Nota 542 = 512x a liniei `l` (rând dict), dacă avansul e încă nedecontat; altfel None."""
    al = l.get("alocari") or {}
    ids = al.get("inregistrari_ids") or []
    if l["status"] != "contat" or l["tip"] != "plata" or len(ids) != 1 or al.get("fara_document") or al.get("decont_document"):
        return None
    cur.execute(f"""SELECT i.id, i.data, i.document_ref, x.suma, x.partener_cui, x.partener_nume FROM {schema}.inregistrari i
                    JOIN {schema}.inregistrari_linii x ON x.inregistrare_id = i.id
                    WHERE i.id = %s AND x.cont_debit LIKE '542%%' AND x.cont_credit LIKE '512%%' ORDER BY x.id LIMIT 1""", (ids[0],))
    return cur.fetchone()


def plati_avans_deschise(conn, schema):
    """[17.5-K63, AC886] Plățile din extras contate pe avans (542), încă nedecontate: alegerile câmpului «Plata din extras» al bonului."""
    rez = []
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # [17.5-Z2, AC818] coloanele citite aici și de `_avans_deschis` (status, tip, alocari)
        cur.execute(f"""SELECT id, data, descriere, status, tip, alocari FROM {schema}.extras_linii WHERE status = 'contat' AND tip = 'plata'
                          AND alocari->'nota_contata'->>'debit' LIKE '542%%' ORDER BY data DESC, id DESC""")
        for l in cur.fetchall():
            n = _avans_deschis(cur, schema, l)
            if n:
                rez.append({"linie_id": l["id"], "data": l["data"].isoformat(), "descriere": l["descriere"] or "",
                            "suma": float(n["suma"]), "titular": n["partener_nume"] or ""})
    return rez


def decont_bon_din_avans(conn, schema, linie_id, total):
    """[17.5-K63, AC886] Verifică, sub blocare, că linia aleasă e un avans nedecontat egal cu totalul bonului.
    -> {titular_nume, titular_cui} sau {eroare}."""
    from core import pdf_util as _pu
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        n = _avans_deschis(cur, schema, l) if l else None
        if not n:
            return {"eroare": "Plata aleasă din extras nu mai e un avans de trezorerie nedecontat (542): reia lista din «Plata din extras»."}
        if Decimal(str(n["suma"])) != Decimal(str(total)).quantize(Decimal("0.01"), ROUND_HALF_UP):
            return {"eroare": "Plata aleasă din extras are %s lei, iar bonul %s lei: bonul stinge avansul numai la aceeași sumă. Alege altă "
                              "plată sau lasă bonul plătit din casă." % (_pu.bani(n["suma"]), _pu.bani(total))}
        return {"titular_nume": n["partener_nume"], "titular_cui": n["partener_cui"]}


def adauga_linie_avans(cur, schema, inregistrare_id, cont_debit, suma, titular):
    """[17.5-K63, AC886] Linia notei bonului plătit din avans: <cont_debit> = 542, pe titularul avansului."""
    cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                    VALUES (%s,%s,'542',%s,%s,%s)""", (inregistrare_id, cont_debit, suma, titular.get("titular_cui"), titular.get("titular_nume")))


def leaga_decont_bon(cur, schema, tenant_id, linie_id, bon_id, nota_id, user_id):
    """[17.5-K63, AC886] Linia extrasului păstrează bonul și nota care i-au decontat avansul."""
    cur.execute(f"SELECT alocari FROM {schema}.extras_linii WHERE id = %s", (linie_id,))
    al = dict(cur.fetchone()[0] or {})
    al["decont_document"] = {"tip": "bon", "bon_id": bon_id, "nota": nota_id}
    cur.execute(f"UPDATE {schema}.extras_linii SET alocari = %s WHERE id = %s", (json.dumps(al, default=str), linie_id))
    cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                (user_id, tenant_id, "decont_avans_bon", "extras_linie", linie_id, json.dumps(dict(bon=bon_id, nota=nota_id), ensure_ascii=False)))


def documente_justificative(conn, schema):
    """[17.5-K63, AC886] Facturile primite, cu nota validată, care pot justifica ulterior o plată trecută la «fără document»."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""SELECT f.id, f.serie, f.numar, f.data_emitere, f.tert_nume, coalesce(f.total_lei, f.total) AS total
                        FROM {schema}.facturi f WHERE f.directie = 'primita' AND f.storno_din_id IS NULL
                          AND EXISTS (SELECT 1 FROM {schema}.inregistrari i WHERE i.factura_id = f.id AND i.status = 'validata')
                        ORDER BY f.data_emitere DESC, f.id DESC LIMIT 200""")
        return [{"factura_id": r["id"], "numar": _serie_nr(r["serie"], r["numar"]),   # [17.5-Z17, AC845.1]
                 "data": r["data_emitere"].isoformat(),
                 "furnizor": r["tert_nume"] or "", "total": float(r["total"])} for r in cur.fetchall()]


def corectie_documentata(conn, schema, tenant_id, linie_id, user_id, factura_id, motiv):
    """[17.5-K63, AC886] Factura adusă după «fără document justificativ»: stornarea notei 6588 = 542 și decontul 401 = 542 pe furnizor,
    ciorne legate de linie și de nota inițială; ajustarea P33 a notei inițiale iese din calcul la validarea stornării ([17.5-K64],
    `repo_ajustari_fiscale._stornata_validat`). -> {inregistrari, mesaj} sau {eroare}."""
    from core import contare_facturi as _cf
    from core import pdf_util as _pu
    motiv = " ".join(str(motiv or "").split())
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        l = _linie_cu_cont(cur, schema, linie_id, blocheaza=True)
        if not l:
            return None
        al = dict(l.get("alocari") or {})
        fd = al.get("fara_document") or {}
        if al.get("corectie_justificata"):
            return {"eroare": "Corecția documentată a plății e deja scrisă (notele %s): nu se scrie a doua."
                              % al["corectie_justificata"].get("etichete", "")}
        if not fd.get("nota"):
            return {"eroare": "Corecția documentată se face numai pe o plată trecută la «fără document justificativ»."}
        cur.execute(f"SELECT id, data, status, document_ref FROM {schema}.inregistrari WHERE id = %s", (fd["nota"],))
        orig = cur.fetchone()
        if not orig or orig["status"] != "validata":
            return {"eroare": "Nota pentru lipsa documentului nu e validată: valideaz-o sau șterge-o din Registrul jurnal înainte de corecție."}
        if len(motiv) < 5:
            return {"eroare": "Scrie motivul corecției: ce document a adus titularul și de ce justifică plata."}
        try:
            factura_id = int(factura_id)
        except (TypeError, ValueError):
            return {"eroare": "Alege documentul justificativ din listă."}
        cur.execute(f"""SELECT f.id, f.serie, f.numar, f.tert_nume, f.tert_cui FROM {schema}.facturi f WHERE f.id = %s AND f.directie = 'primita'
                          AND f.storno_din_id IS NULL
                          AND EXISTS (SELECT 1 FROM {schema}.inregistrari i WHERE i.factura_id = f.id AND i.status = 'validata')""", (factura_id,))
        f = cur.fetchone()
        if not f:
            return {"eroare": "Documentul ales nu e o factură primită a firmei, cu nota validată: contabilizeaz-o întâi din Facturi."}
        if _cf.luna_blocata(cur, schema, orig["data"]):
            return {"eroare": "Luna plății (%s) e închisă: redeschide-o, cu motiv, înainte de corecție." % orig["data"].strftime("%m/%Y")}
        cur.execute(f"""SELECT cont_debit, cont_credit, suma, partener_cui, partener_nume FROM {schema}.inregistrari_linii
                        WHERE inregistrare_id = %s ORDER BY id""", (orig["id"],))
        linii = cur.fetchall()
        suma = sum(Decimal(str(x["suma"])) for x in linii if x["cont_debit"] == CONT_FARA_DOCUMENT and x["cont_credit"] == "542")
        cur.execute(f"SELECT {schema}.eticheta_nota(%s) AS e", (orig["id"],))
        et_orig = cur.fetchone()["e"]
        nr_f = _serie_nr(f["serie"], f["numar"])   # [17.5-Z17, AC845.1] seria o singură dată («INC-2», nu «INC- INC-2»)
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                        VALUES (%s,%s,'banca','ciorna',%s) RETURNING id""",
                    (orig["data"], ("Stornare %s: plata are documentul justificativ %s — %s" % (et_orig, nr_f, motiv))[:200], orig["document_ref"]))
        sid = cur.fetchone()["id"]
        for x in linii:
            cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                            VALUES (%s,%s,%s,%s,%s,%s)""",
                        (sid, x["cont_debit"], x["cont_credit"], -Decimal(str(x["suma"])), x["partener_cui"], x["partener_nume"]))
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                        VALUES (%s,%s,'banca','ciorna',%s) RETURNING id""",
                    (orig["data"], ("Decont avans de trezorerie cu factura %s, %s" % (nr_f, f["tert_nume"] or ""))[:200], nr_f))
        did = cur.fetchone()["id"]
        cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, partener_cui, partener_nume)
                        VALUES (%s,'401','542',%s,%s,%s)""", (did, suma, f["tert_cui"], f["tert_nume"]))
        # [17.5-K64, AC886] ajustarea P33 a notei inițiale rămâne în tabel, cu identitatea ei: iese din calcul (D100 / D101, registrul) o
        # singură dată, numai când stornarea legată aici (`storno_id`) e validată — `repo_ajustari_fiscale._stornata_validat`; cât stornarea
        # e ciornă, P33 păstrează suma (fără ajustare negativă: `ajustari_fiscale.suma > 0`)
        cur.execute(f"SELECT id, suma FROM {schema}.ajustari_fiscale WHERE inregistrare_id = %s AND rand = %s ORDER BY id",
                    (orig["id"], RAND_FARA_DOCUMENT))
        legate = [dict(id=r["id"], suma=str(r["suma"])) for r in cur.fetchall()]
        cur.execute(f"SELECT {schema}.eticheta_nota(%s) AS e", (sid,))
        et_s = cur.fetchone()["e"]
        cur.execute(f"SELECT {schema}.eticheta_nota(%s) AS e", (did,))
        et_d = cur.fetchone()["e"]
        al["corectie_justificata"] = {"original_id": orig["id"], "factura_id": f["id"], "factura": nr_f, "motiv": motiv, "storno_id": sid,
                                      "decont_id": did, "etichete": "%s, %s" % (et_s, et_d), "ajustari_legate": legate, "suma": str(suma)}
        cur.execute(f"UPDATE {schema}.extras_linii SET alocari = %s WHERE id = %s", (json.dumps(al, default=str), linie_id))
        cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                    (user_id, tenant_id, "corectie_documentata_banca", "extras_linie", linie_id, json.dumps(dict(
                        original=orig["id"], storno=sid, decont=did, factura=f["id"], motiv=motiv, suma=str(suma), ajustari_legate=legate),
                        ensure_ascii=False)))
    return {"inregistrari": [sid, did],
            "mesaj": ("S-au scris ciornele %s (stornarea notei %s) și %s (401 = 542, %s lei, factura %s). Nota %s rămâne neschimbată, iar "
                      "plata iese de la cheltuielile nedeductibile (D101 rd.33) când validezi stornarea. Validează cele două note în Registrul jurnal."
                      % (et_s, et_orig, et_d, _pu.bani(suma), nr_f, et_orig))}


# ── [17.5-K60, AC831] Mutarea istoricului validat pe analiticul IBAN-ului ales ─────────────────────────────────────────────────────────────
# Extrasele importate înainte de definirea IBAN-urilor au note validate pe contul sintetic (5121). Definirea IBAN-ului leagă numai liniile
# (`conturi_bancare.salveaza`); notele validate nu se rescriu. La cererea contabilului, pentru un IBAN: previzualizarea (fără scriere) și, la
# confirmare, pe fiecare notă: stornarea ei (toate liniile cu semn opus) și nota nouă cu contul băncii pe analitic (restul identic), ambele
# ciorne, în aceeași tranzacție, cu urma în auditul firmei — aceeași regulă ca la corectarea din Bancă (OMFP 1802/2014 pct. 69).
ACT_REATRIBUIRE = "reatribuire_iban"


def _stare_reatribuire(cur, schema, l, analitic, sintetic):
    """(stare, motiv, note) pentru o linie de extras: eligibil / deja_mutat / fara_nota / blocat / refuzat."""
    ids = (l.get("alocari") or {}).get("inregistrari_ids") or []
    if l["status"] != "contat" or not ids:
        return "fara_nota", "Linia nu e contată: la contare intră direct pe %s." % analitic, []
    cur.execute(f"SELECT id, data, status, descriere, document_ref, factura_id FROM {schema}.inregistrari WHERE id = ANY(%s) ORDER BY id", (ids,))
    note = cur.fetchall()
    if len(note) != len(ids):
        return "refuzat", "O notă a liniei nu mai există în Registrul jurnal.", []
    linii = {}
    for n in note:
        cur.execute(f"""SELECT cont_debit, cont_credit, suma, centru_cost_id, partener_cui, partener_nume FROM {schema}.inregistrari_linii
                        WHERE inregistrare_id = %s ORDER BY id""", (n["id"],))
        linii[n["id"]] = cur.fetchall()
    pe_banca = [x for n in note for x in linii[n["id"]] if analitic in (x["cont_debit"], x["cont_credit"])]
    pe_sintetic = [x for n in note for x in linii[n["id"]] if sintetic in (x["cont_debit"], x["cont_credit"])]
    if pe_banca and not pe_sintetic:
        return "deja_mutat", "Nota e deja pe %s." % analitic, note
    if not pe_sintetic:
        return "refuzat", "Nota liniei nu are contul %s: se verifică în Registrul jurnal." % sintetic, note
    if any(n["status"] != "validata" for n in note):
        return "refuzat", "Nota liniei e încă ciornă: corecteaz-o din Bancă (contul se schimbă pe loc).", note
    from core import contare_facturi as _cf
    net = sum((Decimal(str(x["suma"])) * (1 if x["cont_debit"] == sintetic else -1) for x in pe_sintetic), Decimal(0))
    semn = 1 if l["tip"] == "incasare" else -1   # suma liniei e pozitivă; încasarea e banca în debit, plata în credit
    if net != semn * abs(Decimal(str(l["suma"]))) or pe_banca:
        return "refuzat", ("Nota %s are mai multe rânduri pe bancă decât linia extrasului: nu se poate reproduce sigur; se corectează în "
                           "Registrul jurnal." % ", ".join(_et_nota(cur, schema, n["id"]) for n in note)), note
    for n in note:
        if _cf.luna_blocata(cur, schema, n["data"]):
            return "blocat", "Luna %s e închisă: redeschide-o din Închidere lună, cu motiv." % n["data"].strftime("%m/%Y"), note
    return "eligibil", None, note


def _et_nota(cur, schema, nid):
    cur.execute(f"SELECT {schema}.eticheta_nota(%s) AS e", (nid,))
    r = cur.fetchone()
    return r["e"] if isinstance(r, dict) else r[0]


def reatribuie_iban(conn, schema, tenant_id, cont_bancar_id, linii_ids, user_id, confirma=False):
    """[17.5-K60, AC831] «Reatribuie notele» pentru IBAN-ul `cont_bancar_id`. `confirma=False`: previzualizarea liniilor extraselor IBAN-ului
    (cu `linii_ids` gol = toate), fiecare cu starea ei (eligibil / deja mutat / fără notă / blocat / refuzat), nota, luna, suma, contul vechi și
    cel nou — nimic scris. `confirma=True`: numai liniile alese, verificate din nou sub blocare (IBAN-ul, firma, moneda, nota, luna); pe fiecare
    linie eligibilă stornarea notei și nota pe analitic, ciorne, atomic; o linie deja mutată (cerere repetată sau concurentă) nu se scrie
    a doua oară. -> {iban, cont_vechi, cont_nou, linii: [...], scrise: [...]} sau {eroare}."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"SELECT id, iban, cont_contabil, valuta, de_clarificat FROM {schema}.conturi_bancare WHERE id = %s"
                    + (" FOR UPDATE" if confirma else ""), (cont_bancar_id,))
        cb = cur.fetchone()
        if not cb:
            return {"eroare": "Contul bancar nu e în lista conturilor firmei."}
        analitic, sintetic = cb["cont_contabil"], cb["cont_contabil"].split(".")[0]
        if cb["de_clarificat"] or analitic == sintetic:
            return {"eroare": "Alege întâi analiticul contului %s (de exemplu %s.01): notele se mută numai pe un analitic." % (
                _cb_mascat(cb["iban"]), sintetic)}
        # [17.5-Z2, AC818] coloanele citite aici și de `_stare_reatribuire` (status, tip, suma, alocari)
        cur.execute(f"""SELECT id, data, descriere, suma, valuta, tip, status, alocari FROM {schema}.extras_linii WHERE (cont_bancar_id = %s
                          OR upper(regexp_replace(coalesce(cont_extras, ''), '\\s+', '', 'g')) = %s)
                          {"AND id = ANY(%s)" if confirma or linii_ids else ""} ORDER BY data, id{" FOR UPDATE" if confirma else ""}""",
                    (cb["id"], cb["iban"], *([[int(x) for x in linii_ids]] if confirma or linii_ids else [])))
        randuri = cur.fetchall()
        if confirma and len(randuri) != len(set(int(x) for x in linii_ids)):
            return {"eroare": "Una dintre liniile alese nu e a contului %s: reia previzualizarea." % _cb_mascat(cb["iban"])}
        out, scrise = [], []
        for l in randuri:
            if bool(l["valuta"]) != (cb["valuta"] not in (None, "RON")):
                st, motiv, note = "refuzat", "Moneda liniei nu e a contului %s." % _cb_mascat(cb["iban"]), []
            else:
                st, motiv, note = _stare_reatribuire(cur, schema, l, analitic, sintetic)
            r = {"linie_id": l["id"], "data": l["data"].isoformat(), "descriere": l["descriere"], "suma": float(l["suma"]),
                 "stare": st, "motiv": motiv, "note": [{"id": n["id"], "eticheta": _et_nota(cur, schema, n["id"]),
                                                        "luna": n["data"].strftime("%m/%Y"), "status": n["status"]} for n in note],
                 "cont_vechi": sintetic, "cont_nou": analitic}
            out.append(r)
            if not confirma or st != "eligibil":
                continue
            noi = []
            for n in note:
                cur.execute(f"SELECT id FROM {schema}.inregistrari WHERE id = %s FOR UPDATE", (n["id"],))
                cur.execute(f"""SELECT cont_debit, cont_credit, suma, centru_cost_id, partener_cui, partener_nume FROM {schema}.inregistrari_linii
                                WHERE inregistrare_id = %s ORDER BY id""", (n["id"],))
                ln = cur.fetchall()
                for sens in ("storno", "nou"):
                    cur.execute(f"""INSERT INTO {schema}.inregistrari (data, factura_id, descriere, sursa, status, document_ref)
                                    VALUES (%s,%s,%s,'banca','ciorna',%s) RETURNING id""",
                                (n["data"], n["factura_id"], ("Stornare (mutare pe %s): " % analitic if sens == "storno" else
                                                              "Pe %s: " % analitic) + (n["descriere"] or "")[:150], n["document_ref"]))
                    iid = cur.fetchone()["id"]
                    for x in ln:
                        deb, cred = x["cont_debit"], x["cont_credit"]
                        if sens == "nou":
                            deb, cred = (analitic if deb == sintetic else deb), (analitic if cred == sintetic else cred)
                        cur.execute(f"""INSERT INTO {schema}.inregistrari_linii (inregistrare_id, cont_debit, cont_credit, suma, centru_cost_id,
                                        partener_cui, partener_nume) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                                    (iid, deb, cred, -x["suma"] if sens == "storno" else x["suma"], x["centru_cost_id"], x["partener_cui"],
                                     x["partener_nume"]))
                    noi.append((n["id"], sens, iid))
            al = dict(l.get("alocari") or {})
            al["inregistrari_ids"] = [iid for _n, sens, iid in noi if sens == "nou"]
            al.setdefault("reatribuiri", []).append({"de_la": sintetic, "la": analitic, "note_originale": [n["id"] for n in note],
                                                    "note": [iid for _n, _s, iid in noi]})
            if al.get("nota_contata"):
                nc = dict(al["nota_contata"])
                nc.update({k: analitic for k in ("debit", "credit") if nc.get(k) == sintetic})
                al["nota_contata"] = nc
            cur.execute(f"UPDATE {schema}.extras_linii SET alocari = %s, cont_bancar_id = %s WHERE id = %s",
                        (json.dumps(al, default=str), cb["id"], l["id"]))
            cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                        (user_id, tenant_id, ACT_REATRIBUIRE, "extras_linie", l["id"], json.dumps(dict(
                            schema=schema, iban=cb["iban"], cont_vechi=sintetic, cont_nou=analitic, note_originale=[n["id"] for n in note],
                            note_noi=[[o, s_, i] for o, s_, i in noi], suma=str(l["suma"])), ensure_ascii=False)))
            r["stare"], r["scrise"] = "mutat_acum", [i for _o, _s, i in noi]
            scrise.extend(r["scrise"])
        return {"iban": _cb_mascat(cb["iban"]), "cont_vechi": sintetic, "cont_nou": analitic, "linii": out, "scrise": scrise,
                **({"mesaj": ("S-au scris %s, ciorne de validat: stornarea pe %s și nota pe %s, pentru fiecare linie aleasă." % (
                    _cate(len(scrise), "notă", "note"), sintetic, analitic)) if scrise else "Nimic de mutat: liniile alese sunt deja pe %s "
                    "sau nu sunt eligibile." % analitic} if confirma else {})}


# ── [17.5-K62, AC905] Liniile fără IBAN și fără cont bancar, atribuite explicit unui cont al firmei ───────────────────────────────────────
# Extrasele importate fără IBAN (CSV fără cont, fișiere vechi) au liniile fără `cont_bancar_id` și fără `cont_extras`: «Reatribuie notele»
# nu le vedea. Contabilul alege contul firmei, apoi extrasul (fișierul) și liniile lui — un subset bifat sau extrasul întreg —, vede data,
# suma, titularul și analiticul înainte de confirmare; confirmarea leagă liniile de cont (nimic altceva nu se scrie), iar mutarea notelor pe
# analitic rămâne cea de la AC831 (`reatribuie_iban`, pe liniile alese). O linie atribuită între timp (repetare, concurență), din altă monedă
# sau dintr-o lună închisă nu se atribuie; un cont din altă firmă nu e în lista conturilor acestei firme.
ACT_ATRIBUIRE_FARA_IBAN = "atribuire_fara_iban"


def _cont_atribuire(cur, schema, cont_bancar_id, blocheaza=False):
    cur.execute(f"SELECT id, iban, cont_contabil, valuta, de_clarificat FROM {schema}.conturi_bancare WHERE id = %s"
                + (" FOR UPDATE" if blocheaza else ""), (cont_bancar_id,))
    return cur.fetchone()


def _stare_fara_iban(cur, schema, l, cb):
    """(stare, motiv) pentru atribuirea liniei fără IBAN la contul `cb`: de_atribuit / atribuita / refuzat / blocat."""
    from core import contare_facturi as _cf
    if l["cont_bancar_id"] is not None or (l.get("cont_extras") or "").strip():
        return "atribuita", "Linia are deja contul ei bancar."
    if bool(l["valuta"]) != (cb["valuta"] not in (None, "RON")):
        return "refuzat", "Moneda liniei nu e a contului %s (%s)." % (_cb_mascat(cb["iban"]), cb["valuta"] or "RON")
    if _cf.luna_blocata(cur, schema, l["data"]):
        return "blocat", "Luna %s e închisă: redeschide-o din Închidere lună, cu motiv." % l["data"].strftime("%m/%Y")
    return "de_atribuit", None


def fara_iban(conn, schema, cont_bancar_id, fisier=None):
    """[17.5-K62, AC905] Previzualizarea (nimic scris): extrasele cu linii fără IBAN și fără cont și, pentru `fisier`, liniile lui — data,
    descrierea, suma, titularul (partenerul notei), analiticul țintă și starea. -> {cont_nou, iban, valuta, extrase, linii} sau {eroare}."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cb = _cont_atribuire(cur, schema, cont_bancar_id)
        if not cb:
            return {"eroare": "Contul bancar nu e în lista conturilor firmei."}
        cur.execute(f"""SELECT coalesce(fisier_sursa, '') AS fisier, count(*) AS n FROM {schema}.extras_linii
                        WHERE cont_bancar_id IS NULL AND coalesce(trim(cont_extras), '') = '' GROUP BY 1 ORDER BY 1""")
        extrase = [{"fisier": r["fisier"], "linii": r["n"]} for r in cur.fetchall()]
        linii = []
        if fisier is not None:
            # [17.5-Z2, AC818] coloanele citite aici și de `_stare_fara_iban` (data, valuta, cont_bancar_id, cont_extras)
            cur.execute(f"""SELECT l.id, l.data, l.descriere, l.suma, l.tip, l.valuta, l.cont_bancar_id, l.cont_extras,
                                   (SELECT x.partener_nume FROM {schema}.inregistrari_linii x
                                         WHERE x.inregistrare_id = ((l.alocari->'inregistrari_ids')->>0)::int ORDER BY x.id LIMIT 1) AS titular
                            FROM {schema}.extras_linii l WHERE coalesce(l.fisier_sursa, '') = %s AND l.cont_bancar_id IS NULL
                              AND coalesce(trim(l.cont_extras), '') = '' ORDER BY l.data, l.id""", (fisier,))
            for l in cur.fetchall():
                st, motiv = _stare_fara_iban(cur, schema, l, cb)
                linii.append({"linie_id": l["id"], "data": l["data"].isoformat(), "descriere": l["descriere"], "suma": float(l["suma"]),
                              "tip": l["tip"], "titular": l["titular"] or "", "fisier": fisier, "cont_nou": cb["cont_contabil"],
                              "stare": st, "motiv": motiv})
    return {"iban": _cb_mascat(cb["iban"]), "cont_nou": cb["cont_contabil"], "valuta": cb["valuta"] or "RON", "extrase": extrase,
            "fisier": fisier, "linii": linii}


def atribuie_fara_iban(conn, schema, tenant_id, cont_bancar_id, linii_ids, extras_intreg, user_id):
    """[17.5-K62, AC905] Confirmarea: liniile alese (sau toate liniile fără IBAN ale extrasului `extras_intreg`), verificate din nou sub
    blocare, se leagă de contul `cont_bancar_id`. -> {atribuite, refuzate, cont_nou, mesaj} sau {eroare}."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cb = _cont_atribuire(cur, schema, cont_bancar_id, blocheaza=True)
        if not cb:
            return {"eroare": "Contul bancar nu e în lista conturilor firmei."}
        if extras_intreg is not None:
            # [17.5-Z2, AC818] coloanele citite aici și de `_stare_fara_iban` (data, valuta, cont_bancar_id, cont_extras)
            cur.execute(f"""SELECT id, data, descriere, suma, valuta, fisier_sursa, cont_bancar_id, cont_extras FROM {schema}.extras_linii
                              WHERE coalesce(fisier_sursa, '') = %s AND cont_bancar_id IS NULL
                              AND coalesce(trim(cont_extras), '') = '' ORDER BY data, id FOR UPDATE""", (extras_intreg,))
        else:
            ids = sorted({int(x) for x in (linii_ids or [])})
            if not ids:
                return {"eroare": "Bifează cel puțin o linie sau «Întregul extras»."}
            cur.execute(f"SELECT id, data, descriere, suma, valuta, fisier_sursa, cont_bancar_id, cont_extras FROM {schema}.extras_linii "
                        "WHERE id = ANY(%s) ORDER BY data, id FOR UPDATE", (ids,))
        randuri = cur.fetchall()
        if extras_intreg is None and len(randuri) != len(ids):
            return {"eroare": "Una dintre liniile alese nu mai e în extrasele firmei: reia lista."}
        atribuite, refuzate = [], []
        for l in randuri:
            st, motiv = _stare_fara_iban(cur, schema, l, cb)
            if st != "de_atribuit":
                refuzate.append({"linie_id": l["id"], "descriere": l["descriere"], "motiv": motiv})
                continue
            cur.execute(f"UPDATE {schema}.extras_linii SET cont_bancar_id = %s WHERE id = %s AND cont_bancar_id IS NULL", (cb["id"], l["id"]))
            if cur.rowcount != 1:
                refuzate.append({"linie_id": l["id"], "descriere": l["descriere"], "motiv": "Linia a fost atribuită între timp."})
                continue
            atribuite.append(l["id"])
            cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                        (user_id, tenant_id, ACT_ATRIBUIRE_FARA_IBAN, "extras_linie", l["id"], json.dumps(dict(
                            schema=schema, iban=cb["iban"], cont=cb["cont_contabil"], fisier=l["fisier_sursa"], suma=str(l["suma"])),
                            ensure_ascii=False)))
    mesaj = ("%s pe contul %s (%s). Notele lor validate rămân pe %s: «Mută pe %s» le mută pe analitic." % (
        _cate(len(atribuite), "linie atribuită", "linii atribuite"), _cb_mascat(cb["iban"]), cb["cont_contabil"],
        cb["cont_contabil"].split(".")[0], cb["cont_contabil"])) if atribuite else "Nicio linie atribuită."
    if refuzate:
        mesaj += " Neatribuite: %s." % "; ".join("%s — %s" % (r["descriere"] or r["linie_id"], r["motiv"]) for r in refuzate)
    return {"atribuite": atribuite, "refuzate": refuzate, "cont_nou": cb["cont_contabil"], "mesaj": mesaj}


def _cb_mascat(iban):
    from core import conturi_bancare as _cbm
    return _cbm.iban_mascat(iban)


def facturi_deschise_detalii(conn, schema):
    """Facturile deschise cu detalii pentru picker-ul din UI."""
    fd = facturi_deschise(conn, schema)
    if not fd:
        return []
    ids = [f["id"] for f in fd]
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"SELECT id, numar, serie, tert_nume, tip FROM {schema}.facturi WHERE id=ANY(%s)", (ids,))
        det = {r["id"]: r for r in cur.fetchall()}
    # [lotul 13, 669] `preluata`: soldul pe partener preluat la migrare („Sold la <data>”), stins ca o factură (Casă, Bancă, Compensări)
    from core import nomenclator_status_factura as _nsf
    return [{"id": f["id"], "tert_cui": f["tert_cui"], "directie": f["directie"],
             "data_emitere": str(f["data_emitere"]), "sold": str(f["sold"]),
             "numar": det[f["id"]]["numar"], "serie": det[f["id"]]["serie"],
             "tert_nume": det[f["id"]]["tert_nume"], "preluata": det[f["id"]]["tip"] == _nsf.TIP_SOLD_PRELUAT} for f in fd]
