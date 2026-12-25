# -*- coding: utf-8 -*-
"""scripts/scan_trasee.py — INVENTARUL TRASEELOR, calculat, nu ținut minte.

De ce există. `TRASEE.md` scria traseele ca proză. O proză nu se poate recalcula:
cifra „câte trasee sunt", „câte se pot scrie din cod" și „care firmă poate parcurge
care traseu" erau amintiri. METODA §22 + regula „o cifră care nu se poate recalcula
nu e o măsurătoare" cer un instrument. Ăsta e.

CE FACE
  1. Ține inventarul declarat al traseelor (TRASEE, mai jos) — numele, rutele, tabelele.
  2. Verifică ACOPERIREA: fiecare rută din `main.py` aparține **exact unui** traseu sau
     unei suprafețe declarate ca ne-documentară. O rută nouă care nu intră nicăieri
     IESE LA RAPORT — traseul nu poate îmbătrâni tăcut.
  3. Extrage din cod, per traseu: rutele (metodă, cale, gardă, rol cerut, permisiune
     fină), modulele din `core/`, tabelele în care se scrie, stările puse, refuzurile.
  4. Clasifică traseul **mecanic**, din trei fapte măsurate — nu din impresie:
        exterior?  scrie?   ->  clasă
        da         *            MANUAL   (traseul intern se oprește undeva; unde = decizie)
        nu         nu           PARȚIAL  (se produce ceva ce nu se păstrează nicăieri)
        nu         da           MECANIC  (pașii, stările și refuzurile se citesc din cod)
  5. Cu `--db`: pentru fiecare traseu, **care firmă îl poate exercita azi** — numărate
     pe schemele reale, nu pe firme inventate.

CE NU VEDE, scris ca să nu se creadă altceva:
  - nu vede ce TREBUIE să fie adevărat după un pas (e decizie, nu cod — Partea VII.5);
  - nu vede traseele negative care ar trebui să existe, doar pe cele tratate;
  - clasa MECANIC spune că traseul se poate SCRIE din cod, nu că e corect;
  - „firma poate exercita" = are rânduri în tabelele traseului. Nu probează parcurgerea.

Rulare:
    ./venv/bin/python scripts/scan_trasee.py            # fără DB
    ./venv/bin/python scripts/scan_trasee.py --db       # + firmele
    ./venv/bin/python scripts/scan_trasee.py --json
"""
import ast
import io
import json
import os
import re
import sys

RAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ============================================================
#  INVENTARUL — declarat, verificat contra codului mai jos
# ============================================================
# Fiecare traseu: (id, nume, [tipare de cale], [tabele proprii])
# Tiparele se potrivesc pe calea NORMALIZATĂ (parametrii -> {}).
TRASEE = [
    # --- deja scrise în TRASEE.md, părțile I-V ---
    ("T01", "Declarația — generare, validare, coadă, aprobare, depunere",
     # [supervizor, 01.09.2026] `GET /supervizor` intra AICI, nu intr-un traseu propriu: confruntarea
     # dintre declaratii apartine drumului declaratiei, iar ce citeste ea — `declaratii_depuse` — e
     # chiar tabela proprie a traseului. Un traseu nou ar fi despartit doua capete ale aceluiasi drum.
     [r"^/declaratii", r"^/coada", r"^/firme/\{\}/verificari", r"^/supervizor$",
      r"^/control-fiscal(/\{\}(?!/audit-preluare))?$",
      # [08.10.2026, decizia Costin U2] „depusă în afara iConta” scrie `declaratii_depuse`, tabela proprie a traseului
      r"^/control-fiscal/\{\}/depusa-extern$",
      # [retest 08.10 pct.9-10] marcarea „depuse de contabilul anterior” și anularea unei marcări — tot `declaratii_depuse`
      r"^/control-fiscal/\{\}/depuse-anterior$", r"^/control-fiscal/\{\}/depusa-extern/anuleaza$",
      r"^/termene$", r"^/tenants/\{\}/istoric-declaratii-import"],
     ["declaratii_coada", "declaratii_depuse"]),
    ("T02", "Factura emisă — creare, contabilizare, ieșiri",
     [r"^/tenants/\{\}/facturi$", r"^/tenants/\{\}/facturi/emite", r"^/portal/\{\}/facturi/(emite|cota-linie|previzualizare-lei)$",
      r"^/tenants/\{\}/facturi/numerotare", r"^/tenants/\{\}/facturi/\{\}$",
      r"^/tenants/\{\}/facturi/\{\}/(pdf|email|storno|transforma|contabilizeaza|notificare|recunoaste)",
      r"^/tenants/\{\}/facturi-recurente", r"^/api/v1/firme/\{\}/facturi",
      # [lotul 10, comanda 10.2 pct.7g] previzualizarea cursului BNR și a sumelor în lei înainte de emitere (nu scrie nimic)
      r"^/tenants/\{\}/facturi/previzualizare-lei$"],
     ["facturi", "factura_linii", "facturi_recurente"]),
    ("T03", "Statul de plată și fluturașul",
     # [R33, 25.08.2026] `salarii-contare` intra AICI, nu la nota contabila (T05): actul e
     # contabilizarea STATULUI DE PLATA, iar semnalul de coerenta se uita la D112 al aceleiasi luni.
     [r"^/tenants/\{\}/stat-plata", r"^/tenants/\{\}/fluturas",
      r"^/tenants/\{\}/salarii-contare"],
     ["state_plata", "beneficii_lunare"]),
    ("T04", "Concediul medical",
     [r"^/tenants/\{\}/salariati/\{\}/concedii", r"^/tenants/\{\}/concedii/coduri",
      r"^/tenants/\{\}/calcul-cm"],
     ["concedii_medicale"]),
    ("T05", "Nota contabilă — de la document la registrul-jurnal",
     [r"^/tenants/\{\}/jurnal(/|$)", r"^/tenants/\{\}/nota-", r"^/tenants/\{\}/plan-conturi",
      r"^/tenants/\{\}/dividende-impartire$",   # [lotul 10, 430b] tabelul împărțirii dividendului pe asociați, arătat înaintea notei
      # [lista 5, 30.08.2026] balanta ca DATE, langa cea ca PDF: acelasi artefact, alta iesire.
      r"^/tenants/\{\}/balanta$",
      # [lista 3, 30.08.2026] Cartea mare (14-1-3) prin fisa de cont 14-6-22: derivata din
      # `inregistrari`, ca jurnalul si balanta — deci acelasi traseu, nu unul propriu.
      r"^/tenants/\{\}/fisa-cont$",
      # [lista 3, 30.08.2026] Registrul-inventar (14-1-2). Legea 82/1991 art. 20 numeste TREI
      # registre obligatorii: jurnalul, inventarul si Cartea mare. Doua sunt deja aici, iar
      # contabilul le cauta in acelasi loc — de-aia al treilea nu primeste traseu propriu, desi,
      # spre deosebire de celelalte doua, NU se deriva din `inregistrari`: coloana lui de valoare
      # de inventar vine din numararea faptica. Tabelul propriu e declarat mai jos.
      r"^/tenants/\{\}/registru-inventar",
      r"^/tenants/\{\}/documente/balanta", r"^/api/v1/firme/\{\}/balanta",
      # [lotul 13, ops] listele din care aleg formularele operațiunilor speciale (facturi în valută, articole, obiecte de inventar,
      # facturi neîncasate, catalogul MF) — citire pentru nota contabilă; clasa 8 în afara bilanțului și obiectele de inventar (507 / 508)
      r"^/tenants/\{\}/operatiuni-date$"],
     ["inregistrari", "inregistrari_linii", "plan_conturi", "registru_inventar", "evidenta_extrabilant", "obiecte_inventar"]),
    # --- deja scrise în TRASEE.md, partea X ---
    ("T06", "Importul de e-Factura și transmiterea prin SPV",
     [r"^/tenants/\{\}/import-efactura", r"^/tenants/\{\}/facturi-primite",
      r"^/tenants/\{\}/facturi/\{\}/trimite-spv", r"^/tenants/\{\}/trimiteri-spv",
      r"^/tenants/\{\}/spv/(stare|verifica-acum)$",   # [lotul 6, 273a] starea SPV a firmei și „Verifică acum în SPV”
      r"^/tenants/\{\}/furnizori(/|$)"],   # [lotul 11] fișa furnizorilor: partenerul facturilor primite (ca `clienti` la T35)
     ["efactura_primite", "efactura_trimiteri"]),
    ("T07", "Extrasul bancar și potrivirea",
     [r"^/tenants/\{\}/banca"], ["extras_linii"]),
    ("T08", "NIR și recepția",
     [r"^/tenants/\{\}/stocuri/nir"], ["nir", "nir_linii"]),
    ("T09", "Casa și registrul de casă",
     [r"^/tenants/\{\}/casa"], ["casa_operatiuni"]),
    ("T10", "Inventarierea",
     [r"^/tenants/\{\}/stocuri/inventar", r"^/tenants/\{\}/rip/inventar",
      r"^/tenants/\{\}/verificare-stocuri", r"^/tenants/\{\}/d406-(active|stocuri)"],
     []),
    ("T11", "Închiderea lunii",
     [r"^/tenants/\{\}/facturi/perioada", r"^/tenants/\{\}/perioade-blocate", r"^/tenants/\{\}/inchidere/regularizare-tva$"],   # [lotul 14, 688] propunerea notei de regularizare a TVA
     ["perioade_blocate", "perioada_confirmata"]),
    ("T12", "Închiderea anului și situațiile financiare",
     # [R3, 30.08.2026] categoria de marime e PRECONDITIA celor doua: ea decide care situatie e
     # datorata, deci apartine aceluiasi traseu, nu unuia propriu.
     # [varianta (a), 13.10.2026] propunerea notei de închidere la 31.12 aparține închiderii anului
     [r"^/tenants/\{\}/s100[35]", r"^/tenants/\{\}/categorie-marime$", r"^/tenants/\{\}/bilant-an-precedent(-manual)?$",
      r"^/tenants/\{\}/bilant-inchidere-propunere$",
      r"^/cabinet/intocmitor$"], []),   # [lotul 11] întocmitorul situațiilor financiare (calitatea, numele, CIF, nr. CECCAR), pe cabinet
    ("T13", "Trecerea de regim fiscal",
     [r"^/tenants/\{\}/firma-profil", r"^/tenants/\{\}/vector$", r"^/migrare/vector",
      r"^/tenants/\{\}/tva-incasare"],   # [lotul 10, 428] regimul TVA la încasare: perioadele, verificarea ANAF, facturile rămase la ieșire
     ["firma_profil", "tva_incasare_perioade"]),
    ("T14", "Preluarea unei firme",
     [r"^/migrare/(?!vector)", r"^/tenants/\{\}/solduri",
      r"^/tenants/\{\}/(salariati|asociati|retete|articole|mijloace-fixe)-import",
      r"^/tenants/\{\}/rip-import", r"^/tenants/\{\}/parteneri",
      r"^/control-fiscal/\{\}/audit-preluare"],
     ["solduri_initiale", "solduri_parteneri", "asociati"]),
    # --- adăugate 25.08.2026, din inventarul complet ---
    ("T15", "Salariatul — angajare, contract, adeverință, REGES",
     [r"^/tenants/\{\}/salariati$", r"^/tenants/\{\}/salariati/\{\}$",
      r"^/tenants/\{\}/salariati/\{\}/(adeverinta|beneficiu-lunar|elemente)",
      r"^/tenants/\{\}/prapastie-salariu",
      r"^/tenants/\{\}/contracte", r"^/contracte/marcaje", r"^/tenants/\{\}/reges-",
      r"^/cor$"],
     ["salariati", "salariu_istoric", "contracte_sabloane", "elemente_salariale"]),
    ("T16", "Pontajul",
     [r"^/tenants/\{\}/salariati/\{\}/pontaj", r"^/tenants/\{\}/pontaj",
      r"^/util/zile-lucratoare"],
     ["pontaj"]),
    ("T17", "Plata salariilor — fișierul către bancă",
     [r"^/tenants/\{\}/plata-salarii"], []),
    ("T18", "Chitanța și încasarea",
     [r"^/tenants/\{\}/chitante", r"^/tenants/\{\}/facturi/\{\}/link-plata",
      r"^/public/plata", r"^/tenants/\{\}/compensari"],   # [lotul 10, 428] compensarea = încasare / plată (HG 1/2016 pct.26 alin.(9))
     ["chitante", "compensari"]),
    ("T19", "Scadențarul și notificările de scadență",
     [r"^/tenants/\{\}/scadentar"], ["notificari_scadenta"]),
    ("T20", "Mișcarea de stoc — intrare, ieșire, transfer, reclasificare",
     [r"^/tenants/\{\}/stocuri/(?!nir|inventar)"], ["articole", "miscari_stoc"]),
    ("T21", "Rețeta și producția",
     [r"^/tenants/\{\}/retete(/|$)", r"^/tenants/\{\}/produse"],
     ["retete", "retete_linii", "produse"]),
    ("T22", "Mijlocul fix și amortizarea",
     [r"^/tenants/\{\}/mijloace-fixe$", r"^/tenants/\{\}/mijloace-fixe/\{\}/destinatie-cd", r"^/tenants/\{\}/amortizare",
      r"^/tenants/\{\}/mijloace-fixe/\{\}/cod-catalog$",   # [08.10.2026, decizia Costin W2]
      r"^/tenants/\{\}/reevaluare-imobilizare"],
     ["mijloace_fixe", "mf_note", "mf_linii"]),   # [lotul 13, 519 / 522] activul pe notă și pe rândul notei
    ("T23", "Bonul de la client — portalul și decontul",
     [r"^/portal/bon", r"^/tenants/\{\}/bonuri"], ["bonuri"]),
    ("T24", "Bonul fiscal și raportul Z (AMEF, horeca)",
     [r"^/tenants/\{\}/horeca"], []),
    ("T25", "Comanda din magazinul online (WooCommerce)",
     [r"^/tenants/\{\}/woocommerce"], []),
    ("T26", "Registratura",
     [r"^/tenants/\{\}/registratura"], ["registratura"]),
    ("T27", "e-Transport",
     [r"^/tenants/\{\}/etransport"], ["etransport_trimiteri"]),
    ("T28", "Operațiunile intracomunitare, VIES și Intrastat",
     [r"^/tenants/\{\}/(achizitie-ic|vanzare-ic|verifica-vies|intrastat-praguri)",
      r"^/tenants/\{\}/d390-clasificare", r"^/tenants/\{\}/verifica-cui",
      r"^/public/verifica-cui",
      # [30.08.2026] Cele doua registre din normele art. 321: nontransferul e o miscare de bunuri
      # in interiorul Comunitatii fara transfer de proprietate (art. 270 alin. (12) lit. f)-h)),
      # iar bunurile primite pentru lucrari vin din alt stat membru. Ambele sunt operatiuni
      # intracomunitare care NU trec prin D390 — de-aia au registru propriu si stau aici.
      r"^/tenants/\{\}/registre-art321"],
     ["d390_manual", "d390_reclasificare", "registre_art321"]),
    ("T29", "Regimurile speciale de TVA — marjă, aur, agricultori, taxare inversă",
     [r"^/tenants/\{\}/(vanzare-marja|vanzare-marja-turism|vanzare-aur-investitii)",
      r"^/tenants/\{\}/(achizitie-agricultor|vanzare-agricultor|achizitie-taxare-inversa)",
      r"^/tenants/\{\}/(achizitie-neinregistrat|achizitie-necorporala)",
      r"^/tenants/\{\}/borderouri(/|$)",   # [lotul 11, 450] borderourile de achiziție ale lunii și stornarea lor (decizia 10.3)
      r"^/tenants/\{\}/(import-extracomunitar|export-extracomunitar)",
      r"^/tenants/\{\}/jurnal-marja"],
     ["vanzari_din_stoc"]),   # [lotul 13, 548] vânzarea în regim de marjă / aurul, legate de ieșirea din stoc
    ("T30", "Operațiunile în valută",
     [r"^/tenants/\{\}/(decontare-valuta|reevaluare-valuta)"], []),
    ("T31", "Completările manuale la o declarație (D300, D301)",
     [r"^/tenants/\{\}/d300-manual", r"^/tenants/\{\}/d301-operatiuni",
      # [lista 3, 30.08.2026] Registrul de evidenta fiscala. NU e la T05 cu cele trei registre
      # obligatorii ale art. 20: acelea sunt CONTABILE (Legea 82/1991), asta e FISCAL — exista ca
      # sa justifice o declaratie, iar varianta pe profit iese chiar din campurile D101. Casa lui
      # e langa completarile manuale ale declaratiilor, nu langa jurnal si Cartea mare.
      r"^/tenants/\{\}/registru-evidenta-fiscala",
      # [18.10.2026, comanda 8.2, deficiența 378] ajustările fiscale ale rezultatului (cheltuieli nedeductibile, venituri neimpozabile,
      # deduceri, pe trimestru) se scriu din ecranul registrului și intră în D100 / D101 — aceeași casă
      r"^/tenants/\{\}/ajustari-fiscale"],
     ["d300_manual", "d301_operatiuni", "registru_fiscal_pf", "ajustari_fiscale"]),
    ("T32", "Registrul de încasări și plăți (partida simplă)",
     [r"^/tenants/\{\}/rip/(?!inventar)"], ["rip_operatiuni"]),
    ("T33", "Exportul contabil (SAGA, WinMentor)",
     [r"^/tenants/\{\}/facturi/export-", r"^/tenants/\{\}/facturi/\{\}/export-"],
     []),
    ("T34", "Rapoartele comerciale, centrele de cost și rapoartele salvate",
     [r"^/tenants/\{\}/rapoarte-comerciale", r"^/tenants/\{\}/rapoarte-salvate",
      r"^/tenants/\{\}/centre-cost",
      r"^/api/v1/firme/\{\}/kpi", r"^/cabinet/consolidare", r"^/ansamblu$"],
     ["rapoarte_salvate", "centre_cost", "bugete"]),
    ("T35", "Pachetul lunar către client și solicitările lui",
     [r"^/pachete", r"^/portal/(?!bon|\{\}/facturi/)", r"^/tenants/\{\}/solicitari",
      r"^/public/confirma-email",   # tokenul e dovada, dar pasul e al portalului
      r"^/tenants/\{\}/(client-acces|acces-portal|urme-portal)", r"^/tenants/\{\}/clienti"],
     ["clienti"]),
    # [R72, 27.08.2026] Decizia lui Costin: "cea mai distructiva ruta din aplicatie e singura
    # fara «ce trebuie sa fie adevarat dupa». Iar suprafata de administrare a fost o incadrare
    # corecta cat timp acolo era doar crearea. Acum sunt patru rute care schimba EXISTENTA unei
    # firme. Aia e un ciclu de viata, nu administrare."
    # Fara tabela proprie: ciclul nu se masoara in randurile unei firme, ci in existenta ei.
    ("T36", "Ciclul de viață al firmei — creare, identitate, dezactivare, scoatere",
     [r"^/tenants$", r"^/tenants/\{\}$", r"^/tenants/\{\}/(scoatere|activare|nume-ales|cui/corectura)$",   # [lotul 6, 272] corectura CUI
      r"^/firme-scoase$", r"^/tenants/\{\}/asociati(/cesiune)?$"],   # [lotul 10, 431] asociații și cotele, cu cesiunile — identitatea firmei
     ["asociati", "asociati_istoric"]),
]

# Suprafețe care NU poartă un document — declarate, ca să nu fie confundate cu o lipsă.
NEDOCUMENTARE = [
    (r"^/$|^/favicon\.ico$|^/sitemap[a-z0-9{}-]*\.xml$|^/robots\.txt$|^/ghid", "pagini publice"),   # [07.10.2026] + indexul de sitemap-uri
    (r"^/auth/|^/public/(termeni|config|activare|magic-|reset-parola|invitatie/|inregistrare$|confirma-inregistrare$|dezabonare$)", "cont și acces"),   # [15.10.2026] + invitația; + înregistrarea liberă (lotul 4); + dezabonarea din emailuri (lotul 5, 268)
    (r"^/cont/|^/eu/", "contul actorului"),
    (r"^/asistenti|^/cabinet/api-chei|^/capacitate$|^/tipare", "cabinetul și echipa"),
    (r"^/admin/", "administrarea furnizorului"),
    (r"^/gdpr/", "GDPR"),
    (r"^/raportari|^/recomanda|^/api/eveniment-public|^/ajutor/", "suport și telemetrie"),
    (r"^/notificari|^/deschide/|^/whatsapp/webhook$", "notificări"),   # [17.10.2026, lotul 7] + linkul din notificările trimise afară și webhook-ul WhatsApp (starea mesajelor)
    (r"^/api/v1/firme$", "cheia de integrare"),
    # [lotul 12, 495] ciorna formularului început (factura, salariatul nou, concediul medical), pe utilizator + firmă, în
    # `public.ciorne_formular`: nu e un document al firmei și nu intră în evidență — documentul îl scrie salvarea lui, pe traseul lui
    (r"^/tenants/\{\}/ciorne-formular/\{\}$", "ciorna formularului început"),
]

METODE = {"get", "post", "put", "patch", "delete"}
GARZI = {"cere_cabinet", "cere_context", "cere_rol", "cere_client", "cere_api_key", "cere_drept"}
ROLURI = ("superadmin", "admin_firma", "angajat", "client")

RETEA = ("requests.", "urlopen")
LOCAL = ("subprocess.",)

