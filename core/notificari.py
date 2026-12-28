# -*- coding: utf-8 -*-
"""core/notificari.py — LIVRAREA notificărilor din aplicație (clopoțelul, `public.notificari`) pe canalul ales de fiecare utilizator:
WhatsApp (numărul confirmat + acordul) sau email (implicit).

Comanda Costin 17.10.2026, lotul 7 pct.2.1–2.3 (verbatim în DECIZII „Lotul 6 închis”):
- „Notificări WhatsApp [...]: mesaj scurt, fără conținut fiscal, cu link în aplicație. Emailul rămâne pentru confirmarea contului, resetarea
  parolei, linkul de logare și ca rezervă când WhatsApp nu livrează.” -> confirmarea, resetarea și linkul de logare NU trec pe aici (rămân
  emailuri tranzacționale în `uc_auth` / `uc_public`). Pe aici trec notificările clopoțelului: textul lor (cu firma, perioada, motivul)
  rămâne în aplicație; afară pleacă numai ETICHETA tipului (`TIPURI`: ce s-a întâmplat, fără cifre, fără conținut fiscal) și linkul.
- „în Setări cont, fiecare utilizator își pune numărul și alege WhatsApp sau email (implicit email). WhatsApp se activează numai după
  confirmarea numărului printr-un cod trimis pe WhatsApp și bifa de acord pentru mesaje.” -> `pe_whatsapp`, plus CHECK-ul din bază.
- „Notificare pentru mine (superadmin) la fiecare cerere de import și sesizare din Suport” și (2.6) „alertele importante vin la mine pe
  canalul de notificare” -> notificări de clopoțel pentru superadmini (`pentru_superadmini`), livrate la fel.

**De ce o „cutie de ieșire”, nu trimiterea pe loc.** `notificari_api.adauga` scrie rândul în tranzacția apelantului, cu `de_livrat = true`;
livrarea îl ia abia după ce tranzacția s-a comis (`livreaza_in_asteptare`, bucla din `main.lifespan`, la `INTERVAL_SEC`). O trimitere pe
loc ar fi plecat și pentru o tranzacție anulată după ea („nota a fost validată” pentru o validare întoarsă), și ar fi ținut conexiunea
peste apelul HTTP. Revendicarea e `FOR UPDATE SKIP LOCKED`, comisă ÎNAINTE de trimitere: cu două procese, un rând pleacă o singură dată
(cel mult o dată — ca la `notificari_scadenta`: o notificare pierdută se vede în jurnal, una dublă n-o mai iei înapoi).
Rândurile de dinainte de migrare au `de_livrat = false` (valoarea implicită a coloanei), deci nu pleacă retroactiv.
"""
import os
import re

from core import db
from core import observare as _obs
from core import repo_notificari_livrare as _repo
from core import repo_utilizatori as _ru
from core import whatsapp as _wa
from core.common import esc as _esc

INTERVAL_SEC = 30
LOT = 20

#: [17.10.2026] locurile din aplicație spre care trimite o notificare: `GET /deschide/<cheie>` -> `/#deschide=<cheie>`, iar aplicația, după
#: autentificare, apasă elementul cu `data-deschide="<cheie>"` (`static/js/app.js`). O rută cu o cale, nu un `#` în butonul WhatsApp: partea
#: variabilă a URL-ului din șablon e un sufix de cale. Mulțime ÎNCHISĂ (o cheie necunoscută duce la pagina principală).
DESCHIDERI = ("notificari", "raportari", "anunturi", "raport", "abonament", "suport")

