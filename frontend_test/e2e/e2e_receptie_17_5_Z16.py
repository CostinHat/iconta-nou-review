"""Recepție pe profilul sintetic al lotului, serial, în Chromium."""
import json
import os
import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from conftest import alege_tipul, alege_perioada
from core.mediu_test import verifica
from e2e_meniuri_17_5_CAT import sesiune_izolata
from e2e_pilot_17_5_F157 import firm, home, window

F1 = "F1 Comert Stoc SRL"
F7 = "F7 Preluare Test SRL"
TOP = ".fereastra-overlay:not(.fundal) "


@pytest.fixture
def pagina(browser):
    verifica(os.environ)
    email = os.getenv("EMAIL_TEST", "dovada.71507@sesiuneab.test")
    with sesiune_izolata(browser, email, 1366, 768) as ctx:
        def local(route):
            if urlsplit(route.request.url).hostname in ("localhost", "127.0.0.1", "::1"):
                route.continue_()
            else:
                route.abort()
        ctx.route("**/*", local)
        with ctx.new_page() as pg:
            pg.set_default_timeout(12000)
            yield pg


def deschide(pg, card, pasi=(), firma=F1):
    firm(pg, firma, card)
    w = window(pg)
    for pas in pasi:
        if pas.startswith("text="):
            w.get_by_role("button", name=re.compile(pas[5:], re.I)).first.click()
        else:
            w.locator(pas).first.click()
    return w



@pytest.fixture
def srl_nou():
    from conftest import firma_noua
    yield from firma_noua()

def salveaza_vector(pagina,w,ic):
    """Completează regimul obligatoriu al SRL-ului numai unde e gol, salvează și așteaptă răspunsul rutei de vector."""
    for id_,val in (("regim_fiscal","profit"),("platitor_tva","nu"),("operatiuni_ic",ic)):
        e=w.locator("#vf-"+id_)
        if not e.input_value():e.select_option(val,force=True)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/vector")) as raspuns:
        w.locator("#df-salveaza").click()
    assert raspuns.value.ok,raspuns.value.text()
    pagina.wait_for_load_state("networkidle")

def test_AC851_data_codului_special(pagina,srl_nou):
    w = deschide(pagina,"datefirma",firma=srl_nou["nume"])
    w.locator("button[data-fila=tva]").click()
    w.locator("#df-fila-tva").wait_for()
    zona = w.locator("#df-fila-tva")
    assert zona.get_by_text("Înregistrată art. 317",exact=False).count()
    alege=zona.locator("#df-inreg_art317, #vf-inreg_art317")
    alege.wait_for(state="attached")
    if alege.count():
        val=alege.locator("option").filter(has_text=re.compile("^Da$")).get_attribute("value")
        alege.select_option(val,force=True)
    data=zona.get_by_label(re.compile("dat.*(317|cod.*special)|317.*(dat|încep)",re.I))
    assert data.count()==1, zona.inner_text()
    data.fill("2026-08-01")
    salveaza_vector(pagina,w,"da")
    with db.get_conn(srl_nou["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT de_la::text FROM vector_fiscal_perioade WHERE obligatie='317'")
        assert c.fetchall()==[("2026-08-01",)]
    w=deschide(pagina,"datefirma",firma=srl_nou["nume"])
    w.locator("button[data-fila=tva]").click()
    expect(w.get_by_label(re.compile("dat.*(317|cod.*special)|317.*(dat|încep)",re.I))).to_have_value("2026-08-01")

def test_AC867_formularul_complet_fara_raspunsuri(pagina):
    w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"])
    def alege(id_,val):
        w.locator("#"+id_).evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}));}",val)
    alege("pm-tara","RO")
    for id_,val in [("pm-cui","403005055"),("pm-furnizor","Furnizor Z3"),
        ("pm-adresa","Strada Probe"),("pm-oras","București"),("pm-serie","Z3"),("pm-numar","Z3-867"),
        ("pm-data","2026-10-25"),("pm-l1-descriere","Energie"),("pm-l1-cantitate","1"),
        ("pm-l1-um","serv"),("pm-l1-pret","87"),("pr-cont","605")]:
        w.locator("#"+id_).fill(val)
    w.locator("#pm-l1-cota option[value='21']").wait_for(state="attached")
    alege("pm-l1-cota","21")
    b=w.locator("#pm-valideaza")
    assert b.evaluate("e => e.disabled || e.getAttribute('aria-disabled')==='true' || e.dataset.cadruInactiv==='1'"),w.inner_text()

def test_AC867_martor_formular_gol(pagina):
    w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"])
    b=w.locator("#pm-valideaza")
    assert b.evaluate("e => e.disabled || e.getAttribute('aria-disabled')==='true' || e.dataset.cadruInactiv==='1'")
from decimal import Decimal
from core import db


def operatiune(pagina, nume, cheie):
    w=deschide(pagina,"operatiuni",firma=nume)
    b=w.locator(f'button[data-op="{cheie}"]')
    b.wait_for(state="attached")
    if not b.is_visible():
        grup=b.evaluate("e=>e.closest('.op-grup').dataset.frecventa")
        w.locator(f'.rap-tab[data-grup="{grup}"]').click()
    b.click()
    return w


def nota(cur, data, descriere, debit, credit, suma, document=None):
    cur.execute("INSERT INTO inregistrari(data,descriere,sursa,status,document_ref) VALUES(%s,%s,'manual','validata',%s) RETURNING id",(data,descriere,document))
    nid=cur.fetchone()[0]
    cur.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,%s,%s,%s)",(nid,debit,credit,suma))
    return nid


def explicatie_langa(camp, alte=()):
    """F7: textul AFIȘAT lângă un câmp – elementele din aria-describedby sau, în lipsa lor, eticheta/rândul câmpului fără
    opțiunile lui. Un text ascuns (hidden, display:none, visibility:hidden, opacitate zero, fără suprafață) nu este o explicație
    pentru contabil. `alte` = selectorii celorlalte întrebări: explicația afișată în dreptul altei întrebări nu se atribuie acesteia."""
    return camp.evaluate("""(e,alte)=>{
        const afisat=x=>{if(!x||!x.isConnected)return false;const r=x.getBoundingClientRect();if(r.width<=1||r.height<=1)return false;
            for(let n=x;n&&n.nodeType===1;n=n.parentElement){const c=getComputedStyle(n);
                if(c.display==='none'||c.visibility==='hidden'||c.visibility==='collapse'||parseFloat(c.opacity)===0)return false}
            return true};
        // Un fragment de text este lizibil dacă are culoare (nu transparentă, nu culoarea fondului) și dacă în centrul cutiei lui
        // se află chiar elementul care îl poartă. Încercarea se face cu pointer-events readus la «auto» pe lanțul lui, ca să nu
        // depindă de cine primește clicul. Textul decupat, acoperit, împins ori scos din fereastră nu trece.
        const culoare=v=>{const m=(v||'').match(/[\\d.]+/g)||[];return {r:+m[0]||0,g:+m[1]||0,b:+m[2]||0,a:m.length>3?+m[3]:1}};
        // Fondul efectiv de sub text: straturile de fundal ale strămoșilor, compuse de jos în sus peste albul paginii. Un card
        // translucid peste alb rămâne aproape alb. Culoarea textului se compune la rândul ei peste acest fond.
        const peste=(s,f)=>({r:s.r*s.a+f.r*(1-s.a),g:s.g*s.a+f.g*(1-s.a),b:s.b*s.a+f.b*(1-s.a),a:1});
        const fond=x=>{const straturi=[];for(let n=x;n&&n.nodeType===1;n=n.parentElement){const c=culoare(getComputedStyle(n).backgroundColor);
                if(c.a>0)straturi.push(c);if(c.a>=1)break}
            return straturi.reverse().reduce((f,s)=>peste(s,f),{r:255,g:255,b:255,a:1})};
        const colorat=p=>{const st=getComputedStyle(p),f=fond(p),c=peste(culoare(st.webkitTextFillColor||st.color),f);
            return Math.abs(c.r-f.r)+Math.abs(c.g-f.g)+Math.abs(c.b-f.b)>60};
        const pictat=n=>{const g=document.createRange();g.selectNodeContents(n);const r=g.getClientRects()[0];
            if(!r||r.width<=1||r.height<=1||!colorat(n.parentElement))return false;
            const lant=[];for(let e=n.parentElement;e&&e.nodeType===1;e=e.parentElement){
                if(getComputedStyle(e).pointerEvents==='none'){lant.push([e,e.style.getPropertyValue('pointer-events'),e.style.getPropertyPriority('pointer-events')]);e.style.setProperty('pointer-events','auto','important')}}
            const lovit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
            for(const [e,v,pr] of lant){if(v)e.style.setProperty('pointer-events',v,pr);else e.style.removeProperty('pointer-events')}
            return lovit===n.parentElement};
        const text=x=>{x.scrollIntoView({block:'center',inline:'nearest'});let out='';const w=document.createTreeWalker(x,NodeFilter.SHOW_TEXT);
            for(let n=w.nextNode();n;n=w.nextNode()){const p=n.parentElement;
                if(!p||!n.nodeValue.trim()||p.closest('select,option,textarea,script,style')||!afisat(p)||!pictat(n))continue;out+=' '+n.nodeValue}
            return out.replace(/\\s+/g,' ').trim()};
        const rand=x=>x.closest('label,.camp,.rand,.grup-camp')||x.parentElement;
        // Stăpâna unei explicații, în ordinea citirii: ultima întrebare al cărei rând începe la nivelul explicației ori mai sus;
        // între întrebări de pe același rând, cea mai apropiată pe orizontală.
        const stapana=(s,intrebari)=>{const r=s.getBoundingClientRect(),cy=(r.top+r.bottom)/2,cx=(r.left+r.right)/2;
            const toate=intrebari.map(q=>({q,b:rand(q).getBoundingClientRect()}));
            let sus=toate.filter(c=>c.b.top<=cy);
            if(!sus.length)sus=toate.slice().sort((a,b)=>a.b.top-b.b.top).slice(0,1);
            const varf=Math.max(...sus.map(c=>c.b.top));
            const lateral=b=>cx<b.left?b.left-cx:(cx>b.right?cx-b.right:0);
            return sus.filter(c=>varf-c.b.top<=4).sort((a,b)=>lateral(a.b)-lateral(b.b))[0].q};
        const descrise=(e.getAttribute('aria-describedby')||'').split(/\\s+/).map(i=>document.getElementById(i)).filter(Boolean);
        const surse=descrise.length?descrise:[e.closest('label,.camp,.rand,.grup-camp')||e.parentElement];
        const celelalte=alte.map(s=>document.querySelector(s)).filter(x=>x&&x!==e);
        const parti=[];
        for(const s of surse){if(!afisat(s))continue;
            if(!(rand(e).contains(s)||s.contains(e))&&stapana(s,[e,...celelalte])!==e)continue;
            const t=text(s);if(t)parti.push(t)}
        return parti.join(' ')}""",list(alte))


def spune_ce_lipseste(text):
    """F7: explicația unei întrebări fără răspuns îi cere contabilului răspunsul. Eticheta simplă a întrebării ori un marcaj
    static («obligatoriu», «necesar») nu este o explicație."""
    return bool(re.search(r"alege|selecteaz|completeaz|r[ăa]spunde|lipse[șs]te",text or "",re.I))


def cod_special(c, activ, de_la="2026-08-01"):
    """F4: scrie numai perioada de valabilitate a codului art. 317 din vectorul fiscal; indicatorul din profil îl stabilește
    apelantul, în același scenariu. Un martor care pretinde cod activ are perioada 317 de la data dovedită; martorul fără cod
    nu are nicio perioadă. Istoricul incomplet (indicator fără perioadă) este cazul separat al AC851 și se construiește numai acolo."""
    c.execute("DELETE FROM vector_fiscal_perioade WHERE obligatie='317'")
    if activ:
        c.execute("INSERT INTO vector_fiscal_perioade(obligatie,de_la) VALUES('317',%s)",(de_la,))


def verifica_linii_exacte(linii, asteptate):
    """F5: mulțimea liniilor contabile este exact cea așteptată, cu multiplicități (o linie dublată cade)."""
    norm=lambda xs:sorted((str(d),str(c),Decimal(str(s))) for d,c,s in xs)
    assert norm(linii)==norm(asteptate),(sorted(linii),sorted(asteptate))


def verifica_linii_pe_note(linii, asteptate):
    """F5: fiecare notă are exact liniile ei. `linii` = [(id_nota, debit, credit, suma)]; `asteptate` = {id_nota: [(debit, credit, suma)]}.
    Liniile decontării puse pe altă notă, o notă fără linii ori o notă în plus cad, chiar dacă totalul pe conturi este corect."""
    norm=lambda xs:sorted((str(d),str(c),Decimal(str(s))) for d,c,s in xs)
    citite={}
    for nid,d,c,suma in linii:
        citite.setdefault(nid,[]).append((d,c,suma))
    assert {k:norm(v) for k,v in citite.items()}=={k:norm(v) for k,v in asteptate.items()},(citite,asteptate)


def verifica_legaturi_note(alocari, asteptate, exact_note=None):
    """F5: legăturile extrasului se citesc din câmpurile structurate, nu ca text.
    `asteptate` = {id_nota: (suma, rol)}; `exact_note` = lista exactă din inregistrari_ids, dacă se cere."""
    assert isinstance(alocari,dict),alocari
    if exact_note is not None:
        ids=alocari.get("inregistrari_ids")
        assert isinstance(ids,list) and all(type(i) is int for i in ids) and sorted(ids)==sorted(exact_note),(ids,exact_note)
    if asteptate:
        rand=alocari.get("alocari")
        assert isinstance(rand,list) and len(rand)==len(asteptate),rand
        citite={}
        for a in rand:
            assert isinstance(a,dict) and type(a.get("inregistrare_id")) is int,a
            assert a["inregistrare_id"] not in citite,("legătură dublată",rand)
            citite[a["inregistrare_id"]]=(Decimal(str(a["suma"])),a.get("rol"))
        assert citite=={k:(Decimal(str(s)),r) for k,(s,r) in asteptate.items()},(citite,asteptate)


def numere_normalizate(text):
    """Textul ecranului cu numerele aduse la o singură scriere: fără separatorul de mii, cu virgulă la zecimale (4.900 → 4900, 784.00 → 784,00)."""
    t=text.replace("\u00a0"," ").replace("\u202f"," ")
    # Grupele de câte trei cifre despărțite prin spațiu (2 900,00 · 464 000,00) sunt un singur număr.
    t=re.sub(r"(?<![\d,.])\d{1,3}(?: \d{3})+(?!\d)",lambda g:g.group(0).replace(" ",""),t)
    t=re.sub(r"(?<=\d)\.(?=\d{3}(?!\d))","",t)
    return re.sub(r"(?<=\d)\.(?=\d{1,2}(?!\d))",",",t)


# Forma fixată a estimării (contract AC862): «Profit impozabil» și «Impozit estimat» stau fiecare în câmpul lui, iar valoarea întreagă
# a câmpului este o singură sumă cu semn, în lei. Unitatea – lei ori RON – stă lângă valoare ori în eticheta câmpului. Calculele
# explicative stau separat, în afara câmpului.
CAMPURI_FISCALE={"profit":r"profit\s+impozabil","impozit":r"impozit\s+estimat"}
SUMA_CAMP=r"(?:\+\s*|(?P<semn>(?:[-\u2212\u2013]|minus\s)\s*))?(?P<numar>\d+(?:,\d{1,2})?)(?:\s*(?P<unitate>lei|ron))?"


DESPARTITOR_CAMPURI=r"\s*;\s*|(?:^|\s+)[\u00b7|](?:\s+|$)"


# Numele celorlalți indicatori ai ecranului de calcul; rândul care începe cu unul dintre ele este câmpul aceluia, nu valoarea celui de deasupra.
ALT_INDICATOR=re.compile(r"\b(?:excedent|venit|cheltuiel|profit|impozit|pierdere|rezultat|curs|baz[ăa]|total|surs[ăa]|perioad)",re.I)


def campuri_fiscale(text,strict=False):
    """Citirea textului unui singur element. Recepția de ecran nu citește textul ferestrei: folosește `campuri_fiscale_in_zona`, care
    găsește în pagină elementul fiecărui câmp. `strict` (folosit acolo, pe textul elementului care poartă eticheta): rândul de sub o
    etichetă fără valoare este valoarea ei, oricum ar fi scrisă, afară de cazul în care începe cu eticheta completă a altui indicator.
    {câmp: [(valoarea vizibilă întreagă, unitatea din etichetă)]}. Câmpul începe cu eticheta lui – cu unitatea între paranteze, dacă
    o poartă – și ține până la sfârșitul rândului ori până la despărțitorul dintre câmpuri («;», « · », « | »). Dacă pe rândul
    etichetei nu mai stă nimic, valoarea este rândul următor (dt/dd, celule una sub alta)."""
    randuri=[r.strip() for r in numere_normalizate(text).splitlines() if r.strip()]
    gasite={c:[] for c in CAMPURI_FISCALE}
    for i,rand in enumerate(randuri):
        for segment in re.split(DESPARTITOR_CAMPURI,rand):
            for camp,model in CAMPURI_FISCALE.items():
                # Eticheta se încheie cu «:», «=», celula următoare ori sfârșitul rândului; «Impozit estimat anterior» este alt câmp.
                m=re.match(r"(?:"+model+r")(?:\s*\(\s*(lei|ron)\s*\))?\s*(?:[:=\t]\s*(.*)|\s+(?=[+\-\u2212\u2013\d])(.*)|)$",segment.strip(),re.I|re.S)
                if not m:continue
                valoare=(m.group(2) or m.group(3) or "").strip()
                                # Rândului valorii i se aplică aceiași despărțitori: «464,00 | Excedent: 4.900,00 lei» are valoarea 464,00.
                # Ce stă sub etichetă este valoarea câmpului, oricum ar fi scrisă («784,00 lei (provizoriu)»), afară de cazul în care
                # rândul de dedesubt este alt câmp: o etichetă urmată de «:», «=» ori de celula valorii ei («Excedent: 4.900,00 lei»)
                # ori numele altui indicator al ecranului înaintea sumei lui («Excedent 4.900,00 lei»).
                if not valoare and i+1<len(randuri):
                    dedesubt=re.split(DESPARTITOR_CAMPURI,randuri[i+1])[0].strip()
                    alt_camp=(ETICHETA_DISTINCTA.match(dedesubt) if strict else
                              re.match(r"[^\d:=\t]*[^\d:=\t\s][^\d:=\t]*[:=\t]",dedesubt) or ALT_INDICATOR.search(re.split(r"\d",dedesubt)[0]))
                    if not alt_camp:valoare=dedesubt
                gasite[camp].append((valoare,(m.group(1) or "").lower()))
    return gasite


