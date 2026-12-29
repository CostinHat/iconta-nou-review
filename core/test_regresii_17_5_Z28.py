# -*- coding: utf-8 -*-
"""[17.5-Z28] Probele fără bază de date ale lotului, pe poziții:
P10 (AC1041): cele trei surse ale prețului — Termeni §11, cardul «Prețuri» (static/js/ecrane/preturi.js) și motorul facturii (core/abonament.py)
  — dau aceleași trepte, exemple și reguli; o valoare mutată în oricare sursă face comparația roșie (mutație în memorie).
P1 (AC1070): exemplul restituirii din §11.6 și formula motorului; ONG-ul e firmă administrată în Termeni.
P8 (AC1057): Termenii nu mai spun «disponibil la cerere»; pct. 7 nu mai folosește datele firmelor pentru îmbunătățire.
P11 (AC1053): decizia din 18.07 e marcată RETRASĂ cu trimitere la retragere și §17; niciun job programat nu șterge conturi.
P13 (AC1066): clientul din portal primește textul TVA la încasare fără conturi și fără articole; contabilul păstrează textul lui.
P14 (AC1069): garda limbajului de implementare (cu / fără diacritice) pe toate ghidurile publicate; «Cod fiscal» rămâne liber.
P16: D100 / D710, cod 121, trimestrul IV de la 2026: termenul legal pe ecran, XML-ul neschimbat (25.06 an+1).
Pică pe E: `core.d100.mesaj_termen_121`, `tva_incasare.text_regim_client`, `ghid_poarta.limbaj_implementare` nu există, iar textele sunt vechi."""
import ast
import datetime as dt
import os
import re
from decimal import Decimal as D

import pytest

from core import abonament as A

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _citeste(cale):
    return open(os.path.join(RAD, cale), encoding="utf-8").read()


# ---------------------------------------------------------------- P10: trei surse
def _trepte_termeni(t):
    s = t[t.index("### 11.1"):t.index("### 11.2")]
    r = re.findall(r"\|\s*(primele 20|de la a 21-a la a 50-a|peste 50)\s*\|\s*(\d+) lei\s*\|", s)
    return [int(x[1]) for x in r], [(int(a), int(b)) for a, b in re.findall(r"\*\*(\d+) firme\*\*.*?\*\*(\d+) lei pe lună\*\*", s)]


def _trepte_card(t):
    tr = [int(x) for x in re.findall(r"<li>(?:Primele 20 de firme|Următoarele 30 \(de la 21 la 50\)|Peste 50 de firme): (\d+) lei pe lună fiecare</li>", t)]
    return tr, [(int(a), int(b)) for a, b in re.findall(r"<li>(\d+) firme — (\d+) lei pe lună</li>", t)]


def _trepte_motor():
    return [int(p) for _lim, p in A.GRILE[0].trepte]


def _compara(termeni, card):
    tt, et = _trepte_termeni(termeni)
    tc, ec = _trepte_card(card)
    probleme = []
    if not (tt == tc == _trepte_motor()):
        probleme.append(("trepte", tt, tc, _trepte_motor()))
    for n, lei in et + ec:
        if A.suma_trepte(n, A.GRILE[0].trepte) != lei:
            probleme.append(("exemplu", n, lei))
    if sorted(et) != sorted(ec):
        probleme.append(("exemple diferite", et, ec))
    if not re.search(r"\*\*30 de documente pe lună, pentru fiecare firmă administrată\*\*", termeni) or "30 de astfel de documente pe lună" not in card:
        probleme.append(("limita documentelor",))
    if "**0,20 lei**" not in termeni or "costă 0,20 lei" not in card:
        probleme.append(("prețul documentului",))
    return probleme


def test_p10_termenii_cardul_si_motorul_spun_aceleasi_preturi():
    termeni, card = _citeste("TERMENI_SI_CONDITII.md"), _citeste("static/js/ecrane/preturi.js")
    assert _compara(termeni, card) == []
    assert _trepte_motor() == [10, 8, 6] and A.DOCUMENTE_INCLUSE == 30 and A.PRET_DOCUMENT == D("0.20")
    assert len(_trepte_termeni(termeni)[1]) == 4 and len(_trepte_card(card)[1]) == 4


