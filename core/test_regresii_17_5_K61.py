"""Martori de nucleu, fără fixture externă și fără acces la producție."""
from datetime import date
import xml.etree.ElementTree as ET
import pytest
from core import scadente, d300, d394
from core.common import Perioada
from core.test_d300_d394_trimestrial import conn_trim


def test_calendar_si_termen_noiembrie():
    assert scadente.zile_lucratoare_luna(2026,11)==20
    assert scadente.e_zi_lucratoare(date(2026,11,27))
    assert not scadente.e_zi_lucratoare(date(2026,11,30))
    assert scadente.scadenta_data("d112",2026,luna=11)==date(2026,12,21)


@pytest.mark.parametrize("tip", ["d300","d394"])
@pytest.mark.parametrize("start,inclus",[(None,True),("2026-04-10",True),("2026-05-01",False)])
def test_prima_achizitie_din_trimestru(conn_trim,tip,start,inclus):
    from core.test_d300_d394_trimestrial import _SCHEMA
    with conn_trim.cursor() as q:
        q.execute("UPDATE firma_profil SET platitor_tva_anaf_inceput=%s WHERE id=1",(start,))
    per=Perioada(2026,luna=6)
    if tip=="d300":
        _,res=d300.genereaza(conn_trim,_SCHEMA,per)
        assert int(res.R.get("R22_2",0))==(210 if inclus else 0)
    else:
        xml,_=d394.genereaza(conn_trim,_SCHEMA,per)
        rows=ET.fromstring(xml).findall("{*}op1")
        assert sum(int(x.get("nrFact",0)) for x in rows if x.get("tip")=="A") == int(inclus)


@pytest.mark.parametrize("contabil,asteptat", [(105, True), (0, False)], ids=["deducere_limitata","nota_4426_lipseste"])
def test_control_tva_suma_comparabila(contabil,asteptat):
    from core.control_incrucisat import compara_tva
    rezultat=compara_tva({"R17_2":12600,"R27_2":210,"R28_2":105},
                         {"4426":{"debit":contabil},"4427":{"credit":12600}},2026,12)
    ded,=[r for r in rezultat if r["cont"]=="4426"]
    assert ded["declarat"]==105 and ded["contabil"]==contabil
    assert (ded["stare"]=="verde")==asteptat


def test_registrele_rutelor_declaratiilor():
    import ast
    import json
    from pathlib import Path
    root=Path(d300.__file__).resolve().parents[1]
    registru=set((root/"scripts/rute_inainte_de_pilot.txt").read_text().splitlines())
    rute={"/declaratii/{tip}","/declaratii/{tip}/valideaza"}
    assert {"POST "+r for r in rute}<=registru
    app=ast.parse((root/"main.py").read_bytes())
    gasite=[]
    for f in app.body:
        if not isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):
            continue
        for d in f.decorator_list:
            if isinstance(d,ast.Call) and d.args and isinstance(d.args[0],ast.Constant) and d.args[0].value in rute:
                assert isinstance(d.func,ast.Attribute) and d.func.attr=="post"
                assert any("PREGATI" in ast.unparse(x) for x in f.args.defaults)
                gasite.append(d.args[0].value)
    assert sorted(gasite)==sorted(rute)
    catalog=json.loads((root/"core/catalog_ecrane.json").read_text())
    decl={r["tip"]:r["ruta_api"] for g in catalog for r in g.get("functii",[]) if r.get("fel")=="declaratie"}
    assert all(decl[k]=="POST /declaratii/"+k for k in ("d112","d300","d394"))
