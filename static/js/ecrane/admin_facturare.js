// admin_facturare.js — [17.5-Z25, AC1031, AC1048] Admin › Facturare: facturile de abonament ale cabinetelor și plățile de lămurit. Lista ocupă toată
// lățimea; un rând se deschide în fereastra lui, cu toate acțiunile (DS cap.2a). Nimic nu se emite fără «Emite».
import { api, ALEGE, atributeInactiv, esc, bani, dataRo, cate, arataMesaj, arataRefuzul, confirmaCaseta, descarca, refuzPeRand, numarCuSerie, dataIso } from "../api.js?v=4380f82fc7";
import { tabelDS } from "../ds_piese.js?v=81d876d05d";
import { lunaText, randuriFactura } from "./abonament_ecran.js?v=20962cf1b0";

const FILE = [["emis", "De emis", (f) => !f.emisa], ["emise", "Emise", (f) => f.emisa], ["restante", "Restanțe", (f) => f.stare === "Restantă"], ["plati", "Plăți de lămurit", null]];
const EMAIL = { livrat: "Email livrat", trimis: "Email trimis", respins: "Email respins", fara_raspuns: "Email fără răspuns" };
const WHATSAPP = { trimis: "trimis", livrat: "livrat", citit: "citit", esuat: "nelivrat", netrimis: "netrimis" };

export async function randeazaAdminFacturare(corp, nav) {
  const stare = randeazaAdminFacturare.stare ||= { fila: "emis" };
  corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
  let d;
  try { d = await api.get("/admin/facturare"); }
  catch { corp.innerHTML = `<p class="ecran-nota">Facturile nu s-au putut citi. Încearcă din nou.</p>`; return; }
  const numar = (k, fn) => (fn ? d.facturi.filter(fn) : d.plati).length;
  corp.innerHTML = `<h2 class="pf-titlu">Facturare</h2><p class="pf-intro">Abonamentele cabinetelor. Facturile se pregătesc singure pe 1 ale lunii și pleacă numai după «Emite».</p>
    ${(d.emitent_lipsuri || []).length ? `<p class="msg-avert">Firma care emite facturile nu e gata. Lipsesc: ${esc(d.emitent_lipsuri.join(", "))}.</p>` : ""}
    <div class="rap-tabs" role="tablist">${FILE.map(([k, t, fn]) => `<button type="button" role="tab" class="rap-tab" aria-selected="false" data-fila="${k}">${t} <b>${numar(k, fn)}</b></button>`).join("")}</div>
    <div id="fa-lista"></div>`;
  const marcheaza = () => corp.querySelectorAll("[data-fila]").forEach((x) => { const activ = x.dataset.fila === stare.fila; x.classList.toggle("rap-tab-activ", activ); x.setAttribute("aria-selected", String(activ)); });
  corp.querySelectorAll("[data-fila]").forEach((b) => b.addEventListener("click", () => { stare.fila = b.dataset.fila; marcheaza(); deseneaza(); }));
  marcheaza();
  function deseneaza() {
    const zona = corp.querySelector("#fa-lista"), fn = FILE.find((x) => x[0] === stare.fila)[2];
    if (!fn) {
      tabelDS(zona, { gol: "Nicio plată de lămurit.", coloane: [{ cheie: "data", titlu: "Data" }, { cheie: "suma", titlu: "Suma (lei)", tip: "num" }, { cheie: "platitor", titlu: "Plătitor" }, { cheie: "motiv", titlu: "De ce" }],
        randuri: d.plati.map((p) => ({ celule: { data: dataRo(p.data), suma: bani(p.suma), platitor: p.platitor || "", motiv: p.motiv || "" }, laClic: () => nav.deschide("Plată de lămurit", (c) => ecranPlata(c, nav, p, d)) })) });
      return;
    }
    const f = d.facturi.filter(fn);
    tabelDS(zona, { gol: stare.fila === "emis" ? "Nicio factură de emis." : "Nicio factură.", coloane: [{ cheie: "cabinet", titlu: "Cabinet" }, { cheie: "luna", titlu: "Luna" }, { cheie: "total", titlu: "Total (lei)", tip: "num" }, { cheie: "stare", titlu: "Stare", tip: "stare" }, { cheie: "email", titlu: "Email" }],
      randuri: f.map((x) => ({ celule: { cabinet: x.cabinet, luna: lunaText(x.luna), total: bani(x.total), email: EMAIL[x.email] || (x.emisa ? "Fără răspuns" : "") }, stare: { text: x.stare, ton: x.ton },
        laClic: () => nav.deschide(`${x.cabinet} · ${lunaText(x.luna)}`, (c) => ecranFactura(c, nav, x)) })),
      subsol: f.length ? `${cate(f.length, "factură", "facturi")} · ${bani(f.reduce((s, x) => s + Math.round(Number(x.total) * 100), 0) / 100)} lei` : "" });
  }
  deseneaza();
}

