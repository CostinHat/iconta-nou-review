"""AC370. Trasee Pilot F012, F026, F028 și F031. Recepția și plasa folosesc aceleași ecrane și aceleași gesturi pe copia restaurată."""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from conftest import BAZA, sesiune, sql
from core.ceas_proba import MOMENT_REF
from e2e_pilot_17_5_F157 import F1, F5, home, window
from e2e_pilot_17_5_V import verdict_real
from e2e_pilot_17_5_V2 import pereche_note

ROOT = Path(__file__).resolve().parents[2]
CAP = Path("docs/dovezi/17_5_S1/prag_clicuri.json")
ISTORIC = {"factura": 8, "extras": 10, "nir": 15, "inchidere": 10, "d300": 12,
           "d394": 12, "d112": 12, "solicitare": 5}
SEF = "dovada.71507@sesiuneab.test"
ASISTENT = "dovada.71508@sesiuneab.test"


def _pagina(browser, email):
    assert urlsplit(BAZA).hostname in ("localhost", "127.0.0.1")
    assert sql("SELECT current_database()") == [("iconta_test",)]
    with browser.new_context(viewport={"width": 603, "height": 590}, service_workers="block") as c:
        c.clock.set_fixed_time(MOMENT_REF)
        c.add_init_script(sesiune(email))
        pg = c.new_page()
        pg.set_default_timeout(12000)
        yield pg


@pytest.fixture
def pagina(browser):
    yield from _pagina(browser, SEF)


@pytest.fixture
def pagina_asistent(browser):
    yield from _pagina(browser, ASISTENT)


CARD_FIRME = "button.cab-card:has([data-cheie='firme'])"


def deschide_lista(pg, firma):
    pg.locator(CARD_FIRME).click()
    w = window(pg)
    w.locator("#opt-existente").click()
    buton = w.locator("#firme-lista button.firme-rand").filter(has=pg.get_by_text(firma, exact=True))
    expect(buton).to_be_visible()
    return buton


def rand(zona, nume):
    return zona.get_by_role("row").filter(has=zona.page.get_by_role("cell", name=nume, exact=True))


@pytest.mark.parametrize("lat,inalt,pas", [(603, 590, "b.1"), (1366, 768, "b.2")])
def test_blocul_si_geometria(pagina, lat, inalt, pas):
    with verdict_real(pas):
        pagina.set_viewport_size({"width": lat, "height": inalt})
        home(pagina)
        expect(pagina.locator(".firmele-mele")).to_have_count(0)
        expect(pagina.locator(CARD_FIRME)).to_be_visible()
        # AC380. Geometria și acțiunile tabelului se păstrează la asistent.
        with pagina.context.browser.new_context(viewport=pagina.viewport_size, service_workers="block") as c:
            c.add_init_script(sesiune(ASISTENT))
            pg = c.new_page()
            home(pg)
            zona = pg.locator(".firmele-mele")
            expect(zona).to_have_count(1)
            expect(rand(zona, F1).get_by_role("button", name="Deschide")).to_be_visible()
            expect(zona.get_by_role("columnheader")).to_have_text(["Firma", "CUI", "Acțiune"])
            assert zona.evaluate("""e => {
              const g = e.parentElement.querySelector(':scope > .cab-grila');
              const a = e.getBoundingClientRect(), b = g.getBoundingClientRect();
              return a.height > 0 && b.height > 0 && a.bottom <= b.top + 1 &&
                a.left >= -1 && a.right <= innerWidth+1 && document.documentElement.scrollWidth <= innerWidth+1 &&
                [...e.querySelectorAll('tbody button')].every(x => {
                  const t=x.getBoundingClientRect(), r=x.closest('tr').getBoundingClientRect();
                  return t.height > 0 && t.width > 0 && t.top >= r.top-1 && t.bottom <= r.bottom+1 && t.right <= a.right+1;
                });
            }""")


