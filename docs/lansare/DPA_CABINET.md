# Contract de împuternicire (DPA) — cabinet ↔ iConta.eu

**Model, versiunea 1.0 · 15 decembrie 2026** · temei: Regulamentul (UE) 2016/679 („GDPR”), art. 28 alin. (3)

> Statutul documentului: **model disponibil**, redactat din serviciul real (codul și infrastructura iConta.eu la 15.12.2026). Nu e încă **revizuit juridic** și nu e un **exemplar semnat**. Exemplarul semnat se încheie cu fiecare cabinet, completat cu datele de la secțiunea „Părțile”, și se păstrează de ambele părți. Revizuirea juridică se consemnează în `LANSARE.md` (secțiunea 1).

## Cum se pune la dispoziție

[17.5-Z28, decizia arhitectului E, 28.12.2026] Acordul se încheie în aplicație, înainte de lucrul cu datele firmelor (Termenii și condițiile, pct. 8): (1) șeful cabinetului primește, în fereastra «Acord de prelucrare a datelor», acest model completat cu datele cabinetului (denumirea, CUI-ul și sediul din datele de facturare, numele lui ca reprezentant); (2) declară că are dreptul să îl încheie în numele cabinetului și îl acceptă; (3) aplicația păstrează PDF-ul rezultat, cu versiunea, data și ora serverului, persoana, funcția ei și amprenta SHA-256 a textului acceptat; (4) exemplarul se descarcă oricând de cabinet (Setări cont › Abonament) și de administratorul platformei (fișa cabinetului). La un cabinet existent numai șeful e oprit până la acceptare (exportul, Termenii și suportul rămân accesibile); la un cabinet nou nimeni nu lucrează cu datele firmelor înainte de acceptare. La cerere, la contact@iconta.eu, exemplarul se poate semna și pe hârtie.

## 1. Părțile

- **Operatorul**: cabinetul de contabilitate ……………… (denumire, CUI, sediu, reprezentant), care folosește Platforma pentru evidența firmelor-client.
- **Persoana împuternicită**: S.C. FISCALOS ICONTA S.R.L., București, sector 1, Str. Paris nr. 26, ap. 2, J2026044762007, CUI 55229657, contact@iconta.eu („iConta”).

## 2. Obiectul, durata, natura și scopul prelucrării (art. 28 alin. (3) teza I)

- **Obiect**: găzduirea și prelucrarea, în Platforma iConta.eu, a evidenței contabile și fiscale a firmelor-client ale operatorului.
- **Durata**: cât timp e în vigoare contractul de serviciu (Termeni și condiții, pct. 17); la încetare se aplică secțiunea 10.
- **Natura**: stocare, organizare, calcul (note contabile, state de plată, declarații), generare de documente, transmitere la ANAF (SPV, e-Factura, e-Transport) la cererea operatorului, citire automată a documentelor fotografiate, copii de siguranță.
- **Scopul**: ținerea contabilității și întocmirea declarațiilor firmelor-client, la instrucțiunea operatorului.

## 3. Tipurile de date și categoriile de persoane vizate

- **Persoane vizate**: salariații, colaboratorii și zilierii firmelor-client; asociații și administratorii lor; partenerii persoane fizice (clienți, furnizori, agricultori); persoanele de contact ale firmelor; utilizatorii portalului client.
- **Date**: identificare (nume, CNP, adresă, act de identitate unde documentul îl conține), date salariale și de contribuții, date bancare (IBAN), date fiscale, date din documentele justificative (facturi, bonuri, contracte), date de contact.
- **Categorii speciale** (art. 9): numai cele care rezultă din documentele salariale (de exemplu certificatele de concediu medical, codul de indemnizație). Nu se prelucrează în alt scop.

## 4. Instrucțiunile operatorului (art. 28 alin. (3) lit. a))

iConta prelucrează datele numai pe baza instrucțiunilor documentate ale operatorului: acțiunile utilizatorilor operatorului în Platformă, acest contract și Termenii și condițiile. Dacă legea obligă iConta la o altă prelucrare (de exemplu o cerere a unei autorități), îl anunță pe operator înainte, în afară de cazul în care legea interzice. iConta îl informează imediat pe operator dacă o instrucțiune i se pare contrară GDPR.

## 5. Confidențialitatea (lit. b))

Accesul la datele operatorului îl au numai persoanele autorizate de iConta care au nevoie de el pentru serviciu (administrarea serverului, suport la cererea operatorului) și care s-au angajat la confidențialitate sau au o obligație legală de confidențialitate.

## 6. Securitatea (lit. c), art. 32)

