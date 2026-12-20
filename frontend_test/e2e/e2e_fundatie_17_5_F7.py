"""17.5-F7, ciornă r1 (folosită de 17.5-F10; C248: punctele de lovire ale butonului se iau în interiorul colțurilor rotunjite, iar «lângă buton» se judecă pe caseta mesajului, nu numai pe rândurile textului). Un singur nod E/C pe copia izolată F1, sub restaurarea rulatorului.
e.1 formular; e.2 obligatorii; e.3 persoană fizică; e.4 refuzul întreg;
e.5 numerotare; e.6 scadență; e.7 identitatea firmei. Fiecare ID are ambele rezoluții.
Lipsa unei probe de infrastructură întrerupe rularea înaintea verdictelor de produs.
"""
import hashlib
import json
import re
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DIM = ((1366, 768), (603, 590))
IDS = tuple("e.%d" % i for i in range(1, 8))
LOT = "17_5_F7"
FIRMA = "F1 Comert Stoc SRL"
CUI_F1 = "401002001"
CONT_PROBA = "dovada.71507@sesiuneab.test"
CLIENT_CUI = "14399840"
CLIENT_NUME = "DANTE INTERNATIONAL SA"
CLIENT_ADRESA = "Sos. Virtutii 148, Bucuresti"
PF = "Ion Proba F7"
LINIE = "Serviciu proba F7"
REFUZ = "Data scadenței e înaintea datei emiterii"
REFUZ_INTREG = (REFUZ + " — factura nu poate fi scadentă înainte să existe. "
                "Alege o scadență egală sau după data emiterii.")
FARA_CUI = "fără codul fiscal al partenerului"
BIFA = "Partener persoană fizică fără cod fiscal"
TOP = ".fereastra-overlay:not(.fundal) "

# Geometria se citește în fereastra activă. Testele de punct includ decuparea
# de strămoși și suprapunerile, inclusiv o altă fereastră pusă deasupra.
COMMON = r"""
const f=document.querySelector('.fereastra-overlay:not(.fundal) .fereastra');
if (!f) throw Error('Fereastra activă lipsește');
const q=s=>f.querySelector(s), norm=s=>(s||'').replace(/\s+/g,' ').trim();
const painted=e=>!!e && e.getClientRects().length>0 &&
  (!e.checkVisibility || e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) &&
  getComputedStyle(e).visibility==='visible' && getComputedStyle(e).opacity!=='0';
const hits=(r,e)=>{
  if(!painted(e)||r.width<=0||r.height<=0||r.left<-.5||r.right>innerWidth+.5||
      r.top<-.5||r.bottom>innerHeight+.5) return false;
  const dx=Math.min(1,r.width/3), dy=Math.min(1,r.height/3);
  return [r.left+dx,(r.left+r.right)/2,r.right-dx].every(x=>
    [r.top+dy,(r.top+r.bottom)/2,r.bottom-dy].every(y=>e.contains(document.elementFromPoint(x,y))));
};
// Font line boxes include ascender/descender leading outside some inline boxes.
const glyphSeen=(r,e)=>{
 const d=Math.min(2,r.height/6), a=Math.min(2,r.width/6);
 for(let x=e;x;x=x.parentElement){
   const css=getComputedStyle(x), box=x.getBoundingClientRect();
   if(css.overflowX!=='visible'&&(r.left<box.left-.5||r.right>box.right+.5))return false;
 }
 return hits({left:r.left+a,right:r.right-a,top:r.top+d,bottom:r.bottom-d,width:r.width-2*a,height:r.height-2*d},e);
};
const leaves=e=>{
  const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT), out=[];
  for(let n=w.nextNode();n;n=w.nextNode()) if(n.textContent.trim()&&painted(n.parentElement)) out.push(n);
  return out;
};
const textSeen=e=>painted(e)&&leaves(e).length>0&&leaves(e).every(n=>{
  const r=document.createRange(); r.selectNodeContents(n);
  const bs=[...r.getClientRects()].filter(b=>b.width&&b.height);
  return bs.length && bs.every(b=>glyphSeen(b,n.parentElement));
});
// Locate only the text of the message, even when inline elements split it.
const matchRects=(container,needle)=>{
  const ns=leaves(container), map=[];let flat='';
  for(const n of ns)for(let j=0;j<n.length;j++){
    const ch=n.data[j], space=/\s/.test(ch);
    if(space&&flat.endsWith(' '))continue;
    flat+=space?' ':ch;map.push([n,j]);
  }
  const start=flat.indexOf(needle);
  if(start<0)return [];
  const out=[];let ix=start;
  while(ix<start+needle.length){
    const [n,a]=map[ix];let b=a;
    while(ix<start+needle.length&&map[ix][0]===n)b=map[ix++][1];
    const r=document.createRange();r.setStart(n,a);r.setEnd(n,b+1);
    for(const rect of r.getClientRects())if(rect.width&&rect.height)out.push([rect,n.parentElement]);
  }
  return out;
};
const b0=q('#em-emite'), button=[...f.querySelectorAll('button')].find(x=>b0 && x.__sursa===b0 && painted(x))||b0;
const inactive=e=>!!e&&(e.disabled||e.dataset.cadruInactiv==='1'||e.getAttribute('aria-disabled')==='true');
"""
def js(body):
    return "(arg)=>{" + COMMON + body + "}"

