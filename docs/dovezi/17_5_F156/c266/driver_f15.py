"""Parcurge catalogul pe aplicația de test deja pornită de poartă.
Din rădăcina copiei: python parcurs... catalog.json director_nou --url http://127.0.0.1:8019
Salvează gestul, identitatea, starea, măsurile DOM brute și câte o captură. Nu decide conformitatea fiscală din DOM.
"""
import argparse
import asyncio
import hashlib
import json
import re
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from playwright.async_api import TimeoutError as PlaywrightTimeout, async_playwright

ACCOUNTS={"contabil":"71507","asistent":"71508","client":"71515","superadmin":"superadmin"}
TOP=".fereastra-overlay:not(.fundal) .fereastra"
MEASURE=r"""() => {
 const el=[...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].at(-1)||document.querySelector('main')||document.body;
 const visible=e=>e.checkVisibility({opacityProperty:true,visibilityProperty:true}) && e.getClientRects().length;
 const clean=e=>(e?.innerText||'').trim().replace(/\s+/g,' ');
 const rect=e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]};
 const foot=el.querySelector('.fereastra-jos');
 const id=e=>e.id || e.getAttribute('data-actiune') || e.getAttribute('aria-label') || clean(e);
 return {titlu:clean(el.querySelector('h2.pf-titlu,h2')),antet:clean(el.querySelector('.fereastra-antet')),
  body:clean(el.querySelector('.fereastra-corp')||el).slice(0,1700),latime:innerWidth,inaltime:innerHeight,
  overflow:el.scrollWidth-el.clientWidth, zone:[...el.querySelectorAll('.zona-derulare')].filter(visible).map(e=>[e.id,e.clientHeight,e.scrollHeight]),
  ajutor:[...el.querySelectorAll('[data-ajutor]')].filter(visible).map(e=>[id(e),e.dataset.ajutor,!!e.closest('h2,.fereastra-antet'),rect(e)]),
  controale:[...el.querySelectorAll('button,a,[role=button],input,select,[tabindex="0"]')].filter(visible).map(e=>({
    id:id(e),tip:e.tagName,text:clean(e).slice(0,150),title:e.title,disabled:e.disabled||e.getAttribute('aria-disabled')==='true',
    descriere:(e.getAttribute('aria-describedby')||'').split(' ').map(i=>document.getElementById(i)).filter(Boolean).map(clean),
    primar:e.matches('.buton-primar,[data-ds-primar="1"]'),in_bara:!!foot?.contains(e),rect:rect(e)})),
  ids:[...el.querySelectorAll('[id]')].filter(visible).map(e=>e.id),file:[...el.querySelectorAll('[aria-selected=true],details[open]')].filter(visible).map(e=>[e.id,clean(e).slice(0,70)])};
}"""
def norm(value):
    return " ".join(value.casefold().replace("?","").split())

ASTEPTARE_MS = 16_000
HOOK = None   # [C266, F155] măsurarea producătorului, după confirmarea identității (cârligul copiei, nu al sursei F15)
PRE = None    # [C266, F156] citirea dinaintea ultimului gest al traseului (starea părintelui înainte de deschidere)
ACTIVITATE_CABINETE = "admin_panou_admin_activitate_cabinete"


def identitate_cabinete(dom, latime):
    # La 603 separatorul din breadcrumb este ascuns de CSS.
    antet = " ".join(dom["antet"].split()).removesuffix(" ✕")
    antete = {"Panou Admin › Activitate cabinete"}
    if latime == 603:
        antete.add("Panou Admin Activitate cabinete")
    titlu = " ".join(dom["titlu"].split())
    lista = {"ac-cauta", "ac-lista"} <= set(dom["ids"])
    gol = "Niciun cabinet încă. Apar automat aici când se înregistrează primul (self-service)." in dom["body"]
    return antet in antete and titlu in {"Cabinete", "Activitate cabinete"} and (lista or gol)


def masura(spec, size, run):
    w, h = size
    return dict(traseu=spec["id"], fereastra=spec["window_id"], rol=spec["role"],
                firma=spec["firm"], rezolutie=f"{w}x{h}", rulare=run, gesturi=[], stare="NEEXECUTAT")


