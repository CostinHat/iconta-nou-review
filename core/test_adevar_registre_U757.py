# -*- coding: utf-8 -*-
"""core/test_adevar_registre_U757.py — AC670 (CONFORMITATE R7): adevărul câmpurilor obligatorii, primele două registre.

Pentru CONFORMITATE.md și TESTE.md fiecare câmp obligatoriu are o clasă: `adevar` (un control cu sursă independentă: istoricul git,
fișierele de pe disc, corpul registrului), cu testul care îl face, sau `prezenta` (se poate controla mecanic numai prezența / forma),
cu motivul precis. Numitorul nu se scrie de mână: se derivă din cititorii registrelor (`core/test_conformitate.py` pentru
CONFORMITATE.md, `core/agenda.py` pentru TESTE.md); un câmp citit de ei și neclasificat aici face garda roșie.

Două controale de adevăr sunt noi, fiecare cu perechea nominal / negativ pe text:
  - CONFORMITATE.md: `măsurat la` nu precede data commitului din `pe commit` (sursa: git) — o dată mutată înaintea commitului, cu
    prezența păstrată, cade; un `pe commit` 9999999 (formă de hash, commit inexistent) cade;
  - TESTE.md: fiecare funcție de test numită în Inventarul A există în unul dintre fișierele aceluiași rând — un identificator
    inexistent, cu prezența păstrată, cade.
Câmpurile de judecată (cifra, ce nu vede, condiția de deblocare, temeiurile, riscul) nu se certifică: clasa lor e `prezenta`.
"""
import io
import os
import re
import subprocess

import pytest

import core.test_conformitate as _tc
from core import agenda as _ag

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

A = "adevar"
P = "prezenta"
TC = "core/test_conformitate.py::"
TA = "core/test_agenda.py::"
TU = "core/test_adevar_registre_U757.py::"

