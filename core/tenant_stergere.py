# -*- coding: utf-8 -*-
"""core/tenant_stergere.py — R72: o firmă adăugată din greșeală se scoate; una cu evidență, nu.

DE UNDE VINE. Două firme `PROBA PORTAL SRL` create din greșeală pe 26.08.2026 au rămas în
portofoliu fiindcă **nu exista nicio cale de a scoate o firmă**. `DELETE /tenants/{id}` nu exista;
singura ștergere din aplicație era `core/gdpr_sterge.py`, care ia un **cabinet întreg**. Iar
duplicatul a costat în aceeași zi: Costin a citit *„Niciun cont de client încă"* pe firma greșită
și l-a raportat ca afirmație falsă de prag 1. Ecranul spunea adevărul; **două firme cu același
nume au făcut un ecran corect să se citească drept fals**.

CELE DOUĂ DECIZII, ale lui Costin (27.08.2026), și ele sunt structura modulului:

  (2) **Ce înseamnă «are evidență»** — cel puțin un rând în `declaratii_depuse`, în
      `declaratii_coada`, SAU orice **document emis** din schema firmei. Motivul lui:
      *„ce s-a produs pentru cineva din afară nu se poate șterge fără să rupă un lanț."*
      O firmă cu evidență **nu se șterge — se dezactivează** (`tenants.activ`).

  (1) **Ce se curăță** — **toate cele 13** tabele din `public` care poartă `tenant_id`, plus
      schema. Motivul lui: *„cele 10 fără cheie străină sunt exact cele care ar rămâne. A curăța
      doar pe cele cu FK ar însemna să lăsăm în urmă tocmai ce nimic nu leagă."*

  **ORDINEA**, cerută explicit: întâi cele 13 din `public`, **apoi** `DROP SCHEMA`. *„Dacă una
  eșuează, schema rămâne și se poate relua. Invers — cum face `gdpr_sterge` azi — schema dispare
  și rândurile rămân orfane."* Aici totul stă într-o singură tranzacție, deci eșecul dă înapoi
  tot; ordinea rămâne cea cerută, fiindcă e singura care lasă o stare reluabilă dacă tranzacția
  se sparge vreodată în bucăți.

  **ȘI GDPR FOLOSEȘTE ACEEAȘI CALE** — tot decizia lui: *„altfel avem două căi de ștergere care
  se vor rupe separat, iar una din ele e deja ruptă."* `gdpr_sterge` cheamă `sterge(...)` pentru
  fiecare firmă a cabinetului, cu `motiv="gdpr_cabinet"`, și nu-și mai ține propria listă de două
  tabele.

CE ERA RUPT LA CALEA VECHE, măsurat 27.08.2026 pe producție: `gdpr_sterge.executa` atingea **2
din 13** tabele. Iar `anunturi_cabinet` și `solicitari_client` au cheie străină cu **ON DELETE NO
ACTION**: în ziua în care un cabinet ar fi avut un anunț sau o solicitare de client, ștergerea
GDPR **ar fi eșuat cu violare de cheie străină — după** ce `DROP SCHEMA CASCADE` rulase deja pe
firmele lui. Schema dispărută, cabinetul rămas, ștergerea oprită la mijloc. N-a lovit fiindcă
amândouă tabelele au 0 rânduri: **calea n-a fost niciodată exercitată pe un caz cu conținut.**

CE NU FACE, declarat:
  - **nu șterge backup-ul off-site** (dump integral, ștergere selectivă imposibilă) — aceeași
    limită ca la GDPR, scrisă acolo.
  - **nu decide singur dacă o firmă „merită" ștearsă.** Refuză când găsește evidență și **spune
    ce a găsit**; alegerea dintre a dezactiva și a lăsa așa e a omului.
  - **nu repară orfanii deja existenți** (cei 65+2 din R50, ai unor firme dispărute înainte de
    calea asta). Ei n-au tenant, deci nu se pot scoate pe firmă.
"""
from core.db import SchemaInvalida as _SchemaInvalida
import glob
import os
import shutil

import psycopg2.extras as _E

from core import db
from core.common import cate
_RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # rădăcina depozitului, din fișierul însuși (C35)

EFACTURA_ZIP_DIR = os.environ.get("EFACTURA_ZIP_DIR", os.path.join(_RAD, "efactura_zip"))

