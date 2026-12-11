import { inchidereDialog } from "./api.js?v=eba84d58c0";

export function cereCod() {
  const precedent = document.activeElement;
  return new Promise((gata) => {
    const ov = document.createElement("div");
    ov.className = "fereastra-overlay reaut-overlay";
    ov.dataset.deschidere = "aplicatie";
    ov.innerHTML = `<form class="fereastra" role="dialog" aria-modal="true" aria-labelledby="factor-titlu">
      <div class="fereastra-antet"><span class="fereastra-titlu" id="factor-titlu" role="heading" aria-level="1">Autentificare în doi pași</span></div>
      <div class="fereastra-corp">
        <label class="camp"><span class="camp-eticheta">Cod din aplicație sau cod de recuperare</span>
          <input class="camp-input" id="factor-login" autocomplete="one-time-code" maxlength="24" required></label>
        <p class="ecran-nota">Fiecare cod de recuperare poate fi folosit o singură dată.</p>
      </div>
      <div class="fereastra-jos"><button class="buton-primar" type="submit">Continuă</button></div>
    </form>`;
    document.body.appendChild(ov);
    const camp = ov.querySelector("input");
    let cod = "";
    const inchide = inchidereDialog(ov, () => {
      ov.remove();
      if (precedent?.isConnected) precedent.focus({ preventScroll: true });
      gata(cod);
    }, ov.querySelector(".fereastra-antet"));
    ov.querySelector("form").onsubmit = (e) => {
      e.preventDefault();
      cod = camp.value.trim();
      if (cod) inchide();
    };
    camp.focus({ preventScroll: true });
  });
}
