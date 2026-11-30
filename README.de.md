# TTS-Suite

[English](README.md)

Sprachausgabe (Text zu Sprache) als kleiner HTTP-Dienst, gebaut aus Engines, die als Module laufen:
Jede Engine ist ein Docker-Container (oder ein Cloud-Dienst), und eine Schnittstelle davor lässt jedes
Programm Text sprechen, ohne selbst Sprachausgabe zu bauen. Das Schwesterprojekt ist
[STT-Suite](https://github.com/Peuqui/STT-Suite) (Spracherkennung).

> **Stand: früh.** Die Engine-Schicht (aus [AIfred Intelligence](https://github.com/Peuqui/AIfred-Intelligence)
> übernommen, wo die Engines heute laufen) und der HTTP-Dienst sind geschrieben und gegen Attrappen getestet;
> ein Lauf mit echten Containern steht noch aus. Die Schnittstelle steht in
> [docs/INTERFACE.de.md](docs/INTERFACE.de.md).

## Idee

- **Engines sind Module.** Lokale Engines (zum Beispiel XTTS, Qwen3-TTS) laufen als Docker-Container, die
  man mit `docker compose` auswählt; Cloud-Engines (zum Beispiel Edge, DashScope) werden über das Internet
  gerufen. Man betreibt nur die, die man will.
- **Jede Anfrage bringt ihre eigene Liste.** Der Dienst bietet alle seine Engines an (ein Katalog: jede
  Engine auf jedem Rechner, auf dem sie laufen kann, und die Cloud). Eine Anfrage nennt die gewünschten Engines
  in Reihenfolge, mit Rechner und Textmenge auf einmal; der erste Eintrag, der sprechen kann, spricht, und fällt
  er aus, übernimmt der nächste. Ein Client hält seine eigene Liste oder sagt `"auto"` und bekommt die
  Automatik-Liste des Dienstes, eingestellt auf der Seite des Dienstes (Konfiguration, Automatik).
- **Kein Programm hängt von einem anderen ab.** Ein Client kennt nur die Adresse des Dienstes. Ohne den
  Dienst hat er seinen eigenen Ersatz (zum Beispiel die Stimme des Browsers).
- **Stimmen sind Dateien** in einem gemeinsamen Ordner, für jede Engine nur lesbar.

## Voraussetzungen

- Python 3.12 mit venv (Debian/Ubuntu: `python3-venv`).
- Für die Container-Engines (Qwen3-TTS, XTTS): Docker mit Compose und eine NVIDIA-Grafikkarte mit dem NVIDIA Container
  Toolkit. Piper, eSpeak, Edge, die Cloud-Engines und die Browser-Stimme brauchen beides nicht.

## Start

```bash
pip install .                                   # Python 3.12+
tts-suite token                                 # legt ~/.config/tts-suite/token an (nur für dich lesbar)
tts-suite serve                                 # http://127.0.0.1:5090, Konfiguration in ~/.config/tts-suite/config.json; Stimmen: ./voices im Repository
curl http://127.0.0.1:5090/health
```

Beispiele für die Konfiguration und für die private Datei mit den Schlüsseln: `deploy/config.example.json` und `deploy/env.example`.

Piper (lokal, ohne Grafikkarte) startet das Programm `piper` des Pakets `piper-tts`, das mit dem Dienst
installiert wird (groß: es bringt onnxruntime mit). Cloud-Engines brauchen ihre Schlüssel in der Umgebung, nie in der Konfiguration: lege sie in
`~/.config/tts-suite/env` (`DASHSCOPE_API_KEY=...`, nur für dich lesbar, `chmod 600`); der Dienst lädt diese
Datei.

Als Dienst deines Benutzers: `deploy/install.sh` legt eine venv an (mit dem Code dieses Klons, editierbar: die
Compose-Dateien der Engines liegen hier), verlinkt `tts-suite` nach `~/.local/bin` und installiert
`tts-suite.service`, danach fragt `deploy/install-engines.sh`, welche Engines eingerichtet werden: die Piper-Stimmen Thorsten und Ramona
(Download), eSpeak (Paket `espeak-ng`) und, mit NVIDIA-Karte, die Docker-Images von Qwen3-TTS und XTTS (ihre Modelle laden
beim ersten Start); jede Frage hat eine Umgebungsvariable für Installationen ohne Rückfragen (im Skript aufgelistet), und das
Skript lässt sich später erneut ausführen. Edge (Cloud) und die Browser-Stimme brauchen nichts. Die erste Konfiguration
(Stimmen aus `voices/` dieses Klons) schreibt `install.sh` selbst; danach `systemctl --user enable --now tts-suite`. Wo andere Programme (eine Dienst-Seite, AIfred) den
Dienst starten und stoppen sollen, läuft er stattdessen als System-Unit `tts-suite@<Benutzer>`:
`sudo deploy/switch-to-system-unit.sh` (beendet und entfernt zuerst die Benutzer-Unit; beide nutzen Port 5090). Dafür braucht
es polkit (Debian/Ubuntu: `polkitd`); fehlt es, bricht das Skript ab, bevor es etwas ändert.

Die Seite des Dienstes, `http://127.0.0.1:5090/ui/`, zeigt den Katalog (Zustand, Starten und Stoppen jeder Engine
auf jedem Rechner), bearbeitet die Konfiguration, listet die Stimmen (mit dem Abgleich einer Cloud-Engine) und
probiert ein Vorlesen mit einer eigenen Liste. Das Token wird einmal auf der Seite eingetragen, für alles, was
etwas ändert.

Der Lautsprecher-Knopf für jedes Programm, das vorliest (das Logo der TTS-Suite, mit einem kleinen Pfeil für „ab hier“;
beim Vorlesen bewegen sich die Balken), liegt in `src/tts_suite/service/ui/speaker/` (`speaker.svg`, `speaker-from.svg`,
`speaker.css`; die Farben und die Größe sind CSS-Variablen, die ein Programm setzt). Das ist die eine Quelle.
Verteilt wird sie vom einen Sync-Skript beider Suiten, das in der STT-Suite liegt (neben der Quelle des Diktier-Knopfs):
`python3 ../STT-Suite/scripts/sync_ui.py` schreibt die Kopien für die Programme aus `../STT-Suite/scripts/ui-consumers.json`,
`--check` zeigt, wo eine Kopie veraltet ist.

Die Satzerkennung (`split_text`, `UnitCutter`) ist die eine Quelle auch für Programme, die ohne diesen Dienst vorlesen
(AIfred mit der Browser-Stimme). Sie ist der Ordner `src/tts_suite/splitting/`: nur Standardbibliothek, dazu die
Sprechformen-Tabelle daneben (die Erkennung braucht deren Abkürzungen und Monatsnamen). `python3 scripts/sync_splitting.py`
kopiert den ganzen Ordner in die Programme (sie stehen im Skript; die Repos liegen nebeneinander), `--check` zeigt,
wo eine Kopie abweicht. Nichts in diesem Ordner darf den Rest der Suite importieren.

Ein Aufrufer auf diesem Rechner (Loopback) spricht und fragt (jedes `GET`) ohne Token; ein Befehl, der etwas
ändert (`POST /config`, Container starten und stoppen, Stimmen hochladen), braucht es immer
(`X-TTS-Suite-Token: <Token>`). Ein Aufrufer auf einem anderen Rechner braucht es für alles. Über Loopback
hinaus lauscht der Dienst nur mit Token (`--host` oder `TTS_SUITE_HOST` in der Env-Datei der Unit,
`--token-file`), etwa für den GPU-Orc eines Rechners, der die Container freigibt, die die Suite dort betreibt.
Die Rechner, die GPU-Regeln und die Vorgaben je Engine setzt man mit `POST /config`; siehe die
[Schnittstelle](docs/INTERFACE.de.md).

Ein Rechner mit eigenem GPU-Orc (`gpu_orc_url`, sein Token in `gpu_orc_token_file`) wird vor jedem Start dort
gefragt: Solange auf ihm ein großes Modell lädt oder jemand seine Karten freihält (`POST /hold` dort), startet
die Suite dort nichts und nimmt den nächsten Eintrag der Liste. Gefragt wird über
`src/tts_suite/gpu_orc_client.py`, eine Kopie des gemeinsamen Clients aus [GPU-Orc](https://github.com/Peuqui/GPU-Orc)
(`clients/python/`); Änderungen dort, nicht hier. Ohne `gpu_orc_url` wird nichts gefragt.

## Parallel arbeiten

Anfragen sind unabhängig und wiedereintrittsfähig: beliebig viele Programme können den Dienst gleichzeitig
aufrufen. Der Dienst besitzt die Container und die Karten, ein Programm sagt nur, was es will (seine eigene
Liste von Engines oder `"auto"`), den Rest erledigt der Dienst. Nichts wird doppelt geladen, und was gerade spricht, wird
niemandem weggenommen.

```mermaid
flowchart TD
    R[Anfrage: Text + eigene Liste von Engines oder auto] --> C{Nächster Eintrag der Liste}
    C -->|keiner mehr| E[Fehler: keine Engine kann sprechen, mit der Spur]
    C -->|Cloud- oder CPU-Engine| S[Sprechen]
    C -->|Engine auf einem Rechner| L{Geladen und bereit?}
    L -->|ja| Q{Platz in ihrer Warteschlange?}
    L -->|nein| P{Karte mit Platz für ihr Budget?}
    P -->|ja| T[Container starten, einmal für alle] --> Q
    P -->|nein, oder Rechner aus| C
    Q -->|ja| S
    Q -->|nein| O[429 überlastet]
    S -->|scheitert vor dem ersten Ton| C
    S -->|scheitert mittendrin| N[Der nächste Eintrag übernimmt und sagt den Wechsel an] --> S
    S --> D[Audio Stück für Stück, in Sprechreihenfolge]
```

Was bei mehreren Programmen gleichzeitig passiert (Beispiele):

| Lage | Was der Dienst tut |
|---|---|
| Programm A will Qwen3 auf Rechner X, Programm B Qwen3 auf Rechner Y | Zwei Container auf zwei Rechnern, beide laufen nebeneinander. |
| A will Qwen3 auf dem Hauptrechner, B eine Cloud-Engine | Die Cloud braucht keine eigene Hardware, beide sprechen zugleich. |
| A und B wollen beide Qwen3 auf demselben Rechner | Ein Container, einmal gestartet. Die beiden wechseln sich ab (Qwen3 rendert eins nach dem anderen, das zweite wartet in der Warteschlange), nichts wird umgeladen. |
| Qwen3 läuft, B will XTTS auf demselben Rechner | Qwen3 bleibt unberührt. XTTS startet auf einer Karte mit Platz für sein Budget (bei mehreren Karten daneben). Hat keine Karte Platz, wird dieser Eintrag übersprungen (`no_vram`) und die Liste von B geht mit dem nächsten Eintrag weiter. |
| A und B fordern gleichzeitig dieselbe kalte Engine an | Ein Start, den beide teilen. Zwei Starts auf einem Rechner laufen nacheinander, sie wählen nie dieselbe Karte. |
| A liest, B will den Container loswerden (`POST /gpu/release`, `/release` für andere Rechner) | Ohne `force` wird der Container, der gerade spricht, nicht angefasst (`busy`), alle anderen werden heruntergefahren. Mit `force` endet die Lesung von A mit `reading_aborted` und dem Grund. |

Grenzen: Ein Container nimmt `max_parallel` Lesungen zugleich und danach `max_queue` in der Warteschlange; darüber
antwortet der Dienst mit `429 überlastet`. Die Grenzen stellt man je Engine auf der Seite des Dienstes ein. Mit
mehr Rechnern wächst der Platz: Jeder Rechner mit einer GPU, den Rezepten (`docker/tts/`) und dem SSH-Schlüssel
des Dienstes kann eigene Engines tragen, und der Dienst schickt Lesungen an den Rechner, den die Liste des Clients
nennt. Eine Liste kann dieselbe Engine auf mehreren Rechnern in der gewünschten Reihenfolge nennen; der Dienst
verteilt die Last nicht von selbst, er nimmt den ersten Eintrag, der sprechen kann.

Einen weiteren Rechner einrichten: Er braucht eine Kopie dieses Repositorys (die Rezepte und `scripts/tts-host-ctl.sh`; die Stimmen
kommen mit oder werden per `POST /voices/push` übergeben, auch der Knopf im Stimmen-Reiter), Docker und den Schlüssel des Dienstes,
an dieses Skript gebunden in `~/.ssh/authorized_keys` (die Zeile steht im Kopf des Skripts). Das Skript bindet den Ordner `voices/`
neben sich ein, der Aufbau ist also auf jedem Rechner gleich.

Ein Programm, das sich an bereits Geladenes hängen will, fragt den Katalog (`GET /engines`: Zustand `running` je
Engine und Rechner) und setzt die laufende lokale Engine an den Anfang seiner eigenen Liste.

## Star History

![Star History](https://raw.githubusercontent.com/Peuqui/Traffic/main/data/TTS-Suite/star-history.svg)

<sub>Täglich erhoben in [Peuqui/Traffic](https://github.com/Peuqui/Traffic), zusammen mit Aufrufen und Klonen. GitHub hat die Stargazer-API am 30.06.2026 auf Repo-Admins beschränkt, deshalb brauchen externe Diagramm-Dienste jetzt ein Token mit Schreibrechten.</sub>

## Lizenz

[PolyForm Noncommercial 1.0.0](LICENSE): Herunterladen und Nutzen für jeden nichtkommerziellen Zweck frei; kommerzielle Nutzung nur mit Erlaubnis des Autors.
