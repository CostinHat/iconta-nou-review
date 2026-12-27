"""AC411. Acceptarea la API și confirmarea livrării sunt evenimente distincte."""
import json
import logging
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from cryptography.fernet import Fernet, InvalidToken
from core import db, canal_intern, repo_notificari_livrare as ep
from core.common import cfg

log = logging.getLogger(__name__)
PRAG_CREDITE = 30
ASTEPTARE_SEC = 900
PRINCIPAL = "brevo"
REZERVA = "resend"


def cheie(nume):
    p = cfg("BREVO_API_KEY").strip()
    r = cfg("RESEND_API_KEY").strip()
    return p if nume==PRINCIPAL else (r if r!=p else "")


def _apel(nume, cale, corp=None, *, intern=False):
    from core import observare
    if nume==PRINCIPAL:
        return observare._apel_brevo(cheie(nume),cale,corp)
    if nume!=REZERVA or not cheie(nume):
        return 0, {}
    headers={"Authorization":"Bearer "+cheie(nume),"Content-Type":"application/json","User-Agent":"iConta/17.5"}
    data=None
    if corp is not None:
        exp=corp["sender"]
        nume_exp=" ".join(exp["name"].replace("<","").replace(">","").split())
        date={"from":nume_exp+" <"+exp["email"]+">","subject":corp["subject"],
              "to":[d["email"] for d in corp["to"]],
              **({"text":corp["textContent"]} if "textContent" in corp else {"html":corp["htmlContent"]})}
        if "replyTo" in corp:
            date["reply_to"]=corp["replyTo"]["email"]
        if corp.get("attachment"):
            date["attachments"]=[{"filename":f["name"],"content":f["content"]} for f in corp["attachment"]]
        headers["Idempotency-Key"]="iconta-"+uuid.uuid4().hex
        data=json.dumps(date).encode()
    req=urllib.request.Request("https://api.resend.com/"+cale,headers=headers,data=data)
    try:
        with urllib.request.urlopen(req,timeout=8) as r:
            status,rezultat=r.status,json.load(r)
            limite=getattr(r,"headers",{})
    except urllib.error.HTTPError as ex:
        return ex.code,{}
    except (OSError,ValueError,TypeError):
        return -1,{}
    if intern:
        # Fără alertă recursivă despre consumul propriei alerte.
        return status,rezultat
    for tip,n in (("daily","ZI"),("monthly","LUNA")):
        plafon=cfg("RESEND_LIMITA_"+n)
        folosit=limite.get("x-resend-"+tip+"-quota")
        if plafon.isdecimal() and str(folosit).isdecimal():
            avertizare_cota("resend-"+tip,int(plafon)-int(folosit))
    return status,rezultat


def emite(nume, corp, *, intern=False):
    status, raspuns = _apel(nume,"smtp/email" if nume==PRINCIPAL else "emails",corp,**({"intern":True} if intern else {}))
    identificator = raspuns.get("messageId" if nume==PRINCIPAL else "id") if isinstance(raspuns,dict) else None
    if status in (200,201) and isinstance(identificator,str) and identificator.strip():
        return "acceptat", identificator
    # [17.5-Z24, AC1024] 504 = răspunsul s-a pierdut pe drum, mesajul poate fi acceptat (ca la expirarea cererii, -1). 502 = serviciul nu
    # răspunde: rezerva preia, altfel o pană a unui furnizor ar opri și linkurile de acces.
    if status == 504:
        return "incert", None
    if status in (0,401,402,403,429) or status >= 500:
        return "refuz_furnizor", None
    if status < 0 or 200 <= status < 300:
        return "incert", None
    return "refuz", None


def semnal(motiv,rezolvat=False):
    try:
        with db.get_conn() as conn, conn.cursor() as cur:
            functie=ep.episod_se_incheie if rezolvat else ep.episod_incepe
            trimite=functie(cur,"mail-s8:"+motiv)
        if trimite and not rezolvat:
            log.warning("Livrare email — %s",motiv)
            canal_intern.anunta("Livrare email", motiv)
    except Exception as exc:
        log.error("Alertă email indisponibilă (%s)",type(exc).__name__)


CATEGORIE_PANA = "mail-s8:ambele"


def incident_activ():
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT ultima_trimitere FROM public.alerte_cooldown WHERE categorie=%s",
                    (ep.PREFIX_EPISOD + CATEGORIE_PANA,))
        rand = cur.fetchone()
    return rand[0].isoformat() if rand else None