#: [deficiența 320, comanda Costin 17.10.2026 7.2, verbatim în DECIZII] „În Setări cont → Notificări apar toate tipurile de notificări ale
#: aplicației, grupate (Termene și declarații, Facturi și SPV, Validări, Clienți, Cont și echipă), fiecare cu un rând care spune ce face
#: aplicația acolo; utilizatorul bifează ce îl interesează. Fiecare vede doar tipurile care îl privesc după drepturi; termenele și validările
#: vin bifate din oficiu; emailurile de cont (confirmare, resetare parolă, link de logare) nu sunt în listă și pleacă mereu; bifele decid
#: doar WhatsApp/email, clopoțelul din aplicație arată tot.”
GRUPURI = ("Termene și declarații", "Facturi și SPV", "Validări", "Clienți", "Cont și echipă", "Platformă")
#: [397, retestul 19.10.2026: „Notificări superadmin: «O alertă legislativă importantă» stă sub titlul «Termene și declarații»”] tipurile
#: PLATFORMEI (`cine: superadmin` — alertele legislative, sesizările și cererile de import ale cabinetelor) au grupa lor, „Platformă”,
#: văzută numai de superadmin; cele cinci grupe ale utilizatorilor rămân cum le-a numit comanda 7.2
#: grupele bifate din oficiu (cât omul n-a salvat altceva)
GRUPURI_IMPLICITE = ("Termene și declarații", "Validări")
#: cine vede tipul în Notificări (și cui i se trimite): `pregatire` / `validare` = bifa din Asistenți („Poate pregăti” / „Poate valida”;
#: administratorul cabinetului le are pe toate), `admin` = administratorul cabinetului, `cabinet` = orice om al cabinetului, `client` =
#: clientul din portal, `superadmin` = platforma
CINE = ("pregatire", "validare", "admin", "cabinet", "client", "superadmin")

