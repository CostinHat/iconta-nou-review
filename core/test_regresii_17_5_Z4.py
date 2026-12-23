"""Exercițiul 2025 în schemă efemeră. Recepția integrală din ecran se execută suplimentar."""
from datetime import date
from decimal import Decimal
import re
from pathlib import Path
from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest
from core import d212, db, rip_api, tenant_provisioning
from core.common import Perioada

RANDURI = [
    ("01-03",5000,"aport"),("03-20",18000,"activitate"),("03-28",-4000,"cheltuiala_deductibila"),
    ("06-20",18000,"activitate"),("06-27",-4000,"cheltuiala_deductibila"),
    ("09-19",18000,"activitate"),("09-26",-4000,"cheltuiala_deductibila"),
    ("10-02",3000,"aport"),("10-08",6000,"activitate"),("10-15",-4800,"cheltuiala_nedeductibila"),
    ("10-20",-2000,"cheltuiala_deductibila"),("11-18",12000,"activitate"),("11-24",-2000,"cheltuiala_deductibila"),
    ("12-10",-2000,"cheltuiala_deductibila"),("12-12",-500,"cheltuiala_nedeductibila"),
    ("12-16",6000,"activitate"),("12-18",-1500,"aport_retragere"),
]

def inscrie(conn, schema, data, suma, categorie, doc):
    op = dict(data_operatiune=data, tip="plata" if suma < 0 else "incasare", suma=abs(suma),
              categorie=categorie, metoda="banca", explicatie=doc, document_numar=doc, document_tip="extras")
    if categorie.startswith("cheltuiala"):
        op["deductibilitate"] = "integral" if categorie == "cheltuiala_deductibila" else "nedeductibil"
    rezultat = rip_api.adauga(conn, schema, op)
    assert "id" in rezultat, rezultat
    assert rip_api.valideaza(conn,schema,rezultat["id"])["status"] == "validata"

@pytest.fixture
def pfa():
    schema = "test_z4_" + uuid4().hex[:16]
    template = (Path(__file__).resolve().parents[1]/"tenant_template.sql").read_text()
    db.init_pool()
    with db.get_conn() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(tenant_provisioning.parametrizeaza_template(template,schema))
                cur.execute(f"SET LOCAL search_path TO {schema}, public")
                cur.execute("INSERT INTO firma_profil(id,nume,cui,tip_firma,regim_fiscal,platitor_tva) "
                            "VALUES (1,'PFA Proba Z4','403005055','pfa','real',false)")
            for nr,(data,suma,categorie) in enumerate(RANDURI, 1):
                inscrie(conn,schema,"2025-"+data,suma,categorie,f"EX-{nr:03}")
            yield conn,schema
        finally:
            conn.rollback()

def calculator(conn,schema):
    with conn.cursor() as cur:
        cur.execute(f"INSERT INTO {schema}.mijloace_fixe(cod,denumire,cont_imobilizare,cont_amortizare,valoare,dnf_luni,data_pif) "
                    "VALUES ('MF-P5','Calculator','214','2814',4800,48,'2025-10-15')")

def genereaza(conn,schema):
    xml,_ = d212.genereaza(conn,schema,Perioada(2025),dict(cif="1800101221144",nume_c="PROBA TITULAR",
                         adresa_c="Strada Probe",din_rip=True,caen="6201"))
    return xml

@pytest.mark.parametrize("activ,asteptat", [
    (True,(18200,59800,12150,5980,4167,22297)),
    (False,(18000,60000,12150,6000,4185,22335))],ids=["cu_amortizare","martor_fara_activ"])
def test_AC870_XML_din_registru(pfa,activ,asteptat):
    conn,schema = pfa
    if activ:
        calculator(conn,schema)
    rad=ET.fromstring(genereaza(conn,schema))
    cap=rad.find("{*}cap11").attrib
    oblig=rad.find("{*}oblig_realizat").attrib
    assert int(cap["venit_brut"])==78000
    valori=[cap["chelt_deduc"],cap["venit_net_anual"],oblig["cas_datorat"],
            oblig["cass_datorat_ai"],oblig["real_impozit_datorat_ai"],oblig["dif_de_plata"]]
    assert tuple(map(Decimal,valori))==asteptat, valori

