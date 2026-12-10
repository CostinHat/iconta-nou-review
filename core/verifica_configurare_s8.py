"""Verificare numai la citire înainte de migrare. Nu afișează identități, credite sau chei."""
from cryptography.fernet import Fernet
from core.common import cfg
from core import observare


def motive():
    greseli=[]
    if cfg("POSTMARK_SERVER_TOKEN").strip():
        greseli.append("Postmark trebuie să rămână dezactivat")
    if cfg("ICONTA_EMAIL_CUTIE") or cfg("ICONTA_WHATSAPP_SIMULAT"):
        greseli.append("simulator activ")
    chei=[cfg(k).strip() for k in ("BREVO_API_KEY","RESEND_API_KEY")]
    if not all(chei) or len(set(chei))!=2:
        greseli.append("transport lipsă sau chei identice")
    else:
        status,cont=observare._apel_brevo(chei[0],"account")
        if status!=200 or not isinstance(cont,dict) or not cont.get("email"):
            greseli.append("cont Brevo neverificabil")
    if not cfg("ICONTA_ALERTA_EMAIL").strip() or observare.adresa_rezervata(cfg("ICONTA_ALERTA_EMAIL")):
        greseli.append("lipsește destinatarul dedicat al alertelor")
    for tip in ("ZI","LUNA"):
        s=cfg("RESEND_LIMITA_"+tip)
        if not s.isdecimal() or int(s)<1:
            greseli.append("plafon Resend lipsă pentru "+tip)
    try:
        Fernet(cfg("MFA_FERNET_KEY").encode())
    except (ValueError,TypeError):
        greseli.append("MFA_FERNET_KEY invalidă")
    if cfg("MFA_FERNET_KEY") and cfg("MFA_FERNET_KEY")==cfg("LIVRARE_FERNET_KEY"):
        greseli.append("cheile de criptare trebuie să fie distincte")
    return greseli


if __name__=="__main__":
    from core import livrare_email
    if not livrare_email.sigilare_disponibila():
        print("Avertizare: cheia de sigilare a emailurilor lipsește sau este invalidă. Expedierea funcționează fără copie pentru reexpediere.")
    erori=motive()
    if erori:
        raise SystemExit("REFUZ — "+", ".join(erori))
    print("S8 — configurație prezentă, Brevo și Resend. Fără trimitere.")
