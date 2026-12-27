# -*- coding: utf-8 -*-
"""USE_CASE — rutele `/asistenti`.

[P7 · valul use-case, 13.09.2026] Corpurile astea stateau in `main.py`, adica in stratul HTTP, si
isi deschideau singure tranzactia. Textul canonic (`PLAN_HARDENING.md:840`) spune ca use-case-ul e
cel care **detine tranzactia si orchestreaza**; aici e mutarea, nu o rescriere.

CE S-A PASTRAT, literă cu literă: corpul, cu tot cu blocurile `with db.get_conn()`, in aceeasi
ordine, cu aceleasi efecte. CE S-A TRADUS: `HTTPException(cod, mesaj)` a devenit
`_erori.<Clasa>(mesaj)` — acelasi mesaj, iar codul se pune la loc in stratul HTTP, dintr-o singura
harta. Se poate face fiindca `HTTPException` **nu e prinsa nicaieri** in aplicatie.

CE A RAMAS IN `main.py`: semnatura rutei (FastAPI valideaza pe ea), docstringul ei, si o linie care
cheama functia de aici prin adaptorul `_http`.
"""

from core import asistenti_api as _asist
from core import db
from core.mesaje import mesaj_din_cod
from core import erori as _erori
from core import uc_comun as _uc_comun
from core.mesaje import (mesaj_din_cod, EMAIL_INVALID)
from core import db, observare as _obs
import os
from core import repo_utilizatori
import psycopg2.extras as _E_audit
from core.common import esc as _esc_html   # [C39] text scris de om în HTML-ul emailurilor

#: [deficiența 487, lotul 12: „Se poate crea un asistent fără nicio firmă alocată.”]
COD_ASISTENT_FARA_FIRME = "ASISTENT_FARA_FIRME"
#: [598, lotul 12] emailul invitației n-a plecat (serviciul de email nu a răspuns): ce face administratorul ca să ajungă linkul la coleg
MESAJ_INVITATIE_NETRIMISA = ("Contul colegului e creat, dar emailul cu linkul de activare nu a plecat acum (serviciul de email nu a răspuns). "
                             "Spune-i colegului să deschidă iConta.eu și să aleagă „Am uitat parola” cu adresa %s: primește pe email un "
                             "link nou.")
MESAJ_ASISTENT_FARA_FIRME = ("Bifează cel puțin o firmă pe care o lucrează colegul: un asistent fără firme nu are nimic de lucrat în "
                             "aplicație (la fel, când îi scoți ultima firmă, contul lui se dezactivează).")


def asistenti_lista(ctx):
    """[P7 · use-case] Corpul rutei `/asistenti`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        return {
            "sumar": _asist.sumar(conn, cabinet_id),
            "actori": _asist.lista_actori(conn, cabinet_id),
        }


def asistenti_detalii(uid, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.detalii_actor(conn, cabinet_id, uid)
        if not r.get("ok"):
            raise _erori.Inexistent(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_permisiuni(uid, date, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/permisiuni`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.set_permisiuni(
            conn, cabinet_id, uid,
            date.get("poate_pregati", False),
            date.get("poate_valida", False),
            date.get("poate_depune", False),
        )
        if not r.get("ok"):
            raise _erori.CerereGresita(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_atribuie(uid, tid, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/firme/{tid}`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.atribuie_firma(conn, cabinet_id, uid, tid)
        if not r.get("ok"):
            raise _erori.CerereGresita(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_elimina(uid, tid, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/firme/{tid}`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.elimina_firma(conn, cabinet_id, uid, tid)
        if not r.get("ok"):
            raise _erori.CerereGresita(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_dezactiveaza(uid, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/dezactiveaza`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.dezactiveaza(conn, cabinet_id, uid, ctx["uid"])
        if not r.get("ok"):
            raise _erori.CerereGresita(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_reactiveaza(uid, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/reactiveaza`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.reactiveaza(conn, cabinet_id, uid)
        if not r.get("ok"):
            raise _erori.CerereGresita(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_finalizeaza_firme(uid, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/finalizeaza-firme`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.aplica_regula_zero_firme(conn, cabinet_id, uid)
        if not r.get("ok"):
            raise _erori.CerereGresita(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_semafor(zile, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/echipa/semafor`; docstringul ei a ramas in stratul HTTP."""
    if zile < 1:
        raise _erori.DateInvalide("Numărul de zile privite înapoi trebuie să fie cel puțin 1 — "
                                     "s-a primit %d." % zile)
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        return _asist.semafor_echipa(conn, cabinet_id, zile)


