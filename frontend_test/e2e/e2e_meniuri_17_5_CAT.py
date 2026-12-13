"""Intrările din registru se deschid din căutarea firmei până la formularul operațiunii.
Include deschiderea formularului Produs nou din F070 și operațiuni din F015.
"""
from contextlib import contextmanager
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from conftest import BAZA, sesiune
from core.ceas_proba import MOMENT_REF
from e2e_pilot_17_5_F157 import F1, firm, window


def termeni(intrare):
    return dict.fromkeys([intrare["titlu"], *intrare.get("cuvinte", [])])


def alege_din_cautare(pg, intrare, text, unde=None):
    """Fiecare termen oferă în DOM același rezultat. Clicul consumă obiectul verificat."""
    termeni_de_probat = [text] if isinstance(text, str) else list(text)
    pg.keyboard.press("Control+k")
    camp = pg.locator(".cautare-camp:focus")
    expect(camp).to_have_count(1)
    model = None
    for termen in termeni_de_probat:
        def cautarea_ceruta(raspuns):
            ruta = urlsplit(raspuns.url)
            return ruta.path == "/eu/cautare" and parse_qs(ruta.query).get("q") == [termen]
        with pg.expect_response(cautarea_ceruta) as citire:
            camp.fill(termen)
        assert citire.value.ok, termen
        rezultate = citire.value.json()["rezultate"]
        optiuni = camp.locator("..").get_by_role("option").filter(
            has=pg.locator(".cautare-titlu").and_(pg.get_by_text(intrare["titlu"], exact=True)))
        if unde:
            optiuni = optiuni.filter(has=pg.locator(".cautare-unde").and_(pg.get_by_text(unde, exact=True)))
        expect(optiuni, f"{termen!r} trebuie să ofere {intrare['titlu']!r}").to_have_count(1)
        potriviri = [r for r in rezultate if r["titlu"] == intrare["titlu"] and (not unde or r["unde"] == unde)]
        assert len(potriviri) == 1, (termen, intrare)
        if model is not None:
            assert potriviri[0] == model, (termen, intrare, potriviri, model)
        model = potriviri[0]
    optiuni.click()


def operatiuni():
    rad = Path(__file__).resolve().parents[2]
    with (rad / "core/catalog_ecrane.json").open() as fis:
        return [f for p in json.load(fis) for f in p.get("functii", []) if f["fel"] == "operatiune"]


@contextmanager
def sesiune_izolata(browser, email, latime=603, inaltime=590):
    assert urlsplit(BAZA).hostname in ("127.0.0.1", "localhost")
    with browser.new_context(service_workers="block", viewport={"width": latime, "height": inaltime}) as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune(email))
        yield ctx


@pytest.fixture
def context(browser):
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test") as ctx:
        yield ctx


@pytest.mark.parametrize("op", operatiuni(), ids=lambda op: op["cheie"])
def test_cautarea_duce_la_formularul_operatiunii(context, op):
    with context.new_page() as pg:
        firm(pg, F1)
        alege_din_cautare(pg, op, termeni(op), "Operațiuni speciale › " + op["cat"])
        fer = window(pg)
        expect(fer.locator(".fir-acum")).to_have_text(op["titlu"], timeout=20000)
        expect(fer.locator("#op-trimite")).to_have_count(1)
        expect(fer.locator(".fereastra-fir")).to_contain_text(F1)


def forme_cu_reper():
    rad = Path(__file__).resolve().parents[2]
    with (rad / "core/catalog_ecrane.json").open() as fis:
        return [f for p in json.load(fis) for f in p.get("functii", []) if "reper" in f]


def scriere_formular(identitate, metoda, cale):
    # C304. main.py, produse_potriveste propune cota TVA fără a salva articolul.
    # Orice altă mutație, inclusiv POST .../produse, rămâne interzisă.
    if identitate in {"produs.nou", "sterge-produsul"} and metoda == "POST" and re.fullmatch(
            r"/tenants/[1-9][0-9]*/produse/potriveste", cale):
        return False
    return metoda in {"POST", "PUT", "PATCH", "DELETE"}


def test_previzualizarea_nu_permite_salvarea():
    produse = "/tenants/9049/produse"
    propunere = produse + "/potriveste"
    for actiune in ("produs.nou", "sterge-produsul"):
        assert not scriere_formular(actiune, "POST", propunere)
        for metoda in ("POST", "PUT", "PATCH", "DELETE"):
            for cale in (produse, produse + "/23", propunere + "/salveaza", "/coada"):
                assert scriere_formular(actiune, metoda, cale)
            assert scriere_formular("factura.noua", metoda, propunere)
            if metoda != "POST":
                assert scriere_formular(actiune, metoda, propunere)


