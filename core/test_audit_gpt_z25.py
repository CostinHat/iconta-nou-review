"""Teste pe clusterul temporar exclusiv al facturării."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal as D
import psycopg2
import pytest
from core import rip_api as rip, facturare_cabinete as F
from core.test_facturare_cabinete import c, cab, q, emisa, fact, Z, dsn  # noqa: F401


@pytest.mark.parametrize("altul", [True, False])
def test_rest(c, altul):
    i, j = cab(c), cab(c)
    a = emisa(c, i)
    b = fact(c, j)[0]["id"]
    from core.test_facturare_cabinete import emitent
    F.emite(c, b, 1, emitent, Z)
    F.inregistreaza_plata(c, 1, 1, Z, D(100), "X", "")
    pid = q(c, "SELECT id FROM plati_cabinet")[0]["id"]
    F.lamureste_plata(c, pid, i, {a: 40}, 1)
    with pytest.raises(F.Refuz):
        if altul:
            F.lamureste_plata(c, pid, j, {b: 60}, 1)
        else:
            F.lamureste_plata(c, pid, i, {str(a): 30, "0"+str(a): 30}, 1)
    F.lamureste_plata(c, pid, i, {a: 60}, 1)
    assert [fact(c, k)[0]["incasat"] for k in (i, j)] == [100, 0]


def test_gratuit_tarif(c):
    i = cab(c)
    F.acorda_gratuitate(c, i, Z, date(2027,3,15), True, "Test", 1)
    F.tarif_propriu(c, i, [[None,"7"]], date(2027,5,1), 1)
    for m in range(1,6):
        F.pregateste(c, date(2027,m,1))
    assert [(r["luna"].month,r["total"]) for r in fact(c,i)] == [(4,100),(5,70)]


@pytest.mark.parametrize("prima", ["inchidere","scriere"])
def test_concurenta(c, prima):
    q(c, """INSERT INTO tenants(schema_name) VALUES ('public');
        CREATE TABLE rip_inchideri(tenant_id int, an int, luna int, stare text, utilizator_id int, motiv text, nr_eveniment serial);
        CREATE TABLE rip_operatiuni(id serial, data_operatiune date, tip text, document_tip text, document_numar text,
        document_data date, explicatie text, suma numeric, valuta text, suma_valuta numeric, curs_valutar numeric,
        metoda text, categorie text, deductibilitate text, status text, creat_de int)""")
    c.commit()
    def inchidere(k):
        return rip.inchide_luna(k, "public", 2026, 10, 1)
    def scriere(k):
        return rip.adauga(k, "public", dict(data_operatiune="2026-10-10", tip="incasare", categorie="activitate",
                                             suma=200, metoda="banca", explicatie="Test"))
    f,g = (inchidere,scriere) if prima=="inchidere" else (scriere,inchidere)
    assert "eroare" not in f(c)
    def secund():
        k = psycopg2.connect(dsn())
        try:
            with k:
                q(k, "SET LOCAL statement_timeout = '5s'")
                return g(k)
        finally:
            k.close()
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(secund)
        try:
            future.result(timeout=0.4)
        except TimeoutError:
            pass
        finally:
            c.commit()
        assert "eroare" in future.result(timeout=6)
    assert q(c,"SELECT count(*) n FROM rip_inchideri CROSS JOIN rip_operatiuni")[0]["n"] == 0


@pytest.mark.parametrize("tva", [True, False])
@pytest.mark.parametrize("mod", ["ok", "absent", "alta_luna", "incomplet", "curs", "depășire"])
def test_documente(c, monkeypatch, tva, mod):
    from types import SimpleNamespace
    from core import d392 as d, facturi_api as fa, vector_fiscal_perioade as vf
    def fix(m, n, v):
        monkeypatch.setattr(m, n, lambda *args: v)
    monkeypatch.setattr(d._repo, "select_firma_profil", lambda cur: cur.execute("SELECT false AS platitor_tva"))
    fix(vf, "intervale_tva", [(date(2026,1,1),None)] if tva else [])
    fix(d._repo, "select_facturi", [dict(tert_cui="1",tert_platitor_tva=True,directie="emisa")])
    fix(d._d4, "clasifica_partener", (d._d4.P_TVA_RO, "1"))
    fix(d._sl, "antet_lei", (D(121),D(21)))
    fix(fa, "cifra_afaceri_scutire", D(100))
    fix(fa, "cifra_afaceri_preluata", None)
    z = dict(data=date(2026,2 if mod=="alta_luna" else 1,1),numar="Z1",
             cote=[] if mod=="incomplet" else [(21,50 if mod=="depășire" else 150,D("31.50"))])
    fix(d._d4, "_pull_rapoarte_z", [] if mod=="absent" else [z])
    fix(d._d4, "_pull_facturi_din_bon", [dict(data=date(2026,1,1),numar="F1",bon="1",fara_curs=mod=="curs",
                                              cote={21:(D(100),D(21))})])
    fix(d._repo, "select_chitante_fara_factura", [dict(suma="12.10",cota_tva=21),dict(suma=500,cota_tva=None)])
    if mod != "ok":
        with pytest.raises(ValueError,match="D392"):
            d.pull(c,"public",SimpleNamespace(an=2026))
        return
    r = d.pull(c,"public",SimpleNamespace(an=2026))
    tip, s, _ = d.calcul_d392(r,{})
    assert tip == ("A" if tva else "B")
    assert (s["val1_L"],s["val2_L"],s["cifra_afaceri"]) == (100,60,160)


from core.test_notificari_canal import baza, _sql, _D  # noqa: E402,F401


@pytest.mark.parametrize("baza_z,refuz", [("99.99", False), ("99.01", False), ("99.00", True)])
def test_d392_rotunjirea_de_sub_un_leu_nu_opreste_declaratia(c, monkeypatch, baza_z, refuz):
    from types import SimpleNamespace
    from core import d392 as d, facturi_api as fa, vector_fiscal_perioade as vf
    def fix(m, n, v):
        monkeypatch.setattr(m, n, lambda *args: v)
    monkeypatch.setattr(d._repo, "select_firma_profil", lambda cur: cur.execute("SELECT false AS platitor_tva"))
    for m, n in ((vf, "intervale_tva"), (d._repo, "select_facturi"), (d._repo, "select_chitante_fara_factura")):
        fix(m, n, [])
    fix(fa, "cifra_afaceri_scutire", D(0))
    fix(fa, "cifra_afaceri_preluata", None)
    fix(d._d4, "_pull_rapoarte_z", [dict(data=date(2026, 1, 1), numar="Z1", cote=[(21, D(baza_z), D("21.00"))])])
    fix(d._d4, "_pull_facturi_din_bon", [dict(data=date(2026, 1, 1), numar="F1", bon="1", cote={21: (D(100), D(21))})])
    if refuz:
        with pytest.raises(ValueError, match="D392"):
            d.pull(c, "public", SimpleNamespace(an=2026))
    else:
        assert d.pull(c, "public", SimpleNamespace(an=2026))["documente"]["rapoarte_z"] == 1


def test_expirat(baza, monkeypatch):
    from core import uc_cont_notificari as u
    monkeypatch.setenv("WHATSAPP_TOKEN","simulat")
    ctx = dict(uid=baza["uid"])
    u.telefon_seteaza(_D(telefon="0759638498"),ctx)
    r = u.cere_cod(_D(acord=True),ctx)
    assert r["minute"] == 10
    _sql(baza,"UPDATE telefon_coduri SET creat_la=now()-interval '12 min', expira_la=now()-interval '2 min' WHERE user_id=%s",ctx["uid"])
    assert u.confirma_din_mesaj("+40759638498",r["text"][-6:]) == 0


def test_suport(baza):
    from core import acces_suport as a
    with baza["conn"].cursor() as cur:
        cur.execute(a.DDL)
    uid, firm = baza["uid"], baza["firm"]
    _sql(baza,"UPDATE users SET rol='superadmin', accounting_firm_id=NULL WHERE id=%s",uid)
    sid = _sql(baza,"INSERT INTO acces_suport(cabinet_id,motiv,cerut_de) VALUES (%s,'test',%s) RETURNING id",firm,uid)[0][0]
    assert not a.valabil(sid,firm)
    _sql(baza,"UPDATE acces_suport SET aprobat_de=1, aprobat_la=now(), expira_la=now()+interval '24 hours' WHERE id=%s",sid)
    assert a.valabil(sid,firm)==uid and not a.valabil(sid,firm+1)
    _sql(baza,"UPDATE acces_suport SET inchis_la=now() WHERE id=%s",sid)
    assert not a.valabil(sid,firm)


def test_dividende(monkeypatch):
    from core import uc_tenants as u, bilant_api, eticheta_nota, erori
    monkeypatch.setattr(bilant_api,"sold_la",lambda *a: {"1171": (0,100)})
    monkeypatch.setattr(u.repo_contabilitate,"dividende_nevalidate_din",lambda *a: [dict(id=i,suma=40) for i in (1,2)])
    monkeypatch.setattr(eticheta_nota,"note",lambda *a: [(i,"din 27.12.2026") for i in (1,2)])
    with pytest.raises(erori.DateInvalide) as e:
        u._sursa_profitului(None,"test",date(2026,12,27),D(50))
    m = e.value.detaliu["mesaj"]
    assert "în 2 note nevalidate, din 27.12.2026" in m and m.count("2 note")==1
