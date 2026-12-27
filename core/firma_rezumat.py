# -*- coding: utf-8 -*-
"""core/firma_rezumat.py — MODELUL DE CITIRE al portofoliului: un rând per firmă și aspect.

**DE CE EXISTĂ.** P2: *„numărul de interogări pentru o cerere de portofoliu nu crește proporțional cu
numărul de firme"*. Măsurat pe cele cinci rute, la 1000 de firme (curba 100/250/500/1000, creștere
liniară confirmată, ~2,0× la fiecare dublare):

| ruta | interogări | conexiuni | secunde |
|---|---|---|---|
| `migrare/solduri` | 4.000 | 2.001 | 1,24 |
| `migrare/plan-conturi` | 3.000 | 2.001 | 0,98 |
| `migrare/vector` | 3.000 | 2.001 | 1,01 |
| `termene` | 8.000 | 3.001 | 12,88 |
| **`control-fiscal`** | **278.882** | **12.001** | **70,81** |

**CE FACE MODULUL ĂSTA.** Ține, în `public`, câte un rând per (firmă, aspect), cu prospețimea
**derivată** din comparație — niciodată stocată. Citirea întregului portofoliu, pentru toate
aspectele, e **o singură interogare**.

═══════════════════════════════════════════════════════════════════════════════════════════════
 REMEDIEREA P2 (08.09.2026) — ce s-a schimbat față de prima formă, și de ce
═══════════════════════════════════════════════════════════════════════════════════════════════

Prima formă a trecut criteriul de acceptare (interogări constante) și **tot era greșită**, în patru
feluri deodată. Toate patru au aceeași rădăcină: *lista de dependențe a fost SCRISĂ, nu măsurată.*

**(1) UN SINGUR CONTOR PER FIRMĂ → invalidare grosolană.** Toate aspectele atârnau de
`supervizor_sursa.versiune`, un contor per firmă. O factură nouă invalida `tip_firma`. Prețul nu era
doar munca în plus: la 5 minute per tură, o firmă activă putea sta permanent invalidată pe TOATE
aspectele, adică permanent gri pe ecran.
*Acum:* contor per **(firmă, tabel)** în `firma_sursa_versiune`, iar versiunea unui aspect e suma
peste **tabelele lui**. O sursă invalidează exact ce depinde de ea. Citirea rămâne o interogare.

**(2) DEPENDENȚELE ERAU INCOMPLETE — 8 tabele din 27.** `scripts/scan_dependente.py` a măsurat ce
citește fiecare aspect (planul lui PostgreSQL + contoarele de scanare, confruntate). Aspectele
grele nu declarau **niciun** tabel; `control_fiscal` citește 27. Douăzeci de tabele scriau fără să
invalideze nimic — o valoare veche rămânea `curent`, tăcut, la nesfârșit. *Asta nu e supra-invalidare,
e SUB-invalidare, adică exact interdicția pe care modulul o poartă în antet.*
Lista se ține acum în `ASPECTE`, iar `core/test_dependente_masurate.py` o confruntă cu măsurătoarea.

**(3) TIMPUL NU ERA O DEPENDENȚĂ.** `termene` și `control_fiscal` primesc `azi` ca argument: verdictul
lor e „la termen / întârziat" **relativ la ziua de azi**. Un rezultat calculat ieri descrie ieri. Fără
nicio scriere în bază, la miezul nopții el devine fals — și, cum nicio versiune nu se schimbase,
se arăta `curent`. *O valoare care a încetat să fie adevărată fiindcă s-a schimbat ziua e la fel de
veche ca una căreia i s-a schimbat sursa.*
*Acum:* fiecare aspect declară `timp` (`"zi"`, `"luna"` sau `None`), rândul poartă `epoca` pentru
care a fost calculat, iar prospețimea cere **și** potrivirea epocii.

**(4) O EROARE DE CALCUL SE DĂDEA DREPT REZULTAT CURENT.** Calculul care ridica scria un dicționar
`{"eroare": ...}` cu versiunea curentă — deci `stare = curent`, iar apelantul trebuia să-și amintească
să se uite după cheia `eroare`. `/control-fiscal` își amintea; `de_recalculat` nu, deci firma nu mai
era niciodată reîncercată.
*Acum:* `stare_calcul` e o coloană proprie, iar citirea întoarce starea `eroare`, distinctă. Cu
reîncercare și pas crescător (`urmatoarea_incercare`), ca o eroare trecătoare să nu devină definitivă.

**INTERDICȚIA, neschimbată și nerelaxată:** o valoare veche NU se arată ca fiind curentă. Citirea
întoarce `stare ∈ {curent, invalidat, eroare, lipseste}` plus `calculat_la`. *O stare „în recalculare"
declarată e acceptabilă; una veche și tăcută nu e.*

**CE NU REZOLVĂ, declarat.** Modelul mută costul din citire în scriere; nu-l desființează. O firmă
care se schimbă des se recalculează des. Ce se câștigă e că **cererea interactivă nu mai plătește
pentru portofoliu** — plătește o dată, per firmă, per schimbare.
"""
from __future__ import annotations
from core.db import SchemaInvalida as _SchemaInvalida

import json
import os

from core import cron as _cron
from core.common import cate as _cate
from core.cache_declarat import Declaratie as _Dec

CURENT, INVALIDAT, LIPSESTE, EROARE = "curent", "invalidat", "lipseste", "eroare"

#: Stările de calcul stocate. `stare_calcul` NU e prospețimea (aia se derivă) — e ce s-a întâmplat
#: la ultima încercare de a produce valoarea.
CALCUL_OK, CALCUL_EROARE = "ok", "eroare"


def _solduri(conn, schema):
    from core import solduri_api
    r = solduri_api.rezumat(conn)
    return {"are_solduri": r["are_solduri"], "randuri": r["randuri"]}


def _plan_conturi(conn, schema):
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM %s.plan_conturi" % schema)
        return {"conturi": cur.fetchone()[0]}


def _vector(conn, schema):
    """Cheamă `vector_fiscal_api.citeste` — ACEEAȘI funcție pe care o chema ruta.

    Prima formă a acestui aspect făcea o interogare proprie pe `firma_profil` și inventa un câmp
    `complet`; ruta citea `completat`, din altă funcție. *Două definiții ale aceleiași stări sunt
    începutul unei divergențe tăcute* — și e chiar clasa reparată la R94."""
    from core import vector_fiscal_api
    v = vector_fiscal_api.citeste(conn) or {}
    return {"completat": bool(v.get("completat")), "regim_fiscal": v.get("regim_fiscal"),
            "platitor_tva": v.get("platitor_tva"), "tip_decont": v.get("tip_decont"),
            "operatiuni_ic": v.get("operatiuni_ic")}


def _parteneri(conn, schema):
    """[P3 val B] `solduri_parteneri_api.rezumat` — ACEEAȘI funcție pe care o chema ruta.

    Ea cheamă `asigura_tabel(conn)`, adică DDL. Se păstrează: ruta face exact asta azi, iar
    aspectul n-are voie să răspundă altceva decât răspundea ecranul. *DDL-ul e nevinovat câtă
    vreme conexiunea are `search_path` pe schema firmei* — când n-a avut, tabela a aterizat în
    `public` (incidentul din diagnosticul P3, `masuratori/post_p2/p3_searchpath_failure_mode.txt`).
    Lucrătorul deschide `db.get_conn(schema)`, deci o are."""
    from core import solduri_parteneri_api
    r = solduri_parteneri_api.rezumat(conn)
    return {"are_parteneri": r["are_parteneri"], "randuri": r["randuri"]}


def _salariati(conn, schema):
    """[P3 val B] Cheamă `salariati_import_api.rezumat`, ca ruta."""
    from core import salariati_import_api
    r = salariati_import_api.rezumat(conn)
    # [lotul 10, 423 b] și câți salariați au încă date „de verificat” (starea „gata” îi numără)
    return {"are_salariati": r["are_salariati"], "randuri": r["randuri"], "de_verificat": r.get("de_verificat", 0)}


def _asociati(conn, schema):
    """[P3 val B] Cheamă `asociati_import_api.rezumat`, ca ruta."""
    from core import asociati_import_api
    r = asociati_import_api.rezumat(conn)
    return {"are_asociati": r["are_asociati"], "randuri": r["randuri"]}


def _mijloace_fixe(conn, schema):
    """[P3 val B] Cheamă `mijloace_fixe_import_api.rezumat`, ca ruta."""
    from core import mijloace_fixe_import_api
    r = mijloace_fixe_import_api.rezumat(conn)
    return {"are_mijloace": r["are_mijloace"], "randuri": r["randuri"]}


def _hotarari_aga(conn, schema):
    """[17.5-F6, Cabinet 3 a) și 5] Funcția 501 pe firmă: profitul disponibil la zi și ultima hotărâre de distribuire —
    `hotarare_dividende.rezumat_cabinet`, aceeași regulă ca propunerea din fereastra dividendului. Numai citiri."""
    import psycopg2.extras as _E
    from core import hotarare_dividende as _hd
    from core.common import azi_ro as _azi_ro
    with conn.cursor(cursor_factory=_E.RealDictCursor) as cur:
        return _hd.rezumat_cabinet(cur, schema, _azi_ro())


def _consultanta(conn, schema):
    """[17.5-F6, Cabinet 3 b) și 5] Funcția 502 pe firmă: măsurile «Se aplică», economia compatibilă și măsurile cu date lipsă —
    `consultanta_fiscala.rezumat_cabinet`, aceleași măsuri ca fereastra «Consultanță fiscală». Numai citiri."""
    from core import consultanta_fiscala as _cf
    from core.common import azi_ro as _azi_ro
    return _cf.rezumat_cabinet(conn, schema, _azi_ro())


# ============================================================================
#  REGISTRUL ASPECTELOR — `tabele` sunt MĂSURATE, nu scrise
# ============================================================================
#: Fiecare aspect poartă:
#:   * `tabele`        — tabelele-sursă din schema firmei. **Măsurate** cu `scripts/scan_dependente.py`
#:                       pe TOT portofoliul (reuniune peste firme: un scan pe o singură firmă vede
#:                       doar ramurile pe care datele ei le ating — `miscari_stoc` apare la 2 firme
#:                       din 20). Aici se pun triggerele, deci lista asta E mecanismul de invalidare.
#:   * `tabele_public` — sursele din `public`, per firmă. Nu pot purta trigger cu `tenant_id` fixat la
#:                       creare (rândurile lor sunt de mai multe firme), deci au trigger propriu care
#:                       citește `tenant_id` din rând.
#:   * `timp`          — granularitatea temporală a rezultatului: `None` = nu depinde de ceas;
#:                       `"zi"` = se învechește la schimbarea zilei; `"luna"` = a lunii.
#:   * `calcul`        — funcția care produce valoarea, chemată **exact ca azi**, ca să nu existe
#:                       două definiții ale aceleiași cifre. `None` la aspectele grele, care se
#:                       calculează împreună prin `recalculeaza_greu`.
#:
#: CE NU E AICI, și de ce: `public.tenants`, `public.users`, `public.accounting_firms` sunt citite
#: (rezolvarea numelui firmei și a contextului de acces), dar poartă DENUMIREA și cabinetul, nu
#: faptele din care iese verdictul. O redenumire de firmă n-are voie să invalideze 1000 de rezumate.
#: *Se scrie aici ca să fie o alegere, nu o omisiune.*
#: [lotul 12, deficiența 463] `spv_token` / `spv_cui_acoperit` (dreptul SPV al cabinetului pe CUI-ul firmei) — citite de constatarea
#: „SPV fără drept pe firmă” — nu poartă `tenant_id` (rândul e al cabinetului, nu al firmei), deci nu pot avea trigger pe firmă; o
#: schimbare de conexiune SPV ajunge în rezumat la următoarea recalculare a zilei (`timp: "zi"`), iar detaliul Control fiscal le citește
#: live. Alegere, nu omisiune.
NEURMARITE_PUBLIC = ("tenants", "users", "accounting_firms", "spv_token", "spv_cui_acoperit",
                     # [17.5-F6] cursurile BNR (`curs_bnr_zilnic`, citit de M4 al aspectului `consultanta` și din funcțiile termenelor) sunt ale
                     # tuturor firmelor, fără `tenant_id`: un trigger nu le poate lega de o firmă; aspectele care le citesc au `timp: "zi"`, deci
                     # un curs nou ajunge în rezumat la recalcularea zilei. Alegere, nu omisiune.
                     "curs_bnr_zilnic")