# ── CE SE CURĂȚĂ ─────────────────────────────────────────────────────────────
# Cele 13 tabele din `public` care poartă `tenant_id`, măsurate 27.08.2026 pe producție.
# NU e o listă scrisă din memorie: `core/test_tenant_stergere.py` o confruntă cu
# `information_schema` la fiecare rulare a suitei. Dacă mâine apare a paisprezecea — cum a
# apărut `schimbari_email` pe 26.08 — testul pică și cere clasificarea ei. Aia e chiar lecția
# din R50: *lista se lungește la fiecare funcționalitate nouă, iar calea de ștergere nu se uita
# la ea.*
TABELE_TENANT = (
    # [17.5-Z4, AC875 / AC876 / AC891] rânduri proprii firmei (migrarea core/migrare_17_5_z4.py): jurnalul închiderilor registrului de
    # încasări și plăți, titularul PFA (CNP-ul lui nu rămâne în nicio urmă păstrată) și avizele certificatelor medicale
    "rip_inchideri",
    "pfa_titulari",
    "cm_avize",
    # Z3: rânduri proprii firmei. Cererile referă fișa prin (tenant_id, exercitiu).
    "audit_cereri",
    "audit_fise",
    "ong_repartizari",
    "productie_legaturi",
    "alerte_control_emise",
    "anunturi_cabinet",
    "audit_log",
    # [lotul 12, 495] Ciornele formularelor începute (factura, salariatul nou, concediul medical), pe utilizator + firmă. SE ȘTERG:
    # sunt formulare nesalvate ale firmei; fără firmă n-au unde se mai deschide (cheia străină le-ar lua oricum, ON DELETE CASCADE —
    # lista le numește, ca garda de mai sus să le vadă clasificate).
    "ciorne_formular",
    "consum_ai",
    "declaratii_coada",
    "declaratii_depuse",
    # [lotul 6, 284, 16.10.2026] Cererile de trimitere în coadă care așteaptă nota explicativă. SE ȘTERG: sunt cereri despre
    # declarațiile firmei; fără firmă nu mai are cine le relua.
    "declaratii_in_asteptare",
    "pachet_povestea",
    # [R43, 06.09.2026] Perechea `ref -> firmă` a linkurilor de plată. SE ȘTERGE: e o cheie de
    # acces către facturile firmei, iar firma nu mai există. Lăsată în urmă, ar fi o referință
    # care trimite către o schemă ștearsă — adică un 500 la prima apăsare, în loc de un 404.
    "plata_referinte",
    "reges_chei",
    "reges_mesaje",
    "schimbari_email",
    "solicitari_client",
    "spv_token",
    # [01.09.2026] Confirmarile constatarilor certe ale supervizorului. SE STERG: sunt decizii ale
    # contabilului DESPRE datele firmei, iar fara firma n-au obiect. Nu intra in `NU_SE_STERG` ca
    # `firme_scoase` — acela e chiar urma stergerii; astea sunt evidenta curenta a firmei.
    "supervizor_confirmari",
    # [P1, 08.09.2026] Rezultatul persistat al supervizorului si contorul lui de versiune.
    # SE STERG odata cu firma: sunt valori DERIVATE despre ea, recalculabile din sursa, fara
    # nicio informatie proprie. Lasate in urma, o firma noua cu acelasi `tenant_id` ar mosteni
    # constatarile alteia — si le-ar arata ca fiind ale ei, cu `calculat_la` din alta viata.
    "supervizor_rezultat",
    # [P2, 08.09.2026] Modelul de citire al portofoliului. SE STERGE odata cu firma: e o
    # valoare DERIVATA despre ea, recalculabila din sursa. Lasat in urma, o firma noua cu
    # acelasi id ar mosteni rezumatele alteia — si le-ar arata ca fiind ale ei.
    "firma_rezumat",
    # [P2-remediere 08.09.2026] Contorul per (firma, tabela) si proiectia `tip_firma`. SE STERG
    # odata cu firma, din acelasi motiv ca `firma_rezumat`: sunt valori DERIVATE despre ea. Lasate
    # in urma, o firma noua cu acelasi `tenant_id` ar mosteni contoare care nu descriu nimic din
    # datele ei — iar rezumatul ei nou ar aparea invalidat din prima clipa, sau, mai rau, curent
    # fata de contoarele altcuiva. `firma_tip` lasat in urma ar arata tipul firmei disparute.
    "firma_sursa_versiune",
    "firma_tip",
    "supervizor_sursa",
    "urme_portal",
    "user_tenants",
)

