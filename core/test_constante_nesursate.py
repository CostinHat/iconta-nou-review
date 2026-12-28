# -*- coding: utf-8 -*-
"""CLICHET (20.08.2026): clasa constantelor fiscale nesursate din PRODUCȚIE nu mai crește.

DE CE UN CLICHET ȘI NU UN XFAIL. Inventarul de pe 31.07 a fost scris ca `xfail` — a *înregistrat*
datoria, n-a *împiedicat-o*. Opt zile mai târziu clasa a produs a cincea apariție. Un xfail e o
notiță; un clichet e o poartă. Datoria existentă rămâne (126 la instalare), dar nu se mai poate mări,
iar arderea ei e vizibilă: fiecare scădere se coboară în BASELINE, deci progresul e ireversibil.

PER FIȘIER, nu global — altfel o reparație într-un modul ar plăti pentru o încălcare nouă în altul,
și totalul ar sta pe loc arătând verde.

CE MĂSOARĂ. `core/scan_constante.py`: literali numerici din modulele fiscale, clasificați după unde
LOCUIESC (constantă de modul / default la lookup / default de parametru / Decimal literal / nume
fiscal), apoi împărțiți după strămoșul sintactic în A=sursat (are `Temei`), B=nomenclator (cod din
XSD/algoritm), C=nesursat, D=precizie, E=temei în proză. C e ținta.

DIMENSIUNEA CLASEI: 85 vizibile în teste (inventarul 31.07) + 98 în producție. Partea invizibilă e
tot mai mare decât cea văzută. Termenele de depunere — motivul pentru care s-a pornit — sunt 3 din
98 (al patrulea, ziua 30 a lui D394, e sursat în proza antetului lui `scadente.py`).

RECALCULAT 20.08(d): prima măsurătoare a dat C=126, dar ea însăși avea o clasă nedistinsă — temei
PREZENT, dar în PROZĂ, nu ca obiect `Temei`. `cote_tva.py` reproduce art. 291 CF în antet și e pe
`_TVA_EXCLUSE` în verificator, și totuși scanul îl raporta nesursat. 28 din cele 126 erau de fapt
sursate în proză; clichetul coboară cu ele. Măsurătoarea a trebuit măsurată înainte de a arde
clichetul după ea — altfel 28 de reparații ar fi fost făcute pe cazuri care nu erau stricate.
"""
import pytest

from core import scan_constante

