"""
PixelPortalRift - Hausaufgabe Stufe 7 von 7: Monster-Spawner begrenzen
========================================================================
Im 3D-Spiel spawnt der Monster-Spawner alle 8 Sekunden einen passiven
Schleim. Es duerfen hoechstens 8 Schleime gleichzeitig aktiv sein.
So erscheinen nach und nach weitere Monster, ohne dass die Anzahl
unbegrenzt waechst und das Spiel langsam wird.

Die echte Funktion findest du in main.py: _update_mob_spawner().

DEINE AUFGABE:
1) Addiere in update() die vergangene Zeit dt zum Timer.
2) Wenn das Intervall erreicht ist und noch Platz frei ist, fuege
   "slime" zur Liste hinzu und gib True zurueck.
"""

SPAWN_INTERVAL = 8.0
MAX_ACTIVE_MOBS = 8


class MonsterSpawner:
    def __init__(self):
        self.mobs = []
        self.timer = 0.0
        self.interval = SPAWN_INTERVAL
        self.max_mobs = MAX_ACTIVE_MOBS

    def update(self, dt):
        """dt ist die vergangene Zeit in Sekunden; True bedeutet: Mob gespawnt."""
        # 1) Zaehle die vergangene Zeit weiter.
        pass  # <<< ERSETZE DIESE ZEILE

        if self.timer >= self.interval:
            # Timer zuruecksetzen, damit pro Update hoechstens ein Mob erscheint.
            self.timer = 0.0

            if len(self.mobs) < self.max_mobs:
                # 2) Fuege einen Schleim hinzu und melde den Spawn mit True.
                pass  # <<< ERSETZE DIESE ZEILE

        return False


# ---------- FUNKTIONIERENDES BEISPIEL ----------
timer = 0.0
timer += 3.0
print("Beispiel: Nach 3 Sekunden ist der Timer bei", timer)

# ---------- SPAWNER AUSPROBIEREN ----------
spawner = MonsterSpawner()
print("Nach 7 Sekunden gespawnt?", spawner.update(7.0))   # False
print("Nach 8 Sekunden gespawnt?", spawner.update(1.0))   # True
print("Aktive Monster:", len(spawner.mobs))               # 1

# ---------- AUTOMATISCHER CHECK (nichts aendern) ----------
test = MonsterSpawner()
noch_keiner = not test.update(7.9) and len(test.mobs) == 0
erster_spawn = test.update(0.1) and len(test.mobs) == 1

for _ in range(MAX_ACTIVE_MOBS + 1):
    test.update(test.interval)
limit_eingehalten = len(test.mobs) == MAX_ACTIVE_MOBS
kein_zusaetzlicher_spawn = (
    not test.update(1000.0) and len(test.mobs) == MAX_ACTIVE_MOBS
)

# Ein grosser Zeitschritt darf nicht viele Monster auf einmal erzeugen.
grosser_sprung = MonsterSpawner()
nicht_mehrere_auf_einmal = (
    grosser_sprung.update(1000.0)
    and len(grosser_sprung.mobs) == 1
    and not grosser_sprung.update(0.0)
)

if (noch_keiner and erster_spawn and limit_eingehalten
        and kein_zusaetzlicher_spawn and nicht_mehrere_auf_einmal):
    print("[OK] Stufe 7 geschafft! Dein Spawner hat ein Zeit- und Mob-Limit.")
    print("     BONUS: Aendere das Limit auf 5. Wann erscheint kein neues Monster mehr?")
else:
    print("[X] Noch nicht ganz.")
    print("Tipp: Nutze self.timer += dt und pruefe len(self.mobs) gegen self.max_mobs.")

# =====================================================================
# ELTERN-KARTE  (erklaere deinen Eltern das Programm in 3 Saetzen)
# =====================================================================
# 1) Das Programm macht ...
# 2) Das wichtigste Wort im Code ist ... und es bedeutet ...
# 3) Wenn ich ... aendere, dann ...
#
# Eltern-Kuerzel: ________   Datum: ________
