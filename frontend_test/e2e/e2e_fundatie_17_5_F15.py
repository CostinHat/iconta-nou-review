"""REAL F15. Browser autentic, răspunsuri GET determinate numai pentru populațiile celor patru scene."""
import hashlib
import json
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

TOP = ".fereastra-overlay:not(.fundal) "
SIZES = ((1366, 768), (603, 590))
FIRM = "F1 Comert Stoc SRL"
FIELDS = {
    "obiect": ("obiect_inv", "lunar", "operatie", "dare_folosinta", "obiect_id", "obiecte",
               "Niciun obiect intrat și nedat în folosință (intrarea cu nota validată)"),
    "factura": ("provizion", "rar", "fel", "creanta", "factura_id", "facturi_neincasate",
                "Nicio factură emisă neîncasată"),
    "trezorerie": ("decont_valuta", "lunar", "tip", "creanta", "cont_banca", "conturi_trezorerie",
                   "Planul firmei n-are niciun cont 5124, 5121 sau 5314"),
}
BANK = {"fara_potrivire": 4, "de_verificat": 1, "partial": 1, "nota_propusa": 1, "nevalidata": 4}
LABELS = ["4 fără potrivire", "1 potrivire de verificat", "1 potrivire parțială", "1 operațiune a băncii", "4 contate, note nevalidate"]


def bank_data():
    rows = []
    for i in range(10):
        row = dict(id=i + 1, data="2026-10-12", tip="incasare", suma=100, descriere="Probă F15", status="nou")
        if i == 4:
            row.update(status="potrivit", alocari=dict(status_match="galben", incredere="de_verificat"))
        if i == 5:
            row["nota_propusa"] = dict(debit="5121", credit="766")
        if i >= 6:
            row.update(status="contat", nota_stare=dict(nota_status="ciorna", nevalidate=1))
        rows.append(row)
    return rows


def choose(page, field, value):
    sel = page.locator(TOP + "#op-" + field)
    loc = sel.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
    radio = loc.locator(f'button[data-valoare="{value}"]')
    if radio.is_visible():
        radio.click()
    elif sel.is_visible():
        sel.select_option(value)
    else:
        text = sel.locator(f'option[value="{value}"]').inner_text()
        loc.locator(".ds-lista-titlu").click()
        loc.get_by_role("option").filter(has_text=text).click()
    if sel.input_value() != value:
        raise ValueError(f"Alegere neexecutată: {field}={value}")


def measure(page, screen, scene, tenant):
    seen = []
    if scene == "banca":
        endpoint = f"/tenants/{tenant}/banca/reconciliere"

        def reply(route):
            seen.append(route.request.method)
            route.fulfill(json={"linii": bank_data()})

        page.route("**" + endpoint, reply)
        screen.firma(FIRM)
        page.locator(TOP + "#fa-banca").click()
        card = page.locator(TOP + '#bk-carduri [data-card="explicatii"]')
        card.wait_for()
        sel = card.locator(".card-text")
        page.evaluate("document.fonts.ready")
        card.scroll_into_view_if_needed()
        # Fragmentul fiecărui rând trebuie să încapă și în fiecare strămoș care taie conținutul.
        rect = sel.evaluate("""e=>{const r=document.createRange();r.selectNodeContents(e);
          const clip={l:0,t:0,r:innerWidth,b:innerHeight};
          for(let a=e;a;a=a.parentElement){const s=getComputedStyle(a),b=a.getBoundingClientRect();
            if(a===e||a.matches('button')||s.overflowX!=='visible'){clip.l=Math.max(clip.l,b.left);clip.r=Math.min(clip.r,b.right)}
            if(a===e||a.matches('button')||s.overflowY!=='visible'){clip.t=Math.max(clip.t,b.top);clip.b=Math.min(clip.b,b.bottom)}}
          return {clip,rects:[...r.getClientRects()].filter(b=>b.width&&b.height).map(b=>[b.left,b.top,b.right,b.bottom])}}""")
        txt = sel.inner_text()
        nav = page.locator(TOP + ".fereastra-antet").inner_text()
        png = page.screenshot()
        card.click()
        page.locator(TOP + "#bk-explicatii").wait_for()
        counts = {k: page.locator(TOP + "#bk-expl-" + k + " b").inner_text() for k in BANK}
        return dict(text=txt, nav=nav, get=seen, details=counts, **rect), png
    op, tab, field, value, target, key, reason = FIELDS[scene]
    endpoint = f"/tenants/{tenant}/operatiuni-date"
    payload_key = {"obiect": "obiecte", "factura": "facturi", "trezorerie": "conturi"}[scene]

    def empty(route):
        u = urlsplit(route.request.url)
        if parse_qs(u.query).get("ce") != [key]:
            return route.continue_()
        seen.append(route.request.method)
        route.fulfill(json={payload_key: []})

    page.route("**" + endpoint + "?*", empty)
    screen.firma(FIRM)
    page.locator(TOP + "#fa-operatiuni").click()
    page.locator(TOP + f'button[data-grup="{tab}"]').click()
    page.locator(TOP + f'button[data-op="{op}"]').click()
    choose(page, field, value)
    sel = page.locator(TOP + "#op-" + target)
    loc = sel.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' camp ')][1]")
    loc.wait_for()
    page.wait_for_function("""([id,msg])=>{const s=document.querySelector('.fereastra-overlay:not(.fundal) #'+id);
        return s && s.closest('.camp').textContent.includes(msg)}""", arg=["op-" + target, reason])
    loc.scroll_into_view_if_needed()
    page.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")
    actual = loc.evaluate(r"""e=>{let s='';const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);
      while(w.nextNode()){const n=w.currentNode,el=n.parentElement;if(el.closest('select,option,[hidden]')||!el.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue;
      const r=document.createRange();r.selectNode(n);if([...r.getClientRects()].some(b=>b.width>0&&b.height>0))s+=' '+n.nodeValue}
      return s.trim().replace(/\s+/g,' ')}""")
    return dict(text=actual, get=seen, field=sel.get_attribute("id"), selected=sel.input_value(),
                nav=page.locator(TOP + ".fereastra-antet").inner_text()), page.screenshot()