_T_CONTROL_FISCAL = (
    "articole", "asociati", "beneficii_lunare", "bonuri", "casa_operatiuni", "chitante",
    "clienti", "concedii_medicale", "d300_manual", "d301_operatiuni", "d390_manual",
    "d390_reclasificare", "efactura_primite", "extras_linii", "factura_linii", "facturi",
    "firma_profil", "furnizori", "inregistrari", "inregistrari_linii", "mijloace_fixe",
    "miscari_stoc", "perioada_confirmata", "plan_conturi", "pontaj", "salariati",
    "salariu_istoric", "solduri_initiale",
    # [lot 19, 02.10.2026] D300 citeste defalcarea rapoartelor Z; D112/statul citesc suspendarile contractului
    "rapoarte_z_cote", "suspendari_contract",
    # [D394 op2 Î1, decizia B, 02.10.2026] D394 citeste casa si bonurile rapoartelor Z
    "rapoarte_z_amef",
    # [retest 07.10 seara, S1] statul de plata si D112 citesc elementele variabile ale salariului (prime, sporuri, ore supl.)
    "elemente_salariale",
    # [17.5-X2, pct.3 (vii)] verdictul de Control fiscal citește, din 17.5-X: `centre_cost` și `registru_jurnal_numere` prin `repo_contabilitate.jurnal_pe_an`
    # (apelat de `uc_comun._numar_note_luna`, P8: numărătoarea notelor lunii, ca Registrul jurnal) și `nir` prin `stocuri_anulare.IN_EVIDENTA`, în
    # `repo_stocuri.clasa_miscarilor`, apelat de `stocuri_cv_api.reconciliere` (P5: verificarea stocurilor, validat contra validat)
    "centre_cost", "nir", "registru_jurnal_numere",
    # [376–378, comanda Costin 8.2] D100 pe impozitul pe profit citește ajustările fiscale ale rezultatului (poarta de fapt a semaforului)
    "ajustari_fiscale",
    # [382, lotul 9] D100 / D101 spun amortizarea nevalidată a ferestrei: registrul mijloacelor fixe se citește cu reevaluările lui
    # (`repo_mijloace_fixe.toate`) — o reevaluare schimbă rata, deci și avertismentul
    "reevaluari",
    # [428, lotul 10] D300 / D394 citesc perioadele sistemului TVA la încasare (regimul facturii pe data ei) și compensările (încasarea
    # prin compensare face exigibilă partea compensată — CF art.282 alin.(3), (8))
    "tva_incasare_perioade", "compensari",
    # [lotul 11, C79] D300 / D394 / D406 citesc TVA-ul de pe factura furnizorului, pe cote (BG-23, `factura_tva_cote`)
    "factura_tva_cote",
    # [lotul 12, 463] Control fiscal spune facturile emise netransmise în SPV, din ultima lor trimitere (triggerul există deja, al supervizorului)
    "efactura_trimiteri",
    # [lotul 13, 670 b] statul de plată și D112 citesc excedentul de diurnă al salariatului (venit asimilat salariilor, CF art.76 alin.(2) lit.k)
    "diurna_excedent",
    # [17.5-F6] măsurarea din 28.11.2026 (scripts/scan_dependente.py, 29 de firme): structura istorică a asociaților (`asociati_istoric`, citită
    # de D205 / dividende prin `dividende_curs.structura_la`) era citită fără să fie în registru — o schimbare a ei nu invalida verdictul
    "asociati_istoric")

#: SURSE CONDIȚIONATE — citite de `control_fiscal` doar CÂND o fereastră de obligație e deschisă (spre
#: scadență), nu în fiecare zi. `efactura_primite`: `control_fiscal` numără e-facturile primite
#: neprocesate abia în a doua jumătate a lunii, spre termenul TVA (măsurat: necitită pe 17 ale lunii,
#: citită pe 18 și 25). RĂMÂN surse cu drepturi depline — sunt în `_T_CONTROL_FISCAL`, deci DECLARATE
#: (o citire nedeclarată = o valoare veche arătată drept curentă) și primesc TRIGGER (o e-factură nouă
#: TREBUIE să invalideze verdictul din cache). Singura lor particularitate: nu pot fi cerute „atinse pe
#: ORICE zi" — de aceea `test_ramurile_acopera_tot_ce_declara_registrul` le scade din setul obligatoriu.
#: *Scris aici ca să fie o alegere, nu o omisiune* (ca `NEURMARITE_PUBLIC`).
TABELE_CONDITIONALE = ("efactura_primite",)

#: [432, lotul 10] + luna preluării (`repo_firma_profil.fapte_preluare`: soldurile de preluare și prima notă) — marcajul „înainte de preluare”
_T_TERMENE = ("clienti", "d390_manual", "facturi", "firma_profil", "salariati", "inregistrari", "solduri_initiale",
              # [lotul 13, 592] D390 la neplătitorul art.317: numai lunile cu operațiuni intracomunitare (`d301_operatiuni`)
              "d301_operatiuni",
              # [14.3, 719] restanțele (fereastra fără limită jos) judecă și faptele din notele validate (D205 / D301): rândurile notelor
              "inregistrari_linii")

#: [17.5-F6, Cabinet 5] sursele aspectelor secțiunii «Consultanță», MĂSURATE cu `scripts/scan_dependente.py` (PLAN + STAT) pe copia
#: izolată a bazei de test (masuratori/p2/dependente_masurate.json)
_T_HOTARARI_AGA = ("firma_profil", "inregistrari", "inregistrari_linii", "solduri_initiale")
_T_CONSULTANTA = ("firma_profil", "inregistrari", "inregistrari_linii", "solduri_initiale", "asociati", "salariati", "salariu_istoric",
                  "mijloace_fixe",
                  # M3 / M5 prin `d101.genereaza`: ajustările fiscale ale rezultatului, reevaluările și legătura notelor de amortizare cu
                  # mijloacele fixe (`amortizare_lunii`, `mf_linii`)
                  "ajustari_fiscale", "reevaluari", "mf_linii")

ASPECTE = {
    "solduri": {
        "tabele": ("solduri_initiale",), "tabele_public": (), "timp": None,
        "calcul": _solduri},
    "plan_conturi": {
        "tabele": ("plan_conturi",), "tabele_public": (), "timp": None,
        "calcul": _plan_conturi},
    "vector": {
        # [428, lotul 10] vectorul arată și regimul TVA la încasare (perioadele lui); [lotul 13, 541] și cine și când a schimbat
        # perioadele, din jurnalul Date firmă (`firma_profil_jurnal`, `regim_tva_incasare.istoric_perioade`)
        "tabele": ("firma_profil", "tva_incasare_perioade", "firma_profil_jurnal"), "tabele_public": (), "timp": None,
        "calcul": _vector},
    # ── [P3 val B, 09.09.2026] cele patru straturi de migrare ──
    #
    # Rutele lor citeau firmă cu firmă, cu DOUĂ conexiuni fiecare (una ca să afle schema, una ca
    # s-o deschidă). Măsurat pe cererea HTTP întreagă, la 1000 de firme:
    #     /migrare/parteneri       4.004 interogări / 2.003 conexiuni  (q = 4 + 4N)
    #     /migrare/asociati        3.004 / 2.003                        (q = 4 + 3N)
    #     /migrare/mijloace-fixe   3.004 / 2.003                        (q = 4 + 3N)
    #     /migrare/salariati       3.004 / 2.003                        (q = 4 + 3N)
    #
    # Datele stau în schema FIECĂREI firme, nu în `public` cu `tenant_id` — deci nu există un
    # `GROUP BY` care să le adune, cum a fost la valul A. Un `UNION ALL` construit peste cele N
    # scheme ar fi dat o singură interogare pe o singură conexiune, adică panta 0 la litera
    # criteriului, dar textul și planul cresc cu N: latența ar fi crescut mai departe. *Un criteriu
    # trecut fără ca problema să fie rezolvată e cosmetică, nu remediere.*
    #
    # `timp: None` — niciuna nu depinde de ceas: sunt numărători de rânduri, nu scadențe.
    "parteneri": {
        "tabele": ("solduri_parteneri",), "tabele_public": (), "timp": None,
        "calcul": _parteneri},
    "salariati": {
        "tabele": ("salariati",), "tabele_public": (), "timp": None,
        "calcul": _salariati},
    "asociati": {
        "tabele": ("asociati",), "tabele_public": (), "timp": None,
        "calcul": _asociati},
    "mijloace_fixe": {
        "tabele": ("mijloace_fixe",), "tabele_public": (), "timp": None,
        "calcul": _mijloace_fixe},
    # ── [17.5-F6, Cabinet 5] secțiunea «Consultanță» a cabinetului: funcțiile 501 și 502 pe firmă ──
    # Pagina cabinetului nu recalculează nimic la deschidere: citește aceste două aspecte (`citeste`), invalidate prin sursele lor, ca
    # Control fiscal și Termene. `timp: "zi"`: profitul disponibil «la zi», anul calendaristic al hotărârii și măsurile 502 (anul,
    # luna lucrătoare, plafonul anului) se judecă față de ziua de azi.
    "hotarari_aga": {
        "tabele": _T_HOTARARI_AGA, "tabele_public": (), "timp": "zi",
        "calcul": _hotarari_aga},
    "consultanta": {
        # `declaratii_coada` / `declaratii_depuse`: citite de `d101.genereaza` (M3, M5); au `tenant_id`, deci trigger public
        "tabele": _T_CONSULTANTA, "tabele_public": ("declaratii_depuse", "declaratii_coada"), "timp": "zi",
        "calcul": _consultanta},
    # ── grele: se calculează împreună, în `recalculeaza_greu` ──
    "termene": {
        "tabele": _T_TERMENE, "tabele_public": ("declaratii_depuse",),
        # ZI: fereastra de scadențe e „următoarele 60 de zile de la `azi`", iar eticheta fiecărei
        # scadențe („mai sunt 3 zile" / „a trecut termenul") se schimbă la miezul nopții fără ca
        # nimic din bază să se fi atins.
        "timp": "zi", "calcul": None},
    "control_fiscal": {
        # [17.5-F6] măsurarea din 28.11.2026 (29 de firme) a găsit și `declaratii_coada` (public, cu `tenant_id`) — v. `_T_CONTROL_FISCAL`
        "tabele": _T_CONTROL_FISCAL, "tabele_public": ("declaratii_depuse", "declaratii_coada"),
        # ZI: `evalueaza_firma` primește `azi` și decide „lipsă / de urmărit / la termen" față de
        # termenele legale ale lunii curente. Ieri D300 nu era încă restantă; azi este.
        "timp": "zi", "calcul": None},
}

#: Aspectele care se produc printr-o singură trecere grea, împreună.
ASPECTE_GRELE = ("termene", "control_fiscal")
#: Aspectele ușoare — o conexiune la schema firmei, câteva interogări.
ASPECTE_USOARE = tuple(a for a in ASPECTE if ASPECTE[a]["calcul"] is not None)

TOATE = tuple(ASPECTE)

#: `tip_firma` NU MAI E UN ASPECT AL MODELULUI, și e o schimbare deliberată — vezi
#: `public.firma_tip` mai jos și `auth_api.tenantii_userului`. Ca aspect, el avea o fereastră în
#: care lipsea sau era învechit, iar `tenantii_userului` cădea pe calea veche, per firmă: bucla
#: O(N) pe care P2 tocmai o scosese se întorcea exact când modelul era rece. Fiind o PROIECȚIE
#: întreținută sincron de trigger, nu are fereastră deloc, deci nu mai are nevoie de cale de rezervă.
ASPECT_RETRAS_TIP_FIRMA = "tip_firma"


def tabele_urmarite():
    """Toate tabelele-sursă din schema firmei, ca mulțime. DERIVATĂ din registru, nu scrisă.

    Asta e lista pe care se pun triggerele. Include `firma_profil`, sursa lui `public.firma_tip`."""
    out = set()
    for a in ASPECTE.values():
        out |= set(a["tabele"])
    return sorted(out)


def tabele_publice_urmarite():
    out = set()
    for a in ASPECTE.values():
        out |= set(a["tabele_public"])
    return sorted(out)


def tabele_cu_trigger():
    """Tabelele pe care se pune trigger — REUNIUNEA surselor modelului cu cele ale supervizorului.

    Nu e același lucru cu `tabele_urmarite()`: un tabel poate fi sursă numai pentru supervizor (P1) — `efactura_trimiteri` a fost așa
    până la lotul 12, când a devenit și sursă a lui `control_fiscal` (463). O singură funcție de trigger le servește pe
    amândouă, deci un tabel are un singur trigger indiferent câți consumatori are. *Două triggere
    pe același tabel ar fi două mecanisme care pot diverge.*"""
    from core import supervizor_cache as _sc
    return sorted(set(tabele_urmarite()) | set(_sc.TABELE_TENANT))


def aspecte_ale_tabelei(tabela):
    """Ce aspecte invalidează o scriere în `tabela`. Inversa registrului — folosită de gărzi."""
    return sorted(a for a, d in ASPECTE.items()
                  if tabela in d["tabele"] or tabela in d["tabele_public"])


def _amprenta_cod():
    """Amprenta codului care calculează rezumatele: sha256 peste `core/*.py` și `main.py`, citită o dată, la încărcarea modulului."""
    import glob
    import hashlib
    rad = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(rad, "core", "*.py"))) + [os.path.join(rad, "main.py")]:
        if os.path.basename(f).startswith("test_"):
            continue
        try:
            with open(f, "rb") as fh:
                h.update(fh.read())
        except OSError:
            continue
    return h.hexdigest()[:12]


#: [deficiențele 156/173, retestul Costin 09.10.2026] Un rezumat calculat de ALT cod nu descrie ce ar calcula codul de acum: după
#: publicarea de la 11:01, lista Control fiscal arăta „5 restanțe · 3 de urmărit” (codul vechi), detaliul „3 și 2” (codul nou) — iar
#: rândul vechi rămânea „curent”, fiindcă nicio sursă nu se schimbase. Amprenta codului intră în EPOCĂ: aceeași cheie de egalitate
#: care invalidează rezultatul de ieri invalidează și pe cel al codului de ieri. (Orice schimbare de cod invalidează tot; recalcularea
#: e declarată „în recalculare”, nu ascunsă — interdicția modulului, aplicată și codului.)
COD = _amprenta_cod()


def epoca_pentru(aspect, azi):
    """Eticheta de timp ȘI de cod pentru care e valabil un rezultat (`@<amprenta codului>`; fără timp = numai codul).

    E un ȘIR, nu o dată, fiindcă e o CHEIE de egalitate, nu o valoare de comparat: prospețimea
    întreabă „e aceeași epocă?", nu „e mai nouă?"."""
    t = ASPECTE.get(aspect, {}).get("timp")
    if t == "zi":
        return "%s@%s" % (azi.strftime("%Y-%m-%d"), COD)
    if t == "luna":
        return "%s@%s" % (azi.strftime("%Y-%m"), COD)
    return "@" + COD