JS_FORM = js(r"""
const fields={}; for(const id of ['cui','nume','adresa']){
 const x=q('#em-'+id), l=x && x.labels && x.labels[0]; if(!x||!l) throw Error('Câmp/etichetă lipsă: '+id);
 fields[id]={label:norm(l.innerText),required:x.required||x.getAttribute('aria-required')==='true',value:x.value};
}
if(!button) throw Error('Butonul Emite lipsește');
const bar=q('.fereastra-jos #fj-motiv-text');
const h=q('.pr-cap h2')||q('h2.pf-titlu'); if(!h) throw Error('Titlu absent');
const title=h.cloneNode(true);title.querySelectorAll('.semne-ajutor,[data-ajutor],button').forEach(x=>x.remove());
return {title:norm(title.textContent),button:norm(button.innerText),shown:painted(button),fields,
 inactive:inactive(button),reason:painted(bar)?norm(bar.innerText):'',viewport:[innerWidth,innerHeight]};
""")
JS_HEADER = js(r"""
const e=q('.fereastra-antet .fir-firma');
if(!e||!painted(e)) return {shown:false,name:'',cuiSeen:false,title:'',truncated:false,ellipsis:false,nameVisible:false};
const txt=norm(e.innerText), spans=[e,...e.querySelectorAll('*')];
const ti=spans.find(x=>(x.title||'').includes(arg.name))||e.closest('[title]');
const nameElm=spans.find(x=>x.childElementCount===0 && norm(x.textContent).includes(arg.name))||e;
const truncated=nameElm.scrollWidth>nameElm.clientWidth+1 && nameElm.clientWidth>0 || /…/.test(nameElm.innerText);
const txtNodes=leaves(e), all=txtNodes.map(x=>x.data).join('');
const at=all.indexOf(arg.cui);let index=0,seen=at>=0 && !/\d/.test(all[at-1]||'') && !/\d/.test(all[at+arg.cui.length]||'');
for(const n of txtNodes){
 const a=Math.max(0,at-index), b=Math.min(n.length,at+arg.cui.length-index);
 if(a<b){const r=document.createRange();r.setStart(n,a);r.setEnd(n,b);
  const boxes=[...r.getClientRects()];seen=seen&&boxes.length>0&&boxes.every(box=>glyphSeen(box,n.parentElement));
  for(let x=n.parentElement;x&&e.contains(x);x=x.parentElement){
    const s=getComputedStyle(x), xb=x.getBoundingClientRect();
    if(s.overflowX!=='visible' && boxes.some(t=>t.left<xb.left-.5||t.right>xb.right+.5)) seen=false;
  }
 }
 index+=n.length;
}
const key=txt.indexOf(arg.cui);
const name=key<0?txt:txt.slice(0,key).replace(/\s*(?:[·|,]\s*)?(?:CUI\s*:?\s*)?(?:RO)?\s*$/i,'').trim();
const nameRects=matchRects(nameElm,arg.name);
const nameVisible=nameRects.length>0 && nameRects.every(([r,p])=>glyphSeen(r,p));
return {shown:painted(e),name,cuiSeen:!!seen,title:ti?ti.title:'',truncated,nameVisible,
 ellipsis:getComputedStyle(nameElm).textOverflow==='ellipsis'||/…/.test(nameElm.innerText)};
""")
JS_REFUSAL = js(r"""
const prefix=arg.prefix, full=norm(arg.full);
const zones=[...document.querySelectorAll('body *')].filter(x=>!['SCRIPT','STYLE'].includes(x.tagName)&&painted(x)&&norm(x.innerText).includes(prefix));
const copies=zones.filter(x=>![...x.children].some(c=>painted(c)&&norm(c.innerText).includes(prefix)));
const occurrences=copies.reduce((s,x)=>s+norm(x.innerText).split(prefix).length-1,0);
let msg=copies.length===1?copies[0]:null;
while(msg && !norm(msg.innerText).includes(full)) msg=msg.parentElement;
const near=(a,b)=>{const dx=Math.max(0,a.left-b.right,b.left-a.right),dy=Math.max(0,a.top-b.bottom,b.top-a.bottom);
 return Math.max(dx,dy)<=Math.max(b.height,2*parseFloat(getComputedStyle(button).fontSize));};
const rectangles=msg?matchRects(msg,full):[];
const rendered=rectangles.length>0 && rectangles.every(([r,e])=>f.contains(e)&&glyphSeen(r,e));
const totals={};for(const r of f.querySelectorAll('#em-total .em-total-rand')){
 const [label,value]=r.children;if(!label||!value) continue;
 const k=norm(label.innerText);if(k in totals) throw Error('Total repetat: '+k);
 totals[k]={value:norm(value.innerText),seen:textSeen(label)&&textSeen(value)};
}
return {occurrences,fullShown:rendered,near:rendered&&!!button&&
 (()=>{const r=button.getBoundingClientRect(),rad=Math.max(...getComputedStyle(button).borderRadius.split(/[ \/]+/).map(parseFloat).filter(x=>!isNaN(x)),0),i=Math.min(rad,r.width/2,r.height/2);return hits({left:r.left+i,right:r.right-i,top:r.top+Math.min(i,r.height/4),bottom:r.bottom-Math.min(i,r.height/4),width:r.width-2*i,height:r.height-2*Math.min(i,r.height/4)},button);})()&&(near(msg.getBoundingClientRect(),button.getBoundingClientRect())||rectangles.some(([rect])=>near(rect,button.getBoundingClientRect()))),
 modal:painted(document.getElementById('refuz-nevazut')),totals};
""")
JS_PF = js(r"""
const x=q('#em-cui'), scope=f;
const controls=[...scope.querySelectorAll('input[type=checkbox]')].filter(b=>
 [...b.labels||[]].some(v=>norm(v.innerText).toLowerCase()===arg.toLowerCase() && painted(v)));
if(controls.length===1) {
  controls[0].setAttribute('data-f7-observat','pf');
  [...controls[0].labels].find(v=>painted(v)&&norm(v.innerText).toLowerCase()===arg.toLowerCase()).setAttribute('data-f7-label','pf');
}
const links=(x.getAttribute('aria-describedby')||'').split(/\s+/).map(id=>document.getElementById(id));
const local=[...links,q('#em-cui-stare'),...f.querySelectorAll('[data-motiv-pentru="em-cui"]')].filter(Boolean);
return {count:controls.length,checked:controls.length===1&&controls[0].checked,
 blocked:x.disabled||x.readOnly||x.getAttribute('aria-disabled')==='true',
 required:x.required||x.getAttribute('aria-required')==='true',
 reason:norm([x.title,x.getAttribute('data-motiv-inactiv'),...local.filter(painted).map(e=>e.innerText)].filter(Boolean).join(' '))};
""")
JS_DATE_WINDOW = js(r"""
const x=q('#em-scadenta'), body=q('.fereastra-corp');if(!x||!body) throw Error('Scadența lipsește');
x.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});
return {value:x.value,visible:hits(x.getBoundingClientRect(),x),
 lateral:[f,body,document.documentElement].some(e=>e.scrollWidth>e.clientWidth+1)};
""")