function ecranFactura(corp, nav, f) {
  const titlu = f.emisa ? `Factura ${numarCuSerie(f.serie, f.numar)}` : "Factură de emis";
  corp.innerHTML = `<h2 class="pf-titlu">${esc(titlu)}</h2>
    <p class="pf-intro">${esc(f.cabinet)} · <b>${esc(f.stare)}</b>${f.scadenta ? ` · scadența ${dataRo(f.scadenta)}` : ""}${f.emisa ? ` · ${EMAIL[f.email] || "emailul nu are încă răspuns"}` : ""}</p>
    <p class="pf-intro">Datele de facturare: ${f.date_confirmate ? `confirmate de cabinet pe ${dataRo(f.confirmate_la)}` : "neconfirmate de cabinet"} · ultimul mesaj: ${(EMAIL[f.adresa] || "niciunul").toLowerCase()} · WhatsApp: ${WHATSAPP[f.whatsapp] || "nefolosit"}</p>
    ${f.motiv ? `<p class="msg-avert">${esc(f.motiv)}</p>` : ""}
    <ul>${randuriFactura(f.randuri)}</ul><p>Total: <b>${bani(f.total)} lei</b>${f.emisa && f.rest !== f.total ? ` · rest de plată ${bani(f.rest)} lei` : ""}</p>
    <div id="fa-act" class="fa-actiuni" data-actiune="GET /cabinet/abonament/facturi/{fid}/pdf"></div><div id="fa-msg"></div>`;
  const act = corp.querySelector("#fa-act"), msg = corp.querySelector("#fa-msg");
  if (f.facut) { arataMesaj(msg, f.facut, "ok"); f.facut = null; }   // fereastra se redesenează la întoarcerea din «Amână scadența»
  const buton = (text, cls, actiune, fn) => { const b = document.createElement("button"); b.type = "button"; b.className = cls; b.textContent = text; b.dataset.actiune = actiune; b.addEventListener("click", () => fn(b)); act.appendChild(b); return b; };
  const lucru = (cale, date, dupa) => async (b) => {
    b.disabled = true; arataMesaj(msg, "Se lucrează...", "info");
    try { dupa(await api.post(cale, date)); } catch (e) { arataRefuzul(corp, e, msg); } finally { b.disabled = false; }
  };
  const plecat = (r) => arataMesaj(msg, r.plecat ? "A plecat." : r.motiv, r.plecat ? "ok" : "eroare");
  if (!f.emisa) {
    if (f.stare === "De emis") buton("Emite", "buton-primar", "POST /admin/facturare/{fid}/emite", (b) => confirmaCaseta(act, `Emiți factura de ${bani(f.total)} lei pentru ${esc(f.cabinet)}? Pleacă pe email și în SPV.`,
      () => lucru(`/admin/facturare/${f.id}/emite`, {}, (r) => {
        act.textContent = "";
        const rau = [!r.spv.plecat && `e-Factura: ${r.spv.motiv}`, !r.email.plecat && `Emailul: ${r.email.motiv}`].filter(Boolean);
        arataMesaj(msg, [`Factura ${r.numar} este emisă.`, ...rau].join("\n"), rau.length ? "avert" : "ok");
      })(b), { textOk: "Emite" }));
    buton("Recalculează", "buton-secundar", "POST /admin/facturare/{fid}/refa", lucru(`/admin/facturare/${f.id}/refa`, {}, () => nav.inapoi()));
  } else {
    buton("PDF", "buton-secundar", "GET /cabinet/abonament/facturi/{fid}/pdf", (b) => descarca(`/cabinet/abonament/facturi/${f.id}/pdf`, `factura_iconta_${f.id}.pdf`).catch((e) => refuzPeRand(b, (e && e.mesaj) || "PDF-ul nu s-a putut descărca.")));
    buton("Retrimite emailul", "buton-secundar", "POST /admin/facturare/{fid}/retrimite", lucru(`/admin/facturare/${f.id}/retrimite`, { unde: "email" }, plecat));
    buton("Retrimite în SPV", "buton-secundar", "POST /admin/facturare/{fid}/retrimite", lucru(`/admin/facturare/${f.id}/retrimite`, { unde: "spv" }, plecat));
    if (Number(f.rest) > 0) buton("Amână scadența", "buton-secundar", "POST /admin/facturare/{fid}/amana", () => nav.deschide("Amână scadența", (c) => ecranAmana(c, nav, f)));
  }
  if (!f.date_confirmate) buton("Cere confirmarea datelor", "buton-secundar", "POST /admin/cabinete/{firm_id}/cere-date-facturare", (b) => confirmaCaseta(act,
    `Trimiți cabinetului ${esc(f.cabinet)} mesajul «Verifică datele de facturare»? Pleacă pe email și apare în aplicația lui.`, () => lucru(`/admin/cabinete/${f.cabinet_id}/cere-date-facturare`, {}, plecat)(b), { textOk: "Trimite" }));
  buton("Gratuitate și tarif", "buton-secundar", "GET /admin/cabinete/{cid}/gratuitate", () => nav.deschide(`Gratuitate și tarif: ${f.cabinet}`, (c) => ecranGratuitate(c, nav, { id: f.cabinet_id, nume: f.cabinet })));
}

