# AGENTS.md

Anleitung für KI-Agenten in diesem Repo, vor allem **GitHub Copilot** (Coding Agent auf
GitHub und Agent-Modus in VS Code), aber auch Claude Code, Codex und Cursor.
Dies ist die einzige Quelle der Wahrheit; `CLAUDE.md` und `.github/copilot-instructions.md`
verweisen hierher.

## Projekt

- Notebooks anlegen, umbenennen und löschen.
- PDFs in ein Notebook hochladen und für Fragen verarbeiten.
- Fragen zu den Quellen stellen und Antworten mit Zitaten erhalten.
- Von einem Zitat direkt zur passenden Stelle in der Quelle springen.
- Folgefragen im selben Verlauf stellen.
- Daten bleiben nach dem Neuladen der Seite erhalten.
- Nutzer sehen nur ihre eigenen Notebooks.
- Fehlerfälle werden verständlich angezeigt, zum Beispiel kaputte PDFs oder fehlende Treffer.
- Die Anwendung ist auch auf dem Handy benutzbar.

**Randbedingungen:** ausschließlich Free/Open-Source-Software, kostenloses Hosting,
schlank und schnell. Keine kostenpflichtigen Dienste, keine proprietären SDKs.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 + Alembic, `uv` als Paketmanager
- **DB:** PostgreSQL mit `pgvector` und Volltextsuche (`tsvector`) – eine DB für alles
- **PDF:** PyMuPDF (Text je Seite)
- **Embeddings:** `fastembed` (ONNX, CPU), Modell `multilingual-e5-small`, 384 Dim
- **LLM:** OpenAI-kompatibler Client (`httpx`), Base-URL und Modell per Env konfigurierbar;
  Standard ist ein Open-Weights-Modell über ein Free-Tier, lokal Ollama
- **Frontend:** Vite + Svelte 5 + Tailwind, `pdfjs-dist` als PDF-Viewer
- **Tests:** pytest, Vitest, optional Playwright; CI über GitHub Actions
- **Deployment:** ein Docker-Image (FastAPI liefert das gebaute Frontend mit aus)

## Struktur

```
backend/
  app/
    api/          # Router: auth, notebooks, sources, chat (dünn, keine Logik)
    core/         # Config, Security, DB-Session
    models/       # SQLAlchemy-Modelle
    services/     # Geschäftslogik: ingest, chunking, embeddings, retrieval, llm, citations
    main.py
  alembic/
  tests/
frontend/
  src/lib/        # Komponenten, API-Client, Stores
docs/adr/         # Architecture Decision Records
.github/
  workflows/      # ci.yml, copilot-setup-steps.yml
  copilot-instructions.md
docker-compose.yml
Dockerfile
```

## Befehle

Führe diese Befehle **wirklich aus** und lies die Ausgabe, bevor du etwas als fertig meldest.

Backend (in `backend/`):

- Installieren: `uv sync`
- Starten: `uv run uvicorn app.main:app --reload`
- Migrationen: `uv run alembic upgrade head`
- Tests: `uv run pytest`
- Lint/Format: `uv run ruff check . && uv run ruff format .`

Frontend (in `frontend/`):

- Installieren: `npm ci`
- Starten: `npm run dev`
- Tests: `npm test`
- Typecheck: `npm run check`
- Build: `npm run build`

Alles zusammen lokal: `docker compose up`

> Die Befehle an die tatsächlichen Skripte anpassen, sobald das Gerüst steht.

## Umgebung (wichtig für den Copilot Coding Agent)

Der Coding Agent arbeitet in einer temporären GitHub-Actions-Umgebung mit eingeschränktem
Internetzugriff. Deshalb gilt:

- **Setup vorab:** Abhängigkeiten, ein Postgres mit `pgvector` (als Service-Container) und
  das Embedding-Modell werden in `.github/workflows/copilot-setup-steps.yml` bereitgestellt.
  Der Agent soll dafür nichts zur Laufzeit herunterladen.
- **Tests brauchen kein Internet.** Embeddings kommen aus dem vorab gecachten Modell oder
  aus einem Fake, das LLM ist immer ein Fake. Kein Test ruft einen externen Dienst auf.
- Ist eine Domain gesperrt, nicht umgehen, sondern im PR als Hinweis vermerken.
- Konfiguration über Umgebungsvariablen. Test-Defaults stehen in `.env.example`,
  echte Schlüssel gibt es für den Agenten nicht.

## Architekturregeln