def test_selectie_reala_si_antet(pagina):
    with verdict_real("b.3"):
        home(pagina)
        deschide_lista(pagina, F1).click()
        w = window(pagina)
        expect(w.locator("#fa-facturi")).to_be_visible()
        expect(w.locator("#firma-emite-direct")).to_be_visible()
        w.locator("#firma-emite-direct").click()
        expect(w.locator("#em-cui")).to_be_visible()
        w.locator("button[data-schimba-firma]").click()
        liste = w.locator("[data-alege-firma]")
        expect(liste.get_by_role("searchbox")).to_be_visible()
        rand(liste, F5).get_by_role("button", name="Deschide").click()
        assert pagina.evaluate("JSON.parse(localStorage.getItem('iconta_firme_recente:71507'))")[:2] == [105783, 105779]
        expect(w.locator(".fir-firma")).to_have_attribute("title", F5 + " · CUI 40510009")
        expect(w.locator("#fg-termene button")).to_have_attribute("aria-expanded", "false")
        # [17.5-T] actualizat la comanda 17.5-A4 AC610 (static/js/ecrane/firme.js:689, 697): cardurile canonice din «Zi de zi», cu «Termene» pliat
        expect(w.locator("#fgc-zilnic #fa-declaratii")).to_be_visible()
        expect(w.locator("#fgc-zilnic #fa-inchidere")).to_be_visible()
        w.locator("button[data-schimba-firma]").click()
        expect(liste.get_by_role("row").nth(1)).to_contain_text(F5)
        w.locator(".nav-x").click()
        expect(pagina.locator(".firmele-mele")).to_have_count(0)


def test_firmele_asistentului(browser):
    with verdict_real("b.4"), browser.new_context(service_workers="block") as c:
        c.add_init_script(sesiune(ASISTENT))
        pg = c.new_page()
        home(pg)
        z = pg.locator(".firmele-mele")
        expect(z).to_be_visible()
        expect(z.locator("tbody tr")).to_have_count(3)
        assert sorted(z.locator("tbody td:first-child").all_text_contents()) == sorted(
            [F1, "F2 Profit Amortizare SRL", F5])
        expect(z.get_by_role("searchbox")).to_have_count(0)
        expect(z.get_by_text("FISCALOS ICONTA S.R.L.")).to_have_count(0)


@pytest.mark.parametrize("n,pas", [(0, "b.5"), (10, "b.6"), (11, "b.7")])
def test_limita_si_cautarea(pagina_asistent, n, pas):
    pagina = pagina_asistent
    with verdict_real(pas):
        # Caz de limită al prezentării. Drepturile și recența se probează separat pe serverul real.
        firme = [{"id": k, "nume": f"Firma probă {k:02}", "cui": str(90000+k)} for k in range(n)]
        pagina.route("**/tenants", lambda r: r.fulfill(json={"tenants": firme}))
        home(pagina)
        z = pagina.locator(".firmele-mele")
        expect(z).to_be_visible()
        if n == 0:
            expect(z).to_contain_text("Nicio firmă disponibilă.")
        expect(z.locator("tbody tr")).to_have_count(min(n, 10))
        if n <= 10:
            expect(z.get_by_role("searchbox")).to_have_count(0)
            return
        camp = z.get_by_role("searchbox")
        for termen in ("90010", "proba 10"):
            camp.fill(termen)
            expect(z.locator("tbody tr")).to_have_count(1)
            expect(z.locator("tbody tr")).to_contain_text("Firma probă 10")
        camp.fill("absent")
        expect(z).to_contain_text("Nicio firmă găsită.")
        camp.fill("")
        expect(z.locator("tbody tr")).to_have_count(10)