@pytest.mark.parametrize("f", forme_cu_reper(), ids=lambda f: f["id"])
def test_actiunea_deschide_formular_fara_sa_scrie(context, f, request):
    from e2e_pilot_17_5_F157 import home
    nume = F1
    if f.get("conditie_firma") == "activitate_exceptata_amef":
        context, nume = request.getfixturevalue("firma_de_proba")
    with context.new_page() as pg:
        if f["firma"]:
            firm(pg, nume)
        else:
            home(pg)
        schimbari = []
        pg.on("request", lambda r: schimbari.append(r.method + " " + urlsplit(r.url).path)
              if scriere_formular(f["id"], r.method, urlsplit(r.url).path) else None)
        alege_din_cautare(pg, f, termeni(f), f["unde"])
        reper = window(pg).locator(f["reper"])
        expect(reper).to_be_attached(timeout=20000)
        if f["pasi"][-1].get("focus"):
            expect(reper).to_be_focused()
        assert not schimbari, schimbari



@pytest.fixture
def firma_de_proba(browser, firma_e2e, request):
    from psycopg2 import sql as interogare
    from conftest import sql

    assert urlsplit(BAZA).hostname in ("127.0.0.1", "localhost")
    assert sql("SELECT current_database()") == [("iconta_test",)]
    # Firma de unică folosință se șterge prin fixture-ul nativ după test.
    schema = interogare.Identifier(firma_e2e["schema"])
    f = request.node.callspec.params.get("tinta") or request.node.callspec.params["f"]
    if f.get("strat_import") == "retete":
        sql(interogare.SQL("UPDATE {}.firma_profil SET caen='5610'").format(schema))
    else:
        sql(interogare.SQL("UPDATE {}.firma_profil SET activitate_exceptata_amef=TRUE, activitate_amef='a'").format(schema))
    with browser.new_context(service_workers="block", viewport={"width": 603, "height": 590}) as ctx:
        ctx.clock.set_fixed_time(MOMENT_REF)
        ctx.add_init_script(sesiune("patron@prisma-cont.test"))
        yield ctx, firma_e2e["nume"]


def ferestre():
    rad = Path(__file__).resolve().parents[2]
    with (rad / "core/catalog_ecrane.json").open() as fis:
        grupuri = json.load(fis)
    intrari = [dict(g["catalog"], fel="ecran", id=g["nume"]) for g in grupuri if "catalog" in g]
    intrari.extend(f for g in grupuri for f in g.get("functii", [])
                   if f["fel"] in ("card", "ecran", "destinatie") and "reper" not in f)
    transferate = {f["inlocuieste_card"] for f in intrari if f.get("inlocuieste_card")}
    return [f for f in intrari if f["fel"] != "card" or f["cheie"] not in transferate]


@pytest.fixture(scope="module")
def conturi():
    from conftest import sql

    [(admin,)] = sql("SELECT email FROM public.users WHERE rol='superadmin' AND activ=true ORDER BY id LIMIT 1")
    [(client,)] = sql("SELECT email FROM public.users WHERE rol='client' AND activ=true ORDER BY id LIMIT 1")
    return {"admin_firma": "dovada.71507@sesiuneab.test", "angajat": "dovada.71508@sesiuneab.test",
            "superadmin": admin, "client": client}


@pytest.fixture
def context_destinatie(browser, conturi, request):
    rol = (request.node.callspec.params["f"].get("roluri") or ["admin_firma"])[0]
    dimensiuni = (603, 590) if rol == "admin_firma" else (1366, 768)
    with sesiune_izolata(browser, conturi[rol], *dimensiuni) as ctx:
        yield ctx


@pytest.fixture(scope="module")
def firma_pentru_declaratie(browser):
    from e2e_pilot_17_5_F157 import home
    with sesiune_izolata(browser, "dovada.71507@sesiuneab.test") as ctx, ctx.new_page() as pg:
        home(pg)
        return pg.evaluate("""async () => {
          const headers = {Authorization: "Bearer " + sessionStorage.getItem("iconta_token")};
          const citeste = async url => {
            const r = await fetch(url, {headers});
            if (!r.ok) throw new Error(url + " " + r.status);
            return r.json();
          };
          const firme = {};
          for (const t of (await citeste("/tenants")).tenants) {
            const d = await citeste("/declaratii/tipuri?tenant_id=" + t.id);
            for (const cod of d.tipuri) if (!(cod in d.neaplicabile)) firme[cod] ??= t.nume;
          }
          return firme;
        }""")


