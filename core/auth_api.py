"""
core/auth_api.py — autentificare API: login, register, context token, acces tenant.
Strat SUBȚIRE peste nucleu.py (pur) + db.py (pool). Aliniat la schema reală
public.users / public.tenants / public.user_tenants de pe iconta-prod.

Compatibilitate parole (DRUM A):
  Userii existenți au hash BCRYPT ($2b$12$...). nucleu.py știe doar scrypt.
  -> verifica_parola_orice() detectează formatul și verifică pe cel potrivit.
  -> userii vechi se loghează în continuare; la următoarea schimbare de parolă
     se face rehash în scrypt (nucleu.hash_parola). Migrare lină, nimeni resetat.

nucleu.py rămâne NEATINS (scrypt pentru parole noi). Adaptarea stă la margine.

Roluri: baza are 4 (superadmin/admin_firma/angajat/client). nucleu.ROLURI are 3.
  -> login NU filtrează pe rol; emite token cu rolul din DB.

Se dovedește pe server (parte DB): query users/tenants/user_tenants.
"""
from __future__ import annotations

import hashlib
import uuid
import logging

from core import nucleu, db
from core.common import cfg, cfg_secret

REGULI = "2026.1"
MODUL = "auth_api"

# JWT_SECRET = SECRET de semnare token — citit LA APEL prin cfg_secret (EXCEPȚIE DURĂ la absență/gol,
# NICIODATĂ default: un secret gol face tokenurile forjabile, bypass de auth). DURATA_TOKEN_SEC = durată
# (nu secret), lazy prin cfg. Vezi DECIZII 22.07.

_BCRYPT_PREFIX = ("$2a$", "$2b$", "$2y$")


# ============================================================
#  PAROLĂ dual-format — PURĂ (testabilă fără DB)
# ============================================================
def verifica_parola_orice(parola, hash_stocat):
    """
    Verifică parola contra hash-ului, indiferent de format:
      - $2a/$2b/$2y -> bcrypt (userii vechi)
      - scrypt$...  -> nucleu.verifica_parola (userii noi)
    Întoarce True/False. Nu aruncă pe hash necunoscut (întoarce False).
    """
    if not hash_stocat:
        return False
    if hash_stocat.startswith(_BCRYPT_PREFIX):
        import bcrypt
        try:
            return bcrypt.checkpw(parola.encode("utf-8"), hash_stocat.encode("utf-8"))
        except (ValueError, TypeError):
            return False
    if hash_stocat.startswith("scrypt$"):
        return nucleu.verifica_parola(parola, hash_stocat)
    return False


def e_bcrypt(hash_stocat):
    """True dacă hash-ul e bcrypt (deci candidat la rehash scrypt). Pură."""
    return bool(hash_stocat) and hash_stocat.startswith(_BCRYPT_PREFIX)


# ============================================================
#  PAYLOAD TOKEN — PURĂ
# ============================================================
def construieste_payload(user_row):
    """
    Din rândul user (dict) construiește payload-ul token (doar ce e necesar).
    NU pune email/nume în token — minim necesar pentru autorizare.
    """
    if user_row.get("este_ai"):   # [17.5-Z6, AC927 C1] nicio sesiune pentru asistentul AI, pe nicio cale
        raise ValueError("Contul asistentului AI nu primește sesiune.")
    p = {
        "uid": user_row["id"],
        "rol": user_row["rol"],
        "firm": user_row.get("accounting_firm_id"),
    }
    if user_row.get("generatie"):
        p["generatie"] = user_row["generatie"]
    if user_row.get("preview"):  # [F-preview] token de previzualizare portal (read-only), tab-local
        p["preview"] = True
    if user_row.get("suport"):   # [17.5-Z25, AC1034] vederea de suport: acordul cabinetului, verificat la fiecare cerere
        p["suport"] = user_row["suport"]
    return p


def emite_token(user_row, secret=None, durata=None, acum=None):
    """Emite token semnat pentru un user. Pură (delegă la nucleu)."""
    secret = cfg_secret("JWT_SECRET") if secret is None else secret
    durata = cfg("ICONTA_TOKEN_DURATA_SEC", str(8 * 3600), int) if durata is None else durata
    payload = dict(construieste_payload(user_row), jti=uuid.uuid4().hex)
    return nucleu.creeaza_token(payload, secret,
                                durata_sec=durata, acum=acum)


