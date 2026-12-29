import { cereCod } from "./factor.js?v=f4ab0ba3d2";
// pwa_v1 / [17.5-A5, AC733] înregistrarea service worker-ului aplicației instalabile, în modul (CSP-ul nginx permite scripturile 'self';
// scriptul inline din index.html era permis numai după amprenta lui sha256). Aria e rădăcina aplicației (serverul trimite pe /static/sw.js
// `Service-Worker-Allowed: /`); înregistrarea veche, cu aria /static/, a instalărilor existente se scoate, ca un singur service worker să
// controleze navigarea.
if (typeof navigator !== "undefined" && "serviceWorker" in navigator) {
  navigator.serviceWorker.register("/static/sw.js", { scope: "/" }).catch(() => {});
  navigator.serviceWorker.getRegistrations()
    .then((rs) => rs.forEach((r) => { if (new URL(r.scope).pathname !== "/") r.unregister(); })).catch(() => {});
}
// app.js — punctul de pornire. Login -> navigator cu desktopul rolului.

// [handler_global_erori_v1] Design System: nicio tacere la eroare, nici la nivel de aplicatie.
// [17.5-F8 pct. 3, AC231] Bara stă DEASUPRA barei de jos a ferestrei active (nu peste acțiunea principală), cu aspectul în stil.css
// (#eroare-globala), iar avertismentele benigne ale ResizeObserver (mesajele exacte de buclă, cunoscute) merg numai în consolă.
const _BENIGNE = new Set([
  "ResizeObserver loop completed with undelivered notifications.",
  "ResizeObserver loop limit exceeded",
]);
export function eroareBenigna(e) {
  const m = e && (e.message || (e.error && e.error.message) || (typeof e === "string" ? e : ""));
  const t = String(m || "").replace(/^Uncaught\s+/, "").trim();
  return _BENIGNE.has(t) || _BENIGNE.has(t + ".");
}
function _asazaBara(b) {
  const ferestre = [...document.querySelectorAll(".fereastra-overlay:not(.fundal) .fereastra")];
  const jos = ferestre.length ? ferestre[ferestre.length - 1].querySelector(".fereastra-jos") : null;
  const r = jos && jos.getClientRects().length ? jos.getBoundingClientRect() : null;
  b.style.setProperty("--eroare-jos", r && r.top > 0 && r.top < innerHeight ? Math.round(innerHeight - r.top) + "px" : "0px");
}
function _bannerEroareGlobala(detaliu) {
  if (document.getElementById("eroare-globala")) return;  // un singur banner o data
  const b = document.createElement("div");
  b.id = "eroare-globala";
  b.setAttribute("role", "alert");
  const t = document.createElement("span");
  t.textContent = "A ap\u0103rut o eroare nea\u0219teptat\u0103. Re\u00eencarc\u0103 pagina (Ctrl+F5). Dac\u0103 problema persist\u0103, anun\u021b\u0103-ne.";
  b.appendChild(t);
  // [16.8, 786] bannerul se poate închide: „✕” de 40 × 40 în dreapta (clasa .nav-x, o dimensiune); o eroare nouă după închidere îl arată din nou
  const x = document.createElement("button");
  x.type = "button"; x.className = "nav-x"; x.title = "Închide"; x.setAttribute("aria-label", "Închide");
  x.innerHTML = '<span aria-hidden="true">\u2715</span>';
  const asaza = () => _asazaBara(b);
  x.addEventListener("click", () => { b.remove(); removeEventListener("resize", asaza); });
  b.appendChild(x);
  document.body.appendChild(b);
  asaza();
  addEventListener("resize", asaza);
  console.error("[eroare_globala]", detaliu);
}
// [dialog_nativ_v1] DS cap.5: alert()/prompt()/confirm() native INTERZISE. Mesaj de eroare la boot (magic-login),
// cand niciun ecran nu e inca randat, printr-o caseta canonica (.caseta-atentie), nu alert nativ.
function _bannerLoginEroare(txt) {
  const vechi = document.getElementById("login-boot-eroare");
  if (vechi) vechi.remove();
  const b = document.createElement("div");
  b.id = "login-boot-eroare";
  b.className = "caseta-atentie";
  b.style.cssText = "position:fixed;left:50%;top:16px;transform:translateX(-50%);z-index:99999;max-width:min(520px,92vw)";
  b.innerHTML = `<div class="ca-mesaj">${txt}</div>`;
  document.body.appendChild(b);
  setTimeout(() => { if (b.parentNode) b.remove(); }, 12000);
}

