# -*- coding: utf-8 -*-
"""Corpus (2): genereaza manifestul anaf_surse/INDEX.json din COTE (temeiuri MO cu url local) + tabela
tip_forma per fisier. INDEX = harta fisier -> {tip_forma, cote acoperite}. Deterministic (sortare stabila)."""
import io, json, os
from core.common import registru_complet

# R1 (10.10.2026): registrul ÎNTREG, cu constantele ancorate (intră în COTE la importul modulului lor).
COTE = registru_complet()

# tabela manuala: tipul formei fiecarui fisier-sursa local.
#   consolidat_la_zi  = forma consolidata la zi -> contine DOAR valoarea in vigoare acum (garda 2 refuza
#                       daca valoarea citata are un succesor mai nou -> forma la zi n-o mai contine).
#   forma_la_data     = forma la o data fixa (forma initiala / HG punctual / ordin) -> contine valoarea
#                       de la acea data chiar daca exista valori mai noi in alte acte.
TIP_FORMA = {
    # ADUS 01.09.2026 de pe portal. Pagina e un CIOT (5.416 caractere) si NU poarta pragul. Ramane
    # in corpus ca PROBA a acestui fapt — de-aia n-a fost stearsa cand a venit forma buna.
    "ordin_1604_2025_intrastat.html": "consolidat_la_zi",
    # ADUS 01.09.2026 DE LA EMITENT (R110 inchisa): INS isi publica ordinul pe portalul propriu
    # Intrastat, ca scan al paginii din MO Partea I nr. 1022/5.XI.2025. `.txt` e forma pe care o
    # citeste `scan_citate` (un `.pdf` deschis ca text n-ar potrivi nimic); `.pdf` e octetul adus.
    # forma_la_data, nu consolidat_la_zi: un ordin anual NU se consolideaza — se INLOCUIESTE de
    # ordinul anului urmator. Deci forma asta poarta pragul lui 2026 si atat.
    "ordin_1604_2025_intrastat_mo.pdf": "forma_la_data",
    "ordin_1604_2025_intrastat_mo.txt": "forma_la_data",
    "opanaf_3562_2024.html": "consolidat_la_zi",
    "legea_160_2026.html": "consolidat_la_zi",
    "legea_161_2026.html": "consolidat_la_zi",
    "legea_1_2020.html": "consolidat_la_zi",
    "hg_1094_2025.html": "consolidat_la_zi",
    "cod_fiscal_227_2015_consolidat.html": "consolidat_la_zi",
    # 02.10.2026 (D216, impozit special 0,3% 2024-2025): actul MODIFICATOR, cu textul introdus la data lui -> forma la data.
    "legea_296_2023_masuri_fiscal_bugetare_asigurarea_sustenabilitatii.html": "forma_la_data",
    # 03.10.2026 (D212 Etapa 5c-2b, pensii din strainatate): actul MODIFICATOR, forma din MO (legislatie.just.ro 288109) —
    # dovada ca suma lunara neimpozabila de 3.000 lei se aplica de la veniturile lunii octombrie 2024 (art.II).
    "legea_244_2024.html": "forma_la_data",
    "legea_141_2025_consolidat.html": "consolidat_la_zi",
    "cf_art291_2016_forma_initiala.txt": "forma_la_data",
    "hg_1506_2024_salariu_minim.html": "forma_la_data",
    "hg_146_2026_salariu_minim.html": "forma_la_data",
    "legea_296_2020_consolidat.html": "forma_la_data",
    "oug_115_2023_consolidat.html": "forma_la_data",
    "og_16_2022_consolidat.html": "forma_la_data",
    "legea_70_2015_consolidat.html": "forma_la_data",
    "cf_2015_forma_initiala.html": "forma_la_data",
    "oug_50_2015_consolidat.html": "forma_la_data",
    "hg_276_2013.html": "forma_la_data",
    "anaf_limite_2025.pdf": "forma_la_data",   # tabel de limite ANAF pt 2025 (valori la date fixe)
    "legea_201_2025.html": "forma_la_data",    # act punctual (tichet 45 de la noiembrie 2025)
    "oug_156_2024.pdf": "forma_la_data",       # act punctual (plafon facilitate 4300 pt 2025)
    # .txt-ul aceluiasi act, folosit de cota de dividende 10% (art. LXIV, de la 01.01.2025).
    # forma_la_data, NU consolidat_la_zi: valoarea are succesor (Legea 141/2025, 16% de la 2026),
    # iar o forma la zi n-ar mai contine-o — exact ce refuza G2.
    "oug_156_2024.txt": "forma_la_data",
    # [17.5-F12, pct. 10] .txt-urile citate de valorile datate noi (impozit_dividend_pj, vouchere_vacanta_salarii_minime, tichet_masa_plafon):
    # aceeași formă ca .html-ul fiecărui act; cota PJ 16% din 2026 e în forma la zi a Codului, 10% / 8% / 5% au succesor (forme la data lor)
    "cod_fiscal_227_2015_consolidat.txt": "consolidat_la_zi",
    "legea_141_2025_consolidat.txt": "consolidat_la_zi",
    "og_16_2022_consolidat.txt": "forma_la_data",
    "oug_50_2015_consolidat.txt": "forma_la_data",
    # [17.5-F12] forma OUG 156/2024 de pe portal (DetaliiDocument/293109, adusă 30.11.2026): cu titlurile articolelor, deci art. LXIV se confruntă
    "oug_156_2024_forma_initiala.html": "forma_la_data",
    "oug_156_2024_forma_initiala.txt": "forma_la_data",
    "oug_8_2009_tichete_vacanta_consolidat.html": "consolidat_la_zi",
    "oug_8_2009_tichete_vacanta_consolidat.txt": "consolidat_la_zi",
    "ordin_mf_mmftss_1254_1188_2026_tichet_masa.html": "forma_la_data",   # act punctual (tichetul de masă 45 lei de la 01.10.2026)
    "ordin_mf_mmftss_1254_1188_2026_tichet_masa.txt": "forma_la_data",
    "oug_8_2026.html": "forma_la_data",         # act punctual (plafon TVA incasare + mijloc fix 2026-2027)
    "hg_2139_2004_catalog_clasificare_durate_mijloace_fixe.html": "forma_la_data",  # catalog durate amortizare
    "hg_295_2025_reges_online_registru_salariati.html": "forma_la_data",  # REGES-ONLINE
    "oug_70_2024_ro_etva_decont_precompletat.html": "forma_la_data",  # RO e-TVA decont precompletat
    "legea_448_2006_protectia_persoanelor_cu_handicap.html": "forma_la_data",  # cota 4% handicap (salarizare)
    "oug_89_2025.html": "forma_la_data",
    "legea_207_2015_consolidat.html": "consolidat_la_zi",  # Cod procedura fiscala (consolidat la zi, OUG 38/2026)
    "omf_1235_2023.pdf": "forma_la_data",
    "legea_82_1991_consolidat.html": "consolidat_la_zi",   # adusa 22.08.2026 (art. 20/22/28/36)
    "omfp_1802_2014_reglementari_consolidat.html": "consolidat_la_zi",  # criteriile de marime, in LEI
    "omfp_1802_2014_ordin_consolidat.html": "consolidat_la_zi",
    "omfp_2634_2015_anexa1_norme_generale.html": "consolidat_la_zi",
    "omfp_2634_2015_anexa2_norme_specifice.html": "consolidat_la_zi",
    "omfp_2634_2015_anexa3_modele.html": "consolidat_la_zi",           # indemnizatie deplasare interna 23 lei de la 01.04.2023
        # act punctual (facilitate salariu minim + plafon 2026)
    # R1 (10.10.2026): fișierele constantelor ancorate, intrate în registru —
    "legea_165_2018_consolidat.txt": "consolidat_la_zi",    # forma consolidată (ultima consolidare 01.12.2025); 450 lei n-are succesor
    "opanaf_2194_2025_d394.txt": "forma_la_data",           # ordinul ANAF publicat (PDF), aplicabil de la 01.08.2025 (art.III)
    "ordin_2736_2025__anexa_306268.html": "forma_la_data",  # anexa ordinului din 23.12.2025, documentul separat de pe portal
    "oug_24_2026_contributie_solidaritate.txt": "forma_la_data",  # forma din MO a OUG 24/2026 (portal 309088), act punctual
    # [26.10.2026, lotul 13] fișierele constantelor ancorate ale lotului, intrate în registru —
    "hg_1_2016_norme_cod_fiscal.html": "consolidat_la_zi",   # normele CF, forma consolidată (portal 307847, consolidare 31.03.2026); pragurile
                                                             # D318 400 / 50 euro (pct.73 alin.(13)-(14)) n-au succesor
    "legea_53_2003_codul_muncii.txt": "consolidat_la_zi",    # Codul muncii, forma consolidată (portal 309240, consolidare 27.04.2026); 8 ore pe
                                                             # zi la normă întreagă (art.112 alin.(1)) n-are succesor
}

