// [17.5-K62, AC609] «Rapoarte» din fereastra firmei (grupul „Rapoarte și consultanță”): cele 11 rapoarte ale contabilului — balanță, fișa
// contului, registru jurnal, cartea mare, jurnalele de vânzări și de cumpărări, fișele de parteneri, scadențar, stocuri, salarii, mijloace fixe
// — și, tot de aici, rapoartele comerciale. Fiecare raport are aceleași patru reglaje (perioada, filtrul, coloanele, gruparea), variante
// numite pe firmă sau pe cabinet, Excel și PDF cu aceleași cifre ca ecranul și, din orice cifră, documentele sursă care o compun
// (`core/rapoarte_firma.py`, un singur calcul pentru tabel, exporturi și documente).
import { api, esc, bani, dataRo, dataIso, semnAjutor, eroareCamp, curataEroriCamp, arataMesaj, descarca, focusFaraSalt, ALEGE } from "../api.js?v=eba84d58c0";

const LISTA = "/rapoarte-comerciale";

// Fereastra «Rapoarte»: lista rapoartelor (un buton pe raport, cu titlul și descrierea) și intrarea în rapoartele comerciale.
// [17.5-K63, AC609] Cardul «Rapoarte comerciale» din grupul „Rapoarte și consultanță” deschide vederea comercială (ca înainte de AC609: totalurile
// și «Descarcă PDF» rămân ale ei), iar sus, sub titlu, stă lista celor 11 rapoarte ale contabilului; «Rapoarte comerciale» din listă aduce în
// vedere secțiunea comercială de dedesubt.
export function listaRapoarteHtml() {
  return `<nav class="rc-vederi rfm-lista" id="rfm-lista" aria-label="Rapoartele contabilului">${CATALOG.map((r) =>
    `<button type="button" class="buton-secundar" data-raport="${esc(r.cheie)}" title="${esc(r.desc)}" data-fara-actiune="navigare: deschide raportul">${esc(r.titlu)}</button>`).join(" ")}
    <button type="button" class="buton-secundar" id="rfm-comerciale" data-fara-actiune="navigare: aduce în vedere rapoartele comerciale de mai jos">Rapoarte comerciale</button></nav>`;
}

export function legaListaRapoarte(corp, nav, t) {
  corp.querySelectorAll("#rfm-lista [data-raport]").forEach((b) => b.addEventListener("click", () => {
    const r = CATALOG.find((x) => x.cheie === b.dataset.raport);
    nav.deschide(r.titlu, (c2) => ecranRaport(c2, nav, t, r), { lat: "larg" });
  }));
  const com = corp.querySelector("#rfm-comerciale");
  if (com) com.addEventListener("click", () => {
    const tinta = corp.querySelector("#r-vederi");
    if (tinta) { tinta.scrollIntoView({ block: "start" }); const b = tinta.querySelector("button"); if (b) b.focus({ preventScroll: true }); }
  });
}

// Catalogul (aceleași chei, titluri, grupări și coloane ca `core/rapoarte_firma.py::RAPOARTE`; serverul refuză orice altceva)
const CATALOG = [
  { cheie: "balanta", titlu: "Balanță", desc: "Rulajele debitoare și creditoare ale conturilor, din notele validate" },
  { cheie: "fisa", titlu: "Fișa contului", desc: "Mișcările unui cont în perioadă: debit, credit, sold" },
  { cheie: "jurnal", titlu: "Registru jurnal", desc: "Notele validate, pe contul debitor sau creditor" },
  { cheie: "carte", titlu: "Cartea mare", desc: "Debitul și creditul fiecărui cont, cu rulajul net" },
  { cheie: "vanzari", titlu: "Jurnal de vânzări", desc: "Facturile emise: bază, TVA și total" },
  { cheie: "cumparari", titlu: "Jurnal de cumpărări", desc: "Facturile primite: bază, TVA și total" },
  { cheie: "parteneri", titlu: "Fișele de parteneri", desc: "Clienți și furnizori: facturat, de încasat, de plătit" },
  { cheie: "scadentar", titlu: "Scadențar", desc: "Facturile neîncasate și neplătite, pe partener și pe scadență" },
  { cheie: "stocuri", titlu: "Stocuri", desc: "Intrările și ieșirile de stoc, pe articol" },
  { cheie: "salarii", titlu: "Salarii", desc: "Brutul din statele de plată, pe salariat și pe lună" },
  { cheie: "mf", titlu: "Mijloace fixe", desc: "Valoarea de intrare a mijloacelor fixe, pe cont" },
];

