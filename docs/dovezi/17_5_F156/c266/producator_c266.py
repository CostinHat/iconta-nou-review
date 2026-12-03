"""C266 · F155 pct. 9 — producătorul observațiilor pe cohorta celor 604 poziții (E și C), la 603×590 și 1366×768.

Măsoară interfața independent de etalon: din referinte_control_17_5_F154.tsv citește NUMAI cheia (pozitie, control, camp, conditie) și starea
sursei (documentat / fără sursă), niciodată coloana «valoare» sau sursa așteptării. Navigarea pe traseu e driverul F15 (copie cu un cârlig după
confirmarea identității, driver_f15.py). Ferestrele deschise de un gest se identifică prin catalogul nivel 2 (window_id după titlul
ferestrei și rol), nu prin etalon. Scrie <iesire>/index.jsonl (cheia, martor, sha256_martor) și câte un martor JSON pe cheie, cu commit,
rulare, selector_sau_gest, observat, traseul, captura și datele examinate.

[F156] Corecții după calibrare (sursa F155 nerulată, recuperată din ~/dovezi_17_5_F155/c266/):
- mediul bazei private (server_privat.PG) se impune ÎNAINTE de importul conftest/core.db, iar baza conexiunii se verifică (iconta_test pe portul
  privat 55432), ca nicio citire să nu ajungă în iconta_test de pe 8019 sau în producție;
- recensământul complet: toate cele 604 poziții ale oracolului de clase au o navigare și un rând în recensamant.jsonl (stare, motiv, captură),
  inclusiv cele fără nicio referință documentată (F155 le sărea);
- «stare_asteptata_inainte» (an, luna) se măsoară: perioada părintelui citită înaintea ultimului gest al traseului și după «←»;
- condiția «… traseu X» (efect_contract / operatii_contract / rol_dupa_efect): F155 grupa toate traseele aceluiași control într-un singur clic,
  deci traseele cu ferestre diferite ar fi dat «PICĂ» din construcție; acum traseul X se parcurge din catalogul nivel 2 (sursa traseului, nu
  etalonul): efectul = fereastra atinsă (titlu + rol în catalog), operațiile = activările controlului pe traseu, rolul = navigare dacă controlul a
  deschis fereastra; măsurarea unui traseu se refolosește în aceeași rulare pentru toate pozițiile cu același rol, rezoluție, control și traseu;
- «lipseste_din_operatie» (și «obligatoriu_contract» al câmpurilor liniei, fără stea în etichetă): câmpul încercat se golește, celelalte se
  completează valid, iar observația e ce numește motivul vizibil «Completează: …» al acțiunii principale (golirea singură blochează acțiunea);
- «obligatoriu_contract»: steaua din eticheta care învelește câmpul (F155 citea numai label[for]).

Uz: python producator_c266.py --repo <worktree E|C> --url http://127.0.0.1:8029 --faza E|C --commit <sha> --iesire <dir> [--pozitie L2_03 ...]
"""
import argparse
import asyncio
import csv
import hashlib
import json
import re
import sys
import time
import uuid
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

AICI = Path(__file__).resolve().parent
PACHET = Path.home() / "ghid_incoming"
sys.path.insert(0, str(AICI))
import driver_f15 as D  # noqa: E402
import server_privat as SP  # noqa: E402

TOP = D.TOP
GESTURI = {"operatii_contract", "rol_dupa_efect", "efect_contract", "id_destinatie_istoric"}


def norm(t):
    return " ".join(str(t or "").split())


#: [F156, faza E v1] condițiile «numai la starea testului» al căror test simulează datele: cardul Bancă (#bk-carduri) al probelor F15 / F153 /
#: F156 numără liniile unui răspuns al băncii interceptat de probă (`/banca/reconciliere`); producătorul nu reproduce acea stare, deci nu le
#: măsoară în starea reală (ar fi o abatere falsă); se numesc în rezumat ca nemăsurate. Celelalte condiții «numai la starea testului» (antet,
#: titlu, serie) privesc fereastra deschisă pe același traseu, fără date simulate, și se măsoară.
STARE_PROBA = "numai la starea testului"
CONTROALE_DATE_SIMULATE = ("#bk-carduri",)


def chei():
    """Cheile cohortei: {pozitie: [(control, camp, conditie)]} pentru rândurile documentate; restul sunt NEJUDECABIL la cititor."""
    out = {}
    with (PACHET / "referinte_control_17_5_F154.tsv").open() as src:
        for r in csv.DictReader(src, delimiter="\t"):
            if r["stare"] == "documentat" and STARE_PROBA in r["conditie"] and r["control"].startswith(CONTROALE_DATE_SIMULATE):
                out.setdefault(r["pozitie"], []).append((r["control"], "stare_proba:" + r["camp"], r["conditie"]))
            elif r["stare"] == "documentat":
                out.setdefault(r["pozitie"], []).append((r["control"], r["camp"], r["conditie"]))
    return out