# MARGINEA unui traseu = pasul la care artefactul ajunge la un TERȚ CARE ACȚIONEAZĂ pe
# baza lui. Nu e același lucru cu „modulul cheamă rețeaua": `requests` nu deosebește o
# trimitere de o citire, iar dacă se ia închiderea tranzitivă peste toate modulele de
# rețea, `observare` (email) trage după el jumătate din aplicație și clasificarea devine
# fără sens. Deci lista de mai jos e ENUMERATĂ, cu motivul lângă fiecare — iar
# `nemargini` spune de ce celelalte module de rețea NU sunt margini.
MARGINI = {
    "efactura_send": "transmite factura firmei la ANAF (SPV)",
    "spv_conector": "poarta OAuth către ANAF — upload, stare mesaj, descărcare",
    "spv_receive": "primește mesajele SPV ale firmei",
    "spv_refresh": "rotește tokenul SPV",
    "spv_poll": "interoghează periodic SPV",
    "etransport_send": "transmite declarația UIT la ANAF",
    "reges_client": "transmite salariatul la registrul de evidență a muncii",
    "woocommerce": "sincronizează comenzile cu magazinul online",
    "plati": "linkul de plată — procesatorul (azi MOCK, vezi /public/plata)",
}
# Module de infrastructură: apar în aproape orice rută și nu spun nimic despre traseu.
# Se scot din setul traseului, altfel `db`/`auth_api` aduc `users` și `accounting_firms`
# ca „tabele scrise" în toate cele 35.
INFRA = {"db", "auth_api", "common", "mesaje", "nucleu", "erori"}

NEMARGINI = {
    "observare": "email și telemetrie: pleacă o COPIE, nu artefactul, iar traseul nu "
                 "depinde de răspuns",
    "anaf_api": "CITIRE (verificare CUI) — răspunsul nu schimbă starea artefactului",
    "curs_bnr": "CITIRE cu istoric local în `curs_bnr_zilnic`",
    "intracomunitar": "CITIRE (VIES) — intră ca dovadă, nu ca stare",
    "monitor_fiscal": "CITIRE de supraveghere, în afara traseului documentului",
    "duk": "rulează LOCAL prin subprocess, fără rețea — corectura din 24.08.2026",
}


CALE_TABELE = os.path.join(RAD, "scripts", "trasee_tabele.json")
CALE_FIRME = os.path.join(RAD, "scripts", "trasee_firme.json")

# [17.5-U757, AC684 / R53] PASI MASURATI PE RUTA. Plafonul modulului (`poate atinge, prin modul`) ramane pe toti pasii nemasurati; pasii
# de aici au o dovada RULATA pe ruta proprie (intrare valida, fiecare tabela a firmei si cele din public, amprentate inainte / dupa):
# `docs/dovezi/17_5_U757/AC684/proba_rute.json`. Felul: „previzualizare" = zero scrieri pe intrare valida (tabelele plafonului NU se
# atribuie rutei: le scriu functii vecine, neapelate de ea). Grupa intai: cele opt incarcari. Garda: `verifica_masurate()` (CLI
# `--verifica-masurate [dovada]`) refuza o intrare fara dovada, o dovada cu alt cod decat 200 sau cu tabele schimbate fata de felul declarat.
DOVADA_MASURATE = os.path.join(RAD, "docs", "dovezi", "17_5_U757", "AC684", "proba_rute.json")
MASURATE_PE_RUTA = {
    ("POST", "/tenants/{tenant_id}/istoric-declaratii-import/incarca"): ("previzualizare", ()),
    ("POST", "/tenants/{tenant_id}/solduri/incarca"): ("previzualizare", ()),
    ("POST", "/tenants/{tenant_id}/parteneri/incarca"): ("previzualizare", ()),
    ("POST", "/tenants/{tenant_id}/salariati-import/incarca"): ("previzualizare", ()),
    ("POST", "/tenants/{tenant_id}/asociati-import/incarca"): ("previzualizare", ()),
    ("POST", "/tenants/{tenant_id}/articole-import/incarca"): ("previzualizare", ()),
    ("POST", "/tenants/{tenant_id}/mijloace-fixe-import/incarca"): ("previzualizare", ()),
    ("POST", "/tenants/{tenant_id}/rip-import/incarca"): ("previzualizare", ()),
}


