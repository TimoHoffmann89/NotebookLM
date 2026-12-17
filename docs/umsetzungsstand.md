# Umsetzungsstand: Projektgerüst und Auth

Stand: 2026-12-17. Grundlage ist der [Plan](./plan-projektgeruest-auth.md) mit den dort
beantworteten offenen Fragen.

## Vorgehen

1. `AGENTS.md` und `copilot-instructions.md` gelesen, Repo-Stand und lokale Werkzeuge geprüft.
2. Plan erstellt und mit dem Auftraggeber abgestimmt (11 offene Fragen beantwortet).
3. Schritte 0 bis 10 des Plans umgesetzt, ein Commit pro logischer Änderung (Conventional Commits).
4. Lokal geprüft, was ohne Postgres, Node und Docker möglich ist (Ruff, DB-freie Tests,
   Offline-SQL der Migration, Smoke-Test der API). Der Rest ist der CI überlassen.

## Entscheidungen (aus den Antworten auf die offenen Fragen)

| Thema | Entscheidung |
|---|---|
| Registrierung | Offen für alle, per `REGISTRATION_ENABLED` abschaltbar |
| Login-Kennung | **Benutzername** statt E-Mail (3–32 Zeichen `A–Z a–z 0–9 _ . -`, Groß-/Kleinschreibung egal) |
| Agent-Dateien | `copilot-instructions.md` nach `.github/`, `CLAUDE.md` angelegt |
| CI-Workflows | Neu angelegt (ausdrücklich freigegeben) |
| Lokale Toolchain | Nichts installiert, Prüfung der DB-, Frontend- und Docker-Teile über CI |
| DB-Treiber | `asyncpg` |
| Rate-Limit | Im Speicher ([ADR 0002](./adr/0002-single-process-rate-limit.md)) |
| Sitzung | 14 Tage absolut ([ADR 0001](./adr/0001-auth-sessions.md)) |
| Frontend-Routing | Ohne Router-Bibliothek, `AuthGate` |
| Postgres-Image | `pgvector/pgvector:pg16` |

## Commits

| Schritt | Commit |
|---|---|
| 0 | `chore: align agent docs and add repo basics` |
| 1 | `chore(backend): scaffold FastAPI project` |
| 2 | `test(backend): add real-Postgres test harness` |
| 3 | `feat(auth): add user and session models with migration` |
| 4 | `feat(auth): add password hashing, session service and login rate limit` |
| 5 | `feat(auth): add auth endpoints and CSRF origin check` |
| 6 | `chore(frontend): scaffold Vite, Svelte 5 and Tailwind` |
| 7 | `feat(frontend): add login and registration UI` |
| 8 | `build: add single Docker image and compose app service` |
| 9 | `ci: add CI and Copilot setup steps workflows` |
| 10 | `docs: add README and ADRs for sessions and rate limit` |

## Abweichungen vom Plan

- E-Mail durch Benutzername ersetzt; `email-validator` entfällt.
- Backend ist eine Anwendung, kein Paket: `[tool.uv] package = false`. Ruff kennt `alembic`
  als Third-Party, weil das Verzeichnis `backend/alembic/` den Namen der Bibliothek trägt.
- Login und Registrierung teilen sich eine Komponente (`AuthForm.svelte`) statt zwei.
- Frontend-Versionen bewusst konservativ gepinnt (Vite 6, Vitest 3, TypeScript 5.8,
  Tailwind 4), obwohl die npm-Registry neuere Hauptversionen liefert. Keine zusätzlichen
  Test-Hilfspakete (`jest-dom`, `user-event`).
- Lokal ein venv mit Python 3.14 statt `uv` und 3.12 (nur für Ruff und DB-freie Tests).

## Prüfstand

Lokal ausgeführt:

- Ruff `check` und `format --check`: sauber.
- Pytest ohne Datenbank: 14 bestanden (Security, Rate-Limit, statische Auslieferung, Health).
- `alembic upgrade head --sql`: erwartetes SQL.
- API-Smoke ohne DB: 422, 403 (fremder und fehlender `Origin`), 401, 204.
- Syntaxprüfung der YAML-Dateien.

Noch nicht ausgeführt (Werkzeug fehlt lokal):

- 32 Datenbanktests (Modelle, Migrations-Roundtrip, Auth-Service, Auth-API).
- Vitest, `svelte-check`, `npm run build`.
- `docker build` und `docker compose up`.
- Manueller Ablauf im Browser (registrieren, neu laden, abmelden, anmelden, Handybreite).

## Offene Punkte

1. `frontend/package-lock.json` und `backend/uv.lock` fehlen. `npm ci` in CI und Dockerfile
   scheitert, bis die Lockfiles committet sind (`npm install`, `uv sync`).
2. Erste CI-Läufe können Korrekturen am Frontend (Versionen, Konfiguration) nötig machen.
3. Abgelaufene Sitzungen werden nicht bereinigt.
4. Hinter einem Reverse-Proxy muss die Client-IP für das Rate-Limit korrekt weitergereicht
   werden (siehe ADR 0002).
5. Optional: `.gitattributes` gegen LF/CRLF-Warnungen.
6. Danach folgen Notebooks, Uploads, Retrieval und Chat (nicht Teil dieses Umfangs).
