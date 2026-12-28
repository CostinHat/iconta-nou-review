# -*- coding: utf-8 -*-
"""Jurnal — editare/ștergere/validare note. Doar ciornele se pot modifica:

AI propune (ciorna), contabilul validează."""
# [E2b, 15.09.2026] Tranzactia e a APELANTULUI: `db.get_conn` comite la iesirea din bloc, iar un
# `commit` aici ar taia tranzactia lui in doua (P4). Depozitul primeste conexiunea si scrie; nu
# deschide, nu comite.
import re
from decimal import Decimal
from psycopg2.extras import RealDictCursor

from core import contare_facturi as _cf
from core.common import Temei


def _nota(cur, schema, nota_id):
    cur.execute(f"SELECT * FROM {schema}.inregistrari WHERE id=%s", (nota_id,))
    return cur.fetchone()


def _centru(l):
    """[F143] centru_cost_id de pe o linie -> int sau None (nealocat). Gol/0 = nealocat."""
    v = l.get("centru_cost_id")
    if v in (None, "", 0, "0"):
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


#: Temeiurile refuzurilor din calea jurnalului. Pana la 31.08.2026, toate cele 12 refuzuri ale
#: acestei cai erau propozitii fara autor: spuneau CE lipseste, nu SUB CE NORMA. Interdictia 77 pe
#: cea mai folosita cale de scriere a aplicatiei.
TEMEI_PARTIDA_DUBLA = Temei(
    "Lege", 82, 1991, art="5", alin="1",
    data_in="1992-01-01", verificat_la="2026-08-31", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/legea_82_1991_consolidat.txt",
    text_citat=("Persoanele prevazute la art. 1 alin. (1)-(4) au obligatia sa conduca contabilitatea "
                "in partida dubla si sa intocmeasca situatii financiare anuale, potrivit "
                "reglementarilor contabile aplicabile"))

TEMEI_CONSEMNARE = Temei(
    "Lege", 82, 1991, art="6", alin="1",
    data_in="1992-01-01", verificat_la="2026-08-31", de_cine="Code/Costin", nivel_sursa="MO",
    url="anaf_surse/legea_82_1991_consolidat.txt",
    text_citat=("Orice operatiune economico-financiara efectuata se consemneaza in momentul "
                "efectuarii ei intr-un document care sta la baza inregistrarilor in contabilitate, "
                "dobandind astfel calitatea de document justificativ"))


def _refuz(mesaj, temei, camp=None, linia=None):
    """Refuzul, ca AFIRMATIE TIPATA — `neconformitate`: o VALOARE nu satisface o REGULA.

    `regula` e obligatorie la felul asta, si aici e chiar temeiul: refuzul spune sub ce norma. Iar
    `linia` calatoreste ca DATA, nu ingropata in propozitie — o garda care ar cauta «linia 2» in
    mesaj ar intreba un sir (clichetul 50).
    """
    from core.afirmatii import afirmatie
    from core.unde import Unde
    a = afirmatie(
        "neconformitate", tip="nota_contabila",
        motiv=mesaj, regula=str(temei),
        unde=Unde("inregistrare", linia if linia is not None else "nouă"),
        **{"eroare": mesaj, "temei": str(temei), "camp": camp, "linia": linia})
    return dict(a)


#: [lotul 11, deficiența 440] câmpurile editorului notei din Registru jurnal („Notă nouă” și „Editează”, `static/js/ecrane/firme.js`,
#: `ecranJurnal`): data e `#je-data`; pe rândul i al liniilor (numărat de la 0, ordinea rândurilor din `#je-linii` = ordinea listei
#: `linii` trimise) `je-deb-i`, `je-cre-i`, `je-sum-i` (id-ul pe care ecranul îl pune sumelor la salvare), `je-pcui-i`, `je-pnume-i`.
#: Refuzul numește câmpul ECRANULUI (contractul G10, DS cap.6), ca `api.js` să pună fiecare eroare lângă câmpul ei.
CAMP_DATA = "je-data"
_CAMP_LINIE = {"debit": "je-deb", "credit": "je-cre", "suma": "je-sum", "partener_cui": "je-pcui", "partener_nume": "je-pnume"}


def camp_linie(cheie, linia):
    """Id-ul câmpului `cheie` de pe linia `linia` (numărată de la 1, ca în mesaje) în editorul notei: „je-deb-0” pentru debitul liniei 1."""
    return "%s-%d" % (_CAMP_LINIE[cheie], int(linia) - 1)


class _ErorileNotei:
    """[lotul 11, deficiența 440, comanda Costin 11.1 pct.16, verbatim] „toate erorile apar deodată, fiecare cu textul ei, în casetă și
    lângă câmp.” Până aici, validarea notei se oprea la PRIMA problemă: o notă cu două linii greșite se refuza de trei ori la rând, câte un
    câmp pe rând. Acum fiecare problemă (data, fiecare linie, fiecare câmp al liniei) se ADAUGĂ în colectorul unic al formularelor
    (`core.erori.ErorileFormularului`), iar la capăt nota se refuză o dată, cu toate. Fiecare problemă își păstrează temeiul (interdicția
    77): refuzul le citează pe toate, o dată fiecare."""

    def __init__(self):
        from core import erori as _erori
        self.er = _erori.ErorileFormularului("Nota nu s-a salvat")
        self.temeiuri = []
        self.prima_linie = None

    def adauga(self, mesaj, temei, camp=None, linia=None):
        if camp:
            self.er.camp(camp, mesaj)
        else:
            self.er.fara_camp(mesaj)
        if str(temei) not in self.temeiuri:
            self.temeiuri.append(str(temei))
        if self.prima_linie is None and linia is not None:
            self.prima_linie = linia

    def __bool__(self):
        return bool(self.er)

    def refuz(self):
        """Refuzul tipat (`_refuz`) cu TOATE problemele, sau None. `erori_campuri` = lista întreagă (câmpurile ecranului); `camp` rămâne
        gol, ca stratul use-case (`uc_comun._jurnal_rez`) să treacă lista mai departe, nu s-o înlocuiască cu un singur câmp."""
        if not self.er:
            return None
        d = self.er.detaliu()
        r = _refuz(d["mesaj"], "; ".join(self.temeiuri), linia=self.prima_linie)
        r["erori_campuri"] = d["erori_campuri"]
        return r


def _erori_data(data, er):
    """Data notei (`datetime.date`), sau None, cu problema adăugată în `er`.

    Pana azi, o data lipsa sau in alt format iesea **500**, fara niciun mesaj: exceptia din driverul
    de baza nu era prinsa nicaieri. Un 500 nu e un refuz — nu spune nimic omului si nu poate purta
    temei. E chiar forma pe care interdictia 77 o exclude.
    """
    import datetime
    s = str(data or "").strip()
    if not s:
        er.adauga("nota are nevoie de data operațiunii: fiecare operațiune se consemnează în momentul "
                  "efectuării ei", TEMEI_CONSEMNARE, camp=CAMP_DATA)
        return None
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        er.adauga("data %r nu e în formatul AAAA-LL-ZZ. Se cere o dată calendaristică, fiindcă "
                  "înregistrarea se face la momentul operațiunii, iar ordinea cronologică a "
                  "registrului-jurnal atârnă de ea" % s, TEMEI_CONSEMNARE, camp=CAMP_DATA)
        return None


def _data_valida(data):
    """`(data, refuz)` — data notei, sau refuzul cu temeiul ei (forma pentru un singur câmp; nota întreagă trece prin `_ErorileNotei`)."""
    er = _ErorileNotei()
    d = _erori_data(data, er)
    return d, er.refuz()


def _linii_valide(conn, schema, linii):
    """`refuz sau None` — forma liniilor SI conturile, confruntate cu planul firmei; refuzul le numește pe TOATE (440)."""
    er = _ErorileNotei()
    _erori_linii(conn, schema, linii, er)
    return er.refuz()


def _erori_linii(conn, schema, linii, er):
    """Adaugă în `er` fiecare problemă a fiecărei linii — nu se oprește la prima (440): forma liniilor SI conturile, confruntate cu
    planul firmei.

    Confruntarea cu planul lipsea de pe calea asta, iar `9999` intra in evidenta. R54 o declarase
    facuta „pe toate rutele care scriu in evidenta cu un cont venit de la om" — dar domeniul ei
    recunoaste citirile dupa NUMELE cheii (`cont`, `cont_*`), iar aici cheile se numesc `debit` si
    `credit`. N-a fost niciodata in domeniu, deci nici in cele 8 declarate NELEGATE.
    """
    from decimal import InvalidOperation
    from core import cont_valid as _cv
    if not linii:
        er.adauga("nota trebuie să aibă cel puțin o linie: o înregistrare în partidă dublă are "
                  "cel puțin un cont debitor și unul creditor", TEMEI_PARTIDA_DUBLA)
        return
    for i, l in enumerate(linii, 1):
        if not isinstance(l, dict):   # [440] refuz numit, nu 500 din `l.get`
            er.adauga("linia %d nu are forma unei linii de notă (cont debitor, cont creditor, sumă)" % i, TEMEI_PARTIDA_DUBLA, linia=i)
            continue
        for cheie, eticheta in (("debit", "contul debitor"), ("credit", "contul creditor")):
            if not str(l.get(cheie, "")).strip():
                er.adauga(
                    "linia %d n-are %s. Partida dublă cere ambele conturi pe fiecare înregistrare"
                    % (i, eticheta), TEMEI_PARTIDA_DUBLA, camp=camp_linie(cheie, i), linia=i)
                continue
            try:
                _cv.cere_cont(conn, schema, l[cheie], "%s (linia %d)" % (eticheta, i))
            except _cv.ContNecunoscut as e:
                # [R163, 05.09.2026] Propozitia despre cont se ia de la `cont_valid.randeaza`,
                # singurul loc unde se compune (o spune chiar docstringul ei). Aici se
                # recompunea de mana, iar `apropiate` — lista de PERECHI `(cod, denumire)` —
                # intra intr-un `", ".join(...)` care astepta siruri: `TypeError`, deci **500**.
                # Se vedea NUMAI pe un cont plauzibil: pentru o santinela fara vecini in plan
                # lista iese goala si ramura nici nu se executa. De-aia etapa 1, care apasa cu
                # `«»@#$%%`, a primit de aici un mesaj bun — iar etapa 2, cu `7015`, un 500.
                # [17.5-F8 pct. 12 b, AC223] refuzul se încheie cu ce are de făcut contabilul (propoziția lui `randeaza`: contul, cele apropiate,
                # unde se adaugă și reluarea); comentariul despre evidență, fără diacritice, nu mai intră în mesaj
                d = e.detalii if hasattr(e, "detalii") else {}
                er.adauga(
                    "linia %d: %s" % (i, _cv.randeaza(d) if d else str(e)),
                    TEMEI_PARTIDA_DUBLA, camp=camp_linie(cheie, i), linia=i)
        # [440] o sumă care nu e număr (lipsă, text) ieșea 500 din `Decimal(...)`: acum e o problemă a liniei, printre celelalte
        try:
            suma = Decimal(str(l.get("suma", 0)))
        except (InvalidOperation, ValueError):
            suma = None
        if suma is None or not suma.is_finite() or suma <= 0:
            # [AC854] refuzul spune și drumul corect: o corecție nu se scrie cu sumă negativă, ci prin stornarea notei greșite, legată de ea
            er.adauga("linia %d are suma %s: o înregistrare consemnează o operațiune efectuată, "
                      "deci suma ei e strict pozitivă. O corecție nu se scrie aici cu minus: nota greșită, validată, se corectează prin "
                      "stornare — «Stornează» în detaliul ei scrie nota de stornare, legată reciproc de nota inițială (OMFP 1802/2014 pct. 69; "
                      "OMFP 2634/2015 anexa 1 pct. 20)" % (i, l.get("suma")),
                      TEMEI_CONSEMNARE, camp=camp_linie("suma", i), linia=i)
        # [deficiența 381, comanda Costin 8.2, 18.10.2026: „Nota pe 401/4111 cere partenerul la introducere”] o datorie / creanță se ține
        # pe fiecare partener (D406, nota la GL.28/GL.29: „în câmpurile SupplierID, respectiv CustomerID se va completa codul [...]”)
        tert = next((str(l.get(k) or "").strip() for k in ("debit", "credit") if _cont_tert(l.get(k))), None)
        if tert and not str(l.get("partener_nume") or "").strip() and not str(l.get("partener_cui") or "").strip():
            er.adauga("linia %d e pe contul %s (%s): scrie partenerul — numele și, dacă are, codul fiscal. Fără el, datoria / creanța "
                      "nu se poate urmări pe partener, iar D406 n-ar ști cui i-ai plătit sau de la cine ai încasat"
                      % (i, tert, "furnizori" if tert.startswith("401") else "clienți"), TEMEI_CONSEMNARE,
                      camp=camp_linie("partener_nume", i), linia=i)
        cifre = "".join(ch for ch in str(l.get("partener_cui") or "") if ch.isdigit())
        if cifre and len(cifre) != 13:   # 13 cifre = CNP (partener persoană fizică), nu CUI
            from core import identitate as _id
            ok, motiv = _id.valideaza_cui(cifre)
            if not ok:
                er.adauga("linia %d: codul fiscal al partenerului (%s) nu e valid — %s" % (i, l.get("partener_cui"), motiv),
                          TEMEI_CONSEMNARE, camp=camp_linie("partener_cui", i), linia=i)