#: [lotul 11, găsit în plasa e2e din 22.10.2026] Tabelele DERIVATE pe care le scriu triggerele (`firma_rezumat.marcheaza_sursa_publica`
#: ridică `firma_sursa_versiune` la ORICE scriere într-o sursă publică — și la DELETE). Se șterg ULTIMELE: șterse înaintea unei surse
#: (`declaratii_depuse` …), ștergerea sursei recrea contorul unei firme care, în aceeași tranzacție, dispărea -> orfan.
CONTOARE_DERIVATE = ("firma_rezumat", "firma_sursa_versiune", "firma_tip", "supervizor_sursa")


#: [C136, lotul 12] Ce dispare, în cuvintele contabilului: „Scoate firma” și „Firme scoase” arătau „3 × `audit_log`” — numele tabelelor din
#: bază. Fiecare tabelă din `TABELE_TENANT` (și cheile urmei: `tenants`, conturile dezactivate) are aici perechea (singular, plural) dată
#: lui `common.cate`; garda (`core/test_tenant_stergere.py` / `test_lot12_diverse_c136_*`) cere o etichetă pentru fiecare, fără „_”.
ETICHETE_RANDURI = {
    "rip_inchideri": ("închidere sau redeschidere a registrului de încasări și plăți", "închideri și redeschideri ale registrului de încasări și plăți"),
    "pfa_titulari": ("titular al PFA", "titulari ai PFA"),
    "cm_avize": ("aviz al unui certificat medical", "avize ale certificatelor medicale"),
    "consum_ai": ("apel AI facturat", "apeluri AI facturate"),
    "audit_cereri": ("cerere a auditorului", "cereri ale auditorului"),
    "audit_fise": ("fișă de audit", "fișe de audit"),
    "ong_repartizari": ("repartizare pe activități", "repartizări pe activități"),
    "productie_legaturi": ("legătură de cost de producție", "legături de cost de producție"),
    "alerte_control_emise": ("alertă de control fiscal trimisă", "alerte de control fiscal trimise"),
    "anunturi_cabinet": ("anunț al cabinetului", "anunțuri ale cabinetului"),
    "audit_log": ("rând din jurnalul de activitate", "rânduri din jurnalul de activitate"),
    "ciorne_formular": ("ciornă de formular nesalvată", "ciorne de formular nesalvate"),
    "declaratii_coada": ("declarație în coadă", "declarații în coadă"),
    "declaratii_depuse": ("declarație depusă", "declarații depuse"),
    "declaratii_in_asteptare": ("declarație care aștepta nota explicativă", "declarații care așteptau nota explicativă"),
    "pachet_povestea": ("rând din istoricul pachetelor lunare", "rânduri din istoricul pachetelor lunare"),
    "plata_referinte": ("link de plată al facturilor", "linkuri de plată ale facturilor"),
    "reges_chei": ("cheie de acces REGES", "chei de acces REGES"),
    "reges_mesaje": ("mesaj REGES", "mesaje REGES"),
    "schimbari_email": ("schimbare de adresă de email", "schimbări de adresă de email"),
    "solicitari_client": ("solicitare de la client", "solicitări de la client"),
    "spv_token": ("conectare SPV", "conectări SPV"),
    "supervizor_confirmari": ("confirmare a verificărilor", "confirmări ale verificărilor"),
    "supervizor_rezultat": ("rezultat al verificărilor", "rezultate ale verificărilor"),
    "firma_rezumat": ("rezumat al firmei", "rezumate ale firmei"),
    "firma_sursa_versiune": ("contor intern al rezumatului", "contoare interne ale rezumatului"),
    "firma_tip": ("tip de firmă memorat", "tipuri de firmă memorate"),
    "supervizor_sursa": ("contor intern al verificărilor", "contoare interne ale verificărilor"),
    "urme_portal": ("urmă din portalul clientului", "urme din portalul clientului"),
    "user_tenants": ("acces al unui utilizator la firmă", "accese ale utilizatorilor la firmă"),
    # cheile urmei (`sterge` -> `firme_scoase.randuri_sterse`), arătate la „Firme scoase” (rândul firmei, `tenants`, nu: e chiar firma)
    "clienti_dezactivati": ("cont de client dezactivat", "conturi de client dezactivate"),
    "asistenti_dezactivati": ("cont de asistent dezactivat", "conturi de asistent dezactivate"),
}