# Instalat 20.08.2026, COBORÂT 20.08(d) de la 126 la 98 după distingerea clasei E (temei în proză).
# Se coboară pe măsură ce constantele primesc temei. Nu se ridică.
# Ieșite complet: `cote_tva.py` (2) și `d300.py` (5) — amândouă își citează actul în antet, per
# valoare. Coborâte: d394 9->2, d212_engine 13->11, d101 8->7, d104 4->0, salarizare 19->18.
# RIDICAT 133 -> 134 la 01.09.2026, DELIBERAT si cu motivul: pragul Intrastat a intrat in registru
# (Costin), iar `intrastat.py` a intrat astfel in domeniul scanului. Ce a devenit vizibil e
# `PRAG_ATENTIE = Decimal("0.80")` — pragul NOSTRU de avertizare la 80%, nu o valoare din lege.
#
# *O crestere de clichet produsa de LARGIREA DOMENIULUI nu e o regresie, dar nici nu se strecoara:
# se scrie cu ce anume a crescut si de ce.* Drumul de coborare nu e o reparatie fiscala — nu e nimic
# de reparat —, ci o clasa pentru valorile OPERATIONALE din `core/`, care azi nu exista (exista doar
# `_OPERATIONALE`, limitata la radacina).
#
# Cealalta constanta nou-vazuta, `Decimal("0.1")` de pe `.quantize()`, NU a intrat in clichet: e
# precizie, clasa D, iar lista de precizie a fost completata — `scan_constante._este_precizie`.
# RIDICAT 134 -> 136 la 12.09.2026, DELIBERAT si cu motivul, in aceeasi clasa cu intrarea lui
# `intrastat.py`: **largirea domeniului, nu datorie noua**. Valul 1 al lui P6 a mutat contractul de
# blocare la autentificare din `main.py` in `core/stare_partajata.py` — `PRAG_ESECURI = 5` si
# `FEREASTRA_ESECURI_SEC = 900`. Cele doua valori EXISTAU si inainte, ca literale in `_login_blocat`
# din `main.py`, unde scanul de clasa C nu se uita (e restrans la `core/`). Deci ce s-a schimbat nu e
# numarul lor, ci faptul ca au devenit VIZIBILE — si asta e un castig, nu o pierdere.
#
# Zero fiscale: sunt o regula de produs (cate esecuri, in cate minute), fara act normativ de citat.
# `CITARE` recunoaste numai citari legale, deci nu pot deveni clasa E fara sa mint despre ce sunt.
# Drumul de coborare ramane acelasi ca la `intrastat.py`: o clasa pentru valorile OPERATIONALE din
# `core/`, care azi nu exista.
# RIDICAT 136 -> 138 la 12.09.2026 (valul 2 P6), ACEEASI CLASA: `curs_bnr._PREDARE_TTL_SEC = 60`
# si `_PREDARE_MAX = 256` — termenul si plafonul INVALIDARII pe care predarea BNR n-o avea deloc
# pana azi. Sunt parametri operationali, nu valori din lege; `CITARE` recunoaste numai citari
# legale, deci n-au cum sa devina clasa E fara sa mint despre ce sunt.
#
# DE CONSEMNAT, fiindca e a DOUA oara intr-o singura zi: si `stare_partajata.py`, si
# `curs_bnr.py` au crescut clichetul pentru acelasi motiv — **nu exista o clasa pentru valorile
# OPERATIONALE din `core/`**. Gaura e numita inca de la 01.09 (v. comentariul lui `intrastat`),
# iar azi a produs patru unitati de datorie care nu sunt datorie fiscala. Cat timp clasa
# lipseste, fiecare prag de infrastructura mutat in `core/` va arata ca o constanta fiscala
# nesursata — si drumul de coborare al clichetului va cere, de fapt, ALT instrument.
# [P7 · valul use-case, 13.09.2026] `uc_tenants.py: 1` — si e o GAURA STRUCTURALA INCHISA, nu o
# datorie noua. Comentariul de mai sus (l. ~217) spunea: *„o cota scrisa maine direct intr-o ruta din
# `main.py` n-ar fi prinsa; gaura e structurala"*. Valul a mutat corpurile rutelor in `core/uc_*.py`,
# deci scanul le vede. Cazul, numit: `uc_tenants.py` l.2419 `Decimal("0.01")` — toleranta de
# rotunjire a unei comparatii, scrisa in ruta INAINTE de val, neatinsa de el; se regaseste in
# `git show HEAD:main.py`. Clichetul urca cu 1 fiindca DOMENIUL a crescut, nu codul.
BASELINE = {
    # [decizii 07.10 pct.4, 07.10.2026] `salariati_import_api.py` 2 -> 1: implicitul de 4 ore/zi la norma partiala a disparut —
    #     orele se cer explicit din fisier (randul fara ele se refuza, numit), nu se mai presupun.
    # [lotul 07.10 B, 07.10.2026] `d406_stocuri.py` 1 -> 0 (scos din dictionar): precizia e acum DERIVATA (orice 10^-k pe
    # `.quantize`), nu enumerata — literalul de acolo era o pozitie zecimala (`scan_constante._este_precizie`).
    # [E1, 14.09.2026] 2 -> 4: `PRAG_RITM = 5` si `FEREASTRA_RITM_SEC = 900`. NU sunt valori noi
    # — sunt chiar cele care traiau in `main.py` ca argumente implicite ale limitatorului
    # (`maxreq=5, fereastra=900`), iar scanul nu le vedea acolo: isi declara domeniul ca fiind
    # `core/`. Mutandu-le langa interogarea care le foloseste, au intrat in domeniu. Clichetul urca
    # fiindca instrumentul VEDE mai mult, nu fiindca s-a scris o cifra noua — aceeasi clasa ca la
    # valul use-case. Sunt praguri OPERATIONALE (anti-abuz), din aceeasi familie cu `PRAG_ESECURI`
    # si `FEREASTRA_ESECURI_SEC`, cele doua care formau clichetul de pana acum.
    "stare_partajata.py": 4,
    # [R1 registrul unic, 10.10.2026] 0 -> 1: `cont_valid.apropiate(..., n=3)` — numărul de conturi sugerate la un refuz, prag
    #     OPERAȚIONAL. Fișierul a intrat în domeniu fiindcă registrul VEDE mai mult: valoarea 3 (`d212.COTA_TRANSFER_PANA_3_ANI`,
    #     CF art.111 alin.(1) lit.a) a intrat în `COTE` cu constantele ancorate, iar un implicit egal cu o valoare din registru aduce
    #     modulul în scan (`_poarta_valoare_de_registru`). Nu e o cifră nouă — aceeași clasă ca E1 de mai sus.
    "cont_valid.py": 1,
    "curs_bnr.py": 2,
    "intrastat.py": 1,
    # [DECIZII 65, 22.09.2026] `verifica_vies(timeout=15)` — timeout de retea (tehnic, nu fiscal).
    # intracomunitar.py a intrat in scanul fiscal cand a capatat codurile de cont payer-aware
    # (note_taxare_inversa). Aceeasi clasa cu TTL-urile/ferestrele operationale deja in clichet.
    "intracomunitar.py": 1,
    "uc_tenants.py": 2,
    # [lotul „Retest 08.10”, 08.10.2026] 0 -> 1, LARGIREA DOMENIULUI (aceeasi clasa ca intrastat/uc_tenants): etichetele pentru om
    # ale campurilor D406/D394 (pct.5 si pct.14: „partener_id, partener_nume, self_billing” -> „Cod partener”, …) au urcat
    # densitatea de vocabular fiscal a modulului peste `PRAG_SEMNAL`, deci scanul il vede. Ce a devenit vizibil e
    # `LIMITA_RANDURI = 500` — cate randuri arata o sectiune din „Din ce e facuta declaratia” inainte sa se taie (si sa spuna ca s-a
    # taiat). Operational, nu fiscal; nu e nimic de citat.
    "declaratii_componente.py": 1,
    # [17.10.2026, comanda 7.2] OPERAȚIONALE, nu fiscale (nimic de citat): `notificari_termene.ZILE_INAINTE = 3` (cu câte zile înaintea
    # termenului vine notificarea) și `ORA = 8` (ora după care rulează, o dată pe zi); `uc_coada.MAX_NUMITE = 8` (câte documente nevalidate
    # se numesc într-un mesaj, restul se numără) și `MAX_APROBARI_DEODATA = 200` (de dinainte: câte elemente se validează într-o cerere),
    # devenit vizibil când textele noi ale cozii au urcat densitatea de vocabular fiscal a modulului peste `PRAG_SEMNAL`.
    "notificari_termene.py": 2, "uc_coada.py": 1,
    # [18.10.2026, comanda 8.1] MUTAT, nu nou: `MAX_NUMITE = 8` stă acum în `coada_api`, lângă `nevalidate_acum` (singura definiție;
    # `uc_coada.MAX_NUMITE` e alias), deci `uc_coada` coboară 2 -> 1 și `coada_api` urcă 0 -> 1. Operațional, nimic de citat.
    "coada_api.py": 1,
    # COBORAT 01.10.2026 (Pachet FiscalOS §2): constantele ancorate cu `common.ancoreaza(..., Temei(...))`
    # - casa 6->0 (7 plafoane Legea 70/2015, inclusiv PLAFON_PLATA_CC_TOTAL nou din §3), d101 6->5 (COTA_STANDARD,
    # CF art.17), d101g 1->0, salarizare 18->17 (PRAG_VENIT_DEDUCERE, CF art.77 alin.3). Clasa E (temei in proza)
    # a coborat si ea: bacsis/cote_tva/taxare_inversa/d101.PRAG_IMCA/d394.COTE/d100.PRAG_BRENT -> A.
    # COBORAT 23.08.2026 dupa R26: cele 25 de defaults cu literalul 21 au fost SCOASE, iar
    # clichetul a cerut singur coborarea (`test_baseline_nu_e_stat`). C: 162 -> 134.
    # [18.10.2026, comanda 8.2, deficiența 347] `asociati_import_api.py` 1 -> 0 și `salariati_import_api.py` 1 -> 0 (scoase din dicționar):
    # copiile locale ale validării CNP (cheia de control, tabela secolelor) au ieșit — amândouă trimit la sursa unică `identitate.valideaza_cnp`.
    "asistenti_api.py": 3, "audit_preluare.py": 1,
    "beneficii_api.py": 1, "casa.py": 0, "cashflow.py": 2, "common.py": 8,
    "contracte_speciale.py": 3, "control_fiscal_api.py": 1, "control_incrucisat.py": 1,
    "cor_api.py": 2, "d101.py": 3, "d101g.py": 0, "d108.py": 1, "d169.py": 1, "d169n.py": 1,
    "d205.py": 0, "d212_engine.py": 11, "d216.py": 2, "d394.py": 2, "d402.py": 3,
    "d403.py": 5, "d406.py": 5, "d406_active.py": 7, "d407.py": 2,
    "decontari_asociati.py": 1, "deconturi.py": 1, "duk.py": 2, "efactura_send.py": 1,
    "factura_pdf.py": 1,
    # [17.5-Z25, 28.12.2026] operaționale, nu fiscale: `facturare_cabinete.py` 3 (scadența facturii de abonament, 15 zile, și cele două limite de
    # citire ale ecranului de administrare); `monitor_fiscal.py` 4 -> 5 (`acte_portal(pagini=20)`, câte pagini de rezultate se citesc)
    "facturare_cabinete.py": 3, "monitor_fiscal.py": 5, "motor.py": 2, "notificari.py": 2, "notificari_scadenta.py": 2,
    "ong.py": 2, "produse_api.py": 0, "provizioane.py": 1, "salariati_api.py": 1,
    "salarizare.py": 18, "scadentar.py": 2, "scadente.py": 3,
    "scan_constante.py": 1, "sponsorizari.py": 3, "stat_plata_api.py": 1, "termene_api.py": 1,
    "tva_agricultori.py": 3, "tva_aur.py": 1, "tva_marja_turism.py": 0,   # [lotul 13, 515] 1 -> 0: cota implicită a componentei scoasă
    # [17.10.2026, lotul 7] +5, DELIBERAT si cu motivul — aceeasi clasa OPERATIONALA: `monitor_fiscal.py` 1 -> 4 (`PORTAL_ZILE = 45` =
    # fereastra de zile in care se cauta actele noi pe portalul legislativ, `PORTAL_MAX_ACTE = 25` = cate acte noi se citesc la o rulare,
    # `pagini=20` = cate pagini de rezultate se parcurg, 2.6); `notificari.py` 0 -> 2 (`INTERVAL_SEC = 30` = pasul buclei de livrare,
    # `LOT = 20` = cate notificari pleaca la un pas, 2.1). Niciuna nu e valoare fiscala; nu e nimic de citat.
    # [lot 06.10, 06.10.2026] +2, DELIBERAT si cu motivul — aceeasi clasa OPERATIONALA numita mai sus (nu exista inca o clasa
    # pentru ea): `ghid_teme.py` l.108 `n=6` = cate ghiduri inrudite arata o pagina publica (navigare); `repo_firma_profil.py`
    # l.122 `limita=200` = cate randuri din jurnalul Date firma intoarce ecranul. Niciuna nu e valoare fiscala; amandoua
    # fisierele intra in domeniu fiindca vorbesc despre fiscal (temele ghidurilor; campurile firmei).
    "ghid_teme.py": 1, "repo_firma_profil.py": 1,
    # [lotul 12, deficiența 599] 0 -> 1, LARGIREA DOMENIULUI, aceeași clasă cu `declaratii_componente.py` (Retest 08.10) — și aceeași
    # cauză: `NF` caută „tichet” fără graniță de cuvânt, deci „e-TICHET-a” se numără drept vocabular fiscal. Citirea firmei din antetul
    # fișierului (`firma_din_antet`, `_eticheta_firma`, `_identitate_cu_eticheta`) a urcat `import_tabel.py` de la 16 la 38 de potriviri
    # `NF` (29 sunt „eticheta”), peste `PRAG_SEMNAL`. Ce a devenit vizibil e `RANDURI_CAUTATE_ANTET = 20` — câte rânduri de la începutul
    # fișierului se cercetează după antet (exista neschimbată înainte de lot, d850db00:core/import_tabel.py:273). OPERAȚIONAL, nu fiscal; nimic de citat,
    # iar un nume din `NOM` ar minți despre ce e. Drumul de coborâre: granița de cuvânt în `NF` (scoate și `declaratii_componente.py`).
    "import_tabel.py": 1,
    # [lotul 13, 643 + 576] LARGIREA DOMENIULUI, aceeași clasă OPERAȚIONALĂ (nimic de citat): `alerta_load.py` 0 -> 3 — pragurile alertei de
    # sănătate MUTATE din `main.py` (în afara domeniului scanului) lângă `prag(cpu)`, ca ecranul Sănătate server să le arate (643):
    # `PRAG_RAM_PROCENT = 75`, `PRAG_DISC_PROCENT = 75`, iar textul nou a urcat densitatea `NF` peste `PRAG_SEMNAL`, deci a devenit vizibil și
    # `FARA_TESTE_MIN = 30` (exista neschimbat); `tipare_api.py` 0 -> 2 — `PRAG_ANALIZA = 5` (sub câte respingeri ale omului analiza AI nu
    # se cere, „prea puține cazuri”, 576) și `PRAG_SISTEMATIC = 3` (de la câte cazuri un motiv se poate numi „sistematic”). Niciuna nu e
    # valoare fiscală.
    "alerta_load.py": 3, "tipare_api.py": 2,
    # [lotul 13, zona portal] LARGIREA DOMENIULUI, aceeași clasă OPERAȚIONALĂ (nimic de citat): `notificari_api.py` 0 -> 1 — `def lista(…,
    # limita=50)`, câte notificări întoarce clopoțelul (paginare), NESCHIMBAT de la a632ffa2. A intrat în domeniu fiindcă registrul a
    # primit valoarea 50 (zona decl, 7a1be4ab: `verificare_bun_simt.COTA_VENITURI_FARA_SCHIMB_INFORMATII` 50% și `PRAG_D318_EUR_AN` 50 euro),
    # iar `_poarta_valoare_de_registru` trage în domeniu orice modul cu un default egal cu o valoare din registru. Nu e valoare fiscală;
    # un nume din `NOM` ar minți despre ce e.
    "notificari_api.py": 1,
    # [17.5-Z19, 24.12.2026, C492] RIDICAT, DELIBERAT și cu motivul: testul nu e în nucleul porții, deci n-a rulat între loturi; pe E 37f2b8ef
    # (17.5-Z18 publicat, înaintea codului Z19) pica deja pe 22 de fișiere. Valorile sunt cele MĂSURATE PE E, egale pe C — nicio constantă
    # nouă a lotului nu intră aici (singura, `contracte_speciale.py` `maxim = 25`, are sursa în proză). Ridicate în loc: d216.py, salarizare.py, tva_agricultori.py, uc_tenants.py.
    # Lotul l-a adus în poartă fiindcă patch-ul coboară `d101.py` 5 -> 3. Datoria rămâne numită (C492) și de aici nu mai poate crește.
    "audit_statutar.py": 4,
    "avans_bancar.py": 2,
    "baza_cm.py": 1,
    "canal_intern.py": 1,
    "d230.py": 1,
    "declaratii_api.py": 3,
    "efactura_import.py": 2,
    "ghid_poarta.py": 2,
    "jurnal_actiuni.py": 2,
    "migrare_17_5_k56.py": 1,
    "reconciliere_api.py": 3,
    "registru_evidenta_fiscala.py": 1,
    "repo_contabilitate.py": 1,
    "rip_api.py": 1,
    "rulaje_preluate.py": 2,
    "stocuri_cv_api.py": 1,
    "uc_comun.py": 1,
    "uc_portal.py": 2,
}


