"""Verificări independente ale retestului Z21, prin API și PostgreSQL."""
from uuid import uuid4

import pytest

from core import test_fluxuri_17_5_K56 as k
from core import test_retest_17_5_Z21 as r
from core.test_fluxuri_17_5_K56 import caz, firma, profil_de_test  # noqa: F401
from core.test_regresii_17_5_Z19 import firma_z5  # noqa: F401


def _stare(caz):
    return (k.numere(caz), k.rows(caz, "SELECT urmator_numar_factura FROM firma_profil WHERE id=1"),
            k.rows(caz, "SELECT count(*) FROM chitante"), k.rows(caz,"SELECT count(*) FROM casa_operatiuni"), k.rows(caz, "SELECT status FROM extras_linii ORDER BY id"))


@pytest.mark.parametrize("sursa", ["banca", "casa"])
def test_AC917_alt_refuz_numai_automat_anuleaza_inclusiv_seria(caz, monkeypatch, sursa):
    from core import contare_facturi as cf
    real = cf.contabilizeaza
    def contare(*args, **kw):
        if kw.get("automat"):
            raise cf.RefuzContare("ALT_MOTIV", "Motiv independent pentru contare.")
        return real(*args, **kw)
    monkeypatch.setattr(cf, "contabilizeaza", contare)
    if sursa == "banca":
        eid = k.extras(caz, 1210, "2026-11-12")
    else:
        k.rows(caz, "UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    inainte = _stare(caz)
    if sursa == "banca":
        resp = k.banca(caz, eid, tratament_rest="avans", cota_avans=21, partener=dict(cui=k.CLIENT, nume="Client dosar"))
    else:
        resp = k.req(caz, "POST", "casa/operatiuni", dict(data="2026-11-12", categorie="incasare_client", partener="Client dosar",
                     cui=k.CLIENT, suma=1210, avans=True, cerere_avans=str(uuid4()), cota_avans=21))
    k.refuz(resp, "Motiv independent")
    assert _stare(caz) == inainte


def _propunere(caz):
    from core import d300_report
    return d300_report.propunere(caz["conn"], k.SCH, 2026, 11)


def test_AC964_plati_analitice_partial_exces_si_alta_perioada(caz):
    k.rows(caz, "UPDATE firma_profil SET tip_decont='L' WHERE id=1")
    r._nota(caz, "2026-10-31", [("4427", "4423.01", 1200)])
    nid = r._nota(caz, "2026-12-10", [("4423", "5121", 50)], "ciorna")
    k.rows(caz, "UPDATE inregistrari SET document_ref='D300 11/2026', status='validata' WHERE id=%s", (nid,))
    datorie_veche = r._nota(caz, "2026-11-10", [("4423.01", "5121", 80)], "ciorna")
    k.rows(caz, "UPDATE inregistrari SET document_ref='D300 09/2026', status='validata' WHERE id=%s", (datorie_veche,))
    r._nota(caz, "2026-11-15", [("4423.01", "5121", 420)])
    r._nota(caz, "2026-11-16", [("4423.01", "5121", 320)], "ciorna")
    assert _propunere(caz)["propunere"] == 700
    r._nota(caz, "2026-12-11", [("4423.01", "5121", 750)])
    assert _propunere(caz) is None


def _linie(caz, eid):
    return next(x for x in k.ok(k.req(caz, "GET", "banca/reconciliere"))["linii"] if x["id"] == eid)


@pytest.mark.parametrize("zi,status", [("2026-10-31","ciorna"), ("2026-12-01","validata")])
def test_AC971_datoria_viitoare_si_ciorna_nu_se_platesc(caz, zi, status):
    r._nota(caz, zi, [("646", "436", 120)], status)
    [eid] = r._importa(caz, ["25.11.2026;Virament;-120;RO01TREZ20470300XXXXXXXX"])
    assert _linie(caz, eid)["imparte_taxe"]
    inainte = _stare(caz)
    resp = k.banca(caz, eid, repartizare_taxe={"436":120})
    k.refuz(resp, "436")
    assert _stare(caz) == inainte


def test_AC971_plata_ulterioara_nu_reduce_soldul_la_data_extrasului(caz):
    r._nota(caz, "2026-10-30", [("646", "436", 120)])
    r._nota(caz, "2026-11-30", [("436", "5121", 40)])
    [eid] = r._importa(caz, ["25.11.2026;Virament;-120;RO01TREZ20470300XXXXXXXX"])
    assert _linie(caz, eid)["nota_propusa"]["repartizare_taxe"] == {"436":"120.00"}


def test_AC971_soldul_se_recalculeaza_dupa_import(caz):
    r._nota(caz, "2026-10-30", [("646", "436", 120)])
    [eid] = r._importa(caz, ["25.11.2026;Virament;-120;RO01TREZ20470300XXXXXXXX"])
    assert _linie(caz, eid)["nota_propusa"]["repartizare_taxe"] == {"436":"120.00"}
    r._nota(caz, "2026-11-10", [("436", "5121", 45)])
    assert _linie(caz, eid)["imparte_taxe"]
    inainte = _stare(caz)
    k.refuz(k.banca(caz, eid), "detaliul ordinelor")
    assert _stare(caz) == inainte


def test_AC993_un_ban_ciorna_si_restituire_validata(caz):
    for nr, suma in (("plus", "0.01"), ("minus","-0.01"), ("zero","0"), ("rest","-100")):
        [(fid,)] = k.rows(caz, "INSERT INTO facturi(numar,data_emitere,directie,status,tip,total,tva,tert_nume,tert_cui) "
                          "VALUES (%s,'2026-11-10','primita','importata','factura',%s,0,'Furnizor',%s) RETURNING id", (nr, suma, k.FURN))
    def fisa():
        d = k.ok(k.req(caz,"GET","rapoarte-comerciale/fisa",params=dict(cui=k.FURN,de="2026-01-01",pana="2026-12-31")))
        return {f["numar"]: (f["stare"], float(f["sold"])) for f in d["facturi"]}
    def restituie(debit,credit,suma,status):
        nid = r._nota(caz,"2026-11-12",[(debit,credit,suma)],"ciorna")
        k.rows(caz,"UPDATE inregistrari SET factura_id=%s,status=%s WHERE id=%s",(fid,status,nid))
        return nid
    ciorna = restituie("401","5121",25,"ciorna")
    assert fisa() == {"plus":("deschisa",0.01),"minus":("in_minus",-0.01),"zero":("achitata",0),"rest":("in_minus",-125)}
    k.rows(caz, "DELETE FROM inregistrari WHERE id=%s", (ciorna,))
    restituie("5121","401",25,"validata")
    assert fisa()["rest"] == ("in_minus",-75)
    restituie("5121","404.01",75,"validata")
    assert fisa()["rest"] == ("achitata",0)


def test_AC975_soldul_121_include_analiticul(caz):
    r._nota(caz,"2025-06-30",[("4111","704",1000)])
    r._nota(caz,"2025-12-31",[("704","121.01",1000)])
    r._nota(caz,"2025-12-31",[("6811","2813",300)])
    out = k.ok(k.req(caz,"POST","bilant-inchidere-propunere",params=dict(an=2025)))
    assert "pierdere 300,00" in out["mesaj"] and "profit 700,00" in out["mesaj"]


@pytest.mark.parametrize("ruta,corp,valoare", [("achizitie-ic",r.AIC,5000),("import-extracomunitar",r.IMPORT,5500)])
def test_AC1001_registrul_la_stergere_si_stornare(caz,ruta,corp,valoare):
    cod,plaja = r._cod()
    corp = dict(corp,mf_cod_catalog=cod,mf_dnf_luni=plaja["ani_min"]*12,mf_data_pif="2026-11-18",mf_metoda="liniara")
    def emite():
        return k.ok(k.req(caz,"POST",ruta,corp))["inregistrare_id"]
    def mf():
        return k.rows(caz,"SELECT valoare, activ FROM mijloace_fixe")
    nid = emite()
    assert mf() == [(valoare,False)]
    if ruta == "achizitie-ic":
        k.refuz(k.req(caz,"DELETE",f"jurnal/{nid}"), "factura")
        k.ok(k.req(caz,"POST",f"jurnal/{nid}/valideaza"))
        k.refuz(k.req(caz,"POST",f"jurnal/{nid}/storneaza",dict(motiv="Proba")), "document")
        assert mf() == [(valoare,True)]
        return
    k.ok(k.req(caz,"DELETE",f"jurnal/{nid}"))
    assert mf() == []
    nid = emite()
    k.ok(k.req(caz,"POST",f"jurnal/{nid}/valideaza"))
    assert mf() == [(valoare,True)]
    sid = k.ok(k.req(caz,"POST",f"jurnal/{nid}/storneaza",dict(motiv="Operațiune anulată")))["storno_id"]
    assert mf() == [(valoare,True)]
    k.ok(k.req(caz,"POST",f"jurnal/{sid}/valideaza"))
    assert mf() == [(valoare,False)]


def test_AC971_luna_curenta_nu_se_propune_dar_se_poate_plati(caz):
    """Contribuțiile lunii curente, validate, nu intră în propunere; contabilul le poate plăti înainte de termen, scriind împărțirea."""
    r._nota(caz, "2026-11-01", [("646", "436", 120)])
    [eid] = r._importa(caz, ["25.11.2026;Virament;-120;RO01TREZ20470300XXXXXXXX"])
    assert _linie(caz, eid)["imparte_taxe"]
    k.refuz(k.banca(caz, eid), "detaliul ordinelor")
    k.ok(k.banca(caz, eid, repartizare_taxe={"436": 120}))


def test_AC971_doua_plati_rezervate_nu_consuma_de_doua_ori(caz):
    r._nota(caz,"2026-10-30",[("646","436",120)])
    unu, doi = r._importa(caz,["24.11.2026;CAM ordin 1;-70;RO01TREZ20470300XXXXXXXX",
                              "25.11.2026;CAM ordin 2;-70;RO01TREZ20470300XXXXXXXX"])
    k.ok(k.banca(caz, unu, repartizare_taxe={"436":70}))
    inainte = _stare(caz)
    k.refuz(k.banca(caz, doi, repartizare_taxe={"436":70}), "436")
    assert _stare(caz) == inainte


@pytest.mark.parametrize("ruta,corp,valoare", [("achizitie-ic",r.AIC,6050),("import-extracomunitar",r.IMPORT,6655)])
def test_AC1001_costul_cuprinde_tva_nerecuperabila_si_taxa_vamala(caz,ruta,corp,valoare):
    k.rows(caz,"UPDATE firma_profil SET platitor_tva=false WHERE id=1")
    cod,plaja = r._cod()
    corp = dict(corp,mf_cod_catalog=cod,mf_dnf_luni=plaja["ani_min"]*12,mf_data_pif="2026-11-18",mf_metoda="liniara")
    resp = k.ok(k.req(caz,"POST",ruta,corp))
    assert k.rows(caz,"SELECT valoare FROM mijloace_fixe") == [(valoare,)]
    assert k.rows(caz,"SELECT SUM(suma) FROM inregistrari_linii WHERE inregistrare_id=%s AND cont_debit='214'",(resp["inregistrare_id"],)) == [(valoare,)]


@pytest.mark.parametrize("ruta,corp", [("achizitie-ic",r.AIC),("import-extracomunitar",r.IMPORT)])
def test_AC1001_pfa_fara_fisa_si_metoda_incompatibila(caz,ruta,corp):
    k.rows(caz,"UPDATE firma_profil SET tip_firma='pfa' WHERE id=1")
    cod,plaja = r._cod()
    date = dict(corp,cont_destinatie="212",mf_cod_catalog=cod,mf_dnf_luni=plaja["ani_min"]*12,mf_data_pif="2026-11-18",mf_metoda="accelerata")
    inainte = _stare(caz)
    refuz = k.req(caz,"POST",ruta,date)
    assert refuz.status_code == 422 and "op-mf_metoda" in refuz.text, refuz.text
    assert _stare(caz) == inainte
    ok = k.ok(k.req(caz,"POST",ruta,corp))
    assert not ok["mijloace_fixe"] and "adaugă-l" in ok["avertisment"]
    assert k.rows(caz,"SELECT count(*) FROM mijloace_fixe") == [(0,)]


def test_AC975_prima_inchidere_distinge_suma_notei_si_soldul(caz):
    r._nota(caz,"2025-06-30",[("4111","704",1000)])
    out = k.ok(k.req(caz,"POST","bilant-inchidere-propunere",params=dict(an=2025)))
    assert out["mesaj"].count("profit 1.000,00") == 2


def test_AC917_casa_cu_nota_egala_nu_dubleaza_factura_ori_chitanta(caz):
    r._nota(caz,"2026-11-05",[("4111","704",1000),("4111","4427",210)])
    k.rows(caz,"UPDATE firma_profil SET serie_chitanta='CT' WHERE id=1")
    corp = dict(data="2026-11-12",categorie="incasare_client",partener="Client dosar",cui=k.CLIENT,
                suma=1210,avans=True,cerere_avans=str(uuid4()),cota_avans=21)
    k.ok(k.req(caz,"POST","casa/operatiuni",corp))
    assert k.jurnal(caz,"2026-11-12") == {("5311","4111"):1210,("4111","419"):1000,("4111","4427"):210}
    dupa = _stare(caz)
    k.refuz(k.req(caz,"POST","casa/operatiuni",corp), "deja")
    assert _stare(caz) == dupa


def test_AC1001_import_deja_stornat_confirmarea_perechii_actualizeaza_registrul(caz):
    cod,plaja = r._cod()
    corp = dict(r.IMPORT,mf_cod_catalog=cod,mf_dnf_luni=plaja["ani_min"]*12,mf_data_pif="2026-11-18",mf_metoda="liniara")
    nid = k.ok(k.req(caz,"POST","import-extracomunitar",corp))["inregistrare_id"]
    k.ok(k.req(caz,"POST",f"jurnal/{nid}/valideaza"))
    [(sid,)] = k.rows(caz,"INSERT INTO inregistrari(data,sursa,document_ref,status) SELECT data,'manual',document_ref,'ciorna' FROM inregistrari WHERE id=%s RETURNING id",(nid,))
    k.rows(caz,"INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma,partener_cui,partener_nume,centru_cost_id) "
               "SELECT %s,cont_credit,cont_debit,suma,partener_cui,partener_nume,centru_cost_id FROM inregistrari_linii WHERE inregistrare_id=%s",(sid,nid))
    k.rows(caz,"UPDATE inregistrari SET status='validata' WHERE id=%s",(sid,))
    k.ok(k.req(caz,"POST",f"jurnal/{nid}/confirma-storno",dict(inversa_id=sid,motiv="Anularea importului")))
    assert k.rows(caz,"SELECT activ FROM mijloace_fixe") == [(False,)]


def test_AC993_fisele_de_parteneri_si_scadentarul_exclud_ciorna(caz):
    from datetime import date
    from core import rapoarte_firma
    [(fid,)] = k.rows(caz, "INSERT INTO facturi(numar,data_emitere,directie,status,tip,total,tva,tert_nume,tert_cui) "
                          "VALUES ('P3','2026-11-10','primita','importata','factura',120,0,'Furnizor',%s) RETURNING id",(k.FURN,))
    nid = r._nota(caz,"2026-11-12",[("401","5121",50)],"ciorna")
    k.rows(caz,"UPDATE inregistrari SET factura_id=%s WHERE id=%s",(fid,nid))
    def resturi():
        return {cheie: [x["valori"]["de_platit"] for x in rapoarte_firma.contributii(caz["conn"],k.SCH,cheie,date(2026,1,1),date(2026,12,31))
                        if x["chei"]["partener"] == "Furnizor"] for cheie in ("parteneri","scadentar")}
    assert resturi() == {"parteneri":[120],"scadentar":[120]}
    k.rows(caz,"UPDATE inregistrari SET status='validata' WHERE id=%s",(nid,))
    assert resturi() == {"parteneri":[70],"scadentar":[70]}


def test_AC971_plata_intarziata_stinge_restul_dupa_ordinul_partial(caz):
    r._nota(caz,"2026-08-31",[("646","436",300)])
    r._nota(caz,"2026-09-25",[("436","5121",100)])
    r._nota(caz,"2026-11-20",[("646","436",500)])
    [eid] = r._importa(caz,["25.11.2026;Ordin restant;-200;RO01TREZ20470300XXXXXXXX"])
    [nid] = k.ok(k.banca(caz,eid))["inregistrari"]
    assert r._linii(caz,nid) == {("436","5121.01"):200}