def ferestre(catalog):
    """Titlul normalizat al ferestrei (fără semnul «?» al ajutorului) + rol -> window_id, din catalogul nivel 2."""
    m = {}
    for e in catalog["intrari"]:
        if e.get("tip", "fereastra") != "fereastra":
            continue
        for t in {e["expected"], e.get("expected603") or e["expected"]}:
            m.setdefault((D.norm(t), e["role"]), set()).add(e["window_id"])
    return m


def grupuri(lista):
    """Cheile unei poziții, împărțite pe navigări: texte fără gest într-o singură navigare, ajutorul pe identificator, fiecare control cu gest separat."""
    g = {}
    for control, camp, cond in lista:
        m = re.search(r"traseu (\S+)", cond)
        if camp.startswith("stare_proba:"):   # [F156, faza E v1] condiția cere starea simulată a unei probe: nemăsurat
            k = ("neexecutat", control)
        elif camp == "stare_asteptata_inainte":   # [F156, calibrare] înaintea testului «←»: altfel cheia intra în grupul clicului
            k = ("perioada", control)
        elif m and camp in GESTURI:
            k = ("traseu", control + "\x00" + m.group(1))
        elif camp in GESTURI or control == "←":
            k = ("clic", control)
        elif control.startswith("ajutor "):
            k = ("ajutor", control.split()[1])
        elif camp == "lipseste_din_operatie" or (camp == "obligatoriu_contract" and control.startswith(".")):
            k = ("golire", control + "\x00" + cond)
        else:
            k = ("static", "")
        g.setdefault(k, []).append((control, camp, cond))
    return g


JS_TITLURI = """() => [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].map(f => {
  const h = f.querySelector('h2.pf-titlu, h2'); return (h ? h.innerText : '').replace(/\\s+/g, ' ').trim(); })"""
JS_CORP = """() => { const f = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].at(-1) || document.querySelector('main') || document.body;
  return (f.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 4000); }"""


async def stare_pagina(page):
    return {"titluri": await page.evaluate(JS_TITLURI), "corp": await page.evaluate(JS_CORP), "url": page.url}


async def gaseste(page, control):
    """Locatorul controlului și descrierea gestului. Acțiunea principală se caută după rol (butonul primar al barei de jos), nu după etichetă."""
    top = page.locator(TOP).last
    if control.startswith("acțiune principală"):
        for sel in (".fereastra-jos .buton-primar", ".fereastra-jos [data-ds-primar='1']", ".buton-primar"):
            q = top.locator(sel).filter(visible=True)
            if await q.count():
                return q.first, "%s (fereastra de sus; %d vizibile)" % (sel, await q.count())
        return None, "nicio acțiune principală vizibilă în fereastra de sus"
    if control == "←":
        q = top.locator(".fereastra-antet button, .fereastra-sus button").filter(has_text="←").filter(visible=True)
        if not await q.count():
            q = top.locator("button[aria-label^='Înapoi'], .fereastra-inapoi").filter(visible=True)
        return (q.first, "butonul «←» din bara de sus") if await q.count() else (None, "fără «←» vizibil")
    if control.startswith(".fereastra"):
        # [F156, faza E v1] selectorul numește chiar fereastra («.fereastra h2.pf-titlu», «.fereastra .fereastra-jos»): se caută în stratul
        # ferestrei de sus, nu în interiorul ei (F155 căuta «.fereastra …» sub «.fereastra» și dădea «niciun element vizibil»)
        q = page.locator(".fereastra-overlay:not(.fundal) " + control).filter(visible=True)
        n = await q.count()
        return (q.last, "%s (stratul ferestrei de sus; %d vizibile)" % (control, n)) if n else (None, "%s: niciun element vizibil" % control)
    if re.match(r"^[#.\[a-z]", control):
        for scope, nume in ((top, "fereastra de sus"), (page, "pagina")):
            q = scope.locator(control).filter(visible=True)
            if await q.count():
                return q.last if nume == "pagina" else q.first, "%s (%s; %d vizibile)" % (control, nume, await q.count())
            if control.startswith(".fereastra"):
                break
        return None, "%s: niciun element vizibil" % control
    return None, "control descris, fără selector: %s" % control


def numar_ro(t):
    m = re.search(r"-?\d{1,3}(?:\.\d{3})*(?:,\d+)?|-?\d+(?:,\d+)?", t or "")
    if not m:
        return None
    try:
        return str(Decimal(m.group(0).replace(".", "").replace(",", ".")))
    except InvalidOperation:
        return None