def incident(rezolvat=False, ident=None):
    """Un singur câștigător la fiecare tranziție, inclusiv între instanțe."""
    with db.get_conn() as conn, conn.cursor() as cur:
        if not rezolvat:
            nou = ep.episod_incepe(cur, CATEGORIE_PANA)
        else:
            # O confirmare târzie a unui mesaj vechi nu dovedește revenirea.
            cur.execute("DELETE FROM public.alerte_cooldown a USING public.livrari_tranzactionale l "
                        "WHERE a.categorie=%s AND l.id=%s AND l.stare='livrat' "
                        "AND l.creat_la>=a.ultima_trimitere "
                        "RETURNING a.ultima_trimitere, "
                        "GREATEST(0, floor(extract(epoch FROM clock_timestamp()-a.ultima_trimitere)))::bigint",
                        (ep.PREFIX_EPISOD + CATEGORIE_PANA, ident))
            inchis = cur.fetchone()
    if not rezolvat:
        if nou:
            log.error("Pană totală la livrarea emailurilor tranzacționale. Brevo și Resend nu livrează.")
        return
    if not inchis:
        return
    start, secunde = inchis
    ore, rest = divmod(secunde, 3600)
    minute, sec = divmod(rest, 60)
    mesaj = ("Livrarea emailurilor tranzacționale a fost restabilită. "
             "Începutul incidentului a fost %s. Durata incidentului a fost %d h %02d min %02d s."
             % (start.isoformat(timespec="seconds"), ore, minute, sec))
    log.info("%s", mesaj)
    if not canal_intern.anunta("Livrarea emailurilor a fost restabilită", mesaj):
        log.error("Emailul de revenire nu a fost expediat. Verifică jurnalul și plafonul.")


def avertizare_cota(nume, ramase):
    semnal("Cel mult %d credite rămase — %s" % (PRAG_CREDITE,nume),ramase>PRAG_CREDITE)


def _cutie():
    try:
        return Fernet(cfg("LIVRARE_FERNET_KEY").encode())
    except (ValueError, TypeError):
        return None


def sigilare_disponibila():
    return _cutie() is not None


def inscrie(corp, cerere=None):
    cutie = _cutie()
    sigiliu = cutie.encrypt(json.dumps(corp).encode()) if cutie else None
    if cutie is None:
        log.warning("Cheia de sigilare a emailurilor lipsește sau este invalidă. Mesajul pleacă fără copie pentru reexpediere.")
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO public.livrari_tranzactionale (furnizor,stare,continut,control_la,cerere) "
                    "VALUES ('brevo','expediere',%s,now()+interval '2 minutes',%s) "
                    "ON CONFLICT (cerere) DO NOTHING RETURNING id",(sigiliu,cerere))
        r = cur.fetchone()
        return r[0] if r else None   # [AC980] aceeași cerere, a doua oară: mesajul ei e deja înscris


def noteaza(ident,nume,stare,ref):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE public.livrari_tranzactionale SET stare=%s,furnizor=%s,referinta=%s,"
                    "continut=CASE WHEN %s THEN continut ELSE NULL END,control_la=now()+interval '30 seconds' "
                    "WHERE id=%s",(stare,nume,ref,stare=="acceptat" and nume==PRINCIPAL,ident))
        if cur.rowcount != 1:
            raise RuntimeError("Livrare fără rând de urmărire")


def trimite(corp, cerere=None, fara_urmarire=False):
    """[17.5-Z24, AC1024] `fara_urmarire`: mesajul poartă un link de acces. Brevo rescrie linkurile prin adresa lui de urmărire și nu oprește
    asta pe mesaj, deci întâi Resend; Brevo rămâne rezerva, ca omul să nu piardă accesul."""
    if fara_urmarire and cheie(REZERVA):
        return _trimite_acces(corp, cerere)
    ident = inscrie(corp,cerere)
    if ident is None:
        # Aceeași cerere urmărește prima livrare; poate să fie încă în lucru sau refuzată.
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT stare FROM public.livrari_tranzactionale WHERE cerere=%s", (cerere,))
            rand = cur.fetchone()
            return bool(rand and rand[0] in ("acceptat", "livrat"))
    stare,ref = emite(PRINCIPAL,corp)
    nume = PRINCIPAL
    if stare=="refuz_furnizor":
        nume = REZERVA
        stare,ref = emite(nume,corp)
        if stare in ("refuz_furnizor","incert"):
            incident()
        else:
            semnal("Tranzacțional principal — refuz_furnizor")
            if stare!="acceptat":
                semnal("Tranzacțional rezervă — "+stare)
    elif stare!="acceptat":
        semnal("Tranzacțional principal — "+stare)
    noteaza(ident,nume,stare,ref)
    return stare=="acceptat"


def _trimite_acces(corp, cerere):
    ident = inscrie(corp, cerere)
    if ident is None:
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT stare FROM public.livrari_tranzactionale WHERE cerere=%s", (cerere,))
            rand = cur.fetchone()
            return bool(rand and rand[0] in ("acceptat", "livrat"))
    nume = REZERVA
    stare, ref = emite(nume, corp)
    if stare == "refuz_furnizor":
        semnal("Tranzacțional rezervă — refuz_furnizor")
        nume = PRINCIPAL
        stare, ref = emite(nume, corp)
        if stare in ("refuz_furnizor", "incert"):
            incident()
    elif stare != "acceptat":
        semnal("Tranzacțional rezervă — " + stare)
    noteaza(ident, nume, stare, ref)
    return stare == "acceptat"


