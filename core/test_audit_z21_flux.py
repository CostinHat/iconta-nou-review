"""Audit Z21 pe rutele aplicației, cu documente sintetice și PostgreSQL."""
import re
from decimal import Decimal
from xml.etree import ElementTree

import pytest

from core import coada_api, extrabilant, efactura_trimitere, clienti_api
from core.test_fluxuri_17_5_K56 import SCH, _ConnProxy, caz, firma, rows, req, ok, emisa, linie  # noqa: F401


def comodat(f, zi, suma, moment, **date):
    return req(f, "POST", "nota-chirie", dict(fel="comodat", data=zi, valoare=suma, moment=moment, **date))


def lista(f, zi):
    return ok(req(f, "GET", "operatiuni-date", params=dict(ce="bunuri_comodat", data=zi)))["bunuri"]


def test_AC1008_bun_vechi_si_bun_numit_ca_eticheta(caz):
    with caz["conn"].cursor() as cur:
        extrabilant.scrie(cur, SCH, "2026-11-03", "8038", "D", 1000, "Primire veche", document=None)
    ok(comodat(caz, "2026-11-03", 250, "primire", bun_primit="Bun fără denumire", descriere="Nou"))
    bunuri = lista(caz, "2026-11-03")
    assert len(bunuri) == 2, bunuri
    vechi, = [b for b in bunuri if b["denumire"] == "Bun fără denumire"]
    nou, = [b for b in bunuri if b is not vechi]
    assert "Bun fără denumire" in nou["denumire"]
    assert vechi["cheie"] != nou["cheie"]
    ok(comodat(caz, "2026-11-05", 400, "restituire", referinta_comodat=vechi["cheie"], descriere="Predare parțială"))
    assert [b["sold"] for b in lista(caz, "2026-11-05") if b["cheie"] == vechi["cheie"]] == ["600,00 lei"]
    assert comodat(caz, "2026-11-05", 601, "restituire", referinta_comodat=vechi["cheie"]).status_code == 422
    ok(comodat(caz, "2026-11-05", 600, "restituire", referinta_comodat=vechi["cheie"]))
    ok(comodat(caz, "2026-11-05", 250, "restituire", referinta_comodat=nou["cheie"]))
    assert lista(caz, "2026-11-05") == []
    assert rows(caz, "SELECT document, sens, SUM(suma) FROM evidenta_extrabilant GROUP BY 1,2 ORDER BY 1 NULLS FIRST,2") == [
        (None, "C", 1000), (None, "D", 1000), ("Bun fără denumire", "C", 250), ("Bun fără denumire", "D", 250)]


def test_AC1008_soldul_la_data_si_restituirea_viitoare(caz):
    ok(comodat(caz, "2026-11-08", 500, "primire", bun_primit="Utilaj"))
    assert lista(caz, "2026-11-04") == []
    assert comodat(caz, "2026-11-04", 250, "restituire", bun_restituit="Utilaj").status_code == 422
    ok(comodat(caz, "2026-11-10", 400, "restituire", bun_restituit="Utilaj"))
    ok(comodat(caz, "2026-11-12", 200, "primire", bun_primit="Utilaj"))
    assert comodat(caz, "2026-11-09", 200, "restituire", bun_restituit="Utilaj").status_code == 422
    ok(comodat(caz, "2026-11-09", 100, "restituire", bun_restituit="Utilaj"))
    assert lista(caz, "2026-11-10") == []
    assert lista(caz, "2026-11-12")[0]["sold"] == "200,00 lei"


@pytest.mark.parametrize("text", ["Rezervare Art. 311", "Referință art. 3110"])
def test_AC1009_marcaj_fiscal_exact(text):
    from core.uc_tenants import descriere_turism
    rezultat = descriere_turism(text, "special")
    assert len(re.findall(r"(?i)\bart\.\s*311\b", rezultat)) == 1
    assert "art. 311" in rezultat


