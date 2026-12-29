# -*- coding: utf-8 -*-
"""core/migrari_registru.py — gardul „codul nu repornește înaintea migrării lui” (comanda Costin 09.10.2026, pct.2, verbatim în
DECIZII: „Clasa «cod publicat înaintea migrării»: gard în post-commit. Dacă un commit conține o migrare nerulată pe producție,
aplicația nu repornește. Nu procedură scrisă.”).

DE CE: pe 09.10.2026 post-commit-ul a repornit producția pe d0abd48f, al cărui `casa_api` citea `casa_operatiuni.storno_de`, iar
migrarea care adaugă coloana (`core.migrare_retest2`) era încă nerulată pe producție — ecranul Casă a căzut pe toate firmele până la
rularea ei manuală.

DRUMURILE prin care codul nou poate cere o schemă/date pe care producția nu le are încă (căutate: `ls core/migrare_*.py` — 84 de
migrări în 39fde2bc, cu blocul `__main__`; `grep -lE "ALTER TABLE|CREATE TABLE" core/*.py` în afara testelor și a migrărilor — 13
module cu DDL LA RULARE, toate `IF NOT EXISTS` (cron, firma_rezumat, instante, salariati_import_api, solduri_parteneri_api,
supervizor_cache, raport_z, solduri_api, sonda_scrieri, stare_partajata, stat_plata_emis; d394/d301 numai în comentarii), deci se
creează singure la primul apel și nu pot rămâne în urmă; `tenant_template.sql`, care ajunge numai la firmele NOI):
  (a) un modul `core/migrare_*.py` (nou sau schimbat, în acest commit SAU într-unul anterior) nerulat pe producție -> REGISTRUL:
      `public.migrari_rulate` (fișier, amprenta sha256 a conținutului, când, commitul). Fiecare migrare din HEAD trebuie să aibă un rând
      cu amprenta conținutului ei din HEAD. Se scrie numai prin rulatorul de aici (`ruleaza`) sau printr-o marcare explicită cu motiv
      (`marcheaza`: o schimbare care nu cere rulare, ex. un text de mesaj);
  (b) o tabelă / coloană adăugată în `tenant_template.sql` fără migrare (sau cu migrarea rulată numai pe baza de test) -> AUDITUL DE
      SCHEMĂ pe producție, cu șablonul din HEAD (`audit_schema.auditeaza`, sub ROLLBACK): orice lipsă template -> firmă oprește restartul.
Verificarea e FAIL-CLOSED: dacă nu se poate ști (baza de neatins, acreditare spre altă bază), aplicația NU repornește.

LIMITĂ DECLARATĂ: registrul pornește pe 09.10.2026 cu o BAZĂ — migrările din `39fde2bc` sunt trecute ca rulate fără dovadă (producția
a mers pe ele; registrul nu poate dovedi trecutul). Baza o scrie `baza` o singură dată (nu suprascrie nimic).

CLI (rulat de om, cu `--productie` pentru baza de producție din `~/.iconta/db.env`):
  python -m core.migrari_registru ruleaza [--productie] core/migrare_x.py   -> rulează migrarea, apoi îi scrie rândul
  python -m core.migrari_registru marcheaza [--productie] core/migrare_x.py "motiv"
  python -m core.migrari_registru verifica <sha>                           -> 0 = poate reporni; 1 = nerulate / drift; 2 = nu se știe
  python -m core.migrari_registru baza --productie <sha>                    -> baza registrului (o dată)
[17.5-P0] Migrarea DECLARATĂ a unui lot (docs/dovezi/<lot>/migrare_asteptata.json, operația deschisă de scripts/publica_lot.sh):
  python -m core.migrari_registru verifica <sha> --publicare             -> publica_prod.sh, prima publicare: 75 = așteaptă migrarea declarată
  python -m core.migrari_registru verifica <sha> --confirmare <operație> -> 0 numai cu rândul exact (fișier, amprentă, rulata, E) și schema la zi
  python -m core.migrari_registru backup-inainte --productie <fișier>     -> după acordul semnat: starea serviciului de backup înaintea comenzii lui Costin
  python -m core.migrari_registru ruleaza --productie <fișier>            -> acord + backup + DDL + registru; NU repornește: restartul îl face numai
                                                                            `sh scripts/publica_lot.sh --confirma-migrare <lot> <E>`
Fără opțiune, `verifica` păstrează codurile 0/1/2. Garda oricărei scrieri `--productie` vine înaintea mediului bazei (`_env_productie`).
[16.1-C3, pct.7] ORICE comandă cu `--productie` (ruleaza, marcheaza, baza) REFUZĂ fără verdictul `PASS <sha>` al lui scripts/publica_lot.py pentru commitul curent al lui `main`
(<git-common-dir>/publica_verdicte.log). `verifica` (citire, sub ROLLBACK) nu e păzită. Restartul amânat de o migrare îl face scripts/publica_prod.sh (cere și el PASS), nu rulatorul.
După o rulare reușită pe producție, dacă hook-ul a oprit restartul (`.git/RESTART_OPRIT_MIGRARE`) și HEAD nu mai are nimic de rulat,
rulatorul repornește aplicația — exact pasul pe care hook-ul l-a amânat.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SENTINELA = os.path.join(RAD, ".git", "RESTART_OPRIT_MIGRARE")
PASS_LOG = None   # None = <git-common-dir>/publica_verdicte.log; numai calibrarea îl mută (pe o bază de probă)
_RE_FISIER = re.compile(r"^core/migrare_[a-z0-9_]+\.py$")

DDL = ("CREATE TABLE IF NOT EXISTS public.migrari_rulate (fisier text NOT NULL, amprenta text NOT NULL, "
       "rulat_la timestamptz NOT NULL DEFAULT now(), commit text, fel text NOT NULL CHECK (fel IN ('rulata', 'marcata', 'baza')), "
       "motiv text, PRIMARY KEY (fisier, amprenta))")


def e_migrare(cale, text):
    """PURĂ. Un fișier e migrare dacă e `core/migrare_<nume>.py` și se rulează ca program (are blocul `__main__`)."""
    return bool(_RE_FISIER.match(cale)) and re.search(r"""^if\s+__name__\s*==\s*["']__main__["']\s*:""", text, re.M) is not None


def amprenta(text):
    """PURĂ. sha256 al conținutului (text)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _git(*args):
    return subprocess.run(("git",) + args, cwd=RAD, capture_output=True, text=True, check=True).stdout


def migrari_la_commit(sha):
    """{fișier: amprentă} — toate migrările din arborele commitului `sha`."""
    out = {}
    for cale in _git("ls-tree", "-r", "--name-only", sha, "core/").splitlines():
        if _RE_FISIER.match(cale):
            text = _git("show", "%s:%s" % (sha, cale))
            if e_migrare(cale, text):
                out[cale] = amprenta(text)
    return out


def _tabel(cur):
    cur.execute(DDL)


def inregistreaza(cur, fisier, amp, fel, commit=None, motiv=None):
    _tabel(cur)
    cur.execute("INSERT INTO public.migrari_rulate (fisier, amprenta, fel, commit, motiv) VALUES (%s,%s,%s,%s,%s) "
                "ON CONFLICT (fisier, amprenta) DO NOTHING", (fisier, amp, fel, commit, motiv))


#: [18.10.2026, poarta 1 a lotului 7] ORDINEA migrărilor: migrarea-cheie folosește o tabelă, o coloană sau o funcție pe care o CREEAZĂ
#: migrarea din valoare, deci se rulează după ea. Poarta a picat la cifrele F1–F5: copia rula nerulatele în ordine alfabetică, iar `migrare_ciorne_proprii`
#: (`eticheta_nota` citește `registru_jurnal_numere`) a mers înaintea lui `migrare_nr_curent_note`, care creează tabela — ordinea era
#: scrisă numai în docstringul migrării. Aici, nu în fișierele migrărilor: o linie nouă acolo le-ar schimba amprenta și le-ar cere din
#: nou pe producție. Perechile se derivă din cod (SQL-ul executat al unei migrări numește ce creează alta) și sunt păzite de
#: `core/test_migrari_registru.py::test_ordinea_numeste_tot_ce_creeaza_alta_migrare`; `nerulate` le pune în ordine, iar
#: `ruleaza` refuză o migrare cât timp una din cele de dinaintea ei e nerulată pe aceeași bază.
DUPA = {
    # [17.5-Z28] codul de plată stă pe `abonament_cabinet` (17.5-Z25), expirarea jurnalului pe `jurnal_actiuni` (17.5-L2)
    "core/migrare_17_5_z28.py": ("core/migrare_facturare_cabinete.py", "core/migrare_17_5_l2.py"),
    # [17.5-Z6, AC927] asistentul AI: coloanele noi stau pe `consum_ai` (17.5-Z5) și pe `users`, iar regula contului AI citește coloanele
    # create de canalul notificărilor (telefon, canal, acord WhatsApp) și resetarea parolei (`sesiuni_valide_de`)
    "core/migrare_asistent_ai.py": ("core/migrare_17_5_z5.py", "core/migrare_canal_notificari.py", "core/migrare_reset_parola.py"),
    # [17.5-K56] istoricul stornărilor citește `factura_linii.categorie_tva` și returul de stoc `miscari_stoc.factura_id`, create acolo
    "core/migrare_17_5_k56.py": ("core/migrare_categorie_tva_linie.py", "core/migrare_punte_stoc.py"),
    # [17.5-K1] migrarea lotului adaugă coloane pe tabelele create de acestea (asociati_istoric, perioade_inchideri) și citește
    # coloanele lor (extras_linii.cont_extras, inregistrari pentru legăturile notelor)
    "core/migrare_17_5_z19.py": ("core/migrare_17_5_k56.py", "core/migrare_ajustari_fiscale.py"),
    "core/migrare_17_5_k1.py": ("core/migrare_asociati_istoric.py", "core/migrare_extras_miscare.py", "core/migrare_inchideri.py",
                                "core/migrare_validare_note.py"),
    # [lotul 12] migrările noi, după cele ale tabelelor pe care le citesc
    "core/migrare_lot13_salarii.py": ("core/migrare_decizii_0710.py",),
    "core/migrare_anunturi_trimiteri.py": ("core/migrare_invitatii_cabinet.py",),   # [lotul 13, 646] coloanele trimiterilor pe tabela anunțurilor creată acolo
    "core/migrare_d301_cod_tva_fara_prefix.py": ("core/migrare_d301_partener.py",),   # [lotul 13, 539] rescrie codul de TVA al partenerului D301, coloana creată acolo
    "core/migrare_triaj_sesizari.py": ("core/migrare_fisiere_private.py",),   # [lotul 13, 572–573] coloanele triajului pe sesizări, tabela atinsă acolo
    "core/migrare_vanzari_stoc.py": ("core/migrare_decizii_0710.py",),   # [lotul 13, 548] vânzările din stoc citesc tabela creată acolo   # [lotul 13, 679] adaugă `elemente_salariale.spor_procent`; tabela o creează decizii_0710
    "core/migrare_mesaje_spv_tehnice.py": ("core/migrare_efactura_trimiteri.py", "core/migrare_etransport_trimiteri.py", "core/migrare_spv_citiri.py"),
    "core/migrare_um_linii_xml.py": ("core/migrare_punte_stoc.py",),
    "core/migrare_um_borderou.py": ("core/migrare_punte_stoc.py",),   # [lotul 12, C115] citește `miscari_stoc.factura_id`
    "core/migrare_nir_tva_transport.py": ("core/migrare_stoc_lot4.py",),
    "core/migrare_extras_dubluri_trezorerie.py": ("core/migrare_extras_miscare.py",),
    # [lotul 12, 252] facturile deschise preluate: legăturile lor citesc `compensari` (refacerea indexului numerotării e a ei)
    "core/migrare_documente_preluate.py": ("core/migrare_compensari_afiliat.py", "core/migrare_d300_b1.py"),
    # [lotul 12, firme2] 475 (articolele dublate) și C133 (motivul scutirii), după tabelele / coloanele pe care le citesc
    "core/migrare_articole_dublate.py": ("core/migrare_cont_linie_primita.py", "core/migrare_nir_cost.py", "core/migrare_punte_stoc.py",
                                         "core/migrare_stoc_lot4.py"),
    "core/migrare_motiv_scutire.py": ("core/migrare_salariati_de_verificat.py",),
    "core/migrare_2b_coloana.py": ("core/migrare_salariu_istoric.py",),
    "core/migrare_avans_nir_ajustare_nota.py": ("core/migrare_ajustari_fiscale.py",),
    "core/migrare_borderou_tip_vechi.py": ("core/migrare_punte_stoc.py", "core/migrare_reguli_fond.py", "core/migrare_tert_platitor_tva.py"),
    "core/migrare_canal_notificari.py": ("core/migrare_inregistrare_libera.py",),
    # [lotul 13, 566] bifa „solicitare_client” pusă la loc citește `users.notificari_tipuri` / `notificari_salvate_la`
    "core/migrare_notificari_solicitare_client.py": ("core/migrare_canal_notificari.py",),
    "core/migrare_ciorne_proprii.py": ("core/migrare_nr_curent_note.py", "core/migrare_validare_note.py"),
    "core/migrare_cui_fara_ro.py": ("core/migrare_efactura_primite.py", "core/migrare_intocmitor_bilant.py", "core/migrare_partener_linie.py",
                                    "core/migrare_tert_platitor_tva.py"),
    "core/migrare_curs_precizie.py": ("core/migrare_reevaluari_valuta.py",),
    "core/migrare_decizii_0710.py": ("core/migrare_punte_stoc.py", "core/migrare_validare_note.py"),
    "core/migrare_decizii_0810.py": ("core/migrare_decizii_0710.py", "core/migrare_declaratii_depuse_randuri.py", "core/migrare_validare_note.py"),
    "core/migrare_fapte_date_firma.py": ("core/migrare_art317.py", "core/migrare_d394_i2.py", "core/migrare_firma_profil_jurnal.py"),
    "core/migrare_grup_coada.py": ("core/migrare_validare_note.py",),
    "core/migrare_inregistrari_email.py": ("core/migrare_inregistrare_libera.py",),
    "core/migrare_intrare_date_garduri.py": ("core/migrare_efactura_primite.py", "core/migrare_stoc_lot4.py"),
    "core/migrare_nota_corectie.py": ("core/migrare_decizii_0710.py", "core/migrare_validare_note.py"),
    "core/migrare_reevaluare_partener.py": ("core/migrare_reevaluari_valuta.py",),
    "core/migrare_reguli_fond.py": ("core/migrare_ciorne_proprii.py", "core/migrare_decizii_0710.py"),
    "core/migrare_reguli_fond_2.py": ("core/migrare_declaratii_depuse_randuri.py", "core/migrare_declaratii_depuse_versiune.py"),
    "core/migrare_retest2.py": ("core/migrare_validare_note.py",),
    "core/migrare_retest_0810.py": ("core/migrare_metoda_stoc.py",),
    "core/migrare_tva_incasare_perioade_optiune.py": ("core/migrare_tva_incasare_perioade.py",),   # [lotul 13, 541] ALTER pe tabela ei
    "core/migrare_schema_seq.py": ("core/migrare_firme_scoase.py",),
    "core/migrare_serie_nr_descrieri.py": ("core/migrare_compensari_afiliat.py", "core/migrare_punte_stoc.py", "core/migrare_reguli_fond.py"),
}


def in_ordine(perechi):
    """PURĂ. [(fișier, amprentă)] în ordinea rulării: alfabetic, dar fiecare după migrările din `DUPA` ei aflate în listă."""
    toate = dict(sorted(perechi))
    out, puse = [], set()

    def pune(f):
        if f in puse:
            return
        puse.add(f)
        for d in DUPA.get(f, ()):
            if d in toate:
                pune(d)
        out.append((f, toate[f]))
    for f in toate:
        pune(f)
    return out


def nerulate(cur, migrari):
    """[(fișier, amprentă)] din `migrari` fără rând în registru (tabela absentă = toate), în ordinea rulării (`in_ordine`)."""
    cur.execute("SELECT to_regclass('public.migrari_rulate') IS NOT NULL")
    if not cur.fetchone()[0]:
        return in_ordine(migrari.items())
    cur.execute("SELECT fisier, amprenta FROM public.migrari_rulate")
    are = {(f, a) for f, a in cur.fetchall()}
    return in_ordine((f, a) for f, a in migrari.items() if (f, a) not in are)


def inainte_nerulate(cur, cale):
    """[fișier] — migrările din `DUPA[cale]` al căror conținut de pe disc n-are rând în registrul bazei: `ruleaza` nu pornește peste ele."""
    dep = {}
    for d in DUPA.get(cale, ()):
        if os.path.exists(os.path.join(RAD, d)):
            dep[d] = amprenta(open(os.path.join(RAD, d), encoding="utf-8").read())
    return [f for f, _a in nerulate(cur, dep)]


def drift_schema(conn, template_sql):
    """{schemă: drift dur} — lipsurile template -> firmă (sub ROLLBACK; apelantul anulează)."""
    from core import audit_schema as au
    with conn.cursor() as cur:
        schemas = au._schemele_tenant(cur)
    rapoarte, _ref = au.auditeaza(conn, schemas, template_sql)
    return {s: d for s, d in rapoarte.items() if au.are_drift_hard(d)}


def _conexiune_productie():
    """(conn, None) sau (None, motivul pentru care nu se poate ști)."""
    import psycopg2
    from core import mediu_test as _m
    url = _m.dsn_productie()
    if not url:
        return None, "%s n-are DATABASE_URL" % _m.CALE_DB_ENV
    if _m.desface_dsn(url)["dbname"] != _m.PRODUCTIE_DBNAME:
        return None, "acreditarea din %s duce la altă bază decât %s" % (_m.CALE_DB_ENV, _m.PRODUCTIE_DBNAME)
    try:
        return psycopg2.connect(url), None
    except Exception as e:  # noqa: BLE001 — fail-closed: motivul se tipărește, restartul nu se face
        return None, "baza de producție nu răspunde: %s" % str(e).split("\n")[0]


def criteriu_coloana(cur, schemas, tabel, coloana):
    """[17.5-P0, B.3] [] dacă în fiecare schemă reală coloana declarată e `text`, nullable, fără implicit (auditorul generic ignoră DEFAULT);
    altfel motivele, pe schemă."""
    if not schemas:
        return ["nicio schemă de firmă"]
    motive = []
    for s in schemas:
        cur.execute("SELECT data_type, is_nullable, column_default FROM information_schema.columns "
                    "WHERE table_schema = %s AND table_name = %s AND column_name = %s", (s, tabel, coloana))
        r = cur.fetchone()
        if r is None:
            motive.append("%s: %s.%s lipsește" % (s, tabel, coloana))
        elif tuple(r) != ("text", "YES", None):
            motive.append("%s: %s.%s este %s" % (s, tabel, coloana, tuple(r)))
    return motive


def _plan_revocari(plan):
    return (plan.fisier, plan.tabel, plan.coloana) == (
        "core/migrare_sesiuni_revocate.py", "sesiuni_revocate", "amprenta")


def _plan_acces(plan):
    return (plan.fisier, plan.tabel, plan.coloana) == (
        "core/migrare_securitate_s8.py", "factor_cabinet", "user_id")



def _plan_z3(plan):
    return plan is not None and (plan.lot, plan.fisier, plan.digest, plan.tabel, plan.coloana) == (
        "17.5-Z16", "core/migrare_17_5_z3.py", "b4f82063e9507abdb91a71507184a466a4e800cf8bd750cf294d537fde333fa7", "audit_fise", "tenant_id")


def _plan_z5(plan):
    return plan is not None and (plan.lot, plan.fisier, plan.digest, plan.tabel, plan.coloana) == (
        "17.5-Z5", "core/migrare_17_5_z5.py", "6896ee70c8df76ffaea41c1a6eed360895aaf89f33a2c8d4a3353a0565ff952f", "consum_ai", "tenant_id")


def _structura_z5(cur, schema):
    """Tabelele și funcțiile lotului, plus triggerele de fișă puse pe tabele existente; restul lui `facturi` și `solduri_parteneri` nu intră:
    la firmele mai vechi ordinea coloanelor lor diferă de șablon."""
    from core import migrare_17_5_z5 as z5
    rezultat = _structura_k56(cur, schema, z5.TABELE, z5.FUNCTII)
    cur.execute("SELECT c.relname,t.tgname,t.tgenabled,replace(replace(pg_get_triggerdef(t.oid),%s,'<firma>.'),%s,'<firma>.') "
                "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid AND NOT t.tgisinternal WHERE c.relnamespace=%s::regnamespace "
                "AND t.tgname IN ('z5_fisa_din_factura','z5_fisa_din_sold') ORDER BY 1,2", ('"' + schema + '".', schema + ".", schema))
    rezultat["triggere_fisa"] = cur.fetchall()
    return rezultat


def _schema_z5(cur, scheme, template, instalata):
    from core import migrare_17_5_z5 as z5
    from core.tenant_provisioning import parametrizeaza_template
    from uuid import uuid4
    cur.execute("SELECT to_regclass('public.consum_ai')")
    if bool(cur.fetchone()[0]) != instalata:
        return ["Jurnalul de consum nu corespunde etapei Z5."]
    if not instalata:
        for firma in scheme:
            cur.execute("SELECT 1 FROM pg_class WHERE relnamespace=%s::regnamespace AND relname=ANY(%s) UNION ALL "
                        "SELECT 1 FROM pg_proc WHERE pronamespace=%s::regnamespace AND proname=ANY(%s)",
                        (firma,list(z5.TABELE),firma,list(z5.FUNCTII)))
            if cur.fetchone():
                return ["Structură Z5 parțială în " + firma]
        return []
    try:
        z5.verifica_public(cur)
    except ValueError as e:
        return [str(e)]
    ref = "z5_reper_" + uuid4().hex
    cur.execute("SAVEPOINT z5_reper")
    try:
        cur.execute("SET LOCAL search_path TO pg_catalog,public")
        cur.execute(parametrizeaza_template(template, ref))
        reper = _structura_z5(cur, ref)
        return ["Structură Z5 diferită în " + firma for firma in scheme if _structura_z5(cur, firma) != reper]
    finally:
        cur.execute("ROLLBACK TO SAVEPOINT z5_reper")
        cur.execute("RELEASE SAVEPOINT z5_reper")


def _schema_z3(cur):
    from core import migrare_17_5_z3 as migrare
    if not migrare.prezente(cur):
        return ["absent Z3"]
    try:
        migrare.verifica(cur)
    except RuntimeError as err:
        return [str(err)]
    return []


def _schema_acces(cur):
    ts = "timestamp with time zone"
    modele = {
        "factor_cabinet": [
            ("user_id", "bigint", "NO", None), ("secret_sigilat", "text", "YES", None),
            ("generatie", "text", "NO", None), ("ultim_pas", "bigint", "NO", None), ("rezerve", "ARRAY", "NO", None)],
        "livrari_tranzactionale": [
            ("id", "bigint", "NO", "nextval('livrari_tranzactionale_id_seq'::regclass)"),
            ("furnizor", "text", "NO", None), ("referinta", "text", "YES", None), ("cerere", "text", "YES", None),
            ("stare", "text", "NO", None), ("continut", "bytea", "YES", None),
            ("creat_la", ts, "NO", "now()"), ("control_la", ts, "NO", "now()")]}
    erori = []
    for nume, coloane in modele.items():
        cur.execute("SELECT to_regclass(%s)", ("public." + nume,))
        if cur.fetchone()[0] is None:
            erori.append("public." + nume + " lipsește")
            continue
        cur.execute("SELECT column_name,data_type,is_nullable,replace(column_default,'public.','') "
                    "FROM information_schema.columns WHERE table_schema='public' AND table_name=%s "
                    "AND (column_name<>'rezerve' OR udt_name='_text') ORDER BY ordinal_position", (nume,))
        if list(cur.fetchall()) != coloane:
            erori.append("Coloane diferite în public." + nume)
        cur.execute("SELECT replace(pg_get_constraintdef(oid),'public.','') FROM pg_constraint "
                    "WHERE conrelid=to_regclass(%s) AND convalidated AND contype IN ('p','f','u')", ("public." + nume,))
        asteptat = ({"PRIMARY KEY (user_id)", "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE"}
                    if nume == "factor_cabinet" else {"PRIMARY KEY (id)", "UNIQUE (cerere)", "UNIQUE (furnizor, referinta)"})
        if {r[0] for r in cur.fetchall()} != asteptat:
            erori.append("Chei diferite în public." + nume)
        if nume == "livrari_tranzactionale":
            cur.execute("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid JOIN pg_am a ON a.oid=c.relam "
                        "WHERE i.indrelid='public.livrari_tranzactionale'::regclass AND i.indisvalid AND i.indisready "
                        "AND i.indnkeyatts=1 AND i.indpred IS NULL AND a.amname='btree' "
                        "AND pg_get_indexdef(i.indexrelid,1,true)='control_la'")
            if cur.fetchone() is None:
                erori.append("Lipsește indexul pentru control_la")
    return erori


# [17.5-K56] Deriva admisă la pauza 75 pentru migrarea avansurilor și a retururilor.
_K56_TABELE = ('avansuri_bancare_incasate', 'cantitati_stornate_linii', 'regularizari_avans_bancar', 'retururi_stoc', 'stornari_facturi', 'stornari_facturi_linii')
_K56_TRIGGERE = ('regularizari_avans_bancar.consuma_avans_bancar', 'regularizari_avans_bancar.pastreaza_regularizarea_avansului', 'retururi_stoc.pastreaza_miscarea_de_retur', 'retururi_stoc.verifica_miscarea_de_retur', 'stornari_facturi.verifica_antet_stornare', 'stornari_facturi_linii.consuma_cantitate_stornata', 'stornari_facturi_linii.pastreaza_linia_stornata')
_K56_FUNCTII = ('consuma_avans_bancar', 'consuma_cantitate_stornata', 'pastreaza_legatura_contabila', 'valideaza_returul_de_stoc', 'valideaza_sursa_stornarii')
_K56_INDEXURI = ('avansuri_bancare_incasate_factura_avans_key', 'avansuri_bancare_incasate_pkey', 'cantitati_stornate_linii_pkey', 'regularizari_avans_bancar_pkey', 'retururi_stoc_linie_storno_miscare_iesire_key', 'retururi_stoc_pkey', 'stornari_facturi_cerere_key', 'stornari_facturi_linii_factura_storno_linie_sursa_key', 'stornari_facturi_linii_pkey', 'stornari_facturi_pkey', 'stornari_facturi_sursa_idx')


def _plan_z25(plan):
    """[17.5-Z25] Planul migrării facturării cabinetelor: numai tabele publice, nimic în schemele firmelor."""
    return plan is not None and (plan.lot, plan.fisier, plan.digest, plan.tabel, plan.coloana) == (
        "17.5-Z25", "core/migrare_facturare_cabinete.py", "b2d285b7d97522ba87181d604ceb675fa77858ef8c6547da74e88d4c3ab0e597", "facturi_cabinet", "cabinet_id")


#: [17.5-Z25] indecșii fără de care migrarea nu e întreagă (unicitatea facturii pe lună și a accesului de suport)
_INDECSI_Z25 = ("facturi_cabinet_una_pe_luna", "gratuitati_cabinet_activ", "acces_suport_unul_deschis")


def _schema_z25(cur):
    """[17.5-Z25] [] dacă tabelele și indecșii migrării există în public; altfel motivele, tabelele în ordinea din migrare."""
    from core import migrare_facturare_cabinete as m
    erori = []
    for nume in m.TABELE + _INDECSI_Z25:
        cur.execute("SELECT to_regclass(%s)", ("public." + nume,))
        if cur.fetchone()[0] is None:
            erori.append("public.%s lipsește" % nume)
    return erori


def _plan_z6(plan):
    """[17.5-Z6, AC927] Planul migrării asistentului AI: numai `public` (coloana `users.este_ai`, regulile ei și tabelele asistentului), nimic în
    schemele firmelor. Digestul e cel declarat în docs/dovezi/17_5_Z6/migrare_asteptata.json."""
    return plan is not None and (plan.lot, plan.fisier, plan.digest, plan.tabel, plan.coloana) == (
        "17.5-Z6", "core/migrare_asistent_ai.py", _DIGEST_Z6, "users", "este_ai")


#: [17.5-Z6] amprenta fișierului migrării (M.amprenta), aceeași ca în declarație
_DIGEST_Z6 = "0b8f11e8aab3b50eaefa9b54f8a1b72d41e80b997bffd455b0b98934f4711ac1"


def _schema_z6(cur):
    """[17.5-Z6] [] dacă migrarea asistentului AI e întreagă în public; altfel ce lipsește, în ordinea din migrare."""
    from core import migrare_asistent_ai as m
    return m.lipsuri(cur)


def _plan_z28(plan):
    """[17.5-Z28] Planul migrării lotului (codul de plată, acordul de prelucrare, expirarea jurnalului): numai `public`. Digestul e cel
    declarat în docs/dovezi/17_5_Z28/migrare_asteptata.json."""
    return plan is not None and (plan.lot, plan.fisier, plan.digest, plan.tabel, plan.coloana) == (
        "17.5-Z28", "core/migrare_17_5_z28.py", _DIGEST_Z28, "accounting_firms", "dpa_cerut")


#: [17.5-Z28] amprenta fișierului migrării (M.amprenta), aceeași ca în declarație
_DIGEST_Z28 = "7fc8f80fbd3981f6f437ddfd1822ee76890aad1169c2738b4dd12ebd4409f250"


def _schema_z28(cur):
    """[17.5-Z28] [] dacă migrarea lotului e întreagă în public; altfel ce lipsește, în ordinea din migrare."""
    from core import migrare_17_5_z28 as m
    return m.lipsuri(cur)


def _plan_k56(plan):
    return plan is not None and (plan.fisier, plan.tabel, plan.coloana) == (
        "core/migrare_17_5_k56.py", "avansuri_bancare_incasate", "extras_id") and plan.lot in ("17.5-K56", "17.5-K57", "17.5-K58")


def _structura_k56(q, schema, tabele=_K56_TABELE, functii=_K56_FUNCTII):
    q.execute("""SELECT c.relname,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,
                       pg_get_expr(d.adbin,d.adrelid)
                 FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
                 LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
                 WHERE c.relnamespace=%s::regnamespace AND c.relname=ANY(%s) AND a.attnum>0 AND NOT a.attisdropped
                 ORDER BY 1,a.attnum""",(schema,list(tabele)))
    result={"coloane":q.fetchall()}
    for key,query in (
        ("constrangeri","SELECT c.relname,k.conname,k.convalidated,pg_get_constraintdef(k.oid) FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid"),
        ("triggere","SELECT c.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid AND NOT t.tgisinternal"),
        ("indexuri","SELECT c.relname,i.indexrelid::regclass::text,i.indisvalid,i.indisready,pg_get_indexdef(i.indexrelid) FROM pg_index i JOIN pg_class c ON c.oid=i.indrelid")):
        q.execute(query+" WHERE c.relnamespace=%s::regnamespace AND c.relname=ANY(%s) ORDER BY 1,2",(schema,list(tabele)))
        result[key]=q.fetchall()
    q.execute("""SELECT proname,pg_get_functiondef(oid) FROM pg_proc WHERE pronamespace=%s::regnamespace
                 AND proname=ANY(%s) ORDER BY proname""",(schema,list(functii)))
    result["functii"]=q.fetchall()
    def normalizat(val):
        if isinstance(val, str):
            return val.replace('"' + schema + '".', '<firma>.').replace(schema + '.', '<firma>.')
        if isinstance(val, (list, tuple)):
            return [normalizat(v) for v in val]
        return val
    return {k: normalizat(v) for k, v in result.items()}



def _plan_z19(plan):
    return plan is not None and (plan.lot, plan.fisier, plan.tabel, plan.coloana) == (
        "17.5-Z19", "core/migrare_17_5_z19.py", "avansuri_numerar", "casa_id")


def _structura_z19(cur, schema):
    """Tabelele, triggerele și funcțiile lotului, plus coloanele și constrângerea adăugate pe tabele existente (ordinea coloanelor lor nu contează)."""
    from core import migrare_17_5_z19 as z19
    rezultat = _structura_k56(cur, schema, z19.TABELE, z19.FUNCTII)
    for tabel, coloane in z19.COLOANE.items():
        for coloana in coloane:
            cur.execute("SELECT format_type(atttypid,atttypmod),attnotnull FROM pg_attribute WHERE attrelid=%s::regclass "
                        "AND attname=%s AND NOT attisdropped", ("%s.%s" % (schema, tabel), coloana))
            rezultat["%s.%s" % (tabel, coloana)] = cur.fetchall()
    cur.execute("SELECT convalidated,pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid=%s::regclass "
                "AND conname='ajustari_fiscale_suma_check'", (schema + ".ajustari_fiscale",))
    rezultat["ajustari_fiscale_suma_check"] = cur.fetchall()
    cur.execute("SELECT tgname,tgenabled,replace(pg_get_triggerdef(oid),%s,'<firma>.') FROM pg_trigger WHERE tgrelid=%s::regclass "
                "AND tgname=ANY(%s) ORDER BY 1", (schema + ".", schema + ".inregistrari", list(z19.FUNCTII)))
    rezultat["triggere_note"] = cur.fetchall()
    return rezultat


def _schema_z19(cur, scheme, template, instalata):
    """Înainte: nimic din structura lotului și niciun contor de stornare nelămurit. După: structura șablonului în fiecare firmă."""
    from core import migrare_17_5_z19 as z19
    from core.tenant_provisioning import parametrizeaza_template
    from uuid import uuid4
    if not scheme:
        return ["Nicio firmă în inventar"]
    if not instalata:
        for firma in scheme:
            cur.execute("SELECT 1 FROM pg_class WHERE relnamespace=%s::regnamespace AND relname=ANY(%s) UNION ALL "
                        "SELECT 1 FROM pg_proc WHERE pronamespace=%s::regnamespace AND proname=ANY(%s)",
                        (firma, list(z19.TABELE), firma, list(z19.FUNCTII)))
            if cur.fetchone():
                return ["Structură Z19 parțială în " + firma]
        return ["%s: contorul de stornare al liniei %s (%s) nu se reconciliază cu documentele (%s)" % x
                for x in z19.verifica(cur.connection, scheme)]
    ref = "z19_reper_" + uuid4().hex
    cur.execute("SAVEPOINT z19_reper")
    try:
        cur.execute("SET LOCAL search_path TO pg_catalog, public")
        cur.execute(parametrizeaza_template(template, ref))
        reper = _structura_z19(cur, ref)
        return ["Structură Z19 diferită în " + firma for firma in scheme if _structura_z19(cur, firma) != reper]
    finally:
        cur.execute("ROLLBACK TO SAVEPOINT z19_reper")
        cur.execute("RELEASE SAVEPOINT z19_reper")


def _plan_z4(plan):
    return plan is not None and (plan.lot, plan.fisier, plan.digest, plan.tabel, plan.coloana) == (
        "17.5-Z4", "core/migrare_17_5_z4.py", "8720d753b2f03901d53a0d06425741558ed989c73ba6235107d7c651d21f1d75", "rip_inchideri", "tenant_id")


def _schema_z4(cur):
    from core import migrare_17_5_z4 as migrare
    if not migrare.prezente(cur):
        return ["absent Z4"]
    try:
        migrare.verifica(cur)
    except RuntimeError as err:
        return [str(err)]
    return []


def _schema_k56(cur, scheme, template, instalata):
    from uuid import uuid4
    from core.tenant_provisioning import parametrizeaza_template
    if not scheme:
        return ["Nicio firmă în inventar"]
    if not instalata:
        for s in scheme:
            cur.execute("SELECT EXISTS (SELECT 1 FROM pg_class WHERE relnamespace=%s::regnamespace "
                        "AND relname=ANY(%s)) OR EXISTS (SELECT 1 FROM pg_proc WHERE pronamespace=%s::regnamespace "
                        "AND proname=ANY(%s))", (s, list(_K56_TABELE + _K56_INDEXURI), s, list(_K56_FUNCTII)))
            if cur.fetchone()[0]:
                return ["Obiect K56 prezent înainte de migrare în " + s]
        return []
    ref = "zk56_" + uuid4().hex
    cur.execute("SAVEPOINT etalon_structura_k56")
    try:
        cur.execute("SET LOCAL search_path TO pg_catalog, public")
        cur.execute(parametrizeaza_template(template, ref))
        etalon = _structura_k56(cur, ref)
        if {c[0] for c in etalon["coloane"]} != set(_K56_TABELE):
            return ["Șablon K56 incomplet"]
        return ["Structură K56 diferită în " + s for s in scheme if _structura_k56(cur, s) != etalon]
    finally:
        cur.execute("ROLLBACK TO SAVEPOINT etalon_structura_k56")
        cur.execute("RELEASE SAVEPOINT etalon_structura_k56")


def _decizie_k56(ev, plan, tabele=_K56_TABELE, triggere=_K56_TRIGGERE, coloane=None):
    scheme, drift, randuri = ev.get("scheme"), ev["drift"], ev.get("randuri")
    if not scheme or randuri is None or ev.get("schema") is None:
        return "necunoscut", "Inventarul firmelor sau registrul migrărilor lipsește"
    if ev["schema"]:
        return "refuz", "; ".join(ev["schema"])
    if not ev["lipsa"]:
        if drift or randuri != [(plan.fisier, plan.digest, "rulata", plan.e)]:
            return "refuz", "Schema sau confirmarea migrării diferă"
        return "pregatit", ""
    if randuri or ev["lipsa"] != [(plan.fisier, plan.digest)] or set(drift) != set(scheme):
        return "refuz", "Migrare parțială, registru discordant sau altă migrare restantă"
    for s, d in drift.items():
        if (d.get("tabele_lipsa") != list(tabele) or d.get("triggere_lipsa") != list(triggere)
                or d.get("coloane_lipsa") != (coloane or {}) or d.get("tip_dif") != [] or d.get("nullable_dif") != []):
            return "refuz", "Derivă diferită de planul declarat în " + s
    return "asteapta_migrare", ""


def _plan_z1(plan):
    """[17.5-Z1, AC674] Planul conversiei de date „de_preluat” -> „emisa” (facturi.status): nu e o schimbare de structură, deci criteriul generic
    al coloanei (`criteriu_coloana`: tip text, nullable, fără valoare implicită) nu o poate confirma; decizia citește evaluarea inventarului."""
    return plan is not None and (plan.lot, plan.fisier, plan.tabel, plan.coloana) == ("17.5-Z1", "core/migrare_17_5_z1.py", "facturi", "status")


def _decizie_z1(ev, plan):
    """[17.5-Z1, AC674] PURĂ. Decizia canalului Z1 din evaluare și câmpul `z1` = {etapa: «inainte» | «dupa», inventar_verificat: bool}, calculat de
    adaptor prin comparația obiect cu obiect a inventarului fixat (scheme, ID-uri, stări, amprente, martori) cu baza: «asteapta_migrare» numai
    înainte, cu inventarul complet verificat, perechea declarată singura restantă, niciun rând de registru pentru fișier și deriva zero;
    «pregatit» numai după, cu inventarul verificat în starea țintă, zero restanțe și zero derivă și un singur rând exact (fișier, digest, rulata, E).
    Orice câmp lipsă sau altă stare = «refuz», cu motivul."""
    z1 = ev.get("z1")
    if not isinstance(z1, dict) or z1.get("etapa") not in ("inainte", "dupa") or not isinstance(z1.get("inventar_verificat"), bool):
        return "refuz", "Z1: evaluarea inventarului operației lipsește sau e incompletă (etapa, inventarul verificat)"
    if not z1["inventar_verificat"]:
        return "refuz", "Z1: inventarul bazei diferă de cel fixat al operației (scheme, facturi, stări, amprente sau martori)"
    if ev["drift"]:
        return "refuz", "Z1: derivă de schemă: %s" % ", ".join(sorted(ev["drift"]))
    randuri = list(ev["randuri"] or [])
    if z1["etapa"] == "inainte":
        if list(ev["lipsa"]) != [(plan.fisier, plan.digest)]:
            return "refuz", "Z1: restanța nu e exact migrarea declarată: %s" % (ev["lipsa"],)
        if randuri:
            return "refuz", "Z1: registrul are deja un rând pentru fișierul declarat: %s" % (randuri,)
        return "asteapta_migrare", ""
    if ev["lipsa"]:
        return "refuz", "Z1: după rulare rămân migrări nerulate: %s" % (ev["lipsa"],)
    if randuri != [(plan.fisier, plan.digest, "rulata", plan.e)]:
        return "refuz", "Z1: registrul nu are exact rândul (fișier, digest, rulata, E): %s" % (randuri or "niciun rând")
    return "pregatit", ""


# ---------- [17.5-Z12, AC674] canalul nominal al conversiei facturi.status „de_preluat” -> „emisa” (CANAL_SI_REVENIRE_17_5_Z12.md) ----------
# Identitatea operației: un singur fișier (core/migrare_17_5_z1.py, cu LOT = «17.5-Z12»), declarația docs/dovezi/17_5_Z12/migrare_asteptata.json
# și directorul privat al operației (<git-common-dir>/operatii-migrare/<E>/<operație>/). Inventarul fixat se leagă de operație o singură dată
# (inventar.json, stadiul «inventar_legat» cu amprenta), după comparația cu amprenta aprobată la fixare; RETURNING-ul DML-ului se salvează
# (intentie.json) înaintea commitului, iar chitanța (chitanta.json) se scrie numai după confirmarea din altă conexiune, cu rândul registrului.
Z12 = ("17.5-Z13", "core/migrare_17_5_z1.py", "facturi", "status")
_RE_SCHEMA = re.compile(r"^tenant_[0-9]+$")


def _plan_z12(plan):
    """[17.5-Z12, AC674] Potrivirea exactă a planului Z12 (același fișier, tabel și coloană ca Z1; lotul Z12)."""
    return plan is not None and (plan.lot, plan.fisier, plan.tabel, plan.coloana) == Z12


def _conexiune_z12():
    """Conexiunea tranzacțională a DML-ului Z12 (baza din DATABASE_URL, pusă de `_env_productie` sau de mediul de test)."""
    import psycopg2
    return psycopg2.connect(os.environ["DATABASE_URL"])


def _modul_z12(plan):
    """Modulul migrării, executat din octeții fișierului verificați față de digestul planului (fără blocul __main__)."""
    import types
    cale = os.path.join(RAD, plan.fisier)
    with open(cale, "rb") as f:
        raw = f.read()
    if hashlib.sha256(raw).hexdigest() != plan.digest:
        raise ValueError("Z12: fișierul migrării diferă de digestul planului")
    mod = types.ModuleType("migrare_z12_plan")
    mod.__file__ = cale
    exec(compile(raw, cale, "exec"), mod.__dict__)
    if getattr(mod, "LOT", None) != plan.lot:
        raise ValueError("Z12: identitatea migrării (LOT=%r) diferă de lotul planului" % getattr(mod, "LOT", None))
    return mod


def _valideaza_inventar_z12(inv):
    """Forma inventarului `citeste` (toate schemele, fiecare cu facturi și amprenta martorilor); totalurile (scheme, facturi, blocate)."""
    if not isinstance(inv, dict) or not inv:
        raise ValueError("Z12: inventarul nu are scheme (un set gol nu e dovadă)")
    nf = nb = 0
    for schema, grup in inv.items():
        if not _RE_SCHEMA.match(schema) or not isinstance(grup, dict) or set(grup) != {"facturi", "martori_sha256"}:
            raise ValueError("Z12: inventar incomplet sau străin la schema %s" % schema)
        if not re.fullmatch(r"[0-9a-f]{64}", str(grup["martori_sha256"])) or not isinstance(grup["facturi"], dict):
            raise ValueError("Z12: inventar incomplet la schema %s" % schema)
        for ident, f in grup["facturi"].items():
            if (not re.fullmatch(r"[0-9]+", ident) or not isinstance(f, dict) or set(f) != {"data", "blocat", "status", "sha256"}
                    or f["status"] != "de_preluat" or not isinstance(f["blocat"], bool)):
                raise ValueError("Z12: factura %s/%s nu are forma inventarului inițial" % (schema, ident))
            nf += 1
            nb += f["blocat"]
    return len(inv), nf, nb


def _schimbari_z12(inv):
    """{schemă: [id]} — conversiile așteptate: facturile inventarului din perioade deschise (cele blocate rămân «de_preluat»)."""
    return {s: sorted(int(i) for i, f in g["facturi"].items() if not f["blocat"]) for s, g in inv.items()}


def _inventar_z12(d):
    """(inventar, sha256) legat de operație. La prima citire leagă exemplarul fixării (Z12_INVENTAR) numai dacă amprenta lui e cea aprobată
    (Z12_INVENTAR_SHA256); apoi citește numai copia legată și o compară cu amprenta stadiului «inventar_legat»."""
    from pathlib import Path
    r = _reguli()
    d = Path(d)
    cale = d / "inventar.json"
    if not cale.exists():
        src, asteptat = os.environ.get("Z12_INVENTAR", ""), os.environ.get("Z12_INVENTAR_SHA256", "")
        if not src or not re.fullmatch(r"[0-9a-f]{64}", asteptat):
            raise ValueError("Z12: lipsește inventarul fixat al operației (Z12_INVENTAR și Z12_INVENTAR_SHA256)")
        with open(src, "rb") as f:
            raw = f.read()
        if hashlib.sha256(raw).hexdigest() != asteptat:
            raise ValueError("Z12: inventarul fixat diferă de amprenta aprobată la fixare")
        obj = r.json_strict(raw)
        if raw != r.canon(obj):
            raise ValueError("Z12: inventarul fixat nu e în forma canonică")
        scheme, nf, nb = _valideaza_inventar_z12(obj)
        if r.scrie_exclusiv(cale, raw):
            r.adauga_stadiu(d, "inventar_legat", sha256=asteptat, scheme=scheme, facturi=nf, blocate=nb)
    raw = cale.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    legat = [s for s in r.stadii(d) if s.get("stadiu") == "inventar_legat"]
    if len(legat) != 1 or legat[0].get("sha256") != sha:
        raise ValueError("Z12: inventarul operației diferă de cel legat la deschidere")
    obj = r.json_strict(raw)
    _valideaza_inventar_z12(obj)
    return obj, sha


def _intentie_z12(d, inv, sha_inv, plan):
    """RETURNING-ul salvat al operației (None = nesalvat), verificat față de inventar, E și selecția aprobată."""
    from pathlib import Path
    r = _reguli()
    cale = Path(d) / "intentie.json"
    if not cale.exists():
        return None
    obj = r.json_strict(cale.read_bytes())
    if (obj.get("lot"), obj.get("e"), obj.get("inventar_sha256")) != (plan.lot, plan.e, sha_inv):
        raise ValueError("Z12: intenția salvată e a altei operații sau a altui inventar")
    if obj.get("returning") != _schimbari_z12(inv):
        raise ValueError("Z12: RETURNING-ul salvat diferă de selecția aprobată")
    return obj["returning"]


def _evaluare_z12(cur, plan, d, lipsa):
    """Câmpul `z1` al evaluării, pe aceeași imagine tranzacțională: etapa («inainte» cu perechea restantă, altfel «dupa») și comparația
    obiect cu obiect a bazei cu inventarul legat (înainte) sau cu ținta lui și RETURNING-ul salvat (după). O eroare = refuz cu motiv."""
    from core import audit_schema as au
    r = _reguli()
    try:
        if d is None:
            raise ValueError("Z12: evaluarea cere directorul operației deschise")
        mod = _modul_z12(plan)
        inv, sha_inv = _inventar_z12(d)
        scheme = au._schemele_tenant(cur)
        if not scheme:
            raise ValueError("Z12: nicio schemă de firmă în bază (un set gol nu e dovadă)")
        if sorted(inv) != sorted(scheme):
            raise ValueError("Z12: schemele bazei diferă de inventarul operației")
        etapa = "inainte" if (plan.fisier, plan.digest) in {tuple(x) for x in lipsa} else "dupa"
        actual = mod.citeste(cur, inv)
        if etapa == "inainte":
            ok, motiv = actual == inv, "Z12: baza diferă de inventarul inițial al operației"
        else:
            ok = actual == mod.tinta(inv) and _intentie_z12(d, inv, sha_inv, plan) == _schimbari_z12(inv)
            motiv = "Z12: baza sau RETURNING-ul operației diferă de ținta inventarului"
        return dict(etapa=etapa, inventar_verificat=bool(ok), inventar_sha256=sha_inv, motiv=None if ok else motiv)
    except (ValueError, OSError, r.Refuz) as ex:
        return dict(etapa=None, inventar_verificat=False, inventar_sha256=None, motiv=str(ex))


def _decizie_z12(ev, plan):
    """PURĂ. Decizia Z12: motivul adaptorului, dacă evaluarea a eșuat; altfel aceeași decizie pură ca Z1 (`_decizie_z1`)."""
    z1 = ev.get("z1")
    if isinstance(z1, dict) and z1.get("motiv") and not z1.get("inventar_verificat"):
        return "refuz", z1["motiv"]
    return _decizie_z1(ev, plan)


def _context_z12(plan, o, d):
    """Contextul conectorului (`context_z1` al migrării): lotul, inventarul legat, conexiunea operației și salvarea intenției (RETURNING)."""
    from pathlib import Path
    r = _reguli()
    if (o.get("lot"), o.get("c"), o.get("e"), o.get("fisier"), o.get("digest")) != (plan.lot, plan.c, plan.e, plan.fisier, plan.digest):
        raise ValueError("Z12: operația durabilă nu e a planului (lot, C, E, fișier, digest)")
    _modul_z12(plan)
    inv, sha_inv = _inventar_z12(d)

    def salveaza_intentie(rezultat):
        rez = {s: sorted(int(i) for i in ids) for s, ids in rezultat.items()}
        if rez != _schimbari_z12(inv):
            raise ValueError("Z12: RETURNING diferă de selecția aprobată")
        date = r.canon(dict(versiune=1, lot=plan.lot, c=plan.c, e=plan.e, operatie=o["operatie"], inventar_sha256=sha_inv, returning=rez))
        if not r.scrie_exclusiv(Path(d) / "intentie.json", date):
            raise ValueError("Z12: intenția operației există deja: conversia nu se repetă")
        r.adauga_stadiu(d, "intentie_salvata", facturi=sum(map(len, rez.values())))
    return dict(lot=plan.lot, inventar=inv, conexiune=_conexiune_z12, salveaza_intentie=salveaza_intentie)


def _chitanta_z12(plan, o, d):
    """Confirmă din altă conexiune datele comise (ținta inventarului), RETURNING-ul salvat și rândul exact al registrului; scrie chitanța."""
    from pathlib import Path
    from contextlib import closing
    r = _reguli()
    inv, sha_inv = _inventar_z12(d)
    mod = _modul_z12(plan)
    with closing(_conexiune_z12()) as conn:
        try:
            with conn.cursor() as cur:
                stare = mod.citeste(cur, inv)
                cur.execute("SELECT fisier, amprenta, fel, commit FROM public.migrari_rulate WHERE fisier = %s", (plan.fisier,))
                randuri = [tuple(x) for x in cur.fetchall() if x[1] == plan.digest]
        finally:
            conn.rollback()
    ret = _intentie_z12(d, inv, sha_inv, plan)
    if stare != mod.tinta(inv) or ret != _schimbari_z12(inv) or randuri != [(plan.fisier, plan.digest, "rulata", plan.e)]:
        raise ValueError("Z12: chitanța nu se confirmă din altă conexiune (date, RETURNING sau registru)")
    r.scrie_exclusiv(Path(d) / "chitanta.json", r.canon(dict(versiune=1, lot=plan.lot, e=plan.e, operatie=o["operatie"],
                                                            inventar_sha256=sha_inv, returning=ret, registru=list(randuri[0]))))
    return ret


def revenire_z12(d, plan, conexiune=None):
    """Revenirea operației din chitanța ei: inversează numai ID-urile RETURNING confirmate, dacă sunt încă în starea și luna așteptate
    (altfel refuz, nimic scris). Decizia operatorului; sub lacătul publicării. -> {schemă: [id]} inversate."""
    from pathlib import Path
    from contextlib import closing
    r = _reguli()
    inv, sha_inv = _inventar_z12(d)
    ch = r.json_strict((Path(d) / "chitanta.json").read_bytes())
    if (ch.get("lot"), ch.get("e"), ch.get("inventar_sha256")) != (plan.lot, plan.e, sha_inv):
        raise ValueError("Z12: chitanța e a altei operații")
    mod = _modul_z12(plan)
    with r.lacat(r.comun(RAD), "revenire %s" % plan.fisier):
        with closing((conexiune or _conexiune_z12)()) as conn, conn, conn.cursor() as cur:
            inv_rez = mod.aplica(cur, inv, revenire=True, atinse=ch["returning"])
    r.adauga_stadiu(d, "revenire", facturi=sum(map(len, inv_rez.values())))
    return inv_rez


def proba_z12(actiune, director):
    """[17.5-Z12] Rularea nativă pe copia de test (iconta_test, profilul R12): același modul, același context și aceeași chitanță ca pe
    producție, cu conexiunea de test și un director de test distinct. `aplica` = inventar + DML + registru + chitanță; `revino` = inversa."""
    from pathlib import Path
    from contextlib import closing
    from core import mediu_test as _m
    _m.verifica(os.environ)
    r = _reguli()
    d = Path(director).resolve()
    if str(d).startswith(str(r.comun(RAD))):
        raise SystemExit("REFUZ: directorul probei e în directorul Git comun (al operațiilor reale)")
    decl = r.declaratie(RAD, "HEAD", Z12[0])
    if decl is None or (decl["fisier"], decl["tabel"], decl["coloana"]) != Z12[1:]:
        raise SystemExit("REFUZ: HEAD nu declară migrarea Z12")
    head = _git("rev-parse", "HEAD").strip()
    plan = r.Plan(Z12[0], head, head, decl["fisier"], decl["digest"], decl["tabel"], decl["coloana"])
    mod = _modul_z12(plan)
    with closing(_conexiune_z12()) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            baza = cur.fetchone()[0]
        conn.rollback()
    if baza == _m.PRODUCTIE_DBNAME or not baza.startswith("iconta_test"):
        raise SystemExit("REFUZ: proba Z12 rulează numai pe copia de test (baza %s)" % baza)
    if actiune == "aplica":
        d.mkdir(mode=0o700, parents=True, exist_ok=False)
        o = dict(versiune=1, lot=plan.lot, c=plan.c, e=plan.e, fisier=plan.fisier, digest=plan.digest, operatie="proba-%d" % os.getpid())
        with closing(_conexiune_z12()) as conn:
            conn.set_session(isolation_level="REPEATABLE READ", readonly=True)
            with conn.cursor() as cur:
                raw = r.canon(mod.citeste(cur))
            conn.rollback()
        r.scrie_exclusiv(d / "operatie.json", r.canon(o))
        r.scrie_exclusiv(d / "inventar_fixare.json", raw)
        os.environ["Z12_INVENTAR"], os.environ["Z12_INVENTAR_SHA256"] = str(d / "inventar_fixare.json"), hashlib.sha256(raw).hexdigest()
        _inventar_z12(d)
        r.adauga_stadiu(d, "ddl_inceput")
        mod.executa(_context_z12(plan, o, d))
        with closing(_conexiune_z12()) as conn, conn, conn.cursor() as cur:
            inregistreaza(cur, plan.fisier, plan.digest, "rulata", plan.e)
        ret = _chitanta_z12(plan, o, d)
        r.adauga_stadiu(d, "rulata")
        print("[proba Z12] %s: %d facturi convertite în %d scheme; chitanța %s" % (baza, sum(map(len, ret.values())), len(ret),
                                                                                 d / "chitanta.json"))
        return 0
    if actiune == "revino":
        o = r.json_strict((d / "operatie.json").read_bytes())
        plan = r.Plan(o["lot"], o["c"], o["e"], o["fisier"], o["digest"], plan.tabel, plan.coloana)
        rez = revenire_z12(d, plan)
        with closing(_conexiune_z12()) as conn, conn, conn.cursor() as cur:
            cur.execute("DELETE FROM public.migrari_rulate WHERE fisier = %s AND amprenta = %s AND commit = %s",
                        (plan.fisier, plan.digest, plan.e))
        print("[proba Z12] revenire pe %s: %d facturi" % (baza, sum(map(len, rez.values()))))
        return 0
    raise SystemExit("utilizare: python -m core.migrari_registru proba-z12 aplica|revino <director nou>")


def _plan_l2(plan):
    """[17.5-L2, J1] Planul migrării jurnalului acțiunilor (tabele publice, fără coloane în schemele firmelor)."""
    return (plan.fisier, plan.tabel, plan.coloana) == ("core/migrare_17_5_l2.py", "jurnal_actiuni", "id")


#: [17.5-L2] obiectele publice ale migrării, în starea finală cerută
_TABELE_L2 = ("operatori", "operator_nume", "jurnal_actiuni", "jurnal_activare")
_DECLANSATORI_L2 = (("jurnal_actiuni", "jurnal_actiuni_numai_adaugare"), ("jurnal_actiuni", "jurnal_actiuni_fara_golire"),
                    ("operatori", "operatori_cod_permanent"), ("users", "operatori_la_cont_nou"), ("users", "operatori_la_redenumire"),
                    ("users", "operatori_la_stergere"))


def _schema_l2(cur):
    """[17.5-L2] [] dacă schema publică are starea finală a migrării: cele patru tabele, declanșatorii, jurnalul fără UPDATE / DELETE /
    TRUNCATE pentru rolul aplicației, un cod pentru fiecare cont și momentul activării; altfel motivele."""
    erori = []
    for t in _TABELE_L2:
        cur.execute("SELECT to_regclass(%s)", ("public." + t,))
        if cur.fetchone()[0] is None:
            erori.append("public.%s lipsește" % t)
    if erori:
        return erori
    for tabel, nume in _DECLANSATORI_L2:
        cur.execute("SELECT 1 FROM pg_trigger WHERE tgrelid = to_regclass(%s) AND tgname = %s AND NOT tgisinternal", ("public." + tabel, nume))
        if cur.fetchone() is None:
            erori.append("declanșatorul %s lipsește pe public.%s" % (nume, tabel))
    cur.execute("SELECT has_table_privilege(current_user, 'public.jurnal_actiuni', 'UPDATE'), "
                "has_table_privilege(current_user, 'public.jurnal_actiuni', 'DELETE'), "
                "has_table_privilege(current_user, 'public.jurnal_actiuni', 'TRUNCATE'), "
                "has_table_privilege(current_user, 'public.jurnal_actiuni', 'INSERT')")
    upd, dele, trunc, ins = cur.fetchone()
    if upd or dele or trunc or not ins:
        erori.append("drepturile rolului aplicației pe public.jurnal_actiuni nu sunt numai de adăugare")
    cur.execute("SELECT count(*) FROM public.users u WHERE NOT EXISTS (SELECT 1 FROM public.operatori o WHERE o.cont_id = u.id)")
    fara = cur.fetchone()[0]
    if fara:
        erori.append("%d conturi fără cod de operator" % fara)
    cur.execute("SELECT count(*) FROM public.jurnal_activare WHERE id = 1")
    if cur.fetchone()[0] != 1:
        erori.append("momentul activării jurnalului lipsește")
    return erori


def _schema_revocari(cur):
    cur.execute("SELECT to_regclass('public.sesiuni_revocate')")
    if cur.fetchone()[0] is None:
        return ["public.sesiuni_revocate lipsește"]
    cur.execute("SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name='sesiuni_revocate' ORDER BY ordinal_position")
    if list(cur.fetchall()) != [("amprenta", "text", "NO", None),
                                ("expira_la", "timestamp with time zone", "NO", None)]:
        return ["coloanele public.sesiuni_revocate diferă"]
    cur.execute("SELECT i.indisprimary, pg_get_indexdef(i.indexrelid, 1, true) "
                "FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid JOIN pg_am a ON a.oid=c.relam "
                "WHERE i.indrelid='public.sesiuni_revocate'::regclass AND i.indisvalid AND i.indisready "
                "AND i.indnkeyatts=1 AND i.indpred IS NULL AND a.amname='btree'")
    if not {(True, "amprenta"), (False, "expira_la")}.issubset(set(cur.fetchall())):
        return ["cheia primară sau indexul expirării diferă"]
    return []


def _plan_k1(plan):
    """[17.5-K1] Planul cu lista explicită a diferențelor (`reguli_publicare_migrare.ASTEPTARI`), nu cu o singură coloană."""
    return plan is not None and _reguli().asteptare_plan(plan) is not None


#: [17.5-K1] coloanele cerute după migrare în fiecare schemă de firmă: (tabelă, coloană) -> (tip, nulabil, implicit)
K1_COLOANE = {
    ("asociati", "cota_beneficii"): ("numeric", "YES", None),
    ("asociati_istoric", "cota_beneficii"): ("numeric", "YES", None),
    ("extras_linii", "cont_bancar_id"): ("integer", "YES", None),
    ("firma_profil", "inchidere_lunara_121"): ("boolean", "NO", "false"),
    ("perioade_inchideri", "nota_inchidere_id"): ("integer", "YES", None),
    ("perioade_inchideri", "nota_storno_id"): ("integer", "YES", None),
}
#: [17.5-K1] constrângerile cerute: tabelă -> {nume: tip pg_constraint} (p cheie primară, u unicitate, c verificare, f legătură)
K1_CONSTRANGERI = {
    "vector_fiscal_perioade": {"vector_fiscal_perioade_pkey": "p", "vector_fiscal_perioade_obligatie": "c",
                               "vector_fiscal_perioade_periodicitate": "c", "vector_fiscal_perioade_interval": "c",
                               "vector_fiscal_perioade_sursa": "c", "vector_fiscal_perioade_unic": "u"},
    "conturi_bancare": {"conturi_bancare_pkey": "p", "conturi_bancare_iban_unic": "u", "conturi_bancare_iban_forma": "c",
                        "conturi_bancare_cont": "c", "conturi_bancare_sursa": "c"},
    "corectii_tva": {"corectii_tva_pkey": "p", "corectii_tva_regim": "c", "corectii_tva_suma": "c", "corectii_tva_luna": "c",
                     "corectii_tva_factura_unic": "u", "corectii_tva_nota_unic": "u"},
}
#: [17.5-K1] legăturile cerute: (tabelă, constrângere, coloană, tabela referită, la ștergerea referitului: n SET NULL, r RESTRICT, c CASCADE)
K1_LEGATURI = (("extras_linii", "extras_linii_cont_bancar_fk", "cont_bancar_id", "conturi_bancare", "n"),
               ("perioade_inchideri", "perioade_inchideri_nota_inchidere_fk", "nota_inchidere_id", "inregistrari", "n"),
               ("perioade_inchideri", "perioade_inchideri_nota_storno_fk", "nota_storno_id", "inregistrari", "n"),
               ("corectii_tva", "corectii_tva_factura_fk", "factura_id", "facturi", "r"),
               ("corectii_tva", "corectii_tva_nota_fk", "nota_id", "inregistrari", "c"))
_IBAN_NORM = "upper(regexp_replace(coalesce(%s, ''), '\\s+', '', 'g'))"


def _legatura(cur, schema, tabel, nume, coloana, referita, la_stergere="n"):
    """None dacă legătura există exact (cheie străină pe coloana dată, spre `referita`.id, cu regula de ștergere dată); altfel motivul."""
    cur.execute("SELECT c.contype, rn.nspname, rt.relname, c.confdeltype, "
                "       (SELECT array_agg(a.attname::text) FROM pg_attribute a WHERE a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)) "
                "  FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid JOIN pg_namespace n ON n.oid = t.relnamespace "
                "  LEFT JOIN pg_class rt ON rt.oid = c.confrelid LEFT JOIN pg_namespace rn ON rn.oid = rt.relnamespace "
                " WHERE n.nspname = %s AND t.relname = %s AND c.conname = %s", (schema, tabel, nume))
    r = cur.fetchone()
    if r is None:
        return "%s.%s lipsește" % (schema, nume)
    if tuple(r[:4]) != ("f", schema, referita, la_stergere) or list(r[4] or []) != [coloana]:
        return "%s.%s diferă: %s" % (schema, nume, tuple(r))
    return None


def _public_k1(cur):
    """[17.5-K1] Lipsurile schemei public față de migrarea K1, în ordinea `ASTEPTARI[...]['public_lipsa']`: înainte de rulare toate
    patru, după rulare niciuna. Un tip sau o legătură altfel decât cere migrarea = motivul numit (obiect străin)."""
    out = []
    cur.execute("SELECT column_name, data_type, is_nullable, column_default FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = 'raportari' "
                "AND column_name IN ('acoperita_de', 'acoperita_la', 'alerta_escaladare_la')")
    are = {r[0]: tuple(r[1:]) for r in cur.fetchall()}
    for col, tip in (("acoperita_de", "integer"), ("acoperita_la", "timestamp with time zone"),
                     ("alerta_escaladare_la", "timestamp with time zone")):
        if col not in are:
            out.append("public.raportari.%s lipsește" % col)
        elif are[col] != (tip, "YES", None):
            out.append("public.raportari.%s este %s" % (col, are[col]))
    m = _legatura(cur, "public", "raportari", "raportari_acoperita_de_fk", "acoperita_de", "raportari")
    if m:
        out.append(m)
    return out


def _firme_k1(cur, scheme, rulat_la):
    """[17.5-K1] Diferențele fiecărei scheme de firmă față de ce cere migrarea după rulare: coloane (tip, nulabil, implicit),
    tabelele noi cu constrângerile lor, indexul unic parțial al conturilor, legăturile, apoi datele migrate (numai rândurile scrise
    înainte de rulare, `rulat_la` din registru: aplicația veche poate scrie rânduri noi între rulare și repornire). -> listă de motive."""
    out = []
    for s in scheme:
        if not db_schema_valida(s):
            out.append("schemă invalidă %r" % s)
            continue
        cur.execute("SELECT table_name, column_name, data_type, is_nullable, column_default FROM information_schema.columns "
                    "WHERE table_schema = %s AND (table_name, column_name) IN %s", (s, tuple(K1_COLOANE)))
        are = {(r[0], r[1]): tuple(r[2:]) for r in cur.fetchall()}
        for k, v in K1_COLOANE.items():
            if are.get(k) != v:
                out.append("%s.%s.%s: %s" % (s, k[0], k[1], are.get(k, "lipsește")))
        for tabel, cerute in K1_CONSTRANGERI.items():
            cur.execute("SELECT c.conname, c.contype FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid "
                        "JOIN pg_namespace n ON n.oid = t.relnamespace WHERE n.nspname = %s AND t.relname = %s", (s, tabel))
            gasite = dict(cur.fetchall())
            for nume, tip in cerute.items():
                if gasite.get(nume) != tip:
                    out.append("%s.%s: constrângerea %s %s" % (s, tabel, nume, "lipsește" if nume not in gasite else "diferă"))
        cur.execute("SELECT pg_get_indexdef(i.indexrelid), i.indisunique, i.indisvalid FROM pg_index i "
                    "JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = %s AND c.relname = 'conturi_bancare_cont_unic'", (s,))
        ix = cur.fetchone()
        if ix is None or not (ix[1] and ix[2] and "(cont_contabil)" in ix[0] and "WHERE (NOT de_clarificat)" in ix[0]):
            out.append("%s.conturi_bancare_cont_unic: %s" % (s, "lipsește" if ix is None else "diferă"))
        for leg in K1_LEGATURI:
            m = _legatura(cur, s, *leg)
            if m:
                out.append(m)
        if rulat_la is None or out:
            continue
        ib = _IBAN_NORM % "l.cont_extras"
        cur.execute(f"""SELECT
            (SELECT count(*) FROM "{s}".asociati WHERE creat_la < %s AND cota IS NOT NULL AND cota_beneficii IS NULL),
            (SELECT count(*) FROM "{s}".asociati_istoric WHERE creat_la < %s AND cota_beneficii IS NULL),
            (SELECT count(*) FROM "{s}".extras_linii l WHERE l.creat_la < %s AND l.cont_bancar_id IS NULL
                AND {ib} ~ '^[A-Z]{{2}}[0-9]{{2}}[A-Z0-9]{{8,30}}$'),
            (SELECT count(*) FROM "{s}".extras_linii l JOIN "{s}".conturi_bancare c ON c.id = l.cont_bancar_id WHERE {ib} <> c.iban)
        """, (rulat_la, rulat_la, rulat_la))
        a, ai, fara, gresit = cur.fetchone()
        for n, text in ((a, "asociați fără cota de beneficii convertită"), (ai, "rânduri din istoricul asociaților fără cota de beneficii"),
                        (fara, "linii de extras cu IBAN fără contul bancar legat"), (gresit, "linii de extras legate de alt IBAN")):
            if n:
                out.append("%s: %d %s" % (s, n, text))
    return out


def db_schema_valida(s):
    from core import db
    return db.schema_valida(s)


def evalueaza(sha, conn=None, plan=None, operatie_dir=None):
    """[17.5-P0, B.3] O SINGURĂ evaluare structurată, pe aceeași conexiune și sub ROLLBACK: migrările nerulate ale lui `sha`, deriva dură a
    schemelor față de șablonul lui `sha` și, pentru un plan declarat, rândurile registrului ale fișierului declarat și criteriul coloanei.
    -> dict(lipsa, drift, randuri, schema); None = baza de neatins (cu motivul în `motiv`)."""
    proprie = conn is None
    if proprie:
        conn, motiv = _conexiune_productie()
        if conn is None:
            return dict(lipsa=None, drift=None, randuri=None, schema=None, motiv=motiv)
        if _plan_z12(plan):   # [17.5-Z12] inventarul, registrul și deriva pe aceeași imagine tranzacțională
            conn.set_session(isolation_level="REPEATABLE READ")
    z1 = None
    try:
        with conn.cursor() as cur:
            lipsa = nerulate(cur, migrari_la_commit(sha))
            randuri = schema = scheme = public = None
            if plan is not None:
                randuri = []
                rulat_la = None
                cur.execute("SELECT to_regclass('public.migrari_rulate') IS NOT NULL")
                if cur.fetchone()[0]:
                    cur.execute("SELECT fisier, amprenta, fel, commit FROM public.migrari_rulate WHERE fisier = %s", (plan.fisier,))
                    randuri = [tuple(r) for r in cur.fetchall()]
                    if _plan_k1(plan):
                        cur.execute("SELECT max(rulat_la) FROM public.migrari_rulate WHERE fisier = %s AND amprenta = %s",
                                    (plan.fisier, plan.digest))
                        rulat_la = cur.fetchone()[0]
                from core import audit_schema as au
                if _plan_revocari(plan):
                    schema = _schema_revocari(cur)
                elif _plan_z25(plan):
                    schema = _schema_z25(cur)
                elif _plan_z6(plan):
                    schema = _schema_z6(cur)
                elif _plan_z28(plan):
                    schema = _schema_z28(cur)
                elif _plan_k56(plan):
                    scheme = au._schemele_tenant(cur)
                    template = _git("show", "%s:tenant_template.sql" % sha)
                    schema = _schema_k56(cur, scheme, template, not lipsa)
                elif _plan_z19(plan):
                    scheme = au._schemele_tenant(cur)
                    template = _git("show", "%s:tenant_template.sql" % sha)
                    schema = _schema_z19(cur, scheme, template, not lipsa)
                elif _plan_k1(plan):   # [17.5-K1] lista explicită: public înainte (`public`), toate obiectele și datele după (`schema`)
                    scheme = au._schemele_tenant(cur)
                    public = _public_k1(cur)
                    schema = public + _firme_k1(cur, scheme, rulat_la)
                elif _plan_z5(plan):
                    scheme = au._schemele_tenant(cur)
                    template = _git("show", "%s:tenant_template.sql" % sha)
                    schema = _schema_z5(cur, scheme, template, not lipsa)
                elif _plan_z3(plan):
                    schema = _schema_z3(cur)
                elif _plan_acces(plan):
                    schema = _schema_acces(cur)
                elif _plan_l2(plan):
                    schema = _schema_l2(cur)
                elif _plan_z4(plan):
                    schema = _schema_z4(cur)
                elif _plan_z12(plan):   # [17.5-Z12] conversie de date: structura rămâne; dovada e inventarul (câmpul z1)
                    schema = []
                    z1 = _evaluare_z12(cur, plan, operatie_dir, lipsa)
                else:
                    schema = criteriu_coloana(cur, au._schemele_tenant(cur), plan.tabel, plan.coloana)
        drift = drift_schema(conn, _git("show", "%s:tenant_template.sql" % sha))
    finally:
        conn.rollback()
        if proprie:
            conn.close()
    ev = dict(lipsa=lipsa, drift=drift, randuri=randuri, schema=schema, scheme=scheme, public=public, motiv=None)
    if z1 is not None:
        ev["z1"] = z1
    return ev


def verifica(sha, conn=None):
    """(cod, rânduri de tipărit): 0 = HEAD poate porni pe producție; 1 = migrări nerulate / schemă în urmă; 2 = nu se poate ști.
    `conn` dat = baza pe care se întreabă (testele); altfel producția. Totul sub un singur ROLLBACK (schema de referință a
    auditului e temporară; nimic nu se scrie)."""
    ev = evalueaza(sha, conn)
    if ev["lipsa"] is None:
        return 2, ["NU SE POATE ȘTI dacă producția are migrările lui %s: %s" % (sha[:8], ev["motiv"])]
    return _linii_verificare(ev)


def _linii_verificare(ev):
    lipsa, drift = ev["lipsa"], ev["drift"]
    linii = ["migrare nerulată pe producție: %s (amprenta %s) — rulează: ./venv/bin/python -m core.migrari_registru ruleaza "
             "--productie %s" % (f, a[:12], f) for f, a in lipsa]
    for s, d in sorted(drift.items()):
        linii.append("schema %s e în urma șablonului: tabele lipsă %s, coloane lipsă %s, triggere lipsă %s" % (
            s, d["tabele_lipsa"] or "-", dict(d["coloane_lipsa"]) or "-", d.get("triggere_lipsa") or "-"))
    return (1 if linii else 0), linii


def _reguli():
    """scripts/reguli_publicare_migrare.py: contractul livrat și adaptorii oficiali ai operației (17.5-P0)."""
    d = os.path.join(RAD, "scripts")
    if d not in sys.path:
        sys.path.insert(0, d)
    import reguli_publicare_migrare as r
    return r


def decizie_plan(ev, plan):
    """[17.5-P0, B.3] PURĂ. (stare, motiv) pentru un plan declarat: «asteapta_migrare» numai cu perechea fișier/SHA a planului singura
    nerulată și deriva limitată la coloana declarată; «pregatit» numai cu rândul exact (fișier, amprentă, rulata, E complet) și criteriul
    coloanei în toate schemele reale; orice altceva = «refuz» cu motivul. Datele incomplete = «necunoscut»."""
    r = _reguli()
    if ev["lipsa"] is None or ev["drift"] is None:
        return "necunoscut", ev.get("motiv") or "stare necunoscută"
    if _plan_k56(plan):
        return _decizie_k56(ev, plan)
    if plan and (plan.lot == "17.5-Z19" or plan.fisier == "core/migrare_17_5_z19.py"):
        from core import migrare_17_5_z19 as z19
        if not _plan_z19(plan):
            return "refuz", "Identitate Z19 discordantă"
        return _decizie_k56(ev, plan, z19.TABELE, z19.TRIGGERE, z19.COLOANE)
    if _plan_z1(plan):
        return _decizie_z1(ev, plan)
    if _plan_z12(plan):
        return _decizie_z12(ev, plan)
    if plan and (plan.lot == "17.5-Z5" or plan.fisier == "core/migrare_17_5_z5.py"):
        from core import migrare_17_5_z5 as z5
        if not _plan_z5(plan):
            return "refuz", "Identitate Z5 discordantă"
        return _decizie_k56(ev, plan, z5.TABELE, z5.TRIGGERE)
    if plan and (plan.lot == "17.5-Z16" or plan.fisier == "core/migrare_17_5_z3.py"):
        if not _plan_z3(plan):
            return "refuz", "Identitate nominală discordantă"
        if ev.get("schema") is None or ev.get("randuri") is None:
            return "necunoscut", "Dovezi incomplete"
        if ev["lipsa"] == [(plan.fisier,plan.digest)] and not ev["drift"] and not ev["randuri"] and ev["schema"] == ["absent Z3"]:
            return "asteapta_migrare", ""
        if not ev["lipsa"] and not ev["drift"] and not ev["schema"] and ev["randuri"] == [(plan.fisier,plan.digest,"rulata",plan.e)]:
            return "pregatit", ""
        return "refuz", "Schema, alte restanțe sau registrul nu corespund"
    if not ev["lipsa"] and ev["drift"]:
        # după rulare, schema tot nu e la șablon (tip, nulabilitate, alte lipsuri): refuz, cu deriva numită pe chei
        return "refuz", "deriva schemei după migrare: %s" % "; ".join(
            "%s %s=%s" % (sch, k, v) for sch, d in sorted(ev["drift"].items()) for k, v in sorted(d.items()) if v)
    if plan and (plan.lot == "17.5-Z4" or plan.fisier == "core/migrare_17_5_z4.py"):
        if not _plan_z4(plan):
            return "refuz", "Identitate nominală discordantă"
        if ev.get("schema") is None or ev.get("randuri") is None:
            return "necunoscut", "Dovezi incomplete"
        if ev["lipsa"] == [(plan.fisier,plan.digest)] and not ev["drift"] and not ev["randuri"] and ev["schema"] == ["absent Z4"]:
            return "asteapta_migrare", ""
        if not ev["lipsa"] and not ev["drift"] and not ev["schema"] and ev["randuri"] == [(plan.fisier,plan.digest,"rulata",plan.e)]:
            return "pregatit", ""
        return "refuz", "Schema, alte restanțe sau registrul nu corespund"
    k1 = _plan_k1(plan)
    try:
        if k1:   # [17.5-K1] lista explicită și completă a diferențelor, numai pentru fișierul și digestul declarate
            stare = r.situatie_lista(plan, ev["lipsa"], ev["drift"], ev.get("scheme"), ev.get("public"))
        else:
            stare = r.situatie(plan, ev["lipsa"], ev["drift"])
    except r.Refuz as ex:
        return "refuz", str(ex)
    if stare == "asteapta_migrare":
        if _plan_acces(plan) and (ev["drift"] or ev["schema"] != [
                "public.factor_cabinet lipsește", "public.livrari_tranzactionale lipsește"]):
            return "refuz", "Schema publică nu este în starea inițială pentru S8."
        if _plan_z25(plan):
            from core import migrare_facturare_cabinete as m
            if ev["drift"] or ev["schema"] != ["public.%s lipsește" % t for t in m.TABELE + _INDECSI_Z25]:
                return "refuz", "Schema publică nu este în starea inițială pentru 17.5-Z25 (o parte a migrării există deja)."
        if _plan_z6(plan):
            from core import migrare_asistent_ai as m6
            if ev["drift"] or ev["schema"] != m6.toate_lipsurile():
                return "refuz", "Schema publică nu este în starea inițială pentru 17.5-Z6 (o parte a migrării există deja)."
        if _plan_z28(plan):
            from core import migrare_17_5_z28 as m28
            if ev["drift"] or ev["schema"] != m28.toate_lipsurile():
                return "refuz", "Schema publică nu este în starea inițială pentru 17.5-Z28 (o parte a migrării există deja)."
        if _plan_revocari(plan) and (ev["drift"] or ev["schema"] != ["public.sesiuni_revocate lipsește"]):
            return "refuz", "Derivă independentă sau tabelă publică deja prezentă înainte de migrare."
        if _plan_l2(plan) and (ev["drift"] or ev["schema"] != ["public.%s lipsește" % t for t in _TABELE_L2]):
            return "refuz", "Schema publică nu este în starea inițială pentru 17.5-L2 (o parte a migrării există deja)."
        if k1 and ev["randuri"]:
            return "refuz", "registrul are deja un rând discordant pentru fișierul declarat: %s" % (ev["randuri"],)
        if [x for x in (ev["randuri"] or []) if x[1] == plan.digest]:
            return "refuz", "registrul are deja un rând pentru migrarea declarată"
        return stare, ""
    exacte = [x for x in (ev["randuri"] or []) if x[1] == plan.digest]
    if exacte != [(plan.fisier, plan.digest, "rulata", plan.e)]:
        return "refuz", "registrul nu are rândul exact (fișier, amprentă, rulata, E): %s" % (exacte or "niciun rând")
    if ev["schema"]:
        return "refuz", "schema: %s" % "; ".join(ev["schema"])
    return "pregatit", ""


def verifica_plan(sha, mod, operatie=None, conn=None):
    """`verifica <sha> --publicare | --confirmare <op>` -> (cod, rânduri, dicționar JSON). Fără plan pentru `sha`: codurile 0/1/2 de mai sus
    (la --publicare) sau refuz (la --confirmare). Cu plan: --publicare dă 75 numai pe așteptarea demonstrată (niciodată 0: restartul unei
    operații cu plan îl face numai continuarea); --confirmare dă 0 numai pe «pregatit»."""
    r = _reguli()
    try:
        po = r.plan_pentru_head(RAD) if _git("rev-parse", "HEAD").strip() == sha else None
    except r.Refuz as ex:
        return 1, ["planul migrării declarate e corupt sau discordant: %s" % ex], dict(stare="refuz", motiv=str(ex), plan=True)
    if po is None:
        if mod == "--confirmare":
            return 1, ["nicio operație de migrare deschisă pentru %s" % sha[:8]], dict(stare="refuz", motiv="fara operatie", plan=False)
        cod, linii = verifica(sha, conn)
        return cod, linii, dict(stare=("pregatit" if cod == 0 else "nepregatit"), plan=False)
    plan, o, _d = po
    if mod == "--confirmare" and operatie != o["operatie"]:
        return 1, ["operația %s nu e cea deschisă pentru %s (%s)" % (operatie, sha[:8], o["operatie"])], \
            dict(stare="refuz", motiv="alta operatie", plan=True)
    ev = evalueaza(sha, conn, plan, _d)
    stare, motiv = decizie_plan(ev, plan)
    exacte = [list(x) for x in (ev["randuri"] or []) if x[1] == plan.digest]
    date = dict(stare=stare, motiv=motiv, plan=True, lot=o["lot"], e=sha, operatie=o["operatie"], fisier=plan.fisier,
                rand=(exacte[0] if len(exacte) == 1 else None))
    linii = [] if ev["lipsa"] is None else _linii_verificare(ev)[1]
    if stare == "necunoscut":
        return 2, linii + ["NU SE POATE ȘTI: %s" % motiv], date
    if stare == "asteapta_migrare":
        return (75 if mod == "--publicare" else 1), linii + [
            "AȘTEAPTĂ MIGRAREA %s pe %s — operația %s: %s nerulată (acord semnat, backup, apoi ruleaza --productie)" % (
                o["lot"], sha, o["operatie"], plan.fisier)], date
    if stare == "pregatit" and mod == "--confirmare":
        return 0, linii, date
    if stare == "pregatit":
        return 1, linii + ["migrarea declarată e deja rulată: restartul îl face numai sh scripts/publica_lot.sh --confirma-migrare %s %s"
                           % (o["lot"], sha)], date
    return 1, linii + ["REFUZ: %s" % motiv], date


def _env_productie():
    from core import mediu_test as _m
    url = _m.dsn_productie()
    if not url:
        raise SystemExit("nu se găsește DATABASE_URL în %s" % _m.CALE_DB_ENV)
    os.environ["DATABASE_URL"] = url
    _ev("acces_scriere", baza=_m.desface_dsn(url)["dbname"])


def _cu_registrul(scrie):
    from core import db
    db.init_pool()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            scrie(cur)
        conn.commit()


def _reporneste_daca_e_cazul(productie):
    """[16.1-C3, pct.7] Restartul amânat de o migrare îl face numai scripts/publica_prod.sh (cere PASS pentru HEAD, verifică migrările, publică statica ÎNAINTEA restartului, apoi
    restartul și four-way-ul; își scrie singur sentinelele)."""
    if not (productie and os.path.exists(SENTINELA)):
        return
    r = subprocess.run(["sh", os.path.join(RAD, "scripts", "publica_prod.sh")], capture_output=True, text=True, cwd=RAD)
    print((r.stdout + r.stderr).strip())


def refuz_fara_pass(log=None, main="main"):
    """[16.1-C3, pct.7] None dacă `log` (implicit <git-common-dir>/publica_verdicte.log) are `PASS <sha>` pentru commitul curent al lui `main`; altfel motivul refuzului."""
    sha = _git("rev-parse", main).strip()
    if log is None:
        log = os.path.join(_git("rev-parse", "--path-format=absolute", "--git-common-dir").strip(), "publica_verdicte.log")
    try:
        ok = any(ln.startswith("PASS %s " % sha) for ln in open(log, encoding="utf-8"))
    except OSError:
        ok = False
    return None if ok else "REFUZ: fără verdictul PASS al lui scripts/publica_lot.py pentru commitul curent al lui %s (%s) în %s; nimic nu se scrie pe producție" % (main, sha[:8], log)


def _ev(nume, **date):
    """[17.5-P0] Rândul de eveniment al rulatorului: o linie JSON pe ieșire (calibrarea o citează exact; fără secrete)."""
    print(json.dumps(dict(eveniment=nume, pid=os.getpid(), **date), ensure_ascii=False, sort_keys=True), flush=True)


def _git_bytes(*args):
    return subprocess.run(("git",) + args, cwd=RAD, capture_output=True, check=True).stdout


def _declarat_la_head(head):
    """Fișierul migrării declarate de lotul al cărui PASS numește HEAD (din obiectele Git ale lui HEAD); None = niciunul."""
    log = PASS_LOG or os.path.join(_git("rev-parse", "--path-format=absolute", "--git-common-dir").strip(), "publica_verdicte.log")
    loturi = []
    try:
        for ln in open(log, encoding="utf-8"):
            c = ln.split()
            if len(c) >= 3 and c[0] == "PASS" and c[1] == head:
                loturi.append(c[2])
    except OSError:
        return None
    if not loturi:
        return None
    r = _reguli()
    try:
        d = r.declaratie(RAD, head, loturi[-1])
    except r.Refuz:
        return "?"
    return d["fisier"] if d else None


def garda_productie(cmd, rest):
    """[17.5-P0, C.5] Garda oricărei scrieri `--productie`, ÎNAINTEA mediului bazei (`_env_productie`), a registrului, a oricărui DDL sau runpy:
    depozitul principal pe `main`, HEAD = main = origin/main (versiunea țintă), cod urmărit nemodificat; `ruleaza`/`marcheaza`/`backup-inainte`
    cer un fișier regulat cu aceiași octeți ca în versiunea țintă, `baza` cere SHA-ul țintă complet din istoria lui main. O migrare declarată
    drept necesară nu se marchează și nu intră în baza registrului; un plan corupt, discordant sau fără operație e refuz. -> motivul sau None."""
    try:
        comun_ = _git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()
        if os.path.realpath(comun_) != os.path.realpath(os.path.join(RAD, ".git")):
            return "REFUZ: scrierea pe producție se face numai din depozitul principal, nu dintr-un worktree (%s)" % comun_
        if _git("symbolic-ref", "--short", "HEAD").strip() != "main":
            return "REFUZ: scrierea pe producție se face numai de pe main"
        head = _git("rev-parse", "HEAD").strip()
        for ref in ("refs/heads/main", "refs/remotes/origin/main"):
            if _git("rev-parse", ref).strip() != head:
                return "REFUZ: %s diferă de HEAD %s: versiunea țintă nu e publicată" % (ref, head[:8])
        if _git("diff", "--name-only", "HEAD", "--").strip():
            return "REFUZ: cod local diferit de versiunea țintă %s (fișiere urmărite modificate)" % head[:8]
        if _git("ls-files", "--others", "--exclude-standard", "--", "core", "scripts").strip():
            return "REFUZ: fișiere neurmărite în core/ sau scripts/ pot schimba ce rulează"
    except (subprocess.CalledProcessError, OSError) as e:
        return "REFUZ: identitatea Git a versiunii țintă nu se poate citi: %s" % str(e).split("\n")[0]
    if cmd in ("ruleaza", "marcheaza", "backup-inainte"):
        if not rest or not _RE_FISIER.match(rest[0]):
            return "REFUZ: lipsește fișierul migrării (core/migrare_<nume>.py)"
        plin = os.path.join(RAD, rest[0])
        if os.path.islink(plin) or not os.path.isfile(plin):
            return "REFUZ: %s nu e un fișier regulat în versiunea țintă %s" % (rest[0], head[:8])
        if not _git("ls-tree", head, "--", rest[0]).startswith(("100644 blob ", "100755 blob ")):
            return "REFUZ: %s nu există în versiunea țintă %s" % (rest[0], head[:8])
        with open(plin, "rb") as f:
            if f.read() != _git_bytes("show", "%s:%s" % (head, rest[0])):
                return "REFUZ: %s de pe disc diferă de versiunea țintă %s" % (rest[0], head[:8])
    elif cmd == "baza":
        if not rest or not re.fullmatch(r"[0-9a-f]{40}", rest[0]):
            return "REFUZ: baza registrului cere SHA-ul țintă complet"
        if subprocess.run(["git", "merge-base", "--is-ancestor", rest[0], head], cwd=RAD, capture_output=True).returncode:
            return "REFUZ: SHA-ul țintă %s nu e în istoria lui main" % rest[0][:8]
    else:
        return "REFUZ: comanda %s nu scrie pe producție" % cmd
    r = _reguli()
    try:
        po = r.plan_pentru_head(RAD)
    except (r.Refuz, OSError) as ex:
        return "REFUZ: planul migrării declarate e corupt sau discordant: %s" % ex
    declarat = _declarat_la_head(head)
    if po is None:
        if declarat == "?":
            return "REFUZ: declarația migrării lotului e coruptă"
        if declarat and cmd != "baza" and rest[0] == declarat:
            return ("REFUZ: %s e declarată de lot, dar operația publicării lipsește: se rulează numai pe operația deschisă de "
                    "scripts/publica_lot.sh" % declarat)
        if cmd == "backup-inainte":
            return "REFUZ: nicio operație de migrare deschisă pentru %s" % head[:8]
        return None
    plan = po[0]
    if cmd == "baza":
        return "REFUZ: baza registrului nu se scrie cât e deschisă operația migrării declarate %s" % plan.fisier
    if cmd == "marcheaza" and rest[0] == plan.fisier:
        return "REFUZ: %s e declarată drept necesară: marcarea nu satisface obligația de rulare" % plan.fisier
    if cmd == "backup-inainte" and rest[0] != plan.fisier:
        return "REFUZ: operația deschisă e a migrării %s" % plan.fisier
    return None


# ---------- [17.5-P0, B4] backupul manual al bazei, decis de Costin: adaptorul care corelează serviciul, jurnalul PID 1, backup.log și arhiva ----------
BACKUP_DIR = "/var/backups/iconta"
BACKUP_LOG = os.path.join(BACKUP_DIR, "backup.log")
BACKUP_UNITATE = "iconta-backup.service"
BACKUP_PROPRIETAR = "postgres"
_MSG_PORNIT = "7d4958e842da4a758f6c1cdc7b36dcc5"    # systemd: «Starting <unit>…» (JOB_TYPE=start)
_MSG_INCHEIAT = "39f53479d3a045ac8e11786248231fbf"  # systemd: «Finished <unit>» (JOB_RESULT=done)
_RE_DUMP = re.compile(r"^iconta_v2_\d{8}_\d{6}\.dump$")


def _proprietar_backup():
    """`postgres`; numai în spațiul privat de calibrare (HOME=/lab/home, fără utilizatorul postgres în /etc/passwd) proprietarul e cel al
    calibrării, numit în ICONTA_PROBA_BACKUP_PROPRIETAR (limită declarată a calibrării)."""
    if os.environ.get("HOME") == "/lab/home" and os.path.isdir("/lab/work/dubluri") and os.environ.get("ICONTA_PROBA_BACKUP_PROPRIETAR"):
        return os.environ["ICONTA_PROBA_BACKUP_PROPRIETAR"]
    return BACKUP_PROPRIETAR


def _arata_unitatea():
    p = subprocess.run(["systemctl", "show", BACKUP_UNITATE, "-p", "InvocationID", "-p", "ExecMainStatus", "-p", "Result", "-p",
                        "ActiveState", "-p", "ExecMainStartTimestamp", "-p", "ExecMainExitTimestamp"],
                       capture_output=True, text=True, timeout=30)
    if p.returncode:
        raise SystemExit("REFUZ: systemctl show %s a eșuat: %s" % (BACKUP_UNITATE, p.stderr.strip()[:200]))
    return dict(ln.split("=", 1) for ln in p.stdout.splitlines() if "=" in ln), p.stdout


def _arhive():
    return sorted(n for n in os.listdir(BACKUP_DIR) if _RE_DUMP.match(n))


def backup_inainte(d):
    """Înaintea comenzii manuale a lui Costin: InvocationID anterior, identitatea și cursorul lui backup.log, inventarul arhivelor (B4 pct.9)."""
    r = _reguli()
    if (d / "backup_inainte.json").exists():
        print("[migrari] starea dinaintea backupului e deja păstrată în %s" % d)
        return 0
    props, brut = _arata_unitatea()
    st = os.stat(BACKUP_LOG)
    date = dict(versiune=1, invocatie_anterioara=props.get("InvocationID", ""), log_dev=st.st_dev, log_ino=st.st_ino,
                log_cursor=st.st_size, inventar=_arhive(), la_ns=time.time_ns())
    r.scrie_atomic(d / "backup_inainte_show.txt", brut.encode())
    if not r.scrie_exclusiv(d / "backup_inainte.json", r.canon(date)):
        raise SystemExit("REFUZ: starea dinaintea backupului s-a scris concurent")
    _ev("backup_inainte", invocatie_anterioara=date["invocatie_anterioara"], cursor=date["log_cursor"])
    print("[migrari] Costin pornește acum, interactiv: sudo systemctl start %s ; apoi: ./venv/bin/python -m core.migrari_registru "
          "ruleaza --productie <fișier>" % BACKUP_UNITATE)
    return 0


def _ora_arhivei(antet):
    m = re.search(r"^;\s*Archive created at (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", antet, re.M)
    if not m:
        return None
    return int(time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")))


def backup_confirmat(d, plan, o, acord_ns):
    """Backupul aferent operației, corelat din serviciu, jurnalul PID 1, rândul unic «backup LOCAL OK» și arhivă (B4 pct.8–9); -> Backup.
    La recuperare se citește recipisa aceleiași operații (backup.json)."""
    import pwd
    import stat as _stat
    r = _reguli()
    import canal_migrare as canal
    if (d / "backup.json").exists():
        b = r.json_strict((d / "backup.json").read_bytes())
        return r.Backup(plan.e, "iconta_v2", BACKUP_UNITATE, b["invocatie"], True, b["sfarsit_ns"], b["sha256"]), b
    try:
        pre = r.json_strict((d / "backup_inainte.json").read_bytes())
    except FileNotFoundError:
        raise SystemExit("REFUZ: lipsește starea dinaintea backupului (python -m core.migrari_registru backup-inainte --productie %s)"
                         % plan.fisier)
    props, brut1 = _arata_unitatea()
    if props.get("ActiveState") in ("activating", "deactivating", "reloading"):
        raise SystemExit("REFUZ: backupul e încă în lucru (%s)" % props.get("ActiveState"))
    inv = props.get("InvocationID", "")
    if not re.fullmatch(r"[0-9a-f]{32}", inv) or inv == pre["invocatie_anterioara"]:
        raise SystemExit("REFUZ: Invocatie veche sau inlocuita: serviciul de backup nu are o invocație nouă după starea păstrată")
    j = subprocess.run(["journalctl", "-o", "json", "--no-pager", "_PID=1", "UNIT=" + BACKUP_UNITATE, "INVOCATION_ID=" + inv],
                       capture_output=True, text=True, timeout=60)
    intrari = []
    for ln in j.stdout.splitlines():
        try:
            intrari.append(json.loads(ln))
        except ValueError:
            pass
    pornit = [x for x in intrari if x.get("MESSAGE_ID") == _MSG_PORNIT and x.get("JOB_TYPE") == "start"]
    incheiat = [x for x in intrari if x.get("MESSAGE_ID") == _MSG_INCHEIAT and x.get("JOB_TYPE") == "start" and x.get("JOB_RESULT") == "done"]
    if j.returncode or len(pornit) != 1 or len(incheiat) != 1:
        raise SystemExit("REFUZ: jurnalul PID 1 nu are o singură pereche Starting/Finished pentru invocația %s" % inv)
    inv_jurnal = pornit[0].get("INVOCATION_ID", "")
    if incheiat[0].get("INVOCATION_ID") != inv_jurnal:
        raise SystemExit("REFUZ: perechea Starting/Finished are invocații diferite")
    inceput_ns, sfarsit_ns = int(pornit[0]["__REALTIME_TIMESTAMP"]) * 1000, int(incheiat[0]["__REALTIME_TIMESTAMP"]) * 1000
    with open(BACKUP_LOG, "rb") as f:
        st = os.fstat(f.fileno())
        if (st.st_dev, st.st_ino) != (pre["log_dev"], pre["log_ino"]) or st.st_size < pre["log_cursor"]:
            raise SystemExit("REFUZ: backup.log s-a rotit sau s-a trunchiat între citiri: asocierea nu e univocă")
        f.seek(pre["log_cursor"])
        noi = f.read()
    props2, brut2 = _arata_unitatea()
    linii = noi.decode("utf-8", errors="replace").splitlines()
    try:
        cale = canal.cale_backup_manual(pre["invocatie_anterioara"], inv, props2.get("InvocationID", ""), inceput_ns, sfarsit_ns, linii)
    except ValueError as ex:
        raise SystemExit("REFUZ: %s" % ex)
    try:
        lst = os.lstat(cale)
    except OSError:
        raise SystemExit("REFUZ: arhiva %s lipsește" % cale)
    proprietar = _proprietar_backup()
    try:
        nume_prop = pwd.getpwuid(lst.st_uid).pw_name
    except KeyError:
        nume_prop = str(lst.st_uid)
    if not _stat.S_ISREG(lst.st_mode) or os.path.dirname(cale) != BACKUP_DIR or nume_prop != proprietar or lst.st_size <= 0:
        raise SystemExit("REFUZ: arhiva %s nu e un fișier regulat nou al lui %s sub %s" % (cale, proprietar, BACKUP_DIR))
    noi_arhive = [os.path.join(BACKUP_DIR, n) for n in _arhive() if n not in pre["inventar"]]
    pg = subprocess.run(["pg_restore", "-l", cale], capture_output=True, text=True, timeout=120)
    antet = "\n".join(ln for ln in pg.stdout.splitlines() if ln.startswith(";"))
    m = re.search(r"^;\s*dbname: (\S+)\s*$", antet, re.M)
    creata = _ora_arhivei(antet)
    if creata is None or not (inceput_ns // 10**9 - 1 <= creata <= sfarsit_ns // 10**9 + 1):
        raise SystemExit("REFUZ: ora de creare a arhivei nu e în fereastra invocației")
    h = hashlib.sha256()
    with open(cale, "rb") as f:
        for bucata in iter(lambda: f.read(1 << 20), b""):
            h.update(bucata)
    info = dict(serviciu=BACKUP_UNITATE, rc=int(props.get("ExecMainStatus", "-1") or -1) if props.get("Result") == "success" else -1,
                baza=(m.group(1) if m else None), e=plan.e, invocatie=inv, invocatie_jurnal=inv_jurnal, inceput_ns=inceput_ns,
                sfarsit_ns=sfarsit_ns, cale=cale, cale_invocatie=cale, arhive_noi=noi_arhive, pg_restore_l_rc=pg.returncode,
                db_antet=(m.group(1) if m else None), sha256=h.hexdigest(), octeti=lst.st_size)
    try:
        digest = canal.coroboreaza_backup(info, plan.e, o["deschisa_ns"], acord_ns, time.time_ns())
    except (ValueError, KeyError) as ex:
        raise SystemExit("REFUZ: backup neconfirmat: %s" % ex)
    for nume, text in (("backup_show_dupa.txt", brut1 + "---\n" + brut2), ("backup_jurnal_pid1.json", j.stdout),
                       ("backup_log_nou.txt", noi.decode("utf-8", errors="replace")), ("backup_antet.txt", antet)):
        r.scrie_atomic(d / nume, text.encode())
    b = dict(versiune=1, invocatie=inv, inceput_ns=inceput_ns, sfarsit_ns=sfarsit_ns, cale=cale, sha256=digest, octeti=lst.st_size)
    if not r.scrie_exclusiv(d / "backup.json", r.canon(b)):
        raise SystemExit("REFUZ: recipisa backupului s-a scris concurent")
    return r.Backup(plan.e, "iconta_v2", BACKUP_UNITATE, inv, True, sfarsit_ns, digest), b


def _rand_exact(plan, d=None):
    """Rândul registrului pentru perechea declarată, citit sub ROLLBACK (None = niciunul; baza de neatins = SystemExit)."""
    ev = evalueaza(plan.e, None, plan, d)
    if ev["lipsa"] is None:
        raise SystemExit("NU SE POATE ȘTI starea registrului: %s" % ev["motiv"])
    exacte = [x for x in ev["randuri"] if x[1] == plan.digest]
    return exacte, ev


def ruleaza_declarata(cale):
    """[17.5-P0, C.5–C.7] Rulatorul migrării declarate, sub lacătul publicării: identitatea E (verifica_git), acordul semnat al lui Costin
    (canal_migrare.verifica_acord), backupul operației, starea «asteapta_migrare» recitită, apoi DDL și rândul (fișier, amprentă, rulata,
    E complet). Starea durabilă se scrie înainte de DDL; o rulare cu rezultat necunoscut nu se repetă (reconciliere). NU repornește:
    singurul restart e `sh scripts/publica_lot.sh --confirma-migrare <lot> <E>`."""
    r = _reguli()
    import canal_migrare as canal
    import datetime as _dt
    head = _git("rev-parse", "HEAD").strip()
    _ev("intrare", argv=sys.argv[:1] + ["ruleaza", "--productie", cale])
    with r.lacat(r.comun(RAD), "ruleaza %s e=%s" % (cale, head)):
        plan, o, d = r.operatie_curenta(RAD, head)
        op = o["operatie"]
        try:
            r.verifica_git(RAD, plan, o["baza"])
        except (r.Refuz, OSError, subprocess.CalledProcessError) as ex:
            raise SystemExit("REFUZ: identitatea versiunii țintă: %s" % ex)
        if r.are_stadiu(d, "rulata"):
            print("[migrari] %s e deja rulată în operația %s; continuă: sh scripts/publica_lot.sh --confirma-migrare %s %s"
                  % (cale, op, plan.lot, plan.e))
            return 0
        if r.are_stadiu(d, "ddl_inceput"):
            _env_productie()
            exacte, ev = _rand_exact(plan, d)
            if exacte == [(plan.fisier, plan.digest, "rulata", plan.e)]:
                r.adauga_stadiu(d, "rulata", recuperat="registru")
                print("[migrari] rândul registrului există; continuă: sh scripts/publica_lot.sh --confirma-migrare %s %s" % (plan.lot, plan.e))
                return 0
            r.adauga_stadiu(d, "reconciliere", motiv="DDL început fără rând de registru", schema="; ".join(ev["schema"] or []) or "la zi")
            _ev("reconciliere", operatie=op, registru=[list(x) for x in exacte], schema=ev["schema"])
            print("[migrari] RECONCILIERE: DDL-ul operației %s a început, dar registrul nu are rândul exact; rezultatul e necunoscut. Nu se "
                  "reexecută și nu se scrie rândul: decizia o ia omul pe dovezile din %s" % (op, d))
            return 3
        if not r.are_stadiu(d, "asteapta_migrare"):
            raise SystemExit("REFUZ: operația %s nu e în așteptarea migrării" % op)
        try:
            raw = (d / "aprobare.json").read_bytes()
            sig = (d / "aprobare.json.sig").read_bytes()
        except OSError:
            raise SystemExit("REFUZ: lipsește acordul semnat al lui Costin în %s (aprobare.json, aprobare.json.sig)" % d)
        inceput = _dt.datetime.fromtimestamp(o["deschisa_ns"] / 1e9, _dt.timezone.utc)
        try:
            sha_acord, emis = canal.verifica_acord(RAD, o["baza"], raw, sig, plan, op, inceput, _dt.datetime.now(_dt.timezone.utc))
        except (ValueError, OSError, subprocess.CalledProcessError) as ex:
            raise SystemExit("REFUZ: acordul nu e valid pentru această operație: %s" % ex)
        acord_ns = int(emis.timestamp()) * 10**9
        _ev("acord", operatie=op, sha256_acord=sha_acord, emis_la=emis.isoformat())
        if not r.are_stadiu(d, "acord_verificat"):
            r.adauga_stadiu(d, "acord_verificat", sha256=sha_acord)
        backup, b = backup_confirmat(d, plan, o, acord_ns)
        try:
            r.permite_ddl(plan, (plan.lot, plan.e, plan.fisier, plan.digest), backup, max(o["deschisa_ns"], acord_ns), time.time_ns())
        except r.Refuz as ex:
            raise SystemExit("REFUZ: %s" % ex)
        _ev("backup", operatie=op, invocatie=backup.invocatie, cale=b["cale"], sha256=backup.digest)
        if not r.are_stadiu(d, "backup_confirmat"):
            r.adauga_stadiu(d, "backup_confirmat", sha256=backup.digest)
        _env_productie()
        exacte, ev = _rand_exact(plan, d)
        stare, motiv = decizie_plan(ev, plan)
        if stare != "asteapta_migrare":
            r.adauga_stadiu(d, "refuz_rulator", motiv=motiv or stare)
            raise SystemExit("REFUZ: starea bazei nu e așteptarea migrării declarate: %s" % (motiv or stare))
        inainte = []
        _cu_registrul(lambda cur: inainte.extend(inainte_nerulate(cur, cale)))
        if inainte:
            raise SystemExit("REFUZ: %s se rulează după %s, nerulată încă" % (cale, ", ".join(inainte)))
        init = None
        if _plan_z12(plan):   # [17.5-Z12] conectorul: contextul verificat se injectează numai după gărzile de mai sus
            try:
                init = {"context_z1": _context_z12(plan, o, d)}
            except (ValueError, OSError, r.Refuz) as ex:
                r.adauga_stadiu(d, "refuz_rulator", motiv=str(ex))
                raise SystemExit("REFUZ: %s" % ex)
        r.adauga_stadiu(d, "ddl_inceput")
        _ev("scriere_db", operatie=op, fisier=cale)
        import runpy
        sys.argv = [cale]
        runpy.run_path(os.path.join(RAD, cale), init_globals=init, run_name="__main__")   # o excepție oprește aici: nimic scris în registru
        r.punct_proba("dupa_ddl")
        _cu_registrul(lambda cur: inregistreaza(cur, cale, plan.digest, "rulata", plan.e))
        _ev("registru", operatie=op, fisier=cale, amprenta=plan.digest, fel="rulata", commit=plan.e)
        r.punct_proba("dupa_registru")
        if _plan_z12(plan):
            ret = _chitanta_z12(plan, o, d)
            _ev("chitanta", operatie=op, facturi=sum(map(len, ret.values())), scheme=len(ret))
        r.adauga_stadiu(d, "rulata")
        print("[migrari] registrul migrărilor: %s rulată (amprenta %s, E %s). Restartul îl face numai: sh scripts/publica_lot.sh "
              "--confirma-migrare %s %s" % (cale, plan.digest[:12], plan.e, plan.lot, plan.e))
        return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    productie = "--productie" in rest
    rest = [x for x in rest if x != "--productie"]
    if cmd == "proba-z12" and len(rest) == 2 and not productie:
        return proba_z12(rest[0], rest[1])
    if cmd == "verifica":
        if len(rest) >= 2 and rest[1] in ("--publicare", "--confirmare"):
            cod, linii, date = verifica_plan(rest[0], rest[1], rest[2] if len(rest) > 2 else None)
            for ln in linii:
                print(ln)
            print(json.dumps(dict(eveniment="schema", cod=cod, **date), ensure_ascii=False, sort_keys=True))
            return cod
        cod, linii = verifica(rest[0])
        for ln in linii:
            print(ln)
        return cod
    if productie:
        motiv = refuz_fara_pass(PASS_LOG)
        if motiv:
            print(motiv)
            return 1
        motiv = garda_productie(cmd, rest)   # [17.5-P0] înaintea mediului bazei, a registrului, a oricărui DDL sau runpy
        if motiv:
            print(motiv)
            return 1
        if cmd in ("ruleaza", "backup-inainte"):
            po = _reguli().plan_pentru_head(RAD)
            if po is not None and rest[0] == po[0].fisier:
                if cmd == "backup-inainte":
                    with _reguli().lacat(_reguli().comun(RAD), "backup-inainte"):
                        return backup_inainte(_reguli().operatie_curenta(RAD, po[1]["e"])[2])
                return ruleaza_declarata(rest[0])
        _env_productie()
    elif cmd == "backup-inainte":
        print("backup-inainte se folosește numai cu --productie")
        return 2
    # [17.5-U756, AC810] SHA-ul COMPLET al commitului în orice rând nou (rulata, marcata), pe orice bază: confirmarea compară cu SHA-ul complet
    # (scripts/reguli_publicare_migrare.py), iar prefixul scurt nu leagă rândul de operație (înainte: complet numai pentru repetiția K56 pe copie).
    commit = _git("rev-parse", "--verify", "HEAD^{commit}").strip()
    if cmd == "baza":
        migrari = migrari_la_commit(rest[0])
        _cu_registrul(lambda cur: [inregistreaza(cur, f, a, "baza", rest[0][:8], "baza registrului 09.10.2026: rulată înainte "
                                                 "de registru, fără dovadă") for f, a in migrari.items()])
        print("baza registrului: %d migrări din %s" % (len(migrari), rest[0][:8]))
        return 0
    if cmd in ("ruleaza", "marcheaza"):
        cale = rest[0]
        text = open(os.path.join(RAD, cale), encoding="utf-8").read()
        if not e_migrare(cale, text):
            raise SystemExit("%s nu e o migrare (core/migrare_<nume>.py cu bloc __main__)" % cale)
        if cmd == "ruleaza":
            # [lotul 11, comanda Costin 11.2 pct.2 — 409] pe PRODUCȚIE o migrare cu aceeași amprentă nu se rulează a doua oară: reparația
            # pe datele F1 s-a aplicat de două ori (lotul 9 și lotul 10), fiindcă nimic nu refuza o rulare repetată. Pe baza de TEST rularea
            # repetată rămâne admisă (plasa și subagenții refac schemele).
            if productie:
                deja = []
                _cu_registrul(lambda cur: deja.extend([] if nerulate(cur, {cale: amprenta(text)}) else [cale]))
                if deja:
                    raise SystemExit("%s (amprenta %s) e deja rulată pe producție — o a doua rulare a aceleiași migrări nu se face "
                                     "(reparația 409 aplicată de două ori, lotul 11)." % (cale, amprenta(text)[:12]))
            inainte = []
            _cu_registrul(lambda cur: inainte.extend(inainte_nerulate(cur, cale)))
            if inainte:
                raise SystemExit("%s se rulează după %s, nerulată încă pe această bază — rulează întâi: %s" % (
                    cale, ", ".join(inainte), "; ".join("python -m core.migrari_registru ruleaza%s %s" % (
                        " --productie" if productie else "", f) for f in inainte)))
            import runpy
            sys.argv = [cale]
            runpy.run_path(os.path.join(RAD, cale), run_name="__main__")   # o excepție oprește aici: nimic scris în registru
            _cu_registrul(lambda cur: inregistreaza(cur, cale, amprenta(text), "rulata", commit))
            print("registrul migrărilor: %s rulată (amprenta %s)" % (cale, amprenta(text)[:12]))
        else:
            if len(rest) < 2 or not rest[1].strip():
                raise SystemExit("marcarea fără rulare cere motivul (de ce schimbarea nu cere rulare)")
            _cu_registrul(lambda cur: inregistreaza(cur, cale, amprenta(text), "marcata", commit, rest[1].strip()))
            print("registrul migrărilor: %s marcată fără rulare — %s" % (cale, rest[1].strip()))
        _reporneste_daca_e_cazul(productie)
        return 0
    print("comandă necunoscută: %s" % cmd)
    return 2


if __name__ == "__main__":
    sys.path.insert(0, RAD)
    sys.exit(main(sys.argv[1:]))