#: [381] conturile de terți (sintetic de gradul I/II) pe care nota manuală cere partenerul: furnizori și clienți
CONTURI_TERT = ("401", "4111")


def _cont_tert(cont):
    """Contul e de furnizori / clienți: 401 sau 4111, cu sau fără analitic („401.00012”)."""
    return str(cont or "").strip().split(".")[0] in CONTURI_TERT


def _partener(l):
    """(cui, nume) al liniei, curățate; (None, None) dacă lipsesc."""
    return ((str(l.get("partener_cui") or "").strip() or None), (str(l.get("partener_nume") or "").strip()[:200] or None))


def _av_plan(conn, schema, linii, out):
    """[08.10.2026, decizia Costin V3] Avertismentul pentru conturile din afara planului legal al normei firmei (`plan_legal`)."""
    from core import plan_legal as _pl
    with conn.cursor() as cur:
        av = _pl.avertisment(cur, schema, [str(l.get(k) or "").strip() for l in (linii or []) for k in ("debit", "credit")])
    if av:
        out["avertisment"] = av
    return out


def creeaza(conn, schema, descriere, data, linii, document_ref=None):
    """Creeaza o nota manuala noua, ca ciorna. linii = [{debit, credit, suma}], min 1 linie.
    `document_ref` = documentul justificativ scris de om (Registrul-jurnal col.3); gol -> se derivă sau rămâne lipsă vizibilă."""
    # [lotul 11, 440] data și TOATE liniile se verifică înainte de refuz: refuzul le numește pe toate deodată, nu prima găsită
    er = _ErorileNotei()
    data = _erori_data(data, er)
    _erori_linii(conn, schema, linii, er)
    if er:
        return er.refuz()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                        VALUES (%s,%s,'manual','ciorna',%s) RETURNING id""",
                    (data, (descriere or "")[:200], (str(document_ref or "").strip() or None)))
        nota_id = cur.fetchone()["id"]
        for l in linii:
            cur.execute(f"""INSERT INTO {schema}.inregistrari_linii
                (inregistrare_id, cont_debit, cont_credit, suma, centru_cost_id, partener_cui, partener_nume)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (nota_id, str(l["debit"]).strip(), str(l["credit"]).strip(),
                 Decimal(str(l["suma"])), _centru(l), *_partener(l)))
        # [DDD3] LA SURSĂ: dacă nota contează evident o factură, primește `factura_id` ACUM.
        # Gaura măsurată la BBB era că o notă din calea liberă nu poartă cheia, deci e invizibilă
        # pentru anti-dublare. Plasa (`candidate_fara_cheie`) rămâne plasă tocmai fiindcă legătura
        # se face aici, la scriere — nu invers.
        legata = _cf.leaga_nota_de_factura(
            cur, schema, nota_id,
            [(str(l["debit"]).strip(), str(l["credit"]).strip(), Decimal(str(l["suma"])))
             for l in linii], data)
    out = {"ok": True, "id": nota_id}
    if legata:
        out["factura_id"] = legata
        from core import eticheta_nota as _et   # [deficiența 258] factura cum o vede omul, nu id-ul ei
        with conn.cursor() as cur:
            out["mesaj"] = ("nota a fost legată de %s — o singură factură a lunii se "
                            "potrivește pe sumă" % _et.factura(cur, schema, legata))
    _av_plan(conn, schema, linii, out)   # [08.10, V3] „nu se poate … folosi fără avertisment”
    return out
def editeaza(conn, schema, nota_id, descriere=None, data=None, linii=None, document_ref=None):
    """Editează o notă ciornă. linii = [{debit, credit, suma}] înlocuiește complet liniile.
    `document_ref`: None = neschimbat; șir gol = șters (nota rămâne fără document, iar validarea o va spune)."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        n = _nota(cur, schema, nota_id)
        if not n:
            return None
        if n["status"] != "ciorna":
            return {"eroare": "doar ciornele se pot edita"}
        # [17.5-K60, AC833] stornarea propusă păstrează exact liniile originalului cu semn opus: nu se editează (se șterge și se reface)
        cur.execute("SELECT 1 FROM public.audit_log WHERE tenant_id = (SELECT id FROM public.tenants WHERE schema_name = %s) AND actiune = %s "
                    "AND detalii->>'schema' = %s AND (detalii->>'storno')::int = %s LIMIT 1", (schema, ACT_STORNO, schema, nota_id))
        if cur.fetchone():
            return {"eroare": "Nota e stornarea propusă a unei note validate: nu se editează. Șterge-o și stornează din nou nota originală."}
        from core import coada_api as _coada   # [lotul 07.10 pct.6] nota la validare nu se schimbă sub ochii cabinetului
        if _coada.nota_la_validare(cur, schema, nota_id):
            return {"eroare": _coada.mesaj_nota_la_validare(cur, schema, nota_id), "cod": _coada.COD_NOTA_LA_VALIDARE}
        # [lotul 07.10 B, C9, decizia Costin] nota derivată dintr-un document se corectează numai din documentul-sursă
        from core import note_derivate as _nd
        doc = _nd.documentul_sursa(cur, schema, nota_id)
        if doc:
            return {"eroare": _nd.mesaj_refuz(nota_id, doc), "cod": _nd.COD, "document": doc[0]}
        # [lotul 11, 440] ce se schimbă (data, liniile) se verifică întreg înainte de refuz: toate problemele deodată
        er = _ErorileNotei()
        if data is not None:
            data = _erori_data(data, er)
        if linii is not None:
            _erori_linii(conn, schema, linii, er)
        if er:
            return er.refuz()
        if linii is not None:
            # ai_corectie_v1: memoreaza contul dinainte de edit (propunerea AI) — [479] contrapartida trezoreriei (`ai_incredere.cont_de_invatat`)
            from core import ai_incredere as _ai
            cur.execute(f"""SELECT cont_debit, cont_credit FROM {schema}.inregistrari_linii
                            WHERE inregistrare_id=%s ORDER BY id LIMIT 1""", (nota_id,))
            _vechi = cur.fetchone()
            _cont_vechi = (_ai.cont_de_invatat(*((_vechi["cont_debit"], _vechi["cont_credit"]) if isinstance(_vechi, dict) else _vechi))
                           if _vechi else None)
            cur.execute(f"DELETE FROM {schema}.inregistrari_linii WHERE inregistrare_id=%s", (nota_id,))
            for l in linii:
                cur.execute(f"""INSERT INTO {schema}.inregistrari_linii
                    (inregistrare_id, cont_debit, cont_credit, suma, centru_cost_id, partener_cui, partener_nume)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (nota_id, str(l["debit"]).strip(), str(l["credit"]).strip(),
                     Decimal(str(l["suma"])), _centru(l), *_partener(l)))
            # ai_corectie_v2: cont schimbat de contabil => corectie invatata
            try:
                _cont_nou = _ai.cont_de_invatat(str(linii[0]["debit"]).strip(), str(linii[0]["credit"]).strip())
                if _cont_vechi and _cont_nou and _cont_vechi != _cont_nou and n.get("descriere"):
                    _ctx = _ai.normalizeaza(n["descriere"])
                    if _ctx:
                        cur.execute(f"""INSERT INTO {schema}.ai_corectii
                                        (context, cont_propus, cont_final, corectat)
                                        VALUES (%s,%s,%s,true)""", (_ctx, _cont_vechi, _cont_nou))
            except Exception as _e:
                from core import observare as _obs
                _obs.esec_secundar("invatare AI la editare nota", _e)  # inghitit, dar nu tacut (27.07.2026)
        seturi, valori = [], []
        if descriere is not None:
            seturi.append("descriere=%s"); valori.append(descriere)
        if data is not None:
            seturi.append("data=%s"); valori.append(data)
        if document_ref is not None:
            seturi.append("document_ref=%s"); valori.append(str(document_ref).strip() or None)
        if seturi:
            cur.execute(f"UPDATE {schema}.inregistrari SET {', '.join(seturi)} WHERE id=%s",
                        (*valori, nota_id))
    return _av_plan(conn, schema, linii, {"ok": True}) if linii is not None else {"ok": True}   # [08.10, V3]