function ecranAmana(corp, nav, f) {
  corp.innerHTML = `<div data-formular><h2 class="pf-titlu">Amână scadența</h2><p class="pf-intro">${esc(f.cabinet)} · ${esc(numarCuSerie(f.serie, f.numar))} · scadența ${dataRo(f.scadenta)}</p>
    <label class="camp"><span class="camp-eticheta">Scadența nouă</span><input class="camp-input" type="date" id="scadenta" min="${dataIso()}" required></label>
    <div class="bara-fixa"><button type="button" class="buton-primar" id="fa-amana-ok" data-actiune-principala data-actiune="POST /admin/facturare/{fid}/amana">Salvează scadența</button><div id="fa-amana-msg"></div></div></div>`;
  corp.querySelector("#fa-amana-ok").addEventListener("click", async () => {
    const scadenta = corp.querySelector("#scadenta").value;
    try { await api.post(`/admin/facturare/${f.id}/amana`, { scadenta }); Object.assign(f, { scadenta, facut: "Scadența este amânată." }); nav.inapoi(); }
    catch (e) { arataRefuzul(corp, e, corp.querySelector("#fa-amana-msg")); }
  });
}

function ecranPlata(corp, nav, p, d) {
  corp.innerHTML = `<h2 class="pf-titlu">Plată de lămurit</h2><p class="pf-intro">${dataRo(p.data)} · <b>${bani(p.suma)} lei</b> · ${esc(p.platitor || "plătitor necunoscut")}</p>
    <p>Detalii: ${esc(p.detalii || "fără detalii")}</p><p class="msg-avert">${esc(p.motiv || "")}</p>
    <label class="camp"><span class="camp-eticheta">Cabinetul</span><select class="camp-input" id="cabinet_id"><option value="">alege cabinetul</option>${d.cabinete.map((c) => `<option value="${c.id}"${c.id === p.cabinet_id ? " selected" : ""}>${esc(c.nume)}</option>`).join("")}</select></label>
    <div id="fp-facturi"></div><button type="button" class="buton-primar" id="fp-ok" data-actiune="POST /admin/facturare/plati/{pid}">Repartizează plata</button><div id="fp-msg"></div>`;
  const sel = corp.querySelector("#cabinet_id"), zona = corp.querySelector("#fp-facturi"), msg = corp.querySelector("#fp-msg");
  const bani100 = (x) => Math.round(Number(x) * 100);
  const deschise = () => d.facturi.filter((f) => f.emisa && String(f.cabinet_id) === sel.value && Number(f.rest) > 0).sort((a, b) => a.luna.localeCompare(b.luna));
  const arata = () => {
    const f = deschise();
    zona.innerHTML = !sel.value ? "" : f.length ? f.map((x) => `<label class="set-bifa"><input type="checkbox" data-factura="" value="${x.id}"> ${esc(numarCuSerie(x.serie, x.numar))}, ${lunaText(x.luna)}: rest ${bani(x.rest)} lei</label>`).join("") : `<p class="pf-intro">Cabinetul nu are facturi neplătite.</p>`;
  };
  sel.addEventListener("change", arata); arata();
  corp.querySelector("#fp-ok").addEventListener("click", async (e) => {
    let rest = bani100(p.suma); const rep = {};
    const alese = new Set([...zona.querySelectorAll("input:checked")].map((x) => x.value));
    for (const f of deschise()) if (alese.has(String(f.id)) && rest > 0) { const s = Math.min(rest, bani100(f.rest)); rep[f.id] = (s / 100).toFixed(2); rest -= s; }
    if (!Object.keys(rep).length) { arataMesaj(msg, "Alege cabinetul și cel puțin o factură.", "eroare"); return; }
    e.target.disabled = true;
    try { await api.post(`/admin/facturare/plati/${p.id}`, { cabinet_id: Number(sel.value), repartizare: rep }); nav.inapoi(); }
    catch (x) { arataRefuzul(corp, x, msg); e.target.disabled = false; }
  });
}