# ============================================================================
#  SCHEMA
# ============================================================================
DDL = """
-- CONTORUL, per (firmă, TABEL). Prima formă avea un contor per firmă, deci orice scriere
-- invalida orice aspect. Aici, versiunea unui aspect e suma peste tabelele LUI.
-- INVARIANTA, si e cea pe care sta tot modelul de prospetime:
--   `versiune` e MONOTON CRESCATOARE pentru fiecare pereche (tenant_id, tabela).
-- Prospetimea se decide comparand suma contoarelor de acum cu suma de la calcul. Daca un
-- contor ar putea SCADEA, o suma veche ar putea redeveni egala cu cea curenta — iar un rezumat
-- invechit ar reaparea ca `curent`, tacut. *Nu e o preferinta de proiectare: e chiar conditia
-- in care comparatia de versiuni inseamna ceva.* Impusa mai jos de `versiune_doar_creste`.
CREATE TABLE IF NOT EXISTS public.firma_sursa_versiune (
    tenant_id    integer     NOT NULL,
    tabela       text        NOT NULL,
    versiune     bigint      NOT NULL DEFAULT 1,
    schimbat_la  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, tabela)
);
CREATE INDEX IF NOT EXISTS ix_firma_sursa_versiune_tabela
    ON public.firma_sursa_versiune (tabela);

-- MAPAREA aspect -> tabelă, PROIECTATĂ din `ASPECTE` la pornire. Trăiește în bază fiindcă
-- agregarea versiunii per aspect se face în SQL, într-o singură interogare; a o trimite ca
-- parametru la fiecare citire ar muta registrul în apelant, unde s-ar putea desincroniza.
CREATE TABLE IF NOT EXISTS public.firma_aspect_sursa (
    aspect  text NOT NULL,
    tabela  text NOT NULL,
    PRIMARY KEY (aspect, tabela)
);

-- Care tabele contează pentru contorul AGREGAT al supervizorului (P1). Ține în bază ce declară
-- `supervizor_cache.TABELE_TENANT`, ca funcția de trigger să nu poarte o a doua copie a listei.
CREATE TABLE IF NOT EXISTS public.sursa_supervizor (
    tabela text PRIMARY KEY
);

-- PROIECȚIA `tip_firma`, întreținută SINCRON de trigger. Vezi `ASPECT_RETRAS_TIP_FIRMA`.
CREATE TABLE IF NOT EXISTS public.firma_tip (
    tenant_id     integer PRIMARY KEY,
    tip_firma     text,
    actualizat_la timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.firma_rezumat (
    tenant_id      integer     NOT NULL,
    aspect         text        NOT NULL,
    date           jsonb       NOT NULL,
    versiune_sursa bigint      NOT NULL,
    calculat_la    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, aspect)
);

-- Coloanele adăugate la remediere. `ADD COLUMN IF NOT EXISTS` ca migrarea să fie idempotentă
-- și să nu ceară o bază goală.
ALTER TABLE public.firma_rezumat ADD COLUMN IF NOT EXISTS epoca text NOT NULL DEFAULT '';
ALTER TABLE public.firma_rezumat ADD COLUMN IF NOT EXISTS stare_calcul text NOT NULL DEFAULT 'ok';
ALTER TABLE public.firma_rezumat ADD COLUMN IF NOT EXISTS incercari integer NOT NULL DEFAULT 0;
ALTER TABLE public.firma_rezumat ADD COLUMN IF NOT EXISTS urmatoarea_incercare timestamptz;

-- [723] Codul aplicației VII: amprenta pe care a calculat-o procesul care servește acum cererile (o scrie la pornire). Lucrătorul din cron
-- citește codul de pe disc; dacă discul diferă de procesul viu, cele două ar rescrie pe rând epoca rezumatelor și cardurile ar rămâne
-- la „în recalculare”. Un singur rând.
CREATE TABLE IF NOT EXISTS public.cod_aplicatie_viu (
    id        integer     PRIMARY KEY CHECK (id = 1),
    cod       text        NOT NULL,
    pornit_la timestamptz NOT NULL DEFAULT now()
);
"""

#: Funcțiile de trigger. Separate de DDL fiindcă se rescriu la fiecare pornire (`CREATE OR REPLACE`),
#: iar corpul lor derivă din tabelele de mapare de mai sus, nu din liste repetate în SQL.
DDL_FUNCTII = """
-- Contorul se ridică la SCRIERE. `tenant_id` vine ca argument de trigger, fixat la creare:
-- triggerul rulează în schema firmei, unde `tenant_id` nu e o coloană a fiecărui tabel.
CREATE OR REPLACE FUNCTION public.marcheaza_sursa() RETURNS trigger AS $$
DECLARE tid integer := TG_ARGV[0]::integer;
BEGIN
    -- upsert-ok: contorul E o valoare care se suprascrie prin definiție — fiecare scriere în
    -- sursă îl incrementează. Nu există „date ale utilizatorului" de pierdut aici.
    INSERT INTO public.firma_sursa_versiune (tenant_id, tabela, versiune, schimbat_la)
         VALUES (tid, TG_TABLE_NAME, 1, now())
    ON CONFLICT (tenant_id, tabela) DO UPDATE
            SET versiune = public.firma_sursa_versiune.versiune + 1, schimbat_la = now();

    -- Contorul AGREGAT al supervizorului (P1) rămâne cum era, ca să nu se schimbe purtarea unui
    -- consumator deja gardat. Ce tabele intră în el e o INTEROGARE, nu o listă repetată aici.
    IF EXISTS (SELECT 1 FROM public.sursa_supervizor WHERE tabela = TG_TABLE_NAME) THEN
        INSERT INTO public.supervizor_sursa (tenant_id, versiune, schimbat_la)
             VALUES (tid, 1, now())
        -- upsert-ok: același contor, aceeași justificare.
        ON CONFLICT (tenant_id) DO UPDATE
                SET versiune = public.supervizor_sursa.versiune + 1, schimbat_la = now();
    END IF;
    RETURN NULL;   -- AFTER trigger: valoarea întoarsă e ignorată
END;
$$ LANGUAGE plpgsql;

-- PROIECȚIA `tip_firma`. Rulează pe `firma_profil`, deci vede valoarea; al doilea argument e
-- schema, fiindcă triggerul e STATEMENT-level și trebuie să RECITEASCĂ rândul (nu are NEW).
CREATE OR REPLACE FUNCTION public.proiecteaza_tip_firma() RETURNS trigger AS $$
DECLARE tid integer := TG_ARGV[0]::integer;
        sch text    := TG_ARGV[1];
        val text;
BEGIN
    EXECUTE format('SELECT tip_firma FROM %I.firma_profil WHERE id = 1', sch) INTO val;
    -- upsert-ok: proiecție DERIVATĂ dintr-o singură sursă; a o suprascrie e chiar scopul.
    INSERT INTO public.firma_tip (tenant_id, tip_firma, actualizat_la)
         VALUES (tid, val, now())
    ON CONFLICT (tenant_id) DO UPDATE
            SET tip_firma = EXCLUDED.tip_firma, actualizat_la = now();
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- PAZNICUL INVARIANTEI. Respinge orice scadere a contorului, indiferent cine scrie — calea
-- aplicatiei, o migrare externa sau o mana pe `psql`. Costa un apel de functie per actualizare de
-- contor; contorul se actualizeaza oricum la fiecare scriere in sursa, deci pretul e marginal, iar
-- ce cumpara e ca invarianta nu mai depinde de disciplina apelantilor.
CREATE OR REPLACE FUNCTION public.versiune_doar_creste() RETURNS trigger AS $$
BEGIN
    IF NEW.versiune < OLD.versiune THEN
        RAISE EXCEPTION
            'firma_sursa_versiune.versiune nu poate scadea (firma %, tabela %): % -> %. '
            'Prospetimea modelului de citire se decide pe comparatia de versiuni; un contor care '
            'scade ar face un rezumat invechit sa reapara drept curent.',
            OLD.tenant_id, OLD.tabela, OLD.versiune, NEW.versiune
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Sursele din `public` sunt ale MAI MULTOR firme, deci `tenant_id` nu se poate fixa la creare:
-- se citește din rând. ROW-level, fiindcă exact rândul spune despre ce firmă e vorba.
CREATE OR REPLACE FUNCTION public.marcheaza_sursa_publica() RETURNS trigger AS $$
DECLARE tid integer;
BEGIN
    tid := COALESCE((to_jsonb(NEW) ->> 'tenant_id')::integer,
                    (to_jsonb(OLD) ->> 'tenant_id')::integer);
    IF tid IS NULL THEN
        RETURN NULL;
    END IF;
    INSERT INTO public.firma_sursa_versiune (tenant_id, tabela, versiune, schimbat_la)
         VALUES (tid, TG_TABLE_NAME, 1, now())
    -- upsert-ok: contor.
    ON CONFLICT (tenant_id, tabela) DO UPDATE
            SET versiune = public.firma_sursa_versiune.versiune + 1, schimbat_la = now();
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
"""


def aplica_ddl(conn):
    """Tabelele + funcțiile de trigger + proiecția registrului. Idempotent.

    **Se cheamă din `lifespan()`.** Prima formă nu era chemată de nicăieri: tabela exista pe server
    doar fiindcă o rulasem de mână în timpul măsurătorilor. Pe o bază proaspătă, tot P2 ar fi căzut
    pe ramura „modelul lipsește" — tăcut, fiindcă `tenantii_userului` prinde excepția."""
    from core import supervizor_cache as _sc
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(DDL_FUNCTII)
        # paznicul monotoniei, legat de tabela contoarelor (idempotent)
        cur.execute("DROP TRIGGER IF EXISTS trg_versiune_doar_creste "
                    "  ON public.firma_sursa_versiune")
        cur.execute("CREATE TRIGGER trg_versiune_doar_creste "
                    "BEFORE UPDATE ON public.firma_sursa_versiune "
                    "FOR EACH ROW EXECUTE FUNCTION public.versiune_doar_creste()")
        # Registrul, PROIECTAT din cod. Se șterge și se rescrie: dacă un aspect pierde o sursă,
        # rândul vechi ar continua să-l invalideze, iar aspectul s-ar recalcula la nesfârșit.
        cur.execute("DELETE FROM public.firma_aspect_sursa")
        perechi = []
        for a, d in ASPECTE.items():
            for t in tuple(d["tabele"]) + tuple(d["tabele_public"]):
                perechi.append((a, t))
        cur.executemany("INSERT INTO public.firma_aspect_sursa (aspect, tabela) VALUES (%s, %s)",
                        perechi)
        cur.execute("DELETE FROM public.sursa_supervizor")
        cur.executemany("INSERT INTO public.sursa_supervizor (tabela) VALUES (%s)",
                        [(t,) for t in _sc.TABELE_TENANT])


# ============================================================================
#  TRIGGERE — se leagă la pornire, pentru TOATE firmele, și la crearea uneia noi
# ============================================================================
def leaga_triggerele_firma(conn, schema, tenant_id):
    """Pune triggerele pe tabelele-sursă ale unei firme. Idempotent (DROP … IF EXISTS, apoi CREATE).

    STATEMENT-level, nu ROW: contorul trebuie să crească o dată per scriere, nu o dată per rând —
    un import de 5.000 de facturi n-are de ce să ridice contorul de 5.000 de ori.

    Întoarce câte triggere a pus, ca migrarea să poată fi VERIFICATĂ, nu doar rulată."""
    from core import db as _db
    if not _db.schema_valida(schema):
        raise _SchemaInvalida(schema)
    puse = 0
    with conn.cursor() as cur:
        cur.execute("INSERT INTO public.firma_sursa_versiune (tenant_id, tabela) "
                    "VALUES (%s, '__firma__') ON CONFLICT DO NOTHING", (tenant_id,))
        for t in tabele_cu_trigger():
            cur.execute("SELECT to_regclass(%s)", ("%s.%s" % (schema, t),))
            if cur.fetchone()[0] is None:
                continue                       # tabelul nu există în schema asta — nu se inventează
            nume = "trg_sursa_%s" % t
            cur.execute('DROP TRIGGER IF EXISTS %s ON "%s".%s' % (nume, schema, t))
            cur.execute(
                'CREATE TRIGGER %s AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON "%s".%s '
                "FOR EACH STATEMENT EXECUTE FUNCTION public.marcheaza_sursa(%d)"
                % (nume, schema, t, tenant_id))
            puse += 1
            # vechiul trigger al supervizorului pe același tabel ar dubla contorul lui
            cur.execute('DROP TRIGGER IF EXISTS trg_supervizor_%s ON "%s".%s' % (t, schema, t))
        # proiecția `tip_firma`, pe firma_profil
        cur.execute("SELECT to_regclass(%s)", ("%s.firma_profil" % schema,))
        if cur.fetchone()[0] is not None:
            cur.execute('DROP TRIGGER IF EXISTS trg_tip_firma ON "%s".firma_profil' % schema)
            cur.execute(
                'CREATE TRIGGER trg_tip_firma AFTER INSERT OR UPDATE OR DELETE ON "%s".firma_profil '
                "FOR EACH STATEMENT EXECUTE FUNCTION public.proiecteaza_tip_firma(%d, %s)"
                % (schema, tenant_id, _literal(schema)))
            puse += 1
            # SĂMÂNȚA proiecției: fără ea, o firmă în care nu s-a mai scris de la migrare n-ar avea
            # rând în `firma_tip`, iar lista portofoliului ar arăta un `tip_firma` gol pentru ea.
            # SĂMÂNȚA proiecției. Numele schemei se interpolează (nu poate fi parametru), dar a
            # trecut deja prin `schema_valida` la intrarea în funcție; `tenant_id` rămâne parametru.
            cur.execute(
                'INSERT INTO public.firma_tip (tenant_id, tip_firma, actualizat_la) '
                'SELECT %%s, tip_firma, now() FROM "%s".firma_profil WHERE id = 1 '
                # upsert-ok: proiecție derivată, v. funcția de trigger.
                'ON CONFLICT (tenant_id) DO UPDATE SET tip_firma = EXCLUDED.tip_firma, '
                '    actualizat_la = now()' % schema, (tenant_id,))
    return puse