function azi() { return dataIso(new Date()); }
function inceputAn() { return new Date().getFullYear() + "-01-01"; }
// lista variantelor: „— fără variantă —” urmat de variantele firmei și ale cabinetului (din date)
const optiuniVariante = (variante) => `<option value="">— fără variantă —</option>` + variante.map((v) =>
  `<option value="${esc(String(v.id))}:${v.a_firmei ? "f" : "c"}">${esc(v.nume)}</option>`).join("");
const valoare = (c, v) => (c.numaratoare ? String(Math.round(Number(v))) : bani(v));

// Vederea unui raport: reglajele, tabelul «Rezultatul raportului», documentele sursă, variantele, exporturile.
async function ecranRaport(corp, nav, t, r) {
  let ultim = null;          // ultimul rezultat afișat (reglajele lui sunt cele ale exporturilor)
  let variante = [];
  corp.innerHTML = `<h2 class="pf-titlu">${esc(r.titlu)} ${semnAjutor("F145")}</h2>
    <div class="rezumat-fix rfm-reglaje">
      <p class="camp"><label class="camp-eticheta" for="rfm-varianta">Variantă</label><select class="camp-input" id="rfm-varianta" data-fara-piesa>${optiuniVariante([])}</select></p>
      <p class="camp"><label class="camp-eticheta" for="rfm-de">De la</label><input type="date" class="camp-input" id="rfm-de" value="${inceputAn()}"></p>
      <p class="camp"><label class="camp-eticheta" for="rfm-pana">Până la</label><input type="date" class="camp-input" id="rfm-pana" value="${azi()}"></p>
      <p class="camp"><label class="camp-eticheta" for="rfm-filtru">Filtru</label><input type="text" class="camp-input" id="rfm-filtru" autocomplete="off"></p>
      <p class="camp"><label class="camp-eticheta" for="rfm-grupare">Grupare</label><select class="camp-input" id="rfm-grupare">${ALEGE}</select></p>
      <p class="rfm-butoane"><button type="button" class="buton-secundar" id="rfm-coloane" aria-expanded="false" aria-controls="rfm-coloane-grup" data-fara-actiune="alegerea coloanelor — nu scrie nimic">Coloane</button>
        <button type="button" class="buton-secundar" id="rfm-aplica" data-actiune="GET /tenants/{tenant_id}/rapoarte-comerciale">Aplică</button></p>
      <div role="group" aria-label="Coloane" id="rfm-coloane-grup" class="rfm-coloane" hidden></div>
    </div>
    <div id="rfm-mesaj"></div>
    <div id="rfm-raport"><p class="tip-desc" id="rfm-perioada"></p><div id="rfm-rezultat"></div></div>
    <div id="rfm-documente" hidden></div>
    <div id="rfm-salvare" hidden>
      <p class="camp"><label class="camp-eticheta" for="rfm-var-nume">Nume variantă</label><input type="text" class="camp-input" id="rfm-var-nume" autocomplete="off"></p>
      <p class="camp"><label class="camp-eticheta" for="rfm-var-domeniu">Disponibilă pentru</label><select class="camp-input" id="rfm-var-domeniu" data-butoane data-fara-piesa>${ALEGE}<option value="firma">Firma</option><option value="cabinet">Cabinetul</option></select></p>
      <p><button type="button" class="buton-secundar" id="rfm-var-confirma" data-actiune="POST /tenants/{tenant_id}/rapoarte-salvate">Confirmă salvarea</button>
        <button type="button" class="buton-secundar" id="rfm-var-renunta" data-fara-actiune="închide salvarea, fără scriere">Renunță</button></p>
    </div>
    <div class="bara-fixa"><p class="ja-bara">
      <button type="button" class="buton-secundar" id="rfm-salveaza" data-fara-actiune="deschide salvarea variantei; confirmarea poartă acțiunea">Salvează varianta</button>
      <button type="button" class="buton-secundar" id="rfm-excel" data-actiune="GET /tenants/{tenant_id}/rapoarte-comerciale">Excel</button>
      <button type="button" class="buton-primar" id="rfm-pdf" data-actiune="GET /tenants/{tenant_id}/rapoarte-comerciale">PDF</button></p></div>`;
  const $ = (s) => corp.querySelector(s);

  const reglaje = () => ({ de: $("#rfm-de").value, pana: $("#rfm-pana").value, filtru: $("#rfm-filtru").value.trim(), grupare: $("#rfm-grupare").value,
    coloane: [...corp.querySelectorAll("#rfm-coloane-grup input[type=checkbox]")].filter((x) => x.checked).map((x) => x.value) });
  const interogare = (g, extra = {}) => {
    const q = new URLSearchParams({ raport: r.cheie, de: g.de, pana: g.pana, filtru: g.filtru || "", grupare: g.grupare || "", ...extra });
    if (g.coloane && g.coloane.length) q.set("coloane", g.coloane.join(","));
    return `/tenants/${t.id}${LISTA}?${q.toString()}`;
  };

  function deseneazaColoane(coloane, grupari, grupare) {
    $("#rfm-grupare").innerHTML = grupari.map((g) => `<option value="${esc(g.cheie)}"${g.cheie === grupare ? " selected" : ""}>${esc(g.eticheta)}</option>`).join("");
    $("#rfm-coloane-grup").innerHTML = coloane.map((c) => `<label class="set-bifa rfm-coloana"><input type="checkbox" class="rfm-alege-coloana" value="${esc(c.cheie)}" aria-label="${esc(c.eticheta)}"${c.vizibila ? " checked" : ""}> ${esc(c.eticheta)}</label>`).join("");
  }

  async function aplica(g) {
    curataEroriCamp(corp);
    $("#rfm-mesaj").innerHTML = "";
    let d;
    try { d = await api.get(interogare(g)); } catch (e) { arataMesaj($("#rfm-mesaj"), (e && e.mesaj) || "Raportul nu s-a putut întocmi.", "eroare"); return; }
    ultim = d;
    if (!$("#rfm-coloane-grup").children.length || g.grupareNoua) deseneazaColoane(d.coloane, d.grupari, d.grupare);
    else {
      const viz = new Set(d.coloane.filter((c) => c.vizibila).map((c) => c.cheie));
      corp.querySelectorAll("#rfm-coloane-grup input[type=checkbox]").forEach((x) => { x.checked = viz.has(x.value); });
      $("#rfm-grupare").value = d.grupare;
    }
    const cols = d.coloane.filter((c) => c.vizibila);
    $("#rfm-perioada").textContent = `${dataRo(d.de)} – ${dataRo(d.pana)}${d.filtru ? ` · filtrul «${d.filtru}»` : ""} · grupare pe ${d.grupare_eticheta.toLowerCase()}${d.nota ? ` · ${d.nota}` : ""}`;
    $("#rfm-rezultat").innerHTML = `${d.randuri.length ? `<div class="tabel-derulant"><table class="fd-tabel" aria-label="Rezultatul raportului">
        <thead><tr><th>${esc(d.grupare_eticheta)}</th>${cols.map((c) => `<th class="fd-td-num">${esc(c.eticheta)}</th>`).join("")}</tr></thead>
        <tbody>${d.randuri.map((x) => `<tr><td>${esc(x.grup || "—")}</td>${cols.map((c) => `<td class="fd-td-num rfm-cifra" tabindex="0" data-grup="${esc(x.grup)}" data-coloana="${esc(c.cheie)}" title="Deschide documentele din care se compune cifra">${esc(valoare(c, x.valori[c.cheie]))}</td>`).join("")}</tr>`).join("")}</tbody>
        <tfoot><tr><td>Total</td>${cols.map((c) => `<td class="fd-td-num">${esc(valoare(c, d.total[c.cheie]))}</td>`).join("")}</tr></tfoot>
      </table></div>` : `<div class="stare-goala">Niciun rând pe perioada, filtrul și gruparea alese. Schimbă perioada sau filtrul și apasă «Aplică».</div>`}`;
    // [17.5-K62, AC609] clic (sau Enter) pe cifră: documentele sursă din care se compune
    corp.querySelectorAll(".rfm-cifra").forEach((b) => {
      b.addEventListener("click", () => documente(b.dataset.grup, b.dataset.coloana));
      b.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); documente(b.dataset.grup, b.dataset.coloana); } });
    });
  }

  async function documente(grup, coloana) {
    const g = reglaje();
    let d;
    try { d = await api.get(interogare(g, { grup, coloana })); } catch (e) { arataMesaj($("#rfm-mesaj"), (e && e.mesaj) || "Documentele nu s-au putut citi.", "eroare"); return; }
    const z = $("#rfm-documente");
    z.innerHTML = `<h3 class="pf-subtitlu">Documentele din «${esc(d.coloana_eticheta)}» · ${esc(grup || "—")}: ${esc(bani(d.total))}</h3>
      <table class="fd-tabel" aria-label="Documente sursă"><thead><tr><th>Document</th><th>Data</th><th>Felul</th><th class="fd-td-num">${esc(d.coloana_eticheta)}</th></tr></thead>
        <tbody>${d.documente.map((x, i) => `<tr><td><button type="button" class="btn-link rfm-doc" data-i="${i}" data-fara-actiune="deschide documentul">${esc(x.ref)}</button></td><td>${esc(dataRo(x.data))}</td><td>${esc(x.fel)}</td><td class="fd-td-num" data-col="valoare">${esc(bani(x.valoare))}</td></tr>`).join("")}</tbody></table>
      <section role="region" aria-label="Document justificativ" class="caseta-info rfm-detaliu" hidden></section>
      <p><button type="button" class="buton-secundar" id="rfm-inapoi-raport" data-fara-actiune="navigare: înapoi la raport">Înapoi la raport</button></p>`;
    $("#rfm-raport").hidden = true; z.hidden = false;
    const det = z.querySelector(".rfm-detaliu");
    z.querySelectorAll(".rfm-doc").forEach((b) => b.addEventListener("click", () => {
      const x = d.documente[Number(b.dataset.i)];
      det.innerHTML = `<h4>${esc(x.fel)} ${esc(x.ref)}</h4><p>Data: ${esc(dataRo(x.data))}${x.descriere ? ` · ${esc(x.descriere)}` : ""}</p>
        ${(x.detalii || []).map((l) => `<p>${esc(l)}</p>`).join("")}<p><b>${esc(d.coloana_eticheta)}: ${esc(bani(x.valoare))} lei</b></p>
        <p><button type="button" class="buton-secundar rfm-det-inapoi" data-fara-actiune="navigare: înapoi la documente">Înapoi</button></p>`;
      det.hidden = false;
      det.querySelector(".rfm-det-inapoi").addEventListener("click", () => { det.hidden = true; det.innerHTML = ""; });
    }));
    z.querySelector("#rfm-inapoi-raport").addEventListener("click", () => { z.hidden = true; z.innerHTML = ""; $("#rfm-raport").hidden = false; });
  }

  async function incarcaVariante(alege) {
    try { variante = (await api.get(`/tenants/${t.id}/rapoarte-salvate?raport=${encodeURIComponent(r.cheie)}`)).variante || []; } catch { variante = []; }
    $("#rfm-varianta").innerHTML = optiuniVariante(variante);
    if (alege) $("#rfm-varianta").value = alege;
  }

  $("#rfm-coloane").addEventListener("click", () => {
    const g = $("#rfm-coloane-grup"), b = $("#rfm-coloane");
    g.hidden = !g.hidden; b.setAttribute("aria-expanded", String(!g.hidden));
  });
  $("#rfm-aplica").addEventListener("click", () => {
    const g = reglaje();
    if (!g.coloane.length) { eroareCamp(corp, "rfm-coloane", "Alege cel puțin o coloană."); return; }
    aplica(g);
  });
  $("#rfm-grupare").addEventListener("change", () => aplica(reglaje()));
  $("#rfm-varianta").addEventListener("change", () => {
    const v = variante.find((x) => `${x.id}:${x.a_firmei ? "f" : "c"}` === $("#rfm-varianta").value);
    if (!v) return;
    const f = v.filtru || {};
    $("#rfm-de").value = f.de || ""; $("#rfm-pana").value = f.pana || ""; $("#rfm-filtru").value = f.filtru || "";
    $("#rfm-grupare").value = f.grupare || $("#rfm-grupare").value;
    const viz = new Set(f.coloane || []);
    corp.querySelectorAll("#rfm-coloane-grup input[type=checkbox]").forEach((x) => { x.checked = viz.has(x.value); });
    aplica(reglaje());
  });
  $("#rfm-salveaza").addEventListener("click", () => {
    $("#rfm-salvare").hidden = false; $("#rfm-var-nume").value = ""; $("#rfm-var-domeniu").value = "";
    focusFaraSalt($("#rfm-var-nume"));
  });
  $("#rfm-var-renunta").addEventListener("click", () => { $("#rfm-salvare").hidden = true; });
  $("#rfm-var-confirma").addEventListener("click", async () => {
    curataEroriCamp(corp);
    const nume = $("#rfm-var-nume").value.trim(), domeniu = $("#rfm-var-domeniu").value;
    if (!nume) { eroareCamp(corp, "rfm-var-nume", "Scrie numele variantei."); return; }
    if (!domeniu) { eroareCamp(corp, "rfm-var-domeniu", "Alege pentru cine e varianta: firma sau cabinetul."); return; }
    let rez;
    try { rez = await api.post(`/tenants/${t.id}/rapoarte-salvate`, { tip_raport: "comercial", raport: r.cheie, nume, domeniu, reglaje: reglaje() }); }
    catch (e) { eroareCamp(corp, "rfm-var-nume", (e && e.mesaj) || "Varianta nu s-a salvat."); return; }
    $("#rfm-salvare").hidden = true;
    await incarcaVariante(`${rez.id}:f`);
    arataMesaj($("#rfm-mesaj"), `Varianta «${nume}» e salvată (${domeniu === "cabinet" ? "pentru tot cabinetul" : "pentru firmă"}).`, "succes");
  });
  const exporta = (format) => {
    const g = ultim ? { de: ultim.de, pana: ultim.pana, filtru: ultim.filtru, grupare: ultim.grupare, coloane: ultim.coloane.filter((c) => c.vizibila).map((c) => c.cheie) } : reglaje();
    return descarca(interogare(g, { format }), `${r.cheie}.${format}`).catch((e) => arataMesaj($("#rfm-mesaj"), (e && e.mesaj) || "Fișierul nu s-a putut descărca.", "eroare"));
  };
  $("#rfm-excel").addEventListener("click", () => exporta("xlsx"));
  $("#rfm-pdf").addEventListener("click", () => exporta("pdf"));

  await aplica({ ...reglaje(), grupareNoua: true });
  await incarcaVariante();
}