def analyse(scene, m):
    if not isinstance(m.get("nav"), str) or FIRM not in m["nav"] or "401002001" not in m["nav"]:
        raise ValueError("Identitate neverificată")
    if not m.get("get") or set(m["get"]) != {"GET"} or not isinstance(m.get("text"), str):
        raise ValueError("Lipsește răspunsul GET sau măsura")
    if scene in FIELDS:
        if m["field"] != "op-" + FIELDS[scene][4] or m["selected"] != "":
            raise ValueError("Câmp sau stare de pregătire greșită")
        return FIELDS[scene][6] in m["text"]
    if m["text"].split(" · ") != LABELS or set(m["details"]) != set(BANK):
        return False
    if not all(f"({n})" in m["details"][k] for k, n in BANK.items()):
        return False
    c = m["clip"]
    boxes = m["rects"]
    if not boxes or c["r"] <= c["l"] or c["b"] <= c["t"]:
        raise ValueError("Geometrie lipsă")
    return all(c["l"]-1 <= l < r <= c["r"]+1 and c["t"]-1 <= t < b <= c["b"]+1 for l,t,r,b in boxes)


def test_fundatie_17_5_F15(browser, record_property, capsys):
    from conftest import BAZA, CAPTURI, Ecran, sesiune, sql
    url = urlsplit(BAZA)
    assert url.hostname in ("localhost", "127.0.0.1") and url.scheme == "http"
    assert sql("SELECT current_database()") == [("iconta_test",)]
    (tenant,), = sql("SELECT id FROM public.tenants WHERE cui=%s AND nume=%s AND accounting_firm_id=48765", ("401002001", FIRM))
    token = sesiune("dovada.71507@sesiuneab.test")
    dest = Path(CAPTURI) / "17_5_F15"
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise ValueError("Directorul capturilor trebuie să fie gol înaintea rulării")
    run = uuid.uuid4().hex
    record_property("F15_rulare", run)
    measures = {}
    for w,h in SIZES:
        for scene in ["banca", *FIELDS]:
            key = f"{scene}_{w}x{h}"
            with browser.new_context(viewport={"width": w, "height": h}, service_workers="block") as ctx:
                ctx.add_init_script(token)
                ctx.route("**/*", lambda route: route.continue_() if urlsplit(route.request.url).netloc == url.netloc else route.abort())
                page = ctx.new_page()
                page.set_default_timeout(12000)
                try:
                    m, image = measure(page, Ecran(page, key), scene, tenant)
                    ok = analyse(scene, m)
                    (dest / (key + ".png")).write_bytes(image)
                    measures[key] = dict(m=m, ok=ok, png=hashlib.sha256(image).hexdigest())
                except Exception as exc:
                    measures[key] = dict(neexecutat=f"{type(exc).__name__}: {exc}")
    data = dict(rulare=run, sha_test=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), scene=measures)
    (dest / "masuri.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    record_property("F15_masuri", hashlib.sha256((dest / "masuri.json").read_bytes()).hexdigest())
    # dovada_baza.sh confruntă fiecare ID agregat, la început de rând, o singură dată.
    with capsys.disabled():
        for num, scene in enumerate(("banca", *FIELDS), 1):
            values = [measures[f"{scene}_{w}x{h}"] for w, h in SIZES]
            outcome = "neexecutat" if any("neexecutat" in v for v in values) else (
                "trece" if all(v["ok"] for v in values) else "pica")
            print("VERDICT", f"j.{num}", outcome, flush=True)
    if any("neexecutat" in val for val in measures.values()):
        raise ValueError("NEEXECUTAT " + repr({k:v for k,v in measures.items() if "neexecutat" in v}))
    red = [k for k,v in measures.items() if not v["ok"]]
    assert not red, "F15_ABATERI " + ",".join(red)