class Traseu:
    """Un clic înseamnă un eveniment de pointer autentic pe controlul cerut."""
    def __init__(self, pg):
        self.pg = pg
        self.w = window(pg)
        self.evenimente = []
        self.faza = "navigare"

    def clic(self, el, nume, intentie=False, *, punct=None):
        el.wait_for(state="visible")
        assert el.count() == 1 and el.is_enabled(), nume
        # Pentru acțiunea terminală care scrie direct, receptorul de captură oprește
        # propagarea înainte de ascultătorul aplicației. Nu se apasă niciun „Da” final.
        el.evaluate("""(e, opreste) => {
          window.__clicR1 = 0;
          function numara(ev) {
            if (!ev.isTrusted || !ev.composedPath().includes(e)) return;
            window.__clicR1++;
            window.removeEventListener('click', numara, true);
            if (opreste) { ev.preventDefault(); ev.stopImmediatePropagation(); }
          }
          window.addEventListener('click', numara, true);
        }""", intentie)
        if punct is None:
            el.evaluate("e => e.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'})")
            el.click()
        else:
            self.pg.mouse.click(*punct)
        assert self.pg.evaluate("window.__clicR1") == 1, nume
        self.evenimente.append([self.faza, nume, "intenție fără scriere" if intentie else "clic"])

    def intra(self, firma, baza):
        home(self.pg)
        self.clic(self.pg.locator(CARD_FIRME), "Firme")
        self.clic(self.w.locator("#opt-existente"), "Firme existente")
        self.clic(self.w.locator("#firme-lista button.firme-rand").filter(
            has=self.pg.get_by_text(firma, exact=True)), firma)
        expect(self.w.locator(".fir-firma")).to_contain_text(firma)

    def card(self, cheie):
        el = self.w.locator("#fa-" + cheie)
        el.wait_for(state="attached")
        grup = el.locator("xpath=ancestor::div[starts-with(@id,'fgc-')][1]")
        if not grup.is_visible():
            buton = self.w.locator(f'button[aria-controls="{grup.get_attribute("id")}"]')
            expect(buton).to_have_attribute("aria-expanded", "false")
            self.clic(buton, buton.inner_text().strip())
        self.clic(el, cheie)

    def coada(self):
        self.clic(self.w.locator(".nav-x"), "Închide fereastra")
        self.clic(self.pg.locator("button.cab-card:has([data-cheie='validat'])"), "De validat")

    def nota(self, note, i):
        self.coada()
        marker, ids = note
        self.w.locator("#val-cauta").fill(marker)
        grup = self.w.locator(f'[data-coada-ids="{ids[i]}"]')
        buton = grup.locator('[data-act="valideaza-nota"]')
        if not buton.is_visible():
            self.clic(grup.locator("tr.tn-rand button[aria-expanded]").first, "Deschide nota")
        self.clic(buton, "Validează", intentie=True)

    def urmareste_filele(self):
        self.pg.evaluate("""() => {
          window.__fileMasurateS1 = [];
          document.addEventListener('click', ev => {
            const tab = ev.target.closest('[role="tab"][data-fila]');
            if (ev.isTrusted && tab) window.__fileMasurateS1.push(tab.innerText.trim());
          }, true);
        }""")

    def verifica_filele(self):
        observate = self.pg.evaluate("window.__fileMasurateS1")
        consemnate = [nume.removeprefix("Filă ") for _, nume, _ in self.evenimente if nume.startswith("Filă ")]
        assert observate == consemnate, (observate, consemnate)

    def camp(self, selector):
        el = self.w.locator(selector)
        el.wait_for(state="attached")
        panou = el.locator("xpath=ancestor::*[@role='tabpanel'][1]")
        if panou.count() and not panou.is_visible():
            fila = panou.get_attribute("data-fila")
            tab = self.w.locator(f'[role="tab"][data-fila="{fila}"]')
            self.clic(tab, "Filă " + tab.inner_text().strip())
            expect(tab).to_have_attribute("aria-selected", "true")
            expect(panou).to_be_visible()
        return el

    def alegere(self, selector, valoare):
        el = self.camp(selector)
        if el.input_value() == valoare:
            return
        eticheta = f"{selector} {valoare}"
        # Lista scurtă și comutatorul preced sursa. Lista cu căutare o urmează.
        anterior = el.locator("xpath=preceding-sibling::*[1]")
        lista = el.locator("xpath=following-sibling::*[1][contains(concat(' ',normalize-space(@class),' '),' ds-lista ')]")
        rol = anterior.get_attribute("role") if anterior.count() else None
        if rol == "radiogroup" and anterior.is_visible():
            self.clic(anterior.locator(f'button[data-valoare="{valoare}"]'), eticheta)
        elif rol == "switch" and anterior.is_visible():
            self.clic(anterior, eticheta)
        elif lista.count() and lista.is_visible():
            opt = el.locator(f'option[value="{valoare}"]')
            nume = opt.evaluate("o => (o.dataset.nume || o.textContent).trim()")
            if not lista.get_by_role("listbox").is_visible():
                self.clic(lista.locator(".ds-lista-titlu"), f"Deschide lista {selector}")
            rand = lista.get_by_role("option").filter(has=self.pg.get_by_text(nume, exact=True))
            self.clic(rand, eticheta)
        else:
            assert el.get_attribute("aria-hidden") != "true" and el.is_visible(), (
                selector, "Lista-sursă este ascunsă. Identifică piesa vizibilă.")
            self.clic(el, selector)
            el.select_option(valoare)
            self.evenimente.append([self.faza, eticheta, "selecție nativă"])
        expect(el).to_have_value(valoare)