def verifica_masurate(cale=None):
    """Refuzurile garzii AC684: fiecare pas din MASURATE_PE_RUTA are in dovada un rand cu cod 200 si exact tabelele declarate schimbate
    (zero la o previzualizare); orice rand din dovada are intrare in tabel. Lista goala = dovada si tabelul spun acelasi lucru."""
    try:
        dov = json.load(open(cale or DOVADA_MASURATE, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return ["dovada masuratorilor pe ruta nu se citeste: %s" % e]
    pe_cheie = {(x["metoda"], x["cale"]): x for x in dov}
    rele = []
    for cheie, (felul, scrise) in sorted(MASURATE_PE_RUTA.items()):
        x = pe_cheie.get(cheie)
        if x is None:
            rele.append("%s %s: fara rand in dovada" % cheie)
            continue
        if x.get("cod") != 200:
            rele.append("%s %s: dovada are codul %s, nu 200 (intrarea nu a fost valida)" % (cheie + (x.get("cod"),)))
        schimbate = sorted(t.split(".", 1)[1] for t in x.get("tabele_schimbate", []))
        if schimbate != sorted(scrise):
            rele.append("%s %s: declarat %s (%s), dovada schimba %s" % (cheie + (felul, ", ".join(scrise) or "zero scrieri",
                                                                                  ", ".join(schimbate) or "nimic")))
    for cheie in sorted(set(pe_cheie) - set(MASURATE_PE_RUTA)):
        rele.append("%s %s: in dovada, dar nedeclarat in MASURATE_PE_RUTA" % cheie)
    return rele


def tabele_cunoscute():
    """Lista tabelelor reale, regenerată din bază cu `--tabele`. Există ca fișier, nu ca
    listă în cod, tocmai ca să fie RECALCULABILĂ. Fără ea, regexul de SQL culege și
    fragmente de f-string (`factur`, `pe`) și le raportează ca tabele."""
    try:
        return set(json.load(open(CALE_TABELE, encoding="utf-8"))["tabele"])
    except OSError:
        return None


def firme_cunoscute():
    """Numaratoarea pe firme, regenerata din baza cu `--firme`.

    Traieste ca FISIER, nu ca apel live, din acelasi motiv ca lista de tabele: ca
    redarea in TRASEE.md sa fie deterministă si sa se poata compara intr-un test care
    ruleaza fara baza de date. `--db` forteaza citirea live si rescrie fisierul."""
    try:
        return json.load(open(CALE_FIRME, encoding="utf-8"))["firme"]
    except OSError:
        return None


_REPO_CACHE = {}


def _repo_functii():
    """{(modul, functie): sursa} pentru straturile de sub HTTP — repository + helperul tranzacțional."""
    if _REPO_CACHE:
        return _REPO_CACHE
    baza = os.path.join(RAD, "core")
    for f in sorted(os.listdir(baza)):
        if not (f.startswith("repo_") or f == "tranzactie.py") or not f.endswith(".py"):
            continue
        try:
            src = io.open(os.path.join(baza, f), encoding="utf-8").read()
            arb = ast.parse(src)
        except (OSError, SyntaxError):
            continue
        for n in ast.walk(arb):
            if isinstance(n, ast.FunctionDef):
                _REPO_CACHE[(f[:-3], n.name)] = ast.get_source_segment(src, n) or ""
    return _REPO_CACHE


def _delegare(fn):
    """(alias_modul, nume_functie) daca `fn` e un invelis care deleaga in stratul use-case.

    Se citeste din APELUL din corp, nu din conventia de nume: daca maine invelisul cheama alta
    functie, instrumentul o urmeaza pe aia, nu pe cea pe care o presupunea.
    """
    corp = [s for s in fn.body
            if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    if not corp or not isinstance(corp[-1], ast.Try):
        return None
    # [P7 · valul use-case] Delegarea se cauta IN CORPUL lui `try`, oriunde — nu in forma lui
    # `return`. Invelisurile au trei forme: delegare pura, delegare + `return Response(...)` (ruta
    # care construieste raspunsul), si o garda de protocol deasupra lui `try` (rate-limit pe IP).
    # Cerand prima forma, celelalte doua aratau ca rute nedelegate, iar inventarul le citea modulele
    # din invelis: `uc_tenants`, atat.
    for ap in ast.walk(ast.Module(body=corp[-1].body, type_ignores=[])):
        if isinstance(ap, ast.Call) and isinstance(ap.func, ast.Attribute) \
                and isinstance(ap.func.value, ast.Name) and ap.func.value.id.startswith("_uc"):
            return ap.func.value.id, ap.func.attr
    return None


_UC_CACHE = {}


def _legate_local(fn):
    """Numele legate in corpul lui `fn` prin altceva decat un import: atribuiri, `with ... as`, `for`, argumentele functiei."""
    out = set()
    for n in ast.walk(fn):
        tinte = []
        if isinstance(n, ast.Assign):
            tinte = n.targets
        elif isinstance(n, (ast.AnnAssign, ast.AugAssign)):
            tinte = [n.target]
        elif isinstance(n, ast.withitem) and n.optional_vars is not None:
            tinte = [n.optional_vars]
        elif isinstance(n, (ast.For, ast.AsyncFor)):
            tinte = [n.target]
        for t in tinte:
            out |= {x.id for x in ast.walk(t) if isinstance(x, ast.Name)}
    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
        out |= {a.arg for a in list(fn.args.args) + list(fn.args.kwonlyargs) + list(fn.args.posonlyargs)}
    return out


def _corp_efectiv(fn, local):
    """(nod, alias) — functia care poarta MUNCA rutei, si harta de aliasuri a modulului ei.

    Pentru o ruta nedelegata, se intoarce chiar ea. Pentru una delegata, functia din
    `core/uc_*.py`, impreuna cu aliasurile modulului aceluia — altfel `chemate` s-ar citi cu harta
    de importuri a lui `main.py`, care nu se aplica acolo.
    """
    d = _delegare(fn)
    if d is None:
        return fn, local, None
    alias, nume = d
    modul = alias.lstrip("_")
    cale = os.path.join(RAD, "core", "%s.py" % modul)
    if not os.path.exists(cale):
        return fn, local, None
    if modul not in _UC_CACHE:
        arb = ast.parse(open(cale, encoding="utf-8").read())
        harta = {}
        for n in ast.walk(arb):
            if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "core":
                for al in n.names:
                    harta[al.asname or al.name] = al.name
            elif isinstance(n, ast.Import):
                for al in n.names:
                    if al.name.startswith("core."):
                        harta[al.asname or al.name.split(".")[-1]] = al.name.split(".")[-1]
        _UC_CACHE[modul] = (arb, harta)
    arb, harta = _UC_CACHE[modul]
    for n in ast.walk(arb):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nume:
            # aliasul LOCAL bate pe cel de modul: corpul mutat isi poarta importurile lui
            propriu = dict(harta)
            # [lotul 11] si un nume legat LOCAL prin altceva decat un import (`with conn.cursor() as _c`) nu mai e alias de modul — a doua
            # fata a atribuirii false (test_CALIBRARE_un_nume_umbrit_local...), acum si in corpul delegat din `core/uc_*.py`: ruta de NIR
            # primea `casa_api` (importat ca `_c` in alte functii ale lui `uc_tenants`) de la cursorul ei `_c`
            for nume_legat in _legate_local(n):
                propriu.pop(nume_legat, None)
            for x in ast.walk(n):
                if isinstance(x, ast.ImportFrom) and (x.module or "").split(".")[0] == "core":
                    for al in x.names:
                        propriu[al.asname or al.name] = al.name
                elif isinstance(x, ast.Import):
                    for al in x.names:
                        if al.name.startswith("core."):
                            propriu[al.asname or al.name.split(".")[-1]] = al.name.split(".")[-1]
            return n, propriu, modul
    return fn, local, None


def _helperi_comuni(fn):
    """Functiile din `core/uc_comun.py` chemate de `fn` — urmarite pe NUME, nu ca modul intreg.

    `uc_comun` e un sac de helperi; atribuit ca modul, ar da oricarei rute reuniunea scrierilor
    tuturor (paisprezece tabele), iar clasa n-ar mai deosebi nimic. Un pas, la nivel de functie.
    """
    cale = os.path.join(RAD, "core", "uc_comun.py")
    if not os.path.exists(cale):
        return [], {}
    if "uc_comun" not in _UC_CACHE:
        arb = ast.parse(open(cale, encoding="utf-8").read())
        harta = {}
        for n in ast.walk(arb):
            if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "core":
                for al in n.names:
                    harta[al.asname or al.name] = al.name
        _UC_CACHE["uc_comun"] = (arb, harta)
    arb, harta = _UC_CACHE["uc_comun"]
    cerute = {n.func.attr for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and isinstance(n.func.value, ast.Name) and n.func.value.id.lstrip("_") == "uc_comun"}
    return [n for n in ast.walk(arb)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in cerute], harta


def _surse_de_repository(fn):
    """Sursele funcțiilor de repository chemate direct de `fn`."""
    tabel = _repo_functii()
    out = []
    for n in ast.walk(fn):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name)):
            sursa = tabel.get((n.func.value.id, n.func.attr))
            if sursa:
                out.append(sursa)
    return out


def normalizeaza(cale):
    return re.sub(r"\{[^}]+\}", "{}", cale)


# ============================================================
#  CITIREA CODULUI
# ============================================================
def _garzi_si_rol(fn, dec, corp=None):
    """Gardile si rolurile unei rute.

    [P7 · valul use-case] Doua surse, fiindca de azi sunt doua locuri: **protocolul** (decorator,
    dependente, adnotari) se citeste din `fn` — invelisul, care le poarta —, iar ce se verifica **in
    corp** (`_are_permisiune`, `_cer_admin_cabinet`, un `ctx["rol"]` scris in cod) din `corp`,
    functia care tine munca. Cu o singura sursa, o ruta care isi verifica dreptul in corp arata ca o
    ruta fara nicio verificare."""
    corp = corp if corp is not None else fn
    garzi, roluri, fine = set(), set(), set()
    surse = [dec]
    a = fn.args
    surse += list(a.defaults) + [d for d in a.kw_defaults if d is not None]
    surse += [x.annotation for x in (list(a.args) + list(a.kwonlyargs)) if x.annotation]
    for kw in getattr(dec, "keywords", []) or []:
        if kw.arg == "dependencies":
            surse.append(kw.value)
    for s in surse:
        for n in ast.walk(s):
            nume = None
            if isinstance(n, ast.Name):
                nume = n.id
            elif isinstance(n, ast.Attribute):
                nume = n.attr
            if nume in GARZI:
                garzi.add(nume)
            if isinstance(n, ast.Call):
                f = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
                if f == "cere_rol":
                    garzi.add("cere_rol")
                    for arg in n.args:
                        if isinstance(arg, ast.Constant):
                            roluri.add(str(arg.value))
                # [drepturi_rol 04.10.2026] `cere_drept(_drepturi.NIVEL)`: ADMIN = doar administratorul (rol),
                # restul = dreptul FIN pe bifă — aceeași coloană ca `_are_permisiune(ctx, "poate_...")`.
                if f == "cere_drept":
                    garzi.add("cere_drept")
                    for arg in n.args:
                        if isinstance(arg, ast.Attribute):
                            if arg.attr == "ADMIN":
                                roluri.add("admin_firma")
                            elif arg.attr in ("PREGATI", "VALIDA", "DEPUNE"):
                                fine.add("poate_" + {"PREGATI": "pregati", "VALIDA": "valida",
                                                     "DEPUNE": "depune"}[arg.attr])
    for n in ast.walk(corp):
        if isinstance(n, ast.Call):
            f = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
            if f in ("_are_permisiune", "are_permisiune"):
                for arg in n.args:
                    if isinstance(arg, ast.Constant):
                        fine.add(str(arg.value))
            if f == "_cer_admin_cabinet":
                roluri.add("admin_firma(ajutor)")
        if isinstance(n, (ast.Compare, ast.Call)):
            try:
                t = ast.unparse(n)
            except Exception:
                continue
            if '"rol"' in t.replace("'", '"') and any(r in t for r in ROLURI):
                roluri.add("verificat-în-corp")
    return sorted(garzi), sorted(roluri), sorted(fine)


def _prima_fraza(doc):
    """Prima fraza din docstringul unei rute, normalizata. E singura descriere a lui *ce face pasul*
    care exista in cod; unde lipseste, se spune ca lipseste - nu se inventeaza din numele functiei."""
    if not doc:
        return ""
    t = " ".join(doc.split())
    for cap in (". ", " \u2014 ", " - "):
        if cap in t:
            t = t.split(cap)[0]
            break
    return t[:170]


def _noduri_nivel_modul(tree):
    """Nodurile din AFARA oricarui corp de functie sau clasa.

    [R60, 26.08.2026] Harta de aliasuri de nivel-modul se construia cu `ast.walk(tree)`, care
    intra SI in corpurile functiilor. `main.py` are `from core import cont_valid as _cv` la
    linia 30 si `from core import stocuri_cv_api as _cv` in corpul unei rute; al doilea il
    suprascria pe primul, iar cele 14 rute care se bazeaza pe importul de sus primeau modulul
    altcuiva. Harta LOCALA per-functie exista tocmai ca sa previna asta, dar se construia
    pornind de la harta deja stricata — deci apara doar rutele care fac ele insele importul.

    Greseala mergea in AMBELE directii: pe cele 14 adauga tabele inexistente (zgomotos, se
    vede), iar pe ruta care chiar cheama `stocuri_cv_api` raspunsul corect venea dintr-un
    accident (tacut, nu se vede). METODA §22.
    """
    for n in ast.iter_child_nodes(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        yield n
        for x in _noduri_nivel_modul(n):
            yield x


def citeste_rute():
    """Rutele din main.py. Aliasurile de import se REZOLVĂ la numele real al modulului
    (`from core import efactura_send as _efs` -> `_efs` = `efactura_send`); fără asta,
    modulul-margine nu se recunoaște și traseul e clasificat greșit MECANIC."""
    src = open(os.path.join(RAD, "main.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    alias = {}
    for n in _noduri_nivel_modul(tree):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("core"):
            for al in n.names:
                alias[al.asname or al.name] = al.name
        if isinstance(n, ast.Import):
            for al in n.names:
                if al.name.startswith("core."):
                    alias[al.asname or al.name.split(".")[-1]] = al.name.split(".")[-1]
    module_core = set(alias)
    rute = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in fn.decorator_list:
            if not isinstance(dec, ast.Call):
                continue
            metoda = getattr(dec.func, "attr", None)
            if metoda not in METODE or not dec.args:
                continue
            if not isinstance(dec.args[0], ast.Constant):
                continue
            # Aliasurile LOCALE bat pe cele de modul. Multe rute fac
            # `from core import stocuri_api as _s` ÎN CORP, iar `_s` e refolosit de zeci
            # de ori pentru module diferite: fără harta locală, ruta de NIR primea
            # `salarizare` drept modul. E mai rău decât o absență — e o atribuire falsă,
            # și de-aia se citește harta locală întâi.
            local = dict(alias)
            # Un nume LEGAT LOCAL prin altceva decat un import nu mai e alias de modul. Instanta
            # (25.08.2026): main.py are `from core import casa_api as _c` la nivel de modul; o ruta
            # care scrie `with conn.cursor() as _c` primea `casa_api` in lista de module. O absenta
            # ar fi fost vizibila; o atribuire falsa trece verde si intra in inventar.
            for n in ast.walk(fn):
                tinte = []
                if isinstance(n, ast.Assign):
                    tinte = n.targets
                elif isinstance(n, (ast.AnnAssign, ast.AugAssign)):
                    tinte = [n.target]
                elif isinstance(n, ast.withitem) and n.optional_vars is not None:
                    tinte = [n.optional_vars]
                elif isinstance(n, (ast.For, ast.AsyncFor)):
                    tinte = [n.target]
                for t in tinte:
                    for x in ast.walk(t):
                        if isinstance(x, ast.Name):
                            local.pop(x.id, None)
            for a in list(fn.args.args) + list(fn.args.kwonlyargs) + list(fn.args.posonlyargs):
                local.pop(a.arg, None)
            for n in ast.walk(fn):
                if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("core"):
                    for al in n.names:
                        local[al.asname or al.name] = al.name
                elif isinstance(n, ast.Import):
                    for al in n.names:
                        if al.name.startswith("core."):
                            local[al.asname or al.name.split(".")[-1]] = al.name.split(".")[-1]
            # [P7 · valul use-case] Campurile derivate din CORP se citesc din functia catre care
            # delega ruta; cele de PROTOCOL raman ale invelisului. Fara asta, o ruta delegata pare
            # ca nu atinge nimic — si clasificarea traseelor se prabuseste.
            corp_fn, local, corp_modul = _corp_efectiv(fn, local)
            # [P7 · valul use-case] Gardile se citesc ABIA ACUM, fiindca partea lor de CORP
            # (`_are_permisiune`, un `ctx["rol"]` scris in cod) traieste in functia catre care
            # deleaga ruta. Protocolul ramane citit din invelis, care poarta decoratorul.
            garzi, roluri, fine = _garzi_si_rol(fn, dec, corp_fn)
            helperi, harta_comun = _helperi_comuni(corp_fn)
            chemate = {local[n.value.id] for n in ast.walk(corp_fn)
                       if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                       and n.value.id in local}
            for h in helperi:
                chemate |= {harta_comun[n.value.id] for n in ast.walk(h)
                            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                            and n.value.id in harta_comun}
            chemate -= INFRA
            # SQL scris INLINE în rută, nu doar prin module. Fără asta, un traseu al
            # cărui UPDATE stă în corpul rutei (pontaj, vector) apare ca „nu scrie
            # nimic" — aceeași absență falsă ca la `firma_profil_api`.
            propriu = {}
            # [P7 · V1+V2, 13.09.2026] SQL-ul rutelor a plecat în repository. Un inventar care s-ar
            # opri la corpul rutei ar raporta „nu scrie nimic" despre rute care scriu — deci se
            # urmărește apelul UN NIVEL, în funcțiile de repository chemate. Mai departe nu: un
            # nivel e cât ține definiția de „scrie ruta asta", nu „scrie ceva, undeva, în lanț".
            surse = [ast.unparse(corp_fn)] + _surse_de_repository(corp_fn)
            for h in helperi:
                surse += [ast.unparse(h)] + _surse_de_repository(h)
            for m in RE_W.finditer("\n".join(_siruri("\n".join(surse)))):
                tab = m.group(2)
                if tab.lower() in ("set", "from", "into", "where"):
                    continue
                propriu.setdefault(tab, set()).add(m.group(1).upper().split()[0])
            rute.append({"metoda": metoda.upper(), "cale": dec.args[0].value,
                         "norm": normalizeaza(dec.args[0].value), "fn": fn.name,
                         "linie": fn.lineno, "garzi": garzi, "roluri": roluri,
                         "fine": fine, "module": sorted(chemate),
                         "corp_modul": corp_modul,
                         "scrie_inline": {k: sorted(v) for k, v in sorted(propriu.items())},
                         "refuzuri": (ast.unparse(corp_fn).count("HTTPException(")
                                      + ast.unparse(corp_fn).count("_erori.")),
                         "doc": _prima_fraza(ast.get_docstring(fn))})
    return rute


#: [lotul 11, 22.10.2026] Prefixul de schemă e `%s` / `%(nume)s` EXACT: forma veche `%\(?\w*\)?s` era lacomă și tăia numele tabelului
#: lipit de prefix la ULTIMUL „s” („UPDATE %sstoc” -> „toc”, „INSERT INTO %sinregistrari” -> „trari”), iar „DO UPDATE SET” / „FOR UPDATE”
#: dădeau tabelul „SET” / „SELECT”. Calibrarea: core/test_lot11_re_w_tabele.py.
#: [lotul 12, integrarea I3] „FOR UPDATE” / „DO UPDATE” nu sunt scrieri: șirurile modulului se citesc lipite („\n”), iar un
#: „… FOR UPDATE” urmat de „INSERT INTO salariati” (`salariati_import_api.importa`, C133) dădea tabelul „INSERT” și înghițea scrierea reală.
RE_W = re.compile(r'\b(INSERT\s+INTO|(?<!FOR )(?<!DO )UPDATE|DELETE\s+FROM)\s+'
                  r'(?:"?\{[^}]*\}"?\.|"?%(?:\(\w+\))?s"?\.?|"?[a-z_]+"?\.)?'
                  r'(?!(?:SET|SELECT|OF|NOWAIT|SKIP)\b)"?([a-zA-Z_][a-zA-Z0-9_]*)"?', re.I)
RE_STARE = re.compile(r"\b(status|stare)\s*=\s*['\"]([a-z_]+)['\"]", re.I)


def _siruri(src):
    """Toate literalele de șir, inclusiv părțile constante ale f-string-urilor.
    Fără asta, un `UPDATE {schema}.facturi` scris ca f-string nu se vede — și tocmai
    forma asta a produs absența falsă de pe `firma_profil_api` (24.08)."""
    out = []
    try:
        t = ast.parse(src)
    except SyntaxError:
        return [src]
    # [26.08.2026] DOCSTRINGUL nu e cod. O proza care pomeneste `UPDATE x` producea o tabela
    # inventata: instanta e chiar docstringul rutei de confirmare a adresei, din care a iesit
    # tabela `oarb`. E aceeasi clasa cu regula pe care o tine gardul rutei de raport Z — *un
    # comentariu care pomeneste INSERT n-are voie sa treaca drept scriere* — doar ca aici era in
    # instrument, nu in gard. Directia e ZGOMOTOASA (adauga tabele), deci se vede; nu si daca
    # tabela inventata se cheama ca una reala.
    docstringuri = set()
    for n in ast.walk(t):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            corp = getattr(n, "body", None)
            if corp and isinstance(corp[0], ast.Expr) and isinstance(corp[0].value, ast.Constant) \
                    and isinstance(corp[0].value.value, str):
                docstringuri.add(id(corp[0].value))
    for n in ast.walk(t):
        if id(n) in docstringuri:
            continue
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append(n.value)
        elif isinstance(n, ast.JoinedStr):
            out.append("".join(str(v.value) if isinstance(v, ast.Constant) else "{}"
                               for v in n.values))
    return out


def citeste_module():
    """Per modul din core/: tabele scrise, stări puse, refuzuri, atingerea exteriorului."""
    rez = {}
    cdir = os.path.join(RAD, "core")
    for f in sorted(os.listdir(cdir)):
        if not f.endswith(".py") or f.startswith("test_"):
            continue
        src = open(os.path.join(cdir, f), encoding="utf-8").read()
        tot = "\n".join(_siruri(src))
        scrie = {}
        for m in RE_W.finditer(tot):
            tab = m.group(2)
            if tab.lower() in ("set", "from", "into", "where"):
                continue
            scrie.setdefault(tab, set()).add(m.group(1).upper().split()[0])
        rez[f[:-3]] = {
            "scrie": {k: sorted(v) for k, v in sorted(scrie.items())},
            "stari": sorted({m.group(2) for m in RE_STARE.finditer(tot)}),
            "refuzuri": src.count("HTTPException(") + src.count("raise ValueError"),
            "retea": any(x in src for x in RETEA),
            "local": any(x in src for x in LOCAL),
        }
    return _prin_depozit(rez, cdir)


def _prin_depozit(rez, cdir):
    """UN SINGUR PAS IN PLUS, si numai catre stratul REPOSITORY declarat.

    [P7 · valul D2, 13.09.2026] Pana la P7, SQL-ul statea in modulul care il chema, deci „ce scrie
    modulul asta" se putea citi din sirurile lui. P7 a bagat un strat dedesubt: un use-case nu mai
    contine SQL, il cheama din `core/repo_*.py`. Masurat in ziua mutarii: adnotarea rutei
    `POST /tenants/{id}/facturi/{id}/trimite-spv` a trecut de la *„efactura_trimiteri
    (INSERT/UPDATE)"* la **nimic** — instrumentul nu mintea, dar tacea, si o tacere se citeste ca
    „ruta n-are efect".

    DE CE E INGUST DIN DOUA PARTI, si masurat. Pasul merge numai **de la** modulele declarate
    `USE_CASE` **catre** cele declarate `REPOSITORY`, amandoua citite din `core/straturi.py`. Prima
    forma, scrisa azi, il dadea oricarui modul care atinge un depozit — si **12 adnotari** s-au
    largit dintr-o data, `woocommerce` capatand `curs_bnr_zilnic` fiindca foloseste cursul BNR.
    Adevarat ca plafon, dar un plafon care creste asa nu mai deosebeste nimic: exact motivul pentru
    care `module_margine` se opreste la un pas. Ingustat, pasul acopera EXACT golul pe care l-a
    facut P7 — stratul nou, care prin contract n-are SQL propriu — si nimic altceva.

    *Cand o faza muta codul, instrumentele care il citeau se mut si ele, sau raporteaza despre o
    lume de dinainte.*

    Ce ramane adevarat: rezultatul e tot un PLAFON SUPERIOR, cu aceeasi eticheta ca inainte — alta
    functie din acelasi depozit poate scrie acolo fara ca use-case-ul s-o cheme.
    """
    import re as _re
    from core import straturi as _R
    nume_scurt = lambda cai: {os.path.basename(x)[:-3] for x in cai}
    depozite = sorted(nume_scurt(_R.module_din_strat(_R.REPOSITORY)) & set(rez))
    cazuri = sorted(nume_scurt(_R.module_din_strat(_R.USE_CASE)) & set(rez))
    assert depozite, "ANTI-VACUU: niciun modul declarat REPOSITORY — pasul in plus n-ar face nimic"
    assert cazuri, "ANTI-VACUU: niciun modul declarat USE_CASE — pasul in plus n-ar pleca de nicaieri"

    # [P7 · valul D4] PERECHEA NOMINALA: fiecare modul mosteneste scrierile depozitului LUI, adica
    # `repo_<acelasi nume>`. Fara ea, dupa D4 instrumentul tace despre 12 rute — nu minte, tace, iar
    # o tacere se citeste ca „ruta n-are efect". Nu largeste clasa: un modul nu capata prin ea decat
    # ce si-a dat singur, si numai daca perechea chiar exista.
    perechi = 0
    for nume, info in rez.items():
        pereche = "repo_%s" % nume
        if nume.startswith("repo_") or pereche not in rez:
            continue
        perechi += 1
        for tab, op in rez[pereche]["scrie"].items():
            info["scrie"][tab] = sorted(set(info["scrie"].get(tab, [])) | set(op))
        info["scrie"] = {k: info["scrie"][k] for k in sorted(info["scrie"])}
    assert perechi >= 30, "ANTI-VACUU: perechile modul↔depozit s-au rarit: %d" % perechi

    for nume in cazuri:
        info = rez[nume]
        try:
            src = open(os.path.join(cdir, nume + ".py"), encoding="utf-8").read()
        except OSError:
            continue
        for d in depozite:
            if not _re.search(r"\bfrom core import [^\n]*\b%s\b|\bcore\.%s\b" % (d, d), src):
                continue
            for tab, op in rez[d]["scrie"].items():
                info["scrie"][tab] = sorted(set(info["scrie"].get(tab, [])) | set(op))
        info["scrie"] = {k: info["scrie"][k] for k in sorted(info["scrie"])}
    return rez


def module_margine(mod):
    """Modulele-margine + cele care cheamă DIRECT o margine.

    Închiderea e de UN SINGUR PAS, deliberat: `etransport_send` nu importă `requests`,
    cheamă `spv_conector`, deci trebuie prins — dar o închidere completă face din orice
    modul care trimite un email o margine, și atunci clasa nu mai deosebește nimic.

    Calibrare anti-vacuu: dacă un modul din `MARGINI` nu mai există în `core/`, funcția
    ridică — altfel lista ar îmbătrâni tăcut și ar raporta verde despre o margine ștearsă.
    """
    lipsa = sorted(set(MARGINI) - set(mod))
    if lipsa:
        raise SystemExit("MARGINI numește module inexistente în core/: %s" % ", ".join(lipsa))
    gasite = set(MARGINI)
    cdir = os.path.join(RAD, "core")
    for k in mod:
        if k in gasite:
            continue
        # [P7 · valul use-case] Stratul USE_CASE nu intra in pasul de vecinatate. Un `core/uc_*.py`
        # e un SAC de corpuri de ruta si de helperi, nu un modul cu o tema: `uc_comun` are 60 de
        # functii, din care una trimite e-mailuri, iar pasul ar face din orice ruta care cere o
        # schema o „cale care atinge lumea din afara" (masurat: MANUAL 5 -> 13, fara ca vreo ruta sa
        # capete vreun efect). Ce cheama CORPUL rutei e deja in lista ei de module, deci o ruta care
        # chiar trimite un e-mail iese MANUAL pe drumul drept.
        if k.startswith("uc_"):
            continue
        try:
            src = open(os.path.join(cdir, k + ".py"), encoding="utf-8").read()
        except OSError:
            continue
        if any(re.search(r"\bfrom core import [^\n]*\b%s\b|\bcore\.%s\b" % (re.escape(m), re.escape(m)), src)
               for m in MARGINI):
            gasite.add(k)
    return gasite


# ============================================================
#  ACOPERIREA — nicio rută în afara inventarului
# ============================================================
def potriveste(norm, tipare):
    return any(re.search(t, norm) for t in tipare)


def acoperire(rute):
    per_traseu, orfane, dublate = {t[0]: [] for t in TRASEE}, [], []
    nedoc = []
    for r in rute:
        gasit = [t[0] for t in TRASEE if potriveste(r["norm"], t[2])]
        if len(gasit) > 1:
            dublate.append((r["metoda"], r["cale"], gasit))
        if gasit:
            per_traseu[gasit[0]].append(r)
            continue
        et = next((e for p, e in NEDOCUMENTARE if re.search(p, r["norm"])), None)
        if et:
            nedoc.append((r["metoda"], r["cale"], et))
        else:
            orfane.append((r["metoda"], r["cale"]))
    return per_traseu, orfane, dublate, nedoc


def clasifica(exterior, scrie):
    if exterior:
        return "MANUAL"
    if not scrie:
        return "PARTIAL"
    return "MECANIC"


def construieste(cu_db=False):
    rute = citeste_rute()
    mod = citeste_module()
    cunoscute = tabele_cunoscute()
    if cunoscute:
        for r in rute:
            r["scrie_inline"] = {k: v for k, v in r["scrie_inline"].items() if k in cunoscute}
        for info in mod.values():
            info["scrie"] = {k: v for k, v in info["scrie"].items() if k in cunoscute}
    ext = module_margine(mod)
    per_traseu, orfane, dublate, nedoc = acoperire(rute)
    firme = masoara_firme() if cu_db else firme_cunoscute()

    out = {"total_rute": len(rute), "orfane": orfane, "dublate": dublate,
           "nedocumentare": len(nedoc), "trasee": []}
    for tid, nume, tipare, tabele in TRASEE:
        rr = per_traseu[tid]
        mods = sorted({m for r in rr for m in r["module"]})
        scrise, stari, exterioare = {}, set(), []
        refuz = sum(r["refuzuri"] for r in rr)
        for r in rr:
            for tab, verbe in r["scrie_inline"].items():
                scrise.setdefault(tab, set()).update(verbe)
        for m in mods:
            info = mod.get(m)
            if not info:
                continue
            # [P7 · valul use-case] Niciun modul din stratul USE_CASE nu intra in PLAFONUL de
            # scrieri. Ele raman in lista de module — ruta chiar le atinge —, dar ca modul ar aduce
            # reuniunea scrierilor tuturor corpurilor pe care le tin (`uc_tenants` tine 254), si
            # traseul declaratiilor ar ajunge sa „scrie" in `bonuri` sau `chitante`. Atribuirea
            # precisa exista: corpul rutei ESTE functia din use-case, citita in `scrie_inline`.
            if not m.startswith("uc_"):
                for tab, verbe in info["scrie"].items():
                    scrise.setdefault(tab, set()).update(verbe)
            stari.update(info["stari"])
            refuz += info["refuzuri"]
            if m in ext:
                exterioare.append(m)
        t = {
            "id": tid, "nume": nume, "rute": len(rr),
            "mutante": sum(1 for r in rr if r["metoda"] in ("POST", "PUT", "PATCH", "DELETE")),
            "fara_rol": sum(1 for r in rr
                            if r["metoda"] in ("POST", "PUT", "PATCH", "DELETE")
                            and not r["roluri"] and not r["fine"] and r["garzi"]),
            "roluri": sorted({x for r in rr for x in r["roluri"]}),
            "fine": sorted({x for r in rr for x in r["fine"]}),
            "module": mods,
            "scrie": {k: sorted(v) for k, v in sorted(scrise.items())},
            "stari": sorted(stari), "refuzuri": refuz,
            "exterior": sorted(exterioare),
            "tabele_declarate": tabele,
        }
        t["clasa"] = clasifica(bool(exterioare), bool(scrise))
        if firme is not None:
            if not tabele:
                # NU e „zero firme". E „nu se poate ști din tabele" — traseul n-are tabelă
                # proprie (produce fără să persiste). Un necunoscut nu se rotunjește la
                # „știu că nu": vezi interdicția 32.
                t["firme"] = None
                t["firme_nr"] = None
            else:
                t["firme"] = sorted(sc for sc, n in firme.items()
                                    if any(n.get(tab) for tab in tabele))
                t["firme_nr"] = len(t["firme"])
        out["trasee"].append(t)
    return out


# ============================================================
#  REDAREA ÎN TRASEE.md — generata, nu scrisa de mana
# ============================================================
MARCA_START = "<!-- trasee:auto:start -->"
MARCA_STOP = "<!-- trasee:auto:stop -->"


def _rute_traseu(rute, tid):
    per, _, _, _ = acoperire(rute)
    return per[tid]


def redare_md(cu_db=False):
    """Blocul care intra intre marcaje in TRASEE.md.

    De ce GENERAT: 27 de trasee scrise de mana ar fi un al doilea loc in care traieste
    starea, iar al doilea loc se invecheste (PLAN_LUCRU, "Unde stau"). Asa, documentul
    poarta continutul, iar `core/test_trasee.py` verifica ca blocul din document e IDENTIC
    cu ce genereaza instrumentul. Doc si cod nu pot diverge tacit.
    """
    d = construieste(cu_db)
    rute = citeste_rute()
    per, _, _, _ = acoperire(rute)
    L = []
    A = L.append
    A(MARCA_START)
    A("")
    A("*Blocul de mai jos e **generat** cu `scripts/scan_trasee.py --md`, iar")
    A("`core/test_trasee.py` verifica sa fie identic cu ce genereaza instrumentul. Nu se")
    A("editeaza cu mana: o corectura se face in inventar si se regenereaza.*")
    A("")
    for t in d["trasee"]:
        A("### %s — %s" % (t["id"], t["nume"]))
        A("")
        A("**Clasa:** %s · **rute:** %d (din care schimba date: %d) · **refuzuri explicite:** %d"
          % (t["clasa"], t["rute"], t["mutante"], t["refuzuri"]))
        A("")
        # cine
        if t["roluri"] or t["fine"]:
            buc = []
            if t["roluri"]:
                buc.append("rol cerut: %s" % ", ".join("`%s`" % r for r in t["roluri"]))
            if t["fine"]:
                buc.append("drept fin: %s" % ", ".join("`%s`" % r for r in t["fine"]))
            A("**Cine:** %s. **Rute care schimba date fara nicio verificare de rol: %d din %d.**"
              % (" · ".join(buc), t["fara_rol"], t["mutante"]))
        else:
            A("**Cine:** nicio verificare de rol pe tot traseul — orice utilizator "
              "autentificat al cabinetului. **%d din %d rute care schimba date.**"
              % (t["fara_rol"], t["mutante"]))
        A("")
        # pasii = rutele, in ordinea caii
        A("**Pasii, din cod:**")
        A("")
        for r in sorted(per[t["id"]], key=lambda r: (r["cale"], r["metoda"])):
            g = ",".join(r["garzi"]) or "FARA GARDA"
            rol = (" rol:" + ",".join(r["roluri"])) if r["roluri"] else ""
            fin = (" drept:" + ",".join(r["fine"])) if r["fine"] else ""
            A("- `%s %s` — garda `%s`%s%s" % (r["metoda"], r["cale"], g, rol, fin))
        A("")
        if t["module"]:
            A("**Module:** %s" % ", ".join("`%s`" % m for m in t["module"]))
            A("")
        if t["scrie"]:
            A("**Scrie in:** %s" % " · ".join(
                "`%s` (%s)" % (k, "/".join(v)) for k, v in sorted(t["scrie"].items())))
            A("")
        else:
            A("**Scrie in: NIMIC.** Se produce si nu se pastreaza.")
            A("")
        if t["stari"]:
            A("**Stari puse:** %s" % ", ".join("`%s`" % x for x in t["stari"]))
            A("")
        if t["exterior"]:
            A("**Margine:** %s" % " · ".join(
                "`%s` (%s)" % (m, MARGINI[m]) for m in t["exterior"] if m in MARGINI))
            A("")
        if "firme_nr" in t:
            if t["firme_nr"] is None:
                A("**Firme care il pot exercita azi:** *nu se poate sti din date* — "
                  "traseul n-are tabela proprie.")
            elif t["firme_nr"] == 0:
                A("**Firme care il pot exercita azi: NICIUNA.**")
            else:
                A("**Firme care il pot exercita azi: %d** — %s"
                  % (t["firme_nr"], ", ".join("`%s`" % f for f in t["firme"])))
            A("")
    A(MARCA_STOP)
    return chr(10).join(L)


def schelet_verificari():
    """Scheletul lui `TRASEE_VERIFICARI.md`: fiecare traseu, fiecare pas, si sub el un LOC GOL
    in care Costin scrie ce trebuie sa fie adevarat dupa pasul ala.

    De ce un fisier SEPARAT, si nu blocul generat din Partea XII: acolo textul e generat si se
    compara caracter cu caracter, deci orice scriere de mana ar pica testul. Aici e invers —
    continutul e SCRIS de om, iar instrumentul doar verifica sa nu ramana pasi fara loc.
    """
    d = construieste()
    rute = citeste_rute()
    per, _, _, _ = acoperire(rute)
    L = []
    A = L.append
    A("# TRASEE — CE TREBUIE SA FIE ADEVARAT DUPA FIECARE PAS")
    A("")
    A("Al cincilea document, si singurul care NU se genereaza. `TRASEE.md` Partea XII spune")
    A("**ce face** fiecare pas — extras din cod. Aici se scrie **ce trebuie sa fie adevarat")
    A("dupa el** — iar aia nu se poate extrage din cod: codul spune ce s-a schimbat, nu ce")
    A("*trebuia* sa se schimbe.")
    A("")
    A("**Cum se completeaza.** Sub fiecare pas e un rand care incepe cu `- [ ]`. Se inlocuieste")
    A("cu propozitia care trebuie sa fie adevarata dupa pasul ala. Diferenta care conteaza")
    A("(`TRASEE.md` VII.5): *«butonul a functionat, coada a trecut de la 3 la 2»* e o")
    A("observatie; *«declaratia are stare depusa, cu autor si moment, iar verdictul de")
    A("validare e pastrat»* e o verificare.")
    A("")
    A("**Ce pazeste instrumentul aici:** ca niciun pas sa nu ramana fara loc. `--verificari`")
    A("NU rescrie ce s-a scris — listeaza doar ce lipseste. Un pas nou (o ruta noua) apare ca")
    A("lipsa in `core/test_trasee.py`, nu suprascrie nimic.")
    A("")
    A("---")
    A("")
    for t in d["trasee"]:
        A("## %s — %s" % (t["id"], t["nume"]))
        A("")
        A("*clasa %s · %d rute · %d schimba date · %s*"
          % (t["clasa"], t["rute"], t["mutante"],
             "nicio firma nu-l poate exercita azi" if t.get("firme_nr") == 0
             else ("nu se poate sti din date" if t.get("firme_nr") is None
                   else "%d firme il pot exercita azi" % t["firme_nr"])))
        A("")
        rr = sorted(per[t["id"]], key=lambda r: (r["cale"], r["metoda"]))
        citiri = [r for r in rr if r["metoda"] == "GET"]
        acte = [r for r in rr if r["metoda"] != "GET"]
        # Slot DOAR pe pasii care SCHIMBA ceva. Pe un GET, „ce trebuie sa fie adevarat dupa"
        # e vid prin constructie — n-a schimbat nimic. Citirile raman listate ca context.
        if citiri:
            A("*citiri (nu schimba nimic): %s*"
              % ", ".join("`%s`" % r["cale"] for r in citiri))
            A("")
        if not acte:
            A("**Traseul nu are niciun pas care schimba ceva.** Ce trebuie sa fie adevarat")
            A("dupa el e o proprietate a IESIRII, nu a unui pas:")
            A("")
            A("- [ ] ")
            A("")
            continue
        for r in acte:
            rol = ("rol:" + ",".join(r["roluri"])) if r["roluri"] else "**fara rol**"
            A("### `%s %s`" % (r["metoda"], r["cale"]))
            A("")
            A("*garda `%s` · %s%s*" % (",".join(r["garzi"]) or "FARA GARDA", rol,
                                       (" · scrie in " + ", ".join(sorted(r["scrie_inline"])))
                                       if r["scrie_inline"] else ""))
            A("")
            A("- [ ] ")
            A("")
    return chr(10).join(L)

def masoara_firme():
    """Rândurile din fiecare tabelă, pe fiecare firmă. Cere DB.

    Numără DOUĂ feluri de tabele, fiindcă altfel jumătate din trasee ies fals la zero:
      - tabelele din schema firmei (`tenant_0NN.facturi`);
      - tabelele PARTAJATE din `public` care poartă `tenant_id` — acolo trăiesc
        `declaratii_coada` și `declaratii_depuse`, deci traseul declarației arăta
        „nicio firmă" pe o instalare cu 55 de declarații depuse.
    """
    sys.path.insert(0, RAD)
    from core import db
    db.init_pool()
    rez = {}
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, schema_name FROM public.tenants ORDER BY id")
            firme = cur.fetchall()
            cur.execute("""SELECT table_schema, table_name FROM information_schema.tables
                           WHERE table_type='BASE TABLE'""")
            prez = {}
            for sc, t in cur.fetchall():
                prez.setdefault(sc, set()).add(t)
            # tabelele partajate din public care poartă tenant_id
            cur.execute("""SELECT table_name FROM information_schema.columns
                           WHERE table_schema='public' AND column_name='tenant_id'""")
            partajate = sorted({r[0] for r in cur.fetchall()})
            pe_tenant = {}
            for t in partajate:
                cur.execute('SELECT tenant_id, count(*) FROM public."%s" GROUP BY 1' % t)
                pe_tenant[t] = dict(cur.fetchall())
            for tid, sc in firme:
                rez[sc] = {}
                for t in sorted(prez.get(sc, ())):
                    cur.execute('SELECT count(*) FROM "%s"."%s"' % (sc, t))
                    rez[sc][t] = cur.fetchone()[0]
                for t in partajate:
                    rez[sc][t] = rez[sc].get(t, 0) + pe_tenant[t].get(tid, 0)
    return rez


def scrie_tabele():
    """Regenerează `scripts/trasee_tabele.json` din bază: numele reale ale tabelelor,
    din `public` și din prima schemă de tenant. Se rulează când apare o tabelă nouă."""
    sys.path.insert(0, RAD)
    from core import db
    db.init_pool()
    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT schema_name FROM public.tenants ORDER BY id LIMIT 1")
            r = cur.fetchone()
            scheme = ["public"] + ([r[0]] if r else [])
            cur.execute("""SELECT DISTINCT table_name FROM information_schema.tables
                           WHERE table_type='BASE TABLE' AND table_schema = ANY(%s)
                           ORDER BY 1""", (scheme,))
            tab = [x[0] for x in cur.fetchall()]
    json.dump({"scheme": scheme, "tabele": tab},
              open(CALE_TABELE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("scris %s: %d tabele din %s" % (CALE_TABELE, len(tab), ", ".join(scheme)))


def scrie_firme():
    """Regenereaza `scripts/trasee_firme.json` — cate randuri are fiecare firma in fiecare
    tabela. Se ruleaza cand se schimba datele de test, nu la fiecare rulare."""
    f = masoara_firme()
    json.dump({"firme": f}, open(CALE_FIRME, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1, sort_keys=True)
    print("scris %s: %d firme" % (CALE_FIRME, len(f)))


def antet_traseu(tid, d=None, per=None):
    """Randul de antet al unui traseu din `TRASEE_VERIFICARI.md`, GENERAT.

    A existat ca proza scrisa de mana, si a imbatranit: masurat pe 30.08.2026, **5 din 21** de
    antete scrise dadeau alte cifre decat instrumentul, iar al saselea (T05) fusese prins cu o zi
    inainte. Niciuna dintre ele n-a tipat — nimic nu le compara cu nimic.

    Regula, data de Costin dupa a doua instanta: *orice proza care reafirma un numar derivat ori se
    genereaza, ori se sterge.* Aici se genereaza, fiindca randul e util: spune dintr-o privire cat
    de mare e traseul si pe cate firme se poate exercita. `?` la firme nu e zero — inseamna ca
    traseul n-are tabela proprie, deci numarul nu se poate sti.
    """
    if d is None:
        d = construieste(True)
    if per is None:
        per, _o, _dub, _n = acoperire(citeste_rute())
    t = next(x for x in d["trasee"] if x["id"] == tid)
    p = per[tid]
    firme = t.get("firme_nr")
    return "*clasa %s · %d rute · %d schimba date · %s firme il pot exercita azi*" % (
        t["clasa"], len(p), sum(1 for x in p if x["metoda"] != "GET"),
        "?" if firme is None else firme)


def main():
    if "--tabele" in sys.argv:
        scrie_tabele()
        return 0
    if "--firme" in sys.argv:
        scrie_firme()
        return 0
    if "--loturi" in sys.argv:
        i = sys.argv.index("--loturi")
        nr = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 1
        print(redare_lot(nr))
        return 0
    if "--verifica-masurate" in sys.argv:
        i = sys.argv.index("--verifica-masurate")
        rele = verifica_masurate(sys.argv[i + 1] if len(sys.argv) > i + 1 else None)
        print("\n".join(rele) if rele else "masurate pe ruta: %d, dovada concorda" % len(MASURATE_PE_RUTA))
        return 1 if rele else 0
    if "--numara-pasi" in sys.argv:
        print(json.dumps(numara_pasi(), ensure_ascii=False))
        return 0
    if "--verificari" in sys.argv:
        print(schelet_verificari())
        return 0
    if "--md" in sys.argv:
        print(redare_md("--db" in sys.argv))
        return 0
    cu_db = "--db" in sys.argv
    d = construieste(cu_db)
    if "--json" in sys.argv:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return 0
    print("RUTE: %d · trasee: %d · rute ne-documentare: %d"
          % (d["total_rute"], len(d["trasee"]), d["nedocumentare"]))
    if d["orfane"]:
        print("\nRUTE ÎN AFARA INVENTARULUI (%d) — traseul nu le acoperă:" % len(d["orfane"]))
        for m, c in d["orfane"]:
            print("   %-6s %s" % (m, c))
    if d["dublate"]:
        print("\nRUTE ÎN DOUĂ TRASEE (%d):" % len(d["dublate"]))
        for m, c, g in d["dublate"]:
            print("   %-6s %-55s %s" % (m, c, ",".join(g)))
    print()
    cap = "%-4s %-8s %-4s %-4s %-4s %-5s %s" % ("id", "clasă", "rut", "mut", "f/r", "firme", "nume")
    print(cap)
    print("-" * len(cap))
    for t in d["trasee"]:
        print("%-4s %-8s %-4d %-4d %-4d %-5s %s"
              % (t["id"], t["clasa"], t["rute"], t["mutante"], t["fara_rol"],
                 "?" if t.get("firme_nr") is None else t.get("firme_nr", "-"), t["nume"]))
    from collections import Counter
    c = Counter(t["clasa"] for t in d["trasee"])
    print("\nCLASE: MECANIC %d · PARTIAL %d · MANUAL %d"
          % (c["MECANIC"], c["PARTIAL"], c["MANUAL"]))
    if cu_db:
        z = [t["id"] for t in d["trasee"] if t.get("firme_nr") == 0]
        n = [t["id"] for t in d["trasee"] if t.get("firme_nr") is None]
        print("TRASEE PE CARE NICIO FIRMĂ NU LE POATE EXERCITA AZI: %d — %s"
              % (len(z), " ".join(z)))
        print("TRASEE FĂRĂ TABELĂ PROPRIE (nu se poate ști din date): %d — %s"
              % (len(n), " ".join(n)))
    return 0


# ============================================================
#  LOTURI DE VERIFICARE  (--loturi N)
# ============================================================
# Cerut de Costin (25.08.2026): *"Format: traseu \u00b7 pas \u00b7 ce face pasul. Incepe cu traseele care
# ating o iesire care se depune."* Motivul lotizarii, in cuvintele lui: *"190 intr-un mesaj nu se
# pot citi cu atentie."*
#
# E GENERAT, nu scris: daca apare o ruta noua, lotul in care cade se schimba singur. O lista
# scrisa de mana ar imbatrani tacut - exact ce pazeste `test_trasee`.
_GEN_DECL = ("d100", "d101", "d107", "d112", "d177", "d205", "d207", "d212", "d224", "d300",
             "d301", "d307", "d311", "d390", "d394", "d402", "d406", "d710", "duk", "coada_api",
             "declaratii_api", "efactura_send", "efactura_import", "etransport_send",
             "spv_conector", "spv_receive")


def _efect_declarat(fn):
    """Ce IESE dintr-o rută care nu scrie în nicio tabelă cunoscută.

    Trei surse, în ordinea în care răspund la «ce iese»: cheile dicționarului întors · apelul a
    cărui valoare se întoarce · faptul că livrează un fișier. Niciuna nu inventează: toate se
    citesc din AST-ul rutei. Unde nu dă nimic, se scrie că nu se poate deriva — «se verifică prin
    efect» spune că EXISTĂ un efect, nu CARE e, deci nu e o descriere din care se poate scrie o
    verificare (Costin, 25.08.2026)."""
    def _prin_inveli(v):
        """Trece prin `_raspuns(...)` — învelișul de serializare nu schimbă CE iese.

        [P5 val 1b] Cele 12 rute care întorc liste mari își construiesc singure răspunsul, ca
        `jsonable_encoder` să se execute pe firul handler-ului, nu pe buclă. Învelișul e
        transparent pentru întrebarea „ce iese": conținutul e chiar argumentul lui. Fără pasul
        ăsta, adnotările lor ar fi devenit «întoarce `_raspuns`» — mai sărace decât înainte, și
        nu fiindcă ruta ar face mai puțin.
        """
        while (isinstance(v, ast.Call) and isinstance(v.func, ast.Name)
               and v.func.id == "_raspuns" and v.args):
            v = v.args[0]
        return v

    chei, apeluri, fisier = [], [], False
    corp = ast.unparse(fn).lower()
    if any(m in corp for m in ("content-disposition", "fileresponse", "application/pdf",
                               "application/zip", "media_type")):
        fisier = True
    for n in ast.walk(fn):
        if not isinstance(n, ast.Return) or n.value is None:
            continue
        v = _prin_inveli(n.value)
        if isinstance(v, ast.Dict):
            for k in v.keys:
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    chei.append(k.value)
        elif isinstance(v, ast.Call):
            f = v.func
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                apeluri.append("%s.%s" % (f.value.id, f.attr))
            elif isinstance(f, ast.Name):
                apeluri.append(f.id)
    parti = []
    if fisier:
        parti.append("livreaza un fisier")
    if chei:
        parti.append("intoarce {%s}" % ", ".join(sorted(set(chei))[:8]))
    if apeluri:
        parti.append("intoarce ce da %s" % ", ".join("`%s()`" % a for a in sorted(set(apeluri))[:3]))
    return " · ".join(parti)


def _atinge_o_iesire(t):
    """Traseul ajunge la ceva care se DEPUNE sau pleaca in afara?

    Trei semne, oricare ajunge: scrie in coada/depuse \u00b7 are un modul de generator de declaratie
    sau de canal \u00b7 e declarat MARGINE. Nu e o judecata - sunt campuri deja masurate."""
    if set(t["scrie"]) & {"declaratii_coada", "declaratii_depuse"}:
        return True
    if any(m in _GEN_DECL for m in t["module"]):
        return True
    return bool(t.get("exterior"))


def _garda_scrisa(r):
    """Garda unui pas, in forma in care o citeste omul: `garda X · rol:a,b · drept:c`.

    Aceeasi compunere ca in scheletul din TRASEE_VERIFICARI.md — un singur fel de a numi garda,
    ca sa nu existe doua descrieri ale aceluiasi lucru in doua fisiere."""
    parti = ["garda `%s`" % (",".join(r["garzi"]) or "FARA GARDA")]
    parti.append(("rol:" + ",".join(r["roluri"])) if r["roluri"] else "**fara rol**")
    if r.get("fine"):
        parti.append("drept:" + ",".join(r["fine"]))
    return " · ".join(parti)


def pasii_ordonati():
    """[(traseu_id, traseu_nume, metoda, cale, ce_face, garda)] - pasii, cu traseele de iesire intai.

    Un pas = o ruta care SCHIMBA ceva. Acelasi criteriu ca la scheletul din TRASEE_VERIFICARI.md,
    ca sa nu existe doua definitii ale lui "pas".

    "Ce face pasul" se compune din trei surse, in ordinea in care sunt de incredere: prima fraza
    din docstring (scrisa de om), tabelele in care se scrie (masurate din SQL - si ale rutei, si
    ale modulului chemat), si modulul prin care trece. Prima forma arata doar SQL-ul din ruta, iar
    pentru rutele care deleaga scria "ce scrie nu e vizibil" - adevarat despre ruta, inutil pentru
    cine trebuie sa scrie verificarea.
    """
    rute = citeste_rute()
    per_traseu, _o, _d, _n = acoperire(rute)
    arbore = ast.parse(open(os.path.join(RAD, "main.py"), encoding="utf-8").read())
    noduri = {x.name: x for x in ast.walk(arbore)
              if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))}
    mod = citeste_module()
    # Acelasi filtru pe tabele CUNOSCUTE ca in `construieste`: fara el, regexul de SQL intoarce si
    # fragmente (`factur`, `validata` - o valoare de stare luata drept nume de tabel). Un nume de
    # tabel inventat intr-o lista de verificat e mai rau decat o absenta: cere sa se verifice ceva
    # ce nu exista.
    cunoscute = tabele_cunoscute()
    if cunoscute:
        for r in rute:
            r["scrie_inline"] = {k: v for k, v in r["scrie_inline"].items() if k in cunoscute}
        for info in mod.values():
            info["scrie"] = {k: v for k, v in info["scrie"].items() if k in cunoscute}
    d = construieste(False)
    dupa_id = {t["id"]: t for t in d["trasee"]}
    ordine = ([t for t in d["trasee"] if _atinge_o_iesire(t)]
              + [t for t in d["trasee"] if not _atinge_o_iesire(t)])
    pasi = []
    for t in ordine:
        for r in per_traseu[t["id"]]:
            if r["metoda"].upper() not in ("POST", "PUT", "PATCH", "DELETE"):
                continue
            # [26.08.2026] Cele doua feluri de scriere nu se mai amesteca intr-un singur „scrie".
            # PROPRIU = SQL gasit in CORPUL rutei: masurat pe calea pe care ruta chiar o parcurge.
            # MOSTENIT = reuniunea tabelelor scrise ORIUNDE in modulele pe care ruta le atinge:
            # un PLAFON SUPERIOR, nu o masuratoare — alta functie din acelasi modul poate scrie
            # acolo fara ca ruta asta s-o cheme. Masurat: din 192 de pasi, 65 au scrieri proprii,
            # 108 doar mostenite, 19 niciuna. Instanta care a scos diferenta la iveala: cele patru
            # rute de `/incarca`, cu docstring „nu salveaza", care chiar nu scriu nimic — dar
            # aparau ca scriu `solduri_initiale`, `salariati`, `articole`, `miscari_stoc`.
            # Cine scrie verificarea trebuie sa stie care e care: pe un plafon superior nu se
            # poate scrie „dupa pas exista rand in X" ca aserttiune.
            propriu = {tab: set(op) for tab, op in r.get("scrie_inline", {}).items()}
            mostenit, prin = {}, []
            for m in r["module"]:
                # [P7 · valul use-case] Niciun modul din stratul USE_CASE nu intra in PLAFON:
                # scrierile lor sunt deja atribuite precis, pe functia chemata, in `scrie_inline`.
                # Ca module ar aduce reuniunea corpurilor pe care le tin (`uc_tenants`: 254).
                if m.startswith("uc_"):
                    continue
                info = mod.get(m)
                if not info or not info.get("scrie"):
                    continue
                prin.append(m)
                for tab, op in info["scrie"].items():
                    if tab not in propriu:
                        mostenit.setdefault(tab, set()).update(op)
            _lista = lambda d: " · ".join("%s (%s)" % (tab, "/".join(sorted(op)))
                                          for tab, op in sorted(d.items()))
            parti = []
            if r.get("doc"):
                parti.append(r["doc"])
            masurat = MASURATE_PE_RUTA.get((r["metoda"].upper(), r["cale"]))
            if masurat:
                # [17.5-U757, AC684] masurat pe ruta: plafonul modulului nu se mai atribuie pasului (tabelele lui raman numite, ca neatribuite)
                felul, scrise = masurat
                ce = ("scrie " + ", ".join(scrise)) if scrise else "zero scrieri pe intrare valida"
                parti.append("masurat pe ruta (17.5-U757, AC684): %s, %s" % (felul, ce))
                if mostenit:
                    parti.append("plafonul modulului NEATRIBUIT rutei (scris de functii vecine, neapelate): " + ", ".join(sorted(mostenit)))
                pasi.append((t["id"], dupa_id[t["id"]]["nume"], r["metoda"].upper(),
                             r["cale"], " — ".join(parti), _garda_scrisa(r)))
                continue
            if propriu:
                parti.append("scrie " + _lista(propriu))
            if mostenit:
                parti.append("poate atinge, prin modul (PLAFON, nemasurat pe ruta): " + _lista(mostenit))
            if prin:
                parti.append("prin " + ", ".join("`%s`" % m for m in prin))
            if not parti:
                ef = _efect_declarat(noduri.get(r["fn"])) if noduri.get(r["fn"]) else ""
                parti.append(ef or "EFECTUL NU SE POATE DERIVA DIN COD — pas fara "
                             "verificare derivabila")
            pasi.append((t["id"], dupa_id[t["id"]]["nume"], r["metoda"].upper(),
                         r["cale"], " — ".join(parti), _garda_scrisa(r)))
    return pasi


def numara_pasi(pasi=None):
    """[17.5-U757, AC684 / R53] Numaratoarea pasilor dupa felul descrierii, derivata din `pasii_ordonati` (nu scrisa de mana):
    `proprii` = au SQL pe ruta; `doar_mostenite` = numai plafonul modulului (restul R53); `niciuna`; `masurate` = MASURATE_PE_RUTA."""
    pasi = pasi if pasi is not None else pasii_ordonati()
    n = {"total": len(pasi), "proprii": 0, "doar_mostenite": 0, "niciuna": 0, "masurate": 0}
    for _t, _n, _m, _c, ce, _g in pasi:
        if ce.startswith("masurat pe ruta") or " — masurat pe ruta (" in ce:
            n["masurate"] += 1
        elif ce.startswith("scrie ") or " — scrie " in ce:
            n["proprii"] += 1
        elif "poate atinge, prin modul" in ce:
            n["doar_mostenite"] += 1
        else:
            n["niciuna"] += 1
    return n


def redare_lot(nr, marime=30):
    pasi = pasii_ordonati()
    n_loturi = (len(pasi) + marime - 1) // marime
    if nr < 1 or nr > n_loturi:
        return "lot inexistent: sunt %d loturi (%d pasi)" % (n_loturi, len(pasi))
    bucata = pasi[(nr - 1) * marime:nr * marime]
    out = ["LOTUL %d din %d \u2014 %d pasi din %d" % (nr, n_loturi, len(bucata), len(pasi)), ""]
    ultim = None
    for tid, tnume, met, cale, ce, garda in bucata:
        if tid != ultim:
            out.append("")
            out.append("## %s \u2014 %s" % (tid, tnume))
            out.append("")
            ultim = tid
        out.append("- **`%s %s`**" % (met, cale))
        out.append("  *%s*" % garda)
        out.append("  *ce face: %s*" % ce)
        out.append("  - [ ] ")
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main())
