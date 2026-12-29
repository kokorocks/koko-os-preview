"""Tiny spring used for everything that moves."""
import math


class Spring:
    def __init__(self, value=0.0, stiffness=520.0, ratio=0.92, eps=0.001):
        self.value = self.target = float(value)
        self.velocity = 0.0
        self.stiffness = stiffness
        self.damping = 2 * ratio * math.sqrt(stiffness)
        self.eps = eps

    def set(self, value, velocity=0.0):
        """Jump there: used while a finger is driving the value."""
        self.value = self.target = float(value)
        self.velocity = velocity

    @property
    def moving(self):
        return self.value != self.target or self.velocity != 0

    def step(self, dt):
        if not self.moving:
            return
        while dt > 0:
            h = min(dt, 1 / 240)
            force = self.stiffness * (self.target - self.value) - self.damping * self.velocity
            self.velocity += force * h
            self.value += self.velocity * h
            dt -= h
        if abs(self.target - self.value) < self.eps and abs(self.velocity) < self.eps * 20:
            self.set(self.target)
