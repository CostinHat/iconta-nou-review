from decimal import Decimal
from core.test_fluxuri_17_5_K56 import caz, firma, profil_de_test


def test_AC1002_factura_portal_si_iesirile_cabinetului(caz):
    from core import facturi_api
    from core.test_fluxuri_17_5_K56 import rows,ok,emisa,linie,numere
    # Aceeași firmă de probă; emite prin ruta normală ca utilizator client.
    from core import auth_api
    uid=rows(caz, """INSERT INTO public.users(email,password_hash,nume,prenume,rol,activ)
                     VALUES ('portal-z20@example.invalid','x','Client','Test','client',true) RETURNING id""")[0][0]
    rows(caz, "INSERT INTO public.user_tenants(user_id,tenant_id) VALUES (%s,%s)",(uid,caz["tid"]))
    client=dict(caz,tok=auth_api.emite_token({"id":uid,"rol":"client","accounting_firm_id":None}))
    def emite(linii,**opt):
        from core.test_fluxuri_17_5_K56 import CLIENT
        body = dict(tert_cui=CLIENT, tert_nume="Client dosar", tert_tara="RO", tert_oras="Sibiu",
                    tert_adresa="Strada Test 2", tert_judet="SB", data_emitere="2026-11-20",
                    data_scadenta="2026-11-30", moneda="RON", linii=linii, din_ecran=True, **opt)
        return ok(client["http"].post(f"/portal/{client['tid']}/facturi/emite", json=body,
                                      headers={"Authorization":"Bearer " + client["tok"]}))
    headers = {"Authorization": "Bearer " + client["tok"]}
    url = f"/portal/{client['tid']}/facturi"
    cota = ok(client["http"].post(url + "/cota-linie", json={"denumire":"Servicii IT"}, headers=headers))
    assert cota["ok"] and Decimal(str(cota["cota"])) == 21
    curs = ok(client["http"].post(url + "/previzualizare-lei", json={"moneda":"RON", "data_emitere":"2026-11-20",
                         "linii":[{"cantitate":1,"pret_unitar":100,"cota_tva":21}]}, headers=headers))
    assert curs["ok"]
    marfa=[linie("Marfă din portal",100,cont_venit="707")]
    r=emite(marfa)
    fid=r["factura_id"]
    assert rows(caz,"SELECT count(*) FROM miscari_stoc WHERE factura_id=%s",(fid,))==[(0,)]
    def detalii(f):
        rows(caz,"SELECT 1")
        return facturi_api.detalii_factura(caz["conn"],f)
    assert detalii(fid)["iesiri_marfa_portal"]==0
    serviciu=emite([linie("Servicii IT",100,cont_venit="704")])["factura_id"]
    assert detalii(serviciu).get("iesiri_marfa_portal") is None
    cabinet=emisa(caz,marfa)
    assert cabinet.status_code==422
    articol=rows(caz,"INSERT INTO articole(denumire,um) VALUES ('Marfă de test','buc') RETURNING id")[0][0]
    rows(caz,"INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document) VALUES (%s,'2026-11-18','intrare',2,40,80,'Intrare')",(articol,))
    rows(caz,"INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document,factura_id) VALUES (%s,'2026-11-21','iesire',1,40,40,'Ieșire',%s)",(articol,fid))
    assert detalii(fid)["iesiri_marfa_portal"]==1

def test_AC960_selectie_si_numere_reale_in_ordinea_datei(caz):
    from core.test_regresii_17_5_Z20 import _nota
    from core.test_fluxuri_17_5_K56 import rows, req, ok
    rows(caz, "SELECT 1")
    with caz["conn"].cursor() as cur:
        tarziu, devreme, tot_devreme = [
            _nota(cur, zi, [("4111","704",10)], status="ciorna")
            for zi in ("2026-11-18","2026-11-02","2026-11-02")]
    corp = {"nota_ids":[tarziu, tot_devreme, devreme, -1]}
    preview = ok(req(caz, "POST", "jurnal/valideaza-ciorne", corp))
    asteptat = [devreme, tot_devreme, tarziu]
    assert preview["eligibile"] == asteptat and [x["id"] for x in preview["neatinse"]] == [-1]
    ok(req(caz, "POST", "jurnal/valideaza-ciorne", dict(corp, confirmat=True)))
    assert [r[0] for r in rows(caz, """SELECT inregistrare_id FROM registru_jurnal_numere
                                      WHERE inregistrare_id = ANY(%s) ORDER BY nr_curent""", (asteptat,))] == asteptat
