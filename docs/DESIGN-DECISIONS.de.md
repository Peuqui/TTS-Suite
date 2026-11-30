# Entwurfsentscheidungen

[English](DESIGN-DECISIONS.md)

Entscheidungen, die den Aufbau der TTS-Suite prägen, mit Begründung und mit dem, was
wir tun, falls sich eine Annahme als falsch erweist. Stand: 11.10.2026.

## Ein Dienst als einziger Besitzer der Karten

Die Suite läuft als Systemdienst mit niedrigen Rechten auf dem Rechner mit den GPUs. Sie
startet und stoppt die Engine-Container und wählt die Karte, für alle Programme, die sie
nutzen. Mehrere Programme teilen dieselben Karten; eine Bibliothek in jedem Programm
hätte mehrere Besitzer, die einander nicht kennen. Weitere Rechner (SSH) sind eine
optionale Liste in der Konfiguration, der Normalfall ist der eigene Rechner.

**Liste je Anfrage, Katalog, keine gemeinsame Liste (11.10.2026).** Der Dienst führt
keine Eskalationsliste, die alle Programme mitbenutzen. Er bietet alle Engines an
(Katalog, `GET /engines`: eine Zeile je Engine auf diesem Rechner und je konfiguriertem
Rechner für jede Engine mit REST-Schnittstelle; Cloud- und Browser-Engines laufen nur
lokal). Jede Anfrage bringt ihre eigene Liste mit: Auswahl, Reihenfolge, Einheit und
Rechner je Eintrag. Kein Programm besitzt eine Liste, die ein anderes mitbenutzt; AIfred
ist nicht privilegiert, weitere Programme sind denkbar. Nichts in der Anfrage ist
optional: eine leere Liste, ein doppelter Eintrag (dieselbe Engine auf demselben Rechner)
und ein unbekannter Rechner werden sofort abgelehnt, bevor etwas gestartet wird. Geteilt
bleibt, was die Karten betrifft: die Engine-Instanzen und die Plätze je Engine und Adresse
(`max_parallel` gilt über alle Anfragen und Programme), denn die Kapazität gehört dem Dienst.
Start und Stopp arbeiten auf jeder Zeile des Katalogs, ohne Liste.

**Automatik-Liste des Dienstes neben der Liste je Anfrage (14.11.2026).** Eine Anfrage darf statt einer Liste
`"engines": "auto"` sagen und bekommt dann `auto_engines` aus der Konfiguration: die eigene Liste des Dienstes,
in ihrer Reihenfolge, ohne die ausgeschalteten Einträge, eingestellt auf der Seite des Dienstes. Die Liste je
Anfrage bleibt, wie sie ist. Warum: AIfred und Agent-Orc bauten ihre Liste jeweils fast gleich aus dem Katalog
zusammen (neue Engines ausgeschaltet ans Ende, Reihenfolge und Schalter je Eintrag), und jedes weitere Programm
hätte es ein drittes Mal gebaut; die STT-Suite hat dasselbe mit `device=auto` und ihrer Liste. Die Entscheidung
vom 11.10.2026 gilt weiter: Die Automatik-Liste gehört dem Dienst (der Benutzer stellt sie ein), nicht einem
Programm, und ein Programm mit eigener Liste berührt sie nie. Die Konfiguration lehnt einen Eintrag ab, den
keine Anfrage nennen könnte, und die Browser-Zeile, die im Dienst nie spricht (die eigene Stimme des Clients
bleibt dessen letzte Stufe nach `no_engine`). Ist kein Eintrag eingeschaltet, endet „auto“ mit `no_engine`.
Ein Lauf mit „auto“ ist an der Liste erkennbar, zu der es aufgelöst wurde; eine geänderte Liste beginnt also
einen neuen Lauf.


**Status einer Katalogzeile (2026-10-11).** `running` = sie spricht; `starting` = ein Start läuft;
`stopped` = der Host ist erreichbar (oder es ist dieser Rechner) und der Container läuft nicht, sie
lässt sich also starten; `unreachable` = der Host antwortet nicht (bei einer Cloud-Engine: kein
Zugang). Die Unterscheidung kommt aus der Health-Anfrage der Engine selbst (HTTP an Host:Port), ohne
Ping: eine verweigerte Verbindung heißt, der Host läuft und nichts lauscht; eine
Verbindungs-Zeitüberschreitung, fehlende Route oder nicht auflösbarer Name heißt, der Host ist aus;
jede HTTP-Antwort heißt, er ist da. Jede Zeile fragt für sich, ein toter Host verzögert
`GET /engines` also um eine Health-Zeitgrenze, nicht um eine je Zeile. Ein Start auf einem
unerreichbaren Host scheitert sofort (`stopped`, "host ... unreachable"), ohne auf den SSH-Verbindungsaufbau zu warten.

