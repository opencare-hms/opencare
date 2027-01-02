# Confronto con i software ospedalieri professionali

Data: 2 gennaio 2027. Confronto tra OpenCare e i principali software usati negli
ospedali italiani: OpenELIS (laboratorio), CliniClick (cartella clinica, PS, sale
operatorie, terapia intensiva), Arianna / Dedalus Screening (programmi di
screening oncologici) e i requisiti tipici dei gestionali ospedalieri italiani
(ADT e SDO, triage a cinque codici, CUP e ambulatori, FSE e flussi sanitari,
blocco operatorio, terapia intensiva, laboratorio e diagnostica per immagini,
farmacia e ciclo del farmaco, screening, refertazione e firma).

Legenda: **Sì** = già in OpenCare; **Nuovo** = aggiunto con questo lavoro;
**No** = mancante, da valutare.

## 1. OpenELIS Global (laboratorio)

| Funzione OpenELIS | OpenCare | Note |
|---|---|---|
| Anagrafica pazienti e richieste di laboratorio | Sì | Anagrafica unica con cifratura, richieste `service_requests` |
| Catalogo esami, intervalli di riferimento | Sì | 797 esami nel seed, fasce per sesso ed età |
| Inserimento e validazione dei risultati | Sì | Risultati con validazione e serie |
| Refertazione con versioni, firma e PDF | Sì | Modulo referti con firma e addendum |
| Codici LOINC e FHIR | Parziale | Permesso `fhir.read`; mapping LOINC non completo |
| Workplan di laboratorio per postazione | Parziale | Coda e assegnazione richieste; manca la vista per postazione |
| Campioni: accettazione, barcode, aliquote, deposito | Parziale | Richieste e stato; manca la gestione fisica di campioni e aliquote |
| Reazioni a catena (reflex), valori calcolati | No | Da aggiungere: regole su catalogo esami |
| Controllo qualità (Levey-Jennings, Westgard) | No | Da aggiungere: carte di controllo e regole |
| Non conformità dei campioni | No | Da aggiungere: registro non conformità |
| Interfacciamento strumenti (ASTM, HL7, CSV) | No | Solo Orthanc per immagini |
| Invio a laboratori esterni | No | Da aggiungere: referral e manifesti |
| Firma elettronica per utente | Sì | Firma su referti e documenti |

## 2. CliniClick (Agile) e gestionali ospedalieri italiani

| Funzione CliniClick / gestionali italiani | OpenCare | Note |
|---|---|---|
| Cartella clinica con diario e modulistica personalizzabile | Sì | Diario append-only, modelli Jinja2 versionati |
| Accettazione, trasferimenti, dimissione (ADT) | Sì | Ricoveri, letti, trasferimenti, dimissioni |
| Pronto soccorso con triage | Sì | Cinque codici, rivalutazioni, percorsi |
| Scheda unica di terapia: prescrizione e somministrazione | Parziale | Prescrizioni ambulatoriali e farmacia; manca l'orario di somministrazione in reparto |
| Parametri vitali con grafici e NEWS2 | Parziale | Osservazioni e NEWS2 registrati; mancano i grafici |
| Bilancio idrico | Parziale | Osservazioni di tipo dedicato; manca il bilancio entrate/uscite |
| Blocco operatorio: lista, check-list, cartella anestesiologica, registro | **Nuovo** | Modulo «Blocco operatorio» (migrazione 0019) |
| Terapia intensiva: posti letto con parametri e score | Parziale | Parametri e NEWS2; mancano score SOFA/APACHE e grafici |
| Identificazione con braccialetto e QR code | No | Da aggiungere: stampa braccialetti e QR |
| Verifica qualità e coerenza SDO | Parziale | Flussi SDO/PS e controllo errori; manca il cruscotto di compilazione |
| Consulenze e richieste prestazioni | Parziale | Prestazioni in pronto soccorso; manca il circuito consulenze in reparto |
| Consegne del giorno e bacheca | Sì | Consegne infermieristiche e diario |
| Dieta e pasti | No | Da aggiungere |
| Firma digitale dei documenti | Sì | Firma con impronta grafometrica e hash |
| Flussi SDO/SDAO, EMUR, FSE, CUP, conservazione | Parziale | Protocollo, flussi e archivio; manca l'integrazione con FSE e CUP regionali |
| Ospedali di comunità e consultori | Parziale | Strutture multiple, ambulatori, materno-infantile |

