"""17.5-K54 · C344: cele patru ordonări din contracte/C344.tsv, pe ramura `factura_stornabila` a verificatorului de design (DOM sintetic, fără server).
Utilizare: python proba_C344.py <worktree> <lățime> <înălțime>  → un rând JSON pe caz; ieșire 1 la orice abatere de la contract."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

wt, lat, inalt = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
sys.path.insert(0, str(wt.resolve() / "scripts"))
from verificator_design import _pas  # noqa: E402

# (rânduri ale lunii curente, rânduri ale lunii precedente); un rând = (eticheta, fel): emisa | primita | storno | stornata | inactiva
CAZURI = {
    "C344.1": ([("F-1 primită", "primita"), ("F-2 emisă eligibilă", "emisa")], []),
    "C344.2": ([("F-1 emisă eligibilă", "emisa"), ("F-2 primită", "primita")], []),
    "C344.3": ([("F-1 stornare", "storno"), ("F-2 emisă stornată integral", "stornata"), ("F-3 emisă cu acțiune indisponibilă", "inactiva"),
                ("F-4 emisă eligibilă", "emisa")], []),
    "C344.4": ([("F-1 primită", "primita"), ("F-2 stornare", "storno")], [("F-3 emisă cu acțiune indisponibilă", "inactiva")]),
}
ASTEPTAT = {"C344.1": "F-2 emisă eligibilă", "C344.2": "F-1 emisă eligibilă", "C344.3": "F-4 emisă eligibilă", "C344.4": None}
PAGINA = """<div class="fereastra-overlay"><div class="fereastra-antet"><button class="nav-inapoi" hidden>←</button></div>
<div class="fereastra-corp"><p id="luna"></p><button id="fac-prev">Luna precedentă</button><div id="zona"></div></div></div>"""
JS = """(luni) => {
  window.deschise = []; let k = 0;
  const lista = () => {
    document.querySelector('.nav-inapoi').hidden = true;
    document.getElementById('luna').textContent = 'Luna ' + ['12/2026', '11/2026', '10/2026', '09/2026'][k];
    const z = document.getElementById('zona'); z.innerHTML = '';
    for (const [et, fel] of (luni[k] || [])) {
      const b = document.createElement('button'); b.className = 'fac-frand-btn';
      const sub = fel === 'primita' ? 'primită' : 'emisă' + (fel === 'stornata' ? ' · stornată integral' : '');
      b.innerHTML = '<div class="pf-frand-nume">' + et + '</div><div class="pf-frand-sub">' + sub + (fel === 'storno' ? ' · <span class="fac-storno-tag">storno</span>' : '') + '</div>';
      b.onclick = () => { window.deschise.push(et); document.querySelector('.nav-inapoi').hidden = false;
        z.innerHTML = fel === 'primita' ? '<p>Factură primită</p>' : '<button id="fd-storno"' + (fel === 'inactiva' ? ' aria-disabled="true" data-motiv-inactiv="Luna e închisă."' : '') + '>Stornează</button>'; };
      z.appendChild(b);
    }
  };
  document.querySelector('.nav-inapoi').onclick = lista;
  document.getElementById('fac-prev').onclick = () => { k += 1; const p = document.getElementById('fac-prev'); p.hidden = true; setTimeout(() => { lista(); p.hidden = false; }, 50); };
  lista();
}"""
abateri = 0
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for caz, (l1, l2) in CAZURI.items():
        pg = b.new_page(viewport={"width": lat, "height": inalt})
        pg.set_content(PAGINA)
        pg.evaluate(JS, [l1, l2 or []] if l2 else [l1, []])
        try:
            _pas(pg, {"factura_stornabila": 2})
            ultima = pg.evaluate("window.deschise.slice(-1)[0]")
            activ = pg.locator("#fd-storno").evaluate("b => b.getAttribute('aria-disabled') !== 'true'")
            rezultat = {"confirmare_pentru": ultima, "storno_activ": activ, "refuz": None}
        except RuntimeError as e:
            rezultat = {"confirmare_pentru": None, "storno_activ": False, "refuz": str(e)}
        ok = rezultat["confirmare_pentru"] == ASTEPTAT[caz] and (ASTEPTAT[caz] is None) == bool(rezultat["refuz"])
        if ASTEPTAT[caz] is None:
            ok = ok and "lunile" in rezultat["refuz"] and "Luna e închisă." in rezultat["refuz"]
        abateri += not ok
        print(json.dumps(dict(caz=caz, profil=[lat, inalt], deschise=pg.evaluate("window.deschise"), **rezultat, conform=ok), ensure_ascii=False))
        pg.close()
    b.close()
sys.exit(1 if abateri else 0)