SURSE = "anaf_surse"
fisiere_pe_disc = set(os.listdir(SURSE))

per_fisier = {}
for nume, intrari in COTE.items():
    for d, v, t in intrari:
        url = getattr(t, "url", None)
        ns = getattr(t, "nivel_sursa", None)
        if not (url and url.startswith(SURSE + "/")):
            continue
        fname = url.split("/", 1)[1]
        per_fisier.setdefault(fname, []).append({
            "cota": nume, "data_in": str(d), "valoare": str(v), "nivel_sursa": ns,
            "temei": "%s %s/%s art.%s" % (t.tip, t.nr or "", t.an or "", t.art or ""),
        })


# --- sursa + forma pentru intrarile NOI (adaugate azi). "fara ele corpusul minte" (cerut 13.08.2026) ---
import datetime as _dt, time as _time

# Marcaje OBLIGATORII: override explicit (sursa, forma, nota) - au prioritate peste detectie.
_FORMA_OVR = {
    "omfp_1802_2014.pdf": ("static.anaf.ro", "initiala",
        "forma initiala 2014; NU include Ordinul 1239/2021, 4291/2022, 5378/2023, OMF 52/2024; "
        "planul de conturi e INCOMPLET (lipsesc 467, 6053, 694, 794)"),
    "legea_273_2006_fin_publice_locale.pdf": ("static.anaf.ro", "consolidata", "consolidare 2018, nu la zi"),
    "oug_8_2009_acordarea_tichetelor_vacanta.html": ("legex.ro", "necunoscuta", "sursa legex.ro, neoficiala"),
}

