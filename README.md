# NotebookLM

Kleiner NotebookLM-Klon: Notebooks anlegen, PDFs hochladen, Fragen stellen und Antworten
mit Zitaten erhalten. Regeln für Mitwirkende und KI-Agenten stehen in [AGENTS.md](./AGENTS.md).

**Stand:** Anmeldung, Notebook-Verwaltung, PDF-Upload, lokale Embeddings, Hybrid-Suche
und Chat mit serverseitig geprüften Zitaten. Zitate öffnen die PDF auf der passenden Seite.

## Schnellstart (Docker)

```sh
docker compose up --build
```

Die App läuft dann unter <http://localhost:8000>. Beim Start werden die Migrationen ausgeführt.

### Über einen Tunnel im Internet zeigen (Demo)

Anleitung für einen kostenlosen Cloudflare Quick Tunnel: [docs/demo.md](./docs/demo.md).
Kurz: `ALLOWED_ORIGINS` muss die Tunnel-URL enthalten; der Origin-Check erlaubt nur exakte Treffer.

## Entwicklung

Voraussetzungen: Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22, Docker (für Postgres).

```sh
docker compose up -d db          # Postgres mit pgvector, inkl. Testdatenbank
cp .env.example .env

cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload   # http://localhost:8000

cd frontend
npm ci
npm run dev                            # http://localhost:5173, /api wird an :8000 weitergeleitet
```

`frontend/package-lock.json` und `backend/uv.lock` halten die Abhängigkeiten fest.

### Prüfen

| Bereich | Befehl (im jeweiligen Ordner) |
|---|---|
| Backend Tests | `uv run pytest` (braucht Postgres, siehe `TEST_DATABASE_URL`) |
| Backend Lint | `uv run ruff check . && uv run ruff format .` |
| Frontend Tests | `npm test` |
| Frontend Typecheck | `npm run check` |
| Frontend Build | `npm run build` |

Datenbanktests laufen gegen echtes Postgres (kein SQLite) und rollen jeden Test zurück.

## Konfiguration

Alle Werte kommen aus Umgebungsvariablen, Vorlage: [.env.example](./.env.example).

| Variable | Standard | Bedeutung |
|---|---|---|
| `DATABASE_URL` | lokale Postgres-URL | Datenbank (`postgresql+asyncpg://…`) |
| `TEST_DATABASE_URL` | `…/notebooklm_test` | Datenbank für pytest |
| `REGISTRATION_ENABLED` | `true` | Registrierung neuer Nutzer erlauben |
| `SESSION_TTL_DAYS` | `14` | Absolute Lebensdauer einer Sitzung |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://localhost:8000` | Erlaubte `Origin`-Werte für schreibende Anfragen (CSRF) |
| `COOKIE_SECURE` | `true` | Nur lokal ohne HTTPS auf `false` setzen |
| `LOGIN_MAX_ATTEMPTS` / `LOGIN_WINDOW_SECONDS` | `5` / `900` | Rate-Limit für fehlgeschlagene Logins |
| `STATIC_DIR` | – | Pfad zum gebauten Frontend (im Docker-Image gesetzt) |
| `UPLOAD_DIR` | `data/uploads` | Verzeichnis für PDF-Dateien |
| `MAX_UPLOAD_BYTES` | `26214400` | Maximale PDF-Größe in Bytes (25 MB) |
| `MAX_PDF_PAGES` | `500` | Maximale Seitenzahl pro PDF |
| `EMBEDDING_CACHE_DIR` | `data/models` | Cache für das lokale FastEmbed-Modell |
| `LLM_BASE_URL` | `http://ollama:11434/v1` (Compose) | Basis-URL des OpenAI-kompatiblen Endpunkts |
| `LLM_MODEL` | `qwen2.5:7b` (Compose) | Modellname am Endpunkt |
| `LLM_API_KEY` | `ollama` (Compose) | Ollama ignoriert diesen Kompatibilitätswert |
| `LLM_MAX_TOKENS` | `256` | Maximale Länge einer Antwort |
| `LLM_TIMEOUT_SECONDS` | `120` | Zeitlimit für lokale CPU-Inferenz |

