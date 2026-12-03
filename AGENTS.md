# Projektanweisungen fuer Coding Agents

Diese Hinweise gelten fuer das gesamte Repository und ergaenzen die Regeln
aus `.clinerules`.

## Grundsaetze
- Aufgaben nach Moeglichkeit direkt fertig implementieren, statt nur einen
  Plan vorzuschlagen.
- Vor dem Editieren relevante Dateien lesen und den Arbeitsbaum pruefen.
  Unbeteiligte Aenderungen und uncommitted Nutzeraenderungen erhalten.
- Aenderungen praezise begrenzen, vorhandene Muster nutzen und angrenzende
  Dokumentation aktualisieren.
- Keine Commits erstellen, ausser der Nutzer bittet ausdruecklich darum.
- Bei wesentlichen, nicht aufloesbaren Mehrdeutigkeiten nachfragen; ansonsten
  eine vorsichtige, passende Annahme treffen.

## Architektur und Spielverhalten
- Das aktive Spiel ist die Ursina-3D-Version: Einstiegspunkt `main.py`.
- `utils/mob.py` enthaelt das aeltere Pygame-2D-Mob-System. Vor einer
  Aenderung dort feststellen, ob es im aktiven Ablauf tatsaechlich aufgerufen
  wird; nicht mit `utils/mob_3d.py` gleichsetzen.
- Im aktiven 3D-Spiel gibt es passive Schleime und seltene Bosse. Kein Mob
  greift derzeit an. Weitere Mob-Typen oder Angriffsverhalten nur auf
  ausdruecklichen Wunsch ergaenzen.
- Der 3D-Spawner ist in `main.py`: maximal 8 aktive Mobs insgesamt,
  Spawnintervall 8 Sekunden, Boss-Spawnchance 5 % und Boss-Schluessel-Drop
  10 %. Aenderungen muessen das Bestandslimit und hoechstens einen Spawn pro
  Update erhalten, ausser die Aufgabe verlangt bewusst anderes Verhalten.
- Menues und Crafting verwenden Ursina-UI. Mausbedienung und Lesbarkeit bei
  UI-Aenderungen konkret testen.

## Hausaufgaben
- Neue Schueleraufgaben in `hausaufgaben/schueler/` nach den bestehenden
  Stufen erstellen und auf Deutsch formulieren.
- Aufgaben eigenstaendig und fuer den vorgesehenen Lernstand verstaendlich
  halten: kurze Erklaerung, markierte TODOs, Beispiel, automatische Checks
  und Eltern-Karte, sofern es zum vorhandenen Format passt.
- Checks muessen endlich laufen. Da TODO-Aufgaben vor der Bearbeitung
  absichtlich fehlschlagen, Syntax separat pruefen und den Erfolg mit den
  vorgesehenen Einsetzungen/Musterloesungen verifizieren.
- Keine Loesungsdatei erstellen oder bestehende Hausaufgaben aendern, wenn
  dies nicht angefragt wurde.

## Validierung und Abschluss
- Die virtuelle Umgebung des Projekts verwenden:
  `.\.venv\Scripts\python.exe`
- Die engsten sinnvollen Tests fuer die Aenderung ausfuehren. Bei Gameplay
  den geforderten Ablauf pruefen; bei UI nach Moeglichkeit auch rendern.
- `git diff --check` und `git status --short` vor Abschluss ausfuehren.
- Abschluss auf Deutsch zusammenfassen und nur tatsaechlich ausgefuehrte
  Tests als bestanden melden.
