# -*- coding: utf-8 -*-
"""GARD — „până la pilot nu intră funcții noi, doar reparații” (comanda Costin 11.2 pct.5, verbatim în DECIZII „Comanda 11.2”).

Verbatim: *„Regulă permanentă, scrisă în DECIZII: până la pilot nu intră funcții noi, doar reparații. Pilotul pornește când o lună completă
de contabil merge cap-coadă pe o firmă fără deficiențe grave: facturi, bancă, casă, stoc, salarii, închidere, D300, D394, D112, D100,
balanță.”*

CE MĂSOARĂ (un clichet, față de starea de la închiderea lotului 11, scrisă în `scripts/rute_inainte_de_pilot.txt`):
  (1) rutele HTTP ale aplicației: decoratorii `@app.get/post/put/delete/patch/...` din `main.py` (singurul loc cu rute — `APIRouter` nu
      există în aplicație; orice `include_router` / `api_route` / `add_api_route` cu altă țintă decât adresele retrase 410 e refuzat);
  (2) funcționalitățile din `FUNCTIONALITATI.csv`: mulțimea ID-urilor ȘI mulțimea celor „în aplicație” (starea începe cu LIVE / PARTIAL /
      API / INTERN) — o funcționalitate trecută din PLANIFICAT / AMANAT / RESPINS în LIVE e tot o funcție nouă.
O rută / un ID / o trecere în LIVE care nu e în referință pică poarta. EXCEPȚIA (o reparație poate cere o rută): o intrare în
`EXCEPTII` de mai jos, cu numărul deficienței pe care o repară — numărul trebuie să existe în `DEFICIENTE.md`.

Referința e exactă în ambele sensuri: o rută scoasă (reparație care elimină un drum dublu, ex. formularul manual al lui 429) se scoate și
din referință, altfel referința ar acoperi o rută care nu mai există. Amprenta referinței (`AMPRENTA_REFERINTA`) stă aici, în gardă: o
referință rescrisă fără să se schimbe și garda e prinsă; rescrierea ei e un act vizibil în diff (permis o dată, la închiderea lotului
11 — `python core/test_fara_functii_noi.py --scrie-referinta`).

LIMITĂ DECLARATĂ: garda vede o funcție nouă numai prin rută sau prin registru. O funcție nouă strecurată într-o rută existentă (un
parametru nou, un ecran nou peste API-ul vechi) nu se vede mecanic — rămâne disciplina regulii.

CRITERIILE PILOTULUI stau ca date în `PILOT_CRITERII.md` (cele 11 domenii, fiecare cu starea lui); garda de aici le păzește forma.
"""
# [17.5-T] actualizat la AC921 (scripts/poarta_nucleu.txt: modulul intră în nucleul porții, 17.5-U758 P3; scos din scripts/poarta_sare.txt);
# testele de mai jos sunt neschimbate. Comentariul pune fișierul în diff-ul lotului: clasificatorul porții (scripts/poarta_clasifica.py)
# trece altfel testele unui modul nou intrat în nucleu drept «test nou în afara diff-ului lotului» (C518).
import ast
import csv
import hashlib
import io
import os
import re
import sys

_RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERINTA = os.path.join(_RAD, "scripts", "rute_inainte_de_pilot.txt")
CRITERII = os.path.join(_RAD, "PILOT_CRITERII.md")
METODE = ("get", "post", "put", "delete", "patch", "head", "options", "api_route", "websocket")
STARI_IN_APLICATIE = ("LIVE", "PARTIAL", "API", "INTERN")
#: [11.2 pct.5] excepția: {"METODĂ /cale" sau "F<id>" sau "LIVE F<id>": "<nr deficiență>"} — reparația care cere ruta / funcționalitatea
EXCEPTII = {
    # [17.5-L22, AC757 = 808 (C351)] rutele intrate fără excepție înaintea lui E fb860fd4 (garda era roșie pe E): câte o cheie, cu lotul care a introdus-o;
    # referința (scripts/rute_inainte_de_pilot.txt) și amprenta ei rămân neschimbate.
    # 17.5-S3 (af12708b, AC370): ieșirea din cont care revocă sesiunea pe server
    "POST /auth/iesire": "808",
    # 17.5-K1 (8737c8a5, sesizările 3575–3578 / AC500–AC530): conturile bancare ale firmei, corecția TVA pe factură, validarea ciornelor din jurnal,
    # paginile bonurilor, corecția liniei de extras, acoperirea sesizării și vectorul fiscal pe perioade
    "GET /tenants/{tenant_id}/banca/conturi": "808", "POST /tenants/{tenant_id}/banca/conturi": "808",
    "POST /tenants/{tenant_id}/banca/reconciliere/{linie_id}/corecteaza": "808",
    "POST /tenants/{tenant_id}/bonuri/pagini": "808",
    "POST /tenants/{tenant_id}/facturi/{factura_id}/corectie-tva": "808",
    "POST /tenants/{tenant_id}/jurnal/valideaza-ciorne": "808",
    "POST /raportari/{rid}/acopera": "808",
    "GET /tenants/{tenant_id}/vector/perioade": "808", "POST /tenants/{tenant_id}/vector/perioade": "808",
    "POST /tenants/{tenant_id}/vector/perioade/anaf": "808", "POST /tenants/{tenant_id}/vector/perioade/citeste": "808",
    "DELETE /tenants/{tenant_id}/vector/perioade/{perioada_id}": "808",
    # 17.5-S83 (1927ca08, AC411 / AC414): factorul al doilea al contului și starea alertei de e-mail din Panou Admin
    "POST /securitate/factor": "808", "GET /admin/incident-email": "808",
    # [17.5-L2 / 17.5-L22, AC456 / AC457 = 806] jurnalul acțiunilor cerut de Costin (decizia din 08.12.2026, contractul J1): vederile pe firmă /
    # document și pe cabinet, PDF-ul selecției și codul permanent al operatorului din Setări cont (citiri; scrierea trece prin tranzacția acțiunii)
    "GET /tenants/{tenant_id}/jurnal-actiuni": "806", "GET /tenants/{tenant_id}/jurnal-actiuni/pdf": "806",
    "GET /jurnal-actiuni": "806", "GET /jurnal-actiuni/pdf": "806", "GET /cod-operator": "806",
    # [17.5-L2 / 17.5-L22, AC503 = 807, sesizarea 3576] contul propus pe linia facturii primite de mână (citire; aceeași regulă ca la factura electronică)
    "GET /tenants/{tenant_id}/facturi-primite/cont-propus": "807",
    # [656 / AC312] Sumele D216 arătate în formular vin din calculul fiscal al generatorului.
    "POST /declaratii/d216/previzualizare": "656",
    # [lotul 12] funcții CERUTE explicit de Costin (comanda 12.1 pct.8: „461 lista de parteneri și 477 introducerea manuală a facturilor
    # primite sunt cerute”) și ruta reparației 495 (ciorna facturii pe server, ca să se regăsească pe alt calculator)
    "GET /tenants/{tenant_id}/parteneri-firma": "461",
    "GET /tenants/{tenant_id}/parteneri-firma/fisa": "461",
    "POST /tenants/{tenant_id}/facturi-primite/manual": "477",
    # [17.5-J, AC109 = 803] baza de calcul a certificatului CM propusă din statele de plată (citire; tranzacția o deține use-case-ul)
    "GET /tenants/{tenant_id}/salariati/{salariat_id}/baza-cm": "803",
    # [17.5-F12, AC238.b = 804] rândurile F269–F286 documentează 18 ferestre existente (semnul «?» pe titlu), fără rute și fără funcții noi:
    # cheile «F<id>» și «LIVE F<id>», exact cele din anexa arhitectului (anexa_ajutor_17_5_F12.json, «exceptii_garda»)
    "F269": "804", "LIVE F269": "804",
    "F270": "804", "LIVE F270": "804",
    "F271": "804", "LIVE F271": "804",
    "F272": "804", "LIVE F272": "804",
    "F273": "804", "LIVE F273": "804",
    "F274": "804", "LIVE F274": "804",
    "F275": "804", "LIVE F275": "804",
    "F276": "804", "LIVE F276": "804",
    "F277": "804", "LIVE F277": "804",
    "F278": "804", "LIVE F278": "804",
    "F279": "804", "LIVE F279": "804",
    "F280": "804", "LIVE F280": "804",
    "F281": "804", "LIVE F281": "804",
    "F282": "804", "LIVE F282": "804",
    "F283": "804", "LIVE F283": "804",
    "F284": "804", "LIVE F284": "804",
    "F285": "804", "LIVE F285": "804",
    "F286": "804", "LIVE F286": "804",
    # [17.5-F153, C267 = 805] rândurile F287–F291 documentează ajutorul ferestrelor existente (texte aprobate, anexa_ajutor_17_5_F15.json),
    # fără rute și fără funcții noi: cheile «F<id>» și «LIVE F<id>»
    "F287": "805", "LIVE F287": "805",
    "F288": "805", "LIVE F288": "805",
    "F289": "805", "LIVE F289": "805",
    "F290": "805", "LIVE F290": "805",
    "F291": "805", "LIVE F291": "805",
    "GET /tenants/{tenant_id}/ciorne-formular/{formular}": "495",
    # [17.5-Z14, AC888 = 809] rutele intrate fără excepție înaintea lui E 23f9f2d2 (garda era roșie pe E): câte o cheie, cu lotul care a introdus-o;
    # referința și amprenta ei rămân neschimbate. 17.5-A4 (64055da1, AC656): politica de confidențialitate publică.
    "GET /public/confidentialitate": "809",
    # 17.5-K54 (9d3a2a00, AC713 / inventarul meniului): scoaterea unui bon din lucru
    "POST /tenants/{tenant_id}/bonuri/{bon_id}/scoate": "809",
    # 17.5-K60 (c47edde0, AC831–AC838, AC856, AC841–AC843, AC858, AC866): balanța pe parteneri, reatribuirea contului bancar, stornarea notei
    # din registru (citirea, confirmarea și scrierea) și ultimul contract al salariatului
    "GET /tenants/{tenant_id}/balanta-parteneri": "809",
    "GET /tenants/{tenant_id}/banca/conturi/{cont_id}/reatribuire": "809",
    "POST /tenants/{tenant_id}/banca/conturi/{cont_id}/reatribuie": "809",
    "GET /tenants/{tenant_id}/jurnal/{nota_id}/storno": "809",
    "POST /tenants/{tenant_id}/jurnal/{nota_id}/confirma-storno": "809",
    "POST /tenants/{tenant_id}/jurnal/{nota_id}/storneaza": "809",
    "GET /tenants/{tenant_id}/salariati-ultimul-contract": "809",
    # [17.5-Z14, AC378 = 810] cardul «Audit» al firmei: ID nou LIVE (F292) și rutele lui nominale
    "F292": "810", "LIVE F292": "810",
    "GET /tenants/{tenant_id}/audit": "810",
    "PUT /tenants/{tenant_id}/audit/fise/{exercitiu}": "810",
    "POST /tenants/{tenant_id}/audit/cereri": "810",
    "POST /tenants/{tenant_id}/audit/cereri/{cerere_id}/stare": "810",
    "GET /tenants/{tenant_id}/audit/dosar": "810",
    # [17.5-Z14, AC613 = 811] D406 Active anual din selectorul de declarații: F036 trece în LIVE după recepția integrală
    "POST /tenants/{tenant_id}/d406/active-anual": "811",   # F036 e deja «live» în referință (scripts/rute_inainte_de_pilot.txt)
    # [17.5-Z14, AC614 = 812] D406 Stocuri la cererea ANAF din selectorul de declarații: F037 trece în LIVE după recepția integrală
    "POST /tenants/{tenant_id}/d406/stocuri-cerere": "812",   # F037 e deja «live» în referință
    # [17.5-Z4, AC871 = 814] corectarea în loc a ciornei registrului de încasări și plăți (același rând, aceeași legătură cu sursa)
    "PUT /tenants/{tenant_id}/rip/operatiuni/{op_id}": "814",
    # [17.5-Z4, AC875 = 815] închiderea și redeschiderea registrului de încasări și plăți pe lună (public.rip_inchideri)
    "GET /tenants/{tenant_id}/rip/inchideri": "815",
    "POST /tenants/{tenant_id}/rip/inchide": "815",
    "POST /tenants/{tenant_id}/rip/redeschide": "815",
    "POST /tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id}/aviz": "816",
    # [17.5-Z14, AC857 = 813] entitatea fără scop patrimonial: activitatea liniei de cheltuieli din Registrul jurnal
    "POST /tenants/{tenant_id}/jurnal/linii/{linie_id}/activitate": "813",
    "PUT /tenants/{tenant_id}/ciorne-formular/{formular}": "495",
    "DELETE /tenants/{tenant_id}/ciorne-formular/{formular}": "495",
    # [lotul 12, C139] raportul Z importat greșit (ciornă) n-avea niciun drum de ștergere: jurnalul trimite nota Z-ului la ecranul Raport Z
    "DELETE /tenants/{tenant_id}/horeca/raport-z/{nota_id}": "C139",
    # [lotul 14, C206 = 688] închiderea lunii propune nota de regularizare a TVA (4427 = 4426 + 4423/4424): fără ea luna se bloca cu TVA-ul neînchis
    "POST /tenants/{tenant_id}/inchidere/regularizare-tva": "C206",
    # [lotul 14.3, 715.1] alerta de acces nu mai ghicește cabinetul de test după nume: superadminul îl marchează în Panou Admin
    "POST /admin/cabinete/{firm_id}/de-test": "715.1",
    # [lotul 13, 681] căutarea globală din antet — decizia Costin 25.10.2026 (comanda 13.1): „parte din pilot, excepție de la «fără funcții
    # noi»”
    "GET /eu/cautare": "681",
    # [lotul 13, zona fact] rutele reparațiilor comenzii 13.1: ștergerea fișei de furnizor fără documente (640), completarea notificării
    # e-Transport din factură / NIR (534), emiterea ciornei lunii din șablonul recurent (680)
    "DELETE /tenants/{tenant_id}/furnizori/{furnizor_id}": "640",
    "GET /tenants/{tenant_id}/etransport/din-document": "534",
    "POST /tenants/{tenant_id}/facturi-recurente/{sid}/emite": "680",
    # [lotul 13, reparațiile finale] rutele reparațiilor comenzii 13.1, fiecare cu deficiența ei: lista anunțurilor trimise și retragerea
    # unei trimiteri (646 c), retragerea invitației (646 e), starea pașilor de preluare ai firmei (662 — „Începe / Continuă preluarea”),
    # listele din care formularele Operațiunilor aleg ce aplicația știe deja (511 facturile neîncasate, 524 facturile în valută)
    "GET /admin/anunturi": "646",
    "POST /admin/anunturi/{lot}/retrage": "646",
    "POST /admin/invitatii/{invitatie_id}/retrage": "646",
    "GET /migrare/firma/{tenant_id}": "662",
    "GET /tenants/{tenant_id}/operatiuni-date": "524",
    # [lotul 13, 536] centrul de cost pe salariați, mijloace fixe și (decizia Costin 26.10.2026, varianta (a)) articolele de stoc —
    # comanda 13.1 la 536: „Centrul se poate pune pe liniile facturilor, NIR-urilor, salariilor și pe mijloacele fixe”
    "PUT /tenants/{tenant_id}/centre-cost/alocari": "536",
    # [17.5-F5, decizia Costin 26.11.2026: funcțiile 501 și 502 se implementează în F5] hotărârea de distribuire a dividendelor (Word / PDF)
    # și consultanța fiscală a firmei (M1–M5); ambele numai citesc
    "POST /tenants/{tenant_id}/hotarare-dividende/{fel}": "501",
    "GET /tenants/{tenant_id}/consultanta-fiscala": "502",
    # [17.5-F6, Cabinet 1–5 ale funcției 502, pct.16 al comenzii F5] secțiunea «Consultanță» a paginii cabinetului: cardurile 501 și 502 cu lista
    # firmelor, din rezumatele pe firmă; numai citește
    "GET /cabinet/consultanta": "502",
    # [17.5-F6, C243] ruta lotului 17.5-Q12 (operațiunea N a facturii), intrată fără excepție: garda era roșie pe baza C9
    "POST /tenants/{tenant_id}/facturi/{factura_id}/operatiune-n": "C243",
    # [lotul 13, 681] rândul din registru al căutării funcțiilor (ruta GET /eu/cautare are deja excepția 681)
    # [17.5-Z19] reparațiile lotului: avansul de ales pe factură, corecția facturii contate pe 419, raportarea TVA confirmată, repartizarea profitului
    "GET /tenants/{tenant_id}/avansuri-disponibile": "AC918",
    "POST /control-fiscal/{tenant_id}/reclasificari/{nota_id}": "AC967",
    "POST /tenants/{tenant_id}/d300-report": "AC964",
    "POST /tenants/{tenant_id}/repartizare-an/{fel}": "AC975",
    # [17.5-Z20, AC1002] emiterea din portal pe rutele clientului, în locul celor de cabinet refuzate cu 403
    "POST /portal/{tenant_id}/facturi/cota-linie": "AC1002", "POST /portal/{tenant_id}/facturi/previzualizare-lei": "AC1002",
    "POST /portal/{tenant_id}/facturi/emite": "AC1002",
    "GET /portal/{tenant_id}/ciorne-formular/factura": "AC1002.1",
    "PUT /portal/{tenant_id}/ciorne-formular/factura": "AC1002.1",
    "DELETE /portal/{tenant_id}/ciorne-formular/factura": "AC1002.1",
    # [17.5-Z5, AC928 / AC912] raportul consumului AI și completarea partenerului din evidența firmei
    "GET /consum-ai": "AC928", "GET /tenants/{tenant_id}/partener-din-evidenta": "AC912",
    # [17.5-Z21, AC864.1] contul de consum al articolului existent, ales de contabil
    "POST /tenants/{tenant_id}/stocuri/articole/{articol_id}/cont-cheltuiala": "AC864.1",
    # [17.5-T] actualizat la decizia arhitectului E din 28.12.2026 (comanda 17.5-Z28, P8): acordul de prelucrare încheiat în aplicație
    "GET /cabinet/dpa": "AC1057", "POST /cabinet/dpa/accepta": "AC1057", "GET /cabinet/dpa/pdf": "AC1057", "GET /admin/dpa/{cabinet_id}/pdf": "AC1057",
    # [17.5-Z25] facturarea cabinetelor, gratuitatea și tariful, fișa cabinetului și vederea de suport, D392, starea reală a declarațiilor speciale
    "GET /admin/facturare": "AC1031",
    "POST /admin/facturare/{fid}/emite": "AC1031",
    "POST /admin/facturare/{fid}/refa": "AC1031",
    "POST /admin/facturare/{fid}/retrimite": "AC1031",
    "POST /admin/facturare/{fid}/amana": "AC1031",
    "POST /admin/facturare/plati/{pid}": "AC1031",
    "POST /admin/cabinete/{firm_id}/cere-date-facturare": "AC1031",
    "GET /cabinet/abonament": "AC1031",
    "GET /cabinet/abonament/anaf": "AC1031",
    "GET /cabinet/abonament/facturi/{fid}/pdf": "AC1031",
    "POST /cabinet/abonament/date": "AC1031",
    "GET /cabinet/contor-ai": "AC1031",
    "GET /admin/cabinete/{firm_id}/gratuitate": "AC1048",
    # [17.5-Z6, AC927] asistentul AI al cabinetului — funcție nouă, excepția hotărâtă de Costin (19.12.2026) de la «fără funcții noi până la pilot»
    "GET /cabinet/asistent-ai": "AC927", "POST /cabinet/asistent-ai": "AC927",
    "POST /cabinet/asistent-ai/opreste": "AC927", "POST /cabinet/asistent-ai/reactiveaza": "AC927",
    "POST /cabinet/asistent-ai/firme/{tenant_id}": "AC927", "DELETE /cabinet/asistent-ai/firme/{tenant_id}": "AC927",
    "POST /cabinet/asistent-ai/firme/{tenant_id}/acord": "AC927", "DELETE /cabinet/asistent-ai/firme/{tenant_id}/acord": "AC927",
    "PUT /cabinet/asistent-ai/firme/{tenant_id}/plafon": "AC927", "POST /cabinet/asistent-ai/firme/{tenant_id}/cere": "AC927",
    "GET /tenants/{tenant_id}/asistent-ai/la-om": "AC927", "POST /tenants/{tenant_id}/asistent-ai/la-om/{lucrare_id}/rezolva": "AC927",
    "POST /admin/asistent-ai/comutator": "AC927",
    "POST /admin/cabinete/{firm_id}/gratuitate": "AC1048",
    "POST /admin/cabinete/{firm_id}/gratuitate/{gid}/retrage": "AC1048",
    "POST /admin/cabinete/{firm_id}/tarif": "AC1048",
    "GET /admin/anaf": "AC1034",
    "GET /admin/cabinete/{firm_id}/fisa": "AC1034",
    "POST /admin/cabinete/{firm_id}/note": "AC1034",
    "POST /admin/cabinete/{firm_id}/utilizatori/{uid}/resetare": "AC1034",
    "POST /admin/cabinete/{firm_id}/suport": "AC1034",
    "POST /admin/cabinete/{firm_id}/suport/deschide": "AC1034",
    "POST /admin/cabinete/{firm_id}/suport/inchide": "AC1034",
    "GET /cabinet/suport": "AC1034",
    "POST /cabinet/suport/{aid}": "AC1034",
    "F293": "AC1043",
    "LIVE F293": "AC1043",
    "LIVE F218": "AC1040",
    "LIVE F219": "AC1040",
    "LIVE F220": "AC1040",
    "LIVE F226": "AC1040",
    "LIVE F229": "AC1040",
    "LIVE F231": "AC1040",
    "LIVE F235": "AC1040",
    "LIVE F236": "AC1040",
    "LIVE F237": "AC1040",
    "LIVE F239": "AC1040",
    "LIVE F240": "AC1040",
    "LIVE F241": "AC1040",
    "LIVE F243": "AC1040",
    "LIVE F244": "AC1040",
    "LIVE F245": "AC1040",
    "F268": "681",
    "LIVE F268": "681",
}
#: sha256 al conținutului referinței (fără liniile de comentariu); se schimbă numai împreună cu referința (vezi docstring)
#: [26.10.2026, lotul 13] referința s-a schimbat numai prin scoaterea din [live] a celor cinci formulare înlocuite de Declarația unică
#: (660: F214, F215, F221, F222, F227, trecute în RESPINS) — exactă în ambele sensuri; amprenta veche: 4b107c8b…
#: [24.11.2026, lotul 17.5-R, R1] referința s-a schimbat numai prin scoaterea din [functionalitati] a celor 21 de ID-uri mutate în
#: FUNCTIONALITATI_ARHIVA.csv (motivul fiecăruia în antetul referinței); [rute] și [live] neschimbate; amprenta veche: 5d5b9b7a…
#: [28.12.2026, 17.5-Z25] numai scoateri: vezi antetul referinței; amprenta veche: af105088…
AMPRENTA_REFERINTA = "aeda03a65cfa7e7f46bbbf293bd5184e8813d938697990917a3b002dde7eb194"
DOMENII_PILOT = ("facturi", "bancă", "casă", "stoc", "salarii", "închidere", "D300", "D394", "D112", "D100", "balanță")
STARI_PILOT = ("neprobat", "în probă", "probat")