def ce_dispare(randuri):
    """[C136] {tabelă: n} -> [„3 rânduri din jurnalul de activitate”, …], în ordinea lui `TABELE_TENANT` (apoi cheile urmei), fără cele
    zero. O cheie fără etichetă e o eroare de program (garda o prinde înainte), nu se arată ca nume de tabelă."""
    ordine = list(TABELE_TENANT) + [k for k in ETICHETE_RANDURI if k not in TABELE_TENANT]
    return [cate(randuri[k], *ETICHETE_RANDURI[k]) for k in ordine if randuri.get(k)]


def ordinea_stergerii(tabele):
    """Tabelele în ordinea ștergerii: sursele întâi, contoarele derivate la urmă (`CONTOARE_DERIVATE`)."""
    return [t for t in tabele if t not in CONTOARE_DERIVATE] + [t for t in tabele if t in CONTOARE_DERIVATE]

# Tabele care poartă `tenant_id` și pe care ștergerea NU le atinge — cu motivul lângă fiecare.
# Fără lista asta, garda de mai sus n-ar avea unde pune o excepție legitimă și ar cere ștergerea
# a ceea ce trebuie să supraviețuiască.
NU_SE_STERG = {
    "firme_scoase": "e chiar urma ștergerii — ștearsă odată cu firma, n-ar mai rămâne nimic "
                    "care să spună că firma a existat și cine a scos-o",
}

# ── CE ÎNSEAMNĂ „ARE EVIDENȚĂ" ───────────────────────────────────────────────
# Definiția lui Costin, 27.08.2026. În `public`, cheiate pe `tenant_id`:
# [263, lotul 12] Eticheta e PERECHEA (singular, plural), dată lui `common.cate`: „1 factură”, „3 facturi”, „20 de facturi” — nu
# „1 facturi” (`"%d %s" % (n, plural)`, clasa gardată de `core/test_plural_dupa_numar.py`, tiparul P5 al gărzii).
EVIDENTA_PUBLIC = (
    ("declaratii_depuse", ("declarație depusă", "declarații depuse")),
    ("declaratii_coada", ("declarație în coadă", "declarații în coadă")),
)
# În schema firmei — documente care au ieșit din firmă către cineva:
EVIDENTA_SCHEMA = (
    ("lichidare_etape", ("document de lichidare", "documente de lichidare")),
    ("inregistrari", ("notă contabilă", "note contabile")),
    ("facturi", ("factură", "facturi")),
    ("state_plata", ("stat de plată emis", "state de plată emise")),
    ("artefacte_produse", ("artefact păstrat", "artefacte păstrate")),
    # Ultimele trei nu sunt în enumerarea lui, și le adaug cu motivul: au plecat din firmă la fel
    # de tare ca o factură. O chitanță e la un om; e-Factura și e-Transport sunt deja la ANAF.
    # Adăugarea împinge în direcția PRUDENTĂ: mai multe firme refuzate, niciuna ștearsă din greșeală.
    ("chitante", ("chitanță", "chitanțe")),
    ("efactura_trimiteri", ("trimitere e-Factura către SPV", "trimiteri e-Factura către SPV")),
    ("etransport_trimiteri", ("notificare e-Transport", "notificări e-Transport")),
)

MOTIVE = {
    "scoatere_firma": "firmă scoasă din portofoliu (cere: fără evidență + confirmare pe CUI)",
    "gdpr_cabinet": "ștergerea întregului cabinet (GDPR art. 17) — cuprinde și firmele cu evidență",
}


def _firma(cur, tenant_id, blocheaza=False):
    cur.execute("SELECT id, nume, cui, schema_name, accounting_firm_id, activ "
                "FROM public.tenants WHERE id=%s" + (" FOR UPDATE" if blocheaza else ""),
                (tenant_id,))
    r = cur.fetchone()
    if not r:
        raise ValueError("firmă inexistentă")
    return r