_AZI0 = _time.mktime(_dt.date.today().timetuple())  # inceputul zilei curente


def _forma_html(cale):
    """Forma CITITA din eticheta fisierului just.ro (nu presupusa): 'Forma consolidata' / 'forma de baza'."""
    try:
        low = io.open(cale, encoding="utf-8", errors="replace").read().lower()
    except Exception:
        return "necunoscuta", False
    e_justro = "portal legislativ" in low
    if "forma consolidat" in low or "forma actualizat" in low:
        return "consolidata", e_justro
    if "forma de baza" in low or "forma de bază" in low:
        return "initiala", e_justro
    return "necunoscuta", e_justro


#: extensiile fisierelor pe care le scriem NOI in corpus (evidenta, generator, note, amprente) — n-au sursa si nici forma
FISIERE_PROPRII = (".json", ".py", ".md", ".sha256")


def _sursa_forma(fname):
    """(sursa, forma, nota) pentru intrarile NOI de azi; (None, None, None) altfel. Override > detectie."""
    if fname in _FORMA_OVR:
        return _FORMA_OVR[fname]
    # Fisierele de EVIDENTA ale corpusului (INDEX.json, PORTAL_IDS.json, PROVENIENTA.json, duk_instalat.json) sunt scrise de noi, nu
    # aduse de undeva: n-au sursa si nici forma. Regula „nou azi -> static.anaf.ro / initiala” le eticheta fals cand erau atinse azi
    # (vazut 10.10.2026: PORTAL_IDS.json -> „static.anaf.ro, initiala”). Corpusul nu are surse .json — un act vine ca html/pdf/txt.
    # [11.10.2026, R3] aceeasi clasa pentru tot ce scriem noi in corpus: generatorul insusi (`gen_index.py` purta „static.anaf.ro,
    # initiala”, fiindca fusese atins in ziua unei generari), notele `.md` si amprentele `.sha256`.
    if fname.lower().endswith(FISIERE_PROPRII):
        return None, None, None
    cale = os.path.join(SURSE, fname)
    try:
        nou = os.path.getmtime(cale) >= _AZI0
    except OSError:
        return None, None, None
    if not nou:
        return None, None, None          # doar intrarile noi primesc sursa/forma
    if fname.lower().endswith((".html", ".htm")):
        forma, e_justro = _forma_html(cale)
        if e_justro:
            return "legislatie.just.ro", forma, None
        # html de la ANAF (ex. coduri consolidate) sau alt static
        return "static.anaf.ro", ("consolidata" if "_consolidat" in fname or "cod_fiscal" in fname else forma), None
    # pdf/xsd fara sursa browser -> static.anaf.ro; forma de la publicare (initiala), exceptand consolidatele
    return "static.anaf.ro", ("consolidata" if "_consolidat" in fname else "initiala"), None



