"""Erster passiver 3D-Mob: ein Schleim ohne Angriffsverhalten."""

import math

from ursina import Entity, color, time


class Slime3D(Entity):
    """Ein freundlich wirkender Schleim, der am Spawn ruhig auf der Stelle hüpft."""

    def __init__(self, position, parent):
        super().__init__(parent=parent, position=position, name="slime")
        self.elapsed = 0.0
        self.body = Entity(
            parent=self,
            model="sphere",
            position=(0, 0.45, 0),
            scale=(1.25, 0.9, 1.15),
            color=color.rgb(85, 220, 100),
        )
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
        hop = max(0.0, math.sin(self.elapsed * 2.5)) * 0.12
        self.body.y = 0.45 + hop
        self.body.scale_y = 0.9 - hop * 0.25
