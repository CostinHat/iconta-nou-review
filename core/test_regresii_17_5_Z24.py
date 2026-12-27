"""Regresii 17.5-Z24: defectele găsite la retestul din 25 și 27.12.2026. Fiecare nod folosește regulile și serviciile din produs."""
import re
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from core import erori, facturi_api, livrare_email, uc_tenants
from core.test_regresii_17_5_Z5 import firma_z5  # noqa: F401 — aceeași schemă de probă, retrasă la final

RAD = Path(__file__).resolve().parents[1]


def _nota(c, zi, linii, status="validata"):
    c.execute("INSERT INTO inregistrari(data,descriere,sursa,status) VALUES (%s,'probă','operatiuni',%s) RETURNING id", (zi, status))
    iid = c.fetchone()[0]
    for d, cr, s in linii:
        c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES (%s,%s,%s,%s)", (iid, d, cr, s))
    return iid


def _asociat(c):
    c.execute("INSERT INTO asociati(nume,cnp,cota) VALUES ('Asociat Probă','1800101400016',100)")


def test_AC426_2_datoriile_opresc_partajul(firma_z5):
    conn, schema = firma_z5
    zi = date(2026, 12, 27)
    with conn.cursor() as c:
        _asociat(c)
        _nota(c, "2026-10-01", [("5121", "1012", 6000), ("5121", "1171", 4000), ("5121", "462", 2000)])
    with pytest.raises(erori.DateInvalide, match="art. 256"):
        uc_tenants._partaj_lichidare(conn, schema, zi)
    with conn.cursor() as c:
        _nota(c, "2026-12-20", [("462", "5121", 2000)])
    r, info = uc_tenants._partaj_lichidare(conn, schema, zi)
    assert (Decimal(info["impozit"]), Decimal(info["net_asociat"])) == (400, 9600)
    with conn.cursor() as c:
        _nota(c, zi, [x[:3] for x in r["linii"]], "ciorna")
    with pytest.raises(erori.DateInvalide, match="deja o notă de partaj"):
        uc_tenants._partaj_lichidare(conn, schema, zi)


@pytest.mark.parametrize("platitor,asteptat", [(True, {"303": 4000, "4426": 840}), (False, {"303": 4840})])
def test_AC1026_tva_in_cost_la_neplatitor(firma_z5, platitor, asteptat):
    from core import obiecte_inventar as oi
    conn, schema = firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO firma_profil(id,nume,cui,tip_firma,platitor_tva) VALUES (1,'P','403008000','srl',%s) "
                  "ON CONFLICT (id) DO UPDATE SET platitor_tva=EXCLUDED.platitor_tva", (platitor,))
        linii = uc_tenants._tva_nerecuperabila(c, schema, "2026-12-27", oi.nota_achizitie(4000, 21)["linii"])
    assert {d: s for d, _c, s in linii} == asteptat and {c for _d, c, _s in linii} == {"401"}


@pytest.mark.parametrize("platitor,refuz", [(True, False), (False, True)])
def test_AC1026_nota_si_pragul_prin_use_case(firma_z5, monkeypatch, platitor, refuz):
    """4.999 lei fără TVA: la plătitor e obiect de inventar; la neplătitor costul e 6.048,79 lei, peste pragul de 5.000."""
    conn, schema = firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO firma_profil(id,nume,cui,tip_firma,platitor_tva) VALUES (1,'P','403008000','srl',%s) "
                  "ON CONFLICT (id) DO UPDATE SET platitor_tva=EXCLUDED.platitor_tva", (platitor,))

    class Conn:
        def __getattr__(self, n): return getattr(conn, n)
        def commit(self): pass

    @contextmanager
    def deschide(*a, **k): yield Conn()
    monkeypatch.setattr(uc_tenants.db, "get_conn", deschide)
    monkeypatch.setattr(uc_tenants.auth_api, "schema_tenant", lambda *a: schema)
    corp = dict(operatie="achizitie", data="2026-12-27", denumire="Laptop", numar="OI-1", durata_sub_1_an=False,
                furnizor_cui="14399840", furnizor_nume="DANTE INTERNATIONAL SA", valoare="4999", cota="21")
    if refuz:
        with pytest.raises(erori.DateInvalide):
            uc_tenants.nota_obiect_inventar(1, corp, {"uid": 1})
        corp["valoare"] = "4000"
    uc_tenants.nota_obiect_inventar(1, corp, {"uid": 1})
    with conn.cursor() as c:
        c.execute("SELECT cont_debit, suma FROM inregistrari_linii ORDER BY id")
        assert c.fetchall() == ([("303", Decimal("4840.00"))] if refuz else [("303", Decimal("4999.00")), ("4426", Decimal("1049.79"))])