# (registru, zona:câmp) -> (clasa, regula / cititorul, sursa independentă sau motivul pentru care se controlează numai prezența)
CONFORMITATE = {
    "sectiune:stare": (P, TC + "test_starea_e_dintre_cele_patru", "judecata asupra măsurătorii; mecanic: enumerarea și coerența cu cifra și calibrarea (" + TC + "test_masuratele_au_cifra_si_calibrare, test_neinceputa_nu_pretinde_masuratoare)"),
    "sectiune:cifra": (P, TC + "test_niciun_camp_obligatoriu_gol", "rezultatul măsurătorii; sursa independentă ar fi re-rularea instrumentului numit în «calibrare», care nu e un câmp citibil; PARȚIAL se citește ca plafon (" + TC + "test_partialele_spun_ca_cifra_e_plafon)"),
    "sectiune:instanțe": (P, TC + "test_niciun_camp_obligatoriu_gol", "exemple alese de om (fișier:linie în proză), fără listă canonică de confruntat"),
    "sectiune:calibrare": (P, TC + "test_masuratele_au_cifra_si_calibrare", "descrierea calibrării; mecanic numai «găsit» la MĂSURATĂ"),
    "sectiune:ce nu vede": (P, TC + "test_niciun_camp_obligatoriu_gol", "judecata asupra limitelor instrumentului"),
    "sectiune:unde ajunge efectul": (P, TC + "test_efectul_e_al_interdictiei_nu_al_grupului", "judecată; mecanic numai că nu e textul grupului"),
    "sectiune:măsurat la": (A, TU + "test_conformitate_masurat_la_nu_precede_commitul", "git: data commitului din «pe commit»"),
    "sectiune:pe commit": (A, TC + "test_commiturile_din_registru_exista", "git: obiectul commit există (și " + TU + "test_conformitate_pe_commit_inexistent_cade)"),
    "sectiune:felul limitei": (P, TC + "test_partialele_declara_FELUL_limitei", "enumerare DOMENIU / ORBIRE; alegerea e judecată"),
    "antet:etapa": (P, TC + "test_etapa_e_dintre_cele_cinci", "etapa curentă e o declarație de lucru; mecanic numai enumerarea"),
    "antet:pasul curent": (P, TC + "test_pasul_curent_nu_devine_naratiune", "declarație de lucru; mecanic numai plafonul de lungime"),
    "antet:criteriul de terminare": (P, TC + "test_criteriul_si_ce_lipseste_nu_sunt_aceeasi_fraza", "judecată; mecanic numai că nu e copia lui «ce lipsește»"),
    "antet:ce lipsește": (P, TC + "test_criteriul_si_ce_lipseste_nu_sunt_aceeasi_fraza", "judecată asupra lucrului rămas; mecanic numai că diferă de criteriu"),
    "antet:decizii care blochează": (A, TC + "test_antetul_nu_spune_niciuna_cand_corpul_are_o_decizie", "corpul registrului: restanțele DECIZIE deschise (și " + TC + "test_deciziile_numite_in_antet_sunt_DESCHISE)"),
    "antet:avertisment la cifre": (P, TC + "test_antetul_nu_scrie_nicio_cifra_de_NUMARARE", "proză; mecanic numai interdicția cifrelor de numărare"),
    "antet:ultima actualizare": (A, TC + "test_antetul_nu_e_stale", "git: registrul modificat față de HEAD / ultimul commit care l-a atins"),
    "antet:cel mai vechi commit din registru": (A, TC + "test_antetul_numeste_cel_mai_vechi_commit", "git: datele commiturilor «pe commit»"),
    "restanta:felul": (P, TC + "test_felurile_de_blocaj_sunt_cele_patru", "enumerare; alegerea felului e judecată"),
    "restanta:cine deblochează": (P, TC + "test_o_restanta_EXTERN_are_cerere_specifica", "enumerare; EXTERN cere cererea scrisă"),
    "restanta:unde intră": (P, TC + "test_fiecare_restanta_spune_unde_intra_si_de_cate_ori_a_fost_reluata", "trimitere scrisă de om (etapă, interdicție)"),
    "restanta:reluări": (P, TC + "test_trei_reluari_fara_rezultat_cer_rescrierea_conditiei", "istoric al redeschiderilor: marcajul «RELUATĂ» din corp nu e o sursă (19 nepotriviri din 193, măsurat 17.12.2026), iar git nu marchează redeschiderile"),
    "restanta:stare": (P, TC + "test_fiecare_restanta_e_completa", "enumerare DESCHISĂ / REZOLVATĂ; REZOLVATĂ cere «rezolvată pe commit»"),
    "restanta:deschisă pe commit": (A, TC + "test_commiturile_restantelor_exista", "git: obiectul commit există"),
    "restanta:rezolvată pe commit": (A, TC + "test_commiturile_restantelor_exista", "git: obiectul commit există (sau marcajul commitului care conține intrarea)"),
    "restanta:ce blochează": (P, TC + "test_fiecare_restanta_e_completa", "judecată asupra efectului blocajului; mecanic numai prezența"),
    "restanta:condiția de deblocare": (P, TC + "test_fiecare_restanta_e_completa", "judecată asupra închiderii; mecanic prezența și regula celor trei reluări"),
    "restanta:planul": (P, TC + "test_restanta_care_cere_decizie_a_citit_planul", "trimitere în plan scrisă de om"),
}

TESTE = {
    "A:cluster": (P, TA + "test_agenda_ruleaza_fara_eroare", "numele clusterului e dat de om"),
    "A:modul": (P, TA + "test_agenda_ruleaza_fara_eroare", "eticheta domeniului fiscal, nu o cale"),
    "A:fisiere": (A, TA + "test_fiecare_modul_A_are_fisier_de_test", "disc: fișierul core/<f> există (și " + TA + "test_fisiere_coloana_completa)"),
    "A:verificat": (A, TA + "test_verificarile_A_nu_sunt_in_urma_codului", "git: funcția de test neschimbată substanțial după data bifei"),
    "A:verificat_raw": (A, TA + "test_bifa_bumpuita_are_motiv", "git: prima apariție a bifei în istoricul TESTE.md"),
    "A:risc": (P, TA + "test_agenda_ruleaza_fara_eroare", "judecată FISCAL / STRUCTURĂ"),
    "A:temeiuri": (P, TA + "test_agenda_ruleaza_fara_eroare", "temeiul juridic se confruntă la sursa oficială (CLAUDE.md §10), nu mecanic"),
    "A:functie": (A, TU + "test_teste_functiile_numite_exista_in_fisierele_randului", "disc: `def <funcție>` în unul dintre fișierele rândului"),
    "B:faza": (P, TA + "test_agenda_ruleaza_fara_eroare", "starea campaniei, declarată"),
    "B:stare_faza": (P, TA + "test_agenda_ruleaza_fara_eroare", "starea campaniei, declarată"),
    "B:etapa": (P, TA + "test_agenda_ruleaza_fara_eroare", "etapă a sesiunii B, declarată"),
    "B:stare_etapa": (P, TA + "test_agenda_ruleaza_fara_eroare", "bifa etapei, declarată"),
    "fir:antet": (P, TA + "test_agenda_ruleaza_fara_eroare", "firul de lucru, scris de om"),
    "fir:urmator": (P, TA + "test_agenda_ruleaza_fara_eroare", "pasul următor declarat"),
    "secventa:pozitie": (A, TA + "test_secventa_persistata_e_topologica", "graful clusterelor (core.agenda.graf_clustere)"),
    "secventa:cluster": (A, TA + "test_secventa_persistata_e_actuala", "Inventarul A și graful"),
    "secventa:dependenta": (A, TA + "test_secventa_persistata_e_topologica", "graful clusterelor"),
}