def _literal(s):
    return "'" + s.replace("'", "''") + "'"


def leaga_triggerele_publice(conn):
    """Triggerele pe sursele din `public`. O dată per bază, nu per firmă."""
    puse = 0
    with conn.cursor() as cur:
        for t in tabele_publice_urmarite():
            cur.execute("SELECT to_regclass(%s)", ("public.%s" % t,))
            if cur.fetchone()[0] is None:
                continue
            nume = "trg_sursa_pub_%s" % t
            cur.execute("DROP TRIGGER IF EXISTS %s ON public.%s" % (nume, t))
            cur.execute(
                "CREATE TRIGGER %s AFTER INSERT OR UPDATE OR DELETE ON public.%s "
                "FOR EACH ROW EXECUTE FUNCTION public.marcheaza_sursa_publica()" % (nume, t))
            puse += 1
    return puse


def migreaza_triggerele(conn, doar_active=True):
    """Leagă triggerele pe TOȚI tenanții existenți. Idempotentă, verificabilă.

    **DE CE EXISTĂ.** `leaga_triggerele` din prima formă nu era chemată din niciun loc din cod —
    zero apeluri. Triggerele existau pe server fiindcă le pusesem de mână în timpul unei sesiuni.
    O bază refăcută din dump, sau o firmă nouă, n-ar fi avut niciunul: modelul s-ar fi calculat o
    dată și ar fi rămas `curent` pe veci, fiindcă nimic nu i-ar mai fi ridicat contorul.
    *O migrare care trăiește doar în istoricul unei sesiuni nu e o migrare.*"""
    with conn.cursor() as cur:
        cur.execute("SELECT id, schema_name FROM public.tenants "
                    "WHERE (%s = false OR activ) ORDER BY id", (doar_active,))
        firme = cur.fetchall()
    raport = {"firme": 0, "triggere": 0, "esecuri": []}
    raport["triggere_publice"] = leaga_triggerele_publice(conn)
    for tid, schema in firme:
        # ── FIECARE FIRMĂ, ÎNTR-UN SAVEPOINT AL EI ────────────────────────────────
        # Fără el, prima eroare SQL lasă tranzacția în `current transaction is aborted`, iar
        # TOATE firmele următoare pică din cauza asta — nu din cauza lor. Raportul ar fi spus
        # „19 firme rupte" despre o singură firmă ruptă, iar diagnosticul ar fi trimis omul să
        # caute în locul greșit. *Siguranța nu se schimbă: orice eșec tot oprește pornirea.
        # Ce se schimbă e că raportul numește CAUZA REALĂ, per firmă.*
        with conn.cursor() as cur:
            cur.execute("SAVEPOINT p2_tenant")
        try:
            raport["triggere"] += leaga_triggerele_firma(conn, schema, tid)
            with conn.cursor() as cur:
                cur.execute("RELEASE SAVEPOINT p2_tenant")
            raport["firme"] += 1
        except Exception as e:      # noqa: BLE001 — o firmă care nu se poate lega nu oprește
            # BUCLA (celelalte firme se încearcă și ele, ca raportul să spună CÂTE sunt rupte, nu
            # doar prima). Ce face APELANTUL cu raportul e altceva: `lifespan()` nu are voie să
            # continue peste el — vezi `main.py`, blocul de infrastructură critică.
            import traceback as _tb
            with conn.cursor() as cur:
                cur.execute("ROLLBACK TO SAVEPOINT p2_tenant")
                cur.execute("RELEASE SAVEPOINT p2_tenant")
            raport["esecuri"].append({
                "tenant_id": tid, "schema": schema,
                "exceptie": "%s: %s" % (type(e).__name__, e),
                "traceback": _tb.format_exc()})
    return raport


#: Ce trebuie să existe ca `citeste()` să poată decide corect prospețimea. Lista NU e o
#: convenienta: fiecare intrare e o piesa fara de care o valoare veche s-ar putea arata `curent`.
TABELE_CENTRALE = ("firma_rezumat", "firma_sursa_versiune", "firma_aspect_sursa",
                   "sursa_supervizor", "firma_tip", "supervizor_sursa")
#: Coloanele adaugate la remediere. Lipsa lor nu da eroare de sintaxa la citire — da o citire care
#: nu mai stie de epoca sau de starea de calcul, adica exact clasa reparata.
COLOANE_REZUMAT = ("epoca", "stare_calcul", "incercari", "urmatoarea_incercare")
#: Functiile PostgreSQL fara de care triggerele exista dar nu fac nimic.
FUNCTII_PG = ("marcheaza_sursa", "proiecteaza_tip_firma", "marcheaza_sursa_publica",
              "versiune_doar_creste")

#: NOMENCLATORUL INCHIS al problemelor de infrastructura. Codurile sunt pentru apelanti (gardă,
#: healthcheck, log structurat), mesajele pentru oameni. Stau aici, intr-un singur loc, ca o probă
#: care asertează pe un cod să nu-l poarte ca literal — un literal repetat e a doua definiție a
#: aceleiași propoziții, și prima care rămâne în urmă.
COD_TABELE_LIPSA = "TABELE_LIPSA"
COD_COLOANE_LIPSA = "COLOANE_LIPSA"
COD_FUNCTII_LIPSA = "FUNCTII_LIPSA"
COD_REGISTRU_DESINCRONIZAT = "REGISTRU_DESINCRONIZAT"
COD_TRIGGERE_LIPSA = "TRIGGERE_LIPSA"
COD_PROIECTII_LIPSA = "PROIECTII_LIPSA"
COD_TRIGGERE_PUBLICE_LIPSA = "TRIGGERE_PUBLICE_LIPSA"
CODURI_INFRASTRUCTURA = (COD_TABELE_LIPSA, COD_COLOANE_LIPSA, COD_FUNCTII_LIPSA,
                         COD_REGISTRU_DESINCRONIZAT, COD_TRIGGERE_LIPSA, COD_PROIECTII_LIPSA,
                         COD_TRIGGERE_PUBLICE_LIPSA)