#: tipurile clopoțelului -> eticheta trimisă în afara aplicației (fără cifre, fără conținut fiscal), locul din aplicație, grupa, rândul
#: din Notificări („ce face aplicația aici”) și cine îl vede. Mulțime ÎNCHISĂ: un tip nou scris în `notificari_api.adauga` fără intrare aici
#: e prins de `core/test_notificari_canal.py` (scanare AST a apelurilor).
TIPURI = {
    "termen_declaratie": {"eticheta": "o declarație cu termenul aproape, nedepusă", "deschide": "notificari", "grup": "Termene și declarații",
                          "rand": "Cu trei zile înainte de termenul unei declarații încă nedepuse, pe firmele tale.", "cine": "pregatire"},
    "declaratie_reluata": {"eticheta": "o declarație a revenit în coadă", "deschide": "notificari", "grup": "Termene și declarații",
                           "rand": "Când o declarație care aștepta validarea notelor s-a generat din nou și a intrat în coadă.",
                           "cine": "pregatire"},
    "depusa": {"eticheta": "o declarație pregătită de tine a fost depusă", "deschide": "notificari", "grup": "Termene și declarații",
               "rand": "Când un coleg a depus la ANAF o declarație pregătită de tine.", "cine": "pregatire"},
    "control_fiscal": {"eticheta": "o alertă nouă de control fiscal", "deschide": "notificari", "grup": "Termene și declarații",
                       "rand": "Când Control fiscal găsește o constatare roșie nouă: o restanță sau o diferență față de evidență.",
                       "cine": "validare"},
    "alerta_legislativa": {"eticheta": "o alertă legislativă importantă", "deschide": "anunturi", "grup": "Platformă",
                           "rand": "Când apare în Monitorul Oficial sau pe Portalul Legislativ un act care schimbă o regulă din aplicație.",
                           "cine": "superadmin"},
    "factura_primita": {"eticheta": "facturi noi primite din SPV", "deschide": "notificari", "grup": "Facturi și SPV",
                        "rand": "Când citirea automată din SPV aduce facturi noi de la furnizorii firmelor tale.", "cine": "pregatire"},
    # [lotul 12, comanda Costin 12.3 pct.1, verbatim: „C109: refuzul cronului ajunge la contabil prin notificare (clopoțel și email); pe
    # șablon se vede și starea ultimei emiteri.”] bifat din oficiu (`implicit`): emailul pleacă fără ca omul să-l fi cerut, iar bifa din
    # Notificări îl poate opri (320: „bifele decid doar WhatsApp/email, clopoțelul din aplicație arată tot”)
    "factura_recurenta_refuzata": {"eticheta": "o factură recurentă nu s-a emis", "deschide": "notificari", "grup": "Facturi și SPV",
                                   "rand": "Când emiterea automată a unei facturi recurente e refuzată: factura lunii nu pleacă, iar motivul "
                                           "e în clopoțel și pe șablon.", "cine": "pregatire", "implicit": True},
    # [lotul 12, C197] factura recurentă EMISĂ, dar cu un avertisment al emiterii (ex. livrarea intracomunitară fără întrebarea despre dovada
    # transportului — decizia Costin 12.3 pct.7: „avertisment la emitere, nu refuz”). Tip separat de refuz: eticheta trimisă pe email
    # („nu s-a emis”) ar fi falsă pentru o factură emisă. Bifat din oficiu, ca refuzul: avertismentul cere o acțiune a contabilului.
    "factura_recurenta_avertisment": {"eticheta": "o factură recurentă s-a emis cu un avertisment", "deschide": "notificari",
                                      "grup": "Facturi și SPV",
                                      "rand": "Când factura emisă automat dintr-o factură recurentă are un avertisment de urmărit (de exemplu, "
                                              "dovada transportului la o livrare intracomunitară); textul e în clopoțel.",
                                      "cine": "pregatire", "implicit": True},
    "de_validat": {"eticheta": "un element nou de validat", "deschide": "notificari", "grup": "Validări",
                   "rand": "Când un coleg trimite la validare o notă sau o declarație.", "cine": "validare"},
    "aprobata": {"eticheta": "un element pregătit de tine a fost validat", "deschide": "notificari", "grup": "Validări",
                 "rand": "Când o notă sau o declarație pregătită de tine a fost validată.", "cine": "pregatire"},
    "respinsa": {"eticheta": "un element pregătit de tine a fost respins", "deschide": "notificari", "grup": "Validări",
                 "rand": "Când o notă sau o declarație pregătită de tine a fost respinsă, cu motivul.", "cine": "pregatire"},
    # [lotul 13, deficiența 566: „«O solicitare nouă de la un client» e debifată implicit la administrator; mesajele clienților pot trece
    # neobservate.”] bifat din oficiu (`implicit`), ca refuzul facturii recurente: mesajul clientului cere un răspuns al cabinetului.
    # Datele existente (bifa salvată „nu” cât timp implicitul era greșit): `core/migrare_notificari_solicitare_client.py`
    "solicitare_client": {"eticheta": "o solicitare nouă de la un client", "deschide": "notificari", "grup": "Clienți",
                          "rand": "Când un client îți scrie din portal.", "cine": "cabinet", "implicit": True},
    "pachet_lunar": {"eticheta": "raportul lunar al firmei e gata", "deschide": "notificari", "grup": "Clienți",
                     "rand": "Când contabilul aprobă raportul lunar al firmei (Povestea lunii).", "cine": "client"},
    "mesaj_cabinet": {"eticheta": "un mesaj nou de la cabinet", "deschide": "notificari", "grup": "Clienți",
                      "rand": "Când cabinetul îți scrie în Solicitări — de exemplu, îți cere documente.", "cine": "client"},
    # [lotul 13, deficiența 565: „Sinteza pe email nu apare în Setări cont → Notificări”] emailul de seară al administratorului
    # (`core/sinteza_zilnica.py`, cron 19:00, luni–vineri). NU e o notificare de clopoțel: pleacă numai pe email (`doar_email`), oricare ar
    # fi canalul ales; bifa de aici o oprește sau o pornește. Bifat din oficiu: funcția e promisă pe site („Sinteza zilnică pe email”).
    "sinteza_zilnica": {"eticheta": "sinteza zilei din cabinet", "deschide": "notificari", "grup": "Cont și echipă",
                        "rand": "Seara, la 19:00, în zilele lucrătoare: ce s-a pregătit, validat, respins și depus azi și ce așteaptă "
                                "validarea. Vine numai pe email.", "cine": "admin", "implicit": True, "doar_email": True},
    "asistent_activat": {"eticheta": "un coleg și-a activat contul", "deschide": "notificari", "grup": "Cont și echipă",
                         "rand": "Când un coleg invitat în Asistenți își activează contul.", "cine": "admin"},
    # [lotul 13, 648] „Răspunsul la o sesizare trebuie să ajungă în clopoțel (și pe email, dacă utilizatorul nu e conectat).” Pornit din
    # oficiu (un răspuns cerut de om nu se pierde); linkul duce în Suport (banda `data-deschide="raport"`); scrisă de `uc_raportari`
    "raspuns_suport": {"eticheta": "un răspuns nou la sesizarea ta din Suport", "deschide": "raport", "grup": "Cont și echipă",
                       "rand": "Când echipa iConta.eu răspunde la o sesizare trimisă de tine din Suport.", "cine": "cabinet",
                       "implicit": True},
    # [17.5-Z25, AC1031] fără sumă în mesaj. `fara_email`: emailul lor pleacă separat (factura cu PDF, datele de verificat), oricare ar fi bifa;
    # aici rămân clopoțelul și WhatsApp, ca omul să nu primească două emailuri pentru același lucru
    "factura_abonament_noua": {"eticheta": "factura de abonament iConta.eu", "deschide": "abonament", "grup": "Cont și echipă",
                               "rand": "Când se emite factura de abonament. Factura în PDF vine întotdeauna pe email.", "cine": "admin", "implicit": True,
                               "fara_email": True},
    "date_facturare": {"eticheta": "datele de facturare ale cabinetului cer verificarea ta", "deschide": "abonament", "grup": "Cont și echipă",
                       "rand": "Când datele pentru factura de abonament trebuie confirmate sau adresa de email a fost respinsă.", "cine": "admin",
                       "implicit": True, "fara_email": True},
    "factura_abonament": {"eticheta": "plata abonamentului iConta.eu", "deschide": "abonament", "grup": "Cont și echipă",
                          "rand": "La scadența facturii de abonament, la 15 și la 30 de zile după ea și înainte de sfârșitul gratuității.", "cine": "admin",
                          "implicit": True},
    "limita_documente": {"eticheta": "o firmă a folosit documentele incluse în abonament", "deschide": "abonament", "grup": "Cont și echipă",
                         "rand": "Când o firmă ajunge la cele 30 de documente citite de AI incluse în lună. Lucrul nu se oprește.", "cine": "admin",
                         "implicit": True},
    # [17.5-Z25, AC1034] cererea de acord pentru vederea de suport
    "acces_suport": {"eticheta": "iConta.eu cere acordul să vadă aplicația, pentru suport", "deschide": "suport", "grup": "Cont și echipă",
                     "rand": "Când echipa iConta.eu cere acordul tău să vadă aplicația, numai în citire.", "cine": "admin", "implicit": True},
    "sesizare": {"eticheta": "o sesizare nouă în Suport", "deschide": "raportari", "grup": "Platformă",
                 "rand": "Când un cabinet trimite o sesizare din Suport.", "cine": "superadmin"},
    "cerere_import": {"eticheta": "o cerere nouă de import din altă aplicație", "deschide": "raportari", "grup": "Platformă",
                      "rand": "Când un cabinet cere, din Suport, importul dintr-o aplicație pe care încă n-o citim.", "cine": "superadmin"},
}