@pytest.fixture(scope="module")
def inv():
    return scan_constante.inventar()


def _pe_fisier(inv):
    d = {}
    for h in inv:
        if h["cls"] == "C":
            d[h["f"]] = d.get(h["f"], 0) + 1
    return d


def test_clichetul_nu_creste(inv):
    """Miezul. Un fișier nou fiscal pornește de la 0 — orice constantă nesursată în el pică."""
    acum = _pe_fisier(inv)
    crescut = []
    for f, n in sorted(acum.items()):
        lim = BASELINE.get(f, 0)
        if n > lim:
            noi = [h for h in inv if h["cls"] == "C" and h["f"] == f][lim:]
            crescut.append("  %s: %d > %d  (ex: l.%s `%s` — %s)"
                           % (f, n, lim, noi[0]["l"], noi[0]["v"], noi[0]["txt"][:60]) if noi
                           else "  %s: %d > %d" % (f, n, lim))
    assert not crescut, (
        "constante fiscale NESURSATE în plus față de clichet:\n" + "\n".join(crescut)
        + "\n\nRemediu: atașează un `Temei(...)` (vezi common.COTE) sau mută valoarea în registru."
        + "\nDacă e nomenclator (cod din XSD, pondere de checksum), botează-l ca atare — vezi"
        + " scan_constante.NOM — și scrie de unde vine.")


