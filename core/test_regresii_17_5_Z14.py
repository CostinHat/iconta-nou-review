"""Probe ale serviciilor de produs; matricea completă se execută pe firmele dosarelor."""
from decimal import Decimal
from xml.etree import ElementTree as ET

import pytest
from core import banca, d301, ong
from core.common import Perioada
from core.test_d301_rollup import PROF

@pytest.mark.parametrize("tip,datorat", [(5, 2100), (1, 2100)], ids=["serviciu_41", "bun_sectiunea_1"])
def test_AC849_datorat_in_rezumat(tip, datorat):
    op = dict(tip=tip, nr_doc="D3", data_doc="15.08.2026", val_valuta=2000,
              tip_valuta="EUR", curs=5, tva=2100)
    rez = d301.calcul_d301(PROF, Perioada(2026, luna=8), [op])
    rad = ET.fromstring(d301.build_xml(rez))
    assert int(rad.attrib["tva4" if tip == 5 else "tva1"]) == datorat
    text = " ".join(rez.sinteza).replace("\u00a0"," ")
    assert "2.100,00" in text and "4.200,00" not in text, text

@pytest.mark.parametrize("descr,sens,suma,cont", [
    ("Plata impozit salarii", "debit", 269, "444"),
    ("Plata salarii nete", "debit", 2981, "421"),
    ("Decontare POS raport Z 001", "credit", 3480, "5125"),
], ids=["AC852_impozit", "AC852_salariu_martor", "AC868_POS"])
def test_propunere_distinge_operatiile(descr,sens,suma,cont):
    raspuns = banca.regula_cont(dict(descriere=descr, sens=sens, suma=suma))
    nota = raspuns["nota"]
    assert nota and nota["debit" if sens == "debit" else "credit"] == cont, raspuns

def test_AC860_alte_venituri_din_plan():
    rezultat = ong.nota_venit(900, fel="alte", sursa="banca")
    assert rezultat["linii"] == [("5121", "7388", Decimal(900))]

def test_AC862_excedentul_nu_devine_impozit_pe_venit():
    rezultat = ong.scutire_economica(16000, 111000, 5)
    assert rezultat["scutit"] == 11100 and rezultat["impozabil"] == 4900
    # Fără cheltuielile aferente nu există estimare: niciun număr, nici 784, nici altul.
    assert rezultat.get("impozit_estimat") is None, rezultat
    # Cheltuielile declarate explicit, inclusiv zero, dau estimarea: 16% din profitul rămas.
    for cheltuieli, impozit in ((0, "784"), (2000, "464"), (4900, "0")):
        assert ong.scutire_economica(16000, 111000, 5, cheltuieli)["impozit_estimat"] == Decimal(impozit), cheltuieli

def test_AC862_ambele_plafoane():
    rezultat = ong.scutire_economica(80000, 900000, 5)
    assert rezultat["scutit"] == 75000 and rezultat["impozabil"] == 5000

@pytest.mark.parametrize("cont,cheltuiala", [("301","601"),("371","607")])
def test_AC864_contul_articolului_creat_din_factura(monkeypatch,cont,cheltuiala):
    from core import stocuri_cv_api
    from core.test_lot13_ops_schema import SCH, schema_ops
    from core.test_lot13_ops_productie import _firma
    from core.test_reconciliere_factura_stoc import _factura_marfa
    with schema_ops(monkeypatch) as (conn,cur,uc):
        _firma(cur)
        fid=_factura_marfa(conn)
        stocuri_cv_api.intrare_din_factura(conn,SCH,fid,cont,"2099-09-20")
        cur.execute("SELECT DISTINCT a.cont_stoc,a.cont_cheltuiala FROM articole a JOIN miscari_stoc m ON m.articol_id=a.id WHERE m.factura_id=%s",(fid,))
        assert cur.fetchall()==[(cont,cheltuiala)]


