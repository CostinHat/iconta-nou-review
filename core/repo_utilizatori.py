# -*- coding: utf-8 -*-
"""REPOSITORY — conturile, accesul clienților și urmele lor (`public.users` și tabelele legate).

[P7 · V1, 13.09.2026] Citirile de aici stăteau în corpul rutelor din `main.py`. Textul canonic
(`PLAN_HARDENING.md:842`) spune că repository-ul e *„singurul care știe SQL și scheme"*, iar ruta nu
conține SQL — deci SQL-ul s-a mutat, nu s-a rescris: aceleași instrucțiuni, aceiași parametri,
aceeași ordine, același `fetchone`/`fetchall`.

FIECARE FUNCȚIE PRIMEȘTE CURSORUL APELANTULUI. Nu deschide conexiuni, nu comite, nu face rollback,
nu construiește `HTTPException` și nu decide niciun cod HTTP. *Așa rămâne întreagă tranzacția pe
care o deține apelantul — contractul P4, care nu se redeschide aici.*
"""


def firme_scoase_din_portofoliu(cur, firm_id):
    cur.execute("SELECT id, tenant_id, nume, cui, schema_name, motiv, randuri_sterse, "
            "       urme_pastrate, scos_de_user_id, scos_la, "
            "       (SELECT u.email FROM public.users u WHERE u.id = fs.scos_de_user_id) AS scos_de "
            "FROM public.firme_scoase fs WHERE cabinet_id = %s "
            "ORDER BY scos_la DESC LIMIT 200",
                (firm_id,))
    return cur.fetchall()


def conturi_client_ale_firmei(cur, tenant_id):
    cur.execute("""SELECT u.id, u.email, u.nume, u.activ FROM public.users u
                           JOIN public.user_tenants ut ON ut.user_id = u.id
                           WHERE ut.tenant_id = %s AND u.rol = 'client' ORDER BY u.id""",
                (tenant_id,))
    return cur.fetchall()


def contul_dupa_email(cur, email):
    cur.execute("SELECT id, rol, activ, accounting_firm_id FROM public.users "
                        "WHERE lower(email)=%s AND NOT este_ai",   # [17.5-Z6, AC927 C1] contul AI nu are adresă
                (email,))
    return cur.fetchone()


def id_cont_activ_dupa_email(cur, email):
    cur.execute("SELECT id FROM public.users WHERE email=%s AND activ AND NOT este_ai",   # [17.5-Z6, AC927 C1] fără link magic
                (email,))
    return cur.fetchone()


def primul_client_al_firmei(cur, tenant_id):
    cur.execute("""SELECT u.id FROM public.users u
                           JOIN public.user_tenants ut ON ut.user_id = u.id
                           WHERE ut.tenant_id=%s AND u.rol='client' AND u.activ=true
                           ORDER BY u.id LIMIT 1""",
                (tenant_id,))
    return cur.fetchone()


def clientii_firmei(cur, tenant_id):
    cur.execute("""SELECT u.id, u.email, u.nume FROM public.users u
                           JOIN public.user_tenants ut ON ut.user_id=u.id
                           WHERE ut.tenant_id=%s AND u.rol='client' ORDER BY u.id""",
                (tenant_id,))
    return cur.fetchall()


def emailul_contului(cur, user_id):
    cur.execute("SELECT email FROM public.users WHERE id=%s",
                (user_id,))
    return cur.fetchone()


def contul_dupa_email_2(cur, email):
    cur.execute("SELECT id, rol, activ, accounting_firm_id FROM public.users "
                        "WHERE lower(email)=%s AND NOT este_ai",   # [17.5-Z6, AC927 C1]
                (email,))
    return cur.fetchone()


def conturi_active_ale_cabinetului(cur, firm_id):
    cur.execute("SELECT id FROM public.users WHERE accounting_firm_id=%s AND activ=true "
                    "AND rol IN ('admin_firma', 'angajat') AND NOT este_ai",   # [17.5-Z6, AC927 C1] oamenii cabinetului
                (firm_id,))
    return cur.fetchall()


