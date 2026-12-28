"""
core/observare.py — strat de observare: măsoară timpi + ocupare pool, alertă pe prag.
Modul IZOLAT și SUBSTITUIBIL: rutele nu știu că există; canalul de alertă
(Brevo azi, Slack mâine) se schimbă fără să atingi nimic altceva.

Ce monitorizează:
  - query/operație lentă (durată > prag)         -> alertă
  - pool aproape epuizat (ocupare > prag %)       -> alertă
  - eroare la conexiune DB                         -> alertă imediată

Throttling: aceeași alertă nu se retrimite mai des de N minute (anti-spam).
Logica de throttling + decizie prag e PURĂ (testabilă fără DB/email).
Trimiterea efectivă Brevo se dovedește pe server.
"""
from __future__ import annotations
import os
import time

from core.common import cfg

REGULI = "2026.1"
MODUL = "observare"

# Config din env — citită LA APEL prin cfg() (nu înghețată la import, item 5).
# Praguri (float): ICONTA_PRAG_QUERY_SEC=2.0, ICONTA_PRAG_POOL_PCT=80 (% maxconn),
#   ICONTA_ALERTA_THROTTLE_MIN=15. Email: ICONTA_ALERTA_EMAIL (destinatar),
#   ICONTA_SENDER_EMAIL (sender). Cheie Brevo: BREVO_API_KEY.
_EMAIL_IMPLICIT = "contact@iconta.eu"   # destinatar + sender impliciti (SPF/DKIM iconta.eu)

# stare throttling: {cheie_alerta: ultima_trimitere_epoch}
_ultima_alerta = {}


# ============================================================
#  THROTTLING — pur, testabil
# ============================================================
def trebuie_trimisa(cheie, acum=None, throttle_min=None, stare=None):
    """
    True dacă alerta cu 'cheie' poate fi trimisă (n-a fost trimisă recent).
    Pură: primește acum + stare, nu citește ceasul/global direct.
    """
    acum = acum if acum is not None else time.time()
    throttle_min = cfg("ICONTA_ALERTA_THROTTLE_MIN", "15", float) if throttle_min is None else throttle_min
    stare = _ultima_alerta if stare is None else stare
    ultima = stare.get(cheie)
    if ultima is None or (acum - ultima) >= throttle_min * 60:
        stare[cheie] = acum
        return True
    return False


# ============================================================
#  DECIZIE PRAG — pur, testabil
# ============================================================
def pool_ocupare_pct(folosite, maxconn):
    """Procent de ocupare a pool-ului. Pură."""
    if maxconn <= 0:
        return 0.0
    return 100.0 * folosite / maxconn


def evalueaza_pool(folosite, maxconn, prag_pct=None):
    """
    Întoarce (alerta_da, pct, mesaj). Pură.
    """
    prag = cfg("ICONTA_PRAG_POOL_PCT", "80", float) if prag_pct is None else prag_pct
    pct = pool_ocupare_pct(folosite, maxconn)
    if pct >= prag:
        return True, pct, ("Pool DB la %.0f%% (%d/%d conexiuni). "
                           "Crește maxconn sau verifică operații lente."
                           % (pct, folosite, maxconn))
    return False, pct, None


def evalueaza_durata(eticheta, durata_sec, prag_sec=None):
    """Întoarce (alerta_da, mesaj) pentru o operație cronometrată. Pură."""
    prag = cfg("ICONTA_PRAG_QUERY_SEC", "2.0", float) if prag_sec is None else prag_sec
    if durata_sec >= prag:
        return True, ("Operație lentă: %s a durat %.2fs (prag %.1fs)."
                      % (eticheta, durata_sec, prag))
    return False, None


