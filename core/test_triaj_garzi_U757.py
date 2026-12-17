# -*- coding: utf-8 -*-
"""core/test_triaj_garzi_U757.py — AC673 (CONFORMITATE R11): triajul celor zece datorii vechi scrise numai în proză, în GARZI.md.

Fiecare intrare se regăsește în GARZI.md după TEXT (numerele de linie din R11 au îmbătrânit: :1005 e azi :1138), primește o destinație
unică — închisă (cu testul sau codul care o probează) sau deschisă într-o secțiune / restanță numită — ori rămâne în rest, nominal.
O închidere bazată numai pe enunțul din august nu se acceptă: fiecare verdict are o probă care rulează aici.

D_8 (intrarea 5): livrat pe 05.08.2026 (tura 11, GARZI «LIVRAT: CNP persoana ingrijita (D_8/D_8a)»); probat aici cu cele două
controale cerute pe cazul 09 — cu CNP-ul copilului, D_8 se emite pe asiguratD; fără el, D112 nu se emite și refuzul numește D_8
(structura D112, validarea 97: «Obligatoriu pentru D_9 = (09,91,92)», anaf_surse/d112_struct_anaf.txt:5446–5456).
"""
import io
import os
import re

import pytest

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _garzi():
    return io.open(os.path.join(RAD, "GARZI.md"), encoding="utf-8").read()


def _exista_test(nod):
    f, fn = nod.split("::")
    src = io.open(os.path.join(RAD, f), encoding="utf-8").read()
    return re.search(r"^def %s\(" % re.escape(fn), src, re.M) is not None


# (nr R11, textul după care se regăsește în GARZI.md, verdict, destinația unică, proba)
TRIAJ = [
    (1, "Defectul e LATENT, nu declansat. De reparat INAINTE sa existe date reale.", "rest", "nedeterminată în U757", None),
    (2, "depasire vs. ramane responsabilitatea contabilului). NU se repara acum.", "deschisă",
     "GARZI.md «### D. CERE DECIZIE DE PRODUS (Costin)» (pragul de înregistrare TVA, CF art.310)", ("sectiune", "### D. CERE DECIZIE DE PRODUS")),
    (3, "CF art.139/140 la sursa. NU se repara unilateral", "închisă",
     "Decizia 1 ÎNCHISĂ (GARZI «FIX (d112.py ramura CM … [d112_cm_baza_realizata_v1])»)",
     ("test", "core/test_pull_declaratii.py::test_d112_cm_baza_salariala_realizata_nu_brut_intreg")),
    (4, "RAMANE DESCHIS: (a) Finding 2b - rotunjire Sigma(round) vs round(total)", "rest", "nedeterminată în U757", None),
    (5, "dar emisia NU emite D_8 si concedii_medicale n-are coloana CNP copil", "închisă",
     "livrat 05.08.2026, tura 11 (GARZI «LIVRAT: CNP persoana ingrijita (D_8/D_8a)»)",
     ("test", "core/test_triaj_garzi_U757.py::test_d112_cod09_cu_cnp_copil_emite_D_8")),
    (6, "GL neechilibrat (nu verifica Sigma debit=Sigma credit) - datorie separata", "deschisă",
     "GARZI «datoria D4 (Bloc 4)»: reconciliere_emis.verifica_d406 există, necablată în d406.genereaza", ("necablat", "verifica_d406")),
    (7, "existente = risc pe date NULL curente + touch pe multe tabele", "deschisă",
     "GARZI «### A. ACTABIL AZI», cat.1 («Gard NOT NULL pe bani + cheie unica import + idempotenta»)",
     ("sectiune", "- **Gard NOT NULL pe bani + cheie unica import + idempotenta**")),
    (8, "NEREPARAT în această tură — buget de context + decizie de design pe forma API-ului de perioadă", "închisă",
     "GARZI «REZOLVAT: perioada fiscală TVA trimestrială D300/D394»",
     ("test", "core/test_d394_trimestrial_perioada.py::test_fereastra_T_e_trimestrul_intreg_augustul_nu_se_pierde")),
    (9, "R13 (art.331). NEREPARAT — item separat „D300 furnizor taxare inversă\"", "închisă",
     "GARZI «REZOLVAT: D300 furnizor taxare inversă»", ("test", "core/test_d300.py::test_taxare_inversa_furnizor_rd13_auto_baza_fara_tva")),
    (10, "amortizarea fiscală ca input P11 → doar afișarea D406 Assets e afectată). xfail rămâne deschis.", "rest", "nedeterminată în U757", None),
]


def test_cele_zece_intrari_se_regasesc_in_GARZI_dupa_text():
    g = _garzi()
    lipsa = [nr for nr, text, *_ in TRIAJ if text not in g]
    assert lipsa == [] and [x[0] for x in TRIAJ] == list(range(1, 11))