def evidenta(conn, tenant_id, schema=None):
    """Ce a produs firma pentru cineva din afară. -> {are, detalii, motive, nedecis}.

    O TABELĂ LIPSĂ NU SE NUMĂRĂ CA ZERO. Dacă una din tabelele de mai sus nu există în schema
    firmei, funcția întoarce `are=True` cu motivul *«nu pot decide»* — refuzul e direcția sigură.
    Alternativa (zero tăcut) ar face ca o redenumire de tabelă să transforme o firmă cu evidență
    într-una ștearsă fără urmă: exact felul de eșec pe care modulul ăsta există ca să-l oprească.
    """
    detalii, motive, nedecis = {}, [], []
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        f = _firma(cur, tenant_id)
        schema = schema or f["schema_name"]
        for tabel, eticheta in EVIDENTA_PUBLIC:
            cur.execute('SELECT count(*) AS n FROM public."%s" WHERE tenant_id=%%s' % tabel,
                        (tenant_id,))
            n = cur.fetchone()["n"]
            detalii[tabel] = n
            if n:
                motive.append(cate(n, *eticheta))
        if not db.schema_valida(schema):
            raise _SchemaInvalida(schema)
        cur.execute("""SELECT table_name FROM information_schema.tables
                       WHERE table_schema=%s AND table_type='BASE TABLE'""", (schema,))
        are_tabela = {r["table_name"] for r in cur.fetchall()}
        for tabel, eticheta in EVIDENTA_SCHEMA:
            if tabel not in are_tabela:
                nedecis.append(tabel)
                continue
            cur.execute('SELECT count(*) AS n FROM "%s"."%s"' % (schema, tabel))
            n = cur.fetchone()["n"]
            detalii[tabel] = n
            if n:
                motive.append(cate(n, *eticheta))
    if nedecis:
        motive.append("nu se poate decide: în evidența firmei (%s) lipsesc tabelele %s"
                      % (schema, ", ".join(nedecis)))
    return {"are": bool(motive), "detalii": detalii, "motive": motive, "nedecis": nedecis}


def randuri_de_sters(conn, tenant_id):
    """Câte rânduri ar dispărea din fiecare din cele 13 tabele. Numai cele NEGOALE.

    Cerut de **R50 (c)**: *„previzualizarea numără rândurile înainte, ca omul să vadă ce
    dispare."* O ștergere care spune doar «se șterge tot» nu se poate confrunta cu nimic după.
    """
    out = {}
    with conn.cursor() as cur:
        for tabel in TABELE_TENANT:
            cur.execute('SELECT count(*) FROM public."%s" WHERE tenant_id=%%s' % tabel,
                        (tenant_id,))
            n = cur.fetchone()[0]
            if n:
                out[tabel] = n
    return out


def clienti_ramasi_fara_firma(conn, tenant_id):
    """Conturile de CLIENT legate de firma asta și de niciuna alta. [{id, email}]

    DE CE EXISTĂ, măsurat 27.08.2026 înainte de prima apăsare reală: ștergerea firmei ia rândurile
    din `user_tenants`, dar **nu** rândul din `users`. Un cont de client rămas fără nicio firmă e un
    orfan de aceeași speță cu cei din R44/R50 — doar că e un **om**: poate cere în continuare un
    link de logare, intră în portal și nu vede nimic. Clasa era **goală** (0 clienți fără firmă);
    prima ștergere ar fi produs primii doi.

    NU se șterge contul, se **dezactivează**: identitatea unui om nu e proprietatea unei firme
    (chiar lecția din R62), iar `activ=false` oprește magic-link-ul, care e singura ușă a portalului.
    Un cabinetist (`rol != 'client'`) nu intră aici: el ține de cabinet, nu de firmă.
    """
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(
            "SELECT u.id, u.email FROM public.users u "
            "JOIN public.user_tenants ut ON ut.user_id = u.id "
            "WHERE ut.tenant_id = %s AND u.rol = 'client' AND u.activ "
            "  AND NOT EXISTS (SELECT 1 FROM public.user_tenants x "
            "                  WHERE x.user_id = u.id AND x.tenant_id <> %s) "
            "ORDER BY u.id", (tenant_id, tenant_id))
        return [dict(r) for r in cur.fetchall()]


