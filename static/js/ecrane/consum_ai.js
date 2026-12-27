import { api, esc } from "../api.js?v=4380f82fc7";

export function butonConsumAI(nav) {
  const buton = document.createElement("button");
  buton.className = "cab-card";
  buton.dataset.actiune = "GET /consum-ai";
  buton.textContent = "Consumul AI";
  buton.addEventListener("click", () => nav.deschide("Consumul AI", ecranConsum, { nivel: "cabinet" }));
  return buton;
}

export function ecranConsum(corp) {
  const azi = new Date();
  const luna = azi.getFullYear() + "-" + String(azi.getMonth() + 1).padStart(2, "0");
  corp.innerHTML = `<div class="rezumat-fix"><h2 class="pf-titlu">Consumul AI <button type="button" class="ajutor-btn" id="ai-ajutor-btn" aria-label="Ajutor" aria-expanded="false" aria-controls="ai-ajutor">?</button></h2>
      <p class="pf-intro" id="ai-ajutor" hidden>Aplicația cere ajutorul AI, de exemplu, la propunerea cotei de TVA sau a contului. Un document citit de două ori numără două apeluri și un singur document. Alege luna ca să vezi costul fiecărei firme.</p>
      <p class="pf-intro">Apelurile AI ale firmelor și costul lor la tariful furnizorului, în dolari.</p></div>
    <label class="camp" style="max-width:220px"><span class="camp-eticheta">Luna</span><input class="camp-input" id="ai-luna" type="month" value="${luna}" data-actiune-camp="GET /consum-ai"></label>
    <div id="ai-consum" role="status"></div>`;
  const camp = corp.querySelector("#ai-luna"), zona = corp.querySelector("#ai-consum");
  const semn = corp.querySelector("#ai-ajutor-btn");
  semn.addEventListener("click", () => {
    const ajutor = corp.querySelector("#ai-ajutor");
    ajutor.hidden = !ajutor.hidden;
    semn.setAttribute("aria-expanded", String(!ajutor.hidden));
  });
  let generatie = 0;
  async function citeste() {
    const curent = ++generatie;
    const [an, luna] = camp.value.split("-");
    zona.textContent = "";
    if (!an || !luna) return;
    try {
      const r = await api.get(`/consum-ai?an=${an}&luna=${luna}`);
      if (curent !== generatie) return;
      if (!r.randuri.length) { zona.textContent = "Niciun apel înregistrat în această lună."; return; }
      const detaliu = Object.hasOwn(r.randuri[0], "operatie");
      zona.innerHTML = `<table class="fd-tabel"><thead><tr><th>Firma</th>${detaliu ? "<th>Operația</th>" : ""}<th>Apeluri</th><th>Documente distincte</th><th>Cost (USD)</th></tr></thead><tbody>${r.randuri.map(x =>
        `<tr><td>${esc(x.nume || "Platformă")}</td>${detaliu ? "<td>" + esc(x.operatie) + "</td>" : ""}<td>${esc(String(x.apeluri))}</td><td>${esc(String(x.documente))}</td><td>${x.usd == null ? "cost necunoscut" : esc(String(x.usd).replace(".", ","))}</td></tr>`).join("")}</tbody></table>`;
    } catch { if (curent === generatie) zona.textContent = "Consumul nu a putut fi citit."; }
  }
  camp.addEventListener("change", citeste);
  citeste();
}
