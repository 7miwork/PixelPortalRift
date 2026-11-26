"""
main.py – Hauptprogramm von PixelPortalRift (3D-Version)
=========================================================

Seit der Migration von Pygame (2D) auf Ursina (3D) steuert diese Datei
die gesamte 3D-Voxelwelt:

- Ursina-Fenster (statt pygame-Fenster)
- Sky + FirstPersonController (WASD + Maus, Springen mit Space)
- Die Voxel-Welt aus Chunks (siehe utils/voxel_world.py)

Die Welt wird chunkweise generiert und um den Spieler herum dynamisch
nachgeladen. Das Inventar öffnet mit E, das Crafting-Menü mit C.
Links klicken baut Blöcke ab oder greift mit einer ausgewählten Waffe an;
rechts klicken platziert einen Block aus der Hotbar (Tasten 1-9, Mausrad).

Starte das Spiel mit: python main.py
"""

import math
import random

from ursina import (
    AmbientLight,
    DirectionalLight,
    Entity,
    Sky,
    Text,
    Ursina,
    camera,
    color,
    destroy,
    mouse,
    raycast,
    time,
    window,
)
from utils.player_controller import VoxelPlayer
from utils.menu import MenuManager
from utils.mob_3d import Slime3D

from utils.constants import (
    BLOCK_PROPERTIES,
    DIMENSIONS,
    ITEM_PROPERTIES,
    MAX_INTERACTION_RANGE,
    PLAYER_SPEED_3D,
    PLAYER_JUMP_HEIGHT_3D,
    PLAYER_GRAVITY_3D,
)
from utils.inventory import Inventory
from utils.crafting import CraftingSystem
from utils.game_ui import GameUI
from utils.voxel_world import VoxelWorld, BlockTextureLibrary
from utils.save_system import SaveSystem

MAX_ACTIVE_MOBS = 8
MOB_SPAWN_INTERVAL = 8.0
MOB_SPAWN_MIN_DISTANCE = 8.0
MOB_SPAWN_MAX_DISTANCE = 14.0


def rgb_to_ursina_color(rgb):
    """
    Wandelt ein RGB(A)-Tupel (Werte 0-255, aus constants.py) in eine
    Ursina-Farbe um (Werte 0-1).
    """
    if rgb is None:
        return None
    r, g, b = rgb[0] / 255, rgb[1] / 255, rgb[2] / 255
    alpha = rgb[3] / 255 if len(rgb) > 3 else 1.0
    return color.rgba(r, g, b, alpha)