def rute(src):
    """PURĂ. ({"METODĂ /cale"}, [probleme]) — rutele decorate pe `app` + apelurile care ar adăuga rute pe alt drum."""
    out, rele = set(), []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name)
                        and d.func.value.id == "app" and d.func.attr in METODE):
                    if d.args and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str):
                        out.add("%s %s" % (d.func.attr.upper(), d.args[0].value))
                    else:
                        rele.append("ruta funcției %s (linia %d) nu are calea scrisă literal" % (n.name, n.lineno))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            a = n.func.attr
            if a in ("include_router", "add_route", "add_websocket_route"):
                rele.append("linia %d: %s — rutele se declară numai cu decoratori pe `app`" % (n.lineno, a))
            elif a == "add_api_route":
                h = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "endpoint"), None)
                if not (isinstance(h, ast.Name) and h.id == "_adresa_retrasa"):
                    rele.append("linia %d: add_api_route cu altă țintă decât adresele retrase (410)" % n.lineno)
            elif a == "mount" and isinstance(n.func.value, ast.Name) and n.func.value.id == "app":
                if not (n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "/static"):
                    rele.append("linia %d: app.mount nou" % n.lineno)
    return out, rele


def functionalitati(text):
    """PURĂ. ({ID}, {ID în aplicație}) din textul lui FUNCTIONALITATI.csv."""
    toate, active = set(), set()
    for r in csv.DictReader(io.StringIO(text)):
        i = (r.get("ID") or "").strip()
        if not i:
            continue
        toate.add(i)
        if (r.get("Stare") or "").strip().upper().startswith(STARI_IN_APLICATIE):
            active.add(i)
    return toate, active