def valideaza_octetii_anaf(octeti, tip, destinatie):
    """Rulează DUKIntegrator în director gol pe XML-ul primit. Păstrează intrarea și ambele ieșiri."""
    import hashlib
    import json
    import os
    import subprocess
    from pathlib import Path
    from tempfile import mkdtemp
    from core import duk
    dist=Path(os.environ.get("DUK_DIST",duk.DIST)).resolve()
    jar=dist/"DUKIntegrator.jar"
    if not jar.is_file() or not (dist/"lib"/(tip+"Validator.jar")).is_file():
        raise RuntimeError(f"Lipsește DUKIntegrator sau validatorul {tip} în {dist}")
    destinatie.mkdir(parents=True,exist_ok=True)
    loc=Path(mkdtemp(prefix=tip+"-",dir=destinatie)).resolve()
    xml=loc/"d.xml";rez=loc/"r.txt";xml.write_bytes(octeti)
    sha=hashlib.sha256(octeti).hexdigest()
    p=subprocess.run(["java","-Djava.awt.headless=true","-jar",str(jar),"-v",tip,str(xml),str(rez)],cwd=loc,capture_output=True,text=True,timeout=120)
    nou=dist.parent/"decvalidation_nou"/"DecValidation.jar"
    if not nou.is_file():nou=Path(duk._DECVALIDATION_NOU)
    if duk._proces_esuat(p) and (not rez.exists() or not rez.read_bytes().strip()) and nou.is_file():
        (loc/"proces_initial.log").write_text(p.stdout+p.stderr)
        err=loc/"d.xml.log"
        if err.exists():err.rename(loc/"diagnostic_initial.log")
        for rest in (rez,loc/"d.xml.err.txt"):
            if rest.exists():rest.unlink()
        cp=os.pathsep.join(map(str,(nou,jar,dist/"lib"/"*")))
        p=subprocess.run(["java","-Djava.awt.headless=true","-cp",cp,"general.Main","-v",tip,str(xml),str(rez)],cwd=loc,capture_output=True,text=True,timeout=120)
    (loc/"proces.log").write_text(p.stdout+p.stderr)
    rapoarte={f.name:f.read_bytes().decode("utf-8","replace").strip() for f in (rez,loc/"d.xml.err.txt") if f.exists()}
    valid=p.returncode==0 and not duk._proces_esuat(p) and rez.exists() and all(t.lower() in ("","ok","ok.") for t in rapoarte.values())
    dovada=dict(tip=tip,sha256=sha,dupa=hashlib.sha256(xml.read_bytes()).hexdigest(),rc=p.returncode,validator=duk.versiune_validator(tip.lower(),str(dist)),valid=valid,rapoarte=rapoarte)
    (loc/"rezultat.json").write_text(json.dumps(dovada,ensure_ascii=False,indent=2))
    return dovada


def test_AC849_audit3_DUK_respinge_un_XML_strain(tmp_path):
    from pathlib import Path
    import os
    verdict=valideaza_octetii_anaf(b'<?xml version="1.0"?><document_altei_declaratii/>',"D301",Path(os.environ.get("PROBE",tmp_path))/"AC849"/"martor")
    assert verdict["valid"] is False and verdict["sha256"]==verdict["dupa"]
    assert any("ero" in text.lower() or "F:" in text or "E:" in text for text in verdict["rapoarte"].values()),verdict


@pytest.mark.parametrize("modul,noduri",[
    ("core/test_fara_functii_noi.py",["test_nicio_functie_noua_pana_la_pilot","test_garda_functiilor_noi_nu_e_vida"]),
],ids=["AC888"])
def test_garzi_native(modul,noduri,tmp_path):
    import subprocess
    import sys
    xml=tmp_path/"garda.xml"
    cerute=[modul+"::"+n for n in noduri] or [modul]
    rezultat=subprocess.run([sys.executable,"-m","pytest","-q",*cerute,"--junitxml="+str(xml)],capture_output=True,text=True)
    if rezultat.returncode not in (0,1) or not xml.exists():
        raise RuntimeError("Colectare sau mediu pentru "+modul+": "+rezultat.stdout[-1500:])
    cazuri=list(ET.parse(xml).iter("testcase"))
    if not cazuri or any(t.find("error") is not None or t.find("skipped") is not None for t in cazuri):
        raise RuntimeError("Garda nativă nu a executat fiecare nod: "+modul)
    gresite={t.attrib["name"]:t.find("failure").get("message","")[:250] for t in cazuri if t.find("failure") is not None}
    assert not gresite and rezultat.returncode==0,(modul,gresite)