def _numitor_conformitate():
    """Câmpurile citite de cititorul registrului, pe zone: tuplurile lui și literalele trimise lui `_camp` / `_val`."""
    sect = set(_tc.CAMPURI) | set(_tc.CAMPURI_MASURARE) | {"felul limitei"}
    antet = set(_tc.ANTET_CAMPURI) | {"cel mai vechi commit din registru"}
    rest = set(_tc.CAMPURI_RESTANTA) | {"rezolvată pe commit", "planul"}
    return {"sectiune:" + c for c in sect} | {"antet:" + c for c in antet} | {"restanta:" + c for c in rest}


def _literale_citite():
    src = io.open(os.path.join(RAD, "core", "test_conformitate.py"), encoding="utf-8").read()
    return set(re.findall(r'_(?:camp|val)\([^,()]+,\s*"([^"]+)"', src))


def _numitor_teste():
    rand = (_ag.stare_sesiune_a() or {"rows": [{}]})["rows"][0]
    return ({"A:" + k for k in rand}
            | {"B:faza", "B:stare_faza", "B:etapa", "B:stare_etapa", "fir:antet", "fir:urmator",
               "secventa:pozitie", "secventa:cluster", "secventa:dependenta"})


def test_conformitate_numaratorul_coincide_cu_numitorul():
    numitor = _numitor_conformitate()
    assert set(CONFORMITATE) == numitor, (sorted(numitor - set(CONFORMITATE)), sorted(set(CONFORMITATE) - numitor))
    citite = _literale_citite()
    neacoperite = sorted(c for c in citite if not any(k.split(":", 1)[1] == c for k in numitor))
    assert not neacoperite, "câmpuri citite de test_conformitate.py și neclasificate: %s" % neacoperite
    assert len(numitor) == 27


def test_teste_numaratorul_coincide_cu_numitorul():
    numitor = _numitor_teste()
    assert set(TESTE) == numitor, (sorted(numitor - set(TESTE)), sorted(set(TESTE) - numitor))
    assert len(numitor) == 17


@pytest.mark.parametrize("registru,clasif", [("CONFORMITATE.md", CONFORMITATE), ("TESTE.md", TESTE)])
def test_fiecare_clasificare_numeste_un_test_existent_si_un_motiv(registru, clasif):
    rele = []
    for camp, (clasa, cititor, sursa) in sorted(clasif.items()):
        f, fn = cititor.split("::")
        src = io.open(os.path.join(RAD, f), encoding="utf-8").read()
        if clasa not in (A, P):
            rele.append("%s: clasa %r" % (camp, clasa))
        if not re.search(r"^def %s\(" % re.escape(fn), src, re.M):
            rele.append("%s: %s nu există" % (camp, cititor))
        if len(sursa) < 10:
            rele.append("%s: motivul / sursa lipsește" % camp)
    assert not rele, "%s:\n%s" % (registru, "\n".join(rele))


# ── CONFORMITATE.md: `măsurat la` nu precede commitul din `pe commit` (git) ──

def _git(*a):
    return subprocess.run(["git", "-C", RAD, *a], capture_output=True, text=True)


def _sectiuni(text):
    buc = re.split(r"^## (\d+)\s*[—-]\s*(.+)$", text, flags=re.M)
    return {int(buc[k]): buc[k + 2] for k in range(1, len(buc), 3)}


def abateri_masurare(text):
    """[(secțiune, motiv)] — `pe commit` inexistent în git sau `măsurat la` înaintea datei acelui commit."""
    out = []
    for n, corp in sorted(_sectiuni(text).items()):
        d, h = _tc._val(corp, "măsurat la") or "—", _tc._val(corp, "pe commit") or "—"
        if h == "—" or d == "—":
            continue
        r = _git("log", "-1", "--format=%cs", "%s^{commit}" % h)
        if r.returncode != 0 or not r.stdout.strip():
            out.append((n, "pe commit %s nu există în istoric" % h))
        elif d < r.stdout.strip():
            out.append((n, "măsurat la %s precede commitul %s din %s" % (d, h, r.stdout.strip())))
    return out


