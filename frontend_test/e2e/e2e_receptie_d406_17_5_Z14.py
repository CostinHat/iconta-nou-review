"""Recepție D406: control al validatorului oficial și cerere unică de stocuri pe două perioade."""
import calendar
import hashlib
import io
import json
import os
import re
import subprocess
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from lxml import etree
from playwright.sync_api import expect

from core import d406_active, db, duk, vector_fiscal_api
from e2e_receptie_cabinet_17_5_Z14 import (pagina, interval_din_antet, verifica_antet_interval,
                                          controale_descarcare, apasa_genereaza, o_singura_descarcare)
from e2e_pilot_17_5_F157 import firm, window


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def director_dovezi(caz):
    root = Path(os.environ["DOVEZI_D406_Z3"])
    dest = root / caz
    dest.mkdir(parents=True, exist_ok=True)
    return dest


def valideaza(raw, dest, an, luna):
    """Judecă raportul real al JAR-ului cu an/lună; păstrează și mesajele procesului."""
    dist = Path(os.environ.get("D406_SAFT_DIST", duk.DIST_SAFT)).resolve()
    java = os.environ.get("D406_SAFT_JAVA", duk.JAVA_SAFT)
    jar = dist / "DUKIntegrator_AnLunaUI.jar"
    validator = dist / "lib/D406Validator.jar"
    dest.mkdir(parents=True, exist_ok=True)
    xml = (dest / "declaratie.xml").resolve()
    xml.write_bytes(raw)
    raport = xml.with_name("rezultat.txt")
    # O reluare nu trebuie să poată citi verdictul procesului anterior.
    iesiri = (raport, Path(str(xml) + ".err.txt"))
    for cale in iesiri:
        cale.unlink(missing_ok=True)
    cmd = [java, "-Djava.awt.headless=true", "-Xms250m", "-Xmx4g", "-jar", str(jar),
           "-v", "D406", str(xml), str(raport), "$", f"an={an}", f"luna={luna}"]
    proces = subprocess.run(cmd, cwd=dist, capture_output=True, timeout=180)
    (dest / "stdout.txt").write_bytes(proces.stdout)
    (dest / "stderr.txt").write_bytes(proces.stderr)
    mesaje = [f.read_text(encoding="utf-8-sig", errors="replace").strip() for f in iesiri if f.exists()]
    rezultat = "\n".join(dict.fromkeys(t for t in mesaje if t))
    date_proba = {"an": an, "luna": luna, "rc": proces.returncode, "sha256_xml": digest(raw),
                  "sha256_integrator": digest(jar.read_bytes()), "sha256_validator": digest(validator.read_bytes()),
                  "raport": rezultat}
    (dest / "validare.json").write_text(json.dumps(date_proba, ensure_ascii=False, indent=2))
    assert rezultat, f"Validatorul nu a produs un verdict în {dest}"
    return proces.returncode, rezultat


