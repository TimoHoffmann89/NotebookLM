# Demo vom Heimrechner (kostenlos, ohne Hosting)

Die App läuft lokal in Docker und wird über einen Cloudflare Quick Tunnel
(kostenlos, kein Account) im Internet erreichbar gemacht.

## Vorher (einmalig)

- [ ] Docker Desktop installieren und starten
- [ ] `cloudflared` installieren: `winget install Cloudflare.cloudflared`
- [ ] Repo auf den Heimrechner klonen, Branch mit `package-lock.json` auschecken
- [ ] LLM festlegen (OpenAI-kompatibler Endpunkt per Umgebungsvariable oder lokal Ollama); die
      Variablen entstehen mit dem Chat-Feature und stehen dann in `.env.example`
- [ ] Nur öffentliche PDFs als Demo-Material bereitlegen, keine Firmendokumente

## Ablauf

1. App starten (Terminal 1):

   ```sh
   docker compose up --build
   ```

   Lokal erreichbar unter <http://localhost:8000>.

2. Tunnel starten (Terminal 2) und offen lassen:

   ```sh
   cloudflared tunnel --url http://localhost:8000
   ```

   In der Ausgabe steht die URL, z. B. `https://zufaellige-woerter.trycloudflare.com`.

3. URL in den Origin-Check eintragen und App neu starten (Terminal 1 mit `Ctrl+C` beenden):

   ```sh
   ALLOWED_ORIGINS=http://localhost:8000,https://zufaellige-woerter.trycloudflare.com docker compose up
   ```

   PowerShell:

   ```powershell
   $env:ALLOWED_ORIGINS = "http://localhost:8000,https://zufaellige-woerter.trycloudflare.com"; docker compose up
   ```

4. Von außen testen, z. B. mit dem Handy im Mobilfunknetz: URL öffnen, registrieren,
   anmelden, ein Notebook erstellen und ein öffentliches PDF hochladen.

## Während der Demo

- Rechner bleibt an und online, das Tunnel-Terminal bleibt offen.
- Den Tunnel nicht neu starten: Die URL ändert sich, dann muss `ALLOWED_ORIGINS` neu gesetzt
  und die App neu gestartet werden.
- Der Origin-Check erlaubt nur exakte URLs, keine Wildcards. Das ist Absicht (CSRF-Schutz).

## Hinweise

- `COOKIE_SECURE` steht in `docker-compose.yml` auf `false`. Die Anmeldung funktioniert
  trotzdem; das Cookie hat dann kein `Secure`-Flag.
- Vor der Präsentation den kompletten Ablauf einmal durchspielen.
- Der aktuelle Stand enthält Anmeldung, Notebook-Verwaltung und PDF-Upload mit
  Textextraktion. Chat und Zitate sind noch nicht implementiert (siehe Stand im README).
- PyMuPDF steht unter AGPL-3.0. Bei Nutzung über den öffentlichen Tunnel muss der
  korrespondierende Quellcode der gehosteten Version für die Nutzer verfügbar sein.
  Vor dem Start den exakten Stand daher auf den verlinkten öffentlichen Branch pushen;
  ein kurzer Test oder ein einzelner Besucher ändert diese Lizenzfrage nicht.
