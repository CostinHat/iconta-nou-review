"""AC413/415. Ferestre glisante comune tuturor proceselor, fără IP în notificări."""
import hashlib
import ipaddress
from core import db, erori, stare_partajata as sp, repo_notificari_livrare as ep

LIMITA_IP = 20
FEREASTRA = 900
VARFURI = {"logari": (30, 300), "inscrieri": (10, 300)}
REFUZ = "Prea multe încercări. Încearcă din nou peste câteva minute."


def adresa(ip):
    try:
        a = ipaddress.ip_address(str(ip).strip().split("%")[0])
    except ValueError:
        return "necunoscut"
    return str(getattr(a, "ipv4_mapped", None) or a)


def _serie(cur, categorie, valoare):
    cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                ("S8/" + categorie + "/" + valoare,))


def incepe(conn, ip, email=None):
    """Încuietoarea se eliberează la commit după verificarea parolei și contorizare."""
    cheie = hashlib.sha256(adresa(ip).encode()).hexdigest()
    with conn.cursor() as cur:
        _serie(cur, "ip", cheie)
        if email:
            _serie(cur, "cont", email)
    if sp.cereri_in_fereastra(conn, "login_ip", cheie, FEREASTRA) >= LIMITA_IP:
        raise erori.PreaDes(REFUZ)
    if email and sp.login_blocat(conn, email):
        raise erori.PreaDes("Prea multe încercări eșuate pentru acest cont. Încearcă din nou peste câteva minute.")
    return cheie


def eveniment(conn, fel):
    prag, sec = VARFURI[fel]
    categorie = "s8_" + fel
    with conn.cursor() as cur:
        _serie(cur, "varf", categorie)
        cur.execute("DELETE FROM public.cereri_ritm WHERE cheie=%s AND la<=now()-make_interval(secs=>%s)", (categorie, sec))
        cur.execute("INSERT INTO public.cereri_ritm (cheie,ip) VALUES (%s,'total')", (categorie,))
    n = sp.cereri_in_fereastra(conn, categorie, "total", sec)
    with conn.cursor() as cur:
        if n < prag:
            ep.episod_se_incheie(cur,categorie)
        if n >= prag and ep.episod_incepe(cur,categorie):
            return fel, prag, sec
    return None


def esec(conn, cheie, email=None):
    if email:
        sp.login_esec(conn, email)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM public.cereri_ritm WHERE cheie='login_ip' AND la<=now()-make_interval(secs=>%s)", (FEREASTRA,))
        cur.execute("INSERT INTO public.cereri_ritm (cheie,ip) VALUES ('login_ip',%s)", (cheie,))
    return eveniment(conn, "logari")


def semnal(alerta):
    if alerta:
        from core import canal_intern
        fel, prag, sec = alerta
        nume = {"logari": "autentificări eșuate", "inscrieri": "cereri de înregistrare"}[fel]
        canal_intern.anunta("Volum neobișnuit de " + nume,
                           "Cel puțin %d în %d minute. Verifică activitatea de acces." % (prag, sec // 60))


def inscriere():
    with db.get_conn() as conn:
        alerta = eveniment(conn, "inscrieri")
    semnal(alerta)
