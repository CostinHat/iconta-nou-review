---
title: Cum se declară impozitul micro trimestrial?
description: Impozitul micro se declară prin D100 până pe 25 ale lunii următoare fiecărui trimestru, inclusiv trimestrul IV (25 ianuarie anul următor). Excepția de 25 iunie, provenită din OUG 153/2020, s-a aplicat doar până în anul de raportare 2025 inclusiv.
published: 2026-09-22
modified: 2026-12-30
poarta: v1
---

# Cum se declară impozitul micro trimestrial?

Pentru toate cele patru trimestre din 2026, impozitul micro se declară și se plătește până pe 25 a lunii următoare trimestrului; pentru trimestrul IV 2026, până pe 25 ianuarie 2027. Separat, pentru trimestrul IV a existat o derogare până la anul 2025 inclusiv (25 iunie), care încă generează confuzie.

## Temeiul legal

::: ghid-temei
**CF art. 51 alin. (1):**
> „Cota de impozit pe veniturile microîntreprinderilor este de 1%."
— sursă: [Legea nr. 227/2015 privind Codul fiscal](https://legislatie.just.ro/Public/DetaliiDocument/171282)

**OPANAF 587/2016, Anexa 4, Cap. I, pct. 1.2 lit. d):**
> „impozit pe veniturile microîntreprinderilor. Pe perioada aplicării prevederilor art. I din Ordonanța de
> urgență a Guvernului nr. 153/2020, pentru contribuabilii plătitori de impozit pe veniturile
> microîntreprinderilor, prin derogare de la prevederile art. 56 din Codul fiscal, termenul pentru
> depunerea declarației aferente trimestrului IV este până la data de 25 iunie inclusiv a anului
> următor;"
— sursă: [OPANAF nr. 587/2016 pentru aprobarea modelului și conținutului formularelor utilizate pentru declararea impozitelor și taxelor cu regim de stabilire prin autoimpunere sau reținere la sursă](https://legislatie.just.ro/Public/DetaliiDocument/175662)

**Structura tehnică D100, nomenclator poz. 5, cod 121:**
> „5. 121 (poz.5) Impozit pe veniturile microîntreprinderilor ... art.47 și 56 din Legea nr.227/2015
> privind Codul fiscal — 5503 — T ... 25 a lunii următoare perioadei de raportare. Excepție: scadența
> 25.06.an+1 pentru trim.IV an (până în anul de raportare 2025 inclusiv). Exemplu: Excepție 25.06.2022
> pentru trim.IV 2021"
— sursă: 
:::

## Termenele, trimestru cu trimestru

Pentru toate cele patru trimestre se aplică regula generală din Codul fiscal art. 56 alin. (1): 25 a lunii următoare încheierii trimestrului (25 aprilie, 25 iulie, 25 octombrie, iar pentru **trimestrul IV 25 ianuarie anul următor**). Excepția de 25 iunie a existat doar pe perioada de aplicare a OUG 153/2020 (anii de raportare 2021-2025) și nu se mai aplică pentru trimestrul IV 2026.

Structura oficială ANAF a D100 limitează explicit această excepție „până în anul de raportare 2025 inclusiv”, iar temeiul ei — art. I din OUG 153/2020 — s-a aplicat doar în perioada 2021-2025. Începând cu trimestrul IV 2026 se revine la regula generală de 25 ianuarie anul următor (Codul fiscal art. 56 alin. (1)); nu mai există temei pentru termenul de 25 iunie.

**Atenție la datele din aplicație pentru trimestrul IV 2026:** termenul legal este 25 ianuarie 2027. Dacă declarația generată arată 25 iunie 2027, verifică înainte de depunere și nu amâna plata după 25 ianuarie 2027.

## Ce se greșește în practică

- Se presupune că excepția de 25 iunie (valabilă doar până în anul de raportare 2025) se mai aplică și pentru trimestrul IV 2026 sau ulterior, deși temeiul ei (OUG 153/2020) a expirat.
- Se amână plata și depunerea până la 25 iunie 2027 pe baza datei tehnice din XML. Pentru T4 2026 respectă termenul legal de 25 ianuarie 2027.
- Se depune declarația pe bază zero (fără venituri în trimestru), deși structura oficială nu permite un XML fără nicio obligație pozitivă.
- Se confundă cota (obligatorie doar pentru cod 121) cu alte câmpuri ale declarației, completând-o greșit pentru alte obligații.

## Ce face iConta.eu

Aplicația, funcția „scadența”, pune 25 a lunii următoare pentru trimestrele I-III, iar pentru trimestrul IV al impozitului micro (cod 121) pune în declarație 25 iunie anul următor, dată pe care o cere validatorul oficial ANAF al declarației. Pentru trimestrul IV 2025 data este corectă. Pentru trimestrul IV 2026 ea nu corespunde Codului fiscal art. 56 alin. (1), potrivit căruia termenul este 25 ianuarie 2027; aplicația afișează acest termen legal într-un avertisment pe ecran. Cota de 1% (poziția 17a din formular) e completată automat doar pentru cod 121, conform cerinței structurii oficiale.

**De reținut:** lista de obligații din aplicație poate arăta 25 ianuarie, iar declarația D100 generată 25 iunie. Pentru trimestrul IV 2026 respectă data de 25 ianuarie 2027.

[iConta.eu](/)