async def o_incercare(br, spec, size, opts, firm_names, token, rec):
    w, h = size
    expirat = False
    async with await br.new_context(viewport={'width':w,'height':h},locale='ro-RO',timezone_id='Europe/Bucharest',service_workers='block') as ctx:
        await ctx.add_init_script(token)
        async def route(req):
            if urlsplit(req.request.url).netloc==urlsplit(opts.url).netloc:
                await req.continue_()
            else:
                await req.abort()
        await ctx.route("**/*",route)
        page=await ctx.new_page()
        page.set_default_timeout(ASTEPTARE_MS)
        async def click(selector,text=None,row=None):
            top=page.locator(TOP).last
            scope=top if await top.count() else page
            if row:
                scope=scope.locator('tr,.firme-rand').filter(has_text=row)
            q=scope.locator(selector)
            if text: q=q.filter(has_text=text)
            if not await q.count() and scope!=page and not row:
                q=page.locator(selector)
                if text:q=q.filter(has_text=text)
            await q.first.wait_for(state='attached')
            if not await q.first.is_visible():
                await q.first.evaluate("""e=>{for(let a=e.parentElement;a;a=a.parentElement){if(a.matches('details')&&!a.open)a.querySelector('summary')?.click();if(a.id){const b=document.querySelector('[aria-controls="'+CSS.escape(a.id)+'"]');if(b?.getAttribute('aria-expanded')==='false')b.click()}}}""")
            visible=q.filter(visible=True).first
            await visible.click()
            rec['gesturi'].append([selector,text or '',row or ''])
        rule=spec.get('martor_r4',{})
        kind=rule.get('tip','')
        ev=rec['martor']={'tip':kind,'controale':[]}
        asset=None
        state='IDENTITATE CONFIRMATĂ'
        responses=[]
        page.on('response', lambda r: responses.append([r.status,urlsplit(r.url).path]) if '/declaratii/' in r.url else None)
        def require(condition,reason):
            if not condition: raise ValueError(reason)
        async def list_firms():
            cards=page.locator('#firme-lista button.firme-rand')
            await cards.first.wait_for()
            values=await cards.all_inner_texts()
            require(all(re.search(r'CUI\s+\d+',v) for v in values),'Lista firmelor este incompletă')
            ev['firme']=values
            return {re.search(r'CUI\s+(\d+)',v)[1] for v in values}
        async def select_month():
            btn=page.locator(TOP).last.locator('#fac-prev')
            for _ in range(120):
                hdr=await btn.locator('..').inner_text()
                m=re.search(r'(\d{2})/(\d{4})',hdr)
                require(m,'Perioadă de istoric necitibilă: '+hdr)
                shown=(int(m[2]),int(m[1]))
                if shown==(2026,10):
                    ev['perioada']='10/2026';return
                await click('#fac-prev' if shown>(2026,10) else '#fac-next')
                await page.wait_for_function("old=>document.querySelector('.fereastra-overlay:not(.fundal) #fac-prev')?.parentElement.innerText!==old",arg=hdr)
            raise ValueError('10/2026 nu este accesibilă')
        try:
            await page.goto(opts.url,wait_until='domcontentloaded')
            await page.locator('.cab-card').first.wait_for()
            if spec['role']=='asistent' and kind:
                user=await page.evaluate("""()=>{const u=JSON.parse(sessionStorage.iconta_user); return {id:u.id,rol:u.rol,poate_valida:u.poate_valida}}""")
                require(user.get('id')==71508 and user['rol']=='angajat' and type(user.get('poate_valida')) is bool,'Identitate/drept asistent incomplet')
                ev['user']=user
                keys=await page.locator('button.cab-card [data-cheie]').evaluate_all("aa=>aa.map(e=>e.dataset.cheie)")
                require({'firme','control','setari'}.issubset(keys),'Desktop asistent incomplet')
                ev['carduri']=keys
            if kind=='card_absent':
                key=rule['card']
                if rule.get('drept') and user['poate_valida']:
                    require(key in keys,'Drept validare fără card');await click("button.cab-card:has([data-cheie='validat'])")
                    await page.locator(TOP).last.get_by_text('De validat',exact=True).first.wait_for()
                    ev['validare_deschisa']=True
                else:
                    require(key not in keys,'Cardul declarat absent există: '+key)
                    state='NEAPLICABIL ROLULUI'
            elif spec['firm']:
                await click("button.cab-card:has([data-cheie='firme'])")
                menu=page.locator('#opt-existente')
                await page.locator('#opt-existente:visible, #firme-lista button.firme-rand:visible').first.wait_for()
                if await menu.is_visible():await click('#opt-existente')
                if kind=='firma_neatribuita':
                    shown=await list_firms()
                    require(shown==set(opts.atribuite) and firm_names[spec['firm']]['cui'] not in shown,'Lista UI și atribuirile bazei nu justifică absența')
                    ev['cui_cerut']=firm_names[spec['firm']]['cui'];ev['atribuiri_sql']=sorted(opts.atribuite);state='NEAPLICABIL ROLULUI'
                else:
                    await click('#firme-lista button.firme-rand',firm_names[spec['firm']]['nume'])
                    await page.locator('#fa-facturi').first.wait_for(state='attached')
            if kind=='casare':
                from conftest import sql
                schema=sql("select schema_name from public.tenants where id=%s and cui=%s",(firm_names['F1']['id'],firm_names['F1']['cui']))[0][0]
                require(re.fullmatch(r'tenant_[0-9]+',schema),'Schema fixture invalidă')
                cod='F15-CAS-'+uuid.uuid4().hex[:12]
                table='"'+schema+'".mijloace_fixe'
                aid=sql(f"insert into {table} (cod,denumire,cont_imobilizare,cont_amortizare,valoare,dnf_luni,data_pif,metoda) values (%s,%s,'214','2814',6000,60,'2026-10-01','liniara') returning id",(cod,'Martor casare F15'))[0][0]
                asset=(table,aid,cod)
                ev['activ']=[aid,cod]
            for pas_i, item in enumerate(spec['steps']):
                if PRE is not None and pas_i == len(spec['steps']) - 1:
                    await PRE(page, rec)
                if isinstance(item,str):
                    css,txt,row=(item.removeprefix('c:').split('~')+['',''])[:3]
                    if kind=='fisier' and css=='#bc-adauga':
                        async with page.expect_file_chooser() as info:await click(css)
                        chooser=await info.value
                        ev['input_fisier']=await chooser.element.get_attribute('id')
                        require(ev['input_fisier']=='bc-fisier','Alt selector de fișiere')
                    else:await click(css,txt,row)
                elif item.get('click')=='[data-caseaza]' and asset:
                    parent=await page.evaluate(MEASURE)
                    require(norm(parent['titlu'])=='mijloace fixe' and firm_names['F1']['cui'] in parent['antet'],'Părinte casare')
                    ev['parinte']=parent['antet']
                    await click('[data-caseaza="'+str(asset[1])+'"]')
                elif 'click' in item:await click(item['click'],item.get('text'),item.get('index_rand'))
                elif 'cauta' in item:
                    await page.locator('#cautare-fereastra').fill(item['cauta']);await click('#cautare-fereastra-rez .cautare-item')
                elif 'luna' in item:await select_month()
                elif 'factura' in item:
                    row=page.locator('button.fac-frand-btn').filter(has=page.locator('.pf-frand-nume').filter(has_text=re.compile(r'F1A\s*(?:nr\.?\s*|[-/]\s*)?0*19(?:\D|$)',re.I)))
                    for _ in range(100):
                        if await row.count() or not await page.locator('#fac-mai-multe').is_visible(): break
                        await click('#fac-mai-multe')
                    require(await row.count()==1,'Factura 19 absentă sau ambiguă');await row.click()
                    await page.locator(TOP).last.locator('#fd-vezi-nota').wait_for()
                    par=await page.evaluate(MEASURE)
                    require(all(v in par['antet'] for v in (firm_names['F1']['nume'],firm_names['F1']['cui'])) and '19' in par['titlu'],'Identitate factură/firmă')
                    ev['factura']=[par['titlu'],par['antet']]
                elif 'pdf' in item:
                    async with page.expect_download() as info:await click(item['pdf'])
                    content=(await (await info.value).path()).read_bytes()
                    require(content.startswith(b'%PDF-') and len(content)>1000,'Fluturașul nu este PDF')
                    ev['pdf']=[len(content),hashlib.sha256(content).hexdigest()]
                else:raise ValueError('Pas necunoscut '+repr(item))
            await page.evaluate("document.fonts.ready")
            rec['asteptare']=spec.get('expected603',spec['expected']) if w==603 else spec['expected']
            top=page.locator(TOP).last
            if kind in ('lista','fara_adaugare','fara_migrare'):
                require(await list_firms()==set(opts.atribuite),'Lista Anei diferă de atribuirile SQL')
                ev['atribuiri_sql']=sorted(opts.atribuite)
                if kind!='lista':
                    q=top.locator(rule['control'])
                    ev['control_absent']=not await q.is_visible()
                    require(ev['control_absent'],'Acțiunea este vizibilă');state='NEAPLICABIL ROLULUI'
            elif kind=='fara_chei':
                ev['meniu']=await top.locator('button:visible').all_inner_texts()
                require(any('Date profil' in a for a in ev['meniu']) and not any('Chei API' in a for a in ev['meniu']),'Setări sau drept străin')
                state='NEAPLICABIL ROLULUI'
            elif kind=='refuz177':
                option=top.locator('#dec-tip option[value="d177"]')
                ev['motiv']=await option.get_attribute('title') or ''
                ev['optiune_blocata']=await option.is_disabled()
                ev['continua_blocat']=await top.locator('#dec-continua').is_disabled()
                ev['rand']=await top.locator('li.ds-lista-rand').filter(has_text='D177').first.inner_text()
                require('nu se poate genera' in norm(ev['rand']) and ev['continua_blocat'] and 'micro' in ev['motiv'].lower(),'Refuz D177 insuficient')
                state='REFUZ DOCUMENTAT'
            for check in rule.get('conditii',[]):
                scope=page if kind=='clopot' else top
                q=scope.locator(check['selector'])
                menu_pliat=(w==603 and '[aria-pressed=true]' in check['selector'])
                if not menu_pliat:q=q.filter(visible=True)
                if check['text']:q=q.filter(has_text=check['text'])
                await q.first.wait_for(state='attached' if menu_pliat else 'visible')
                require(await q.count()==1,'Martor de stare ambiguu '+check['selector'])
                value=await q.inner_text()
                if 'aria-selected' in check['selector']:require(norm(value)==norm(check['text']),'Altă filă selectată')
                ev['controale'].append([check['selector'],value[:400]])
            if kind=='d205':
                ev['raspunsuri']=responses
                require(any(c==422 and p.endswith('/declaratii/d205/valideaza') for c,p in responses),'Răspunsul D205 lipsește')
            last=None
            termen = time.monotonic() + ASTEPTARE_MS / 1000
            while True:
                facts=await page.evaluate(MEASURE)
                title=norm(facts['titlu'])
                target=norm(rule.get('parinte') or rec['asteptare'])
                ident=bool(title and title==target)
                if kind:
                    if kind=='casare':ident=title==norm('Casare '+asset[2]) and asset[2] in facts['body']
                    elif kind in ('card_absent','firma_neatribuita','lista','fara_adaugare','fara_migrare','fara_chei'):ident=True
                    elif kind in ('pdf','pontaj') or target=='fișa salariatului':ident=(title==target or title.startswith(target+' · ') or title.startswith(target+' — '))
                if spec['firm'] and kind not in ('card_absent','firma_neatribuita','nota','storno','casare'):
                    firm=firm_names[spec['firm']]
                    ident=ident and firm['cui'] in facts['antet'] and firm['nume'] in facts['antet']
                if spec['window_id'] == ACTIVITATE_CABINETE:
                    ident = spec['role'] == 'superadmin' and identitate_cabinete(facts, w)
                stable=facts==last and facts['body'] and not re.search(r'^Se (încarcă|citesc)',facts['body'])
                if stable and ident:
                    break
                if time.monotonic() >= termen:
                    raise PlaywrightTimeout(f"Martorul de identitate/stare a expirat după {ASTEPTARE_MS} ms: "
                                            f"{facts['titlu']} | {facts['antet']}")
                last = facts
                await asyncio.sleep(0.175)
            rec['dom']=facts
            require(ident,'Părinte sau firmă neconfirmată: '+facts['titlu']+' | '+facts['antet'])
            rec['stare']=state
        except Exception as exc:
            expirat = isinstance(exc, PlaywrightTimeout)
            rec['motiv'] = str(exc).splitlines()[0][:300]
            rec['dom']=await page.evaluate(MEASURE)
        finally:
            if asset:
                tab,aid,cod=asset
                removed=sql(f'delete from {tab} where id=%s and cod=%s returning id',(aid,cod))
                require(removed==[(aid,)],'Curățenie fixture casare')
                ev['activ_curatat']=True
        if HOOK is not None and rec.get('stare') in ('IDENTITATE CONFIRMATĂ','REFUZ DOCUMENTAT','NEAPLICABIL ROLULUI') and 'motiv' not in rec:
            try:
                await HOOK(page, spec, size, rec)
            except Exception as exc:   # măsurarea căzută se consemnează, nu oprește cohorta
                rec['eroare_masura'] = str(exc).splitlines()[0][:300]
        image = await page.screenshot()
    return image, expirat