def _citeste(cale):
    return io.open(cale, encoding="utf-8").read()


def masoara():
    """Starea de acum: {"rute": {...}, "functionalitati": {...}, "live": {...}}, plus problemele de drum."""
    r, rele = rute(_citeste(os.path.join(_RAD, "main.py")))
    f, a = functionalitati(_citeste(os.path.join(_RAD, "FUNCTIONALITATI.csv")))
    return {"rute": r, "functionalitati": f, "live": a}, rele


def citeste_referinta(text):
    """PURĂ. {secțiune: {linii}} + amprenta conținutului (fără comentarii)."""
    sec, cur, util = {}, None, []
    for ln in text.splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        util.append(ln)
        m = re.match(r"^\[(\w+)\]$", ln)
        if m:
            cur = sec.setdefault(m.group(1), set())
        elif cur is not None:
            cur.add(ln.strip())
    return sec, hashlib.sha256("\n".join(util).encode("utf-8")).hexdigest()


def text_referinta(stare):
    cap = ("# Referința gărzii core/test_fara_functii_noi.py (comanda Costin 11.2 pct.5: „până la pilot nu intră funcții noi, doar reparații”).\n"
           "# Starea de la închiderea lotului 11: rutele din main.py, ID-urile din FUNCTIONALITATI.csv și cele „în aplicație” (LIVE / PARTIAL /\n"
           "# API / INTERN). Nu se editează de mână: o rută nouă intră numai prin EXCEPTII (cu numărul deficienței), în gardă.\n"
           "# %d rute, %d funcționalități, %d în aplicație.\n" % (len(stare["rute"]), len(stare["functionalitati"]), len(stare["live"])))
    corp = []
    for s in ("rute", "functionalitati", "live"):
        corp.append("[%s]" % s)
        corp.extend(sorted(stare[s]))
    return cap + "\n".join(corp) + "\n"