def _conf():
    return io.open(os.path.join(RAD, "CONFORMITATE.md"), encoding="utf-8").read()


def _prima_masurata(text):
    for n, corp in sorted(_sectiuni(text).items()):
        if (_tc._val(corp, "pe commit") or "—") != "—" and (_tc._val(corp, "măsurat la") or "—") != "—":
            return n, corp
    raise AssertionError("nicio secțiune măsurată")


def test_conformitate_masurat_la_nu_precede_commitul():
    t = _conf()
    masurate = [n for n, c in _sectiuni(t).items() if (_tc._val(c, "pe commit") or "—") != "—"]
    assert len(masurate) >= 40, "anti-vacuu: %d secțiuni cu commit" % len(masurate)
    assert abateri_masurare(t) == []


def test_conformitate_data_mutata_inaintea_commitului_cade():
    t = _conf()
    n, corp = _prima_masurata(t)
    d = _tc._val(corp, "măsurat la")
    corp2 = re.sub(r"(\*\*măsurat la\*\*[ \t]*:[ \t]*`?)%s" % re.escape(d), r"\g<1>2020-01-01", corp, count=1)
    assert corp2 != corp and _tc._val(corp2, "măsurat la") == "2020-01-01"   # prezența păstrată
    gresit = t.replace(corp, corp2, 1)
    assert [x for x in abateri_masurare(gresit) if x[0] == n and "precede" in x[1]], abateri_masurare(gresit)


def test_conformitate_pe_commit_inexistent_cade():
    t = _conf()
    n, corp = _prima_masurata(t)
    h = _tc._val(corp, "pe commit")
    corp2 = corp.replace(h, "9999999", 1)
    assert _tc._val(corp2, "pe commit") == "9999999"
    assert [x for x in abateri_masurare(t.replace(corp, corp2, 1)) if x[0] == n and "nu există" in x[1]]


# ── TESTE.md: funcțiile numite în Inventarul A există în fișierele rândului ──

def functii_absente(rows):
    out = []
    for r in rows:
        src = "".join(io.open(os.path.join(RAD, "core", f), encoding="utf-8").read()
                      for f in r["fisiere"] if os.path.exists(os.path.join(RAD, "core", f)))
        for fn in r["functie"]:
            if not re.search(r"^\s*def %s\b" % re.escape(fn), src, re.M):
                out.append((r["cluster"], fn))
    return out


def _randuri_din(text, monkeypatch, tmp_path):
    p = tmp_path / "TESTE.md"
    p.write_text(text, encoding="utf-8")
    monkeypatch.setattr(_ag, "_TESTE", p)
    return _ag.stare_sesiune_a()["rows"]


def test_teste_functiile_numite_exista_in_fisierele_randului():
    rows = _ag.stare_sesiune_a()["rows"]
    numite = sum(len(r["functie"]) for r in rows)
    assert numite >= 200, "anti-vacuu: %d funcții numite" % numite
    assert functii_absente(rows) == []


def test_teste_identificator_inexistent_cade(monkeypatch, tmp_path):
    t = io.open(os.path.join(RAD, "TESTE.md"), encoding="utf-8").read()
    rows = _ag.stare_sesiune_a()["rows"]
    r0 = next(r for r in rows if r["functie"])
    fn = r0["functie"][0]
    i = t.index("## Inventarul de acoperit în A")
    linii = t[i:].split("\n")
    k = next(k for k, ln in enumerate(linii) if ln.strip().startswith("|")
             and len(ln.strip().strip("|").split("|")) > 6 and fn in ln.strip().strip("|").split("|")[6])
    cel = linii[k].strip().strip("|").split("|")
    cel[6] = cel[6].replace(fn, "test_inexistent_u757", 1)
    linii[k] = "|" + "|".join(cel) + "|"
    gresit = t[:i] + "\n".join(linii)
    rows2 = _randuri_din(gresit, monkeypatch, tmp_path)
    assert any("test_inexistent_u757" in r["functie"] for r in rows2)   # prezența păstrată
    assert ("test_inexistent_u757" in [f for _c, f in functii_absente(rows2)])
