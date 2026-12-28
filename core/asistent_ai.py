# -*- coding: utf-8 -*-
"""core/asistent_ai.py — [17.5-Z6, AC927, AC928] asistentul AI al cabinetului: un actor distinct de oameni, care PREGĂTEȘTE ciorne și nimic altceva.

Excepția hotărâtă de Costin (19.12.2026) de la «fără funcții noi până la pilot». Cerințele C1–C9 ale comenzii 17.5-Z6, pe scurt, și unde stau:
  C1 identitate și izolare  — `public.users.este_ai` + `users_ai_fara_acces` / `users_ai_identitate` (migrare_asistent_ai): fără parolă utilizabilă,
     fără adresă livrabilă (domeniul rezervat `.invalid`, RFC 2606), fără telefon; unic activ pe cabinet prin index (și la două activări simultane);
     sesiunea, autentificarea, linkurile magice, resetarea, profilul și accesul delegat refuză contul în `auth_api` / `uc_public` / `reset_parola`.
  C2 drepturi              — `users_ai_drepturi` (rol angajat, pregătește, nu validează, nu depune; NULL refuzat) și `verifica_operatia` la fiecare pas.
  C3 acord                 — `ai_acorduri`; versiunea reală e NEDEFINITĂ până la jurist (`VERSIUNE_REALA = None`), cea fictivă numai pe mediul de test
     dovedit; verificarea la recepție, la expediere și la finalizare, cu aceeași ordine a blocărilor ca retragerea.
  C4 pregătire             — regulile existente (contarea facturii `contare_facturi.contabilizeaza`, a liniei de extras `reconciliere_api.conteaza`,
     a bonului `uc_tenants.scrie_nota_bon`, a chitanței `casa_api.adauga`), cu autorul = asistentul AI (`iconta.utilizator`), într-o singură tranzacție
     cu legătura, coada, unitatea și rezervarea. Sursa economică e identificată persistent (`ai_surse` + `ai_aliasuri`).
  C5 incertitudine         — o singură lucrare «la om», cu motivul; nimic inventat, nicio plată alocată, nicio unitate comercială.
  C6 autor și oprire       — generația lucrării (`ai_lucrari.generatie`) și a actorului (`ai_actori.generatie`) invalidează rezultatele din zbor.
  C7 niveluri              — `termen` (ora României), calea rapidă de la 05:00 (`asistent_ai_job`).
  C8 / C9 preț și plafon   — `asistent_ai_pret` (funcția versionată unică), `ai_rezervari` sub blocarea comună pe firmă și lună, comutatorul comercial
     `ai_comutator` (implicit oprit; pornit numai în probe) și politica lunii `ai_politica_luna`.

ORDINEA BLOCĂRILOR (aceeași la expediere, la finalizare, la oprire și la retragere): 1) `ai_actori` (rândul actorului), 2) `ai_acorduri` ale firmei,
3) blocarea consultativă (firmă, lună) a plafonului, 4) `ai_lucrari` (rândul lucrării). Oprirea și retragerea iau 1) / 2) exclusiv, apoi 4)."""
import datetime
import hashlib
import json
import logging
import os
import uuid
from zoneinfo import ZoneInfo

import psycopg2
import psycopg2.extras as _E

from core import asistent_ai_pret as P
from core import erori as _erori

log = logging.getLogger(__name__)

FUS = ZoneInfo("Europe/Bucharest")
FURNIZOR = "anthropic"
#: [C3] versiunea reală a acordului rămâne nedefinită până la aprobarea juristului: cu ea None, nicio transmitere nu pleacă în producție
VERSIUNE_REALA = None
TEXT_REAL = None
VERSIUNE_PROBA = "proba-ac927-v1"
TEXT_PROBA = ("Acord de probă pentru asistentul AI (numai pe copia de test, fără date reale). Șeful cabinetului acceptă ca documentele "
              "firmei alese să fie trimise furnizorului de AI simulat, numai pentru pregătirea ciornelor. Acest text nu e valabil în producție; "
              "versiunea reală se aprobă de jurist.")
DOMENIU_TEHNIC = "asistent-ai.invalid"
NUME_AFISAT = "asistent AI"
TIPURI = ("bon", "chitanta", "extras_linie", "factura_primita")
NIVELURI = ("noapte", "imediat")
OPERATIE = "asistent_ai_pregatire"
#: [C6] cât rămâne o rezervare după termen, ca un rezultat întârziat să o poată încă găsi; după, o închide jobul (rezervare abandonată)
REZERVARE_DUPA_TERMEN = datetime.timedelta(hours=1)
STARI_IN_LUCRU = ("asteapta", "in_zbor")


class Refuz(_erori.Conflict):
    """Refuzul unei operații a asistentului AI, cu textul pentru om."""


# ─────────────────────────────── mediul și versiunea acordului (C3) ───────────────────────────────
def mediu_proba():
    """True numai pe un mediu de test DOVEDIT (`mediu_test.motive()` gol) cu furnizorul simulat setat: singurul loc unde versiunea fictivă e admisă."""
    from core import ai_client, mediu_test
    if mediu_test.motive():
        return False
    try:
        return bool(ai_client._director_simulat())
    except RuntimeError:
        return False


def versiunea_aplicabila():
    """(furnizor, versiune, text, sha256) aplicabile azi, ori None când nu există o versiune aprobată (refuzul explicit de la pornire)."""
    if mediu_proba():
        return FURNIZOR, VERSIUNE_PROBA, TEXT_PROBA, hashlib.sha256(TEXT_PROBA.encode("utf-8")).hexdigest()
    if VERSIUNE_REALA and TEXT_REAL:
        return FURNIZOR, VERSIUNE_REALA, TEXT_REAL, hashlib.sha256(TEXT_REAL.encode("utf-8")).hexdigest()
    return None


MOTIV_FARA_VERSIUNE = ("Asistentul AI nu poate trimite documente: textul acordului de prelucrare nu e încă aprobat de jurist. "
                       "Până atunci documentele le pregătește echipa.")


# ─────────────────────────────── utilitare ───────────────────────────────
def _cur(conn):
    return conn.cursor(cursor_factory=_E.RealDictCursor)


def _acum(acum=None):
    return acum or datetime.datetime.now(datetime.timezone.utc)


def luna_ro(moment):
    """Prima zi a lunii, în ora României, a unui moment."""
    local = moment.astimezone(FUS)
    return datetime.date(local.year, local.month, 1)


def _sistem(cur):
    """Schimbările de nume și stare ale contului AI trec numai de aici (declanșatorul `users_ai_identitate`)."""
    cur.execute("SELECT set_config('iconta.asistent_ai', 'da', true)")


def _cere_sef(cur, cabinet_id, sef_id):
    """C1: numai șeful cabinetului (administratorul activ, om) gestionează asistentul AI."""
    cur.execute("SELECT 1 FROM public.users WHERE id = %s AND accounting_firm_id = %s AND rol = 'admin_firma' AND activ AND NOT este_ai",
                (sef_id, cabinet_id))
    if cur.fetchone() is None:
        raise _erori.FaraDrept("Numai șeful cabinetului gestionează asistentul AI.")


def _firma_cabinetului(cur, cabinet_id, tenant_id):
    cur.execute("SELECT id, schema_name, nume FROM public.tenants WHERE id = %s AND accounting_firm_id = %s AND activ", (tenant_id, cabinet_id))
    r = cur.fetchone()
    if r is None:
        raise _erori.Inexistent("Firma nu e în portofoliul cabinetului.")
    return r


def _istoric(cur, user_id, actiune, facut_de, tenant_id=None):
    cur.execute("INSERT INTO public.ai_actori_istoric (user_id, actiune, tenant_id, facut_de) VALUES (%s, %s, %s, %s)",
                (user_id, actiune, tenant_id, facut_de))


def actorul(cur, cabinet_id, blocheaza=None):
    """Asistentul AI al cabinetului (cel activ, altfel ultimul creat), cu starea lui; None dacă nu există. `blocheaza` = 'share' | 'update'."""
    clauza = {"share": " FOR SHARE OF a", "update": " FOR UPDATE OF a"}.get(blocheaza, "")
    cur.execute("SELECT a.user_id, a.cabinet_id, a.generatie, a.oprit_explicit, u.activ, u.nume, "
                "'OP-' || lpad(o.cod::text, 6, '0') AS cod_operator "
                "FROM public.ai_actori a JOIN public.users u ON u.id = a.user_id LEFT JOIN public.operatori o ON o.cont_id = u.id "
                "WHERE a.cabinet_id = %s ORDER BY u.activ DESC, a.creat_la DESC, a.user_id DESC LIMIT 1" + clauza, (cabinet_id,))
    return cur.fetchone()


def e_ai(cur, user_id):
    cur.execute("SELECT este_ai FROM public.users WHERE id = %s", (user_id,))
    r = cur.fetchone()
    return bool(r and (r["este_ai"] if isinstance(r, dict) else r[0]))


