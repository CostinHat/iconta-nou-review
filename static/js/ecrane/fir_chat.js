// fir_chat.js — [17.5-Z25, AC1050] fereastra unei sesizări, ca o conversație. O singură piesă pentru contabil («Suport») și pentru echipa iConta.eu
// (Panou Admin › Raportări): se deschide peste listă, fereastră de lucru (DS cap.2a și 9), la ultimul mesaj, cu câmpul de scris fix jos.
// Mesajele celui care citește stau în dreapta, ale celuilalt în stânga; răspunsul asistentului AI are semnul lui.
import { api, esc, refuzPeRand, cereBlob, descarca, deschideLupa, confirmaCaseta, atributeInactiv, arataMesaj } from "../api.js?v=4380f82fc7";

const CAPTURI = ["png", "jpg", "webp"];

// [C36] fișierele unui mesaj: capturile ca imagini (încărcate prin ruta autentificată), celelalte ca nume de descărcat;
// autorul sesizării primește și „Șterge”.
function fisiereHTML(atasamente, poateSterge) {
  return (atasamente || []).map((a) => {
    // [lotul 13, 675 — DS cap.1] „Șterge” stă la fiecare fișier; la echipa iConta.eu (nu e autorul sesizării) e inactiv, cu motivul
    const butonSterge = ` <button type="button" class="buton-sters buton-mic" data-sterge-fisier="${a.id}" data-actiune="DELETE /raportari/fisiere/{fid}" aria-label="Șterge fișierul ${esc(a.nume)}"${
      poateSterge ? "" : atributeInactiv("Numai autorul sesizării își șterge fișierele.")}>Șterge</button>`;
    if (CAPTURI.includes(a.tip)) {
      return `<span class="rap-fisier" data-fisier="${a.id}"><a href="#" class="rap-img-link" data-deschide-fisier="${a.id}"><img class="rap-img" data-captura="${a.id}" alt="captura ${esc(a.nume)}"></a>${butonSterge}</span>`;
    }
    return `<span class="rap-fisier" data-fisier="${a.id}"><button type="button" class="btn-link" data-descarca-fisier="${a.id}" data-nume="${esc(a.nume)}" data-fara-actiune="descărcarea unui fișier al sesizării — echipa iConta.eu și autorul">${esc(a.nume)}</button>${butonSterge}</span>`;
  }).join(" ");
}

// leagă imaginile și butoanele dintr-un fir deja randat; `dupaStergere` reîncarcă firul
function legaFisiere(zona, dupaStergere) {
  zona.querySelectorAll("img[data-captura]").forEach(async (img) => {
    try {
      const r = await cereBlob(`/raportari/fisiere/${img.dataset.captura}`);
      img.src = URL.createObjectURL(await r.blob());
    } catch { img.alt = "captura nu s-a putut încărca"; }
  });
  zona.querySelectorAll("[data-deschide-fisier]").forEach((a) => a.addEventListener("click", (e) => {
    e.preventDefault();
    const img = a.querySelector("img");
    if (img && img.src) deschideLupa(img.src);
  }));
  zona.querySelectorAll("[data-descarca-fisier]").forEach((b) => b.addEventListener("click", () =>
    descarca(`/raportari/fisiere/${b.dataset.descarcaFisier}`, b.dataset.nume).catch(() => {})));
  zona.querySelectorAll("[data-sterge-fisier]").forEach((b) => b.addEventListener("click", () => {
    confirmaCaseta(b, "Ștergi fișierul? Se scoate și din iConta.eu, nu doar din fir.", async () => {
      try { await api.del(`/raportari/fisiere/${b.dataset.stergeFisier}`); if (dupaStergere) await dupaStergere(); }
      catch (e) { refuzPeRand(b, (e && e.mesaj) || "Fișierul nu s-a putut șterge."); }
    }, { textOk: "Șterge fișierul" });
  }));
}