@pytest.mark.parametrize("sursa,vechi,nou", [
    ("termeni", "| de la a 21-a la a 50-a | 8 lei |", "| de la a 21-a la a 50-a | 7 lei |"),
    ("termeni", "**30 firme** → 20 × 10 lei + 10 × 8 lei = **280 lei pe lună**", "**30 firme** → 20 × 10 lei + 10 × 8 lei = **290 lei pe lună**"),
    ("termeni", "**0,20 lei**", "**0,25 lei**"),
    ("card", "<li>Peste 50 de firme: 6 lei pe lună fiecare</li>", "<li>Peste 50 de firme: 5 lei pe lună fiecare</li>"),
    ("card", "<li>100 firme — 740 lei pe lună</li>", "<li>100 firme — 750 lei pe lună</li>"),
    ("card", "30 de astfel de documente pe lună", "40 de astfel de documente pe lună"),
])
def test_p10_o_valoare_mutata_in_o_sursa_face_comparatia_rosie(sursa, vechi, nou):
    termeni, card = _citeste("TERMENI_SI_CONDITII.md"), _citeste("static/js/ecrane/preturi.js")
    if sursa == "termeni":
        assert termeni.count(vechi) == 1
        termeni = termeni.replace(vechi, nou)
    else:
        assert card.count(vechi) == 1
        card = card.replace(vechi, nou)
    assert _compara(termeni, card) != []


def test_p10_motorul_mutat_face_comparatia_rosie(monkeypatch):
    monkeypatch.setattr(A, "GRILE", (A.Trepte(dt.date(2026, 1, 1), ((20, D(10)), (50, D(8)), (None, D(5)))),))
    assert _compara(_citeste("TERMENI_SI_CONDITII.md"), _citeste("static/js/ecrane/preturi.js")) != []


@pytest.mark.parametrize("n,lei", [(10, 100), (20, 200), (21, 208), (30, 280), (50, 440), (51, 446), (100, 740)])
def test_p10_tarifele_lunare(n, lei):
    assert A.suma_trepte(n, A.GRILE[0].trepte) == lei


def test_p10_exemplul_facturii_din_11_5_si_limita_pe_firma():
    # 12 firme, 40 de documente peste limită (pe o firmă: 70 citite) -> 120 + 8 = 128 lei; 29 / 30 / 31 pe firme diferite -> 1 document peste
    r = A.factura(dt.date(2027, 9, 1), dt.date(2026, 12, 16), 12, {1: 70})
    assert [(x["fel"], x["suma"]) for x in r] == [("abonament", D("120.00")), ("documente peste limită", D("8.00"))] and A.total(r) == D("128.00")
    assert A.documente_peste({1: 29, 2: 30, 3: 31}) == 1
    # §11.4: înscris pe 5 august -> prima factură pe 1 septembrie: abonamentul lui septembrie și depășirea din perioada inițială (august)
    r = A.factura(dt.date(2027, 9, 1), dt.date(2027, 8, 5), 10, {1: 31})
    assert [(x["fel"], x["luna"], x["suma"]) for x in r] == [("abonament", dt.date(2027, 9, 1), D("100.00")),
                                                            ("documente peste limită", dt.date(2027, 8, 1), D("0.20"))]
    assert "| **Total** | | | **128,00 lei** |" in _citeste("TERMENI_SI_CONDITII.md")


def test_p10_asistentul_ai_nu_e_promis_cu_pret():
    """Tariful AI e zero și neafișat cât nu e în Termeni (decizia 6 din 27.12.2026): nici Termenii, nici cardul nu dau un preț al asistentului AI."""
    for t in (_citeste("TERMENI_SI_CONDITII.md"), _citeste("static/js/ecrane/preturi.js")):
        assert not re.search(r"asistent(?:ul)? AI[^.\n]{0,120}\d+(?:,\d+)? lei", t, re.I)