def test_D12_delimitarea_anilor(pfa):
    conn,schema=pfa
    calculator(conn,schema)
    xml=genereaza(conn,schema)
    inscrie(conn,schema,"2026-01-08",9000,"activitate","P5-07")
    inscrie(conn,schema,"2026-01-09",-1800,"cheltuiala_deductibila","F-13")
    assert genereaza(conn,schema)==xml
    registru=rip_api.lista(conn,schema,2026,1)
    assert tuple(Decimal(registru[c]) for c in ("total_incasari","total_plati"))==(9000,1800)

def test_AC874_soldul_la_final_de_luna(pfa):
    conn,schema=pfa
    solduri=[Decimal(rip_api.lista(conn,schema,2025,m)["sold"]) for m in (10,11,12)]
    assert solduri==[49200,59200,61200], solduri


@pytest.mark.parametrize("cod", ["02", "03", "04"])
def test_AC891_datele_insuficiente_nu_imputa_automat_urgenta(cod):
    """Cu numai codul și durata nu este dovedită o urgență medico-chirurgicală."""
    from core import salarizare
    try:
        procent = salarizare.procent_cm(cod, 10)
    except ValueError as eroare:
        assert str(eroare).strip(), "Explică ce document, aviz sau încadrare lipsește."
    else:
        assert procent not in (Decimal("0.80"), Decimal("1.00")), "Lipsește încadrarea documentată pentru cota de accident."


@pytest.mark.parametrize("cale", ["static/sw.js", "static/offline.html"])
def test_AC893_selectorul_portii_acopera_resursele_offline(cale):
    from pathlib import Path
    import subprocess
    import sys
    radacina = Path(__file__).resolve().parents[1]
    proba = subprocess.run([sys.executable, "scripts/poarta_selectie.py", "--lista", cale],
                           cwd=radacina, capture_output=True, text=True)
    assert proba.returncode == 0, proba.stdout + proba.stderr
    import json
    rezultat = json.loads(proba.stdout)
    assert cale in rezultat["fisiere"] and not rezultat["neacoperite"] and rezultat["lista"], rezultat


@pytest.mark.parametrize("tip", ["d300", "d394"])
@pytest.mark.parametrize("sursa", ["vector", "profil", "fara_data"])
def test_ac897_coada_respecta_inregistrarea_tva(tip, sursa):
    from core import coada_api
    from core.test_ciorne_decont_17_5_W import _firma, _SCHEMA, _z

    with _firma("T") as conn, conn.cursor() as cur:
        if sursa == "vector":
            cur.execute("INSERT INTO vector_fiscal_perioade(obligatie, periodicitate, de_la, pana_la) "
                        "VALUES ('tva','trimestrial','2026-11-12','2026-11-30')")
        elif sursa == "profil":
            cur.execute("UPDATE firma_profil SET platitor_tva_anaf_inceput='2026-11-12' WHERE id=1")

        anterior = _z(cur, "2026-11-11", "Z-001", [(21, 100, 21)])

        def blocate():
            refuz = coada_api.blocaj_rapoarte_z(cur, _SCHEMA, tip, 2026, None, 4)
            if refuz is None:
                return []
            assert refuz["cod"] == "RAPOARTE_Z_NEVALIDATE"
            return [n["nota_id"] for n in refuz["note"]]

        asteptate = [anterior] if sursa == "fara_data" else []
        assert blocate() == asteptate
        prima_zi = _z(cur, "2026-11-12", "Z-002", [(21, 100, 21)])
        ultima_zi = _z(cur, "2026-11-30", "Z-003", [(21, 100, 21)])
        dupa = _z(cur, "2026-12-01", "Z-004", [(21, 100, 21)])
        _z(cur, "2026-11-20", "Z-005", [(21, 100, 21)], status="validata")
        asteptate.extend([prima_zi, ultima_zi])
        if sursa != "vector":
            asteptate.append(dupa)
        assert blocate() == asteptate
        assert coada_api.blocaj_rapoarte_z(cur, _SCHEMA, "d390", 2026, None, 4) is None