def native_date(pg):
    """Read actual Chromium date glyphs, their editing viewport and calendar indicator."""
    result = pg.evaluate(JS_DATE_WINDOW)
    cd = pg.context.new_cdp_session(pg)
    try:
        obj = cd.send("Runtime.evaluate", {"expression": "document.querySelector('.fereastra-overlay:not(.fundal) #em-scadenta')"})["result"]["objectId"]
        tree = cd.send("DOM.describeNode", {"objectId": obj, "depth": -1, "pierce": True})["node"]
        roots = tree.get("shadowRoots", [])
        if len(roots) != 1:
            raise ValueError("Arborele nativ al câmpului date lipsește")
        root = cd.send('DOM.resolveNode', {'backendNodeId': roots[0]['backendNodeId']})['object']['objectId']
        fn = r"""function(){
          const box=this.host.getBoundingClientRect(), picker=this.querySelector('[pseudo="-webkit-calendar-picker-indicator"]');
          const edit=this.querySelector('[pseudo="-webkit-datetime-edit"]');
          if(!edit)throw Error('Editorul nativ lipsește');
          const out=[];let fits=true;
          for(const n of edit.querySelectorAll('span,div')){
            if(n.childElementCount||!n.textContent)continue;
            const r=document.createRange();r.selectNodeContents(n);const t=r.getBoundingClientRect();
            const p=picker&&picker.getBoundingClientRect();let a=box.left,b=box.right;
            for(let el=n;el;el=el.parentElement){
              if(el===edit||getComputedStyle(el).overflowX!=='visible'){
                const v=el.getBoundingClientRect(); a=Math.max(a,v.left);b=Math.min(b,v.right);
              }
            }
            fits=fits&&t.width>0&&t.left>=a-.5&&t.right<=b+.5&&
              !(p&&p.width>0&&p.left<t.right-.5&&p.right>t.left+.5);
            out.push(n.textContent);
          }
          return {display:out.join(''),fits:!!fits};
        }"""
        packet = cd.send('Runtime.callFunctionOn', {'objectId': root, 'functionDeclaration': fn, 'returnByValue': True})
        if "exceptionDetails" in packet or not packet["result"].get("value", {}).get("display"):
            raise ValueError("Segmentele datei nu au putut fi citite")
        result.update(packet['result']['value'])
        return result
    finally:
        cd.detach()