def test_baseline_nu_e_stat(inv):
    """Anti-datorie-stătută: dacă un fișier a coborât, BASELINE trebuie coborât cu el."""
    acum = _pe_fisier(inv)
    stat = ["  %s: clichet %d, real %d" % (f, n, acum.get(f, 0))
            for f, n in sorted(BASELINE.items()) if acum.get(f, 0) < n]
    assert not stat, (
        "clichetul e mai larg decât realitatea — coboară-l, altfel datoria poate reveni tăcut:\n"
        + "\n".join(stat))


# ─────────── ANTI-VACUU: calibrare în PATRU direcții ───────────
# O singură țintă lasă scanul să treacă pe gol în celelalte. Prima versiune a scanului a picat pe
# `25`; a doua a trecut `25` dar a pus `4050` (care ARE Temei) în nesursate; a treia a raportat
# `cote_tva.py` nesursat deși modulul reproduce art. 291 CF. Fiecare direcție a picat efectiv o dată
# în construcție — de-aia sunt toate patru aici, nu doar cea care a picat ultima.

def _clasa(inv, fisier, valoare, casa=None):
    r = [h for h in inv if h["f"] == fisier and h["v"] == valoare and (casa is None or h["casa"] == casa)]
    return r[0]["cls"] if r else None


def test_calibrare_vede_nesursatul(inv):
    """`_ZIUA.get(tip, 25)` — ziua de scadență implicită. Nu apare în NICIUN test; e cazul care a
    dovedit că inventarul de pe 31.07 era orb prin construcție."""
    assert _clasa(inv, "scadente.py", "25", "H2") == "C", \
        "scanul nu mai vede ziua 25 din _ZIUA — dacă `scadente.py` s-a schimbat, refă calibrarea"


def test_calibrare_nu_confunda_sursatul(inv):
    """`Decimal("4050")` are `Temei("HG", 1506, 2024)` alături. A raporta-o ca nesursată ar umfla
    datoria cu exact cazurile bune și ar face clichetul de neîncredere."""
    assert _clasa(inv, "common.py", "4050") == "A"


def test_calibrare_separa_nomenclatorul(inv):
    """Un cod de NOMENCLATOR (rândul bilanțului din `F10_NOMENCLATOR`) are sursă, dar e XSD/structură ANAF, nu Cod fiscal; se
    revizuiește altfel. Amestecat în C, ar dilua ținta.
    [lotul 10, C69] Exemplul de până azi, `_JUD.get(j, 40)` din `bilant_api`, ERA el însuși defectul: un județ lipsă sau nerecunoscut
    devenea 40 (București) pe bilanț. S-a scos (`bilant_api.cod_judet_sediu` întoarce `None`, iar bilanțul se oprește), deci calibrarea
    trece pe un cod de nomenclator care rămâne."""
    assert _clasa(inv, "bilant_api.py", "40", "H2") is None   # defaultul inventat al județului nu mai există
    assert _clasa(inv, "bilant.py", "301", "H1") == "B"


def test_calibrare_vede_temeiul_din_proza(inv):
    """A patra direcție, adăugată 20.08(d). `cote_tva.COTA_STANDARD = 21` NU e datorie: antetul
    citează art. 291 CF (Legea 141/2025) chiar lângă valoare, iar verificatorul are modulul pe
    `_TVA_EXCLUSE` fiindcă el e cel care reproduce legea. Raportată ca nesursată, ar fi trimis pe
    cineva să „repare" un caz bun — și ar fi stricat structura injectată în promptul AI."""
    # 01.10.2026 (Pachet FiscalOS §2): cote_tva.COTA_STANDARD/REDUSA au trecut din E in A (ancorate cu obiect
    # `Temei`) - exact drumul E -> A pe care antetul scanerului il cere. Exemplul de E se muta pe o valoare
    # care e INCA sursata doar in proza: d108.IMPOZIT_ANUAL (comentariul „CF Titlul VI: 18.000 lei" de pe rand).
    assert _clasa(inv, "d108.py", "18000") == "E"
    assert _clasa(inv, "beneficii_api.py", "300") == "E"
    # si direcția noua: ancorarea prin `common.ancoreaza(..., Temei(...))` e vazuta ca SURSAT (A), nu ca proza
    # 11.10.2026 (R3): `cote_tva` nu mai scrie cotele (le citeste din registru); exemplul de A trece pe o constanta ancorata ramasa
    assert _clasa(inv, "cote_tva.py", "21") is None
    assert _clasa(inv, "d101.py", "50000000") == "A"
    assert _clasa(inv, "casa.py", "500000") == "A"


def test_proza_nu_inghite_nesursatul(inv):
    """Contra-direcția lui E, și cea care contează: o clasă care „sursează" din proză poate ȘTERGE
    datoria reală. Măsurat în construcție — regula „există o citare undeva în antetul modulului" ar
    fi mutat 100 din 126 în E, inclusiv aserțiunile din `d212_engine` și cota în float din `d216`.
    De-aia proza cere VALOAREA, iar antetul guvernează doar constantele modulului."""
    assert _clasa(inv, "scadente.py", "25", "H2") == "C", "ziua 25 din _ZIUA a fugit în E"
    # 02.10.2026 (lot 19 pct.4a): d216.COTA_IMPOZIT = 0.3 NU mai există — cota impozitului special vine din COTE
    # (`impozit_special_valoare_mare`, CF art.500^2: 0,3% 2024-2025, 0,9% din 2026). Datoria s-a stins, deci exemplul
    # devine o interdicție: literalul nu are voie să reapară în modul (nici ca C, nici „sursat” din proză).
    assert _clasa(inv, "d216.py", "0.3") is None, "cota impozitului special a reapărut ca literal în d216"
    # 01.10.2026: cota de profit d101.py `16` e acum A (ancorata pe CF art.17) - nu mai poate fi exemplul.
    # Exemplul de C intr-un modul cu antet plin de citari: plafonul de sponsorizare 0,75% din d101.
    # 11.10.2026 (R3): `16` nu mai e in d101 deloc — cota se citeste din registru (`impozit_profit`); ca la d216, exemplul devine o
    # interdictie: literalul nu are voie sa reapara in modul (nici ancorat, ar fi o dublura, nici C).
    assert _clasa(inv, "d101.py", "16") is None, "cota de impozit pe profit a reaparut ca literal in d101"
    assert _clasa(inv, "d101.py", "0.0075") == "C", "plafonul 0,75% din d101 a fugit în E"
    assert sum(1 for h in inv if h["cls"] == "C" and h["f"] == "d212_engine.py") >= 11, \
        "aserțiunile cu valori din modulul de PRODUCȚIE d212_engine au fugit în E"