def asistenti_ramasi_fara_firma(conn, tenant_id):
    """Asistenții ACTIVI ai cabinetului (`rol='angajat'`) legați de firma asta și de niciuna alta. [{id, email, nume}]

    [C123, lotul 12] Ștergerea ia rândurile din `user_tenants`, deci un asistent care lucra numai firma asta rămânea activ, fără nicio
    firmă — cont deschis, cu drepturi, pe nimic. Regula „zero firme” a cabinetului (`asistenti_api.aplica_regula_zero_firme`: drepturile
    se golesc, contul se dezactivează, rămâne în istoric) se aplica numai când administratorul scotea firmele din ecranul colegului.
    Acum se aplică pe orice drum care rupe legătura (`sterge`, deci și GDPR, care trece pe aici). Contul NU se șterge: îl reactivează
    administratorul din Asistenți, cu firmele și drepturile alese din nou. Administratorul (`admin_firma`) nu intră aici: regula îl
    lasă activ, iar ștergerea nu-i atinge contul."""
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        cur.execute(
            "SELECT u.id, u.email, NULLIF(trim(concat_ws(' ', u.prenume, u.nume)), '') AS nume FROM public.users u "
            "JOIN public.user_tenants ut ON ut.user_id = u.id "
            "WHERE ut.tenant_id = %s AND u.rol = 'angajat' AND u.activ AND NOT u.este_ai "   # [17.5-Z6, AC927 C2] AI nu intră în regula umană
            "  AND u.accounting_firm_id = (SELECT t.accounting_firm_id FROM public.tenants t WHERE t.id = %s) "
            "  AND NOT EXISTS (SELECT 1 FROM public.user_tenants x "
            "                  WHERE x.user_id = u.id AND x.tenant_id <> %s) "
            "ORDER BY u.id", (tenant_id, tenant_id, tenant_id))
        return [dict(r) for r in cur.fetchall()]


# Ce se COPIAZĂ înainte de ștergere, ca să supraviețuiască. Fiecare intrare: (tabelă, coloane).
# NU e o listă de „tot ce ține de firmă" — sunt exact urmele care spun **cine a primit acces la
# datele firmei și când**, adică evidența cabinetului despre portal. Restul dispare.
URME_DE_PASTRAT = (
    ("urme_portal", "id, actiune, detaliu, autor_id, creat_la"),
    ("schimbari_email", "id, user_id, email_vechi, email_nou, cerut_la, confirmat_la"),
)


def urme_de_pastrat(conn, tenant_id):
    """Urmele portalului ale firmei, ca structură. -> {tabelă: [rânduri]}, fără cheile goale.

    DE CE, cerut de Costin înainte de prima apăsare reală: *„sunt singura dovadă că traseul R62 a
    fost parcurs pe date. Registrul spune ce am făcut; alea arată ce a înregistrat aplicația."*
    Fără copierea asta, cele patru rânduri ale probei din 26.08 ar fi dispărut odată cu firma.
    """
    out = {}
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        for tabel, coloane in URME_DE_PASTRAT:
            cur.execute('SELECT %s FROM public."%s" WHERE tenant_id=%%s ORDER BY id'
                        % (coloane, tabel), (tenant_id,))
            randuri = [{k: (v if not hasattr(v, "isoformat") else v.isoformat())
                        for k, v in dict(r).items()} for r in cur.fetchall()]
            if randuri:
                out[tabel] = randuri
    return out


#: [17.5-G1, AC690] Cele cinci verificări de bază ale scoaterii, spuse întotdeauna cu numărul lor (și zero), înaintea celorlalte verificate.
VERIFICARI_BAZA = ("artefacte_produse", "declaratii_coada", "efactura_trimiteri", "etransport_trimiteri", "state_plata")


def verificari(ev):
    """[17.5-G1, AC690] Ce s-a VERIFICAT (nu numai ce s-a găsit), în cuvintele contabilului: fiecare tabelă din `EVIDENTA_PUBLIC` și
    `EVIDENTA_SCHEMA`, cu numărul ei — cele cinci de bază întâi, inclusiv cu zero. O tabelă lipsă din schema firmei are `numar` None
    („necunoscut”), nu zero: refuzul rămâne (`evidenta` o pune la `nedecis`)."""
    etichete = dict(EVIDENTA_PUBLIC + EVIDENTA_SCHEMA)
    ordine = list(VERIFICARI_BAZA) + [t for t, _e in EVIDENTA_PUBLIC + EVIDENTA_SCHEMA if t not in VERIFICARI_BAZA]
    return [{"cheie": t, "eticheta": etichete[t][1][:1].upper() + etichete[t][1][1:], "baza": t in VERIFICARI_BAZA,
             "numar": None if t in ev["nedecis"] else ev["detalii"].get(t, 0)} for t in ordine]