def completeaza_factura(t, *, pret, bon=None):
    t.camp("#em-cui").fill("14399840")
    t.clic(t.camp("#em-verifica"), "Verifică CUI")
    linie = t.camp("#em-l0-descriere")
    t.clic(linie, "Linia facturii")
    with t.pg.expect_response(lambda r: "/produse/potriveste" in r.url):
        linie.fill("Servicii de consultanță contabilă")
    t.camp("#em-nume").fill("DANTE INTERNATIONAL SA")
    t.camp("#em-adresa").fill("Strada de probă 1")
    t.camp("#em-l0-cantitate").fill("1")
    t.camp("#em-l0-um").fill("buc")
    t.camp("#em-l0-pret_unitar").fill(pret)
    t.alegere("#em-l0-cota", "21")
    t.camp("#em-oras").fill("București")
    if not t.camp("#em-judet").input_value():
        t.alegere("#em-judet", "B")
    if bon is not None:
        nr, data = bon
        t.camp("#em-bon-nr").fill(nr)
        t.camp("#em-bon-data").fill(data)


def extras(t, note):
    w = t.w
    with t.pg.expect_file_chooser() as alege:
        t.clic(w.locator("#bk-alege"), "Importă extras")
    with t.pg.expect_response(lambda r: r.url.endswith("/banca/reconciliere/import")) as rezultat:
        alege.value.set_files({"name":"r1.csv","mimeType":"text/csv","buffer":
            b"Data;Descriere;Debit;Credit\n23.10.2026;Comision bancar proba R1;1,27;\n"})
    assert rezultat.value.ok, rezultat.value.status
    # Alegerea fișierului este o selecție nativă, distinctă de clicul pe buton.
    t.evenimente.append(["ecran", "Alege fișierul", "selecție nativă"])
    linie = w.locator("tr").filter(has_text="Comision bancar proba R1")
    t.clic(linie.locator("button[data-cont]"), "Contează", intentie=True)
    t.nota(note, 0)


def nir(t, note):
    w = t.w
    t.clic(w.locator("#sn-toggle"), "+ NIR nou")
    w.locator("#sn-numar").fill("R1-NAV")
    w.locator("#sn-cui").fill("14399840")
    t.clic(w.locator("#sn-verifica"), "Verifică CUI")
    w.locator("#sn-furn").fill("DANTE INTERNATIONAL SA")
    t.alegere("#sn-factura-sosita", "false")
    articol = w.locator("#nir-l0-articol")
    articol.wait_for(state="attached")
    opt = articol.locator("option").evaluate_all("aa => aa.map(x=>x.value).find(x=>/^\\d+$/.test(x))")
    assert opt, "F1 trebuie să aibă un articol în stoc"
    t.alegere("#nir-l0-articol", opt)
    w.locator("#nir-l0-cantitate").fill("1")
    w.locator("#nir-l0-pret_achizitie").fill("10")
    t.alegere("#nir-l0-cota_tva", "21")
    t.clic(w.locator("#sn-salveaza"), "Salvează NIR", intentie=True)
    t.nota(note, 1)


def pregateste_inchiderea(t):
    w = t.w
    # Octombrie este luna încheiată imediat anterioară ceasului fix din noiembrie.
    perioada = w.locator(".pf-intro:has(#il-prev)")
    if "10/2026" not in perioada.inner_text():
        t.clic(w.locator("#il-prev"), "Luna octombrie")
    expect(perioada).to_contain_text("10/2026")
    w.locator("#il-sem-blocaje").wait_for(state="attached")


