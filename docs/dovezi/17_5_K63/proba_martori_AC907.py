"""[17.5-K62, AC907] Proba martorilor (consemnată în dovezi, nu test permanent): «Preia datele ultimului contract»
  m.1 firmă fără niciun CIM: mesajul «nu are încă niciun contract», niciun câmp schimbat, nicio scriere;
  m.2 câmp completat: confirmarea înlocuirii apare; «Renunță» lasă valorile scrise de om și ocupația goală;
  m.3 aceeași confirmare, «Înlocuiește»: normă, ore, brut și ocupația (COR 331302, denumirea vizibilă) din ultimul CIM; date personale goale;
  m.4 zero scrieri ale preluării înainte de «Salvează» (numărul salariaților și ciornele formularului, neschimbate de la tastarea omului).
Rulare: PROBA_BAZA, EMAIL_TEST, mediul de test (ca recepția), PYTHONPATH cu frontend_test/e2e; scrie m.*: TRECE / PICĂ pe stdout."""
import os, sys
from playwright.sync_api import sync_playwright, expect
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, window
from conftest import firma_noua
from contextlib import contextmanager
from core import db

KL1 = "KL1 HDD PERFORMANCE TEST SRL"
rez = {}


def campuri(w):
    return w.locator('input[id^=sn-],select[id^=sn-]').evaluate_all("bs=>Object.fromEntries(bs.map(b=>[b.id,b.value]))")


def numar(schema):
    with db.get_conn(schema) as c, c.cursor() as cur:
        cur.execute("SELECT count(*) FROM salariati"); n = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM public.ciorne_formular WHERE formular LIKE 'salariat%%'"); cf = cur.fetchone()[0]
    return n, cf


with sync_playwright() as pw:
    b = pw.chromium.launch()
    with contextmanager(firma_noua)() as srl:
        with sesiune_izolata(b, os.environ["EMAIL_TEST"], 1366, 768) as ctx, ctx.new_page() as pg:
            firm(pg, srl["nume"], "salariati"); w = window(pg)
            w.locator("#sp-salariat-nou").click(); inainte = campuri(w); n0 = numar(srl["schema"])
            w.get_by_role("button", name="Preia datele ultimului contract").click()
            expect(w.locator("#sn-preia-sursa")).to_contain_text("nu are încă niciun contract")
            rez["m.1"] = campuri(w) == inainte and numar(srl["schema"]) == n0
    with sesiune_izolata(b, os.environ["EMAIL_TEST"], 1366, 768) as ctx, ctx.new_page() as pg:
        firm(pg, KL1, "salariati"); w = window(pg)
        with db.get_conn() as c, c.cursor() as cur:
            cur.execute("SELECT schema_name FROM public.tenants WHERE nume=%s", (KL1,)); schema = cur.fetchone()[0]
        w.locator("#sp-salariat-nou").click()
        w.locator("#sn-salariu_brut").fill("5000")
        pg.wait_for_timeout(3000)   # ciorna formularului (tastarea omului) se salvează înaintea măsurii; m.4 judecă numai preluarea
        n0 = numar(schema)
        w.get_by_role("button", name="Preia datele ultimului contract").click()
        expect(pg.locator("#ca-nu")).to_be_visible(); pg.locator("#ca-nu").click()
        rez["m.2"] = w.locator("#sn-salariu_brut").input_value() == "5000" and w.locator("#sn-cor").input_value() == ""
        w.get_by_role("button", name="Preia datele ultimului contract").click()
        expect(pg.locator("#ca-ok")).to_be_visible(); pg.locator("#ca-ok").click()
        expect(w.locator("#sn-cor")).to_have_value("331302")
        v = campuri(w)
        rez["m.3"] = (v["sn-tip_norma"] == "intreaga" and v["sn-ore_zi"] in ("8", "8,0") and v["sn-salariu_brut"].replace(".", "").startswith("4325")
                      and "contabil" in v["sn-cor-cauta"].casefold() and all(v["sn-" + k] == "" for k in ("nume", "cnp", "nr_cim", "data_cim")))
        rez["m.4"] = numar(schema) == n0
    b.close()
for k in sorted(rez):
    print(k, "TRECE" if rez[k] else "PICĂ")
sys.exit(0 if all(rez.values()) else 1)