def id_si_activ_dupa_email(cur, email):
    cur.execute("SELECT id, activ FROM public.users WHERE email=%s AND NOT este_ai",   # [17.5-Z6, AC927 C1]
                (email,))
    return cur.fetchone()


def hash_parola(cur, user_id):
    cur.execute("SELECT password_hash FROM public.users WHERE id = %s",
                (user_id,))
    return cur.fetchone()


def permisiuni(cur, user_id):
    cur.execute("SELECT poate_pregati, poate_valida, poate_depune, rol "
                "FROM public.users WHERE id = %s",
                (user_id,))
    return cur.fetchone()


def cont_din_token_activare(cur, token_hash):
    cur.execute("""SELECT user_id FROM public.tokene_activare
                       WHERE token_hash=%s AND NOT folosit AND expira > now()""",
                (token_hash,))
    return cur.fetchone()


def cont_din_token_activare_2(cur, token_hash):
    cur.execute("""SELECT t.user_id FROM public.tokene_activare t JOIN public.users u ON u.id = t.user_id
                           WHERE t.token_hash=%s AND NOT t.folosit AND t.expira > now() AND NOT u.este_ai""",   # [17.5-Z6, AC927 C1] nicio activare
                (token_hash,))
    return cur.fetchone()


def schimbare_email_in_asteptare(cur, token_hash):
    cur.execute("SELECT s.id, s.user_id, s.tenant_id, s.email_vechi, s.email_nou "
                        "FROM public.schimbari_email s JOIN public.users u ON u.id = s.user_id "
                        "WHERE s.token_hash=%s AND s.confirmat_la IS NULL AND s.expira > now() AND NOT u.este_ai",   # [17.5-Z6, AC927 C1]
                (token_hash,))
    return cur.fetchone()


def urme_portal_ale_firmei(cur, tenant_id):
    cur.execute("SELECT actiune, detaliu, autor_id, creat_la FROM public.urme_portal "
                        "WHERE tenant_id=%s ORDER BY creat_la DESC LIMIT 200",
                (tenant_id,))
    return cur.fetchall()


def cate_firme_mai_are_contul(cur, user_id):
    cur.execute("SELECT count(*) AS n FROM public.user_tenants WHERE user_id=%s",
                (user_id,))
    return cur.fetchone()


# ── P7 · V2: scrierile, mutate din rute ──────────────────────────────

def scrie_acordul_termenilor(cur, user_id, cabinet_id, email, versiune):
    cur.execute("INSERT INTO public.acord_termeni (user_id, cabinet_id, email, versiune) "
                    "VALUES (%s,%s,%s,%s)",
                (user_id, cabinet_id, email, versiune))


def activeaza_contul_cu_nume(cur, nume, id_):
    cur.execute("UPDATE public.users SET activ=true, nume=%s WHERE id=%s",
                (nume, id_))