def test_respinsele_din_proza_nu_imbatranesc(inv):
    """Anti-vacuu pe exceptare (a doua oară în fișierul ăsta, din același motiv): o respingere care
    nu mai corespunde unui candidat e o notă despre o lume care nu mai există. Fiecare intrare din
    `PROZA_RESPINSA` trebuie să fie în continuare un caz pe care scanul L-AR muta în E."""
    moarte = []
    for f, v in scan_constante.PROZA_RESPINSA:
        cand = [h for h in inv if h["f"] == f and h["v"] == v and h["cit"]]
        if not cand:
            moarte.append("  %s `%s`" % (f, v))
        elif any(h["cls"] != "C" for h in cand):
            moarte.append("  %s `%s` — respinsă, dar nu e în C" % (f, v))
    assert not moarte, (
        "respingeri care nu mai corespund unui candidat — scoate-le din PROZA_RESPINSA:\n"
        + "\n".join(moarte))


def test_scanul_chiar_vede_toate_clasele(inv):
    """Dacă regexul de module sau parserul se rupe, listele se golesc și clichetul ar trece pe gol."""
    from collections import Counter
    c = Counter(h["cls"] for h in inv)
    assert c["A"] >= 20 and c["B"] >= 100 and c["C"] >= 50, \
        "distribuție implauzibilă — scanul s-a rupt, nu s-a reparat codul: %s" % dict(c)
    assert 10 <= c["E"] <= 60, (
        "clasa E (temei în proză) e implauzibilă: %d. Sub prag = detectorul de citări s-a rupt și "
        "clichetul e prea larg; peste = proza a devenit o pătură și șterge datorie reală." % c["E"])
    assert all(h["cit"] for h in inv if h["cls"] == "E"), \
        "un E fără citat — E trebuie să poată fi CITIT, altfel e o afirmație neverificabilă"
    assert len({h["f"] for h in inv}) >= 40, "prea puține module fiscale văzute: verifică scan_constante.FIS"


# ─────────── DOMENIUL: de ce `core/` și ce se pierde prin asta ───────────
# Memoria zilei (test_datorie.py:144) spune: când scrii domeniul de căutare, întreabă-te unde trăiește
# de fapt lucrul căutat, nu unde stă fișierul de test. Deci am MĂSURAT rădăcina, n-am presupus-o goală:
# 14 constante de clasă C în `main.py`, TOATE operaționale (praguri RAM/disc, conexiuni, cooldown,
# rate-limit, paginare, ferestre de zile). Zero fiscale. Restrângerea la `core/` n-a ascuns nimic azi.
#
# Dar gaura e structurală: o cotă scrisă mâine direct într-o rută din `main.py` n-ar fi prinsă. Testul de
# mai jos o închide îngust — fără să importe cele 14 ca datorie falsă, fiindcă n-ar fi datorie fiscală.

_RADACINA = ("main.py", "tenant_db.py", "db.py")

# Numele operaționale care conțin din întâmplare un cuvânt din `NF` („prag"). Fiecare cu ce măsoară,
# ca lista să nu devină un coș în care se ascund constante fiscale reale.
_OPERATIONALE = {
    "_PRAG_RAM_PROCENT": "procent RAM peste care se alertează — infrastructură",
    "_PRAG_DISC_PROCENT": "procent disc peste care se alertează — infrastructură",
    "_PRAG_CONEXIUNI_DB": "număr de conexiuni Postgres peste care se alertează — infrastructură",
}


def test_nicio_constanta_fiscala_in_radacina():
    """Îngust prin construcție: nu inventariază rădăcina, cere doar ca nimic FISCAL să nu apară acolo.
    Locul unei cote e registrul `common.COTE`, nu o rută."""
    import io
    import os
    import re
    rad = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rele = []
    for f in _RADACINA:
        p = os.path.join(rad, f)
        if not os.path.exists(p):
            continue
        for h in scan_constante.scan(f, io.open(p, encoding="utf-8", errors="replace").read()):
            # ȘI E, nu doar C: testul ăsta e despre LOCUL constantei, nu despre sursarea ei. O cotă
            # scrisă într-o rută rămâne în locul greșit chiar dacă are un comentariu cu articolul.
            if h["cls"] not in ("C", "E") or scan_constante._este_precizie(h):
                continue
            m = scan_constante.NF.search(h["ctx"])
            if not m:
                continue
            nume = re.search(r"`([^`]+)`", h["ctx"])
            if nume and nume.group(1).strip() in _OPERATIONALE:
                continue
            rele.append("  %s:%d `%s` — %s | %s" % (f, h["l"], h["v"], h["ctx"], h["txt"][:60]))
    assert not rele, (
        "constantă cu nume fiscal în afara lui core/:\n" + "\n".join(rele)
        + "\n\nMută valoarea în common.COTE cu Temei. Dacă e operațională (infrastructură, paginare,"
        + " rate-limit), adaug-o în _OPERATIONALE cu ce măsoară.")


def test_lista_operationale_nu_e_un_cos():
    """Anti-vacuu pe exemptare: fiecare nume exceptat trebuie să existe cu adevărat în rădăcină,
    altfel lista îmbătrânește și ascunde ce n-a fost niciodată acolo."""
    import io
    import os
    rad = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sursa = "".join(io.open(os.path.join(rad, f), encoding="utf-8", errors="replace").read()
                    for f in _RADACINA if os.path.exists(os.path.join(rad, f)))
    moarte = [n for n in _OPERATIONALE if n not in sursa]
    assert not moarte, "exceptări care nu mai există în rădăcină — scoate-le: %s" % moarte



# ─────────── CONFRUNTAREA CELOR DOUĂ INSTRUMENTE (21.08.2026) ───────────
# Întrebarea lui Costin, după ce clasa E a scos 28 de false pozitive: *există o cale ca următorul
# inventar să afle ÎNAINTE, nu după?* Da — și n-a fost eșantionul de 30. Acela privește clasa în
# agregat, iar `COTA_STANDARD = 21` nu se deosebește de nimic într-un rând de scan. Ce a prins-o a
# fost verificarea la SURSĂ a primei intrări de pe lista de ardere: s-a deschis fișierul.
#
# Dar exista și o cale MECANICĂ, disponibilă din prima zi: **două instrumente din acest repo aveau
# opinii despre același fișier și nimeni nu le confrunta.** Verificatorul ținea `cote_tva.py` pe
# `_TVA_EXCLUSE` („aici literalii de cotă sunt așteptați"), iar scanul îl raporta cu 2 constante
# nesursate. Contradicția era vizibilă fără să deschizi nimic — trebuia doar întrebată.
#
# Testat retroactiv: ieri confruntarea ar fi dat 9 semnale (cote_tva 21/11, d300 ×4, d394 ×3) —
# exact miezul celor 28. Azi dă 5, toate datorie reală, ținute de clichetul de mai jos.