# ---------------------------------------------------------------- P1 / P8: Termenii
def test_p1_exemplul_restituirii_si_formula_motorului():
    t = _citeste("TERMENI_SI_CONDITII.md")
    s = t[t.index("### 11.6"):t.index("### 11.7")]
    assert "1020 lei" in s and "920 lei" in s and "520 lei" in s and "0 lei" in s and "niciodată sub zero" in s
    assert "numai după ce factura anuală e încasată integral" in s and "Nu se poate alege încă din aplicație" in s
    plata = A.plata_anuala(10, A.GRILE[0].trepte)
    assert plata == D("1020.00")
    assert [A.restituire_anuala(plata, n, 10, A.GRILE[0].trepte) for n in (0, 1, 5, 11, 12)] == [D("1020.00"), D("920.00"), D("520.00"), D("0.00"), D("0.00")]
    for rau in (-1, 13):
        with pytest.raises(ValueError):
            A.restituire_anuala(plata, rau, 10, A.GRILE[0].trepte)
    card = _citeste("static/js/ecrane/preturi.js")
    assert "Nu se poate alege încă din aplicație" in card and "920, 520, respectiv 0 lei" in card


def test_p1_p8_definitia_si_acordul_de_prelucrare_in_termeni():
    t = _citeste("TERMENI_SI_CONDITII.md")
    i = t.index("„Firmă administrată\"")
    assert "organizație fără scop patrimonial" in t[i:i + 300]
    j = t.index("**persoană împuternicită**")
    bucata = t[j:j + 700]
    assert "disponibil la cerere" not in bucata and "se încheie în aplicație" in bucata
    s7 = t[t.index("## 7."):t.index("## 8.")]
    assert "îmbunătăți Serviciul." not in s7.replace("Nu folosim datele firmelor administrate pentru a îmbunătăți Serviciul.", "")
    assert "Nu folosim datele firmelor administrate pentru a îmbunătăți Serviciul." in s7


# ---------------------------------------------------------------- P11
def test_p11_decizia_veche_e_retrasa_cu_trimiteri():
    d = _citeste("DECIZII.md")
    i = d.index("## Retentie cont gratuit inactiv — 1 an (18.07.2026)")
    cap = d[i:i + 900]
    assert "RETRASĂ la 27.12.2026 (AC1053)" in cap and "8. TRECEREA COMPLETĂ, 21:45" in cap and "§17" in cap
    j = d.index("### 25.07.2026 Retenție 1 an inactivitate")
    assert "RETRASĂ" in d[j:j + 400]
    assert "Ștergerea contului inactiv după 1 an (18.07.2026) se retrage" in d