def functii_si_destinatii():
    registru = json.loads((Path(__file__).resolve().parents[2] / "core/catalog_ecrane.json").read_bytes())
    intrari = [dict(g["catalog"], fel="ecran", id=g["nume"], pasi=g["pasi"]) for g in registru if "catalog" in g]
    intrari.extend(f for g in registru for f in g.get("functii", []))
    index = {x["fel"] + ":" + (x.get("id") or x.get("cheie") or x["tip"]): x for x in intrari}
    return [(f, index[f["tinta"]]) for f in intrari if f["fel"] == "functie"]


# [17.5-T] actualizat la AC713 / AC542 (core/catalog_ecrane.json): parametrizarea crește cu destinațiile noi ale registrului — «Autentificare
# în doi pași» (Setări cont și Panou Admin), Jurnalul acțiunilor, acțiunile Băncii, Registrului jurnal, Facturilor primite și «Scoate bonul din listă»
@pytest.mark.parametrize("f,tinta", [(f,f) for f in ferestre()] + functii_si_destinatii(),
                         ids=lambda f: f.get("id") or f.get("cheie") or f.get("tip"))
def test_fereastra_si_contextul_de_la_destinatie(context_destinatie, f, tinta, request):
    import re
    from e2e_pilot_17_5_F157 import home

    rol = (f.get("roluri") or ["admin_firma"])[0]
    ctx = context_destinatie
    nume = "F4 PFA Sistem Real" if tinta.get("regim") == "simpla" else F1
    if tinta["fel"] == "declaratie":
        disponibile = request.getfixturevalue("firma_pentru_declaratie")
        assert tinta["tip"] in disponibile, tinta["tip"]
        nume = disponibile[tinta["tip"]]
    if tinta.get("conditie_firma") == "activitate_exceptata_amef" or tinta.get("strat_import") == "retete":
        ctx, nume = request.getfixturevalue("firma_de_proba")
    with ctx.new_page() as pg:
        pe_firma = tinta.get("firma") or tinta["fel"] in ("card","declaratie","operatiune","bilant")
        if pe_firma:
            firm(pg, nume)
        else:
            home(pg)
        scrieri = []
        pg.on("request", lambda r: scrieri.append((r.method,urlsplit(r.url).path))
              if scriere_formular(f.get("id"), r.method, urlsplit(r.url).path) else None)
        if rol == "client":
            # Portalul are propriile carduri. Căutarea din cabinet și firmă îi respectă rolul.
            expect(pg.locator(".cautare-camp")).to_have_count(0)
            for pas in tinta["pasi"]:
                pg.locator(pas["click"]).filter(has=pg.get_by_text(pas["text"], exact=True)).click()
        else:
            unde = "Fereastra firmei › " + f["grup_titlu"] if f["fel"] == "card" else f["unde"]
            alege_din_cautare(pg, f, termeni(f), unde)
        fer = window(pg)
        if tinta["fel"] == "declaratie":
            expect(fer.locator("#dec-tip")).to_have_value(tinta["tip"])
        else:
            titluri = tinta.get("titluri_destinatie") or [tinta.get("titlu_ecran", tinta["titlu"])]
            expresie = re.compile("^(?:" + "|".join(re.escape(t) for t in titluri) + ")$")
            expect(fer.locator(".fir-acum")).to_have_text(expresie, timeout=16000)
        reper = tinta.get("martor_destinatie") or tinta.get("reper")
        if reper:
            expect(fer.locator(reper)).to_be_attached(timeout=16000)
        if pe_firma:
            expect(fer.locator(".fereastra-fir")).to_contain_text(nume)
        if f.get("ireversibil") == "da":
            if f["id"] == "sterge-produsul":
                assert tinta["cheie"] == "produse"
                expect(fer.locator("#pr-add")).to_be_visible()
                pg.wait_for_load_state("networkidle", timeout=16000)
            assert not scrieri, (f["id"],scrieri)
            expect(fer.get_by_role("alertdialog")).to_have_count(0)
            expect(fer.locator("#fd-storno-ok")).to_have_count(0)


def test_stergerea_raportului_z_duce_la_registru(context):
    from e2e_pilot_17_5_F157 import home
    from e2e_pilot_17_5_V import verdict_real
    with verdict_real("b.15"), context.new_page() as pg:
        home(pg)
        nume = "Șterge raportul Z"
        alege_din_cautare(pg, {"titlu": nume}, nume)
        alegere = window(pg).locator("[data-alege-firma]")
        expect(alegere).to_be_visible()
        alegere.get_by_role("row").filter(has=pg.get_by_text(F1, exact=True)).get_by_role("button", name="Deschide").click()
        expect(window(pg).locator(".fir-acum")).to_have_text("Raport Z")
        expect(window(pg).locator(".fereastra-fir")).to_contain_text(F1)
        expect(window(pg).get_by_role("alertdialog")).to_have_count(0)
