# -*- coding: utf-8 -*-
"""core/cron.py — ambalaj pentru joburile de fundal (cron).

PROBLEMA (dovedita 27.07.2026): crontab-ul NU are MAILTO si serverul n-are MTA local.
Un job care crapa scrie un traceback in fisierul lui de log si atat - nimeni nu afla.
Joburile ruleaza NESUPRAVEGHEAT: facturi recurente emise, notificari de scadenta,
alerte fiscale, alerta de acces anormal (securitate), audit de retentie (GDPR).
Un job mort arata exact ca unul care n-a avut nimic de facut.

Doctrina exista deja scrisa in iconta-backup.sh: "Off-site care esueaza TACIT e mai rau
decat lipsa lui -> se logheaza + alerteaza." Joburile cron nu o respectau.

CE FACE: ruleaza functia, si daca arunca:
  1. tipareste traceback-ul complet in log (pentru diagnostic);
  2. ALERTEAZA prin canalul unic observare.alerteaza (Brevo, cu throttling pe cheie);
  3. iese cu cod 1, ca esecul sa fie vizibil si pentru cron/systemd.
Pe succes tipareste marca de timp + durata: logul spune ca jobul A RULAT, nu doar ca
n-a avut de lucru (tacerea nu se mai confunda cu moartea).

NU acopera: jobul care nu porneste DELOC (cron oprit, reboot, linie stricata in crontab).
Pentru asta e nevoie de heartbeat/deadman - subiect separat, in DE_FACUT.

ALERTA NU TREBUIE SA MASCHEZE ESECUL: daca trimiterea alertei crapa la randul ei, se
tipareste si se iese TOT cu cod 1. Un canal de alertare care inghite eroarea pe care
trebuia s-o semnaleze ar fi aceeasi clasa de bug ca `except: pass`.
"""
import datetime
import os
import sys
import time
import traceback

_RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # rădăcina depozitului, din fișierul însuși (C35)

MODUL = "cron"


def tranzitoriu(exc):
    """[deficiența 296, 16.10.2026] Un eșec de REȚEA spre un serviciu extern (timeout, conexiune căzută) trece singur la rularea
    următoare și nu cere nicio acțiune — deci nu trimite alertă. Dacă se repetă, jobul nu mai reușește, iar `verifica_batai`
    (heartbeat, `RITMURI`) alertează după intervalul lui de ore: atunci cere acțiune."""
    try:
        import requests
    except ImportError:   # pragma: no cover — requests e în venv
        return False
    return isinstance(exc, (requests.exceptions.Timeout, requests.exceptions.ConnectionError))


def ruleaza(nume, fn):
    """Ruleaza fn() ca job de fundal. Esec -> log + alerta + exit(1). [296] Esec TRANZITORIU (retea spre un serviciu extern) -> log +
    exit(1), fara alerta: heartbeat-ul alerteaza daca jobul nu mai reuseste in intervalul lui."""
    t0 = time.time()
    inceput = datetime.datetime.now().isoformat(timespec="seconds")
    try:
        rez = fn()
    except BaseException as exc:
        tb = traceback.format_exc()
        durata = time.time() - t0
        print("%s JOB ESUAT: %s (dupa %.1fs)\n%s" % (inceput, nume, durata, tb), flush=True)
        if tranzitoriu(exc):
            print("%s fara alerta: esec de retea spre un serviciu extern (%s), trece la rularea urmatoare; daca persista, alerteaza "
                  "heartbeat-ul (dupa %s ore)" % (inceput, type(exc).__name__, RITMURI.get(nume, "?")), flush=True)
            sys.exit(1)
        try:
            from core import observare
            observare.alerteaza(
                "cron_esec_%s" % nume,
                "Job de fundal eșuat: %s" % nume,   # [317, lotul 12] alertele operatorului, cu diacritice
                "Jobul „%s” a eșuat la %s, după %.1f secunde.\n\n%s" % (nume, inceput, durata, tb))
        except BaseException:
            print("%s ALERTA NETRIMISA pentru %s:\n%s"
                  % (inceput, nume, traceback.format_exc()), flush=True)
        sys.exit(1)
    durata = time.time() - t0
    # Bataia e efect secundar: un job nou, inca neadaugat in RITMURI, NU trebuie sa cada
    # din cauza asta. Dar o spune, ca lipsa supravegherii sa nu fie tacuta.
    try:
        bate(nume, durata)
    except ValueError as e:
        print("[heartbeat] %s" % e, flush=True)
    print("%s job OK: %s (%.1fs)" % (inceput, nume, durata), flush=True)
    return rez