def sterge(conn, schema, nota_id):
    """Șterge o notă ciornă (liniile cad prin ON DELETE CASCADE)."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        n = _nota(cur, schema, nota_id)
        if not n:
            return None
        if n["status"] != "ciorna":
            return {"eroare": "doar ciornele se pot șterge"}
        from core import coada_api as _coada   # [lotul 07.10 pct.6]
        if _coada.nota_la_validare(cur, schema, nota_id):
            return {"eroare": _coada.mesaj_nota_la_validare(cur, schema, nota_id), "cod": _coada.COD_NOTA_LA_VALIDARE}
        # [lotul 07.10 B, C9] o notă derivată nu se șterge din jurnal acolo unde ALT tabel o indică (mișcarea de stoc, NIR-ul,
        # chitanța, raportul Z, amortizarea). [328, 18.10.2026] Nici nota statului, nici contarea facturii emise: documentul rămâne, iar
        # nota se corectează din el (`note_derivate.se_sterge`). Se șterg (ciornă) contarea facturii-ciornă (drumul ștergerii ei) și cele
        # care își desfac sursa aici (operațiunea de casă, linia de extras redevine „potrivită”). Editarea rămâne blocată pentru toate.
        from core import note_derivate as _nd
        doc = _nd.documentul_sursa(cur, schema, nota_id)
        if doc and not _nd.se_sterge(cur, schema, doc, nota_id):
            return {"eroare": _nd.mesaj_refuz(nota_id, doc), "cod": _nd.COD, "document": doc[0]}
        # [lotul 11, 456] chitanța emisă pe operațiunea de casă nu se șterge cu ea: se anulează (același loc ca la Casă)
        from core import repo_casa as _rc
        cur.execute(f"SELECT id FROM {schema}.casa_operatiuni WHERE inregistrare_id=%s", (nota_id,))
        for _op in [r["id"] if isinstance(r, dict) else r[0] for r in cur.fetchall()]:
            _rc.anuleaza_chitantele_operatiunii(cur, schema, _op)
        cur.execute(f"DELETE FROM {schema}.casa_operatiuni WHERE inregistrare_id=%s", (nota_id,))
        cur.execute(f"""UPDATE {schema}.extras_linii SET status='potrivit'
                        WHERE status='contat'
                          AND alocari->'inregistrari_ids' @> %s::jsonb""", (str(nota_id),))
        cur.execute(f"DELETE FROM {schema}.inregistrari WHERE id=%s", (nota_id,))
    return {"ok": True}


def valideaza(conn, schema, nota_id):
    """Ciorna -> validata (aprobarea contabilului)."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        n = _nota(cur, schema, nota_id)
        if not n:
            return None
        if n["status"] != "ciorna":
            return {"eroare": "nota nu e ciorna"}
        cur.execute(f"SELECT COUNT(*) AS c FROM {schema}.inregistrari_linii WHERE inregistrare_id=%s",
                    (nota_id,))
        if cur.fetchone()["c"] == 0:
            return {"eroare": "nota nu are linii"}
        # [retest 07.10 R1] nota unui document respins, cu stocul stornat, nu mai intră în evidență pe niciun drum (unicul drum
        # de validare e acesta: jurnalul și coada) — altfel nota ar fi validată, iar marfa ei n-ar mai fi în fișă
        from core import stocuri_anulare as _sa
        _st = _sa.document_stornat(cur, schema, nota_id)
        if _st:   # OMFP 1802/2014 pct.69: stornarea operațiunii — nota ei nu mai are ce înregistra
            return {**_refuz(_sa.MESAJ_NOTA_STORNATA % _st, "OMFP 1802/2014 pct.69"), "cod": _sa.COD_DOCUMENT_STORNAT}
        # [decizii 07.10 pct.3] raportul Z la cantitativ-valoric nu se validează fără descărcarea pe articol (sau „fără marfă”)
        from core import z_descarcare as _zd
        _z = _zd.refuz_validare(cur, schema, nota_id)
        if _z:
            return {**_refuz(_z, "OMFP 1802/2014 pct.287 alin.(1)-(2)"), "cod": _zd.COD_NEDESCARCAT}
        # [deficiența 243] nota de închidere: numai după 31.12 și numai cât e încă a soldurilor validate de acum
        from core import inchidere_an as _ia
        _i = _ia.refuz_validare(cur, schema, nota_id)
        if _i:
            return {**_refuz(_i, "OMFP 1802/2014, contul 121"), "cod": "INCHIDERE_NEVALIDABILA"}
        _t = _ia.refuz_validare_tva_luna(cur, schema, nota_id)   # [lotul 14, 688] regularizarea TVA a perioadei: încă a soldurilor validate
        if _t:
            return {**_refuz(_t, "OMFP 1802/2014, conturile 4423, 4424, 4426, 4427"), "cod": "REGULARIZARE_TVA_NEVALIDABILA"}
        # [lotul 11, deficiența 451, PRIORITAR] ciorna derivată dintr-o sursă se validează numai cât e ce ar scrie sursa ACUM (regenerarea
        # pe uscat: data, documentul, conturile, sumele) — o reparație a regulii nu mai lasă în urmă ciorne validabile cu regula veche
        from core import ciorne_depasite as _cd
        _dep = _cd.refuz_validare(conn, cur, schema, nota_id)
        if _dep:
            return {**_refuz(_dep["mesaj"], _cd.TEMEI), "cod": _cd.COD, "depasita": _dep}
        # [deficiența 406, PRIORITAR] nota care scoate bani din casă nu se validează dacă evidența validată ar arăta casa sub zero (în ziua
        # notei sau după) — orice drum de scriere (dispoziție, notă manuală, import, stornare) trece pe aici
        from core import casa_sold as _cs
        cur.execute(f"SELECT cont_debit, cont_credit, suma FROM {schema}.inregistrari_linii WHERE inregistrare_id=%s", (nota_id,))
        _var = {}
        for _l in cur.fetchall():
            for _c, _s in ((_cs.sintetic_casa(_l["cont_debit"]), 1), (_cs.sintetic_casa(_l["cont_credit"]), -1)):
                if _c:
                    _var[_c] = _var.get(_c, Decimal(0)) + _s * Decimal(str(_l["suma"]))
        for _c in sorted(_var):
            _r = _cs.refuz_iesire(cur, schema, _c, n["data"], -_var[_c], doar_validate=True, ce="Nota")
            if _r:
                return {**_refuz(_r, _cs.TEMEI), "cod": _cs.COD}
        # [17.5-F8 pct. 2 b, AC228 / AC229] ieșirea la CMP nu intră în evidență cât o intrare dinaintea ei nu e în evidență, iar valoarea ei
        # trebuie să fie cea justificată de evidență la aceeași poziție (recitit sub blocarea articolului)
        from core import stocuri_lant as _sl
        _l = _sl.refuz_validare(conn, schema, nota_id)
        if _l:
            return {**_refuz(_l["mesaj"], _l["temei"]), "cod": _l["cod"], "documente": _l["documente"]}
        cur.execute(f"UPDATE {schema}.inregistrari SET status='validata' WHERE id=%s", (nota_id,))
        # ai_invatare_v1: invatare din validare (context = descriere, cont = contrapartida trezoreriei pe prima linie — [479] pe o
        # încasare 5121 = 4111 se învață 4111, nu 5121: `ai_incredere.cont_de_invatat`)
        try:
            cur.execute(f"""SELECT cont_debit, cont_credit FROM {schema}.inregistrari_linii
                            WHERE inregistrare_id=%s ORDER BY id LIMIT 1""", (nota_id,))
            ld = cur.fetchone()
            if ld and n.get("descriere"):
                from core import ai_incredere as _ai
                ctx_t = _ai.normalizeaza(n["descriere"])
                cont_f = _ai.cont_de_invatat(*((ld["cont_debit"], ld["cont_credit"]) if isinstance(ld, dict) else ld))
                if ctx_t and cont_f:
                    cur.execute(f"""INSERT INTO {schema}.ai_corectii
                                    (context, cont_propus, cont_final, corectat)
                                    VALUES (%s,%s,%s,false)""", (ctx_t, cont_f, cont_f))
        except Exception as _e:
            from core import observare as _obs
            _obs.esec_secundar("invatare AI la validare nota", _e)  # inghitit, dar nu tacut (27.07.2026)
    return {"ok": True}


# ── [17.5-K60, AC833 / AC832] Stornarea notei manuale validate și perechea istorică ─────────────────────────────────────────────────
# OMFP 1802/2014, reglementări pct. 69 (corectarea în exercițiul curent prin stornare în roșu sau în negru) și OMFP 2634/2015 anexa 2,
# „Nota de contabilitate” (cod 14-6-2A). Traseul în roșu e cel al corecției din Bancă (`reconciliere_api.corecteaza`): originalul rămâne,
# se scrie o notă nouă, ciornă, cu toate liniile lui cu semn opus. Relația original ↔ stornare stă în auditul firmei (`public.audit_log`,
# fără DDL), scrisă în tranzacția notei, cu originalul blocat (`FOR UPDATE`): cine, când, motivul. Textul descrierii nu e dovada relației.
# Stările relației: «stornare propusă» (nota de stornare e ciornă: nu schimbă soldul, nu neutralizează nimic), «stornată» (stornarea
# validată), «reluabilă» (stornarea a fost ștearsă: relația nu mai are notă, deci se poate scrie o stornare nouă, cu motiv).
ACT_STORNO = "storno_nota_manuala"
ACT_PERECHE = "storno_pereche_confirmata"
TEMEI_STORNO = "OMFP 1802/2014, reglementări pct. 69; OMFP 2634/2015 anexa 2, Nota de contabilitate (14-6-2A)"


def _relatii_storno(cur, schema, tenant_id):
    """Relațiile de stornare consemnate pentru firmă: [{fel, original, storno, motiv, user_id, la}] (cele mai vechi întâi)."""
    cur.execute("""SELECT actiune, detalii, user_id, created_at FROM public.audit_log
                   WHERE tenant_id = %s AND actiune IN (%s, %s) AND detalii->>'schema' = %s ORDER BY id""",
                (tenant_id, ACT_STORNO, ACT_PERECHE, schema))
    out = []
    for r in cur.fetchall():
        act, det, uid, la = (r["actiune"], r["detalii"], r["user_id"], r["created_at"]) if isinstance(r, dict) else r
        out.append({"fel": "storno" if act == ACT_STORNO else "pereche", "original": int(det["original"]), "storno": int(det["storno"]),
                    "motiv": det.get("motiv"), "user_id": uid, "la": la})
    return out


def _stari(cur, schema, ids):
    if not ids:
        return {}
    cur.execute(f"SELECT id, status FROM {schema}.inregistrari WHERE id = ANY(%s)", (list(ids),))
    return {(r["id"] if isinstance(r, dict) else r[0]): (r["status"] if isinstance(r, dict) else r[1]) for r in cur.fetchall()}


def note_neutralizate(cur, schema, tenant_id):
    """Notele manuale neutralizate documentat: originalul cu stornarea VALIDATĂ și legată, plus stornarea; perechea istorică confirmată
    (ambele validate). O stornare doar propusă (ciornă), ștearsă sau respinsă nu neutralizează. -> set de id-uri."""
    rel = _relatii_storno(cur, schema, tenant_id)
    st = _stari(cur, schema, {x for r in rel for x in (r["original"], r["storno"])})
    out = set()
    for r in rel:
        if st.get(r["original"]) == "validata" and st.get(r["storno"]) == "validata":
            out |= {r["original"], r["storno"]}
    return out


def stare_storno(cur, schema, tenant_id, nota_id):
    """Starea relației de stornare a notei, pentru detaliul din Registrul jurnal: None sau {rol, pereche, eticheta, status, motiv, la, user}."""
    rel = [r for r in _relatii_storno(cur, schema, tenant_id) if nota_id in (r["original"], r["storno"])]
    st = _stari(cur, schema, {x for r in rel for x in (r["original"], r["storno"])})
    vii = [r for r in rel if st.get(r["original"]) and st.get(r["storno"])]
    if not vii:
        return None
    r = vii[-1]
    rol = "original" if r["original"] == nota_id else "storno"
    alta = r["storno"] if rol == "original" else r["original"]
    # [AC929.1] o inversă poate stinge mai multe note (perechea confirmată pe grup): se numesc toate, nu numai ultima
    toate = [alta] if rol == "original" else sorted({x["original"] for x in vii if x["storno"] == nota_id})
    from core import eticheta_nota as _et_n
    et = _et_n.lista(cur, schema, toate)
    cur.execute("SELECT email FROM public.users WHERE id = %s", (r["user_id"],))
    u = cur.fetchone()
    return {"rol": rol, "fel": r["fel"], "pereche": alta, "eticheta": et, "numar": len(toate),
            "status": st[alta], "motiv": r["motiv"], "la": r["la"].isoformat(timespec="minutes") if r["la"] else None,
            "user": (u["email"] if isinstance(u, dict) else u[0]) if u else None}