async def valoare_document(page, control):
    """«Ionescu · brut»: rândul care conține numele, coloana al cărei cap conține eticheta; numărul în lei (zecimal canonic)."""
    nume, et = [x.strip() for x in control.split("·", 1)]
    date = await page.evaluate("""([nume, et]) => {
      const f = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].at(-1) || document.body;
      const out = [];
      for (const t of f.querySelectorAll('table')) {
        const cap = [...t.querySelectorAll('thead th')].map(x => x.innerText.replace(/\\s+/g,' ').trim());
        for (const r of t.querySelectorAll('tbody tr')) {
          if (!r.innerText.includes(nume)) continue;
          const cel = [...r.children].map(x => x.innerText.replace(/\\s+/g,' ').trim());
          out.push({cap, cel});
        }
      }
      return out; }""", [nume, et])
    for t in date:
        idx = [i for i, c in enumerate(t["cap"]) if et.casefold() == c.casefold()] or \
              [i for i, c in enumerate(t["cap"]) if et.casefold() in c.casefold()]
        if len(idx) == 1 and idx[0] < len(t["cel"]):
            return numar_ro(t["cel"][idx[0]]), "tabel: rândul «%s», coloana «%s»" % (nume, t["cap"][idx[0]]), t
    return None, "rândul «%s» cu coloana «%s» nu e în fereastra de sus" % (nume, et), date


async def obligatoriu(loc):
    return await loc.evaluate("""e => { const c = e.matches('input,select,textarea') ? e : e.querySelector('input,select,textarea');
      if (!c) return null; const lab = (c.id ? document.querySelector('label[for="'+CSS.escape(c.id)+'"]') : null) || c.closest('label');
      const stea = !!(lab && (lab.querySelector('.oblig') || /\\*/.test(lab.innerText)));
      const req = c.required || c.getAttribute('aria-required') === 'true' || stea;
      return {obligatoriu: req, editabil: !c.disabled && !c.readOnly, id: c.id, required: c.required, aria: c.getAttribute('aria-required'),
              eticheta: lab ? lab.innerText.replace(/\\s+/g, ' ').trim().slice(0, 120) : null, stea}; }""")


async def masoara_static(page, spec, keys, out):
    for control, camp, cond in keys:
        if camp == "valoare_document":
            v, gest, brut = await valoare_document(page, control)
            out.append(((control, camp, cond), v, gest, brut))
            continue
        loc, gest = await gaseste(page, control)
        if loc is None:
            out.append(((control, camp, cond), None, gest, None))
            continue
        if camp == "obligatoriu_contract":
            o = await obligatoriu(loc)
            v = None if o is None else (bool(o["obligatoriu"] and o["editabil"]) if "editat" in cond else bool(o["obligatoriu"]))
            out.append(((control, camp, cond), v, gest + "; required / aria-required / «*» în etichetă", o))
            continue
        text = norm(await loc.inner_text())
        out.append(((control, camp, cond), text, gest + "; textul vizibil (innerText)", {"text": text}))


async def masoara_ajutor(page, spec, fid, keys, out, md):
    """Deschide ajutorul cu identificatorul `fid` și citește blocurile lui în ordine; §n = al câtelea rând nevid al documentului cu același titlu."""
    top = page.locator(TOP).last
    b = top.locator("[data-ajutor]").filter(visible=True)
    alese = [i for i in range(await b.count()) if fid in (await b.nth(i).get_attribute("data-ajutor") or "").split(",")]
    if not alese:
        for k in keys:
            out.append((k, None, "semnul de ajutor %s nu e vizibil în fereastra de sus" % fid, None))
        return
    await b.nth(alese[0]).click()
    cont = page.locator(".aj-continut, .ajutor-continut, .aj-sectiune, .aj-linii").filter(visible=True)
    await cont.first.wait_for(timeout=8000)
    blocuri = await page.evaluate("""() => { const c = [...document.querySelectorAll('.aj-continut, .ajutor-continut')].filter(e => e.getClientRects().length).at(-1)
        || [...document.querySelectorAll('.aj-sectiune, .aj-linii')].filter(e => e.getClientRects().length).at(-1)?.parentElement;
      if (!c) return null;
      const t = c.closest('[role=dialog], .fereastra, .aj-panou') || c.parentElement;
      const titlu = (t.querySelector('h1, h2, .aj-titlu')?.innerText || '').replace(/\\s+/g,' ').trim();
      const b = [...c.querySelectorAll('h1, h2, h3, h4, p, li')].filter(e => !e.querySelector('p, li')).map(e => ({tag: e.tagName, text: e.innerText.replace(/\\s+/g,' ').trim()})).filter(x => x.text);
      return {titlu, b}; }""")
    for (control, camp, cond) in keys:
        n = int(control.split("§")[1])
        doc = md_doc(md, n)
        gest = "clic pe semnul de ajutor %s; blocul cu același loc în structura documentului «%s» (rândul %d)" % (fid, doc and doc["titlu"], n)
        if not blocuri or not doc:
            out.append(((control, camp, cond), None, gest + ": conținutul sau documentul lipsește", blocuri))
            continue
        idx = doc["linii"].index(n)
        corp = [x for x in blocuri["b"] if norm(x["text"]) != norm(doc["titlu"])]
        if len(corp) != len(doc["linii"]):
            out.append(((control, camp, cond), None, gest + ": %d blocuri pe ecran, %d rânduri în document" % (len(corp), len(doc["linii"])), blocuri))
            continue
        out.append(((control, camp, cond), corp[idx]["text"], gest, {"titlu_ecran": blocuri["titlu"], "bloc": corp[idx], "nr_blocuri": len(corp)}))


