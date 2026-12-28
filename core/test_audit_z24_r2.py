"""Probe suplimentare Z24 r2. Fără furnizori externi."""
from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from core import bilant, erori, livrare_email as email, uc_tenants as uc
from core.test_regresii_17_5_Z5 import firma_z5  # noqa: F401
from core.test_regresii_17_5_Z24 import _nota, _asociat


@pytest.mark.parametrize("status", [-1, 200, 202, 504])
def test_AC1024_ambiguu(monkeypatch, status):
    apeluri, scris = [], []
    monkeypatch.setattr(email, "cheie", lambda n: "k")
    monkeypatch.setattr(email, "inscrie", lambda *a: 1)
    monkeypatch.setattr(email, "semnal", lambda *a: None)
    monkeypatch.setattr(email, "noteaza", lambda *a: scris.append(a))
    monkeypatch.setattr(email, "_apel", lambda n, *a: (apeluri.append(n) or status, {}))
    assert not email.trimite({}, fara_urmarire=True)
    assert apeluri == ["resend"] and scris == [(1, "resend", "incert", None)]


def test_AC1024_502_trece_pe_rezerva(monkeypatch):
    apeluri = []
    monkeypatch.setattr(email, "cheie", lambda n: "k")
    monkeypatch.setattr(email, "inscrie", lambda *a: 1)
    monkeypatch.setattr(email, "semnal", lambda *a: None)
    monkeypatch.setattr(email, "noteaza", lambda *a: None)
    monkeypatch.setattr(email, "_apel", lambda n, *a: (apeluri.append(n) or (502 if n == "resend" else 201), {"messageId": "m"}))
    assert email.trimite({}, fara_urmarire=True) and apeluri == ["resend", "brevo"]


def test_AC426_2_discountul_singur_nu_e_datorie(firma_z5):
    conn, schema = firma_z5
    zi = date(2026, 12, 27)
    with conn.cursor() as c:
        _asociat(c)
        _nota(c, zi, [("5121", "1012", 6000), ("169", "5121", 100)])
    # [17.5-Z24, C504] nodul n-avea nicio aserțiune (poarta: «invalid»); se judecă rezultatul: partajul se generează, capitalul trece la asociat
    # [17.5-T] actualizat la C504 (Z24 C2 919d67b2), readus după cod_17_5_Z25.patch, care scosese aserțiunile [17.5-Z25, C508]
    r, info = uc._partaj_lichidare(conn, schema, zi)
    assert ("1012", "456", 6000) in [(str(d), cr, s) for d, cr, s, *_ in r["linii"]]
    assert info["impozit"] in ("0", "0.00")


@pytest.mark.parametrize("cont", ["1061", "1171", "121"])
def test_AC426_2_fara_capital(firma_z5, cont):
    conn, schema = firma_z5
    zi = date(2026, 12, 27)
    with conn.cursor() as c:
        _asociat(c)
        _nota(c, zi, [("5121", cont, 100)])
        _nota(c, zi, [(cont, "456", 100)], "ciorna")
    with pytest.raises(erori.DateInvalide, match="deja o notă"):
        uc._partaj_lichidare(conn, schema, zi)


@pytest.mark.parametrize("debit,credit,motiv", [("169", "462", "creditorilor"), ("5121", "581", "581")])
def test_AC426_2_refuz_controlat(firma_z5, debit, credit, motiv):
    conn, schema = firma_z5
    zi = date(2026, 12, 27)
    with conn.cursor() as c:
        _asociat(c)
        _nota(c, zi, [("5121", "1012", 6000), (debit, credit, 100)])
    with pytest.raises(erori.DateInvalide, match=motiv):
        uc._partaj_lichidare(conn, schema, zi)


@pytest.mark.parametrize("cont", "161 162 166 167 168 269 401 403 404 405 408 419 421 423 424 426 427 4281 431 436 437 4381 441 4423 4428 444 446 447 4481 451 453 455 456 457 4581 462 4661 467 473 509 5186 519".split())
def test_AC426_2_f10(cont):
    f = bilant.f10_din_balanta({cont: (0, 100)}, rotunjit=False)
    assert f[13] + f[16] == 100