class Game(Entity):
    """
    Die Hauptklasse des 3D-Spiels. Steuert alles.

    Erbt von Entity, damit Ursina update() und input() jeden Frame
    bzw. bei jedem Tastendruck automatisch aufruft.

    Wichtige Attribute:
        world:             Die aktuelle Voxel-Welt (VoxelWorld-Objekt)
        player:            Der FirstPersonController (Ursina-Prefab)
        current_dimension: Name der aktuellen Dimension (z.B. "grassland")
        hud_text:          Text-Overlay mit Position/FPS (F3-Debug vorbereitet)
    """

    def __init__(self):
        """Erzeugt das Ursina-Fenster, den Himmel, die Voxelwelt und den Spieler."""
        self.app = Ursina(title="PixelPortalRift 3D - Dimensional Adventure",
                          size=(1536, 960),   # ints verhindern win-size-Warnungen
                          borderless=False,   # normale Titelleiste mit Schliessen
                          editor_ui_enabled=False)  # Hinweis: wirkt bei ursina 7.0
        # nicht direkt (make_editor_gui() haengt die UI an development_mode),
        # daher explizit nach dem Init abschalten – versteckt rotes X,
        # FPS-/Entity-/Collider-Zaehler (F12 kann es zuruecktoggleaen).
        if getattr(window, "editor_ui", None) is not None:
            window.editor_ui.enabled = False
        super().__init__(name="game")  # registriert Game in scene (Update/Input-Loop)

        # ---- Himmel in der Farbe der aktuellen Dimension ----
        sky_color = rgb_to_ursina_color(DIMENSIONS["grassland"]["sky_color"])
        self.sky = Sky(color=sky_color)

        # ---- Beleuchtung (damit die Block-Flächen Plastizität bekommen) ----
        DirectionalLight(y=10, z=-10, shadows=False, rotation=(45, -45, 0))
        AmbientLight(color=color.rgba(0.6, 0.6, 0.6, 1))

        # Welt, Spieler und UI werden erst beim Spielstart erzeugt
        self.world = None
        self.player = None
        self.mobs = []
        self.mob_spawn_timer = 0.0
        self.ui = None
        self.menu_manager = None
        self.crosshair = None

        # Speichersystem (fuer Save/Load)
        self.save_system = SaveSystem()

        # ---- HUD: Positions-Anzeige (Vorstufe des späteren F3-Debug) ----
        self.hud_text = Text(
            parent=camera.ui,
            position=(0, 0.47),
            origin=(0, 0.5),
            text="",
            scale=0.8,
        )

        self.current_dimension = "grassland"

        # ---- Phase 3: Inventar & Crafting (nicht: dict-Vorstufe) ----
        # 36 Slots (9 in der Hotbar) aus utils.inventory, CraftingSystem
        # nutzt die Rezepte aus utils/constants.py
        self.inventory = Inventory()
        self.crafting = CraftingSystem()

        # Crosshair in der Bildschirmmitte
        self.crosshair = Text(
            parent=camera.ui,
            text="+",
            origin=(0, 0),
            scale=1.2,
            color=color.white,
        )

        # Menüs blenden Spielersteuerung und Crosshair aus.
        self.ui = GameUI(
            self.inventory, self.crafting,
            player=self.player, crosshair=self.crosshair,
        )

        # Hauptmenü erst anzeigen, nachdem HUD, Crosshair und UI existieren.
        self.menu_manager = MenuManager(self)
        self.menu_manager.show_main_menu()

    # =========================================================
    # UPDATE (wird jeden Frame von Ursina aufgerufen)
    # =========================================================

    def start_new_game(self):
        """Neues Spiel: Welt generieren, Spieler erstellen, UI initialisieren."""
        self._cleanup_active_game()
        self.inventory = Inventory()
        self.crafting = CraftingSystem()
        self.current_dimension = "grassland"
        self.world = VoxelWorld(BlockTextureLibrary())
        spawn = self.world.generate_dimension()
        spawn_x, spawn_y, spawn_z = spawn

        self.player = VoxelPlayer(
            self.world,
            position=(spawn_x, spawn_y + 1.8, spawn_z),
            speed=PLAYER_SPEED_3D,
            jump_height=PLAYER_JUMP_HEIGHT_3D,
        )
        self.player.gravity = PLAYER_GRAVITY_3D
        self._spawn_slime(spawn_x, spawn_z)

        self.ui = GameUI(
            self.inventory, self.crafting,
            player=self.player, crosshair=self.crosshair,
        )
        self._set_game_active(True)

    def load_game(self, slot_name):
        """Gespeichertes Spiel laden. Gibt True zurueck bei Erfolg."""
        from utils.save_system import SaveSystem
        save_system = SaveSystem()
        save_data, msg = save_system.load_game(slot_name)
        if save_data is None:
            return False, msg

        self._cleanup_active_game()
        self.inventory = Inventory()
        self.crafting = CraftingSystem()

        # Spieler-Position wiederherstellen
        player_data = save_data.get("player", {})
        px, py, pz = player_data.get("x", 0), player_data.get("y", 0), player_data.get("z", 0)

        self.world = VoxelWorld(BlockTextureLibrary())
        # Welt-Daten wiederherstellen (falls gespeichert)
        world_data = save_data.get("world")
        if world_data:
            self.world.data.load_save_data(world_data)

        inventory_data = save_data.get("inventory")
        if inventory_data is not None:
            self.inventory.load_save_data(inventory_data)

        world_dimension = world_data.get("dimension") if world_data else None
        if world_dimension in DIMENSIONS:
            self.world.data.dimension = world_dimension
            self.world.data.dimension_data = DIMENSIONS[world_dimension]

        spawn = (px, py, pz)
        spawn_x, spawn_y, spawn_z = spawn

        self.world.ensure_chunks_around(spawn_x, spawn_z)

        self.player = VoxelPlayer(
            self.world,
            position=(spawn_x, spawn_y, spawn_z),
            speed=PLAYER_SPEED_3D,
            jump_height=PLAYER_JUMP_HEIGHT_3D,
        )
        self.player.gravity = PLAYER_GRAVITY_3D
        self._spawn_slime(spawn_x, spawn_z)

        self.ui = GameUI(
            self.inventory, self.crafting,
            player=self.player, crosshair=self.crosshair,
        )

        self.current_dimension = save_data.get("current_dimension", "grassland")
        self._set_game_active(True)
        return True, msg

    def _cleanup_active_game(self):
        """Entfernt alte Spieler-, Welt- und UI-Objekte vor einem Neustart oder Laden."""
        if self.ui:
            destroy(self.ui)
            self.ui = None
        for mob in self.mobs:
            destroy(mob)
        self.mobs.clear()
        self.mob_spawn_timer = 0.0
        if self.player:
            destroy(self.player)
            self.player = None
        if self.world:
            self.world.unload_all_chunks()
            destroy(self.world.world_group)
            self.world = None

    def _spawn_slime(self, player_x, player_z):
        """Setzt einen passiven Schleim auf den Boden nahe dem Spieler."""
        slime_x = min(max(player_x, 1), self.world.data.width - 2)
        slime_z = min(max(player_z + 2.5, 1), self.world.data.depth - 2)
        ground_y = self.world.data.terrain_height(int(slime_x), int(slime_z))
        mob = Slime3D(
            position=(slime_x, ground_y + 0.5, slime_z),
            parent=self.world.world_group,
        )
        self.mobs.append(mob)
        return mob

    def _update_mob_spawner(self, dt):
        """Erzeugt höchstens einen Mob pro Intervall und hält die Entity-Zahl begrenzt."""
        self.mob_spawn_timer += max(0.0, dt)
        if self.mob_spawn_timer < MOB_SPAWN_INTERVAL:
            return
        self.mob_spawn_timer = 0.0
        if len(self.mobs) >= MAX_ACTIVE_MOBS:
            return

        angle = random.uniform(0, math.tau)
        distance = random.uniform(MOB_SPAWN_MIN_DISTANCE, MOB_SPAWN_MAX_DISTANCE)
        spawn_x = self.player.x + math.cos(angle) * distance
        spawn_z = self.player.z + math.sin(angle) * distance
        self._spawn_slime(spawn_x, spawn_z)

    def _set_game_active(self, active):
        """Synchronisiert Maus, Crosshair und Spielersteuerung fuer Menue/Uebergang."""
        if active:
            mouse.locked = True
            mouse.visible = False
            if self.crosshair:
                self.crosshair.enabled = True
            if self.player:
                self.player.controls_enabled = True
        else:
            mouse.locked = False
            mouse.visible = True
            if self.crosshair:
                self.crosshair.enabled = False
            if self.player:
                self.player.controls_enabled = False

    def save_game(self):
        """Aktuellen Spielstand speichern. Gibt (ok, msg) zurueck."""
        if self.world is None or self.player is None:
            return False, "Kein laufendes Spiel!"

        p = self.player.position
        game_state = {
            "player": self.player,
            "inventory": self.inventory,
            "world": self.world,
            "current_dimension": self.current_dimension,
            "visited_dimensions": set(),
            "portal_system": None,
            "mob_manager": None,
        }
        ok, msg = self.save_system.save_game(game_state)
        return ok, msg

    def stop_game(self):
        """Welt und Spieler aufraeumen (zurueck zum Hauptmenü)."""
        self._cleanup_active_game()
        self._set_game_active(False)

    def update(self):
        """HUD, dynamisches Chunk-Streaming und Welt-Respawn pro Frame."""
        # Wenn kein Spiel läuft (Hauptmenü), nichts tun
        if self.world is None or self.player is None:
            return
        # Wenn Pausenmenü offen: Maus entsperren, kein Welt-Update
        if self.menu_manager and self.menu_manager.pause_menu and self.menu_manager.pause_menu.enabled:
            mouse.locked = False
            mouse.visible = True
            return
        p = self.player.position

        # Chunks um den Spieler herum nachladen bzw. entfernen
        self.world.ensure_chunks_around(p.x, p.z)

        self._update_mob_spawner(time.dt)

        # Respawn-Warteschlange der Welt ticken (dt in Sekunden)
        self.world.data.update(time.dt)

        selected = self.inventory.get_selected_item() or "-"
        inventory_counts = {}
        for slot in self.inventory.slots:
            if not slot.is_empty():
                inventory_counts[slot.item] = (
                    inventory_counts.get(slot.item, 0) + slot.count
                )
        inv_str = ", ".join(
            f"{k}:{v}" for k, v in sorted(inventory_counts.items())
        ) or "-"
        self.hud_text.text = (
            f"Position: ({p.x:.1f}, {p.y:.1f}, {p.z:.1f})  |  "
            f"Dimension: {self.current_dimension}  |  "
            f"FPS: {int(1 / time.dt) if time.dt > 0 else 0}\n"
            f"Hotbar [{self.inventory.selected_slot + 1}]: {selected}  |  "
            f"Links: abbauen/angreifen, Rechts: platzieren\n"
            f"Drops: {inv_str}"
        )

    # =========================================================
    # INPUT (Tastatur- und Maus-Events von Ursina)
    # =========================================================
    def input(self, key):
        """Alle Tasten an die Oberflaeche (GameUI) weiterleiten.

        Das Inventar verwaltet Hotbar-Auswahl, Menüs und Welt-Interaktionen.
        F3 blendet das HUD (Position/FPS) ein/aus – Toggle bleibt in main.py,
        weil hud_text dieser Klasse gehört.
        Escape öffnet das Pausenmenü.
        """
        if self.menu_manager and self.menu_manager.main_menu and self.menu_manager.main_menu.enabled:
            self.menu_manager.main_menu.input(key)
            return
        if key == "f3":
            if self.hud_text:
                self.hud_text.enabled = not self.hud_text.enabled
            return
        # Escape: Pausenmenü (nur im Spiel)
        if key == "escape":
            if self.menu_manager and self.menu_manager.in_game:
                if self.menu_manager.pause_menu and self.menu_manager.pause_menu.enabled:
                    self.menu_manager._resume_game()
                else:
                    self.menu_manager.show_pause_menu()
            return
        # Wenn Pausenmenü offen: keine Eingaben an das Spiel durchreichen
        if self.menu_manager and self.menu_manager.pause_menu and self.menu_manager.pause_menu.enabled:
            self.menu_manager.pause_menu.input(key)
            return
        # Wenn kein Spiel läuft (Hauptmenü aktiv), keine Welt-Interaktion
        if self.world is None or self.player is None:
            return
        if self.ui and (self.ui.handle_key(key) or self.ui.any_open):
            return
        if key == "left mouse down":
            selected_slot = self.inventory.get_selected_slot()
            selected_properties = ITEM_PROPERTIES.get(selected_slot.item, {})
            if selected_properties.get("damage", 0) > 0:
                if self._attack_targeted_mob(selected_properties):
                    return
            self._break_targeted_block()
            self.ui.refresh()
        elif key == "right mouse down":
            self._place_targeted_block()
            self.ui.refresh()

    # =========================================================
    # BLOCK-INTERAKTION (Raycast von der Kamera)
    # =========================================================
    def _raycast_target(self):
        """Raycast vor dem Spieler für Block- und Mob-Interaktionen."""
        return raycast(
            camera.world_position,
            camera.forward,
            distance=MAX_INTERACTION_RANGE,
            ignore=[self.player, self.sky],
        )

    def _raycast_block(self):
        """Raycast aus der Kamera; gibt (break_pos, place_pos) oder (None, None).

        Die Trefferflaeche liegt zwischen einem festen Block und einer
        Luftzelle. Blöcke sind um ihre ganzzahlige Mitte ±0.5 gross, daher
        sind die beiden Nachbarzellen round(p ± normal*0.5).
        """
        hit = self._raycast_target()
        if not hit.hit or hit.entity is None:
            return None, None
        if not getattr(hit.entity, "is_voxel_chunk", False):
            return None, None

        p, n = hit.world_point, hit.normal
        if p is None or n is None:
            return None, None
        c1 = (
            round(p.x - n[0] * 0.5),
            round(p.y - n[1] * 0.5),
            round(p.z - n[2] * 0.5),
        )
        c2 = (
            round(p.x + n[0] * 0.5),
            round(p.y + n[1] * 0.5),
            round(p.z + n[2] * 0.5),
        )
        if self.world.get_block(*c1):
            return c1, c2
        if self.world.get_block(*c2):
            return c2, c1
        return None, None

    def _attack_targeted_mob(self, weapon_properties):
        """Greift den anvisierten passiven Mob mit dem ausgewählten Item an."""
        hit = self._raycast_target()
        if not hit.hit or hit.entity is None:
            return False
        mob = getattr(hit.entity, "mob_owner", None)
        if mob is None or mob not in self.mobs:
            return False

        damage = weapon_properties.get("damage", 0)
        if damage <= 0:
            return False

        weapon_name = self.inventory.get_selected_item()
        weapon_broke = self.inventory.use_selected_item() == "broken"
        defeated = mob.take_damage(damage)
        if defeated:
            destroy(mob)
            self.mobs.remove(mob)
            self.inventory.add_item("slime_ball")
            message = "Schleim besiegt - Schleimball erhalten"
        else:
            message = f"Schleim getroffen: {mob.health}/{mob.max_health} Leben"
        if weapon_broke:
            message += f" ({weapon_name} zerbrochen)"
        self.ui.show_message(message)
        self.ui.refresh()
        return True

    def _break_targeted_block(self):
        """Linksklick: Block abbauen und Drop ins Inventar legen."""
        break_pos, _ = self._raycast_block()
        if break_pos is None:
            return
        drop = self.world.break_block(*break_pos)
        if drop:
            self.inventory.add_item(drop)

    def _place_targeted_block(self):
        """Rechtsklick: ausgewähltes Inventar-Slot neben dem setzen."""
        _, place_pos = self._raycast_block()
        if place_pos is None:
            return
        slot = self.inventory.get_selected_slot()
        if slot.is_empty() or slot.item not in BLOCK_PROPERTIES:
            return
        block_name = slot.item
        if self.world.get_block(*place_pos) is not None:
            return  # Zielzelle bereits belegt
        # Nicht in den eigenen Koerper platzieren
        p = self.player.position
        px, py, pz = p.x, p.y, p.z
        if (
            abs(place_pos[0] + 0.5 - px) < 1.0
            and abs(place_pos[2] + 0.5 - pz) < 1.0
            and py - 1 <= place_pos[1] <= py + 2
        ):
            return
        if self.world.place_block(*place_pos, block_name):
            slot.remove(1)

    # =========================================================
    # RUN (startet die Ursina-Hauptschleife)
    # =========================================================
    def run(self):
        """Startet die Ursina-Game-Loop (blockiert bis zum Fenster-Schließen)."""
        self.app.run()


if __name__ == "__main__":
    game = Game()
    game.run()