# ============================================================
#  HEARTBEAT — jobul care NU porneste deloc
# ============================================================
# Ritmul fiecarui job si pragul in ore peste care lipsa devine alerta.
# Pragul = ritm x2 + marja: o rulare ratata nu alarmeaza, doua consecutive da.
# sinteza_zilnica ruleaza doar luni-vineri -> vineri 19:00 pana luni 19:00 sunt 72h normale.
#
# DOUA SURSE, nu una (R74, 27.08.2026). Lista era "din crontab" si atat - iar cele trei joburi
# SPV ruleaza din TIMERE SYSTEMD, deci n-au fost niciodata in ea. Rezultatul: au rulat un
# interpretor inexistent (/opt/iconta/venv/, sters pe 27.07) si au esuat cu status 203 la
# fiecare declansare timp de ~31 de zile, in tacere. Deadman-ul nu se uita la ele fiindca
# lista lui era o COPIE a crontab-ului, nu o citire a sistemului.
# `core/test_joburi_supravegheate.py` citeste acum ambele surse si compara cu lista asta.
# ── CADENȚA LUCRĂTORILOR DE FUNDAL (nu ritmul lor: cât ia o tură și cât așteaptă după un eșec) ──
# [P2-remediere 08.09.2026] Stau aici, lângă `RITMURI`, fiindcă sunt aceeași clasă de valoare —
# acordajul unui job de fundal — și fiindcă `core/firma_rezumat.py` e, prin vocabularul lui, un
# modul fiscal pentru `scan_constante`: două numere operaționale acolo ar intra în clichetul
# constantelor nesursate, unde n-au ce căuta și unde ar ascunde datoria reală.

#: Câte PERECHI (firmă, aspect) ia lucrătorul `firma_rezumat` într-o tură. Se numără în perechi, nu
#: în firme: o firmă cu un singur aspect învechit nu costă cât una cu toate cinci. Mărginește TURA,
#: nu munca totală — ce nu încape rămâne invalidat și intră în tura următoare.
LOT_FIRMA_REZUMAT = 200

#: [723] La cât timp lucrătorul `firma_rezumat` din aplicație reia tura (secunde) — aceeași cadență ca cronul (la 5 minute).
INTERVAL_FIRMA_REZUMAT_APLICATIE_SEC = 300

#: Pasul de reîncercare, în minute, după al n-lea eșec de calcul al unui aspect. Ultima valoare se
#: repetă. Nu se abandonează niciodată complet: o eroare permanentă trebuie să rămână VIZIBILĂ, nu
#: să dispară din coadă.
BACKOFF_FIRMA_REZUMAT_MIN = (1, 5, 15, 60, 240)

RITMURI = {
    "alerta_acces":        2,     # la 15 minute
    # [P2, 08.09.2026] modelul de citire al portofoliului. La 5 minute: rezumatul e ce vede
    # contabilul pe ecran, iar o firma atinsa la 9:05 n-are de ce sa apara gri pana maine.
    "firma_rezumat":       1,     # la 5 minute
    "audit_retentie":      50,    # zilnic 04:00
    "facturi_recurente":   50,    # zilnic 07:00
    "woocommerce":         50,    # zilnic 07:30
    "notificari_scadenta": 50,    # zilnic 08:00
    "monitor_fiscal":      50,    # zilnic 09:00 + luni 08:00
    "sinteza_zilnica":     96,    # luni-vineri 19:00 (72h peste weekend + marja)
    "expirare_cote":       800,   # LUNAR, ziua 1 06:00 (~730h; 800 prinde o luna ratata)
    # --- procesul care serveste ecranele (R75 (b), 27.08.2026) ---
    # Al 12-lea job supravegheat NU e un job: e `iconta-nou.service`, procesul care le serveste pe
    # toate. Pana azi joburile de fundal aveau deadman si el nu avea nimic. `core/sonda_web` cere
    # pagina (viu SI RASPUNDE, cum a cerut Costin) si compara ora de pornire a unitatii cu cea de
    # la sonda precedenta - o repornire intre doua sonde se vede, chiar daca a durat trei secunde.
    # Ce NU se poate spune de aici: CAT a fost jos. Limita e scrisa in antetul sondei.
    "sonda_web":           2,     # la 15 minute (crontab)
    # --- timere systemd (nu crontab), adaugate 27.08.2026 pe R74 ---
    "spv_poll":            2,     # timer spv-poll, la 30 de minute (*:07,37)
    "spv_receive":         2,     # timer spv-receive, la 30 de minute (*:17,47)
    "spv_refresh":         50,    # timer spv-refresh, zilnic 03:30
    # [14.10.2026, comanda Costin pct.5] backup-ul local al bazei, verificat zilnic la 04:30 (core/backup_verificare.py)
    # [17.5-Z25, AC1034 pct.7] 26 de ore (o zi și trecerea la ora de iarnă): lipsa unei verificări reușite se vede a doua zi, nu după două nopți
    "backup_verificare":   26,
    # [15.10.2026, decizia Costin pct.4] proba de restaurare a backup-ului de noapte, zilnic 05:00 (core/proba_restaurare_noapte.py)
    "proba_restaurare_noapte": 50,
    # [17.5-Z25, AC1051] validatoarele DUK instalate față de cele publicate de ANAF, zilnic 06:20 (scripts/verifica_duk_publicat.py --zilnic)
    "verificare_duk":      50,
    # [17.5-Z25, AC1031] pregătirea facturilor de abonament, plățile și scadențele, zilnic 07:20 (core/facturare_job.py)
    "facturare_job":       50,
}

