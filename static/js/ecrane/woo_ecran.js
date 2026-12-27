// woo_ecran.js — ecranul WooCommerce (config + sincronizare), reutilizabil.  // wc_extras_v1
// Extras din firme.js ca sa fie folosit si de cabinet (firme.js) si de contul gratuit
// (facturi_ecran.js). O singura sursa (regula DS 0a). Semnatura pe tenantId, nu obiect firma.
import { api, semnAjutor, ultimaCerere, cate, arataMesaj, esc, atributeInactiv } from "../api.js?v=4380f82fc7";

export async function ecranMagazin(corp, nav, tenantId) {
  let mesajSucces = "";
  const cerereNoua = ultimaCerere();   // [C103] „Renunță” / „Salvează” în șir: numai starea citită ultima ajunge pe ecran
  async function randeazaPrincipal() {
    const actuala = cerereNoua();
    nav.setInapoi(undefined);
    corp.innerHTML = '<p class="ecran-nota">Se încarcă...</p>';
    let cfg = { configurat: false, url: null };
    try { cfg = await api.get(`/tenants/${tenantId}/woocommerce/config`); if (!actuala()) return; } catch (e) { if (!actuala()) return; corp.innerHTML = `<p class="msg-eroare">${esc((e && e.mesaj) || "Nu s-a putut încărca starea magazinului online.")}</p>`; return; }   // [17.5-A4, AC612] motivul serverului, ca text
    corp.innerHTML = `
      <h2 class="pf-titlu">Magazin online ${semnAjutor("F102")}</h2>
      <p class="pf-intro">Comenzile din WooCommerce devin facturi emise automat (zilnic la 07:30).</p>
      ${mesajSucces ? '<p style="color:var(--verde);font-weight:600;margin:0 0 14px">' + mesajSucces + '</p>' : ""}
      <p style="margin:0 0 16px"><b>Stare:</b> ${cfg.configurat ? "configurat pentru " + cfg.url : "neconfigurat"}</p>
      <button class="buton-primar" id="wc-sinc" data-actiune="POST /tenants/{tenant_id}/woocommerce/sincronizeaza" style="margin-bottom:12px"${cfg.configurat ? "" : atributeInactiv("Magazinul nu e configurat: apasă „Configurează magazinul” și scrie URL-ul, Consumer Key și Consumer Secret.")}>Sincronizează acum</button><br>
      <button class="buton-secundar" id="wc-btn-config" data-actiune="PUT /tenants/{tenant_id}/woocommerce/config">${cfg.configurat ? "Modifică configurarea" : "Configurează magazinul"}</button>
      <div class="em-rezultat" id="wc-rezultat"></div>
    `;
    mesajSucces = "";
    corp.querySelector("#wc-btn-config").addEventListener("click", randeazaConfig);
    const zona = corp.querySelector("#wc-rezultat");
    const bs = corp.querySelector("#wc-sinc");
    if (bs) bs.addEventListener("click", async () => {
      zona.innerHTML = `<p class="ecran-nota">Se sincronizeaza...</p>`;
      try {
        const r = await api.post(`/tenants/${tenantId}/woocommerce/sincronizeaza`, {});
        const n = (r.importate || []).length;
        zona.innerHTML = `<span style="color:var(--verde)">${cate(n, "factură importată", "facturi importate")}, ${cate(r.sarite, "deja existentă", "deja existente")}.</span>`
          // [10.10.2026] comanda pe care emiterea o refuză rămâne neimportată, cu motivul; se reîncearcă la sincronizarea următoare
          + (r.refuzate || []).map((x) => `<br><span class="msg-eroare" data-comanda-refuzata="${esc(x.comanda)}">Comanda ${esc(x.comanda)} n-a devenit factură: ${esc(x.motiv)} Se reîncearcă la sincronizarea următoare.</span>`).join("");
      } catch (e) { zona.innerHTML = `<span style="color:var(--rosu)">${esc(e.mesaj || "eroare")}</span>`; }
    });
  }
  function randeazaConfig() {
    nav.setInapoi(randeazaPrincipal);
    corp.innerHTML = `
      <h2 class="pf-titlu">Configurare magazin ${semnAjutor("F102")}</h2>
      <div class="camp" style="margin-bottom:10px">
        <label for="wc-url" class="camp-eticheta">URL magazin</label>
        <input class="camp-input" id="wc-url" placeholder="https://magazin.ro" autocomplete="off" autofocus>
      </div>
      <div class="camp" style="margin-bottom:10px">
        <label for="wc-ck" class="camp-eticheta">Consumer Key</label>
        <input class="camp-input" id="wc-ck" placeholder="ck_..." autocomplete="off">
      </div>
      <div class="camp" style="margin-bottom:14px">
        <label for="wc-cs" class="camp-eticheta">Consumer Secret</label>
        <input class="camp-input" id="wc-cs" placeholder="cs_..." type="password" autocomplete="off" data-bwignore="true">
      </div>
      <button class="buton-primar" id="wc-salveaza" data-actiune="PUT /tenants/{tenant_id}/woocommerce/config">Salvează</button>
      <button class="btn-link" id="wc-renunta" style="margin-left:10px">Renunță</button>
      <p class="ecran-nota" id="wc-msg" style="margin:10px 0 0"></p>
    `;
    corp.querySelector("#wc-renunta").addEventListener("click", randeazaPrincipal);
    corp.querySelector("#wc-salveaza").addEventListener("click", async () => {
      const msg = corp.querySelector("#wc-msg");
      try {
        await api.put(`/tenants/${tenantId}/woocommerce/config`, {
          url: corp.querySelector("#wc-url").value.trim() || null,
          ck: corp.querySelector("#wc-ck").value.trim() || null,
          cs: corp.querySelector("#wc-cs").value.trim() || null,
        });
        mesajSucces = "Configurare salvata.";
        randeazaPrincipal();
      } catch (e) { arataMesaj(msg, e.mesaj || "eroare", "eroare"); }
    });
  }
  randeazaPrincipal();
}