def xml_de_control(varianta):
    """Martori sintetici ai instrumentului. Fișierele produsului sunt descărcate separat în Chromium."""
    profil = dict(cui="14399840", nume="FIRMA TEST SRL", adresa="Str. Test 1", oras="Bucuresti",
                  cod_postal="010101", baza_contabila="A", platitor_tva=True, telefon="0212223344",
                  iban="RO59BTRLRONCRT0C69TEST01", declarant_nume="POPESCU", declarant_prenume="ION")
    activ = dict(cod="MF-001", denumire="Utilaj sintetic", valoare=100000, rezidual=0, dnf_luni=60,
                 data_pif=date(2025,12,20), cont_imobilizare="2131", cont_amortizare="2813",
                 metoda="liniara", activ=True)
    xml = d406_active.xml_d406_anual_active(profil, [activ], 2026, data_creata=date(2026,12,31))
    doc = etree.fromstring(xml.encode())
    if varianta == "Stocuri":
        ns = etree.QName(doc).namespace
        for nume, val in (("HeaderComment", "C"), ("PeriodStart", "10"), ("PeriodEnd", "10")):
            doc.find(".//{*}" + nume).text = val
        master = doc.find("{*}MasterFiles")
        master.find("{*}Assets").clear()
        tranzactii = doc.find(".//{*}AssetTransactions")
        tranzactii.getparent().remove(tranzactii)
        stoc = etree.Element(f"{{{ns}}}PhysicalStock")
        master.insert(master.index(master.find("{*}Owners")), stoc)
        entry = etree.SubElement(stoc, f"{{{ns}}}PhysicalStockEntry")
        valori = dict(WarehouseID="1", ProductCode="1", StockAccountNo="371", ProductType="MARFA",
                      StockAccountCommodityCode="371", OwnerID="0014399840", UOMPhysicalStock="buc",
                      UOMToUOMBaseConversionFactor="1", UnitPrice="100.00", OpeningStockQuantity="0",
                      OpeningStockValue="0", ClosingStockQuantity="2", ClosingStockValue="200.00")
        for cheie, valoare in valori.items():
            etree.SubElement(entry, f"{{{ns}}}{cheie}").text = valoare
        caracter = etree.SubElement(entry, f"{{{ns}}}StockCharacteristics")
        etree.SubElement(caracter, f"{{{ns}}}StockCharacteristic").text = "Marfa"
        etree.SubElement(caracter, f"{{{ns}}}StockCharacteristicValue").text = "buc"
    return etree.tostring(doc, encoding="UTF-8", xml_declaration=True)


@pytest.mark.parametrize("tip,luna", [pytest.param("Active",12,id="AC613_active"),
                                     pytest.param("Stocuri",10,id="AC614_stocuri")])
def test_validatorul_oficial_respinge_xml_invalid(tip, luna):
    dest = director_dovezi("C1_" + tip)
    bun = xml_de_control(tip)
    camp = b"<AuditFileCountry>RO</AuditFileCountry>"
    assert bun.count(camp) == 1
    rau = bun.replace(camp, b"<AuditFileCountry>XYZ</AuditFileCountry>")
    rc, ok = valideaza(bun, dest / "valid", 2026, luna)
    assert rc == 0 and ok.lower().rstrip(".") == "ok", ok
    _, erori = valideaza(rau, dest / "invalid", 2026, luna)
    assert re.search(r"(?m)^[EF]:", erori) and "AuditFileCountry" in erori and "XYZ" in erori, erori


# Regimul de TVA al firmei din probă: (înregistrată în scopuri de TVA, periodicitatea decontului).
REGIMURI = {"lunar": (True, "lunar"), "trimestrial": (True, "trimestrial"), "neplatitor": (False, None)}
z = lambda luna, zi: date(2026, luna, zi)
# O intrare de k bucăți la data de 10 a lunii k: martorul perioadelor întregi.
MISCARI_LUNARE = [(z(luna, 10), luna) for luna in range(1, 7)]
# Puteri ale lui 2 pe capetele cererii 05.04–15.05: orice zi inclusă ori exclusă greșit schimbă stocul.
MISCARI_TAIATE = [(z(3,10),1), (z(4,4),2), (z(4,5),4), (z(4,30),8), (z(5,1),16), (z(5,15),32), (z(5,16),64), (z(6,10),128)]
# Aceeași construcție pentru cererea 20–31.10, într-o singură lună.
MISCARI_OCTOMBRIE = [(z(9,30),1), (z(10,19),2), (z(10,20),4), (z(10,31),8), (z(11,1),16)]


def stoc_la(miscari, zi, inclusiv):
    """Stocul din mișcările probei înaintea zilei (`inclusiv=False`) ori la sfârșitul ei (`inclusiv=True`)."""
    return sum(q for data, q in miscari if (data <= zi if inclusiv else data < zi))