/* [R62, 26.08.2026] Fratele pozitiv al bannerului de mai sus. A lipsit, iar lipsa lui a
   ascuns un defect de prag 1: linkul de confirmare a adresei ducea pe pagina publica FARA
   NICIUN MESAJ, iar clientul credea ca si-a schimbat adresa. O confirmare tacuta e chiar
   ce ascunde un esec — si chiar ce a ascuns unul real, gasit prin exercitare pe date. */
function _bannerLoginBine(txt) {
  const vechi = document.getElementById("login-boot-bine");
  if (vechi) vechi.remove();
  const b = document.createElement("div");
  b.id = "login-boot-bine";
  b.className = "caseta-info";   /* albastru-pal: confirmare, nu atentionare */
  b.style.cssText = "position:fixed;left:50%;top:16px;transform:translateX(-50%);z-index:99999;max-width:min(520px,92vw)";
  b.innerHTML = `<div class="ci-mesaj">${txt}</div>`;   /* clasa proprie casetei-info */
  document.body.appendChild(b);
  setTimeout(() => { if (b.parentNode) b.remove(); }, 12000);
}

window.addEventListener("error", (e) => {
  if (eroareBenigna(e)) { console.warn("[avertisment benign]", e.message); return; }   // [17.5-F8, AC231] numai în consolă
  _bannerEroareGlobala(e.error || e.message);
});
window.addEventListener("unhandledrejection", (e) => {
  if (eroareBenigna(e.reason)) { console.warn("[avertisment benign]", e.reason && e.reason.message); return; }
  _bannerEroareGlobala(e.reason);
});

import { sesiune } from "./sesiune.js?v=6c87afbac5";
import { api, arataMesaj, esc } from "./api.js?v=4380f82fc7";
import { ecranLogin } from "./ecrane/login.js?v=b2d09a7b18";
import { creeazaNavigator, deschideDinAdresa, prezintaLaPrimaIntrare } from "./navigator.js?v=3f27755178";
import { desktopCabinet } from "./ecrane/cabinet.js?v=da4468b7f4";
import { desktopAsistent } from "./ecrane/asistent.js?v=02f461f9b6";
import { desktopPortal } from "./ecrane/portal.js?v=3bc6d23d4d";
import { desktopAdmin } from "./ecrane/admin.js?v=a2f6aa2d4b"; // [p37_admin_desktop]
import { restaureazaFereastra } from "./restaurare.js?v=2e679a8748";   // [15.1, 725]
import { incarcaDrepturi, pornestePoarta } from "./drepturi.js?v=34d0fb0afd";  // [drepturi_rol 04.10.2026] interfata urmeaza serverul

const radacina = document.getElementById("app");

