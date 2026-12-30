---
title: Cum se depune declarația 100 pentru impozitul pe profit trimestrial?
description: D100 pentru impozitul pe profit se depune trimestrial (trimestrele I-III), până pe 25 ale lunii următoare; iConta.eu o cere firmelor pe regim de profit în calendar, pe semafor și la restanțe.
published: 2026-09-22
modified: 2026-12-30
poarta: v1
---

# Cum se depune declarația 100 pentru impozitul pe profit trimestrial?

Depunerea D100 pentru impozitul pe profit privește numai trimestrele I–III; trimestrul IV se definitivează în D101. În iConta.eu, pentru firmele pe regim de profit, D100 apare automat în lista de urmărire, ca la impozitul micro, pe fiecare din cele trei trimestre.

## Temeiul legal

::: ghid-temei
**CF art. 41 alin. (1):**
> „Calculul, declararea și plata impozitului pe profit, cu excepțiile prevăzute de prezentul articol, se
> efectuează trimestrial, până la data de 25 inclusiv a primei luni următoare încheierii trimestrelor I-III.
> Definitivarea și plata impozitului pe profit aferent anului fiscal respectiv se efectuează până la
> termenul de depunere a declarației privind impozitul pe profit prevăzut la art. 42."
— sursă: [Legea nr. 227/2015 privind Codul fiscal](https://legislatie.just.ro/Public/DetaliiDocument/171282)

**OPANAF 587/2016, Anexa 4, Cap. I, pct. 1.2 lit. c):**
> „Trimestrial, pentru obligațiile de plată reprezentând: ... c) impozitul pe profit datorat de persoane
> juridice române și persoanele juridice străine, altele decât cele prevăzute la lit. a) și b), precum și
> de către persoanele juridice cu sediul social în România, înființate potrivit legislației europene
> (trimestrele I-III);"
— sursă: [OPANAF nr. 587/2016 pentru aprobarea modelului și conținutului formularelor utilizate pentru declararea impozitelor și taxelor cu regim de stabilire prin autoimpunere sau reținere la sursă](https://legislatie.just.ro/Public/DetaliiDocument/175662)

**Structura tehnică D100, nomenclator poz. 2, cod 103:**
> „2. 103 (poz.2) Impozit pe profit/plăți anticipate în contul impozitului pe profit anual datorat
> /datorate de persoane juridice române, altele decât cele de la pct.1, precum și de persoanele juridice
> cu sediul social în România, înființate potrivit legislației europene — art.13 și 41 din Legea
> nr.227/2015 privind Codul fiscal — 5503 — T ... a) pt. plăți anticipate trim.I,II,III: 25 a lunii
> următoare per. de raportare — 25LU; b) pt. plăți anticipate trim.IV: 25 a lunii de sfârșit (LS) din
> anul de raportare — 25LS"
— sursă: 
:::

## Pașii de depunere pentru trimestrele I-III

Pentru trimestrele I-III, termenul legal e ferm: 25 a lunii următoare încheierii trimestrului (25 aprilie, 25 iulie, 25 octombrie). Suma se calculează pe rezultatul fiscal cumulat de la 1 ianuarie, cu cota de 16%, minus impozitul deja declarat pe trimestrele anterioare ale anului.

Pentru firmele pe regim „profit”, aplicația adaugă D100 la lista de urmărit pe fiecare din trimestrele I–III: apare în calendarul de termene, pe semafor și, dacă termenul a trecut fără depunere, la restanțe — și pe un trimestru cu pierdere, când se declară 0. Dacă regimul fiscal al firmei nu e completat în vectorul fiscal, nici D100, nici D101 nu pot fi determinate corect — completați regimul fiscal înainte de a genera declarații.

Trimestrul IV se tratează după regim. În regimul obișnuit, D100 se depune pentru trimestrele I–III, iar trimestrul IV se definitivează prin declarația anuală D101 (art. 41 alin. (1)). În regimul opțional cu plăți anticipate, avansul pentru trimestrul IV are termenul nominal 25 decembrie și termenul efectiv 21 decembrie, iar dacă 21 decembrie e zi nelucrătoare, ultima zi lucrătoare dinaintea ei (art. 155 alin. (2) din Codul de procedură fiscală). Faptul că structura tehnică D100 acceptă o obligație cod 103 pentru luna 12 nu stabilește, singur, obligația legală. În fluxul obișnuit de calcul trimestrial al profitului, iConta.eu refuză generarea pentru trimestrul IV și indică definitivarea prin D101. Motorul XML poate construi separat o obligație 103 pentru luna 12. O dată acceptată de validator nu amână scadența fiscală. Avansul din regimul opțional se stabilește separat, în afara aplicației.

## Ce se greșește în practică

- Se calculează suma pe profitul contabil, fără ajustările fiscale ale perioadei și fără pierderea fiscală de recuperat din anii anteriori.
- Se ignoră termenul, ceea ce duce direct la penalități de întârziere.
- Se calculează scadența trimestrului IV după regula generică „25 a lunii următoare” fără să se țină cont de regimul firmei. Pentru micro, trimestrul IV 2026 are termen 25 ianuarie 2027 (excepția de 25 iunie s-a aplicat până la anul 2025 inclusiv). Pentru impozitul pe profit cu plăți anticipate și an calendaristic, termenul efectiv pentru trimestrul IV 2026 este 21 decembrie 2026.
- Nu se depune D100 pe pierdere cumulată, pe motiv că nu e nimic de plată — declarația se depune și atunci, cu 0 la impozitul pe profit (OPANAF 587/2016, anexa 4, pct. 3.1.2).

## Ce face iConta.eu

Pentru o firmă pe regim „profit”, aplicația cere D100 (cod 103) pe trimestrele I–III, cu scadență 25 a lunii următoare trimestrului, și o arată în calendarul de termene, pe semafor și, după termen, la restanțe. Pe trimestrul IV nu apare D100: impozitul anului se definitivează în D101, cu termen 25 iunie anul următor.

Suma de plată pornește de la rezultatul fiscal cumulat de la 1 ianuarie: veniturile minus cheltuielile din contabilitate, plus ajustările fiscale pe care le scrii, pe trimestrul în care s-au produs, în ecranul „Registrul de evidență fiscală” al firmei, secțiunea „Ajustări fiscale” (cheltuieli nedeductibile, venituri neimpozabile, deduceri), minus pierderea fiscală din anii anteriori, recuperată cel mult 70% (CF art. 31 alin. (1)). Din impozitul cumulat de 16% se scade ce s-a declarat deja pe trimestrele anterioare ale anului — inclusiv trimestrele declarate în programul folosit înainte de preluarea firmei, aduse cu suma lor în istoricul declarațiilor, la migrare. Dacă un trimestru anterior e consemnat ca depus, dar fără suma declarată, aplicația nu calculează D100 și îți cere să completezi suma în Migrare › Istoric declarații; nu presupune 0.

[iConta.eu](/)