def plan_perioade(miscari, capete):
    """{(de_la, pana_la): (stoc la deschidere, stoc la închidere)} calculat din mișcări, nu scris de mână."""
    return {(a, b): (stoc_la(miscari, a, False), stoc_la(miscari, b, True)) for a, b in capete}


def pregateste_stoc(firma, regim, miscari):
    """`regim` din REGIMURI. «trimestrial» este o firmă înregistrată în scopuri de TVA cu decont trimestrial,
    «neplatitor» una fără decont. `miscari` = [(data, cantitate)], intrări la 10 lei bucata."""
    from e2e_bloc_d import _date_firma
    _date_firma(firma)
    platitor, decont = REGIMURI[regim]
    with db.get_conn(firma["schema"]) as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM public.users WHERE email=%s", ("patron@prisma-cont.test",))
        uid, = cur.fetchone()
        vector = vector_fiscal_api.salveaza(conn, "micro", platitor, decont, False,
                                   inreg_art317=False, tva_data_inceput="2026-01-01" if platitor else None,
                                   user_id=uid)
        assert vector.get("ok"), vector
        cur.execute("SELECT platitor_tva, tip_decont FROM firma_profil WHERE id=1")
        assert cur.fetchone() == (platitor, decont)
        cur.execute("INSERT INTO articole(denumire,um) VALUES ('Marfă pentru cererea SAF-T','buc') RETURNING id")
        articol, = cur.fetchone()
        for data, cantitate in miscari:
            cur.execute("INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document) "
                        "VALUES (%s,%s,'intrare',%s,10,%s,'NIR sintetic')",
                        (articol,data,cantitate,10*cantitate))
        cur.execute("SELECT cui FROM public.tenants WHERE id=%s", (firma["tenant_id"],))
        return str(articol), str(cur.fetchone()[0]).removeprefix("RO")


@pytest.fixture
def firma_cerere():
    from conftest import firma_noua
    yield from firma_noua()


def fisiere_xml(descarcari):
    """Un ZIP sau descărcări XML individuale. Fiecare octet vine din fișierul oferit de ecran."""
    rezultat = []
    for nume, raw in descarcari:
        if zipfile.is_zipfile(io.BytesIO(raw)):
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                rezultat.extend((f.filename, z.read(f)) for f in z.infolist()
                                if not f.is_dir() and f.filename.lower().endswith(".xml"))
        else:
            assert nume.lower().endswith(".xml"), nume
            rezultat.append((nume, raw))
    return rezultat


def nume_dosar(de_la, pana_la):
    """Perioadele întregi păstrează numele an-lună al dovezilor r26; un interval parțial poartă capetele exacte."""
    intreg = de_la.day == 1 and pana_la.day == calendar.monthrange(pana_la.year, pana_la.month)[1]
    return (f"{de_la:%Y-%m}_{pana_la:%Y-%m}" if intreg else f"{de_la.isoformat()}_{pana_la.isoformat()}")