def abateri(stare, ref, exceptii, numere):
    """PURĂ. Lista abaterilor stării de acum față de referință, cu excepțiile (care trebuie să numească o deficiență din registru)."""
    rele = []
    for k, nr in exceptii.items():
        # [17.5-Z20] poziția din registrul unic (AC…) e o referință la fel de bună: rândul din DEFICIENTE se scrie abia la registrele lotului
        if str(nr) not in numere and not re.fullmatch(r"AC\d+(\.\d+)?", str(nr)):
            rele.append("excepția %s numește deficiența %s, care nu e în DEFICIENTE.md" % (k, nr))
    for s, ce, cheie in (("rute", "rută nouă", "%s"), ("functionalitati", "funcționalitate nouă", "%s"),
                         ("live", "funcționalitate trecută în aplicație", "LIVE %s")):
        acum, inainte = stare[s], ref.get(s, set())
        for x in sorted(acum - inainte):
            if (cheie % x) not in exceptii:
                rele.append("%s: %s — până la pilot nu intră funcții noi, doar reparații (comanda 11.2 pct.5); dacă repară o deficiență, "
                            "adaug-o în EXCEPTII din core/test_fara_functii_noi.py cu numărul ei" % (ce, x))
        for x in sorted(inainte - acum):
            rele.append("%s: %s nu mai există — scoate-o și din scripts/rute_inainte_de_pilot.txt (referința e exactă)" % (s, x))
        for k in exceptii:
            x = k[5:] if k.startswith("LIVE ") else k
            if s == ("live" if k.startswith("LIVE ") else ("rute" if " /" in k else "functionalitati")):
                if x in inainte:
                    rele.append("excepția %s e deja în referință — scoate-o din EXCEPTII" % k)
                elif x not in acum:
                    rele.append("excepția %s nu mai corespunde nimic în aplicație — scoate-o din EXCEPTII" % k)
    return rele