function ecranActivare(tok) {  /* activare_fe_v1 */
  radacina.innerHTML = `
    <div class="pagina-login" style="display:flex;align-items:center;justify-content:center;min-height:100dvh">
      <div style="background:#fff;border-radius:var(--raza);box-shadow:0 3px 12px rgba(20,30,45,0.14);padding:28px;width:min(420px,92vw)">
        <h2 style="margin:0 0 6px">Activare cont</h2>
        <p class="ecran-nota" style="margin:0 0 16px">Seteaz\u0103-\u021bi parola pentru portalul iConta.eu.</p>
        <div class="camp" style="margin-bottom:12px">
          <label for="act-p1" class="camp-eticheta">Parol\u0103 nou\u0103 (minim 8 caractere)</label>
          <input class="camp-input" type="password" id="act-p1" autocomplete="new-password">
        </div>
        <div class="camp" style="margin-bottom:16px">
          <label for="act-p2" class="camp-eticheta">Repet\u0103 parola</label>
          <input class="camp-input" type="password" id="act-p2" autocomplete="new-password">
        </div>
        <p class="ecran-nota" id="act-msg" style="margin:0 0 10px"></p>
        <button class="buton-primar" id="act-btn" style="width:100%">Activeaz\u0103 contul</button>
      </div>
    </div>`;
  const msg = radacina.querySelector("#act-msg");
  radacina.querySelector("#act-btn").addEventListener("click", async () => {
    const p1 = radacina.querySelector("#act-p1").value, p2 = radacina.querySelector("#act-p2").value;
    if (p1.length < 8) { msg.textContent = "Parola trebuie s\u0103 aib\u0103 minim 8 caractere."; return; }
    if (p1 !== p2) { msg.textContent = "Parolele nu coincid."; return; }
    try {
      const r = await fetch("/public/activare", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: tok, parola: p1 }) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Eroare");
      location.hash = "";  /* activare_logout_v1: sesiunea veche nu ramane activa */
      try { sesiune.inchideLocal(); } catch (_e) { sessionStorage.clear(); location.reload(); }
    } catch (e) { arataMesaj(msg, e.message, "eroare"); }
  });
}
function ecranResetParola(tok) {  /* [reset_parola_v1] setare parola noua din linkul de resetare (oglinda ecranActivare) */
  radacina.innerHTML = `
    <div class="pagina-login" style="display:flex;align-items:center;justify-content:center;min-height:100dvh">
      <div style="background:#fff;border-radius:var(--raza);box-shadow:0 3px 12px rgba(20,30,45,0.14);padding:28px;width:min(420px,92vw)">
        <h2 style="margin:0 0 6px">Parolă nouă</h2>
        <p class="ecran-nota" style="margin:0 0 16px">Setează o parolă nouă pentru contul tău iConta.eu.</p>
        <div class="camp" style="margin-bottom:12px">
          <label for="rst-p1" class="camp-eticheta">Parolă nouă (minim 8 caractere)</label>
          <input class="camp-input" type="password" id="rst-p1" autocomplete="new-password">
        </div>
        <div class="camp" style="margin-bottom:16px">
          <label for="rst-p2" class="camp-eticheta">Repetă parola</label>
          <input class="camp-input" type="password" id="rst-p2" autocomplete="new-password">
        </div>
        <p class="ecran-nota" id="rst-msg" style="margin:0 0 10px"></p>
        <button class="buton-primar" id="rst-btn" style="width:100%">Setează parola</button>
      </div>
    </div>`;
  const msg = radacina.querySelector("#rst-msg");
  radacina.querySelector("#rst-btn").addEventListener("click", async () => {
    const p1 = radacina.querySelector("#rst-p1").value, p2 = radacina.querySelector("#rst-p2").value;
    if (p1.length < 8) { msg.textContent = "Parola trebuie să aibă minim 8 caractere."; return; }
    if (p1 !== p2) { msg.textContent = "Parolele nu coincid."; return; }
    try {
      const r = await fetch("/public/reset-parola/seteaza", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token: tok, parola: p1 }) });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Eroare");
      location.hash = "";  /* parola schimbata -> login normal cu parola noua */
      try { sesiune.inchideLocal(); } catch (_e) { sessionStorage.clear(); location.reload(); }
    } catch (e) { arataMesaj(msg, e.message, "eroare"); }
  });
}