def firme_alocate(cur, user_id):
    cur.execute("SELECT tenant_id FROM public.user_tenants WHERE user_id = %s ORDER BY tenant_id", (user_id,))
    return [r["tenant_id"] if isinstance(r, dict) else r[0] for r in cur.fetchall()]


# ─────────────────────────────── C1 / C2: actorul ───────────────────────────────
def creeaza(conn, cabinet_id, sef_id):
    """Asistentul AI al cabinetului: cont tehnic, fără invitație, parolă, adresă livrabilă, telefon ori notificări; drepturile fixe (C2)."""
    with _cur(conn) as cur:
        _cere_sef(cur, cabinet_id, sef_id)
        _sistem(cur)
        email = "ai-%s-%s@%s" % (cabinet_id, uuid.uuid4().hex[:16], DOMENIU_TEHNIC)
        cur.execute("SAVEPOINT ai_creare")
        try:
            cur.execute("INSERT INTO public.users (email, password_hash, nume, rol, accounting_firm_id, activ, este_ai, poate_pregati, poate_valida, "
                        "poate_depune, notificari_tipuri, parola_schimbata) VALUES (%s, '!', %s, 'angajat', %s, true, true, true, false, false, "
                        "'[]'::jsonb, true) RETURNING id", (email, NUME_AFISAT, cabinet_id))
        except psycopg2.errors.UniqueViolation:
            cur.execute("ROLLBACK TO SAVEPOINT ai_creare")
            raise Refuz("Cabinetul are deja un asistent AI activ.")
        uid = cur.fetchone()["id"]
        cur.execute("SELECT 'OP-' || lpad(cod::text, 6, '0') AS cod FROM public.operatori WHERE cont_id = %s", (uid,))
        cod = cur.fetchone()["cod"]
        cur.execute("UPDATE public.users SET nume = %s WHERE id = %s", ("%s (%s)" % (NUME_AFISAT, cod), uid))
        cur.execute("INSERT INTO public.ai_actori (user_id, cabinet_id, creat_de) VALUES (%s, %s, %s)", (uid, cabinet_id, sef_id))
        _istoric(cur, uid, "creat", sef_id)
    return {"user_id": uid, "cod_operator": cod}


def _actor_pentru_schimbare(cur, cabinet_id, sef_id):
    _cere_sef(cur, cabinet_id, sef_id)
    a = actorul(cur, cabinet_id, blocheaza="update")
    if a is None:
        raise _erori.Inexistent("Cabinetul nu are asistent AI.")
    return a


def _invalideaza(cur, actor_id, motiv, tenant_id=None, acord_ids=None):
    """C6: lucrările în lucru ale actorului (pe o firmă, ori pe acordurile date) trec pe «anulata», cu generația mărită: un rezultat întârziat nu
    mai găsește nici lucrarea, nici rezervarea; documentul rămâne omului. Nicio reluare implicită."""
    cond, par = ["actor_id = %s", "stare = ANY(%s)"], [actor_id, list(STARI_IN_LUCRU)]
    if tenant_id is not None:
        cond.append("tenant_id = %s"); par.append(tenant_id)
    if acord_ids is not None:
        cond.append("acord_id = ANY(%s)"); par.append(list(acord_ids))
    cur.execute("UPDATE public.ai_lucrari SET stare = 'anulata', generatie = generatie + 1, motiv = %s WHERE " + " AND ".join(cond) +
                " RETURNING id", [motiv] + par)
    ids = [r["id"] for r in cur.fetchall()]
    if ids:
        cur.execute("UPDATE public.ai_rezervari SET stare = 'eliberata', inchisa_la = now() WHERE lucrare_id = ANY(%s) AND stare = 'activa'", (ids,))
    return ids


def aloca(conn, cabinet_id, sef_id, tenant_id):
    """Firma intră în lucrul asistentului AI. Realocarea după ultima dezalocare repornește actorul oprit DIN LIPSĂ de firme, niciodată pe cel
    oprit explicit de șef (C2)."""
    with _cur(conn) as cur:
        a = _actor_pentru_schimbare(cur, cabinet_id, sef_id)
        _firma_cabinetului(cur, cabinet_id, tenant_id)
        cur.execute("INSERT INTO public.user_tenants (user_id, tenant_id) VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING tenant_id",
                    (a["user_id"], tenant_id))
        nou = cur.fetchone() is not None
        if nou:
            _istoric(cur, a["user_id"], "alocat", sef_id, tenant_id)
        if not a["activ"] and not a["oprit_explicit"]:
            _porneste(cur, a, sef_id)
    return {"alocat": nou}


def _porneste(cur, a, sef_id):
    _sistem(cur)
    cur.execute("SAVEPOINT ai_pornire")
    try:
        cur.execute("UPDATE public.users SET activ = true WHERE id = %s AND este_ai", (a["user_id"],))
    except psycopg2.errors.UniqueViolation:
        cur.execute("ROLLBACK TO SAVEPOINT ai_pornire")
        raise Refuz("Cabinetul are deja un asistent AI activ.")
    cur.execute("UPDATE public.ai_actori SET generatie = generatie + 1, oprit_explicit = false WHERE user_id = %s", (a["user_id"],))
    _istoric(cur, a["user_id"], "reactivat", sef_id)


def dezaloca(conn, cabinet_id, sef_id, tenant_id):
    """Firma iese din lucrul asistentului: lucrările ei în zbor se invalidează. La ultima firmă, actorul se oprește pe toate firmele; bifele fixe,
    istoricul și codul rămân (regula umană a celor zero firme NU i se aplică: nu i se golesc competențele)."""
    with _cur(conn) as cur:
        a = _actor_pentru_schimbare(cur, cabinet_id, sef_id)
        _firma_cabinetului(cur, cabinet_id, tenant_id)
        cur.execute("DELETE FROM public.user_tenants WHERE user_id = %s AND tenant_id = %s RETURNING tenant_id", (a["user_id"], tenant_id))
        if cur.fetchone() is None:
            return {"dezalocat": False}
        _istoric(cur, a["user_id"], "dezalocat", sef_id, tenant_id)
        cur.execute("UPDATE public.ai_actori SET generatie = generatie + 1 WHERE user_id = %s", (a["user_id"],))
        _invalideaza(cur, a["user_id"], "Firma a fost scoasă din lucrul asistentului AI.", tenant_id=tenant_id)
        if not firme_alocate(cur, a["user_id"]) and a["activ"]:
            _sistem(cur)
            cur.execute("UPDATE public.users SET activ = false WHERE id = %s", (a["user_id"],))
            _invalideaza(cur, a["user_id"], "Asistentul AI nu mai are nicio firmă.")
            _istoric(cur, a["user_id"], "oprit_fara_firme", sef_id)
    return {"dezalocat": True}


def opreste(conn, cabinet_id, sef_id):
    """Oprirea explicită: starea activă, generația mărită, lucrările în zbor invalidate (C6)."""
    with _cur(conn) as cur:
        a = _actor_pentru_schimbare(cur, cabinet_id, sef_id)
        if not a["activ"] and a["oprit_explicit"]:
            return {"oprit": False}
        _sistem(cur)
        cur.execute("UPDATE public.users SET activ = false WHERE id = %s", (a["user_id"],))
        cur.execute("UPDATE public.ai_actori SET generatie = generatie + 1, oprit_explicit = true WHERE user_id = %s", (a["user_id"],))
        _invalideaza(cur, a["user_id"], "Asistentul AI a fost oprit de șeful cabinetului.")
        _istoric(cur, a["user_id"], "oprit", sef_id)
    return {"oprit": True}


def reactiveaza(conn, cabinet_id, sef_id):
    """Repornirea: o generație nouă; ce era în zbor înainte de oprire nu mai poate fi salvat (C6). Fără firme, rămâne oprit."""
    with _cur(conn) as cur:
        a = _actor_pentru_schimbare(cur, cabinet_id, sef_id)
        if a["activ"]:
            return {"reactivat": False}
        if not firme_alocate(cur, a["user_id"]):
            raise Refuz("Alocă întâi cel puțin o firmă asistentului AI.")
        _porneste(cur, a, sef_id)
    return {"reactivat": True}


# ─────────────────────────────── C3: acordul ───────────────────────────────
def acord_aplicabil(cur, cabinet_id, tenant_id, blocheaza=False):
    """Acordul nevretras pentru cabinet + firmă + furnizorul și versiunea aplicabile azi; None = transmiterea e refuzată. Acordul pe A nu acoperă B."""
    v = versiunea_aplicabila()
    if v is None:
        return None
    cur.execute("SELECT id, furnizor, versiune, text_sha256, acceptat_de, acceptat_la FROM public.ai_acorduri WHERE cabinet_id = %s AND tenant_id = %s "
                "AND furnizor = %s AND versiune = %s AND text_sha256 = %s AND retras_la IS NULL" + (" FOR SHARE" if blocheaza else ""),
                (cabinet_id, tenant_id, v[0], v[1], v[3]))
    return cur.fetchone()