## Freigabe auf Anfrage

Seit der gemeinsamen GPU-Freigabe-Schnittstelle der Suiten werden die Engines dieses Rechners nur noch
über `POST /gpu/release` freigegeben (ein Weg); `POST /release` ist für die Container anderer Rechner.
`/gpu/release` kann auch erzwingen: Die Lesungen, die die Engine halten, enden mit `reading_aborted` und
dem Grund, dann wird der Container gestoppt, und ein lokaler Stopp zählt erst, wenn Docker den Container
unten meldet (nötigenfalls nach `docker kill`). Das Folgende beschreibt `/release`.

Ein Client, der Platz auf einer Karte braucht (etwa AIfred für ein Sprachmodell), bittet den Dienst
per `POST /release`, Container von den Karten zu nehmen: `{"targets": "all"}` oder eine Liste von
`{"engine", "host"}`. Der Container wird heruntergefahren (VRAM danach frei), nicht nur das Modell
entladen. Der Dienst entscheidet je Ziel: `stopped`, `not_running` (läuft nicht oder hat keinen
Container), `in_use` (eine Lesung hält ihn, die Lesung geht vor, er wird NICHT gestoppt),
`unreachable` (Host antwortet nicht, ohne SSH-Versuch) oder `failed` (Stopp misslungen, mit Meldung).
Die Ziele laufen parallel, ein toter Host verzögert die anderen nicht. Die ganze Anfrage wird vor dem
ersten Stopp geprüft (leer, doppelt, unbekannte Engine oder unbekannter Host: nichts wird gestoppt).
Es ist derselbe Launcher-Stopp wie bei `stop`, kein zweiter Weg. Der Endpunkt ist eine Anfrage wie
`/speak`: auf Loopback ohne Token, sonst mit; die ändernden Verwaltungsbefehle (Start, Stopp,
Konfiguration) bleiben immer tokenpflichtig.

## Kartenwahl und Speichergrenze

Die Wahl der Karte folgt Regeln der Konfiguration (`gpus`: Reihenfolge und Reserve je
Karte, `headroom_mib`), nicht einem Rückruf an ein Programm. Jede Engine hat ein Budget
(`vram_budget_mib`, Startwert aus dem Burn-in der Engine, die Konfiguration überschreibt
es). Eine Karte kommt in Frage, wenn ihr freier Speicher abzüglich Reserve das Budget plus
Aufschlag deckt (Standard 512 MiB, derselbe wie bei AIfred bisher).

Das Budget dient der Kartenwahl und ist zugleich die Kappe im Container
(`TTS_VRAM_BUDGET_MIB`, beim `up` durchgereicht). Der Dienst beobachtet den Verbrauch nicht
und stoppt keine Engine; `EngineInfo.vram_mib` meldet ihn nur zur Anzeige. Eine Karte ohne
Platz ergibt `no_vram`, das nicht gemerkt wird: der nächste Lauf wählt neu.
Gemessen am 11.10.2026 auf einer V100 mit einer Einhängedatei (`sitecustomize.py`, setzt
beim ersten CUDA-Zugriff `set_per_process_memory_fraction`): Qwen3-TTS und XTTS laufen
unter einer Grenze knapp über ihrem Bedarf unverändert, bei einer Grenze unter dem
Modellbedarf scheitert das Laden mit `OutOfMemoryError`. Die Grenze zählt nur
PyTorch-Speicher, nicht den CUDA-Kontext; sie ist ein Ausreißerschutz, keine exakte Grenze. Der Mechanismus nutzt `torch.cuda._lazy_call`,
eine private PyTorch-Schnittstelle, die bei einem Update brechen kann.

## Der Dienst zerlegt den Text

Der Aufrufer schickt Text so, wie er ihn hat: ganz (`POST /speak`) oder in Stücken, während
ein Sprachmodell noch schreibt (WebSocket `/speak/stream`). Die Zerlegung nach der
Einheit des sprechenden Eintrags (Satz, Absatz, ganz) geschieht im Dienst, weil nur er weiß,
welcher Eintrag der Liste gerade spricht, wenn die Eskalation weiterspringt. Die Einheit
steht im Eintrag der Anfrage, nicht in der Konfiguration; die Engine empfiehlt nur einen
Standard (`unit_default`). Das Audio kommt
immer als Strom von Teilstücken in Sprechreihenfolge zurück, sobald sie fertig sind.

## Textbereinigung im Dienst

