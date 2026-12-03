"""Passive 3D-Mobs: Schleime und seltene Bosse ohne Angriffsverhalten."""

import math

from ursina import Entity, color, time

from utils.constants import MOB_PROPERTIES


class Slime3D(Entity):
    """Ein freundlich wirkender Schleim, der am Spawn ruhig auf der Stelle hüpft."""

    def __init__(self, position, parent):
        super().__init__(parent=parent, position=position, name="slime")
        self.mob_type = "slime"
        self.is_boss = False
        self.elapsed = 0.0
        self.health = 10
        self.max_health = self.health
        self.hit_flash = 0.0
        self.body_color = color.rgb(85, 220, 100)
        self.body = Entity(
            parent=self,
            model="sphere",
            position=(0, 0.45, 0),
            scale=(1.25, 0.9, 1.15),
            color=self.body_color,
            collider="box",
        )
        self.body.mob_owner = self
        for eye_x in (-0.22, 0.22):
            Entity(
                parent=self,
                model="sphere",
                position=(eye_x, 0.62, -0.52),
                scale=0.1,
                color=color.rgb(25, 35, 25),
            )

    def update(self):
        self.elapsed += time.dt
        self.hit_flash = max(0.0, self.hit_flash - time.dt)
        hop = max(0.0, math.sin(self.elapsed * 2.5)) * 0.12
        self.body.y = 0.45 + hop
        self.body.scale_y = 0.9 - hop * 0.25
        self.body.color = color.white if self.hit_flash else self.body_color

    def take_damage(self, amount):
        """Nimmt Schaden, greift aber nicht zurück an. True = besiegt."""
        self.health = max(0, self.health - max(0, int(amount)))
        self.hit_flash = 0.15
        return self.health == 0


class Boss3D(Entity):
    """Ein passiver Boss-Mob mit Werten aus MOB_PROPERTIES."""

    def __init__(self, mob_type, position, parent):
        properties = MOB_PROPERTIES[mob_type]
        super().__init__(parent=parent, position=position, name=mob_type)
        self.mob_type = mob_type
        self.properties = properties
        self.is_boss = True
        self.health = properties["health"]
        self.max_health = self.health
        self.hit_flash = 0.0
        rgb = properties.get("color", (150, 60, 60))
        self.body_color = color.rgb(*rgb[:3])
        sprite_width, sprite_height = properties.get("size", (32, 32))
        self.body_height = sprite_height / 24
        self.body = Entity(
            parent=self,
            model="cube",
            position=(0, self.body_height / 2, 0),
            scale=(sprite_width / 24, self.body_height, sprite_width / 24),
            color=self.body_color,
            collider="box",
        )
        self.body.mob_owner = self
        for eye_x in (-0.18, 0.18):
            Entity(
                parent=self,
                model="sphere",
                position=(eye_x, self.body_height * 0.7, -sprite_width / 48),
                scale=0.12,
                color=color.rgb(25, 25, 25),
            )

    def update(self):
        self.hit_flash = max(0.0, self.hit_flash - time.dt)
        self.body.color = color.white if self.hit_flash else self.body_color

    def take_damage(self, amount):
        """Nimmt Schaden, greift aber nicht zurück an. True = besiegt."""
        self.health = max(0, self.health - max(0, int(amount)))
        self.hit_flash = 0.15
        return self.health == 0