def md_doc(md, n):
    """Documentul din texte_ajutor_aprobate care conține rândul n: titlul (# …) și rândurile lui nevide, fără titlu (numerotare pe fișier)."""
    start = max((i for i, ln in enumerate(md, 1) if ln.startswith("# ") and i <= n), default=None)
    if start is None:
        return None
    end = next((i for i, ln in enumerate(md, 1) if i > start and ln.startswith("# ")), len(md) + 1)
    return {"titlu": md[start - 1][2:].strip(), "linii": [i for i in range(start + 1, end) if md[i - 1].strip()]}


async def deschide_subfereastra(page, spec):
    """«←» pe o poziție «stare a părintelui»: revenirea se măsoară din subfereastra deschisă pe acest traseu, deci întâi se deschide prima
    intrare a listei martorului de stare (primul element acționabil din selectorul martor_r4). -> descrierea gestului sau None."""
    cond = (spec.get("martor_r4") or {}).get("conditii") or []
    if spec.get("tip") != "stare_a_parintelui" or not cond:
        return ""
    top = page.locator(TOP).last
    sel = cond[0]["selector"]
    q = top.locator("%s button, %s [role=button], %s tr[tabindex], %s a[href]" % (sel, sel, sel, sel)).filter(visible=True)
    if not await q.count():
        return None
    inainte = await page.evaluate(JS_TITLURI)
    eticheta = norm(await q.first.inner_text())[:80]
    await q.first.click(timeout=5000)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 6:
        await asyncio.sleep(0.2)
        if await page.evaluate(JS_TITLURI) != inainte:
            return "subfereastra deschisă din %s («%s»); " % (sel, eticheta)
    return None


async def masoara_clic(page, spec, control, keys, out, win):
    if control == "←":
        sub = await deschide_subfereastra(page, spec)
        if sub is None:
            for k in keys:
                out.append((k, None, "poziție «stare a părintelui»: nicio subfereastră deschisă din lista martorului, revenirea nu se poate măsura", None))
            return
    else:
        sub = ""
    loc, gest = await gaseste(page, control)
    gest = sub + gest
    if loc is None:
        for k in keys:
            out.append((k, None, gest, None))
        return
    inainte = await stare_pagina(page)
    cereri, desc = [], []
    page.on("request", lambda r: cereri.append([r.method, urlsplit(r.url).path]) if r.method != "GET" else None)
    page.on("download", lambda d: desc.append(d.suggested_filename))
    # [F156, faza E v1] efecte fără schimbare de DOM: alegerea unui fișier, o fereastră nouă, un răspuns PDF / atașament (documentul se
    # generează pe server mai mult de 4 s: F155 număra al doilea clic ca a doua activare)
    page.on("filechooser", lambda fc: desc.append("alegere fișier"))
    page.on("popup", lambda pg: desc.append("fereastră nouă"))
    page.on("response", lambda r: desc.append("răspuns " + r.headers.get("content-type", "")) if (
        "application/pdf" in r.headers.get("content-type", "") or "attachment" in r.headers.get("content-disposition", "")) else None)
    clicuri, dupa = 0, inainte
    for asteptare in (12, 4):
        try:
            await loc.click(timeout=5000)
        except Exception as exc:
            gest += "; clic refuzat: " + str(exc).splitlines()[0][:120]
            break
        clicuri += 1
        t0 = time.monotonic()
        while time.monotonic() - t0 < asteptare:
            await asyncio.sleep(0.2)
            dupa = await stare_pagina(page)
            if dupa != inainte or cereri or desc:
                break
        if dupa != inainte or cereri or desc:
            break
    efect = dupa != inainte or bool(cereri) or bool(desc)
    navigare = dupa["titluri"] != inainte["titluri"] or dupa["url"] != inainte["url"]
    titlu = dupa["titluri"][-1] if dupa["titluri"] else ""
    ids = sorted(win.get((D.norm(titlu), spec["role"]), ())) if navigare else []
    brut = {"inainte": inainte, "dupa": dupa, "cereri": cereri, "descarcari": desc, "clicuri": clicuri}
    for (c, camp, cond) in keys:
        if camp == "operatii_contract":
            v = clicuri if efect else 0
        elif camp == "rol_dupa_efect":
            v = ("navigare" if navigare else "buton") if efect else None
        else:   # efect_contract, id_destinatie_istoric: fereastra deschisă, după titlu și rol în catalog
            v = ids[0] if len(ids) == 1 else (None if not ids else "|".join(ids))
        out.append(((c, camp, cond), v, gest + "; clic, %d activări; efect %s" % (clicuri, "observat" if efect else "neobservat"), brut))