@pytest.mark.parametrize("fel", ["bon", "decont", "import"])
def test_AC1026_data_documentului(monkeypatch, fel):
    from core import factura_primita_dublura as fp
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.fetchone.return_value = (None, None)
    monkeypatch.setattr(uc.db, "get_conn", lambda: nullcontext(conn))
    monkeypatch.setattr(uc.auth_api, "schema_tenant", lambda *a: "proba")
    monkeypatch.setattr(uc._uc_comun, "_cere_luna_deschisa", lambda *a: None)
    monkeypatch.setattr(uc._uc_comun, "_preincalzeste_cursul", lambda *a: None)
    monkeypatch.setattr(uc, "_salariat_decont", lambda *a: {})
    monkeypatch.setattr(uc.repo_casa, "tipul_bonului", lambda *a: ("bon",))
    monkeypatch.setattr(fp, "dubluri_bon", lambda *a: ([], []))
    zi = "2026-03-01"
    ctx = {"uid": 1}

    class Citit(Exception):
        pass

    def profil(cur, schema, la_data=None):
        assert la_data == zi
        if fel != "bon":
            raise Citit()
        return (False,)

    monkeypatch.setattr(uc.repo_firma_profil, "platitor_tva", profil)
    if fel == "bon":
        monkeypatch.setattr(uc.repo_contabilitate, "nota_bon_ciorna", lambda *a: (1,))
        monkeypatch.setattr(uc.repo_casa, "aproba_bonul", lambda *a: None)
        linii = []
        monkeypatch.setattr(uc.repo_contabilitate, "adauga_linie_credit_casa", lambda *a: linii.append(a[-2:]))
        b = SimpleNamespace(data=zi, comerciant="A", tva=21, total=121, linii=[SimpleNamespace(cont="6022", valoare=121)])
        assert uc.bon_aproba(1, 1, b, ctx)["tva_dedus"] == 0
        assert linii == [("6022", 121)]
    else:
        with pytest.raises(Citit):
            if fel == "import":
                uc.import_extracomunitar(1, {"data": zi}, ctx)
            else:
                uc.nota_decont_deplasare(1, dict(data=zi, fel=fel, diurna=1, sursa="casa"), ctx)


@pytest.mark.parametrize("platitor", [False, True])
def test_AC1026_software(monkeypatch, platitor):
    from core import facturi_api, mf_note, tva_incasare
    from core import anaf_api
    monkeypatch.setattr(anaf_api, "platitor_tva_freeze", lambda *a, **k: True)
    conn = MagicMock()
    monkeypatch.setattr(uc.db, "get_conn", lambda: nullcontext(conn))
    monkeypatch.setattr(uc.auth_api, "schema_tenant", lambda *a: "proba")
    monkeypatch.setattr(uc._uc_comun, "_cere_luna_deschisa", lambda *a: None)
    monkeypatch.setattr(uc._uc_comun, "cu_eticheta", lambda s, r: r)
    monkeypatch.setattr(uc.repo_firma_profil, "platitor_tva", lambda c, s, zi: (platitor,))
    activ, factura, linii = [], [], []
    monkeypatch.setattr(uc.repo_mijloace_fixe, "adauga", lambda *a: activ.append(a[6]) or (7,))
    monkeypatch.setattr(uc.repo_mijloace_fixe, "in_asteptarea_validarii", lambda *a: None)
    monkeypatch.setattr(uc.tranzactie, "fixeaza_schema", lambda *a: None)
    monkeypatch.setattr(facturi_api, "creeaza_factura", lambda c, **k: factura.extend(k["linii"]) or {"factura_id": 8})
    monkeypatch.setattr(uc.repo_contabilitate, "nota_facturi_cu_factura", lambda *a: (9,))
    monkeypatch.setattr(mf_note, "leaga", lambda *a: None)
    monkeypatch.setattr(mf_note, "adauga_linie", lambda *a: linii.append(a[3:6]))
    monkeypatch.setattr(uc.repo_contabilitate, "adauga_linie", lambda *a: linii.append(a[3:6]))
    monkeypatch.setattr(tva_incasare, "regim", lambda *a: "normal")
    uc.achizitie_necorporala(1, dict(data="2026-03-01", tip="software", cod="P", denumire="P",
                                     valoare=100, cota=21, numar="1", furnizor_cui="403008000"), {"uid": 1})
    assert activ == [100 if platitor else 121]
    assert factura[0]["pret_unitar"] == "100"
    assert linii == ([("208", "404", 100), ("4426", "404", 21)] if platitor else [("208", "404", 121)])