def verifica_infrastructura(conn):
    """`{ok, probleme, detaliu}` — TOATĂ infrastructura P2, nu doar triggerele.

    Fiecare problemă e un dicționar cu `cod` (nomenclator închis), `ce` (datele) și `diagnostic`
    (proza). **Codul e pentru apelanți, proza pentru omul care ridică serverul** — un apelant care
    ar căuta un subșir în proză s-ar rupe tăcut la prima rescriere a ei.

    Cheia se numește `diagnostic`, nu `mesaj`, și nu e o preferință de stil: în casă `mesaj` e
    cheia unui text ARĂTAT CONTABILULUI, iar gărzile o tratează ca atare — nume interne de câmp
    interzise (`test_mesaje_fara_camp_intern`), afirmații tipate obligatorii
    (`test_afirmatii_tipate`). Problemele de aici nu ajung pe niciun ecran: numesc tabele, coloane
    și funcții PostgreSQL, pentru cine pornește procesul. *Un diagnostic de infrastructură scris în
    vocabularul mesajelor de utilizator ar fi fost obligat să nu-și numească propriul subiect.*

    **DE CE E MAI MULT DECÂT `verifica_triggerele`.** Un `CREATE TRIGGER` care n-a ridicat excepție
    nu spune că mecanismul funcționează: triggerul poate exista peste o funcție care lipsește,
    registrul `firma_aspect_sursa` poate fi gol (și atunci versiunea oricărui aspect e 0, deci
    orice rezumat pare curent la infinit), iar coloana `epoca` poate lipsi (și atunci dependența de
    timp dispare tăcut). *Fiecare dintre astea produce exact defectul pe care P2 îl repară — o
    valoare veche arătată drept curentă — și niciuna nu produce o eroare.*

    Se cheamă din `lifespan()`, iar rezultatul DECIDE dacă aplicația intră în `ready`."""
    probleme, detaliu = [], {}

    with conn.cursor() as cur:
        # (1) tabelele centrale
        lipsa_tab = []
        for t in TABELE_CENTRALE:
            cur.execute("SELECT to_regclass(%s)", ("public.%s" % t,))
            if cur.fetchone()[0] is None:
                lipsa_tab.append(t)
        detaliu["tabele_lipsa"] = lipsa_tab
        if lipsa_tab:
            probleme.append({"cod": COD_TABELE_LIPSA, "ce": lipsa_tab,
                             "diagnostic": "tabele centrale lipsă: %s" % ", ".join(lipsa_tab)})

        # (2) coloanele adăugate la remediere
        if "firma_rezumat" not in lipsa_tab:
            cur.execute("SELECT column_name FROM information_schema.columns "
                        " WHERE table_schema = 'public' AND table_name = 'firma_rezumat'")
            au = {r[0] for r in cur.fetchall()}
            lipsa_col = [c for c in COLOANE_REZUMAT if c not in au]
            detaliu["coloane_lipsa"] = lipsa_col
            if lipsa_col:
                probleme.append({"cod": COD_COLOANE_LIPSA, "ce": lipsa_col,
                                 "diagnostic": "coloane lipsă în `firma_rezumat`: %s"
                                          % ", ".join(lipsa_col)})

        # (3) funcțiile PostgreSQL
        cur.execute("SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                    " WHERE n.nspname = 'public' AND p.proname = ANY(%s)", (list(FUNCTII_PG),))
        au_fn = {r[0] for r in cur.fetchall()}
        lipsa_fn = [f for f in FUNCTII_PG if f not in au_fn]
        detaliu["functii_lipsa"] = lipsa_fn
        if lipsa_fn:
            probleme.append({"cod": COD_FUNCTII_LIPSA, "ce": lipsa_fn,
                             "diagnostic": "funcții PostgreSQL lipsă: %s" % ", ".join(lipsa_fn)})

        # (4) registrul aspect->sursă, COMPARAT cu ce declară codul. Un registru care a rămas în
        #     urmă nu se vede: agregarea pur și simplu nu numără sursa lipsă.
        if "firma_aspect_sursa" not in lipsa_tab:
            cur.execute("SELECT aspect, tabela FROM public.firma_aspect_sursa")
            in_baza = {(a, t) for a, t in cur.fetchall()}
            in_cod = {(a, t) for a, d in ASPECTE.items()
                      for t in tuple(d["tabele"]) + tuple(d["tabele_public"])}
            detaliu["registru_in_baza"] = len(in_baza)
            detaliu["registru_in_cod"] = len(in_cod)
            if in_baza != in_cod:
                probleme.append({
                    "cod": COD_REGISTRU_DESINCRONIZAT,
                    "ce": {"doar_in_cod": sorted(in_cod - in_baza),
                           "doar_in_baza": sorted(in_baza - in_cod)},
                    "diagnostic": "registrul `firma_aspect_sursa` diferă de `ASPECTE`: %s doar "
                             "în cod, %d doar în bază"
                             % (_cate(len(in_cod - in_baza), "pereche", "perechi"), len(in_baza - in_cod))})

    # (5) triggerele, pe fiecare firmă activă
    trg = verifica_triggerele(conn)
    detaliu["firme_active"] = trg["firme_vazute"]
    detaliu["triggere_lipsa"] = trg["lipsa"]
    if trg["lipsa"]:
        probleme.append({"cod": COD_TRIGGERE_LIPSA, "ce": trg["lipsa"],
                         "diagnostic": "triggere lipsă pe %s (firmă, tabel), primele: %s"
                                  % (_cate(len(trg["lipsa"]), "pereche", "perechi"), trg["lipsa"][:5])})
    # ZERO firme NU e o problemă (bază proaspătă, fără tenanți), dar se SPUNE — altfel un „ok" pe
    # zero firme s-ar citi ca „toate firmele sunt în regulă".
    detaliu["domeniu_gol"] = trg["domeniu_gol"]
    if not trg["domeniu_gol"] and trg["proiectii_tip_firma"] < trg["firme_vazute"]:
        probleme.append({"cod": COD_PROIECTII_LIPSA,
                         "ce": {"proiectii": trg["proiectii_tip_firma"],
                                "firme": trg["firme_vazute"]},
                         "diagnostic": "proiecții `tip_firma`: %d pentru %s — lista "
                                  "portofoliului ar arăta gol pentru unele"
                                  % (trg["proiectii_tip_firma"], _cate(trg["firme_vazute"], "firmă activă", "firme active"))})

    # (6) triggerele pe sursele din `public`
    with conn.cursor() as cur:
        lipsa_pub = []
        for t in tabele_publice_urmarite():
            cur.execute("SELECT count(*) FROM pg_trigger tg JOIN pg_class cl ON cl.oid = tg.tgrelid "
                        "  JOIN pg_namespace n ON n.oid = cl.relnamespace "
                        " WHERE n.nspname = 'public' AND cl.relname = %s AND tg.tgname = %s "
                        "   AND NOT tg.tgisinternal", (t, "trg_sursa_pub_%s" % t))
            if cur.fetchone()[0] != 1:
                lipsa_pub.append(t)
        detaliu["surse_publice_fara_trigger"] = lipsa_pub
        if lipsa_pub:
            probleme.append({"cod": COD_TRIGGERE_PUBLICE_LIPSA, "ce": lipsa_pub,
                             "diagnostic": "surse din `public` fără trigger: %s"
                                      % ", ".join(lipsa_pub)})

    return {"ok": not probleme, "probleme": probleme, "detaliu": detaliu}


def verifica_triggerele(conn):
    """CE LIPSEȘTE, ca listă. Migrarea trebuie să poată fi VERIFICATĂ, nu doar rulată.

    Aserțiune anti-vacuu inclusă: dacă interogarea n-a găsit **nicio** firmă, se spune — altfel un
    domeniu de căutare greșit ar raporta „0 lipsă" despre o lume pe care n-o vede."""
    asteptate = tabele_cu_trigger()
    with conn.cursor() as cur:
        cur.execute("SELECT id, schema_name FROM public.tenants WHERE activ ORDER BY id")
        firme = cur.fetchall()
        cur.execute(
            "SELECT n.nspname, c.relname FROM pg_trigger t "
            "  JOIN pg_class c ON c.oid = t.tgrelid "
            "  JOIN pg_namespace n ON n.oid = c.relnamespace "
            " WHERE t.tgname LIKE 'trg_sursa_%%' AND NOT t.tgisinternal")
        au = {(s, r) for s, r in cur.fetchall()}
        cur.execute(
            "SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
            " WHERE t.tgname = 'trg_tip_firma' AND NOT t.tgisinternal")
        proiectii = cur.fetchone()[0]
    lipsa = []
    for tid, schema in firme:
        for t in asteptate:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass(%s)", ("%s.%s" % (schema, t),))
                if cur.fetchone()[0] is None:
                    continue
            if (schema, t) not in au:
                lipsa.append((schema, t))
    return {"firme_vazute": len(firme), "lipsa": lipsa, "proiectii_tip_firma": proiectii,
            "domeniu_gol": len(firme) == 0}


#: INSTANTANEUL de sănătate al infrastructurii, actualizat de bucla de sănătate a aplicației
#: (`main._verifica_si_alerta`, la 5 minute) și citit de `/admin/sanatate`. NU se calculează în
#: calea de cerere: o verificare per cerere ar întreba catalogul de zeci de ori pe secundă, adică
#: exact felul de muncă pe care P2 a scos-o din cererea interactivă.
_SANATATE = {"ok": None, "verificat_la": None, "probleme": [], "detaliu": {}}
_SANATATE_DECLARATIE = _Dec(
    rol="ultimul rezultat cunoscut al verificarii de drift, ca `/admin/sanatate` sa raspunda fara "
        "sa interogheze catalogul PostgreSQL la fiecare cerere",
    sursa="catalogul PostgreSQL, prin `verifica_infrastructura(conn)` — singura autoritate despre "
          "ce triggere si ce coloane exista cu adevarat",
    motiv="P2 a scos verificarea din calea cererii: una per cerere ar intreba catalogul de zeci de "
          "ori pe secunda",
    invalidare="rescris INTEGRAL la fiecare rulare a buclei de sanatate (5 minute), prin "
               "`verifica_drift`. Pana la prima rulare, `ok` e `None` — nu `False` si nu `True`: "
               "un serviciu abia pornit n-a apucat sa masoare, iar a spune «ok» despre ceva "
               "nemasurat e chiar clasa de defect pe care P2 o repara",
    dovada="core/test_cache_declarat.py::test_sanatatea_se_reconstruieste_identic",
)


def stare_infrastructura():
    """Ultimul rezultat cunoscut al verificării de drift. `ok=None` = încă neverificat.

    *`None` nu e `False` și nu e `True`:* un serviciu abia pornit n-a apucat să verifice, iar a
    spune „ok" despre ceva ce n-ai măsurat e chiar clasa de defect pe care P2 o repară."""
    return dict(_SANATATE)


def verifica_drift(conn, acum=None):
    """VERIFICARE PERIODICĂ, **strict read-only**: nu creează și nu repară nimic.

    **De ce există, deși pornirea e fail-closed.** `verifica_infrastructura` apără momentul
    pornirii. Dacă după aceea cineva rulează `DROP TRIGGER` — o migrare externă, o mână pe `psql`
    —, aplicația ar afla abia la următoarea repornire, iar între timp rezumatele firmei aceleia ar
    rămâne `curent` fără ca nimic să le mai invalideze.

    **Detectează și alertează; NU repară.** O buclă de sănătate care ar recrea singură triggerele
    ar ascunde chiar semnalul: driftul ar dispărea din log, iar cauza (cine le-a șters, și de ce)
    n-ar mai fi căutată de nimeni. Repararea rămâne un act deliberat — o repornire, care trece
    oricum prin migrare."""
    import datetime
    acum = acum or datetime.datetime.now(datetime.timezone.utc)
    r = verifica_infrastructura(conn)
    _SANATATE.update({"ok": bool(r["ok"]), "verificat_la": acum,
                      "probleme": r["probleme"], "detaliu": r["detaliu"]})
    if not r["ok"]:
        for p in r["probleme"]:
            _log().critical("[P2] DRIFT DE INFRASTRUCTURĂ [%s] la %s: %s | %s",
                            p["cod"], acum.isoformat(), p["diagnostic"], p["ce"])
    return dict(_SANATATE)


# ============================================================================
#  SCRIEREA
# ============================================================================
def scrie(conn, tenant_id, aspect, date, versiune, epoca="", stare_calcul=CALCUL_OK,
          incercari=0, urmatoarea_incercare=None):
    with conn.cursor() as cur:
        cur.execute(
            # upsert-ok: rezumatul e o valoare DERIVATĂ, recalculabilă din sursă. A o suprascrie cu
            # una mai nouă e chiar scopul; nu e o intrare de utilizator care s-ar pierde.
            "INSERT INTO public.firma_rezumat (tenant_id, aspect, date, versiune_sursa, "
            "        calculat_la, epoca, stare_calcul, incercari, urmatoarea_incercare) "
            "VALUES (%s, %s, %s::jsonb, %s, now(), %s, %s, %s, %s) "
            "ON CONFLICT (tenant_id, aspect) DO UPDATE "
            "SET date = EXCLUDED.date, versiune_sursa = EXCLUDED.versiune_sursa, "
            "    calculat_la = EXCLUDED.calculat_la, epoca = EXCLUDED.epoca, "
            "    stare_calcul = EXCLUDED.stare_calcul, incercari = EXCLUDED.incercari, "
            "    urmatoarea_incercare = EXCLUDED.urmatoarea_incercare",
            (tenant_id, aspect, json.dumps(date, ensure_ascii=False, default=str), versiune,
             epoca, stare_calcul, incercari, urmatoarea_incercare))


def versiune_aspect(conn, tenant_id, aspect):
    """Versiunea CURENTĂ a unui aspect = suma contoarelor tabelelor lui. Se citește ÎNAINTE de
    calcul — altfel un calcul lung ar ștampila o versiune apărută în timpul lui."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COALESCE(sum(s.versiune), 0) FROM public.firma_sursa_versiune s "
            "  JOIN public.firma_aspect_sursa m ON m.tabela = s.tabela "
            " WHERE s.tenant_id = %s AND m.aspect = %s", (tenant_id, aspect))
        return cur.fetchone()[0]


def versiuni_aspecte(conn, tenant_id, aspecte):
    """Versiunile mai multor aspecte ale unei firme, într-o interogare."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT m.aspect, COALESCE(sum(s.versiune), 0) "
            "  FROM unnest(%s::text[]) AS m0(aspect) "
            "  JOIN public.firma_aspect_sursa m ON m.aspect = m0.aspect "
            "  LEFT JOIN public.firma_sursa_versiune s "
            "         ON s.tabela = m.tabela AND s.tenant_id = %s "
            " GROUP BY m.aspect", (list(aspecte), tenant_id))
        gasite = dict(cur.fetchall())
    return {a: gasite.get(a, 0) for a in aspecte}


# ============================================================================
#  CITIREA — o singură interogare pentru tot portofoliul
# ============================================================================
def citeste(conn, tenant_ids, aspecte=None, azi=None):
    """**O SINGURĂ interogare pentru tot portofoliul și toate aspectele cerute.**

    `{tenant_id: {aspect: {date, stare, calculat_la, versiune_sursa, versiune_curenta, epoca}}}`.

    `stare` se DERIVĂ, niciodată nu se citește dintr-o coloană de stare:
      * fără rând                      -> `lipseste`
      * ultimul calcul a ridicat       -> `eroare`
      * versiunea surselor s-a schimbat-> `invalidat`
      * **epoca s-a schimbat**         -> `invalidat`  (ziua de ieri nu mai descrie ziua de azi)
      * altfel                         -> `curent`

    Epoca se calculează în Python și intră ca al doilea vector în `unnest`, alături de aspecte:
    astfel ceasul e citit O DATĂ, de apelant, nu de fiecare rând — două rânduri ale aceleiași
    cereri nu pot cădea de o parte și de alta a miezului nopții."""
    from core.common import azi_ro as _azi_ro
    aspecte = list(aspecte or TOATE)
    if not tenant_ids:
        return {}
    azi = azi or _azi_ro()
    epoci = [epoca_pentru(a, azi) for a in aspecte]

    with conn.cursor() as cur:
        cur.execute(
            "WITH v AS ("
            "  SELECT s.tenant_id, m.aspect, sum(s.versiune)::bigint AS versiune "
            "    FROM public.firma_sursa_versiune s "
            "    JOIN public.firma_aspect_sursa m ON m.tabela = s.tabela "
            "   WHERE s.tenant_id = ANY(%s) AND m.aspect = ANY(%s) "
            "   GROUP BY 1, 2) "
            "SELECT t.id, a.aspect, r.date, r.versiune_sursa, r.calculat_la, "
            "       COALESCE(v.versiune, 0), r.epoca, a.epoca_acum, r.stare_calcul, r.incercari "
            "  FROM unnest(%s::int[]) AS t(id) "
            " CROSS JOIN unnest(%s::text[], %s::text[]) AS a(aspect, epoca_acum) "
            "  LEFT JOIN public.firma_rezumat r "
            "         ON r.tenant_id = t.id AND r.aspect = a.aspect "
            "  LEFT JOIN v ON v.tenant_id = t.id AND v.aspect = a.aspect",
            (list(tenant_ids), aspecte, list(tenant_ids), aspecte, epoci))
        randuri = cur.fetchall()

    out = {}
    for (tid, aspect, date, v_calc, calculat_la, v_acum, epoca, epoca_acum,
         stare_calcul, incercari) in randuri:
        d = out.setdefault(tid, {})
        if date is None:
            d[aspect] = {"date": None, "stare": LIPSESTE, "calculat_la": None,
                         "versiune_sursa": None, "versiune_curenta": v_acum,
                         "epoca": None, "epoca_acum": epoca_acum, "incercari": 0}
            continue
        if stare_calcul == CALCUL_EROARE:
            stare = EROARE
        elif v_calc != v_acum or (epoca or "") != (epoca_acum or ""):
            stare = INVALIDAT
        else:
            stare = CURENT
        d[aspect] = {"date": date, "calculat_la": calculat_la, "stare": stare,
                     "versiune_sursa": v_calc, "versiune_curenta": v_acum,
                     "epoca": epoca, "epoca_acum": epoca_acum,
                     "incercari": incercari or 0}
    return out


# ============================================================================
#  RECALCULAREA
# ============================================================================
#: Acordajul lucrătorului stă în `core/cron.py`, lângă `RITMURI` — vezi motivul scris acolo.
BACKOFF_MIN = _cron.BACKOFF_FIRMA_REZUMAT_MIN


def _urmatoarea_incercare(incercari):
    import datetime
    idx = min(max(incercari - 1, 0), len(BACKOFF_MIN) - 1)
    return datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=BACKOFF_MIN[idx])


def _incercari_curente(conn, tenant_id, aspect):
    with conn.cursor() as cur:
        cur.execute("SELECT incercari FROM public.firma_rezumat "
                    " WHERE tenant_id = %s AND aspect = %s", (tenant_id, aspect))
        r = cur.fetchone()
    return (r[0] or 0) if r else 0


def recalculeaza_firma(tenant_id, schema, aspecte=None, deschide=None, azi=None):
    """Recalculează aspectele UȘOARE ale unei firme, într-o singură conexiune la schema ei.

    Versiunea se citește ÎNAINTE de calcul — altfel un calcul lung ar ștampila o versiune apărută
    în timpul lui, iar rezultatul ar părea curent fără să fie. Eroarea de calcul NU devine un
    rezultat curent: se scrie cu `stare_calcul = 'eroare'`, deci citirea o dă `eroare`."""
    from core import db as _db
    from core.common import azi_ro as _azi_ro
    deschide = deschide or _db.get_conn
    azi = azi or _azi_ro()
    aspecte = [a for a in (aspecte or ASPECTE_USOARE) if a in ASPECTE_USOARE]

    with _db.get_conn() as c:
        v = versiuni_aspecte(c, tenant_id, aspecte)
        incercari = {a: _incercari_curente(c, tenant_id, a) for a in aspecte}

    valori, erori = {}, {}
    with deschide(schema) as cs:
        for a in aspecte:
            try:
                valori[a] = ASPECTE[a]["calcul"](cs, schema)
            except Exception as e:      # noqa: BLE001 — eroarea devine STARE declarată, nu valoare
                erori[a] = "%s: %s" % (type(e).__name__, e)

    with _db.get_conn() as c:
        for a, date in valori.items():
            scrie(c, tenant_id, a, date, v[a], epoca=epoca_pentru(a, azi),
                  stare_calcul=CALCUL_OK, incercari=0, urmatoarea_incercare=None)
        for a, mesaj in erori.items():
            n = incercari[a] + 1
            scrie(c, tenant_id, a, {"eroare": mesaj}, v[a], epoca=epoca_pentru(a, azi),
                  stare_calcul=CALCUL_EROARE, incercari=n,
                  urmatoarea_incercare=_urmatoarea_incercare(n))
        c.commit()
    return {"valori": valori, "erori": erori}


