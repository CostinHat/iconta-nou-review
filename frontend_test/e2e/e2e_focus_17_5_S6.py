"""AC375. Ferestrele distincte ale registrului S4, inclusiv destinațiile acțiunilor.
AC376 F019 și AC377 F176. Nicio scriere fiscală prin căutare.
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from conftest import BAZA
from e2e_pilot_17_5_V import verdict_real
from e2e_pilot_17_5_F157 import F1, firm, home, window
from e2e_meniuri_17_5_CAT import (
    alege_din_cautare, conturi, context_destinatie, ferestre, firma_de_proba,
    forme_cu_reper, functii_si_destinatii, operatiuni, sesiune_izolata,
)
from e2e_destinatii_17_5_CAT import declaratii_cu_ecran, firme_declaratii, firme_declaratii_speciale

SEF = "dovada.71507@sesiuneab.test"
DIM = [(603, 590), (1366, 768)]


def cheie(f):
    return f["fel"] + ":" + (f.get("id") or f.get("cheie") or f["tip"])


def destinatii():
    toate = ferestre() + forme_cu_reper() + operatiuni() + declaratii_cu_ecran()
    identitati = {cheie(f) for f in toate}
    assert len(identitati) == len(toate)
    transfer = {"card:" + f["inlocuieste_card"] for f in toate if f.get("inlocuieste_card")}
    functii = functii_si_destinatii()
    assert {cheie(t) for _, t in functii} <= identitati | transfer
    catalog = json.loads((Path(__file__).resolve().parents[2] / "core/catalog_ecrane.json").read_bytes())
    sursa = {"ecran:" + g["nume"] for g in catalog if "catalog" in g}
    sursa.update(cheie(f) for g in catalog for f in g.get("functii", []) if f.get("acces") != "fără ecran")
    assert sursa == identitati | transfer | {cheie(f) for f, _ in functii}
    return toate


def firma(pg, nume):
    firm(pg, nume)
    expect(window(pg).locator("#firma-emite-direct")).to_be_visible()


def deschide(pg, f, nume):
    fel = f["fel"]
    if f.get("firma") or fel in ("card", "declaratie", "operatiune", "bilant"):
        firma(pg, nume)
    else:
        home(pg)
    if (f.get("roluri") or [""])[0] == "client":
        for pas in f["pasi"]:
            pg.locator(pas["click"]).filter(has=pg.get_by_text(pas["text"], exact=True)).click()
    else:
        unde = f.get("unde")
        if fel == "card":
            unde = "Fereastra firmei › " + f["grup_titlu"]
        if fel == "operatiune":
            unde = "Operațiuni speciale › " + f["cat"]
        alege_din_cautare(pg, f, f["titlu"], unde)
    w = window(pg)
    if fel in ("bilant", "declaratie"):
        expect(w.locator("#bl-tip" if fel == "bilant" else "#dec-tip")).to_have_value(f["tip"], timeout=20000)
    elif f.get("reper"):
        expect(w.locator(f["reper"])).to_be_attached(timeout=16000)
    else:
        titluri = f.get("titluri_destinatie") or [f.get("titlu_ecran", f["titlu"])]
        expect(w.locator(".fir-acum")).to_have_text(re.compile("^(?:" + "|".join(map(re.escape, titluri)) + ")$"), timeout=16000)
        if f.get("martor_destinatie"):
            expect(w.locator(f["martor_destinatie"])).to_be_attached(timeout=16000)
    return w.locator(".fereastra").first


def limite(pg, dialog, cod):
    # Independent de implementarea aplicației. Folosim tastatura reală și verificăm
    # obiectul DOM de la marginea opusă, nu numai faptul că focusul a rămas undeva.
    rezultat = []
    for lat, h in DIM:
        pg.set_viewport_size({"width":lat, "height":h})
        pg.wait_for_load_state("networkidle", timeout=15000)
        dialog.evaluate("e => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => ok(true))))")
        for sens in ["Shift+Tab", "Tab"]:
            origine = dialog.evaluate("""(d, inapoi) => {
              const a = [...d.querySelectorAll("*")].filter(e => e.tabIndex >= 0 &&
                !e.matches(":disabled") && !e.closest("[hidden],[inert]") && e.getClientRects().length &&
                getComputedStyle(e).visibility === "visible");
              if (!a.length) return false;
              const p = inapoi ? a[0] : a.at(-1);
              window.__margineS5 = inapoi ? a.at(-1) : a[0];
              p.focus({preventScroll:true});
              return document.activeElement === p;
            }""", sens == "Shift+Tab")
            assert origine, (cod, lat, sens, "controlul inițial nu a primit focus")
            pg.keyboard.press(sens)
            rezultat.append(dialog.evaluate("""(d,k) => {
              const a = document.activeElement, b = window.__margineS5;
              delete window.__margineS5;
              return [innerWidth,k,d.contains(a),a===b,a.id||a.className||a.tagName,b.id||b.className||b.tagName];
            }""", sens))
    print("LIMITE", json.dumps([cod, rezultat],ensure_ascii=False), flush=True)
    return rezultat


TINTE = destinatii()


@pytest.mark.parametrize("f,pas", [(f, "b." + str(i)) for i,f in enumerate(TINTE,1)], ids=[cheie(f) for f in TINTE])
def test_fereastra_din_registru(f, pas, context_destinatie, request):
    with verdict_real(pas):
        ctx = context_destinatie
        nume = "F4 PFA Sistem Real" if f.get("regim") == "simpla" else F1
        if f["fel"] in ("declaratie", "bilant"):
            firme = request.getfixturevalue("firme_declaratii")
            if f["fel"] == "declaratie" and f.get("acces") == "declarații speciale":   # [17.5-T] actualizat la AC436 (catalog_ecrane.json, grupul speciale)
                firme = request.getfixturevalue("firme_declaratii_speciale")
            nume = next(t["nume"] for t in firme if (t["tip"] == "srl" if f["fel"]=="bilant" else f["tip"] in t["disponibile"]))
        if f.get("conditie_firma") == "activitate_exceptata_amef" or f.get("strat_import") == "retete":
            ctx,nume = request.getfixturevalue("firma_de_proba")
        with ctx.new_page() as pg:
            dialog = deschide(pg,f,nume)
            cod = cheie(f)
            # S7. Include destinațiile fără rând propriu în matricea ferestrelor.
            from scripts.verificator_design import selectie_initiala
            for lat, h in [*DIM, (2133, 1111)]:
                pg.set_viewport_size({"width": lat, "height": h})
                pg.wait_for_load_state("networkidle", timeout=15000)
                dialog.evaluate("e => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => ok(true))))")
                ds = selectie_initiala(pg, cod)
                print("DS2", json.dumps([cod,lat,h,ds],ensure_ascii=False), flush=True)
                assert ds["verdict"] == "TRECE", (cod,lat,h,ds)
            rezultat = limite(pg, dialog, cod)
            assert all(r[2] and r[3] for r in rezultat), (cod, rezultat)