# Câmpurile fiscale în pagină. Câmpul curent se recunoaște după eticheta lui întreagă – «Impozit estimat», «Profit impozabil», cu
# unitatea între paranteze și «:» ori «=», dacă le poartă – ori după reperul lui; «Impozit estimat anterior» este alt indicator,
# în orice formă de asociere. Fiecare instanță vizibilă se găsește prin:
# 1. reperul produsului: data-camp="impozit-estimat", data-camp="profit-impozabil" pe elementul valorii;
# 2. aria-label ori aria-labelledby pe elementul valorii;
# 3. eticheta <label> legată de elementul valorii (for ori control cuprins);
# 4. elementul care poartă textul etichetei: dacă blocul lui de text mai conține ceva, valoarea este restul liniei etichetei ori,
#    când linia este goală, linia imediat următoare din același bloc; dacă blocul conține numai eticheta, valoarea este elementul
#    legat structural de ea – dd după dt; celula următoare din rândul tabelului ori, sub un cap de coloană, celula de dedesubt;
#    celula următoare dintr-o grilă ori dintr-un rând flex, dacă stă pe același rând afișat și nu poartă numele altui indicator.
#    Doi copii ai aceluiași părinte ori succesiunea în DOM pe două rânduri de grilă nu sunt o asociere.
# Două legături către același element se numără o dată, la fel legătura către o celulă și cea către singurul control din ea; două
# elemente de valoare distincte sunt două câmpuri și se judecă amândouă, și când afișează aceeași sumă.
# Valoarea este ce vede contabilul în elementul asociat: textul afișat și valoarea controalelor vizibile din el, și când sunt doar
# pentru citire. Un element ascuns nu afișează nimic. Suma altui indicator rămâne la acel indicator.
REPERE_FISCALE={"profit":"profit-impozabil","impozit":"impozit-estimat"}
JS_CAMPURI_FISCALE=r"""(z,[modele,repere])=>{
  const viz=e=>e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden';
  const CTL='input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=button]):not([type=submit]),textarea,select';
  const vctl=e=>e.matches('select')?(e.selectedOptions[0]?e.selectedOptions[0].text:''):e.value;
  // textul afișat al elementului, cu valoarea fiecărui control vizibil la locul lui («464,00» din input, apoi « lei»)
  const cu_controale=e=>{if(!viz(e))return '';if(e.matches(CTL))return vctl(e);let t='';
    for(const n of e.childNodes){if(n.nodeType===3)t+=n.textContent;else if(n.nodeType===1){if(n.matches('br')){t+='\n';continue}
      const bloc=!getComputedStyle(n).display.startsWith('inline');t+=(bloc?'\n':'')+cu_controale(n)+(bloc?'\n':'')}}
    return t};
  const val=e=>!viz(e)?'':e.matches(CTL)?vctl(e):[...e.querySelectorAll(CTL)].some(viz)?cu_controale(e).replace(/[ \t]+/g,' ').trim():(e.innerText||'');
  const toate=[z,...z.querySelectorAll('*')];const out={};
  for(const [camp,src] of Object.entries(modele)){
    const re=new RegExp(src,'i');
    const intreaga=new RegExp('^\\s*(?:'+src+')\\s*(?:\\(\\s*(?:lei|ron)\\s*\\))?\\s*[:=]?\\s*$','i');
    const gasite=[];const vazute=new Set();const instante=new Map();
    // Instanța valorii: când elementul asociat (celulă, dd, element numit) conține un singur element de valoare vizibil – control,
    // output ori elementul cu reper – legăturile către el și către elementul care îl conține descriu aceeași instanță.
    // Fiecare legătură se rezolvă până la controalele de valoare vizibile. Un singur control: celula, reperul intermediar și
    // controlul sunt aceeași instanță, la orice adâncime. Mai multe controale: câte o instanță pentru fiecare, și pentru cel gol;
    // valorile lor nu se alătură. Fără controale ori output: singurul element cu reper din elementul asociat, altfel elementul.
    // un output vizibil este o instanță de valoare ca orice control, și când este gol
    const ELEM=CTL+',output';
    const controale=v=>v.matches(ELEM)?[v]:[...v.querySelectorAll(ELEM)].filter(viz);
    const cheie=v=>{const cs=controale(v);if(cs.length===1)return cs[0];if(cs.length>1)return null;
      const inauntru=[...v.querySelectorAll('[data-camp]')].filter(viz);return inauntru.length===1?inauntru[0]:v};
    const noteaza=(k,v,et,cum)=>{vazute.add(v);vazute.add(k);
      if(!instante.has(k))instante.set(k,{elemente:[],etichete:[],cum});
      const i=instante.get(k);i.elemente.push(v);if(et)i.etichete.push(et)};
    const pune=(et,v,cum)=>{const k=cheie(v);
      if(k===null){vazute.add(v);for(const c of controale(v))noteaza(c,c,et,cum)}else noteaza(k,v,et,cum)};
    const purtatori=toate.filter(e=>viz(e)&&re.test(e.innerText||'')&&![...e.children].some(c=>viz(c)&&re.test(c.innerText||'')));
    for(const e of z.querySelectorAll('[data-camp="'+repere[camp]+'"]'))if(viz(e)){
      const p=purtatori.find(q=>!e.contains(q)&&intreaga.test(q.innerText||''));
      pune(e.getAttribute('aria-label')||(p?p.innerText:'')||'',e,'reper')}
    const nume_aria=e=>{const al=e.getAttribute('aria-label');if(al!==null)return al;
      const ids=(e.getAttribute('aria-labelledby')||'').split(/\s+/).filter(Boolean).map(i=>document.getElementById(i)).filter(Boolean);
      return ids.length?ids.map(x=>x.innerText||x.textContent||'').join(' '):null};
    for(const e of toate){const n=nume_aria(e);if(n!==null&&intreaga.test(n)&&viz(e))pune(n,e,'aria')}
    const etichetate=new Set(toate.flatMap(e=>(e.getAttribute('aria-labelledby')||'').split(/\s+/).filter(Boolean)));
    for(const e of purtatori){
      if([...vazute].some(v=>v.contains(e)))continue;
      if(e.id&&etichetate.has(e.id))continue;
      const L=e.closest('label');
      if(L&&z.contains(L)){
        const c=L.control||(L.htmlFor&&document.getElementById(L.htmlFor))||L.querySelector('input,select,textarea,output');
        const propriu=[...L.childNodes].filter(n=>!(n.nodeType===1&&n.matches('input,select,textarea,output'))).map(n=>n.textContent||'').join(' ');
        // eticheta cu «for» indică un singur element; eticheta care cuprinde valoarea indică fiecare control vizibil din ea
        const cuprinse=L.htmlFor?[]:[...L.querySelectorAll(CTL+',output')].filter(viz);
        if(c){if(intreaga.test(propriu))for(const x of (cuprinse.length?cuprinse:[c]))pune(propriu,x,'label');continue}}
      let b=e;while(b!==z&&b.parentElement&&getComputedStyle(b).display.startsWith('inline'))b=b.parentElement;
      const text=b.innerText||'';
      if(!intreaga.test(text)){
        // blocul care cuprinde un element de valoare deja găsit este eticheta lui scrisă în același rând, nu alt câmp
        const inauntru=[...instante.keys()].filter(k=>b.contains(k));
        if(inauntru.length===1&&cheie(b)===inauntru[0]){pune(text,b,'rand');continue}
        if(!vazute.has(b)&&!inauntru.length){vazute.add(b);gasite.push({eticheta:text,text:text,cum:'text'})}continue}
      let x=b;
      while(x!==z&&!x.matches('td,th,dt')&&x.parentElement&&x.parentElement!==z&&x.parentElement.children.length===1&&intreaga.test(x.parentElement.innerText||''))x=x.parentElement;
      let v=x.nextElementSibling;while(v&&v.matches('br,hr'))v=v.nextElementSibling;
      let legat;
      if(x.matches('dt'))legat=!!(v&&v.matches('dd'));
      else if(x.matches('td,th')){
        // capul de coloană (în thead, cu scope="col" ori într-un rând numai de th, urmat de alt rând) își are valoarea dedesubt
        const tr=x.parentElement,sect=tr.parentElement;
        const urm=tr.nextElementSibling||(sect.matches('thead')&&sect.nextElementSibling?sect.nextElementSibling.querySelector('tr'):null);
        const coloana=x.matches('th')&&(x.scope==='col'||sect.matches('thead')||(x.scope!=='row'&&[...tr.children].every(c=>c.matches('th'))))&&!!urm;
        if(coloana){v=urm.children[x.cellIndex]||null;legat=!!v}else legat=!!(v&&v.matches('td,th'))}
      else{const d=x.parentElement?getComputedStyle(x.parentElement):null;
        const celule=!!d&&(d.display.endsWith('grid')||(d.display.endsWith('flex')&&d.flexDirection.startsWith('row')));
        // în grilă ori în rândul flex, celula valorii stă pe același rând afișat cu eticheta și nu poartă numele altui indicator
        let pe_rand=false;if(v&&celule){const r=x.getBoundingClientRect(),q=v.getBoundingClientRect();pe_rand=q.bottom>r.top+1&&q.top<r.bottom-1}
        const alt_nume=v?nume_aria(v):null;
        legat=!!v&&celule&&pe_rand&&(alt_nume===null||intreaga.test(alt_nume))}
      if(legat)pune(text,v,'vecin');else gasite.push({eticheta:text,valoare:'',cum:'nelegat'})}
    // fiecare instanță se citește o singură dată, din elementul cel mai cuprinzător care o indică (celula cu unitatea de lângă control)
    for(const i of instante.values()){
      const afara=i.elemente.find(e=>i.elemente.every(x=>x===e||e.contains(x)||!x.contains(e)))||i.elemente[0];
      const cu_unitate=i.etichete.find(t=>/\(\s*(?:lei|ron)\s*\)/i.test(t));
      gasite.push({eticheta:cu_unitate||i.etichete[0]||'',valoare:val(afara),cum:i.cum})}
    out[camp]=gasite}
  return out}"""


# Etichetele complete ale indicatorilor ecranului de calcul. În textul unui element, numai o asemenea etichetă, urmată de «:», «=»,
# de celula valorii ori singură pe rând, deschide câmpul următor; «Impozit estimat provizoriu: 784,00 lei» ori «Estimare
# provizorie: 784,00 lei» de sub eticheta impozitului sunt valoarea ei.
ETICHETA_DISTINCTA=re.compile(r"(?:profit\s+impozabil|impozit\s+estimat|excedent\w*|venit\w*\s+scutit\w*|venituri\s+(?:economice|neimpozabile|scutite)|cheltuieli\s+aferente\w*|curs\w*(?:\s+\w+){0,3})"
                              r"(?:\s*\(\s*(?:lei|ron|eur)\s*\))?\s*(?:[:=\t]|$)",re.I)


def campuri_fiscale_in_zona(zona):
    """{câmp: [(valoarea afișată în elementul câmpului, unitatea din etichetă)]} pentru câmpurile vizibile din zonă."""
    brut=zona.evaluate(JS_CAMPURI_FISCALE,[CAMPURI_FISCALE,REPERE_FISCALE])
    gasite={c:[] for c in CAMPURI_FISCALE}
    for camp,lista in brut.items():
        for g in lista:
            unitate=re.search(r"\(\s*(lei|ron)\s*\)",g.get("eticheta") or "",re.I)
            unitate=unitate.group(1).lower() if unitate else ""
            if g["cum"]=="text":
                citite=campuri_fiscale(g["text"],strict=True)[camp]
                if not citite:
                    # eticheta nu deschide segmentul («Rezultat – Impozit estimat: 784,00 lei»): valoarea este restul segmentului ei;
                    # «Impozit estimat anterior: …» rămâne alt câmp.
                    for rand in numere_normalizate(g["text"]).splitlines():
                        for segment in re.split(DESPARTITOR_CAMPURI,rand):
                            m=re.search(r"(?:"+CAMPURI_FISCALE[camp]+r")(?:\s*\(\s*(lei|ron)\s*\))?\s*(?:[:=\t]\s*(.*)|\s*(?=[+\-\u2212\u2013\d])(.*)|)$",segment.strip(),re.I)
                            if m:citite.append(((m.group(2) or m.group(3) or "").strip(),(m.group(1) or "").lower()))
                gasite[camp]+=citite
                continue
            valoare=numere_normalizate(g.get("valoare") or "").strip()
            # blocul care scrie eticheta și elementul valorii pe același rând: eticheta completă din față nu face parte din valoare
            valoare=re.sub(r"^(?:"+CAMPURI_FISCALE[camp]+r")(?:\s*\(\s*(?:lei|ron)\s*\))?\s*[:=]?\s*(?=$|[+\-\u2212\u2013\u2014\d])","",valoare,flags=re.I)
            # după ce elementul a fost identificat ca valoare a câmpului, textul lui întreg este valoarea: un prefix («Impozit estimat
            # provizoriu: 784,00 lei») nu o mută la alt indicator
            gasite[camp].append((valoare,unitate,g["cum"]))
    # Eticheta nelegată de niciun element de valoare este câmpul gol numai când câmpul nu are nicăieri un element al valorii.
    for camp,lista in gasite.items():
        legate=[x[:2] for x in lista if len(x)==2 or x[2]!="nelegat"]
        gasite[camp]=legate or [x[:2] for x in lista][:1]
    return gasite


def fara_taxa_numerica_in_zona(zona):
    """F6, pe ecran: cu cheltuielile necompletate fereastra spune că estimarea nu se poate face, iar câmpul «Impozit estimat» lipsește
    ori nu afișează nicio sumă – nici zero, nici o sumă cu explicație. Sumele altor indicatori nu sunt judecate aici."""
    text=zona.inner_text();norm=numere_normalizate(text)
    assert re.search(EXPLICATIE_ESTIMARE,norm,re.I),text
    assert re.search(NUMESTE_CHELTUIELILE,norm,re.I),("explicația nu spune că trebuie completate cheltuielile",text)
    cu_suma=[v for v,_ in campuri_fiscale_in_zona(zona)["impozit"] if re.search(r"\d",v)]
    assert not cu_suma,("câmpul «Impozit estimat» are o valoare deși cheltuielile lipsesc",cu_suma,text)


def rezultat_fiscal_in_zona(zona,profit):
    """F6, pe ecran: câmpurile «Profit impozabil» și «Impozit estimat» apar fiecare o singură dată, iar valoarea afișată în elementul
    fiecăruia este o singură sumă în lei, exact cea calculată: profitul și impozitul de 16% pe acest profit."""
    text=zona.inner_text();campuri=campuri_fiscale_in_zona(zona)
    for camp,nume,asteptat in (("impozit","Impozit estimat",Decimal(profit)*Decimal("0.16")),("profit","Profit impozabil",Decimal(profit))):
        assert len(campuri[camp])==1,("câmpul «%s» apare o singură dată"%nume if campuri[camp] else "câmpul «%s» lipsește"%nume,campuri[camp],text)
        citit=suma_campului(*campuri[camp][0],nume)
        assert citit==asteptat,("valoarea câmpului «%s» nu este cea calculată"%nume,str(asteptat),str(citit),text)


def suma_campului(valoare,unitate_eticheta,ce):
    """Suma în lei a unui câmp: valoarea lui întreagă este un singur număr cu semn, cu unitatea lei ori RON lângă el ori în etichetă.
    Altă monedă, două numere, un calcul ori o explicație în câmp cad."""
    m=re.fullmatch(SUMA_CAMP,valoare.strip().rstrip(".;,").strip(),re.I)
    assert m,("câmpul «%s» nu este o singură sumă în lei"%ce,valoare)
    assert m.group("unitate") or unitate_eticheta,("câmpul «%s» nu își arată unitatea (lei ori RON)"%ce,valoare)
    v=Decimal(m.group("numar").replace(",","."))
    return -v if m.group("semn") else v


NUMESTE_CHELTUIELILE=r"(?:complet|introdu|adaug|lips|trece)[^\n]{0,80}cheltuiel|cheltuiel[^\n]{0,80}(?:complet|introdu|adaug|lips)"
EXPLICATIE_ESTIMARE=r"estimare[^\n]{0,80}(?:indisponibil|incomplet|nu (?:se )?poate)|completeaz[ăa][^\n]{0,80}cheltuieli"


def numar_camp(valoare):
    """Valoarea numerică scrisă într-un câmp (0, 0,00, 2000, 2.000,00)."""
    return Decimal(numere_normalizate(valoare.strip() or "x").replace(",",".")) if re.fullmatch(r"[\d.,]+",valoare.strip()) else None


def fara_taxa_numerica(text):
    """Pe textul unui singur element (calibrări și martori istorici); ecranul se judecă prin `fara_taxa_numerica_in_zona`.
    F6: cu cheltuielile necompletate ecranul spune că estimarea nu se poate face, iar câmpul «Impozit estimat» lipsește ori nu
    conține nicio sumă. Sumele altor câmpuri nu sunt judecate aici."""
    norm=numere_normalizate(text)
    assert re.search(EXPLICATIE_ESTIMARE,norm,re.I),text
    assert re.search(NUMESTE_CHELTUIELILE,norm,re.I),("explicația nu spune că trebuie completate cheltuielile",text)
    cu_suma=[v for v,_ in campuri_fiscale(text)["impozit"] if re.search(r"\d",v)]
    assert not cu_suma,("câmpul «Impozit estimat» are o valoare deși cheltuielile lipsesc",cu_suma,text)


def rezultat_fiscal(text, profit):
    """Pe textul unui singur element (calibrări și martori istorici); ecranul se judecă prin `rezultat_fiscal_in_zona`.
    F6: câmpurile «Profit impozabil» și «Impozit estimat» apar fiecare o singură dată, iar suma fiecăruia, în lei, este exact cea
    calculată: profitul și impozitul de 16% pe acest profit."""
    taxa=Decimal(profit)*Decimal("0.16")
    campuri=campuri_fiscale(text)
    for camp,nume,asteptat in (("impozit","Impozit estimat",taxa),("profit","Profit impozabil",Decimal(profit))):
        assert len(campuri[camp])==1,("câmpul «%s» apare o singură dată"%nume if campuri[camp] else "câmpul «%s» lipsește"%nume,campuri[camp],text)
        citit=suma_campului(*campuri[camp][0],nume)
        assert citit==asteptat,("valoarea câmpului «%s» nu este cea calculată"%nume,str(asteptat),str(citit),text)