def accepta_acord(conn, cabinet_id, sef_id, tenant_id, versiune, text_sha256):
    """Acceptarea scrisă a șefului, pentru textul exact afișat (versiune + amprenta textului). Termenii generali nu o înlocuiesc."""
    v = versiunea_aplicabila()
    if v is None:
        raise Refuz(MOTIV_FARA_VERSIUNE)
    if (versiune, text_sha256) != (v[1], v[3]):
        raise Refuz("Textul acordului s-a schimbat între timp: citește-l din nou și acceptă versiunea afișată acum.")
    with _cur(conn) as cur:
        _cere_sef(cur, cabinet_id, sef_id)
        _firma_cabinetului(cur, cabinet_id, tenant_id)
        cur.execute("INSERT INTO public.ai_acorduri (cabinet_id, tenant_id, furnizor, versiune, text_acord, text_sha256, acceptat_de) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (cabinet_id, tenant_id, furnizor, versiune) WHERE retras_la IS NULL DO NOTHING "
                    "RETURNING id", (cabinet_id, tenant_id, v[0], v[1], v[2], v[3], sef_id))
        r = cur.fetchone()
    return {"acord_id": r["id"] if r else None, "nou": r is not None}


def retrage_acord(conn, cabinet_id, sef_id, tenant_id):
    """Retragerea: ia acordurile firmei exclusiv (aceeași ordine ca expedierea), le închide și oprește lucrările lor încă în lucru. Ce s-a transmis
    deja nu se poate retrage retroactiv; rezultatul lui întârziat e ignorat la finalizare."""
    with _cur(conn) as cur:
        _cere_sef(cur, cabinet_id, sef_id)
        _firma_cabinetului(cur, cabinet_id, tenant_id)
        a = actorul(cur, cabinet_id, blocheaza="share")
        cur.execute("SELECT id FROM public.ai_acorduri WHERE cabinet_id = %s AND tenant_id = %s AND retras_la IS NULL FOR UPDATE",
                    (cabinet_id, tenant_id))
        ids = [r["id"] for r in cur.fetchall()]
        if not ids:
            return {"retrase": 0, "oprite": 0}
        cur.execute("UPDATE public.ai_acorduri SET retras_de = %s, retras_la = now() WHERE id = ANY(%s)", (sef_id, ids))
        oprite = _invalideaza(cur, a["user_id"], "Acordul de prelucrare a fost retras.", acord_ids=ids) if a else []
        if a:   # lucrările încă neexpediate ale firmei nu au acord legat: le oprește tot retragerea
            oprite += _invalideaza(cur, a["user_id"], "Acordul de prelucrare a fost retras.", tenant_id=tenant_id)
    return {"retrase": len(ids), "oprite": len(oprite)}


def istoric_acorduri(cur, cabinet_id, tenant_id=None):
    cur.execute("SELECT a.id, a.tenant_id, t.nume AS firma, a.furnizor, a.versiune, a.text_sha256, a.acceptat_la, a.retras_la, "
                "COALESCE(NULLIF(btrim(concat_ws(' ', ua.prenume, ua.nume)), ''), ua.email) AS acceptant "
                "FROM public.ai_acorduri a JOIN public.tenants t ON t.id = a.tenant_id LEFT JOIN public.users ua ON ua.id = a.acceptat_de "
                "WHERE a.cabinet_id = %s AND (%s::integer IS NULL OR a.tenant_id = %s) ORDER BY a.acceptat_la DESC, a.id DESC",
                (cabinet_id, tenant_id, tenant_id))
    return cur.fetchall()


# ─────────────────────────────── C7: termenul ───────────────────────────────
def setari(cur):
    cur.execute("SELECT prag, scadenta, rapid FROM public.ai_setari WHERE id = 1")
    r = cur.fetchone()
    if r is None:
        return datetime.time(20, 0), datetime.time(7, 0), datetime.time(5, 0)
    return r["prag"], r["scadenta"], r["rapid"]


def termen(primita_la, prag=datetime.time(20, 0), scadenta=datetime.time(7, 0)):
    """PURĂ. Termenul promis, în timp civil Europe/Bucharest: primită până la `prag` inclusiv (la minut) -> ziua următoare la `scadenta`; după prag ->
    peste două zile calendaristice la `scadenta`. Schimbarea orei, a lunii și a anului se calculează pe calendar, nu în ore scurse."""
    local = primita_la.astimezone(FUS)
    zile = 1 if local.time().replace(second=0, microsecond=0) <= prag else 2
    zi = local.date() + datetime.timedelta(days=zile)
    return datetime.datetime.combine(zi, scadenta, tzinfo=FUS)


def seteaza_ore(conn, sef_sau_admin_id, prag, scadenta, rapid):
    """Cele trei ore ale nivelurilor; termenele deja promise (salvate pe lucrare) nu se mută."""
    with _cur(conn) as cur:
        cur.execute("INSERT INTO public.ai_setari (id, prag, scadenta, rapid, schimbat_de) VALUES (1, %s, %s, %s, %s) ON CONFLICT (id) DO UPDATE "
                    "SET prag = EXCLUDED.prag, scadenta = EXCLUDED.scadenta, rapid = EXCLUDED.rapid, schimbat_de = EXCLUDED.schimbat_de, "
                    "schimbat_la = now()", (prag, scadenta, rapid, sef_sau_admin_id))


# ─────────────────────────────── C4: sursa economică ───────────────────────────────
def _norm(s):
    return "".join(ch for ch in str(s or "").upper() if ch.isalnum())


def cheie_factura(cui, serie, numar, data):
    """Identitatea canonică a unei facturi primite: furnizorul, numărul întreg (serie + număr, fără spații și semne) și data emiterii. Aceeași
    factură venită din SPV și fotografiată dă aceeași cheie; fără CUI, număr ori dată identitatea e incertă."""
    c, n = _norm(cui).removeprefix("RO"), _norm(serie) + _norm(numar)
    if not c or not n or not data:
        return None
    return "fp:%s:%s:%s" % (c, n, str(data)[:10])


def _alias(cur, tenant_id, fel, alias):
    cur.execute("SELECT s.* FROM public.ai_aliasuri a JOIN public.ai_surse s ON s.id = a.sursa_id WHERE a.tenant_id = %s AND a.fel = %s AND a.alias = %s",
                (tenant_id, fel, str(alias)))
    return cur.fetchone()