@pytest.mark.parametrize("tip,text", [("MANUAL", "importată din XML"), ("FACTURA PRIMITA", "mesajul ANAF")])
def test_AC913_1_sursa_adevarata(firma_z5, tip, text):
    conn, _ = firma_z5
    with conn.cursor() as c:
        c.execute("INSERT INTO facturi(numar,data_emitere,directie,status) VALUES ('RTK55-001','2026-11-20','primita','importata') RETURNING id")
        fid = c.fetchone()[0]
        c.execute("INSERT INTO efactura_primite(id_mesaj_anaf,cif_emitent,cif_beneficiar,tip,xml_brut,xml_sha256,status,factura_id) "
                  "VALUES (%s,'14399840','401002001',%s,'<Invoice/>','x','ciorna',%s)", ("manual-1" if tip == "MANUAL" else "4711", tip, fid))
    assert text in facturi_api.detalii_factura(conn, fid)["motiv_legatura_stergere"]
    from core import contare_facturi
    with pytest.raises(contare_facturi.RefuzContare, match="XML" if tip == "MANUAL" else "SPV"):
        facturi_api.sterge_factura(conn, fid)


@pytest.mark.parametrize("raspuns,ordine,rezultat", [
    ({"resend": ("acceptat", "r1")}, ["resend"], True),
    ({"resend": ("refuz_furnizor", None), "brevo": ("acceptat", "b1")}, ["resend", "brevo"], True),
    ({"resend": ("incert", None)}, ["resend"], False)])
def test_AC1024_linkul_de_acces_pleaca_fara_urmarire(monkeypatch, raspuns, ordine, rezultat):
    chemate, scris = [], []
    monkeypatch.setattr(livrare_email, "cheie", lambda n: "k")
    monkeypatch.setattr(livrare_email, "inscrie", lambda *a: 7)
    monkeypatch.setattr(livrare_email, "noteaza", lambda *a: scris.append(a))
    monkeypatch.setattr(livrare_email, "semnal", lambda *a: None)
    monkeypatch.setattr(livrare_email, "incident", lambda *a: None)
    monkeypatch.setattr(livrare_email, "emite", lambda n, corp: (chemate.append(n), raspuns[n])[1])
    assert livrare_email.trimite({}, fara_urmarire=True) is rezultat
    assert chemate == ordine and scris[0][1] == ordine[-1]


def test_AC1024_toate_mesajele_cu_link_de_acces():
    import re
    for f, n in (("uc_auth", 2), ("uc_public", 2), ("uc_asistenti", 1), ("uc_portal", 2), ("uc_tenants", 1)):
        assert len(re.findall("fara_urmarire=True", (RAD / "core" / (f + ".py")).read_text())) == n, f


def test_AC926_1_fara_termen_intern():
    for f in ("hotarare_dividende", "consultanta_fiscala"):
        assert "afara v1" not in (RAD / "core" / (f + ".py")).read_text().split('out["motiv"]', 1)[-1].replace("sunt în afara v1", "")


def test_AC1002_1_ciorna_portalului_cere_client():
    import main
    rute = {(r.path, m): r for r in main.app.routes for m in getattr(r, "methods", None) or ()}
    for m in ("GET", "PUT", "DELETE"):
        r = rute[("/portal/{tenant_id}/ciorne-formular/factura", m)]
        assert main.cere_client in [d.call for d in r.dependant.dependencies]