def verifica_ac373(t):
    buton = t.w.locator("#il-fac-inchide")
    expect(buton).to_be_visible()
    expect(buton).to_be_enabled()
    motiv = t.w.locator(".fereastra-jos #fj-motiv-text")
    expect(motiv).to_be_visible()
    expect(motiv).to_contain_text("Rezolvă întâi ce oprește închiderea")
    geometrie = buton.evaluate("""async el => {
        const corp = el.closest(".fereastra-corp");
        corp.scrollTo({top: corp.scrollHeight, behavior: "instant"});
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        const rect = el.getBoundingClientRect();
        const x = rect.left + rect.width / 2, y = rect.top + rect.height / 2;
        const tinta = document.elementFromPoint(x, y);
        return {viewport: [innerWidth, innerHeight], centru: [x, y],
                scrollTop: corp.scrollTop, maxim: corp.scrollHeight - corp.clientHeight,
                tinta: tinta && (tinta.id || tinta.tagName), accesibil: el.contains(tinta)};
    }""")
    assert abs(geometrie["maxim"] - geometrie["scrollTop"]) <= 1, ("AC373: derulare incompletă", geometrie)
    assert geometrie["accesibil"], ("AC373: centrul butonului nu primește clicul", geometrie)
    t.clic(buton, "Închide evidența facturilor", intentie=True, punct=geometrie["centru"])
    print("AC373 " + json.dumps(geometrie, ensure_ascii=False), flush=True)


def inchidere(t):
    w = t.w
    pregateste_inchiderea(t)
    for selector, nume in [("#il-amort", "Amortizare"), ("#il-tva-regularizare", "Regularizare TVA"),
                           ("#il-reevaluare", "Reevaluare"), ("#il-lock", "Blocare")]:
        el = w.locator(selector)
        if el.is_visible() and el.is_enabled():
            t.clic(el, nume, intentie=True)
        else:
            t.evenimente.append(["stare", nume, "inaplicabil pe snapshot"])
    verifica_ac373(t)
    assert any(e[0] == "ecran" for e in t.evenimente), "Ecran fără operații de închidere"


def declaratie(t, tip, firma):
    w = t.w
    # Perioadă încheiată. Octombrie la F1 are blocajul real al rapoartelor Z.
    tipar = re.compile(r"\b" + tip.upper() + r"\s*·\s*09/2026\b", re.I)
    r = w.locator(".ds-lista-rand").filter(has_text=tipar)
    w.locator("#dec-tip").wait_for(state="attached")
    if not r.first.is_visible() and w.locator("#dec-alte").count() and w.locator("#dec-alte").get_attribute("aria-expanded") != "true":
        t.clic(w.locator("#dec-alte"), "Alte declarații")
    if r.first.is_visible():
        t.clic(r.first, tip + " 09/2026")
    else:
        disponibil = w.locator(".ds-lista-rand:visible:not(.ds-lista-inactiv)").filter(has_text=re.compile(r"^\s*" + tip + r"\b", re.I))
        t.clic(disponibil.first, tip + " din lista de declarații")
        t.alegere("#dec-luna", "9")
    t.clic(w.locator("#dec-continua"), "Continuă")
    trimite = w.locator("#dec-trimite")
    trimite.wait_for(state="visible", timeout=120000)
    if not trimite.is_enabled() and w.locator("#dec-gol-da").is_visible():
        trimite = w.locator("#dec-gol-da")
    with t.pg.expect_response(lambda r: urlsplit(r.url).path == "/coada" and r.request.method == "POST", timeout=120000) as raspuns:
        t.clic(trimite, "Pune în De depus")
    assert raspuns.value.ok, (tip, raspuns.value.status, raspuns.value.text()[:1000])
    corp = raspuns.value.json()
    cid = corp.get("coada_id") or corp.get("id")
    assert cid, (tip, sorted(corp))
    t.coada()
    act = w.locator(f'.val-card[data-coada-ids="{cid}"]')
    expect(act).to_contain_text(firma)
    t.clic(act.locator('[data-act="depune"]'), "Deschide depunerea")
    expect(w.page.locator("#dlg-input")).to_be_visible()


def pregateste_statul():
    from core import db, stat_plata_emis
    with db.get_conn("tenant_9053") as conn:
        with conn.cursor() as c:
            c.execute("SELECT current_database(), (SELECT count(*) FROM tenant_9053.salariati)")
            assert c.fetchone() == ("iconta_test", 2)
        stat_plata_emis.emite(conn, "tenant_9053", 2026, 9, de_cine="71507")
        assert len(stat_plata_emis.citeste(conn, "tenant_9053", 2026, 9)) == 2
        conn.commit()