# ============================================================
#  CANAL ALERTĂ — Brevo (substituibil). Se dovedește pe server.
# ============================================================
def _apel_brevo(token, cale, corp=None):
    import json
    import urllib.error
    import urllib.request
    API = "https://api.brevo.com/v3/"
    if not token:
        return 0, {}
    req = urllib.request.Request(API+cale,data=json.dumps(corp).encode() if corp is not None else None,
                                 headers={"api-key":token,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=8) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as ex:
        return ex.code, {}
    except (OSError,ValueError,TypeError):
        return -1, {}


def _trimite_brevo(subiect, mesaj):
    """Compatibilitate pentru apelanții de alerte, exclusiv pe canalul intern."""
    from core import canal_intern
    return canal_intern.anunta(subiect, mesaj)


def adresa_dezabonata(catre):
    """[268] Adresa e în registrul dezabonărilor (core/dezabonare.py)? Ridică dacă registrul nu se poate citi (`refuz_dezabonare` îl
    face motiv de refuz: emailul informativ nu pleacă, fail-closed)."""
    from core import db, dezabonare as _dez
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            r = _dez.e_dezabonata(cur, catre)
        conn.rollback()
    return r


def refuz_dezabonare(catre):
    """De ce NU pleacă un email la `catre` (text), sau None. Nu ridică: registrul care nu se poate citi e un refuz, cu motivul lui."""
    from core import dezabonare as _dez
    try:
        d = adresa_dezabonata(catre)
    except Exception as e:  # noqa: BLE001 — devine motivul refuzului, nu se pierde
        return "registrul dezabonărilor nu s-a putut citi (%s: %s), deci emailul către %s nu pleacă" % (type(e).__name__, e, catre)
    return ("adresa %s s-a dezabonat de la emailurile informative iConta.eu" % _dez.normalizeaza(catre)) if d else None


import contextvars as _contextvars

#: [AC730] De ce n-a plecat ultimul email încercat în contextul curent: textul pe care îl vede contabilul lângă adresă. Îl scrie numai
#: `trimite_email_html`, pe calea care a refuzat; None = transportul n-a spus de ce.
_MOTIV_ESEC = _contextvars.ContextVar("motiv_esec_email", default=None)


def motiv_ultimului_esec():
    """[AC730] Motivul ultimului eșec al lui `trimite_email_html` în acest context, sau None când transportul n-a comunicat unul."""
    return _MOTIV_ESEC.get()


def uita_motivul_esecului():
    """[AC730] Șterge motivul reținut, înaintea unei noi încercări (un motiv vechi nu se lipește de altă adresă)."""
    _MOTIV_ESEC.set(None)


def _esec(motiv):
    _MOTIV_ESEC.set(motiv)
    return False


#: [17.5-Q12, AC192] Domeniile rezervate pentru teste și documentație (RFC 2606, RFC 6761): `.test`, `.example`, `.invalid`, `.localhost` și numele
#: însele, plus example.com / .net / .org — cu orice subdomeniu, indiferent de majuscule. Un email către ele NU încearcă niciun transport extern
#: (Postmark, Brevo — nici ca rezervă); pe instanța de probă trece numai prin cutia de test (`ICONTA_EMAIL_CUTIE`).
DOMENII_REZERVATE = ("test", "example", "invalid", "localhost", "example.com", "example.net", "example.org")


def adresa_rezervata(catre):
    """True dacă adresa are un domeniu rezervat (sau e fără domeniu valid). PURĂ."""
    dom = str(catre or "").strip().rsplit("@", 1)[-1].strip().rstrip(".").lower() if "@" in str(catre or "") else ""
    if not dom:
        return True
    return any(dom == r or dom.endswith("." + r) for r in DOMENII_REZERVATE)


def _domeniu(catre):
    """Numai domeniul adresei, pentru jurnal (fără partea personală)."""
    return str(catre or "").rsplit("@", 1)[-1].lower() if "@" in str(catre or "") else "?"


def _in_cutia_de_test(director, catre, subiect, html, antete):
    """[15.10.2026, lotul 4] CUTIA POȘTALĂ DE TEST: pe instanța de probă (`ICONTA_EMAIL_CUTIE`, pus numai de `scripts/e2e_poarta.py`)
    emailul se scrie ca fișier JSON în director, în loc să plece — probele își iau de acolo linkul de confirmare a înregistrării, pe
    care altfel numai destinatarul îl vede. Producția nu are variabila (gard `core/test_cutia_email_numai_la_proba.py`)."""
    import json
    import time
    cale = os.path.join(director, "%d_%s.json" % (time.time_ns(), "".join(c if c.isalnum() else "_" for c in catre)))
    try:
        os.makedirs(director, exist_ok=True)
        with open(cale, "w", encoding="utf-8") as f:
            json.dump({"catre": catre, "subiect": subiect, "html": html, "antete": antete}, f, ensure_ascii=False)
    except OSError as e:          # cutia care nu primește = emailul care n-a plecat (probele îl simulează așa: director needitabil)
        print("[email netrimis, cutia de test] %s -> %s: %s" % (subiect, catre, e))
        return _esec("cutia de probă a refuzat mesajul (%s)" % (e.strerror or type(e).__name__))
    return True


# [p30_email_generic]
def trimite_email_html(catre, subiect, html, attachments=None, reply_to=None,
                       expeditor_nume="iConta.eu", informativ=False, intern=False, cerere=None, fara_urmarire=False):
    """Email HTML catre un destinatar arbitrar (nu doar alerta interna).
    Refoloseste cheia Brevo + sender-ul (env, citit la apel). Intoarce True/False.

    reply_to: adresa la care raspunde destinatarul (Reply-To). From-ul RAMANE
      ICONTA_SENDER_EMAIL (implicit contact@iconta.eu) - autorizat SPF/DKIM pe iconta.eu; NU se
      trimite From pe alt domeniu (ar pica SPF/DMARC). Folosit de F131 (core/notificari_scadenta.py::emite_pentru_firma):
      emailul pleaca in numele firmei (expeditor_nume='<Firma> prin iConta.eu'), dar reply-to
      = adresa firmei ca raspunsul clientului sa ajunga la ea, nu la iConta.
    expeditor_nume: numele afisat al expeditorului (implicit 'iConta.eu').
    informativ: [268, comanda 4 a lotului 5] emailul e INFORMATIV sau de promovare (sinteza zilnică, recomandările) — singurele cu
      subsolul „Dezabonează-te” și antetele List-Unsubscribe, și singurele oprite la o adresă din registrul dezabonărilor (refuzul se
      scrie în jurnal, funcția întoarce False; registrul necitibil = refuz). Implicit (False): email TRANZACȚIONAL (confirmări,
      invitații, resetarea parolei, linkul de logare, facturi, rapoarte) — fără dezabonare și fără plafonul de alerte. intern=True folosește plafonul global. Lista celor
      informative e închisă: core/dezabonare.py, gard core/test_dezabonare.py."""
    antete = {}
    _MOTIV_ESEC.set(None)
    if informativ:
        from core import dezabonare as _dez
        motiv = refuz_dezabonare(catre)
        if motiv:
            print("[email netrimis, %s] %s -> %s" % (motiv, subiect, catre), flush=True)
            return _esec(motiv)
        html = html + _dez.subsol_html(catre)
        antete = _dez.antete(catre)
    if intern:
        from core import canal_intern
        return canal_intern.trimite(catre, subiect, html)
    if _domeniu(catre) == "asistent-ai.invalid":   # [17.5-Z6, AC927 C1] contul asistentului AI nu primește mesaje, nici în cutia de probă
        print("[email netrimis, cont al asistentului AI] %s" % subiect, flush=True)
        return _esec("destinatarul e asistentul AI al cabinetului, care nu primește mesaje")
    cutie = cfg("ICONTA_EMAIL_CUTIE")
    if cutie:
        return _in_cutia_de_test(cutie, catre, subiect, html, antete)
    if adresa_rezervata(catre):   # [17.5-Q12, AC192] înaintea oricărui transport extern, și a rezervei
        print("[email netrimis, domeniu rezervat de test: %s] %s" % (_domeniu(catre), subiect), flush=True)
        return _esec("adresa are un domeniu rezervat pentru teste (%s), deci mesajul nu pleacă" % _domeniu(catre))
    brevo_key = cfg("BREVO_API_KEY")
    if informativ and not brevo_key:
        return _esec("trimiterea mesajelor informative nu este configurată pe server")
    import json
    import urllib.request
    corp = {
        "sender": {"email": cfg("ICONTA_SENDER_EMAIL", _EMAIL_IMPLICIT), "name": expeditor_nume},
        "to": [{"email": catre}],
        "subject": subiect,
        "htmlContent": html,
    }
    if antete:
        corp["headers"] = antete
    if reply_to:
        corp["replyTo"] = {"email": reply_to}
    if attachments:
        # attachments = list de {"content": <base64 str>, "name": <str>}
        corp["attachment"] = attachments
    if not informativ:
        from core import livrare_email
        try:
            return livrare_email.trimite(corp, cerere, **({"fara_urmarire": True} if fara_urmarire else {}))
        except Exception as exc:
            livrare_email.semnal("Urmărire întreruptă — " + type(exc).__name__)
            return False
    payload = json.dumps(corp).encode()
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email", data=payload,
        headers={"api-key": brevo_key, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status in (200, 201) or _esec("furnizorul de e-mail a răspuns cu codul %s" % r.status)
    except Exception as e:
        print("[email esuat Brevo] %s -> %s: %s" % (subiect, catre, e))
        return _esec("furnizorul de e-mail a refuzat mesajul (%s)" % e)


def trimite_email_html_sau_semnaleaza(eticheta, catre, subiect, html, alerta=False, **k):
    """`trimite_email_html` + semnalarea eșecului, într-un singur loc. Întoarce True/False (emailul a plecat sau nu).

    DE CE (15.10.2026): `trimite_email_html` semnalează eșecul prin `False` (fără cheie Brevo, Brevo refuză, rețeaua cade) și practic
    nu aruncă. Patru locuri îl prindeau NUMAI pe excepție (`try: ... except: esec_secundar(..., alerta=True)`) — resetarea parolei,
    linkul de logare, activarea asistentului, bun venit — deci alerta R73 „cale de acces” nu pleca niciodată la un eșec real; alte
    șapte ignorau rezultatul cu totul, iar invitația de cabinet îi spunea superadminului „a plecat” fără să știe. Aici eșecul, oricum
    ar veni, ajunge în `esec_secundar` (cu alertă numai unde tăcerea taie accesul cuiva — criteriul R73 din `esec_secundar`).
    Gard: `core/test_email_html_rezultat.py` (orice apel direct al lui `trimite_email_html` în producție își citește rezultatul)."""
    try:
        ok = trimite_email_html(catre, subiect, html, **k)
    except Exception as e:  # noqa: BLE001 — eșecul se semnalează mai jos, operația principală continuă
        esec_secundar(eticheta, e, alerta=alerta)
        return False
    if not ok and adresa_rezervata(catre) and not cfg("ICONTA_EMAIL_CUTIE"):
        return False   # [17.5-Q12, AC192] oprit intenționat (domeniu rezervat de test): nu e un eșec de semnalat
    if not ok:
        if alerta and not k.get("intern") and not k.get("informativ"):
            # În pană totală jurnalul și banda Admin înlocuiesc alerta de transport.
            from core import livrare_email
            try:
                alerta = not livrare_email.incident_activ()
            except Exception:
                pass  # păstrează alerta dacă nu putem citi starea
        esec_secundar(eticheta, RuntimeError("emailul către %s nu a plecat (adresa dezabonată, Brevo a refuzat, lipsește cheia sau rețeaua — "
                                                  "motivul e în rândul de jurnal de dinainte)" % catre),
                      alerta=alerta)
    return bool(ok)


def alerteaza(cheie, subiect, mesaj, acum=None):
    """
    Trimite alerta DOAR dacă throttling permite. cheie = grupează alertele
    de același fel (ex. 'pool_plin') ca să nu se retrimită des.

    **SINCRONĂ, și rămâne așa.** Întoarce dacă alerta chiar a plecat, iar `expirare_cote` numără pe
    răspunsul ăsta. Cine nu are nevoie de răspuns și nu vrea să aștepte Brevo folosește
    `alerteaza_in_fundal`.
    """
    if trebuie_trimisa(cheie, acum=acum):
        return _trimite_brevo(subiect, mesaj)
    return False


def alerteaza_in_fundal(cheie, subiect, mesaj, acum=None):
    """Ca `alerteaza`, dar trimiterea pleacă pe un FIR PROPRIU. Întoarce dacă a fost pornită.

    **[P5 val 3, 10.09.2026] De ce.** Alerta despre un eșec secundar se ridică din interiorul unui
    `except` care, de cele mai multe ori, e sub un `with db.get_conn()`. Apelul la Brevo are termen
    de **10 s** — deci o conexiune din cele 10 ale pool-ului stătea blocată tot atâta, pentru un
    e-mail care n-are nicio legătură cu tranzacția. *Alerta nu e un efect al tranzacției: e o
    observație despre ceva care s-a întâmplat deja.*

    **Firul NU e `daemon`.** Interpretorul îl așteaptă la oprirea procesului, deci o alertă ridicată
    cu o clipă înainte de restart tot pleacă. Întârzierea maximă a opririi e chiar termenul de 10 s
    al apelului. *O alertă pierdută la restart ar fi exact tăcerea pe care funcția asta există s-o
    înlăture.*

    **Ce se pierde, declarat:** apelantul nu mai află dacă e-mailul a plecat. De-aia funcția e
    separată, nu o schimbare a celei de sus — `expirare_cote` numără pe răspunsul ei.
    """
    if not trebuie_trimisa(cheie, acum=acum):
        return False
    import threading
    threading.Thread(target=_trimite_brevo, args=(subiect, mesaj),
                     name="alerta-brevo", daemon=False).start()
    return True


# ============================================================
#  CRONOMETRU — wrapper peste o operație. Emite alertă dacă e lentă.
# ============================================================
class masoara:
    """
    Context manager: cronometrează un bloc, alertă dacă depășește pragul.
        with masoara("D406 firma X"):
            ... operație ...
    Rutele NU știu de el — se pune în get_conn-wrapper sau în dispatch.
    """
    def __init__(self, eticheta, prag_sec=None):
        self.eticheta = eticheta
        self.prag_sec = prag_sec
        self.t0 = None
        self.durata = None

    def __enter__(self):
        self.t0 = time.time()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.durata = time.time() - self.t0
        if exc_type is not None:
            # eroare în timpul operației — alertă imediată (ex. DB căzut)
            alerteaza("eroare_op:" + self.eticheta,
                      "Eroare la %s" % self.eticheta,
                      "%s: %s" % (exc_type.__name__, exc))
            return False  # nu înghite excepția
        lent, mesaj = evalueaza_durata(self.eticheta, self.durata, self.prag_sec)
        if lent:
            alerteaza("lent:" + self.eticheta, "Operație lentă", mesaj)
        return False


# ============================================================
#  VERIFICARE POOL — apelată periodic sau după fiecare request
# ============================================================
def verifica_pool(pool_obj, maxconn):
    """
    Inspectează ocuparea pool-ului și alertează la prag. Întoarce pct.
    pool_obj: ThreadedConnectionPool. Numărul de conexiuni folosite se
    deduce din structura internă (_used) — verificat pe server, defensiv.
    """
    try:
        folosite = len(getattr(pool_obj, "_used", {}))
    except Exception:
        return None
    alerta, pct, mesaj = evalueaza_pool(folosite, maxconn)
    if alerta:
        alerteaza("pool_plin", "Pool DB aproape epuizat", mesaj)
    return pct


# ============================================================
#  ESEC PE CALE SECUNDARA — inghitit, dar NU tacut
# ============================================================
def esec_secundar(eticheta, eroare, alerta=False):
    """Un efect secundar a esuat. Operatia principala continua, dar eroarea NU dispare.

    DE CE (27.07.2026): 15 locuri aveau `except: pass` peste un query. Alegerea de a nu
    opri operatia principala e corecta - un audit_log care crapa nu trebuie sa impiedice
    login-ul. Dar tacerea nu era o alegere, era o scapare: nimic, nicaieri, nu spunea ca
    s-a intamplat. Un audit_log care esueaza tacut e mai rau decat unul absent, pentru ca
    `alerta_acces` il citeste ca sa detecteze acces anormal - deci gardul de securitate ar
    raporta linistit "0 verificati" pe o baza care nu se scrie.

    alerta=True doar pentru caile unde tacerea are cost legal sau de securitate (evidenta
    prelucrarilor GDPR, provisionare esuata). Restul: log. Alerta pe orice ar produce
    zgomot, iar un canal zgomotos se ignora - alt fel de tacere.
    """
    print("[esec secundar: %s] %s: %s" % (eticheta, type(eroare).__name__, eroare), flush=True)
    if alerta:
        import traceback
        # [P5 val 3] ÎN FUNDAL: apelantul e aproape întotdeauna sub un `with db.get_conn()`, iar
        # Brevo are termen de 10 s. Nimeni nu citește rezultatul de aici, deci nu se pierde nimic
        # în afară de așteptare.
        alerteaza_in_fundal("secundar_%s" % eticheta,
                            "Eșec pe cale secundară: %s" % eticheta,   # [317, lotul 12] alertele operatorului, cu diacritice
                            "Operația principală a continuat, dar „%s” a eșuat:\n\n%s"
                            % (eticheta, traceback.format_exc()))