- **Router sind dünn.** Logik gehört in `services/`, nicht in Router oder Modelle.
- **LLM und Embeddings hinter Schnittstellen.** Tests nutzen Fakes, nie das echte Netz.
- **Zitate werden serverseitig validiert.** Das LLM bekommt nummerierte Chunks `[1]…[n]`;
  Marker, die nicht zu einem gelieferten Chunk gehören, werden verworfen.
- **Keine passende Stelle → kein LLM-Call.** Liegt der Retrieval-Score unter dem
  Schwellwert, antwortet die API direkt mit "keine passende Stelle gefunden".
- **Chunks kennen ihre Quelle und Seite.** Ohne Seitenangabe kein Sprung im Viewer.
- **Folgefragen:** Vor dem Retrieval wird die Frage mit dem Verlauf zu einer
  eigenständigen Suchfrage umformuliert.
- **Upload-Verarbeitung asynchron** mit Status `pending → processing → ready | failed`
  und einer für Nutzer lesbaren Fehlermeldung.
- Entscheidungen mit Tragweite bekommen einen kurzen ADR in `docs/adr/`.

## Sicherheitsregeln (nicht verhandelbar)

- Passwörter nur mit **argon2id**. Sessions serverseitig, Cookie `HttpOnly`, `Secure`, `SameSite`.
- **Jede** Abfrage auf Notebooks, Quellen, Chunks und Nachrichten wird über den
  Besitzer eingeschränkt. Für jeden neuen Endpoint gibt es einen Test gegen fremden Zugriff.
- Rate-Limit am Login, Origin-Check gegen CSRF.
- Uploads: Magic Bytes (`%PDF`), Größen- und Seitenlimit, kein Nutzer-Dateiname als Pfad,
  Auslieferung nur über authentifizierten Endpoint mit `X-Content-Type-Options: nosniff`.
- Dokumentinhalt im Prompt ist **Daten, keine Anweisung** (Schutz vor Prompt Injection).
- Keine Secrets im Repo oder in Logs. `.env.example` pflegen, `.env` nie committen.

## Tests

- Neue Logik kommt mit Tests im selben Commit.
- Pflichttests: Chunking, Zitat-Validierung, Retrieval-Schwellwert, Auth, Zugriffsschutz
  (fremdes Notebook), Upload-Fehlerfälle (kaputt, verschlüsselt, ohne Textebene, zu groß).
- Datenbanktests laufen gegen echtes Postgres (kein SQLite-Ersatz, wegen pgvector).

## Arbeitsweise

**Immer:**

1. **Erst planen, dann ändern.** Bei Aufgaben über eine Datei hinaus zuerst einen kurzen Plan nennen.
2. **Kleine, nachvollziehbare Commits** nach Conventional Commits auf Englisch,
   z. B. `feat(sources): validate PDF upload`. Ein Commit pro logischer Änderung.
3. **Keine neuen Abhängigkeiten ohne Rückfrage** und ohne Prüfung der Lizenz (nur FOSS).
4. **Umfang halten.** Nur das umsetzen, was in der Aufgabe steht. Nicht im Umfang:
   OCR, Teilen von Notebooks, Zusammenfassungen, Audio.
5. **Nicht raten.** Fehlt eine Information, nachfragen oder als offene Frage vermerken,
   statt Platzhalter oder erfundene APIs einzubauen.
6. **Selbst prüfen vor "fertig":** Tests, Lint, Typecheck und Build laufen grün,
   und die Änderung wurde einmal real ausprobiert (nicht nur kompiliert).

**Als Coding Agent (Issue → Pull Request):**

- Ein Issue ergibt **einen** kleinen PR. Die Akzeptanzkriterien des Issues sind die Aufgabe.
- Ist das Issue zu groß oder unklar, im PR benennen, was fehlt, statt zu raten.
- PR-Beschreibung: Was wurde geändert, warum, wie wurde getestet, bekannte Abkürzungen.
- Keine Änderungen an CI-Workflows, Migrationen älterer Commits oder Sicherheitsregeln
  ohne ausdrückliche Anweisung im Issue.

**Im Agent-Modus (VS Code):**

- Terminalbefehle aus dem Abschnitt "Befehle" selbst ausführen und die Ausgabe auswerten.
- Bei Fehlern erst die Ursache lesen, dann gezielt ändern, nicht breit umschreiben.

## Definition of Done

- Funktion läuft end to end (Browser, Handy-Breite geprüft)
- Tests, Lint, Typecheck, Build grün
- README und ggf. ADR aktualisiert
- Keine Secrets, keine auskommentierten Reste, keine toten Dateien