def storno_pe_note(cur, schema, tenant_id, ids):
    """Relația de stornare a fiecărei note din `ids` care are una vie (ambele note există) -> {id: stare_storno}."""
    ids = set(ids)
    rel = [r for r in _relatii_storno(cur, schema, tenant_id) if ids & {r["original"], r["storno"]}]
    return {i: s for i in sorted({x for r in rel for x in (r["original"], r["storno"])} & ids)
            for s in [stare_storno(cur, schema, tenant_id, i)] if s}


def _linii_notei(cur, schema, nota_id):
    cur.execute(f"""SELECT cont_debit, cont_credit, suma, centru_cost_id, partener_cui, partener_nume FROM {schema}.inregistrari_linii
                    WHERE inregistrare_id = %s ORDER BY id""", (nota_id,))
    return cur.fetchall()


#: [17.5-Z17, AC942] sursele notelor care se stornează din Registrul jurnal, ca nota manuală, numai fără document propriu în aplicație
#: (`note_derivate.documentul_sursa`): nota manuală și nota din Operațiuni speciale. Notele din facturi, salarii, amortizare, bancă, casă și
#: stocuri rămân la documentul lor.
SURSE_STORNO_JURNAL = frozenset(("manual", "operatiuni"))


def se_storneaza_din_jurnal(n, doc):
    """[17.5-Z17, AC942] Nota `n` (dict cu `sursa`), cu documentul ei `doc` (`note_derivate.documentul_sursa` sau None), se stornează din Registrul
    jurnal: regula comună refuzului (`_refuz_storno`) și butonului «Stornează» din detaliul notei."""
    return not doc and (n.get("sursa") or "manual") in SURSE_STORNO_JURNAL


def _refuz_storno(cur, schema, n, tenant_id, rol):
    """Refuzul comun stornării și confirmării perechii pe nota `n` (dict) sau None."""
    if not n:
        return {"eroare": "Nota nu există în Registrul jurnal al firmei alese."}
    if n["status"] != "validata":
        return _refuz("Se stornează numai o notă validată. O ciornă se corectează sau se șterge direct.", TEMEI_STORNO)
    from core import note_derivate as _nd
    doc = _nd.documentul_sursa(cur, schema, n["id"])
    if not se_storneaza_din_jurnal(n, doc):
        return _refuz("Nota %s e scrisă dintr-un document (%s): se corectează din documentul ei, nu din Registrul jurnal."
                      % (_eticheta(cur, schema, n["id"]), eticheta_sursa(n.get("sursa")) if not doc else doc[1]), TEMEI_STORNO)
    if _cf.luna_blocata(cur, schema, n["data"]):
        return _refuz("Luna notei (%s) e închisă: stornarea se scrie în luna notei, deci luna trebuie redeschisă întâi din Închidere lună › "
                      "Deblochează luna, cu motiv." % n["data"].strftime("%m/%Y"), TEMEI_STORNO)
    for r in _relatii_storno(cur, schema, tenant_id):
        if n["id"] in (r["original"], r["storno"]):
            st = _stari(cur, schema, {r["original"], r["storno"]})
            if st.get(r["original"]) and st.get(r["storno"]):
                return {"existent": r}
    return None


def _eticheta(cur, schema, nota_id):
    cur.execute(f"SELECT {schema}.eticheta_nota(%s) AS e", (nota_id,))
    r = cur.fetchone()
    return r["e"] if isinstance(r, dict) else r[0]