async def replay(br, spec, size, opts, firm_names, token, run):
    start = time.monotonic()
    istoric = []
    for numar in (1, 2):
        rec = masura(spec, size, run)
        inceput = time.monotonic()
        try:
            image, expirat = await o_incercare(br, spec, size, opts, firm_names, token, rec)
        except PlaywrightTimeout as exc:
            # Inclusiv expirarea capturii sau a contextului, după curățarea fixture-ului.
            rec.update(stare="NEEXECUTAT", motiv=str(exc).splitlines()[0][:300])
            image, expirat = None, True
        istoric.append(dict(numar=numar, rezultat="TIMEOUT" if expirat else rec["stare"],
                            motiv=rec.get("motiv", ""), durata_s=round(time.monotonic()-inceput, 3)))
        if not expirat:
            break
    rec["incercari"] = len(istoric)
    rec["istoric_incercari"] = istoric
    rec["durata_s"] = round(time.monotonic() - start, 3)
    dst = opts.out / (spec['id'] + '_' + str(size[0]))
    rec['captura_sha256'] = None
    if image is not None:
        dst.with_suffix('.png').write_bytes(image)
        rec['captura_sha256'] = hashlib.sha256(image).hexdigest()
    dst.with_suffix('.json').write_text(json.dumps(rec, ensure_ascii=False))
    return rec['stare']