async function randeaza() {
  const _act = (location.hash.match(/#activare=([\w-]+)/) || [])[1];  /* activare_fe_v1 */
  if (_act) { ecranActivare(_act); return; }
  const _rst = (location.hash.match(/#reset=([\w-]+)/) || [])[1];  /* [reset_parola_v1] */
  if (_rst) { ecranResetParola(_rst); return; }
  const _mag = (location.hash.match(/#magic=([\w-]+)/) || [])[1];  /* magic_login_fe_v1 */
  if (_mag) {
    location.hash = "";
    const intraCuLink = (cod_factor) => fetch("/public/magic-login", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: _mag, cod_factor }) })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(async ({ ok, d }) => {
        if (ok && d.necesita_cod) {
          const cod = await cereCod();
          if (cod) return intraCuLink(cod);
          randeaza();
          return;
        }
        if (!ok || !d.token) { randeaza(); _bannerLoginEroare(d.detail || "Linkul de logare a expirat sau a fost deja folosit. Intră în cont cu emailul și parola, sau cere un link nou."); return; }
        sesiune.intra(d.token, d.user);
        location.reload();
      })
      .catch(() => { randeaza(); _bannerLoginEroare("Nu s-a putut finaliza logarea prin link (probabil o problemă de rețea). Reîncearcă, sau intră cu emailul și parola."); });
    intraCuLink();
    return;
  }
  /* [R62, 26.08.2026] Confirmarea schimbarii de adresa. Ruta si gardul ei existau de ieri;
     ce lipsea era CHEMAREA — linkul din email ducea in SPA, iar SPA nu stia fragmentul, deci
     randa pagina publica si tokenul ramanea neconsumat. Ruta si calea ei de apelare intra
     impreuna, exact ca o coloana si calea ei de scriere. */
  const _eml = (location.hash.match(/#email-nou=([\w-]+)/) || [])[1];
  if (_eml) {
    location.hash = "";
    fetch("/public/confirma-email", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: _eml }) })
      .then((r) => r.json().then((d) => ({ ok: r.ok, d })))
      .then(({ ok, d }) => {
        randeaza();
        if (!ok) { _bannerLoginEroare(d.detail || "Nu s-a putut confirma adresa."); return; }
        _bannerLoginBine("Adresa a fost schimbată în <b>" + esc(d.email || "adresa nouă")
          + "</b>. De acum intri în portal cu ea.");
      })
      .catch(() => { randeaza(); _bannerLoginEroare("Nu s-a putut confirma adresa (probabil o problemă de rețea). Deschide din nou linkul din email."); });
    return;
  }
  const _hp = new URLSearchParams(location.hash.slice(1));  /* [F-preview] #acces=<token>&u=<json user> */
  const _acc = _hp.get("acces");
  if (_acc) {
    location.hash = "";
    let _u = { rol: "client" };  /* fallback: fara user -> portal client (nu gratuit) */
    try { const _raw = _hp.get("u"); if (_raw) _u = JSON.parse(_raw); } catch { /* URL trunchiat -> fallback */ }
    sesiune.intraPreview(_acc, _u);  /* user cu nume_tenant/tenant_are_cabinet -> portal client corect, nu gratuit */
  }
  if (!sesiune.esteLogat()) {
    radacina.innerHTML = "";
    ecranLogin(radacina);
    return;
  }

  // [drepturi_rol 04.10.2026] Lista acțiunilor refuzate se ia ÎNAINTE de desktop: un buton interzis nu
  // apare nici măcar o clipă (altfel ar putea fi apăsat până dispare). Poarta (`data-actiune`) rămâne
  // pornită pe toată pagina — ferestrele deschise ulterior trec prin ea. Clientul și previzualizarea
  // portalului au portalul lor, fără acțiuni de cabinet.
  if (sesiune.rol() !== "client" && !(sesiune.estePreview && sesiune.estePreview())) {
    await incarcaDrepturi();
    pornestePoarta();
  }

  // [deficiența 320, comanda Costin 17.10.2026 7.2] „La prima intrare, fiecare utilizator își pune obligatoriu telefonul, canalul (WhatsApp
  // sau email) și bifele de notificări înainte să ajungă în aplicație.” Nu în previzualizarea portalului (nu e omul însuși).
  if (!(sesiune.estePreview && sesiune.estePreview())) {
    const pi = await import("./ecrane/inceput.js?v=35ccefe2f3");
    if (await pi.primaIntrareDeFacut()) { pi.ecranPrimaIntrare(radacina, () => randeaza()); return; }
  }
  // [17.5-Z28, P8, AC1057] acordul de prelucrare a datelor, înainte de lucrul cu datele firmelor (decizia E.3; garda e a serverului)
  if (!(sesiune.estePreview && sesiune.estePreview()) && sesiune.rol() !== "client" && sesiune.rol() !== "superadmin") {
    const da = await import("./ecrane/dpa_acord.js?v=4ed28ff028");
    const s = await da.acordDeAcceptat();
    if (s) { da.ecranAcordDpa(radacina, s, () => randeaza()); return; }
  }

  switch (sesiune.rol()) {
    case "client":
      creeazaNavigator(radacina, desktopPortal);
      break;
    case "angajat":
      creeazaNavigator(radacina, desktopAsistent);
      break;
    case "superadmin": // [p37_admin_desktop]
      creeazaNavigator(radacina, desktopAdmin);
      break;
    default: // admin_firma
      creeazaNavigator(radacina, desktopCabinet);
  }
  // [17.10.2026, lotul 7 pct.2.1] linkul dintr-o notificare (`/deschide/<cheie>` -> `#deschide=<cheie>`): după autentificare, locul numit
  deschideDinAdresa();
  restaureazaFereastra();   // [15.1, 725] F5 readuce fereastra în care erai

  prezintaLaPrimaIntrare();
}

sesiune.laSchimbare(randeaza);
/* [lotul 13, deficiența 560] „Linkul «Intră în portal» din emailul de invitație, deschis în InPrivate, duce la formularul de autentificare
   fără să intre în cont.” Un link deschis într-o filă în care aplicația rulează deja (aceeași adresă, alt fragment după „#”) nu reîncarcă
   pagina: browserul schimbă numai fragmentul, iar aplicația citea `#magic=` / `#activare=` / `#reset=` / `#email-nou=` numai la pornire —
   rămânea formularul de autentificare și tokenul neconsumat. Le citește și la schimbarea fragmentului. */
window.addEventListener("hashchange", () => {
  if (/^#(magic|activare|reset|email-nou)=/.test(location.hash)) randeaza();
});
randeaza();