def verdict(nume,ref):
    if nume==REZERVA:
        status,date=_apel(nume,"emails/"+urllib.parse.quote(ref,safe=""))
        if status!=200 or not isinstance(date,dict) or date.get("id")!=ref:
            return "necunoscut"
        event=date.get("last_event")
        if event in ("delivered","opened","clicked"):
            return "livrat"
        if event in ("bounced","complained","suppressed"):
            return "refuz_destinatar"
        return "esec" if event=="failed" else "asteptare"
    status,date = _apel(nume,"smtp/statistics/events?"+urllib.parse.urlencode({"messageId":ref,"days":1}))
    if status!=200 or not isinstance(date,dict) or not isinstance(date.get("events"),list):
        return "necunoscut"
    stari = {e.get("event") for e in date["events"] if isinstance(e,dict) and e.get("messageId")==ref}
    if "delivered" in stari:
        return "livrat"
    if stari & {"hardBounce","hard_bounce","invalid","spam","unsubscribed","blocked","complaint"}:
        return "refuz_destinatar"
    if "error" in stari:
        return "esec"
    return "asteptare"


def aloca():
    # O cerere ambiguă după o cădere nu se repetă automat.
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,furnizor,referinta,stare,continut,extract(epoch from now()-creat_la) "
                    "FROM public.livrari_tranzactionale WHERE stare IN ('acceptat','expediere','reexpediere') "
                    "AND control_la<=now() ORDER BY control_la LIMIT 1 FOR UPDATE SKIP LOCKED")
        r = cur.fetchone()
        if r:
            cur.execute("UPDATE public.livrari_tranzactionale SET control_la=now()+interval '2 minutes' WHERE id=%s",(r[0],))
        return r


def controleaza(r):
    ident,nume,ref,stare,cifrat,varsta = r
    stare = verdict(nume,ref) if stare=="acceptat" else "incert"
    if stare in ("necunoscut","asteptare"):
        if varsta < ASTEPTARE_SEC:
            return
        stare = "neconfirmat"
    motiv = "Confirmare "+nume+" — "+stare if stare!="livrat" else None
    if stare=="esec" and nume==PRINCIPAL and cifrat and varsta<ASTEPTARE_SEC:
        cutie = _cutie()
        try:
            corp = json.loads(cutie.decrypt(bytes(cifrat))) if cutie else None
        except InvalidToken:
            corp = None
        if corp is None:
            log.warning("Copia emailului nu poate fi desigilată. Reexpedierea a fost oprită.")
            noteaza(ident,nume,stare,ref)
            return
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("UPDATE public.livrari_tranzactionale SET stare='reexpediere',continut=NULL "
                        "WHERE id=%s AND stare='acceptat' AND furnizor='brevo' RETURNING id",(ident,))
            if not cur.fetchone():
                return
        nume = REZERVA
        stare,ref = emite(nume,corp)
    noteaza(ident,nume,stare,ref)
    if nume==REZERVA and stare in ("esec","refuz_furnizor","incert","neconfirmat"):
        incident()
    elif motiv:
        semnal(motiv)
    elif stare=="livrat":
        incident(True,ident)
        with db.get_conn() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM public.alerte_cooldown WHERE categorie LIKE %s OR categorie LIKE %s",
                        ("episod:mail-s8:Confirmare "+nume+" — %","episod:mail-s8:Tranzacțional "+
                         ("principal" if nume==PRINCIPAL else "rezervă")+" — %"))


def cota(nume):
    status,date = _apel(nume,"account")
    planuri = date.get("plan") if isinstance(date,dict) else None
    credite = [p.get("credits") for p in (planuri or []) if isinstance(p,dict) and p.get("type") in ("free","payAsYouGo","subscription")
               and p.get("creditsType")=="sendLimit" and isinstance(p.get("credits"),(int,float))]
    if status!=200 or not credite:
        semnal("Cotă necunoscută — "+nume)
    else:
        semnal("Cotă necunoscută — "+nume,True)
        avertizare_cota(nume,min(credite))


def ciclu():
    if cfg("ICONTA_EMAIL_CUTIE") or cfg("ICONTA_MEDIU")=="test":
        return
    canal_intern.preia_backup()
    for nume in (PRINCIPAL,REZERVA):
        semnal("Transport neconfigurat — "+nume,bool(cheie(nume)))
        if nume==PRINCIPAL and cheie(nume):
            cota(nume)
    termen = time.monotonic() + 25
    for _ in range(25):
        if time.monotonic() >= termen:
            break
        r = aloca()
        if not r:
            break
        try:
            controleaza(r)
        except Exception as exc:
            log.error("Control email imposibil (%s)",type(exc).__name__)
            semnal("Control email întrerupt")
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("UPDATE public.livrari_tranzactionale SET continut=NULL WHERE continut IS NOT NULL "
                    "AND creat_la<now()-interval '15 minutes'")
        cur.execute("DELETE FROM public.livrari_tranzactionale WHERE creat_la<now()-interval '7 days' AND continut IS NULL")