def vede_tipul(tip, actor):
    """PURĂ. Tipul îl privește pe `actor` ({rol, poate_pregati, poate_valida})? Administratorul cabinetului are toate drepturile cabinetului."""
    cine, rol = TIPURI[tip]["cine"], (actor or {}).get("rol")
    if cine == "superadmin":
        return rol == "superadmin"
    if cine == "client":
        return rol == "client"
    if rol in ("client", "superadmin"):   # [340, 18.10.2026] superadminul (platforma) vede numai tipurile lui, nu pe ale cabinetelor
        return False
    if rol == "admin_firma":
        return True
    return {"pregatire": bool(actor.get("poate_pregati")), "validare": bool(actor.get("poate_valida")), "admin": False,
            "cabinet": True}[cine]


def implicit(tip):
    """Bifat din oficiu: grupele implicite și [340, 18.10.2026] tipurile superadminului — „Notificare pentru mine (superadmin) la fiecare
    cerere de import și sesizare din Suport” (comanda Costin 17.10.2026 pct.2.3, DECIZII „Lotul 6 închis de Costin”), deci pornite fără
    o bifă a lui. [lotul 12, C109] Și tipul marcat `implicit`: refuzul facturii recurente, pe care comanda 12.3 pct.1 îl cere „prin
    notificare (clopoțel și email)”, deci pornit fără bifa omului."""
    return (TIPURI[tip]["grup"] in GRUPURI_IMPLICITE or TIPURI[tip]["cine"] == "superadmin"
            or bool(TIPURI[tip].get("implicit")))


