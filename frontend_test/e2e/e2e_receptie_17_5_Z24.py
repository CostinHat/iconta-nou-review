"""17.5-Z24: componentele reale în Chromium, cu răspunsuri HTTP sintetice (aceeași pagină ca la 17.5-Z5)."""
import pytest
from playwright.sync_api import expect

from frontend_test.e2e.e2e_receptie_17_5_Z5 import navigator_z5, pagina  # noqa: F401


def test_AC928_1_virgula_si_ajutor(pagina):  # noqa: F811
    pagina.route("**/consum-ai?**", lambda r: r.fulfill(json={"randuri": [{"nume": "F1", "apeluri": 13, "documente": 13, "usd": "0.068454"}]}))
    pagina.evaluate("async () => (await import('/static/js/ecrane/consum_ai.js')).ecranConsum(corp)")
    expect(pagina.locator("#ai-consum tbody tr")).to_contain_text("0,068454")
    expect(pagina.locator("#ai-ajutor")).to_be_hidden()
    pagina.locator("#ai-ajutor-btn").press("Enter")
    expect(pagina.locator("#ai-ajutor")).to_be_visible()


@pytest.mark.parametrize("gasit,ales", [(False, 0), (True, 1)])
def test_AC800_1_tva_nedecis_cere_alegerea(pagina, gasit, ales):  # noqa: F811
    pagina.route("**/migrare/valideaza", lambda r: r.fulfill(json={"rezultate": [{"cui": "403008000", "gasit": gasit, "platitor_tva": False}]}))
    pagina.route("**/tenants/1/vector", lambda r: r.fulfill(json={"cui": "403008000", "platitor_tva": None, "regim_fiscal": None, "operatiuni_ic": None}))
    pagina.evaluate("""async () => (await import('/static/js/ecrane/migrare.js')).formularVectorFirma(corp,{setInapoi(){}},
        {tenant_id:1,id:1,nume:'F',cui:'403008000',platitor_tva:null,regim_contabil:'dubla'})""")
    expect(pagina.locator("#vf-tva")).to_be_attached()
    expect(pagina.locator("#vf-tva .vf-on")).to_have_count(ales)


def test_AC800_1_reincearca_un_singur_cui(pagina):  # noqa: F811
    pagina.route("**/migrare/valideaza", lambda r: r.fulfill(json={"rezultate": [{"cui": "403008000", "gasit": True, "denumire": "Regăsită SRL", "platitor_tva": True}]}))
    pagina.evaluate("""async () => (await import('/static/js/ecrane/migrare.js')).pasRezultate(corp,{setInapoi(){}},
        [{cui:'14399840',gasit:true,denumire:'Prima SRL',platitor_tva:true},{cui:'403008000',gasit:false}],[])""")
    pagina.get_by_role("button", name="Reîncearcă").click()
    expect(pagina.locator(".mig-rand")).to_have_count(2)
    expect(pagina.locator(".mig-rand").last).to_contain_text("Regăsită SRL")
    expect(pagina.locator(".mig-rand").first).to_contain_text("Prima SRL")
    expect(pagina.locator(".mig-rand").last.locator("input")).to_be_enabled()


def test_AC911_1_netul_de_plata_cu_indemnizatia(pagina):  # noqa: F811
    d = {"brut": 5250, "net": 3071, "total_disponibil": 4271, "valoare_tichete": 0}
    pagina.route("**/stat-plata/emis**", lambda r: r.fulfill(json={"exemplare": [{"id": 1, "salariat_id": 2, "exemplar": 1, "date": d}], "contradictii": []}))
    pagina.evaluate("""async d => (await import('/static/js/ecrane/firme.js')).ecranStatEmis(corp,{deschide(){}},{id:1},2026,11,[{id:2,nume:'Cu CM',...d}])""", d)
    rand = pagina.locator("#se-tabel")
    expect(rand).to_contain_text("net de plată 4.271,00")
    expect(rand).not_to_contain_text("3.071,00")


def test_AC690_1_fara_cifre_repetate(pagina):  # noqa: F811
    p = {"nume": "F1", "cui": "401002001", "se_poate_sterge": False, "urme_de_pastrat": {}, "evidenta": {"motive": ["4 note contabile"]},
         "curatare": ["state de plată"], "verificari": [{"eticheta": "Artefacte păstrate", "numar": 1, "baza": True}, {"eticheta": "Note contabile", "numar": 4, "baza": False}],
         "ce_dispare": [], "clienti_de_dezactivat": [], "asistenti_de_dezactivat": []}
    pagina.route("**/scoatere*", lambda r: r.fulfill(json=p))
    pagina.evaluate("async () => (await import('/static/js/ecrane/firme.js')).ecranScoateFirma(corp,{}, {id:1})")
    expect(pagina.locator("#sf-verificari-rest")).to_contain_text("Note contabile: 4")
    expect(pagina.locator("#sf-curatare")).to_have_count(0)
    expect(pagina.locator("#corp")).not_to_contain_text("4 note contabile")