def masoara(pg, note, baza):
    rezultate = {}
    pregateste_statul()
    for nume in ISTORIC:
        t = Traseu(pg)
        firma = F5 if nume == "d112" else F1
        t.intra(firma, baza)
        t.urmareste_filele()
        if nume == "factura":
            if baza:
                t.card("facturi")
                t.clic(t.w.locator("#fac-emite"), "Emite factură")
            else:
                t.clic(t.w.locator("#firma-emite-direct"), "Emite factură")
        elif nume in ("d300", "d394", "d112", "inchidere"):
            cheie = "inchidere" if nume == "inchidere" else "declaratii"
            if baza:
                t.card(cheie)
            else:
                t.clic(t.w.locator("#fa-" + cheie), cheie)   # [17.5-T] actualizat la comanda 17.5-A4 AC610 (static/js/ecrane/firme.js:689, 697): cardul canonic din «Zi de zi»
        else:
            t.card({"nir":"stocuri", "extras":"banca", "solicitare":"solicitari"}[nume])
        t.faza = "ecran"
        if nume == "factura":
            completeaza_factura(t, pret="10")
            t.clic(t.camp("#em-emite"), "Emite factură", intentie=True)
        elif nume == "extras":
            extras(t, note)
        elif nume == "nir":
            nir(t, note)
        elif nume == "inchidere":
            inchidere(t)
        elif nume == "solicitare":
            t.clic(t.w.locator('[data-selectie="sol"]'), "Scrie un mesaj")
            t.w.locator("#sol-input").fill("Răspuns de probă")
            t.clic(t.w.locator("#sol-trimite-btn"), "Trimite", intentie=True)
        else:
            declaratie(t, nume, firma)
        t.verifica_filele()
        rezultate[nume] = t.evenimente
    return {"schema": 1, "sarcini": rezultate,
            "total": sum(e[0] != "stare" for traseu in rezultate.values() for e in traseu)}


def test_masura_permanenta(pagina, pereche_note):
    # Calea plasei nu are opțiune de dezactivare a pragului.
    with verdict_real("b.8"):
        assert pagina.viewport_size == {"width": 603, "height": 590}
        rezultat = masoara(pagina, pereche_note, baza=False)
        print("CLICURI_S1 " + json.dumps(rezultat, ensure_ascii=False), flush=True)
        reper = json.loads((ROOT / CAP).read_text())
        assert reper["schema"] == 1 and reper["faza"] == "C"
        assert set(reper["sarcini"]) == set(ISTORIC)
        assert 0 < reper["total"] <= 63
        assert reper["total"] == sum(e[0] != "stare" for v in reper["sarcini"].values() for e in v)
        # AC380. Numărăm și verificăm separat cele două clicuri suplimentare.
        # Pentru restul fiecărui parcurs păstrăm reperul măsurat în S3.
        acces = [["navigare", "Firme", "clic"], ["navigare", "Firme existente", "clic"]]
        for cheie, traseu in rezultat["sarcini"].items():
            assert traseu[:2] == acces and traseu[2] == reper["sarcini"][cheie][0], (cheie, traseu)
        # DS §2. Editorul se deschide o dată, numai pe traseul de răspuns.
        assert sum(e[1] == "Scrie un mesaj" for e in rezultat["sarcini"]["solicitare"]) == 1
        supliment = len(ISTORIC) * len(acces) + 1
        assert rezultat["total"] == sum(e[0] != "stare" for v in rezultat["sarcini"].values() for e in v)
        assert rezultat["total"] - supliment <= reper["total"], (rezultat["total"], supliment, reper["total"])
        print("AC380 clicuri", rezultat["total"], "din care acces suplimentar", supliment, flush=True)
        for cheie in ISTORIC:
            inaplicabile = lambda d: [e for e in d["sarcini"][cheie] if e[0] == "stare"]
            assert inaplicabile(rezultat) == inaplicabile(reper), ("stare diferită", cheie)

        # AC373 la rezoluția mare este o probă separată de totalul celor opt sarcini.
        pagina.set_viewport_size({"width": 1366, "height": 768})
        t = Traseu(pagina)
        t.intra(F1, baza=False)
        t.clic(t.w.locator("#fa-inchidere"), "inchidere")   # [17.5-T] actualizat la comanda 17.5-A4 AC610 (static/js/ecrane/firme.js:697): cardul canonic din «Zi de zi»
        t.faza = "ecran"
        pregateste_inchiderea(t)
        verifica_ac373(t)