def leaga_contul_de_firma_idempotent(cur, user_id, tenant_id):
    cur.execute("INSERT INTO public.user_tenants (user_id, tenant_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (user_id, tenant_id))


def creeaza_cont(cur, email, password_hash, nume, rol):
    cur.execute("""INSERT INTO public.users (email, password_hash, nume, rol, accounting_firm_id, activ)
                               VALUES (%s, %s, %s, 'client', %s, true) RETURNING id""",
                (email, password_hash, nume, rol))
    return cur.fetchone()


def leaga_contul_de_firma(cur, user_id, tenant_id):
    cur.execute("INSERT INTO public.user_tenants (user_id, tenant_id) VALUES (%s, %s)",
                (user_id, tenant_id))


def stare_token_activare(cur, token_hash):
    """[lotul 13, deficiența 560] De ce nu mai merge un link (`tokene_activare`): (folosit, expirat, are_parola) sau None când tokenul nu
    există. `are_parola` = contul și-a setat parola (`parola_schimbata`), deci „intră cu emailul și parola” e un drum real."""
    cur.execute("SELECT t.folosit, t.expira <= now(), COALESCE(u.parola_schimbata, false) FROM public.tokene_activare t "
                "JOIN public.users u ON u.id = t.user_id WHERE t.token_hash = %s", (token_hash,))
    r = cur.fetchone()
    return (tuple(r.values()) if isinstance(r, dict) else tuple(r)) if r else None


def marcheaza_tokenul_folosit(cur, token_hash):
    cur.execute("UPDATE public.tokene_activare SET folosit=true WHERE token_hash=%s",
                (token_hash,))


def seteaza_parola(cur, password_hash, id_):
    cur.execute("UPDATE public.users SET password_hash=%s, parola_schimbata=true, activ=true WHERE id=%s",
                (password_hash, id_))


def dezactiveaza_clientul_firmei(cur, id_, user_tenantsWHEREtenant_id):
    cur.execute("""UPDATE public.users SET activ=false WHERE id=%s AND rol='client'
                           AND id IN (SELECT user_id FROM public.user_tenants WHERE tenant_id=%s)""",
                (id_, user_tenantsWHEREtenant_id))


def schimba_emailul(cur, email, id_):
    cur.execute("UPDATE public.users SET email=%s WHERE id=%s",
                (email, id_))


def confirma_schimbarea_de_email(cur, id_):
    cur.execute("UPDATE public.schimbari_email SET confirmat_la=now() WHERE id=%s",
                (id_,))


def sterge_schimbarile_de_email_neconfirmate(cur, p1):
    cur.execute("DELETE FROM public.schimbari_email "
                        "WHERE user_id=%s AND confirmat_la IS NULL",
                (p1,))


def cere_schimbarea_de_email(cur, user_id, tenant_id, email_vechi, email_nou, token_hash):
    cur.execute("INSERT INTO public.schimbari_email "
                        "(user_id, tenant_id, email_vechi, email_nou, token_hash, expira) "
                        "VALUES (%s, %s, %s, %s, %s, now() + interval '48 hours')",
                (user_id, tenant_id, email_vechi, email_nou, token_hash))


def dezleaga_contul_de_firma(cur, user_id, tenant_id):
    cur.execute("DELETE FROM public.user_tenants WHERE user_id=%s AND tenant_id=%s",
                (user_id, tenant_id))


def dezactiveaza_contul(cur, id_):
    cur.execute("UPDATE public.users SET activ=false WHERE id=%s",
                (id_,))


def dezactiveaza_contul_client(cur, id_):
    """[B3, 17.09.2026] Dezactivare CIRCUMSCRISĂ la conturi de client. Portalul (clientul titular)
    poate stinge doar conturi `rol='client'` rămase fără nicio firmă — NU angajați, admini de cabinet
    sau superadmini. Până azi portalul chema `dezactiveaza_contul` (NEscoped): un client titular
    dezactiva orice user fără rânduri în `user_tenants` (un angajat neatribuit, un admin ale cărui
    firme fuseseră scoase, superadminul). Întoarce numărul de rânduri atinse (0 = nu era client)."""
    cur.execute("UPDATE public.users SET activ=false WHERE id=%s AND rol='client'", (id_,))
    return cur.rowcount


def creeaza_cont_asistent(cur, email, password_hash, nume, accounting_firm_id, poate_pregati, poate_valida):
    """Contul unui asistent (`angajat`) al cabinetului.

    [drepturi_rol 04.10.2026] Fostul `creeaza_cont_de_client(cur, email, hash, nume, rol, accounting_firm_id)`:
    numele spunea „client” și parametrii erau numiți greșit — `rol` primea cabinetul, `accounting_firm_id` primea
    bifa de validare; INSERT-ul ieșea corect doar din poziție. Acum numele și parametrii spun ce se scrie, plus
    „Poate pregăti” (decizia Costin: munca curentă o face orice asistent)."""
    cur.execute("""INSERT INTO public.users (email, password_hash, nume, rol, accounting_firm_id, activ,
                                             poate_pregati, poate_valida)
                   VALUES (%s, %s, %s, 'angajat', %s, true, %s, %s) RETURNING id""",
                (email, password_hash, nume, accounting_firm_id, bool(poate_pregati), bool(poate_valida)))
    return cur.fetchone()
