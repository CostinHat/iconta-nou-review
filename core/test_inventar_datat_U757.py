# -*- coding: utf-8 -*-
"""core/test_inventar_datat_U757.py — AC689 (CONFORMITATE R98): o interdicție citează REGULA și PRAGUL; inventarul stă ca ANEXĂ DATATĂ.

Garda deosebește, în corpul unei secțiuni, inventarul (o listă / un număr de obiecte măsurat de un instrument) de regulă și prag, și
cere ca inventarul să poarte data LUI — nu data secțiunii — într-un rând propriu:
    - **inventar** (datat AAAA-LL-ZZ, instrument `<id>`): <valoarea>
Un inventar e proaspăt când data lui nu e anterioară ultimei măsurări a instrumentului (ultimul commit care a atins populația numărată)
și valoarea lui coincide cu ce numără instrumentul acum. Decizia din R98 («doar gardă, nu rescriere acum») se respectă: registrul real nu
se rescrie; cele trei cazuri se exercită pe secțiunea 66 (copie), iar secțiunile reale cu inventar nedatat se listează ca rest, cu clichet.
"""
import datetime
import io
import os
import re
import subprocess

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_RAND = re.compile(r"^- \*\*inventar\*\* \(datat (\d{4}-\d{2}-\d{2}), instrument `([\w_]+)`\): (.+)$", re.M)
# un număr de obiecte / module / fișiere / mențiuni scris în corp = afirmație de inventar
_AFIRMATIE = re.compile(r"\*\*\d+ (?:de )?(?:obiecte|module|fișiere|mențiuni|ocurențe|rute|ecrane|funcții)\b|\b\d+ în \d+ (?:module|fișiere)\b")


def _productie_cu_temei():
    out = []
    for f in sorted(os.listdir(os.path.join(RAD, "core"))):
        if f.endswith(".py") and not f.startswith("test_"):
            k = len(re.findall(r"\bTemei\(", io.open(os.path.join(RAD, "core", f), encoding="utf-8").read()))
            if k:
                out.append(("core/" + f, k))
    return out


def instrument_temei_core():
    """Instrumentul secțiunii 66: obiectele `Temei(` din modulele de producție din core/. (valoare, ultima măsurare)."""
    fis = _productie_cu_temei()
    valoare = "%d de obiecte `Temei(` în %d module" % (sum(k for _f, k in fis), len(fis))
    r = subprocess.run(["git", "-C", RAD, "log", "-1", "--format=%cs", "--"] + [f for f, _k in fis], capture_output=True, text=True)
    return valoare, r.stdout.strip()


INSTRUMENTE = {"temei_core": instrument_temei_core}


def verdict_inventar(corp, instrumente=INSTRUMENTE):
    """None = fără inventar (regula și pragul rămân valabile) / "proaspăt" / motivul pentru care inventarul e stătut sau nedatat."""
    m = _RAND.search(corp)
    if not m:
        return "inventar nedatat" if _AFIRMATIE.search(corp) else None
    data, instr, valoare = m.groups()
    if instr not in instrumente:
        return "instrument necunoscut: %s" % instr
    acum, ultima = instrumente[instr]()
    if data < ultima:
        return "inventar datat %s, anterior ultimei măsurări a instrumentului (%s)" % (data, ultima)
    if valoare.strip() != acum:
        return "inventarul spune «%s», instrumentul numără «%s»" % (valoare.strip(), acum)
    return "proaspăt"


def _sectiuni():
    t = io.open(os.path.join(RAD, "CONFORMITATE.md"), encoding="utf-8").read()
    buc = re.split(r"^## (\d+)\s*[—-]\s*(.+)$", t, flags=re.M)
    return {int(buc[k]): buc[k + 2] for k in range(1, len(buc), 3)}


def _s66_fara_cifre_de_inventar():
    """Secțiunea 66 cu regula și pragul („0 ajung pe ecran”), fără inventarul din corp — baza celor trei cazuri."""
    corp = _sectiuni()[66]
    corp = re.sub(r"^- \*\*cifra\*\*:.*$", "- **cifra**: **0 legături normă↔implementare ajung pe ecran ca temeiul unei CIFRE** (pragul: zero)", corp, flags=re.M)
    return "\n".join(l for l in corp.splitlines() if not l.startswith(("- **remăsurat", "- **calibrare", "- **instanțe", "- **ce nu vede")))


def test_cazul_1_inventar_la_zi_cu_sursa_si_valoare_concordanta_trece():
    valoare, ultima = instrument_temei_core()
    azi = max(datetime.date.today().isoformat(), ultima)
    corp = _s66_fara_cifre_de_inventar() + "\n- **inventar** (datat %s, instrument `temei_core`): %s\n" % (azi, valoare)
    assert verdict_inventar(corp) == "proaspăt"


def test_cazul_2_regula_si_pragul_fara_inventar_raman_valabile():
    corp = _s66_fara_cifre_de_inventar()
    assert "0 legături" in corp and verdict_inventar(corp) is None


def test_cazul_3a_data_inventarului_scoasa_cade():
    """Secțiunea 66 așa cum e pe E: data secțiunii (`măsurat la`) există, inventarul din corp («64 de obiecte `Temei(` în 11 module de
    producție») n-are data lui — garda cade; aceeași secțiune cu inventarul mutat în rândul datat și proaspăt trece."""
    corp = _sectiuni()[66]
    assert "măsurat la" in corp and "**64 de obiecte" in corp
    assert verdict_inventar(corp) == "inventar nedatat"
    valoare, ultima = instrument_temei_core()
    reparat = _s66_fara_cifre_de_inventar() + "\n- **inventar** (datat %s, instrument `temei_core`): %s\n" % (ultima, valoare)
    assert verdict_inventar(reparat) == "proaspăt"


def test_cazul_3b_data_anterioara_ultimei_masurari_cade():
    valoare, ultima = instrument_temei_core()
    corp = _s66_fara_cifre_de_inventar() + "\n- **inventar** (datat 2026-08-29, instrument `temei_core`): %s\n" % valoare
    assert ultima > "2026-08-29"
    assert verdict_inventar(corp).startswith("inventar datat 2026-08-29, anterior ultimei măsurări")


def test_valoarea_discordanta_cade_chiar_cu_data_recenta():
    _v, ultima = instrument_temei_core()
    corp = _s66_fara_cifre_de_inventar() + "\n- **inventar** (datat %s, instrument `temei_core`): 64 de obiecte `Temei(` în 11 module\n" % ultima
    assert verdict_inventar(corp).startswith("inventarul spune «64 de obiecte")


# Secțiunile reale cu inventar în corp și fără anexă datată (registrul nu se rescrie în U757): restul de clasificat. CLICHET: nu crește.
NECLASIFICATE_E = 11   # măsurat pe E 17.12.2026: 1, 6, 14, 17, 18, 34, 58, 61, 66, 76, 77


def test_sectiunile_inca_neclasificate_sunt_numite_si_nu_cresc():
    nedatate = sorted(n for n, corp in _sectiuni().items() if verdict_inventar(corp) == "inventar nedatat")
    assert 66 in nedatate, "anti-vacuu: secțiunea 66 poartă azi inventarul în corp (64 / 11), nedatat"
    assert len(nedatate) <= NECLASIFICATE_E, nedatate
