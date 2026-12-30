---
title: "Noutăți 2026 la digitalizarea ANAF: e-Factura, e-TVA, e-Transport"
description: "Termenul de transmitere pentru RO e-Factura, calendarul suspendării RO e-TVA și mecanismul codului UIT la RO e-Transport, valabile în 2026."
published: 2026-09-24
modified: 2026-12-30
poarta: v1
---

# Noutăți 2026 la digitalizarea ANAF: e-Factura, e-TVA, e-Transport

Trei dintre sistemele digitale ale ANAF au reguli care s-au schimbat sau au ajuns la un moment de tranziție în 2026: termenul de transmitere pentru RO e-Factura a devenit de 5 zile lucrătoare, dar cu un calcul precizat legal; suspendarea unor obligații RO e-TVA a încetat pentru majoritatea contribuabililor la 1 ianuarie 2026, dar a fost prelungită separat pentru plătitorii de TVA la încasare; iar RO e-Transport continuă să funcționeze pe codul UIT, valabil 5 zile calendaristice de la data declarată pentru începerea transportului (15 zile în unele cazuri).

## Temeiul legal

::: ghid-temei
„Termenul-limită pentru transmiterea facturilor în sistemul național privind factura electronică RO e-Factura este de 5 zile lucrătoare de la data emiterii facturii, dar nu mai târziu de 5 zile lucrătoare de la data-limită pentru emiterea facturii prevăzută la art. 319 alin. (16) din Legea nr. 227/2015 [...]. Calculul termenului-limită se efectuează conform Regulamentului (CEE, Euratom) nr. 1182/71 al Consiliului din 3 iunie 1971 privind stabilirea regulilor care se aplică termenelor, datelor și expirării termenelor."
— OUG 89/2025, art. X pct. 2 (modifică art. 10 alin. (7) din OUG 120/2021) (sursă: [OUG nr. 89/2025 pentru modificarea și completarea Legii nr. 227/2015 privind Codul fiscal](https://legislatie.just.ro/Public/DetaliiDocument/305817))
:::

Pentru RO e-TVA, textul distinge două situații:

- **Regula generală**: „suspendarea prevederilor din Ordonanța de urgență a Guvernului nr. 70/2024 [...] care reglementează transmiterea răspunsurilor de către contribuabili la «Notificarea de conformare RO e-TVA», precum și a celor referitoare la transmiterea acestei notificări către persoanele impozabile care aplică sistemul TVA la încasare încetează la data de 1 ianuarie 2026" (OUG 89/2025).
- **Excepția TVA la încasare**: „În cazul persoanelor impozabile care aplică sistemul TVA la încasare conform art. 282 alin. (3)-(8) din Legea nr. 227/2015, aplicarea dispozițiilor art. 5 și 8 din Ordonanța de urgență a Guvernului nr. 70/2024 [...] se suspendă până la data de 30 septembrie 2026" (OUG 89/2025) — pentru acest grup, obligația de a răspunde la notificarea de conformare rămâne suspendată câteva luni în plus față de restul contribuabililor.

Pentru RO e-Transport, mecanismul de bază (necontestat, în vigoare) e codul UIT:

::: ghid-temei
„11. cod UIT - codul unic generat de Sistemul RO e-Transport prin intermediul căruia se identifică bunurile aferente fiecărei relații comerciale care face obiectul transportului de bunuri cu risc fiscal ridicat; [...]
(2) Termenul de valabilitate a codului UIT este de 5 zile calendaristice, respectiv de 15 zile calendaristice în cazul achizițiilor intracomunitare de bunuri, precum și în cazul operațiunilor comerciale prevăzute la art. 2 pct. 9 lit. g) și j) [...] începând cu data declarată pentru începerea transportului."
— OUG 41/2022, art. 2 pct. 11 și art. 11 alin. (2) (sursă: [OUG nr. 41/2022 pentru instituirea Sistemului național RO e-Transport](https://legislatie.just.ro/Public/DetaliiDocument/253801))
:::

## Ce se greșește în practică

- Se calculează termenul de 5 zile lucrătoare de la data emiterii facturii fără să se verifice și limita a doua din text — „nu mai târziu de 5 zile lucrătoare de la data-limită pentru emiterea facturii" — care poate scurta termenul efectiv dacă factura a fost emisă cu întârziere față de operațiune.
- Se presupune că, de la 1 ianuarie 2026, toți contribuabilii răspund la notificările de conformare RO e-TVA — pentru plătitorii de TVA la încasare, obligația respectivă rămâne suspendată până la 30 septembrie 2026.
- Se folosește un cod UIT după expirare. Valabilitatea este de 5 zile calendaristice de la data declarată de începere, respectiv 15 zile la achizițiile intracomunitare și la operațiunile de la art. 2 pct. 9 lit. g) și j).

## Ce face iConta.eu

**e-Factura SPV complet („e-Factura SPV complet”)**: aplicația trimite automat facturile emise în SPV, cu reîncercare la indisponibilitate ANAF, și urmărește starea trimiterii (recipisă/erori); primește și facturile de la furnizori din SPV, transformându-le automat în ciornă de NIR/cheltuială, validată însă de om (mecanism „four-eyes": mașina propune, contabilul confirmă contul și validează).

**e-Transport („Trimitere e-Transport direct în SPV”)**: iConta.eu trimite datele notificării în SPV, iar codul UIT este generat de sistemul ANAF. Aplicația are o „gardă de timp”: trimiterea e blocată dacă declararea e cu mai mult de 3 zile înainte sau după expirare, cu motivul afișat. Verifică încadrarea operațiunii înainte de a folosi termenul afișat. Pentru achizițiile intracomunitare și operațiunile de la art. 2 pct. 9 lit. g) și j) din OUG 41/2022, codul UIT este valabil 15 zile calendaristice, inclusiv ziua declarată de început. Pentru celelalte operațiuni monitorizate se aplică 5 zile. Dacă aplicația indică alt termen, verifică tipul ales și sesizează suportul. Valabilitatea codului nu prelungește termenul de declarare de la art. 11 alin. (1).

**e-TVA**: iConta.eu nu are un modul dedicat de generare sau răspuns automat la notificarea de conformare RO e-TVA — regulile de mai sus rămân, pentru moment, informație de conformitate pe care contabilul o gestionează prin canalele oficiale ANAF.

[iConta.eu](/)