def test_AC1009_explicatia_nu_amesteca_jurnalele(caz):
    nota = ok(req(caz, "POST", "vanzare-marja-turism", dict(data="2026-11-03", calitate_client="PF", incasat=1421,
                  cost_ue=1300, cota=21, descriere="Verificare distinctă de art. 312")))["inregistrare_id"]
    def jurnal(tip):
        return ok(req(caz, "GET", "jurnal-marja", params=dict(tip=tip, luna="2026-11")))
    t = jurnal("turism")
    assert [(n["id"], Decimal(n["cost"]), Decimal(n["marja_neta"]), Decimal(n["tva"])) for n in t["note"]] == [(nota, 1300, 100, 21)]
    assert jurnal("secondhand")["note"] == []


def test_AC1009_jurnale_istorice_articol_intreg_si_nota_neschimbata(caz):
    asteptat = {"turism": [], "secondhand": []}
    cazuri = [("Veche Art. 311", "704", "turism"), ("Veche (art. 312)", "707", "secondhand"),
              ("Referința art. 3110", "704", None), ("Referința art. 3129", "707", None)]
    for text, credit, tip in cazuri:
        iid = rows(caz, "INSERT INTO inregistrari(data,descriere,sursa) VALUES ('2026-11-02',%s,'operatiuni') RETURNING id", (text,))[0][0]
        rows(caz, "INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,'4111',%s,100)", (iid, credit))
        if tip:
            asteptat[tip].append((iid, text))
    for tip, intrari in asteptat.items():
        note = ok(req(caz, "GET", "jurnal-marja", params=dict(luna="2026-11", tip=tip)))["note"]
        assert [(n["id"], n["descriere"]) for n in note] == intrari


def test_AC1011_adresa_facturii_emise_ramane_cea_de_la_emitere(caz):
    fid = ok(emisa(caz, [linie("Servicii dosar", 100)], tert_adresa="Aleea Veche 7"))["factura_id"]
    cid, oras, judet = rows(caz, "SELECT id, oras, judet FROM clienti WHERE cui=%s", ("410001005",))[0]
    for noua in ("Aleea Nouă 2", ""):
        rows(caz, "SELECT 1")
        assert clienti_api.actualizeaza_client(caz["conn"], cid, adresa=noua)["ok"]
        assert rows(caz, "SELECT COALESCE(adresa,''), oras, judet FROM clienti WHERE id=%s", (cid,)) == [(noua, oras, judet)]
        assert ok(req(caz, "GET", f"facturi/{fid}"))["tert_adresa"] == "Aleea Veche 7"
        from io import BytesIO
        from pypdf import PdfReader
        pdf = req(caz, "GET", f"facturi/{fid}/pdf")
        assert pdf.is_success, pdf.text
        assert "Aleea Veche 7" in PdfReader(BytesIO(pdf.content)).pages[0].extract_text()
        xml, _ = efactura_trimitere.genereaza_din_factura(caz["conn"], SCH, fid)
        adresa = ElementTree.fromstring(xml).find(".//{*}AccountingCustomerParty/{*}Party/{*}PostalAddress/{*}StreetName")
        assert adresa is not None and adresa.text == "Aleea Veche 7"


def test_AC984_jurnalul_citeste_descrierile_vechi_si_noi(caz):
    vechi = "Distribuire bacsis salariati (impozit 10% retinut, 462=446)"
    id_vechi = rows(caz, "INSERT INTO inregistrari(data,descriere,sursa) VALUES ('2026-11-03',%s,'operatiuni') RETURNING id", (vechi,))[0][0]
    rows(caz, "INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,'462','446',10)", (id_vechi,))
    ok(req(caz, "POST", "nota-bacsis", dict(fel="distribuire", data="2026-11-20", suma=100, sursa="banca")))
    rezultat = req(caz, "GET", "jurnal", params=dict(an=2026, luna=11))
    assert rezultat.is_success, rezultat.text
    assert vechi in rezultat.text and "Distribuire bacșiș salariați" in rezultat.text