Măsurile tehnice și organizatorice aplicate la 15.12.2026:
- izolarea datelor fiecărei firme într-o schemă proprie a bazei de date și verificarea accesului pe firmă la fiecare cerere;
- acces numai prin HTTPS; parole păstrate numai ca amprentă; sesiuni cu expirare și revocare;
- drepturi pe roluri (administrator, asistent, client) și validare în doi (patru ochi) la alegerea operatorului;
- criptarea datelor de acces la serviciile ANAF;
- jurnalul acțiunilor (cine, ce, când) păstrat 12 luni; alertă automată la tipare de acces anormal;
- copii de siguranță zilnice, locale (7 zile) și în altă locație geografică (30 de zile), cu restaurare probată;
- procedura de incidente (`docs/lansare/INCIDENTE_DATE.md`) și procedura de recuperare (`docs/lansare/RECUPERARE_SERVER.md`).

## 7. Subîmputerniciții (lit. d), art. 28 alin. (2) și (4))

Operatorul dă prin acest contract autorizarea generală pentru subîmputerniciții de mai jos. iConta îl informează pe operator cu cel puțin 30 de zile înainte de orice adăugare sau înlocuire; operatorul se poate opune, caz în care poate înceta contractul fără penalitate. iConta impune fiecărui subîmputernicit aceleași obligații de protecție și răspunde față de operator pentru ei.

| Subîmputernicit | Serviciul | Locul prelucrării | Garanția transferului |
|---|---|---|---|
| Hetzner Online GmbH | găzduirea serverului și a copiilor de siguranță | UE (centrul de date se confirmă din contul Hetzner) | — (în UE) |
| Sendinblue SAS (Brevo) | e-mailurile trimise de Platformă | UE | — (în UE) |
| Anthropic PBC | citirea automată a documentelor fotografiate, asistența de raportare | SUA | Data Privacy Framework / clauze contractuale standard |
| Meta Platforms Ireland Ltd. | notificările WhatsApp, numai pentru utilizatorii care le aleg | UE / SUA | Data Privacy Framework / clauze contractuale standard |

ANAF (SPV, e-Factura, e-Transport) nu e subîmputernicit: e destinatarul legal al declarațiilor transmise la cererea operatorului.

## 8. Asistența pentru drepturile persoanelor vizate (lit. e))

Platforma îi permite operatorului să răspundă singur cererilor de acces, rectificare și ștergere (ecranele firmei) și de portabilitate (exportul integral al cabinetului). Dacă o persoană vizată se adresează iConta, cererea se transmite operatorului în cel mult 5 zile lucrătoare, fără să i se răspundă direct.

## 9. Asistența pentru securitate, incidente și evaluări (lit. f), art. 32–36)

iConta îl notifică pe operator **fără întârzieri nejustificate** după ce ia la cunoștință o încălcare a securității datelor lui (art. 33 alin. (2)), cu informațiile din art. 33 alin. (3) disponibile la momentul respectiv, completate pe etape, și îl ajută la notificarea autorității și la informarea persoanelor (procedura din `INCIDENTE_DATE.md`). La cerere, furnizează informațiile necesare unei evaluări a impactului (art. 35).

## 10. Returnarea și ștergerea datelor (lit. g))

La încetarea serviciului operatorul își descarcă datele (exportul cabinetului, disponibil oricând). La 90 de zile de la încetare iConta șterge datele cabinetului; copiile de siguranță care le conțin expiră în cel mult 30 de zile de la ștergere. Ștergerea se consemnează în jurnalul ștergerilor, fără date personale. Excepție: datele pe care legea obligă iConta să le păstreze.

## 11. Informații și audit (lit. h))

iConta pune la dispoziția operatorului informațiile necesare pentru a dovedi respectarea art. 28 (acest document, procedurile de lansare, extrase din jurnalul acțiunilor privind firmele operatorului) și permite audituri sau inspecții, inclusiv prin auditori mandatați de operator, cu o notificare prealabilă de 30 de zile, în timpul programului de lucru și fără acces la datele altor cabinete.

## 12. Răspunderea și legea aplicabilă

Răspunderea părților e cea din GDPR art. 82 și din Termenii și condițiile (pct. 15). Contractul e guvernat de legea română.

---

*Verificat față de serviciul real la 15.12.2026 (lotul 17.5-A4, AC657): subîmputerniciții din codul aplicației (`core/ai_client.py` — Anthropic; trimiterea e-mailurilor — Brevo; notificările WhatsApp — Meta) și găzduirea (server Hetzner, backup Hetzner Storage Box, `LANSARE.md` secțiunea 5). Locul exact al centrelor de date Hetzner se confirmă de operator din contul Hetzner înainte de semnare.*