def sursa(cur, cabinet_id, tenant_id, tip, cheie, aliasuri, incerta=False):
    """Sursa economică persistentă (cabinet, firmă, tip, cheie canonică) și aliasurile ei. Un alias deja legat întoarce sursa lui (importul repetat
    nu creează a doua sursă). Nu folosește apelul, modelul, nivelul, canalul, luna, tentativa ori activarea actorului."""
    for fel, alias in aliasuri:
        s = _alias(cur, tenant_id, fel, alias)
        if s:
            return s
    cur.execute("INSERT INTO public.ai_surse (cabinet_id, tenant_id, tip, cheie, incerta) VALUES (%s, %s, %s, %s, %s) "
                "ON CONFLICT (cabinet_id, tenant_id, tip, cheie) DO UPDATE SET cheie = EXCLUDED.cheie RETURNING *",
                (cabinet_id, tenant_id, tip, cheie, incerta))
    s = cur.fetchone()
    for fel, alias in aliasuri:
        cur.execute("INSERT INTO public.ai_aliasuri (tenant_id, fel, alias, sursa_id) VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    (tenant_id, fel, str(alias), s["id"]))
    return s


def identifica(cur, schema, cabinet_id, tenant_id, tip, document_id):
    """Sursa unui document existent al firmei, după tipul lui. -> rândul din ai_surse. Identitatea incertă e marcată `incerta` (C4): omul o lămurește
    înaintea unei a doua pregătiri."""
    s = '"%s".' % schema.replace('"', "")
    if tip == "extras_linie":
        cur.execute("SELECT id FROM " + s + "extras_linii WHERE id = %s", (document_id,))
        if not cur.fetchone():
            raise _erori.Inexistent("Linia de extras nu există.")
        # două linii legitime cu valori identice rămân două surse: cheia e linia importată, nu suma ori data
        return sursa(cur, cabinet_id, tenant_id, tip, "extras:%s" % document_id, [("extras_linie", document_id)])
    if tip == "factura_primita":
        cur.execute("SELECT f.id, f.tert_cui, f.serie, f.numar, f.data_emitere, e.id AS efactura_id FROM " + s + "facturi f LEFT JOIN " + s +
                    "efactura_primite e ON e.factura_id = f.id WHERE f.id = %s AND f.directie = 'primita' ORDER BY e.id LIMIT 1", (document_id,))
        f = cur.fetchone()
        if not f:
            raise _erori.Inexistent("Factura primită nu există.")
        cheie = cheie_factura(f["tert_cui"], f["serie"], f["numar"], f["data_emitere"])
        aliasuri = [("factura", f["id"])] + ([("efactura", f["efactura_id"])] if f["efactura_id"] else [])
        return sursa(cur, cabinet_id, tenant_id, tip, cheie or "factura-incerta:%s" % f["id"], aliasuri, incerta=cheie is None)
    if tip in ("bon", "chitanta"):
        cur.execute("SELECT id, tip, cui, data, total, numar_document, factura_id FROM " + s + "bonuri WHERE id = %s", (document_id,))
        b = cur.fetchone()
        if not b or (b["tip"] or "bon") != ("chitanta" if tip == "chitanta" else "bon"):
            raise _erori.Inexistent("Documentul fotografiat nu există.")
        if b["numar_document"] and b["cui"] and b["data"]:
            cheie, incerta = "%s:%s:%s:%s:%s" % (tip, _norm(b["cui"]).removeprefix("RO"), _norm(b["numar_document"]), b["data"], b["total"]), False
        else:
            cheie = "%s-foto:%s" % (tip, b["id"])
            # un alt document cu același furnizor, aceeași dată și același total, fără număr: aceeași operațiune ori alta — nu se știe
            cur.execute("SELECT count(*) AS n FROM " + s + "bonuri WHERE id <> %s AND tip = %s AND cui IS NOT DISTINCT FROM %s AND data IS NOT DISTINCT FROM %s "
                        "AND total = %s", (b["id"], b["tip"], b["cui"], b["data"], b["total"]))
            incerta = cur.fetchone()["n"] > 0 or not b["data"]
        return sursa(cur, cabinet_id, tenant_id, tip, cheie, [("bon", b["id"])], incerta=incerta)
    raise _erori.CerereGresita("Tipul documentului nu e pregătit de asistentul AI.")


# ─────────────────────────────── C9: politica lunii și comutatorul ───────────────────────────────
def comutator(cur):
    """Ultima setare comercială; implicit oprită (niciun rând)."""
    cur.execute("SELECT id, pornit, versiune, proba, setat_la FROM public.ai_comutator ORDER BY setat_la DESC, id DESC LIMIT 1")
    return cur.fetchone()


def seteaza_comutator(conn, admin_id, pornit, motiv):
    """O singură setare comercială. Pornirea e permisă NUMAI în probe (mediul de test dovedit): lansarea comercială cere confirmarea lui Costin după
    măsurarea AC928, textele aprobate și dovada informării cu cel puțin 30 de zile înainte (comanda 17.5-Z6, C9)."""
    if pornit and not mediu_proba():
        raise Refuz("Noua grilă a asistentului AI se pornește numai în probe. Lansarea comercială cere confirmarea lui Costin, textele aprobate "
                    "și informarea cabinetelor cu cel puțin 30 de zile înainte.")
    with _cur(conn) as cur:
        cur.execute("INSERT INTO public.ai_comutator (pornit, versiune, motiv, proba, setat_de) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                    (bool(pornit), P.VERSIUNE, motiv, mediu_proba(), admin_id))
        return cur.fetchone()["id"]


def politica(cur, cabinet_id, luna, fixeaza=False):
    """Politica aplicabilă cabinetului într-o lună: 'z25' (regimul vechi) ori 'ai_v1'. O lună deja fixată rămâne cum a fost (recalcularea unei luni
    trecute nu folosește setarea de azi); o lună nouă se fixează la prima pregătire salvată (`fixeaza`). Noua grilă se aplică numai de la începutul
    unei luni în care comutatorul era pornit, numai cabinetului informat (cel protejat ori neinformat rămâne pe regimul vechi)."""
    cur.execute("SELECT to_regclass('public.ai_politica_luna') IS NOT NULL AS exista")
    r = cur.fetchone()
    if not (r["exista"] if isinstance(r, dict) else r[0]):   # înaintea migrării: regimul vechi, neschimbat
        return "z25", P.VERSIUNE
    cur.execute("SELECT politica, versiune FROM public.ai_politica_luna WHERE cabinet_id = %s AND luna = %s", (cabinet_id, luna))
    r = cur.fetchone()
    if r:
        return r["politica"], r["versiune"]
    c = comutator(cur)
    nou = bool(c and c["pornit"] and c["setat_la"].astimezone(FUS).date() <= luna)
    if nou:
        cur.execute("SELECT informat_la, protejat_pana FROM public.ai_informari WHERE cabinet_id = %s", (cabinet_id,))
        inf = cur.fetchone()
        nou = bool(inf and inf["informat_la"].astimezone(FUS).date() <= luna - datetime.timedelta(days=30)
                   and (inf["protejat_pana"] is None or inf["protejat_pana"] < luna))
    pol = ("ai_v1" if nou else "z25", P.VERSIUNE)
    if fixeaza:
        cur.execute("INSERT INTO public.ai_politica_luna (cabinet_id, luna, politica, versiune, comutator_id) VALUES (%s, %s, %s, %s, %s) "
                    "ON CONFLICT DO NOTHING", (cabinet_id, luna, pol[0], pol[1], c["id"] if c else None))
        return politica(cur, cabinet_id, luna)
    return pol


# ─────────────────────────────── C8 / C9: plafon, rezervări, unități ───────────────────────────────
def _blocheaza_luna(cur, tenant_id, luna):
    cur.execute("SELECT pg_advisory_xact_lock(%s, %s)", (int(tenant_id), luna.year * 100 + luna.month))


def plafon_bani(cur, tenant_id, luna):
    """Plafonul suplimentului AI al firmei pe lună, în bani; implicit 0 (cele 30 gratuite peste noapte rămân permise)."""
    cur.execute("SELECT plafon_bani FROM public.ai_plafoane WHERE tenant_id = %s AND luna = %s", (tenant_id, luna))
    r = cur.fetchone()
    return r["plafon_bani"] if r else 0


def seteaza_plafon(conn, cabinet_id, sef_id, tenant_id, luna, lei):
    bani = P.bani_din_lei(lei)
    with _cur(conn) as cur:
        _cere_sef(cur, cabinet_id, sef_id)
        _firma_cabinetului(cur, cabinet_id, tenant_id)
        _blocheaza_luna(cur, tenant_id, luna)
        cur.execute("INSERT INTO public.ai_plafoane (tenant_id, luna, plafon_bani, setat_de) VALUES (%s, %s, %s, %s) ON CONFLICT (tenant_id, luna) "
                    "DO UPDATE SET plafon_bani = EXCLUDED.plafon_bani, setat_de = EXCLUDED.setat_de, setat_la = now()", (tenant_id, luna, bani, sef_id))
    return bani


def ocupate(cur, tenant_id, luna):
    """(N, I) ale firmei pe lună: unitățile finalizate numărate + rezervările active, pe nivel (aceeași numărătoare pentru contor, plafon și factură)."""
    cur.execute("SELECT nivel, count(*) AS n FROM (SELECT nivel FROM public.ai_unitati WHERE tenant_id = %s AND luna = %s AND numarata "
                "UNION ALL SELECT nivel FROM public.ai_rezervari WHERE tenant_id = %s AND luna = %s AND stare = 'activa') x GROUP BY nivel",
                (tenant_id, luna, tenant_id, luna))
    d = {r["nivel"]: r["n"] for r in cur.fetchall()}
    return d.get("noapte", 0), d.get("imediat", 0)


def _gratuit(cur, cabinet_id, luna):
    from core import abonament as A, facturare_cabinete as F
    g = A.gratuitatea(luna, F.gratuitati(cur, cabinet_id))
    return bool(g and g.documente_gratuite)


def _anunta_sef(cur, cabinet_id, tenant_id, luna, fel, text):
    """Un singur anunț pe firmă, lună și fel (cotă / plafon), către șefii cabinetului."""
    cur.execute("INSERT INTO public.ai_anunturi (tenant_id, luna, fel) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING RETURNING fel", (tenant_id, luna, fel))
    if cur.fetchone() is None:
        return False
    cur.execute("SELECT id FROM public.users WHERE accounting_firm_id = %s AND rol = 'admin_firma' AND activ AND NOT este_ai", (cabinet_id,))
    for r in cur.fetchall():
        cur.execute("INSERT INTO public.notificari (user_id, tip, text, link, de_livrat) VALUES (%s, 'limita_documente', %s, 'deschide:asistenti', true)",
                    (r["id"], text))
    return True


def rezerva(cur, lucrare, luna, acum=None):
    """C9: rezervă ATOMIC locul (gratuit ori plătit) înaintea apelului, sub blocarea comună pe firmă și lună: totalul proiectat al unităților
    finalizate și rezervate nu depășește plafonul în bani. O rezervare activă pe aceeași generație nu se dublează. -> (True, None) ori (False, motiv)."""
    _blocheaza_luna(cur, lucrare["tenant_id"], luna)
    cur.execute("SELECT * FROM public.ai_rezervari WHERE lucrare_id = %s FOR UPDATE", (lucrare["id"],))
    r = cur.fetchone()
    if r and r["stare"] == "activa" and r["generatie"] == lucrare["generatie"] and r["luna"] == luna:
        return True, None
    n, i = ocupate(cur, lucrare["tenant_id"], luna)
    if r and r["stare"] == "activa" and r["luna"] != luna:   # rezervarea traversează luna: se mută, fără dublarea locului
        n, i = n, i
    pol, ver = politica(cur, lucrare["cabinet_id"], luna)
    cost = P.cost_urmatoarei(n, i, lucrare["nivel"], _gratuit(cur, lucrare["cabinet_id"], luna), ver)
    total = P.calcul(n + (lucrare["nivel"] == "noapte"), i + (lucrare["nivel"] == "imediat"), _gratuit(cur, lucrare["cabinet_id"], luna), ver)["total"]
    plafon = plafon_bani(cur, lucrare["tenant_id"], luna)
    if cost > 0 and total > plafon:
        firma = _nume_firma(cur, lucrare["tenant_id"])
        text = ("%s: plafonul suplimentului AI pe %02d.%d (%s) nu mai acoperă documentul următor (%s). Documentele rămân echipei; "
                "poți mări plafonul din Asistenți › Asistent AI." % (firma, luna.month, luna.year, _lei(plafon), _lei(cost)))
        _anunta_sef(cur, lucrare["cabinet_id"], lucrare["tenant_id"], luna, "plafon", text)
        return False, "Plafonul suplimentului AI al firmei pe luna aceasta nu acoperă documentul (%s)." % _lei(cost)
    if pol == "ai_v1" and n + i + 1 == P.INCLUSE:   # avertizarea de cotă, din registrul comercial; unită cu plafonul când pragurile coincid
        from core.common import cate
        text = "%s: în %02d.%d s-au folosit %s." % (_nume_firma(cur, lucrare["tenant_id"]), luna.month, luna.year,
                                                  cate(P.INCLUSE, "document pregătit de AI inclus", "documente pregătite de AI incluse"))
        if plafon == 0:
            text += " Plafonul suplimentului e 0 lei: următoarele documente rămân echipei până îl mărești."
            _anunta_sef(cur, lucrare["cabinet_id"], lucrare["tenant_id"], luna, "plafon", text)
        else:
            _anunta_sef(cur, lucrare["cabinet_id"], lucrare["tenant_id"], luna, "cota", text)
    expira = max(lucrare["termen"], _acum(acum)) + REZERVARE_DUPA_TERMEN
    cur.execute("INSERT INTO public.ai_rezervari (lucrare_id, cabinet_id, tenant_id, luna, nivel, stare, generatie, expira_la) "
                "VALUES (%s, %s, %s, %s, %s, 'activa', %s, %s) ON CONFLICT (lucrare_id) DO UPDATE SET luna = EXCLUDED.luna, stare = 'activa', "
                "generatie = EXCLUDED.generatie, expira_la = EXCLUDED.expira_la, inchisa_la = NULL, creata_la = now()",
                (lucrare["id"], lucrare["cabinet_id"], lucrare["tenant_id"], luna, lucrare["nivel"], lucrare["generatie"], expira))
    return True, None


def _lei(bani):
    from core.pdf_util import bani as _b
    return _b(P.lei(bani), "lei")


def _nume_firma(cur, tenant_id):
    cur.execute("SELECT nume FROM public.tenants WHERE id = %s", (tenant_id,))
    r = cur.fetchone()
    return r["nume"] if r else "Firma"


def elibereaza(cur, lucrare_id):
    cur.execute("UPDATE public.ai_rezervari SET stare = 'eliberata', inchisa_la = now() WHERE lucrare_id = %s AND stare = 'activa'", (lucrare_id,))


def numaratoare(cur, cabinet_id, luna):
    """Contorul / factura cabinetului pe o lună, din registrul unităților finalizate (nu din AC928): {firma: (N, I)} și calculul versionat."""
    pol, ver = politica(cur, cabinet_id, luna)
    cur.execute("SELECT tenant_id, nivel, count(*) AS n FROM public.ai_unitati WHERE cabinet_id = %s AND luna = %s AND numarata AND NOT proba "
                "GROUP BY tenant_id, nivel", (cabinet_id, luna))
    pe = {}
    for r in cur.fetchall():
        n, i = pe.get(r["tenant_id"], (0, 0))
        pe[r["tenant_id"]] = (n + r["n"], i) if r["nivel"] == "noapte" else (n, i + r["n"])
    return {"politica": pol, "versiune": ver, "pe_firma": [{"n": n, "i": i} for n, i in pe.values()], **P.cabinet(pe, _gratuit(cur, cabinet_id, luna), ver)}


def rand_factura(cur, cabinet_id, luna_incheiata):
    """Rândul unic de pe factura cabinetului pentru AI (cantități pe nivel, număr peste limită, ambele subtotaluri), numai sub politica nouă și numai
    dacă suma e pozitivă. Abonamentul nu se schimbă."""
    nr = numaratoare(cur, cabinet_id, luna_incheiata)
    if nr["politica"] != "ai_v1" or nr["total"] <= 0:
        return None
    return {"fel": "documente pregătite de AI", "luna": luna_incheiata, "cantitate": nr["noapte"] + nr["imediat"], "noapte": nr["noapte"],
            "imediat": nr["imediat"], "peste": nr["peste"], "baza": str(P.lei(nr["baza"])), "adaos": str(P.lei(nr["adaos"])), "suma": P.lei(nr["total"]),
            "versiune": nr["versiune"], "pe_firma": [[x["n"], x["i"]] for x in nr["pe_firma"]]}


# ─────────────────────────────── recepția lucrării (C4, C7) ───────────────────────────────
def _actor_lucru(cur, cabinet_id, tenant_id, blocheaza=None):
    """Actorul activ, alocat firmei: altfel None (firma nealocată nu produce nici cerere, nici ciornă, nici consum)."""
    a = actorul(cur, cabinet_id, blocheaza=blocheaza)
    if not a or not a["activ"] or tenant_id not in firme_alocate(cur, a["user_id"]):
        return None
    return a


def primeste(conn, cabinet_id, tenant_id, tip, document_id, nivel="noapte", ceruta_de=None, acum=None):
    """Lucrarea pentru un document (la sosire ori la cererea șefului). «Imediat» numai la cererea explicită a șefului, cu prețul și plafonul verificate
    înainte. Termenul se fixează acum și nu se mai mută. Aceeași sursă nu primește a doua lucrare. -> dict lucrare (cu `refuz` când nu se primește)."""
    acum = _acum(acum)
    if nivel not in NIVELURI:
        raise _erori.CerereGresita("Nivelul e «peste noapte» ori «imediat».")
    with _cur(conn) as cur:
        if nivel == "imediat":
            if ceruta_de is None:
                raise _erori.CerereGresita("Pregătirea imediată se cere explicit de șeful cabinetului.")
            _cere_sef(cur, cabinet_id, ceruta_de)
        t = _firma_cabinetului(cur, cabinet_id, tenant_id)
        a = _actor_lucru(cur, cabinet_id, tenant_id, blocheaza="share")
        if a is None:
            return {"refuz": "Asistentul AI nu e activ pe firma aceasta."}
        if acord_aplicabil(cur, cabinet_id, tenant_id) is None:
            return {"refuz": MOTIV_FARA_VERSIUNE if versiunea_aplicabila() is None else
                    "Firma nu are acordul de prelucrare acceptat pentru versiunea de acum. Șeful cabinetului îl acceptă din Asistenți › Asistent AI."}
        s = identifica(cur, t["schema_name"], cabinet_id, tenant_id, tip, document_id)
        cur.execute("SELECT * FROM public.ai_lucrari WHERE sursa_id = %s AND stare <> 'anulata'", (s["id"],))
        ex = cur.fetchone()
        if ex:
            return dict(ex, existenta=True)
        prag, scad, _rapid = setari(cur)
        cur.execute("SAVEPOINT ai_lucrare")
        try:
            cur.execute("INSERT INTO public.ai_lucrari (cabinet_id, tenant_id, sursa_id, actor_id, nivel, ceruta_de, primita_la, termen, stare, gen_actor, motiv) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *",
                        (cabinet_id, tenant_id, s["id"], a["user_id"], nivel, ceruta_de, acum, termen(acum, prag, scad),
                         "la_om" if s["incerta"] else "asteapta", a["generatie"],
                         "Identitatea documentului e incertă (un document la fel, fără număr): lămurește-l înaintea pregătirii." if s["incerta"] else None))
        except psycopg2.errors.UniqueViolation:     # două declanșări simultane pe aceeași sursă: o singură lucrare
            cur.execute("ROLLBACK TO SAVEPOINT ai_lucrare")
            cur.execute("SELECT * FROM public.ai_lucrari WHERE sursa_id = %s AND stare <> 'anulata'", (s["id"],))
            return dict(cur.fetchone(), existenta=True)
        l = cur.fetchone()
        if nivel == "imediat" and l["stare"] == "asteapta":
            ok, motiv = rezerva(cur, l, luna_ro(acum), acum)
            if not ok:
                cur.execute("UPDATE public.ai_lucrari SET stare = 'la_om', motiv = %s WHERE id = %s RETURNING *", (motiv, l["id"]))
                l = cur.fetchone()
    return dict(l)


# ─────────────────────────────── expedierea și finalizarea (C2, C3, C6) ───────────────────────────────
def _lucrare(cur, lucrare_id, blocheaza=False):
    cur.execute("SELECT l.*, s.tip, s.cheie, t.schema_name FROM public.ai_lucrari l JOIN public.ai_surse s ON s.id = l.sursa_id "
                "JOIN public.tenants t ON t.id = l.tenant_id WHERE l.id = %s" + (" FOR UPDATE OF l" if blocheaza else ""), (lucrare_id,))
    return cur.fetchone()


def _la_om(cur, l, motiv):
    elibereaza(cur, l["id"])
    cur.execute("UPDATE public.ai_lucrari SET stare = 'la_om', motiv = %s, generatie = generatie + 1 WHERE id = %s", (motiv[:500], l["id"]))
    return {"stare": "la_om", "motiv": motiv}


def _verifica_operatia(cur, l, acord_id=None):
    """C2 / C3: la FIECARE operație, pe server, din lucrarea persistată (niciodată din datele furnizorului ori ale solicitantului): cabinetul, firma
    activă, alocarea, starea și generația actorului și acordul aplicabil. Ia blocările în ordinea comună. -> (actor, acord) ori (None, motiv)."""
    a = _actor_lucru(cur, l["cabinet_id"], l["tenant_id"], blocheaza="share")
    if a is None or a["user_id"] != l["actor_id"]:
        return None, "Asistentul AI nu mai e activ pe firma aceasta."
    if a["generatie"] != l["gen_actor"]:
        return None, "Asistentul AI a fost oprit și repornit între timp: lucrarea veche nu se mai salvează."
    ac = acord_aplicabil(cur, l["cabinet_id"], l["tenant_id"], blocheaza=True)
    if ac is None or (acord_id is not None and ac["id"] != acord_id):
        return None, "Acordul de prelucrare al firmei nu mai e valabil pentru furnizorul și versiunea de acum."
    return a, ac


def cerere_minima(cur, l):
    """C3: numai ce trebuie pregătirii documentului alocat (citirea minimă), fără secrete, fără alte documente și fără identificatori personali
    în metadate: identificatorul cererii e opac (amprenta lucrării), nu numele firmei, al omului ori adresa."""
    s = '"%s".' % l["schema_name"].replace('"', "")
    doc_id = int(_alias_id(cur, l))
    date = {}
    if l["tip"] in ("bon", "chitanta"):
        cur.execute("SELECT data, total, tva_11, tva_21, articole FROM " + s + "bonuri WHERE id = %s", (doc_id,))
        r = cur.fetchone() or {}
        date = {"data": str(r.get("data")), "total": str(r.get("total")), "tva": str((r.get("tva_11") or 0) + (r.get("tva_21") or 0)),
                "articole": [{"denumire": a.get("denumire"), "valoare": a.get("valoare")} for a in (r.get("articole") or [])]}
    elif l["tip"] == "extras_linie":
        cur.execute("SELECT data, suma, tip, descriere FROM " + s + "extras_linii WHERE id = %s", (doc_id,))
        r = cur.fetchone() or {}
        date = {"data": str(r.get("data")), "suma": str(r.get("suma")), "sens": r.get("tip"), "descriere": (r.get("descriere") or "")[:200]}
    elif l["tip"] == "factura_primita":
        cur.execute("SELECT data_emitere, total, moneda FROM " + s + "facturi WHERE id = %s", (doc_id,))
        r = cur.fetchone() or {}
        date = {"data": str(r.get("data_emitere")), "total": str(r.get("total")), "moneda": r.get("moneda")}
    opac = hashlib.sha256(("ai-lucrare:%s:%s" % (l["id"], l["generatie"])).encode()).hexdigest()[:24]
    return {"id_cerere": opac, "tip": l["tip"], "date": date}


def _alias_id(cur, l):
    fel = {"bon": "bon", "chitanta": "bon", "extras_linie": "extras_linie", "factura_primita": "factura"}[l["tip"]]
    cur.execute("SELECT alias FROM public.ai_aliasuri WHERE sursa_id = %s AND fel = %s ORDER BY legat_la LIMIT 1", (l["sursa_id"], fel))
    return cur.fetchone()["alias"]


def expediaza(conn, lucrare_id, cale, acum=None):
    """Autorizarea PORNIRII apelului, la expedierea efectivă (nu doar la programare), serializată cu oprirea și retragerea prin ordinea blocărilor:
    actorul, acordul, plafonul (rezervarea atomică), lucrarea. -> {"cerere", "generatie", "acord_id"} ori {"refuz": motiv} (zero apeluri)."""
    acum = _acum(acum)
    with _cur(conn) as cur:
        l = _lucrare(cur, lucrare_id)
        if l is None or l["stare"] not in STARI_IN_LUCRU:
            return {"refuz": "Lucrarea nu mai e de pregătit."}
        if cale == "lot" and l["stare"] != "asteapta":
            return {"refuz": "Lucrarea e deja trimisă."}
        a, ac = _verifica_operatia(cur, l)
        if a is None:
            l = _lucrare(cur, lucrare_id, blocheaza=True)
            if l["stare"] in STARI_IN_LUCRU:
                _la_om(cur, l, ac)
            return {"refuz": ac}
        ok, motiv = rezerva(cur, l, luna_ro(acum), acum)
        l = _lucrare(cur, lucrare_id, blocheaza=True)
        if l["stare"] not in STARI_IN_LUCRU:
            return {"refuz": "Lucrarea nu mai e de pregătit."}
        if not ok:
            _la_om(cur, l, motiv)
            return {"refuz": motiv}
        if _preluata(cur, l):
            _inchide_preluata(cur, l)
            return {"refuz": "Documentul a fost preluat de un om."}
        cur.execute("UPDATE public.ai_lucrari SET stare = 'in_zbor', expediata_la = COALESCE(expediata_la, %s), cale = %s, acord_id = %s, "
                    "rapid_la = CASE WHEN %s = 'rapid' THEN COALESCE(rapid_la, %s) ELSE rapid_la END WHERE id = %s",
                    (acum, cale, ac["id"], cale, acum, l["id"]))
        return {"cerere": cerere_minima(cur, l), "generatie": l["generatie"], "acord_id": ac["id"], "lucrare_id": l["id"]}


def masoara(conn, raspuns, lucrare, cale, document=None):
    """AC928: fiecare apel distinct (și cel fără rezultat comercial), cu firma, documentul opac, operația, modelul, tokenii, categoria și costul;
    același răspuns repetat nu se dublează (cheia = id-ul apelului); costul necunoscut rămâne necunoscut (NULL), nu zero. Fără conținut și fără date
    personale. Apelul din probă e marcat `proba`, ca măsurarea de probă să nu devină facturabilă."""
    from core import consum_ai
    doc = document or str(uuid.uuid5(uuid.NAMESPACE_URL, "iconta/ai/%s/%s" % (lucrare["tenant_id"], lucrare["sursa_id"])))
    consum_ai.scrie(conn, raspuns, lucrare["tenant_id"], doc, OPERATIE)
    with conn.cursor() as c:
        c.execute("UPDATE public.consum_ai SET proba = %s, lucrare_id = %s, cale = %s, raspuns_sha256 = %s WHERE apel = %s",
                  (mediu_proba(), lucrare["id"], cale, hashlib.sha256(str(raspuns.id).encode()).hexdigest(), str(raspuns.id)))


def _preluata(cur, l):
    """C4: omul a luat documentul (contare, potrivire ori notă scrisă de mână) — asistentul nu suprascrie."""
    s, doc = '"%s".' % l["schema_name"].replace('"', ""), int(_alias_id(cur, l))
    if l["tip"] in ("bon", "chitanta"):
        cur.execute("SELECT status, inregistrare_id, casa_operatiune_id FROM " + s + "bonuri WHERE id = %s", (doc,))
        r = cur.fetchone()
        return not r or r["inregistrare_id"] is not None or r["casa_operatiune_id"] is not None or r["status"] != "de_verificat"
    if l["tip"] == "extras_linie":
        cur.execute("SELECT status FROM " + s + "extras_linii WHERE id = %s", (doc,))
        r = cur.fetchone()
        return not r or r["status"] != "nou"
    from core import contare_facturi as CF
    return CF.contare_existenta(cur, l["schema_name"], doc) is not None


def _inchide_preluata(cur, l):
    elibereaza(cur, l["id"])
    cur.execute("UPDATE public.ai_lucrari SET stare = 'preluata_om', generatie = generatie + 1, motiv = 'Documentul a fost preluat de un om.' "
                "WHERE id = %s", (l["id"],))


class _LaOm(Exception):
    pass


def _amprenta(cur, schema, nota_id):
    s = '"%s".' % schema.replace('"', "")
    cur.execute("SELECT md5(i.data::text || ':' || COALESCE((SELECT string_agg(l.cont_debit || '/' || l.cont_credit || '/' || l.suma::text, ';' "
                "ORDER BY l.cont_debit, l.cont_credit, l.suma) FROM " + s + "inregistrari_linii l WHERE l.inregistrare_id = i.id), '')) AS a "
                "FROM " + s + "inregistrari i WHERE i.id = %s", (nota_id,))
    return cur.fetchone()["a"]


def _valideaza_raspuns(raspuns):
    p = getattr(raspuns, "propunere", None)
    if not isinstance(p, dict) or p.get("accepta") is not True:
        raise _LaOm("Răspunsul furnizorului nu e o propunere validă: documentul rămâne echipei.")
    for c in p.get("conturi") or []:
        if not (isinstance(c, str) and c.replace(".", "").isalnum() and c[:1].isdigit()):
            raise _LaOm("Răspunsul furnizorului are un cont care nu e simbol de cont: documentul rămâne echipei.")
    return p


def _scrie_ciorna(conn, cur, l, propunere):
    """C4: ciorna, cu regulile fluxului uman (aceleași funcții), fără efectele lui finale. -> id-ul notei principale."""
    schema, doc = l["schema_name"], int(_alias_id(cur, l))
    s = '"%s".' % schema.replace('"', "")
    if l["tip"] == "factura_primita":
        from core import contare_facturi as CF
        try:
            r = CF.contabilizeaza(cur, schema, doc, True)
        except CF.RefuzContare as e:
            raise _LaOm(str(getattr(e, "mesaj", None) or e))
        ids = [r["inregistrare_id"]] if r.get("stare") == "contata" and r.get("inregistrare_id") else []
        if not ids:
            raise _LaOm("Factura are deja o contare.")
        return ids[0]
    if l["tip"] == "extras_linie":
        from core import reconciliere_api as RA
        # potrivirea și contul corespondent le dă regula fluxului uman (`conteaza`): nicio factură aleasă când potrivirea nu e sigură, nicio
        # plată alocată din presupunere — refuzul ei lasă linia omului, cu motivul (C5)
        rez = RA.conteaza(conn, schema, doc)
        ids = (rez or {}).get("inregistrari") or []
        if not rez or rez.get("eroare") or not ids:
            raise _LaOm((rez or {}).get("eroare") or "Linia de extras nu se poate conta automat.")
        return ids[0]
    if l["tip"] == "bon":
        from core import uc_tenants as UT
        cur.execute("SELECT * FROM " + s + "bonuri WHERE id = %s", (doc,))
        b = cur.fetchone()
        art, conturi = b["articole"] or [], propunere.get("conturi") or []
        if not b["data"] or not art or len(conturi) != len(art):
            raise _LaOm("Bonul are date incomplete (data, articolele ori conturile lor): îl pregătește echipa.")
        from core import cont_valid as CV
        for c in conturi:
            if not CV.exista(conn, schema, c) and not CV.exista(conn, schema, c.split(".")[0]):
                raise _LaOm("Contul %s nu e în planul de conturi al firmei." % c)
        linii = [(c, float(a.get("valoare") or 0)) for c, a in zip(conturi, art)]
        tva = float((b["tva_11"] or 0) + (b["tva_21"] or 0))
        if abs(sum(v for _, v in linii) - float(b["total"])) > 0.05:
            raise _LaOm("Suma articolelor citite nu se închide cu totalul bonului: îl pregătește echipa.")
        return UT.scrie_nota_bon(conn, cur, schema, doc, b["data"], b["comerciant"], float(b["total"]), linii, tva)[0]
    if l["tip"] == "chitanta":
        cur.execute("SELECT * FROM " + s + "bonuri WHERE id = %s", (doc,))
        b = cur.fetchone()
        cur.execute("SELECT f.id FROM " + s + "facturi f WHERE f.directie = 'primita' AND regexp_replace(upper(coalesce(f.tert_cui, '')), '^RO', '') = "
                    "regexp_replace(upper(coalesce(%s, '')), '^RO', '') AND f.total = %s AND coalesce(f.status, '') NOT IN ('anulata', 'ciorna') "
                    "AND NOT EXISTS (SELECT 1 FROM " + s + "bonuri x WHERE x.factura_id = f.id AND x.id <> %s)", (b["cui"], b["total"], doc))
        cand = [r["id"] for r in cur.fetchall()]
        if len(cand) != 1:
            raise _LaOm("Două facturi se potrivesc la fel de bine cu chitanța: alege tu factura." if cand else
                        "Nicio factură deschisă a furnizorului nu are suma chitanței: o lămurește echipa.")
        from core import casa_api as CA
        rez = CA.adauga(conn, schema, {"data": b["data"], "categorie": "plata_furnizor", "suma": b["total"], "document": b["numar_document"],
                                        "partener": b["comerciant"], "cui": b["cui"], "facturi": [{"factura_id": cand[0], "suma": b["total"]}]})
        op = rez.get("operatiune") or rez
        nid = op.get("inregistrare_id")
        cur.execute("UPDATE " + s + "bonuri SET factura_id = %s, casa_operatiune_id = %s, inregistrare_id = %s WHERE id = %s",
                    (cand[0], op.get("id"), nid, doc))
        return nid
    raise _LaOm("Tipul documentului nu e pregătit de asistentul AI.")


def _in_coada(cur, l, nota_id):
    """Ciorna intră în De validat la un om autorizat, cu autorul = asistentul AI (aceeași inserare ca a fluxului uman)."""
    from core import coada_api as CQ
    cur.execute("SET LOCAL search_path TO %s, public" % ('"%s"' % l["schema_name"].replace('"', "")))
    cur.execute(CQ._SELECT_NOTE + " WHERE i.id = %s", (nota_id,))
    n = cur.fetchone()
    return CQ._insereaza_nota(cur, l["cabinet_id"], l["tenant_id"], dict(n), l["actor_id"])


def finalizeaza(conn, lucrare_id, generatie, raspuns, cale, acum=None):
    """C6: salvarea, ATOMIC — ciorna completă, legătura cu sursa, autorul, coada, unitatea comercială și rezervarea consumată, ori nimic.
    Recontrolează în tranzacție starea actorului și acordul, cu aceeași ordine a blocărilor ca oprirea. Răspunsul pierdut după commit se reia fără
    dublură (lucrarea e deja «pregatita»); calea lot și calea rapidă concurează pentru aceeași finalizare: prima câștigă."""
    acum = _acum(acum)
    with _cur(conn) as cur:
        l = _lucrare(cur, lucrare_id)
        if l is None:
            return {"stare": "inexistenta"}
        if l["stare"] == "pregatita":
            return {"stare": "pregatita", "nota_id": l["nota_id"], "deja": True}
        if l["stare"] != "in_zbor" or l["generatie"] != generatie:
            return {"stare": l["stare"], "ignorat": True}
        a, ac = _verifica_operatia(cur, l, l["acord_id"])
        luna = luna_ro(acum)
        if a is not None:
            _blocheaza_luna(cur, l["tenant_id"], luna)
        l = _lucrare(cur, lucrare_id, blocheaza=True)
        if l["stare"] != "in_zbor" or l["generatie"] != generatie:
            return {"stare": l["stare"], "ignorat": True}
        if a is None:
            return _la_om(cur, l, ac)
        if _preluata(cur, l):
            _inchide_preluata(cur, l)
            return {"stare": "preluata_om"}
        cur.execute("SELECT * FROM public.ai_rezervari WHERE lucrare_id = %s FOR UPDATE", (l["id"],))
        rz = cur.fetchone()
        if not rz or rz["stare"] != "activa" or rz["generatie"] != l["generatie"]:
            return _la_om(cur, l, "Rezervarea locului a expirat: documentul rămâne echipei.")
        if rz["luna"] != luna:   # C9: rezervarea traversează luna — eligibilitatea și plafonul lunii noi, fără dublarea locului ori a taxei
            ok, motiv = rezerva(cur, dict(l), luna, acum)
            if not ok:
                return _la_om(cur, l, motiv)
        cur.execute("SAVEPOINT ai_ciorna")
        try:
            propunere = _valideaza_raspuns(raspuns)
            cur.execute("SELECT set_config('iconta.utilizator', %s, true)", (str(l["actor_id"]),))
            nota_id = _scrie_ciorna(conn, cur, l, propunere)
            _in_coada(cur, l, nota_id)
            amprenta = _amprenta(cur, l["schema_name"], nota_id)
        except (_LaOm, _erori.EroareDeDomeniu, psycopg2.Error) as e:
            cur.execute("ROLLBACK TO SAVEPOINT ai_ciorna")
            cur.execute("SET LOCAL search_path TO public")
            motiv = _motiv_bd(e) if isinstance(e, psycopg2.Error) else (str(e) or "Documentul nu se poate pregăti automat.")
            return _la_om(cur, _lucrare(cur, lucrare_id, blocheaza=True), motiv)
        cur.execute("SET LOCAL search_path TO public")
        pol, ver = politica(cur, l["cabinet_id"], luna, fixeaza=True)
        numarata = not _numarata_pe_calea_veche(cur, l) and pol == "ai_v1"
        cur.execute("INSERT INTO public.ai_unitati (lucrare_id, sursa_id, cabinet_id, tenant_id, luna, nivel, politica, versiune_calcul, proba, numarata) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (l["id"], l["sursa_id"], l["cabinet_id"], l["tenant_id"], luna, l["nivel"], pol, ver, mediu_proba(), numarata))
        cur.execute("UPDATE public.ai_rezervari SET stare = 'consumata', inchisa_la = now(), luna = %s WHERE lucrare_id = %s", (luna, l["id"]))
        cur.execute("UPDATE public.ai_lucrari SET stare = 'pregatita', nota_id = %s, amprenta_initiala = %s, pregatita_la = %s, cale = %s, motiv = NULL "
                    "WHERE id = %s", (nota_id, amprenta, acum, cale, l["id"]))
        from core import jurnal_actiuni as JA
        JA.inregistreaza(conn.cursor(), felul="asistent AI: ciornă pregătită", descriere="Ciornă pregătită de %s pentru %s." % (NUME_AFISAT, l["tip"]),
                         autor="asistent_ai", mandant_uid=l["actor_id"], tenant_id=l["tenant_id"], cabinet_id=l["cabinet_id"],
                         document_tip="nota", document_ref=nota_id)
    return {"stare": "pregatita", "nota_id": nota_id}


def _motiv_bd(e):
    t = (getattr(getattr(e, "diag", None), "message_primary", None) or str(e)).strip()
    return ("Baza a refuzat ciorna: %s" % t.split(":", 1)[-1].strip())[:300] if t else "Ciorna nu s-a putut salva."


def _numarata_pe_calea_veche(cur, l):
    """C9: o fotografie deja numărată pe calea veche (Z25, `document_portal`) rămâne o singură dată: unitatea AI a aceleiași surse nu se mai numără."""
    cur.execute("SELECT 1 FROM public.ai_aliasuri a WHERE a.sursa_id = %s AND a.fel = 'foto' AND EXISTS (SELECT 1 FROM public.consum_ai c "
                "WHERE c.tenant_id = %s AND c.operatie = 'document_portal' AND c.document::text = a.alias)", (l["sursa_id"], l["tenant_id"]))
    return cur.fetchone() is not None


def pregateste(lucrare_id, cale="rapid", ad=None, acum=None):
    """O lucrare pe calea rapidă: expediere (commit), apel, măsurare, finalizare (commit). Furnizorul căzut lasă lucrarea în zbor, pentru reîncercare."""
    from core import asistent_ai_furnizor as AF, db
    ad = ad or AF.adaptor()
    with db.get_conn() as conn:
        e = expediaza(conn, lucrare_id, cale, acum)
        conn.commit()
    if "refuz" in e:
        return {"stare": "refuzat", "motiv": e["refuz"]}
    try:
        raspuns = ad.apeleaza(e["cerere"])
    except AF.Indisponibil as ex:
        return {"stare": "in_zbor", "motiv": str(ex)}
    with db.get_conn() as conn:
        with _cur(conn) as cur:
            l = _lucrare(cur, lucrare_id)
        masoara(conn, raspuns, l, cale)
        rez = finalizeaza(conn, lucrare_id, e["generatie"], raspuns, cale, acum)
        conn.commit()
    return rez


# ─────────────────────────────── C5: coada omului ───────────────────────────────
def rezolva_om(conn, lucrare_id, user_id, tenant_id):
    """Omul autorizat închide lucrarea lăsată lui; rezultatele concurente ale asistentului devin invalide (generația crește)."""
    with _cur(conn) as cur:
        l = _lucrare(cur, lucrare_id, blocheaza=True)
        if l is None or l["tenant_id"] != tenant_id:
            raise _erori.Inexistent("Lucrarea nu e a firmei.")
        if l["stare"] not in ("la_om",) + STARI_IN_LUCRU:
            return {"rezolvata": False}
        elibereaza(cur, l["id"])
        cur.execute("UPDATE public.ai_lucrari SET stare = 'rezolvata_om', generatie = generatie + 1, rezolvata_de = %s, rezolvata_la = now() "
                    "WHERE id = %s", (user_id, l["id"]))
    return {"rezolvata": True}


def coada_om(cur, tenant_id):
    """Lucrările lăsate omului ale UNEI firme (documentul e accesibil numai firmei lui), cu motivul și întârzierea."""
    cur.execute("SELECT l.id, s.tip, l.motiv, l.primita_la, l.termen, l.intarziata, l.nivel FROM public.ai_lucrari l JOIN public.ai_surse s ON s.id = l.sursa_id "
                "WHERE l.tenant_id = %s AND l.stare = 'la_om' ORDER BY l.termen, l.id", (tenant_id,))
    return cur.fetchall()


# ─────────────────────────────── C6: indicatorii asistentului, separați de ai oamenilor ───────────────────────────────
def calitate(cur, cabinet_id, de=None, pana=None):
    """Ciornele AI validate fără schimbări de conținut contabil, raportate la totalul ciornelor AI validate în același interval: numărător și
    numitor (procentul nu se arată la zero)."""
    cur.execute("SELECT l.id, l.nota_id, l.amprenta_initiala, t.schema_name FROM public.ai_lucrari l JOIN public.tenants t ON t.id = l.tenant_id "
                "WHERE l.cabinet_id = %s AND l.stare = 'pregatita' AND (%s::date IS NULL OR l.pregatita_la >= %s::date) "
                "AND (%s::date IS NULL OR l.pregatita_la < %s::date + 1)", (cabinet_id, de, de, pana, pana))
    total = neschimbate = 0
    for r in cur.fetchall():
        s = '"%s".' % r["schema_name"].replace('"', "")
        cur.execute("SELECT status FROM " + s + "inregistrari WHERE id = %s", (r["nota_id"],))
        n = cur.fetchone()
        if not n or n["status"] != "validata":
            continue
        total += 1
        neschimbate += _amprenta(cur, r["schema_name"], r["nota_id"]) == r["amprenta_initiala"]
    return {"validate": total, "fara_schimbari": neschimbate, "procent": (round(100 * neschimbate / total) if total else None)}


def stare_cabinet(cur, cabinet_id):
    """Secțiunea «Asistent AI» a ferestrei Asistenți: actorul, firmele (cu acordul și plafonul lunii), versiunea acordului și indicatorii."""
    a = actorul(cur, cabinet_id)
    v = versiunea_aplicabila()
    luna = luna_ro(_acum())
    cur.execute("SELECT id, nume FROM public.tenants WHERE accounting_firm_id = %s AND activ ORDER BY nume, id", (cabinet_id,))
    firme = cur.fetchall()
    alocate = set(firme_alocate(cur, a["user_id"])) if a else set()
    randuri = []
    for f in firme:
        ac = acord_aplicabil(cur, cabinet_id, f["id"])
        n, i = ocupate(cur, f["id"], luna)
        randuri.append({"id": f["id"], "nume": f["nume"], "alocata": f["id"] in alocate, "acord": bool(ac),
                        "plafon_lei": str(P.lei(plafon_bani(cur, f["id"], luna))), "noapte": n, "imediat": i})
    return {"actor": dict(a) if a else None, "versiune_acord": ({"versiune": v[1], "text": v[2], "sha256": v[3], "proba": v[1] == VERSIUNE_PROBA}
                                                          if v else None),
            "motiv_fara_versiune": None if v else MOTIV_FARA_VERSIUNE, "firme": randuri, "luna": luna.isoformat(),
            "calitate": calitate(cur, cabinet_id), "politica": politica(cur, cabinet_id, luna)[0]}


def eticheta_autor(nume, este_ai):
    """«asistent AI (OP-…)» pentru actorul AI; numele omului altfel (C6)."""
    return nume if not este_ai else (nume if str(nume or "").startswith(NUME_AFISAT) else NUME_AFISAT)


def config_env():
    return {"simulat": bool(os.environ.get("ICONTA_AI_SIMULAT"))}


def json_sigur(x):
    return json.loads(json.dumps(x, default=str))
