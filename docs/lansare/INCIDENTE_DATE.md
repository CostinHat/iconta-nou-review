# Procedura de incidente de securitate a datelor — iConta.eu

**Versiunea 1.0 · 15 decembrie 2026** · temei: GDPR art. 33 alin. (1)–(5) și art. 34 alin. (1)–(4); Contractul de împuternicire (`DPA_CABINET.md`, secțiunea 9)

> Statutul documentului: procedură scrisă, cu exercițiul de masă de la anexă redactat pe date simulate. Revizuirea juridică și exercițiul cu responsabilul numit se consemnează în `LANSARE.md` (secțiunea 1).

## 1. Roluri

- **Responsabilul de incident**: administratorul Platformei (S.C. FISCALOS ICONTA S.R.L., persoana numită în registrul de incidente; înlocuitor numit în același registru). Decide trierea, limitarea și comunicările.
- **iConta ca operator** (datele conturilor cabinetelor, jurnalele, facturarea): notifică autoritatea și informează persoanele (art. 33–34).
- **iConta ca persoană împuternicită** (datele firmelor-client ale cabinetelor): **nu** notifică autoritatea în locul cabinetului; îl notifică pe **cabinet (operatorul)** fără întârzieri nejustificate după ce ia la cunoștință (art. 33 alin. (2)) și îl ajută (art. 28 alin. (3) lit. f)). Cabinetul decide notificarea ANSPDCP și informarea persoanelor lui.

## 2. Pașii, de la detecție la închidere

| # | Pas | Ce se face | Termen |
|---|---|---|---|
| 1 | **Detecție** | Semnal din: alerta automată de acces anormal (F202, `core/alerta_acces.py`, la 15 min), jurnalul acțiunilor, alertele jobului de backup, o sesizare (client, cabinet, terț, furnizor). | continuu |
| 2 | **Luarea la cunoștință** | Responsabilul confirmă că există, cu un grad rezonabil de certitudine, un incident care afectează date personale. **Ora confirmării = momentul T0** (de la el curg 72 de ore). | cel mult 24 h de la semnal |
| 3 | **Consemnare** | Rând nou în registrul de incidente (art. 33 alin. (5)): data și ora semnalului și a lui T0, ce s-a întâmplat, sistemele, firmele / cabinetele atinse, categoriile și numărul aproximativ de persoane și de înregistrări, cine a constatat. Registrul se ține pentru **orice** incident, și pentru cele nenotificate. | la T0 |
| 4 | **Triere** | Rolul iConta (operator / împuternicit, pe categorii de date) și **riscul** pentru persoane: improbabil / probabil / ridicat (criteriile de la secțiunea 3). | T0 + 4 h |
| 5 | **Limitare** | Oprirea scurgerii: revocarea sesiunilor și a cheilor atinse, suspendarea contului compromis, blocarea traficului (nginx / fail2ban), restaurarea din copie dacă datele au fost alterate (`RECUPERARE_SERVER.md`), păstrarea dovezilor (jurnale, extrase). | imediat, în paralel cu triajul |
| 6 | **Comunicări** | Cabinetele atinse (rol de împuternicit) — fără întârzieri nejustificate; ANSPDCP (rol de operator, risc cel puțin probabil) — în 72 h de la T0; persoanele vizate (risc ridicat) — fără întârzieri nejustificate. Conținutul: secțiunea 4. | vezi secțiunea 4 |
| 7 | **Remediere** | Cauza reparată, verificată, consemnată (ce, cine, commit). | după limitare |
| 8 | **Închidere** | Rândul din registru completat: efecte, măsuri, comunicări (cu orele), întârzieri și motivul lor, lecții. Responsabilul semnează închiderea. | după remediere |

## 3. Criteriile de risc

- **Improbabil** să genereze un risc (art. 33 alin. (1) teza a II-a): date criptate cu cheia necompromisă; acces doar intern, oprit imediat, fără copiere; date deja publice. → Consemnare, fără notificare la autoritate.
- **Probabil un risc**: acces neautorizat la date de identificare sau de contact, la date contabile ale unei firme, pierderea temporară a disponibilității cu restaurare. → Notificare ANSPDCP (operator) / notificarea cabinetului (împuternicit).
- **Risc ridicat** (art. 34 alin. (1)): CNP-uri, date salariale sau bancare, date medicale (certificate de concediu medical), parole sau sesiuni scurse, risc de fraudă sau furt de identitate, multe persoane. → În plus, informarea persoanelor.
- **Excepțiile de la informarea persoanelor** (art. 34 alin. (3)): (a) datele erau protejate astfel încât sunt neinteligibile (de exemplu criptate); (b) măsurile ulterioare fac improbabilă materializarea riscului ridicat; (c) informarea individuală ar cere eforturi disproporționate — atunci se face o comunicare publică. Excepția aplicată se motivează în registru. Autoritatea poate cere informarea (art. 34 alin. (4)).