# ============================================================
#  TERMENE — blocul per firmă, MUTAT AICI la E6 (14.09.2026)
# ============================================================
# Stătea în `main.py`, iar lucrătorul ăsta îl cerea prin `import main` — stratul de sub HTTP
# depindea de stratul HTTP. Are un singur consumator: `recalculeaza_greu`, mai jos. Ruta `/termene`
# nu-l mai cheamă din P2 (citește modelul), iar `core/uc_termene.py` importă modulul ăsta, deci
# mutarea acolo ar fi închis un ciclu. Mutat lângă apelantul lui, dependența DISPARE.
#
# Corpul e neatins, literă cu literă. Numele care erau globale în `main` se leagă mai jos local, la
# aceleași module și sub aceleași nume — inclusiv canalul de log `iconta.verdict`.
def _termene_una_firma(f, ctx, azi, restante_cf=None):
    """Blocul per firmă al lui `/termene`, MUTAT din buclă — cuvânt cu cuvânt.

    [P2, 08.09.2026] Nu mai rulează într-o cerere interactivă: îl cheamă calea de
    recalculare (`firma_rezumat.recalculeaza_greu`), o dată per firmă per schimbare.
    Măsurat înainte: `/termene` costa 8.000 de interogări și 3.001 de conexiuni la 1000 de
    firme — 12,9 s pentru o cerere. Codul e ACELAȘI; ce s-a schimbat e cine îl plătește.

    Întoarce `(eval, neevaluat)` — exact cele două ramuri ale buclei."""
    # [E6] Ce era global in `main.py` se leaga aici, cu ACELEASI nume, ca sa nu se atinga corpul.
    from core import db, auth_api, termene_api
    from core import repo_main as _repo
    from core import afirmatii as _af
    from core.uc_comun import _LOG_VERDICT
    firme_eval = []
    neevaluate = []
    tid = f.get("id")
    try:
        with db.get_conn() as c:
            schema = auth_api.schema_tenant(c, ctx["uid"], tid)
        if not schema:
            # [P2] era `continue` in bucla; in functie: firma nu produce nimic
            return (None, None)
        with db.get_conn(schema) as cs:
            with cs.cursor() as cur:
                row = _repo.select_firma_profil(cur)
                from core.migrare_api import regim_contabil
                vector = {"regim_fiscal": row[0], "platitor_tva": row[1],
                          "tip_decont": row[2], "operatiuni_ic": row[3],
                          "tip_firma": row[4],
                          # [T2] partida_simpla din primitiva UNICA (ca semaforul) -> motorul nu emite D100/D101/D406 la PFA.
                          "partida_simpla": regim_contabil(row[4]) == "simpla",
                          # [§4] data inceperii inregistrarii TVA (fapt ANAF) -> motorul margineste D300/D394/D406
                          # la perioadele DE DUPA inregistrare (marginit=True), ca semaforul. Inchide asimetria intre ecrane.
                          "tva_data_inceput": row[5], "inreg_art317": row[6]} if row else {}
                if row:   # [17.5-K60, AC866] același început TVA ca semaforul și închiderea (ipoteza provizorie a plătitorului fără dată)
                    from core import control_fiscal_api as _cfa
                    vector["tva_data_inceput"], vector["tva_inceput_mesaj"] = _cfa.inceput_tva_efectiv(cur, row[1], row[5])
                    from core import vector_fiscal_perioade as _vp112   # [AC863] opțiunea D112, ca semaforul
                    vector["d112_perioade"] = _vp112.perioade(cur, None, "112")
                _repo.select(cur)
                are_sal = False
                if cur.fetchone()[0]:
                    are_sal = _repo.select_salariati(cur)[0] > 0
                # [lotul 10, deficiența 432] luna EFECTIVĂ a preluării (aceeași ca în Control fiscal): obligațiile pe perioade dinainte
                # rămân în listă (termenul cade după preluare), marcate „înainte de preluare” — regula de la 157 (decizia U2, 08.10)
                from core import luna_preluare as _lp, repo_firma_profil as _rfp
                _fpr = _rfp.fapte_preluare(cur)
                preluare = _lp.din_fapte(_fpr)
            if not vector:
                # [T1] firma exista dar vectorul fiscal e gol -> nu se ascunde: gri cu temei (ca evalueaza_firma)
                # [P8] NECUNOASTERE declarata, nu o cauza in proza: „nu pot evalua" e o afirmatie
                # despre firma, si trebuie sa spuna PE CE perioada nu poate - altfel peste sase
                # luni se citeste ca fapt permanent.
                _n = _af.afirmatie(
                    "necunoastere", "obligații fiscale",
                    "Vector fiscal necompletat — nu se pot evalua obligațiile firmei.",
                    domeniu_de=azi.isoformat(), domeniu_pana=azi.isoformat())
                _n["tenant_id"] = tid
                _n["nume"] = f.get("nume")
                _n["cauza"] = _n["motiv"]
                neevaluate.append(_n)
                # [P2] era `continue`; in functie: firma iese NEEVALUATA, cu afirmatia ei
                return (None, neevaluate[0] if neevaluate else None)
            with cs.cursor() as cur:   # [C201] pe conexiunea firmei (`public.*` calificat), nu pe o a doua ținută deodată
                # [F163v2] vederea = depunerea curentă
                depuse = _repo.perioade_depuse_termene(cur, tid)
            # [D390-fapt] termene intreaba faptul lunar prin cs (conn pe schema firmei, cat timp e deschis):
            # luna deschisa -> AFISAM (nu putem exclude operatiuni pana la finalul lunii); vezi obligatii_datorate.
            from core import d390 as _d390
            _fapt = lambda a, l: _d390.d390_are_operatiuni(cs, schema, a, l, azi)
            from core import control_incrucisat as _ci_sal
            _f112 = lambda a, l: _ci_sal.are_salariat_activ_luna(cs, schema, a, l)   # [300] D112 din fapt, ca semaforul
            # [lotul 12, C162] la neplătitorul art.317, lunile D390 din aceeași sursă ca Control fiscal (`d390_luni_neplatitor`)
            # [lotul 13, 538 / 591] și declarațiile datorate din operațiile înregistrate (D301, D205), ca la Control fiscal
            from core import control_fiscal_api as _cf_fapt
            term = termene_api.termene_firma(vector, are_sal, depuse, azi, d390_fapt=_fapt, d112_fapt=_f112, restante=True,   # [719]
                                             d390_luni_neplatitor=lambda a: _ci_sal.d390_luni_neplatitor(cs, schema, a, azi),
                                             declaratii_fapt=lambda jos, zile: _cf_fapt.declaratii_fapt(cs, schema, vector, azi, jos=jos,
                                                                                                       sus_zile=zile))
            for _t in term:   # [432] predicatul unic, `luna_preluare.inainte`
                _t["inainte_de_preluare"] = _lp.inainte(_t["an"], _t.get("luna"), preluare)
            # [17.5-Z21, AC951.1] declarațiile din operații ale unei perioade din programul vechi: aceeași separare ca în Control fiscal
            # (`control_fiscal_api.separa_inainte_de_evidenta`, regula generării) — marcate, nu restanțe
            _marc = [dict(_t, _i=_i) for _i, _t in enumerate(term) if not _t["inainte_de_preluare"]]
            for _e in _cf_fapt.separa_inainte_de_evidenta(cs, schema, vector, _marc, [])[2]:
                term[_e["_i"]]["inainte_de_preluare"] = True
            # [15.1, 724] restanțele din Termene sunt EXACT cele din Control fiscal (`lipsa`: după luna preluării, fără „nu se datorează”, fără „de lămurit”):
            # aceeași sursă, nu un al doilea calcul. Termenele viitoare rămân cum erau.
            if restante_cf is not None:
                term = [_t for _t in term if not _t.get("restanta") or (str(_t["tip"]).lower(), _t["an"], _t.get("luna")) in restante_cf]
            # [P2] deschideFirma->meniuFirma cere {id, nume, cui, tip_firma} + [regim_card] regim_contabil
            # (contract STRICT in meniuFirma pe amandoua). Le avem din firma_profil (vector) prin primitiva.
            firme_eval.append({"tenant_id": tid, "nume": f.get("nume"), "cui": f.get("cui"),
                               "tip_firma": vector.get("tip_firma"),
                               "regim_contabil": regim_contabil(vector.get("tip_firma")), "termene": term,
                               "tva_inceput_mesaj": vector.get("tva_inceput_mesaj")})   # [17.5-K60, AC866]
    except Exception as e:
        # [T1] o firma care crapa NU dispare din ecran: gri cu temei (doctrina 23.07 — gri = "nu am putut", nu tacere).
        # [item4] numele tehnic al exceptiei merge DOAR in log (%r); pe ecran - temei citibil pentru contabil (DS cap.6).
        _LOG_VERDICT.warning("termene: evaluare esuata tenant %s -> gri (%r)", tid, e)
        # [P8] VERIFICARE RUPTA, nu necunoastere: masinaria a crapat, iar asta se spune ca atare -
        # altfel se amesteca pe ecran cu „nu am date", si nimeni nu mai stie unde sa se uite.
        # `eroare` sta in obiect pentru diagnostic; pe ecran ramane `cauza`, in limba omului.
        _n = _af.afirmatie(
            "verificare_rupta", "obligații fiscale",
            "Nu s-a putut evalua această firmă acum — a apărut o eroare internă. "
            "A fost notată; reîncearcă mai târziu sau anunță suportul.",
            eroare="%s: %s" % (type(e).__name__, e))
        _n["tenant_id"] = tid
        _n["nume"] = f.get("nume")
        _n["cauza"] = _n["motiv"]
        neevaluate.append(_n)
    return (firme_eval[0] if firme_eval else None,
            neevaluate[0] if neevaluate else None)


def recalculeaza_greu(tenant_id, schema, azi=None, ctx=None, nume=None, cui=None):
    """Recalculează `termene` și `control_fiscal` pentru o firmă.

    Chemată de lucrător / la invalidare, **niciodată dintr-o cerere interactivă**. Măsurat înainte
    de P2, la 1000 de firme, într-o singură cerere: `control-fiscal` — 278.882 de interogări, 12.001
    de conexiuni, **70,8 s**; `termene` — 8.000 de interogări, 3.001 de conexiuni, **12,9 s**.

    Calculul e CHEMAT EXACT CA ÎNAINTE (`control_fiscal_api.evalueaza_firma`,
    `uc_comun._construieste_contabil`, `_termene_una_firma` de deasupra), ca să nu existe două
    definiții ale aceleiași cifre. [E6, 14.09.2026] Primele două se cereau de la `main`, iar a
    treia trăia acolo; niciuna nu s-a rescris — s-au mutat la locul lor."""
    from core import db as _db
    from core.common import azi_ro as _azi_ro
    azi = azi or _azi_ro()

    with _db.get_conn() as c:
        v = versiuni_aspecte(c, tenant_id, list(ASPECTE_GRELE))
        incercari = {a: _incercari_curente(c, tenant_id, a) for a in ASPECTE_GRELE}
        if nume is None:
            with c.cursor() as cur:
                cur.execute("SELECT nume, cui FROM public.tenants WHERE id = %s", (tenant_id,))
                r = cur.fetchone()
            nume, cui = (r[0], r[1]) if r else (None, None)
        # CTX CU ACCES LA FIRMA. Doua sub-verificari din `_construieste_contabil` (stocuri, praguri
        # Intrastat) trec prin `_schema_sau_404(ctx, tenant_id)`; fara un utilizator care are acces,
        # ele cad pe „gri" cu 404 — adica verdictul firmei ar depinde de cine il cere. Se alege
        # administratorul cabinetului EI.
        if not (ctx or {}).get("uid"):
            with c.cursor() as cur:
                cur.execute(
                    "SELECT u.id FROM public.users u "
                    "  JOIN public.tenants t ON t.accounting_firm_id = u.accounting_firm_id "
                    " WHERE t.id = %s AND u.rol = 'admin_firma' AND u.activ "
                    " ORDER BY u.id LIMIT 1", (tenant_id,))
                r = cur.fetchone()
            ctx = {"uid": r[0]} if r else {"uid": None}

    valori, erori = {}, {}
    restante_cf = None   # [15.1, 724] restanțele din Control fiscal, pentru Termene (None = Control fiscal n-a putut fi evaluat)

    # ── control_fiscal ─────────────────────────────────────────────────────
    try:
        # [E6] Cele doua nume se cer de unde sunt, nu de la stratul HTTP: `_construieste_contabil`
        # traieste in `core/uc_comun.py` de la valul use-case (in `main` a ramas doar invelisul care
        # traduce refuzul in cod HTTP — inutil aici, lucratorul nu vorbeste HTTP), iar
        # `pastila_firma` in `core/common.py`, unde chiar e definita.
        from core import uc_comun as _uc_comun
        from core.common import pastila_firma
        from core import control_fiscal_api as _cf
        with _db.get_conn(schema) as cs:   # [C201] o singură conexiune (`evalueaza_firma`: conn_public = conn_schema)
            r = _cf.evalueaza_firma(cs, cs, tenant_id, schema, azi)
        contabil, _vc = _uc_comun._construieste_contabil(schema, tenant_id, ctx, azi.year, azi.month,
                                                         r.get("regim_tva_anaf"))
        restante_cf = {(str(e["tip"]).lower(), e["an"], e.get("luna")) for e in (r.get("lipsa") or [])}
        valori["control_fiscal"] = {
            "stare": pastila_firma(r["stare"], contabil),
            "lipsa": len(r.get("lipsa") or []), "urmarit": len(r.get("urmarit") or []),
            "neclar": len(r.get("neclar") or []), "contabil": contabil}
    except Exception as e:      # noqa: BLE001 — eroarea devine STARE declarată, nu tăcere
        erori["control_fiscal"] = "%s: %s" % (type(e).__name__, e)

    # ── termene — prin blocul EXTRAS din rută; el își deschide singur conexiunile ──
    try:
        ev, neev = _termene_una_firma({"id": tenant_id, "nume": nume, "cui": cui}, ctx, azi, restante_cf)
        valori["termene"] = {"eval": ev, "neevaluat": neev}
    except Exception as e:      # noqa: BLE001
        erori["termene"] = "%s: %s" % (type(e).__name__, e)

    with _db.get_conn() as c:
        for a, date in valori.items():
            scrie(c, tenant_id, a, date, v[a], epoca=epoca_pentru(a, azi),
                  stare_calcul=CALCUL_OK, incercari=0, urmatoarea_incercare=None)
        for a, mesaj in erori.items():
            n = incercari[a] + 1
            scrie(c, tenant_id, a, {"eroare": mesaj}, v[a], epoca=epoca_pentru(a, azi),
                  stare_calcul=CALCUL_EROARE, incercari=n,
                  urmatoarea_incercare=_urmatoarea_incercare(n))
        c.commit()
    return {"valori": valori, "erori": erori}