def test_AC901_portofoliu_PFA_cu_miscari_in_perioada(pfa, monkeypatch):
    from contextlib import nullcontext
    from core import uc_cabinet
    conn, schema = pfa
    inscrie(conn, schema, "2026-01-08", 9000, "activitate", "Z4-JAN-IN")
    inscrie(conn, schema, "2026-01-09", -1800, "cheltuiala_deductibila", "Z4-JAN-OUT")
    inscrie(conn, schema, "2026-02-01", 100, "activitate", "Z4-FEB")
    # Aceeași tranzacție ca RJIP. Numai lista de acces și împrumutul conexiunii sunt injectate.
    monkeypatch.setattr(uc_cabinet.db, "get_conn", lambda *a, **k: nullcontext(conn))
    monkeypatch.setattr(uc_cabinet.repo_tenants, "firme_cu_schema", lambda *a: [(5,"PFA Proba Z4",schema),(6,"Ascunsă",schema)])
    monkeypatch.setattr(uc_cabinet._uc_comun, "_firme_vizibile", lambda *a: {5})
    portofoliu = uc_cabinet.cabinet_consolidare(2026, 1, {"firm": 1})
    firma, = portofoliu["firme"]
    assert firma["tenant_id"] == 5
    kpi = firma.get("kpi") or {}
    if kpi.get("venituri") is None:
        assert portofoliu["total_partial"], portofoliu
        assert firma["nume"] in portofoliu["firme_indisponibile"], portofoliu
        # Recepția Chromium verifică eticheta vizibilă care distinge partida simplă de o eroare.
    else:
        rezultat = kpi["venit_net"] if "venit_net" in kpi else kpi["profit"]
        assert (kpi["venituri"], kpi["cheltuieli"], rezultat) == (9000, 1800, 7200), kpi

@pytest.mark.parametrize("modul,noduri",[
    ("core/test_rute_autentificate.py",["test_orice_ruta_are_autentificare_sau_e_declarata_publica","test_garda_prinde_o_ruta_noua_nepazita"]),

    ("core/test_c7_periodicitate_trimestriala.py",[]),
    ("core/test_mesaje_generare_fara_camp_intern.py",[]),
    ("core/test_p7_uc.py",['test_ADAUGARILE_declarate_chiar_exista', 'test_INLOCUIRILE_declarate_chiar_exista', 'test_NICIUN_APEL_nu_s_a_pierdut_pe_drum', 'test_perechile_cod_mesaj_sunt_NESCHIMBATE']),
    ("core/test_control_incrucisat.py",["test_tva_perioada_neconfirmata_da_cauza_precisa","test_tva_exceptie_necunoscuta_pastreaza_remediu_generic"]),
    ("core/test_versionare_assets.py",["test_fiecare_referinta_are_tokenul_hashului_curent","test_acelasi_asset_are_acelasi_token"]),
],ids=["AC879","AC881","AC895_mesaje","AC895_P7","AC896","AC898"])
def test_garzi_native(modul,noduri,tmp_path):
    import subprocess
    import sys
    if modul=="core/test_control_incrucisat.py":
        from core.test_control_incrucisat import _FakeConn
        with _FakeConn((True,)).cursor() as cur:
            cur.execute("SELECT periodicitate, de_la, pana_la FROM tenant_x.vector_fiscal_perioade WHERE obligatie=%s",("tva",))
            citeste=getattr(cur,"fetchall",None)
            assert callable(citeste), "Fixtura TVA trebuie să permită citirea perioadelor înainte de verificarea remediului"
            assert citeste()==[], "Scenariul remediilor are un plătitor fără intervale istorice"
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


def _cere_data_calendaristica(cheie,text):
    gasit=re.search(r"(20\d\d)-(\d\d)-(\d\d)",text) or re.search(r"(\d\d)\.(\d\d)\.(20\d\d)",text)
    assert gasit,("Data temeiului",cheie,text)
    parti=[int(x) for x in gasit.groups()]
    if parti[0]<100:parti.reverse()
    try:date(*parti)
    except ValueError:raise AssertionError(("Dată imposibilă",cheie,text))


