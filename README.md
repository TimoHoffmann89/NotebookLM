# NotebookLM

Kleiner NotebookLM-Klon: Notebooks anlegen, PDFs hochladen, Fragen stellen und Antworten
mit Zitaten erhalten. Regeln für Mitwirkende und KI-Agenten stehen in [AGENTS.md](./AGENTS.md).

**Stand:** Projektgerüst und Anmeldung (Registrierung, Login, Logout). Notebooks, Uploads
und Chat folgen.

## Schnellstart (Docker)

```sh
docker compose up --build
```

Die App läuft dann unter <http://localhost:8000>. Beim Start werden die Migrationen ausgeführt.

### Über einen Tunnel im Internet zeigen (Demo)

Mit einem kostenlosen Cloudflare Quick Tunnel (`cloudflared`, kein Account nötig):

```sh
cloudflared tunnel --url http://localhost:8000    # gibt https://<name>.trycloudflare.com aus
ALLOWED_ORIGINS=http://localhost:8000,https://<name>.trycloudflare.com docker compose up --build
```

Die URL ändert sich bei jedem Start des Tunnels. Der Origin-Check erlaubt bewusst nur exakte
Treffer, keine Wildcards. Für Demos nur öffentliche PDFs hochladen.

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

Hinweis: `frontend/package-lock.json` und `backend/uv.lock` fehlen noch. Einmal `npm install`
und `uv sync` ausführen und die Lockfiles committen, sonst scheitern `npm ci` in CI und Dockerfile.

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

## Anmeldung

- Benutzername (3–32 Zeichen: `A–Z a–z 0–9 _ . -`, Groß-/Kleinschreibung egal) und Passwort (10–128 Zeichen).
- Passwörter: argon2id. Sitzungen liegen serverseitig; das Cookie `session` ist `HttpOnly`, `Secure`, `SameSite=Lax`.
- Schreibende Anfragen brauchen einen erlaubten `Origin`-Header.
- Endpoints: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/health`.

Entscheidungen: [docs/adr/](./docs/adr).