def _numere_deficiente():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from test_deficiente import randuri
    return {r["nr"] for r in randuri()}


def test_nicio_functie_noua_pana_la_pilot():
    """Comanda 11.2 pct.5. MUTAȚIE: o rută nouă în main.py fără deficiență în EXCEPTII -> pică."""
    stare, drum = masoara()
    ref, amp = citeste_referinta(_citeste(REFERINTA))
    assert amp == AMPRENTA_REFERINTA, ("scripts/rute_inainte_de_pilot.txt a fost rescrisă (amprenta %s, garda știe %s): referința se "
                                       "schimbă numai odată cu garda" % (amp, AMPRENTA_REFERINTA))
    rele = drum + abateri(stare, ref, EXCEPTII, _numere_deficiente())
    assert not rele, "\n".join(rele)


def test_garda_functiilor_noi_nu_e_vida():
    """Anti-vacuu: pică pe un fragment sintetic rău (rută nouă, ID nou, trecere în LIVE, drum ocolit), trece pe unul bun."""
    src = ('@app.get("/a")\ndef a(): pass\n@app.post("/tenants/{t}/b")\ndef b(): pass\n'
           'for c in ADRESE_RETRASE:\n    app.add_api_route(c, _adresa_retrasa, methods=["GET"])\n')
    r, drum = rute(src)
    assert r == {"GET /a", "POST /tenants/{t}/b"} and drum == []
    csvt = "Functionalitate,ID,Stare\nx,F001,LIVE\ny,F002,PLANIFICAT\n"
    f, a = functionalitati(csvt)
    assert (f, a) == ({"F001", "F002"}, {"F001"})
    ref = {"rute": set(r), "functionalitati": set(f), "live": set(a)}
    numere = {"451"}
    assert abateri({"rute": r, "functionalitati": f, "live": a}, ref, {}, numere) == []
    rau = rute(src + '@app.delete("/c")\ndef c(): pass\n')[0]
    assert abateri({"rute": rau, "functionalitati": f, "live": a}, ref, {}, numere), "rută nouă trecută"
    assert abateri({"rute": rau, "functionalitati": f, "live": a}, ref, {"DELETE /c": "451"}, numere) == [], "excepția cu deficiență"
    assert abateri({"rute": rau, "functionalitati": f, "live": a}, ref, {"DELETE /c": "999"}, numere), "excepție fără deficiență"
    assert abateri({"rute": r, "functionalitati": f | {"F003"}, "live": a}, ref, {}, numere), "ID nou trecut"
    assert abateri({"rute": r, "functionalitati": f, "live": a | {"F002"}}, ref, {}, numere), "trecere în LIVE trecută"
    assert abateri({"rute": r - {"GET /a"}, "functionalitati": f, "live": a}, ref, {}, numere), "rută scoasă, referință stale"
    for ocol in ('app.include_router(r)\n', 'app.add_api_route("/x", f)\n', 'app.mount("/y", z)\n',
                 'P = "/z"\n@app.get(P)\ndef z(): pass\n'):
        assert rute(src + ocol)[1], "drum ocolit trecut: %r" % ocol
    t = text_referinta(ref)
    assert citeste_referinta(t)[0] == ref