_COTE_TVA = {"21", "19", "11", "0.21", "0.19", "0.11"}

# Clichet, nu prag: intrările sunt NUMITE, ca să nu se ascundă într-un număr.
# 21.08, după prima măsurătoare: cele două din `d300_reconciliere` au IEȘIT — dar NU prin
# unificare, cum scrisesem. Duplicarea mapării acolo e DELIBERATĂ și probată de
# `test_non_tautologie_*`: cele două căi n-au voie să împartă cod, altfel gardul de conținut
# devine tautologic. Judecasem mecanismul după formă (două constante identice) fără să-i citesc
# antetul. Ce lipsea cu adevărat era TEMEIUL lângă valori; adăugat, au trecut în clasa E.
CONFRUNTARE_BASELINE = {
    ("d406.py", "21"): "`tva_procent: Decimal = Decimal(21)` — cotă ca DEFAULT de parametru; "
                       "supraviețuiește tăcut unei schimbări de cotă (clasa #2 de pe lista de ardere).",
}


def _excluse_din_verificator():
    """Citește `_TVA_EXCLUSE` din verificator ca DATE, prin `ast` — fără import: modulul își rulează
    scanul la nivel de modul, iar un test n-are voie să pornească alt instrument ca efect secundar."""
    import ast
    import io
    import os
    rad = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = io.open(os.path.join(rad, "verificator_conformitate.py"), encoding="utf-8").read()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_TVA_EXCLUSE" for t in n.targets):
            return set(ast.literal_eval(n.value))
    raise AssertionError("`_TVA_EXCLUSE` nu mai există în verificator — confruntarea a rămas fără "
                         "al doilea instrument; repar-o, nu o șterge")


def _confruntare(inv):
    excl = _excluse_din_verificator()
    return [h for h in inv if h["f"] in excl and h["cls"] == "C" and h["v"] in _COTE_TVA]


def test_cele_doua_instrumente_nu_se_contrazic(inv):
    """Miezul. Un fișier pe care verificatorul îl scutește fiindcă „aici cotele sunt așteptate", dar
    în care scanul vede o cotă NESURSATĂ, e un dezacord între două măsurători ale aceluiași lucru."""
    nou = [h for h in _confruntare(inv) if (h["f"], h["v"]) not in CONFRUNTARE_BASELINE]
    assert not nou, (
        "dezacord NOU între scan și verificator:\n"
        + "\n".join("  %s:%d `%s` — %s" % (h["f"], h["l"], h["v"], h["txt"][:60]) for h in nou)
        + "\n\nOri atașezi temeiul (obiect `Temei`, sau citarea actului lângă valoare), ori scoți "
        "fișierul de pe `_TVA_EXCLUSE` dacă nu mai e un loc unde cotele sunt așteptate.")


def test_confruntarea_nu_e_stat(inv):
    """Anti-datorie-stătută, ca la clichetul principal: ce s-a reparat iese din baseline."""
    real = {(h["f"], h["v"]) for h in _confruntare(inv)}
    stat = sorted(k for k in CONFRUNTARE_BASELINE if k not in real)
    assert not stat, ("confruntarea e mai largă decât realitatea — scoate din CONFRUNTARE_BASELINE: %s"
                      % stat)


def test_confruntarea_chiar_vede_ceva(inv):
    """Anti-vacuu: dacă lista de excluse se golește sau `inv` se rupe, confruntarea ar trece pe gol,
    raportând pace între două instrumente pe care nu le mai citește."""
    excl = _excluse_din_verificator()
    assert len(excl) >= 8 and "cote_tva.py" in excl, \
        "lista de excluse a verificatorului e implauzibilă: %s" % excl
    assert any(h["f"] in excl for h in inv), "scanul nu vede niciun fișier dintre cele excluse"


# ─────────── CALIBRARE NEGATIVĂ: ce NU vede scanul (23.08.2026) ───────────
# Cerută de Costin: *„calibrează în ambele direcții — dar mai ales negativ: dacă instrumentul vede
# mai puțin decât crede, clichetul păzește un prag fals, iar direcția aia e tăcută."*
# Cele patru calibrări de mai sus sunt POZITIVE (scanul vede ce trebuie) sau contra-direcții ale
# clasei E. Niciuna nu întreba ce rămâne AFARĂ. Măsurat, două găuri, amândouă numite de docstringul
# scanului și niciuna testată până azi:
#   (1) DOMENIUL — `FIS` e o listă de NUME: 79 din 289 de module `core/`. Patru module care
#       construiesc `Temei` erau afară; clasa C a urcat 93 → 104 când au intrat.
#   (2) BOTEZUL — un nume care se potrivește cu `NOM` trimite valoarea în B, tăcut. Probat sintetic:
#       `TIP_COTA = 21` → B, `COD_COTA = 21` → B, `CATEG_PLAFON = 300000` → B.

def _module_core():
    import glob
    import io
    import os
    rad = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "core")
    for p in sorted(glob.glob(os.path.join(rad, "*.py"))):
        f = os.path.basename(p)
        if f.startswith("test_"):
            continue
        yield f, io.open(p, encoding="utf-8", errors="replace").read()


def test_domeniul_prinde_orice_modul_care_CITEAZA_legea():
    """Un modul care construiește un `Temei` e fiscal prin propria lui mărturisire. Criteriul e
    mecanic, deci se întreține singur: un modul nou intră în domeniu în ziua în care citează legea,
    fără să-și amintească cineva să-l adauge în `FIS`."""
    afara = [f for f, src in _module_core()
             if scan_constante._citeaza_legea(src) and not scan_constante.in_domeniu(f, src)]
    assert not afara, "module care citează legea, dar sunt în afara domeniului scanului: %s" % afara


def test_ANTIVACUU_largirea_chiar_a_adus_module():
    """Fără module câștigate prin criteriul nou, testul de mai sus ar trece pe zero rânduri și ar
    raporta verde despre o lume pe care n-o vede."""
    castigate = [f for f, src in _module_core()
                 if not scan_constante.FIS.match(f) and scan_constante._citeaza_legea(src)]
    assert len(castigate) >= 4, (
        "criteriul «citează legea» nu mai aduce niciun modul peste `FIS` (%s) — ori s-au redenumit, "
        "ori detectorul de `Temei` s-a rupt" % castigate)


