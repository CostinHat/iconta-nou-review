"""17.5-K54 · probele E / C ale declarațiilor, prin rutele ecranului (aceleași cereri ca butoanele «Verifică» / selectorul): AC459 (exercițiu
anterior înființării: refuz, fără XML, fără rând în coadă), AC441 (D394 T3/2026 pe F2: trimestrul), AC442 (D300 T3/2026 pe F2: intervalul
01.07.2026 – 30.09.2026), AC451 d) (D177 la PFA: «nu se datorează», cu temeiul). Modul în afara plasei; rezultatele se scriu în E2E_CAPTURI.
"""
import json
import os

from conftest import sql
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import home

SEF = "dovada.71507@sesiuneab.test"
F2 = "F2 Profit Amortizare SRL"


def _captura(nume, date):
    d = os.environ.get("E2E_CAPTURI")
    if d:
        with open(os.path.join(d, nume + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(date, ensure_ascii=False, default=str) + "\n")


def _api(pg, metoda, url, corp=None):
    return pg.evaluate("""([m, u, c]) => fetch(u, {method: m, headers: {'Content-Type': 'application/json', Authorization: 'Bearer ' +
                          sessionStorage.getItem('iconta_token')}, body: c === null ? undefined : JSON.stringify(c)})
                          .then(async r => [r.status, await r.text()])""", [metoda, url, corp])


def _firma(nume_incepe):
    r = sql("SELECT id, schema_name FROM public.tenants WHERE nume LIKE %s ORDER BY id LIMIT 1", (nume_incepe + "%",))
    assert r, nume_incepe
    return r[0]


def test_ac459_exercitiul_anterior_infiintarii_refuzat_fara_rand_in_coada(browser):
    tid, s = _firma("F2 ")
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(30000)
        home(pg)
        coada = sql("SELECT count(*) FROM public.declaratii_coada WHERE tenant_id = %s", (tid,))[0][0]
        st, txt = _api(pg, "POST", "/declaratii/d101/valideaza", {"tenant_id": tid, "an": 2025})
        _captura("AC459-d101-2025", {"status": st, "raspuns": txt[:600]})
        assert st >= 400 and "înființ" in txt, (st, txt[:300])
        assert sql("SELECT count(*) FROM public.declaratii_coada WHERE tenant_id = %s", (tid,))[0][0] == coada


def test_ac441_ac442_trimestrul_f2_pe_ecran(browser):
    tid, s = _firma("F2 ")
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(60000)
        home(pg)
        st, txt = _api(pg, "POST", "/declaratii/d394", {"tenant_id": tid, "an": 2026, "trim": 3})
        _captura("AC441-d394-T3", {"status": st, "raspuns": txt[:1500]})
        assert st == 200, (st, txt[:300])
        assert "T3/2026" in txt and "D394 09/2026" not in txt, txt[:600]
        st, txt = _api(pg, "POST", "/declaratii/d300", {"tenant_id": tid, "an": 2026, "trim": 3})
        _captura("AC442-d300-T3", {"status": st, "raspuns": txt[:3000]})
        assert st == 200, (st, txt[:300])
        assert "01.07.2026 – 30.09.2026" in txt and "2026-10-01" not in txt, txt[:600]


def test_ac451_d177_la_pfa_nu_se_datoreaza_cu_temei(browser):
    tid, s = _firma("F4 ")
    with sesiune_izolata(browser, SEF, 1366, 768) as c, c.new_page() as pg:
        pg.set_default_timeout(30000)
        home(pg)
        st, txt = _api(pg, "GET", "/declaratii/tipuri?tenant_id=%d" % tid)
        assert st == 200, (st, txt[:300])
        neap = json.loads(txt).get("neaplicabile") or {}
        _captura("AC451d-d177-pfa", {"d177": neap.get("d177")})
        assert "OPANAF 3562/2024" in (neap.get("d177") or ""), neap.get("d177")
