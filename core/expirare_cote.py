# -*- coding: utf-8 -*-
"""RAPORT INTERN de VECHIME A CONFIRMARII (Modelul de temei 01.08, pct.2).

FOST job de expirare (pana la 01.08): semnala valori apropiate de un data_out INVENTAT
(EXPIRA_DUPA_LUNI, scos). Modelul de temei corectat: o lege spune de CAND intra in vigoare, nu pana
cand - data_out se DERIVA din succesor, iar valoarea CURENTA nu expira. Semnalul util nu e "expira"
(fals - legea n-a spus asta), ci "n-a mai fost confirmata la sursa de N luni" (verificat_la vechi).

ALERTA INTERNA catre dezvoltator (canalul observare.alerteaza), NU in interfata contabilului -
contabilul plateste tocmai ca sa nu urmareasca legislatia. Fereastra intre publicarea in MO si
actualizarea in aplicatie NU se poate inchide automat (nu exista API legislativ RO fiabil, masurat
31.07) - doar raportata: cand dezvoltatorul afla de o modificare, o aplica si actualizeaza verificat_la.

Rulabil: python3 -m core.expirare_cote. Rulat LUNAR din cron (ziua 1) - RAPORT, nu blocaj la calcul."""
import os

from core import observare
from core.common import ETICHETE_COTE, cote_neconfirmate, registru_complet

# Eticheta umana pentru fiecare cheie din COTE — tine de COTE, deci sta langa ea (`common.ETICHETE_COTE`, retest 08.10: si mesajul
# `PerioadaIndisponibila` o foloseste, fara sa traga dupa sine modulul asta). Acoperirea (ETICHETE == chei COTE) e pazita de test.
ETICHETE = ETICHETE_COTE


def _prag_luni():
    try:
        return max(1, int(os.environ.get("CONFIRMARE_COTE_PRAG_LUNI", "6")))
    except (ValueError, TypeError):
        return 6


def acoperire_lipsa():
    """(chei COTE FARA eticheta, etichete FARA cheie COTE). Gol = acoperire completa. Garda: raportul
    e util doar daca fiecare valoare are eticheta umana; o eticheta fara cheie (drift) = registrul s-a
    schimbat si nimeni n-a aliniat."""
    cote = registru_complet()   # R1: registrul întreg, cu constantele ancorate
    fara_eticheta = sorted(n for n in cote if n not in ETICHETE)
    eticheta_straina = sorted(n for n in ETICHETE if n not in cote)
    return fara_eticheta, eticheta_straina


#: [17.5-Z4, AC878] pragul calculat, pe proces, cu cheia = intrările de care depinde: referința temeiului (actul, articolul, alineatul,
#: documentul citat) și starea documentului în care se citește articolul (calea, mărimea, momentul ultimei scrieri). Același temei pe
#: același document nu mai reconstruiește graful; un document schimbat ori altă referință se recalculează. Fără memorare în teste.
_PRAGURI = {}


def _cheie_prag(temei):
    import os
    from core import scan_pereche_act_articol as _S
    doc = _S.document_tinta(temei)
    try:
        st = os.stat(doc) if doc else None
        stare = (st.st_size, st.st_mtime_ns) if st else None
    except OSError:
        stare = None
    return (tuple(getattr(temei, k, None) for k in ("tip", "nr", "an", "art", "alin", "url")), doc, stare)


def _prag_pentru(_nume, temei):
    """Pragul de reverificare al unei valori, din categoria calculata a articolului ei.

    `None` inseamna *nu se poate calcula* — si atunci `cote_neconfirmate` pastreaza pragul global,
    fara ca valoarea sa iasa din monitorizare. Importul e LOCAL, nu la nivel de modul: `reverificare`
    citeste corpusul si `dependenti_act`, iar un import de sus l-ar trage in fiecare pornire a
    aplicatiei pentru un job care ruleaza o data pe luna.
    [17.5-Z4, AC878] Memorat pe proces (`_PRAGURI`), invalidat de schimbarea referinței ori a documentului (`_cheie_prag`).
    """
    try:
        cheie = _cheie_prag(temei)
    except Exception:
        cheie = None
    if cheie is not None and cheie in _PRAGURI:
        return _PRAGURI[cheie]
    try:
        from core.reverificare import categorie
        prag = categorie(temei)["prag_luni"]
    except Exception:
        # Un instrument de clasificare care crapa NU are voie sa opreasca raportul de vechime.
        # Cade pe pragul global, si asta se vede in `prag_sursa`.
        return None
    if cheie is not None:
        _PRAGURI[cheie] = prag
    return prag


def _mesaj(x):
    et = ETICHETE.get(x["nume"], x["nume"].replace("_", " "))
    if x["verificat_la"] is None:
        vech = "NU are data de confirmare la sursă (verificat_la lipsă)"
    else:
        vech = ("confirmată ultima dată la %s (acum ~%d luni)"
                % (x["verificat_la"].isoformat(), x["luni_de_la_confirmare"]))
    vech += " · prag %d luni (%s)" % (x.get("prag_luni", 0), x.get("prag_sursa", "global"))
    return ("%s (%s, %s, în vigoare din %s) %s. Verifică în Monitorul Oficial dacă a apărut un act "   # [317, lotul 12] cu diacritice
            "normativ nou; dacă valoarea e neschimbată, actualizează verificat_la în core/common.py; "
            "dacă s-a schimbat, adaugă valoarea nouă (data_out se derivă automat)."
            % (et, x["valoare"], x["temei"], x["din"].isoformat(), vech))


def ruleaza(prag_luni=None, la_data=None, alerteaza=None):
    prag = prag_luni if prag_luni is not None else _prag_luni()
    _alerteaza = alerteaza or observare.alerteaza
    # PRAG PER ARTICOL (R109). `prag` ramane PODEAUA: o valoare nu poate primi un prag mai LARG
    # decat cel global — vezi `cote_neconfirmate`. Masurat inainte de a lega: 0 -> 3 alerte, toate
    # din clasa VOLATIL/DEPUS (dividende, micro, impozit pe venit), zero mai larg.
    care = cote_neconfirmate(prag, la_data=la_data, prag_pentru=_prag_pentru)
    if not care:
        print("toate valorile fiscale au fost confirmate in pragul lor (podea globala %d luni)" % prag)
        return {"prag_luni": prag, "neconfirmate": 0, "alerte_trimise": 0}
    # O SINGURA alerta pe rulare, toate valorile grupate (un paragraf fiecare, in ordinea vechimii).
    corp = (chr(10) + chr(10)).join(_mesaj(x) for x in care)
    n = len(care)
    subiect = ("O valoare fiscală n-a mai fost confirmată în pragul ei" if n == 1
               else "%d valori fiscale n-au mai fost confirmate în pragul lor" % n)
    cheie = "confirmare_cote:" + ",".join(
        "%s@%s" % (x["nume"], x["verificat_la"].isoformat() if x["verificat_la"] else "nicicand") for x in care)
    print(corp)
    trimise = 1 if _alerteaza(cheie, subiect, corp) else 0
    return {"prag_luni": prag, "neconfirmate": n, "alerte_trimise": trimise}


if __name__ == "__main__":
    import json, datetime
    from core import cron
    cron.ruleaza("expirare_cote",
                 lambda: print("%s expirare_cote: %s" % (
                     datetime.datetime.now().isoformat(timespec="seconds"), json.dumps(ruleaza()))))