def test_AC647_toate_expresiile_au_decizie_si_temei():
    import csv
    import os
    lot=Path(os.environ.get("GHID",str(Path.home()/"ghid_incoming")))
    def tabel(f):
        with f.open() as sursa:return list(csv.DictReader(sursa,delimiter="\t"))
    inventar=tabel(lot/"candidati_AC647_17_5_Z4.tsv")
    asteptate={(r["cale"],r["nod"],r["linie U756"],r["expresie"]) for r in inventar}
    assert len(asteptate)==len(inventar)==1492,"Inventarul trebuie să aibă 1.492 de chei distincte"
    rezultat=Path("docs/dovezi/17_5_Z4/clasificare_AC647.tsv")
    assert rezultat.is_file(),f"Lipsesc deciziile pentru cele {len(asteptate)} expresii din inventarul livrat"
    rows=tabel(rezultat)
    chei={(r["cale"],r["nod"],r["linie U756"],r["expresie"]) for r in rows}
    assert chei==asteptate and len(rows)==len(chei)
    assert len({r["cale"] for r in rows})==276
    # Martori nominali, fixați independent de clasificare: expresii cert fiscale (cu articolul) și una cert nefiscală.
    certe={("core/test_d100_cota.py","test_cotele_micro_profit_in_registru","19"):"51",
           ("core/test_d100_cota.py","test_cotele_micro_profit_in_registru","20"):"17",
           ("core/test_d112.py","test_cotele_contributii_din_cote_cu_temei","144"):"138",
           ("core/test_d112.py","test_cotele_contributii_din_cote_cu_temei","145"):"156",
           ("core/test_d112.py","test_cotele_contributii_din_cote_cu_temei","146"):"78",
           ("core/test_d112.py","test_cotele_contributii_din_cote_cu_temei","147"):"220"}
    dupa={(r["cale"],r["nod"],r["linie U756"]):r for r in rows}
    for cheie,articol in certe.items():
        r=dupa[cheie]
        assert r.get("categorie")=="fiscală",("Expresie fiscală certă clasificată altfel",cheie,r.get("categorie"))
        _cere_data_calendaristica(cheie,r["data"])
        temei=r["temei"].replace("³","^3").replace("²","^2")
        cerut=re.escape("220^3" if articol=="220" else articol)
        assert re.search(r"(art\.?|articolul)\s*"+cerut+r"(?![\d^])",temei,re.I),("Temeiul nu numește articolul",cheie,articol,r["temei"])
    nefiscal=dupa[("core/test_declaratii_componente.py","test_plafonul_se_declara_nu_taie_tacut","263")]
    assert nefiscal.get("categorie")=="nefiscală",nefiscal
    for r in rows:
        cheie = (r["cale"], r["nod"], r["linie U756"])
        assert r["decizie"].strip() and r["motiv"].strip(), cheie
        assert r.get("categorie") in {"fiscală", "nefiscală"}, cheie
        if r["categorie"] == "fiscală":
            assert r["data"].strip() and r["temei"].strip(), cheie
            _cere_data_calendaristica(cheie,r["data"])
        else:
            if r["data"].strip():
                _cere_data_calendaristica(cheie,r["data"])
        assert r.get("asertiune_schimbata") in ("da","nu"),r
        if r["asertiune_schimbata"]=="nu":continue
        for coloana,martori in [("junit_mutatie",True),("junit_candidat",False)]:
            xml=(rezultat.parent/r[coloana]).resolve()
            assert xml.is_relative_to(rezultat.parent.resolve()) and xml.is_file(),xml
            modul = Path(r["cale"]).with_suffix("").as_posix().replace("/", ".")
            teste = [
                t for t in ET.parse(xml).iter("testcase")
                if t.get("name", "").partition("[")[0] == r["nod"]
                and (t.get("classname") == modul
                     or t.get("classname", "").startswith(modul + ".")
                     or t.get("file") == r["cale"])
            ]
            assert teste and all(t.find("error") is None and t.find("skipped") is None for t in teste),r
            if martori:
                assert any(t.find("failure") is not None and t.find("failure").get("message","").startswith(("AssertionError","assert ")) for t in teste),r
            else:
                assert all(t.find("failure") is None for t in teste),r


def test_AC878_doua_apeluri_la_acelasi_temei(monkeypatch):
    from core import expirare_cote,reverificare
    from core.common import COTE
    apeluri=[]
    calc=reverificare.categorie
    def numara(*args,**kw):
        apeluri.append(args)
        return calc(*args,**kw)
    monkeypatch.setattr(reverificare,"categorie",numara)
    nume=next(n for n,istoric in COTE.items() if getattr(istoric[-1][2],"art",None))
    temei=COTE[nume][-1][2]
    asteptat=calc(temei)["prag_luni"]
    rezultate=[expirare_cote._prag_pentru(nume,temei) for _ in range(2)]
    assert rezultate==[asteptat,asteptat] and len(apeluri)<=1,(nume,rezultate,len(apeluri))