Die allgemeine Bereinigung (Markdown, Code und Tabellen als gesprochener Hinweis, LaTeX,
URLs, Links, HTML, Emojis) läuft im Dienst nach der Zerlegung, Stück für Stück in
Sprechreihenfolge, mit dem Zustand des Laufs (ein Codeblock über mehrere Stücke, Hinweise
einmal je Antwort). Aussprache-Ersetzungen (zum Beispiel „AIfred“ → „Alfred“) sind eine
Konfigurationsliste. Programmspezifische Teile bleiben beim Programm: AIfred filtert seine
Denk- und Detail-Blöcke selbst, weil ein anderer Aufrufer sie sprechen lassen möchte. Die
Engine-spezifische Normalisierung (Sonderzeichen, die den Tokenizer abstürzen lassen,
Satzzeichen gegen Halluzinationen) bleibt im Container.

**Sprechformen im Dienst, für jede Engine (04.11.2026):** Einheiten nach einer Zahl
(„25 km/h“ → „25 Kilometer pro Stunde“, Einzahl genau bei 1), Beträge wie gesprochen
(„13,50 €“ → „13 Euro 50“, „0,35 €“ → „35 Cent“), Minus, Bereiche mit Gedankenstrich
(„5–10“ → „5 bis 10“), §, gängige Abkürzungen („z. B.“ → „zum Beispiel“) und deutsche
Nachkommastellen ziffernweise („3,14“ → „3 Komma 1 4“). SSOT ist eine Tabelle je Sprache
(`src/tts_suite/splitting/speech_forms.json`, deutsch und englisch, metrisch und imperial), die Logik
`speech_forms.py`; vorher lebte ein Teil davon nur im XTTS-Container, Qwen3-TTS bekam nichts.
Eine Einheit zählt nur direkt nach einer Zahl, eine aus einem Buchstaben nur mit Leerzeichen
(„90s“, „5m Nutzer“ bleiben). Was die Tabelle als Abkürzung erweitert, beendet keinen Satz;
ein Punkt innerhalb einer mehrteiligen Abkürzung („z.“ in „z. B.“) auch nicht. Kein Container
erweitert selbst etwas.

**Weitere Sprachformen (12.11.2026):** Maße („3840 x 2160“, „1920×1080“ → „3840 mal 2160“;
englisch „by“), die Zeichen einer Rechnung oder eines Vergleichs (+ = < > <= >= != ± ÷ ≈ &, die
der Cleaner bisher still strich: „5 + 3 = 8“ wurde „5 3 8“ gelesen), eine Uhrzeit (nur deutsch,
„14:30“ → „14 Uhr 30“), ein Datum („12.11.2026“ und „2026-11-12“ → „12. November 2026“) und die
gängigen Brüche („1/2“ → „ein halb“). Die Wörter stehen in derselben Tabelle. Was nur so aussieht,
bleibt („0x1F4A“, „2x schneller“, „C++“, „3:1“, „14:30:15“, „1/2/2026“). Ein Tag der HTML-Bereinigung
beginnt jetzt mit einem Buchstaben: „a < b und c > d“ ist ein Vergleich, kein Tag. Offen: Pfeile,
Versionsnummern, die Ordnungszahl nach einem Datum („am 12.“ als „zwölften“).

## Vorausschau bei der Satz-Einheit

Ein Satz gilt als beendet, wenn mehr als 10 Zeichen darauf folgen oder der Text zu Ende
ist (schützt vor Abkürzungen, Dezimalzahlen, URLs und Anführungszeichen); seit einem Monatsnamen
nach Zahl und Punkt („am 30. November“, kein Satzende) sind es 11: das nächste Wort muss ganz da
sein (Monatsnamen und -abkürzungen stehen in `speech_forms.json`, der Splitter leitet die
Vorausschau vom längsten ab). Nur Monate: „Es waren 12. Dann kam …“ endet weiter nach „12.“.

**Entscheidung: Der erste Satz geht sofort, ab dem zweiten gibt die Suite einen Satz erst
frei, wenn der nächste da ist.** Beim ersten Satz zählt die Zeit bis zum ersten Ton. Danach
spricht die Engine ohnehin langsamer, als ein Sprachmodell schreibt (gesprochen etwa 4
Tokens pro Sekunde), der nächste Satz ist also meistens schon da; die Vorausschau kostet
dort nichts. Gewinn: sicherere Satzgrenzen, und ein sehr kurzer Schluss (unter drei
Wörtern, „Und dir?“) lässt sich an den Vorgänger hängen, solange er nicht freigegeben ist.

**Wenn sich das als zu schwach erweist** (zu viele falsch getrennte Sätze, zu kurze Stücke
klingen schlecht), gibt es zwei Stufen, in dieser Reihenfolge:

1. Auch den **zweiten** Satz zurückhalten, bis der dritte da ist.
2. Auch den **ersten** Satz zurückhalten, bis der zweite da ist. Das kostet bis zum ersten
   Ton die Erzeugungszeit eines Satzes (grob 2,5 bis 3,5 Sekunden bei 10 Tokens pro
   Sekunde, etwa eine halbe Sekunde bei 50), dafür ist die Erkennung am sichersten.

Die Anzahl der Sätze, die zurückgehalten werden, soll deshalb eine Konstante bleiben, kein
fest verdrahteter Sonderfall im Code. Zwei- und Einwort-Sätze sind bei beiden Stufen der
Grenzfall: Ob die Engines sehr kurze Stücke gut sprechen, zeigt der Betrieb.

## Eine Satzerkennung für alle Programme (30.11.2026)

AIfred hielt für die Browser-Stimme (sie muss auch lesen, wenn dieser Dienst aus ist) eine eigene Kopie der
Satzerkennung, und beide waren schon auseinandergelaufen („30. November“ beendete dort einen Satz). Entscheidung:
die Erkennung der Suite ist die eine Quelle. Sie ist der in sich geschlossene Ordner `src/tts_suite/splitting/`
(Standardbibliothek und die Sprechformen-Tabelle, die die nötigen Abkürzungen und Monatsnamen enthält; die
Textbereinigung liest dieselbe Tabelle von dort), und `scripts/sync_splitting.py` kopiert ihn ganz in die
Programme. Ein solches Programm hält eine erzeugte Kopie, wie bei den gemeinsamen Teilen der Oberfläche, damit das
öffentliche AIfred keinen lokalen Pfad zur Suite braucht.

## Pausen zwischen Absätzen

Eine Pause zwischen zwei Absätzen ist ein Parameter der Anfrage (`SpeakRequest.paragraph_pause_ms`, nicht
optional, 0 = keine, negativ = `InvalidRequest`), keine Einstellung einer Engine oder des Clients. Die Suite
erzeugt keine Stille, sondern liefert einen **Pause-Marker**: ein Segment ohne Audio (`audio=b""`, leerer
`media_type` und `engine`, `keepalive=False`) mit `AudioSegment.pause_ms > 0`. Der Client macht daraus Stille
dieser Länge für seinen Ausgang (ein Gerätekanal spielt PCM-Stille, ein Browser wartet zwischen seinen Dateien).
Auf dem Draht ist es ein audio-Frame mit leerem Körper und `pause_ms` im Kopf, wie der Keepalive-Marker.

Der Marker steht an jeder Absatzgrenze des Eingabetextes (Leerzeile zwischen zwei Absätzen, die etwas zu sprechen
haben), in Sprechreihenfolge: nach dem letzten Stück eines Absatzes und vor dem ersten des nächsten, nie vor dem
ersten und nie nach dem letzten. Er wird in derselben Reihenfolge eingereiht wie die Synthesen, kommt also an
seiner Stelle an, egal in welcher Reihenfolge die Sätze fertig werden, hält die Erzeugung der nächsten nicht auf
und zählt nicht als Keepalive. Die Grenze erkennt der Zerleger (`CutUnit.paragraph_start`: vor der Einheit liegt
eine Leerzeile); Ganztext und Strom liefern dieselben Einheiten mit denselben Kennzeichen. Ein Absatz, von dem
nach der Bereinigung nichts zu sprechen bleibt, setzt keine eigene Pause, und zwei Marker hintereinander gibt es
nie. Bei der Einheit `whole` gibt es keine Marker: die Engine setzt die Pause an der Leerzeile selbst. Wechselt der
sprechende Eintrag mitten im Text, bleiben die Marker; die Ansage des Stimmwechsels bekommt keinen.

## Datenordner

Was die Suite selbst erzeugt oder braucht und nicht Teil des Quellbaums ist, liegt in
einem einzigen Datenordner: `~/.local/share/tts-suite`, mit der Umgebungsvariable
`TTS_SUITE_DATA_DIR` änderbar (eine Funktion, `constants.data_dir()`, liest sie bei jedem
Aufruf). Darin: `piper_models/` (die `.onnx`-Modelle von Piper) und
`dashscope_audio3_voices.json` (die Zuordnung der bei DashScope angemeldeten Stimmen).
Beides lag vorher im Quellbaum bzw. im Stimmenordner; der Stimmenordner bleibt dem Benutzer
und enthält nur noch die Referenz-WAVs. Es gibt keinen Rückgriff auf die alten Orte und kein
Kopieren durch den Code: ein bestehender Bestand wird einmal von Hand in den Datenordner
verschoben. Der Ordner wird beim ersten Schreiben der Zuordnung angelegt; die Piper-Modelle
legt der Betreiber hinein. Das Piper-Programm selbst liegt weiter neben dem Python der Suite.