## 3. Arianna / Dedalus Screening

| Funzione dello screening | OpenCare | Note |
|---|---|---|
| Programmi di screening (cervice, mammella, colon-retto e altri) | **Nuovo** | Programma con tipo, sesso, fascia di età, intervallo |
| Popolazione bersaglio dalla fascia di età e sesso | **Nuovo** | Estrazione delle persone attive idonee |
| Invito, sollecito, appuntamento | **Nuovo** | Stati pianificato, inviato, prenotato, eseguito, rifiutato, assente |
| Esito del test e approfondimento di secondo livello | **Nuovo** | Positivo con invio a secondo livello e esito finale |
| Esclusioni temporanee e definitive | **Nuovo** | Con data di fine per le temporanee, controllo sovrapposizione |
| Indicatori: estensione, adesione, positivi, secondo livello | **Nuovo** | Cruscotto del programma |
| Registro di screening e calendario dei richiami | Parziale | Richiami gestiti con l'intervallo del programma |
| Integrazione con anagrafe regionale, vaccinazioni e flussi SPS | No | Dipende da sistemi regionali esterni |
| Invio massivo di lettere e stampa esiti | No | Gli inviti restano un registro interno |

## 4. Altri requisiti tipici italiani

| Requisito | OpenCare | Note |
|---|---|---|
| Multi-struttura con utenti separati | Sì | Codice struttura al login |
| Ruoli e permessi configurabili | Sì | Catalogo permessi e ruoli clonabili |
| Audit immutabile e break-the-glass | Sì | Catena di hash verificabile |
| GDPR: anonimizzazione, consensi | Sì | Anonimizzazione e consensi del paziente |
| Statistiche e indicatori di direzione | Sì | Indicatori, pronto soccorso, esportazioni |
| Fatturazione, cassa, ticket, esenzioni | Sì | Modulo fatturazione |
| Farmacia: lotti, giacenze, soglie, kit d'urgenza | Sì | Modulo farmacia |
| Materno-infantile e vaccinazioni | Sì | Percorso nascita e certificato vaccinale |

## 5. Cosa resta da fare, in ordine di priorità

1. Laboratorio: controllo qualità (Levey-Jennings, Westgard), non conformità,
   reazioni a catena e valori calcolati, campioni con barcode e aliquote.
2. Reparto: scheda unica di terapia con orari, bilancio idrico, grafici dei
   parametri, score SOFA/APACHE, dieta e pasti.
3. Braccialetto identificativo con QR code e ricerca da mobile.
4. Consulenze e richieste prestazioni in reparto.
5. Integrazioni regionali: FSE, CUP, flussi SDO/SDAO, conservazione sostitutiva.

## 6. Come provare i due moduli nuovi

- **Screening oncologici**: voce di menu «Screening oncologici». Creare un
  programma, scegliere la fascia di età, «Genera inviti», «Invia», «Sollecita»,
  «Prenota», «Esito», «Secondo livello». In alto gli indicatori di estensione e
  adesione.
- **Blocco operatorio**: voce di menu «Blocco operatorio». Creare una seduta,
  aggiungere interventi alla lista, aprire un intervento per check-list
  (Sign in, Time out, Sign out), cartella anestesiologica, registro operatorio e
  chiusura.

Permessi: `screening.read`, `screening.manage`, `surgery.read`, `surgery.plan`,
`surgery.record`. L'amministratore li ha tutti; i ruoli predefiniti di direzione
sanitaria, reparto, amministrativo e ostetrica li hanno ricevuti secondo
competenza.