#: [17.5-Z6, AC927 C7] joburile declarate supravegheate, încă neprogramate: linia de crontab e pregătită în docs/dovezi/17_5_Z6/
#: crontab_asistent_ai.txt și se instalează după publicare; atunci intrarea trece în RITMURI (deadman-ul nu sună pentru un job care nu rulează).
DE_PROGRAMAT = {
    "asistent_ai_job":     1,     # la 5 minute
    "jurnal_actiuni_expirare": 50,   # [17.5-Z28, AC1049] zilnic; linia în docs/dovezi/17_5_Z28/crontab_jurnal_expirare.txt
}

# Ce NU se supravegheaza aici, si de ce - ca absenta sa fie declarata, nu tacuta:
#   `cron`            = heartbeat-ul insusi. Cine il supravegheaza pe el cere un deadman
#                       EXTERN; limita e scrisa in verifica_batai si nu se rezolva azi.
#   `iconta-backup`   = shell, nu modul Python: nu poate chema `bate()`. [14.10.2026, comanda Costin pct.5] NU mai e
#                       „alerteaza singur”: el alerta numai la esecul off-site, iar un pg_dump local cazut era tacut. Acum il
#                       supravegheaza `backup_verificare` (core/backup_verificare.py, zilnic 04:30): dump recent, ne-trunchiat,
#                       citibil — si lipsa rularii lui alarmeaza prin bataia de mai sus.
NESUPRAVEGHEATE = {"cron": "heartbeat-ul insusi - cere deadman EXTERN",
                   "iconta-backup": "shell, nu modul; produsul lui (dump-ul) e verificat zilnic de backup_verificare"}


# ============================================================
#  DE UNDE SE AFLA JOBURILE — din SISTEM, nu dintr-o copie scrisa de mana
# ============================================================
# R74, 27.08.2026. Gardul de pana acum compara `RITMURI` cu un set scris in test - deci se
# compara cu propria copie a raspunsului si n-avea cum sa vada un job pe care nu-l stia deja.
# Functiile de mai jos sunt PURE (primesc text, intorc structura), ca sa poata fi calibrate;
# `citeste_sistemul()` e singura care atinge discul.

#: [17.5-Z25, AC1051] joburile zilnice care stau în `scripts/`, nu în `core/`: {calea: numele cu care bat}
JOBURI_DIN_SCRIPTS = {"scripts/verifica_duk_publicat.py": "verificare_duk"}


def joburi_din_crontab(text):
    """Modulele `core.X` chemate din liniile necomentate ale unui crontab. -> set(nume)."""
    import re
    gasite = set()
    for linie in (text or "").splitlines():
        if linie.strip().startswith("#") or not linie.strip():
            continue
        gasite.update(re.findall(r"-m\s+core\.([A-Za-z_][A-Za-z_0-9]*)", linie))
        gasite.update(n for cale, n in JOBURI_DIN_SCRIPTS.items() if cale in linie)
    return gasite


def _camp_unitate(text, cheie):
    for linie in (text or "").splitlines():
        s = linie.strip()
        if s.startswith(cheie + "="):
            return s[len(cheie) + 1:].strip()
    return None