JS_PERIOADA = r"""() => { const f = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].at(-1) || document.body;
  const t = (f.querySelector('.rezumat-fix .pf-intro, .pf-intro')?.innerText || '').replace(/\s+/g, ' ').trim();
  const m = t.match(/(?:^|\D)(\d{1,2})[.\/](\d{4})(?:\D|$)/); return {text: t.slice(0, 200), an: m ? +m[2] : null, luna: m ? +m[1] : null}; }"""


async def perioada(page, asteapta=0):
    """Perioada din antetul ferestrei de sus; cu `asteapta` > 0 se așteaptă (cel mult atâtea secunde) ca fereastra să-și încarce antetul.
    [F156, calibrare] citirea «înainte» se făcea imediat după gestul care deschide părintele, înaintea încărcării lui: NEEXECUTAT pe E."""
    t0 = time.monotonic()
    while True:
        p = await page.evaluate(JS_PERIOADA)
        v = {"an": p["an"], "luna": p["luna"]} if p["an"] and p["luna"] and 1 <= p["luna"] <= 12 else None
        if v or time.monotonic() - t0 >= asteapta:
            return p, v
        await asyncio.sleep(0.25)


async def masoara_perioada(page, control, keys, out, rec):
    """«←»: perioada părintelui (citită de PRE înaintea ultimului gest) și cea de după întoarcere; martorii ambelor ecrane."""
    inainte_brut, inainte = rec.get("perioada_inainte") or (None, None)
    loc, gest = await gaseste(page, control)
    dupa_brut, dupa = None, None
    if loc is not None:
        await loc.click(timeout=5000)
        t0 = time.monotonic()
        while time.monotonic() - t0 < 6:
            await asyncio.sleep(0.25)
            dupa_brut, dupa = await perioada(page)
            if dupa:
                break
    v = {"inainte": inainte, "dupa": dupa} if inainte and dupa else None
    brut = {"inainte": inainte_brut, "dupa": dupa_brut, "titluri_dupa": await page.evaluate(JS_TITLURI)}
    for k in keys:
        out.append((k, v, gest + "; perioada din antetul părintelui înaintea ultimului gest al traseului și după clic pe «←»", brut))


async def masoara_traseu(page, spec_x, control, rec, win):
    """Traseul X atins: driverul a confirmat identitatea ferestrei lui X după martorul catalogului (titlu, firmă, martor_r4), deci fereastra
    atinsă este cea a intrării X; candidații după titlu (aceleași titluri au și alte ferestre, ex. «Control fiscal» la cabinet și la firmă)
    se păstrează în date. [F156, calibrare] F155 lua numai titlul: ferestrele omonime ieșeau ambigue, iar cele cu martor de stare (listă,
    acțiune absentă) n-aveau titlu în catalog."""
    titluri = await page.evaluate(JS_TITLURI)
    titlu = titluri[-1] if titluri else ""
    candidati = sorted(win.get((D.norm(titlu), spec_x["role"]), ()))
    ids = [spec_x["window_id"]] if rec.get("stare") in ("IDENTITATE CONFIRMATĂ", "REFUZ DOCUMENTAT", "NEAPLICABIL ROLULUI") else candidati
    activari = sum(1 for g in rec["gesturi"] if g[0] == control)
    return {"titlu_final": titlu, "ferestre": ids, "candidati_dupa_titlu": candidati, "activari": activari, "gesturi": list(rec["gesturi"]),
            "identitate": "confirmată (%s)" % rec.get("stare"), "martor": rec.get("martor")}


#: [F156, calibrare] formularul notei noi (singurul cu chei «lipseste_din_operatie» în etalon): valori valide pentru «celelalte câmpuri»
#: (luna 10/2026 a firmei F1, deschisă în snapshot; conturi din planul F1); câmpul încercat se golește.
VALIDE_NOTA = {"#je-data": "2026-10-15", ".je-deb": "5311", ".je-cre": "5121", ".je-sum": "100"}   # conturi fără partener (4111 cere partenerul: calibrarea 7)
JS_MOTIV = r"""() => { const f = [...document.querySelectorAll('.fereastra-overlay:not(.fundal) .fereastra')].at(-1) || document.body;
  const t = (f.innerText || '').replace(/\s+/g, ' '); const m = t.match(/Completează:\s*(.*?)(?:\s+Salvează|\.|$)/);
  const p = f.querySelector('.fereastra-jos .buton-primar, .buton-primar');
  return {motiv: m ? m[1].trim() : null, primar_activ: p ? !(p.disabled || p.getAttribute('aria-disabled') === 'true') : null}; }"""