def factura_cu_stoc_respinsa(caz):
    articole, linii = [], []
    for nume in ("Piesă A", "Piesă B"):
        art = rows(caz, "INSERT INTO articole(denumire,um) VALUES (%s,'buc') RETURNING id", (nume,))[0][0]
        rows(caz, """INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document)
                     VALUES (%s,'2026-11-01','intrare',10,10,100,'Primire')""", (art,))
        articole.append(art)
        linii.append(linie(nume, 30, 2, articol_id=art, cont_venit="707"))
    uid, cab = rows(caz, "SELECT id,accounting_firm_id FROM public.users WHERE email='zt_a1@invalid'")[0]
    rows(caz, "SELECT set_config('iconta.utilizator',%s,true)", (str(uid),))
    fid = ok(emisa(caz, linii, zi="2026-11-05", pleaca_marfa=True))["factura_id"]
    rows(caz, "SELECT 1")
    coada = coada_api.pune_notele_in_coada(caz["conn"], cab, caz["tid"], uid)
    if not coada:
        coada = [{"coada_id": n} for n, in rows(caz, "SELECT id FROM public.declaratii_coada WHERE tenant_id=%s AND fel='nota' ORDER BY id LIMIT 1", (caz["tid"],))]
    assert len(coada) == 1, (coada, rows(caz, "SELECT id,status,creat_de_id FROM inregistrari"))
    assert coada_api.respinge(caz["conn"], coada[0]["coada_id"], "Verificator", "Reluați documentul",
                              cabinet_id_apelant=cab, schema_nota=SCH)["ok"]
    return fid, articole


def test_AC1007_refacere_stoc_atomic_si_reincercare(caz, monkeypatch):
    fid, articole = factura_cu_stoc_respinsa(caz)
    epuizare = rows(caz, """INSERT INTO miscari_stoc(articol_id,data,tip,cantitate,pret_unitar,valoare,document)
                        VALUES (%s,'2026-11-04','iesire',10,10,100,'Altă livrare') RETURNING id""", (articole[1],))[0][0]
    def dovezi():
        return rows(caz, """SELECT array(SELECT id FROM inregistrari ORDER BY id),
                                array(SELECT id FROM miscari_stoc ORDER BY id)""")
    inainte = dovezi()
    # Restul fixturei este o tranzacție reversibilă. Fiecare rollback al rutei
    # revine la starea cererii, păstrând firma de test, ca pe o conexiune proprie.
    rows(caz, "SAVEPOINT cerere")
    monkeypatch.setattr(_ConnProxy, "rollback", lambda self: self.cursor().execute("ROLLBACK TO SAVEPOINT cerere"))
    ruta = f"facturi/{fid}/contabilizeaza"
    refuz = req(caz, "POST", ruta, params=dict(confirma=True))
    assert refuz.status_code == 422 and "Piesă B" in refuz.text, refuz.text
    assert dovezi() == inainte
    rows(caz, "DELETE FROM miscari_stoc WHERE id=%s", (epuizare,))
    rows(caz, "SAVEPOINT cerere")
    rez = ok(req(caz, "POST", ruta, params=dict(confirma=True)))
    assert len(rez["stoc"]["descarcate"]) == 2
    dupa = dovezi()
    req(caz, "POST", ruta, params=dict(confirma=True))
    assert dovezi() == dupa


def test_AC1009_regim_normal_si_comisionul_nu_sunt_vanzari_in_regim_de_marja(caz):
    comun = dict(data="2026-11-03", calitate_client="PJ", descriere="Dosar de comparație (art. 311 și art. 312)")
    for regim, date in [("normal", dict(optiune_normal=True, componente=[dict(baza=100, cota=21)])),
                        ("intermediar", dict(intermediar=True, comision=100, cota=21))]:
        r = ok(req(caz, "POST", "vanzare-marja-turism", dict(comun, **date)))
        assert r["regim"] == regim
    for tip in ("turism", "secondhand"):
        assert not ok(req(caz, "GET", "jurnal-marja", params=dict(luna="2026-11", tip=tip)))["note"]
    assert rows(caz, "SELECT COUNT(DISTINCT document_ref),COUNT(*) FROM inregistrari") == [(2, 2)]