def previzualizare(conn, tenant_id):
    """Ce se întâmplă dacă se apasă. Se cere ÎNAINTE de ștergere, ca omul să vadă ce pierde."""
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        f = _firma(cur, tenant_id)
    ev = evidenta(conn, tenant_id, f["schema_name"])
    rd = randuri_de_sters(conn, tenant_id)
    return {
        "tenant_id": f["id"], "nume": f["nume"], "cui": f["cui"],
        "schema": f["schema_name"], "activ": f["activ"],
        "se_poate_sterge": not ev["are"],
        "evidenta": ev,
        # CONFIRMAREA E PE **CUI**, NU PE NUME — și motivul e chiar instanța care a produs
        # restanța: cele două firme de probă aveau ACELAȘI nume și CUI-uri diferite. O
        # confirmare pe nume ar fi acceptat ștergerea celeilalte.
        "confirmare_ceruta": f["cui"],
        "tabele_curatate": list(TABELE_TENANT),
        "verificari": verificari(ev),   # [17.5-G1, AC690] ce s-a verificat, cu numărul (și zero), înaintea confirmării
        "curatare": [ETICHETE_RANDURI[t][1] for t in TABELE_TENANT],   # [17.5-G1, AC690] `tabele_curatate`, în cuvintele contabilului
        "randuri_de_sters": rd,   # R50 (c)
        "ce_dispare": ce_dispare(rd),   # [C136] aceleași cifre, în cuvintele contabilului
        "clienti_de_dezactivat": clienti_ramasi_fara_firma(conn, tenant_id),
        "asistenti_de_dezactivat": asistenti_ramasi_fara_firma(conn, tenant_id),   # [C123]
        "urme_de_pastrat": {k: len(v) for k, v in urme_de_pastrat(conn, tenant_id).items()},
    }


def pentru_ecran(p):
    """Numerele și sursele tehnice rămân în răspunsul de audit. Ecranul primește explicațiile lor."""
    return {**{k: p[k] for k in ("nume", "cui", "se_poate_sterge", "confirmare_ceruta", "curatare",
                                  "ce_dispare", "urme_de_pastrat")},
            "evidenta": {"motive": p["evidenta"]["motive"]},
            "verificari": [{k: v[k] for k in ("baza", "eticheta", "numar")} for v in p["verificari"]],
            "clienti_de_dezactivat": [{"email": c["email"]} for c in p["clienti_de_dezactivat"]],
            "asistenti_de_dezactivat": [{k: a.get(k) for k in ("nume", "email")} for a in p["asistenti_de_dezactivat"]]}