def test_rol_refuzat_si_izolare(pagina):
    with verdict_real("b.9"):
        with pagina.context.browser.new_context(service_workers="block") as c:
            c.add_init_script(sesiune(ASISTENT))
            pg = c.new_page()
            # Caz de prezentare cu dreptul de emitere retras.
            def retrage_emiterea(route):
                raspuns = route.fetch()
                date = raspuns.json()
                act = "POST /tenants/{tenant_id}/facturi/emite"
                date["interzise"] = list(set(date["interzise"]) | {act})
                route.fulfill(response=raspuns, json=date)
            pg.route("**/eu/drepturi", retrage_emiterea)
            home(pg)
            expect(pg.locator(".firmele-mele")).to_be_visible()
            rand(pg.locator(".firmele-mele"), F1).get_by_role("button", name="Deschide").click()
            expect(window(pg).locator("#fa-facturi")).to_be_visible()
            expect(window(pg).locator("#firma-emite-direct:visible")).to_have_count(0)
            assert pg.evaluate("JSON.parse(localStorage.getItem('iconta_firme_recente:71508'))") == [105779]
            assert pg.evaluate("localStorage.getItem('iconta_firme_recente:71507')") is None
            pg.evaluate("localStorage.setItem('iconta_firme_recente:71508', '[105784,105783]')")
            home(pg)
            zona = pg.locator(".firmele-mele")
            expect(zona.get_by_role("row").nth(1)).to_contain_text(F5)
            expect(zona.get_by_text("FISCALOS ICONTA S.R.L.")).to_have_count(0)


def test_recente_limita_si_stocare_indisponibila(pagina):
    with verdict_real("b.10"):
        home(pagina)
        pagina.evaluate("localStorage.setItem('iconta_firme_recente:71507','[4,3,2,1,5,6,6]')")
        deschide_lista(pagina, F1).click()
        expect(window(pagina).locator("#fa-facturi")).to_be_visible()
        assert pagina.evaluate("JSON.parse(localStorage.getItem('iconta_firme_recente:71507'))") == [105779,4,3,2,1]
        home(pagina)
        pagina.evaluate("""() => {
          localStorage.setItem('iconta_firme_recente:71507', '{');
          const set = Storage.prototype.setItem;
          Storage.prototype.setItem = function(k,v) {
            if (this === localStorage) throw new DOMException('Indisponibil','QuotaExceededError');
            return set.call(this,k,v);
          };
        }""")
        deschide_lista(pagina, F1).press("Enter")
        expect(window(pagina).locator("#fa-facturi")).to_be_visible()


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.11"),(1366,768,"b.12")])
def test_rezumat_trezorerie(pagina,lat,h,pas):
    from e2e_pilot_17_5_V import din_cautare, detaliu
    with verdict_real(pas):
        pagina.set_viewport_size({"width":lat,"height":h})
        din_cautare(pagina)
        detaliu(pagina,F5)
        text = window(pagina).locator(".ds-semnal-text").filter(has_text=re.compile("^Cont de trezorerie 5121"))
        expect(text).not_to_contain_text("5311")   # [17.5-T, AC989] 5311 e creditor numai din două ciorne: verificarea ia notele validate
        assert text.evaluate("e => e.getBoundingClientRect().height <= 2 * parseFloat(getComputedStyle(e).lineHeight) + .5")
        cutie = text.locator("xpath=ancestor::div[contains(@class,'ds-semnal-cutie')][1]")
        cutie.locator(".ds-semnal-plie").press("Enter")
        detalii = cutie.locator(".ds-semnal-detalii")
        expect(detalii).to_be_visible()
        expect(detalii).to_contain_text(text.get_attribute("title"))


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.13"),(1366,768,"b.14")])
def test_punctuatie_propunere(pagina,lat,h,pas):
    from e2e_pilot_17_5_F157 import firm
    with verdict_real(pas):
        pagina.set_viewport_size({"width":lat,"height":h})
        motive = ["Cu zahăr.", "De verificat!", "Cu zahăr?", "Fără punct"]
        def lista(route):
            r = route.fetch()
            date = r.json()
            date["produse"] = [dict(articol_id=8100+i,din_stoc=True,denumire=m,um="buc") for i,m in enumerate(motive)]
            route.fulfill(response=r,json=date)
        pagina.route("**/tenants/105779/produse",lista)
        pagina.route("**/produse/potriveste",lambda r: r.fulfill(json={
            "ok":True,"cota":21,"categorie_tva":"standard","justificare":r.request.post_data_json["denumire"]}))
        firm(pagina,F1,"produse")
        for i,motiv in enumerate(motive):
            zona = window(pagina).locator(f"#pr-propunere-s{8100+i}")
            buton = zona.get_by_role("button",name="Alege cota propusă")
            expect(buton).to_be_visible()
            assert zona.inner_text().split("Alege cota propusă")[0].rstrip().endswith(
                motiv if motiv[-1] in ".!?" else motiv + ".")
            assert not re.search(r"[.!?]\.",zona.inner_text())
            buton.press("Enter")
            assert window(pagina).locator(f"#pr-cota-s{8100+i}").input_value()