## Anmeldung

- Benutzername (3–32 Zeichen: `A–Z a–z 0–9 _ . -`, Groß-/Kleinschreibung egal) und Passwort (10–128 Zeichen).
- Passwörter: argon2id. Sitzungen liegen serverseitig; das Cookie `session` ist `HttpOnly`, `Secure`, `SameSite=Lax`.
- Schreibende Anfragen brauchen einen erlaubten `Origin`-Header.
- Endpoints: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/health`.

## Notebooks

Angemeldete Nutzer können eigene Notebooks erstellen, auflisten, umbenennen und löschen.
Jeder Zugriff ist auf den Besitzer beschränkt.

- `GET /api/notebooks`
- `POST /api/notebooks` mit `{ "title": "..." }`
- `GET /api/notebooks/{id}`
- `PATCH /api/notebooks/{id}` mit `{ "title": "..." }`
- `DELETE /api/notebooks/{id}`

## PDF-Quellen

Ein Notebook-Besitzer kann PDFs bis 25 MB und 500 Seiten hochladen. Magic Bytes,
Lesbarkeit, Verschlüsselung und extrahierbare Textebene werden geprüft. Die
Textextraktion läuft nach dem Upload; Seiten und Verarbeitungsstatus werden gespeichert.
Quelldateien liegen unter zufälligen Schlüsseln und sind nur über authentifizierte
Endpoints abrufbar. Docker Compose persistiert Uploads in einem eigenen Volume.

- `GET /api/notebooks/{id}/sources`
- `POST /api/notebooks/{id}/sources?filename=...` mit rohem PDF-Body
- `GET /api/notebooks/{id}/sources/{source_id}/file`
- `DELETE /api/notebooks/{id}/sources/{source_id}`

Für PDF-Textextraktion wird PyMuPDF unter AGPL-3.0 verwendet. Bei öffentlichem
Netzwerkzugriff kann eine Pflicht entstehen, den Nutzern den passenden Quellcode
anzubieten. Vor einer öffentlichen Demo muss deshalb der exakt laufende Stand auf dem
verlinkten öffentlichen Branch verfügbar sein; die kurze Dauer oder kleine Nutzerzahl
ändert diese Lizenzfrage nicht. Dies ist keine Rechtsberatung. Die Anwendung zeigt
freigegebene PDFs mit PDF.js (`pdfjs-dist`, Apache-2.0) in einem eigenen Viewer an;
Zitat-Buttons öffnen dort direkt die angegebene Seite.

## Suche und Chat

Nach dem Upload werden Textabschnitte mit FastEmbed und `multilingual-e5-small`
lokal eingebettet. Beim ersten Upload lädt FastEmbed das ONNX-Modell herunter und legt es
im konfigurierten Cache ab; Compose persistiert ihn in einem Volume. PostgreSQL kombiniert
Vektor- und Volltextsuche. Liegt der Treffer unter dem konfigurierten Schwellwert, wird
kein Antwort-LLM aufgerufen.

Compose startet Ollama als lokalen Dienst, der nicht auf einem Host-Port veröffentlicht
wird. Das Qwen2.5-7B-Modell (Apache-2.0) muss einmalig heruntergeladen werden:

```sh
docker compose up --build -d
docker compose exec ollama ollama pull qwen2.5:7b
```

Das Modell belegt laut Ollama etwa 4,7 GB; das Docker-Image etwa 3,3 GB. Sowohl das Modell
als auch die PDFs bleiben lokal in persistenten Docker-Volumes. Für Backend-Entwicklung
außerhalb von Docker kann `LLM_BASE_URL=http://localhost:11434/v1` gesetzt werden. Andere
OpenAI-kompatible Endpunkte lassen sich über die drei `LLM_*`-Variablen konfigurieren.

- `GET /api/notebooks/{id}/chat`
- `POST /api/notebooks/{id}/chat` mit `{ "question": "..." }`

Entscheidungen: [docs/adr/](./docs/adr).