// Folosit și din fișa cabinetului (AC1034).
export async function ecranGratuitate(corp, nav, cab) {
  corp.innerHTML = `<p class="ecran-nota">Se încarcă...</p>`;
  let d;
  try { d = await api.get(`/admin/cabinete/${cab.id}/gratuitate`); }
  catch { corp.innerHTML = `<p class="ecran-nota">Gratuitățile nu s-au putut citi. Încearcă din nou.</p>`; return; }
  const text = (g) => (g.pana_la ? `până la ${dataRo(g.pana_la)}` : "fără termen");
  corp.innerHTML = `<h2 class="pf-titlu">Gratuitate și tarif</h2><p class="pf-intro">${esc(cab.nume)}</p>
    <div class="ab-panouri"><div class="panou"><label class="camp"><span class="camp-eticheta">Gratuit până la</span><input class="camp-input" type="date" id="pana_la" min="${dataIso()}"></label>
      <label class="set-bifa"><input type="checkbox" id="fara_termen"> Fără termen</label>
      <label class="camp"><span class="camp-eticheta">Documentele peste cele 30 incluse</span><select class="camp-input" id="documente_gratuite" data-butoane="">${ALEGE}<option value="nu">Se plătesc</option><option value="da">Gratuite și ele</option></select></label>
      <label class="camp"><span class="camp-eticheta">Motivul (îl vezi numai tu)</span><input class="camp-input" type="text" id="motiv" maxlength="300"></label>
      <button type="button" class="buton-primar" id="gr-ok" data-actiune="POST /admin/cabinete/{cid}/gratuitate">Acordă gratuitatea</button><div id="gr-msg"></div></div>
    <div id="gr-lista"></div>
    <div class="panou"><h3 class="pf-subtitlu">Tariful cabinetului</h3><p class="pf-intro" id="gt-stare">${d.trepte ? `Tarif propriu din 1 ${lunaText(d.trepte_de_la)}.` : "Tariful publicat."}</p>
      ${d.grila.map(([lim], i) => `<label class="camp"><span class="camp-eticheta">${i === 0 ? `Firmele 1–${lim}` : lim ? `Firmele ${d.grila[i - 1][0] + 1}–${lim}` : `Peste ${cate(d.grila[i - 1][0], "firmă", "firme")}`} (lei pe firmă)</span><input class="camp-input" type="text" inputmode="decimal" id="gt-${i}" value="${esc(bani(((d.trepte && d.trepte.length === d.grila.length && d.trepte) || d.grila)[i][1]))}"></label>`).join("")}
      <label class="camp"><span class="camp-eticheta">Din luna</span><input class="camp-input" type="month" id="gt-luna" min="${d.luna_urmatoare.slice(0, 7)}" value="${d.luna_urmatoare.slice(0, 7)}"></label>
      <div class="fa-actiuni"><button type="button" class="buton-secundar" id="gt-ok" data-actiune="POST /admin/cabinete/{firm_id}/tarif">Salvează tariful propriu</button>
      <button type="button" class="buton-secundar" id="gt-public" data-actiune="POST /admin/cabinete/{firm_id}/tarif"${d.trepte ? "" : atributeInactiv("Cabinetul are deja tariful publicat.")}>Revino la tariful publicat</button></div><div id="gt-msg"></div></div></div>`;
  const q = (s) => corp.querySelector(s), msg = q("#gr-msg");
  q("#fara_termen").addEventListener("change", (e) => { q("#pana_la").disabled = e.target.checked; if (e.target.checked) q("#pana_la").value = ""; });
  q("#gr-ok").addEventListener("click", async () => {
    const doc = q("#documente_gratuite").value;
    try { await api.post(`/admin/cabinete/${cab.id}/gratuitate`, { fara_termen: q("#fara_termen").checked, pana_la: q("#pana_la").value || null, documente_gratuite: doc ? doc === "da" : null, motiv: q("#motiv").value.trim() }); ecranGratuitate(corp, nav, cab); }
    catch (e) { msg.textContent = ""; arataRefuzul(corp, e, msg); }
  });
  const pret = (s) => (s.includes(",") ? s.replace(/\./g, "") : s).replace(/\s/g, "").replace(",", ".");
  const tarif = (date) => async () => {
    try { await api.post(`/admin/cabinete/${cab.id}/tarif`, date()); ecranGratuitate(corp, nav, cab); }
    catch (e) { arataRefuzul(corp, e, q("#gt-msg")); }
  };
  q("#gt-ok").addEventListener("click", tarif(() => ({ de_la: q("#gt-luna").value ? q("#gt-luna").value + "-01" : null, trepte: d.grila.map(([lim], i) => [lim, pret(q("#gt-" + i).value)]) })));
  q("#gt-public").addEventListener("click", () => confirmaCaseta(corp, `Revii la tariful publicat pentru ${esc(cab.nume)}?`, tarif(() => ({ trepte: null })), { textOk: "Revino" }));
  tabelDS(q("#gr-lista"), { gol: "Cabinetul nu a avut nicio gratuitate.", coloane: [{ cheie: "p", titlu: "Gratuitatea" }, { cheie: "s", titlu: "Stare", tip: "stare" }, { cheie: "a", titlu: "", tip: "actiuni" }],
    randuri: d.gratuitati.map((g) => { const activa = !g.retrasa && (!g.pana_la || g.pana_la >= dataIso());
      return { celule: { p: `din ${dataRo(g.de_la)}, ${text(g)} · documentele peste limită ${g.documente_gratuite ? "gratuite" : "se plătesc"} · ${g.motiv}` }, stare: { text: g.retrasa ? "Retrasă" : activa ? "Activă" : "Încheiată", ton: activa ? "ok" : "info" },
        actiuni: activa ? [{ eticheta: "Retrage", faraActiune: "scriere confirmată", laClic: (e) => confirmaCaseta(corp, `Retragi gratuitatea cabinetului ${esc(cab.nume)}? Plata începe de la următorul 1.`, async () => {
          try { await api.post(`/admin/cabinete/${cab.id}/gratuitate/${g.id}/retrage`, {}); ecranGratuitate(corp, nav, cab); } catch (x) { refuzPeRand(e.target, (x && x.mesaj) || "Gratuitatea nu s-a putut retrage."); }
        }, { textOk: "Retrage" }) }] : [] }; }) });
}