def test_iesire_din_bara_si_reintrare(pagina):
    with verdict_real("b.15"):
        home(pagina)
        digest = pagina.evaluate("""async () => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',
          new TextEncoder().encode(sessionStorage.getItem('iconta_token')))), n => n.toString(16).padStart(2,'0')).join('')""")
        coduri_iesire = []
        def retine_raspunsul(raspuns):
            if raspuns.url == BAZA.rstrip("/") + "/auth/iesire" and raspuns.request.method == "POST":
                coduri_iesire.append(raspuns.status)

        pagina.on("response", retine_raspunsul)
        try:
            pagina.locator("#nav-iesire").press("Enter")
            # În ambele versiuni, „Acces” devine vizibil la sfârșitul ieșirii din cabinet.
            expect(pagina.get_by_role("button", name="Acces", exact=True)).to_be_visible()
            assert coduri_iesire == [200], (
                "b.15: la revenirea pe pagina de acces, ieșirea cere exact un răspuns POST /auth/iesire cu HTTP 200",
                coduri_iesire,
            )
            assert sql("SELECT count(*) FROM public.sesiuni_revocate WHERE amprenta=%s AND expira_la>now()", (digest,)) == [(1,)]
            assert pagina.evaluate("sessionStorage.getItem('iconta_token')") is None
            with pagina.context.browser.new_context(service_workers="block") as c:
                c.add_init_script(sesiune(SEF))
                pg = c.new_page()
                home(pg)
                expect(pg.locator(CARD_FIRME)).to_be_visible()
                expect(pg.locator(".firmele-mele")).to_have_count(0)
        finally:
            pagina.remove_listener("response", retine_raspunsul)
            sql("DELETE FROM public.sesiuni_revocate WHERE amprenta=%s", (digest,))


@pytest.mark.parametrize("lat,h,pas", [(603,590,"b.16"),(1366,768,"b.17")])
def test_refuz_bon_din_emitere(pagina,lat,h,pas):
    with verdict_real(pas):
        pagina.set_viewport_size({"width":lat,"height":h})
        traseu = Traseu(pagina)
        traseu.intra(F1, baza=False)
        w = window(pagina)
        w.locator("#firma-emite-direct").press("Enter")
        # F254: 0002 are deja F1A13. Un alt bon al aceleiași zile izolează plafonul Z.
        completeaza_factura(traseu, pret="1000", bon=("0997", "2026-10-22"))
        with pagina.expect_response(lambda r:r.url.endswith("/facturi/emite") and r.request.method=="POST") as raspuns:
            traseu.camp("#em-emite").press("Enter")
        assert raspuns.value.status in (400,422)
        motiv = raspuns.value.json()["detail"]
        assert "Factura pe bon depășește încasarea Z" in motiv, motiv
        mesaj = w.get_by_role("listitem").filter(has_text=motiv)
        expect(mesaj).to_be_visible()
        for suma in ("352,00", "110,00", "1.210,00"):
            expect(mesaj).to_contain_text(suma)