def unitati_systemd(perechi):
    """perechi = [(nume_timer, text_timer, nume_service, text_service)].

    -> [{timer, service, modul, interpretor, calendar}]. `modul` e None cand serviciul nu
    ruleaza un modul Python (shell) - acela nu poate bate si se declara in NESUPRAVEGHEATE.
    """
    import re
    out = []
    for timer, t_txt, service, s_txt in perechi:
        exec_start = _camp_unitate(s_txt, "ExecStart") or ""
        m = re.search(r"-m\s+core\.([A-Za-z_][A-Za-z_0-9]*)", exec_start)
        out.append({
            "timer": timer,
            "service": service,
            "modul": m.group(1) if m else None,
            "interpretor": exec_start.split()[0] if exec_start.split() else None,
            "calendar": _camp_unitate(t_txt, "OnCalendar"),
        })
    return out


def citeste_sistemul(dir_unitati="/etc/systemd/system"):
    """(joburi_din_crontab, unitati_systemd) citite de pe masina asta. Atinge discul."""
    import glob
    import io as _io
    import os
    import subprocess
    try:
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=20)
        ct = r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        ct = ""
    perechi = []
    for cale_t in sorted(glob.glob(os.path.join(dir_unitati, "*.timer"))):
        try:
            t_txt = _io.open(cale_t, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        nume_t = os.path.basename(cale_t)
        tinta = _camp_unitate(t_txt, "Unit") or (nume_t[:-6] + ".service")
        cale_s = os.path.join(dir_unitati, tinta)
        try:
            s_txt = _io.open(cale_s, encoding="utf-8", errors="ignore").read()
        except OSError:
            s_txt = ""
        perechi.append((nume_t, t_txt, tinta, s_txt))
    return joburi_din_crontab(ct), unitati_systemd(perechi)


DDL_DETALII = """
-- [R75 (b), 27.08.2026] Memoria sondei web: ce a observat la rularea precedenta (ora de pornire
-- a unitatii). Fara ea, sonda ar putea spune doar „raspunde acum", nu „a repornit intre timp".
ALTER TABLE public.cron_batai ADD COLUMN IF NOT EXISTS detalii jsonb;
"""


def asigura_detalii(conn):
    """Idempotent. Se cheama o data, din `python3 -m core.cron --migrare`."""
    with conn.cursor() as cur:
        cur.execute(DDL_DETALII)
    return True


def bate(nume, durata_sec=None):
    """Consemneaza o rulare REUSITA. Esecul consemnarii nu strica jobul, dar o SPUNE.

    Numele TREBUIE sa fie in RITMURI: altfel nimeni nu-l supravegheaza, iar randul doar
    se acumuleaza in tabel. (27.07.2026: o verificare manuala scrisese randul 'proba' in
    productie - exact felul de reziduu care nu trebuie lasat in urma.)
    """
    if nume not in RITMURI:
        raise ValueError(  # invariant-intern-ok: jobul cron e cod, nu acțiune a contabilului
            "job necunoscut în heartbeat: %r. Adaugă-l în cron.RITMURI cu pragul lui, "
            "altfel nimic nu-i supraveghează lipsa." % nume)
    try:
        from core import db
        db.init_pool()          # nemascat - vezi nota din verifica_batai
        with db.get_conn() as conn:
            with conn.cursor() as cur:
                # upsert-ok: heartbeat cron pe nume - incrementeaza rulari + timestamp, intentionat
                cur.execute(
                    "INSERT INTO public.cron_batai (nume, ultima_reusita, durata_sec, rulari) "
                    "VALUES (%s, now(), %s, 1) "
                    "ON CONFLICT (nume) DO UPDATE SET ultima_reusita = now(), "
                    "durata_sec = EXCLUDED.durata_sec, rulari = public.cron_batai.rulari + 1",
                    (nume, round(durata_sec, 2) if durata_sec is not None else None))  # round-ok: indicator (procent / durată / rație), nu sumă fiscală
            conn.commit()
    except Exception as e:
        print("[bataie neconsemnata: %s] %s: %s" % (nume, type(e).__name__, e), flush=True)


def verifica_batai(acum=None, ritmuri=None):
    """Joburile care au depasit pragul (sau n-au batut niciodata). [(nume, ore, motiv)].

    DE CE (27.07.2026): `ruleaza()` prinde jobul care CRAPA. NU prinde jobul care nu porneste
    DELOC - cron oprit, reboot fara restaurarea crontab-ului, linie stearsa din greseala,
    server jos la ora rularii. Un job disparut arata exact ca unul care n-a avut de lucru -
    dovedit chiar azi cu woocommerce (tacut 12 zile; a fost nevoie de investigatie ca sa se
    stabileasca daca e defect - nu era).

    LIMITA DECLARATA: verificatorul ruleaza pe ACELASI server. Server jos = nici el nu ruleaza,
    nimeni nu afla. Un deadman EXTERN (ping catre un serviciu tert care alerteaza la lipsa
    semnalului) ar acoperi si asta; nu se construieste azi.
    """
    import datetime
    from core import db
    ritmuri = ritmuri or RITMURI
    acum = acum or datetime.datetime.now(datetime.timezone.utc)
    # init_pool NU se mascheaza (27.07.2026): daca esueaza, get_conn de mai jos crapa
    # oricum, dar cu mesajul "pool neinitializat" - cauza reala (variabile de mediu
    # lipsa) ramane ascunsa. Dovedit rulind modulul fara .env dupa reboot.
    db.init_pool()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT nume, ultima_reusita FROM public.cron_batai")
            vazute = {r[0]: r[1] for r in cur.fetchall()}
        conn.rollback()
    intarziate = []
    for nume, prag_ore in sorted(ritmuri.items()):
        ultima = vazute.get(nume)
        if ultima is None:
            intarziate.append((nume, None, "nicio rulare reusita consemnata vreodata"))
            continue
        ore = (acum - ultima).total_seconds() / 3600.0
        if ore > prag_ore:
            intarziate.append((nume, round(ore, 1),  # round-ok: indicator (procent / durată / rație), nu sumă fiscală
                               "ultima reusita acum %.1f ore (prag %d)" % (ore, prag_ore)))
    return intarziate


def bootstrap():
    """Pune o bataie initiala pentru joburile care n-au niciuna, la instalarea heartbeat-ului.

    Fara asta, un job cu ritm lung (sinteza_zilnica ruleaza luni-vineri la 19:00) apare
    "intarziat" din prima secunda, desi doar nu i-a venit inca randul. Un fals-pozitiv la
    instalare invata omul sa ignore alerta - exact ce nu vrem. Dupa bootstrap, pragurile
    pornesc de ACUM: daca jobul chiar nu ruleaza in intervalul lui, se detecteaza.
    """
    noi = []
    for nume in RITMURI:
        if not verifica_batai(ritmuri={nume: RITMURI[nume]}):
            continue
        bate(nume, None)
        noi.append(nume)
    return noi


def _main_verificare():
    """Rulat de systemd timer (NU de cron: trebuie sa supravietuiasca unui crontab pierdut)."""
    import datetime
    intarziate = verifica_batai()
    marca = datetime.datetime.now().isoformat(timespec="seconds")
    if not intarziate:
        print("%s heartbeat: toate joburile la zi" % marca, flush=True)
        return 0
    corp = "\n".join("  - %s: %s" % (n, m) for n, _o, m in intarziate)
    print("%s heartbeat: %d joburi intarziate\n%s" % (marca, len(intarziate), corp), flush=True)
    try:
        from core import observare
        observare.alerteaza("cron_heartbeat",
                            "Joburi de fundal care nu au mai rulat",
                            "Următoarele joburi n-au mai raportat o rulare reușită:\n\n%s\n\n"
                            "Verifică: crontab -l, systemctl status cron, "
                            "și jurnalele din %s/*.log" % (corp, _RAD))
    except Exception as e:
        print("%s ALERTA NETRIMISA: %s" % (marca, e), flush=True)
    return len(intarziate)


if __name__ == "__main__":
    if "--migrare" in sys.argv:          # [R75 (b)] coloana `detalii` pe cron_batai
        from core import db as _db
        _db.init_pool()
        with _db.get_conn() as _c:
            asigura_detalii(_c)
        print("cron_batai.detalii: gata")
        sys.exit(0)
    # Exit 0 chiar cand exista joburi intarziate: verificarea SI-A FACUT treaba, iar semnalul
    # e ALERTA, nu codul de iesire. Cu exit 1, systemd marcheaza serviciul "failed" la fiecare
    # rulare cu constatari - si atunci un esec REAL al heartbeat-ului (DB jos, cod stricat) ar
    # arata identic cu functionarea normala. Acelasi principiu ca peste tot azi: un semnal care
    # se aprinde mereu nu mai e semnal.
    try:
        _main_verificare()
    except BaseException:
        import traceback
        print("HEARTBEAT ESUAT:\n%s" % traceback.format_exc(), flush=True)
        sys.exit(1)          # AICI exit 1 e corect: verificarea insasi n-a putut rula
    sys.exit(0)