def context_din_token(token, secret=None, acum=None):
    """
    Verifică token-ul, întoarce contextul {ok, uid, rol, firm} sau {ok:False,...}.
    Rutele cer asta la fiecare request protejat.
    """
    secret = cfg_secret("JWT_SECRET") if secret is None else secret
    r = nucleu.verifica_token(token, secret, acum=acum)
    if not r["ok"]:
        return r
    if token_revocat(token):
        return {"ok": False, "mesaj": "Sesiunea s-a încheiat. Intră din nou în cont."}
    p = r["payload"]
    # [17.5-Z6, AC927 C1] un token vechi ori emis pe ocolite tot nu deschide contul AI (inclusiv reactivat); contul AI are numai rolul
    # «angajat» (constrângerea `users_ai_drepturi`), deci celelalte roluri nu mai cer o citire în plus la fiecare cerere
    if p.get("rol") not in ("admin_firma", "superadmin", "client") and cont_ai(p.get("uid")):
        return {"ok": False, "mesaj": "Sesiunea nu e validă: autentifică-te din nou."}
    from core.factor_cabinet import ROLURI
    if p.get("rol") in ROLURI:
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT generatie FROM public.factor_cabinet WHERE user_id=%s", (p.get("uid"),))
            rand = cur.fetchone()
        if (rand[0] if rand else None) != p.get("generatie"):
            return {"ok": False, "mesaj": "Setarea de securitate s-a schimbat. Intră din nou în cont."}
    suport_de = None
    if p.get("suport"):
        from core import acces_suport
        suport_de = acces_suport.valabil(p["suport"], p.get("firm")) if p.get("preview") else None
        if not suport_de:
            return {"ok": False, "mesaj": "Accesul de suport s-a încheiat."}
    return {"ok": True, "suport_de": suport_de, "generatie":p.get("generatie"), "uid": p.get("uid"), "rol": p.get("rol"), "firm": p.get("firm"),
            "iat": p.get("iat"),  # [reset_parola_v1] pt invalidarea sesiunilor la schimbarea parolei
            "preview": bool(p.get("preview"))}  # [F-preview] read-only enforcement pe backend