def test_procedura_curata_doar_orfana_inainte_de_restaurare(tmp_path):
    import os,subprocess,shutil
    from contextlib import contextmanager
    import socket
    def cmd(*a,env=None):
        return subprocess.run(a,cwd=tmp_path,env=env,check=True,capture_output=True,text=True).stdout
    sursa=Path(os.environ.get("GHID",str(Path.home()/"ghid_incoming")))/"sterge_orfane_test.sh"
    if not sursa.is_file():
        sursa=Path.home()/"ghid_incoming/sterge_orfane_test.sh"
    if not sursa.is_file():
        raise RuntimeError("Instalează exemplarul sterge_orfane_test.sh al ghidului")
    pg=Path(shutil.which("pg_ctl") or cmd("pg_config","--bindir").strip()+"/pg_ctl")
    binar=lambda n:str(pg.parent/n)
    data=tmp_path/"pg"; sock=tmp_path/"sock";sock.mkdir()
    with socket.socket() as s:
        s.bind(("127.0.0.1",0));port=s.getsockname()[1]
    cmd(binar("initdb"),"-D",str(data),"-U","postgres","-A","trust","--no-locale")
    env=dict(os.environ,PATH=str(pg.parent)+":"+os.environ["PATH"],HOME=str(tmp_path))
    dsn=f"postgresql://postgres@127.0.0.1:{port}/iconta_test"
    cmd(str(pg),"-D",str(data),"-l",str(tmp_path/"pg.log"),"-o",f"-p {port} -c listen_addresses=127.0.0.1 -c unix_socket_directories=''","-w","start")
    try:
        cmd(binar("createdb"),"-p",str(port),"-h","127.0.0.1","-U","postgres","iconta_test")
        def sql(query):return cmd(binar("psql"),dsn,"-Atq","-v","ON_ERROR_STOP=1","-c",query).strip()
        sql("CREATE TABLE public.tenants(schema_name text); CREATE SCHEMA tenant_9001; CREATE SCHEMA tenant_9002; INSERT INTO public.tenants VALUES ('tenant_9001')")
        dump=tmp_path/"iconta_test.dump"
        cmd(binar("pg_dump"),"-Fc","-f",str(dump),dsn)
        sql("CREATE SCHEMA tenant_9003")
        cfg=tmp_path/".iconta";cfg.mkdir()
        (cfg/"test.env").write_text(f"DATABASE_URL='{dsn}'\nDB_PASSWORD=''\nBAZA_TEST_DIR='{tmp_path}'\n")
        out=cmd("sh",str(sursa),env=env)
        lista="SELECT nspname FROM pg_namespace WHERE nspname LIKE 'tenant_9%' ORDER BY 1"
        assert sql(lista).splitlines()==["tenant_9001","tenant_9002"],out
        assert "șters orfanul tenant_9003" in out and "păstrat tenant_9002" in out,out
        cmd(binar("pg_restore"),"--clean","--if-exists","--exit-on-error","-d",dsn,str(dump))
        assert sql(lista).splitlines()==["tenant_9001","tenant_9002"]
        assert sql("SELECT schema_name FROM public.tenants")=="tenant_9001"
    finally:
        cmd(str(pg),"-D",str(data),"-m","fast","-w","stop")


@pytest.mark.parametrize("schimbare",["sursa","referinta"])
def test_AC878_audit2_invalidarea_si_graful_real(tmp_path,monkeypatch,schimbare):
    """Pragul unei referințe este confruntat cu clasificatorul necachat înainte de schimbare, după schimbarea corpusului ori articolului și la revenire."""
    # Se copiază documentul citit, apoi se măsoară graful de producție.
    from types import SimpleNamespace
    from core import expirare_cote,reverificare,graf_temei
    from core.common import COTE
    t=COTE["tva_standard"][-1][2]
    original=Path(reverificare.S.document_tinta(t)).read_bytes()
    sursa=tmp_path/"cod_fiscal.txt";sursa.write_bytes(original)
    monkeypatch.setattr(reverificare.S,"document_tinta",lambda temei:str(sursa))
    apeluri=[]
    construieste=graf_temei.construieste_graf
    def masurat(*args,**kwargs):
        apeluri.append(True)
        return construieste(*args,**kwargs)
    monkeypatch.setattr(graf_temei,"construieste_graf",masurat)
    def etap(temei):
        control=reverificare.categorie(temei)["prag_luni"]
        inceput=len(apeluri)
        primul=expirare_cote._prag_pentru("tva_standard",temei)
        mijloc=len(apeluri)
        al_doilea=expirare_cote._prag_pentru("tva_standard",temei)
        return control,primul,al_doilea,mijloc-inceput,len(apeluri)-mijloc
    initial=etap(t)
    if schimbare=="sursa":
        sursa.write_text("Document fără articolul confruntat.\n")
        modificat=etap(t)
        sursa.write_bytes(original)
    else:
        alta=SimpleNamespace(**{k:getattr(t,k,None) for k in ("tip","nr","an","url","alin")},art="999999")
        modificat=etap(alta)
    revenire=etap(t)
    assert initial[0] is not None and modificat[0] is None and revenire[0]==initial[0]
    assert all(r[0]==r[1]==r[2] for r in (initial,modificat,revenire)),(initial,modificat,revenire)
    assert all(r[4]==0 for r in (initial,modificat,revenire)),("construcții repetate",initial,modificat,revenire)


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