async def masoara_golire(page, ctl, keys, out):
    """Câmpul încercat gol, celelalte valide: ce numește motivul vizibil «Completează: …» al acțiunii principale (lipseste_din_operatie)
    și dacă golirea lui singură blochează acțiunea (obligatoriu_contract pe câmpurile liniei, fără stea în etichetă)."""
    control, cond = ctl.split("\x00")
    top = page.locator(TOP).last
    tinta = "#je-data" if control == "#je-salveaza" else control
    for sel, val in VALIDE_NOTA.items():
        q = top.locator(sel).first
        if not await q.count():
            for k in keys:
                out.append((k, None, "câmpul %s lipsește din formular" % sel, None))
            return
        await q.fill("" if sel == tinta else val)
        await q.dispatch_event("change")
    await asyncio.sleep(0.4)
    st = await page.evaluate(JS_MOTIV)
    gest = "formularul notei: %s golit, celelalte valide (%s); motivul vizibil al acțiunii principale" % (
        tinta, ", ".join("%s=%s" % kv for kv in VALIDE_NOTA.items() if kv[0] != tinta))
    for (c, camp, cnd) in keys:
        if camp == "lipseste_din_operatie":
            v = st["motiv"] if st["motiv"] is not None else ""
        else:
            v = bool(st["motiv"]) or st["primar_activ"] is False
        out.append(((c, camp, cnd), v, gest, st))