def dorit(tip, preferinte):
    """PURĂ. Tipul pleacă pe WhatsApp / email? Bifa salvată a omului; fără ea, implicitul grupei. Clopoțelul îl arată oricum."""
    if isinstance(preferinte, dict) and tip in preferinte:
        return bool(preferinte[tip])
    return implicit(tip)


def lista_pentru(actor, preferinte):
    """[{grup, tipuri: [{cheie, eticheta, rand, bifat}]}] — tipurile care îl privesc pe `actor`, în ordinea grupelor."""
    out = []
    for g in GRUPURI:
        t = [{"cheie": k, "eticheta": v["eticheta"], "rand": v["rand"], "bifat": dorit(k, preferinte)}
             for k, v in TIPURI.items() if v["grup"] == g and vede_tipul(k, actor)]
        if t:
            out.append({"grup": g, "tipuri": t})
    return out


def _baza():
    return os.environ.get("ICONTA_BAZA_URL", "https://iconta.eu").rstrip("/")


def link(tip):
    return "%s/deschide/%s" % (_baza(), TIPURI[tip]["deschide"])


def pe_whatsapp(d):
    """PURĂ. Notificarea pleacă pe WhatsApp numai dacă omul a ales canalul, are numărul confirmat și a dat acordul."""
    return bool(d and d["canal"] == "whatsapp" and d["telefon"] and d["confirmat"] and d["acord"])


def _propozitie(t):
    """„un element pregătit de tine a fost respins” -> „Un element pregătit de tine a fost respins.”"""
    t = (t or "").strip()
    return (t[:1].upper() + t[1:] + ("" if t.endswith((".", "!", "?")) else ".")) if t else ""


#: o sumă cu moneda ei („1.234 lei”, „1.234,56 RON”, „121,00 EUR”), cu virgula / spațiul dinaintea ei — conținut fiscal, nu pleacă pe email
_SUMA = re.compile(r",?\s*(?<![\d.,])[-−]?\d[\d.]*(?:,\d+)?\s*(?:lei|RON|EUR|USD|GBP|CHF|euro)\b", re.I)


def rezumat(text):
    """PURĂ. [lotul 13, 567] Ce element și la ce firmă, din textul notificării din clopoțel — FĂRĂ conținutul fiscal (motivul respingerii,
    avertismentul, sumele), care rămâne în aplicație (regula emailului de notificare: „eticheta, nu conținutul fiscal”, gărzile C109 /
    C197). Textele clopoțelului au forma „<Firma>: <elementul> <ce s-a întâmplat>. Motiv: …” (`uc_comun._cu_firma`): se ia PRIMA
    propoziție, fără ce urmează după „Motiv: ” / „Motivul: ” / „avertisment: ” (textul avertismentului, C197), și fără SUME (o sumă cu
    moneda ei, oriunde în propoziție: „D300 09/2026, 1.234 lei” -> „D300 09/2026”; valul 5, plasa pe 59896e5c: `e2e_lot7` — „fără cifre”)."""
    t = " ".join(str(text or "").split())
    if not t:
        return ""
    prop = re.split(r"(?<=[.!?])\s", t, maxsplit=1)[0]
    m = re.search(r"\b(Motivul|Motiv|avertismente|avertisment): ", prop)
    if m:   # „Motiv: …” pleacă cu tot cu cuvânt; „cu 1 avertisment: …” rămâne „cu 1 avertisment”
        prop = prop[:m.start() if m.group(1).startswith("Motiv") else m.end() - 2]
    prop = _SUMA.sub("", prop)
    prop = prop.rstrip(" ,;:.")
    return prop if prop.endswith((".", "!", "?")) else prop + "."


