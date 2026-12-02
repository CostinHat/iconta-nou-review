"""Martorul permanent F15. Șase scene pe copia porții, fără catalogul integral."""
import hashlib
import json
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

SCENE = (
    ("k.1", "superadmin", "Notificări", "Notificări"),
    ("k.2", "superadmin", "Analytics public", "Analytics public — ultimele 30 de zile"),
    ("k.3", "71515", "Documente", "Documente"),
)
MEASURE = """el => {
 const visible = e => e.checkVisibility({opacityProperty:true,visibilityProperty:true}) && e.getClientRects().length;
 const text = e => e.innerText.trim().replace(/\\s+/g,' ');
 const heads=[...el.querySelectorAll('h2.pf-titlu,h2')].filter(visible);
 const title = heads.length ? text(heads[0]).replace(/\\s*\\?$/,'') : '';
 const primary=[...el.querySelectorAll('button,a,[role=button],input,select,[tabindex="0"]')].filter(e => visible(e) && e.matches('.buton-primar,[data-ds-primar="1"]'));
 const help=[...el.querySelectorAll('[data-ajutor]')].filter(e=> visible(e) && e.closest('h2,.fereastra-antet'));
 return {title, primary:primary.map(e=>({label:text(e),footer:!!e.closest('.fereastra-jos')})), help:help.map(e=>e.dataset.ajutor),
         body:text(el.querySelector('.fereastra-corp')||el)};
}"""


def outcome(key, m):
    if key == "k.2":
        return m["help"] == ["F289"]
    primary=m["primary"]
    if len(primary)!=1 or primary[0]["footer"] is not True:
        return False
    return key=="k.1" or (key=="k.3" and primary[0]["label"]=="Descarcă PDF")


def test_martor_pilot_17_5_F15(browser, capsys, record_property):
    from conftest import BAZA, CAPTURI, sesiune, sql
    url = urlsplit(BAZA)
    assert url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1")
    assert sql("select current_database()") == [("iconta_test",)]
    out = Path(CAPTURI) / "17_5_F15_martor"
    out.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    run = uuid.uuid4().hex
    rows = []
    sessions = {acc:sesiune(f"dovada.{acc}@sesiuneab.test") for acc in ("superadmin","71515")}
    for w,h in ((1366,768),(603,590)):
        for key,acc,card,title in SCENE:
            with browser.new_context(viewport={"width":w,"height":h},locale="ro-RO",service_workers="block") as ctx:
                ctx.add_init_script(sessions[acc])
                ctx.route("**/*",lambda req:req.continue_() if urlsplit(req.request.url).netloc==url.netloc else req.abort())
                page=ctx.new_page()
                page.set_default_timeout(6000)
                page.goto(BAZA,wait_until="domcontentloaded")
                page.locator("button.cab-card").filter(has_text=card).first.click()
                top=page.locator(".fereastra-overlay:not(.fundal) .fereastra").last
                # Așteaptă conținutul propriu ferestrei, inclusiv rezultatul încărcării asincrone.
                marker={"k.1":"#not-salveaza-canal","k.2":"#an-carduri","k.3":".portal-doc,button:has-text('Descarcă PDF')"}[key]
                top.locator(marker).first.wait_for(state="attached")
                m=top.evaluate(MEASURE)
                assert m['title']==title and m['body'],f"NEEXECUTAT {key}: {m['title']}"
                png=page.screenshot()
                file=f"{key}_{w}x{h}.png"
                (out/file).write_bytes(png)
                rows.append(dict(id=key,rezolutie=[w,h],rol="client" if acc=="71515" else "superadmin",
                                 masura=m,ok=outcome(key,m),captura=file,sha256=hashlib.sha256(png).hexdigest()))
    elapsed=time.monotonic()-start
    report=out/"masuri.json"
    report.write_text(json.dumps(dict(rulare=run,durata_s=elapsed,sha_test=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),scene=rows),ensure_ascii=False))
    record_property("F15_martor_sha",hashlib.sha256(report.read_bytes()).hexdigest())
    assert elapsed<=120,"DURATĂ MARTOR > 120 s"
    red=[]
    with capsys.disabled():
        for key,*_ in SCENE:
            ok=all(row["ok"] for row in rows if row["id"]==key)
            print("VERDICT",key,"trece" if ok else "pica",flush=True)
            if not ok:red.append(key)
    assert not red,"F15_MARTOR "+",".join(red)