async def main(a):
    repo = Path(a.repo).resolve()
    sys.path[:0] = [str(repo / "frontend_test/e2e"), str(repo)]
    import os
    import importlib.util   # același mediu ca serverul privat (server_privat._porneste_arbore): secretul sesiunilor de test, simulatoarele;
    spec_ep = importlib.util.spec_from_file_location("e2e_poarta_mediu", repo / "scripts" / "e2e_poarta.py")   # încărcat după cale: scripts/
    ep = importlib.util.module_from_spec(spec_ep)                                                             # în sys.path ar umbri
    cale0, module0 = list(sys.path), set(sys.modules)                                                         # frontend_test/e2e/curatenie.py
    spec_ep.loader.exec_module(ep)
    os.environ.update(ep._env_test())
    sys.path[:] = cale0                         # e2e_poarta își pune scripts/ în cale și își încarcă scripts/curatenie.py: le scot,
    for m in set(sys.modules) - module0:        # ca `conftest` să-și ia propriul curatenie (frontend_test/e2e)
        del sys.modules[m]
    os.environ.update(SP.PG, ICONTA_MEDIU="test")
    os.chdir(repo)
    from conftest import sesiune, sql
    if sql("select current_database(), current_setting('port')") != [("iconta_test", SP.PGPORT)]:
        raise SystemExit("Bază străină: se cere iconta_test din clusterul privat (port %s)" % SP.PGPORT)
    catalog = json.loads((PACHET / "surse_clasa/catalog_nivel2_17_5_F15.json").read_text())
    md = (PACHET / "surse_clasa/texte_ajutor_aprobate_17_5_F15.md").read_text().splitlines()
    win = ferestre(catalog)
    firma_win = {}
    for e_ in catalog["intrari"]:
        firma_win.setdefault(e_["window_id"], set()).add(e_.get("firm"))
    k = chei()
    spec_id = {e["id"]: e for e in catalog["intrari"]}
    toate = sorted(json.loads((PACHET / "surse_clasa/oracol_clase_17_5_F15.json").read_text())["pozitii"])
    if len(toate) != 604:
        raise SystemExit("Cohorta oracolului nu are 604 poziții")
    poz = toate
    if a.pozitie:
        poz = [p for p in poz if p.split("|")[0] in set(a.pozitie)]
    out_dir = Path(a.iesire)
    out_dir.mkdir(parents=True, exist_ok=False)
    (out_dir / "martori").mkdir()
    (out_dir / "capturi").mkdir()
    opts = argparse.Namespace(url=a.url, atribuite=[str(r[0]) for r in sql(
        "select t.cui from public.tenants t join public.user_tenants u on u.tenant_id=t.id where u.user_id=%s order by t.id", (71508,))])
    tokens = {}
    cache_traseu = {}
    rulare = a.rulare or uuid.uuid4().hex
    index = []
    rezumat = {"commit": a.commit, "faza": a.faza, "rulare": rulare, "pozitii": len(poz), "neexecutate": [], "stari": {}, "nemasurate": []}
    recens = []
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        br = await pw.chromium.launch()
        for p in poz:
            traseu, rez = p.split("|")
            spec = spec_id.get(traseu)
            w, h = (int(x) for x in rez.split("x"))
            if spec is None:
                rezumat["neexecutate"].append([p, "traseu absent din catalog"])
                continue
            if spec["role"] not in tokens:
                tokens[spec["role"]] = sesiune("dovada.%s@sesiuneab.test" % D.ACCOUNTS[spec["role"]])
            grup = grupuri(k.get(p, []))
            if not any(fel not in ("neexecutat", "traseu") for fel, _ in grup):
                grup[("recensamant", "")] = []   # poziția fără referință documentată: numai navigarea, starea și captura
            for (fel, ctl), keys in grup.items():
                obs = []
                if fel == "neexecutat":
                    for (control, camp, cond) in keys:
                        rezumat["nemasurate"].append([p, control, camp.removeprefix("stare_proba:"), cond,
                                                      "starea datelor simulate ale probei nu e reprodusă de producător (%s)" % STARE_PROBA])
                    continue

                if fel == "traseu":
                    control, tx = ctl.split("\x00")
                    spec_x = spec_id.get(tx)
                    ck = (rez, tx, control)
                    if ck not in cache_traseu and spec_x is not None:
                        if spec_x["role"] not in tokens:
                            tokens[spec_x["role"]] = sesiune("dovada.%s@sesiuneab.test" % D.ACCOUNTS[spec_x["role"]])
                        rez_tr = {}

                        async def hook_tr(page, spec_, size, rec, rez_tr=rez_tr, control=control, spec_x=spec_x):
                            rez_tr.update(await masoara_traseu(page, spec_x, control, rec, win))
                        D.HOOK, D.PRE = hook_tr, None
                        rec_x = D.masura(spec_x, (w, h), rulare)
                        t0 = time.monotonic()
                        try:
                            image, _exp = await asyncio.wait_for(D.o_incercare(br, spec_x, (w, h), opts, catalog["firme"], tokens[spec_x["role"]], rec_x), 90)
                        except Exception as exc:
                            image, rec_x["motiv"] = None, "navigare: " + str(exc).splitlines()[0][:200]
                        if not rez_tr and rec_x.get("dom") and any(g[0] == control for g in rec_x["gesturi"]):
                            # identitatea ferestrei X neconfirmată, dar controlul a fost activat: se măsoară fereastra efectiv deschisă
                            # (abatere observată), marcată distinct de lipsa măsurării
                            titlu = rec_x["dom"].get("titlu") or ""
                            antet = rec_x["dom"].get("antet") or ""
                            firma_obs = next((f for f, v in catalog["firme"].items() if v["nume"] in antet and v["cui"] in antet), None)
                            cand = sorted(win.get((D.norm(titlu), spec_x["role"]), ()))
                            if len(cand) > 1:   # ferestre omonime: firma din antetul observat le desparte (cabinet = fără firmă)
                                cand = [c for c in cand if firma_win.get(c, {None}) & {firma_obs}] or cand
                            rez_tr.update({"titlu_final": titlu, "ferestre": cand, "firma_observata": firma_obs,
                                           "activari": sum(1 for g in rec_x["gesturi"] if g[0] == control), "gesturi": list(rec_x["gesturi"]),
                                           "identitate": "neconfirmată: " + (rec_x.get("motiv") or "")[:200]})
                        cap = None
                        if image:
                            cap = "capturi/traseu_%s_%s.png" % (re.sub(r"[^A-Za-z0-9_]+", "_", tx)[:100], w)
                            (out_dir / cap).write_bytes(image)
                        cache_traseu[ck] = {"rec": {k_: rec_x.get(k_) for k_ in ("stare", "motiv", "eroare_masura", "gesturi")}, "masura": rez_tr,
                                            "captura": cap, "sha256_captura": hashlib.sha256(image).hexdigest() if image else None,
                                            "durata_s": round(time.monotonic() - t0, 2)}
                    c_ = cache_traseu.get(ck)
                    if c_ is None or not c_["masura"]:
                        motiv = "traseu absent din catalog" if spec_x is None else (c_["rec"].get("motiv") or c_["rec"].get("eroare_masura") or "fără măsurare")
                        for (control_, camp, cond) in keys:
                            rezumat["neexecutate"].append([p, control_, camp, motiv[:200]])
                        continue
                    mt = c_["masura"]
                    gest = "traseul %s din catalogul nivel 2 (rol %s, %s); controlul %s activat de %d ori; fereastra finală «%s»; identitate %s" % (
                        tx, spec_x["role"], rez, control, mt["activari"], mt["titlu_final"], mt["identitate"])
                    for (control_, camp, cond) in keys:
                        if camp == "operatii_contract":
                            v = mt["activari"]
                        elif camp == "rol_dupa_efect":
                            v = "navigare" if mt["activari"] and mt["ferestre"] else None
                        else:
                            v = mt["ferestre"][0] if len(mt["ferestre"]) == 1 else ("|".join(mt["ferestre"]) or None)
                        if v is None:
                            rezumat["neexecutate"].append([p, control_, camp, gest[:200]])
                            continue
                        m = {"pozitie": p, "control": control_, "camp": camp, "conditie": cond, "commit": a.commit, "rulare": rulare,
                             "selector_sau_gest": gest, "observat": v,
                             "traseu": {"traseu": tx, "rezolutie": rez, "rol": spec_x["role"], "fereastra": spec_x["window_id"],
                                        "stare_navigare": c_["rec"]["stare"], "captura": c_["captura"], "sha256_captura": c_["sha256_captura"],
                                        "durata_s": c_["durata_s"], "refolosit_in_rulare": True},
                             "date_examinate": mt}
                        raw = json.dumps(m, ensure_ascii=False, indent=1, default=str).encode()
                        fn = "martori/%s.json" % hashlib.sha256(("|".join((p, control_, camp, cond))).encode()).hexdigest()[:24]
                        (out_dir / fn).write_bytes(raw)
                        index.append({"pozitie": p, "control": control_, "camp": camp, "conditie": cond, "martor": fn,
                                      "sha256_martor": hashlib.sha256(raw).hexdigest()})
                    continue

                async def hook(page, spec_, size, rec, fel=fel, ctl=ctl, keys=keys, obs=obs):
                    if fel == "static":
                        await masoara_static(page, spec_, keys, obs)
                    elif fel == "ajutor":
                        await masoara_ajutor(page, spec_, ctl, keys, obs, md)
                    elif fel == "perioada":
                        await masoara_perioada(page, ctl, keys, obs, rec)
                    elif fel == "clic":
                        await masoara_clic(page, spec_, ctl, keys, obs, win)
                    elif fel == "golire":
                        await masoara_golire(page, ctl, keys, obs)

                async def pre(page, rec, fel=fel):
                    if fel == "perioada":
                        rec["perioada_inainte"] = await perioada(page, asteapta=8)
                D.HOOK = hook
                D.PRE = pre
                rec = D.masura(spec, (w, h), rulare)
                t0 = time.monotonic()
                try:
                    image, _exp = await asyncio.wait_for(D.o_incercare(br, spec, (w, h), opts, catalog["firme"], tokens[spec["role"]], rec), 90)
                except Exception as exc:
                    image, rec["motiv"] = None, "navigare: " + str(exc).splitlines()[0][:200]
                rezumat["stari"][rec["stare"]] = rezumat["stari"].get(rec["stare"], 0) + 1
                nume = re.sub(r"[^A-Za-z0-9_]+", "_", "%s_%s_%s_%s" % (traseu, w, fel, ctl))[:150]
                cap = None
                if image:
                    cap = "capturi/%s.png" % nume
                    (out_dir / cap).write_bytes(image)
                urma = {"traseu": traseu, "rezolutie": rez, "rol": spec["role"], "fereastra": spec["window_id"], "stare_navigare": rec["stare"],
                        "motiv_navigare": rec.get("motiv", ""), "eroare_masura": rec.get("eroare_masura", ""), "gesturi_traseu": rec["gesturi"],
                        "captura": cap, "sha256_captura": hashlib.sha256(image).hexdigest() if image else None, "durata_s": round(time.monotonic() - t0, 2)}
                if not any(r["pozitie"] == p for r in recens):
                    recens.append({"pozitie": p, **urma})
                if fel == "recensamant":
                    continue
                if not obs:
                    rezumat["neexecutate"].append([p, fel, ctl, rec.get("motiv") or rec.get("eroare_masura") or "fără măsurare"])
                    continue
                for (control, camp, cond), v, gest, brut in obs:
                    if v is None:
                        rezumat["neexecutate"].append([p, control, camp, gest[:200]])
                        continue
                    m = {"pozitie": p, "control": control, "camp": camp, "conditie": cond, "commit": a.commit, "rulare": rulare,
                         "selector_sau_gest": gest, "observat": v, "traseu": urma, "date_examinate": brut}
                    raw = json.dumps(m, ensure_ascii=False, indent=1, default=str).encode()
                    fn = "martori/%s.json" % hashlib.sha256(("|".join((p, control, camp, cond))).encode()).hexdigest()[:24]
                    (out_dir / fn).write_bytes(raw)
                    index.append({"pozitie": p, "control": control, "camp": camp, "conditie": cond, "martor": fn,
                                  "sha256_martor": hashlib.sha256(raw).hexdigest()})
            print("[c266]", p, len(index), flush=True)
        await br.close()
    with (out_dir / "index.jsonl").open("w") as f:
        for x in index:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    with (out_dir / "recensamant.jsonl").open("w") as f:
        for x in recens:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    rezumat["observatii"] = len(index)
    rezumat["recensamant"] = len(recens)
    (out_dir / "rezumat.json").write_text(json.dumps(rezumat, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in rezumat.items() if k != "neexecutate"}, ensure_ascii=False), "neexecutate:", len(rezumat["neexecutate"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--url", required=True)
    ap.add_argument("--faza", choices=("E", "C"), required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--rulare")
    ap.add_argument("--iesire", required=True)
    ap.add_argument("--pozitie", action="append")
    asyncio.run(main(ap.parse_args()))