# ============================================================
#  Revocare individuală. În bază se păstrează doar amprenta tokenului semnat.
def amprenta_token(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def cont_ai(uid):
    """[17.5-Z6, AC927 C1] True dacă `uid` e contul asistentului AI (refuzat la orice cerere autentificată)."""
    if uid is None:
        return False
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT EXISTS (SELECT 1 FROM public.users WHERE id = %s AND este_ai)", (uid,))
        return bool(cur.fetchone()[0])


def token_revocat(token):
    with db.get_conn() as conn, conn.cursor() as cur:
        return _revocare_activa(cur, amprenta_token(token))


def _revocare_activa(cur, digest):
    cur.execute("SELECT to_regclass('public.sesiuni_revocate')")
    if cur.fetchone()[0] is None:
        logging.getLogger(__name__).warning("Tabela public.sesiuni_revocate lipsește la verificarea sesiunii.")
        return False
    cur.execute("SELECT EXISTS (SELECT 1 FROM public.sesiuni_revocate WHERE amprenta = %s AND expira_la > now())",
                (digest,))
    return cur.fetchone()[0]


def revoca_token(token):
    rezultat = nucleu.verifica_token(token, cfg_secret("JWT_SECRET"))
    if not rezultat["ok"]:
        return True
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT to_regclass('public.sesiuni_revocate')")
        if cur.fetchone()[0] is None:
            logging.getLogger(__name__).warning("Tabela public.sesiuni_revocate lipsește la ieșire.")
            return False
        cur.execute("DELETE FROM public.sesiuni_revocate WHERE expira_la <= now()")
        cur.execute("INSERT INTO public.sesiuni_revocate (amprenta, expira_la) VALUES (%s, to_timestamp(%s)) "
                    "ON CONFLICT (amprenta) DO NOTHING", (amprenta_token(token), rezultat["payload"]["exp"]))
    return True


#  LOGIN — parte DB (se dovedește pe server)
# ============================================================
def _tenant_client(conn, u):
    """Pentru un CLIENT: (nume_tenant, tenant_are_cabinet, nume_cabinet) din tenantul lui (user_tenants, LIMIT 1).
    tenant_are_cabinet = tenantul e gestionat de un cabinet (accounting_firm_id setat). Determinarea
    gratuit-vs-cabinet e la nivel de TENANT, NU user.firm (care e NULL la ORICE client, deci nu putea
    distinge gratuit de client-portal gestionat). Vezi DECIZII.md 18.07 F161. Non-client -> (None, False, None)."""
    import psycopg2.extras as _E
    if u["rol"] != "client":
        return None, False, None
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(
            "SELECT t.nume, t.accounting_firm_id, af.nume AS nume_cabinet FROM public.user_tenants ut "
            "JOIN public.tenants t ON t.id = ut.tenant_id "
            "LEFT JOIN public.accounting_firms af ON af.id = t.accounting_firm_id "
            "WHERE ut.user_id = %s ORDER BY ut.tenant_id LIMIT 1", (u["id"],))
        row = cur.fetchone()
    if not row:
        return None, False, None
    return row["nume"], bool(row["accounting_firm_id"]), row["nume_cabinet"]


def sesiune_pentru_user(conn, user_id, secret=None, cod=None, reinnoire=None):
    """Emite token + user pentru un user_id deja autentificat (magic link). # sesiune_pentru_user_v1"""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(
            "SELECT u.id, u.email, u.nume, u.prenume, u.rol, u.accounting_firm_id, u.activ, "
            "u.poate_pregati, u.poate_valida, u.poate_depune, u.bun_venit_vazut_la, u.este_ai, "
            "af.nume AS nume_firma, af.cui AS cui_firma, af.activ AS firma_activa "
            "FROM public.users u "
            "LEFT JOIN public.accounting_firms af ON af.id = u.accounting_firm_id "
            "WHERE u.id = %s", (user_id,))
        u = cur.fetchone()
    if not u or not u["activ"] or u.get("este_ai"):   # [17.5-Z6, AC927 C1] nicio sesiune (nici reînnoire) pentru asistentul AI
        return {"ok": False, "cod": "AUTH_ESEC", "mesaj": "Contul nu există sau nu e activ."}   # [lotul 13, 608] propoziție întreagă
    if u["accounting_firm_id"] and u["firma_activa"] is False:
        # [lotul 13, 645] cabinetul suspendat: apelantul spune motivul ales (`uc_admin.mesaj_suspendare(cabinet_id)`)
        return {"ok": False, "cod": "CABINET_SUSPENDAT", "mesaj": "Cabinetul este suspendat.", "cabinet_id": u["accounting_firm_id"]}
    from core import factor_cabinet
    if reinnoire is None:
        refuz = factor_cabinet.verifica(conn, u, cod)
        if refuz:
            return refuz
    else:
        u["generatie"] = reinnoire.get("generatie")
    token = emite_token(u, secret=secret)
    nume_tenant, tenant_are_cabinet, cabinet_client = _tenant_client(conn, u)
    return {"ok": True, "token": token,
            "user": {"id": u["id"], "rol": u["rol"], "email": u.get("email"),  # [05.10.2026] reautentificarea peste ecran
                     "nume": u.get("nume"), "prenume": u.get("prenume"),
                     "firm": u["accounting_firm_id"],
                     "nume_firma": cabinet_client if u["rol"] == "client" else u.get("nume_firma"),
                     "cui_firma": u.get("cui_firma"),   # [15.1-E2] bara de sus a ferestrei: cabinetul cu CUI
                     "nume_tenant": nume_tenant,
                     "tenant_are_cabinet": tenant_are_cabinet,
                     "poate_pregati": bool(u.get("poate_pregati")),
                     "poate_valida": bool(u.get("poate_valida")),
                     "poate_depune": bool(u.get("poate_depune")),
                     "bun_venit_vazut": bool(u.get("bun_venit_vazut_la"))}}


def login(conn, email, parola, secret=None, cod=None):
    """
    Caută userul după email, verifică activ + parolă (dual format), emite token.
    Întoarce {ok, token, user:{id,rol,nume,firm}} sau {ok:False, cod, mesaj}.
    Mesaj generic la eșec (nu divulgăm dacă emailul există).
    """
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(  # [p20_sursa_unica]
            "SELECT u.id, u.email, u.password_hash, u.nume, u.prenume, u.rol, "
            "u.accounting_firm_id, u.activ, "
            "u.poate_pregati, u.poate_valida, u.poate_depune, u.bun_venit_vazut_la, u.este_ai, "
            "af.nume AS nume_firma, af.cui AS cui_firma, af.activ AS firma_activa "  # ICRD_CABINETE_CONSOLIDAT_LOGIN_V1
            "FROM public.users u "
            "LEFT JOIN public.accounting_firms af ON af.id = u.accounting_firm_id "
            "WHERE u.email = %s",
            (email,))
        u = cur.fetchone()

    if not u or not u["activ"] or u.get("este_ai"):   # [17.5-Z6, AC927 C1] același răspuns: existența contului AI nu se dezvăluie
        return {"ok": False, "cod": "AUTH_ESEC", "mesaj": "Email sau parolă greșite."}   # [lotul 13, 608] propoziție întreagă
    # [lotul 13, 645] parola ÎNAINTEA suspendării: motivul suspendării (`uc_admin.mesaj_suspendare`) îl află numai cine știe parola, iar
    # mesajul nu mai trimite la „furnizor” (decizia Costin 24.10.2026: motivul ales, fără linie de contact)
    if not verifica_parola_orice(parola, u["password_hash"]):
        return {"ok": False, "cod": "AUTH_ESEC", "mesaj": "Email sau parolă greșite."}
    if u["accounting_firm_id"] and u["firma_activa"] is False:
        return {"ok": False, "cod": "CABINET_SUSPENDAT", "mesaj": "Cabinetul este suspendat.", "cabinet_id": u["accounting_firm_id"]}

    from core import factor_cabinet
    refuz = factor_cabinet.verifica(conn, u, cod)
    if refuz:
        return refuz
    token = emite_token(u, secret=secret)
    # [[p90_client_bara]] pentru client: numele firmei lui (tenant) + daca e gestionat de cabinet
    nume_tenant, tenant_are_cabinet, cabinet_client = _tenant_client(conn, u)
    return {"ok": True, "token": token,
            "user": {"id": u["id"], "rol": u["rol"], "email": u.get("email"),  # [05.10.2026] reautentificarea peste ecran
                     "nume": u.get("nume"), "prenume": u.get("prenume"),
                     "firm": u["accounting_firm_id"],
                     "nume_firma": cabinet_client if u["rol"] == "client" else u.get("nume_firma"),
                     "cui_firma": u.get("cui_firma"),   # [15.1-E2] bara de sus a ferestrei: cabinetul cu CUI
                     "nume_tenant": nume_tenant,
                     "tenant_are_cabinet": tenant_are_cabinet,
                     "poate_pregati": bool(u.get("poate_pregati")),
                     "poate_valida": bool(u.get("poate_valida")),
                     "poate_depune": bool(u.get("poate_depune")),
                     "bun_venit_vazut": bool(u.get("bun_venit_vazut_la"))},
            "rehash_recomandat": e_bcrypt(u["password_hash"])}


def marcheaza_bun_venit(conn, user_id):
    """Marcheaza pagina de bun-venit ca vazuta (o data). Idempotent: seteaza doar daca era NULL."""
    with conn.cursor() as cur:
        cur.execute("UPDATE public.users SET bun_venit_vazut_la = now() "
                    "WHERE id = %s AND bun_venit_vazut_la IS NULL", (user_id,))
    return {"ok": True}


# [p27_setari]
def actualizeaza_profil(conn, user_id, nume=None, prenume=None):
    """Actualizeaza nume/prenume. Intoarce {ok, user} cu datele noi (pt sesiune)."""
    import psycopg2.extras as _E
    sets, par = [], []
    if nume is not None:
        sets.append("nume = %s"); par.append(nume.strip())
    if prenume is not None:
        sets.append("prenume = %s"); par.append(prenume.strip())
    if not sets:
        return {"ok": False, "cod": "NIMIC_DE_SCHIMBAT"}
    par.append(user_id)
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("UPDATE public.users SET " + ", ".join(sets) +
                    " WHERE id = %s RETURNING id, email, nume, prenume, rol, "
                    "accounting_firm_id, poate_pregati, poate_valida, poate_depune, bun_venit_vazut_la",
                    tuple(par))
        u = cur.fetchone()
    if not u:
        return {"ok": False, "cod": "USER_INEXISTENT"}
    # nume_firma pentru sursa unica (bara 1)
    with conn.cursor() as cur:
        cur.execute("SELECT nume, cui FROM public.accounting_firms WHERE id = %s",
                    (u["accounting_firm_id"],))
        r = cur.fetchone()
        nume_firma = r[0] if r else None
        cui_firma = r[1] if r else None
    return {"ok": True, "user": {
        "id": u["id"], "rol": u["rol"], "nume": u.get("nume"),
        "prenume": u.get("prenume"), "firm": u["accounting_firm_id"],
        "nume_firma": nume_firma,
        "cui_firma": cui_firma,
        "poate_pregati": bool(u.get("poate_pregati")),
        "poate_valida": bool(u.get("poate_valida")),
        "poate_depune": bool(u.get("poate_depune")),
                     "bun_venit_vazut": bool(u.get("bun_venit_vazut_la"))}}


def schimba_parola(conn, user_id, parola_noua):
    """
    Setează parolă nouă cu SCRYPT (nucleu). Folosit la rehash-ul userilor bcrypt
    sau la schimbare normală. Marchează parola_schimbata=true.
    """
    h = nucleu.hash_parola(parola_noua)
    with conn.cursor() as cur:
        cur.execute("UPDATE public.users SET password_hash = %s, "
                    "parola_schimbata = true WHERE id = %s", (h, user_id))
    return {"ok": True}


# ============================================================
#  REGISTER — self-service cabinet (ca vechiul /register)
# ============================================================
# [p29_cabinet]
def get_cabinet(conn, firm_id):
    """Datele cabinetului (nume, cui)."""
    import psycopg2.extras as _E
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute("SELECT id, nume, cui FROM public.accounting_firms WHERE id = %s", (firm_id,))
        r = cur.fetchone()
    return {"ok": True, "cabinet": dict(r)} if r else {"ok": False, "cod": "INEXISTENT"}


def actualizeaza_cabinet(conn, firm_id, nume=None, cui=None):
    """Actualizeaza nume/cui cabinet."""
    import psycopg2.extras as _E
    sets, par = [], []
    if nume is not None:
        sets.append("nume = %s"); par.append(nume.strip())
    if cui is not None:
        # [lotul 11, decizia Costin 10.3 pct.4] forma păstrată: fără „RO”, fără spații (`cui_forma.stocare`, ca triggerul `trg_cui_fara_ro`)
        from core import cui_forma as _cf
        sets.append("cui = %s"); par.append(_cf.stocare(cui))
    if not sets:
        return {"ok": False, "cod": "NIMIC_DE_SCHIMBAT"}
    par.append(firm_id)
    from core import chei_unice as _chei
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        # [lotul 10, C73 / U3] CUI-ul cabinetului e unic pe toată platforma (`accounting_firms_cui_key`): CUI-ul altui cabinet cădea
        # cu 500 (la înregistrare, cu „eroare tehnică”). Acum refuz numit, lângă câmpul `cui`. Schema `public` e a tuturor
        # cabinetelor: refuzul nu numește cabinetul care îl are, numai că CUI-ul e deja înregistrat.
        from core import cui_forma as _cf
        cui_nou = _cf.stocare(cui)
        with _chei.refuza_dublura(cur, ("accounting_firms_cui_key",), lambda c, e: _chei.CheieDublata(
                CUI_CABINET_EXISTA % cui_nou, valoare=cui_nou, camp="cui")):
            cur.execute("UPDATE public.accounting_firms SET " + ", ".join(sets) +
                        " WHERE id = %s RETURNING id, nume, cui", tuple(par))
            r = cur.fetchone()
    return {"ok": True, "cabinet": dict(r)} if r else {"ok": False, "cod": "INEXISTENT"}


#: [lotul 10, C73 / U3] refuzul CUI-ului de cabinet dublat (fără să numească cabinetul care îl are)
CUI_CABINET_EXISTA = "CUI-ul %s e deja înregistrat pe iConta.eu pentru alt cabinet. Verifică cifrele."


def inregistreaza_cabinet(conn, email, parola, nume_cabinet, nume=None, prenume=None, parola_hash=None, dpa_cerut=None):
    """
    Creează un cabinet nou (accounting_firms) + user admin_firma (scrypt).
    `parola_hash`: [15.10.2026, lotul 4] hash-ul gata făcut (scrypt) — la confirmarea înregistrării libere parola NU se mai știe în
    clar; s-a păstrat numai hash-ul ei, în cererea în așteptare.
    Respectă chk_firm_required (admin_firma cere accounting_firm_id).
    Întoarce {ok, user_id, firm_id} sau {ok:False, cod, mesaj}.
    """
    import psycopg2.extras as _E
    from core import chei_unice as _chei, repo_utilizatori as _ru
    exista = {"ok": False, "cod": "EMAIL_EXISTA", "mesaj": "Există deja un cont cu acest email. Autentifică-te sau folosește alt email."}   # [lotul 13, 608]
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        if _ru.id_si_activ_dupa_email(cur, email):
            return exista
        h = parola_hash or nucleu.hash_parola(parola)
        # [lotul 10, C73 / U3] adresa luată între verificarea de mai sus și scriere (două înregistrări simultane cu același email):
        # baza refuza a doua pe `users_email_key` și ieșea 500. Acum ACELAȘI refuz ca verificarea; savepoint-ul cuprinde și cabinetul,
        # ca un cabinet fără proprietar să nu rămână scris.
        try:
            with _chei.refuza_dublura(cur, ("users_email_key",), lambda c, e: _chei.CheieDublata(exista["mesaj"], valoare=email,
                                                                                             camp="email")):
                # [17.5-Z28, P8, AC1057] cabinetul înscris pe drumul aplicației (`uc_auth`, cu `dpa_cerut="nou"`) nu lucrează cu datele firmelor
                # înainte de acceptarea acordului de prelucrare
                cur.execute("INSERT INTO public.accounting_firms (nume, dpa_cerut) VALUES (%s, %s) RETURNING id",
                            (nume_cabinet, dpa_cerut))
                firm_id = cur.fetchone()["id"]
                cur.execute(
                    # [B3 06.08.2026] proprietarul cabinetului (radacina) primeste drepturile operationale la
                    # creare: nimeni deasupra nu i le poate acorda, iar un cabinet solo are nevoie de tot lantul
                    # pregatire->validare->depunere. Personalul suplimentar primeste drepturi separat (Asistenti).
                    "INSERT INTO public.users (email, password_hash, nume, prenume, rol, "
                    "accounting_firm_id, poate_pregati, poate_valida, poate_depune) "
                    "VALUES (%s,%s,%s,%s,'admin_firma',%s,true,true,true) RETURNING id",
                    (email, h, nume, prenume, firm_id))
                user_id = cur.fetchone()["id"]
        except _chei.CheieDublata:
            return exista
    return {"ok": True, "user_id": user_id, "firm_id": firm_id}


# ============================================================
#  ACCES TENANT — izolare: userul vede DOAR tenanții lui
# ============================================================
def _rol_si_firma(conn, user_id):
    """(rol, accounting_firm_id) ale userului, sau (None, None)."""
    with conn.cursor() as cur:
        cur.execute("SELECT rol, accounting_firm_id FROM public.users WHERE id = %s", (user_id,))
        r = cur.fetchone()
    return (r[0], r[1]) if r else (None, None)


def schema_tenant(conn, user_id, tenant_id):
    """
    Întoarce schema_name a tenantului dacă userul are acces, altfel None.
      - superadmin: orice firmă activă
      - admin_firma: firmele cabinetului lui (accounting_firm_id)
      - restul (angajat/client): doar prin user_tenants
    """
    from core import cronometru as _crono
    rol, firm = _rol_si_firma(conn, user_id)
    _crono.marca("acces_rol")          # prima interogare: rolul si cabinetul
    with conn.cursor() as cur:
        if rol == "superadmin":
            # GDPR: superadmin acceseaza continut DOAR pentru conturi gratuite (fara cabinet).
            cur.execute("SELECT schema_name FROM public.tenants WHERE id = %s AND accounting_firm_id IS NULL AND activ = true", (tenant_id,))
        elif rol == "admin_firma":
            cur.execute("SELECT schema_name FROM public.tenants WHERE id = %s AND accounting_firm_id = %s AND activ = true",
                        (tenant_id, firm))
        else:
            cur.execute(
                "SELECT t.schema_name FROM public.tenants t "
                "JOIN public.user_tenants ut ON ut.tenant_id = t.id "
                "WHERE ut.user_id = %s AND t.id = %s AND t.activ = true",
                (user_id, tenant_id))
        row = cur.fetchone()
    _crono.marca("acces_tenant")       # a doua interogare: firma si dreptul pe ea
    return row[0] if row else None


def schema_tenant_citire(conn, user_id, tenant_id):
    """Ca `schema_tenant`, DAR fara `activ = true`. Numai pentru rutele de CITIRE ISTORICA.

    [R84 — DECIZIA lui Costin, 28.08.2026, varianta (b)] O firma dezactivata iese din
    portofoliul de LUCRU; trecutul ei nu dispare. Pana azi, `schema_tenant` cerea `activ` pe
    toate trei ramurile, deci jurnalul, balanta, rapoartele si exporturile unei firme scoase
    raspundeau **404** — desi confirmarea de pe ecran promite ca *„datele ei raman neatinse"*.
    Ramaneau neatinse, dar necitibile.

    CE **NU** SLABESTE, si e chiar motivul pentru care e o functie SEPARATA, nu un parametru pe
    cea comuna: izolarea intre cabinete ramane **identica**. Cele trei ramuri de rol sunt
    copiate una cate una:
      * `superadmin` — doar firme **fara cabinet** (GDPR: nu vede continutul clientilor);
      * `admin_firma` — doar firmele **cabinetului lui**;
      * restul — doar prin `user_tenants`.
    Singura diferenta fata de `schema_tenant` e `activ`. Cine n-avea acces la o firma activa
    n-are nici la una inactiva.

    DE CE NU UN PARAMETRU PE `schema_tenant` (varianta (a) respinsa la R84): functia comuna e
    poarta a **153** de rute. Un `si_inactive=False` implicit e o poarta care se poate uita
    deschisa — iar cine o deschide din greseala nu afla, fiindca nimic nu pica. Asa, apelantii
    se pot NUMARA: `core/test_poarta_citire_istorica.py` cere exact **13**, si nici unul in
    plus. Un apelant nou = poarta rosie, nu acces tacit.

    CE NU E: nu e o poarta de SCRIERE. `POST /tenants/{id}/jurnal` si
    `POST /tenants/{id}/rapoarte-salvate` merg pe aceleasi cai ca doua dintre cele 13, dar
    raman pe `schema_tenant` — o firma scoasa din portofoliu se citeste, nu se modifica.
    """
    rol, firm = _rol_si_firma(conn, user_id)
    with conn.cursor() as cur:
        if rol == "superadmin":
            cur.execute("SELECT schema_name FROM public.tenants "
                        "WHERE id = %s AND accounting_firm_id IS NULL", (tenant_id,))
        elif rol == "admin_firma":
            cur.execute("SELECT schema_name FROM public.tenants "
                        "WHERE id = %s AND accounting_firm_id = %s", (tenant_id, firm))
        else:
            cur.execute(
                "SELECT t.schema_name FROM public.tenants t "
                "JOIN public.user_tenants ut ON ut.tenant_id = t.id "
                "WHERE ut.user_id = %s AND t.id = %s",
                (user_id, tenant_id))
        row = cur.fetchone()
    return row[0] if row else None


def tenantii_userului(conn, user_id, doar_active=True):
    """
    Lista tenanților la care userul are acces: [{id, nume, schema_name, cui, activ}].
      - superadmin: toate firmele active
      - admin_firma: firmele cabinetului lui
      - restul: doar prin user_tenants

    `doar_active=False` cuprinde ȘI firmele dezactivate. Implicit rămâne `True`: toate cele 13
    locuri care cheamă funcția asta cer portofoliul de LUCRU. [R72, 27.08.2026] O firmă cu
    evidență nu se șterge — se dezactivează; fără calea asta ar ieși din listă fără nicio cale
    de întoarcere, iar o ușă cu sens unic e o pierdere, nu o ordonare.

    Filtrul e PARAMETRU, nu SQL construit prin concatenare: `(%s OR activ = true)`.
    """
    import psycopg2.extras as _E
    rol, firm = _rol_si_firma(conn, user_id)
    toate = not doar_active
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        if rol == "superadmin":
            # GDPR: superadmin vede in lista DOAR conturi gratuite (fara cabinet).
            cur.execute("SELECT t.id, t.nume, t.schema_name, t.cui, t.activ, t.nume_anaf, "
                        "       t.nume_anaf_la, t.nume_ales_la, ft.tip_firma AS tip_firma_brut "
                        "FROM public.tenants t "
                        "LEFT JOIN public.firma_tip ft ON ft.tenant_id = t.id "
                        "WHERE t.accounting_firm_id IS NULL AND (%s OR t.activ = true) ORDER BY t.nume",
                        (toate,))
        elif rol == "admin_firma":
            cur.execute("SELECT t.id, t.nume, t.schema_name, t.cui, t.activ, t.nume_anaf, "
                        "       t.nume_anaf_la, t.nume_ales_la, ft.tip_firma AS tip_firma_brut "
                        "FROM public.tenants t "
                        "LEFT JOIN public.firma_tip ft ON ft.tenant_id = t.id "
                        "WHERE t.accounting_firm_id = %s AND (%s OR t.activ = true) ORDER BY t.nume",
                        (firm, toate))
        else:
            cur.execute(
                "SELECT t.id, t.nume, t.schema_name, t.cui, t.activ, t.nume_anaf, t.nume_anaf_la, "
                "       t.nume_ales_la, ft.tip_firma AS tip_firma_brut "
                "FROM public.tenants t "
                "JOIN public.user_tenants ut ON ut.tenant_id = t.id "
                "LEFT JOIN public.firma_tip ft ON ft.tenant_id = t.id "
                "WHERE ut.user_id = %s AND (%s OR t.activ = true) ORDER BY t.nume",
                (user_id, toate))
        lista = [dict(r) for r in cur.fetchall()]
    # [P2-remediere 08.09.2026] `tip_firma` VINE DINTR-O PROIECTIE, nu dintr-un model cu prospetime.
    #
    # Prima forma a lui P2 il lua din `firma_rezumat` si, cand rezumatul lipsea sau era invalidat,
    # cadea inapoi pe bucla de mai jos — `SAVEPOINT` + `SELECT` + `RELEASE` PER FIRMA. Adica exact
    # O(N)-ul pe care P2 il scosese se intorcea de fiecare data cand modelul era rece: dupa o
    # repornire cu baza refacuta, dupa adaugarea unui lot de firme, sau pur si simplu dupa orice
    # scriere care invalida rezumatul. *O cale de rezerva pe calea de cerere e tot o cale de cerere.*
    #
    # `public.firma_tip` e intretinuta SINCRON de trigger pe `firma_profil` (vezi
    # `firma_rezumat.leaga_triggerele_firma`), deci nu are fereastra de invechire si nu are nevoie
    # de rezerva. Costul: ZERO interogari in plus — proiectia intra in `SELECT`-ul de mai sus.
    # Normalizarea ramane in `tip_firma_nrm`, primitiva UNICA; proiectia stocheaza valoarea bruta.
    from core.migrare_api import regim_contabil, tip_firma_nrm
    for t in lista:
        t["tip_firma"] = tip_firma_nrm(t.pop("tip_firma_brut", None))
        # [regim] expune FAPTUL existent (partida simpla/dubla) derivat din tip_firma - frontendul nu-l
        # recalculeaza si nu defaulteaza regim inline. Nicio regula noua, doar expunere. Vezi DECIZII 23.07.
        t["regim_contabil"] = regim_contabil(t["tip_firma"])
    return lista
