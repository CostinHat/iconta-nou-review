"""Gărzi de clasă pentru 17.5-Y. Cazurile DB folosesc doar baza de test a porții."""
from pathlib import Path

import pytest

from core import banca, cautare, reconciliere
from scripts import inventar_interactiuni_y as inventar


def test_t2_t4_inventar_si_semantica():
    assert not inventar.refuzuri(), "\n".join(inventar.refuzuri())


def test_t2_t4_mutatii_de_structura(tmp_path):
    js = tmp_path / "static/js"
    js.mkdir(parents=True)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / inventar.LISTA.name).write_text("\t".join(inventar.CAMPURI) + "\n")
    (js / "exemplu.js").write_text("""
function deseneaza(z) {
  z.insertAdjacentHTML("beforeend", '<span id="sfat">Text</span>');
  const x = document.createElement('span');
  x.id = 'actiune';
  z.appendChild(x);
  x.addEventListener('click', actiune);
}""")
    rele = inventar.refuzuri(tmp_path)
    assert any("T2" in r and "sfat" in r for r in rele)
    assert any("T2" in r and "actiune" in r for r in rele)
    assert any("T4" in r and "click" in r for r in rele)

    # Mutarea în bară se produce în cadru.js. Redesenarea poate înlocui numai corpul.
    ecran = js / "exemplu.js"
    desen = '''corp.innerHTML = `<span id="sfat" title="${titlu}"
                          class="ds-motiv-inactiv">Motiv</span>`;'''
    curata = '''for (const vechi of (corp.closest(".fereastra-overlay") || corp).querySelectorAll("#sfat")) vechi.remove();'''
    def refuzuri_motiv(cod):
        ecran.write_text("function deseneaza(corp, titlu) {\n" + cod + "\n}")
        return inventar.refuzuri(tmp_path)

    for nesigur in (desen, desen + curata, curata + desen + desen, curata + "for (const x of xs) {" + desen + "}",
                    curata.replace("#sfat", "#altul") + desen,
                    "if (titlu) {" + curata + "}" + desen, "// " + curata + "\n" + desen):
        assert any("motiv mutat HTML #sfat" in mesaj for mesaj in refuzuri_motiv(nesigur))
    assert not refuzuri_motiv(curata + desen)
    assert not refuzuri_motiv('if (!(corp.closest(".fereastra-overlay") || corp).querySelector("#sfat")) {' + desen + '}')


def test_t5_matricea_monografiei_si_alocarea(monkeypatch):
    for tip, (plata, incasare) in banca.MONOGRAFIE.items():
        monkeypatch.setattr(banca, "detecteaza_tip", lambda descriere, tip=tip: tip)
        for sens, cont in (("debit", plata), ("credit", incasare)):
            r = banca.regula_cont({"sens": sens, "suma": "3.50"})
            asteptat = (plata or incasare, "5121") if sens == "debit" else ("5121", incasare or plata)
            assert (r["nota"]["debit"], r["nota"]["credit"]) == asteptat
            assert bool(r.get("sens_invers")) == (cont is None)
            if cont is None:
                rezultat = reconciliere.potriveste_linie(dict(sens_invers=True, suma="3.50", cui="12345678"), [])
                assert rezultat["status"] == "rosu" and not rezultat["alocari"]


def test_t8_catalogul_se_gaseste_pe_sine():
    for element in cautare.ecrane_catalog():
        titlu = element["titlu"]
        variante = {titlu, titlu.lower(), titlu.replace("-", ""), cautare.normalizeaza(titlu)}
        for q in variante:
            assert any(r.get("id") == element["id"] for r in cautare.cauta(q)), (q, element["id"])
    for q,cheie in (("e-Factura", "facturi"), ("efactura", "facturi"), ("e-Transport", "etransport"),
                    ("etransport", "etransport"), ("SAF-T", "declaratii"), ("saft", "declaratii")):
        assert any(r.get("cheie") == cheie for r in cautare.cauta(q)), (q, cheie)


def test_c252_orfan_propriu_si_strain():
    from core import db, garda_scheme_test as g
    # Toate obiectele artificiale sunt în aceeași tranzacție, anulată inclusiv la aserțiune.
    with db.get_conn() as c, c.cursor() as cur:
        try:
            initial = g.inventar(cur)
            cur.execute("SELECT pg_backend_pid()")
            pid, = cur.fetchone()
            a,b = ("tenant_99000000%d%d" % (pid,n) for n in (1,2))
            from psycopg2 import sql
            for nume in (a,b):
                cur.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(nume)))
            acum = g.inventar(cur)
            proprie = {k for k in acum if k[1] == a}
            strain = {k for k in acum if k[1] == b}
            assert len(proprie) == len(strain) == 1
            assert set(g.incheie(cur, initial, proprie)) == strain
            final = g.inventar(cur)
            assert not (proprie & final.keys()) and strain <= final.keys()
        finally:
            c.rollback()


def test_c283_primul_commit_al_reluarii(tmp_path, monkeypatch):
    import shutil
    import subprocess
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    repo = tmp_path / "repo"
    repo.mkdir()
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()
    git("init","-q","-b","main")
    git("config","user.name","Proba")
    git("config","user.email","proba@invalid")
    git("config","core.hooksPath",str(tmp_path / "fara-hook"))
    git("commit","-q","--allow-empty","-m","baza")
    git("switch","-qc","lucru/lot17-5")
    git("commit","-q","--allow-empty","-m","lot oprit")
    ancora=git("rev-parse","HEAD")
    (repo/"scripts").mkdir()
    for n in ("proba_la_commit.py","jurnal_lot.py","poarta_lib.py"):
        shutil.copyfile(scripts/n,repo/"scripts"/n)
    (repo/"scripts/publica_lot.py").write_text("from pathlib import Path\nwith Path('apeluri').open('a') as f: f.write('proba\\n')\n")
    jurnal = repo/".lot_jurnal.log"
    jurnal.write_text("\t".join(("17.5-Y","pornire","inceput","2026-12-04T22:48:00+02:00",ancora,"-","1-100","1","pornire"))+"\n")
    monkeypatch.setenv("LOT","17.5-Y")
    monkeypatch.setenv("LOT_JURNAL", str(jurnal))
    for mesaj in ("primul Y", "al doilea Y"):
        git("commit","-q","--allow-empty","-m",mesaj)
        subprocess.run(["sh",str(scripts/"githooks/post-commit")],cwd=repo,check=True)
    assert (repo/"apeluri").read_text().splitlines() == ["proba"]
    assert git("rev-list","--count","main..HEAD") == "3"

def test_curatenie_doua_procese_simultane():
    import subprocess
    import sys
    repo = Path(__file__).resolve().parents[1]
    proba = repo / "frontend_test/fixtures/curatenie_17_5_Y/proba_concurenta_curatenie_Y.py"
    rezultat = subprocess.run([sys.executable, proba, repo], capture_output=True, text=True, timeout=180)
    assert rezultat.returncode == 0, rezultat.stdout + rezultat.stderr
    assert "un deținător, un refuz rc 2" in rezultat.stdout