@pytest.mark.parametrize("op", ["minus", "perisabilitati", "aic"])
def test_AC1026_stoc_si_aic(monkeypatch, op):
    from core import intracomunitar
    conn = MagicMock()
    monkeypatch.setattr(uc.db, "get_conn", lambda: nullcontext(conn))
    monkeypatch.setattr(uc.auth_api, "schema_tenant", lambda *a: "proba")
    monkeypatch.setattr(uc._uc_comun, "_cere_luna_deschisa", lambda *a: None)
    monkeypatch.setattr(uc._cv, "cere_cont", lambda *a: "371")
    zile = []
    monkeypatch.setattr(uc.repo_firma_profil, "platitor_tva", lambda c, s, zi=None: zile.append(zi) or (False,))
    corp = dict(data="2026-03-20", cota=21, valoare=100, operatie=op, lipsa_dovedita=False,
                valoare_intrari=100, procent_limita=1, pierdere_constatata=10)
    if op == "aic":
        class Stop(Exception):
            pass

        def note(cont, val, tva, platitor):
            assert not platitor
            raise Stop()

        monkeypatch.setattr(intracomunitar, "note_taxare_inversa", note)
        with pytest.raises(Stop):
            uc.achizitie_ic(1, dict(corp, numar="1", tip="bunuri", cod_tva_furnizor="FR40303265045",
                                    data_faptului_generator="2026-02-01"), {"uid": 1})
        assert zile == ["2026-03-15"]
    else:
        f = uc.nota_inventariere if op == "minus" else uc.nota_perisabilitati
        scrise = []
        monkeypatch.setattr(uc._uc_comun, "cu_eticheta", lambda s, r: r)
        monkeypatch.setattr(uc.repo_contabilitate, "nota_operatiune_ciorna", lambda *a: (5,))
        monkeypatch.setattr(uc.repo_contabilitate, "adauga_linie", lambda *a: scrise.append(a[3:6]))
        r = f(1, corp, {"uid": 1})
        assert zile == [corp["data"]] and scrise and all(x[1] == "371" for x in scrise), scrise
        assert r.get("ajustare_tva", "0.00") == "0.00"
        monkeypatch.setattr(uc.repo_firma_profil, "platitor_tva", lambda *a: (True,))
        scrise.clear()
        f(1, corp, {"uid": 1})
        assert ("635", "4426") in [x[:2] for x in scrise], scrise


def test_AC926_1_motiv(monkeypatch):
    from core import hotarare_dividende as hd
    monkeypatch.setattr(hd, "profil_firma", lambda *a: {"forma_juridica": "SA", "tip_firma": "sa"})
    monkeypatch.setattr(hd, "ultima_hotarare", lambda *a: None)
    rezultat = hd.rezumat_cabinet(None, "proba", date(2026, 12, 27))
    assert rezultat["motiv"] == "hotărârea se generează numai pentru SRL"


@pytest.mark.parametrize("metoda", ["get", "put", "del"])
def test_AC1002_1_apartenenta(monkeypatch, metoda):
    import main
    from fastapi import HTTPException
    from core import uc_comun, ciorne_formular
    monkeypatch.setattr(uc.db, "get_conn", lambda: nullcontext(None))
    monkeypatch.setattr(uc_comun.auth_api, "tenantii_userului", lambda conn, uid: [{"id": 1}])
    for nume in ("ciorna_citeste", "ciorna_scrie", "ciorna_sterge"):
        monkeypatch.setattr(ciorne_formular, nume, lambda *a: pytest.fail("Acces înainte de autorizare"))
    with pytest.raises(HTTPException) as ex:
        getattr(main, "portal_ciorna_" + metoda)(tenant_id=2, ctx={"uid": 7, "rol": "client"})
    assert ex.value.status_code == 404
