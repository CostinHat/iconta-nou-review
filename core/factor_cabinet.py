"""AC414. Verificarea unui cod temporar este atomică cu avansarea contorului."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import struct
import time

from cryptography.fernet import Fernet, InvalidToken
from core import db, erori, protectie_login as protectie
from core.common import cfg_secret

DURATA_PAS = 30
DURATA_ACTIVARE = 300
ROLURI = ("admin_firma", "angajat", "superadmin")
MESAJ = "Cod incorect, expirat sau deja folosit."


def cutie():
    try:
        return Fernet(cfg_secret("MFA_FERNET_KEY").encode())
    except (RuntimeError, ValueError, TypeError) as exc:
        raise erori.ServiciuIndisponibil("Verificarea în doi pași nu este disponibilă momentan.") from exc


def qr_activare(email, secret):
    from io import BytesIO
    from urllib.parse import quote, urlencode
    from PIL import Image
    from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel

    eticheta = "iConta:" + quote(email, safe="")
    uri = "otpauth://totp/" + eticheta + "?" + urlencode({"secret": secret, "issuer": "iConta"})
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(uri)
    qr.make()
    # Patru module albe pe fiecare latură, scalare întreagă fără interpolare.
    n = qr.getModuleCount()
    imagine = Image.new("L", (n + 8, n + 8), 255)
    for y in range(n):
        for x in range(n):
            if qr.isDark(y, x):
                imagine.putpixel((x + 4, y + 4), 0)
    flux = BytesIO()
    imagine.resize(((n + 8) * 4, (n + 8) * 4), Image.Resampling.NEAREST).save(flux, format="PNG")
    return "data:image/png;base64," + base64.b64encode(flux.getvalue()).decode("ascii")


def cod_totp(secret, pas):
    cheie = base64.b32decode(secret)
    semn = hmac.digest(cheie, struct.pack(">Q", pas), "sha1")
    inceput = semn[-1] & 15
    numar = int.from_bytes(semn[inceput:inceput+4], "big") & 0x7fffffff
    return "%06d" % (numar % 1000000)


def pas_valid(secret, cod, ultim, acum=None):
    if not re.fullmatch(r"[0-9]{6}", cod):
        return None
    pas = int(time.time() if acum is None else acum) // DURATA_PAS
    for p in (pas, pas-1, pas+1):
        if p > ultim and hmac.compare_digest(cod_totp(secret, p), cod):
            return p
    return None


def amprenta(cod):
    return hashlib.sha256(cod.encode()).hexdigest()


def citeste(cur, uid):
    cur.execute("SELECT secret_sigilat,generatie,ultim_pas,rezerve FROM public.factor_cabinet WHERE user_id=%s FOR UPDATE", (uid,))
    return cur.fetchone() or (None, None, -1, [])


def consuma(cur, uid, stare, cod):
    sigiliu, generatie, ultim, rezerve = stare
    cod = (cod or "").strip()
    if not sigiliu:
        return False
    if re.fullmatch(r"[0-9a-fA-F]{24}", cod):
        digest = amprenta(cod.lower())
        if not any(hmac.compare_digest(digest, x) for x in rezerve):
            return False
        cur.execute("UPDATE public.factor_cabinet SET rezerve=array_remove(rezerve,%s) WHERE user_id=%s", (digest,uid))
        return True
    try:
        secret = cutie().decrypt(sigiliu.encode()).decode()
    except InvalidToken as exc:
        raise erori.ServiciuIndisponibil("Verificarea în doi pași nu este disponibilă momentan.") from exc
    p = pas_valid(secret, cod, ultim)
    if p is None:
        return False
    cur.execute("UPDATE public.factor_cabinet SET ultim_pas=%s WHERE user_id=%s", (p,uid))
    return True


def verifica(conn, u, cod):
    if u["rol"] not in ROLURI:
        return None
    with conn.cursor() as cur:
        stare = citeste(cur, u["id"])
        u["generatie"] = stare[1]
        if stare[0]:
            if not cod:
                return {"ok": False, "cod": "CERE_FACTOR", "necesita_cod": True}
            if not consuma(cur, u["id"], stare, cod):
                return {"ok": False, "cod": "FACTOR_INVALID", "mesaj": MESAJ}
    return None


def _identitate(cur, ctx):
    if ctx.get("preview") or ctx["rol"] not in ROLURI:
        raise erori.FaraDrept("Setarea este disponibilă doar în contul propriu.")
    cur.execute("SELECT email,password_hash FROM public.users WHERE id=%s AND activ AND rol=%s "
                "AND accounting_firm_id IS NOT DISTINCT FROM %s FOR UPDATE", (ctx["uid"],ctx["rol"],ctx["firm"]))
    r = cur.fetchone()
    if not r:
        raise erori.Neautentificat("Intră din nou în cont.")
    return r


def setare(ctx, date, ip):
    from core import auth_api
    uid = ctx["uid"]
    act = date.actiune
    if act not in ("stare", "incepe", "activeaza", "dezactiveaza"):
        raise erori.CerereGresita("Acțiune necunoscută.")
    refuz = alerta = None
    with db.get_conn() as conn, conn.cursor() as cur:
        cheie = protectie.incepe(conn,ip) if act != "stare" else None
        email, parola = _identitate(cur,ctx)
        stare = citeste(cur,uid)
        activ = bool(stare[0])
        if ctx.get("generatie") != stare[1]:
            raise erori.Neautentificat("Intră din nou în cont.")
        if act == "stare":
            return {"activ": activ}
        if not protectie.sp.ritm_incape(conn,"config_factor",str(uid),maxreq=8,fereastra_sec=900):
            raise erori.PreaDes(protectie.REFUZ)
        if not auth_api.verifica_parola_orice(date.parola, parola):
            refuz = "Parola actuală nu este corectă."
        elif act == "incepe" and not activ:
            secret = base64.b32encode(secrets.token_bytes(20)).decode()
            pachet = json.dumps([uid,stare[1],amprenta(parola),secret]).encode()
            return {"cheie":secret, "qr":qr_activare(email, secret), "activare":cutie().encrypt(pachet).decode()}
        elif act == "activeaza" and not activ:
            try:
                sigilat = date.activare.encode("ascii")
                if base64.urlsafe_b64encode(base64.b64decode(sigilat, altchars=b"-_", validate=True)) != sigilat:
                    raise InvalidToken
                titular, versiune, parola_initiala, secret = json.loads(cutie().decrypt(sigilat, ttl=DURATA_ACTIVARE))
            except (InvalidToken, ValueError, TypeError):
                titular = None
            if titular != uid or versiune != stare[1] or parola_initiala != amprenta(parola):
                refuz = "Cererea de activare a expirat. Începe din nou."
            elif (p := pas_valid(secret,date.cod.strip(),-1)) is None:
                refuz = MESAJ
            else:
                coduri = [secrets.token_hex(12) for _ in range(8)]
                sigiliu = cutie().encrypt(secret.encode()).decode()
        elif act == "dezactiveaza" and activ:
            if not consuma(cur,uid,stare,date.cod):
                refuz = MESAJ
            coduri, sigiliu, p = [], None, -1
        else:
            raise erori.Conflict("Setarea s-a schimbat. Redeschide Setări cont.")
        if refuz:
            alerta = protectie.esec(conn,cheie)
        else:
            generatie = secrets.token_hex(16)
            # upsert-ok: rândul utilizatorului este blocat și generația verificată în tranzacția curentă.
            cur.execute("INSERT INTO public.factor_cabinet(user_id,secret_sigilat,generatie,ultim_pas,rezerve) "
                        "VALUES (%s,%s,%s,%s,%s) ON CONFLICT(user_id) DO UPDATE SET secret_sigilat=excluded.secret_sigilat,"
                        "generatie=excluded.generatie,ultim_pas=excluded.ultim_pas,rezerve=excluded.rezerve",
                        (uid,sigiliu,generatie,p,[amprenta(x) for x in coduri]))
            token = auth_api.emite_token({"id":uid,"rol":ctx["rol"],"accounting_firm_id":ctx["firm"],"generatie":generatie})
            return {"activ": bool(sigiliu), "rezerve":coduri, "token":token}
    protectie.semnal(alerta)
    raise erori.CerereGresita(refuz)
