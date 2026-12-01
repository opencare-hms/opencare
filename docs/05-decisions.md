# OpenCare — Decisioni tecniche (ADR) e licenza

## A. Architecture Decision Records

Formato: contesto → decisione → conseguenze. Le decisioni possono essere riviste, ma solo con un
nuovo ADR che sostituisce il precedente (mai modificando la storia).

---

### ADR-01 — Backend Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic

**Contesto.** Team piccolo, dominio ricco di regole, necessità di OpenAPI automatico e di tipizzazione.
**Decisione.** FastAPI con Pydantic v2, SQLAlchemy 2 (async), Alembic per le migrazioni.
**Conseguenze.** (+) OpenAPI gratuito, dependency injection per RBAC, ecosistema maturo.
(−) GIL: un solo processo; accettabile con SQLite. (−) disciplina necessaria per non finire con
"router giganti": mitigata da ADR-03 e dal test di layering.

### ADR-02 — SQLite come database primario

**Contesto.** Presidi piccoli/medi, deploy on-premise senza DBA, requisito di funzionare offline.
**Decisione.** SQLite in WAL, un solo processo applicativo, backup con `VACUUM INTO`.
**Conseguenze.** (+) zero amministrazione, un file, backup banale, letture concorrenti ottime.
(−) un solo writer: i batch pesanti sono serializzati; nessuna replica nativa. Percorso di
migrazione a PostgreSQL documentato (ADR-19 e §8.4 dell'architettura) con ricerca full-text isolata
dietro interfaccia.

### ADR-03 — Strati router → service → repository, dominio puro separato

**Decisione.** Nessuna query nei router, nessun `commit` nei repository, nessun import di framework
in `domain/`.
**Conseguenze.** (+) regole critiche testabili senza database, sostituibilità dello storage.
(−) più file per feature; accettato per la natura regolata del dominio.

### ADR-04 — SQLAlchemy async + aiosqlite, transazioni `BEGIN IMMEDIATE`

**Decisione.** Sessioni async, `BEGIN IMMEDIATE` sulle scritture, `asyncio.Lock` per i batch.
**Conseguenze.** (+) niente thread pool bloccante, errori `SQLITE_BUSY` rari. (−) attenzione a non
mescolare I/O sincrono (PDF, filesystem) nel loop: eseguito in `run_in_threadpool`.

### ADR-05 — Chiavi primarie ULID

**Decisione.** `TEXT(26)` ULID generati applicativamente.
**Conseguenze.** (+) ordinabili per tempo (indici locali, cursor pagination semplice), nessuna
esposizione di contatori sequenziali. (−) 26 byte vs 16 di un UUID binario: irrilevante a questa scala.

### ADR-06 — Cifratura a riposo a livello di colonna, con tier e blind index

**Contesto.** SQLite non ha TDE; i dati sanitari sono categoria particolare (GDPR art. 9).
**Decisione.** AES-256-GCM per colonna (T1 sanitari, T3 identificatori/contatti), HKDF-SHA256 dalla
master key, blind index HMAC per uguaglianza su CF/tessera/STP/ENI. Nomi e data di nascita in chiaro
per default (T2), cifrabili con `privacy.strict_mode`.
**Conseguenze.** (+) protezione reale del file rubato per i dati sensibili, ricerca esatta possibile.
(−) niente range/ordinamento sui campi cifrati; rotazione chiavi richiede re-encryption offline
(procedura prevista in Fase 14); `privacy.strict_mode` penalizza la ricerca. Rischio residuo sui
nomi, documentato e accettato consapevolmente.

### ADR-07 — Audit log append-only con catena di hash

**Decisione.** Ogni evento di accesso/modifica con `prev_hash`/`hash`; trigger che impediscono
`UPDATE`/`DELETE`; endpoint di verifica catena.
**Conseguenze.** (+) manomissione rilevabile anche con accesso al file DB (finché la testa della
catena è nota altrove, es. report giornaliero firmato). (−) crescita lineare: retention e
partizionamento logico per anno; nessuna cancellazione prima dei termini di legge.

### ADR-08 — Immutabilità imposta dal database, non solo dal codice

**Decisione.** Trigger SQLite su referti firmati, note, transizioni, firme, pagamenti, movimenti di
magazzino; versionamento esplicito con hash.
**Conseguenze.** (+) un bug nel service non può riscrivere un referto firmato; requisito
medico-legale soddisfatto anche in caso di accesso diretto al DB. (−) migrazioni che toccano queste
tabelle devono ricreare i trigger; test dedicato.

### ADR-09 — Macchine a stati come tabelle di transizione esplicite

**Contesto.** Librerie generiche (`transitions`) aggiungono magia e stato mutabile negli oggetti.
**Decisione.** Tabelle `Transition(from, to, permission, requires, effects)` in codice, state enum
come stringhe, storico su tabella dedicata, guard esplicite.
**Conseguenze.** (+) leggibile, ispezionabile, testabile, serializzabile per l'UI (`available
transitions`), nessuna transizione implicita. (−) più codice dichiarativo da mantenere; compensato
dai test property-based.

### ADR-10 — SSE per il realtime, non WebSocket

**Decisione.** SSE unidirezionale per tabellone e code; azioni via REST.
**Conseguenze.** (+) riconnessione automatica, `Last-Event-ID`, compatibile con proxy, semplice da
auditare e limitare. (−) nessun canale bidirezionale; non serve in questa versione. Il bus
in-process richiede un solo worker (coerente con ADR-02).

### ADR-11 — Il backend restituisce codici di errore, non frasi

**Decisione.** `{code, params}`; traduzione in UI (react-i18next) e, per i PDF, cataloghi server.
**Conseguenze.** (+) una sola fonte per lingua, nessuna stringa italiana nel codice, test stabili.
(−) il client deve gestire i codici: enumerati in un file TypeScript generato dai cataloghi.

### ADR-12 — Documenti: Jinja2 → HTML → PDF (WeasyPrint primario)

**Decisione.** Un solo template HTML per anteprima, stampa e PDF; `PdfRenderer` come `Protocol`.
**Conseguenze.** (+) un solo formato da mantenere, impaginazione CSS, anteprima identica al PDF.
(−) WeasyPrint richiede GTK/Pango (su Windows installazione separata): fallback documentato =
stampa del medesimo HTML dal browser; piano B = adattatore ReportLab per i documenti obbligatori.

### ADR-13 — Frontend React + Vite + TypeScript strict, TanStack Query, i18next

**Decisione.** Nessun framework meta (Next/Remix): il backend è l'unica fonte di verità e l'app è
una SPA servita staticamente in LAN. Primitive accessibili (Radix) invece di component kit pesanti.
**Conseguenze.** (+) build semplice, deploy come file statici, controllo totale su accessibilità.
(−) routing e code-splitting a carico nostro; SSR non necessario per un gestionale interno.

### ADR-14 — Doppia codifica clinica: ICD-10 e ICD-9-CM

**Contesto.** La richiesta prevede diagnosi ICD-10; in Italia la SDO e i flussi ministeriali usano
tradizionalmente **ICD-9-CM** (diagnosi e procedure), mentre ICD-10 è usato in altri contesti
(mortalità, alcune regioni, refertazione clinica).
**Decisione.** Tabella `coding_systems` + `codes` polimorfica: la cartella clinica e i referti usano
ICD-10 di default, la SDO può mappare su ICD-9-CM quando configurato. Nessuna conversione automatica
tra sistemi: solo mappature esplicite, approvate e tracciate.
**Conseguenze.** (+) l'export SDO è compatibile con i tracciati italiani dove richiesto; nessuna
forzatura del modello clinico. (−) doppio catalogo da seedare; la validazione dei tracciati
regionali resta un adempimento del cliente (documentato).

### ADR-15 — Deploy senza Docker

**Contesto.** Vincolo esplicito del committente; il testo della Fase 1 citava Docker Compose.
**Decisione.** Il vincolo prevale: servizi nativi (systemd su Linux, NSSM/Task Scheduler su Windows),
Caddy come reverse proxy, script di install/backup/upgrade in `scripts/`. Nessun `docker-compose.yml`
nel repository.
**Conseguenze.** (+) nessuna dipendenza da runtime container in ospedali con policy restrittive.
(−) matrice di installazione più ampia da documentare e testare (Fase 14).

### ADR-16 — Un solo ospedale per installazione

**Decisione.** `organization` esiste come entità (per dati, logo, parametri) ma l'installazione
serve una struttura; nessun multi-tenancy.
**Conseguenze.** (+) isolamento dei dati banale (un DB per ospedale), backup e oblio semplici.
(−) una installazione per ospedale da gestire; accettato per il target.

### ADR-17 — Modalità offline PS con dataset minimo

**Decisione.** Solo accettazione + triage minimale in IndexedDB, TTL 72 h, sincronizzazione
idempotente, conflitti in coda di verifica. Nessuna cifratura locale con chiave sul dispositivo.
**Conseguenze.** (+) l'emergenza funziona anche con server irraggiungibile. (−) rischio residuo sui
tablet; richiesti dispositivi aziendali gestiti e blocco schermo. Alternativa (container crittografico
con chiave di reparto) valutata e scartata: falsa sicurezza senza secure element.

### ADR-18 — Nessuna cancellazione fisica dei dati clinici

**Decisione.** `voided_at`/`status`/`anonymized_at`; `DELETE` solo su tabelle tecniche figlie.
**Conseguenze.** (+) storia integra, audit coerente, obblighi di conservazione rispettati.
(−) crescita del DB: mitigata da archivio e retention con scarto approvato.

### ADR-19 — Ricerca paziente dietro interfaccia `PatientSearchBackend`

**Decisione.** Implementazione SQLite = indice normalizzato + FTS5 trigram; interfaccia sostituibile
con PostgreSQL `pg_trgm`.
**Conseguenze.** (+) nessun lock-in SQLite nella logica di ricerca; benchmark misurabile.
(−) una dipendenza da FTS5 (presente nelle build standard Python/SQLite; verificata 3.49.1).

### ADR-20 — Testing: dominio puro + integrazione API + pochi E2E mirati

**Decisione.** pytest/hypothesis sul dominio, httpx AsyncClient sull'API con SQLite temporaneo,
Playwright solo sui 5 flussi critici (accesso PS, ricovero da PS, referto con addendum, offline
sync, chiusura cassa).
**Conseguenze.** (+) suite veloce e mirata sulle regole che possono fare danno. (−) UI non coperta
in modo esaustivo: accettato, con test manuali guidati in ogni fase.

### ADR-21 — File su filesystem, metadati e hash nel database

**Decisione.** `storage/<anno>/<mese>/<ulid>.<ext>`, SHA-256 registrato; nessun blob nel DB.
**Conseguenze.** (+) backup incrementale semplice, DB leggero. (−) coerenza DB↔filesystem da
verificare con un job (`storage.verify`) e includere nel backup.

---

## B. Licenza

### B.1 Raccomandazione: **AGPL-3.0-or-later**

Motivazioni:

1. **Natura del software.** Un HIS viene erogato agli operatori spesso come servizio in rete, non
   distribuito come binario. AGPL copre esplicitamente l'uso in rete: chi modifica OpenCare e lo
   mette a disposizione di un ospedale deve rendere disponibili le modifiche. Questo impedisce che
   un fornitore prenda il progetto, lo chiuda e lo rivenda come "sua" soluzione, lasciando la
   comunità senza i miglioramenti.
2. **Sanità pubblica e ONG.** Il modello ISF/Open Hospital funziona quando i miglioramenti tornano
   alla comunità: il copyleft forte massimizza questo effetto, soprattutto per adattamenti
   regionali (tracciati SDO, codifiche, modulistica).
3. **Auditabilità.** Chi usa OpenCare in ambito clinico deve poter ispezionare il codice che ha in
   esercizio: AGPL rende questo un diritto, non una cortesia.
4. **Compatibilità.** AGPLv3 è compatibile con le dipendenze previste (MIT/BSD/Apache-2.0: FastAPI,
   SQLAlchemy, React, Vite, WeasyPrint, ReportLab). Non è compatibile con componenti GPLv2-only o
   proprietari: da verificare in CI con un controllo licenze.

Rischi e mitigazioni: alcune aziende sanitarie evitano AGPL per policy interna → si può offrire una
**licenza commerciale duale** (richiede CLA dai contributori, da istituire prima del primo contributo
esterno) e un'eccezione di linking se necessaria.

### B.2 Alternativa: **MIT**

Scegliere MIT se l'obiettivo primario è la massima adozione/incorporazione anche da parte di
fornitori commerciali, accettando che un concorrente possa chiudere il fork. MIT è più semplice per
un ospedale che vuole integrare parti del codice in un proprio sistema.

**Decisione proposta:** AGPLv3, con `LICENSE` e header SPDX (`AGPL-3.0-or-later`) aggiunti alla
Fase 1. **Conferma richiesta al committente** (una riga: "AGPL" o "MIT").

### B.3 Originalità

Nessun codice, schema SQL o testo è tratto da Open Hospital (GPLv3). Il progetto replica solo
funzionalità e concetti di dominio, che non sono proteggibili. Le stringhe dell'interfaccia sono
scritte ex novo; i cataloghi (ICD, ATC, esami) provengono da fonti pubbliche con le rispettive
condizioni d'uso, documentate in `NOTICE` alla Fase 14.

---

## C. Roadmap delle fasi e criteri di uscita

| Fase | Contenuto | Criterio di uscita (verificabile) |
|------|-----------|----------------------------------|
| 0 | Architettura, ER, macchine a stati, endpoint, ADR | Documenti coerenti, nessun segnaposto, revisione del committente |
| 1 | Setup, DB, migrazioni, auth, RBAC, audit, BTG | Login/refresh/logout, 403 per permesso mancante, audit verificabile, BTG con motivo, migrazioni reversibili |
| 2 | Anagrafica, provvisori, fusione, configurazioni | Ricerca < 300 ms misurata su 500k, fusione con storico, duplicati |
| 3 | ADT: reparti, letti, ricoveri, trasferimenti, dimissioni | Mappa letti coerente, ricovero da PS, dimissione con SDO draft |
| 4 | PS: accettazione, triage, codici, macchina a stati | 22 transizioni testate, override motivato, retriage storico, registrazione < 30 s |
| 5 | PS: diario, tabellone SSE, indicatori, registro | Eventi SSE senza dati sensibili, indicatori corretti su casi noti, PDF timeline |
| 6 | Refertazione: modelli, ciclo, firma, versioni | Immutabilità verificata via DB, addendum, hash verificabile, 0 update su firmati |
| 7 | Verbali PS e modulistica con editor | 9 verbali generati, template versionati, firma grafometrica opzionale |
| 8 | Protocollo, SDO/flussi, certificati, archivio, consensi | Numerazione senza buchi, controlli di completezza bloccanti, retention |
| 9 | Stato generale e banner | Derivazione da eventi corretta, un solo luogo, override tracciato |
| 10 | Ambulatorio, agenda, laboratorio | Prenotazione/coda/visita, risultati con flag e storico |
| 11 | Farmacia e magazzino, kit PS | Giacenze da movimenti, scadenze, kit incompleto → alert |
| 12 | Fatturazione/ticket/cassa, materno-infantile | Ticket PS con esenzione, chiusura cassa con differenza, parto→neonato |
| 13 | Statistiche e report | Export CSV/XLSX/PDF, indicatori PS/ricoveri coerenti |
| 14 | i18n completa, seed, E2E, documentazione | App in IT/EN/FR senza stringhe hardcoded, E2E verdi, manuale IT |

---

## D. Decisioni ambigue — scelte fatte e da confermare

| # | Ambiguità | Scelta adottata | Nota |
|---|-----------|-----------------|------|
| 1 | "NON USARE DOCKER" vs "Fase 1: Docker Compose" | **Niente Docker**: servizi nativi + script | Il vincolo esplicito prevale; se serve, un compose opzionale può essere aggiunto come extra non supportato |
| 2 | ICD-10 richiesto, SDO italiana usa ICD-9-CM | Doppia codifica configurabile | ADR-14 |
| 3 | Firma grafometrica "opzionale" | Canvas + hash + metadati, interfaccia plugin | Nessun SDK hardware incluso |
| 4 | WeasyPrint su Windows | WeasyPrint primario, fallback stampa browser | Rischio annotato; piano B ReportLab |
| 5 | Cifratura nomi vs ricerca < 300 ms | Nomi in chiaro (T2) di default, `privacy.strict_mode` | ADR-06 |
| 6 | "500.000 anagrafiche" su hardware modesto | Benchmark reale in Fase 2, nessuna promessa non misurata | Se il target non è raggiunto, si documenta il numero effettivo |
| 7 | Email/reportistica verso l'esterno | Nessun invio automatico: consegna referti solo stampa/download nella prima versione | GDPR e assenza di rete |
| 8 | Ruolo "direzione" | `medical_director` + `readonly_auditor` | Mappabile in Fase 1 |
| 9 | Lingua dei PDF | Catalogo server IT/EN/FR, default IT | Il documento firmato conserva la lingua di emissione |
| 10 | FHIR "opzionale" | Adattatore in sola lettura, Fase 13+ | Nessuna scrittura via FHIR |
