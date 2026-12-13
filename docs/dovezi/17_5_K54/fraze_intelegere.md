# 17.5-K54 — cum am înțeles fiecare poziție (§4 pct. 1), scrise înaintea reparației

Scrise la 12.12.2026, ~20:00. Excepție: la AC713 și AC436 fraza a fost scrisă după prima modificare a catalogului (raportul, E).

| Poziție | Cum am înțeles-o și ce rezultat urmăresc |
|---|---|
| AC513 | Cât lista din Migrare cabinet se încarcă, un clic pe un pas nu deschide nimic; după sosirea listei, un singur clic deschide exact pasul ales. |
| AC521 | Bonul care are deja factura electronică validată (sau bonul contat) e refuzat la contare cu documentul numit și fără notă nouă; la 603×590 și 1366×768, după derulare, centrul butonului «Certifică și contează» e butonul însuși, nu «▾ detalii». |
| AC428 | La «Sponsorizare» și «Provizioane», textele arată regimul firmei: micro (D100, impozitul pe venit) vs plătitor de profit (D101 rd. 27, 29, 43.1, D177), cu articolul legii în vigoare pe anul documentului; micro nu primește instrucțiunea plătitorului de profit. |
| AC432 | D318: «Verifică» refuză înaintea generării lipsa BIC/SWIFT când e obligatoriu, totalul arată moneda și la zero, iar facturile se preiau din Facturi primite numai din statul de rambursare. |
| AC436 | Cele 18 declarații speciale se găsesc în catalog și în căutarea de funcții (ex. «D106») și duc la fereastra lor din grupul «Declarații speciale», cu întrebarea, refuzul motivat și cazul eligibil. |
| AC438 | Orice declarație cu verdict DUK cu erori (E:/F:) sau cu XML schimbat după validare nu poate fi pusă în «De depus»; cu verdict curat sau numai cu atenționări confirmate, butonul e activ. |
| AC439 | D101 pe F2 pe un exercițiu eligibil arată la pasul 2 rezumatul (profit impozabil, impozit, plăți anticipate), sursele și comparația cu contabilitatea, apoi DUK; 2025 (anterior înființării) e refuzat cu motiv. |
| AC440 | D394 cumulează pe CUI același tip și aceeași cotă chiar dacă partenerul are două denumiri: un singur op1, denumirea din fișa partenerului, DUK fără R218.4. |
| AC441 | D394 trimestrial pe F2 T3/2026: rezumatul spune T3/2026 și sumele din iulie–septembrie, egale cu evidența și cu XML-ul. |
| AC442 | D300 trimestrial pe F2: ecranul arată intervalul 01.07.2026 – 30.09.2026 (format românesc, capăt inclusiv); nota din 30.09 intră, cea din 01.10 nu. |
| AC443 | «Datorate acum» arată starea reală: perioadă neîncheiată / viitoare separat, perioadă dinaintea preluării ca evidență de preluat (obligația rămâne), obligația datorată, iar situația nedatorată (ex. micro fără obligație) distinctă de suma declarabilă zero. |
| AC444 | Datele pe care aplicația le are (identitatea declarantului, rolul, data anulării codului de TVA, suma maximă D177) se preiau din evidență; ce lipsește se cere explicit, fără valoare inventată. |
| AC445 | Textele și etichetele declarațiilor sunt unitare: același buton «Pune în De depus», aceeași stare «nu se datorează» în selector și în listă, propoziția de revalidare întreagă, D216 fără «imobile» pentru autoturisme, țările la fel la D318 și D207, eticheta cotei la D710. |
| AC446 | Pe o firmă cu regim nelămurit (F7) selectorul nu oferă declarații care se exclud, ci «de lămurit — completează Date firmă»; la PFA D710 arată motivul când D100 nu se datorează; D104 întreabă la pasul 1 dacă firma e asociatul desemnat, cu răspunsul păstrat în ciornă. |
| AC447 | D710 corectează numai o obligație declarată: fără D100 inițial depus (sau dovedit extern) e refuzat; cu inițiala oferă obligațiile ei și preia suma inițială. |
| AC448 | La D394, cât durează generarea, indicatorul e vizibil până la rezultat, iar un dublu clic trimite o singură cerere. |
| AC449 | D110 nu apare ca obligație lunară; D300 tratează unitar notele în ciornă ale facturilor și ale rapoartelor Z, fără să dubleze TVA-ul unui Z deja cuprins. |
| AC451 | La PFA: D212 preia identitatea, D603 arată denumirile opțiunilor, D208 apare numai declarantului eligibil și cu periodicitatea din lege, D177 nu e oferită PFA-ului fără motiv. |
| AC459 | Declarațiile anuale pe un exercițiu anterior înființării firmei sunt refuzate cu motiv, fără XML, fără apel DUK și fără rând în coadă; pe exercițiul eligibil merg până la DUK. |
| AC531 | La factura primită de mână, o linie cu carburant primește același cont propus, același motiv și aceeași avertizare de carburant ca la factura importată din XML. |
| AC532 | La Validare factură, fiecare linie are contul ei propus, vizibil și corectabil (motorina pe 6022, medicina muncii pe contul serviciilor), iar nota contabilă păstrează contul și suma fiecărei linii. |
| AC533 | La factura primită de mână, ajutorul «Destinația TVA» explică și «Deducere 50% – vehicul», la fel ca la Validare factură. |
| AC534 | Din pasul de migrare, după închiderea importului (solduri, asociați) revii în lista firmelor aceluiași pas și poți continua cu altă firmă. |
| AC536 | După validare, aceeași factură nu mai poate fi validată (butonul principal inactiv, a doua cerere refuzată, o singură notă), iar avizul de carburant arată ca informare, nu ca eroare. |
| AC537 | La Bancă, după «Corectează nota» pe 6588, linia redeschisă arată 6588 și nota salvată, fără «Contează» și «Alege facturile». |
| AC538 | La importul extrasului pe 5121.02, mesajul numește analiticul folosit, iar totalurile despart operațiunile băncii (comisioane) de încasările / plățile fără factură potrivită. |
| AC540 | Importul PDF «Vector fiscal» real din SPV: perioadele din document ajung la fel în previzualizare și în evidență, reimportul nu dublează, un PDF fără vector e refuzat fără scrieri; fără document autentic poziția rămâne NEPROBAT. |
| AC541 | În luna cu amortizare restantă, mesajul duce la o acțiune disponibilă care rezolvă blocajul; în Date firmă, opțiunea închiderii lunare se salvează independent de un câmp fără legătură. |
| AC542 | Un bon care nu trebuie contat (dublură refuzată, decupaj greșit) se poate scoate din lista de lucru, fără notă, iar bonul original și nota lui rămân. |
| AC543 | La suma articolelor diferită de total, contabilul vede o singură explicație cu ambele sume și ce poate corecta, contarea rămâne blocată; când suma se închide, contarea merge. |
| AC713 | Garda registrului (`core/test_registru_17_5_CAT.py`) e verde: meniul condițional «Autentificare în doi pași», invitația și auditul au destinații reale, iar o acțiune fără destinație înroșește garda. |
| AC715 | Cât răspunsul /migrare/status e reținut, indicatorul de încărcare din Migrare cabinet rămâne vizibil (≥ 1,5 s) și dispare numai după răspuns, cu lista stabilă. |
| C344 | Parcursul R12 «factura_stornabila» sare peste facturile primite, stornările și facturile stornate integral și deschide confirmarea storno pe prima factură emisă eligibilă; fără niciuna, refuză cu intervalul și motivul. |