def sterge(conn, tenant_id, motiv, sters_de_user_id, confirmare=None):
    """Scoate firma. Nu comite: tranzacția e a apelantului (`db.get_conn`).

    `motiv` trebuie să fie una din `MOTIVE`. `scoatere_firma` cere confirmare pe CUI și refuză
    dacă firma are evidență; `gdpr_cabinet` nu cere niciuna dintre ele, fiindcă acolo dispare
    cabinetul întreg și confirmarea s-a dat pe numele lui.
    """
    if motiv not in MOTIVE:
        raise ValueError("motiv necunoscut: %r (cele două sunt %s)" % (motiv, ", ".join(sorted(MOTIVE))))
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        f = _firma(cur, tenant_id, blocheaza=True)
        schema = f["schema_name"]
        if not db.schema_valida(schema):
            raise _SchemaInvalida(schema)
        if motiv == "scoatere_firma":
            if (confirmare or "").strip() != (f["cui"] or "").strip():
                raise ValueError("confirmare greșită: scrie CUI-ul firmei, exact cum apare în listă")
            ev = evidenta(conn, tenant_id, schema)
            if ev["are"]:
                raise PermissionError(
                    "Firma are evidență și nu se poate șterge: %s. "
                    "O firmă care a produs documente se dezactivează, nu se șterge — "
                    "documentele rămân, firma iese din listă." % "; ".join(ev["motive"]))
        # URMA SE SCRIE ÎNAINTE de ștergeri, cât mai există de unde: numele, CUI-ul și schema
        # dispar odată cu rândul din `tenants`. `firme_scoase` NU e în `TABELE_TENANT` (vezi
        # `NU_SE_STERG`), deci supraviețuiește propriei ștergeri.
        sters = {}
        # ÎNAINTE de a rupe legăturile: cine rămâne fără nicio firmă.
        clienti = clienti_ramasi_fara_firma(conn, tenant_id)
        asistenti = asistenti_ramasi_fara_firma(conn, tenant_id)   # [C123]
        # ȘI ÎNAINTE de a șterge: urmele portalului, copiate ca să supraviețuiască.
        # NUMAI pe `scoatere_firma`. La GDPR nu se copiază nimic — acolo scopul actului e chiar
        # dispariția datelor, iar ele conțin adrese de email. Un log care le-ar păstra ar anula
        # ștergerea pe care o consemnează.
        urme = urme_de_pastrat(conn, tenant_id) if motiv == "scoatere_firma" else {}
        cur.execute(
            "INSERT INTO public.firme_scoase (tenant_id, nume, cui, schema_name, cabinet_id, "
            "motiv, scos_de_user_id, urme_pastrate) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id, scos_la",
            (tenant_id, f["nume"], f["cui"], schema, f["accounting_firm_id"], motiv,
             sters_de_user_id, _E.Json(urme) if urme else None))
        urma = cur.fetchone()
        # 1. cele 13 din `public` — ÎNTÂI, ca schema să rămână dacă vreuna refuză.
        for tabel in ordinea_stergerii(TABELE_TENANT):
            cur.execute('DELETE FROM public."%s" WHERE tenant_id=%%s' % tabel, (tenant_id,))
            sters[tabel] = cur.rowcount
        # 2. schema firmei — APOI.
        cur.execute('DROP SCHEMA IF EXISTS "%s" CASCADE' % schema)
        # 3. rândul firmei — la urmă: cât timp el există, `schema_name` spune ce mai e de curățat.
        cur.execute("DELETE FROM public.tenants WHERE id=%s", (tenant_id,))
        sters["tenants"] = cur.rowcount
        # 4. conturile de client rămase fără nicio firmă: DEZACTIVATE, nu șterse.
        if clienti:
            cur.execute("UPDATE public.users SET activ=false WHERE id=ANY(%s)",
                        ([c["id"] for c in clienti],))
            sters["clienti_dezactivati"] = cur.rowcount
        # 5. [C123] asistenții rămași fără nicio firmă: regula „zero firme” a cabinetului, aceeași cu a ecranului colegului.
        if asistenti:
            from core import asistenti_api as _asist
            for a in asistenti:
                r = _asist.aplica_regula_zero_firme(conn, f["accounting_firm_id"], a["id"])
                if not (r.get("ok") and r.get("dezactivat")):
                    raise RuntimeError("regula „zero firme” nu s-a aplicat asistentului %s: %r" % (a["id"], r))
            sters["asistenti_dezactivati"] = len(asistenti)
        cur.execute("UPDATE public.firme_scoase SET randuri_sterse=%s WHERE id=%s",
                    (_E.Json(sters), urma["id"]))
    return {"tenant_id": tenant_id, "nume": f["nume"], "cui": f["cui"], "schema": schema,
            "motiv": motiv, "randuri_sterse": sters, "urma_id": urma["id"],
            "clienti_dezactivati": clienti,
            "asistenti_dezactivati": asistenti,
            "urme_pastrate": {k: len(v) for k, v in urme.items()},
            "scos_la": str(urma["scos_la"])}


def sterge_fisiere(schema):
    """Fișierele firmei de pe disc. Se cheamă DUPĂ ce tranzacția a fost comisă: un `rmtree` nu
    se dă înapoi, iar o tranzacție întoarsă ar lăsa firma în bază fără bonurile ei."""
    n = 0
    from core.common import dir_bonuri as _dir_bonuri
    d = os.path.join(_dir_bonuri(), schema)
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
        n += 1
    for f in glob.glob(os.path.join(EFACTURA_ZIP_DIR, "%s_*.zip" % schema)):
        try:
            os.remove(f)
            n += 1
        except OSError:
            pass
    return n


def comuta_activ(conn, tenant_id, activ, de_user_id):
    """Dezactivează / reactivează. Jumătatea care lipsea: `tenants.activ` era respectat la
    citire (`auth_api.tenantii_userului` filtrează pe toate trei rolurile) și nu-l scria nimic —
    o coloană cu jumătate de cale, aceeași formă ca `patron_nume` din R66."""
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        f = _firma(cur, tenant_id, blocheaza=True)
        if bool(f["activ"]) == bool(activ):
            return {"tenant_id": tenant_id, "activ": bool(activ), "schimbat": False}
        cur.execute("UPDATE public.tenants SET activ=%s WHERE id=%s", (bool(activ), tenant_id))
        cur.execute(
            "INSERT INTO public.audit_log (user_id, tenant_id, actiune, entitate, entitate_id, detalii) "
            "VALUES (%s,%s,%s,'tenant',%s,%s)",
            (de_user_id, tenant_id, "firma_activata" if activ else "firma_dezactivata",
             str(tenant_id), _E.Json({"nume": f["nume"], "cui": f["cui"]})))
    return {"tenant_id": tenant_id, "nume": f["nume"], "activ": bool(activ), "schimbat": True}