def test_p11_niciun_job_programat_nu_sterge_conturi_sau_firme():
    """Cont gratuit inactiv 366 de zile, fără încetare: nu-l șterge nimic automat. Joburile (modulele care cheamă `cron.ruleaza`) nu importă
    ștergerile (`tenant_stergere`, `gdpr_sterge`) și nu scriu DELETE / DROP pe conturi, firme sau scheme."""
    rele = []
    for f in sorted(os.listdir(os.path.join(RAD, "core"))):
        if not f.endswith(".py") or f.startswith("test_"):
            continue
        txt = _citeste("core/" + f)
        if "cron.ruleaza(" not in txt:
            continue
        importuri = {a.name for n in ast.walk(ast.parse(txt)) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        if importuri & {"tenant_stergere", "gdpr_sterge"} or re.search(r"DELETE FROM public\.(users|tenants|accounting_firms)|DROP SCHEMA", txt):
            rele.append(f)
    assert rele == []


# ---------------------------------------------------------------- P13
def test_p13_clientul_primeste_textul_fara_conturi():
    from core import tva_incasare as T
    per = [{"de_la": dt.date(2026, 1, 1), "pana_la": None}]
    ies = [{"de_la": dt.date(2026, 1, 1), "pana_la": dt.date(2027, 1, 1)}]
    for data, aplica, p in ((dt.date(2026, 5, 4), True, per), (dt.date(2025, 5, 4), False, per), (dt.date(2027, 5, 4), False, ies)):
        cl = T.text_regim_emitere(data, aplica, p, rol="client")["mesaj"]
        co = T.text_regim_emitere(data, aplica, p)["mesaj"]
        assert not re.search(r"\b44\d\d\b|art\.|Cod fiscal", cl), cl
        assert re.search(r"\b442[78]\b", co), co                    # textul contabilului rămâne cu conturile
    assert "TVA devine exigibilă la încasare" in T.text_regim_emitere(dt.date(2026, 5, 4), True, per, rol="client")["mesaj"]
    js = _citeste("static/js/ecrane/emitere_ecran.js")
    f = js[js.index("export function textTvaIncasare"):js.index("// [lotul 11, decizia Costin 10.3")]
    client = re.findall(r'client \? "([^"]*)"', f)
    assert len(client) == 2 and not any(re.search(r"\b44\d\d\b", x) for x in client) and "TVA devine exigibilă la încasare" in client[0]
    assert 'sesiune.rol() === "client"' in f


# ---------------------------------------------------------------- P14
def test_p14_ghidurile_publicate_fara_limbaj_de_implementare():
    from core import ghid_poarta as G
    pub = [l.strip() for l in _citeste("ghid_publicate.txt").splitlines() if l.strip() and not l.startswith("#")]
    rele = [(s, G.limbaj_implementare(_citeste("ghid/%s.md" % s))) for s in pub if os.path.exists(os.path.join(RAD, "ghid", s + ".md"))]
    assert [x for x in rele if x[1]] == []
    assert len(rele) > 6000


@pytest.mark.parametrize("text", ["valoarea e hardcodată", "valoarea e hardcodata", "HARDCODAT în aplicație", "verificat la nivel de cod",
                                  "la nivel de cód", "La verificarea codului, aplicația", "la verificarea codului sursă"])
def test_p14_garda_prinde_formele_cu_si_fara_diacritice(text):
    from core import ghid_poarta as G
    assert G.limbaj_implementare(text)


@pytest.mark.parametrize("text", ["Cod fiscal art. 297", "codul fiscal", "codul CAEN 4520", "la nivel de cod fiscal", "cod special de TVA",
                                  "la nivel de cod special pentru achiziții"])
def test_p14_garda_lasa_libere_codurile_fiscale(text):
    from core import ghid_poarta as G
    assert G.limbaj_implementare(text) == []


def test_p14_ghidul_cu_limbaj_reintrodus_e_oprit_la_publicare(tmp_path):
    from core import ghid_poarta as G
    sursa = _citeste("ghid/calculeaza-cass-pfa-ul-venit-mare.md")
    p = tmp_path / "calculeaza-cass-pfa-ul-venit-mare.md"
    p.write_text(sursa.replace("fără să-l mai scrii tu pe ecran.", "preluat de la server, nu hardcodat pe ecran."), encoding="utf-8")
    ok, mesaje = G.verifica_ghid(str(p))
    assert not ok and any(m.startswith("LIMBAJ DE IMPLEMENTARE") for m in mesaje)


def test_p14_descrierile_seo_incep_cu_raspunsul_si_au_cel_mult_155():
    for slug, inceput in (("coduri-unitati-masura-folosesc-factura", "Codurile UN/ECE"), ("contul-378-foloseste", "378 ține adaosul"),
                          ("amenda-nedepunerea-termen-declaratii-fiscale", "Firmele: 500–1.000 lei")):
        t = _citeste("ghid/%s.md" % slug)
        d = re.search(r'^description: "(.*)"$', t, re.M).group(1)
        assert d.startswith(inceput) and len(d) <= 155, (slug, len(d))
    assert "25.000-27.000" not in _citeste("ghid/amenda-nedepunerea-termen-declaratii-fiscale.md").split("---")[1]


# ---------------------------------------------------------------- P16
def test_p16_termenul_legal_al_impozitului_micro_pe_trimestrul_iv():
    from core import d100, d710
    r = d100.calcul_d100({"cui": "1"}, 2026, 12, [{"cod_oblig": "121", "suma_dat": 100, "cota": "1"}])
    assert r.obligatii[0].scadenta == "25.06.2027"                    # XML-ul neschimbat: data cerută de validator
    assert r.avertismente == ["Termen legal de depunere și plată: 25.01.2027. Declarația poartă 25.06.2027 fiindcă validatorul ANAF nu "
                              "acceptă altă dată."]
    assert d100.calcul_d100({"cui": "1"}, 2025, 12, [{"cod_oblig": "121", "suma_dat": 100, "cota": "1"}]).avertismente == []
    assert d100.calcul_d100({"cui": "1"}, 2026, 9, [{"cod_oblig": "121", "suma_dat": 100, "cota": "1"}]).avertismente == []
    assert d100.calcul_d100({"cui": "1"}, 2027, 12, [{"cod_oblig": "103", "suma_dat": 100}]).avertismente == []
    from types import SimpleNamespace as NS
    r7 = d710.calcul_d710({"cui": "1"}, NS(an=2026, luna=12, trim=None), None,
                          {"obligatii": [{"cod_oblig": "121", "suma_dat_i": 100, "suma_dat_c": 150, "cota": "1"}]})
    assert r7.obligatii[0].scadenta == "25.06.2027" and r7.avertismente == r.avertismente
    assert d710.calcul_d710({"cui": "1"}, NS(an=2026, luna=9, trim=None), None,
                            {"obligatii": [{"cod_oblig": "121", "suma_dat_i": 100, "suma_dat_c": 150, "cota": "1"}]}).avertismente == []


# ---------------------------------------------------------------- P15.8: modelele de import se potrivesc între ele
def test_p15_8_modelele_de_import_dau_soldurile_balantei_model():
    """Setul de modele (balanța, partenerii, articolele, mijloacele fixe), generat exact cum îl descarcă ecranul (core/test_388_modele_csv.py),
    se potrivește: confruntările importului față de balanța de deschidere (articole, mijloace fixe) nu au nicio diferență, iar partenerii
    dau soldurile 4111 și 401 din balanță. Pe E: 301 = 760 și 371 = 228 față de 371 = 8.000 fără 301; 4111 = 5.000 față de 12.000; 2813 nu se potrivește."""
    from decimal import Decimal as D_
    from core import articole_import_api as AI, mijloace_fixe_import_api as MF, solduri_api
    from core.test_388_modele_csv import MODELE
    det = solduri_api.extrage_balanta_detaliat(("﻿" + MODELE["solduri"]).encode("utf-8"), "model.csv")
    solduri = {r["cont"]: (r["debit"], r["credit"]) for r in det["randuri"]}
    art = AI.extrage(("﻿" + MODELE["articole"]).encode("utf-8"), "a.csv")
    rec_art = AI.reconciliere_balanta(art, solduri)
    assert rec_art and all(abs(x["diferenta"] or 0) < 0.005 for x in rec_art), rec_art
    assert AI.respinse_balanta(art, solduri) == []
    mf = MF.extrage(("﻿" + MODELE["mijloace"]).encode("utf-8"), "m.csv")
    rec_mf = MF.reconciliere_balanta(mf, solduri)
    assert {x["cont"] for x in rec_mf} >= {"2131", "2133", "2813"} and all(abs(x["diferenta"] or 0) < 0.005 for x in rec_mf), rec_mf
    part = {}
    for linie in MODELE["parteneri"].splitlines()[1:]:
        cont, _cui, _den, deb, cred = linie.split(";")
        part[cont] = part.get(cont, D_(0)) + D_(deb.replace(",", ".")) - D_(cred.replace(",", "."))
    for cont, sold in part.items():
        d, c = solduri[cont]
        assert D_(str(d)) - D_(str(c)) == sold, (cont, sold, solduri[cont])