# A: fisiere cu text NEEXTRACTIBIL (formular XFA) - .txt-ul trunchiat a fost sters; INDEX o spune explicit.
_TEXT_FALSE = {
    "D112_XML_2026_0726_050826.pdf": "formular XFA neextractabil",
    "D311_XML_2021_290121.pdf": "formular XFA neextractabil",
}

fisiere = {}
for fname in sorted(fisiere_pe_disc):
    if fname in ("INDEX.json",):
        continue
    if fname.startswith("GRESIT_"):       # B: act gresit, in carantina - scos din INDEX (nu din disc)
        continue
    intr = sorted(per_fisier.get(fname, []), key=lambda x: (x["cota"], x["data_in"]))
    _srs, _frm, _nota = _sursa_forma(fname)
    _ent = {
        "exista": True,
        "tip_forma": TIP_FORMA.get(fname),
        "acopera": intr,
    }
    if _srs:
        _ent["sursa"] = _srs
    if _frm:
        _ent["forma"] = _frm
    if _nota:
        _ent["nota"] = _nota
    if fname in _TEXT_FALSE:
        _ent["text_extras"] = False
        _ent["motiv"] = _TEXT_FALSE[fname]
    fisiere[fname] = _ent

# fisiere citate in COTE dar lipsa pe disc (nu ar trebui sa existe dupa garda 1, dar il raportam)
citate_lipsa = sorted(set(per_fisier) - fisiere_pe_disc)

# Acte ABROGATE (fara fisier pe disc): marcaj explicit ca absenta NU e o gaura, ci un act inlocuit.
_ABROGATE = {
    "opanaf_394_2017_d390_anexa2_instructiuni.pdf": {"stare": "abrogat", "inlocuit_de": "opanaf_705_2020"},
    "hg_685_1999_norme_compensare_creante_datorii.html": {"stare": "abrogat", "inlocuit_de": "hg_773_2019",
        "nota": "abrogat de HG 773/2019 (in vigoare 01.01.2020); forma istorica adusa pt referinta - HG 773/2019 nu e in corpus"},
}
for _k, _v in _ABROGATE.items():
    fisiere.setdefault(_k, {}).update(_v)

manifest = {
    "_generat_de": "gen_index.py (Corpus 2)",
    "_nota": "Regenereaza cu: venv/bin/python gen_index.py. tip_forma e declarat manual in TIP_FORMA.",
    "fisiere": fisiere,
    "citate_dar_lipsa_pe_disc": citate_lipsa,
    "fisiere_fara_tip_forma_declarat": sorted(
        f for f, m in fisiere.items() if m["acopera"] and m["tip_forma"] is None),
}
io.open(os.path.join(SURSE, "INDEX.json"), "w", encoding="utf-8").write(
    json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=False) + "\n")
print("INDEX.json scris: %d fisiere-sursa mapate, %d cu cote legate" % (
    len(fisiere), sum(1 for m in fisiere.values() if m["acopera"])))
for f, m in fisiere.items():
    if m["acopera"]:
        print("  %-42s [%s] %d cote" % (f, m["tip_forma"], len(m["acopera"])))
