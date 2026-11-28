"""17.5-F7 — diagnosticul lui Code pe iconta_test:8019 (nu e în plasa fixă; se rulează prin rulare_8019.sh --restaureaza -> scripts/e2e_poarta.py --doar).

Refolosește ajutoarele probei REAL (`e2e_fundatie_17_5_F7`) și descrie, la 1366×768 și 603×590, după refuzul de scadență: zona refuzului, butonul din bară
(cu punctele testului de lovire), totalurile, derularea corpului și câmpurile de tip dată ale ferestrei. Ieșirea: <E2E_CAPTURI>/17_5_F7_diag/diag.json + capturi.
Nu judecă nimic: verdictul îl dă numai proba REAL.
"""
import json
import sys
from pathlib import Path

RAD_E2E = Path(__file__).resolve().parents[3] / "frontend_test" / "e2e"
sys.path.insert(0, str(RAD_E2E))
import importlib.util as _iu  # noqa: E402
_spec = _iu.spec_from_file_location("conftest_e2e_f7", RAD_E2E / "conftest.py")
conftest_e2e = _iu.module_from_spec(_spec)
_spec.loader.exec_module(conftest_e2e)
if getattr(sys.modules.get("conftest"), "sesiune", None) is None:
    sys.modules["conftest"] = conftest_e2e

DESCRIE = r"""() => {
  const f = document.querySelector('.fereastra-overlay:not(.fundal) .fereastra'); const corp = f.querySelector('.fereastra-corp');
  const r = e => { if (!e) return null; const b = e.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]; };
  const b0 = f.querySelector('#em-emite');
  const pct = []; if (b0) { const b = b0.getBoundingClientRect(); for (const x of [b.left + 2, (b.left + b.right) / 2, b.right - 2]) for (const y of [b.top + 2, (b.top + b.bottom) / 2, b.bottom - 2]) {
    const e = document.elementFromPoint(x, y); pct.push([Math.round(x), Math.round(y), e ? e.tagName + '.' + String(e.className).slice(0, 40) + '#' + e.id : null, !!e && b0.contains(e)]); } }
  const date = [...f.querySelectorAll('input[type=date]')].filter(x => x.getClientRects().length).map(x => { const s = getComputedStyle(x);
    return {id: x.id, r: r(x), w: x.offsetWidth, pad: s.paddingLeft + ' ' + s.paddingRight, font: s.fontSize, parinte: String(x.parentElement.className), golibila: !!x.closest('.data-golibila')}; });
  return {corp: {sus: corp.scrollTop, sh: corp.scrollHeight, ch: corp.clientHeight, r: r(corp)},
    bare: [...corp.querySelectorAll('.bara-fixa')].map(z => ({cls: z.className, r: r(z), pos: getComputedStyle(z).position, text: z.innerText.slice(0, 160)})),
    jos: r(f.querySelector('.fereastra-jos')), buton: {r: r(b0), parinte: b0 && b0.parentElement.className, pct},
    refuz: [...f.querySelectorAll('.refuz-salvare, #em-rezultat, .msg-eroare')].map(z => ({cls: z.className, id: z.id, hidden: z.hidden, r: r(z), text: (z.innerText || '').slice(0, 120)})),
    total: [...f.querySelectorAll('#em-total .em-total-rand')].map(x => [x.innerText.replace(/\s+/g, ' '), r(x)]),
    date, modal: !!document.getElementById('refuz-nevazut'), latime: [innerWidth, innerHeight]};
}"""


def test_diag_f7():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            _diag(browser)
        finally:
            browser.close()


def _diag(browser):
    from conftest import BAZA, CAPTURI, Ecran, sesiune
    from core.ceas_proba import MOMENT_REF
    import e2e_fundatie_17_5_F7 as R
    from e2e_ferestre_17_5_Q5 import origine_proba
    origin = origine_proba(BAZA)
    folder = Path(CAPTURI) / "17_5_F7_diag"
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    day, before, after = R.dates(MOMENT_REF.date())
    for w, h in R.DIM:
        z = "%dx%d" % (w, h)
        ctx = browser.new_context(viewport={"width": w, "height": h}, locale="ro-RO")
        try:
            ctx.clock.set_fixed_time(MOMENT_REF)
            ctx.add_init_script(sesiune(R.CONT_PROBA))
            pg = ctx.new_page()
            Ecran(pg, "f7d").acasa()
            R._open(pg)
            out[z + "_gol"] = pg.evaluate(DESCRIE)
            pg.screenshot(path=str(folder / ("gol_%s.png" % z)))
            R._fill(pg, day, before)
            try:
                R.submit(pg, origin, "/tenants/%s/facturi/emite" % _tid(pg))
            except Exception as e:  # noqa: BLE001
                out[z + "_submit_eroare"] = str(e)[:300]
            pg.wait_for_timeout(1500)
            R._frame(pg)
            out[z + "_refuz"] = pg.evaluate(DESCRIE)
            out[z + "_masura_refuz"] = pg.evaluate(R.JS_REFUSAL, {"prefix": R.REFUZ, "full": R.REFUZ_INTREG})
            out[z + "_near_detaliu"] = pg.evaluate(R.js(r"""
const prefix=arg.prefix, full=norm(arg.full);
const zones=[...document.querySelectorAll('body *')].filter(x=>!['SCRIPT','STYLE'].includes(x.tagName)&&painted(x)&&norm(x.innerText).includes(prefix));
const copies=zones.filter(x=>![...x.children].some(c=>painted(c)&&norm(c.innerText).includes(prefix)));
let msg=copies.length===1?copies[0]:null; while(msg && !norm(msg.innerText).includes(full)) msg=msg.parentElement;
const rects=msg?matchRects(msg,full):[]; const b=button.getBoundingClientRect();
return {msg: msg && (msg.tagName+'.'+msg.className), n: rects.length, rects: rects.map(([r])=>[r.left,r.top,r.right,r.bottom].map(Math.round)),
  b: [b.left,b.top,b.right,b.bottom,b.height], fs: getComputedStyle(button).fontSize, hits: hits(b,button), btn: button.id+'.'+button.className, b0: !!b0,
  raza: getComputedStyle(button).borderRadius,
  puncte: [b.left+1,(b.left+b.right)/2,b.right-1].flatMap(x=>[b.top+1,(b.top+b.bottom)/2,b.bottom-1].map(y=>{const e=document.elementFromPoint(x,y);
     return [Math.round(x),Math.round(y), e? e.tagName+'.'+String(e.className).slice(0,30):null, button.contains(e)];}))};"""),
                {"prefix": R.REFUZ, "full": R.REFUZ_INTREG})
            pg.screenshot(path=str(folder / ("refuz_%s.png" % z)))
            due = pg.locator(R.TOP + "#em-scadenta"); due.fill(after); due.scroll_into_view_if_needed(); R._frame(pg)
            try:
                out[z + "_data"] = R.native_date(pg)
            except Exception as e:  # noqa: BLE001
                out[z + "_data"] = str(e)[:300]
            out[z + "_data_descrie"] = pg.evaluate(DESCRIE)["date"]
            pg.screenshot(path=str(folder / ("data_%s.png" % z)))
        finally:
            ctx.close()
    (folder / "diag.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def _tid(pg):
    from conftest import sql
    return sql("SELECT id FROM public.tenants WHERE nume=%s", ("F1 Comert Stoc SRL",))[0][0]