def natural(value):
    if type(value) not in (str, int) or not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("Număr de factură invalid: %r" % (value,))
    return int(value)

def issued_number(value, series):
    # Native backend retains the series inside numar as well (e.g. F1A33).
    text = str(value)
    if isinstance(series, str) and series and text.startswith(series) and text[len(series):].isdigit():
        return natural(text[len(series):])
    return natural(value)


def judeca(i, m):
    """Analyse one fully observed scene. Missing members raise; absences observed in the UI are explicit."""
    if i == "e.1":
        return m["title"] == "Emite factură" and m["button"] == "Emite factură" and m["shown"] and m["firm"] == FIRMA
    if i == "e.2":
        fields = m['fields']
        return m["inactive"] and m["reason"].startswith("Completează:") and all(
            x["required"] and "*" in x["label"] and not x["value"] for x in fields.values()
        ) and set(fields)=={"cui","nume","adresa"} and all(re.search(pattern,m["reason"],re.I) for pattern in ("CUI|cod fiscal","denumire","adres"))
    if i == "e.3":
        return (m["initial"]["count"]==1 and not m["initial"]["checked"] and not m["initial"]["blocked"]
                and m["initial"]["required"] and m["on"]["checked"] and m["on"]["blocked"] and bool(re.search(r"fără cod fiscal|persoană fizică",m["on"]["reason"],re.I))
                and not m["off"]["checked"] and not m["off"]["blocked"] and m["off"]["required"]
                and m["negative"] and m["default_negative"] and m["positive"] and m["from_ui"] and m["wire"]
                and (m["negative_status"], m["default_status"], m["positive_status"]) == (422, 422, 200)
                and m["facturi_dupa"] == m["facturi_inainte"] + 1 and type(m["factura_id"]) is int)
    if i == "e.4":
        return (m["status"] == 422 and m["mesaj"] == REFUZ_INTREG and not m["modal"] and m["occurrences"]==1 and m["fullShown"] and m["near"] and
                all(m["totals"].get(k,{}).get("seen") and re.search(r"\d",m["totals"][k]["value"]) for k in ("Bază","TVA","Total")))
    if i == "e.5":
        n = natural(m['reference']['urmator_numar'])
        s = m['reference']['serie']
        return (m["line_visible"] and m["heading_visible"] and m["refresh"] and bool(s) and m["issued_series"]==s and
                bool(re.fullmatch(re.escape(s)+r"\s*·\s*următorul număr:\s*0*"+str(n),m["line"])) and
                bool(re.fullmatch(r"Seria\s+"+re.escape(s)+r"\s*·\s*nr\.\s*0*"+str(n),m["heading"])))
    if i == "e.6":
        # Chromium fără interfață desenează data în formatul limbii procesului (en-US: LL/ZZ/AAAA), oricare ar fi locale-ul contextului;
        # cerința 792.1 e ca ziua, luna și anul întreg să se vadă: segmentele, nu ordinea lor.
        an, luna, zi = m["expected"].split("-")
        return (m["value"]==m["expected"] and sorted(re.findall(r"\d+", m["display"]))==sorted([zi, luna, an])
                and m["fits"] and not m["lateral"])   # «fits» măsoară glifele datei în fereastra de editare, după decuparea strămoșilor și pictograma calendarului
    if i == "e.7":
        full_title = re.split('\\s*[·›]\\s*', m['title'], maxsplit=1)[0].strip()
        if m["truncated"]:
            prefix = m['name'].split('…')[0].strip()
            correct_name = bool(prefix) and FIRMA.startswith(prefix) and m['ellipsis'] and (full_title == FIRMA)
        else:
            correct_name = m['name'] == FIRMA and m['nameVisible']
        return m["shown"] and m["cuiSeen"] and correct_name
    raise ValueError(i)