_FUNDAL = {"ruleaza": False, "din_nou": False}
_FUNDAL_LACAT = None


def recalculeaza_in_fundal():
    """[08.10.2026, decizia Costin U2] „Cardul de pe ecranul principal arată aceleași cifre ca fereastra, fără întârziere.”

    Cardul citea rezumatul lăsat de lucrătorul de la 5 minute; între o scriere și tura următoare firma apărea gri, cu 0, în timp ce
    fereastra calcula pe loc. Acum, după ORICE cerere de modificare reușită (middleware-ul din `main.py`), lotul rulează IMEDIAT,
    într-un fir de fundal: același `recalculeaza_lot`, același blocaj per firmă ca lucrătorul (deci nicio firmă nu se calculează de
    două ori). Citirea portofoliului rămâne o singură interogare (contractul P2, `core/test_p2_contract.py`) — recalcularea NU se
    mută în cererea de citire. Câte o rulare pe proces; o scriere venită în timpul ei cere încă o trecere, nu un fir nou.
    Oprită în suită (`ICONTA_FIRE_FUNDAL=0`, conftest; `db.fir_de_fundal`), unde un fir neașteptat ar face testele nedeterministe.
    Întoarce True dacă a pornit un fir."""
    global _FUNDAL_LACAT
    import threading
    from core import db as _db_fundal
    if not _db_fundal.fire_de_fundal_permise():
        return False
    if _FUNDAL_LACAT is None:
        _FUNDAL_LACAT = threading.Lock()
    with _FUNDAL_LACAT:
        if _FUNDAL["ruleaza"]:
            _FUNDAL["din_nou"] = True
            return False
        _FUNDAL["ruleaza"] = True

    def _lucru():
        while True:
            with _FUNDAL_LACAT:
                _FUNDAL["din_nou"] = False
            try:
                recalculeaza_lot()
            except Exception:  # noqa: BLE001 — firul nu are cui raporta; eroarea se LOGHEAZĂ, iar lucrătorul o reia
                _log().exception("[U2] recalcularea în fundal a eșuat; o reia lucrătorul de la 5 minute")
            with _FUNDAL_LACAT:
                if not _FUNDAL["din_nou"]:
                    _FUNDAL["ruleaza"] = False
                    return

    return _db_fundal.fir_de_fundal(_lucru, nume="firma_rezumat_fundal")


# ============================================================================
#  [723] LUCRĂTORUL DIN APLICAȚIE
# ============================================================================
#: La cât timp lucrătorul din aplicație reia tura (aceeași cadență ca cronul, 5 minute): `core/cron.py`, lângă `LOT_FIRMA_REZUMAT`.
INTERVAL_LUCRATOR_APLICATIE_SEC = _cron.INTERVAL_FIRMA_REZUMAT_APLICATIE_SEC


def inregistreaza_cod_viu(conn):
    """Scrie amprenta codului acestui proces ca „cod viu” (la pornirea aplicației, în blocul fail-closed)."""
    with conn.cursor() as cur:
        # upsert-ok: un singur rând (id = 1) — la fiecare pornire codul procesului viu îl înlocuiește pe al celui dinainte, intenționat
        cur.execute("INSERT INTO public.cod_aplicatie_viu (id, cod) VALUES (1, %s) "
                    "ON CONFLICT (id) DO UPDATE SET cod = EXCLUDED.cod, pornit_la = now()", (COD,))


def cod_viu(conn):
    """Amprenta codului procesului viu, sau None când nicio aplicație nu s-a înregistrat."""
    with conn.cursor() as cur:
        cur.execute("SELECT cod FROM public.cod_aplicatie_viu WHERE id = 1")
        r = cur.fetchone()
    return r[0] if r else None


def recalculeaza_supervizor():
    """Tura supervizorului (`supervizor_cache`), pe luna confruntată în Control fiscal — aceeași pentru cron și pentru lucrătorul din
    aplicație. Întoarce rezultatul lui `supervizor_cache.recalculeaza_lot` plus perioada (an, lună)."""
    from core import supervizor_cache as _sc
    from core.common import azi_ro as _azi_ro
    from core.control_fiscal_api import luna_confruntata as _luna_confruntata
    _azi = _azi_ro()
    _an_s, _luna_s = _luna_confruntata(_azi.year, _azi.month)
    return _an_s, _luna_s, _sc.recalculeaza_lot(_an_s, _luna_s)


def porneste_lucratorul_aplicatiei():
    """[723] Rezumatele firmelor se recalculează și din aplicație: o tură imediat după pornire, apoi la 5 minute, fără nicio acțiune a
    contabilului. Înainte, după o repornire (cod nou = epocă nouă, toate rezumatele învechite) cardurile Termene și Control fiscal
    așteptau numai cronul de pe discul serverului sau o scriere reușită; cât cronul nu mergea, sau citea alt cod decât procesul viu,
    toate firmele rămâneau „în recalculare”. Calculează cu codul PROPRIU al procesului (`COD`), deci epoca scrisă e cea pe care o
    verifică ecranele. Același `recalculeaza_lot` și același blocaj per firmă ca cronul: nicio firmă nu se calculează de două ori.
    Oprit în suită (`ICONTA_FIRE_FUNDAL=0`). Întoarce True dacă a pornit firul."""
    from core import db as _db_l
    if not _db_l.fire_de_fundal_permise():
        return False

    def _lucru():
        import time
        while True:
            try:
                recalculeaza_lot()
                recalculeaza_supervizor()
            except Exception:  # noqa: BLE001 — firul nu are cui raporta; eroarea se LOGHEAZĂ, iar tura următoare o reia
                _log().exception("[723] tura lucrătorului din aplicație a eșuat; o reia peste %d s", INTERVAL_LUCRATOR_APLICATIE_SEC)
            time.sleep(INTERVAL_LUCRATOR_APLICATIE_SEC)

    return _db_l.fir_de_fundal(_lucru, nume="firma_rezumat_aplicatie")


# ============================================================================
#  LUCRĂTORUL
# ============================================================================
#: Mărimea LOTULUI — `core/cron.py`, lângă `RITMURI`.
LOT_RECALCULARE = _cron.LOT_FIRMA_REZUMAT

#: Cheia spațiului de blocaje consultative. `pg_try_advisory_lock(cheie, tenant_id)` — un întreg
#: fix ales o dată; orice altă valoare ar merge, atâta timp cât e a NOASTRĂ și numai a noastră.
CHEIE_BLOCAJ = 0x1C0A7A

_LOG = None


def _log():
    global _LOG
    if _LOG is None:
        import logging
        _LOG = logging.getLogger("iconta.firma_rezumat")
    return _LOG


def ia_blocajul(conn, tenant_id):
    """`(luat, backend_pid)`. Blocaj de SESIUNE, luat pe conexiunea primită.

    **DE CE SE ÎNTOARCE ȘI PID-UL BACKENDULUI.** `pg_try_advisory_lock` e un blocaj de **sesiune**:
    îl ține conexiunea, nu tranzacția. Prima formă îl lua într-un `with get_conn()` și îl elibera
    în **alt** `with get_conn()` — două împrumuturi din pool, deci fără nicio garanție că e aceeași
    sesiune PostgreSQL. Când nu e, `pg_advisory_unlock` întoarce `false` pe o sesiune care nu ține
    nimic, iar blocajul rămâne agățat de prima conexiune, **la nesfârșit**, până când pool-ul o
    reciclează. *Un blocaj scurs nu se vede ca eroare: se vede ca o firmă care nu se mai
    recalculează niciodată.*

    PID-ul se citește ODATĂ CU luarea blocajului, în aceeași instrucțiune, și se compară la
    eliberare. Așa proba nu e „am folosit aceeași variabilă", ci „a fost același backend"."""
    with conn.cursor() as cur:
        cur.execute("SELECT pg_try_advisory_lock(%s, %s), pg_backend_pid()", (CHEIE_BLOCAJ, tenant_id))
        luat, pid = cur.fetchone()
    return bool(luat), pid


def lasa_blocajul(conn, tenant_id, pid_asteptat=None):
    """`True` dacă blocajul chiar a fost eliberat. **Rezultatul NU se înghite.**

    `pg_advisory_unlock` întoarce `false` când sesiunea curentă nu ține blocajul — adică exact
    simptomul defectului de mai sus. Se logează ca EROARE, cu tot ce trebuie ca să se poată
    diagnostica: firma, backendul care a luat, backendul care eliberează."""
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_unlock(%s, %s), pg_backend_pid()", (CHEIE_BLOCAJ, tenant_id))
        eliberat, pid = cur.fetchone()
    if pid_asteptat is not None and pid != pid_asteptat:
        _log().error("[P2] blocajul firmei %s a fost luat pe backendul %s și eliberat pe %s — "
                     "sesiuni DIFERITE, blocajul rămâne agățat de prima",
                     tenant_id, pid_asteptat, pid)
    if not eliberat:
        _log().error("[P2] pg_advisory_unlock(%s, %s) a întors FALSE pe backendul %s: sesiunea nu "
                     "ținea blocajul. Firma poate rămâne blocată pentru turele următoare.",
                     CHEIE_BLOCAJ, tenant_id, pid)
    return bool(eliberat)


def de_recalculat(conn, limita=LOT_RECALCULARE, azi=None, acum=None):
    """PERECHILE (firmă, aspect) care nu mai sunt curente. **Per aspect, nu per firmă.**

    **Ce repară.** Prima formă făcea `LEFT JOIN … WHERE r.tenant_id IS NULL OR r.versiune_sursa <>
    s.versiune`, cu join-ul pe `tenant_id` singur. O firmă care avea rânduri pentru 3 aspecte din 6
    producea 3 rânduri, toate cu versiunea potrivită — deci firma NU ieșea, iar cele 3 aspecte
    lipsă rămâneau `lipseste` **pentru totdeauna**. Se vedea pe ecran ca gri permanent, fără nicio
    eroare nicăieri. Acum se pleacă de la produsul (firme × aspecte), deci un aspect lipsă e la fel
    de vizibil ca unul învechit.

    Firmele sunt luate din `public.tenants` — sursa de adevăr despre ce firme există — nu din tabela
    de contoare: o firmă în care nu s-a scris niciodată n-are rând de contor, și tocmai ea e cea
    care n-a fost calculată deloc.

    Ordinea: erorile care și-au așteptat pasul de reîncercare intră ULTIMELE, ca o firmă care crapă
    în buclă să nu țină locul uneia care doar așteaptă."""
    from core.common import azi_ro as _azi_ro
    import datetime
    azi = azi or _azi_ro()
    acum = acum or datetime.datetime.now(datetime.timezone.utc)
    aspecte = list(TOATE)
    epoci = [epoca_pentru(a, azi) for a in aspecte]
    with conn.cursor() as cur:
        cur.execute(
            "WITH v AS ("
            "  SELECT s.tenant_id, m.aspect, sum(s.versiune)::bigint AS versiune "
            "    FROM public.firma_sursa_versiune s "
            "    JOIN public.firma_aspect_sursa m ON m.tabela = s.tabela "
            "   GROUP BY 1, 2) "
            "SELECT t.id, a.aspect, "
            "       (r.tenant_id IS NOT NULL AND r.stare_calcul = %s) AS e_eroare "
            "  FROM public.tenants t "
            " CROSS JOIN unnest(%s::text[], %s::text[]) AS a(aspect, epoca_acum) "
            "  LEFT JOIN public.firma_rezumat r "
            "         ON r.tenant_id = t.id AND r.aspect = a.aspect "
            "  LEFT JOIN v ON v.tenant_id = t.id AND v.aspect = a.aspect "
            " WHERE t.activ "
            "   AND (r.tenant_id IS NULL "
            "        OR r.versiune_sursa <> COALESCE(v.versiune, 0) "
            "        OR COALESCE(r.epoca, '') <> a.epoca_acum "
            "        OR (r.stare_calcul = %s "
            "            AND (r.urmatoarea_incercare IS NULL OR r.urmatoarea_incercare <= %s))) "
            " ORDER BY e_eroare ASC, t.id ASC, a.aspect ASC "
            " LIMIT %s",
            (CALCUL_EROARE, aspecte, epoci, CALCUL_EROARE, acum, limita))
        return [(tid, aspect) for tid, aspect, _e in cur.fetchall()]