def asistenti_erori(zile, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/echipa/erori`; docstringul ei a ramas in stratul HTTP."""
    if zile < 1:
        raise _erori.DateInvalide("Numărul de zile privite înapoi trebuie să fie cel puțin 1 — "
                                     "s-a primit %d." % zile)
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        return _asist.erori_echipa(conn, cabinet_id, zile)


def asistenti_centralizator(de, pana, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/echipa/centralizator`; docstringul ei a ramas in stratul HTTP."""
    if de and pana and str(pana) < str(de):
        raise _erori.DateInvalide("Sfârșitul intervalului (%s) e înaintea începutului "
                                     "(%s). Raportul se cere pe un interval, iar intervalul "
                                     "are o ordine." % (pana, de))
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        return _asist.centralizator(conn, cabinet_id, de=de, pana=pana)


def asistenti_jurnal(de, pana, limit, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/echipa/jurnal`; docstringul ei a ramas in stratul HTTP."""
    if de and pana and str(pana) < str(de):
        raise _erori.DateInvalide("Sfârșitul intervalului (%s) e înaintea începutului "
                                     "(%s). Raportul se cere pe un interval, iar intervalul "
                                     "are o ordine." % (pana, de))
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        return _asist.jurnal(conn, cabinet_id, de=de, pana=pana, limit=limit)


def asistenti_calitate(uid, de, pana, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/calitate`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.calitate(conn, cabinet_id, uid, de=de, pana=pana)
        if not r.get("ok"):
            raise _erori.Inexistent(mesaj_din_cod(r.get("cod")))
        return r


def asistenti_activitate(uid, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti/{uid}/activitate`; docstringul ei a ramas in stratul HTTP."""
    cabinet_id = _uc_comun._cer_admin_cabinet(ctx)
    with db.get_conn() as conn:
        r = _asist.activitate(conn, cabinet_id, uid)
        if not r.get("ok"):
            raise _erori.Inexistent(mesaj_din_cod(r.get("cod")))
        return r


def asistent_creeaza(date, ctx):
    """[P7 · use-case] Corpul rutei `/asistenti`; docstringul ei a ramas in stratul HTTP."""
    from core import nucleu as _nucleu
    import secrets as _sec
    email = date.email.strip().lower()
    if not _uc_comun._email_valid(email):  # [R138] altfel `«»@#$%` devine un cont de `angajat`
        # [440] lângă câmpul de email (`camp` = `email`, ecranul îl pune pe `asi-email`), ca refuzul adresei ocupate
        raise _erori.DateInvalide({"mesaj": EMAIL_INVALID, "erori_campuri": [{"camp": "email", "mesaj": EMAIL_INVALID}]})
    with db.get_conn() as conn:
        with conn.cursor(cursor_factory=_E_audit.RealDictCursor) as cur:
            _uc_comun._refuza_email_ocupat(repo_utilizatori.contul_dupa_email(cur, email), "angajat", email,
                                           "asistent", "email", _erori.DateInvalide)
            # [lotul 10, C73 / U3] adresa luată între verificare și scriere -> același refuz ca verificarea (422 pe câmp), nu 500
            from core import chei_unice as _chei
            with _chei.refuza_dublura(cur, _uc_comun.CHEIE_EMAIL, _uc_comun._refuz_email_la_cursa("angajat", email, "asistent", "email",
                                                                                                _erori.DateInvalide)):
                uid = repo_utilizatori.creeaza_cont_asistent(cur, email, _nucleu.hash_parola(_sec.token_urlsafe(16)),
                                                             date.nume or email.split("@")[0], ctx["firm"],
                                                             date.poate_pregati, date.poate_valida)["id"]
        # [deficiența 319, comanda Costin 17.10.2026 7.2] „Bifează ce poate face [...] Poate depune [...] Bifează firmele pe care le
        # lucrează”: din aceeași invitație, cu verificările ecranului colegului (`set_permisiuni`, `atribuie_firma`) — în ACEEAȘI
        # tranzacție cu contul: o firmă din alt cabinet refuză invitația întreagă, nu lasă un cont fără link și fără firme
        if not (date.firme or []):
            # [487, lotul 12] un asistent fără firme nu vede nimic de lucru, iar contul lui stă activ degeaba; aceeași regulă ca la
            # scoaterea ultimei firme din ecranul colegului (`asistenti_api.aplica_regula_zero_firme`: contul se dezactivează). Refuzul
            # stă pe lista firmelor; ridicat în tranzacția contului (după verificarea adresei, ca ea să fie spusă întâi) -> nimic scris.
            raise _erori.DateInvalide({"mesaj": MESAJ_ASISTENT_FARA_FIRME, "cod": COD_ASISTENT_FARA_FIRME,
                                       "erori_campuri": [{"camp": "firme", "mesaj": MESAJ_ASISTENT_FARA_FIRME}]})
        if date.poate_depune:
            _r = _asist.set_permisiuni(conn, _uc_comun._cer_admin_cabinet(ctx), uid, date.poate_pregati, date.poate_valida, True)
            if not _r.get("ok"):
                raise _erori.CerereGresita(mesaj_din_cod(_r.get("cod")))
        for tid in date.firme or []:
            _r = _asist.atribuie_firma(conn, _uc_comun._cer_admin_cabinet(ctx), uid, int(tid))
            if not _r.get("ok"):
                raise _erori.CerereGresita(mesaj_din_cod(_r.get("cod")))
        with conn.cursor() as cur:
            tok = _sec.token_urlsafe(32)
            _uc_comun._pune_token(cur, tok, uid, "48 hours")
            from core import repo_cabinet as _rcab
            nume_cab = _rcab.nume_cabinet(cur, ctx["firm"])
    baza = os.environ.get("ICONTA_BAZA_URL", "http://localhost:8010")
    link = baza + "/#activare=" + tok
    # [lotul 13, 560] „Emailul asistentului spune «în cabinetul tău» fără numele cabinetului”
    html = (("<p>Bună,</p><p>Ai fost adăugat ca asistent în cabinetul <b>%s</b> pe iConta.eu.</p>" % _esc_html(nume_cab)) if nume_cab else
            "<p>Bună,</p><p>Ai fost adăugat ca asistent pe iConta.eu.</p>") + (
            "<p><a href='%s' style='display:inline-block;background:#3d8fd6;color:#fff;padding:10px 22px;border-radius:6px;text-decoration:none'>Activează contul</a></p>"
            "<p>După activare, intră cu emailul <b>%s</b> și parola setată. Linkul e valabil 48 de ore.</p>") % (link, _esc_html(email))
    # [R73] ALERTA: fara linkul de activare, asistentul nu are cont.
    # [lotul 13, 560 / 268] tranzacțional: pe Postmark (fără „Dezabonează-te”), Brevo rezervă
    if _obs.trimite_email_html_sau_semnaleaza("email invitatie asistent", email, "Acces asistent iConta.eu" + ((" — " + nume_cab) if nume_cab else ""),
                                              html, alerta=True, fara_urmarire=True):
        return {"ok": True, "user_id": uid}
    # [598, lotul 12 — clasa: eșecul unui canal extern spus contabilului, cu ce face aplicația în loc] ecranul spunea „Invitație trimisă”
    # și când emailul n-a plecat: contul e creat, linkul nu a ajuns la coleg
    return {"ok": True, "user_id": uid, "email_trimis": False, "mesaj": MESAJ_INVITATIE_NETRIMISA % email}