def test_AC893_audit3_refuz_explicit_sursa_nemapata():
    """Fișier static necunoscut, un singur motiv de refuz din harta porții."""
    import json
    import subprocess
    import sys
    rad=Path(__file__).resolve().parents[1]
    cale="static/z4_martor_nemapat.js"
    p=subprocess.run([sys.executable,"scripts/poarta_selectie.py","--lista",cale],cwd=rad,text=True,capture_output=True)
    rezultat=json.loads(p.stdout)
    assert p.returncode==1 and rezultat["fisiere"]==[cale] and rezultat["neacoperite"]==[cale],(p.returncode,rezultat)


def test_AC876_audit3_termen_din_fereastra_fiscala():
    from datetime import date
    from core import termene_api
    randuri=termene_api.termene_firma(dict(tip_firma="pfa",partida_simpla=True,regim_fiscal="real",platitor_tva=False),False,set(),azi=date(2026,5,1))
    potriviri=[(r["an"],str(r["termen"])) for r in randuri if r["tip"].lower()=="d212"]
    assert potriviri==[(2025,"2026-05-25")],randuri


def test_AC874_audit3_luna_fara_miscari_cu_sold_precedent(pfa):
    cn,schema=pfa
    rezultat=rip_api.lista(cn,schema,2025,2)
    assert rezultat["operatiuni"]==[] and Decimal(rezultat["total_incasari"])==Decimal(rezultat["total_plati"])==0
    assert Decimal(str(rezultat.get("sold_final",rezultat["sold"])))==5000,rezultat


TABELE_Z4 = ("rip_inchideri", "pfa_titulari", "cm_avize")
CNP_Z4 = "1800101221144"
CUI_Z4 = "18547290"


def _firma_cu_randuri(conn, nume, template, cnp):
    with conn.cursor() as cur:
        cur.execute("INSERT INTO public.accounting_firms (nume) VALUES (%s) RETURNING id", (nume,))
        cabinet = cur.fetchone()[0]
        cur.execute("INSERT INTO public.users (email,password_hash,nume,rol,accounting_firm_id,activ) "
                    "VALUES (%s,'test','Administrator','admin_firma',%s,true) RETURNING id",
                    (uuid4().hex + "@example.invalid", cabinet))
        user = cur.fetchone()[0]
    firma = tenant_provisioning.provision_tenant(conn, nume, CUI_Z4, cabinet, user, template)
    tid = firma["tenant_id"]
    with conn.cursor() as cur:
        cur.execute("INSERT INTO public.rip_inchideri (tenant_id,an,luna,stare,utilizator_id,motiv) "
                    "VALUES (%s,2025,12,'inchisa',%s,'Probă')", (tid, user))
        cur.execute("INSERT INTO public.pfa_titulari (tenant_id,nume,prenume,cnp) VALUES (%s,'Probă','Titular',%s)", (tid, cnp))
        cur.execute("INSERT INTO public.cm_avize (tenant_id,concediu_id,numar,data_aviz,urgenta,utilizator_id) "
                    "VALUES (%s,1,'AV-1','2026-11-10',false,%s)", (tid, user))
    return tid, firma["schema_name"], cabinet, nume