def masura_backlog(conn, azi=None, acum=None):
    """CÂT de în urmă e modelul, într-o singură interogare. Pentru SLA, nu pentru decizii.

    **De ce nu ajunge numărul de perechi.** „1000 în așteptare" nu spune dacă ecranele mint de
    zece secunde sau de patru ore. Cifra care contează e **de cât timp așteaptă cea mai veche
    invalidare**.

    **Cum se măsoară, și de ce e un PLAFON SUPERIOR.** Nu ținem istoricul schimbărilor de sursă,
    deci nu știm clipa exactă în care o pereche a devenit învechită; știm doar `calculat_la` —
    când a fost ultima dată bună. Perechea a devenit învechită *după* acel moment, deci
    `acum - calculat_la` e **cel mult** cât așteaptă. Eroarea merge în direcția „pare mai vechi
    decât e", adică o alarmă mai devreme, niciodată una mai târzie. *Se scrie aici ca să nu se
    citească drept măsurătoare exactă.*

    Perechile care n-au fost calculate NICIODATĂ n-au `calculat_la`, deci n-au vârstă — se numără
    separat (`fara_calcul`), nu se topesc într-o medie."""
    from core.common import azi_ro as _azi_ro
    import datetime
    azi = azi or _azi_ro()
    acum = acum or datetime.datetime.now(datetime.timezone.utc)
    aspecte = list(TOATE)
    epoci = [epoca_pentru(a, azi) for a in aspecte]
    with conn.cursor() as cur:
        cur.execute(
            "WITH v AS ("
            "  SELECT s.tenant_id, m.aspect, sum(s.versiune)::bigint AS versiune "
            "    FROM public.firma_sursa_versiune s "
            "    JOIN public.firma_aspect_sursa m ON m.tabela = s.tabela "
            "   GROUP BY 1, 2), "
            "restante AS ("
            "  SELECT t.id AS tenant_id, a.aspect, r.tenant_id IS NULL AS fara_calcul, "
            "         r.calculat_la, r.stare_calcul "
            "    FROM public.tenants t "
            "   CROSS JOIN unnest(%s::text[], %s::text[]) AS a(aspect, epoca_acum) "
            "    LEFT JOIN public.firma_rezumat r "
            "           ON r.tenant_id = t.id AND r.aspect = a.aspect "
            "    LEFT JOIN v ON v.tenant_id = t.id AND v.aspect = a.aspect "
            "   WHERE t.activ "
            "     AND (r.tenant_id IS NULL "
            "          OR r.versiune_sursa <> COALESCE(v.versiune, 0) "
            "          OR COALESCE(r.epoca, '') <> a.epoca_acum "
            "          OR r.stare_calcul = %s)) "
            "SELECT count(*), count(DISTINCT tenant_id), "
            "       count(*) FILTER (WHERE fara_calcul), "
            "       count(*) FILTER (WHERE stare_calcul = %s), "
            "       min(calculat_la) "
            "  FROM restante",
            (aspecte, epoci, CALCUL_EROARE, CALCUL_EROARE))
        perechi, firme, fara_calcul, in_eroare, cea_mai_veche = cur.fetchone()
    varsta = None
    if cea_mai_veche is not None:
        varsta = max(0, int((acum - cea_mai_veche).total_seconds()))
    return {"perechi_restante": perechi, "firme_restante": firme,
            "fara_calcul": fara_calcul, "in_eroare": in_eroare,
            "cea_mai_veche_calculat_la": cea_mai_veche,
            "vechime_maxima_sec": varsta}


def recalculeaza_lot(limita=LOT_RECALCULARE, azi=None, ctx=None, opreste=None):
    """Lucrătorul: ia perechile (firmă, aspect) învechite și le recalculează.

    **BLOCAJ, ca două ture să nu lucreze aceeași firmă.** Turele pornesc la 5 minute; o firmă mare
    poate depăși intervalul, iar a doua tură ar recalcula-o în paralel — două calcule scumpe pentru
    același rezultat, și o cursă la scriere. `pg_try_advisory_lock` e **neblocant**: dacă altcineva
    ține firma, tura o sare și trece la următoarea. Blocajul e per FIRMĂ, nu per aspect, fiindcă
    aspectele grele partajează aceeași trecere de calcul.

    **OPRIRE CURATĂ.** `opreste()` e întrebat între firme; la `True`, tura se încheie și RAPORTEAZĂ
    cât a apucat. Nu se abandonează o firmă la jumătate: o firmă începută se termină. Ce n-a apucat
    rămâne invalidat, deci tura următoare îl ia — starea din bază e singurul jurnal de care are
    nevoie, și de-aia nu există unul separat.

    **BACKLOG MARE.** Lotul mărginește o tură, nu munca totală: la 1000 de firme × 5 aspecte, o
    tură ia primele 200 de perechi și restul rămân pentru turele următoare, în ordinea din
    `de_recalculat`. Raportul spune `ramase`, ca un backlog care nu scade să fie vizibil."""
    import time as _time
    from core import db as _db
    from core.common import azi_ro as _azi_ro
    azi = azi or _azi_ro()
    _t0 = _time.time()

    with _db.get_conn() as c:
        perechi = de_recalculat(c, limita, azi=azi)

    pe_firma = {}
    for tid, aspect in perechi:
        pe_firma.setdefault(tid, []).append(aspect)

    r = {"perechi": len(perechi), "firme": len(pe_firma), "recalculate": 0, "erori": 0,
         "sarite_blocate": 0, "blocaje_neeliberate": 0, "fara_firma": [], "oprit": False}

    for tid, aspecte in pe_firma.items():
        if opreste and opreste():
            r["oprit"] = True
            break
        # ┌────────────────────────────────────────────────────────────────────────┐
        # │ IMPORTANT — NU „OPTIMIZA" BLOCUL ĂSTA.                                 │
        # │ `pg_advisory_lock` e la nivel de SESIUNE, nu de tranzacție. `lock_conn` │
        # │ TREBUIE ținută împrumutată din pool până DUPĂ `pg_advisory_unlock`.     │
        # │                                                                        │
        # │ Forma tentantă și GREȘITĂ, care a existat aici și a fost reparată la    │
        # │ auditul din 08.09.2026:                                                │
        # │     iei lock -> întorci conexiunea în pool -> calculezi ->              │
        # │     iei ALTĂ conexiune -> unlock                                        │
        # │ Atunci `pg_advisory_unlock` întoarce `false` pe o sesiune care nu ține  │
        # │ nimic, iar blocajul rămâne agățat de prima conexiune până la reciclare. │
        # │ Nu se vede ca eroare: se vede ca o firmă care nu se mai recalculează.   │
        # │ Gardat de `core/test_p2_infrastructura.py` — a se păstra permanent.     │
        # └────────────────────────────────────────────────────────────────────────┘
        # ── BLOCAJUL SE IA ȘI SE ELIBEREAZĂ PE ACEEAȘI CONEXIUNE ──────────────────
        # `lock_conn` rămâne împrumutată din pool pe TOATĂ durata recalculării firmei. Costă un loc
        # în pool (recalcularea grea mai deschide două), dar e singura formă în care un blocaj de
        # sesiune înseamnă ceva. Vezi `ia_blocajul` pentru ce se întâmpla înainte.
        with _db.get_conn() as lock_conn:
            luat, pid_lock = ia_blocajul(lock_conn, tid)
            if not luat:
                r["sarite_blocate"] += 1
                continue
            try:
                # Lista perechilor este anterioară blocajului. Curățarea poate să fi
                # retras între timp firma. Identitatea se citește abia sub blocaj.
                with lock_conn:
                    with lock_conn.cursor() as cur:
                        cur.execute("SELECT schema_name, nume, cui FROM public.tenants WHERE id = %s", (tid,))
                        firma = cur.fetchone()
                # [C201] Tranzacția de citire s-a încheiat. Blocajul este ținut pe
                # aceeași sesiune pe durata calculului, inclusiv după commit.
                if firma is None:
                    r["fara_firma"].append(tid)
                    continue
                schema, nume, cui = firma
                usoare = [a for a in aspecte if a in ASPECTE_USOARE]
                if usoare:
                    x = recalculeaza_firma(tid, schema, aspecte=usoare, azi=azi)
                    r["erori"] += len(x["erori"])
                    r["recalculate"] += len(x["valori"])
                if [a for a in aspecte if a in ASPECTE_GRELE]:
                    # cele două grele se produc printr-o singură trecere; se cer amândouă chiar dacă
                    # doar unul e învechit — a doua oară ar costa la fel de mult
                    x = recalculeaza_greu(tid, schema, azi=azi, ctx=ctx, nume=nume, cui=cui)
                    r["erori"] += len(x["erori"])
                    r["recalculate"] += len(x["valori"])
            finally:
                # `finally`, deci și când recalcularea ridică, și când tura e abandonată. Un blocaj
                # nelăsat ar face firma să pară „în lucru" pentru totdeauna.
                if not lasa_blocajul(lock_conn, tid, pid_lock):
                    r["blocaje_neeliberate"] += 1

    with _db.get_conn() as c:
        b = masura_backlog(c, azi=azi)
    r["ramase"] = b["perechi_restante"]
    r["firme_ramase"] = b["firme_restante"]
    r["fara_calcul"] = b["fara_calcul"]
    r["in_eroare"] = b["in_eroare"]
    r["vechime_maxima_sec"] = b["vechime_maxima_sec"]
    r["secunde"] = round(_time.time() - _t0, 3)  # round-ok: indicator (procent / durată / rație), nu sumă fiscală
    return r


# ============================================================================
#  PUNCT DE INTRARE — `python3 -m core.firma_rezumat`, din cron, la 5 minute
# ============================================================================
def main():
    """Recalculează perechile învechite. Bate deadman-ul, ca orice job de fundal.

    **De ce la 5 minute și nu o dată pe zi:** rezumatul e ce vede contabilul pe ecranul de portofoliu.
    O firmă atinsă la 9:05 n-are de ce să apară gri până a doua zi.

    **OPRIREA.** `SIGTERM`/`SIGINT` nu omoară tura la mijlocul unei firme: pun un steag pe care
    bucla îl citește între firme. O firmă lăsată necalculată rămâne invalidată, deci tura următoare
    o ia — *singura stare de care are nevoie lucrătorul e cea din bază*."""
    import signal
    from core import cron as _cron, db as _db
    _db.init_pool()

    # [723] discul ≠ procesul viu: nu scriu epoca altui cod peste cea a aplicației (lucrătorul ei din aplicație calculează cu codul viu)
    with _db.get_conn() as _c_viu:
        _viu = cod_viu(_c_viu)
    if _viu and _viu != COD:
        print("[723] codul de pe disc (%s) nu e cel al aplicației vii (%s): nu recalculez; recalculează aplicația" % (COD, _viu))
        return 0

    stop = {"cerut": False}

    def _cere_oprirea(semnal, cadru):
        stop["cerut"] = True
        print("oprire cerută (semnal %s) — termin firma curentă și ies" % semnal, flush=True)

    for s in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(s, _cere_oprirea)
        except (ValueError, OSError):
            pass                            # fără fir principal (test) — nu e motiv de eșec

    r = recalculeaza_lot(opreste=lambda: stop["cerut"])
    try:
        _cron.bate("firma_rezumat")
    except Exception as e:      # noqa: BLE001 — bătaia lipsă nu are voie să pice recalcularea
        print("avertisment: bataia deadman a esuat: %s" % e)
    # Linia de METRICI, cu numele cerute de audit. E o REDARE a raportului de mai sus, nu o a
    # doua sursă: fiecare cifră vine din aceeași cheie a dicționarului. `p2_oldest_pending_age_
    # seconds` e un PLAFON SUPERIOR — vezi `masura_backlog`.
    print("p2_worker_selected=%(perechi)d p2_worker_processed=%(recalculate)d "
          "p2_worker_remaining=%(ramase)d p2_worker_errors=%(erori)d "
          "p2_worker_locked_skips=%(sarite_blocate)d "
          "p2_worker_unlock_failures=%(blocaje_neeliberate)d "
          "p2_worker_duration_seconds=%(secunde)s "
          "p2_oldest_pending_age_seconds=%(vechime_maxima_sec)s "
          "p2_worker_firms=%(firme)d p2_pending_never_computed=%(fara_calcul)d "
          "p2_pending_in_error=%(in_eroare)d p2_worker_stopped=%(oprit)s "
          "p2_worker_orphan_counters=%(fara_firma)s" % r)
    # [deficiența 484, lotul 12] SUPERVIZORUL își calculează aici rezultatul persistat (`supervizor_cache`), pe aceeași tură de 5 minute.
    # De la P1 (08.09.2026) ecranul /supervizor CITEȘTE `public.supervizor_rezultat`, dar `supervizor_cache.recalculeaza_lot` — lucrătorul
    # lui — nu-l chema nimeni: fiecare firmă stătea la „rezultatul nu a fost calculat încă”, adică confruntarea dintre declarații nu rula
    # niciodată pentru contabil. Luna e cea confruntată în Control fiscal (`control_fiscal_api.luna_confruntata`), aceeași pe care o
    # citește ecranul (`uc_supervizor`). Un eșec aici nu oprește modelul de portofoliu: se scrie, iar tura următoare reia firmele rămase.
    if not stop["cerut"]:
        try:
            _an_s, _luna_s, _rs = recalculeaza_supervizor()
            print("supervizor_perioada=%04d-%02d supervizor_invalidate=%d supervizor_recalculate=%d supervizor_fara_firma=%d"
                  % (_an_s, _luna_s, _rs["invalidate"], _rs["recalculate"], len(_rs["fara_firma"])))
        except Exception as e:      # noqa: BLE001 — eroarea se scrie; tura următoare o reia
            print("supervizor_eroare=%s: %s" % (type(e).__name__, e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