def test_AC426_1_confirmarea_etapei_are_etichete(pagina):  # noqa: F811
    pagina.route("**/nota-lichidare", lambda r: r.fulfill(json={"etapa": "bilant", "data": "2026-12-20", "document": "Bilanț 1", "inventar": "PV 2",
        "evaluare": "RE 2", "situatie": {"active": "12000", "datorii": "2000", "alte_pasive": "0", "activ_net": "10000"}}))
    pagina.evaluate("""async () => {
      const m=await import('/static/js/ecrane/operatiuni_ecran.js');
      await m.ecranOperatiuni(corp,{setInapoi(){},mergi:(titlu,fn)=>fn(corp),titluCurent:()=>''}, {id:1}, {op:'lichidare'});
    }""")
    pagina.locator("#op-operatie").select_option("bilant")
    for sel, v in {"#op-data": "2026-12-20", "#op-document": "Bilanț 1", "#op-inventar": "PV 2", "#op-evaluare": "RE 2"}.items():
        pagina.locator(sel).fill(v)
    pagina.locator("#op-trimite").click()
    for text in ("Data: 20.12.2026", "Document: Bilanț 1", "Inventariere: PV 2", "Evaluare: RE 2", "Activ net: 10.000,00 lei"):
        expect(pagina.locator("#corp")).to_contain_text(text)
    expect(pagina.locator("#corp")).not_to_contain_text("2026-12-20")


def test_AC1025_lista_deschisa_inaintea_rezumatelor(pagina):  # noqa: F811
    pagina.evaluate("""async () => {
      window.erori=[]; window.addEventListener('error',e=>erori.push(e.message)); window.addEventListener('unhandledrejection',e=>erori.push(String(e.reason)));
      window.fetch=(vechi=>(u,o)=>String(u).includes('/cabinet/consultanta')
        ? new Promise(r=>{window.raspunde=()=>r(new Response(JSON.stringify({firme_accesibile:2,firme:1,carduri:{
            hotarari_aga:{n:1,firme:[{tenant_id:1,nume:'F1',cui:'1',disponibil:'400.00'}],total_firme:2,excluse:[{tenant_id:8,nume:'F8',motiv:'Completează'}]},
            consultanta:{n:0,firme:[]}}}),{headers:{'Content-Type':'application/json'}}));}) : vechi(u,o))(window.fetch);
      const m=await import('/static/js/ecrane/cabinet.js');
      corp.innerHTML='<div id="grila"></div><div id="fereastra"></div>';
      m.sectiuneaConsultanta(document.querySelector('#grila'),{deschide:(t,fn)=>fn(document.querySelector('#fereastra'))});
      document.querySelector('.cab-consultanta .cab-card').click();
    }""")
    expect(pagina.locator("#fereastra")).to_contain_text("Se încarcă")
    pagina.wait_for_function("typeof window.raspunde === 'function'")
    pagina.evaluate("raspunde()")
    expect(pagina.locator("#fereastra")).to_contain_text("F1")
    assert pagina.evaluate("erori") == []


@pytest.mark.parametrize("rol", ["admin_firma", "client"])
def test_AC1002_1_AC1023_portalul_are_rutele_lui(pagina, rol):  # noqa: F811
    cereri = []
    pagina.on("request", lambda r: cereri.append(r.url))
    pagina.evaluate("""async rol => {
      sessionStorage.setItem('iconta_user',JSON.stringify({id:9,rol,nume:'Proba'}));
      await (await import('/static/js/ecrane/emitere_ecran.js')).incarcaCiorna(1);
    }""", rol)
    ciorne = [u for u in cereri if "ciorne-formular/factura" in u]
    assert ciorne and all(("/portal/1/" in u) == (rol == "client") for u in ciorne)


def test_AC1023_AC914_1_in_sursa():
    from pathlib import Path
    s = (Path(__file__).resolve().parents[2] / "static/js/ecrane/emitere_ecran.js").read_text()
    assert s.count("/spv/stare`") == 1 and 'rol !== "client") try { stSpv' in s
    assert '{ proforma: "proforma", aviz: "avizul" }' in s and "`Vezi ${felEm} " in s


@pytest.mark.parametrize("simpla", [True, False])
def test_AC1027_factura_de_mana_la_partida_simpla(pagina, simpla):  # noqa: F811
    erori = []
    pagina.on("pageerror", lambda e: erori.append(str(e)))
    pagina.evaluate("""async simpla => (await import('/static/js/ecrane/facturi_ecran.js')).primitaManuala(
          corp,{setInapoi(){}},1,{simpla,centre:[]})""", simpla)
    expect(pagina.locator("#pm-valideaza")).to_have_attribute("aria-disabled", "true")
    motiv = pagina.locator("#pm-valideaza").get_attribute("data-motiv-inactiv")
    assert ("natura cheltuielii" in motiv) == simpla
    expect(pagina.locator(".pr-cont-linie:visible")).to_have_count(0 if simpla else 1)
    assert ("nota pe contul ales" in pagina.locator("#corp").inner_text()) != simpla
    d = pagina.locator('.pm-camp[data-c="descriere"]').first
    d.fill("Motorina")
    d.dispatch_event("change")
    if simpla:
        pagina.wait_for_timeout(500)
        expect(pagina.locator(".pm-cont-motiv")).to_have_count(0)
        pagina.locator("#pm-natura").select_option("6022")
        expect(pagina.locator("#pr-cont")).to_have_value("6022")
    else:
        expect(pagina.locator(".pm-cont-motiv")).to_contain_text("combustibil")
    assert erori == []