def _randuri_z4(conn, tid):
    from psycopg2 import sql
    with conn.cursor() as cur:
        out = {}
        for tabela in TABELE_Z4:
            cur.execute(sql.SQL("SELECT count(*) FROM public.{} WHERE tenant_id=%s").format(sql.Identifier(tabela)), (tid,))
            out[tabela] = cur.fetchone()[0]
        return out


@pytest.fixture
def pereche_stergere():
    from core import gdpr_sterge, mediu_test
    from frontend_test.e2e import curatenie
    mediu_test.verifica()
    db.init_pool()
    lipsa = []
    with db.get_conn() as conn, conn.cursor() as cur:
        for tabela in TABELE_Z4:
            cur.execute("SELECT to_regclass(%s)", ("public." + tabela,))
            if not cur.fetchone()[0]:
                lipsa.append(tabela)
    if lipsa:
        yield lipsa, []      # testul cade cu aserțiune, nu cu eroare de pregătire
        return
    template = (Path(__file__).resolve().parents[1] / "tenant_template.sql").read_text()
    firme = []
    with db.get_conn() as conn:
        for rol, cnp in (("tinta", CNP_Z4), ("martor", CNP_Z4)):   # aceeași persoană la două firme
            firme.append(_firma_cu_randuri(conn, f"{curatenie.PREFIX_FIRMA} Z4 {rol} {uuid4().hex}", template, cnp))
    try:
        yield [], firme
    finally:
        for tid, schema, cabinet, nume in firme:
            curatenie.scoate(db, [(tid, schema)])
            with db.get_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT 1 FROM public.accounting_firms WHERE id=%s AND nume=%s", (cabinet, nume))
                if cur.fetchone():
                    gdpr_sterge.executa(conn, cabinet, nume, None)
                cur.execute("DELETE FROM public.gdpr_stergeri WHERE cabinet_id=%s", (cabinet,))


@pytest.mark.parametrize("drum,pozitie", [("scoate_firma", "AC875"), ("gdpr_cabinet", "AC876")],
                         ids=["scoate_firma", "gdpr_cabinet"])
def test_stergerea_firmei_cu_inchideri_si_titular(pereche_stergere, drum, pozitie):
    from psycopg2 import errors
    from core import gdpr_sterge, tenant_stergere
    lipsa, firme = pereche_stergere
    assert not lipsa, "Lipsesc tabelele migrării Z4: " + ", ".join(lipsa)
    (tid, schema, cabinet, nume), (martor, schema_martor, _, _) = firme
    plin = dict.fromkeys(TABELE_Z4, 1)
    with db.get_conn() as conn:
        assert _randuri_z4(conn, tid) == plin and _randuri_z4(conn, martor) == plin
        try:
            if drum == "scoate_firma":
                tenant_stergere.sterge(conn, tid, "scoatere_firma", None, confirmare=CUI_Z4)
            else:
                gdpr_sterge.executa(conn, cabinet, nume, None)
        except errors.ForeignKeyViolation as exc:
            raise AssertionError(f"{drum}: cheia străină împiedică ștergerea firmei: {exc.diag.table_name}") from None
    with db.get_conn() as conn, conn.cursor() as cur:
        assert _randuri_z4(conn, tid) == dict.fromkeys(TABELE_Z4, 0)
        assert _randuri_z4(conn, martor) == plin
        cur.execute("SELECT EXISTS(SELECT 1 FROM public.tenants WHERE id=%s), "
                    "to_regnamespace(%s) IS NULL, to_regnamespace(%s) IS NOT NULL", (tid, schema, schema_martor))
        assert cur.fetchone() == (False, True, True)
        # Urmele se caută numai la firma, cabinetul și operația ștearsă: aceeași persoană poate fi la altă firmă.
        for tabela, coloana, valoare in (("pfa_titulari", "tenant_id", tid), ("firme_scoase", "tenant_id", tid),
                                         ("audit_log", "tenant_id", tid), ("gdpr_stergeri", "cabinet_id", cabinet)):
            cur.execute(f"SELECT count(*) FROM public.{tabela} t WHERE t.{coloana}=%s AND to_jsonb(t)::text LIKE %s",
                        (valoare, "%" + CNP_Z4 + "%"))
            assert cur.fetchone()[0] == 0, "CNP-ul titularului a rămas în " + tabela
        cur.execute("SELECT cnp FROM public.pfa_titulari WHERE tenant_id=%s", (martor,))
        assert cur.fetchone()[0] == CNP_Z4