def criterii_pilot(text):
    """PURĂ. [(domeniu, stare, rest)] din tabelul lui PILOT_CRITERII.md."""
    out = []
    for ln in text.splitlines():
        m = re.match(r"^\| (\d+) \| ([^|]+?) \| ([^|]+?) \|(.*)\|\s*$", ln)
        if m:
            out.append((m.group(2).strip(), m.group(3).strip(), m.group(4).strip()))
    return out


def test_criteriile_pilotului_sunt_cele_11_domenii_cu_stare():
    """Comanda 11.2 pct.5: cele 11 domenii, în ordinea comenzii, fiecare cu starea din mulțimea închisă; „probat” cere firma, luna și
    dovada. MUTAȚIE: un domeniu șters / o stare inventată / „probat” fără dovadă -> pică."""
    rele = []
    c = criterii_pilot(_citeste(CRITERII))
    if [d for d, _, _ in c] != list(DOMENII_PILOT):
        rele.append("domeniile pilotului trebuie să fie exact %s, în ordine: %s" % (DOMENII_PILOT, [d for d, _, _ in c]))
    for d, s, rest in c:
        if s not in STARI_PILOT:
            rele.append("%s: stare %r (permise: %s)" % (d, s, STARI_PILOT))
        elif s == "probat" and not all(k in rest for k in ("firma:", "luna:", "dovadă:")):
            rele.append("%s: „probat” fără „firma:”, „luna:” și „dovadă:”" % d)
    assert not rele, "\n".join(rele)
    assert criterii_pilot("| 1 | facturi | neprobat | |\n") == [("facturi", "neprobat", "")], "anti-vacuu: cititorul tabelului"


if __name__ == "__main__":
    if sys.argv[1:] == ["--scrie-referinta"]:
        st, dr = masoara()
        assert not dr, dr
        t = text_referinta(st)
        io.open(REFERINTA, "w", encoding="utf-8").write(t)
        print("scris %s: %d rute, %d funcționalități, %d în aplicație; AMPRENTA_REFERINTA = %r"
              % (os.path.relpath(REFERINTA, _RAD), len(st["rute"]), len(st["functionalitati"]), len(st["live"]), citeste_referinta(t)[1]))
    else:
        print("folosire: python core/test_fara_functii_noi.py --scrie-referinta   (o dată, la închiderea lotului 11)")
