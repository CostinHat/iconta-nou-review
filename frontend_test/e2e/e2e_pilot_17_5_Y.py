"""17.5-Y. Probe locale, cu martorii F158 și cu datele scenelor delimitate pe rol."""
import re
from hashlib import sha256
from pathlib import Path
from e2e_pilot_17_5_V import verdict_real
from urllib.parse import urlsplit
from contextlib import nullcontext

import pytest
from playwright.sync_api import expect

from e2e_bloc_a import cont_asistent
from conftest import BAZA, sesiune, sql
import inspect
from e2e_pilot_17_5_F157 import F1, firm, home, window
from e2e_pozitii_validate import firma_proaspata

SEF = "dovada.71507@sesiuneab.test"
ANA = "dovada.71508@sesiuneab.test"
FISCALOS = "FISCALOS ICONTA S.R.L."


def verifica_id_fereastra(pg):
    fereastra = window(pg)
    ids = fereastra.locator("[id]").evaluate_all("(els) => els.map(el => el.id)")
    assert len(set(ids)) == len(ids), [i for i in ids if ids.count(i) > 1]


def sesiune_prima(email):
    # Proba de bază folosește semnătura V2, care păstrează implicit valoarea citită din DB.
    if "prima_intrare" in inspect.signature(sesiune).parameters:
        return sesiune(email, prima_intrare=True)
    return sesiune(email)


@pytest.fixture
def pagina(browser):
    with browser.new_context(viewport={"width":1366,"height":768}) as c:
        c.add_init_script(sesiune(SEF))
        pg=c.new_page()
        pg.set_default_timeout(12000)
        yield pg


def cauta(pg, titlu):
    pg.keyboard.press("Control+k")
    camp=window(pg).locator("#cautare-fereastra")
    camp.fill(titlu)
    opt=pg.get_by_role("option").filter(has=pg.get_by_text(titlu, exact=True))
    opt.first.click()


@pytest.mark.parametrize("titlu,ruta", [
    ("Facturi primite","facturi-primite"), ("Istoric facturi","facturi"), ("Facturi recurente","facturi-recurente"),
])
def test_ac358_firma_ceruta_in_antet(pagina,titlu,ruta):
    with verdict_real("b.%s" % (("facturi-primite","facturi","facturi-recurente").index(ruta)+1)):
        firm(pagina,F1)
        cauta(pagina,"Firme existente")
        window(pagina).locator("#firme-lista button").filter(has=pagina.get_by_text(FISCALOS,exact=True)).click()
        with pagina.expect_response(lambda r: re.fullmatch(r"/tenants/\d+/"+ruta,urlsplit(r.url).path) is not None) as rr:
            cauta(pagina,titlu)
        assert rr.value.ok and urlsplit(rr.value.url).path=="/tenants/105784/"+ruta
        expect(window(pagina).locator(".fir-firma").first).to_have_attribute("title",FISCALOS+" · CUI 55229657")
        verifica_id_fereastra(pagina)


@pytest.fixture
def factura_ubl_y():
    original = Path(__file__).resolve().parents[2] / "docs/dovezi/17_5_F154/F1_efactura_DANTE_DNT-RT-1020.xml"
    # Un comentariu XML delimitat la lot dă o identitate nouă aceleiași facturi F1.
    xml = original.read_bytes() + b"\n<!-- martor 17.5-Y -->"
    digest = sha256(xml).hexdigest()
    cheie = "manual-" + digest[:40]
    assert not sql("SELECT id FROM tenant_9049.efactura_primite WHERE id_mesaj_anaf=%s", (cheie,))
    try:
        yield xml, cheie
    finally:
        sql("DELETE FROM tenant_9049.efactura_primite WHERE id_mesaj_anaf=%s AND xml_sha256=%s AND status='ciorna'", (cheie,digest))


def test_ac362_ac369_redesenare_si_tastatura(pagina,factura_ubl_y):
    with verdict_real("b.4"):
        xml, cheie = factura_ubl_y
        pagina.route("**/spv/stare*",lambda r:r.fulfill(json={"conectat":False,"acoperire":"neconectat"}))
        firm(pagina,F1,"facturi")
        window(pagina).locator("#fac-primite").click()
        w=window(pagina)
        for i in range(3):
            expect(w.locator("#fp-verifica-motiv")).to_have_count(1)
            expect(w.locator("#fp-verifica-motiv")).to_be_visible()
            verifica_id_fereastra(pagina)
            if i<2:
                with pagina.expect_response(lambda r:r.url.endswith("/import-xml")) as rr:
                    w.locator("#fp-xml").set_input_files({"name":"document%d.xml"%i,"mimeType":"application/xml","buffer":xml})
                rez = rr.value.json()
                assert rr.value.ok and not rez["erori"] and (rez["importate"],rez["deja"]) == ((1,0) if i==0 else (0,1))
                expect(w.locator("#fp-mesaj")).to_contain_text("deja" if i else "factură importată")
        id_, = sql("SELECT id FROM tenant_9049.efactura_primite WHERE id_mesaj_anaf=%s", (cheie,))[0]
        w.locator('.fac-primita-btn[data-id="%d"]'%id_).click()
        buton=w.get_by_role("button",name="Vezi XML brut")
        expect(buton).to_be_visible()
        buton.focus()
        expect(buton).to_be_focused()
        buton.press("Enter")
        expect(w.locator("#pr-xml-zona pre")).to_contain_text("DNT-RT-1020")


