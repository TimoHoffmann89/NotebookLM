# Plan: Projektgerüst + Feature "Auth"

> Umgesetzt, siehe [Umsetzungsstand](./umsetzungsstand.md). Abweichung vom ursprünglichen
> Text unten: Login erfolgt mit **Benutzername** statt E-Mail (Antwort auf Frage 2).

## Ausgangslage
- Repo enthält nur `README.md` (1 Zeile), `AGENTS.md`, `copilot-instructions.md` (alle bis auf README ungetrackt).
- **Abweichung:** `copilot-instructions.md` liegt im Repo-Root, AGENTS.md erwartet `.github/copilot-instructions.md`. `CLAUDE.md` fehlt.
- Lokal fehlen `uv`, `node`/`npm`, `docker`, `psql`; nur Python 3.14 vorhanden (Projekt: 3.12).
- Der Inhalt beider Anweisungsdateien ist konsistent (Stack, Regeln, Befehle).

## Ziel
Lauffähiges Gerüst (Backend, Frontend, DB, Docker, CI) und ein vollständiges Auth-Feature
(Registrierung, Login, Logout, "Wer bin ich") – Backend und Frontend, mit Tests gegen echtes Postgres.
Nicht im Umfang: Notebooks, Uploads, Retrieval, LLM, Embeddings, pdfjs (nur Platzhalter in der Struktur, keine Abhängigkeiten dafür).

## Architektur Auth
- Passwort: argon2id (`argon2-cffi`), Hashing im Threadpool (CPU-bound), Passwortlänge 10–128, Dummy-Hash bei unbekanntem Nutzer (Timing).
- Sessions serverseitig in Tabelle `sessions` (gespeichert wird nur der SHA-256 des Tokens; Token = 32 Byte `secrets.token_urlsafe`), absolute Laufzeit per Env (Default 14 Tage), Logout löscht die Zeile.
- Cookie `session`: `HttpOnly`, `Secure` (per Env abschaltbar nur für Dev), `SameSite=Lax`, `Path=/`.
- CSRF: Middleware prüft bei POST/PUT/PATCH/DELETE den `Origin`-Header gegen `ALLOWED_ORIGINS` (fehlt er → 403).
- Rate-Limit Login: Sliding-Window pro (IP, E-Mail), in-memory im Service (ein Prozess/Container; ADR dokumentiert Grenze), 429 mit deutscher Meldung.
- Fehlertexte für Nutzer auf Deutsch, generisch bei Login ("E-Mail oder Passwort falsch").
- DB: SQLAlchemy 2 async + `asyncpg`, Alembic (async `env.py`). Postgres-Image `pgvector/pgvector` schon jetzt, `CREATE EXTENSION vector` erst im Ingest-Feature.
- Router dünn (`api/auth.py`), Logik in `services/auth.py`, `services/rate_limit.py`; Krypto in `core/security.py`; Dependency `get_current_user` in `api/deps.py`.

### Endpoints
| Methode | Pfad | Verhalten |
|---|---|---|
| POST | `/api/auth/register` | 201 + Nutzer + Cookie; 409 bei vorhandener E-Mail; 403 wenn `REGISTRATION_ENABLED=false` |
| POST | `/api/auth/login` | 200 + Nutzer + Cookie; 401 generisch; 429 Rate-Limit |
| POST | `/api/auth/logout` | 204, Session gelöscht, Cookie entfernt |
| GET | `/api/auth/me` | 200 Nutzer / 401 |
| GET | `/api/health` | 200 (Docker/CI-Healthcheck) |

## Dateien & Reihenfolge (ein Commit pro Punkt, Conventional Commits, Englisch)

0. `chore: align agent docs` – `copilot-instructions.md` → `.github/copilot-instructions.md` verschieben (mit Verweis auf AGENTS.md), `CLAUDE.md` (Verweis), `.gitignore`, `.env.example`.
1. `chore(backend): scaffold FastAPI project` – `backend/pyproject.toml` (uv, ruff, pytest), `app/main.py`, `app/core/config.py` (pydantic-settings), `app/core/db.py`, `/api/health`, `tests/test_health.py`.
2. `test(backend): real-Postgres test harness` – `docker-compose.yml` (nur `db` zunächst), `tests/conftest.py` (Migrationen einmal anwenden, je Test Transaktion mit Rollback / Tabellen leeren, httpx `AsyncClient` mit `https://testserver`).
3. `feat(auth): user and session models` – `app/models/{base,user,session}.py`, `alembic.ini`, `alembic/env.py`, Migration `0001_users_sessions` (Unique-Index auf `lower(email)`, Index auf `sessions.token_hash`, `expires_at`).
4. `feat(auth): password hashing and session service` – `core/security.py`, `services/auth.py`, `services/rate_limit.py` + Unit-/DB-Tests.
5. `feat(auth): auth endpoints and CSRF origin check` – `api/auth.py`, `api/deps.py`, `core/csrf.py` (Middleware), Pydantic-Schemas, API-Tests.
6. `chore(frontend): scaffold Vite + Svelte 5 + Tailwind` – `frontend/` (package.json, vite/vitest/svelte-check Config, Tailwind, `src/lib/api/client.ts`, Dev-Proxy `/api` → Backend).
7. `feat(frontend): login and register UI` – `src/lib/api/auth.ts`, `src/lib/stores/auth.svelte.ts`, `src/lib/components/{LoginForm,RegisterForm,AuthGate}.svelte`, `App.svelte` (mobile-first, deutsche Texte) + Vitest-Tests.
8. `build: single Docker image and compose` – `Dockerfile` (Multi-Stage: Frontend bauen → Python-Image), FastAPI liefert `frontend/dist` aus (SPA-Fallback), `docker-compose.yml` um `app` erweitern.
9. `ci: add CI and Copilot setup steps` – `.github/workflows/ci.yml` (Postgres-Service, ruff, pytest, npm ci/test/check/build), `.github/workflows/copilot-setup-steps.yml`.
10. `docs: README and ADRs` – `README.md` (Setup, Befehle, Env-Variablen), `docs/adr/0001-auth-sessions.md`, `docs/adr/0002-single-process-rate-limit.md`.