def html_email(tip, text=None):
    """[lotul 13, deficiența 567: „Text stricat («Ai un element pregătit de tine a fost respins»); emailul nu spune ce element și la ce
    firmă.”] Eticheta tipului e o PROPOZIȚIE de sine stătătoare (nu se mai lipește după „Ai …”, care strica jumătate din tipuri: „Ai un
    coleg și-a activat contul”, „Ai raportul lunar al firmei e gata”), urmată de `rezumat(text)`: firma și elementul, din textul
    notificării din clopoțel, fără conținutul fiscal (motivul, cifrele rămân în aplicație). Pe WhatsApp pleacă în continuare numai
    eticheta (șablonul Meta)."""
    rez = rezumat(text)
    numai_email = TIPURI[tip]["cine"] == "superadmin"
    detaliu = ("<p style='background:#f3f6fa;border-left:3px solid #3d8fd6;padding:8px 12px'>%s</p>"
               "<p style='color:#374151'>Detaliile sunt în aplicație.</p>" % _esc(rez)) if rez else ""
    return ("<div style='font-family:Arial,sans-serif;max-width:520px'>"
            "<p><b>%s</b></p>%s"
            "<p><a href='%s' style='background:#3d8fd6;color:#fff;padding:9px 18px;border-radius:6px;text-decoration:none'>"
            "Deschide iConta.eu</a></p>"
            "<p style='color:#6b7280;font-size:12px'>%s</p></div>") % (
                _esc(_propozitie(TIPURI[tip]["eticheta"])), detaliu, _esc(link(tip)),
                "Această notificare vine pe email." if numai_email else
                "Notificările tale vin pe email. Le poți primi pe WhatsApp din Setări cont → Notificări.")


def subiect_email(tip):
    return "iConta.eu — %s" % TIPURI[tip]["eticheta"]


def _jurnal(nid, user_id, tip, canal, stare, mesaj_id=None, rezerva=False, detaliu=None):
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            _repo.scrie_jurnalul(cur, nid, user_id, tip, canal, TIPURI[tip]["deschide"], mesaj_id, stare, rezerva,
                                 (detaliu or "")[:500] or None)
        conn.commit()


def _pe_email(nid, d, tip, rezerva=False, detaliu=None):
    if TIPURI[tip].get("fara_email"):       # [17.5-Z25, AC1031] emailul tipului pleacă separat; al doilea ar fi dublura lui
        _jurnal(nid, d["uid"], tip, "email", "netrimis", rezerva=rezerva, detaliu="; ".join(x for x in (detaliu, "emailul pleacă separat") if x))
        return "netrimis"
    ok = _obs.trimite_email_html_sau_semnaleaza("notificare %s" % tip, d["email"], subiect_email(tip), html_email(tip, d.get("text")),
                                                  intern=TIPURI[tip]["cine"]=="superadmin")
    _jurnal(nid, d["uid"], tip, "email", "trimis" if ok else "netrimis", rezerva=rezerva, detaliu=detaliu)
    return "email" if ok else "netrimis"


def livreaza(nid, d, tip):
    """O notificare, pe canalul omului. Întoarce canalul pe care a plecat: 'whatsapp' | 'email' | 'netrimis'."""
    if tip not in TIPURI:
        raise ValueError("tip de notificare fără etichetă de livrare: %r" % tip)
    # D1. Preferința salvată înainte de S8 nu poate devia alertele platformei.
    if TIPURI[tip]["cine"] == "superadmin":
        return _pe_email(nid, d, tip)
    if pe_whatsapp(d):
        try:
            mid = _wa.trimite_notificare(d["telefon"], TIPURI[tip]["eticheta"], TIPURI[tip]["deschide"])
        except (_wa.Neconfigurat, _wa.Refuzat, OSError) as e:
            # rezerva: WhatsApp n-a primit cererea -> emailul, acum, cu motivul în jurnal
            return _pe_email(nid, d, tip, rezerva=True, detaliu="WhatsApp: %s" % e)
        _jurnal(nid, d["uid"], tip, "whatsapp", "trimis", mesaj_id=mid)
        return "whatsapp"
    return _pe_email(nid, d, tip)


