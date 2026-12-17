# ADR 0001: Serverseitige Sitzungen mit Cookie

Status: akzeptiert

## Kontext

Nutzer melden sich mit Benutzername und Passwort an. Die Sitzung muss sich serverseitig
widerrufen lassen (Logout, Sperren) und darf aus JavaScript nicht lesbar sein.

## Entscheidung

- Zufälliges Token (`secrets.token_urlsafe(32)`) im Cookie `session`
  (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`).
- In der Tabelle `sessions` steht nur der SHA-256 des Tokens. Ein DB-Leak liefert so keine
  nutzbaren Sitzungen. SHA-256 genügt, weil das Token 256 Bit Zufall ist.
- Feste Laufzeit (`SESSION_TTL_DAYS`, Standard 14 Tage), keine Verlängerung. Logout löscht
  die Zeile und betrifft nur die eigene Sitzung.
- Passwörter mit argon2id (`argon2-cffi`), Hashing in einem Worker-Thread. Bei unbekanntem
  Benutzernamen wird gegen einen Dummy-Hash geprüft, damit die Antwortzeit nicht verrät,
  ob ein Konto existiert. Fehlermeldung bei Login ist immer dieselbe.
- Benutzernamen sind über `lower(username)` eindeutig.
- CSRF: schreibende Anfragen (`POST/PUT/PATCH/DELETE`) werden abgelehnt, wenn `Origin`
  fehlt oder nicht in `ALLOWED_ORIGINS` steht. Zusätzlich schützt `SameSite=Lax`.

## Folgen

- Jede Anfrage mit Cookie kostet eine DB-Abfrage.
- Abgelaufene Sitzungen bleiben in der Tabelle, bis eine Bereinigung existiert (offen).
- Kein Passwort-Reset und keine E-Mail-Verifikation (nicht im Umfang).
- Native Clients ohne `Origin`-Header müssten für schreibende Anfragen eine Ausnahme bekommen.
