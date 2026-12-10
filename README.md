# PixelPortalRift

## Start

Abhängigkeiten installieren und das Spiel starten:

```sh
pip install -r requirements.txt
python main.py
```

## Titelbilder

Das Hauptmenü lädt zufällig ein Bild aus `assets/Bilder/`. Beim erneuten
Öffnen des Hauptmenüs wird nach Möglichkeit ein anderes Bild gezeigt. Lege
weitere Bilder einfach in diesen Ordner oder ersetze die Beispieldatei
`Titelbild.png`. Unterstützt werden PNG, JPG/JPEG, BMP, GIF, WebP, TIF/TIFF
und TGA; bei animierten GIFs wird das erste Einzelbild verwendet.

## Steuerung

- **WASD** bewegen, **Maus** umsehen, **Leertaste** springen
- **E** öffnet/schließt das Inventar; Gegenstände lassen sich per Drag-and-Drop verschieben
- **C** öffnet/schließt das Crafting-Menü; mit dem Mausrad durch Rezepte blättern und zum Herstellen anklicken (auch Holz-, Stein-, Eisen- und Diamantschwert)
- **1–9** oder **Mausrad** wählt einen Hotbar-Slot
- **Linksklick** baut Blöcke ab; mit ausgewählter Waffe greifst du den Schleim an
- **Rechtsklick** platziert einen Block aus der Hotbar
- **F** aktiviert einen vollständigen 3×4-Portalrahmen mit dem Schlüssel für die nächste Welt; durch das Portal gelangst du dorthin
- **Escape** schließt ein geöffnetes Menü

Passive Schleime erscheinen in Abständen von 8 Sekunden in der Nähe des Spielers.
Es bleiben höchstens 8 gleichzeitig aktiv, damit die Leistung stabil bleibt.
In Dimensionen mit Bossen kann beim Spawn mit 5 % ein passiver Boss erscheinen.
Besiegte Bosse lassen mit 10 % Chance den Schlüssel zur nächsten Dimension
fallen, sofern der Spieler ihn noch nicht besitzt; sonst gibt es ihren normalen Drop.
Portalrahmen müssen aus dem Rahmenblock der aktuellen Dimension bestehen.
Ein 3×4-Rahmen benötigt zehn Rahmenblöcke und in den nächsten Welten den
jeweiligen Schlüssel zur Aktivierung.
Beim Wechsel bleiben besuchte Welten und ihre Positionen im Spielstand erhalten.

Ergaenzung:
    - Portallogik (muss zur Welt passen)
    -- Bosskaempfe droppen den schluessel geringe droprate
    --- immer kaempfen wenn kein Schluessel da ist in einer kleinen dimension
    - Crafting menue (muss zur Welt passen)
    - Spezielle Superstarke Gegner wenn besiegt droppen diese einen spezielles
      Item z.B. Overpowered Diamantschwert, Feueraxt
      anstatt normale Version

    - 3D Welt (verwendung einer extra Engine weil es einfacher ist)