# BOTEZUL: coliziunile NOM × NF, NUMITE. Fiecare e un cod de categorie, nu o valoare fiscală —
# de-aia rămân în B. O a opta care apare NU e presupusă bună: pică, și se citește.
# NU se schimbă regula (NF peste NOM), fiindcă asta ar muta exact aceste 7 nume în C și ar umfla
# clichetul cu 15 false pozitive. Gaura e reală, dar AZI GOALĂ; ce se schimbă e că nu mai e tăcută.
BOTEZ_BASELINE = {
    ("bilant.py", "constanta de modul `COD_JUDET_MARI_CONTRIBUA"): "codul 41 („DGAMC”) din „Nomenclator ordonatori - Judete” al structurii bilanțului — "
        "regula „codJJ=41 daca bifa_MC=1” (anaf_surse/structura_SC_1225_270126.txt), nomenclator, nu valoare fiscală (lotul 10, C69)",
    ("salariati_import_api.py", "tip_norma"): "codul normei de lucru propuse la import („intreaga” / „partiala”, lotul 10, deficiența 420) — "
        "nomenclator, nu valoare fiscală; `8` din expresie e pragul de ore pe zi care desparte cele două coduri, același ca în `_norma` "
        "(Legea 53/2003 art.112 alin.(1): „Pentru salariații angajați cu normă întreagă durata normală a timpului de muncă este de 8 ore "
        "pe zi”)",
    ("d394.py", "ETICHETE_TIP_PARTENER"): "etichetele de ecran ale tipului de partener (cartușele C–F ale formularului D394) — nomenclator de afișare, nu valori fiscale (Retest 2, 09.10.2026)",
    ("d394.py", "ETICHETE_TIP_SERIE"): "etichetele de ecran ale tipului de serie (<serieFacturi tip>: 1 alocate, 2 emise, 3 beneficiari, 4 terți) — nomenclator de afișare (Retest 2, 09.10.2026)",
    ("d204.py", "_CATEG_VENIT"): "coduri de categorie de venit — nomenclator, nu cote",
    ("d212.py", "CATEG_VENIT_CAP11"): "coduri categ_venit ale subsectiunii I.1.1 (D212Validator Parameters_v7 + D212Pdf Pdf_v8) — nomenclator, nu cote (02.10.2026, D212 Etapa 2)",
    ("d204.py", "act['categ_venit']"): "comparație cu codul de categorie, nu cu o valoare",
    ("d301_operatiuni_api.py", "TIPURI_ETICHETE"): "coduri de tip de operațiune",
    ("d402.py", "_TIP_VENIT"): "cod de tip de venit (nomenclator D402)",
    ("d402.py", "_PER_VENIT"): "cod de periodicitate",
    ("d403.py", "_R_TIP_BAZA"): "cod de tip de bază (nomenclator D403)",
    # [30.08.2026] Registrul de evidență fiscală. Amândouă sunt NOMENCLATOARE, nu valori fiscale:
    ("registru_evidenta_fiscala.py", "CATEGORII_PROFIT"):
        "categoriile pe care le enumeră HG 1/2016 pct. 8 pentru registrul pe profit, cu câmpurile "
        "D101 din care se compune fiecare — cifrele din ele sunt NUME de rânduri (`P17`), nu sume",
    ("registru_evidenta_fiscala.py", "CATEGORII_VENIT_PF"):
        "codurile de categorie de venit din structura D220 (`categ_venit` 1-7) — aceleași ca în "
        "declarație, ca registrul să nu clasifice altfel decât documentul pe care îl justifică",
}


def _botez(inv):
    import re
    out = {}
    for h in inv:
        if h["cls"] != "B" or not scan_constante.NF.search(h["ctx"] or ""):
            continue
        m = re.search(r"`([^`]+)`", h["ctx"] or "")
        k = (h["f"], m.group(1) if m else h["ctx"])
        out[k] = out.get(k, 0) + 1
    return out


def test_botezul_nu_mai_inghite_tacut(inv):
    """Miezul direcției negative. Un nume care se potrivește cu `NOM` scoate valoarea din țintă —
    fals negativ, pe care nimeni nu-l VEDE. Nu se poate repara prin regulă fără să strice 15
    clasificări corecte, deci se face VIZIBIL: fiecare coliziune e numită, iar una nouă pică."""
    noi = sorted(k for k in _botez(inv) if k not in BOTEZ_BASELINE)
    assert not noi, (
        "nume care se potrivesc ȘI cu nomenclatorul ȘI cu vocabularul fiscal, nedeclarate: %r. "
        "Dacă e un cod, adaugă-l în BOTEZ_BASELINE cu ce măsoară. Dacă e o VALOARE fiscală, "
        "redenumește-o — altfel scanul n-o va vedea niciodată." % (noi,))


def test_botezul_declarat_nu_imbatraneste(inv):
    """Anti-vacuu pe exceptare, a treia oară în fișierul ăsta: o coliziune declarată care nu mai
    există e o notă despre o lume care nu mai e."""
    real = _botez(inv)
    moarte = sorted(k for k in BOTEZ_BASELINE if k not in real)
    assert not moarte, "coliziuni declarate care nu mai există — scoate-le: %s" % moarte


def test_gaura_de_botez_e_REALA_probata_sintetic():
    """Calibrarea negativă propriu-zisă: se probează pe cod construit anume, fiindcă în producție
    clasa e AZI GOALĂ. Un test care așteaptă să apară o instanță reală n-ar prinde niciodată gaura."""
    def cls(linie):
        h = scan_constante.scan("proba.py", linie + "\n")
        return h[0]["cls"] if h else None

    assert cls("COTA_TVA = 21") == "C", "scanul nu mai vede nici cazul cinstit — s-a rupt"
    assert cls("TIP_COTA = 21") == "B", (
        "botezul nu mai trimite în B — dacă regula s-a schimbat deliberat, coboară BOTEZ_BASELINE "
        "și rescrie testul; dacă nu, e o schimbare tăcută de clasificare")
    assert cls("CATEG_PLAFON = 300000") == "B"
    assert cls("PLAFON_MICRO = 300000") == "C", "plafonul cinstit a fugit din țintă"


def test_domeniul_prinde_modulul_care_POARTA_o_valoare_de_registru():
    """A patra regulă (23.08.2026): un modul care ține o cotă din registru ca default de parametru e
    fiscal, oricât de puțin ar vorbi. Calibrare în ambele direcții, pe sursă construită anume."""
    cu = "def f(x, cota=21):" + chr(10) + "    return x" + chr(10)
    fara = "def f(x, n=7):" + chr(10) + "    return x" + chr(10)
    assert scan_constante._poarta_valoare_de_registru(cu) is True
    assert scan_constante._poarta_valoare_de_registru(fara) is False
    assert scan_constante.in_domeniu("modul_oarecare.py", cu) is True
    assert scan_constante.in_domeniu("modul_oarecare.py", fara) is False


