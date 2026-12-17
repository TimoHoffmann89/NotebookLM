# ADR 0002: Login-Rate-Limit im Speicher

Status: akzeptiert

## Kontext

Der Login braucht Schutz gegen Passwort-Raten. Gehostet wird kostenlos, voraussichtlich als
ein einzelner Container.

## Entscheidung

Gleitendes Fenster im Prozessspeicher (`services/rate_limit.py`): Schlüssel ist
`Client-IP|Benutzername (klein)`, Standard 5 Fehlversuche in 15 Minuten, danach HTTP 429.
Ein erfolgreicher Login setzt den Zähler zurück. Gezählt wird nur bei Fehlversuchen.

Die Client-IP ist `request.client.host`. `X-Forwarded-For` wird bewusst nicht ausgewertet,
weil der Header fälschbar ist. Hinter einem Reverse-Proxy muss Uvicorn mit
`--proxy-headers` und `--forwarded-allow-ips` auf den Proxy beschränkt gestartet werden,
sonst sieht jeder Nutzer dieselbe IP.

## Folgen

- Der Zustand geht bei Neustart verloren und gilt nur pro Prozess. Mit mehreren Workern
  oder Instanzen vervielfacht sich das Limit.
- Bei Bedarf wird auf eine DB-Tabelle umgestellt. Die Schnittstelle
  (`is_blocked`, `record_failure`, `reset`) bleibt dafür gleich.
- Der Schlüssel enthält die IP. Ein Angreifer kann das Limit mit wechselnden IPs umgehen,
  dafür kann er den Besitzer eines Kontos nicht aussperren, solange dieser eine andere IP nutzt.