def _revendica(limita):
    """Rândurile de livrat, revendicate (`de_livrat = false`) și comise înaintea trimiterii; cu destinatarul lor."""
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            randuri = _repo.revendica(cur, limita)
            if not randuri:
                conn.rollback()
                return []
        conn.commit()
    return [(r[0], r[1], {"uid": r[2], "email": r[3], "canal": r[4], "telefon": r[5], "confirmat": r[6], "acord": r[7], "activ": r[8],
                          "preferinte": r[9], "text": r[10]})
            for r in randuri]


#: [320] ce scrie jurnalul livrării pentru un tip debifat de om: nu pleacă pe canal, rămâne în clopoțel
DETALIU_NEBIFAT = "nebifat în Setări cont → Notificări: rămâne în clopoțel"


def livreaza_in_asteptare(limita=LOT):
    """Un pas al buclei: livrează ce a rămas în cutia de ieșire. Întoarce {canal: câte}."""
    rez = {}
    for nid, tip, d in _revendica(limita):
        if not d["activ"] or tip not in TIPURI:
            canal = "netrimis"
            _jurnal(nid, d["uid"], tip if tip in TIPURI else "de_validat", "email", "netrimis",
                    detaliu="cont inactiv" if not d["activ"] else "tip fără etichetă de livrare: %s" % tip)
        elif not dorit(tip, d.get("preferinte")):
            # [320] „bifele decid doar WhatsApp/email, clopoțelul din aplicație arată tot”: nebifat în Notificări -> rămâne în clopoțel
            canal = "nedorit"
            _jurnal(nid, d["uid"], tip, d["canal"] if d["canal"] in ("email", "whatsapp") else "email", "netrimis",
                    detaliu=DETALIU_NEBIFAT)
        else:
            try:
                canal = livreaza(nid, d, tip)
            except Exception as e:  # noqa: BLE001 — o notificare căzută nu le oprește pe celelalte; eșecul se semnalează
                _obs.esec_secundar("livrare notificare %s" % nid, e)
                canal = "netrimis"
        rez[canal] = rez.get(canal, 0) + 1
    return rez


def superadmini(conn):
    """Id-urile superadminilor activi (destinatarii notificărilor de platformă)."""
    with conn.cursor() as cur:
        return _repo.superadmini(cur)


def pentru_superadmini(conn, tip, text, legatura=None):
    """O notificare de clopoțel pentru fiecare superadmin, în tranzacția apelantului; livrarea pe canal vine după commit."""
    from core import notificari_api as _n
    return _n.adauga_multi(conn, superadmini(conn), tip, text, legatura)


def stare_livrare(mesaj_id, stare, detaliu=None):
    """Webhook-ul: starea unui mesaj WhatsApp. „esuat” pe o notificare fără rezervă -> emailul pleacă acum (o singură dată)."""
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            r = _repo.scrie_starea_mesajului(cur, mesaj_id, stare, detaliu)
            rezerva = None
            if r and stare == "esuat" and not r[3] and r[2] in TIPURI:
                _repo.marcheaza_rezerva(cur, mesaj_id)
                e = _ru.emailul_contului(cur, r[1])
                rezerva = (r[0], {"uid": r[1], "email": e[0], "text": _repo.textul(cur, r[0])}, r[2]) if e else None   # [567]
        conn.commit()
    if rezerva:
        _pe_email(rezerva[0], rezerva[1], rezerva[2], rezerva=True, detaliu="WhatsApp nu a livrat: %s" % (detaliu or "fără motiv"))
    return bool(r)