def storneaza_manuala(conn, schema, tenant_id, nota_id, user_id, motiv=None):
    """[17.5-K60, AC833] «Stornează» pe nota manuală validată ([17.5-Z17, AC942] și pe nota din Operațiuni speciale fără document propriu,
    `se_storneaza_din_jurnal`): o singură notă nouă, ciornă de validat, cu toate liniile originalului cu
    semn opus (aceleași conturi, parteneri, centre de cost, același document justificativ), în data originalului; originalul nu se
    atinge. Cererea repetată sau simultană (originalul blocat `FOR UPDATE`) întoarce stornarea existentă, fără a doua.
    -> {ok, storno_id, existent?} sau {eroare}."""
    motiv = (motiv or "").strip()
    if not motiv:
        return _refuz("Scrie motivul stornării: el rămâne lângă legătura dintre notă și stornarea ei.", TEMEI_STORNO, camp="motiv")
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"SELECT * FROM {schema}.inregistrari WHERE id = %s FOR UPDATE", (nota_id,))
        n = cur.fetchone()
        ref = _refuz_storno(cur, schema, n, tenant_id, "original")
        if ref and ref.get("existent"):
            r = ref["existent"]
            if r["original"] != nota_id:
                return _refuz("Nota %s e ea însăși stornarea notei %s: nu se stornează a doua oară."
                              % (_eticheta(cur, schema, nota_id), _eticheta(cur, schema, r["original"])), TEMEI_STORNO)
            return {"ok": True, "storno_id": r["storno"], "existent": True,
                    "mesaj": "Nota are deja stornarea %s: nu s-a scris alta." % _eticheta(cur, schema, r["storno"])}
        if ref:
            return ref
        linii = _linii_notei(cur, schema, nota_id)
        if not linii:
            return {"eroare": "Nota nu are linii de stornat."}
        cur.execute(f"""INSERT INTO {schema}.inregistrari (data, descriere, sursa, status, document_ref)
                        VALUES (%s,%s,'manual','ciorna',%s) RETURNING id""",
                    (n["data"], ("Stornare %s: %s" % (_eticheta(cur, schema, nota_id), n["descriere"] or ""))[:200], n["document_ref"]))
        sid = cur.fetchone()["id"]
        for l in linii:
            cur.execute(f"""INSERT INTO {schema}.inregistrari_linii
                (inregistrare_id, cont_debit, cont_credit, suma, centru_cost_id, partener_cui, partener_nume) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (sid, l["cont_debit"], l["cont_credit"], -Decimal(str(l["suma"])), l["centru_cost_id"], l["partener_cui"], l["partener_nume"]))
        if n["sursa"] == "operatiuni":
            cur.execute(f"""INSERT INTO {schema}.mf_note (inregistrare_id,mijloc_fix_id,fel)
                            SELECT %s,mijloc_fix_id,'iesire' FROM {schema}.mf_note
                            WHERE inregistrare_id=%s AND fel='intrare'""", (sid, nota_id))
        cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                    (user_id, tenant_id, ACT_STORNO, "inregistrare", nota_id, __import__("json").dumps(dict(
                        schema=schema, original=nota_id, storno=sid, motiv=motiv, eticheta_original=_eticheta(cur, schema, nota_id),
                        eticheta_storno=_eticheta(cur, schema, sid), linii=len(linii)), ensure_ascii=False)))
        return {"ok": True, "storno_id": sid,
                "mesaj": "S-a scris stornarea %s, ciornă de validat; nota %s rămâne neschimbată." % (_eticheta(cur, schema, sid),
                                                                                                   _eticheta(cur, schema, nota_id))}


def _partener_egal(a, b):
    ca, cb = (a["partener_cui"] or "").strip(), (b["partener_cui"] or "").strip()
    if ca or cb:
        return ca == cb
    return (a["partener_nume"] or "").strip().casefold() == (b["partener_nume"] or "").strip().casefold()


def _inversa_exacta(lo, li):
    """Liniile `li` sunt exact inversul liniilor `lo` (contul debitor ↔ creditor, aceeași sumă, același partener și centru)?"""
    if len(lo) != len(li):
        return False
    rest = list(li)
    for a in lo:
        g = next((b for b in rest if (b["cont_debit"], b["cont_credit"], Decimal(str(b["suma"])), b["centru_cost_id"]) ==
                  (a["cont_credit"], a["cont_debit"], Decimal(str(a["suma"])), a["centru_cost_id"]) and _partener_egal(a, b)), None)
        if g is None:
            return False
        rest.remove(g)
    return True


def candidati_inversa(conn, schema, tenant_id, nota_id):
    """[AC832] Notele manuale validate care sunt exact inversul notei (aceleași conturi inversate, sume, parteneri), din același exercițiu,
    încă nelegate de altă stornare -> [{id, eticheta, data, document_ref, descriere}]. Nimic scris."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        n = _nota(cur, schema, nota_id)
        if not n or n["status"] != "validata":
            return []
        lo = _linii_notei(cur, schema, nota_id)
        legate = {x for r in _relatii_storno(cur, schema, tenant_id) for x in (r["original"], r["storno"])}
        cur.execute(f"""SELECT id, data, document_ref, descriere FROM {schema}.inregistrari WHERE status = 'validata' AND id <> %s
                          AND coalesce(sursa, 'manual') = 'manual' AND date_part('year', data) = date_part('year', %s::date) ORDER BY data, id""",
                    (nota_id, n["data"]))
        out = []
        for c in cur.fetchall():
            if c["id"] in legate:
                continue
            li = _linii_notei(cur, schema, c["id"])
            exacta = _inversa_exacta(lo, li)
            # [17.5-Z4, AC929] inversa compusă: o notă cu mai multe linii decât originalul, care îi conține liniile inversate (conturi și sume)
            compusa = not exacta and len(li) > len(lo) and _contine_inversat(li, lo)
            if not (exacta or compusa):
                continue
            out.append({"id": c["id"], "eticheta": _eticheta(cur, schema, c["id"]), "data": c["data"].isoformat(),
                        "document_ref": c["document_ref"], "descriere": c["descriere"], "total": str(_total(li)),
                        "originale": _originale_posibile(cur, schema, legate, nota_id, c, li) if compusa else
                        [{"id": n["id"], "eticheta": _eticheta(cur, schema, n["id"]), "data": n["data"].isoformat(), "total": str(_total(lo))}]})
        return out


def _total(linii):
    return sum((Decimal(str(l["suma"])) for l in linii), Decimal(0))


def _contine_inversat(li, lo, cu_suma=True):
    """Liniile `lo` se regăsesc, fiecare pe altă linie, inversate în `li` (contul debitor ↔ creditor și, cu `cu_suma`, aceeași sumă)?"""
    rest = list(li)
    for a in lo:
        g = next((b for b in rest if (b["cont_debit"], b["cont_credit"]) == (a["cont_credit"], a["cont_debit"])
                  and (not cu_suma or Decimal(str(b["suma"])) == Decimal(str(a["suma"])))), None)
        if g is None:
            return False
        rest.remove(g)
    return True


def _originale_posibile(cur, schema, legate, nota_id, inversa, li):
    """[17.5-Z4, AC929] Notele manuale validate, nelegate, din exercițiul inversei, ale căror linii sunt conturi inversate ale ei (sumele le
    judecă verdictul): originalele pe care contabilul le poate bifa. Nota stornată e prima."""
    cur.execute(f"""SELECT id, data FROM {schema}.inregistrari WHERE status = 'validata' AND id <> %s AND coalesce(sursa, 'manual') = 'manual'
                      AND date_part('year', data) = date_part('year', %s::date) ORDER BY (id = %s) DESC, data, id LIMIT 200""",
                (inversa["id"], inversa["data"], nota_id))
    out = []
    for o in cur.fetchall():
        if o["id"] in legate:
            continue
        lo = _linii_notei(cur, schema, o["id"])
        if o["id"] == nota_id or (lo and _contine_inversat(li, lo, cu_suma=False)):
            out.append({"id": o["id"], "eticheta": _eticheta(cur, schema, o["id"]), "data": o["data"].isoformat(), "total": str(_total(lo))})
    return out


def _ce_difera(lo, li):
    """Ce împiedică liniile `li` să fie exact inversul liniilor `lo`: «suma», «conturile», «partenerul», «centrul» sau None (exactă)."""
    if _inversa_exacta(lo, li):
        return None
    if len(lo) != len(li) or not _contine_inversat(li, lo, cu_suma=False):
        return "suma" if _total(lo) != _total(li) else "conturile"
    if not _contine_inversat(li, lo):
        return "suma"
    def potrivire(fara_partener, fara_centru):
        rest = list(li)
        for a in lo:
            g = next((b for b in rest if (b["cont_debit"], b["cont_credit"], Decimal(str(b["suma"]))) ==
                      (a["cont_credit"], a["cont_debit"], Decimal(str(a["suma"])))
                      and (fara_centru or b["centru_cost_id"] == a["centru_cost_id"]) and (fara_partener or _partener_egal(a, b))), None)
            if g is None:
                return False
            rest.remove(g)
        return True
    if potrivire(True, False):
        return "partenerul"
    if potrivire(False, True):
        return "centrul"
    return "partenerul și centrul"


def verdict_inversa(cur, schema, tenant_id, inversa_id, originale):
    """[17.5-Z4, AC929] Poate fi confirmată nota `inversa_id` ca stornarea exactă a notelor `originale` (mulțimea întreagă a liniilor,
    conturile inversate, sumele, partenerul, centrul de cost, exercițiul, firma, totalul)? -> {ok, motiv, cod}. Nimic scris."""
    from core.pdf_util import bani as _bani
    ids = sorted({int(x) for x in originale})
    cur.execute(f"SELECT * FROM {schema}.inregistrari WHERE id = ANY(%s)", (ids + [int(inversa_id)],))
    note = {r["id"]: r for r in cur.fetchall()}
    i = note.get(int(inversa_id))
    if not i:
        return {"ok": False, "cod": "INEXISTENTA", "motiv": "Nota inversă nu e în Registrul jurnal al firmei. Alege nota inversă din listă."}
    lipsa = [x for x in ids if x not in note]
    if lipsa:
        return {"ok": False, "cod": "INEXISTENTA", "motiv": "%s nu %s în Registrul jurnal al firmei: se bifează numai note ale firmei."
                % (", ".join("Nota %s" % x for x in lipsa), "e" if len(lipsa) == 1 else "sunt")}
    # numele notei inverse, cu documentul ei (numărul pe care îl vede contabilul pe hârtie)
    et_i = _eticheta(cur, schema, i["id"]) + (" (documentul %s)" % i["document_ref"] if i.get("document_ref") else "")
    alt_an = [note[x] for x in ids if note[x]["data"].year != i["data"].year]
    if alt_an:
        return {"ok": False, "cod": "EXERCITIU", "motiv": "Exercițiile diferă: %s e din exercițiul %d, nota inversă %s din %d. Debifează %s sau "
                "alege o notă inversă din același exercițiu." % (", ".join(_eticheta(cur, schema, o["id"]) for o in alt_an),
                alt_an[0]["data"].year, et_i, i["data"].year, "nota" if len(alt_an) == 1 else "notele")}
    lo = [l for x in ids for l in _linii_notei(cur, schema, x)]
    li = _linii_notei(cur, schema, i["id"])
    ce = _ce_difera(lo, li)
    if ce is None:
        return {"ok": True, "cod": None, "motiv": None}
    if ce == "suma":
        dif = _total(li) - _total(lo)
        return {"ok": False, "cod": "SUMA", "motiv": "Nota inversă %s are %s lei, originalele bifate %s lei: diferența e %s lei. Bifează originalele "
                "lipsă sau corectează nota inversă." % (et_i, _bani(_total(li)), _bani(_total(lo)), _bani(abs(dif)))}
    if ce == "conturile":
        return {"ok": False, "cod": "CONTURI", "motiv": "Conturile notei inverse %s nu sunt conturile originalelor bifate, inversate. Bifează "
                "originalele potrivite sau corectează nota inversă." % et_i}
    return {"ok": False, "cod": "PARTENER" if ce.startswith("partener") else "CENTRU",
            "motiv": "%s diferă între nota inversă %s și originalele bifate: perechea cere %s pe fiecare linie. Corectează nota inversă sau "
                     "alege altă notă inversă." % (("Partenerul" if ce == "partenerul" else "Centrul de cost" if ce == "centrul"
                                                     else "Partenerul și centrul de cost"), et_i,
                                                    "același partener" if ce == "partenerul" else "același centru de cost" if ce == "centrul"
                                                    else "același partener și același centru de cost")}


def confirma_storno_existent(conn, schema, tenant_id, original_id, inversa_id, user_id, motiv=None, originale=None):
    """[17.5-K60, AC832] Consemnează perechea istorică deja validată (originalul și nota inversă scrisă de mână, ambele validate) ca
    stornare, fără nicio notă nouă: liniile, sumele, partenerii și exercițiul se compară; o pereche deja consemnată nu se dublează (cererea
    repetată întoarce relația existentă). -> {ok, original, storno, existent?} sau {eroare}.
    [17.5-Z4, AC929] `originale`: inversa compusă care acoperă exact mai multe originale (nota stornată e una dintre ele). Se confruntă
    mulțimea întreagă a liniilor (`verdict_inversa`); se scrie câte un rând de audit pe originală, cu același `storno` și același
    `grup`, în aceeași tranzacție. Confirmarea repetată a aceluiași grup întoarce legăturile existente, fără dublare."""
    import json as _json
    import uuid as _uuid
    motiv = (motiv or "").strip()
    if not motiv:
        return _refuz("Scrie motivul confirmării: el rămâne lângă legătura dintre note.", TEMEI_STORNO, camp="motiv")
    try:
        ids = sorted({int(x) for x in (originale if originale else [original_id])})
    except (TypeError, ValueError):
        return {"eroare": "Lista originalelor nu e o listă de note."}
    if int(original_id) not in ids:
        return {"eroare": "Nota stornată trebuie să fie printre originalele bifate."}
    if int(inversa_id) in ids:
        return {"eroare": "Alege note diferite: nota inversă nu e și originală."}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(f"SELECT * FROM {schema}.inregistrari WHERE id = ANY(%s) ORDER BY id FOR UPDATE", (ids + [int(inversa_id)],))
        note = {r["id"]: r for r in cur.fetchall()}
        i = note.get(int(inversa_id))
        lipsa = [x for x in ids if x not in note]
        if lipsa or not i:
            return {"eroare": "Nota %s nu e în Registrul jurnal al firmei: se confirmă numai note ale firmei."
                    % ", ".join(str(x) for x in (lipsa or [inversa_id])), "inexistent": True}
        rel_i = [r for r in _relatii_storno(cur, schema, tenant_id) if r["storno"] == i["id"] or r["original"] == i["id"]]
        if rel_i:
            if all(r["storno"] == i["id"] for r in rel_i) and {r["original"] for r in rel_i} == set(ids):
                return {"ok": True, "original": int(original_id), "storno": i["id"], "originale": ids, "existent": True,
                        "mesaj": "Legăturile sunt deja consemnate: nu s-a scris nimic."}
            return _refuz("Nota inversă %s e deja legată de altă stornare." % _eticheta(cur, schema, i["id"]), TEMEI_STORNO)
        for n in [note[x] for x in ids] + [i]:
            ref = _refuz_storno(cur, schema, n, tenant_id, "storno" if n is i else "original")
            if ref and ref.get("existent"):
                r = ref["existent"]
                return _refuz("Nota %s e deja legată de altă stornare (%s ↔ %s)." % (
                    _eticheta(cur, schema, n["id"]), _eticheta(cur, schema, r["original"]), _eticheta(cur, schema, r["storno"])), TEMEI_STORNO)
            if ref:
                return ref
        v = verdict_inversa(cur, schema, tenant_id, i["id"], ids)
        if not v["ok"]:
            return _refuz(v["motiv"], TEMEI_STORNO)
        # Inversa confirmată este deja validată. Registrul reflectă ieșirea activelor din operațiunile stornate.
        cur.execute(f"""UPDATE {schema}.mijloace_fixe m SET activ=false FROM {schema}.mf_note n
                        JOIN {schema}.inregistrari o ON o.id=n.inregistrare_id
                        WHERE o.id=ANY(%s) AND o.sursa='operatiuni' AND n.fel='intrare' AND m.id=n.mijloc_fix_id AND m.activ""", (ids,))
        grup = _uuid.uuid4().hex
        for x in ids:
            o = note[x]
            cur.execute("INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) VALUES (%s,%s,%s,%s,%s,%s)",
                        (user_id, tenant_id, ACT_PERECHE, "inregistrare", o["id"], _json.dumps(dict(
                            schema=schema, original=o["id"], storno=i["id"], motiv=motiv, grup=grup, originale=ids,
                            eticheta_original=_eticheta(cur, schema, o["id"]), eticheta_storno=_eticheta(cur, schema, i["id"]),
                            document_original=o["document_ref"], document_storno=i["document_ref"]), ensure_ascii=False)))
        et = ", ".join(_eticheta(cur, schema, x) for x in ids)
        return {"ok": True, "original": int(original_id), "storno": i["id"], "originale": ids,
                "mesaj": "%s ↔ %s: %s ca stornare; nicio notă nouă." % (et, _eticheta(cur, schema, i["id"]),
                                                                              "pereche consemnată" if len(ids) == 1 else "perechi consemnate")}


# ── [deficiența 368, decizia Costin 19.10.2026 „Se validează automat”, verbatim în DECIZII „Închiderea lotului 9”] ──────────────────────
# „la PFA nota scrisă în fundal (Casă, Bancă, facturi, Z, salarii) se validează automat la scriere, ca «notă internă», cu documentul ei
# (regula R3); actul omului rămâne operațiunea din registrul de încasări și plăți.” La partidă simplă (OMFP 170/2015) nota nu e evidență:  # TEMEI LIBER: citat verbatim al deciziei
# poartă TVA-ul pe cote pentru D300 / D394, care le citesc NUMAI validate (`repo_d300.py`, `repo_d394.py`).

#: etichetele refuzurilor din bază (regulile de fond: R3 documentul, perioada blocată, ciorna altuia) — aceleași ca în `main.py`
_REFUZURI_BAZA = ("REGULA_CONTABILA:", "PERIOADA_BLOCATA:", "DREPT_CIORNA:")


def _motiv_din_baza(exc):
    """Textul pentru contabil al unui refuz din bază (după eticheta lui), sau None pentru o eroare care nu e un refuz."""
    msg = str(exc)
    for et in _REFUZURI_BAZA:
        if et in msg:
            t = msg.split(et)[1].split("\n")[0].strip()
            if et == "PERIOADA_BLOCATA:":
                from core import perioada as _per   # [lotul 12] „Luna 10/2026 e închisă.”, nu „Perioada luna 10/2026 este inchisa.”
                return _per.text_blocare(t)
            return t
    return None


def _cod_din_baza(exc):
    """Felul unui refuz din bază (eticheta lui, fără „:”), sau None pentru o eroare care nu e un refuz."""
    msg = str(exc)
    return next((et.rstrip(":") for et in _REFUZURI_BAZA if et in msg), None)


def valideaza_interne(conn, schema, nota_ids, cu_cod=False):
    """Validează notele interne ale unei firme în partidă simplă pe ACELAȘI drum ca validarea omului (`valideaza`: nota stornată, Z-ul
    nedescărcat, închiderea anului, casa sub zero — 406; în bază R3 documentul justificativ și perioada blocată), fiecare în punctul ei
    de salvare: un refuz lasă nota ciornă, cu motivul, fără să le strice pe celelalte. Ordinea e a Registrului jurnal (data, apoi id-ul):
    o încasare în casă se validează înaintea plății din aceeași zi. Tranzacția e a apelantului.
    -> (validate: [nota_id], refuzate: [(nota_id, motiv)]); cu `cu_cod`: refuzate [(nota_id, motiv, cod)] — felul refuzului (codul
    regulii din `valideaza`, eticheta refuzului din bază, „EROARE”), pentru o numărătoare care nu poartă datele notelor."""
    import psycopg2
    validate, refuzate = [], []
    with conn.cursor() as cur:
        cur.execute(f"SELECT id FROM {schema}.inregistrari WHERE id = ANY(%s) ORDER BY data, id", ([int(i) for i in nota_ids],))
        ids = [r[0] for r in cur.fetchall()]
        for nid in ids:
            cur.execute("SAVEPOINT nota_interna")
            try:
                from core import coada_api as _coada   # [lotul 12, 619] stornarea nu intră în evidență înaintea documentului stornat
                rez = _coada.refuz_stornare_inaintea_documentului(cur, schema, [nid]) or valideaza(conn, schema, nid)
            except psycopg2.Error as e:
                cur.execute("ROLLBACK TO SAVEPOINT nota_interna")
                motiv = _motiv_din_baza(e)
                if motiv is None:   # o eroare care nu e un refuz al regulilor: nota rămâne ciornă, iar eroarea nu e tăcută
                    from core import observare as _obs
                    _obs.esec_secundar("validarea notei interne %s" % nid, e)
                    motiv = "nota nu s-a putut valida (eroare la scriere)"
                refuzate.append((nid, motiv, _cod_din_baza(e) or "EROARE") if cu_cod else (nid, motiv))
                continue
            if rez and rez.get("ok"):
                cur.execute("RELEASE SAVEPOINT nota_interna")
                validate.append(nid)
            else:
                cur.execute("ROLLBACK TO SAVEPOINT nota_interna")
                _m = str((rez or {}).get("eroare") or "nota nu mai există")
                refuzate.append((nid, _m, str((rez or {}).get("cod") or "REFUZ")) if cu_cod else (nid, _m))
    return validate, refuzate


#: [deficiența 245, retestul Costin 13.10.2026, comanda 14.10 pct.2, verbatim în DECIZII] „pe note apare «sursa: inchidere_an». Scrie
#: «sursa: închiderea anului» și verifică toate sursele de note afișate.” Sursa notei (`inregistrari.sursa`) e un cod intern; contabilul
#: vede eticheta. Fiecare sursă pe care aplicația o scrie are etichetă aici — păzit de `core/test_jurnal_sursa_eticheta.py` (citește
#: toate scrierile în `inregistrari` din cod).
ETICHETE_SURSA = {
    "manual": "introducere manuală",
    "facturi": "facturile",
    "banca": "banca (extrasul de cont)",
    "casa": "registrul de casă",
    "stocuri": "gestiunea stocurilor",
    "salarii": "statul de plată",
    "amortizare": "amortizarea mijloacelor fixe",
    "bon": "bonul fiscal",
    "horeca_z": "raportul Z",
    "amef": "raportul Z din casa de marcat",
    "inchidere_an": "închiderea anului",
    "inchidere_luna": "închiderea lunară în 121",   # [17.5-K1, AC530]
    "regularizare_avans": "compensarea avansului încasat",   # [17.5-K56, AC793]
    "rectificare_stat": "rectificarea statului de plată",   # [17.5-Z19, AC987 / AC990]
    "corectie_tva": "corecția TVA a facturii primite (deducere 50% – vehicul)",   # [17.5-K1, AC523]
    "regularizare_tva": "regularizarea TVA a perioadei",   # [lotul 14, 688]
    # [lotul 10, deficiența 430d] notele din Operațiuni speciale (dividende, leasing, provizioane…): până azi „sursa: facturile”
    "operatiuni": "operațiunile speciale",
}


#: [lotul 11, comanda Costin 11.1 pct.23, verbatim] „«sursa: facturile» pe nota borderoului”. Sursa `facturi` o scriu și notele legate de
#: un BORDEROU de achiziție (`facturi.tip = 'borderou'`: „Achiziție de la neînregistrat”, stornarea borderoului — `repo_contabilitate.
#: nota_facturi_cu_factura`); borderoul (OMFP 2634/2015, cod 14-4-13) nu e o factură. Eticheta se ia după documentul legat, când el
#: schimbă felul sursei. Celelalte surse au un singur fel de scriere fiecare (verificat pe scrierile din cod, `test_jurnal_sursa_eticheta`).
ETICHETE_SURSA_DUPA_DOCUMENT = {
    ("facturi", "borderou"): "borderoul de achiziție",
}


def eticheta_sursa(sursa, fel_document=None):
    """Eticheta sursei notei, pentru ecran; None pentru o notă fără sursă sau cu un cod pe care aplicația nu-l scrie (nu se afișează
    codul). `fel_document` = tipul documentului legat (`facturi.tip` al facturii notei), când există."""
    return ETICHETE_SURSA_DUPA_DOCUMENT.get((sursa, fel_document)) or ETICHETE_SURSA.get(sursa)


def document_justificativ(document_ref, fel, serie, numar, data, sursa=None, numar_nota=None):
    """Coloana 3 din Registrul-jurnal (OMFP 2634/2015, cod 14-1-1): *„felul, numărul și data
    documentului justificativ care stă la baza operațiunilor (factura, chitanța etc.)"*.

    Se DERIVĂ, nu se fabrică. Trei căi, în ordine:
      1. `document_ref` scris explicit pe notă — se ia ca atare;
      2. factura legată prin `factura_id` — se compune „Factură <serie> nr. <număr> din <data>" (443: seria separat de număr);
      2b. [deficiența 214, retestul Costin 09.10: „Nota de amortizare … «Document justificativ: nederivat»”] nota de amortizare are
          documentul ei prin construcție — tabloul de amortizare al lunii, numit de numărul notei (`AMORT-AAAA-LL`); notele scrise
          înainte ca tabloul să primească număr intern (`document_ref` gol) îl primesc la citire;
      3. nimic din care s-o derivi -> **None**, adică lipsă vizibilă.

    A treia e importantă: un registru care ar completa un document inexistent ar face exact ce am
    scos din ecranul de NIR — ar răspunde în locul omului. O coloană goală e onestă.
    """
    if document_ref:
        return str(document_ref).strip() or None
    if sursa == "amortizare" and numar_nota:
        return "Tabloul de amortizare %s" % numar_nota
    if numar is None:
        return None
    return eticheta_factura(fel, serie, numar, data)


def facturi_stinse(cur, schema, nota_ids):
    """[08.10.2026, decizia Costin U5] „Nota unei chitanțe (de ex. CHF1-1) afișează factura pe care o stinge.” {nota_id: „factura
    <serie><număr> din <zz.ll.aaaa>”} — din legătura chitanței (`chitante.inregistrare_id` -> `chitante.factura_id`), numai chitanțe
    nenulate. O singură derivare, pentru Registrul jurnal și pentru coadă (cardul și detaliul notei)."""
    ids = [int(i) for i in nota_ids or [] if i]
    if not ids:
        return {}
    p = ('"%s".' % str(schema).strip('"')) if schema else ""
    cur.execute("SELECT ch.inregistrare_id, f.tip, f.serie, f.numar, f.data_emitere FROM %schitante ch JOIN %sfacturi f "
                "ON f.id = ch.factura_id WHERE ch.inregistrare_id = ANY(%%s) AND NOT ch.anulata" % (p, p), (ids,))
    out = {}
    for x in cur.fetchall():
        v = tuple(x.values()) if isinstance(x, dict) else tuple(x)
        out[v[0]] = eticheta_factura_in_text(v[1], v[2], v[3], v[4]) if v[3] is not None else None
    return {k: v for k, v in out.items() if v}


#: [lotul 10, deficiența 401] felul documentului în mijlocul unei fraze („nota e derivată din …”, „stinge …”), cu articolul hotărât
_FEL_IN_TEXT = {"factura": "factura", "borderou": "borderoul de achiziție"}


def eticheta_factura_in_text(fel, serie, numar, data):
    """„factura FCT nr. 12 din 05.10.2026” / „borderoul de achiziție BA-1 din 19.10.2026” — documentul din `facturi` în mijlocul unei
    fraze. [lotul 10, deficiența 401, comanda Costin 10.2 pct.7a, verbatim] „sub nota borderoului, textul zice «factura de achiziție BA-1»
    și trimite la Facturi.” Cauza: textul se compunea din „factura ” + eticheta tăiată la primul cuvânt („Borderou de achiziție BA-1” ->
    „de achiziție BA-1”). Felul se ia din `facturi.tip`, aceeași sursă ca `eticheta_factura`.
    [lotul 11, deficiența 443] seria și numărul separat (`pdf_util.serie_nr`: „F6 nr. 1”, nu „F61”)."""
    from core import pdf_util
    return "%s %s din %s" % (_FEL_IN_TEXT.get(fel or "factura") or str(fel), pdf_util.serie_nr(serie, numar), pdf_util.data_ro(data))


def eticheta_document(fel, numar=None, data=None, detaliu=None):
    """„<Fel> nr <număr> din <zz.ll.aaaa> (<detaliu>)” — documentul sursă al unei note scrise de aplicație (Registrul-jurnal
    col.3: felul, numărul și data). Numai din ce există în date: un câmp lipsă nu se completează, se omite.
    [05.10.2026, comanda Costin pct.6] Sursa UNICĂ pentru notele automate: bon, raport Z, stat de plată, NIR."""
    from core import pdf_util
    t = str(fel)
    if numar not in (None, ""):
        t += " nr %s" % numar
    if data not in (None, ""):
        t += " din %s" % pdf_util.data_ro(data)
    if detaliu:
        t += " (%s)" % detaliu
    return t


def explicatie_raport_z(data, nui, nr_raport, nr_bonuri=None, amef=False):
    """[lotul 13, deficiența 618, comanda Costin 13.1, verbatim: „Raport Z | Titlul notei cu data ISO («Raport Z 2026-10-20»)”] Explicația
    notei raportului Z, cu data în forma românească (`pdf_util.data_ro`, ca documentul justificativ de la `eticheta_document`): „Vânzări din
    raportul Z nr 0042 din 20.10.2026, casa 8000000001”; la importul din fișierul AMEF, plus numărul de bonuri și pasul („de verificat cu
    Z-ul tipărit”). Sursa UNICĂ pentru ambele drumuri ale Z-ului (scris de mână, `uc_tenants.horeca_raport_z`; importat,
    `uc_tenants.horeca_import_amef`) și pentru migrarea ciornelor scrise înainte (`core/migrare_explicatie_raport_z.py`)."""
    from core import pdf_util
    from core.common import cate
    t = "Vânzări din raportul Z nr %s din %s, casa %s" % (nr_raport, pdf_util.data_ro(data), nui)
    if amef:
        t += " (import AMEF, %s) — de verificat cu Z-ul tipărit" % cate(int(nr_bonuri or 0), "bon", "bonuri")
    return t


def eticheta_factura(fel, serie, numar, data):
    """„Factură FCT nr. 12 din 05.10.2026” — felul, numărul și data, în forma în care le citește omul.

    [05.10.2026, comanda Costin pct.6] Numărul unei facturi EMISE conține deja seria (`facturi_api`: număr = serie + număr),
    deci seria nu se dublează — înainte ieșea „FCTFCT12”. Data în forma românească
    (`pdf_util.data_ro`), nu ISO. Sursa UNICĂ: o folosesc și Registrul-jurnal, și nota de descărcare a stocului.
    [lotul 11, deficiența 443, comanda Costin 11.1 pct.19] „seria și numărul se afișează separat peste tot (F6 nr. 1, nu F61)”:
    `pdf_util.serie_nr`, nu `numar_cu_serie` (care lipea „F6” + „1” = „F61”)."""
    from core import pdf_util
    nr = pdf_util.serie_nr(serie, numar)
    # [401] borderoul de achiziție de la persoana fizică (OMFP 2634/2015, cod 14-4-13) nu e „Factură”
    et = {"factura": "Factură", "borderou": "Borderou de achiziție"}.get(fel or "factura") or str(fel).capitalize()
    return "%s %s din %s" % (et, nr, pdf_util.data_ro(data))


#: [lotul 11, deficiența 443 — datele existente; regula Costin 11.2 pct.3a: „Orice reparație acoperă și datele existente.”] începuturile
#: textelor pe care APLICAȚIA le scrie pentru o factură: descrierea notei de contare (`contare_facturi._descriere`), documentul notei și al
#: mișcării de stoc (`eticheta_factura`, `stocuri_cv_api.document_retur`), diferența de preț a NIR-ului (`contare_facturi.contabilizeaza`),
#: compensarea (`compensari_api.scrie`). Numai în ele numărul lipit de dinainte de 443 e al aplicației; textul tastat de om (documentul de
#: la casă, „Încasare factura F1A4”) și cel venit din afară (extrasul băncii) nu se ating — CLAUDE.md §8: datele omului, NEALTERATE.
SCRISE_DE_APLICATIE = ("Contare factura ", "Factură ", "Retur la Factură ", "Diferență de preț NIR ", "Compensare ",
                       "Încasare de la client — ", "Plată către furnizor — ")   # [lotul 12, C135] și notele de casă ale facturii


def fara_serie_lipita(text, serie, numar):
    """PURĂ. `text` cu numărul facturii (`serie`, `numar`) scris în forma lipită de dinainte de 443 („F1A3”, „F61” — `pdf_util.forme_lipite`)
    înlocuit de forma de acum — aceeași funcție ca la scriere, `pdf_util.serie_nr` („F1A nr. 3”, „F6 nr. 1”). Numai numărul întreg (nu
    „F1A1” din „F1A11”); fără serie sau fără forma veche în text, textul rămâne cum e. Idempotentă."""
    import re
    from core import pdf_util
    if not text:
        return text
    nou = pdf_util.serie_nr(serie, numar)
    for g in sorted(pdf_util.forme_lipite(serie, numar), key=len, reverse=True):
        text = re.sub(r"(?<![0-9A-Za-z])%s(?![0-9A-Za-z])" % re.escape(g), lambda _m: nou, text)
    return text


def scris_de_aplicatie_fara_serie_lipita(text, facturi):
    """PURĂ. Textul unei note / mișcări scris de aplicație (`SCRISE_DE_APLICATIE`) cu numerele facturilor lui (`facturi`: [(serie, numar)])
    în forma de acum; orice alt text (al omului, al băncii) — neschimbat."""
    if not text or not str(text).startswith(SCRISE_DE_APLICATIE):
        return text
    for serie, numar in facturi:
        text = fara_serie_lipita(text, serie, numar)
    return text


def note_cu_serie_lipita(cur, schema, nota_ids=None):
    """[lotul 11, 443 — datele existente] [(nota_id, status, data, câmp, text de acum, text cu seria separat)] — notele scrise de aplicație
    înainte de 443 cu numărul facturii lor lipit („Contare factura F61”): descrierea notei de contare (factura din `factura_id`), documentul
    notei de stoc (factura mișcării ei), descrierea compensării (cele două facturi ale ei). `nota_ids` None = toate.
    Sursa UNICĂ pentru amândouă drumurile: Registrul jurnal le ARATĂ cu seria separat (`note_fara_serie_lipita`; nota validată nu se
    modifică — OMFP 1802/2014 pct.69, triggerul `regula_nota`), iar `core/migrare_serie_nr_descrieri.py` le RESCRIE pe ciorne."""
    p = ('"%s".' % str(schema).strip('"')) if schema else ""
    filtru, par = "", []
    if nota_ids is not None:
        ids = [int(i) for i in nota_ids if i]
        if not ids:
            return []
        filtru, par = " AND i.id = ANY(%s)", [ids]
    cur.execute(f"""SELECT i.id, i.status, i.data, 'descriere' AS camp, i.descriere AS text, f.serie, f.numar
                      FROM {p}inregistrari i JOIN {p}facturi f ON f.id = i.factura_id
                     WHERE i.sursa = 'facturi' AND i.descriere LIKE %s AND COALESCE(btrim(f.serie), '') <> ''{filtru}
                    UNION
                    SELECT i.id, i.status, i.data, 'document_ref', i.document_ref, f.serie, f.numar
                      FROM {p}inregistrari i JOIN {p}miscari_stoc m ON m.inregistrare_id = i.id JOIN {p}facturi f ON f.id = m.factura_id
                     WHERE i.sursa = 'stocuri' AND i.document_ref IS NOT NULL AND COALESCE(btrim(f.serie), '') <> ''{filtru}
                    UNION
                    SELECT i.id, i.status, i.data, 'descriere', i.descriere, f.serie, f.numar
                      FROM {p}inregistrari i JOIN {p}compensari c ON c.inregistrare_id = i.id
                      JOIN {p}facturi f ON f.id IN (c.factura_emisa_id, c.factura_primita_id)
                     WHERE i.descriere LIKE %s AND COALESCE(btrim(f.serie), '') <> ''{filtru}
                    UNION
                    SELECT i.id, i.status, i.data, 'descriere', i.descriere, f.serie, f.numar
                      FROM {p}inregistrari i JOIN {p}facturi f ON f.id = i.factura_id
                     WHERE i.sursa = 'casa' AND (i.descriere LIKE %s OR i.descriere LIKE %s)
                       AND COALESCE(btrim(f.serie), '') <> ''{filtru}
                    ORDER BY 1, 4""",
                ["Contare factura %"] + par + par + ["Compensare %"] + par
                + ["Încasare de la client — %", "Plată către furnizor — %"] + par)   # [lotul 12, C135] notele de casă ale facturii
    grupe = {}
    for r in cur.fetchall():
        v = tuple(r.values()) if isinstance(r, dict) else tuple(r)
        g = grupe.setdefault((v[0], v[3]), {"status": v[1], "data": v[2], "text": v[4], "facturi": []})
        g["facturi"].append((v[5], v[6]))
    out = []
    for (nid, camp), g in sorted(grupe.items()):
        nou = scris_de_aplicatie_fara_serie_lipita(g["text"], g["facturi"])
        if nou != g["text"]:
            out.append((nid, g["status"], g["data"], camp, g["text"], nou))
    return out


_RAPORT_Z_ISO = re.compile(r"^Raport Z (\d{4}-\d{2}-\d{2}) casa (\S+) nr (\S+)$")


def raport_z_iso_afisat(descriere):
    """Titlul de azi al unei note Z scrise înainte de 618 («Raport Z 2026-10-22 casa 8000000001 nr 0050» -> «Vânzări din raportul Z nr 0050 din
    22.10.2026, casa 8000000001»), sau None când textul n-are forma veche (ancorată pe tot textul: forma AMEF, cu sufix, nu intră)."""
    m = _RAPORT_Z_ISO.match(descriere or "")
    return explicatie_raport_z(m.group(1), m.group(2), m.group(3)) if m else None


_STORNARE_REF_RUPTA = re.compile(r"^Stornare: n \((?P<motiv>[^)]*)\)ota (?P<ref>nr\. crt\. (?P<nr>\d+) din (?P<data>\d{2}\.\d{2}\.\d{4}))$")
_STORNARE_FARA_NR = re.compile(r"^Stornare: nota din (?P<data>\d{2}\.\d{2}\.\d{4}) \((?P<descr>[^()]*)\)(?P<rest>.*)$")
_IESIRE_CANT_VECHE = re.compile(r"^Iesire stoc (?P<art>.+) x(?P<cant>\d+\.\d{3})$")


def _val(r, cheie, i):
    return r[cheie] if isinstance(r, dict) else r[i]


def explicatii_stoc_vechi(cur, schema, nota_ids):
    """[17.5-Q3, 852] {nota_id: explicația de arătat} pentru notele de stoc VALIDATE scrise înainte de forma de azi, fără să le modifice (OMFP 1802/2014 pct.69):
    (a) stornarea scrisă de prima rulare a reparației 409 cu motivul lipit în eticheta notei stornate („Stornare: n (…)ota nr. crt. 8 din 05.10.2026”,
    scripts/stoc2_409_1_dubluri_corectie.py:11) -> „Stornare: nota nr. crt. 8 din 05.10.2026 (<explicația notei 8>) — <motiv>”; (b) stornarea care numește nota
    stornată numai prin dată și explicație („Stornare: nota din 05.10.2026 (…)”) -> cu numărul ei din Registrul-jurnal, când explicația o identifică o singură
    dată în acea zi; (c) cantitatea în forma veche a coloanei NUMERIC(12,3) („Iesire stoc Marfa A x2.000”) -> forma generatorului de azi
    (`stocuri_cv_api`: „Ieșire stoc Marfa A × 2 buc”), din mișcarea de stoc a notei (cantitatea și unitatea ei). Orice alt text rămâne neschimbat."""
    ids = [int(i) for i in (nota_ids or []) if i]
    if not ids:
        return {}
    from core import pdf_util as _pu
    p = ('"%s".' % str(schema).strip('"')) if schema else ""
    cur.execute(f"""SELECT i.id, i.descriere FROM {p}inregistrari i
                     WHERE i.id = ANY(%s) AND i.status = 'validata' AND i.sursa = 'stocuri'
                       AND (i.descriere LIKE 'Stornare: %%' OR i.descriere LIKE 'Iesire stoc %% x%%')""", (ids,))
    tinte = [(_val(r, "id", 0), _val(r, "descriere", 1)) for r in cur.fetchall()]
    if not tinte:
        return {}

    def iesire_azi(nid, text):
        m = _IESIRE_CANT_VECHE.match(text or "")
        if not m:
            return text
        cur.execute(f"""SELECT m.cantitate, a.um FROM {p}miscari_stoc m LEFT JOIN {p}articole a ON a.id = m.articol_id
                         WHERE m.inregistrare_id = %s ORDER BY m.id LIMIT 1""", (nid,))
        r = cur.fetchone()
        cant, um = (_val(r, "cantitate", 0), _val(r, "um", 1)) if r else (m.group("cant"), "")
        return "Ieșire stoc %s × %s" % (m.group("art"), _pu.cantitate(cant, um))

    def nota_validata(data_ro, nr=None, descr=None):
        z, l, a = data_ro.split(".")
        if nr is not None:
            cur.execute(f"""SELECT i.id, i.descriere, r.nr_curent FROM {p}inregistrari i JOIN {p}registru_jurnal_numere r ON r.inregistrare_id = i.id
                             WHERE r.nr_curent = %s AND i.data = %s AND i.status = 'validata'""", (int(nr), "%s-%s-%s" % (a, l, z)))
        else:
            cur.execute(f"""SELECT i.id, i.descriere, r.nr_curent FROM {p}inregistrari i JOIN {p}registru_jurnal_numere r ON r.inregistrare_id = i.id
                             WHERE i.descriere = %s AND i.data = %s AND i.status = 'validata'""", (descr, "%s-%s-%s" % (a, l, z)))
        rez = cur.fetchall()
        return [(_val(r, "id", 0), _val(r, "descriere", 1), _val(r, "nr_curent", 2)) for r in rez]

    out = {}
    for nid, text in tinte:
        nou = text
        m = _STORNARE_REF_RUPTA.match(text or "")
        if m:
            orig = nota_validata(m.group("data"), nr=m.group("nr"))
            if len(orig) == 1:
                nou = "Stornare: nota %s (%s) — %s" % (m.group("ref"), iesire_azi(orig[0][0], orig[0][1]), m.group("motiv"))
        m = _STORNARE_FARA_NR.match(nou or "") if nou == text else None
        if m:
            orig = nota_validata(m.group("data"), descr=m.group("descr"))
            if len(orig) == 1 and orig[0][0] != nid:
                nou = "Stornare: nota nr. crt. %s din %s (%s)%s" % (orig[0][2], m.group("data"), iesire_azi(orig[0][0], orig[0][1]), m.group("rest"))
        if nou == text:
            nou = iesire_azi(nid, text)
        if nou != text:
            out[nid] = nou[:200]
    return out


def note_fara_serie_lipita(cur, schema, nota_ids):
    """{nota_id: {"descriere" | "document": text cu seria separat}} — ce arată Registrul jurnal în locul textului salvat cu seria lipită
    (`note_cu_serie_lipita`): nota validată rămâne în bază cum a fost scrisă, iar rândul ei spune „Contare factura F6 nr. 1” / „Factură F6
    nr. 1 din …”. `document_ref` (ce editează omul) rămâne cel salvat; coloana „document” (Registrul-jurnal col.3) îl arată derivat."""
    out = {}
    for nid, _st, _d, camp, _vechi, nou in note_cu_serie_lipita(cur, schema, nota_ids):
        out.setdefault(nid, {})["document" if camp == "document_ref" else camp] = nou
    # [15.1, 634.2 — datele existente] titlul notei scris înainte de reparația lui 634 (c) poartă „· altă livrare decât NIR-urile nelegate (confirmat)”:
    # titlul e al documentului, nu al unei alegeri de pe ecran; nota validată nu se modifică (OMFP 1802/2014 pct.69), deci ecranul o arată curățată
    from core.nir_legare import MENTIUNE_ALTA_LIVRARE_VECHE as _M
    ids = [int(i) for i in (nota_ids or []) if i]
    if ids:
        p = ('"%s".' % str(schema).strip('"')) if schema else ""
        cur.execute(f"SELECT id, descriere FROM {p}inregistrari WHERE id = ANY(%s) AND descriere LIKE %s", (ids, "%" + _M))
        for r in cur.fetchall():
            nid, descr = (r["id"], r["descriere"]) if isinstance(r, dict) else (r[0], r[1])
            baza = out.get(nid, {}).get("descriere", descr)
            out.setdefault(nid, {})["descriere"] = baza.replace(_M, "")
    # [17.5-S, 618.1] nota Z VALIDATĂ scrisă înainte de 618 păstrează în bază «Raport Z <aaaa-ll-zz> casa <casa> nr <nr>» (OMFP 1802/2014 pct.69: nu se modifică); ecranul o
    # arată cu titlul de azi, cu data românească (`explicatie_raport_z`, sursa unică); forma AMEF (cu sufix) nu intră: potrivirea e ancorată pe tot textul
    if ids:
        cur.execute(f"SELECT id, descriere FROM {p}inregistrari WHERE id = ANY(%s) AND status = 'validata' AND descriere LIKE 'Raport Z %%'", (ids,))
        for r in cur.fetchall():
            nid, descr = (r["id"], r["descriere"]) if isinstance(r, dict) else (r[0], r[1])
            nou = raport_z_iso_afisat(descr)
            if nou:
                out.setdefault(nid, {})["descriere"] = nou
    # [17.5-Q3, 852] stornările și ieșirile de stoc validate scrise înainte de forma de azi (`explicatii_stoc_vechi`): referința întreagă la nota stornată și cantitatea
    # cu unitatea ei; în bază rămân cum au fost scrise
    for nid, nou in explicatii_stoc_vechi(cur, schema, ids).items():
        out.setdefault(nid, {})["descriere"] = nou
    return out


# ── [AC857] Repartizarea liniilor de cheltuieli ale entității fără scop patrimonial pe activități (OMFP 3103/2017) ──────────────────────
#: activitățile unei linii: AFSP (fără scop patrimonial, 100%), economic (0%) ori comun (procentul AFSP din cheia documentată, restul economic)
ACTIVITATI_ONG = ("AFSP", "economic", "comun")
TEMEI_REPARTIZARE = ("OMFP 3103/2017: evidența distinctă a veniturilor și cheltuielilor pe activitățile fără scop patrimonial și pe cele "
                     "economice; cheltuielile comune se repartizează după o cheie documentată")


def tabela_repartizari(cur):
    """Tabela `public.ong_repartizari` (migrarea 17.5-Z16) există pe baza curentă?"""
    cur.execute("SELECT to_regclass('public.ong_repartizari')")
    r = cur.fetchone()
    return (r[0] if not isinstance(r, dict) else list(r.values())[0]) is not None


def linii_cheltuieli_ong(cur, schema, tenant_id, nota_ids):
    """{nota_id: [{linie_id, debit, credit, suma, activitate, procent_afsp, temei}]} — liniile cu un cont de cheltuieli (clasa 6) ale notelor,
    cu repartizarea lor (None când nu e documentată). Numai citire."""
    if not nota_ids:
        return {}
    are = tabela_repartizari(cur)
    cur.execute(f"""SELECT l.id, l.inregistrare_id, l.cont_debit, l.cont_credit, l.suma{", r.activitate, r.procent_afsp, r.temei" if are else ""}
                      FROM {schema}.inregistrari_linii l
                      {"LEFT JOIN public.ong_repartizari r ON r.tenant_id = %s AND r.linie_id = l.id" if are else ""}
                     WHERE l.inregistrare_id = ANY(%s)
                       AND (split_part(l.cont_debit, '.', 1) LIKE '6%%' OR split_part(l.cont_credit, '.', 1) LIKE '6%%')
                     ORDER BY l.inregistrare_id, l.id""", ((tenant_id, list(nota_ids)) if are else (list(nota_ids),)))
    out = {}
    for r in cur.fetchall():
        r = tuple(r.values()) if isinstance(r, dict) else tuple(r)
        lid, nid, deb, cre, suma = r[:5]
        act, proc, temei = (r[5:8] if are else (None, None, None))
        out.setdefault(nid, []).append({"linie_id": lid, "debit": deb, "credit": cre, "suma": str(suma), "activitate": act,
                                        "procent_afsp": str(proc) if proc is not None else None, "temei": temei})
    return out


def salveaza_repartizare(conn, schema, tenant_id, linie_id, activitate, procent_afsp=None, temei=None):
    """[AC857] Atribuie linia de cheltuieli unei activități, cu temeiul ei; la «comun» procentul AFSP (strict între 0 și 100) și cheia
    documentată sunt obligatorii, iar diferența până la 100% revine activității economice. Refuz numit, nimic scris, la o valoare lipsă.
    -> {linie_id, activitate, procent_afsp, temei}. Nu face commit."""
    from core import erori as _erori
    act = str(activitate or "").strip()
    er = _erori.ErorileFormularului("Repartizarea nu s-a salvat")
    if act not in ACTIVITATI_ONG:
        er.camp("activitate", "Completează activitatea liniei: AFSP, economic sau comun.")
    proc = None
    if act == "comun":
        try:
            proc = Decimal(str(procent_afsp).replace(",", ".")) if str(procent_afsp or "").strip() else None
        except Exception:  # noqa: BLE001 — textul care nu e număr e un procent lipsă
            proc = None
        if proc is None or not (Decimal("0") < proc < Decimal("100")):
            er.camp("procent_afsp", "Completează procentul AFSP al cheltuielii comune (între 0 și 100); restul revine activității economice.")
    elif act == "AFSP":
        proc = Decimal("100")
    elif act == "economic":
        proc = Decimal("0")
    tm = " ".join(str(temei or "").split())
    if act == "comun" and not tm:
        er.camp("temei", "Completează cheia de repartizare documentată (temeiul): de exemplu suprafețele, orele ori contractul.")
    if er:
        raise _erori.CerereGresita(er.detaliu())
    if not tm:
        tm = "Activitatea %s, aleasă de contabil pe linia documentului" % act
    with conn.cursor() as cur:
        if not tabela_repartizari(cur):
            raise _erori.Conflict("Repartizarea pe activități nu e încă instalată pe server (migrarea 17.5-Z16).")
        cur.execute(f"""SELECT i.data FROM {schema}.inregistrari_linii l JOIN {schema}.inregistrari i ON i.id = l.inregistrare_id WHERE l.id = %s
                         AND (split_part(l.cont_debit, '.', 1) LIKE '6%%' OR split_part(l.cont_credit, '.', 1) LIKE '6%%')""", (int(linie_id),))
        linie = cur.fetchone()
        if not linie:
            raise _erori.Inexistent("Linia nu există în firmă sau nu e o linie de cheltuieli.")
        # [17.5-Z25, AC1063, găsit de GPT la N027] repartizarea schimbă rezultatul pe activități al lunii notei: o lună închisă n-o mai primește.
        # Lacătul lunii e cel al închiderii, deci o închidere pornită în același timp ori vede repartizarea, ori o refuză.
        from core import salarii_rectificare, uc_comun
        salarii_rectificare.blocheaza_luna(cur, schema, linie[0].year, linie[0].month)
        if uc_comun._perioada_blocata(conn, schema, linie[0]):
            raise _erori.Blocat(uc_comun.PERIOADA_INCHISA)
        cur.execute("""INSERT INTO public.ong_repartizari (tenant_id, linie_id, activitate, procent_afsp, temei) VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (tenant_id, linie_id) DO UPDATE SET activitate = EXCLUDED.activitate, procent_afsp = EXCLUDED.procent_afsp,
                       temei = EXCLUDED.temei""", (tenant_id, int(linie_id), act, proc, tm))
    return {"linie_id": int(linie_id), "activitate": act, "procent_afsp": str(proc), "temei": tm}