const LUNI = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie", "noiembrie", "decembrie"];
const ora = (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

export function ziua(d, azi = new Date()) {
  const ieri = new Date(azi); ieri.setDate(azi.getDate() - 1);
  if (d.toDateString() === azi.toDateString()) return "Astăzi";
  if (d.toDateString() === ieri.toDateString()) return "Ieri";
  return `${d.getDate()} ${LUNI[d.getMonth()]} ${d.getFullYear()}`;
}

export const STARI = { noua: "în așteptare", raspuns: "răspuns primit", inchisa: "închisă" };

// parte = "echipa" (Panou Admin) | "autor" (contabilul)
const _aMea = (rol, parte) => parte === "echipa" ? rol === "admin" : rol === "utilizator";
const _autor = (m, parte) => m.rol_autor === "ai" ? "Asistent AI" : _aMea(m.rol_autor, parte) ? "Tu" : m.rol_autor === "admin" ? "iConta.eu" : (m.autor || "Utilizator");

function mesajeHTML(mesaje, parte) {
  let zi = "";
  return mesaje.map((m) => {
    const d = new Date(m.cand), z = ziua(d), despartitor = z === zi ? "" : `<div class="rap-zi" role="separator"><span>${z}</span></div>`;
    zi = z;
    const fis = fisiereHTML(m.atasamente, parte === "autor");   // [C36] numai autorul sesizării își șterge fișierele
    return `${despartitor}
      <div class="rap-msg ${_aMea(m.rol_autor, parte) ? "rap-msg-meu" : "rap-msg-celalalt"}${m.rol_autor === "ai" ? " rap-msg-ai" : ""}" data-mesaj="${m.id}">
        <div class="rap-msg-cine">${esc(_autor(m, parte))} · <time datetime="${esc(m.cand)}">${ora(d)}</time></div>
        <div class="rap-msg-text">${esc(m.text || "")}</div>
        ${fis ? `<div class="rap-mesaj-poze">${fis}</div>` : ""}
      </div>`;
  }).join("");
}

// `cap(raportare, contor)` = conținutul de sus al ferestrei; `leaga(corp, raportare, reia)` = butoanele lui; `laSchimbare` = lista de dedesubt se reîncarcă
export function deschideFir(nav, id, { parte, titlu, cap, leaga, laSchimbare = async () => {}, laCitit = () => {} }) {
  nav.deschide(titlu || "Sesizare", (corp) => randeazaFir(corp, id, { parte, cap, leaga, laSchimbare, laCitit }), { lat: "lucru", nivel: "cabinet" });
}

async function randeazaFir(corp, id, o) {
  corp.classList.add("rap-chat-corp");
  corp.innerHTML = `
    <div class="rap-chat" id="rap-fir" data-fara-zona>
      <div class="rap-fir-cap" id="rap-chat-cap"><p class="ecran-nota">Se încarcă discuția…</p></div>
      <div class="rap-mesaje" id="rap-mesaje" role="log" aria-live="polite" aria-label="Mesajele discuției" tabindex="0"></div>
      <div id="rap-chat-stare"></div>
      <form class="rap-compose" id="rap-compose" hidden>
        <div class="rap-chat-poza" id="rap-chat-poza"></div>
        <div class="rap-chat-scrie">
          <label class="buton-secundar rap-chat-atas">Atașează imagine<input type="file" id="rap-chat-img" accept="image/png,image/jpeg,image/webp" hidden></label>
          <textarea id="rap-chat-text" class="camp-input" rows="1" aria-label="Mesajul tău" placeholder="Scrie un mesaj…"></textarea>
          <button type="submit" form="rap-compose" class="buton-primar" id="rap-chat-trimite" data-actiune="POST /raportari/{rid}/mesaj">Trimite</button>
        </div>
      </form>
    </div>`;
  const zona = corp.querySelector("#rap-mesaje"), forma = corp.querySelector("#rap-compose"), text = corp.querySelector("#rap-chat-text"),
    poza = corp.querySelector("#rap-chat-img"), locPoza = corp.querySelector("#rap-chat-poza"), trimite = corp.querySelector("#rap-chat-trimite");
  let fisier = null;

  const incarca = async () => {
    const d = await api.get(`/raportari/${id}`), r = d.raportare || d;
    zona.innerHTML = mesajeHTML(r.mesaje || [], o.parte) || `<div class="rap-gol">Fără mesaje.</div>`;
    legaFisiere(zona, async () => { await incarca(); await o.laSchimbare(); });
    corp.querySelector("#rap-chat-cap").innerHTML = o.cap(r);
    if (o.leaga) o.leaga(corp, r, async () => { await o.laSchimbare(); await incarca(); });
    forma.hidden = false;
    zona.scrollTop = zona.scrollHeight;
    return r;
  };

  const puneFisier = (f) => {
    fisier = f && /^image\/(png|jpe?g|webp)$/i.test(f.type) ? f : null;
    if (f && !fisier) { refuzPeRand(trimite, "Se pot atașa imagini PNG, JPG sau WEBP."); return; }
    if (fisier && fisier.size > 8 * 1024 * 1024) { fisier = null; refuzPeRand(trimite, "Imaginea depășește 8 MB."); return; }
    locPoza.innerHTML = fisier ? `<span class="rap-img-nume">${esc(fisier.name || "captură")}</span> <button type="button" class="btn-link" id="rap-chat-scoate" data-fara-actiune="scoaterea unei imagini încă netrimise">Scoate</button>` : "";
    const s = locPoza.querySelector("#rap-chat-scoate");
    if (s) s.addEventListener("click", () => { poza.value = ""; puneFisier(null); });
  };
  poza.addEventListener("change", () => puneFisier(poza.files[0] || null));
  text.addEventListener("paste", (e) => {
    const f = [...((e.clipboardData || {}).items || [])].filter((x) => x.type && x.type.startsWith("image/")).map((x) => x.getAsFile()).find(Boolean);
    if (f) { e.preventDefault(); puneFisier(f); }
  });
  const curata = () => forma.querySelectorAll(".msg-refuz-rand").forEach((x) => x.remove());
  text.addEventListener("input", () => { curata(); text.style.height = "auto"; text.style.height = Math.min(text.scrollHeight, 160) + "px"; });
  text.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); forma.requestSubmit(); } });

  let pleaca = false;
  forma.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (pleaca) return;
    const t = text.value.trim();
    if (!t) { refuzPeRand(trimite, fisier ? "Scrie câteva cuvinte lângă imagine." : "Scrie un mesaj înainte de a trimite."); text.focus({ preventScroll: true }); return; }
    curata(); pleaca = true; trimite.disabled = true;
    try {
      const r = await api.post(`/raportari/${id}/mesaj`, { text: t });
      text.value = ""; text.style.height = "auto";
      let pierduta = false;
      if (fisier && r.mesaj_id != null) {
        const fd = new FormData(); fd.append("fisier", fisier);
        try { await api.postForm(`/raportari/mesaj/${r.mesaj_id}/imagine`, fd); } catch { pierduta = true; }
      }
      if (!pierduta) { poza.value = ""; puneFisier(null); }
      await incarca();
      if (pierduta) refuzPeRand(trimite, "Mesajul a plecat, dar imaginea nu s-a încărcat. Trimite-o din nou, cu câteva cuvinte.");
      await o.laSchimbare();
    } catch (err) { refuzPeRand(trimite, (err && err.mesaj) || "Mesajul nu s-a trimis. Textul a rămas în câmp."); }
    finally { pleaca = false; trimite.disabled = false; text.focus({ preventScroll: true }); }
  });

  try { await incarca(); }
  catch (e) { corp.querySelector("#rap-chat-cap").innerHTML = `<p class="ecran-nota">Discuția nu s-a putut încărca${e && e.mesaj ? ": " + esc(e.mesaj) : "."}</p>`; return; }
  text.focus({ preventScroll: true });
  try { await api.post(`/raportari/${id}/citit`, {}); await o.laCitit(); } catch (e) { arataMesaj(corp.querySelector("#rap-chat-stare"), `Discuția nu s-a putut marca drept citită (${(e && e.mesaj) || "eroare"}): bulina rămâne până la următoarea deschidere.`, "avert"); }
}