# ── AC948.1 / AC1028: textele cu o singură lună; D406 Active fără active ─────────────────────────────────────
@pytest.mark.parametrize("de_la,text", [(7, "veniturile lunilor iulie, august din"), (8, "veniturile lunii august din")])
def test_AC948_1_luna_la_singular(de_la, text):
    import datetime
    from core import rulaje_preluate as rp
    from core.erori import RefuzGenerare
    lipsa = {"de_la": datetime.date(2026, de_la, 1), "pana_la": datetime.date(2026, 8, 31), "ref": datetime.date(2026, 8, 31)}
    with pytest.raises(RefuzGenerare, match=text):
        rp.venituri_din_evidenta_veche(lipsa, None, "Trimestrul")
    with pytest.raises(RefuzGenerare, match="numai pentru lun"):
        rp.venituri_din_evidenta_veche(lipsa, {"document": "b", "luni": {"9": 1}}, "Trimestrul")


def test_AC1028_d406_active_fara_active_se_refuza(monkeypatch):
    import contextlib
    from core import erori, repo_mijloace_fixe, uc_declaratii as uc

    class _C:
        description = [("id",)]
        def cursor(self): return self
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(uc.db, "get_conn", lambda *a: contextlib.nullcontext(_C()))
    monkeypatch.setattr(uc.auth_api, "schema_tenant", lambda *a: "tenant_001")
    monkeypatch.setattr(uc, "_profil_d406", lambda c: {})
    monkeypatch.setattr(repo_mijloace_fixe, "active_pentru_d406", lambda *a: [])
    with pytest.raises(erori.DateInvalide, match="nimic de raportat"):
        uc.d406_active_anual(1, {"an": 2026}, {"uid": 1})


def test_AC947_1_ajutor_si_AC452_2_borderou():
    n = (RAD / "static/js/navigator.js").read_text(encoding="utf-8")
    assert '["NIR-urile lunii", "F088"]' in n and '["Articole de verificat", "F089"]' in n
    assert 'Configurare magazin ${semnAjutor("F102")}' in (RAD / "static/js/ecrane/woo_ecran.js").read_text(encoding="utf-8")
    assert "Borderoul nu se șterge: se stornează din" in (RAD / "static/js/ecrane/facturi_ecran.js").read_text(encoding="utf-8")


def test_AC1029_ciornele_din_aceeasi_zi_se_scriu_o_data(monkeypatch):
    from core import eticheta_nota as en, ops_sold
    monkeypatch.setattr(en, "note", lambda c, s, ids: [(i, "din 20.12.2026" if i < 4 else "din 22.12.2026") for i in ids])
    assert en.lista(None, "", [1, 2, 3, 4]) == "din 20.12.2026 (3 note), din 22.12.2026"
    monkeypatch.setattr(ops_sold, "disponibil", lambda *a: (Decimal(0), Decimal(0), {"sting": [], "creeaza": [(i, Decimal(1)) for i in ids]}))
    for ids, text in (([1], "încă în ciorna din 20.12.2026: valideaz-o"), ([1, 2, 4], "încă în ciornele din 20.12.2026 (2 note), din 22.12.2026: validează-le")):
        with pytest.raises(erori.DateInvalide, match=re.escape(text)):
            ops_sold.cere_sold(None, "", "4315", date(2026, 12, 23), 900, "creditor", "Plata")


def test_AC1013_1_avansul_ales_nu_spune_ca_depaseste_facturile(monkeypatch):
    from core import casa_api
    monkeypatch.setattr(casa_api, "facturi_partener", lambda *a: [{"sold": "19093.34"}])
    monkeypatch.setattr(casa_api, "niruri_neplatite", lambda *a: [])
    op = {"categorie": "incasare_client", "suma": "121", "cui": "403008027", "data": date(2026, 12, 27)}
    m = casa_api.semnale(None, "", dict(op, avans=True))["avans"]["mesaj"]
    assert m.startswith("121,00 lei sunt avans de la client") and "depășesc" not in m, m
    assert "depășesc facturile deschise" in casa_api.semnale(None, "", dict(op, suma="20000"))["avans"]["mesaj"]
