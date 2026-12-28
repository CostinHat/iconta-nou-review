# -*- coding: utf-8 -*-
"""core/jurnal_actiuni_texte.py — descrierile acțiunilor, pe cuvintele contabilului (17.5-Z21, AC457.1). DATE, fără logică.

Un rând = metoda, șablonul rutei, descrierea. Referința documentului (parametrul rutei) se adaugă de `jurnal_actiuni.descriere_din_ruta`
(„… nr. 12”). Până aici descrierea se compunea din segmentul rutei („a ieșit din cont stocuri” la o ieșire din stoc, „a înregistrat
reconciliere” la ignorarea unei linii de bancă, „a înregistrat tenants”). Garda `core/test_regresii_17_5_Z21.py` cere un rând pentru
fiecare rută care scrie, din aplicație: o rută nouă fără descriere pică, nu ajunge în jurnal cu numele ei tehnic.
"""

_TEXT = """
POST /admin/sanatate/test-alerta | a trimis o alertă de probă
POST /admin/anunturi | a publicat un anunț
POST /admin/anunturi/{lot}/retrage | a retras anunțul
POST /admin/alerte-fiscale/{aid}/tratat | a marcat ca tratată alerta fiscală
POST /admin/cabinete/{firm_id}/suspenda | a suspendat cabinetul
POST /admin/cabinete/{firm_id}/reactiveaza | a reactivat cabinetul
POST /admin/cabinete/{firm_id}/de-test | a schimbat marcajul „cabinet de test”
POST /admin/cabinete/{firm_id}/gratuitate | a acordat o gratuitate
POST /admin/cabinete/{firm_id}/gratuitate/{gid}/retrage | a retras o gratuitate
POST /admin/cabinete/{firm_id}/tarif | a schimbat tariful cabinetului
POST /admin/cabinete/{firm_id}/note | a scris o notă internă
POST /admin/cabinete/{firm_id}/utilizatori/{uid}/resetare | a trimis linkul de resetare a parolei
POST /admin/cabinete/{firm_id}/suport | a cerut vederea de suport
POST /admin/cabinete/{firm_id}/suport/deschide | a deschis vederea de suport
POST /admin/cabinete/{firm_id}/suport/inchide | a închis vederea de suport
POST /cabinet/suport/{aid} | a răspuns cererii de suport
GET /cabinet/suport | a deschis accesul de suport
POST /admin/facturare/{fid}/emite | a emis factura de abonament
POST /admin/facturare/{fid}/refa | a recalculat factura de abonament
POST /admin/facturare/{fid}/retrimite | a retrimis factura de abonament
POST /admin/facturare/{fid}/amana | a amânat scadența facturii de abonament
POST /admin/cabinete/{firm_id}/cere-date-facturare | a cerut confirmarea datelor de facturare
POST /admin/facturare/plati/{pid} | a repartizat o plată de abonament
GET /cabinet/contor-ai | a deschis contorul documentelor citite de AI
GET /cabinet/abonament | a deschis abonamentul
GET /admin/facturare | a deschis facturarea abonamentelor
GET /admin/anaf | a deschis starea ANAF a cabinetelor
GET /admin/cabinete/{firm_id}/fisa | a deschis fișa cabinetului
POST /cabinet/abonament/date | a confirmat datele de facturare
POST /cabinet/asistent-ai | a creat asistentul AI al cabinetului
POST /cabinet/asistent-ai/opreste | a oprit asistentul AI
POST /cabinet/asistent-ai/reactiveaza | a pornit din nou asistentul AI
POST /cabinet/asistent-ai/firme/{tenant_id} | a alocat o firmă asistentului AI
DELETE /cabinet/asistent-ai/firme/{tenant_id} | a scos o firmă din lucrul asistentului AI
POST /cabinet/asistent-ai/firme/{tenant_id}/acord | a acceptat acordul de prelucrare pentru asistentul AI
DELETE /cabinet/asistent-ai/firme/{tenant_id}/acord | a retras acordul de prelucrare pentru asistentul AI
PUT /cabinet/asistent-ai/firme/{tenant_id}/plafon | a schimbat plafonul suplimentului AI
POST /cabinet/asistent-ai/firme/{tenant_id}/cere | a cerut pregătirea unui document de către asistentul AI
POST /tenants/{tenant_id}/asistent-ai/la-om/{lucrare_id}/rezolva | a rezolvat un document lăsat de asistentul AI
POST /admin/asistent-ai/comutator | a schimbat comutatorul comercial al asistentului AI
POST /gdpr/sterge-cabinet/{cabinet_id}/previzualizare | a cerut previzualizarea ștergerii cabinetului
POST /gdpr/sterge-cabinet/{cabinet_id}/executa | a șters cabinetul și datele lui
POST /gdpr/cerere-stergere | a cerut ștergerea contului
POST /auth/iesire | a ieșit din cont
POST /auth/login | a intrat în cont
POST /securitate/factor | a schimbat factorul al doilea de autentificare
POST /auth/register | a cerut înregistrarea unui cabinet
POST /public/confirma-inregistrare | a confirmat înregistrarea cabinetului
POST /admin/inregistrari-neconfirmate/{cerere_id}/retrimite | a retrimis linkul de confirmare pentru cererea de înregistrare
PUT /admin/setari/inregistrare | a schimbat setarea înregistrării cabinetelor
POST /admin/invitatii | a trimis o invitație
POST /admin/invitatii/{invitatie_id}/retrage | a retras invitația
POST /tenants/{tenant_id}/activare | a schimbat starea firmei (activă / inactivă)
POST /tenants/{tenant_id}/nume-ales | a ales numele firmei
DELETE /tenants/{tenant_id} | a șters firma
POST /tenants | a adăugat o firmă
PUT /tenants/{tenant_id} | a modificat datele firmei
POST /tenants/{tenant_id}/client-acces | a dat acces în portal unui client
DELETE /tenants/{tenant_id}/client-acces/{user_id} | a retras accesul în portal al clientului
POST /tenants/{tenant_id}/acces-portal | a deschis previzualizarea portalului clientului
POST /public/dezabonare | s-a dezabonat de la notificările pe email
POST /public/reset-parola/cere | a cerut resetarea parolei
POST /public/reset-parola/seteaza | a setat o parolă nouă
POST /public/magic-link | a cerut un link de intrare
POST /public/magic-login | a intrat în cont cu linkul primit
POST /public/activare | a activat contul
POST /migrare/valideaza | a verificat codurile fiscale ale firmelor de preluat
POST /migrare/fisier | a citit fișierul firmelor de preluat
POST /migrare/incarca | a încărcat fișierul firmelor de preluat
POST /migrare/importa | a preluat firmele din fișier
POST /migrare/status | a schimbat starea preluării firmei
POST /tenants/{tenant_id}/plan-conturi | a adăugat un cont în planul de conturi
DELETE /tenants/{tenant_id}/plan-conturi/{simbol} | a șters contul din planul de conturi
POST /tenants/{tenant_id}/solduri/incarca | a încărcat fișierul balanței de preluare
POST /tenants/{tenant_id}/solduri | a salvat soldurile inițiale
POST /tenants/{tenant_id}/parteneri/incarca | a încărcat fișierul partenerilor
POST /tenants/{tenant_id}/parteneri | a salvat soldurile inițiale ale partenerilor
POST /tenants/{tenant_id}/salariati-import/incarca | a încărcat fișierul salariaților
POST /tenants/{tenant_id}/salariati-import | a importat salariații
POST /tenants/{tenant_id}/asociati-import/incarca | a încărcat fișierul asociaților
POST /tenants/{tenant_id}/asociati-import | a importat asociații
POST /tenants/{tenant_id}/retete-import/incarca | a încărcat fișierul rețetelor
POST /tenants/{tenant_id}/retete-import | a importat rețetele
POST /tenants/{tenant_id}/articole-import/incarca | a încărcat fișierul articolelor
POST /tenants/{tenant_id}/articole-import | a importat articolele
POST /tenants/{tenant_id}/mijloace-fixe-import/incarca | a încărcat fișierul mijloacelor fixe
POST /tenants/{tenant_id}/mijloace-fixe-import | a importat mijloacele fixe
POST /tenants/{tenant_id}/istoric-declaratii-import/incarca | a încărcat fișierul istoricului declarațiilor
POST /tenants/{tenant_id}/istoric-declaratii-import | a importat istoricul declarațiilor
POST /tenants/{tenant_id}/rip-import/incarca | a încărcat fișierul registrului de încasări și plăți
POST /tenants/{tenant_id}/rip-import | a importat registrul de încasări și plăți
POST /control-fiscal/{tenant_id}/depusa-extern | a marcat o declarație ca depusă în afara iConta.eu
POST /control-fiscal/{tenant_id}/depusa-extern/anuleaza | a scos marcajul „depusă în afara iConta.eu”
POST /control-fiscal/{tenant_id}/depuse-anterior | a marcat declarațiile depuse de contabilul anterior
POST /control-fiscal/{tenant_id}/audit-preluare | a pornit verificarea la preluare
POST /tenants/{tenant_id}/produse/potriveste | a potrivit produsele cu nomenclatorul
POST /tenants/{tenant_id}/produse | a adăugat un produs
PUT /tenants/{tenant_id}/produse/{produs_id} | a modificat produsul
DELETE /tenants/{tenant_id}/produse/{produs_id} | a șters produsul
PUT /tenants/{tenant_id}/facturi/numerotare | a schimbat seria sau numerotarea facturilor
PUT /tenants/{tenant_id}/scadentar/opt-in | a schimbat notificările de scadență ale firmei
PUT /tenants/{tenant_id}/facturi/{factura_id}/notificare | a schimbat notificarea de scadență a facturii
POST /tenants/{tenant_id}/firma-profil/regim-tva | a schimbat regimul de TVA
POST /tenants/{tenant_id}/firma-profil/date | a salvat Date firmă
POST /tenants/{tenant_id}/firma-profil/model | a salvat modelul de factură
POST /tenants/{tenant_id}/cui/corectura | a corectat CUI-ul firmei
POST /tenants/{tenant_id}/vector | a salvat vectorul fiscal
POST /tenants/{tenant_id}/vector/perioade/citeste | a citit PDF-ul vectorului fiscal
POST /tenants/{tenant_id}/vector/perioade/anaf | a previzualizat perioadele de TVA din datele ANAF
POST /tenants/{tenant_id}/vector/perioade | a salvat perioadele vectorului fiscal
DELETE /tenants/{tenant_id}/vector/perioade/{perioada_id} | a șters perioada din vectorul fiscal
POST /tenants/{tenant_id}/tva-incasare | a salvat perioada de TVA la încasare
DELETE /tenants/{tenant_id}/tva-incasare/{perioada_id} | a șters perioada de TVA la încasare
POST /tenants/{tenant_id}/asociati | a salvat asociații
POST /tenants/{tenant_id}/asociati/cesiune | a înregistrat o cesiune de părți sociale
POST /tenants/{tenant_id}/facturi/emite | a emis factura
POST /tenants/{tenant_id}/facturi | a înregistrat o factură
POST /api/v1/firme/{tenant_id}/facturi | a emis o factură prin API
POST /tenants/{tenant_id}/facturi/previzualizare-lei | a previzualizat factura în lei
POST /tenants/{tenant_id}/facturi/{factura_id}/email | a trimis pe email factura
POST /tenants/{tenant_id}/facturi/{factura_id}/storno | a stornat factura
POST /tenants/{tenant_id}/facturi/{factura_id}/operatiune-n | a schimbat încadrarea operațiunii pe factura
POST /tenants/{tenant_id}/facturi/{factura_id}/corectie-tva | a corectat TVA-ul pe factura
POST /tenants/{tenant_id}/facturi/{factura_id}/transforma | a transformat în factură documentul
DELETE /tenants/{tenant_id}/facturi/{factura_id} | a șters factura
POST /tenants/{tenant_id}/facturi/{factura_id}/recunoaste | a recunoscut factura emisă importată și a cerut contarea ei
POST /tenants/{tenant_id}/facturi/{factura_id}/contabilizeaza | a contabilizat factura
POST /tenants/{tenant_id}/facturi/{factura_id}/trimite-spv | a trimis în SPV factura
POST /tenants/{tenant_id}/facturi/perioada/confirma | a confirmat facturile perioadei
POST /tenants/{tenant_id}/facturi/perioada/redeschide | a redeschis facturile perioadei
POST /tenants/{tenant_id}/facturi/export-saga | a descărcat exportul în masă SAGA
POST /tenants/{tenant_id}/facturi/export-winmentor | a descărcat exportul în masă WinMentor
POST /tenants/{tenant_id}/facturi-recurente | a adăugat o factură recurentă
PUT /tenants/{tenant_id}/facturi-recurente/{sid} | a modificat factura recurentă
DELETE /tenants/{tenant_id}/facturi-recurente/{sid} | a șters factura recurentă
POST /tenants/{tenant_id}/facturi-recurente/{sid}/emite | a emis factura recurentă
POST /tenants/{tenant_id}/clienti | a adăugat un client
PUT /tenants/{tenant_id}/clienti/{client_id} | a modificat clientul
DELETE /tenants/{tenant_id}/clienti/{client_id} | a șters clientul
POST /tenants/{tenant_id}/furnizori | a adăugat un furnizor
PUT /tenants/{tenant_id}/furnizori/{furnizor_id} | a modificat furnizorul
DELETE /tenants/{tenant_id}/furnizori/{furnizor_id} | a șters furnizorul
POST /tenants/{tenant_id}/salariati | a adăugat un salariat
PUT /tenants/{tenant_id}/salariati/{salariat_id} | a modificat salariatul
DELETE /tenants/{tenant_id}/salariati/{salariat_id} | a șters salariatul
PUT /tenants/{tenant_id}/salariati/{salariat_id}/beneficiu-lunar | a schimbat beneficiile lunare ale salariatului
PUT /tenants/{tenant_id}/salariati/{salariat_id}/pontaj | a completat pontajul salariatului
POST /tenants/{tenant_id}/salariati/{salariat_id}/elemente | a adăugat un element de salariu salariatului
DELETE /tenants/{tenant_id}/salariati/{salariat_id}/elemente/{element_id} | a șters elementul de salariu
POST /tenants/{tenant_id}/salariati/{salariat_id}/concedii | a adăugat un concediu salariatului
POST /tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id}/aviz | a salvat avizul concediului medical
DELETE /tenants/{tenant_id}/salariati/{salariat_id}/concedii/{cm_id} | a șters concediul
POST /tenants/{tenant_id}/salariati/{salariat_id}/adeverinta | a generat adeverința salariatului
POST /tenants/{tenant_id}/pontaj/confirma | a confirmat pontajul lunii
POST /coada | a pus o declarație în „De depus”
POST /coada/{coada_id}/regenereaza | a generat din nou declarația din „De depus”
POST /coada/aproba-mai-multe | a validat mai multe elemente
POST /coada/{coada_id}/aproba | a validat elementul
POST /coada/{coada_id}/respinge | a respins elementul
POST /coada/{coada_id}/depune | a marcat ca depusă declarația
POST /pachete/{tenant_id}/genereaza | a generat pachetul lunar al clientului
POST /pachete/{tenant_id}/poveste | a salvat comentariul pachetului lunar
POST /pachete/{tenant_id}/poveste/aproba | a aprobat comentariul pachetului lunar
POST /pachete/{tenant_id}/trimite | a trimis pachetul lunar clientului
POST /declaratii/d216/previzualizare | a previzualizat D216
POST /declaratii/{tip}/valideaza | a generat și a verificat declarația
POST /declaratii/{tip} | a generat declarația
POST /public/confirma-email | a confirmat adresa de email
PUT /portal/acces-cont/email | a cerut schimbarea adresei de email a contului din portal
POST /portal/acces-cont/acces | a dat acces altei persoane în portal
DELETE /portal/acces-cont/acces/{user_id} | a retras accesul în portal al persoanei
POST /portal/bon | a trimis un document din portal
POST /control-fiscal/{tenant_id}/reclasificari/{nota_id} | a generat corecția notei facturii
POST /tenants/{tenant_id}/d300-report | a confirmat soldul de TVA reportat (rd.38)
POST /tenants/{tenant_id}/repartizare-an/{fel} | a propus repartizarea rezultatului anului
POST /portal/{tenant_id}/facturi/emite | a emis factura din portal
POST /portal/{tenant_id}/facturi/cota-linie | a căutat cota TVA a produsului din portal
POST /portal/{tenant_id}/facturi/previzualizare-lei | a previzualizat factura în lei din portal
POST /portal/bon/{bon_id}/confirma | a confirmat documentul trimis din portal
DELETE /portal/bon/{bon_id} | a șters documentul trimis din portal
POST /portal/recomanda | a recomandat iConta.eu
POST /portal/solicitari | a trimis o solicitare cabinetului
POST /tenants/{tenant_id}/solicitari | a trimis o solicitare clientului
POST /tenants/{tenant_id}/bonuri/pagini | a unit paginile unui document primit de la client
POST /tenants/{tenant_id}/bonuri/{bon_id}/scoate | a scos din listă documentul primit de la client
POST /tenants/{tenant_id}/bonuri/{bon_id}/aproba | a înregistrat documentul primit de la client
POST /tenants/{tenant_id}/bonuri/{bon_id}/stinge | a înregistrat plata documentului primit de la client
POST /tenants/{tenant_id}/salarii-contare/propunere | a cerut propunerea notei de salarii
POST /tenants/{tenant_id}/salarii-contare | a contabilizat statul de plată
POST /tenants/{tenant_id}/stat-plata/emite | a emis statul de plată
POST /tenants/{tenant_id}/stat-plata/corectie | a emis o corecție a statului de plată
POST /tenants/{tenant_id}/stat-plata/motiv | a scris motivul corecției statului de plată
POST /tenants/{tenant_id}/plata-salarii-fisier | a descărcat fișierul de plată a salariilor
POST /tenants/{tenant_id}/amortizare | a generat nota de amortizare a lunii
POST /tenants/{tenant_id}/amortizare/restanta | a generat amortizarea restantă
POST /tenants/{tenant_id}/inchidere/regularizare-tva | a generat nota de regularizare a TVA
POST /tenants/{tenant_id}/perioade-blocate | a blocat luna
DELETE /tenants/{tenant_id}/perioade-blocate | a redeschis luna
POST /tenants/{tenant_id}/horeca/import-amef | a importat raportul Z din fișierul casei de marcat
POST /tenants/{tenant_id}/horeca/raport-z | a înregistrat un raport Z
POST /tenants/{tenant_id}/horeca/raport-z/{nota_id}/fara-marfa | a confirmat „fără descărcare de marfă” la raportul Z
DELETE /tenants/{tenant_id}/horeca/raport-z/{nota_id} | a șters raportul Z
POST /tenants/{tenant_id}/banca/parse-extras | a citit un extras de cont
POST /tenants/{tenant_id}/banca/reconciliere/import | a importat un extras de cont
POST /tenants/{tenant_id}/banca/conturi | a salvat contul bancar al firmei
POST /tenants/{tenant_id}/banca/conturi/{cont_id}/reatribuie | a mutat liniile de extras pe contul bancar
POST /tenants/{tenant_id}/banca/reconciliere/{linie_id}/corecteaza | a corectat nota liniei de extras
POST /tenants/{tenant_id}/banca/reconciliere/{linie_id}/conteaza | a contat linia de extras
POST /tenants/{tenant_id}/banca/reconciliere/{linie_id}/ignora | a ignorat linia de extras
POST /tenants/{tenant_id}/banca/reconciliere/{linie_id}/reactiveaza | a readus la lucru linia de extras
PUT /tenants/{tenant_id}/d390-clasificare/reclasificare | a reclasificat o operațiune din D390
POST /tenants/{tenant_id}/d390-clasificare/manual | a adăugat un rând manual în D390
DELETE /tenants/{tenant_id}/d390-clasificare/manual/{mid} | a șters rândul manual din D390
POST /tenants/{tenant_id}/d301-operatiuni | a adăugat o operațiune în D301
DELETE /tenants/{tenant_id}/d301-operatiuni/{op_id} | a șters operațiunea din D301
POST /tenants/{tenant_id}/d300-manual | a salvat un rând manual în D300
DELETE /tenants/{tenant_id}/d300-manual/{rid} | a șters rândul manual din D300
POST /tenants/{tenant_id}/d406/active-anual | a generat D406 Active
POST /tenants/{tenant_id}/d406/stocuri-cerere | a generat D406 Stocuri
POST /tenants/{tenant_id}/chitante | a emis o chitanță
PUT /tenants/{tenant_id}/chitante/{chitanta_id}/cota | a schimbat cota de TVA pe chitanța
POST /tenants/{tenant_id}/registru-evidenta-fiscala | a salvat registrul de evidență fiscală
POST /tenants/{tenant_id}/ajustari-fiscale | a adăugat o ajustare fiscală
DELETE /tenants/{tenant_id}/ajustari-fiscale/{ajustare_id} | a șters ajustarea fiscală
POST /tenants/{tenant_id}/registru-inventar | a salvat registrul-inventar
POST /tenants/{tenant_id}/registre-art321/{fel} | a adăugat un rând în registrul de TVA
POST /cabinet/api-chei | a creat o cheie API
DELETE /cabinet/api-chei/{kid} | a șters cheia API
POST /tenants/{tenant_id}/woocommerce/sincronizeaza | a sincronizat comenzile magazinului online
PUT /tenants/{tenant_id}/woocommerce/config | a configurat magazinul online
POST /asistenti | a adăugat un asistent
POST /asistenti/{uid}/permisiuni | a schimbat permisiunile asistentului
POST /asistenti/{uid}/firme/{tid} | a dat unui asistent acces la firma
DELETE /asistenti/{uid}/firme/{tid} | a retras unui asistent accesul la firma
POST /asistenti/{uid}/dezactiveaza | a dezactivat asistentul
POST /asistenti/{uid}/reactiveaza | a reactivat asistentul
POST /asistenti/{uid}/finalizeaza-firme | a încheiat alegerea firmelor asistentului
POST /eu/patru-ochi | a schimbat validarea în doi
POST /eu/competente | a salvat competențele
POST /eu/schimba-parola | a schimbat parola
POST /eu/profil | a modificat profilul
PUT /eu/telefon | a modificat numărul de telefon
POST /eu/telefon/cod | a cerut codul de verificare a telefonului
PUT /eu/notificari | a schimbat notificările
POST /eu/cabinet | a modificat datele cabinetului
POST /whatsapp/webhook | a primit starea livrării pe WhatsApp
POST /cabinet/intocmitor | a salvat datele întocmitorului
POST /recomanda | a recomandat iConta.eu
POST /raportari | a trimis o sesizare
POST /raportari/{rid}/mesaj | a răspuns la sesizarea
POST /raportari/{rid}/stare | a schimbat starea sesizării
POST /raportari/{rid}/pentru-admin | a trimis administratorului platformei sesizarea
POST /raportari/{rid}/acopera | a legat sesizarea de răspunsul din alt fir
POST /raportari/mesaj/{mid}/imagine | a atașat o imagine la mesajul
POST /raportari/mesaj/{mid}/fisier | a atașat un fișier la mesajul
DELETE /raportari/fisiere/{fid} | a șters fișierul atașat
POST /tenants/{tenant_id}/registratura | a înregistrat un document în registratură
POST /tenants/{tenant_id}/contracte/sabloane | a adăugat un șablon de contract
DELETE /tenants/{tenant_id}/contracte/sabloane/{sid} | a șters șablonul de contract
POST /tenants/{tenant_id}/contracte/genereaza | a generat un contract
POST /tenants/{tenant_id}/jurnal | a înregistrat o notă
PUT /tenants/{tenant_id}/jurnal/{nota_id} | a modificat nota
DELETE /tenants/{tenant_id}/jurnal/{nota_id} | a șters nota
POST /tenants/{tenant_id}/jurnal/{nota_id}/storneaza | a stornat nota
POST /tenants/{tenant_id}/jurnal/{nota_id}/confirma-storno | a confirmat stornarea notei
POST /tenants/{tenant_id}/jurnal/{nota_id}/dezleaga | a desfăcut legătura cu documentul la nota
POST /tenants/{tenant_id}/jurnal/linii/{linie_id}/activitate | a ales activitatea liniei de cheltuieli
POST /tenants/{tenant_id}/jurnal/{nota_id}/valideaza | a validat nota
POST /tenants/{tenant_id}/jurnal/valideaza-ciorne | a validat ciornele filtrate
POST /tenants/{tenant_id}/jurnal/{nota_id}/reface | a refăcut din sursă nota
POST /tenants/{tenant_id}/jurnal/{nota_id}/retrimite | a trimis la validare nota
PUT /tenants/{tenant_id}/audit/fise/{exercitiu} | a salvat fișa auditorului
POST /tenants/{tenant_id}/audit/cereri | a adăugat cererea auditorului
POST /tenants/{tenant_id}/audit/cereri/{cerere_id}/stare | a schimbat starea cererii auditorului
POST /tenants/{tenant_id}/centre-cost | a adăugat un centru de cost
PUT /tenants/{tenant_id}/centre-cost/alocari | a schimbat alocările pe centre de cost
PUT /tenants/{tenant_id}/centre-cost/{centru_id} | a modificat centrul de cost
PUT /tenants/{tenant_id}/centre-cost/{centru_id}/buget | a schimbat bugetul centrului de cost
POST /tenants/{tenant_id}/rip/operatiuni | a adăugat o operațiune în registrul de încasări și plăți
PUT /tenants/{tenant_id}/rip/operatiuni/{op_id}/valideaza | a validat operațiunea din registrul de încasări și plăți
PUT /tenants/{tenant_id}/rip/operatiuni/{op_id} | a modificat operațiunea din registrul de încasări și plăți
DELETE /tenants/{tenant_id}/rip/operatiuni/{op_id} | a șters operațiunea din registrul de încasări și plăți
POST /tenants/{tenant_id}/rip/inchide | a închis luna în registrul de încasări și plăți
POST /tenants/{tenant_id}/rip/redeschide | a redeschis luna în registrul de încasări și plăți
POST /tenants/{tenant_id}/rip/import-banca | a preluat banca în registrul de încasări și plăți
POST /tenants/{tenant_id}/rip/import-casa | a preluat casa în registrul de încasări și plăți
POST /tenants/{tenant_id}/casa/operatiuni | a adăugat o operațiune de casă
DELETE /tenants/{tenant_id}/casa/operatiuni/{op_id} | a șters operațiunea de casă
POST /tenants/{tenant_id}/casa/previzualizare | a previzualizat o operațiune de casă
POST /tenants/{tenant_id}/casa/operatiuni/{op_id}/leaga | a legat de factură operațiunea de casă
POST /tenants/{tenant_id}/casa/operatiuni/{op_id}/storneaza | a stornat operațiunea de casă
POST /tenants/{tenant_id}/stocuri/nir | a înregistrat un NIR
POST /tenants/{tenant_id}/stocuri/descarcare | a generat descărcarea de gestiune
POST /tenants/{tenant_id}/stocuri/intrare | a înregistrat o intrare în stoc
POST /tenants/{tenant_id}/stocuri/iesire | a înregistrat o ieșire din stoc
POST /tenants/{tenant_id}/stocuri/inventar | a înregistrat inventarul stocului
POST /tenants/{tenant_id}/stocuri/transfer | a transferat marfă între gestiuni
POST /tenants/{tenant_id}/stocuri/reclasificare | a reclasificat un stoc
POST /tenants/{tenant_id}/stocuri/articole/{articol_id}/nivel-minim | a schimbat nivelul minim de stoc la articolul
POST /tenants/{tenant_id}/stocuri/articole/{articol_id}/barcode | a schimbat codul de bare la articolul
POST /tenants/{tenant_id}/stocuri/articole/{articol_id}/cont-cheltuiala | a schimbat contul de consum la articolul
POST /tenants/{tenant_id}/retete | a salvat o rețetă
DELETE /tenants/{tenant_id}/retete/{reteta_id} | a șters rețeta
POST /tenants/{tenant_id}/retete/descarca | a descărcat din stoc după rețetă
POST /tenants/{tenant_id}/s1005-valideaza | a generat și a verificat bilanțul S1005
POST /tenants/{tenant_id}/s1003-valideaza | a generat și a verificat bilanțul S1003
POST /tenants/{tenant_id}/bilant-an-precedent-manual | a completat coloana „An precedent” a bilanțului
POST /tenants/{tenant_id}/bilant-inchidere-propunere | a cerut propunerea de închidere a anului
POST /tenants/{tenant_id}/etransport-xml | a generat fișierul e-Transport
POST /tenants/{tenant_id}/etransport/trimite | a trimis declarația e-Transport
POST /tenants/{tenant_id}/prapastie-salariu | a calculat o comparație de salariu
POST /tenants/{tenant_id}/calcul-cm | a calculat o indemnizație de concediu medical
POST /tenants/{tenant_id}/import-efactura | a importat facturi din fișierul e-Factura
POST /tenants/{tenant_id}/spv/verifica-acum | a verificat mesajele din SPV
POST /tenants/{tenant_id}/facturi-primite/import-xml | a importat o factură primită din XML
POST /tenants/{tenant_id}/facturi-primite/manual | a introdus o factură primită
POST /tenants/{tenant_id}/facturi-primite/{primita_id}/valideaza | a validat factura primită
POST /tenants/{tenant_id}/facturi-primite/{primita_id}/respinge | a respins factura primită
POST /tenants/{tenant_id}/reges-config | a configurat legătura cu Reges
POST /tenants/{tenant_id}/reges-trimite-salariat | a trimis un salariat în Reges
POST /tenants/{tenant_id}/reges-poll | a citit răspunsurile din Reges
POST /tenants/{tenant_id}/vanzare-marja | a înregistrat o vânzare în regimul marjei
POST /tenants/{tenant_id}/vanzare-marja-turism | a înregistrat o vânzare în regimul marjei din turism
POST /tenants/{tenant_id}/vanzare-aur-investitii | a înregistrat o vânzare de aur de investiții
POST /tenants/{tenant_id}/achizitie-agricultor | a înregistrat o achiziție de la un agricultor
POST /tenants/{tenant_id}/vanzare-agricultor | a înregistrat o vânzare a agricultorului
POST /tenants/{tenant_id}/achizitie-taxare-inversa | a înregistrat o achiziție cu taxare inversă
POST /tenants/{tenant_id}/achizitie-ic | a înregistrat o achiziție intracomunitară
POST /tenants/{tenant_id}/achizitie-neinregistrat | a înregistrat un borderou de achiziție
POST /tenants/{tenant_id}/borderouri/{factura_id}/storneaza | a stornat borderoul de achiziție
POST /tenants/{tenant_id}/vanzare-ic | a înregistrat o livrare intracomunitară
POST /tenants/{tenant_id}/import-extracomunitar | a înregistrat un import
POST /tenants/{tenant_id}/export-extracomunitar | a înregistrat un export
POST /tenants/{tenant_id}/nota-tva-incasare | a înregistrat nota de TVA la încasare
POST /tenants/{tenant_id}/decontare-valuta | a înregistrat o decontare în valută
POST /tenants/{tenant_id}/reevaluare-valuta/nota | a generat nota de reevaluare în valută
POST /tenants/{tenant_id}/compensari | a înregistrat o compensare
POST /tenants/{tenant_id}/nota-leasing | a înregistrat o operațiune de leasing
POST /tenants/{tenant_id}/nota-credit | a înregistrat o operațiune de credit bancar
POST /tenants/{tenant_id}/nota-avans | a înregistrat un avans
POST /tenants/{tenant_id}/achizitie-necorporala | a înregistrat o imobilizare necorporală
POST /tenants/{tenant_id}/reevaluare-imobilizare | a înregistrat reevaluarea unei imobilizări
POST /tenants/{tenant_id}/nota-provizion | a înregistrat un provizion sau o ajustare
POST /tenants/{tenant_id}/nota-productie | a înregistrat o operațiune de producție
POST /tenants/{tenant_id}/nota-obiect-inventar | a înregistrat o operațiune cu obiecte de inventar
POST /tenants/{tenant_id}/nota-asociati | a înregistrat o operațiune cu asociații
POST /tenants/{tenant_id}/hotarare-dividende/{fel} | a generat hotărârea de dividende
POST /tenants/{tenant_id}/nota-sponsorizare | a înregistrat o sponsorizare
POST /tenants/{tenant_id}/nota-subventie | a înregistrat o subvenție
POST /tenants/{tenant_id}/nota-chirie | a înregistrat o chirie sau un comodat
POST /tenants/{tenant_id}/nota-decont-deplasare | a înregistrat un decont de deplasare
POST /tenants/{tenant_id}/nota-bacsis | a înregistrat o operațiune cu bacșiș
POST /tenants/{tenant_id}/nota-sgr | a înregistrat o operațiune SGR
POST /tenants/{tenant_id}/nota-perisabilitati | a înregistrat perisabilități
POST /tenants/{tenant_id}/nota-contract-special | a înregistrat o operațiune pe contract special
PUT /tenants/{tenant_id}/mijloace-fixe/{mijloc_id}/destinatie-cd | a schimbat destinația mijlocului fix
PUT /tenants/{tenant_id}/mijloace-fixe/{mijloc_id}/cod-catalog | a schimbat codul de catalog al mijlocului fix
POST /tenants/{tenant_id}/nota-inventariere | a înregistrat rezultatul inventarierii
POST /tenants/{tenant_id}/nota-lichidare | a înregistrat o operațiune de lichidare
POST /tenants/{tenant_id}/nota-ong | a înregistrat o operațiune a entității nonprofit
POST /api/eveniment-public | eveniment din pagina publică
"""

DESCRIERI_RUTE = {tuple(r.split(" | ")[0].split(" ", 1)): r.split(" | ")[1].strip() for r in _TEXT.strip().splitlines()}

#: rutele al căror parametru nu e un document numărat: referința lui e un simbol sau un fel, nu „nr. …”
FARA_NUMAR = frozenset({("POST", "/declaratii/{tip}/valideaza"), ("POST", "/declaratii/{tip}"), ("POST", "/tenants/{tenant_id}/registre-art321/{fel}"),
                        ("POST", "/tenants/{tenant_id}/hotarare-dividende/{fel}"), ("DELETE", "/tenants/{tenant_id}/plan-conturi/{simbol}"),
                        ("PUT", "/tenants/{tenant_id}/audit/fise/{exercitiu}"), ("POST", "/tenants/{tenant_id}/audit/cereri/{cerere_id}/stare")})