@pytest.mark.parametrize("stari",[[],[False,False],[False,True]],ids=["gol","revocate","mixt"])
def test_ac366_numai_client_activ(pagina,stari):
    with verdict_real("b.%s" % (5 if not stari else 7 if any(stari) else 6)):
        clienti=[{"id":i+1,"email":"client%d@example.invalid"%i,"nume":"Client","activ":s} for i,s in enumerate(stari)]
        pagina.route("**/tenants/105779/client-acces",lambda r:r.fulfill(json={"clienti":clienti}))
        firm(pagina,F1,"acces")
        b=window(pagina).locator("#ac-btn-preview")
        if any(stari):
            expect(b).to_be_enabled()
        else:
            expect(b).to_be_disabled()
            expect(window(pagina).get_by_text(re.compile("Previzualizarea cere un cont de client activ"))).to_be_visible()


def test_ac365_import_mixt_si_reimport(patron,firma_proaspata):
    with verdict_real("b.8"):
        pg=patron.pg
        patron.firma(firma_proaspata["nume"])
        win=window(pg)
        win.locator("#fa-banca").click()
        date=b"Data;Detalii;Debit;Credit\n23.10.2026;Restituire comision bancar;;3,50\n23.10.2026;Comision bancar;2,25;\n"
        for pas in (1,2):
            with pg.expect_response(lambda r:urlsplit(r.url).path.endswith("/banca/reconciliere/import")) as resp:
                win.locator("#bk-fisier").set_input_files({"name":"extras-y-%s.csv"%pas,"mimeType":"text/csv","buffer":date})
            # pe bază importul răspunde 500 (defectul AC365): proba cade o singură dată, aici, nu și la garda 5xx din încheierea ecranului (ca e2e_lot13_infra.py:84)
            if not resp.value.ok: patron.cereri_rele.clear()
            assert resp.value.ok, resp.value.status
            z=resp.value.json()["rezumat"]
            assert (z["noi"],z["deja"])==((2,0) if pas==1 else (0,2))
        schema=firma_proaspata["schema"]
        rand=sql('SELECT status,nota_propusa FROM "%s".extras_linii WHERE descriere=%%s'%schema,("Restituire comision bancar",))
        assert len(rand)==1 and rand[0][0]=="nou"
        assert (rand[0][1]["debit"],rand[0][1]["credit"])==("5121","627")


def test_ac361_prima_intrare_si_revenirea(browser):
    with verdict_real("b.9"):
        initial=sql("SELECT bun_venit_vazut_la FROM public.users WHERE id=71508")
        assert len(initial)==1
        try:
            sql("UPDATE public.users SET bun_venit_vazut_la=NULL WHERE id=71508")
            for prima in (True,False):
                with browser.new_context() as c:
                    c.add_init_script(sesiune_prima(ANA))
                    pg=c.new_page()
                    if prima:
                        pg.goto(BAZA+"/")
                        expect(pg.locator(".fereastra .ans-continut")).to_be_visible()
                        pg.wait_for_function("() => JSON.parse(sessionStorage.getItem('iconta_user')).bun_venit_vazut === true")
                    else:
                        pg.goto(BAZA+"/")
                        expect(pg.locator(".cab-grila:not([hidden])").first).to_be_visible()
                        expect(pg.locator(".fereastra .ans-continut")).to_have_count(0)
            assert sql("SELECT bun_venit_vazut_la IS NOT NULL FROM public.users WHERE id=71508")==[(True,)]
        finally:
            sql("UPDATE public.users SET bun_venit_vazut_la=%s WHERE id=71508",(initial[0][0],))