## Tests (Pflicht laut AGENTS.md)
Backend (pytest, echtes Postgres, kein Netz):
- Security: Hash ist argon2id und ≠ Klartext, verify ok/falsch, Token-Hash deterministisch, Tokens eindeutig.
- Register: Erfolg setzt Cookie mit `HttpOnly`/`Secure`/`SameSite=Lax`; doppelte E-Mail (auch anderer Schreibweise) → 409; zu kurzes/zu langes Passwort, ungültige E-Mail → 422; deaktivierte Registrierung → 403.
- Login: Erfolg; falsches Passwort und unbekannter Nutzer liefern identische Antwort; Rate-Limit greift nach N Fehlversuchen (429) und gilt pro IP+E-Mail.
- Sessions / Zugriffsschutz: `/me` ohne Cookie → 401; manipuliertes Token → 401; abgelaufene Session → 401; Session von Nutzer A liefert nie Nutzer B; Logout löscht nur die eigene Session (zweite Session bleibt gültig) und `/me` danach → 401; in DB steht nur der Token-Hash.
- CSRF: POST mit fremdem/fehlendem `Origin` → 403, mit erlaubtem → ok; GET unberührt.
- Migration: `alembic upgrade head` auf leerer DB läuft; Downgrade/Upgrade-Roundtrip.

Frontend (Vitest): API-Client (Fehlerabbildung 401/409/429 → deutsche Meldungen), Auth-Store (Login/Logout/Initial-`me`), Formular-Validierung, AuthGate zeigt Login bzw. Inhalt.

Manuell/E2E (vor "fertig"): `docker compose up`, im Browser registrieren → Reload bleibt eingeloggt → Logout → Login; bei Handybreite (~375 px) prüfen. Optional Playwright (nur nach Freigabe, neue Abhängigkeit).

## Neue Abhängigkeiten (Lizenzprüfung vor Installation, alles FOSS)
Backend: fastapi (MIT), uvicorn (BSD), sqlalchemy (MIT), asyncpg (Apache-2.0), alembic (MIT), pydantic-settings (MIT), argon2-cffi (MIT), email-validator (Unlicense/CC0); Dev: pytest, pytest-asyncio (Apache/MIT), httpx (BSD), ruff (MIT).
Frontend: vite, svelte 5, @sveltejs/vite-plugin-svelte, tailwindcss (+ @tailwindcss/vite), vitest, @testing-library/svelte, jsdom, svelte-check, typescript (alle MIT/Apache).

## Offene Fragen
1. **Registrierung:** offen für alle (Default, per `REGISTRATION_ENABLED` abschaltbar) oder nur per Einladung/Admin?
Antwort: Für alle 
2. **Login-Kennung:** E-Mail (Default) oder frei wählbarer Nutzername?
Antwort:Nutzername
3. **Dateipositionen:** `copilot-instructions.md` nach `.github/` verschieben und `CLAUDE.md` anlegen – ok?
Antwort:Ja
4. **CI-Workflows:** AGENTS.md verbietet CI-Änderungen ohne ausdrückliche Anweisung – Freigabe, sie hier neu anzulegen?
Antwort: Ja
5. **Lokale Toolchain:** `uv`, Node LTS, Docker (oder lokales Postgres mit pgvector) fehlen. Soll ich sie installieren (z. B. via winget), oder wird nur per CI verifiziert? Ohne sie kann ich Tests/Build nicht real ausführen.
Antwort: Nicht installieren
6. **DB-Treiber:** `asyncpg` (Default) statt `psycopg` – ok?
Antwort: Ja
7. **Rate-Limit:** in-memory (Default, passt zu Ein-Container-Hosting) oder DB-basiert (überlebt Neustart/mehrere Worker)?
Antwort: in-memory
8. **Session-Laufzeit:** 14 Tage absolut (Default) oder gleitend verlängernd?
Antwort: 14 tage
9. **Frontend-Routing:** zunächst ohne Router-Bibliothek (Zustand/`AuthGate`, Default) oder gleich `svelte-spa-router`/ähnlich?
Antwort: Default
10. **Passwort-Reset / E-Mail-Verifikation:** nicht im Umfang (Default) – bestätigen?
Antwort: Default
11. **Postgres-Version/Image:** `pgvector/pgvector:pg16` (Default) – ok?
Antwort: Default

## Risiken
- Ohne lokale Toolchain keine reale Verifikation (siehe Frage 5).
- In-memory Rate-Limit gilt nur pro Prozess; im ADR festgehalten.
- Cookie `Secure` + `http://localhost`: Browser behandeln localhost als sicher, Tests nutzen `https://testserver`.
