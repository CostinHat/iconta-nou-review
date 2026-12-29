"""17.5-Z28 · P1 (AC1070), P8 (AC1057), P14 (AC1069): proba pe paginile publice servite (8019). Cade pe E, trece pe candidat.
P1: Termenii numără organizația fără scop patrimonial ca firmă administrată și dau exemplul restituirii (10 firme, 1020 lei:
după 1 / 5 / 11 luni începute se restituie 920 / 520 / 0 lei). P8: acordul de prelucrare nu mai e «disponibil la cerere», se
încheie în aplicație. P14: ghidurile publicate nu folosesc limbaj de implementare."""
import html
import re
import unicodedata

import pytest
import requests

from conftest import BAZA


def _text(cale):
    r = requests.get(BAZA + cale, timeout=60)
    assert r.status_code == 200, (cale, r.status_code)
    h = re.sub(r"<(script|style)\b.*?</\1>", " ", r.text, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def _fara_diacritice(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(c))


def test_p1_termenii_numara_organizatia_fara_scop_patrimonial():
    t = _text("/public/termeni")
    i = t.find("Firmă administrată")
    assert i >= 0
    assert "organizație fără scop patrimonial" in t[i:i + 300], t[i:i + 300]


def test_p1_termenii_dau_exemplul_restituirii():
    t = _text("/public/termeni")
    i = t.find("Modalități de plată")
    j = t.find("920", i)
    assert i >= 0 and j > i, "exemplul restituirii lipsește din §11.6"
    bucata = t[i:i + 2500]
    assert all(x in bucata for x in ("1020", "920", "520")), bucata[:600]


def test_p8_acordul_de_prelucrare_se_incheie_in_aplicatie():
    t = _text("/public/termeni")
    i = t.find("persoană împuternicită")
    assert i >= 0
    bucata = t[i:i + 700]
    assert "disponibil la cerere" not in bucata and "în aplicație" in bucata, bucata


INTERZISE = (r"hardcod", r"la nivel de cod(?! fiscal)", r"la verificarea codului")


@pytest.mark.parametrize("slug", [
    "d205-rectificativa-corectez-dividendele-declarate", "aplica-taxare-inversa-comisioanele-platformelor", "aplica-taxare-inversa-facturile-meta",
    "calculeaza-cass-pfa-ul-venit-mare", "caut-facturile-anumit-furnizor-factura", "checklist-conformare-dividende-2026",
    "comanda-woocommerce-apare-iconta", "completeaza-codul-l-d390", "curier-pfa-norma-venit", "diferente-factura-d406-corectate",
])
def test_p14_ghidul_publicat_fara_limbaj_de_implementare(slug):
    t = _fara_diacritice(_text("/ghid/" + slug))
    gasite = [m for x in INTERZISE for m in [re.search(x, t)] if m]
    assert not gasite, (slug, t[max(0, gasite[0].start() - 80):gasite[0].end() + 80])