@pytest.mark.parametrize("utilizator",[SEF,ANA],ids=["cabinet","asistent"])
def test_ac364_semnale_si_limita_sapte_zile(browser,utilizator):
    with verdict_real("b.10" if utilizator == SEF else "b.11"):
        identitate = nullcontext({"email": SEF}) if utilizator == SEF else cont_asistent(valida=True, firme=(105779,), cabinet=48765)
        with identitate as u, browser.new_context() as c:
            c.add_init_script(sesiune(u["email"]))
            pg=c.new_page()
            grupuri=[{"zile":z,"items":[{"nr_firme":n}]} for z,n in [(0,1),(7,2),(8,4)]]
            raspuns={"grupuri":grupuri,"restante":2,"neevaluate":[]}
            pg.route("**/termene",lambda r:r.fulfill(json=raspuns))
            coada = {"coada": []}
            pg.route("**/coada",lambda r:r.fulfill(json=coada))
            pg.route("**/eu/patru-ochi",lambda r:r.fulfill(json={"efectiv":True}))
            home(pg)
            term=pg.locator('[data-cheie="termene"]')
            expect(term).to_contain_text("2 restanțe")
            expect(term).to_contain_text("3 scadențe apropiate")
            assert term.locator(".pct-rosu").count()==term.locator(".pct-galben").count()==1
            val=pg.locator('[data-cheie="validat"]')
            expect(val).to_contain_text("Nimic de validat")
            assert val.locator(".pct-verde").count()==1 and not re.search(r"\b0\b",val.inner_text())
            coada["coada"] = ([{"fel":"nota","stare":"la_senior"} for _ in range(7)] +
                              [{"fel":"declaratie","stare":"aprobata","depasita":True} for _ in range(2)])
            raspuns.update(grupuri=[],restante=0)
            home(pg)
            expect(term).to_contain_text("Nicio scadență apropiată")
            assert term.locator(".pct-verde").count()==1 and not re.search(r"\b0\b",term.inner_text())

            expect(val).to_contain_text("7 note · 2 depășite")
            assert val.locator(".pct-rosu").count() == 1
            assert "ciornă" not in val.inner_text() and not re.search(r"\b0\b",val.inner_text())
            for card in pg.locator('.cab-card-sinteza:not([data-cheie="control"])').all():
                assert not re.search(r"(?<![\d.,:/])0\s+(?:de\s+)?[a-zăâîșț]",card.inner_text()), card.inner_text()


def test_ac367_reges_rezumat_si_detalii(pagina):
    with verdict_real("b.12"):
        from e2e_pilot_17_5_F157 import F5
        firm(pagina,F5,"salariati")
        w = window(pagina)
        b = w.locator('#sp-carduri [data-card="reges"]')
        expect(b).to_contain_text("Răspunsuri REGES indisponibile")
        b.click()
        expect(w.locator(".ci-mesaj")).to_contain_text("Serviciul „Răspunsuri REGES” e indisponibil")


def test_ac368_indrumarea_are_actiune_in_fereastra(pagina):
    with verdict_real("b.13"):
        home(pagina)
        pagina.locator("button.cab-card:has([data-cheie='validat'])").click()
        w = window(pagina)
        ciorne = w.locator("#val-ciorne")
        motiv = ciorne.locator(".tn-explicatie").filter(has_text="Completează felul")
        expect(motiv.first).to_be_attached()
        assert "Respinge" not in motiv.first.text_content()
        for nota in w.locator(".tn-explicatie").all():
            indrumare = nota.text_content()
            for verb in re.findall(r"\b(Respinge|Validează|Deschide)\b", indrumare):
                assert w.get_by_role("button", name=re.compile(re.escape(verb), re.I),include_hidden=True).count()>0, indrumare
        rand = ciorne.locator("tbody.tn-nota").filter(has_text="fără document").first
        rand.locator(".tn-deschide").click()
        expect(rand.get_by_role("button",name="Deschide nota în Registrul jurnal")).to_be_visible()


def test_ac363_rezumatul_concorda_cu_randurile(pagina):
    with verdict_real("b.14"):
        # Rezultatele contabile provin din snapshot. Construim doar răspunsul sumar cu o singură linie parțială.
        from e2e_pilot_17_5_V import F2
        pagina.route("**/banca/reconciliere/import", lambda r:r.fulfill(json={"ok":True,"linii":[],
            "rezumat":{"noi":1,"deja":0,"potrivite":1,"partiale":1,"fara_potrivire":0}}))
        firm(pagina,F2,"banca")
        w=window(pagina)
        w.locator("#bk-fisier").set_input_files({"name":"partial.csv","mimeType":"text/csv","buffer":b"Data;Detalii;Suma\n22.10.2026;Plata;-1,00\n"})
        expect(w.locator("#bk-mesaj")).to_contain_text("0 potriviri exacte, 1 potrivire parțială")
        assert "1 potrivită pe facturi" not in w.locator("#bk-mesaj").inner_text()