## 4. Conținutul comunicărilor

**Notificarea către ANSPDCP** (art. 33 alin. (3)), prin formularul autorității: (a) natura încălcării, categoriile și numărul aproximativ de persoane și de înregistrări; (b) contactul (contact@iconta.eu, responsabilul de incident); (c) consecințele probabile; (d) măsurile luate sau propuse, inclusiv pentru atenuare. Dacă nu se pot da toate odată, se dau **etapizat** (art. 33 alin. (4)), fără întârzieri nejustificate. Notificarea trimisă după 72 h poartă **motivul întârzierii** (art. 33 alin. (1)).

**Notificarea către cabinet** (împuternicit → operator): aceleași elemente, pentru firmele lui, plus ce îi cere iConta (de exemplu: lista salariaților atinși), ca să poată notifica el.

**Informarea persoanelor** (art. 34 alin. (2)): în limbaj clar și simplu — natura încălcării, contactul, consecințele probabile, măsurile luate și ce poate face persoana (schimbarea parolei, atenție la mesaje frauduloase).

## 5. Registrul de incidente

Registrul se ține în afara depozitului de cod (date despre incidente reale, eventual personale), pe serverul de producție, cu acces numai al responsabilului: `~/.iconta/registru_incidente.md` (câmpurile de la pasul 3 și pasul 8). Un exercițiu se consemnează separat, marcat „EXERCIȚIU”.

---

## Anexă — exercițiu de masă (date și destinatari simulați)

Exercițiu redactat la 15.12.2026 (lotul 17.5-A4, AC659). Cabinete, persoane și adrese **fictive**; nicio comunicare reală nu s-a trimis. Orele sunt ale scenariului.

**Scenariul A — risc improbabil.** Luni 09:12: alerta F202 semnalează un asistent al cabinetului „Cabinet Exemplu A” cu 9 firme / 310 acțiuni în 10 min. 09:40 (T0): responsabilul confirmă că asistentul pregătea declarațiile lunare ale firmelor din portofoliu, din contul lui, de pe IP-ul obișnuit; nicio dată n-a ieșit din Platformă. **Decizia: incident fără risc — consemnat, fără notificare.** Motivul: accesul a fost autorizat și în scopul serviciului; alerta e un fals-pozitiv al pragului (intră în calibrarea F202, `CALIBRARE_F202.md`).

**Scenariul B — risc care cere autoritatea.** Marți 14:05: un client semnalează că a primit pe e-mail sinteza zilnică a altui cabinet. 14:30 (T0): se confirmă o eroare de trimitere — sinteza cabinetului „Cabinet Exemplu B” (numele cabinetului, număr de declarații pregătite, fără date ale firmelor-client) a ajuns la o adresă greșită. 14:35: jobul sintezei oprit (limitare); 15:10: cauza găsită. **Decizia: notificare ANSPDCP în 72 h, ca operator** (datele contului cabinetului sunt ale iConta ca operator), **fără informarea persoanelor** (risc probabil, nu ridicat: fără date de identificare sensibile). Miercuri 10:00 (T0 + 19 h 30 min): notificarea trimisă destinatarului simulat `anspdcp@exemplu.invalid`, cu elementele art. 33 alin. (3); cabinetul B informat la 15:30 marți. Destinatarul greșit rugat să șteargă mesajul, confirmare primită.

**Scenariul C — risc ridicat, comunicare etapizată.** Joi 22:47: alerta jobului de backup + F202: un cont de administrator al „Cabinet Exemplu C” descarcă exportul integral de pe un IP necunoscut. Vineri 08:20 (T0): confirmat — parola contului compromisă; exportul conține statele de plată (CNP, salarii, IBAN) a 3 firme-client, ~140 de salariați. 08:25: sesiunile contului revocate, contul suspendat. **Decizia: iConta este împuternicit pentru aceste date → notifică imediat cabinetul C (08:50), cu elementele cunoscute; cabinetul notifică ANSPDCP și informează salariații (risc ridicat: CNP + IBAN).** iConta, ca operator al contului compromis, notifică și el ANSPDCP pentru datele contului (09:30). Completarea etapizată (art. 33 alin. (4)): sâmbătă 12:00, după analiza jurnalului, numărul exact de persoane (138) și lista firmelor — trimise cabinetului și autorității (destinatari simulați). Excepție de la informarea persoanelor: **neaplicabilă** (datele nu erau criptate în export; riscul rămâne). Dacă notificarea autorității ar fi plecat după 72 h, ar fi purtat motivul (de exemplu: confirmarea furnizorului de e-mail întârziată).

**Ce rămâne de făcut cu responsabilul numit:** rularea aceluiași exercițiu cu ceasul real, completarea registrului cu orele observate și numirea înlocuitorului.