def test_fiecare_verdict_are_o_singura_destinatie_si_proba():
    g = _garzi()
    rele = []
    for nr, text, verdict, dest, proba in TRIAJ:
        if verdict == "rest":
            continue
        if not proba or len(dest) < 20:
            rele.append((nr, "fără probă sau fără destinație"))
            continue
        fel, ce = proba
        if fel == "test" and not _exista_test(ce):
            rele.append((nr, "testul %s nu există" % ce))
        if fel == "sectiune":
            poz_text, poz_sect = g.find(text), g.find(ce)
            if poz_sect < 0 or poz_text < 0:
                rele.append((nr, "secțiunea %r nu se găsește" % ce))
            elif nr == 2 and not (poz_sect < poz_text and g.find("\n## ", poz_sect) > poz_text):
                rele.append((nr, "textul nu stă sub secțiunea %r" % ce))
        if fel == "necablat":
            d406 = io.open(os.path.join(RAD, "core", "d406.py"), encoding="utf-8").read()
            emis = io.open(os.path.join(RAD, "core", "reconciliere_emis.py"), encoding="utf-8").read()
            if "def %s(" % ce not in emis or ce in d406:
                rele.append((nr, "starea «necablat» nu mai e adevărată"))
        if fel == "sectiune" and nr == 7 and "### A. ACTABIL AZI" not in g[:g.find(ce)]:
            rele.append((nr, "cat.1 nu stă în secțiunea A"))
    assert rele == [], rele
    incadrate = [x for x in TRIAJ if x[2] != "rest"]
    assert len(incadrate) >= 5 and any(x[0] == 5 for x in incadrate)


def test_o_inchidere_fara_proba_e_respinsa():
    """Negativ: un rând fără destinație, sau o închidere sprijinită numai pe enunțul din august, nu trece confruntarea."""
    def confrunta(rand):
        nr, text, verdict, dest, proba = rand
        return verdict == "rest" or (bool(proba) and len(dest) >= 20 and (proba[0] != "test" or _exista_test(proba[1])))
    assert confrunta(TRIAJ[4])
    assert not confrunta((5, TRIAJ[4][1], "închisă", "rezolvat în august, după enunț", None))
    assert not confrunta((9, TRIAJ[8][1], "închisă", TRIAJ[8][3], ("test", "core/test_d300.py::test_inexistent_u757")))


# ── D112, cazul 09: cu și fără CNP-ul copilului ─────────────────────────────────────────────────────────────────────────────────────
from core.common import Perioada  # noqa: E402
from core import db, tenant_provisioning as tp  # noqa: E402

SCHEMA_T = "ztest_triaj_d8_u757"
CNP_SAL = "1900101410011"
CNP_COPIL = "5190101410011"


def _db_ok():
    try:
        db.init_pool()
        with db.get_conn():
            return True
    except Exception:
        return False


@pytest.fixture
def schema():
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCHEMA_T)
                cur.execute(tp.parametrizeaza_template(open("tenant_template.sql", encoding="utf-8").read(), SCHEMA_T))
                cur.execute("SET search_path TO %s, public" % SCHEMA_T)
                cur.execute("INSERT INTO firma_profil (id, nume, cui, adresa, oras, judet, caen, platitor_tva, tip_decont, declarant_nume, "
                            "declarant_prenume, declarant_functie) VALUES (1, 'PROBA SRL', '14399840', 'Str. Test 1', 'Bucuresti', 'B', "
                            "'6202', true, 'L', 'Popescu', 'Ion', 'ADMINISTRATOR') ON CONFLICT (id) DO NOTHING")
                cur.execute("WITH s AS (INSERT INTO salariati (id,nume,prenume,cnp,data_angajare,ore_zi,part_time) OVERRIDING SYSTEM VALUE "
                            "VALUES (1,'CM','Z',%s,'2026-01-01',8,false) RETURNING id, data_angajare) INSERT INTO salariu_istoric "
                            "(salariat_id, valabil_din, salariu_brut) SELECT id, data_angajare, 6000 FROM s", (CNP_SAL,))
            yield conn
        finally:
            conn.rollback()


def _cm09(conn, cnp_ingrijit):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO concedii_medicale (id,salariat_id,an,luna,cod,zile,zile_ang,zile_fnuass,brut_ang,brut_fnuass,baza,"
                    "media_zilnica,loc_prescriere,serie,numar,data_acordare,data_inceput,data_sfarsit,cnp_ingrijit) OVERRIDING SYSTEM VALUE "
                    "VALUES (1,1,2026,6,'09',5,0,5,0,3000,6000,600,1,'AB','1','2026-06-01','2026-06-01','2026-06-05',%s)", (cnp_ingrijit,))


def test_cnp_copil_de_proba_are_cifra_de_control():
    from core.salariati_import_api import valideaza_cnp
    assert valideaza_cnp(CNP_COPIL)[0] and valideaza_cnp(CNP_SAL)[0]


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_d112_cod09_cu_cnp_copil_emite_D_8(schema):
    from core import d112
    _cm09(schema, CNP_COPIL)
    xml, _ = d112.genereaza(schema, SCHEMA_T, Perioada(an=2026, luna=6))
    d = re.search(r"<asiguratD[^>]*/>", xml)
    assert d and ('D_8="%s"' % CNP_COPIL) in d.group(0) and 'D_9="09"' in d.group(0), d and d.group(0)


@pytest.mark.skipif(not _db_ok(), reason="DB indisponibil")
def test_d112_cod09_fara_cnp_copil_nu_se_emite(schema):
    from core import d112
    _cm09(schema, None)
    with pytest.raises(ValueError) as e:
        d112.genereaza(schema, SCHEMA_T, Perioada(an=2026, luna=6))
    assert "D_8 (CNP copil)" in str(e.value) and "cod 09" in str(e.value) and CNP_SAL in str(e.value)
