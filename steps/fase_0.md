# Fase 0 — Architettura e fondamenta progettuali

Data: 2026-11-25
Stato: **completata** (in attesa di conferma su licenza e su due punti aperti)

## 1. Cosa è stato prodotto

| File | Contenuto |
|------|-----------|
| `docs/01-architecture.md` | Visione, principi, architettura logica, stratificazione, realtime, offline, SQLite, sicurezza/GDPR, immutabilità, i18n, PDF, ricerca, deploy senza Docker, testing, struttura cartelle, rischi |
| `docs/02-data-model.md` | Convenzioni, 10 diagrammi ER Mermaid per dominio, dizionario delle tabelle critiche, trigger, CHECK, indici, piano delle migrazioni |
| `docs/03-state-machines.md` | Macchina a stati PS (22 transizioni con permessi/guard/effetti), triage e ritriage, stato generale del paziente con regole di precedenza, ciclo del referto, ricovero, visita, richieste, documenti |
| `docs/04-api.md` | Convenzioni API, errori di dominio, ~230 endpoint con permessi, contratto SSE |
| `docs/05-decisions.md` | 21 ADR, scelta licenza motivata (AGPLv3 raccomandata, MIT alternativa), roadmap con criteri di uscita, 10 ambiguità risolte |
| `steps/fase_0.md` | Questo riepilogo |

Cartelle create (vuote, pronte per le fasi successive): `backend/opencare/{core,db,domain,api,modules/*}`,
`backend/{tests,seeds,migrations}`, `frontend/src/{app,routes,features,components/ui,lib,styles,types}`,
`frontend/{public,tests}`, `scripts/`.

## 2. Come verificare (manuale, senza codice eseguibile)

Non c'è ancora applicazione da avviare: la verifica della Fase 0 è documentale.

### 2.1 Rendering dei diagrammi

I diagrammi Mermaid sono in blocchi ```mermaid``` dentro `docs/01`, `docs/02`, `docs/03`.

- **VS Code**: installare l'estensione "Markdown Preview Mermaid Support", aprire il file e
  `Ctrl+Shift+V`.
- **Browser**: incollare il contenuto di un blocco su <https://mermaid.live> per il rendering
  interattivo.
- Verificare in particolare: i 10 diagrammi ER (nessun nome di entità orfano) e il diagramma PS
  (`stateDiagram-v2`), che deve mostrare 16 stati e la chiusura verso gli stati terminali.

### 2.2 Checklist di coerenza (da spuntare a mano)

- [ ] Ogni modulo funzionale richiesto (1–13) ha almeno una sezione nel modello dati e almeno un
      gruppo di endpoint.
- [ ] I 5 codici colore compaiono con target 0/15/60/120/240 minuti, etichetta e icona (§3.1 di
      `03-state-machines.md`).
- [ ] Gli stati PS richiesti sono tutti presenti: Registrato, attesa triage, triagiato, in visita,
      in trattamento, attesa esami, attesa consulenza, OBI, boarding, ricoverato, trasferito,
      dimesso, allontanamento (prima/durante), rifiuto, deceduto.
- [ ] Le transizioni non valide sono elencate come rifiutate (409) e la rettifica da `DECEASED`
      richiede permesso speciale + doppia approvazione.
- [ ] I documenti firmati non sono cancellabili né sovrascrivibili: trigger DB + versioni + addendum.
- [ ] Cifratura, blind index, audit con hash chain, break-the-glass, anonimizzazione sono descritti
      con il livello di dettaglio sufficiente a implementarli senza ambiguità.
- [ ] Nessun riferimento a Docker nel piano di deploy (vedi ambiguità #1 in `05-decisions.md`).
- [ ] Licenza proposta e motivata; nessun testo o schema copiato da Open Hospital.

### 2.3 Comandi utili (solo ispezione)

```bash
# elenco artefatti
find opencare/docs opencare/steps -type f -maxdepth 2

# conteggio endpoint dichiarati (indicativo)
grep -c '^| \(GET\|POST\|PATCH\|PUT\|DELETE\) |' opencare/docs/04-api.md

# tutti gli stati PS dichiarati nella macchina a stati
grep -o '`[A-Z_]\{3,\}`' opencare/docs/03-state-machines.md | sort -u | head -40
```

## 3. Cosa verificare a mano (sintesi per il committente)

1. **Target di attesa**: 0/15/60/120/240 minuti sono corretti per il tuo contesto? Sono
   configurabili, ma i default del seed dipendono da te.
2. **Rettifica del decesso**: il flusso a doppia approvazione corrisponde alla prassi del presidio?
3. **Ruoli**: la mappatura proposta (`medical_director`, `er_triage_nurse`, …) copre la tua
   organizzazione? Mancano ruoli (es. ostetrica, tecnico radiologia, OSS)?
4. **SDO**: usate ICD-9-CM? Quale tracciato regionale? (bloccante per la Fase 8, non per la 1–7)
5. **Licenza**: AGPLv3 (raccomandata) o MIT?
6. **Cifratura nomi**: accetti il compromesso T2 (nomi in chiaro per la ricerca veloce) o vuoi
   `privacy.strict_mode` come default?

## 4. Anomalia rilevata nella cartella di lavoro (importante)

Durante la Fase 0 sono comparsi in `opencare/` file **non creati da questa sessione**:
`backend/Dockerfile`, `backend/requirements.txt`, `backend/app/**`, `docker-compose.yml`, `Makefile`,
`.env.example`, `frontend/**`. Sono stati scritti tra le 16:51 e le 16:55 del 2026-11-25, cioè
mentre questa sessione lavorava, e seguono un'architettura diversa (`backend/app`, Docker).

Questa sessione **non li ha modificati né cancellati** e ha scritto solo in `docs/` e `steps/`.
Prima della Fase 1 serve una decisione:

- **A.** adottare lo scheletro esistente in `backend/app` (richiede di rivedere ADR-03 e ADR-15 e di
  rimuovere Docker), oppure
- **B.** partire dall'architettura di questi documenti in una cartella pulita
  (es. `opencare/` svuotata dei file estranei, oppure `opencare-v2/`), oppure
- **C.** attendere che l'altra lavorazione finisca e riconciliare i due alberi.

Senza questa decisione, la Fase 1 rischia di sovrascrivere lavoro di un'altra sessione.

## 5. Prossima fase (Fase 1) — piano pronto

1. `backend/pyproject.toml` con dipendenze pinnate; `uv`/`pip` in venv locale (niente Docker).
2. `core/config.py` (pydantic-settings), `core/crypto.py` (AES-GCM + HKDF + blind index),
   `core/security.py` (Argon2id, JWT, refresh rotation), `core/audit.py` (hash chain).
3. `db/session.py` con i PRAGMA, `db/types.py` (`EncryptedString`, `BlindIndex`), trigger audit.
4. Migrazione `0001_core` + seed ruoli/permessi/utente admin.
5. API `/auth/*`, `/admin/users|roles`, `/admin/audit-log`, break-the-glass.
6. Test: login/refresh/riuso token, 403 per permesso, audit verificabile, BTG con e senza motivo,
   catena hash manomessa → rilevata.

**Bloccante per iniziare:** decisione sul punto 4 (cartella) e conferma licenza.
