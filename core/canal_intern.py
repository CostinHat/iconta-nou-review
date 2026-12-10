"""AC411. Un buget zilnic global pentru alerte. Tranzacționalele nu îl consultă."""
from pathlib import Path
from datetime import datetime, timezone
import logging
from core import db
from core.common import cfg

log = logging.getLogger(__name__)
PLAFON = 20
ZI = "(clock_timestamp() AT TIME ZONE 'Europe/Bucharest')::date"
PREFIX = "s8:alerta:"
BANDA = "s8:banda:"
TIPURI = ("backup", "autentificări eșuate", "autentificare", "înscrieri", "înregistrare", "logări", "livrarea emailurilor a fost restabilită", "livrare",
          "cotă", "sănătate", "acces", "disc", "lot", "notificări")


def _tip(subiect):
    # Nu expunem nici subiecte libere, nici corpuri, adrese, IP-uri sau linkuri.
    return next((tip for tip in TIPURI if tip in subiect.casefold()), "alertă internă")


def _scrie(cur, nume):
    cur.execute("INSERT INTO public.alerte_cooldown(categorie,ultima_trimitere) VALUES (%s,clock_timestamp()) "
                "ON CONFLICT (categorie) DO UPDATE SET ultima_trimitere=excluded.ultima_trimitere "
                "RETURNING ultima_trimitere", (nume,))
    return cur.fetchone()[0]


def rezerva(tip):
    """20 de locuri fixe, independente de proces. Tranzacția se încheie înainte de rețea."""
    from core import livrare_email as m
    db.init_pool()
    with db.get_conn() as co, co.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(17508,411)")
        cur.execute("SELECT categorie FROM public.alerte_cooldown WHERE categorie LIKE %s "
                    "AND (ultima_trimitere AT TIME ZONE 'Europe/Bucharest')::date="+ZI, (PREFIX+"%",))
        ocupate = {r[0] for r in cur.fetchall()}
        loc = next((PREFIX+str(i) for i in range(PLAFON) if PREFIX+str(i) not in ocupate), None)
        if loc is None:
            _scrie(cur, BANDA+tip)
            return None
        # Când furnizorul a raportat puține credite, ele rămân pentru tranzacții.
        cur.execute("SELECT categorie FROM public.alerte_cooldown WHERE categorie LIKE %s",
                    ("episod:mail-s8:Cel mult %d credite rămase — " % m.PRAG_CREDITE+"%",))
        mici = {r[0].rsplit(" — ",1)[-1] for r in cur.fetchall()}
        return loc, _scrie(cur, loc), mici


def elibereaza(loc, moment):
    # Numai un refuz cert permite refolosirea locului, niciodată un timeout.
    with db.get_conn() as co, co.cursor() as cur:
        cur.execute("DELETE FROM public.alerte_cooldown WHERE categorie=%s AND ultima_trimitere=%s",
                    (loc,moment))


def depasiri():
    with db.get_conn() as co, co.cursor() as cur:
        cur.execute("SELECT categorie,ultima_trimitere FROM public.alerte_cooldown WHERE categorie LIKE %s "
                    "AND (ultima_trimitere AT TIME ZONE 'Europe/Bucharest')::date="+ZI+
                    " ORDER BY ultima_trimitere DESC", (BANDA+"%",))
        return [{"tip":k[len(BANDA):], "ora":t.isoformat()} for k,t in cur.fetchall()
                if k[len(BANDA):] in (*TIPURI, "alertă internă")]


def trimite(catre, subiect, continut, text=False):
    from core import livrare_email as m, observare as obs
    cutie = cfg("ICONTA_EMAIL_CUTIE")
    if not catre or (not cutie and obs.adresa_rezervata(catre)):
        return False
    tip = _tip(subiect)
    try:
        rezervare = rezerva(tip)
        if not rezervare:
            log.warning("Plafon zilnic de 20 de emailuri atins. Alertă numai în jurnal și Admin (%s).", tip)
            return False
        loc,moment,mici = rezervare
        if cutie:
            return obs._in_cutia_de_test(cutie,catre,subiect,continut,{})
        corp = {"sender":{"email":cfg("ICONTA_SENDER_EMAIL",obs._EMAIL_IMPLICIT), "name":"iConta.eu Alerte"},
                "to":[{"email":catre}],"subject":subiect,"textContent" if text else "htmlContent":continut}
        for nume in (m.PRINCIPAL, m.REZERVA):
            if any(k==nume or k.startswith(nume+"-") for k in mici):
                continue
            stare,_ = m.emite(nume,corp,intern=True)
            if stare=="acceptat":
                return True
            if stare=="incert":
                log.error("Alertă cu rezultat incert (%s). Fără duplicare.", tip)
                return False
            if stare!="refuz_furnizor":
                break
        elibereaza(loc,moment)
        log.error("Alertă fără livrare (%s). Refuz sau credite rezervate tranzacțiilor.",tip)
    except Exception as exc:
        log.error("Alertă oprită (%s, %s).",tip,type(exc).__name__)
    return False


def anunta(subiect, mesaj):
    return trimite(cfg("ICONTA_ALERTA_EMAIL"),"[iConta.eu] "+subiect,mesaj,True)


def preia_backup():
    # Scriptul postgres nu primește chei de email. Un singur lucrător preia fiecare incident.
    with db.get_conn() as co, co.cursor() as cur:
        director = Path(cfg("ICONTA_BACKUP_MARCAJE", "/var/lib/iconta/alerte-backup"))
        for tip in ("local", "offsite"):
            try:
                stamp = (director / tip).stat().st_mtime_ns
            except FileNotFoundError:
                continue
            except OSError:
                log.exception("Marcajul de backup %s nu poate fi citit.", tip)
                continue
            moment = datetime.fromtimestamp(stamp // 1_000_000_000, timezone.utc).replace(microsecond=stamp // 1000 % 1_000_000)
            # Marcajul îl scrie postgres. Ultima preluare se păstrează în aceeași tranzacție ca predarea.
            cur.execute("INSERT INTO public.alerte_cooldown AS a(categorie,ultima_trimitere) VALUES (%s,%s) "
                        "ON CONFLICT(categorie) DO UPDATE SET ultima_trimitere=excluded.ultima_trimitere "
                        "WHERE a.ultima_trimitere<excluded.ultima_trimitere RETURNING categorie",
                        ("s8:backup-disc:" + tip, moment))
            if cur.fetchone():
                _scrie(cur, "s8:backup:" + tip)
        cur.execute("DELETE FROM public.alerte_cooldown WHERE categorie IN "
                    "('s8:backup:local','s8:backup:offsite') RETURNING categorie")
        nume = [r[0].split(":")[-1] for r in cur.fetchall()]
    for tip in nume:
        log.error("Backup %s eșuat. Verifică jurnalul serviciului iconta-backup.",tip)
        anunta("Backup "+tip+" eșuat", "Verifică jurnalul serviciului iconta-backup.")
