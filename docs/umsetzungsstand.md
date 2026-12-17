# Umsetzungsstand

Stand: 2026-12-17.

## Implementiert

- Registrierung, Login und Logout mit argon2id, serverseitigen Sitzungen, Cookie-Schutz,
  Origin-Prüfung und Login-Rate-Limit.
- Notebooks anlegen, auflisten, umbenennen und löschen. Zugriffe sind auf den Besitzer
  beschränkt.
- PDF-Upload mit Magic-Byte-, Größen-, Seiten-, Verschlüsselungs- und Textebenenprüfung.
  Verarbeitung extrahiert Text pro Seite und zeigt Status sowie verständliche Fehler an.
- Lokale FastEmbed-Embeddings, PostgreSQL-Hybrid-Retrieval und Chat mit Verlauf,
  Folgefragen, Schwellenwert und serverseitiger Zitatvalidierung.
- Authentifizierter PDF-Abruf. Zitatlinks enthalten die Quell-ID und die Seitenzahl.
- Responsive Svelte-Oberfläche und Docker-Compose-Betrieb mit PostgreSQL/pgvector,
  FastAPI und lokalem Ollama.

## Verifiziert

- `docker compose up -d --build`; Health-Endpunkt antwortete mit `{"status":"ok"}`.
- Backend: 71 pytest-Tests bestanden; Ruff-Check und Formatprüfung sauber.
- Frontend: 35 Vitest-Tests bestanden; `svelte-check` ohne Fehler/Warnungen; Vite-Build
  erfolgreich.
- Manueller Browser-Ablauf mit laufenden Diensten: Konto erstellt, Notebook und PDF
  angelegt, PDF verarbeitet und eine lokale Ollama-Antwort mit Zitat erhalten.
- Bei 390 px Viewport wurde kein horizontaler Überlauf festgestellt.

## Bekannte Abweichungen und Grenzen

- Es ist kein `pdfjs-dist` integriert. PDF-Dateien werden über den eingebauten PDF-Viewer
  des Browsers geöffnet; Zitatlinks verwenden dessen `#page=`-Seitenanker. Einheitliches
  Viewer-Verhalten hängt daher vom Browser ab.
- Das Login-Rate-Limit ist pro Prozess im Speicher. Für mehrere App-Instanzen ist ein
  gemeinsamer Speicher nicht eingerichtet; siehe [ADR 0002](./adr/0002-single-process-rate-limit.md).
- Die PDF-Verarbeitung nutzt FastAPI-Hintergrundaufgaben im App-Prozess, keine externe
  Queue. Ein Prozessabbruch während der Verarbeitung kann einen nicht abgeschlossenen
  Status hinterlassen.
- PyMuPDF steht unter AGPL-3.0. Hinweise zur Bereitstellung des Quellcodes bei öffentlichem
  Netzwerkzugriff stehen in der [Demo-Anleitung](./demo.md).

OCR, Notebook-Teilen, Zusammenfassungen und Audio sind ausdrücklich nicht im Umfang.