def test_AC849_serviciu_D301_sinteza_si_XML(pagina,srl_nou):
    from base64 import b64decode
    from xml.etree import ElementTree as ET
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET inreg_art317=true,platitor_tva=false,adresa='Strada Probe',oras='Bucuresti',judet='B',banca='BCR',iban='RO49AAAA1B31007593840000', declarant_nume='Test',declarant_prenume='Ana',declarant_functie='Administrator' WHERE id=1")
        cod_special(c,True)
        c.execute("""INSERT INTO d301_operatiuni(an,luna,tip,nr_doc,data_doc,val_valuta,tip_valuta,curs,tva,partener_tara,partener_cod,partener_den)
                     VALUES(2026,8,5,'UE-Z3','15.08.2026',2000,'EUR',5,2100,'DE','123456789','Partener Z3')""")
    w=deschide(pagina,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for()
    alege_tipul(pagina,"d301",zona=TOP)
    alege_perioada(pagina,2026,luna=8,zona=TOP);w.locator("#dec-continua").click()
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/d301/valideaza")) as rezultat:
        w.locator("#d301-regen").click()
    rasp=rezultat.value
    if not rasp.ok:
        raise RuntimeError(f"Pregătirea dosarului D301: HTTP {rasp.status}: {rasp.text()[:450]}")
    rad=ET.fromstring(b64decode(rasp.json()["xml_b64"]))
    datorat=Decimal(2000)*5*Decimal(".21")
    assert Decimal(rad.attrib["tva4"])==datorat
    expect(w).to_contain_text(re.compile("TVA total",re.I),timeout=45000)
    text=w.inner_text()
    assert re.search(r"TVA total[^\n]*2\.100,00",text,re.I) and not re.search(r"TVA total[^\n]*4\.200,00",text,re.I),text


PLATI=[("Plata impozit salarii","444",650),("Plata TVA speciala D301","446",2100),
       ("Plata CAS","4315",2500),("Plata CASS","4316",1000),("Plata CAM","436",225),("Plata impozit micro","4418",940)]


def csv_extras(date):
    """Extrasul probei ca fișier CSV de bancă: plățile (sume negative) pe Debit, încasările pe Credit, toate din 03.11.2026."""
    suma=lambda v:("%.2f"%abs(Decimal(str(v)))).replace(".",",")
    return ("Data;Detalii;Debit;Credit\n"+"".join("03.11.2026;%s;%s;%s\n"%(t,suma(v) if Decimal(str(v))<0 else "",suma(v) if Decimal(str(v))>0 else "") for t,v in date)).encode("utf-8")


def linii_banca(f,date):
    """Extrasul intră prin importul nativ al Băncii (core.uc_tenants.banca_rec_import, corpul rutei de import din ecran):
    fișierul este citit de parserul de extrase și fiecare linie este clasificată după descriere înainte de potrivire.
    Scrierea directă în reconciliere sărea peste clasificare, deci propunerile nu erau cele ale produsului."""
    import json
    from core import uc_tenants
    assert all(";" not in t and "\n" not in t for t,_ in date),date
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid=c.fetchone()[0]
        c.execute("SELECT id FROM public.tenants WHERE schema_name=%s",(f["schema"],));tenant_id=c.fetchone()[0]
    raspuns=uc_tenants.banca_rec_import(tenant_id,csv_extras(date),"extras-sintetic-Z3.csv",{"uid":uid})
    rez=raspuns if isinstance(raspuns,dict) else json.loads(raspuns.body)
    assert not rez.get("cere_alegere") and not rez.get("refuz_cont"),rez
    assert "rezumat" in rez,rez   # la reimport liniile se regăsesc ca «deja»: numărul lor îl judecă fiecare test
    return rez


def linie_extras(w,f,titlu):
    """Rândul din Bancă al liniei de extras cu exact această descriere, găsit după ID-ul ei («Plata CAS» nu este «Plata CASS»)."""
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT id FROM extras_linii WHERE descriere=%s",(titlu,));iduri=c.fetchall()
    assert len(iduri)==1,("linia de extras nu este unică după descriere",titlu,iduri)
    rand=w.locator('tbody[data-linie-id="%d"]'%iduri[0][0])
    expect(rand).to_have_count(1)
    return rand


def stare_note(f):
    """Datele contabile persistente ale tuturor notelor firmei, integral: fiecare notă cu toate coloanele ei (număr, factură,
    dată, stare, document, explicație, sursă) și fiecare linie cu identificatorul și toate coloanele ei (conturi, sumă,
    partener_cui, partener_nume și orice altă coloană a tabelei). O notă nouă, schimbată, mutată în altă lună, trecută în altă
    stare ori cu partenerul unei linii înlocuit se vede."""
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        return citeste_stare_note(c)


def citeste_stare_note(c):
    c.execute("SELECT i.id,to_jsonb(i)::text FROM inregistrari i ORDER BY i.id");note=c.fetchall()
    c.execute("SELECT l.inregistrare_id,l.cont_debit,l.cont_credit,l.suma,l.id,to_jsonb(l)::text FROM inregistrari_linii l ORDER BY l.inregistrare_id,l.id");linii=c.fetchall()
    return note,linii


def importa_din_ecran(pagina,w,date):
    """Același CSV, încărcat de contabil prin controlul de fișier al Băncii: martorul durabil al legăturii dintre buton și importator."""
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/banca/reconciliere/import")) as raspuns:
        w.locator("#bk-fisier").set_input_files({"name":"extras-sintetic-Z3.csv","mimeType":"text/csv","buffer":csv_extras(date)})
    assert raspuns.value.ok,raspuns.value.text()[:300]
    rez=raspuns.value.json()
    assert not rez.get("cere_alegere") and not rez.get("refuz_cont") and rez["rezumat"]["total"]==len(date),rez.get("rezumat")
    return rez


def nota_noua(inainte,dupa):
    """Singura notă apărută între două stări: (id, liniile ei). Altă notă schimbată, ștearsă ori o a doua notă nouă cad."""
    note0,linii0=inainte;note1,linii1=dupa
    vechi={n[0] for n in note0}
    assert [n for n in note1 if n[0] in vechi]==note0,("o notă existentă a fost schimbată ori ștearsă",note0,note1)
    assert [l for l in linii1 if l[0] in vechi]==linii0,("liniile unei note existente au fost schimbate",)
    noi=[n[0] for n in note1 if n[0] not in vechi]
    assert len(noi)==1,("se aștepta o singură notă nouă",noi)
    return noi[0],[(l[1],l[2],Decimal(str(l[3]))) for l in linii1 if l[0]==noi[0]]


def test_AC852_platile_bugetare_din_banca(pagina,srl_nou):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=false,inreg_art317=true,regim_fiscal='micro' WHERE id=1")
        cod_special(c,True)
        for t,cont,suma in PLATI:
            nota(c,"2026-10-30","Sold "+cont,"641" if cont=="444" else "635",cont,suma)
    # Referința se ia după soldurile inițiale și înaintea importului: nici importul, nici deschiderea Băncii, nici afișarea
    # propunerilor nu scriu și nu schimbă vreo notă.
    initial=stare_note(f)
    w=deschide(pagina,"banca",firma=f["nume"])
    assert stare_note(f)==initial,"deschiderea Băncii a scris în contabilitate"
    # Extrasul este încărcat din ecran, prin controlul de fișier al Băncii.
    importa_din_ecran(pagina,w,[(t,-v) for t,_,v in PLATI])
    w.locator("tbody[data-linie-id]").first.wait_for()
    assert stare_note(f)==initial,"importul extrasului a scris ori a schimbat o notă"
    gresite=[]
    for titlu,cont,suma in PLATI:
        text=linie_extras(w,f,titlu).inner_text()
        if not re.search(r"\b"+cont+r"\s*=\s*5121\b",text):
            gresite.append((titlu,suma,cont,text))
    assert not gresite,gresite
    # Propunerea nu scrie nimic. Dosarul 3: fiecare confirmare a contabilului scrie o singură notă, cu contul propus și suma plății.
    assert stare_note(f)==initial,"afișarea propunerilor a scris în contabilitate"
    inainte=initial
    for titlu,cont,suma in PLATI:
        linie=linie_extras(w,f,titlu)
        buton=linie.get_by_role("button",name=re.compile(r"^\s*Contează\s+"+cont+r"\s*=\s*5121\b"))
        if not (buton.count() and buton.first.is_visible()):linie.locator(".tn-deschide").click()
        expect(buton,f"Confirmarea plății «{titlu}» pe {cont} = 5121").to_have_count(1)
        with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/conteaza")) as raspuns:
            buton.click()
        assert raspuns.value.ok,(titlu,raspuns.value.text()[:300])
        dupa=stare_note(f)
        _,linii_noi=nota_noua(inainte,dupa)
        assert linii_noi==[(cont,"5121",Decimal(suma))],(titlu,cont,suma,linii_noi)
        inainte=dupa
        expect(linie_extras(w,f,titlu)).to_be_visible()


def test_AC868_decontare_POS_document_si_repartitie(pagina,srl_nou):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        nota(c,"2026-11-02","Raport Z 001 vânzări","5125","701",3330)
        nota(c,"2026-11-02","Raport Z 001 bacșiș","461","462",150)
    total=3330+150
    linii_banca(f,[("Decontare POS raport Z 001",total)])
    w=deschide(pagina,"banca",firma=f["nume"])
    linie=w.locator("tbody[data-linie-id]").filter(has_text="Decontare POS raport Z 001")
    linie.locator(".tn-deschide").click()
    expect(linie.locator(".tn-detaliu")).to_be_visible()
    expect(linie).to_contain_text(re.compile("5125|542|fără potrivire",re.I))
    text=linie.inner_text()
    assert "5125" in text and "542" not in text and re.search("împarte|repartiz|aloc",text,re.I),text
    assert "3.480,00" in text


def test_AC853_doua_facturi_din_aceeasi_fereastra(pagina,srl_nou):
    from e2e_bloc_b import _firma_gata,_asigura_serie,_client,_linie
    f=srl_nou;_firma_gata(f);_asigura_serie(f)
    w=deschide(pagina,"facturi",["#fac-emite"],f["nume"])
    for nr,pret in enumerate((100,50),1):
        _client(pagina);_linie(pagina,0,f"Serviciul {nr}",2,pret)
        w.locator("#em-emite").click()
        expect(w.locator("#em-rezultat.em-bun")).to_contain_text("242,00" if nr==1 else "121,00",timeout=30000)
        if nr==1:
            nou=w.get_by_role("button",name=re.compile("factură nouă",re.I))
            expect(nou).to_have_count(1)
            expect(nou).to_be_visible()
            assert nou.count()==1 and nou.is_visible(),w.inner_text()
            nou.click()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT numar,total FROM facturi WHERE directie='emisa' ORDER BY id")
        valori=c.fetchall()
    assert len({n for n,_ in valori})==2 and [s for _,s in valori]==[242,121],valori


def test_AC860_inregistrare_230_in_operatiuni_ONG(pagina,srl_nou):
    with db.get_conn(srl_nou["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET forma_juridica='ALTA',baza_contabila='ONG',platitor_tva=false WHERE id=1")
        c.execute("SELECT forma_juridica,baza_contabila FROM firma_profil WHERE id=1");assert c.fetchone()==("ALTA","ONG")
    w=operatiune(pagina,srl_nou["nume"],"ong")
    w.locator("#op-operatie").select_option("venit",force=True)
    w.locator("#op-data").fill("2026-11-20");w.locator("#op-suma").fill("4000")
    w.locator("#op-sursa").select_option("banca",force=True)
    tip=w.locator("#op-fel"); opt=tip.locator("option").filter(has_text=re.compile(r"230|redirec",re.I))
    assert opt.count()==1,tip.all_inner_texts()
    tip.select_option(value=opt.get_attribute("value"),force=True)
    w.locator("#op-trimite").click();pagina.wait_for_load_state("networkidle");expect(w).not_to_contain_text("Se lucrează")
    expect(w).to_contain_text("7388")
    assert "5121" in w.inner_text() and "4.000" in w.inner_text(),w.inner_text()


def test_AC862_scutirea_ONG_pe_ecran(pagina,srl_nou):
    with db.get_conn(srl_nou["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET forma_juridica='ALTA',baza_contabila='ONG',platitor_tva=false WHERE id=1")
        c.execute("SELECT forma_juridica,baza_contabila FROM firma_profil WHERE id=1");assert c.fetchone()==("ALTA","ONG")
    w=operatiune(pagina,srl_nou["nume"],"ong")
    w.locator("#op-operatie").select_option("scutire",force=True)
    w.locator("#op-data").fill("2026-11-30")
    w.locator("#op-venituri_economice").fill("16000")
    w.locator("#op-venituri_neimpozabile").fill("111000")
    w.locator("#op-curs_eur").fill("5")
    b=w.locator("#op-trimite")
    assert re.search("calcul",b.inner_text(),re.I) and "not" not in b.inner_text().casefold(),b.inner_text()
    b.click()
    expect(w).to_contain_text("4.900")
    fara_taxa_numerica_in_zona(w)
def test_AC847_regim_micro_fara_conditie_de_salariat(pagina,srl_nou):
    f=srl_nou
    w=deschide(pagina,"datefirma",firma=f["nume"])
    w.locator("button[data-fila=tva]").click()
    regim=w.locator("#vf-regim_fiscal")
    regim.select_option("micro",force=True)
    expect(w.locator("#df-fila-tva")).to_contain_text(re.compile("salariat|mandat",re.I))
    t=w.locator("#df-fila-tva").inner_text()
    assert re.search(r"salariat|mandat",t,re.I) and re.search(r"condiți|eligib|echival",t,re.I),t
    regim.select_option("profit",force=True)
    assert not w.get_by_text(re.compile("confirmă.*condiția de salariat",re.I)).is_visible()


@pytest.mark.parametrize("bun,platitor", [(False,False),(True,False),(False,True)],ids=["serviciu_317","bun_317","platitor_normal"])
def test_AC850_serviciu_UE_la_codul_special(pagina,srl_nou,bun,platitor):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET inreg_art317=%s,platitor_tva=%s WHERE id=1",(not platitor,platitor))
        cod_special(c,not platitor)
        c.execute("DELETE FROM vector_fiscal_perioade WHERE obligatie='tva'")
        if platitor:c.execute("INSERT INTO vector_fiscal_perioade(obligatie,de_la) VALUES('tva','2026-01-01')")
    w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"],f["nume"])
    w.locator("#pm-tara").fill("DE")
    w.locator("#pm-tara").press("Tab")
    w.locator("#pm-furnizor").fill("Servicii IT DE")
    w.locator("#pm-l1-descriere").fill("Consultanță")
    w.locator("#pm-l1-pret").fill("10000")
    t=w.inner_text()
    natura=w.get_by_role("button",name=re.compile("^bun(?:uri)?$" if bun else "^servici[ui]+$",re.I))
    et=w.get_by_label(re.compile("natura|bun sau serviciu",re.I))
    assert natura.count() or et.count(),"Factura UE nu cere natura bun/serviciu"
    if natura.count():natura.first.click()
    else:
        opt=et.first.locator("option").filter(has_text=re.compile("bun" if bun else "servici",re.I)).first
        et.first.select_option(opt.get_attribute("value"))
    for k,v in [("cui","DE136695976"),("numar","D3-850"),("data","2026-08-15"),("adresa","Berlin 1"),("oras","Berlin"),("l1-cantitate","1"),("l1-um","buc" if bun else "ore")]:
        w.locator("#pm-"+k).fill(v)
    w.locator("#pr-cont").fill("371" if bun else "628")
    cota=w.locator("#pm-l1-cota");expect(cota).to_be_enabled();cota.select_option("21")
    pagina.wait_for_load_state("networkidle")
    intrebare=w.locator("#pr-platitor")
    if intrebare.is_visible():
        expect(intrebare).to_be_enabled();intrebare.select_option("true")
    expect(w.locator("#pm-valideaza")).to_be_enabled()
    text=w.inner_text()
    assert "D390" in text and ("D301" in text if not platitor else "D300" in text)
    assert re.search(r"D390[^\n]{0,60}\b"+("A" if bun else "S")+r"\b",text,re.I),text
    assert re.search(r"(?:tip|secțiun)[^\n]{0,20}"+("1" if bun else "5"),text,re.I) if not platitor else "invers" in text.lower()
    w.locator("#pm-valideaza").click();w.page.locator("#ca-ok").click()
    expect(w).to_contain_text(re.compile("validat|înregistrat",re.I))
    cont="371" if bun else "628"
    linii={(cont,"401",10000),("4426" if platitor else cont,"4427" if platitor else "446",2100)}
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("""SELECT l.cont_debit,l.cont_credit,l.suma FROM inregistrari_linii l JOIN inregistrari i ON i.id=l.inregistrare_id
            JOIN facturi f ON f.id=i.factura_id WHERE f.numar='D3-850'""");actual=c.fetchall()
    assert len(actual)==2 and set(actual)==linii,(linii,actual)
    for deb,cre,suma in linii:
        assert re.search(deb+r"\s*=\s*"+cre,w.inner_text()) and f"{suma:,}".replace(",",".") in w.inner_text()


def test_AC854_suma_negativa_explica_stornarea(pagina,srl_nou):
    w=deschide(pagina,"jurnal",["#j-nota-noua"],srl_nou["nume"])
    for sel,val in [("#je-desc","Storno taxă"),("#je-doc","D3-854"),(".je-deb","635"),(".je-cre","446"),(".je-sum","-2100")]:
        w.locator(sel).first.fill(val)
    w.locator("#je-salveaza").click()
    expect(w).to_contain_text(re.compile("pozitiv|storn|negativ",re.I))
    t=w.inner_text()
    assert re.search(r"storn",t,re.I) and re.search(r"1802|2634",t),t
    with db.get_conn(srl_nou["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT COUNT(*) FROM inregistrari WHERE document_ref='D3-854'")
        assert c.fetchone()==(0,)


def test_AC863_vectorul_ONG_cu_optiune_D112(pagina,srl_nou):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET baza_contabila='ONG',platitor_tva=false WHERE id=1")
    w=deschide(pagina,"datefirma",firma=f["nume"])
    w.locator("button[data-fila=tva]").click()
    regim=w.locator("#vf-regim_fiscal");regim.wait_for(state="attached")
    opt=regim.locator("option").filter(has_text=re.compile("nonprofit|fără scop|asociație",re.I))
    assert opt.count()==1,regim.locator("option").all_inner_texts()
    regim.select_option(value=opt.get_attribute("value"),force=True)
    assert re.search("D112",w.inner_text(),re.I) and re.search("trimestrial",w.inner_text(),re.I),w.inner_text()


def test_AC859_conturile_din_planul_ONG(pagina,srl_nou):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET baza_contabila='ONG',platitor_tva=false WHERE id=1")
    ruta_plan = f"/tenants/{f['tenant_id']}/plan-conturi"
    with pagina.expect_response(lambda r: r.request.method == "GET" and r.url.endswith(ruta_plan), timeout=60000) as incarcare:
        w=deschide(pagina,"planconturi",firma=f["nume"])
    assert incarcare.value.ok, incarcare.value.status
    cauta=w.get_by_role("textbox", name="Caută cont", exact=True)
    expect(cauta).to_be_editable(timeout=60000)
    for cont,denumire in [("1211","fără scop"),("1213","economic"),("7388","alte venituri")]:
        lista=w.locator("#pcf-lista")
        cauta.fill(cont, timeout=60000)
        expect(cauta).to_have_value(cont)
        rand = lista.locator(f'[data-simbol="{cont}"]')
        gol = lista.get_by_text(f'Niciun cont cu „{cont}”', exact=False)
        # Așteaptă un rezultat pentru contul tastat, inclusiv răspunsul explicit de listă goală.
        expect(rand.or_(gol).first).to_be_visible(timeout=60000)
        assert rand.count() == 1, (cont, lista.inner_text())
        expect(rand).to_contain_text(re.compile(re.escape(denumire), re.I))


def test_AC861_incasarile_ONG_deja_contate(pagina,srl_nou):
    f=srl_nou
    operatii=[("Cotizație membru Z3","731",8000),("Donație Z3","733",3000),
              ("Sponsorizare Z3","733",6000),("Redirecționare 230 Z3","7388",4000)]
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET baza_contabila='ONG',platitor_tva=false WHERE id=1")
        for t,cont,v in operatii:nota(c,"2026-11-03",t,"5121",cont,v)
    linii_banca(f,[(t,v) for t,_,v in operatii])
    w=deschide(pagina,"banca",firma=f["nume"])
    gresite=[]
    for titlu,_,v in operatii:
        r=linie_extras(w,f,titlu);r.locator(".tn-deschide").click()
        text=r.inner_text()
        if not re.search("not[aeă] existent|deja contat|asociază.*not",text,re.I):
            gresite.append((titlu,v,text))
    assert sum(o[2] for o in operatii)==21000 and not gresite,gresite


@pytest.mark.parametrize("pret", [999,1000,1001])
@pytest.mark.parametrize("cale", ["ecran","serviciu"])
def test_AC848_preaviz_la_factura_care_depaseste_plafonul(pagina,srl_nou,patron,pret,cale):
    from e2e_bloc_b import _firma_gata,_asigura_serie,_client
    f=srl_nou;_firma_gata(f);_asigura_serie(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=false,regim_fiscal='micro' WHERE id=1")
        c.execute("DELETE FROM vector_fiscal_perioade WHERE obligatie='tva'")
        c.execute("""INSERT INTO facturi(numar,data_emitere,total,total_lei,tva,directie,status,tert_nume,tert_cui)
            VALUES('D3-848','2026-09-01',394000,394000,0,'emisa','emisa','Client Z3','14399840') RETURNING id""")
        fid=c.fetchone()[0]
        c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva,valoare_neta,cont_venit) VALUES(%s,'Servicii',1,394000,0,394000,'704')",(fid,))
        nid=nota(c,"2026-09-01","Contare D3-848","4111","704",394000)
        c.execute("UPDATE inregistrari SET factura_id=%s WHERE id=%s",(fid,nid))
        for idx,st in enumerate(("ciorna","anulata")):
            c.execute("""INSERT INTO facturi(numar,data_emitere,total,total_lei,tva,directie,status,tert_nume,tert_cui)
                VALUES(%s,'2026-09-10',2000,2000,0,'emisa',%s,'Client Z3','14399840')""",("Z3-EXC-"+str(idx),st))
        c.execute("""INSERT INTO facturi(numar,data_emitere,total,total_lei,tva,directie,status,tert_nume,tert_cui)
            VALUES('Z3-ACTIV','2026-09-11',4000,4000,0,'emisa','emisa','Client Z3','14399840') RETURNING id""")
        activ=c.fetchone()[0]
        c.execute("""INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva,valoare_neta,cont_venit)
            VALUES(%s,'Cedare imobilizare corporală',1,4000,0,4000,'7583')""",(activ,))
        nota(c,"2026-09-11","Cedare imobilizare Z3-ACTIV","461","7583",4000,document="Z3-ACTIV")
        c.execute("INSERT INTO produse(denumire,um,pret_unitar,cota_tva,sursa,confirmat) VALUES ('Servicii de consultanță','ore',1000,0,'manual',true)")
    plafon=395000;baza=394000;dupa=baza+pret
    if cale=="serviciu":
        from e2e_bloc_a import _api
        rezultat=_api(patron,"POST",f"/tenants/{f['tenant_id']}/facturi/emite",{
            "tert_nume":"Client Z3","tert_cui":"14399840","tert_adresa":"Str. Probe","tert_tara":"RO","tert_judet":"B",
            "tert_oras":"București","moneda":"RON","data_emitere":"2026-09-20","data_scadenta":"2026-09-30","tip_operatiune":"normal",
            "linii":[{"descriere":"Servicii de consultanță","cantitate":1,"um":"ore","pret_unitar":pret,"cota_tva":0,"cota_propusa":0}]})
        resp,body=rezultat["status"],rezultat["json"]
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT total FROM facturi WHERE tert_nume='Client Z3' AND data_emitere='2026-09-20'");scris=c.fetchall()
        if dupa>plafon:
            assert not scris and re.search("plafon|scutire|înregistr",str(body),re.I),(resp,body,scris)
        else:
            assert 200<=resp<300 and scris==[(pret,)],(resp,body,scris)
        return
    w=deschide(pagina,"facturi",["#fac-emite"],f["nume"]);_client(pagina)
    w.locator("#em-data").fill("2026-09-20");w.locator("#em-data").dispatch_event("change")
    for k,v in [("descriere","Servicii de consultanță"),("cantitate","1"),("um","ore"),("pret_unitar",str(pret))]:
        w.locator("#em-l0-"+k).fill(v)
    w.locator("#em-l0-pret_unitar").blur()
    t=w.inner_text()
    assert "394.000" in t and "395.000" in t and f"{dupa:,}".replace(",",".") in t,(dupa,t)
    assert re.search(r"(?<!\d)"+str(abs(plafon-dupa))+r"(?:,00)?\s*(?:lei|leu|RON)",t,re.I) and re.search(r"rămas|diferen|peste plafon|depăș",t,re.I) and re.search(r"aprop|plafon",t,re.I)
    camp=w.locator("#em-l0-pret_unitar")
    # la câmpul numeric se citește valoarea pe care o citește aplicația: „1.000” acolo înseamnă un leu
    ramas=Decimal(str(camp.evaluate("e=>e.valueAsNumber"))) if camp.get_attribute("type")=="number" else suma_din_camp(camp.input_value())
    assert ramas==Decimal(str(pret)),("prețul completat s-a schimbat",ramas,pret)
    if dupa>plafon:
        avertizare=w.locator("#em-plafon-scutire")
        expect(avertizare,"Avertizarea de plafon de lângă «Emite»").to_be_visible(timeout=6000)
        assert re.search(INDRUMARE_PLAFON,avertizare.inner_text(),re.I),("avertizarea nu spune, în aceeași frază, ce face contabilul",avertizare.inner_text())
    b=w.locator("#em-emite")
    assert (b.is_disabled() or b.get_attribute("aria-disabled")=="true" or b.get_attribute("data-cadru-inactiv")=="1")== (dupa>plafon),(pret,t)


def lipsa_explicatie_blocare(text, cu_drept=True):
    """None când ecranul spune luna blocată și pasul următor; altfel ce lipsește. Cine are dreptul citește cum se deblochează luna;
    cine nu îl are citește că administratorul o deblochează."""
    if not (re.search(r"blocat|[iî]nchis",text,re.I) and re.search(r"noiembrie|11[./]2026|2026-11",text,re.I)):
        return "nu spune că luna 11/2026 este blocată"
    if cu_drept:
        return None if re.search(r"redesch|debloc",text,re.I) else "nu spune cum se deblochează luna"
    pas=r"administrator[^\n]{0,80}(?:redesch|debloc)|(?:redesch|debloc)[^\n]{0,80}administrator"
    return None if re.search(pas,text,re.I) else "nu spune că luna o deblochează administratorul"


PAS_PLAFON=r"(?:date(?:le)? firm[aă]|vector(?:ul)? fiscal|formular(?:ul)? 0?(?:10|700)|declara[tț]ia de (?:men[tț]iuni|[iî]nregistrare))"
_FAPTA=r"\b(?:actualiz|modific|complet|deschide|mergi|intr[aă]|depun|depus|trece|treci|schimb|verific|rezolv|solu[tț]ion|corect|înregistreaz|alege)\w*"
# fapta și locul ei în aceeași frază: o etichetă din meniu, singură pe rândul ei, nu este o îndrumare
INDRUMARE_PLAFON=r"(?:%s[^\n.;]{0,100}%s|%s[^\n.;]{0,100}%s)"%(_FAPTA,PAS_PLAFON,PAS_PLAFON,_FAPTA)


def suma_din_camp(text):
    """Valoarea numerică dintr-un câmp de sumă, scrisă 1001, 1001,00 sau 1.001,00."""
    t=re.sub(r"\s","",text or "")
    if "," in t:t=t.replace(".","").replace(",",".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+",t):t=t.replace(".","")
    return Decimal(t) if re.fullmatch(r"-?\d+(\.\d+)?",t) else None


def factura_cu_alocare(f, primita):
    from core import reconciliere_api
    from core.test_lot10_tva_incasare import _factura, _conteaza
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=true,tva_la_incasare=true,cont_venit_implicit='704' WHERE id=1")
        c.execute("INSERT INTO tva_incasare_perioade(de_la,pana_la) VALUES('2026-10-01','2026-11-30')")
        directie = "primita" if primita else "emisa"
        id_ = _factura(c,"PRE-A" if primita else "DOS401","2026-10-02",directie,5000)
        _conteaza(cn,id_)
        if not primita:
            corecta = _factura(c,"PRE-B","2026-10-03",directie,5000)
            _conteaza(cn,corecta)
        for suma in ([3025,1000] if primita else [6050]):
            c.execute("INSERT INTO extras_linii(data,descriere,suma,tip) VALUES('2026-11-02','Alocare dosar 4',%s,%s) RETURNING id",(suma,"plata" if primita else "incasare"))
            lid=c.fetchone()[0]
            r=reconciliere_api.conteaza(cn,f["schema"],lid,alocari=[dict(factura_id=id_,suma=suma)])
            if not r.get("inregistrari"):
                raise RuntimeError(f"Pregătire alocare {suma}: {r}")
    return lid


def test_AC845_schimba_documentul_aceleiasi_incasari(pagina,srl_nou):
    lid=factura_cu_alocare(srl_nou,False)
    w=deschide(pagina,"banca",firma=srl_nou["nume"])
    linie=w.locator(f'tbody[data-linie-id="{lid}"]')
    expect(linie).to_contain_text("6.050,00")
    linie.locator(".tn-deschide").click()
    corectie=linie.get_by_role("button",name=re.compile("schimb.*factura|realoc|corecteaz",re.I))
    assert corectie.count(),linie.inner_text()
    corectie.first.click()
    lista=w.get_by_text(re.compile("PRE-B")).filter(visible=True)
    expect(lista.first,"Factura PRE-B în lista de corecție").to_be_visible(timeout=6000)
    assert lista.count()>0,w.inner_text()
    lista.first.click()
    confirma=w.get_by_role("button",name=re.compile("confirm|aplic|salveaz",re.I)).last
    confirma.click()
    expect(w).to_contain_text("PRE-B")


def test_AC846_baza_ramasa_din_brut_si_TVA(pagina,srl_nou):
    factura_cu_alocare(srl_nou,True)
    w=deschide(pagina,"datefirma",firma=srl_nou["nume"])
    w.locator("button[data-fila=tva_incasare]").click()
    with pagina.expect_response(lambda r:"/tva-incasare/neexigibile?" in r.url) as raspuns:
        w.locator('button[data-iesire="2026-11-30"]').click()
    row=w.locator("#vf-tva-incasare-iesire-tabel tr").filter(has_text="PRE-A")
    expect(row).to_contain_text("351,45")
    f=next(d for d in raspuns.value.json()["facturi"] if d["numar"]=="PRE-A")
    rest=Decimal(6050)-3025-1000
    assert Decimal(f["baza_ramasa"])+Decimal(f["rest_neexigibil"])==rest,(f,rest,row.inner_text())


def actiune_a_firmei(w, nume):
    """Butonul de continuare spre vector din confirmarea creării firmei `nume` (#firme-creata) ori din rândul identificat al ei
    ([data-tenant-id]). Un buton al barei generale sau al altei firme nu se ia în seamă."""
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT id FROM public.tenants WHERE nume=%s",(nume,));tid=c.fetchone()[0]
    zona=w.locator('#firme-creata, [data-tenant-id="%s"]'%tid).filter(has_text=nume)
    butoane=zona.get_by_role("button",name=re.compile("vector fiscal|import date",re.I))
    for _ in range(60):
        for i in range(butoane.count()):
            if butoane.nth(i).is_visible():return butoane.nth(i)
        w.page.wait_for_timeout(100)
    return None


def test_AC855_indrumarea_dupa_crearea_firmei(pagina):
    from time import time_ns
    from conftest import cui_cu_control, PREFIX_FIRMA, _scoate_firmele_e2e
    nume=f"{PREFIX_FIRMA} Vector {time_ns()%10000000} SRL"
    home(pagina)
    pagina.locator("button.cab-card:has([data-cheie=firme])").click()
    window(pagina).locator("#opt-existente").click()
    window(pagina).locator("#firme-adauga").click()
    w=window(pagina)
    w.locator("#fn-tip").select_option("srl",force=True)
    w.locator("#fn-cui").fill(cui_cu_control(str(90000000+time_ns()%9000000)))
    w.locator("#fn-nume").fill(nume)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/tenants") as resp:
        w.locator("#fn-salveaza").click()
    data=resp.value.json()
    if "tenant_id" not in data:
        raise RuntimeError(f"Firma de probă nu a fost creată: {data}")
    try:
        w=window(pagina)
        expect(w).to_contain_text(nume)
        act=actiune_a_firmei(w,nume)
        assert act is not None,"Firma nouă «%s» nu are continuare spre vector lângă numele ei"%nume
        act.click()
        expect(window(pagina)).to_contain_text("Vector fiscal")
        expect(window(pagina)).to_contain_text(nume)
    finally:
        _scoate_firmele_e2e(data["tenant_id"])


def test_AC864_iesiri_CMP_pe_materii_prime(pagina,srl_nou):
    from core import stocuri_cv_api
    from core.test_lot10_tva_incasare import _factura
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET metoda_stoc='cantitativ_valoric' WHERE id=1")
        fid=_factura(c,"MATERIE-Z3","2026-10-01","primita",1000)
        c.execute("UPDATE factura_linii SET cont_cheltuiala='301',descriere='Materie Z3',cantitate=20,pret_unitar=50 WHERE factura_id=%s",(fid,))
        stocuri_cv_api.intrare_din_factura(cn,f["schema"],fid,"301","2026-10-01")
    w=deschide(pagina,"stocuri",["#cv-toggle",'[data-selectie="cv"]'],f["nume"])
    for cant in (12,4):
        if not w.locator("#cv-data").is_visible():w.locator('[data-selectie="cv"]').first.click()
        expect(w.locator("#cv-data")).to_be_visible()
        opt=w.locator("#cv-art option").filter(has_text="Materie Z3")
        expect(opt).to_have_count(1)
        w.locator("#cv-art").select_option(value=opt.get_attribute("value"))
        w.locator("#cv-cant").fill(str(cant));w.locator("#cv-data").fill("2026-10-25")
        w.locator("#cv-doc").fill("BC-Z3-"+str(cant))
        with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/stocuri/iesire")) as raspuns:
            w.locator("#cv-iesire").click()
        assert raspuns.value.ok,raspuns.value.text()
        pagina.wait_for_load_state("networkidle")
        suma=cant*50
        expect(w).to_contain_text(f"{suma},00 lei")
        assert re.search(r"601\s*=\s*301",w.inner_text()),w.inner_text()


def test_AC865_raport_Z_cu_bacsis(pagina,srl_nou):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET cont_venit_implicit='701',platitor_tva=true WHERE id=1")
    w=deschide(pagina,"raportz",firma=f["nume"])
    for id_, val in [("data","2026-10-25"),("nui","8000000001"),("nr","0042"),("11","8880"),("num","5700"),("card","3480"),("bonuri","80")]:
        w.locator("#z-"+id_).fill(val)
    b=w.get_by_label(re.compile("bac[sș]i[sș]",re.I))
    assert b.count()>=1,(5700+3480-8880,w.inner_text())
    b.first.fill("300")
    w.locator("#z-salveaza").click()
    expect(w.locator("#z-nota-linii")).to_contain_text("462")  # așteaptă nota întoarsă pentru acest raport
    expect(w).to_contain_text("701")
    assert re.search("462",w.inner_text()),w.inner_text()


def test_AC869_costul_obtinerii_are_consum_documentat(pagina,srl_nou):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("INSERT INTO retete(denumire) VALUES ('Lot standard Z3') RETURNING id")
        reteta_id=c.fetchone()[0]
        c.execute("INSERT INTO articole(denumire,um) VALUES ('Material Z3', 'kg') RETURNING id")
        articol_id=c.fetchone()[0]
        c.execute("INSERT INTO retete_linii(reteta_id,articol_id,cantitate) VALUES (%s,%s,0.10)",(reteta_id,articol_id))
        nota(c,"2026-10-20","Bon consum BC-Z3","601","301",200)
        nota(c,"2026-10-20","Manoperă M-Z3","641","421",60,document="M-Z3")
        nota(c,"2026-10-20","Energie E-Z3","605","401",40,document="E-Z3")
    w=operatiune(pagina,f["nume"],"productie")
    w.locator("#op-operatie").select_option("obtinere",force=True)
    for id_,val in [("data","2026-10-21"),("produs","Lot standard Z3"),("um","buc"),("cantitate","100"),("cost_standard","1"),("gestiune","Magazie")]:
        w.locator("#op-"+id_).fill(val)
    legatura=w.get_by_role("combobox",name=re.compile("consum|rețet|document",re.I))
    assert legatura.count() or w.get_by_text("BC-Z3",exact=False).count(),(100*1,200,w.inner_text())
    if legatura.count():
        opt=legatura.first.locator("option").filter(has_text="BC-Z3")
        expect(opt).to_have_count(1)
        legatura.first.select_option(value=opt.get_attribute("value"))
    expect(w).to_contain_text(re.compile(r"diferen.{0,30}100",re.I))
    for tip,doc in [("manoper","M-Z3"),("energi","E-Z3")]:
        camp=w.get_by_label(re.compile(tip,re.I)).first
        assert camp.count(),"Lipsește sursa pentru "+tip
        camp.select_option(camp.locator("option").filter(has_text=doc).first.get_attribute("value"))
    text=w.inner_text()
    assert "300,00" in text and re.search(r"diferen.{0,40}200",text,re.I|re.S),(200+60+40,100*1,text)
    motiv=w.get_by_label(re.compile("explic|justific",re.I)).last
    assert motiv.count() and motiv.is_visible()
    motiv.fill("Cost standard 100; diferență de preț 200 față de costul documentat.")
    reteta=w.get_by_role("combobox",name=re.compile("rețet",re.I)).first
    assert reteta.count(),"Lipsește alegerea rețetei pentru produsul finit"
    optiune=reteta.locator("option").filter(has_text="Lot standard Z3")
    assert optiune.count()==1
    reteta.select_option(optiune.get_attribute("value"))
    assert re.search(r"Material Z3",w.inner_text(),re.I)
    # aceeași linie de cost (605, E-Z3) aleasă și la consum contribuie o singură dată: 60+40+40 = 140 ar fi dublare
    if legatura.count() and legatura.first.locator("option").filter(has_text="E-Z3").count():
        legatura.first.select_option(legatura.first.locator("option").filter(has_text="E-Z3").first.get_attribute("value"))
        pagina.wait_for_load_state("networkidle")
        expect(w).not_to_contain_text("140,00")



@pytest.mark.parametrize("caz",["linie_unica","nota_mixta"])
def test_AC869_costul_salvat_fara_dublare(pagina,srl_nou,caz):
    """Aceeași linie de cost contribuie o singură dată. Se confirmă operația și se recitesc legăturile salvate."""
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        sursa=nota(c,"2026-10-20","Factură E-Z3","605","401",40,document="E-Z3")
        if caz=="nota_mixta":
            c.execute("INSERT INTO inregistrari_linii(inregistrare_id,cont_debit,cont_credit,suma) VALUES(%s,'601','301',60)",(sursa,))
        c.execute("UPDATE firma_profil SET metoda_stoc='cantitativ_valoric' WHERE id=1")
    total=Decimal(40 if caz=="linie_unica" else 100)
    w=operatiune(pagina,f["nume"],"productie")
    w.locator("#op-operatie").select_option("obtinere",force=True)
    for id_,val in [("data","2026-10-21"),("produs","Produs cost Z3"),("um","buc"),("cantitate","100"),("cost_standard","0.40" if caz=="linie_unica" else "1"),("gestiune","Magazie")]:
        w.locator("#op-"+id_).fill(val)
    energie=w.get_by_label(re.compile("energi",re.I)).first;consum=w.get_by_label(re.compile("consum",re.I)).first
    expect(energie,"Lipsește alegerea energiei ca sursă de cost").to_be_visible(timeout=6000)
    expect(consum,"Lipsește alegerea consumului ca sursă de cost").to_be_visible(timeout=6000)
    expect(energie.locator("option").filter(has_text="E-Z3"),"Factura E-Z3 în lista de energie").to_have_count(1)
    energie.select_option(energie.locator("option").filter(has_text="E-Z3").get_attribute("value"))
    dubla=consum.locator("option").filter(has_text="E-Z3")
    if dubla.count():
        consum.select_option(dubla.first.get_attribute("value"))
    motiv=w.get_by_label(re.compile("explic|justific",re.I)).last
    if motiv.count() and motiv.is_visible():
        motiv.fill("Probă: costul documentat al obținerii.")
    def legaturi():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT to_regclass('public.productie_legaturi')")
            if c.fetchone()[0] is None:return None
            c.execute("SELECT operatie_id,sursa_tip,sursa_id,cost FROM public.productie_legaturi WHERE tenant_id=(SELECT id FROM public.tenants WHERE schema_name=%s) AND sursa_tip<>'reteta'",(f["schema"],))
            return c.fetchall()
    raspunsuri=[]
    pagina.on("response",lambda x:raspunsuri.append(x) if x.request.method=="POST" and urlsplit(x.url).path.endswith("/nota-productie") else None)
    def trimite():
        # produsul poate opri dublarea în ecran (buton indisponibil ori clic fără cerere): atunci nu există răspuns
        inainte=len(raspunsuri);b=w.locator("#op-trimite")
        if b.is_enabled() and b.get_attribute("aria-disabled")!="true" and b.get_attribute("data-cadru-inactiv")!="1":b.click()
        for _ in range(100):
            if len(raspunsuri)>inainte:return raspunsuri[-1]
            pagina.wait_for_timeout(100)
        return None
    def stare_productie():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT id FROM inregistrari ORDER BY id");note=[x for x, in c.fetchall()]
            c.execute("SELECT inregistrare_id,cont_debit,cont_credit,suma FROM inregistrari_linii ORDER BY inregistrare_id,cont_debit,cont_credit,suma");linii=c.fetchall()
        return note,linii,legaturi() or []
    inainte=stare_productie()
    r=trimite()
    if r is None or not r.ok:
        # Prevenirea este admisă numai când aceeași linie a fost aleasă de două ori: explicație pe ecran, nimic scris, apoi o singură alegere.
        assert caz=="linie_unica" and dubla.count(),("salvarea a fost oprită fără dublare reală",caz,r and r.text(),w.inner_text())
        expect(w).to_contain_text(re.compile(r"(?:aceea[sș]i|o singur[aă] dat[aă]|de dou[aă] ori|dubl)",re.I),timeout=6000)
        assert stare_productie()==inainte,("refuzul a scris ceva",inainte,stare_productie())
        consum.select_option("")
        r=trimite()
    assert r is not None and r.ok,(r and r.text(),w.inner_text())
    noi=[x for x in stare_productie()[0] if x not in inainte[0]]
    assert len(noi)==1,("o singură operație trebuie să rezulte",noi)
    rand=legaturi()
    assert rand,"Nu s-au salvat legăturile costului"
    pe_sursa={}
    for x in rand:pe_sursa[x[1]]=pe_sursa.get(x[1],0)+x[3]
    assert sum(pe_sursa.values())==total,("costul salvat diferă de cel documentat",total,rand)
    if caz=="nota_mixta":
        assert pe_sursa=={"consum":Decimal(60),"energie":Decimal(40)},("60 pe consum și 40 pe energie",rand)
    assert {x[2] for x in rand}=={sursa} and len({x[0] for x in rand})==1,rand
    # ce vede contabilul după salvare este costul salvat
    expect(w).to_contain_text(re.compile(r"cost\w*\s+documentat\s*:?\s*%d(?:,00)?\s*(?:lei|RON)"%total,re.I),timeout=6000)
    # redeschidere: aceeași operație se recitește din baza firmei
    w=operatiune(pagina,f["nume"],"productie")
    assert legaturi()==rand


def test_AC857_balanța_ONG_dupa_inchiderea_lunara(pagina,srl_nou):
    from core import inchidere_lunara
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET baza_contabila='ONG',inchidere_lunara_121=true WHERE id=1")
        nota(c,"2026-11-02","Cotizație activitate fără scop patrimonial","5121","731",100)
        nota(c,"2026-11-03","Serviciu economic","4111","704",300)
        r=inchidere_lunara.inchide(cn,f["schema"],2026,11)
        if not r or not r.get("nota_id"):
            raise RuntimeError(f"Fixtura ONG nu are notă de închidere: {r}")
    w=deschide(pagina,"balanta",firma=f["nume"])
    expect(w.locator("#b-intro")).to_be_visible()
    for _ in range(24):
        intro=w.locator("#b-intro")
        t=intro.inner_text()
        perioada=re.search(r"(\d{2})/(\d{4})",t)
        if not perioada:
            raise RuntimeError(f"Balanța nu a afișat perioada: {t}")
        luna,an=map(int,perioada.groups())
        if (an,luna)==(2026,11):break
        w.locator("#b-next" if (an,luna)<(2026,11) else "#b-prev").click()
        expect(intro).not_to_contain_text(perioada.group(0))
    expect(w.locator("#b-intro")).to_contain_text("11/2026")
    for cont,val in [("1211",100),("1213",300)]:
        row=w.get_by_role("row").filter(has=pagina.get_by_text(cont,exact=True))
        assert row.count()==1,(cont,val,w.locator("table").first.inner_text())
        assert row.locator("td").last.inner_text().strip()==f"{val},00",row.inner_text()


def test_AC865_bonurile_D394_din_XML_si_din_sinteza(pagina,srl_nou):
    from base64 import b64decode
    from xml.etree import ElementTree as ET
    from core.test_ciorne_decont_17_5_W import _z
    from e2e_bloc_b import _firma_gata
    f=srl_nou;_firma_gata(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=true,tip_decont='lunar',platitor_tva_anaf_inceput='2026-01-01',caen='5611' WHERE id=1")
        from core.test_lot10_tva_incasare import _factura
        for numar,cui in [("M1","18547290"),("M2","14399840")]:
            _factura(c,numar,"2026-10-14","emisa",1000,21,cui=cui)
        nid=_z(c,"2026-10-25","0042",[(11,8000,880)],status="validata")
        c.execute("INSERT INTO rapoarte_z_amef(inregistrare_id,nui,nr_bonuri) VALUES (%s,'8000000001',80)",(nid,))
    w=deschide(pagina,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for()
    alege_tipul(pagina,"d394",zona=TOP)
    alege_perioada(pagina,2026,luna=10,zona=TOP)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/d394/valideaza")) as rezultat:
        w.locator("#dec-continua").click()
    r=rezultat.value
    if not r.ok or not r.json().get("xml_b64"):
        raise RuntimeError(f"Fixtura D394 nu a generat XML: {r.status} {r.text()[:320]}")
    rad=ET.fromstring(b64decode(r.json()["xml_b64"]))
    i=next((x for x in rad.findall("{*}op2") if x.get("tip_op2")=="I1"),None)
    assert i is not None
    assert [int(i.get(k)) for k in ("nrAMEF","nrBF","baza11","TVA11","total")]==[1,80,8000,880,8000+880]
    expect(w).to_contain_text(re.compile("D394.*cuprinde",re.I))
    t=w.inner_text()
    operatii=rad.findall("{*}op1")
    assert len(operatii)==2 and {op.get("cuiP") for op in operatii}=={"18547290","14399840"}
    info=rad.find("{*}informatii")
    assert (info.get("nr_BF_i1"),info.get("incasari_i1"))==("80","8880")
    rez11=next(x for x in rad.findall("{*}rezumat2") if x.get("cota")=="11")
    assert (rez11.get("baza_incasari_i1"),rez11.get("tva_incasari_i1"))==("8000","880")
    mesaj="2 operațiuni cu parteneri. Bonuri fiscale: 1 AMEF, 80 de bonuri, încasări 8.880 lei, din care bază 8.000 lei și TVA 880 lei."
    assert mesaj in " ".join(t.split()),t

@pytest.mark.parametrize("mod",["plata_neta","tva_normala","fara_explicatie"])
def test_AC852_propune_numai_din_sold_si_explicatie(pagina,srl_nou,mod):
    f=srl_nou
    plata={"plata_neta":("Plata salarii nete","421",2981),"tva_normala":("Plata TVA","4423",2100),"fara_explicatie":("Plată bugetară","","650")}[mod]
    cu_tva=mod=="tva_normala"
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=%s,inreg_art317=%s WHERE id=1",(cu_tva,not cu_tva))
        cod_special(c,not cu_tva)
        for cont in ([plata[1]] if plata[1] else ["444","4316"]):
            nota(c,"2026-10-30","Sold "+cont,"641" if cont=="421" else "635",cont,int(plata[2]))
    initial=stare_note(f)
    linii_banca(f,[(plata[0],-int(plata[2]))])
    w=deschide(pagina,"banca",firma=f["nume"])
    r=linie_extras(w,f,plata[0]);r.locator(".tn-deschide").click()
    if mod=="fara_explicatie":
        assert re.search(r"alege|clarific",r.inner_text(),re.I)
        assert not re.search(r"Contează\s+(444|4316)\s*=",r.inner_text(),re.I)
    else:
        assert re.search(plata[1]+r"\s*=\s*5121",r.inner_text()),r.inner_text()
    assert stare_note(f)==initial,"propunerea a scris ori a schimbat o notă"


@pytest.mark.parametrize("ambigua",[True,False])
def test_AC861_asocierea_notei_existente_si_reimport(pagina,srl_nou,ambigua):
    f=srl_nou
    titlu="Cotizație membru Z3"
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET baza_contabila='ONG',platitor_tva=false WHERE id=1")
        iduri=[]
        for i in range(2 if ambigua else 1):
            nr=nota(c,"2026-11-03",titlu, "5121","731",8000,"COT-"+str(i+1));iduri.append(nr)
    def solduri():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT count(*),sum(l.suma) FROM inregistrari_linii l WHERE l.cont_debit='5121' AND l.cont_credit='731'")
            return c.fetchone()
    rep=solduri()
    linii_banca(f,[(titlu,8000)])
    w=deschide(pagina,"banca",firma=f["nume"])
    r=linie_extras(w,f,titlu);r.locator(".tn-deschide").click()
    a=r.get_by_role("button",name=re.compile("asociaz|leagă|alege nota",re.I))
    assert a.count()>0 and re.search(r"not[aă]|cotiza",r.inner_text(),re.I),"Încasarea deja înregistrată nu oferă asocierea documentului"
    assert solduri()==rep
    if not ambigua:
        with pagina.expect_response(lambda r:r.request.method=="POST" and "/tenants/" in r.url) as raspuns:
            a.first.click()
    else:
        a.first.click()
        opt=w.get_by_text("COT-2",exact=False)
        expect(opt.first).to_be_visible()
        assert w.get_by_text("COT-1",exact=False).count()
        opt.first.click()
        with pagina.expect_response(lambda r:r.request.method=="POST" and "/tenants/" in r.url) as raspuns:
            w.get_by_role("button",name=re.compile("confirm|asociaz",re.I)).last.click()
    assert raspuns.value.ok,raspuns.value.text()
    pagina.wait_for_load_state("networkidle")
    expect(r).not_to_contain_text(re.compile("● Nou|Fără potrivire"))
    assert solduri()==rep
    linii_banca(f,[(titlu,8000)])
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT status,alocari FROM extras_linii WHERE descriere=%s",(titlu,))
        rr=c.fetchall()
    assert len(rr)==1 and rr[0][0]!="nou",rr
    verifica_legaturi_note(rr[0][1],None,exact_note=[iduri[-1]])
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT id FROM inregistrari ORDER BY id")
        assert [x for x, in c.fetchall()]==iduri,"asocierea ori reimportul a creat sau a șters o notă"
    assert solduri()==rep


@pytest.mark.parametrize("ajustare",[0,1],ids=["echilibrata","total_gresit"])
def test_AC868_alocarea_POS_sume_si_note(pagina,srl_nou,ajustare):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        vanz=nota(c,"2026-11-02","Raport Z 001 vânzări","5125","701",3330)
        bac=nota(c,"2026-11-02","Raport Z 001 bacșiș","461","462",150)
    linii_banca(f,[("Decontare POS raport Z 001",3480)])
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT status,alocari FROM extras_linii");initial=c.fetchall()
    assert len(initial)==1,initial
    w=deschide(pagina,"banca",firma=f["nume"])
    r=w.locator("tbody[data-linie-id]").filter(has_text="Decontare POS")
    r.locator(".tn-deschide").click()
    impart=r.get_by_role("button",name=re.compile("împarte|repartiz|aloc.*POS",re.I))
    assert impart.count() and impart.first.is_visible(),"Nu se pot repartiza cei 3.480 lei ai extrasului"
    impart.first.click()
    for et,nr in [("vânz",3330),("bacș",150+ajustare)]:
        w.get_by_label(re.compile(et,re.I)).fill(str(nr))
    accepta=w.get_by_role("button",name=re.compile("confirm|contează",re.I)).last
    if ajustare:
        if not (accepta.is_disabled() or accepta.get_attribute("aria-disabled")=="true"):accepta.click()
        t=w.inner_text()
        assert re.search(r"3\.481|(?:diferen\w*|dep[aă][sș]\w*|[iî]n plus)[^\n]{0,60}(?<![\d.,])1(?:,00)?\s*(?:lei|leu|RON)|(?<![\d.,])1(?:,00)?\s*(?:lei|leu|RON)[^\n]{0,60}(?:diferen|[iî]n plus|peste)",t,re.I),("nu se spune ce diferență rămâne față de 3.480",t)
        assert re.search(r"corect|corecteaz|modific|ajust|reduce|verific",t,re.I),("nu se spune ce se poate corecta",t)
    else:
        with pagina.expect_response(lambda x:x.request.method=="POST" and "/tenants/" in x.url) as raspuns:
            accepta.click()
        assert raspuns.value.ok,raspuns.value.text()
        expect(r).to_contain_text(re.compile("contat",re.I))
    def stare():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT inregistrare_id,cont_debit,cont_credit,suma FROM inregistrari_linii");linii=c.fetchall()
            c.execute("SELECT status,alocari FROM extras_linii");extras=c.fetchall()
            c.execute("SELECT id FROM inregistrari ORDER BY id");note=[x for x, in c.fetchall()]
        return linii,extras,note
    linii,extras,note=stare()
    raport={vanz:[("5125","701",3330)],bac:[("461","462",150)]}
    if ajustare:
        # Totalul greșit este refuzat: nicio notă, nicio linie nouă, iar linia de extras își păstrează starea și legăturile inițiale.
        assert note==[vanz,bac] and extras==initial,(note,extras,initial)
        verifica_linii_pe_note(linii,raport)
        w.get_by_label(re.compile("bacș",re.I)).fill("150")
        with pagina.expect_response(lambda x:x.request.method=="POST" and "/tenants/" in x.url) as raspuns:
            accepta.click()
        assert raspuns.value.ok,raspuns.value.text()
        expect(r).to_contain_text(re.compile("contat",re.I))
        linii,extras,note=stare()   # după corectare se verifică exact ce se verifică la confirmarea directă
    assert len(extras)==1
    st,aloc=extras[0]
    assert st!="nou" and len(note)==3 and note[:2]==[vanz,bac],(st,note)
    # Notele raportului Z rămân cum erau; decontarea este nota nouă, cu exact cele două linii ale ei.
    decontare=note[2]
    pe_note={**raport,decontare:[("5121","5125",3330),("5121","461",150)]}
    verifica_linii_pe_note(linii,pe_note)
    assert sum(Decimal(str(s)) for _,d,_,s in linii if d=="5121")==Decimal(3480)
    verifica_legaturi_note(aloc,{vanz:(3330,"vanzari"),bac:(150,"bacsis")},exact_note=[decontare])
    # Reimportul aceluiași extras păstrează notele, liniile fiecărei note și legăturile.
    linii_banca(f,[("Decontare POS raport Z 001",3480)])
    dupa,extras_dupa,note_dupa=stare()
    assert note_dupa==note and extras_dupa==[(st,aloc)],(note_dupa,extras_dupa)
    verifica_linii_pe_note(dupa,pe_note)

@pytest.mark.parametrize("statut",["fara","norma_intreaga","doua_jumatati","mandat","mandat_sub_minim","nou_in_termen","nou_dupa_termen"])
def test_AC847_conditia_la_data_si_echivalarile(pagina,srl_nou,statut):
    f=srl_nou
    if statut.startswith("nou_"):
        from datetime import date,timedelta
        data_reper=pagina.evaluate("()=>[new Date().getFullYear(),new Date().getMonth()+1,new Date().getDate()]")
        data_infiint=date(*data_reper)-timedelta(days=10 if statut=="nou_in_termen" else 101)
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("UPDATE firma_profil SET data_infiintare=%s WHERE id=1",(data_infiint,))
    if statut in ("norma_intreaga","doua_jumatati"):
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            for i,ore in enumerate(([8] if statut=="norma_intreaga" else [4,4])):
                baza="190020141"+str(i+1).zfill(3)
                cc=sum(int(a)*int(b) for a,b in zip(baza,"279146358279"))%11
                c.execute("""INSERT INTO salariati(cnp,nume,prenume,data_angajare,data_nastere,part_time,ore_zi)
                    VALUES(%s,'Probă','Micro','2026-01-02','1990-02-01',%s,%s)""",(baza+str(1 if cc==10 else cc),ore<8,ore))
    w=deschide(pagina,"datefirma",firma=f["nume"])
    w.locator("button[data-fila=tva]").click()
    regim=w.locator("#vf-regim_fiscal");regim.select_option("micro",force=True)
    loc=w.locator("#df-fila-tva")
    text=loc.inner_text().lower()
    assert re.search(r"salariat|norm[ăa]|mandat",text),"Lipsește verificarea condiției pentru regimul micro"
    assert re.search(r"art\.?\s*47",text) and re.search(r"art\.?\s*51",text)
    if statut.startswith("nou_"):
        assert "90" in text and re.search(r"art\.?\s*48",text),text
        assert bool(re.search(r"expirat|depășit|trimestrul următor",text))==(statut=="nou_dupa_termen"),text
        return
    if statut in ("norma_intreaga","doua_jumatati"):
        assert re.search(r"îndeplinit|eligibil|(?:o|1) normă",text) and not re.search("fără salariat",text)
    else:
        explica=loc.get_by_text(re.compile("lips|document|dovad|echival",re.I))
        assert explica.count()
        if statut.startswith("mandat"):
            m=loc.get_by_label(re.compile("mandat",re.I)).first
            assert m.count() and m.is_visible()
            if m.get_attribute("type")=="checkbox":m.check()
            else:m.click()
            # Un salariu minim la data din probă. Se citește criteriul din forma legii indicată în temei.
            loc.get_by_label(re.compile("remunera|indemniza",re.I)).fill("5000" if statut=="mandat" else "1")
            loc.get_by_label(re.compile("document|contract|dovad",re.I)).fill("Contract Z3 / 2026")
            text=loc.inner_text()
            assert bool(re.search("sub minim|neeligibil|nu îndepline",text,re.I))==(statut=="mandat_sub_minim")
    if statut in ("norma_intreaga","doua_jumatati","mandat"):
        salveaza_vector(pagina,w,"nu")
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT regim_fiscal FROM firma_profil WHERE id=1");assert c.fetchone()[0]=="micro",w.inner_text()[-900:]


def test_AC859_creare_ONG_redeschidere_si_plan(pagina):
    from time import time_ns
    from conftest import cui_cu_control,PREFIX_FIRMA,_scoate_firmele_e2e
    nume=f"{PREFIX_FIRMA} Asociația Z3 {time_ns()%10000000}"
    home(pagina);pagina.locator("button.cab-card:has([data-cheie=firme])").click()
    w=window(pagina);w.locator("#opt-existente").click();w.locator("#firme-adauga").click()
    tip=w.locator("#fn-tip");tip.wait_for(state="attached")
    opt=tip.locator("option").filter(has_text=re.compile("ONG|asociație|altă entitate",re.I))
    assert opt.count(),"Cabinetul nu poate crea asociația cu planul nonprofit"
    tip.select_option(opt.first.get_attribute("value"),force=True)
    aleg=w.get_by_label(re.compile("baza contabilă|reglementări|plan de conturi",re.I))
    if aleg.count():
        ong=aleg.first.locator("option").filter(has_text=re.compile("ONG|3103",re.I))
        assert ong.count()==1;aleg.first.select_option(ong.get_attribute("value"),force=True)
    w.locator("#fn-nume").fill(nume);w.locator("#fn-cui").fill(cui_cu_control(90000000+time_ns()%9000000))
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/tenants") as resp:
        w.locator("#fn-salveaza").click()
    f=resp.value.json()
    assert "tenant_id" in f,f
    try:
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("SELECT schema_name FROM public.tenants WHERE id=%s",(f["tenant_id"],))
            schema=c.fetchone()[0]
        pagina.reload()
        apropie=deschide(pagina,"datefirma",firma=nume)
        expect(apropie).to_contain_text(re.compile("ONG|3103|fără scop",re.I))
        with db.get_conn(schema) as cn,cn.cursor() as c:
            c.execute("SELECT baza_contabila FROM firma_profil WHERE id=1");assert c.fetchone()[0]=="ONG"
        w=deschide(pagina,"planconturi",firma=nume)
        for cont,denumire in [("1211","fără scop"),("1213","economic"),("731","cotiza"),("733","dona"),("7388","alte venituri")]:
            w.locator("#pcf-cauta").fill(cont);expect(w.locator("#pcf-lista")).to_contain_text(re.compile(denumire,re.I))
        f.update(schema=schema,nume=nume)
        linii_banca(f,[("Cotizație membru",8000),("Donație ONG",3000),("Sponsorizare",6000),("Redirecționare 230",4000)])
        w=deschide(pagina,"banca",firma=nume)
        for titlu,cont in [("Cotizație membru","731"),("Donație ONG","733"),("Sponsorizare","733"),("Redirecționare 230","7388")]:
            r=linie_extras(w,f,titlu);expect(r).to_contain_text(re.compile(r"5121\s*=\s*"+cont))
        w=deschide(pagina,"planconturi",firma=F1);w.locator("#pcf-cauta").fill("1211")
        expect(w.locator("#pcf-lista")).not_to_contain_text(re.compile("fără scop",re.I))
    finally:_scoate_firmele_e2e(f["tenant_id"])


@pytest.mark.parametrize("periodicitate",["lunar","trimestrial"])
def test_AC863_perioada_salvata_si_termenele_ONG(pagina,srl_nou,periodicitate):
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("""UPDATE firma_profil SET baza_contabila='ONG',platitor_tva=false,caen='9499',adresa='Strada Probe',oras='Bucuresti',judet='B',
            declarant_nume='Test',declarant_prenume='Proba',declarant_functie='Administrator' WHERE id=1""")
        c.execute("""INSERT INTO salariati(cnp,nume,prenume,data_angajare,data_nastere,ore_zi)
            VALUES('1800101221144','Angajat','Proba','2026-01-02','1980-01-01',8)""")
        c.execute("INSERT INTO salariu_istoric(salariat_id,valabil_din,salariu_brut) SELECT id,'2026-01-02',5000 FROM salariati WHERE cnp='1800101221144'")
    w=deschide(pagina,"datefirma",firma=f["nume"])
    pagina.wait_for_load_state("networkidle")
    w.locator("button[data-fila=tva]").click()
    pagina.wait_for_load_state("networkidle")
    regim=w.locator("#vf-regim_fiscal")
    opt=regim.locator("option").filter(has_text=re.compile("nonprofit|fără scop|asociație",re.I))
    assert opt.count()==1,"Regimul ONG nu se poate selecta în vector"
    regim.select_option(opt.get_attribute("value"),force=True)
    camp=w.locator("#vf-camp-d112")
    expect(camp).to_be_visible()
    expect(camp).to_contain_text(re.compile(r"Periodicitate D112",re.I))
    camp.locator("button[role=radio]").filter(has_text=re.compile("^"+periodicitate,re.I)).click()
    p=w.locator("#vf-d112_periodicitate")
    date=w.get_by_label(re.compile(r"(de la|data de început).*D112|D112.*(de la|data de început)",re.I))
    date.fill("2026-10-01");w.locator("#df-salveaza").click()
    pagina.wait_for_load_state("networkidle")
    w=deschide(pagina,"datefirma",firma=f["nume"]);w.locator("button[data-fila=tva]").click()
    pagina.wait_for_load_state("networkidle")
    assert date.input_value()=="2026-10-01" and periodicitate in p.locator("option:checked").inner_text().lower()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT periodicitate,de_la FROM vector_fiscal_perioade WHERE obligatie='112' ORDER BY de_la DESC")
        assert any(str(de_la)=="2026-10-01" and per==periodicitate for per,de_la in c.fetchall())
    w=deschide(pagina,"declaratii",firma=f["nume"])
    datorate=w.locator("#dec-tip optgroup").filter(has=pagina.locator("option[value=d112]"))
    expect(w.locator("#dec-tip optgroup[label*=Datorat] option[value=d112]")).not_to_have_count(0)
    assert any("datorat" in (d.get_attribute("label") or "").lower() for d in datorate.all())
    alege_tipul(pagina,"d112",zona=TOP)
    # CF art. 147 alin. (4): și la depunerea trimestrială, câte o declarație pe fiecare lună -- contabilul alege luna, iar XML-ul o poartă
    alege_perioada(pagina,2026,zona=TOP)
    alege_luna_d112_pe_ecran(w, "noiembrie")
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/d112/valideaza")) as generat:
        w.locator("#dec-continua").click()
    rasp=generat.value
    if not rasp.ok:
        raise AssertionError(f"D112 noiembrie nu s-a generat: HTTP {rasp.status}: {rasp.text()[:450]}")
    assert rasp.json().get("xml_b64"),("D112 fără XML",rasp.text()[:450])
    from base64 import b64decode
    from xml.etree import ElementTree as ET
    rad=ET.fromstring(b64decode(rasp.json()["xml_b64"]))
    assert (rad.get("an_r"),rad.get("luna_r"))==("2026","11"),(rad.get("an_r"),rad.get("luna_r"))
    termene=w.locator("#dec-tip optgroup").filter(has=pagina.locator("option[value=d112]"))
    oferte=" ".join(x.inner_text() for x in termene.all() if "Datorate" in (x.get_attribute("label") or ""))
    assert not re.search(r"D100.{0,20}(?:profit|trimestr)",oferte,re.I)
    from datetime import date as zi
    from core.firma_rezumat import _termene_una_firma
    with db.get_conn() as cn,cn.cursor() as c:
        c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid=c.fetchone()[0]
    def scadente(la):
        date_firma,err=_termene_una_firma(dict(id=f["tenant_id"],nume=f["nume"]),dict(uid=uid,rol="admin_firma",firm=f["cabinet_id"]),la)
        assert not err and date_firma,err
        return {(r["tip"].lower(),str(r["termen"])[:10]) for r in date_firma["termene"]}
    iarna=scadente(zi(2026,12,1))
    assert ("d112","2026-12-21") in iarna if periodicitate=="lunar" else ("d112","2026-12-21") not in iarna
    assert ("d112","2027-01-25") in iarna
    assert ("d101","2027-06-25") in scadente(zi(2027,6,1))



@pytest.mark.parametrize("mod",["productie","direct"])
def test_AC869_raport_Z_si_consumul_fizic_al_retetei(pagina,srl_nou,mod):
    from core import stocuri_cv_api as cv,retete_api,repo_contabilitate as rc
    f=srl_nou;s=f["schema"];data="2026-11-15"
    with db.get_conn(s) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET caen='5611',metoda_stoc='cantitativ_valoric' WHERE id=1")
        articole={}
        for den,cant,pret in [("Orez",40,20),("Linte",60,40),("Meniu-Z3",100,1)]:
            v=cv.intrare(cn,s,dict(denumire=den,um="buc" if den=="Meniu-Z3" else "kg",data="2026-11-01",
                cantitate=cant,pret_unitar=pret,document="Fișă de magazie Z3"))
            articole[den]=v["articol_id"]
        c.execute("INSERT INTO retete(denumire) VALUES ('Meniu-Z3') RETURNING id");rid=c.fetchone()[0]
        for den,cant in [("Orez",0.08),("Linte",0.12)]:
            c.execute("INSERT INTO retete_linii(reteta_id,articol_id,cantitate) VALUES (%s,%s,%s)",(rid,articole[den],cant))
        zid=rc.nota_horeca_z_ciorna(c,s,data,"Z-8000000001-0042","Raport Z 15.11.2026 nr 0042","Raport Z-0042")[0]
        rc.adauga_linie_3(c,s,zid,"5311","701",8880);rc.adauga_z_amef(c,s,zid,"8000000001",80)
        if mod=="productie":
            resp=retete_api.descarca(cn,s,dict(reteta_id=rid,portii=100,data="2026-11-10"))
            assert "eroare" not in resp,resp
            r=cv.iesire(cn,s,dict(articol_id=articole["Meniu-Z3"],cantitate=100,data=data,z_id=zid))
            assert "eroare" not in r,r
    def stoc():
        with db.get_conn(s) as cn,cn.cursor() as c:
            c.execute("""SELECT a.denumire, SUM(CASE WHEN m.tip='iesire' THEN -m.cantitate ELSE m.cantitate END)
                FROM miscari_stoc m JOIN articole a ON a.id=m.articol_id WHERE a.id IN (%s,%s) GROUP BY a.denumire""",
                (articole["Orez"],articole["Linte"]))
            return dict(c.fetchall())
    initial=stoc()
    assert initial==({"Orez":32,"Linte":48} if mod=="productie" else {"Orez":40,"Linte":60})
    w=deschide(pagina,"raportz",firma=f["nume"])
    rand=w.locator(".pf-frand[data-z='%s']"%zid);expect(rand).to_be_visible()
    rand.locator(f"#zd-ret-{zid}").select_option(str(rid),force=True)
    rand.locator(f"#zd-portii-{zid}").fill("100")
    buton=rand.get_by_role("button",name="Consum pe rețetă")
    if mod=="direct":
        with pagina.expect_response(lambda r:r.url.endswith("/retete/descarca") and r.request.method=="POST") as R:
            buton.click()
        assert R.value.ok and "eroare" not in R.value.json(),R.value.text()
        expect(rand).to_contain_text(re.compile("640,00"))
    elif not (buton.is_disabled() or buton.get_attribute("aria-disabled")=="true"):
        buton.click()
        expect(rand).to_contain_text(re.compile("deja|dubl|producți|consum pe rețetă înregistrat",re.I))
    if mod=="productie":
        assert stoc()==initial,"A doua descărcare a aceluiași Z a mai scăzut 8 kg orez și 12 kg linte"
        assert re.search(r"deja|dubl|producți",rand.inner_text(),re.I)
    else:
        assert stoc()=={"Orez":32,"Linte":48}
        assert re.search(r"640,00",rand.inner_text()),rand.inner_text()


def test_AC869_NIR_din_intrarea_facturii_fara_dublare(pagina,srl_nou):
    from core import stocuri_cv_api as cv
    from core.test_lot10_tva_incasare import _factura
    f=srl_nou;s=f["schema"]
    with db.get_conn(s) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET metoda_stoc='cantitativ_valoric' WHERE id=1")
        fid=_factura(c,"MAT-869","2026-10-03","primita",200)
        c.execute("UPDATE factura_linii SET cont_cheltuiala='301',descriere='Materii 869',cantitate=10,pret_unitar=20 WHERE factura_id=%s",(fid,))
        cv.intrare_din_factura(cn,s,fid,"301","2026-10-03")
    w=deschide(pagina,"stocuri",firma=f["nume"])
    w.locator("#s-rezumat").wait_for()
    summary=w.get_by_text(re.compile(r"(?:Niciun NIR|\d+ NIR).*luna aleasă",re.I)).first
    expect(summary).to_be_visible()
    assert not re.search("niciun",summary.inner_text(),re.I),"Intrarea documentată pe 301 are zero NIR-uri în lună"
    summary.click()
    act=window(pagina).get_by_role("button",name=re.compile("NIR-urile|arată.*NIR|deschide",re.I))
    if act.count():act.first.click()
    rand=window(pagina).get_by_text(re.compile("MAT-869",re.I))
    assert rand.count(),"Factura cu intrare fizică nu se regăsește în NIR-urile lunii"
    with db.get_conn(s) as cn,cn.cursor() as c:
        c.execute("SELECT id FROM nir WHERE factura_id=%s",(fid,));n=c.fetchall()
        assert len(n)==1
        c.execute("SELECT cantitate,valoare,nir_id FROM miscari_stoc WHERE factura_id=%s AND tip='intrare'",(fid,))
        assert c.fetchall()==[(10,200,n[0][0])]


def stare_incasare(f):
    from core import d300, tva_incasare, nomenclator_status_factura as ns
    from core.common import Perioada
    from xml.etree import ElementTree as ET
    perioada=Perioada(2026,luna=11)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT id,numar,total FROM facturi ORDER BY id")
        facturi=c.fetchall()
        c.execute("SELECT id,alocari FROM extras_linii ORDER BY id")
        alocari=c.fetchall()
        c.execute("SELECT i.id,i.status,l.cont_debit,l.cont_credit,l.suma FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id ORDER BY i.id,l.id")
        note=c.fetchall()
        resturi={r["numar"]:Decimal(r["rest_neexigibil"]) for r in tva_incasare.neexigibile_la(c,f["schema"],"2026-11-30",ns.clauza_sql("f"))}
        prof,produse=d300.pull(cn,f["schema"],perioada)
        decont=ET.fromstring(d300.build_xml(d300.calcul_d300(prof,perioada,produse))).attrib
    return facturi,alocari,note,resturi,decont


def valideaza_note_z3(c):
    c.execute("UPDATE inregistrari SET status='validata' WHERE status='ciorna'")


@pytest.mark.parametrize("suma,blocata",[(6050,False),(3025,False),(6050,True)],ids=["integral","jumatate","blocata"])
def test_AC845_audit2_realocarea_soldurilor_si_decontului(pagina,srl_nou,suma,blocata):
    """Corectează documentul în Bancă. Controlează resturile ambelor facturi, rulajul 4428, decontul, repetarea și refuzul în luna blocată."""
    from core import reconciliere_api
    from core.test_lot10_tva_incasare import _factura,_conteaza
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=true,tip_decont='lunar',tva_la_incasare=true,cont_venit_implicit='704' WHERE id=1")
        c.execute("INSERT INTO tva_incasare_perioade(de_la,pana_la) VALUES('2026-10-01','2026-11-30')")
        veche,noua=[_factura(c,n,"2026-10-02","emisa",5000) for n in ("DOS401","PRE-B")]
        for fid in (veche,noua): _conteaza(cn,fid)
        c.execute("INSERT INTO extras_linii(data,descriere,suma,tip) VALUES('2026-11-02','Alocare DOS401',%s,'incasare') RETURNING id",(suma,))
        lid=c.fetchone()[0]
        reconciliere_api.conteaza(cn,f["schema"],lid,alocari=[dict(factura_id=veche,suma=suma)])
        valideaza_note_z3(c)
        if blocata:c.execute("INSERT INTO perioade_blocate(an,luna) VALUES(2026,11)")
    inainte=stare_incasare(f)
    taxa=Decimal(suma)*21/121
    assert tuple(int(inainte[4].get(k,0)) for k in ("R9_1","R9_2"))==(suma-taxa,taxa),inainte[4]
    assert (inainte[3].get("DOS401",0),inainte[3].get("PRE-B",0))==(1050-taxa,1050)
    def activ(x):
        return bool(x.count()) and x.first.is_visible() and x.first.is_enabled() and x.first.get_attribute("aria-disabled")!="true" and x.first.get_attribute("data-cadru-inactiv")!="1"
    mesaj_blocare = re.compile(r"lun[aă].*blocat|perioad[aă].*(?:blocat|[iî]nchis)|redeschid|debloc", re.I)

    def incearca(pg):
        """Drumul contabilului până la confirmare. Întoarce (fereastra, rândul, acțiunea, lista, select-ul, răspunsul ori None)."""
        # contul fără drept de administrator poate primi lista firmelor direct, fără alegerea «Firme existente»
        home(pg);pg.locator("button.cab-card:has([data-cheie='firme'])").click()
        intrare=window(pg).locator("#opt-existente");lista=window(pg).locator("#firme-lista button.firme-rand")
        expect(intrare.or_(lista).filter(visible=True).first).to_be_visible()
        if intrare.count():intrare.click()
        lista.filter(has=pg.get_by_text(f["nume"],exact=True)).click()
        tinta=window(pg).locator("#fa-banca");tinta.wait_for(state="attached")
        grup=tinta.locator("xpath=ancestor::*[contains(concat(' ',normalize-space(@class),' '),' firme-optiuni ')][1]")
        if grup.count() and not grup.is_visible():window(pg).locator('button[aria-controls="%s"]'%grup.get_attribute("id")).click()
        tinta.click();w=window(pg)
        rand=w.locator(f'tbody[data-linie-id="{lid}"]');rand.locator(".tn-deschide").click()
        act=rand.get_by_role("button",name=re.compile("schimb.*factura|realoc|corecteaz",re.I))
        optiuni=w.get_by_text(re.compile("PRE-B")).filter(visible=True)
        opt=w.locator("select:visible").filter(has=w.locator("option").filter(has_text="PRE-B"))
        if blocata and not activ(act):
            return w,rand,act,optiuni,opt,None,False
        assert act.count() and act.first.is_visible(),"Lipsește acțiunea de schimbare a facturii alocate"
        act.first.click()
        if blocata:
            # Contabilul poate primi fie explicația imediată, fie alegerea documentului
            # urmată de refuz. Așteaptă una dintre ieșiri înainte de a alege ramura.
            expect(optiuni.or_(opt).or_(w.get_by_text(mesaj_blocare)).filter(visible=True).first).to_be_visible(timeout=6000)
            if not optiuni.count() and not opt.count():
                return w,rand,act,optiuni,opt,None,False
        else:
            expect(optiuni.or_(opt).filter(visible=True).first,"Factura PRE-B în lista de corecție").to_be_visible(timeout=6000)
        assert optiuni.count() or opt.count(),"Corecția notei nu permite alegerea facturii PRE-B"
        if opt.count():
            opt.select_option(opt.locator("option").filter(has_text="PRE-B").get_attribute("value"))
        else:optiuni.last.click()
        confirma=w.get_by_role("button",name=re.compile("confirm|aplic|salveaz",re.I)).last
        if blocata and not activ(confirma):
            return w,rand,act,optiuni,opt,None,True
        with pg.expect_response(lambda r:r.request.method in ("POST","PUT","PATCH") and "/tenants/" in r.url) as efect:
            confirma.click()
        return w,rand,act,optiuni,opt,efect.value,True

    if blocata:
        # Contabilul care poate pregăti, dar nu poate debloca luna.
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("SELECT id FROM public.users WHERE email='asistent@prisma-cont.test'");uid=c.fetchone()[0]
            c.execute("INSERT INTO public.user_tenants (user_id,tenant_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",(uid,f["tenant_id"]))
        with sesiune_izolata(pagina.context.browser,"asistent@prisma-cont.test",1366,768) as ctx, ctx.new_page() as pa:
            pa.set_default_timeout(12000)
            w,rand,act,optiuni,opt,r,_=incearca(pa)
            text=(w if act.count() and activ(act) else rand).inner_text()
            assert r is None or not r.ok,r.text()
            assert stare_incasare(f)==inainte
            assert not lipsa_explicatie_blocare(text,cu_drept=False),(lipsa_explicatie_blocare(text,cu_drept=False),text)

    antete=[]
    pagina.on("request",lambda q:antete.append(q.headers["authorization"]) if q.headers.get("authorization") else None)
    w,rand,act,optiuni,opt,r,ales=incearca(pagina)
    if blocata:
        text=(w if act.count() and activ(act) else rand).inner_text()
        assert r is None or (not r.ok and re.search("blocat|[iî]nchis|redeschid|debloc",r.text(),re.I)),r.text()
        assert stare_incasare(f)==inainte
        assert not lipsa_explicatie_blocare(text),(lipsa_explicatie_blocare(text),text)
        if ales and opt.count():
            assert opt.locator("option:checked").inner_text().count("PRE-B"),"alegerea PRE-B s-a pierdut după refuz"
        # pasul indicat se aplică: administratorul deblochează luna, apoi corecția se face
        adresa=urlsplit(pagina.url)
        liber=pagina.request.delete(f"{adresa.scheme}://{adresa.netloc}/tenants/{f['tenant_id']}/perioade-blocate?an=2026&luna=11&motiv=Corectie%20de%20document",
                                    headers={"Authorization":antete[-1]})
        assert liber.ok,liber.text()
        inainte=stare_incasare(f)
        if not ales:
            # documentul nu a putut fi ales în luna blocată: abia acum se alege
            blocata=False
            w,rand,act,optiuni,opt,r,_=incearca(pagina)
        else:
            # alegerea a rămas în formular: se confirmă din același formular, fără un nou clic pe document
            confirma=w.get_by_role("button",name=re.compile("confirm|aplic|salveaz",re.I)).last
            expect(confirma,"după deblocare, alegerea făcută se poate confirma din același formular").to_be_enabled(timeout=6000)
            cerut=r.request.post_data if r is not None else None
            with pagina.expect_response(lambda x:x.request.method in ("POST","PUT","PATCH") and "/tenants/" in x.url) as efect:
                confirma.click()
            r=efect.value
            assert cerut is None or r.request.post_data==cerut,("retrimiterea nu poartă aceeași alegere",cerut,r.request.post_data)
            def valori(x):
                if isinstance(x,dict):return [v for y in x.values() for v in valori(y)]
                if isinstance(x,list):return [v for y in x for v in valori(y)]
                return [x]
            assert str(noua) in [str(v) for v in valori(json.loads(r.request.post_data or "{}"))],("cererea nu poartă factura aleasă PRE-B",r.request.post_data)
    assert r.ok,r.text()
    dupa=stare_incasare(f)
    assert (dupa[3].get("DOS401",0),dupa[3].get("PRE-B",0))==(1050,1050-taxa)
    assert dupa[0]==inainte[0] and dupa[1]!=inainte[1] and dupa[2]!=inainte[2]
    sold=lambda st:sum(v*(int(cr=="4428")-int(d=="4428")) for _,_,d,cr,v in st[2])
    assert sold(inainte)==sold(dupa)==2100-taxa
    assert {k:v for k,v in dupa[4].items() if k.startswith(("R","tva_","valoare_"))}=={k:v for k,v in inainte[4].items() if k.startswith(("R","tva_","valoare_"))}
    req=r.request
    repetare=pagina.request.fetch(req.url,method=req.method,headers=req.all_headers(),data=req.post_data)
    assert repetare.ok or repetare.status==409,repetare.status
    assert stare_incasare(f)==dupa


@pytest.mark.parametrize("platit", [0,4025,6050])
def test_AC846_audit2_iesire_si_D300(pagina,srl_nou,platit):
    """Lista la ieșirea din sistem și D300 pentru factură fără plăți, cu rest 2.025 și integral achitată."""
    from core import reconciliere_api
    from core.test_lot10_tva_incasare import _factura,_conteaza
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=true,tip_decont='lunar',tva_la_incasare=true WHERE id=1")
        c.execute("INSERT INTO tva_incasare_perioade(de_la,pana_la) VALUES('2026-10-01','2026-11-30')")
        fid=_factura(c,"PRE-A","2026-10-02","primita",5000)
        _conteaza(cn,fid)
        for suma in ([3025,1000] if platit==4025 else ([6050] if platit else [])):
            c.execute("INSERT INTO extras_linii(data,descriere,suma,tip) VALUES('2026-11-02','Plata PRE-A',%s,'plata') RETURNING id",(suma,))
            reconciliere_api.conteaza(cn,f["schema"],c.fetchone()[0],alocari=[dict(factura_id=fid,suma=suma)])
        valideaza_note_z3(c)
    w=deschide(pagina,"datefirma",firma=f["nume"]);w.locator("button[data-fila=tva_incasare]").click()
    with pagina.expect_response(lambda r:"/tva-incasare/neexigibile?" in r.url) as resp:
        w.locator('button[data-iesire="2026-11-30"]').click()
    docs=[r for r in resp.value.json()["facturi"] if r["numar"]=="PRE-A"]
    row=w.locator("#vf-tva-incasare-iesire-tabel tr").filter(has_text="PRE-A")
    xml=stare_incasare(f)[4]
    baza,tva={0:(5000,1050),4025:(Decimal("1673.55"),Decimal("351.45")),6050:(0,0)}[platit]
    assert (int(xml.get("valoare_b",0)),int(xml.get("tva_b",0)))==(round(baza),round(tva)),xml
    assert len(docs)==int(platit!=6050)
    if docs:
        expect(row).to_have_count(1)
        assert (Decimal(docs[0]["baza_ramasa"]),Decimal(docs[0]["rest_neexigibil"]))==(baza,tva)
        assert baza+tva==6050-platit
    else:
        expect(row).to_have_count(0)


@pytest.mark.parametrize("luna,istoric", [(7,False),(8,False),(7,True)],ids=["31_iulie","01_august","istoric_incomplet"])
def test_AC851_audit2_D301_si_D390_la_data_operatiei(pagina,srl_nou,luna,istoric):
    """Operații 31.07 și 01.08. D301 la servicii UE și calitatea declarantului la D390, inclusiv dovada lipsă la profilul istoric."""
    from core import d301,d390
    from core.common import Perioada
    from core.test_lot10_tva_incasare import _factura
    from xml.etree import ElementTree as ET
    from e2e_bloc_b import _firma_gata
    f=srl_nou;_firma_gata(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET inreg_art317=true,platitor_tva=false,inchidere_lunara_121=false WHERE id=1")
        # Istoricul se scrie din ecran în acest test: plecăm fără nicio perioadă 317, explicit.
        cod_special(c,False)
        for data in ("2026-07-31","2026-08-01"):
            fid=_factura(c,"UE-"+data,data,"primita",10000,0,cui="DE136695976")
            c.execute("UPDATE facturi SET tert_tara='DE',axa_ic='servicii' WHERE id=%s",(fid,))
            c.execute("""INSERT INTO d301_operatiuni(an,luna,tip,nr_doc,data_doc,val_valuta,tip_valuta,curs,tva,partener_tara,partener_cod,partener_den,factura_id)
                VALUES(2026,%s,5,%s,%s,2000,'EUR',5,2100,'DE','136695976','Partener Z3',%s)""",(int(data[5:7]),"UE-"+data,data,fid))
            c.execute("UPDATE factura_linii SET cont_cheltuiala='628',descriere='Serviciu IT UE' WHERE factura_id=%s",(fid,))
    w=deschide(pagina,"datefirma",firma=f["nume"]);w.locator("button[data-fila=tva]").click()
    zona=w.locator("#df-fila-tva")
    if istoric:
        assert re.search(r"(doved|document|confirm|lipse).*dat|dat.*(document|confirm|lipse|doved)",zona.inner_text(),re.I),zona.inner_text()
        return
    data=zona.get_by_label(re.compile("dat.*(317|cod.*special)|317.*(dat|încep)",re.I))
    assert data.count()==1,"Profilul nu permite data de început art. 317"
    data.fill("2026-08-01")
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/vector")) as salvat:
        w.locator("#df-salveaza").click()
    assert salvat.value.ok,salvat.value.text()
    with db.get_conn(f["schema"]) as cn:
        per=Perioada(2026,luna=luna)
        prof,op=d301.pull(cn,f["schema"],per)
        a=ET.fromstring(d301.build_xml(d301.calcul_d301(prof,per,op))).attrib
        rezultat=d390.calculeaza(cn,f["schema"],2026,luna)
        xml390=ET.fromstring(d390.build_xml(rezultat))
    assert a["pers_inreg"]==("1" if luna==7 else "2") and Decimal(a["tva4"])==2100,a
    s=[v for v in xml390.iter() if (v.get("tipO") or v.get("tip_opr") or v.get("tip"))=="S" and "136695976" in str(v.attrib)]
    assert len(s)==int(luna==8),(luna,ET.tostring(xml390))
    if s:assert Decimal(s[0].get("baza","0"))==10000,s[0].attrib


@pytest.mark.parametrize("final",["emite","renunta"])
def test_AC853_audit2_dublu_clic_note_si_anulare(pagina,srl_nou,final):
    """Un dublu clic emite o singură factură și o singură notă. A doua are alt client, altă sumă și alt număr ori este anulată."""
    from e2e_bloc_b import _firma_gata,_asigura_serie,_client,_linie
    from conftest import cui_cu_control
    f=srl_nou;_firma_gata(f);_asigura_serie(f)
    w=deschide(pagina,"facturi",["#fac-emite"],f["nume"])
    _client(pagina);_linie(pagina,0,"Serviciul 1",2,100)
    w.locator("#em-emite").dblclick()
    expect(w.locator("#em-rezultat.em-bun")).to_contain_text("242,00", timeout=30000)
    def documente():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("""SELECT f.id,f.numar,f.tert_cui,f.total, i.id,l.cont_debit,l.cont_credit,l.suma
                           FROM facturi f LEFT JOIN inregistrari i ON i.factura_id=f.id
                           LEFT JOIN inregistrari_linii l ON l.inregistrare_id=i.id ORDER BY f.id,l.id""")
            return c.fetchall()
    prima=documente()
    assert len({r[0] for r in prima})==len({r[4] for r in prima if r[4]})==1
    assert {r[3] for r in prima}=={242} and sum(r[7] for r in prima if r[5]=="4111")==242
    nou=w.get_by_role("button",name=re.compile("factură nouă",re.I))
    assert nou.count()==1,"După emitere nu se oferă o factură nouă"
    nou.click()
    _client(pagina)
    cui_b=cui_cu_control(30000031)
    w.locator("#em-cui").fill(cui_b);w.locator("#em-nume").fill("Client B sintetic")
    _linie(pagina,0,"Serviciul 2",2,50)
    if final=="renunta":
        w.locator("#em-renunta").click()
        if pagina.locator("#ca-ok").is_visible():pagina.locator("#ca-ok").click()
        assert documente()==prima
    else:
        w.locator("#em-emite").click();expect(w.locator("#em-rezultat")).to_contain_text("121,00")
        toate=documente();a_doua=[r for r in toate if r[0]!=prima[0][0]]
        assert [r for r in toate if r[0]==prima[0][0]]==prima
        assert len({r[0] for r in a_doua})==len({r[4] for r in a_doua if r[4]})==1
        assert {r[2] for r in a_doua}=={cui_b} and {r[3] for r in a_doua}=={121}
        assert prima[0][1]!=a_doua[0][1] and sum(r[7] for r in a_doua if r[5]=="4111")==121


@pytest.mark.parametrize("sens",["original","storno","independenta"])
def test_AC854_audit2_legatura_reciproca_si_sold(pagina,srl_nou,sens):
    """Deschide din ambele sensuri perechea 635/446 de 2.100. O a treia notă de aceeași sumă rămâne independentă."""
    from core import jurnal_api
    from datetime import date
    from core.ceas_proba import MOMENT_REF
    f=srl_nou;data=MOMENT_REF.date().isoformat()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid=c.fetchone()[0]
        a=nota(c,data,"TVA inițială","635","446",2100,"DOC-854")
        alt=nota(c,data,"Independentă","635","446",2100,"ALT-854")
        r=jurnal_api.storneaza_manuala(cn,f["schema"],f["tenant_id"],a,uid,"Corecție document")
        b=r["storno_id"]
        c.execute("UPDATE inregistrari SET status='validata' WHERE id=%s",(b,))
        c.execute("SELECT SUM(suma) FROM inregistrari_linii WHERE inregistrare_id=ANY(%s) AND cont_debit='635' AND cont_credit='446'",([a,b],))
        assert c.fetchone()[0]==0
    sursa,tinta=(a,b) if sens=="original" else ((b,a) if sens=="storno" else (alt,None))
    w=deschide(pagina,"jurnal",firma=f["nume"])
    intro=w.locator("#j-rezumat .pf-intro")
    expect(intro).to_contain_text(re.compile(r"\d{2}/2026"))
    for _ in range(12):
        luna=re.search(r"(\d{2})/(\d{4})",intro.inner_text())
        if luna[0]=="11/2026":break
        w.locator("#j-next" if int(luna[1])<11 else "#j-prev").click();expect(intro).not_to_contain_text(luna[0])
    rand=w.locator(f'tbody[data-nota-id="{sursa}"]')
    rand.locator(".tn-deschide").click()
    act=rand.locator("a,button").filter(has_text=re.compile("vezi.*not|deschide.*not|nota inițial|nota de storn|către.*not",re.I))
    if tinta is None:
        assert not act.count() and "DOC-854" not in rand.inner_text()
        return
    assert "DOC-854" in rand.inner_text() and act.count()==1,rand.inner_text()
    act.click()
    destinatar=w.locator(f'tbody[data-nota-id="{tinta}"]')
    expect(destinatar.locator(".tn-detaliu:visible, .tn-deschide[aria-expanded=true]")).not_to_have_count(0)
    expect(destinatar).to_contain_text("DOC-854")


def test_AC855_audit2_firma_B_si_anularea(pagina,srl_nou):
    """Cu A deschisă, salvarea lui B deschide vectorul propriu, iar anularea altei adăugări păstrează registrul."""
    from time import time_ns
    from conftest import cui_cu_control,PREFIX_FIRMA,_scoate_firmele_e2e
    a=srl_nou
    def formular():
        home(pagina);pagina.locator("button.cab-card:has([data-cheie=firme])").click()
        w=window(pagina);w.locator("#opt-existente").click();w.locator("#firme-adauga").click();return w
    def firme(nume):
        with db.get_conn() as cn,cn.cursor() as c:
            c.execute("SELECT id FROM public.tenants WHERE nume=%s",(nume,));return c.fetchall()
    firm(pagina,a["nume"])
    nume=f"{PREFIX_FIRMA} Vector B {time_ns()%1000000} SRL"
    w=formular();w.locator("#fn-nume").fill(nume+" Anulată");w.locator(".nav-inapoi").click()
    assert firme(nume+" Anulată")==[]
    w=formular();w.locator("#fn-tip").select_option("srl",force=True)
    cui=cui_cu_control(str(90000000+time_ns()%9000000))
    w.locator("#fn-cui").fill(cui);w.locator("#fn-nume").fill(nume)
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path=="/tenants") as resp:
        w.locator("#fn-salveaza").click()
    b=resp.value.json()["tenant_id"]
    try:
        assert b!=a["tenant_id"] and firme(nume)==[(b,)]
        act=actiune_a_firmei(w,nume)
        assert act is not None,"Firma nouă «%s» nu are continuare spre vector lângă numele ei"%nume
        cereri=[];pagina.on("request",lambda r:cereri.append(urlsplit(r.url).path))
        act.click()
        pas=w.locator('[data-strat="vector_fiscal"]')
        for _ in range(100):  # cardul apare după încărcarea straturilor; o aplicație poate deschide și direct vectorul
            if pas.is_visible():pas.click();break
            if any(f"/{b}/vector" in u for u in cereri):break
            pagina.wait_for_timeout(100)
        for _ in range(100):
            if any(f"/{b}/vector" in u for u in cereri):break
            pagina.wait_for_timeout(100)
        expect(w).to_contain_text(nume)
        expect(w).to_contain_text("Vector fiscal")
        cai=[u for u in cereri if "vector" in u]
        assert any(f"/{b}/" in u for u in cai) and not any(f"/{a['tenant_id']}/" in u for u in cai),cai
    finally:_scoate_firmele_e2e(b)


@pytest.mark.parametrize("ong",[True,False],ids=["ONG","SRL"])
def test_AC857_audit2_redeschidere_si_reinchidere(pagina,srl_nou,ong):
    """Soldurile după închidere, după redeschidere și după a doua închidere. SRL păstrează rezultatul în 121."""
    from core import inchidere_lunara as il,migrare_inchideri as mi
    f=srl_nou
    def solduri(c):
        c.execute("""SELECT cont,SUM(v) FROM (SELECT l.cont_credit cont,l.suma v FROM inregistrari_linii l JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.status='validata'
                     UNION ALL SELECT l.cont_debit,-l.suma FROM inregistrari_linii l JOIN inregistrari i ON i.id=l.inregistrare_id WHERE i.status='validata') a
                     WHERE cont IN ('121','1211','1213') GROUP BY cont""")
        return {k:v for k,v in c.fetchall() if v}
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid=c.fetchone()[0]
        c.execute("UPDATE firma_profil SET inchidere_lunara_121=true WHERE id=1")
        if ong:c.execute("UPDATE firma_profil SET baza_contabila='ONG' WHERE id=1")
        initial={"1211":33467,"1213":5790} if ong else {}
        if ong:
            for cont,v in initial.items():nota(c,"2026-10-31","Sold la 31 octombrie","5121",cont,v)
            for d,cr,v,text in [("5121","733",2000,"Donație"),("5121","7388",4000,"Formular 230"),("641","421",5000,"Stat AFSP"),("646","436",113,"CAM AFSP"),("4111","704",5000,"Curs economic")]:
                iid=nota(c,"2026-11-20",text,d,cr,v)
                if d in ("641","646"):
                    c.execute("SELECT to_regclass('public.ong_repartizari')")
                    if c.fetchone()[0]:
                        c.execute("""INSERT INTO public.ong_repartizari(tenant_id,linie_id,activitate,procent_afsp,temei)
                                     SELECT %s,id,'AFSP',100,'Contract de muncă dedicat activității AFSP'
                                     FROM inregistrari_linii WHERE inregistrare_id=%s""",(f["tenant_id"],iid))
        else:nota(c,"2026-11-03","Serviciu","4111","704",400)
        masuri=[]
        for i in range(2):
            mi.scrie(cn,f["schema"],2026,11,"inchisa",uid)
            ref=il.inchide(cn,f["schema"],2026,11)
            il.leaga_actul(cn,f["schema"],2026,11,"inchisa",nota_inchidere_id=ref["nota_id"])
            masuri.append(solduri(c))
            if i==0:
                st=il.storneaza(cn,f["schema"],2026,11)
                assert st and st["nota_inchidere_id"]==ref["nota_id"]
                mi.scrie(cn,f["schema"],2026,11,"redeschisa",uid,"Probă redeschidere")
                il.leaga_actul(cn,f["schema"],2026,11,"redeschisa",nota_storno_id=st["nota_storno_id"])
                assert solduri(c)==initial
    w=deschide(pagina,"balanta",firma=f["nume"])
    from conftest import la_luna_ceruta
    intro=w.locator("#b-intro");expect(intro).to_contain_text(re.compile(r"\d{2}/2026"))
    for _ in range(12):
        data=re.search(r"(\d{2})/(\d{4})",intro.inner_text())
        if data and data.group(0)=="11/2026":break
        w.locator("#b-next" if int(data[1])<11 else "#b-prev").click();expect(intro).not_to_contain_text(data[0])
    asteptat={"1211":33467+6000-5113,"1213":5790+5000} if ong else {"121":400}
    assert masuri==[asteptat,asteptat],masuri
    for cont,v in asteptat.items():
        rand=w.get_by_role("row").filter(has=pagina.get_by_text(cont,exact=True))
        expect(rand).to_contain_text(f"{v:,}".replace(",",".")+",00")


@pytest.mark.parametrize("stoc,explicit,chelt", [("301",None,"601"),("301","601","601"),("371","607","607")],ids=["materie_propusa","materie_explicita","marfa"])
def test_AC864_audit2_fisa_balanta_si_sursa_D406(pagina,srl_nou,stoc,explicit,chelt):
    """Două ieșiri CMP de 12 și 4. Fișa și D406 păstrează 4 bucăți la 200 lei. Jurnalul și balanța au 600 + 200 pe conturile alese."""
    from core import stocuri_cv_api, uc_tenants
    from core.test_lot10_tva_incasare import _factura
    from xml.etree import ElementTree as ET
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET metoda_stoc='cantitativ_valoric' WHERE id=1 RETURNING cui");cui=c.fetchone()[0]
        c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],));uid=c.fetchone()[0]
        fid=_factura(c,"MATERIE-864","2026-10-01","primita",1000)
        c.execute("UPDATE factura_linii SET cont_cheltuiala=%s,descriere='Articol Z3',cantitate=20,pret_unitar=50 WHERE factura_id=%s",(stoc,fid))
        stocuri_cv_api.intrare_din_factura(cn,f["schema"],fid,stoc,"2026-10-01")
        c.execute("SELECT id FROM articole WHERE denumire='Articol Z3'");aid=c.fetchone()[0]
        if explicit:c.execute("UPDATE articole SET cont_cheltuiala=%s WHERE id=%s",(explicit,aid))
    for cant in (12,4):
        w=deschide(pagina,"stocuri",["#cv-toggle",'[data-selectie="cv"]'],f["nume"])
        sel=w.locator("#cv-art")
        sel.locator(f'option[value="{aid}"]').wait_for(state="attached")
        sel.select_option(str(aid),force=True);w.locator("#cv-data").fill("2026-10-25")
        w.locator("#cv-cant").fill(str(cant));w.locator("#cv-doc").fill("BC-864-"+str(cant))
        w.locator("#cv-iesire").click();expect(w).to_contain_text(f"{cant*50},00 lei")
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        valideaza_note_z3(c)
        fisa=stocuri_cv_api.fisa(cn,f["schema"],aid)
        c.execute("""SELECT l.cont_debit,l.cont_credit,l.suma FROM inregistrari_linii l JOIN inregistrari i ON i.id=l.inregistrare_id
              WHERE i.document_ref IN ('BC-864-12','BC-864-4') AND i.status='validata' ORDER BY i.id""")
        linii=c.fetchall()
    assert tuple(Decimal(fisa["total_fizic"][k]) for k in ("cantitate","valoare"))==(4,200),fisa
    assert [Decimal(r["valoare"]) for r in fisa["linii"] if r["tip"]=="iesire"]==[600,200]
    fragment=uc_tenants.d406_stocuri_xml(f["tenant_id"],"2026-10-01","2026-10-31",cui,{"uid":uid})
    xml=ET.fromstring('<probe xmlns:nsSAFT="urn:StandardAuditFile-Taxation-Financial:RO">'+fragment+'</probe>')
    e=next(n for n in xml.iter() if n.tag.endswith("PhysicalStockEntry") and n.findtext("{*}ProductCode")==str(aid))
    assert tuple(Decimal(e.findtext("{*}"+k)) for k in ("ClosingStockQuantity","ClosingStockValue","UnitPrice"))==(4,200,50)
    assert linii==[(chelt,stoc,600),(chelt,stoc,200)],linii
    w=deschide(pagina,"balanta",firma=f["nume"])
    intro=w.locator("#b-intro");expect(intro).to_contain_text(re.compile(r"\d{2}/2026"))
    for _ in range(12):
        data=re.search(r"(\d{2})/(\d{4})",intro.inner_text())
        if data[0]=="10/2026":break
        w.locator("#b-next" if int(data[1])<10 else "#b-prev").click();expect(intro).not_to_contain_text(data[0])
    for cont in (chelt,stoc):
        expect(w.get_by_role("row").filter(has=pagina.get_by_text(cont,exact=True))).to_contain_text("800,00")


@pytest.mark.parametrize("tips", [0,300])
def test_AC865_audit2_incasari_separate_si_duplicat(pagina,srl_nou,tips):
    """Raport Z fără și cu bacșiș. Compară 5311, 5125, 462, TVA și contul de venit cu încasările și verifică repetarea."""
    f=srl_nou;venit="701" if tips else "707"
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET cont_venit_implicit=%s,platitor_tva=true WHERE id=1",(venit,))
    w=deschide(pagina,"raportz",firma=f["nume"])
    for k,v in [("data","2026-10-25"),("nui","8000000001"),("nr","0042"),("11","8880"),("num",5550+tips//2),("card",3330+tips//2),("bonuri",80)]:
        w.locator("#z-"+k).fill(str(v))
    if tips:
        campuri=w.get_by_label(re.compile("bac[sș]i[sș]",re.I))
        assert campuri.count(),"Lipsesc cei 300 lei de bacșiș de separat de vânzările de 8.880"
        if campuri.count()==1:campuri.fill(str(tips))
        else:
            for i in range(2):campuri.nth(i).fill(str(tips//2))
    with pagina.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/horeca/raport-z")) as raport:
        w.locator("#z-salveaza").click()
    r=raport.value;assert r.ok,r.text()
    def totaluri():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT id FROM inregistrari ORDER BY id");note=c.fetchall()
            c.execute("SELECT cont_debit,cont_credit,suma FROM inregistrari_linii ORDER BY id")
            return note,c.fetchall()
    inainte=totaluri()
    req=r.request
    dublura=pagina.request.fetch(req.url,method="POST",headers=req.all_headers(),data=req.post_data)
    assert dublura.status in (200,409,422) and totaluri()==inainte,(dublura.status,inainte,totaluri())
    _,linii=inainte
    def sold(cont):
        return sum(v*(int(cr==cont)-int(d==cont)) for d,cr,v in linii)
    assert (-sold("5311"),-sold("5125"))==(5550+tips//2,3330+tips//2),linii
    assert (sold(venit),sold("4427"),sold("462"))==(8000,880,tips),linii


@pytest.mark.parametrize("caz",["valid","cota_incompatibila","cota_pastrata","lipsa_platitor","lipsa_incasare"])
def test_AC867_audit2_intrebari_cote_si_confirmare(pagina,srl_nou,caz):
    """Validează o dată după completare. Schimbă data peste modificarea cotei sau între date compatibile. Golește fiecare întrebare separat."""
    f=srl_nou
    # Observatorul cererilor de scriere se armează înaintea oricărei interacțiuni cu formularul.
    cereri=[]
    def noteaza_scrierea(req):
        if req.method=="POST" and "facturi-primite/manual" in req.url:cereri.append(req.url)
    pagina.on("request",noteaza_scrierea)
    def facturi_scrise():
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT total FROM facturi WHERE numar='Z3-867' AND directie='primita'");return c.fetchall()
    w=deschide(pagina,"facturi",["#fac-primite","#fp-manual"],f["nume"])
    cui="403005055" if caz.startswith("lipsa") else "14399840"
    for k,v in [("cui",cui),("furnizor","DANTE INTERNATIONAL SA"),("adresa","Strada Probe"),("oras","București"),("numar","Z3-867"),("data","2026-10-25")]:
        w.locator("#pm-"+k).fill(v)
    for k,v in [("descriere","Serviciu local"),("cantitate","2"),("um","buc"),("pret","50")]:
        w.locator("#pm-l1-"+k).fill(v)
    w.locator("#pr-cont").fill("628")
    cot=w.locator("#pm-l1-cota");cot.locator("option[value='21']").wait_for(state="attached");cot.select_option("21",force=True)
    for k in ("platitor","furnizor-incasare"):
        sel=w.locator("#pr-"+k)
        if sel.count() and not caz.startswith("lipsa"):sel.select_option(label="Da" if k=="platitor" else "Nu",force=True)
    if caz.startswith("cota"):
        noua="2025-07-30" if caz=="cota_incompatibila" else "2026-11-02"
        with pagina.expect_response(lambda r:"/facturi/numerotare?data="+noua in r.url) as _:
            w.locator("#pm-data").fill(noua);w.locator("#pm-data").blur()
        cot.locator("option[value='19']" if caz=="cota_incompatibila" else "option[value='21']").wait_for(state="attached")
        assert cot.input_value()==("" if caz=="cota_incompatibila" else "21"),(noua,cot.input_value())
        if caz=="cota_incompatibila":
            assert re.search(r"cot[aă].*(alege|valabil|dat)|alege.*cot",w.inner_text(),re.I),w.inner_text()
        return
    b=w.locator("#pm-valideaza")
    if caz!="valid":
        # Furnizor sintetic neverificat. De la prima afișare, fără niciun clic pe «Validează» și fără nicio cerere de scriere:
        # ambele întrebări sunt pe ecran, fără răspuns, fiecare cu explicația ei lângă câmp.
        inactiv=lambda:b.is_disabled() or b.get_attribute("aria-disabled")=="true"
        intrebari={k:w.locator("#pr-"+k) for k in ("platitor","furnizor-incasare")}
        celelalte=lambda k:["#pr-"+a for a in intrebari if a!=k]
        langa=lambda k:explicatie_langa(intrebari[k],celelalte(k))
        def incearca_activarea():
            """Contabilul apasă oricum pe «Validează» inactiv: clicul ajunge la buton și nu produce nimic."""
            assert inactiv(),w.inner_text()
            b.scroll_into_view_if_needed()
            b.click(force=True)
            pagina.wait_for_timeout(400)
            assert not pagina.locator("#ca-ok").is_visible(),"Clicul pe «Validează» inactiv a deschis confirmarea"
            assert not cereri and facturi_scrise()==[],(caz,cereri,facturi_scrise())
        for k,x in intrebari.items():
            expect(x,f"Întrebarea {k} lipsește la un furnizor neverificat").to_have_count(1)
            expect(x).to_be_visible()
            assert x.input_value()=="",(k,x.input_value())
            assert spune_ce_lipseste(langa(k)),("lângă întrebare nu este afișată explicația ei",k,langa(k))
        incearca_activarea()
        raspuns={"platitor":"Da","furnizor-incasare":"Nu"}
        for k,x in intrebari.items():
            x.select_option(label=raspuns[k],force=True)
            assert not spune_ce_lipseste(langa(k)),("explicație statică, prezentă și după răspuns",k,langa(k))
        expect(b).to_be_enabled()
        # Golim numai întrebarea cazului: explicația apare la ea, nu și la cealaltă; nicio confirmare și nicio scriere.
        gol="platitor" if caz=="lipsa_platitor" else "furnizor-incasare"
        intrebari[gol].select_option("",force=True)
        for k in intrebari:
            assert spune_ce_lipseste(langa(k))==(k==gol),(k,langa(k))
        incearca_activarea()
        # După completare: o singură confirmare, o singură scriere, exact o factură.
        intrebari[gol].select_option(label=raspuns[gol],force=True)
        expect(b).to_be_enabled()
        b.click();conf=pagina.locator("#ca-ok");expect(conf).to_have_count(1);expect(conf).to_be_visible()
        with pagina.expect_response(lambda r:r.request.method=="POST" and "facturi-primite/manual" in r.url) as resp:conf.click()
        assert resp.value.ok,resp.value.text()
        expect(conf).not_to_be_visible()
        assert facturi_scrise()==[(121,)]
        assert len(cereri)==1,cereri
        return
    confirmari=[];scrieri=[]
    pagina.on("request",lambda req:scrieri.append(req.url) if req.method=="POST" and "primite" in req.url else None)
    b.click();conf=pagina.locator("#ca-ok");expect(conf).to_be_visible();confirmari.append(conf.count())
    with pagina.expect_response(lambda r:r.request.method=="POST" and "primite" in r.url) as resp:conf.click()
    assert resp.value.ok,resp.value.text()
    expect(conf).not_to_be_visible()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT total FROM facturi WHERE numar='Z3-867' AND directie='primita'")
        assert c.fetchall()==[(121,)]
    assert confirmari==[1] and len(scrieri)==1,scrieri


@pytest.mark.parametrize("mixt",[False,True],ids=["serviciu","serviciu_si_bun"])
def test_AC849_audit3_XML_generat_din_ecran_si_DUK(pagina,srl_nou,mixt,tmp_path):
    from pathlib import Path
    from core.test_regresii_17_5_Z16 import valideaza_octetii_anaf
    from base64 import b64decode
    from xml.etree import ElementTree as ET
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET inreg_art317=true,platitor_tva=false,adresa='Strada Probe',oras='Bucuresti',judet='B',banca='BCR',iban='RO49AAAA1B31007593840000', declarant_nume='Test',declarant_prenume='Ana',declarant_functie='Administrator' WHERE id=1")
        cod_special(c,True)
        c.execute("""INSERT INTO d301_operatiuni(an,luna,tip,nr_doc,data_doc,val_valuta,tip_valuta,curs,tva,partener_tara,partener_cod,partener_den)
                     VALUES(2026,8,5,'UE-Z3','15.08.2026',2000,'EUR',5,2100,'DE','123456789','Partener Z3')""")
        if mixt:
            c.execute("""INSERT INTO d301_operatiuni(an,luna,tip,nr_doc,data_doc,val_valuta,tip_valuta,curs,tva,partener_tara,partener_cod,partener_den)
                         VALUES(2026,8,1,'UE-BUN','17.08.2026',100,'EUR',5,105,'DE','123456789','Partener Z3')""")
    w=deschide(pagina,"declaratii",firma=f["nume"])
    w.locator("#dec-tip").wait_for()
    alege_tipul(pagina,"d301",zona=TOP)
    alege_perioada(pagina,2026,luna=8,zona=TOP);w.locator("#dec-continua").click()
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/d301/valideaza")) as rezultat:
        w.locator("#d301-regen").click()
    rasp=rezultat.value
    if not rasp.ok:
        raise RuntimeError(f"Pregătirea dosarului D301: HTTP {rasp.status}: {rasp.text()[:450]}")
    xml=b64decode(rasp.json()["xml_b64"],validate=True)
    dovada=valideaza_octetii_anaf(xml,"D301",Path(os.environ.get("PROBE",tmp_path))/"AC849"/("mixt" if mixt else "serviciu"))
    assert dovada["valid"] and dovada["sha256"]==dovada["dupa"],dovada
    rad=ET.fromstring(xml)
    assert Decimal(rad.get("tva4"))==2000*5*Decimal(".21")
    assert Decimal(rad.get("tva1","0"))==(105 if mixt else 0)
    expect(w).to_contain_text(re.compile("TVA total",re.I))
    suma="2.205,00" if mixt else "2.100,00"
    assert re.search(r"TVA total[^\n]*"+re.escape(suma),w.inner_text(),re.I),w.inner_text()


def test_AC848_audit3_sursa_anuala_si_documente_excluse(pagina,srl_nou):
    from e2e_bloc_b import _firma_gata,_asigura_serie,_client
    f=srl_nou
    _firma_gata(f);_asigura_serie(f)
    admise=[("C-1","2026-02-02",250000,"emisa","704"),("C-2","2026-07-07",144000,"emisa","704")]
    excluse=[("ANT","2025-12-19",993,"emisa","704"),("CIORNA","2026-09-10",119,"ciorna","704"),("ANUL","2026-09-11",238,"anulata","704"),("ACTIV","2026-09-12",476,"emisa","7583")]
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET platitor_tva=false,regim_fiscal='micro' WHERE id=1")
        c.execute("DELETE FROM vector_fiscal_perioade WHERE obligatie='tva'")
        for numar,data,suma,status,cont in admise+excluse:
            c.execute("INSERT INTO facturi(numar,data_emitere,total,total_lei,tva,directie,status,tert_nume,tert_cui) VALUES(%s,%s,%s,%s,0,'emisa',%s,'Client Z3','14399840') RETURNING id",(numar,data,suma,suma,status));fid=c.fetchone()[0]
            c.execute("INSERT INTO factura_linii(factura_id,descriere,cantitate,pret_unitar,cota_tva,valoare_neta,cont_venit) VALUES(%s,%s,1,%s,0,%s,%s)",(fid,"Serviciu" if cont=="704" else "Cedare imobilizare",suma,suma,cont))
            if status=="emisa":
                nid=nota(c,data,numar,"4111" if cont=="704" else "461",cont,suma)
                c.execute("UPDATE inregistrari SET factura_id=%s WHERE id=%s",(fid,nid))
    w=deschide(pagina,"facturi",["#fac-emite"],f["nume"]);_client(pagina)
    w.locator("#em-data").fill("2026-09-20");w.locator("#em-data").dispatch_event("change")
    for k,v in [("descriere","Serviciu"),("cantitate","1"),("um","ore"),("pret_unitar","1001")]:
        w.locator("#em-l0-"+k).fill(v)
    w.locator("#em-l0-pret_unitar").blur();pagina.wait_for_load_state("networkidle")
    baza=sum(o[2] for o in admise)
    t=w.inner_text()
    assert all(f"{x:,}".replace(",",".") in t for x in (baza,baza+1001)),t
    assert re.search(r"(?:factur|jurnal|registr|operațiun|document)[^\n]{0,100}(?:2026|anual|de la 1 ianuarie)|(?:2026|anual)[^\n]{0,100}(?:factur|jurnal|registr|operațiun|document)",t,re.I),t


@pytest.mark.parametrize("caz",["230","cotizatie","739"])
def test_AC860_audit3_venitul_in_jurnal_si_balanta(pagina,srl_nou,caz):
    from core import documente_api,jurnal_api
    f=srl_nou
    from e2e_bloc_b import _firma_gata
    _firma_gata(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET forma_juridica='ALTA',baza_contabila='ONG',platitor_tva=false WHERE id=1")
        c.execute("SELECT forma_juridica,baza_contabila FROM firma_profil WHERE id=1");assert c.fetchone()==("ALTA","ONG")
    w=operatiune(pagina,f["nume"],"ong")
    w.locator("#op-operatie").select_option("venit",force=True)
    w.locator("#op-data").fill("2026-11-20");w.locator("#op-suma").fill("4000")
    w.locator("#op-sursa").select_option("banca",force=True)
    fel=w.locator("#op-fel")
    if caz=="739":
        for optiune in fel.locator("option").all():
            assert not re.search(r"\b739\b",optiune.inner_text()),optiune.inner_text()
        if fel.locator('option[value="alte"]').count():
            fel.select_option("alte",force=True);w.locator("#op-trimite").click();pagina.wait_for_load_state("networkidle")
            assert not re.search(r"\b739\b",w.inner_text()),w.inner_text()
        with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
            c.execute("SELECT count(*) FROM inregistrari_linii WHERE cont_credit LIKE '739%%' OR cont_debit LIKE '739%%'")
            assert c.fetchone()[0]==0,"s-a scris o notă pe 739"
        return
    opt=fel.locator("option").filter(has_text=re.compile("230|redirec" if caz=="230" else "cotiza",re.I))
    assert opt.count()==1,fel.inner_text()
    fel.select_option(opt.get_attribute("value"),force=True)
    pagina.wait_for_load_state("networkidle")
    buton=w.locator("#op-trimite")
    assert buton.is_enabled(),w.inner_text()
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/nota-ong")) as schimb:
        buton.click()
    status=schimb.value.status
    schimb.value.finished()
    expect(w).not_to_contain_text("Se lucrează...")
    pagina.wait_for_load_state("networkidle")
    cont="7388" if caz=="230" else "731"
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT i.id,i.status,l.cont_debit,l.cont_credit,l.suma FROM inregistrari i JOIN inregistrari_linii l ON l.inregistrare_id=i.id WHERE i.data='2026-11-20'")
        linii=c.fetchall()
        assert [(d,cr,s) for _,_,d,cr,s in linii]==[("5121",cont,4000)],linii
        nid,st,*_=linii[0]
        if st=="ciorna":jurnal_api.valideaza(cn,f["schema"],nid)
        bal={r["cont"]:r for r in documente_api.balanta(cn,f["schema"],2026,11)}
        assert bal[cont]["rul_c"]==4000 and bal["5121"]["rul_d"]==4000,bal
    if caz=="230":
        # temeiul se afișează după răspuns, odată cu nota: se așteaptă pe ecran, nu se citește o singură dată
        expect(w).to_contain_text(re.compile(r"15.*(?:alin|\(2\)).*o\)",re.I|re.S))
        assert re.search(r"15.*(?:alin|\(2\)).*o\)",w.inner_text(),re.I),w.inner_text()


@pytest.mark.parametrize("cheltuieli",[0,2000,4900],ids=["profit4900","profit2900","profit_zero"])
@pytest.mark.parametrize("blocata",[False,True],ids=["deschisa","blocata"])
def test_AC862_audit3_simulare_cu_cheltuieli_in_luna_blocata(pagina,srl_nou,cheltuieli,blocata):
    f=srl_nou
    from e2e_bloc_b import _firma_gata
    _firma_gata(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET forma_juridica='ALTA',baza_contabila='ONG',platitor_tva=false WHERE id=1")
        c.execute("SELECT forma_juridica,baza_contabila FROM firma_profil WHERE id=1");assert c.fetchone()==("ALTA","ONG")
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        if cheltuieli:nota(c,"2026-11-12","Cheltuială aferentă numai excedentului economic","628","401",cheltuieli)
        if blocata:c.execute("INSERT INTO perioade_blocate(an,luna) VALUES(2026,11)")
        c.execute("SELECT id,status FROM inregistrari ORDER BY id");inainte=c.fetchall()
    w=operatiune(pagina,f["nume"],"ong")
    w.locator("#op-operatie").select_option("scutire",force=True)
    for k,v in (("data","2026-11-30"),("venituri_economice","16000"),("venituri_neimpozabile","111000"),("curs_eur","5")):w.locator("#op-"+k).fill(v)
    # Cheltuielile aferente se declară explicit, inclusiv zero: fără câmp nu există valoare declarată.
    camp=w.get_by_label(re.compile("cheltuieli.*(?:aferente|atribu|deduct)",re.I))
    expect(camp,"Câmpul cheltuielilor aferente veniturilor economice").to_have_count(1)
    camp.fill(str(cheltuieli))
    assert numar_camp(camp.input_value())==cheltuieli,camp.input_value()
    pagina.wait_for_load_state("networkidle")
    buton=w.locator("#op-trimite")
    assert buton.is_enabled(),w.inner_text()
    with pagina.expect_response(lambda r:r.request.method=="POST" and "/tenants/" in urlsplit(r.url).path) as raspuns:
        buton.click()
    stare=raspuns.value.status
    raspuns.value.finished()
    expect(w).not_to_contain_text("Se lucrează...")
    pagina.wait_for_load_state("networkidle")
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("SELECT id,status FROM inregistrari ORDER BY id")
        assert c.fetchall()==inainte
    t=w.inner_text();norm=t.replace(".","").replace("\u00a0"," ")
    assert stare<400,(stare,t)
    curs=bool(re.search(r"BNR|Banca Națională",t,re.I) and re.search("mediu.*anual|anual.*mediu",t,re.I))
    profit=max(0,16000-11100-cheltuieli)
    assert curs,(cheltuieli,t)
    # Fiecare câmp este o singură sumă în lei; calculele și explicațiile stau în afara lui.
    rezultat_fiscal_in_zona(w,profit)


@pytest.fixture(autouse=True)
def contul_scenariului(request, monkeypatch):
    """Alege cabinetul în fiecare caz, inclusiv în module cu firme din ambele cabinete."""
    suita = "srl_nou" in request.fixturenames
    monkeypatch.setenv("EMAIL_TEST", "patron@prisma-cont.test" if suita else "dovada.71507@sesiuneab.test")


@pytest.mark.parametrize("platitor",[False,True],ids=["fara_cod","platitor_normal"])
def test_AC851_regimul_de_la_data_facturii_fara_cod_special(pagina,srl_nou,platitor):
    from core import d301,d390
    from core.common import Perioada
    from core.test_lot10_tva_incasare import _factura
    from e2e_bloc_b import _firma_gata
    from xml.etree import ElementTree as ET
    f=srl_nou
    _firma_gata(f)
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET inreg_art317=false,platitor_tva=%s,tip_decont='lunar',platitor_tva_anaf_inceput=%s WHERE id=1",(platitor,'2026-01-01' if platitor else None))
        cod_special(c,False)
        c.execute("DELETE FROM vector_fiscal_perioade WHERE obligatie IN ('tva','317')")
        if platitor:
            c.execute("INSERT INTO vector_fiscal_perioade(obligatie,periodicitate,de_la) VALUES('tva','lunar','2026-01-01')")
        fid=_factura(c,"UE-M","2026-08-03","primita",10000,0,cui="DE136695976")
        c.execute("UPDATE facturi SET tert_tara='DE',axa_ic='servicii' WHERE id=%s",(fid,))
        if not platitor:
            c.execute("""INSERT INTO d301_operatiuni(an,luna,tip,nr_doc,data_doc,val_valuta,tip_valuta,curs,tva,partener_tara,partener_cod,partener_den,factura_id)
                  VALUES(2026,8,5,'UE-M','2026-08-03',2000,'EUR',5,2100,'DE','136695976','Partener Z3',%s)""",(fid,))
        per=Perioada(2026,luna=8)
        prof,ops=d301.pull(cn,f["schema"],per)
        xml301=ET.fromstring(d301.build_xml(d301.calcul_d301(prof,per,ops)))
        xml390=ET.fromstring(d390.build_xml(d390.calculeaza(cn,f["schema"],2026,8)))
    w=deschide(pagina,"declaratii",firma=f["nume"])
    sel=w.locator("#dec-tip")
    expect(sel).to_be_visible()
    datorate=sel.locator("optgroup").evaluate_all("(gs)=>gs.filter(g=>/datorate/i.test(g.label)).flatMap(g=>Array.from(g.children,o=>o.value))")
    operatii=[op for op in xml390.iter() if op.get("tip")=="S" and "136695976" in op.attrib.values()]
    if platitor:
        assert "d301" not in datorate and "d390" in datorate,datorate
        assert len(operatii)==1 and Decimal(operatii[0].get("baza"))==10000,ET.tostring(xml390)
    else:
        assert xml301.get("pers_inreg")=="1" and Decimal(xml301.get("tva4"))==2100
        assert not operatii, ET.tostring(xml390)


def test_AC863_SRL_pe_profit_pastreaza_D100_trimestrial(pagina,srl_nou):
    from datetime import date
    from core.firma_rezumat import _termene_una_firma
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET baza_contabila='A',regim_fiscal='profit' WHERE id=1")
        c.execute("SELECT id FROM public.users WHERE email=%s",(os.environ["EMAIL_TEST"],))
        uid=c.fetchone()[0]
    date_firma,err=_termene_una_firma(dict(id=f["tenant_id"],nume=f["nume"]),dict(uid=uid,rol="admin_firma",firm=f["cabinet_id"]),date(2026,10,1))
    w=deschide(pagina,"declaratii",firma=f["nume"])
    opt=w.locator("#dec-tip optgroup option[value=d100]").first
    expect(opt).to_be_attached()
    assert "datorate" in opt.locator("..").get_attribute("label").lower()
    assert not err and any(r["tip"].lower()=="d100" and str(r["termen"])[:10]=="2026-10-26" for r in date_firma["termene"]),date_firma


def test_AC868_plata_furnizor_pe_factura_888(pagina,srl_nou):
    from core.test_lot10_tva_incasare import _factura
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        fid=_factura(c,"M888","2026-11-02","primita",888,0,cui="18547290")
    linii_banca(f,[("Plata furnizor PARTENER PROBA SRL TVM888 CUI 18547290",-888)])
    w=deschide(pagina,"banca",firma=f["nume"])
    rand=w.locator("tbody[data-linie-id]").filter(has_text="TVM888")
    rand.locator(".tn-deschide").click()
    expect(rand.locator(".tn-detaliu")).to_be_visible()
    expect(rand).to_contain_text("888,00")
    with pagina.expect_response(lambda r:r.request.method=="POST" and urlsplit(r.url).path.endswith("/conteaza")) as rezultat:
        rand.locator("button[data-cont]").click()
    assert rezultat.value.ok,rezultat.value.text()
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("""SELECT i.factura_id,l.cont_debit,l.cont_credit,l.suma
                     FROM extras_linii x
                     JOIN inregistrari i ON (x.alocari->'inregistrari_ids') @> to_jsonb(ARRAY[i.id])
                     JOIN inregistrari_linii l ON l.inregistrare_id=i.id
                     WHERE x.descriere LIKE '%TVM888%' AND x.status='contat'""")
        assert c.fetchall()==[(fid,"401","5121",888)]



def test_AC857_cheltuieli_economice_si_comune_cu_cheie(pagina,srl_nou):
    from core import inchidere_lunara
    f=srl_nou
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        c.execute("UPDATE firma_profil SET baza_contabila='ONG',inchidere_lunara_121=true WHERE id=1")
        nota(c,"2026-10-01","Preluare","5121","1211",26000)
        nota(c,"2026-10-01","Preluare","5121","1213",4000)
        nota(c,"2026-10-02","Cotizații","5121","731",15000)
        nota(c,"2026-10-02","Vânzare curs","4111","704",3000)
        iduri=[nota(c,"2026-10-10","Document de serviciu", "628","401",suma,document=doc)
               for doc,suma in [("DON-1",7533),("EC-1",1210),("COM-1",100)]]
    w=deschide(pagina,"jurnal",firma=f["nume"])
    intro=w.locator("#j-rezumat .pf-intro")
    expect(intro).to_contain_text(re.compile(r"\d{2}/2026"))
    for _ in range(12):
        luna=re.search(r"(\d{2})/(\d{4})",intro.inner_text())
        if luna[0]=="10/2026":break
        w.locator("#j-next" if int(luna[1])<10 else "#j-prev").click()
        expect(intro).not_to_contain_text(luna[0])
    expect(intro).to_contain_text("10/2026")
    for ident,doc,activitate in zip(iduri,["DON-1","EC-1","COM-1"],["AFSP","economic","comun"]):
        row=w.locator(f'tbody[data-nota-id="{ident}"]')
        row.locator(".tn-deschide").click()
        expect(row).to_contain_text(doc)
        camp=row.get_by_role("combobox",name=re.compile("activitate",re.I))
        assert camp.count()==1, "Registrul nu permite atribuirea activității pe linia documentului"
        camp.select_option(value=activitate)
        if activitate=="comun":
            salveaza=row.get_by_role("button",name=re.compile("salvează",re.I))
            procent=row.get_by_label(re.compile("procent.*AFSP",re.I))
            justificare=row.get_by_label(re.compile("temei|cheie",re.I))
            procent.fill("")
            justificare.fill("")
            if not (salveaza.is_disabled() or salveaza.get_attribute("aria-disabled")=="true"):
                salveaza.click()
                expect(row).to_contain_text(re.compile("completează|lipsește|obligator",re.I))
            with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
                c.execute("""SELECT COUNT(*) FROM public.ong_repartizari a JOIN inregistrari_linii l
                             ON l.id=a.linie_id WHERE a.tenant_id=%s AND l.inregistrare_id=%s""",(f["tenant_id"],ident))
                assert c.fetchone()==(0,)
            procent.fill("60")
            row.get_by_label(re.compile("temei|cheie",re.I)).fill("60 m² din 100 m², contract COM-1")
        with pagina.expect_response(lambda r:r.request.method in ("POST","PUT","PATCH") and "/tenants/" in r.url) as raspuns:
            row.get_by_role("button",name=re.compile("salvează",re.I)).click()
        assert raspuns.value.ok,raspuns.value.text()
        pagina.wait_for_load_state("networkidle")
    with db.get_conn(f["schema"]) as cn,cn.cursor() as c:
        inchidere_lunara.inchide(cn,f["schema"],2026,10)
        c.execute("""SELECT cont,sum(s) FROM (
             SELECT cont_credit cont,suma s FROM inregistrari_linii UNION ALL
             SELECT cont_debit,-suma FROM inregistrari_linii) a
             WHERE cont IN ('1211','1213') GROUP BY cont""")
        sold=dict(c.fetchall())
    assert sold=={"1211":26000+15000-7533-60,"1213":4000+3000-1210-40},sold


def alege_luna_d112_pe_ecran(fereastra, nume):
    """Alege luna prin controlul disponibil contabilului, inclusiv în varianta nativă."""
    lista = fereastra.locator("#dec-luna + .ds-lista")
    buton = lista.get_by_role("button").and_(lista.locator(".ds-lista-titlu"))
    nativ = fereastra.get_by_role("combobox").and_(
        fereastra.locator("#dec-luna:not(.ds-lista-sursa):not(.alegere-sursa)")
    )
    expect(buton.or_(nativ), "D112: alegerea lunii trebuie să fie disponibilă pe ecran").to_be_visible()
    if nativ.is_visible():
        expect(nativ).to_be_enabled()
        nativ.select_option(label=nume)
        return
    buton.click()
    optiune = lista.get_by_role("option", name=nume, exact=True)
    expect(optiune, f"D112: luna {nume} trebuie să fie oferită în listă").to_be_visible()
    expect(optiune).not_to_have_class(re.compile(r"\bds-lista-inactiv\b"))
    optiune.click()
