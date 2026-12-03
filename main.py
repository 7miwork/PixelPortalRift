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
from utils.mob_3d import Boss3D, Slime3D

from utils.constants import (
    BLOCK_PROPERTIES,
    DIMENSIONS,
    ITEM_PROPERTIES,
    MOB_PROPERTIES,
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
BOSS_SPAWN_CHANCE = 0.05
BOSS_KEY_DROP_CHANCE = 0.10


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
        self.dimension_snapshots = {}
        self.dimension_positions = {}
        self.visited_dimensions = set()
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
        self.dimension_snapshots = {}
        self.dimension_positions = {}
        self.visited_dimensions = {self.current_dimension}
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
        save_data, msg = self.save_system.load_game(slot_name)
        if save_data is None:
            return False, msg

        self._cleanup_active_game()
        self.inventory = Inventory()
        self.crafting = CraftingSystem()
        self.dimension_snapshots = save_data.get("dimension_cache", {})
        self.dimension_positions = save_data.get("dimension_positions", {})
        self.visited_dimensions = set(
            save_data.get("visited_dimensions", [])
        )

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
        saved_dimension = save_data.get(
            "current_dimension", world_dimension or "grassland"
        )
        self.current_dimension = (
            saved_dimension if saved_dimension in DIMENSIONS
            else world_dimension or "grassland"
        )
        self.visited_dimensions.add(self.current_dimension)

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
        self.dimension_snapshots = {}
        self.dimension_positions = {}
        self.visited_dimensions = set()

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
        available_bosses = [
            mob_type
            for mob_type in DIMENSIONS[self.current_dimension].get("mobs", [])
            if MOB_PROPERTIES.get(mob_type, {}).get("is_boss")
        ]
        boss_active = any(mob.is_boss for mob in self.mobs)
        if available_bosses and not boss_active and random.random() < BOSS_SPAWN_CHANCE:
            self._spawn_boss(random.choice(available_bosses), spawn_x, spawn_z)
        else:
            self._spawn_slime(spawn_x, spawn_z)

    def _spawn_boss(self, mob_type, player_x, player_z):
        """Spawns a passive boss that is defined for the current dimension."""
        spawn_x = min(max(player_x, 1), self.world.data.width - 2)
        spawn_z = min(max(player_z, 1), self.world.data.depth - 2)
        ground_y = self.world.data.terrain_height(int(spawn_x), int(spawn_z))
        boss = Boss3D(
            mob_type,
            position=(spawn_x, ground_y + 0.5, spawn_z),
            parent=self.world.world_group,
        )
        self.mobs.append(boss)
        return boss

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
            "visited_dimensions": self.visited_dimensions,
            "portal_system": None,
            "mob_manager": None,
            "dimension_cache": {
                **self.dimension_snapshots,
                self.current_dimension: self.world.data.get_save_data(),
            },
            "dimension_positions": self.dimension_positions,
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

        if self._check_portal_entry():
            return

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
        if key == "f":
            self._activate_targeted_portal()
        elif key == "left mouse down":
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
            mob_properties = MOB_PROPERTIES.get(mob.mob_type, {})
            drop = mob_properties.get("drop", "slime_ball")
            drop_message = drop.replace("_", " ")
            if mob.is_boss:
                next_dimension = DIMENSIONS[self.current_dimension].get("next_dimension")
                key = DIMENSIONS.get(next_dimension, {}).get("portal_activator")
                if (
                    key
                    and not self.inventory.has_item(key)
                    and random.random() < BOSS_KEY_DROP_CHANCE
                ):
                    drop = key
                    drop_message = f"Schluessel {key.replace('_', ' ')}"
            remaining = self.inventory.add_item(drop) if drop else 0
            if remaining:
                message = f"{mob.mob_type.replace('_', ' ').title()} besiegt - Inventar voll"
            else:
                message = (
                    f"{mob.mob_type.replace('_', ' ').title()} besiegt - "
                    f"{drop_message} erhalten"
                )
        else:
            display_name = mob.mob_type.replace("_", " ").title()
            message = f"{display_name} getroffen: {mob.health}/{mob.max_health} Leben"
        if weapon_broke:
            message += f" ({weapon_name} zerbrochen)"
        self.ui.show_message(message)
        self.ui.refresh()
        return True

    def _find_portal_frame(self, frame_pos):
        """Finds a complete 3x4 frame in either horizontal orientation."""
        frame_block = f"portal_frame_{self.current_dimension}"
        fx, fy, fz = frame_pos

        for axis in ("x", "z"):
            for base_y in range(max(0, fy - 3), fy + 1):
                for start in range((fx if axis == "x" else fz) - 2,
                                   (fx if axis == "x" else fz) + 1):
                    x = start if axis == "x" else fx
                    z = fz if axis == "x" else start
                    width, height = 3, 4
                    perimeter = []
                    interior = []
                    for dx in range(width):
                        for dy in range(height):
                            px = x + dx if axis == "x" else x
                            pz = z + dx if axis == "z" else z
                            pos = (px, base_y + dy, pz)
                            if dx in (0, width - 1) or dy in (0, height - 1):
                                perimeter.append(pos)
                            else:
                                interior.append(pos)

                    if all(self.world.get_block(*pos) == frame_block
                           for pos in perimeter) and all(
                               self.world.get_block(*pos) is None
                               for pos in interior
                           ):
                        return {
                            "x": x,
                            "y": base_y,
                            "z": z,
                            "width": width,
                            "height": height,
                            "axis": axis,
                        }
        return None

    def _activate_targeted_portal(self):
        """Activates a matching frame with the next dimension's key (F)."""
        frame_pos, _ = self._raycast_block()
        if frame_pos is None:
            return
        portal = self._find_portal_frame(frame_pos)
        if portal is None:
            self.ui.show_message("Kein vollstaendiger Portalrahmen dieser Welt")
            return
        if any(all(active.get(key) == value for key, value in portal.items())
               for active in self.world.data.portals):
            self.ui.show_message("Dieses Portal ist bereits aktiviert")
            return

        target = DIMENSIONS[self.current_dimension].get("next_dimension")
        if target not in DIMENSIONS:
            self.ui.show_message("Der Dimensions-Riss ist noch nicht verfuegbar")
            return
        required_key = DIMENSIONS[target].get("portal_activator")
        if required_key and not self.inventory.has_item(required_key):
            self.ui.show_message(
                f"Zum Aktivieren wird {required_key.replace('_', ' ')} benoetigt"
            )
            return

        cells = []
        for offset in range(1, portal["width"] - 1):
            x = portal["x"] + offset if portal["axis"] == "x" else portal["x"]
            z = portal["z"] + offset if portal["axis"] == "z" else portal["z"]
            for y in range(portal["y"] + 1, portal["y"] + portal["height"] - 1):
                cells.append((x, y, z))
        if any(self.world.get_block(*cell) is not None for cell in cells):
            self.ui.show_message("Die Portalmitte muss frei sein")
            return

        if required_key:
            self.inventory.remove_item(required_key, 1)
        for cell in cells:
            self.world.place_block(*cell, "portal")
        portal["target"] = target
        self.world.data.portals.append(portal)
        self.ui.show_message(
            f"Portal nach {DIMENSIONS[target]['name']} aktiviert"
        )
        self.ui.refresh()

    def _check_portal_entry(self):
        """Transitions when the player walks through an active portal."""
        p = self.player.position
        for portal in self.world.data.portals:
            for offset in range(1, portal["width"] - 1):
                x = portal["x"] + offset if portal["axis"] == "x" else portal["x"]
                z = portal["z"] + offset if portal["axis"] == "z" else portal["z"]
                if portal["axis"] == "x":
                    close_to_plane = abs(p.z - z) <= 0.85
                else:
                    close_to_plane = abs(p.x - x) <= 0.85
                if not close_to_plane:
                    continue
                for y in range(portal["y"] + 1,
                               portal["y"] + portal["height"] - 1):
                    vertical_overlap = p.y < y + 1.5 and p.y + self.player.height > y - 0.5
                    if vertical_overlap:
                        if self._transition_dimension(portal.get("target")):
                            return True
        return False

    def _transition_dimension(self, target):
        """Switches dimensions while preserving their block data and positions."""
        if target not in DIMENSIONS:
            return False

        old_dimension = self.current_dimension
        old_position = tuple(self.player.position)
        self.dimension_snapshots[old_dimension] = self.world.data.get_save_data()
        self.dimension_positions[old_dimension] = old_position
        texture_library = self.world.texture_library

        for mob in self.mobs:
            destroy(mob)
        self.mobs.clear()
        self.world.unload_all_chunks()
        destroy(self.world.world_group)

        new_world = VoxelWorld(texture_library, dimension=target)
        snapshot = self.dimension_snapshots.get(target)
        if snapshot:
            new_world.data.load_save_data(snapshot)
            arrival = self.dimension_positions.get(target)
            if arrival is None:
                spawn = new_world.data.ensure_spawn_point()
                arrival = (spawn[0], spawn[1] + 1.8, spawn[2])
            new_world.ensure_chunks_around(arrival[0], arrival[2])
        else:
            spawn = new_world.generate_dimension()
            arrival = (spawn[0], spawn[1] + 1.8, spawn[2])

        self.world = new_world
        self.player.world = new_world
        self.player.position = arrival
        self.player.velocity_x = 0.0
        self.player.velocity_y = 0.0
        self.player.velocity_z = 0.0
        self.player.camera_pivot.rotation_x = 0
        self.player.rotation_y = 0
        self.current_dimension = target
        self.visited_dimensions.add(target)
        self.mob_spawn_timer = 0.0
        self._spawn_slime(self.player.x, self.player.z)
        self.ui.show_message(f"Willkommen in {DIMENSIONS[target]['name']}")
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