def valideaza(store, folder):
    """Read all 14 scenes and verify each capture before adjudicating any ID."""
    required = {
        "e.1": "title button shown firm header",
        "e.2": "fields inactive reason",
        "e.3": "initial on off negative default_negative positive negative_status default_status positive_status from_ui wire facturi_dupa facturi_inainte factura_id",
        "e.4": "occurrences fullShown near modal totals status mesaj",
        "e.5": "refresh issued_series issued_number reference line heading line_visible heading_visible",
        "e.6": "value display expected fits visible lateral",
        "e.7": "shown name cuiSeen title truncated ellipsis nameVisible",
    }
    bool_fields = {
        "e.1": "shown", "e.2": "inactive", "e.3": "negative default_negative positive from_ui wire",
        "e.4": "fullShown near modal", "e.5": "refresh line_visible heading_visible",
        "e.6": "fits visible lateral", "e.7": "shown cuiSeen truncated ellipsis nameVisible",
    }
    dimensions = {'%dx%d' % d: list(d) for d in DIM}
    if set(store) != set(IDS):
        raise ValueError("Inventar de ID-uri incomplet")
    verdict = {}
    for i in IDS:
        if set(store[i]) != set(dimensions):
            raise ValueError(f"{i}: rezoluții lipsă sau în plus")
        observations = []
        for z, dim in dimensions.items():
            scene = store[i][z]
            if not set(required[i].split()) <= scene.keys() or scene["viewport"] != dim:
                raise ValueError(f"{i} {z}: măsură incompletă")
            if any(type(scene[key]) is not bool for key in bool_fields[i].split()):
                raise ValueError(f"{i} {z}: indicator cu tip străin")
            if scene["captura"] != f"{i}_{z}.png":
                raise ValueError(f"{i} {z}: altă captură")
            raw = (folder / scene['captura']).read_bytes()
            if (raw[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                or [int.from_bytes(raw[a:a+4],"big") for a in (16,20)] != dim
                or hashlib.sha256(raw).hexdigest() != scene["sha256"]):
                raise ValueError(f"{i} {z}: captură neconformă")
            if z == "603x590" and raw != (folder / (i+".png")).read_bytes():
                raise ValueError(f"{i}: captura nativă diferă")
            if i == "e.2" and (set(scene["fields"]) != {"cui","nume","adresa"} or any(
                    not {"label","required","value"} <= x.keys() for x in scene["fields"].values())):
                raise ValueError(f"{i} {z}: câmpuri incomplete")
            if i == "e.3":
                states = [scene['initial']]
                if scene["initial"]["count"] == 1:
                    states.extend([scene['on'], scene['off']])
                if any(not isinstance(x,dict) or not {"checked","blocked","required","reason","count"} <= x.keys() for x in states):
                    raise ValueError(f"{i} {z}: stările bifei lipsesc")
            observations.append(bool(judeca(i, scene)))
        verdict[i] = all(observations)
    return verdict


def dates(zi):
    return tuple(d.isoformat() for d in (zi, zi-timedelta(days=1), zi+timedelta(days=30)))

def _open(pg):
    from e2e_ferestre_17_5_Q5 import firma
    firma(pg, FIRMA, "#fa-facturi")
    pg.locator(TOP+"#fac-emite").click()
    pg.locator(TOP+"#em-cui").wait_for(state="visible")
    _frame(pg)

def _frame(pg):
    pg.evaluate('() => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))')

def _fill(pg, data, scadenta):
    from playwright.sync_api import TimeoutError as BrowserTimeout
    vals={"em-data":data, "em-cui":CLIENT_CUI, "em-nume":CLIENT_NUME, "em-adresa":CLIENT_ADRESA,
          "em-l0-descriere":LINIE, "em-l0-cantitate":"1", "em-l0-um":"buc", "em-l0-pret_unitar":"100"}
    for field,value in vals.items():
        pg.locator(TOP+"#"+field).fill(value)
    cot=TOP+"#em-l0-cota"
    try:
        pg.wait_for_function("s=>document.querySelector(s)?.value==='21'", arg=cot, timeout=8000)
    except BrowserTimeout:
        pg.locator(TOP + '.em-linie').first.get_by_role('radio', name='21%', exact=True).click()
        pg.wait_for_function("s=>document.querySelector(s)?.value==='21'", arg=cot, timeout=8000)
    pg.locator(TOP + 'button[data-fila="tva"]').click()
    pg.select_option(TOP + "#em-judet", "B")
    pg.locator(TOP + 'button[data-fila="factura"]').click()
    pg.locator(TOP+"#em-scadenta").fill(scadenta)
    _frame(pg)

def uri_matches(url, origin, path, day=None):
    u = urlsplit(url)
    return (u.scheme+"://"+u.netloc==origin and u.path==path and
            (day is None or parse_qs(u.query).get("data")==[day]))

def submit(pg,origin,path):
    # A framework proxy can keep the source button in the DOM. Only click the visible action.
    pg.evaluate(js("if(!painted(button))throw Error('Acțiunea Emite lipsește'); button.setAttribute('data-f7-action','emit');"))
    target = pg.locator(TOP + 'button[data-f7-action=emit]:visible')
    with pg.expect_response(lambda r:r.request.method=="POST" and uri_matches(r.url,origin,path),timeout=60000) as response:
        target.click()
    res = response.value
    return res.status,res.json(),res.request.post_data_json

def _api(pg,path,body=None):
    # APIRequestContext is separate from the page network observer.
    token = pg.evaluate("sessionStorage.getItem('iconta_token')")
    if not token:
        raise ValueError("Sesiunea probei lipsește")
    url = urlsplit(pg.url)
    endpoint = url.scheme + '://' + url.netloc + path
    headers = {'Authorization': 'Bearer ' + token}
    api = pg.context.request
    response=(api.get(endpoint,headers=headers,max_redirects=0,timeout=30000) if body is None else
              api.post(endpoint,headers=headers,data=body,max_redirects=0,timeout=60000))
    try:
        return response.status,response.json()
    finally:
        response.dispose()


def messages(payload):
    node = payload.get('detail', payload)
    if isinstance(node,str):
        return [node]
    if not isinstance(node,dict):
        return []
    return [x["mesaj"] for x in node.get("erori_campuri",[]) if isinstance(x,dict) and isinstance(x.get("mesaj"),str)] + [
        node[k] for k in ("mesaj","message") if isinstance(node.get(k),str)]

def invoice(sql,schema,status,body,name,cui):
    if status!=200 or body.get("ok") is not True or type(body.get("factura_id")) is not int or not {"serie","numar"} <= body.keys():
        return False
    rows=sql(f'SELECT serie,numar,tert_nume,tert_cui FROM "{schema}".facturi WHERE id=%s AND directie=%s',
             (body["factura_id"],"emisa"))
    return (len(rows)==1 and str(rows[0][1])==str(body["numar"]) and rows[0][0]==body["serie"]
            and rows[0][2]==name and (rows[0][3] or "")==cui)

def snap(pg,folder,id_,z,scene):
    path = folder / f'{id_}_{z}.png'
    data = pg.screenshot(path=str(path))
    scene.update(captura=path.name, sha256=hashlib.sha256(data).hexdigest(), viewport=list(map(int, z.split('x'))))
    # Native guard consumes one PNG per ID. Mobile exhibits the layout regressions.
    if z=="603x590":
        (folder / (id_ + '.png')).write_bytes(data)

def measure(pg,sql,schema,origin,tid,folder,dim,days,store):
    from playwright.sync_api import TimeoutError as BrowserTimeout
    day, before, after = days
    path = f'/tenants/{tid}/facturi/emite'
    numpath = f'/tenants/{tid}/facturi/numerotare'
    z = '%dx%d' % dim
    def save(i,scene):
        snap(pg, folder, i, z, scene)
        store[i][z] = scene

    _open(pg)
    form = pg.evaluate(JS_FORM)
    if form["viewport"]!=list(dim) or any(v["value"] for v in form["fields"].values()):
        raise ValueError("Formularul inițial trebuie să fie gol la rezoluția cerută")
    identity = pg.locator(TOP + '.fereastra-antet .fereastra-fir').evaluate("(e)=>[e.textContent,e.title].join(' ')")
    # On narrow C9 the company may be hidden. Tie identity to the actual F1 API later as well.
    save('e.1', {k: form[k] for k in ('title', 'button', 'shown')} | {'firm': FIRMA if FIRMA in identity and re.search('(?<![0-9])' + CUI_F1 + '(?![0-9])', identity) else '', 'header': identity})
    save('e.2', {k: form[k] for k in ('fields', 'inactive', 'reason')})
    save('e.7', pg.evaluate(JS_HEADER, {'name': FIRMA, 'cui': CUI_F1}))
    _fill(pg, day, before)
    count = lambda: sql(f'SELECT count(*) FROM "{schema}".facturi WHERE directie=%s', ('emisa',))[0][0]
    n0 = count()
    status, failed, request = submit(pg, origin, path)
    texts = messages(failed)
    if status!=422 or REFUZ_INTREG not in texts or request.get("data_emitere")!=day or request.get("data_scadenta")!=before or count()!=n0:
        raise ValueError("Lipsește refuzul de scadență 422 al emiterii F1, fără factură nouă")
    # api.js can add the delayed global banner after the first visible refusal.
    try:
        pg.wait_for_function('s=>document.body.innerText.includes(s)', arg=REFUZ, timeout=5000)
    except BrowserTimeout:
        pass  # A verified 422 with no rendered reason is an observed product failure.
    pg.wait_for_timeout(1000)
    _frame(pg)
    msg = REFUZ_INTREG
    rf = pg.evaluate(JS_REFUSAL, {'prefix': REFUZ, 'full': msg})
    save('e.4', dict(rf, status=status, mesaj=msg))
    modal=pg.locator("#refuz-nevazut:visible")
    if modal.count():
        modal.get_by_role('button', name='Am înțeles', exact=True).click()

    due=pg.locator(TOP+"#em-scadenta");due.fill(after);due.scroll_into_view_if_needed();_frame(pg)
    save('e.6', dict(native_date(pg), expected=after))
    # Record requests in start order. A GET from initialization or editing the date cannot count as a post-issue refresh.
    seq = []
    def seen(req):
        if uri_matches(req.url,origin,numpath,day) and req.method=="GET":
            seq.append(('number', req))
    def answered(resp):
        if resp.request.method=="POST" and uri_matches(resp.url,origin,path) and resp.status==200:
            seq.append(('issued', resp.request))
    pg.on('response', answered)
    pg.on('request', seen)
    try:
        status, issued, company = submit(pg, origin, path)
        if (company.get("data_emitere") != day or company.get("data_scadenta") != after
                or not invoice(sql, schema, status, issued, CLIENT_NUME, CLIENT_CUI) or count() != n0+1):
            raise ValueError("Emiterea F1 cu CUI nu a produs exact factura cerută")
        pg.locator(TOP+"#em-rezultat.em-bun").wait_for(timeout=20000)
        st, ref = _api(pg, numpath + '?data=' + day)
        if st!=200 or not isinstance(ref.get("serie"),str) or natural(ref.get("urmator_numar"))<=issued_number(issued["numar"],issued["serie"]):
            raise ValueError("Numerotarea de referință după emitere lipsește sau nu a avansat")
        def read_numbers():
            labels = []
            for selector in ("#em-serie-nr", "#em-numar"):
                label = pg.locator(TOP + selector)
                if not label.count() or not label.is_visible():
                    labels.append(("", False))
                    continue
                label.evaluate("e=>e.scrollIntoView({block:'center',inline:'nearest'})")
                _frame(pg)
                labels.append((label.inner_text().strip(), pg.evaluate(js("return textSeen(q(arg))"), selector)))
            return labels
        def record():
            post = [j for j, (k, _) in enumerate(seq) if k == 'issued']
            refresh = False
            if len(post)==1:
                for k,r in seq[post[0]+1:]:
                    if k != 'number':
                        continue
                    resp = r.response()
                    if resp and resp.status==200:
                        v = resp.json()
                        refresh |= v.get('serie') == ref['serie'] and v.get('urmator_numar') == ref['urmator_numar']
            (line, line_visible), (heading, heading_visible) = read_numbers()
            return dict(issued_series=issued["serie"],issued_number=issued["numar"],reference={k:ref[k] for k in ("serie","urmator_numar")},
                        refresh=refresh, line=line, heading=heading, line_visible=line_visible, heading_visible=heading_visible)
        import time
        end = time.monotonic() + 5
        em = record()
        while not judeca("e.5",em) and time.monotonic()<end:
            pg.wait_for_timeout(100)
            em = record()
        em.update(factura_id=issued["factura_id"], data_emitere=day, ruta_numerotare=numpath)
        save('e.5', em)
    finally:
        pg.remove_listener('request', seen)
        pg.remove_listener('response', answered)

    # Same valid service line and dates on both route checks; only tert_pf changes.
    pfbody = dict(company, tert_nume=PF, tert_cui=None, tert_adresa=CLIENT_ADRESA, client_id=None)
    def refuz_fara_cui(body):
        previous = count()
        status, answer = _api(pg, path, body)
        reasons = messages(answer)
        if status not in (200, 422) or (status == 422 and not any(FARA_CUI in x for x in reasons)):
            raise ValueError("Ruta fără CUI a răspuns cu o eroare străină probei")
        refused = status == 422 and any((FARA_CUI in x and 'bifează' in x for x in reasons))
        return status, refused and count() == previous

    st, neg = refuz_fara_cui(dict(pfbody, tert_pf=False))
    default_status, default_negative = refuz_fara_cui({k: v for k, v in pfbody.items() if k != 'tert_pf'})
    _open(pg)
    pfstate = lambda: pg.evaluate(JS_PF, BIFA)
    initial = pfstate()
    on = off = None
    if initial["count"]==1:
        _fill(pg, day, after)
        pg.locator(TOP+"#em-nume").fill(PF)
        check = pg.locator(TOP + 'input[data-f7-observat="pf"]')
        def switch(wanted):
            if check.is_checked()!=wanted:
                pg.locator(TOP + 'label[data-f7-label="pf"]').click()
            _frame(pg)
            return pfstate()
        on = switch(True)
        off = switch(False)
        active = switch(True)
    from_ui=bool(on and active["checked"] and active["blocked"] and not off["blocked"]
                 and pg.evaluate(js("return painted(button)&&!inactive(button)")))
    # Preserve the PF screen before the success acknowledgment changes the form.
    scene = {'initial': initial, 'on': on, 'off': off, 'negative': neg, 'negative_status': st, 'default_negative': default_negative, 'default_status': default_status}
    snap(pg, folder, 'e.3', z, scene)
    n0 = count()
    if from_ui:
        try:
            ps, pr, wire = submit(pg, origin, path)
        except BrowserTimeout:
            raise ValueError("Bifa PF este prezentă, dar trimiterea formularului nu a fost observată")
    else:
        wire = dict(pfbody, tert_pf=True)
        ps, pr = _api(pg, path, wire)
    if ps not in (200,422) or (ps==422 and not any(FARA_CUI in x for x in messages(pr))):
        raise ValueError("Răspuns PF străin probei")
    ok = invoice(sql, schema, ps, pr, PF, '') and count() == n0 + 1
    scene.update(positive=ok,positive_status=ps,from_ui=from_ui,wire=wire.get("tert_pf") is True and
                 wire.get("tert_cui") in (None,"") and wire.get("tert_nume")==PF)
    scene.update(facturi_inainte=n0, facturi_dupa=count(), factura_id=pr.get("factura_id") if isinstance(pr,dict) else None)
    store['e.3'][z] = scene
    # An edited but unissued PF form retains a server-side draft across browser contexts.
    if initial["count"]==1 and (not from_ui or ps!=200):
        remaining_modal = pg.locator("#refuz-nevazut:visible")
        if remaining_modal.count():
            remaining_modal.get_by_role("button", name="Am înțeles", exact=True).click()
        cancel=pg.locator(TOP+"#em-renunta")
        cancel.click()
        with pg.expect_response(lambda r:r.request.method=="DELETE" and
                                uri_matches(r.url,origin,f"/tenants/{tid}/ciorne-formular/factura")) as cleared:
            pg.get_by_role('button', name='Da, renunț la factură', exact=True).click()
        if not cleared.value.ok:
            raise ValueError("Ciorna de probă nu a fost retrasă")

def test_fundatie_17_5_F7(browser,capsys):
    from conftest import BAZA, CAPTURI, Ecran, sesiune, sql
    from core.ceas_proba import MOMENT_REF
    from e2e_ferestre_17_5_Q5 import origine_proba
    origin = origine_proba(BAZA)
    if sql("SELECT current_database()")[0][0]!="iconta_test":
        raise ValueError("Proba de emitere cere iconta_test")
    rows = sql('SELECT id,schema_name,cui FROM public.tenants WHERE nume=%s', (FIRMA,))
    if len(rows)!=1 or str(rows[0][2])!=CUI_F1 or not re.fullmatch(r"tenant_[0-9]+",rows[0][1]):
        raise ValueError("Identitatea F1 diferă de fixtură")
    tid, schema, _ = rows[0]
    folder = Path(CAPTURI) / LOT
    folder.mkdir(parents=True, exist_ok=True)
    store = {i: {} for i in IDS}
    errors = {}
    try:
        for dim in DIM:
            w, h = dim
            ctx = browser.new_context(viewport={'width': w, 'height': h}, locale='ro-RO')
            try:
                ctx.clock.set_fixed_time(MOMENT_REF)
                ctx.add_init_script(sesiune(CONT_PROBA))
                pg = ctx.new_page()
                Ecran(pg, 'f7').acasa()
                if origine_proba(pg.url)!=origin:
                    raise ValueError("Originea paginii diferă de instanța izolată")
                measure(pg, sql, schema, origin, tid, folder, dim, dates(MOMENT_REF.date()), store)
            finally:
                ctx.close()
        verdict = valideaza(store, folder)
    except Exception as exc:
        errors['colectare'] = str(exc)[:500]
        raise
    finally:
        for n,data in [("masuri",store),("erori",errors),("partiale",{k:list(v) for k,v in store.items() if len(v)!=2})]:
            (folder / (n + '.json')).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    with capsys.disabled():
        for i,v in verdict.items():
            print('VERDICT', i, 'trece' if v else 'pica', flush=True)
    assert all(verdict.values()), "F7_EMITE_FACTURA"