async def main(args):
    opts=argparse.Namespace(**vars(args))
    url=urlsplit(opts.url)
    if url.scheme!='http' or url.hostname not in ('127.0.0.1','localhost'):raise ValueError("Se cere copia locală")
    root=Path.cwd()
    sys.path[:0]=[str(root/'frontend_test/e2e'),str(root)]
    from conftest import sesiune,sql
    if sql('select current_database()') != [('iconta_test',)]:raise ValueError('Bază străină')
    opts.atribuite=[str(r[0]) for r in sql('select t.cui from public.tenants t join public.user_tenants u on u.tenant_id=t.id where u.user_id=%s order by t.id',(71508,))]
    if not opts.atribuite:raise ValueError('Datele atribuirilor Anei lipsesc')
    doc=json.loads(opts.catalog.read_text())
    rows=doc['intrari']
    if opts.traseu:
        ids=set(opts.traseu)
        rows=[r for r in rows if r['id'] in ids]
        if len(rows)!=len(ids):raise ValueError('Traseu necunoscut')
    opts.out.mkdir(exist_ok=False,parents=True)
    tokens={r:sesiune(f'dovada.{ACCOUNTS[r]}@sesiuneab.test') for r in {x['role'] for x in rows}}
    run=uuid.uuid4().hex;sem=asyncio.Semaphore(opts.concurenta)
    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        async def one(s,w):
            async with sem:return await replay(browser,s,w,opts,doc['firme'],tokens[s['role']],run)
        vals=await asyncio.gather(*(one(s,sz) for s in rows for sz in [(1366,768),(603,590)]))
        await browser.close()
    counts={value:vals.count(value) for value in sorted(set(vals))}
    res={'rulare':run,'sha_catalog':hashlib.sha256(opts.catalog.read_bytes()).hexdigest(),'pozitii':len(vals),'stari':counts}
    res['sha_masuri']=hashlib.sha256(b''.join(hashlib.sha256(p.read_bytes()).digest() for p in sorted(opts.out.glob('*.json')))).hexdigest()
    (opts.out/'rezumat.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
    print(json.dumps(res,ensure_ascii=False))
    return 0 if all(v in ('IDENTITATE CONFIRMATĂ','REFUZ DOCUMENTAT','NEAPLICABIL ROLULUI') for v in vals) else 1

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('catalog',type=Path);ap.add_argument('out',type=Path)
    ap.add_argument('--url',default='http://127.0.0.1:8019');ap.add_argument('--traseu',action='append')
    ap.add_argument('--concurenta',type=int,choices=(1,2,3,4),default=2)
    sys.exit(asyncio.run(main(ap.parse_args())))