def test_ANTIVACUU_valorile_de_registru_nu_sunt_goale():
    """Dacă `COTE` nu se poate citi, regula de mai sus tace și domeniul se îngustează în tăcere."""
    v = scan_constante._valori_de_registru()
    assert len(v) >= 3, "registrul de cote pare gol pentru regula de domeniu: %r" % v
    assert 21 in v, "cota standard nu se regăsește în valorile de registru: %r" % sorted(v)[:10]

# ─────────── A CINCEA DIRECTIE OARBA A DOMENIULUI (31.08.2026) ───────────
# `in_domeniu` intreba „poarta o valoare din registru?" DOAR despre valorile implicite ale
# parametrilor. O CONSTANTA DE MODUL cu aceeasi valoare ii scapa — iar asa a scapat
# `mijloace_fixe_import_api.PLAFON_MF_2026 = 5000.0`, plafonul de mijloc fix, chiar valoarea curenta
# din registru. Fisierul avea ZERO intrari in inventar, si a fost gasit din INTAMPLARE (axa B a
# interdictiei 55), nu de instrument. Masurat atunci: 248 din 412 de fisiere in afara domeniului.


def test_domeniul_vede_CONSTANTA_DE_MODUL_cu_valoare_de_registru():
    """Instanta VIE ramasa. Regula a fost scrisa pentru trei fisiere; doua dintre ele au iesit din
    domeniu A DOUA ZI, si e o veste buna: **R108 le-a scos duplicatul**. `PLAFON_MF_2026` si
    `PRAG_NOU`/`PRAG_VECHI` nu mai exista — pragul se citeste din registru.

    *O calibrare care isi pierde obiectul fiindca defectul s-a reparat NU se sterge si nu se
    slabeste: se muta pe ce a ramas viu, iar restul trece pe caz sintetic (METODA §29).* Pozitivul
    sintetic e `test_CALIBRARE_ambele_semnale_impreuna_aduc_fisierul`, mai jos.
    """
    import io as _io
    import os as _os
    rad = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    src = _io.open(_os.path.join(rad, "core", "bacsis.py"), encoding="utf-8").read()
    assert scan_constante.in_domeniu("bacsis.py", src), (
        "`bacsis.py` a iesit din domeniu — poarta `COTA_IMPOZIT`, constanta de modul cu valoare din "
        "registru. Fara regula asta, o cota fiscala e invizibila pentru clichet.")

    # Direcția inversă — „cele două nu mai au voie să poarte pragul" — NU se verifică aici. E
    # păzită structural, pe AST, de `core/test_prag_mijloc_fix_unic.py`. Prima formă a testului ăstuia
    # o punea aici ca `"PLAFON_MF_2026" not in sursa` și a picat imediat: numele apare în chiar
    # comentariile care explică ștergerea lui. *Un `in` pe text păzește textul, nu proprietatea —
    # clichetul 50, în forma lui cea mai simplă.*


def test_CALIBRARE_valoarea_SINGURA_nu_ajunge_doua_semnale(tmp_path):
    """DIRECTIA INVERSA, si e cea care a decis forma regulii. Cu valoarea singura, extinderea aducea
    `nucleu.py`: `_SCRYPT_N = 16`, `_SALT_BYTES = 16`, `PAROLA_MIN = 8` — parametri de criptografie
    care se potrivesc din intamplare cu cota de profit si cu cea de dividende istorica. Sase
    constante ar fi intrat in clichet ca datorie fiscala permanenta, nereparabila fiindca nu e
    fiscala. Se cere deci NUME fiscal SI valoare de registru."""
    import io as _io
    import os as _os
    rad = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    src = _io.open(_os.path.join(rad, "core", "nucleu.py"), encoding="utf-8").read()
    assert not scan_constante.in_domeniu("nucleu.py", src), (
        "`nucleu.py` a intrat in domeniu — parametrii de criptografie s-ar numara ca datorie "
        "fiscala, si n-ar putea fi reparati niciodata")
    # sintetic, ca proba sa nu depinda de continutul lui nucleu.py
    valoare_fara_nume = chr(10).join(("_SCRYPT_N = 16", "_SALT_BYTES = 16", ""))
    assert not scan_constante.in_domeniu("oarecare.py", valoare_fara_nume)
    nume_fara_valoare = "PLAFON_OARECARE = 777777" + chr(10)
    assert not scan_constante.in_domeniu("oarecare.py", nume_fara_valoare), (
        "un nume fiscal cu o valoare care NU e in registru a adus fisierul in domeniu — regula ar "
        "deveni o euristica pe nume")


def test_CALIBRARE_ambele_semnale_impreuna_aduc_fisierul(tmp_path):
    """Pozitiv sintetic, ca proba sa nu depinda de un fisier anume: nume fiscal + valoare din
    registru, intr-un fisier care nu spune nimic altceva fiscal."""
    from core.common import COTE
    val = None
    for intrari in COTE.values():
        for el in intrari:
            try:
                f = float(el[1])
            except Exception:
                continue
            if f >= 1000:
                val = int(f)
                break
        if val:
            break
    assert val, "[anti-vacuu] registrul n-are nicio valoare >= 1000 — proba n-are cu ce sa lucreze"
    src = "PLAFON_SINTETIC = %d" % val + chr(10)
    assert scan_constante.in_domeniu("oarecare.py", src), (
        "nume fiscal + valoare din registru (%d) n-au adus fisierul in domeniu" % val)


def test_limita_regulii_nu_mai_are_instanta_cunoscuta():
    """TESTUL SCRIS CA SA CADA A CAZUT, si a cazut corect.

    Forma lui de pe 31.08 cerea ca `intrastat.py` sa fie IN AFARA domeniului, si spunea in mesaj:
    *„daca pragul Intrastat a fost adaugat in registru, e o veste buna: scoate testul asta si
    coboara/urca BASELINE cu ce aduce."* Pe 01.09 pragul a intrat in registru, fisierul a intrat in
    domeniu, si testul a picat — exact cum fusese scris sa faca.

    Ce ramane de pazit e LIMITA, nu instanta: o valoare fiscala scrisa direct in cod, fara sa treaca
    prin registru, e invizibila pentru orice regula ancorata pe registru. Azi nu exista instanta
    cunoscuta; asta se afirma, nu se presupune.
    """
    import io as _io
    import os as _os
    rad = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    src = _io.open(_os.path.join(rad, "core", "intrastat.py"), encoding="utf-8").read()
    assert scan_constante.in_domeniu("intrastat.py", src), (
        "`intrastat.py` a iesit din domeniu — pragul Intrastat a fost scos din registru? Atunci "
        "limita regulii are iar o instanta, si trebuie scrisa.")
    # Pe MULTIME, nu cu `in`: forma recomandata de `scan_garzi_pe_text` (clichetul 50). A patra
    # oara in doua zile cand urc clichetul scriind un test — de data asta pe un dict, unde `in` e
    # apartenenta reala, dar scanul nu poate sti asta si numara forma.
    from core.common import COTE
    assert set(COTE) >= {"plafon_intrastat"}, (
        "`plafon_intrastat` a disparut din registru — exceptia cunoscuta de un singur raport s-a "
        "intors")