def verifica_fisiere(fisiere, perioade, articol, cui, dest, lunar):
    """`perioade` = {(de_la, pana_la): (stoc la deschidere, stoc la închidere)}, cu capetele exacte ale fiecărui fișier.
    `lunar`: calendarul firmei este lunar (TVA lunar); altfel trimestrial (TVA trimestrial ori firmă fără decont)."""
    assert len(fisiere) == len(perioade), [n for n,_ in fisiere]
    assert len({nume for nume, _ in fisiere}) == len(perioade), "Două fișiere au același nume în livrare"
    assert len({digest(raw) for _,raw in fisiere}) == len(perioade), "Aceiași octeți oferiți pentru două perioade"
    vazute = set()
    for nume, raw in fisiere:
        doc = etree.fromstring(raw)
        header = doc.find("{*}Header")
        assert etree.QName(doc).localname == "AuditFile" and header is not None
        assert header.findtext("{*}HeaderComment") == "C"
        assert cui in {v.text.removeprefix("RO") for v in header.findall(".//{*}RegistrationNumber") if v.text}
        de_la, pana_la, _ = interval_din_antet(doc)
        interval = (de_la, pana_la)
        assert interval in perioade and interval not in vazute, (nume, interval, sorted(perioade))
        verifica_antet_interval(doc, de_la, pana_la)
        vazute.add(interval)
        randuri = [el for el in doc.findall(".//{*}PhysicalStockEntry") if el.findtext("{*}ProductCode") == articol]
        assert len(randuri) == 1
        q0, q1 = perioade[interval]
        cifre = tuple(Decimal(randuri[0].findtext("{*}" + tag)) for tag in
                      ("OpeningStockQuantity","OpeningStockValue","ClosingStockQuantity","ClosingStockValue"))
        assert cifre == (q0, 10*q0, q1, 10*q1), (nume, interval, cifre)
        # Validatorul primește luna perioadei de raportare: luna fișierului la TVA lunar, ultima lună a trimestrului altfel.
        luna = pana_la.month if lunar else ((pana_la.month - 1)//3 + 1)*3
        rc, verdict = valideaza(raw, dest / nume_dosar(de_la, pana_la), pana_la.year, luna)
        assert rc == 0 and verdict.lower().rstrip(".") == "ok", (nume, verdict)
    assert vazute == set(perioade)


def genereaza_si_descarca_xml(pagina, w, observator):
    """O singură perioadă: generarea pregătește rezultatul, iar singurul control de descărcare afișat este «Descarcă XML».
    `observator` = o_singura_descarcare deschis de apelant: el urmărește descărcările până la sfârșitul scenariului."""
    apasa_genereaza(w)
    control = w.get_by_role("link", name="Descarcă XML", exact=True).or_(w.get_by_role("button", name="Descarcă XML", exact=True))
    expect(control).to_have_count(1)
    expect(control).to_be_visible()
    assert len(controale_descarcare(w, "XML")) == 1, "Pentru o singură perioadă se afișează un singur control XML"
    assert not controale_descarcare(w, "ZIP"), "Pentru o singură perioadă nu se afișează niciun control ZIP"
    # Fără clic nu pornește nimic; apoi descărcarea este a controlului apăsat (a destinației lui, dacă este link).
    fisier = observator.apasa(control)
    assert fisier.suggested_filename.lower().endswith(".xml"), fisier.suggested_filename
    return [(fisier.suggested_filename, Path(fisier.path()).read_bytes())]


def genereaza_si_descarca_arhiva(pagina, w, observator):
    """Generarea pregătește rezultatul. Numai clicul pe linkul ZIP descarcă fișierul, iar descărcarea este a acelui link."""
    apasa_genereaza(w)
    link = w.get_by_role("link", name="Descarcă arhiva ZIP", exact=True)
    expect(link).to_have_count(1)
    expect(link).to_be_visible()
    assert len(controale_descarcare(w, "ZIP")) == 1, "Pentru mai multe perioade se afișează un singur control ZIP"
    assert not controale_descarcare(w, "XML"), "Pentru mai multe perioade nu se afișează niciun control XML"
    url_zip = link.evaluate("a => a.href")
    assert url_zip, "Linkul ZIP trebuie să indice arhiva generată"
    arhiva = observator.apasa(link)
    assert arhiva.url == url_zip, ("Descărcarea nu este a linkului apăsat", arhiva.url, url_zip)
    assert arhiva.suggested_filename.lower().endswith(".zip"), arhiva.suggested_filename
    raw = Path(arhiva.path()).read_bytes()
    assert zipfile.is_zipfile(io.BytesIO(raw)), "Linkul pentru mai multe perioade nu a livrat ZIP"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return [(entry.filename, z.read(entry)) for entry in z.infolist()
                if not entry.is_dir() and entry.filename.lower().endswith(".xml")]


# Fiecare scenariu: regimul de TVA al firmei, cererea ANAF (data și zilele până la termen), intervalul cerut,
# mișcările de stoc și capetele fișierelor așteptate. `dosar` este directorul dovezilor, citit și de sigiliu.
SCENARII = {
    "doua_luni_30_zile": dict(regim="lunar", zile=30, cerere=z(7,1), interval=(z(4,1),z(5,31)), miscari=MISCARI_LUNARE,
                              capete=[(z(4,1),z(4,30)),(z(5,1),z(5,31))], dosar="C2_lunar_30"),
    "doua_trimestre_37_zile": dict(regim="neplatitor", zile=37, cerere=z(7,1), interval=(z(1,1),z(6,30)), miscari=MISCARI_LUNARE,
                                   capete=[(z(1,1),z(3,31)),(z(4,1),z(6,30))], dosar="C2_trimestrial_37"),
    "termen_sub_minim": dict(regim="lunar", zile=29, cerere=z(7,1), interval=(z(4,1),z(5,31)), miscari=MISCARI_LUNARE,
                             capete=[(z(4,1),z(4,30)),(z(5,1),z(5,31))], dosar="C2_lunar_29"),
    # Cererea 05.04–15.05 taie două luni. Capetele fiecărui fișier sunt intersecția perioadei cu cererea.
    "lunar_interval_taiat_doua_fisiere": dict(regim="lunar", zile=30, cerere=z(7,1), interval=(z(4,5),z(5,15)), miscari=MISCARI_TAIATE,
                                              capete=[(z(4,5),z(4,30)),(z(5,1),z(5,15))], dosar="C2_lunar_taiat"),
    "tva_trimestrial_interval_taiat_un_fisier": dict(regim="trimestrial", zile=37, cerere=z(7,1), interval=(z(4,5),z(5,15)),
                                                     miscari=MISCARI_TAIATE, capete=[(z(4,5),z(5,15))], dosar="C2_tva_trimestrial_taiat"),
    "neplatitor_interval_taiat_un_fisier": dict(regim="neplatitor", zile=37, cerere=z(7,1), interval=(z(4,5),z(5,15)),
                                                miscari=MISCARI_TAIATE, capete=[(z(4,5),z(5,15))], dosar="C2_neplatitor_taiat"),
    # Contractul: pentru 20–31.10 fișierul include numai acele zile.
    "lunar_20_31_10_un_fisier": dict(regim="lunar", zile=30, cerere=z(12,1), interval=(z(10,20),z(10,31)), miscari=MISCARI_OCTOMBRIE,
                                     capete=[(z(10,20),z(10,31))], dosar="C2_lunar_20_31_10"),
}


@pytest.mark.parametrize("scenariu", list(SCENARII))
def test_AC614_o_solicitare_fisiere_distincte_si_termen(pagina, firma_cerere, scenariu):
    from datetime import timedelta
    sc = SCENARII[scenariu]
    regim, zile = sc["regim"], sc["zile"]
    lunar = regim == "lunar"
    articol, cui = pregateste_stoc(firma_cerere, regim, sc["miscari"])
    de_la, pana_la = sc["interval"]
    perioade = plan_perioade(sc["miscari"], sc["capete"])
    cerere = sc["cerere"]
    termen = cerere + timedelta(days=zile)
    dest = director_dovezi(sc["dosar"])
    firm(pagina, firma_cerere["nume"], "declaratii")
    w = window(pagina)
    sel = w.locator("#dec-tip")
    expect(sel).to_be_attached()
    altele = w.locator("#dec-alte")
    if altele.count() and altele.get_attribute("aria-expanded") != "true":
        altele.click()
    opt = sel.locator("option").filter(has_text=re.compile(r"406.*stocuri", re.I))
    if opt.count() != 1:
        pagina.screenshot(path=str(dest / "selector.png"))
    assert opt.count() == 1, "D406 Stocuri lipsește din selectorul de declarații al firmei"
    sel.select_option(opt.get_attribute("value"), force=True)
    w.get_by_label(re.compile("de la|data de început|încep", re.I)).and_(w.locator("input[type=date]:visible")).fill(de_la.isoformat())
    w.get_by_label(re.compile("până|sfârșit", re.I)).and_(w.locator("input[type=date]:visible")).fill(pana_la.isoformat())
    data_cerere = w.get_by_label(re.compile(r"data (?:cererii|solicitării|solicitării ANAF)|data primirii", re.I)).and_(w.locator("input[type=date]:visible"))
    scadenta = w.get_by_label(re.compile(r"termen|data.limită|scaden", re.I)).and_(w.locator("input[type=date]:visible"))
    for camp in (data_cerere, scadenta):
        expect(camp).to_have_count(1)
    minim = cerere + timedelta(days=30)
    avertizare = w.get_by_role("alert").filter(has_text=re.compile(r"30|" + re.escape(minim.strftime("%d.%m.%Y"))))
    expect(data_cerere).to_have_value("")
    expect(scadenta).to_have_value("")
    expect(avertizare).not_to_be_visible()
    # Fiecare dată poate fi completată independent. Avertizarea privește perechea.
    scadenta.fill(termen.isoformat())
    scadenta.blur()
    expect(avertizare).not_to_be_visible()
    data_cerere.fill(cerere.isoformat())
    data_cerere.blur()
    if zile < 30:
        expect(avertizare).to_be_visible()
        assert scadenta.input_value() == termen.isoformat()
        # Distingem explicația erorii de un ajutor static, prezent la orice dată.
        scadenta.fill(minim.isoformat())
        scadenta.blur()
        expect(avertizare.first).not_to_be_visible()
        assert scadenta.input_value() == minim.isoformat() == "2026-07-31"
        (dest / "termen.json").write_text(json.dumps({"solicitare":cerere.isoformat(),
            "termen_semnalat":termen.isoformat(), "dupa_corectare":scadenta.input_value()}))
        return
    expect(avertizare).not_to_be_visible()
    # Descărcările se observă de la generare până după citirea și validarea fișierelor: una singură, cea a controlului apăsat.
    with o_singura_descarcare(pagina) as observator:
        documente = (genereaza_si_descarca_arhiva if len(perioade) > 1 else genereaza_si_descarca_xml)(pagina, w, observator)
        dupa_descarcare(w, scadenta, termen, documente, perioade, articol, cui, dest, lunar)
    (dest / "cerere.json").write_text(json.dumps({"solicitare":cerere.isoformat(),
        "termen_verificat":termen.isoformat(), "regim_tva":regim, "ritm":"lunar" if lunar else "trimestrial",
        "interval":[de_la.isoformat(), pana_la.isoformat()],
        "fisiere":sorted(nume_dosar(a, b) for a, b in perioade),
        "documente":[{"nume":n,"sha256":digest(raw)} for n,raw in documente]}, ensure_ascii=False))


def dupa_descarcare(w, scadenta, termen, documente, perioade, articol, cui, dest, lunar):
    """Termenul păstrat după generare și fișierele livrate, citite și validate cât observatorul descărcărilor este încă deschis."""
    # Termenul din cerere supraviețuiește generării, inclusiv când este mai lung de 30 zile.
    if scadenta.is_visible():
        expect(scadenta).to_have_value(termen.isoformat())
    else:
        expect(w).to_contain_text(re.compile(r"(?:termen|scaden)[^\n]{0,80}(?:" + re.escape(termen.isoformat()) +
                                             "|" + re.escape(termen.strftime("%d.%m.%Y")) + ")",re.I))
    assert len(documente) == len(perioade), [n for n, _ in documente]
    verifica_fisiere(documente, perioade, articol, cui, dest, lunar)
