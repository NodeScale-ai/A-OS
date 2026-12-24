"""AOS: a tiny phone-style OS simulator. In Pydroid 3, open this file and press Play."""
import calendar
import glob
import hashlib
import shutil
import json
import math
import os
import random
import time
from datetime import datetime, timedelta, timezone

from kivy.app import App
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle, Triangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

# The real fingerprint check needs the AOS APK: it uses the Java helper in Biometric.java.
ACTIVITY = BIOMETRIC = None
if platform == "android":
    try:
        from jnius import autoclass

        BIOMETRIC = autoclass("org.aos.Biometric")
        ACTIVITY = autoclass("org.kivy.android.PythonActivity")
    except Exception:
        BIOMETRIC = None  # running inside another app, such as Pydroid

VERSION = "6.0"
WHITE = (1, 1, 1, 1)
BLACK = (0.04, 0.04, 0.05, 1)
BLUE = (0.0, 0.48, 1.0, 1)
GREY = (0.22, 0.22, 0.24, 1)
ORANGE = (1.0, 0.58, 0.0, 1)
GREEN = (0.2, 0.75, 0.35, 1)
RED = (0.95, 0.26, 0.22, 1)
PURPLE = (0.55, 0.35, 0.85, 1)
TEAL = (0.1, 0.65, 0.7, 1)
YELLOW = (0.96, 0.75, 0.15, 1)
SLATE = (0.45, 0.47, 0.52, 1)
GLASS = (1, 1, 1, 0.2)

THEMES = {
    False: {"bg": (0.95, 0.95, 0.97, 1), "card": WHITE, "text": (0.07, 0.07, 0.08, 1), "sub": (0.45, 0.45, 0.48, 1)},
    True: {"bg": BLACK, "card": (0.13, 0.13, 0.15, 1), "text": WHITE, "sub": (0.62, 0.62, 0.66, 1)},
}

APPS = (  # built-in apps: label, screen name, icon colour
    ("Phone", "phone", GREEN), ("Contacts", "contacts", TEAL),
    ("Reminders", "reminders", PURPLE), ("Calendar", "calendar", RED),
    ("Clock", "clock", (0.12, 0.12, 0.15, 1)), ("Calculator", "calc", ORANGE),
    ("Notes", "notes", YELLOW), ("Settings", "settings", SLATE),
    ("App Store", "store", BLUE), ("Messages", "messages", GREEN),
    ("Photos", "photos", (0.95, 0.4, 0.6, 1)), ("Weather", "weather", (0.25, 0.6, 0.95, 1)),
    ("Timer", "timer", ORANGE), ("World Clock", "world", (0.2, 0.3, 0.6, 1)),
    ("Tip Split", "tip", GREEN), ("Password", "password", GREY),
)
HOME_APPS = ("phone", "contacts", "messages", "calendar", "clock", "photos", "notes", "settings")

STORE = (  # apps you can install: label, screen name, icon colour, description
    ("Tic Tac Toe", "tictactoe", PURPLE, "Two player classic"),
    ("Dice", "dice", RED, "Roll a die"),
    ("Flashlight", "torch", GREY, "White screen light"),
    ("Paint", "paint", (0.95, 0.35, 0.55, 1), "Draw with a finger"),
    ("Memory", "memory", TEAL, "Find the pairs"),
    ("Guess", "guess", ORANGE, "Guess the number"),
    ("Counter", "counter", GREEN, "Tap to count"),
    ("Converter", "converter", BLUE, "km, kg and degrees"),
    ("Coin Flip", "coin", YELLOW, "Heads or tails"),
)
COLORS = {app[1]: app[2] for app in APPS + STORE}

WALLPAPERS = {
    "Dawn": ((255, 154, 120), (92, 70, 180)),
    "Ocean": ((60, 190, 200), (20, 40, 110)),
    "Forest": ((120, 190, 120), (15, 60, 55)),
    "Sunset": ((255, 190, 80), (150, 30, 90)),
    "Midnight": ((60, 55, 100), (8, 9, 20)),
}

DEFAULTS = {"notes": "", "contacts": [], "reminders": [], "installed": [], "messages": [],
            "owner": "", "wallpaper": "Dawn", "dark": False, "clock24": True,
            "wifi": True, "bluetooth": False, "airplane": False, "notify": True, "motion": True,
            "brightness": 1.0, "passcode": "", "lock_type": "", "finger": False, "custom": "",
            "data_on": False, "volume": 0.5, "mute": False, "auto": False, "boost": False}


def gradient(top, bottom):
    tex = Texture.create(size=(1, 64), colorfmt="rgb")
    pixels = bytes(int(b + (t - b) * row / 63) for row in range(64) for t, b in zip(top, bottom))
    tex.blit_buffer(pixels, colorfmt="rgb", bufferfmt="ubyte")
    tex.mag_filter = tex.min_filter = "linear"
    tex.wrap = "clamp_to_edge"
    return tex


def rounded(widget, color, radius):
    with widget.canvas.before:
        widget.fill = Color(*color)
        shape = RoundedRectangle(radius=[dp(radius)])

    def place(*_):
        shape.pos, shape.size = widget.pos, widget.size

    widget.bind(pos=place, size=place)


class RoundButton(ButtonBehavior, Label):
    def __init__(self, color, radius=18, **kw):
        super().__init__(**kw)
        rounded(self, color, radius)
        self.bind(state=lambda _, st: setattr(self, "opacity", 0.6 if st == "down" else 1))


def button(text, on_tap, color=GREY, size=18, radius=18):
    b = RoundButton(color, radius, text=text, font_size=sp(size))
    b.bind(on_release=lambda *_: on_tap())
    return b


class Icon(ButtonBehavior, Widget):
    """A rounded app icon with a simple drawing on it."""

    def __init__(self, kind, color, on_tap, **kw):
        super().__init__(size_hint=(None, None), size=(dp(64), dp(64)), **kw)
        self.kind, self.color = kind, color
        self.bind(pos=self.draw, size=self.draw, state=self.draw)
        self.bind(on_release=lambda *_: on_tap())

    def draw(self, *_):
        x, y, u = self.x, self.y, self.width / 64
        self.opacity = 0.6 if self.state == "down" else 1
        self.canvas.clear()
        with self.canvas:
            rgb = [c * 255 for c in self.color[:3]]
            light = tuple(int(c + (255 - c) * 0.35) for c in rgb)
            dark = tuple(int(c * 0.85) for c in rgb)
            for spread, alpha in ((3, 0.07), (2, 0.09), (1, 0.12)):  # soft shadow
                Color(0, 0, 0, alpha)
                RoundedRectangle(pos=(x - spread * u, y - (spread + 2) * u),
                                 size=(self.width + 2 * spread * u, self.height + 2 * spread * u),
                                 radius=[(16 + spread) * u])
            Color(1, 1, 1, 1)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[16 * u], texture=gradient(light, dark))
            Color(1, 1, 1, 0.13)  # glossy top half
            RoundedRectangle(pos=(x + 2 * u, y + 33 * u), size=(60 * u, 29 * u),
                             radius=[14 * u, 14 * u, 20 * u, 20 * u])
            Color(1, 1, 1, 0.35)
            Line(rounded_rectangle=(x + u, y + u, 62 * u, 62 * u, 15 * u), width=u * 0.7)
            Color(1, 1, 1, 1)
            self.art(x, y, u)

    def art(self, x, y, u):
        if True:
            if self.kind == "calc":
                for col in range(3):
                    for row in range(3):
                        Ellipse(pos=(x + (14 + col * 14) * u, y + (14 + row * 14) * u), size=(8 * u, 8 * u))
            elif self.kind == "notes":
                for row in (20, 31, 42):
                    Line(points=[x + 16 * u, y + row * u, x + 48 * u, y + row * u], width=2 * u)
            elif self.kind == "settings":  # gear
                for step in range(8):
                    angle = math.radians(step * 45)
                    Line(points=[x + (32 + 14 * math.cos(angle)) * u, y + (32 + 14 * math.sin(angle)) * u,
                                 x + (32 + 21 * math.cos(angle)) * u, y + (32 + 21 * math.sin(angle)) * u],
                         width=3.6 * u)
                Line(circle=(x + 32 * u, y + 32 * u, 13 * u), width=3.5 * u)
                Ellipse(pos=(x + 28 * u, y + 28 * u), size=(8 * u, 8 * u))
            elif self.kind == "phone":
                Line(points=[x + 21 * u, y + 47 * u, x + 19 * u, y + 35 * u, x + 35 * u, y + 19 * u,
                             x + 47 * u, y + 21 * u], width=4 * u, cap="round", joint="round")
            elif self.kind == "contacts":
                Ellipse(pos=(x + 24 * u, y + 34 * u), size=(16 * u, 16 * u))
                RoundedRectangle(pos=(x + 17 * u, y + 13 * u), size=(30 * u, 17 * u), radius=[9 * u])
            elif self.kind == "reminders":
                for row in (19, 32, 45):
                    Ellipse(pos=(x + 14 * u, y + (row - 4) * u), size=(8 * u, 8 * u))
                    Line(points=[x + 28 * u, y + row * u, x + 50 * u, y + row * u], width=1.5 * u)
            elif self.kind == "calendar":
                Line(rounded_rectangle=(x + 14 * u, y + 13 * u, 36 * u, 36 * u, 5 * u), width=1.5 * u)
                Line(points=[x + 14 * u, y + 39 * u, x + 50 * u, y + 39 * u], width=2 * u)
                for col in range(3):
                    for row in range(2):
                        Ellipse(pos=(x + (20 + col * 10) * u, y + (19 + row * 9) * u), size=(4 * u, 4 * u))
            elif self.kind == "clock":
                Line(circle=(x + 32 * u, y + 32 * u, 21 * u), width=2 * u)
                Line(points=[x + 32 * u, y + 46 * u, x + 32 * u, y + 32 * u, x + 43 * u, y + 27 * u], width=2 * u)
            elif self.kind == "store":
                RoundedRectangle(pos=(x + 16 * u, y + 13 * u), size=(32 * u, 29 * u), radius=[6 * u])
                Line(circle=(x + 32 * u, y + 42 * u, 9 * u, -90, 90), width=2.2 * u)
            elif self.kind == "messages":
                Ellipse(pos=(x + 12 * u, y + 18 * u), size=(40 * u, 33 * u))
                Triangle(points=[x + 18 * u, y + 28 * u, x + 14 * u, y + 13 * u, x + 32 * u, y + 20 * u])
            elif self.kind == "photos":
                Ellipse(pos=(x + 38 * u, y + 38 * u), size=(11 * u, 11 * u))
                Triangle(points=[x + 11 * u, y + 15 * u, x + 26 * u, y + 40 * u, x + 41 * u, y + 15 * u])
                Triangle(points=[x + 30 * u, y + 15 * u, x + 42 * u, y + 32 * u, x + 54 * u, y + 15 * u])
            elif self.kind == "weather":
                Color(1, 0.85, 0.25, 1)
                Ellipse(pos=(x + 32 * u, y + 30 * u), size=(22 * u, 22 * u))
                Color(1, 1, 1, 1)
                Ellipse(pos=(x + 10 * u, y + 15 * u), size=(20 * u, 20 * u))
                Ellipse(pos=(x + 20 * u, y + 18 * u), size=(24 * u, 24 * u))
                RoundedRectangle(pos=(x + 16 * u, y + 15 * u), size=(32 * u, 14 * u), radius=[7 * u])
            elif self.kind == "tictactoe":
                for offset in (25, 39):
                    Line(points=[x + offset * u, y + 13 * u, x + offset * u, y + 51 * u], width=1.8 * u)
                    Line(points=[x + 13 * u, y + offset * u, x + 51 * u, y + offset * u], width=1.8 * u)
            elif self.kind == "dice":
                Line(rounded_rectangle=(x + 14 * u, y + 14 * u, 36 * u, 36 * u, 8 * u), width=2 * u)
                for px, py in ((23, 23), (32, 32), (41, 41)):
                    Ellipse(pos=(x + (px - 3) * u, y + (py - 3) * u), size=(6 * u, 6 * u))
            elif self.kind == "torch":
                Triangle(points=[x + 19 * u, y + 50 * u, x + 45 * u, y + 50 * u, x + 32 * u, y + 30 * u])
                RoundedRectangle(pos=(x + 26 * u, y + 13 * u), size=(12 * u, 26 * u), radius=[4 * u])
            elif self.kind == "paint":
                Line(points=[x + 18 * u, y + 18 * u, x + 44 * u, y + 44 * u], width=5 * u, cap="round")
                Ellipse(pos=(x + 11 * u, y + 11 * u), size=(13 * u, 13 * u))
            elif self.kind == "memory":
                RoundedRectangle(pos=(x + 13 * u, y + 20 * u), size=(17 * u, 26 * u), radius=[4 * u])
                Line(rounded_rectangle=(x + 35 * u, y + 20 * u, 16 * u, 26 * u, 4 * u), width=1.8 * u)
            elif self.kind == "guess":
                Line(points=[x + 23 * u, y + 41 * u, x + 26 * u, y + 48 * u, x + 38 * u, y + 48 * u, x + 42 * u,
                             y + 40 * u, x + 32 * u, y + 30 * u, x + 32 * u, y + 25 * u], width=3 * u, cap="round")
                Ellipse(pos=(x + 28 * u, y + 11 * u), size=(8 * u, 8 * u))
            elif self.kind == "counter":
                Line(points=[x + 32 * u, y + 17 * u, x + 32 * u, y + 47 * u], width=4 * u, cap="round")
                Line(points=[x + 17 * u, y + 32 * u, x + 47 * u, y + 32 * u], width=4 * u, cap="round")
            elif self.kind == "converter":
                Line(points=[x + 14 * u, y + 40 * u, x + 48 * u, y + 40 * u], width=2.5 * u)
                Triangle(points=[x + 42 * u, y + 49 * u, x + 53 * u, y + 40 * u, x + 42 * u, y + 31 * u])
                Line(points=[x + 16 * u, y + 23 * u, x + 50 * u, y + 23 * u], width=2.5 * u)
                Triangle(points=[x + 22 * u, y + 32 * u, x + 11 * u, y + 23 * u, x + 22 * u, y + 14 * u])
            elif self.kind == "coin":
                Line(circle=(x + 32 * u, y + 32 * u, 20 * u), width=2.5 * u)
                Line(circle=(x + 32 * u, y + 32 * u, 11 * u), width=1.5 * u)
            elif self.kind == "network":  # signal arcs
                for radius in (11, 20, 29):
                    Line(circle=(x + 32 * u, y + 17 * u, radius * u, -45, 45), width=3 * u, cap="round")
                Ellipse(pos=(x + 28 * u, y + 13 * u), size=(8 * u, 8 * u))
            elif self.kind == "bell":
                Ellipse(pos=(x + 19 * u, y + 27 * u), size=(26 * u, 26 * u))
                Triangle(points=[x + 12 * u, y + 21 * u, x + 32 * u, y + 47 * u, x + 52 * u, y + 21 * u])
                Ellipse(pos=(x + 27 * u, y + 11 * u), size=(10 * u, 10 * u))
            elif self.kind == "sun":
                Ellipse(pos=(x + 23 * u, y + 23 * u), size=(18 * u, 18 * u))
                for step in range(8):
                    angle = math.radians(step * 45)
                    Line(points=[x + (32 + 15 * math.cos(angle)) * u, y + (32 + 15 * math.sin(angle)) * u,
                                 x + (32 + 22 * math.cos(angle)) * u, y + (32 + 22 * math.sin(angle)) * u],
                         width=2.5 * u, cap="round")
            elif self.kind == "disk":
                for row in (17, 29, 41):
                    RoundedRectangle(pos=(x + 14 * u, y + row * u), size=(36 * u, 9 * u), radius=[3 * u])
            elif self.kind == "about":
                Ellipse(pos=(x + 27 * u, y + 41 * u), size=(10 * u, 10 * u))
                RoundedRectangle(pos=(x + 28 * u, y + 13 * u), size=(8 * u, 23 * u), radius=[4 * u])
            elif self.kind == "bt":
                Line(points=[x + 21 * u, y + 22 * u, x + 42 * u, y + 41 * u, x + 32 * u, y + 51 * u, x + 32 * u,
                             y + 13 * u, x + 42 * u, y + 23 * u, x + 21 * u, y + 42 * u], width=2.3 * u)
            elif self.kind == "plane":
                Line(points=[x + 32 * u, y + 14 * u, x + 32 * u, y + 49 * u], width=4 * u, cap="round")
                Triangle(points=[x + 32 * u, y + 41 * u, x + 10 * u, y + 25 * u, x + 54 * u, y + 25 * u])
                Triangle(points=[x + 32 * u, y + 23 * u, x + 22 * u, y + 13 * u, x + 42 * u, y + 13 * u])
            elif self.kind == "data":
                Line(points=[x + 24 * u, y + 46 * u, x + 24 * u, y + 17 * u], width=3 * u)
                Triangle(points=[x + 15 * u, y + 25 * u, x + 24 * u, y + 13 * u, x + 26 * u, y + 25 * u])
                Line(points=[x + 40 * u, y + 18 * u, x + 40 * u, y + 47 * u], width=3 * u)
                Triangle(points=[x + 38 * u, y + 39 * u, x + 40 * u, y + 51 * u, x + 49 * u, y + 39 * u])
            elif self.kind == "shot":
                Line(rounded_rectangle=(x + 13 * u, y + 17 * u, 38 * u, 30 * u, 5 * u), width=2.2 * u)
                Line(circle=(x + 32 * u, y + 32 * u, 8 * u), width=2.2 * u)
            elif self.kind == "boost":
                for row in (18, 32):
                    Line(points=[x + 19 * u, y + row * u, x + 32 * u, y + (row + 12) * u,
                                 x + 45 * u, y + row * u], width=3.6 * u)
            elif self.kind == "timer":
                Line(circle=(x + 32 * u, y + 29 * u, 18 * u), width=2.5 * u)
                Line(points=[x + 32 * u, y + 29 * u, x + 32 * u, y + 41 * u], width=2.5 * u)
                Line(points=[x + 25 * u, y + 53 * u, x + 39 * u, y + 53 * u], width=3 * u)
            elif self.kind == "world":
                Line(circle=(x + 32 * u, y + 32 * u, 20 * u), width=2 * u)
                Line(ellipse=(x + 23 * u, y + 12 * u, 18 * u, 40 * u), width=1.5 * u)
                Line(points=[x + 12 * u, y + 32 * u, x + 52 * u, y + 32 * u], width=1.5 * u)
            elif self.kind == "tip":
                Line(circle=(x + 23 * u, y + 41 * u, 6 * u), width=2.5 * u)
                Line(circle=(x + 41 * u, y + 23 * u, 6 * u), width=2.5 * u)
                Line(points=[x + 19 * u, y + 17 * u, x + 45 * u, y + 47 * u], width=3 * u)
            elif self.kind == "password":
                Line(circle=(x + 23 * u, y + 32 * u, 10 * u), width=3 * u)
                Line(points=[x + 33 * u, y + 32 * u, x + 53 * u, y + 32 * u], width=3 * u)
                Line(points=[x + 47 * u, y + 32 * u, x + 47 * u, y + 22 * u], width=3 * u)
            else:  # lock
                Line(circle=(x + 32 * u, y + 37 * u, 9 * u, -90, 90), width=2.5 * u)
                RoundedRectangle(pos=(x + 18 * u, y + 15 * u), size=(28 * u, 22 * u), radius=[5 * u])


def app_icon(label, kind, color, on_tap):
    box = BoxLayout(orientation="vertical", size_hint=(None, None), size=(dp(72), dp(88)), spacing=dp(4))
    box.add_widget(Icon(kind, color, on_tap, pos_hint={"center_x": 0.5}))
    box.add_widget(Label(text=label, font_size=sp(13)))
    return box


def text_label(text, size=17, color=WHITE, height=None, align="center", bold=False):
    label = Label(text=text, font_size=sp(size), color=color, halign=align, valign="middle", bold=bold)
    label.bind(size=label.setter("text_size"))
    if height:
        label.size_hint_y, label.height = None, dp(height)
    return label


def pill(text, on_tap, color=BLUE, height=56, text_color=WHITE, size=18):
    b = button(text, on_tap, color, size, 20)
    b.color = text_color
    b.size_hint_y, b.height = None, dp(height)
    return b


def card(color, height=60, radius=16, **kw):
    box = BoxLayout(size_hint_y=None, height=dp(height), padding=(dp(14), dp(8)), spacing=dp(10), **kw)
    rounded(box, color, radius)
    return box


def column(spacing=12):
    return BoxLayout(orientation="vertical", spacing=dp(spacing))


def stack():
    """A vertical list that grows with its content, ready to put in a ScrollView."""
    grid = GridLayout(cols=1, spacing=dp(8), size_hint_y=None)
    grid.bind(minimum_height=grid.setter("height"))
    return grid


def scrolled(widget):
    view = ScrollView()
    view.add_widget(widget)
    return view


def field(hint, multiline=False, text="", bg=WHITE, fg=(0.07, 0.07, 0.08, 1)):
    box = TextInput(hint_text=hint, text=text, multiline=multiline, font_size=sp(18), padding=dp(14),
                    background_normal="", background_active="", background_color=bg, foreground_color=fg)
    if not multiline:
        box.size_hint_y, box.height = None, dp(52)
    return box


def background(widget, color=None, texture=None):
    with widget.canvas.before:
        Color(*(color or WHITE))
        shape = Rectangle(texture=texture)
    widget.bind(pos=lambda w, v: setattr(shape, "pos", v), size=lambda w, v: setattr(shape, "size", v))


class Toggle(ButtonBehavior, Widget):
    def __init__(self, on, on_change, **kw):
        super().__init__(size_hint=(None, None), size=(dp(52), dp(30)), pos_hint={"center_y": 0.5}, **kw)
        self.on = on
        self.bind(pos=self.draw, size=self.draw)
        self.bind(on_release=lambda *_: self.flip(on_change))

    def flip(self, on_change):
        self.on = not self.on
        self.draw()
        on_change(self.on)

    def draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*(GREEN if self.on else (0.55, 0.55, 0.58, 0.6)))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[self.height / 2])
            Color(1, 1, 1, 1)
            knob = self.height - dp(4)
            left = self.right - knob - dp(2) if self.on else self.x + dp(2)
            Ellipse(pos=(left, self.y + dp(2)), size=(knob, knob))


class RoundKey(Icon):
    """A round control panel button: blue when on, see-through grey when off."""

    def draw(self, *_):
        u = self.width / 64
        self.opacity = 0.6 if self.state == "down" else 1
        self.canvas.clear()
        with self.canvas:
            Color(*((0.25, 0.53, 1, 1) if self.color else (1, 1, 1, 0.16)))
            Ellipse(pos=self.pos, size=self.size)
            Color(1, 1, 1, 1)
            self.art(self.x, self.y, u)


class Level(Widget):
    """A tall slider, as used for brightness and volume."""

    def __init__(self, value, on_change, symbol, **kw):
        super().__init__(**kw)
        self.value, self.on_change = value, on_change
        self.mark = Label(text=symbol, font_size=sp(12), color=(0.5, 0.5, 0.55, 1))
        self.add_widget(self.mark)
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(1, 1, 1, 0.16)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(24)])
            Color(1, 1, 1, 0.95)
            RoundedRectangle(pos=self.pos, size=(self.width, max(self.height * self.value, dp(14))),
                             radius=[dp(6), dp(6), dp(24), dp(24)])
        self.mark.size, self.mark.pos = (self.width, dp(40)), self.pos

    def slide(self, touch):
        self.value = min(max((touch.y - self.y) / self.height, 0), 1)
        self.draw()
        self.on_change(self.value)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self.slide(touch)
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            self.slide(touch)
            return True
        return False

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            self.on_change(self.value, True)
            return True
        return False


LOCK_NAMES = {"": "None", "pin4": "4-digit PIN", "pin6": "6-digit PIN", "password": "Password",
              "pattern": "Pattern"}


def secret_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


class PatternPad(Widget):
    """Join at least four dots. Calls done() with the order, for example "01258"."""

    def __init__(self, done, color=WHITE, **kw):
        super().__init__(**kw)
        self.done, self.color, self.path, self.finger = done, color, [], None
        self.bind(pos=self.draw, size=self.draw)

    def dots(self):
        gap = min(self.width, self.height) / 3
        left, top = self.center_x - gap, self.center_y + gap
        return [(left + gap * (i % 3), top - gap * (i // 3)) for i in range(9)]

    def draw(self, *_):
        dots = self.dots()
        self.canvas.clear()
        with self.canvas:
            Color(0.25, 0.53, 1, 0.9)
            points = [v for i in self.path for v in dots[i]]
            if self.finger:
                points += self.finger
            if len(points) >= 4:
                Line(points=points, width=dp(3), cap="round", joint="round")
            for i, (x, y) in enumerate(dots):
                radius = dp(14) if i in self.path else dp(9)
                Color(*((0.25, 0.53, 1, 1) if i in self.path else self.color))
                Ellipse(pos=(x - radius, y - radius), size=(2 * radius, 2 * radius))

    def reach(self, touch):
        for i, (x, y) in enumerate(self.dots()):
            if i not in self.path and (touch.x - x) ** 2 + (touch.y - y) ** 2 < dp(30) ** 2:
                self.path.append(i)
        self.finger = [touch.x, touch.y]
        self.draw()

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self.path = []
        self.reach(touch)
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            self.reach(touch)
            return True
        return False

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        code, self.path, self.finger = "".join(map(str, self.path)), [], None
        self.draw()
        if code:
            self.done(code)
        return True


class Fingerprint(Widget):
    """A fingerprint button. Tapping it opens Android's real fingerprint check."""

    def __init__(self, ask, **kw):
        super().__init__(size_hint=(None, None), size=(dp(84), dp(84)), pos_hint={"center_x": 0.5}, **kw)
        self.ask = ask
        self.bind(pos=self.draw, size=self.draw)

    def draw(self, *_):
        cx, cy = self.center
        self.canvas.clear()
        with self.canvas:
            Color(1, 1, 1, 0.18)
            Ellipse(pos=self.pos, size=self.size)
            Color(0.55, 0.85, 1, 1)
            for i, (start, end) in enumerate(((-40, 70), (-110, 100), (-125, 130), (-140, 120), (-100, 140))):
                Line(circle=(cx, cy - dp(3), dp(7 + i * 6), start, end), width=dp(1.4), cap="round")

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        self.ask()
        return True


def picture(widget, path):
    """Fill a widget with an image, cropping the edges so it isn't stretched."""
    texture = CoreImage(path).texture
    with widget.canvas.before:
        Color(1, 1, 1, 1)
        shape = Rectangle(texture=texture)
    base = list(texture.tex_coords)

    def place(*_):
        shape.pos, shape.size = widget.pos, widget.size
        if not widget.width or not widget.height:
            return
        ratio = (widget.width / widget.height) / (texture.width / texture.height)
        keep_x, keep_y = min(ratio, 1), min(1 / ratio, 1)
        u0, v0, u1, v2 = base[0], base[1], base[2], base[5]
        du, dv = (u1 - u0) * (1 - keep_x) / 2, (v2 - v0) * (1 - keep_y) / 2
        shape.tex_coords = (u0 + du, v0 + dv, u1 - du, v0 + dv, u1 - du, v2 - dv, u0 + du, v2 - dv)

    widget.bind(pos=place, size=place)
    place()


class SwipeScreen(Screen):
    """A screen that runs an action when you swipe up or down on it."""

    def __init__(self, on_up=None, on_down=None, **kw):
        super().__init__(**kw)
        self.on_up, self.on_down = on_up, on_down

    def on_touch_up(self, touch):
        moved = touch.y - touch.oy
        if self.manager and self.manager.current == self.name and not touch.grab_list:
            action = self.on_up if moved > dp(90) else self.on_down if moved < -dp(90) else None
            if action:
                super().on_touch_up(touch)
                action()
                return True
        return super().on_touch_up(touch)


class LockScreen(Screen):
    def __init__(self, os_app, **kw):
        super().__init__(**kw)
        self.os_app = os_app
        box = BoxLayout(orientation="vertical", padding=(dp(24), dp(70), dp(24), dp(40)))
        self.date = text_label("", 20, height=32)
        self.clock = text_label("", 88, height=120)
        owner = os_app.data["owner"]
        box.add_widget(self.date)
        box.add_widget(self.clock)
        box.add_widget(text_label(f"Hello, {owner}" if owner else "AOS", 18, height=32))
        box.add_widget(Widget())
        box.add_widget(text_label("Swipe up to unlock", 15, height=30))
        self.add_widget(box)
        self.tick()

    def tick(self, *_):
        now = datetime.now()
        self.clock.text = self.os_app.time_text(now)
        self.date.text = now.strftime("%A, %d %B")

    def on_touch_up(self, touch):
        if self.manager and self.manager.current == self.name and touch.y - touch.oy > dp(100):
            self.os_app.go("passcode" if self.os_app.data["lock_type"] else "home", "up")
            return True
        return super().on_touch_up(touch)


class Canvas2D(Widget):
    """The drawing area of the Paint app."""
    ink = BLACK

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        with self.canvas:
            Color(*self.ink)
            touch.ud["stroke"] = Line(points=[*touch.pos], width=dp(3), cap="round", joint="round")
        return True

    def on_touch_move(self, touch):
        if "stroke" in touch.ud and self.collide_point(*touch.pos):
            touch.ud["stroke"].points += [*touch.pos]
        return super().on_touch_move(touch)


class AOS(App):
    def build(self):
        self.title = "AOS"
        if not os.path.exists("/system/bin"):  # computer only; phones use the full screen
            Window.size = (360, 740)
        self.data = self.load()
        self.sm = ScreenManager(transition=SlideTransition(duration=0.25))
        self.ticker = None
        self.build_screens("lock")
        Window.bind(on_keyboard=self.on_back)
        with Window.canvas.after:  # dims everything for the brightness setting
            self.shade = Color(0, 0, 0, 0)
            cover = Rectangle(size=Window.size)
        Window.bind(size=lambda _, size: setattr(cover, "size", size))
        self.apply_display()
        Clock.schedule_interval(self.tick, 1)
        return self.sm

    # ---------- system ----------
    def build_screens(self, current):
        """Create every screen. Called again when a setting changes the look."""
        if self.ticker:
            self.ticker.cancel()
        for job in getattr(self, "jobs", []):
            job.cancel()
        self.jobs = []
        self.sm.clear_widgets()
        self.t = THEMES[self.data["dark"]]
        self.lock = LockScreen(self, name="lock")
        self.wallpaper(self.lock)
        self.sm.add_widget(self.lock)
        self.sm.add_widget(self.home())
        self.sm.add_widget(self.drawer())
        self.sm.add_widget(SwipeScreen(name="control", on_up=lambda: self.go("home", "up")))
        self.fill_apps()
        for label, name, *_ in APPS + STORE:
            self.sm.add_widget(self.app_screen(name, label))
        self.sm.add_widget(self.passcode_screen())
        for name, title, *_ in self.PAGES:
            self.sm.add_widget(self.settings_page(name, title))
        self.sm.current = current

    def app_screen(self, name, title):
        looks = {  # apps with their own colours; the rest follow light or dark mode
            "calc": (BLACK, WHITE), "clock": (BLACK, WHITE), "phone": ((0.07, 0.09, 0.11, 1), WHITE),
            "notes": ((0.99, 0.96, 0.82, 1), (0.25, 0.2, 0.05, 1)), "torch": (BLACK, WHITE),
            "weather": (None, WHITE), "dice": ((0.55, 0.08, 0.1, 1), WHITE),
            "tictactoe": ((0.16, 0.1, 0.32, 1), WHITE), "memory": ((0.02, 0.25, 0.28, 1), WHITE),
            "coin": ((0.12, 0.1, 0.05, 1), WHITE), "guess": ((0.35, 0.16, 0.02, 1), WHITE),
        }
        bg, fg = looks.get(name, (self.t["bg"], self.t["text"]))
        screen = Screen(name=name)
        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        if bg:
            background(root, bg)
        else:
            background(root, texture=gradient((80, 170, 245), (30, 80, 180)))
        back = button("\u2039 Home", lambda: self.go("home", "right"), (0.5, 0.5, 0.55, 0.25), 16, 17)
        back.size_hint, back.size, back.color = (None, None), (dp(92), dp(36)), fg
        root.add_widget(back)
        root.add_widget(text_label(title, 32, fg, 48, "left", True))
        root.add_widget(getattr(self, name)())
        screen.add_widget(root)
        return screen

    def wallpaper(self, screen):
        if self.data["custom"] and os.path.isfile(self.data["custom"]):
            try:
                picture(screen, self.data["custom"])
                return
            except Exception:
                pass  # a broken image falls back to the built-in wallpaper
        background(screen, texture=gradient(*WALLPAPERS[self.data["wallpaper"]]))

    def apply_display(self):
        if hasattr(self, "shade"):
            self.shade.a = (1 - self.data["brightness"]) * 0.8
        self.sm.transition.duration = 0.25 if self.data["motion"] else 0

    def go(self, name, direction="left"):
        self.sm.transition.direction = direction
        if name == "control":
            self.fill_control()
        if name == "passcode":
            self.fill_passcode()
        if name == "photos":
            self.fill_photos()
        self.sm.current = name

    def on_back(self, window, key, *_):
        if key == 27 and self.sm.current not in ("home", "lock", "passcode"):  # Android back button
            self.go("settings" if self.sm.current.startswith("set_") else "home", "right")
            return True
        return False

    def time_text(self, now):
        return now.strftime("%H:%M") if self.data["clock24"] else now.strftime("%I:%M").lstrip("0")

    def tick(self, *_):
        now = datetime.now()
        self.lock.tick()
        self.status.text = self.status_text(now)

    def status_text(self, now):
        if self.data["airplane"]:
            extra = "Airplane"
        else:
            extra = "  ".join(n for n, key in (("Wi-Fi", "wifi"), ("BT", "bluetooth")) if self.data[key])
        return f"{self.time_text(now)}    {extra}".strip()

    def load(self):
        data = json.loads(json.dumps(DEFAULTS))  # fresh copy
        old = os.path.join(os.path.dirname(self.user_data_dir), "novaos", "data.json")
        for path in (old, self.data_file()):  # the newer file wins
            try:
                with open(path, encoding="utf-8") as f:
                    data.update(json.load(f))
            except (OSError, ValueError):
                pass
        if len(data["passcode"]) == 4:
            data.update(lock_type="pin4", passcode=secret_hash(data["passcode"]))
        return data

    def data_file(self):
        return os.path.join(self.user_data_dir, "data.json")

    def save(self, key, value):
        self.data[key] = value
        with open(self.data_file(), "w", encoding="utf-8") as f:
            json.dump(self.data, f)

    # ---------- home ----------
    def home(self):
        screen = SwipeScreen(name="home", on_up=lambda: self.go("drawer", "up"),
                             on_down=lambda: self.go("control", "down"))
        self.wallpaper(screen)
        root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(14))
        self.status = text_label(self.status_text(datetime.now()), 15, height=22, bold=True)
        root.add_widget(self.status)
        hint = button("Controls", lambda: self.go("control", "down"), GLASS, 13, 14)
        hint.size_hint, hint.size, hint.pos_hint = (None, None), (dp(100), dp(28)), {"center_x": 0.5}
        root.add_widget(hint)
        self.grid = GridLayout(cols=4, size_hint_y=None, col_default_width=dp(72), col_force_default=True)
        self.grid.bind(minimum_height=self.grid.setter("height"),
                       width=lambda g, w: setattr(g, "spacing", (max((w - 4 * dp(72)) / 3, 0), dp(14))))
        root.add_widget(self.grid)
        root.add_widget(Widget())
        root.add_widget(pill("All apps  (swipe up)", lambda: self.go("drawer", "up"), GLASS, 38, size=14))
        dock = BoxLayout(size_hint_y=None, height=dp(92), padding=dp(14))
        rounded(dock, (1, 1, 1, 0.22), 30)
        dock.bind(width=lambda d, w: setattr(d, "spacing", (w - dp(28) - 4 * dp(64)) / 3))
        for name in ("phone", "messages", "store"):
            dock.add_widget(Icon(name, COLORS[name], lambda n=name: self.go(n)))
        dock.add_widget(Icon("lock", BLUE, lambda: self.go("lock", "down")))
        root.add_widget(dock)
        screen.add_widget(root)
        return screen

    def installed_apps(self):
        return [app[:3] for app in STORE if app[1] in self.data["installed"]]

    def fill_apps(self, query=""):
        """Put icons on the home screen and in the app drawer."""
        favourites = [app for app in APPS if app[1] in HOME_APPS]
        everything = sorted(list(APPS) + self.installed_apps())
        found = [app for app in everything if query.lower() in app[0].lower()]
        for grid, apps in ((self.grid, favourites + self.installed_apps()[:4]), (self.all_grid, found)):
            grid.clear_widgets()
            for label, name, color in apps:
                grid.add_widget(app_icon(label, name, color, lambda n=name: self.go(n)))

    def fill_home(self):
        self.fill_apps()

    def drawer(self):
        screen = Screen(name="drawer")
        self.wallpaper(screen)
        root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(14))
        background(root, (0, 0, 0, 0.35))
        close = button("Close", lambda: self.go("home", "down"), GLASS, 14, 16)
        close.size_hint, close.size, close.pos_hint = (None, None), (dp(100), dp(32)), {"center_x": 0.5}
        search = field("Search apps", bg=(1, 1, 1, 0.92))
        self.all_grid = GridLayout(cols=4, size_hint_y=None, col_default_width=dp(72), col_force_default=True)
        self.all_grid.bind(minimum_height=self.all_grid.setter("height"),
                           width=lambda g, w: setattr(g, "spacing", (max((w - 4 * dp(72)) / 3, 0), dp(14))))
        search.bind(text=lambda _, value: self.fill_apps(value))
        for w in (close, search, scrolled(self.all_grid)):
            root.add_widget(w)
        screen.add_widget(root)
        return screen

    # ---------- control panel ----------
    def fill_control(self):
        screen = self.sm.get_screen("control")
        screen.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=(dp(20), dp(24)), spacing=dp(16))
        background(root, (0.08, 0.08, 0.09, 1))
        now = datetime.now()
        root.add_widget(text_label(f"{self.time_text(now)}   {now.strftime('%a, %d %b')}", 30,
                                   height=48, align="left"))

        def flip(key):
            self.save(key, not self.data[key])
            self.tick()
            self.fill_control()

        top = BoxLayout(size_hint_y=None, height=dp(190), spacing=dp(14))
        cards = column(14)
        cards.size_hint_x = 2
        for label, key in (("Wi-Fi", "wifi"), ("Mobile data", "data_on")):
            on = self.data[key] and not self.data["airplane"]
            cards.add_widget(button(f"{label}\n{'On' if on else 'Off'}", lambda k=key: flip(k),
                                    (0.25, 0.53, 1, 1) if on else (1, 1, 1, 0.16), 16, 24))

        def brightness(value, done=False):
            self.data["brightness"] = 0.3 + 0.7 * value
            self.apply_display()
            if done:
                self.save("brightness", self.data["brightness"])

        def volume(value, done=False):
            self.data["volume"] = value
            if done:
                self.save("volume", value)

        top.add_widget(cards)
        top.add_widget(Level((self.data["brightness"] - 0.3) / 0.7, brightness, "Light"))
        top.add_widget(Level(0 if self.data["mute"] else self.data["volume"], volume, "Sound"))
        root.add_widget(top)

        keys = GridLayout(cols=4, size_hint_y=None, height=dp(190), spacing=(0, dp(12)))

        def add(label, kind, on, action):
            box = column(4)
            key = RoundKey(kind, on, action, pos_hint={"center_x": 0.5})
            key.size = (dp(62), dp(62))
            box.add_widget(key)
            box.add_widget(text_label(label, 12, height=18))
            keys.add_widget(box)

        add("Bluetooth", "bt", self.data["bluetooth"], lambda: flip("bluetooth"))
        add("Torch", "torch", False, lambda: self.go("torch", "up") if "torch" in self.data["installed"]
            else self.go("store", "up"))
        add("Auto light", "sun", self.data["auto"], lambda: flip("auto"))
        add("Mute", "bell", self.data["mute"], lambda: flip("mute"))
        add("Screenshot", "shot", False, self.screenshot)
        add("Aeroplane", "plane", self.data["airplane"], lambda: flip("airplane"))
        add("Boost", "boost", self.data["boost"], lambda: flip("boost"))
        add("Lock", "lock", False, lambda: self.go("lock", "down"))
        root.add_widget(keys)
        root.add_widget(text_label("Practice panel: it doesn't change your real phone", 12,
                                   (0.6, 0.6, 0.65, 1), 24))
        root.add_widget(Widget())
        root.add_widget(pill("Close", lambda: self.go("home", "up"), (1, 1, 1, 0.16), 48))
        screen.add_widget(root)

    def screenshot(self):
        """Close the panel, then save a picture of AOS. It shows up in Photos."""
        self.go("home", "up")
        Clock.schedule_once(lambda _: Window.screenshot(name=os.path.join(self.user_data_dir, "shot.png")), 0.6)

    # ---------- built-in apps ----------
    def phone(self):
        box = column(10)
        number = text_label("", 38, height=70)
        status = text_label("Demo only: no real calls", 14, (0.6, 0.65, 0.7, 1), 24)
        keys = GridLayout(cols=3, spacing=dp(14), padding=(dp(20), 0))

        def press(key):
            number.text = (number.text + key)[:15]

        def call():
            status.text = f"Pretending to call {number.text}" if number.text else "Enter a number"

        def erase():
            number.text = number.text[:-1]

        for k in "123456789*0#":
            keys.add_widget(button(k, lambda k=k: press(k), (1, 1, 1, 0.14), 30, 40))
        actions = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(12))
        actions.add_widget(button("Call", call, GREEN, 20, 30))
        actions.add_widget(button("Delete", erase, GREY, 20, 30))
        for w in (number, status, keys, actions):
            box.add_widget(w)
        return box

    def list_app(self, key, hint, row_maker):
        box = column(10)
        row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        entry = field(hint, bg=self.t["card"], fg=self.t["text"])
        items = stack()

        def refresh():
            items.clear_widgets()
            for i, value in enumerate(self.data[key]):
                line = card(self.t["card"])
                row_maker(line, value)
                delete = button("X", lambda i=i: remove(i), RED, 14, 16)
                delete.size_hint, delete.size = (None, None), (dp(34), dp(34))
                delete.pos_hint = {"center_y": 0.5}
                line.add_widget(delete)
                items.add_widget(line)

        def add():
            if entry.text.strip():
                self.save(key, self.data[key] + [entry.text.strip()])
                entry.text = ""
                refresh()

        def remove(index):
            self.save(key, [v for i, v in enumerate(self.data[key]) if i != index])
            refresh()

        add_button = button("Add", add, COLORS[key], 16, 18)
        add_button.size_hint_x, add_button.width = None, dp(72)
        row.add_widget(entry)
        row.add_widget(add_button)
        box.add_widget(row)
        box.add_widget(scrolled(items))
        refresh()
        return box

    def contacts(self):
        def row(line, value):
            avatar = Label(text=value[0].upper(), font_size=sp(20), size_hint=(None, None),
                           size=(dp(42), dp(42)), pos_hint={"center_y": 0.5})
            rounded(avatar, TEAL, 21)
            line.add_widget(avatar)
            line.add_widget(text_label(value, 17, self.t["text"], align="left"))
        return self.list_app("contacts", "Name and number", row)

    def reminders(self):
        def row(line, value):
            check = button("", lambda: None, (0.5, 0.5, 0.55, 0.35), 14, 14)
            check.size_hint, check.size, check.pos_hint = (None, None), (dp(28), dp(28)), {"center_y": 0.5}
            label = text_label(value, 17, self.t["text"], align="left")

            def toggle(*_):
                done = check.text != "\u2022"
                check.text = "\u2022" if done else ""
                label.color = self.t["sub"] if done else self.t["text"]

            check.bind(on_release=toggle)
            line.add_widget(check)
            line.add_widget(label)
        return self.list_app("reminders", "New reminder", row)

    def calendar(self):
        box = column(10)
        today = datetime.now()
        sheet = BoxLayout(orientation="vertical", padding=dp(10), size_hint_y=None, height=dp(380))
        rounded(sheet, self.t["card"], 22)
        grid = GridLayout(cols=7, spacing=dp(4))
        for name in ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"):
            grid.add_widget(Label(text=name, bold=True, color=self.t["sub"]))
        for week in calendar.monthcalendar(today.year, today.month):
            for day in week:
                cell = Label(text=str(day) if day else "", color=WHITE if day == today.day else self.t["text"])
                if day == today.day:
                    rounded(cell, RED, 14)
                grid.add_widget(cell)
        sheet.add_widget(text_label(today.strftime("%B %Y"), 22, RED, 48, "left", True))
        sheet.add_widget(grid)
        box.add_widget(sheet)
        box.add_widget(Widget())
        return box

    def clock(self):
        box = column(14)
        display = text_label("00:00.0", 72)
        state = {"total": 0.0, "started": None}

        def elapsed():
            running = time.monotonic() - state["started"] if state["started"] else 0
            return state["total"] + running

        def show(*_):
            minutes, seconds = divmod(int(elapsed() * 10) / 10, 60)
            display.text = f"{int(minutes):02d}:{seconds:04.1f}"

        def toggle():
            if state["started"]:
                state["total"], state["started"] = elapsed(), None
            else:
                state["started"] = time.monotonic()
            start.text = "Stop" if state["started"] else "Start"

        def reset():
            state["total"], state["started"] = 0.0, None
            start.text = "Start"
            show()

        start = button("Start", toggle, GREEN, 20, 32)
        row = BoxLayout(size_hint_y=None, height=dp(64), spacing=dp(12))
        row.add_widget(start)
        row.add_widget(button("Reset", reset, GREY, 20, 32))
        self.ticker = Clock.schedule_interval(show, 0.1)
        box.add_widget(display)
        box.add_widget(row)
        return box

    def calc(self):
        box = column(8)
        display = text_label("0", 60, align="right")
        display.size_hint_y = 0.3
        state = {"expr": ""}

        def press(key):
            if key == "C":
                state["expr"] = ""
            elif key == "=":
                try:
                    # Only digits and operators can reach eval, because input comes from these buttons.
                    if "**" in state["expr"]:
                        raise ValueError
                    state["expr"] = f"{eval(state['expr']):.10g}"
                except Exception:
                    state["expr"] = ""
                    display.text = "Error"
                    return
            else:
                state["expr"] += key
            display.text = state["expr"] or "0"

        keys = GridLayout(cols=4, spacing=dp(10))
        for k in "789/456*123-C0=+":
            color = ORANGE if k in "/*-+=" else SLATE if k == "C" else GREY
            keys.add_widget(button(k, lambda k=k: press(k), color, 30, 36))
        box.add_widget(display)
        box.add_widget(keys)
        return box

    def notes(self):
        note = field("Type your notes here", True, self.data["notes"],
                     (1, 0.99, 0.92, 1), (0.25, 0.2, 0.05, 1))
        note.bind(text=lambda _, value: self.save("notes", value))
        return note

    PAGES = (  # settings pages: screen name, title, icon colour, icon drawing
        ("set_network", "Network", BLUE, "network"),
        ("set_notify", "Notifications", RED, "bell"),
        ("set_display", "Display", (0.35, 0.34, 0.84, 1), "sun"),
        ("set_wallpaper", "Wallpaper", TEAL, "photos"),
        ("set_security", "Passcode", GREEN, "lock"),
        ("set_general", "General", SLATE, "settings"),
        ("set_storage", "Storage", ORANGE, "disk"),
        ("set_about", "About AOS", GREY, "about"),
    )

    def tile(self, color, symbol, size=34):
        tile = Label(text=symbol, font_size=sp(size * 0.5), bold=True, size_hint=(None, None),
                     size=(dp(size), dp(size)), pos_hint={"center_y": 0.5})
        rounded(tile, color, size * 0.26)
        return tile

    def info_row(self, label, value):
        line = card(self.t["card"], 54)
        line.add_widget(text_label(label, 16, self.t["text"], align="left"))
        line.add_widget(text_label(value, 16, self.t["sub"], align="right"))
        return line

    def switch_row(self, label, key, after=None):
        line = card(self.t["card"])
        line.add_widget(text_label(label, 17, self.t["text"], align="left"))

        def change(value):
            self.save(key, value)
            if after:
                after()
            self.tick()

        line.add_widget(Toggle(self.data[key], change))
        return line

    def note(self, text):
        return text_label(text, 13, self.t["sub"], 40, "left")

    def settings(self):
        items = stack()
        profile = card(self.t["card"], 84, 20)
        owner = self.data["owner"] or "AOS User"
        profile.add_widget(self.tile(PURPLE, owner[0].upper(), 54))
        profile.add_widget(text_label(owner, 21, self.t["text"], align="left", bold=True))
        items.add_widget(profile)
        for name, title, color, symbol in self.PAGES:
            line = button("", lambda n=name: self.go(n), self.t["card"], 17, 16)
            line.size_hint_y, line.height = None, dp(56)
            row = BoxLayout(padding=(dp(14), 0), spacing=dp(14))
            line.bind(pos=lambda w, v, r=row: setattr(r, "pos", v), size=lambda w, v, r=row: setattr(r, "size", v))
            icon = Icon(symbol, color, lambda n=name: self.go(n))
            icon.size, icon.pos_hint = (dp(34), dp(34)), {"center_y": 0.5}
            row.add_widget(icon)
            row.add_widget(text_label(title, 17, self.t["text"], align="left"))
            row.add_widget(Label(text="\u203a", font_size=sp(24), color=self.t["sub"],
                                 size_hint_x=None, width=dp(20)))
            line.add_widget(row)
            items.add_widget(line)
        return scrolled(items)

    def settings_page(self, name, title):
        screen = Screen(name=name)
        root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        background(root, self.t["bg"])
        back = button("\u2039 Settings", lambda: self.go("settings", "right"), (0.5, 0.5, 0.55, 0.25), 16, 17)
        back.size_hint, back.size, back.color = (None, None), (dp(110), dp(36)), self.t["text"]
        items = stack()
        getattr(self, name)(items)
        root.add_widget(back)
        root.add_widget(text_label(title, 32, self.t["text"], 48, "left", True))
        root.add_widget(scrolled(items))
        screen.add_widget(root)
        return screen

    def set_network(self, items):
        for label, key in (("Airplane mode", "airplane"), ("Wi-Fi", "wifi"), ("Bluetooth", "bluetooth")):
            items.add_widget(self.switch_row(label, key))
        items.add_widget(self.note("Simulated: these don't change your phone's settings."))

    def set_notify(self, items):
        items.add_widget(self.switch_row("Allow notifications", "notify"))
        items.add_widget(self.note("Saved for later: AOS apps don't send notifications yet."))

    def set_display(self, items):
        line = card(self.t["card"], 90)
        line.orientation = "vertical"
        line.add_widget(text_label("Brightness", 16, self.t["text"], align="left"))
        slider = Slider(min=0.3, max=1, value=self.data["brightness"])

        def dim(_, value):
            self.data["brightness"] = value
            self.apply_display()

        slider.bind(value=dim, on_touch_up=lambda *_: self.save("brightness", self.data["brightness"]))
        line.add_widget(slider)
        items.add_widget(line)
        items.add_widget(self.switch_row(
            "Dark mode", "dark", lambda: Clock.schedule_once(lambda _: self.build_screens("set_display"), 0.1)))
        items.add_widget(self.switch_row("Animations", "motion", self.apply_display))

    def set_wallpaper(self, items):
        def pick(choice):
            self.save("wallpaper", choice)
            self.save("custom", "")
            self.build_screens("set_wallpaper")

        status = self.note("Pick one of your pictures, or type the full path of an image.")

        def use(path):
            path = path.strip()
            kind = os.path.splitext(path)[1].lower()
            if kind not in (".png", ".jpg", ".jpeg") or not os.path.isfile(path):
                status.text = "That isn't a JPG or PNG file I can open"
                return
            target = os.path.join(self.user_data_dir, f"wall{int(time.time())}{kind}")
            try:
                shutil.copyfile(path, target)
                CoreImage(target)  # check that it loads
            except Exception:
                status.text = "That picture couldn't be opened"
                return
            for old in glob.glob(os.path.join(self.user_data_dir, "wall*")):
                if old != target:
                    os.remove(old)
            self.save("custom", target)
            self.build_screens("set_wallpaper")

        gallery = GridLayout(cols=3, spacing=dp(6), size_hint_y=None)
        gallery.bind(minimum_height=gallery.setter("height"))

        def browse():
            if platform == "android" and BIOMETRIC:
                from android.permissions import request_permissions

                request_permissions(["android.permission.READ_MEDIA_IMAGES",
                                     "android.permission.READ_EXTERNAL_STORAGE"])
            found = self.find_pictures()
            gallery.clear_widgets()
            status.text = "Tap a picture" if found else "No pictures found. Allow Pydroid 3 to access files."
            for path in found:
                thumb = button("", lambda p=path: use(p), WHITE, 12, 10)
                thumb.size_hint_y, thumb.height = None, dp(140)
                thumb.fill.rgba = (0, 0, 0, 0)
                try:
                    picture(thumb, path)
                except Exception:
                    continue
                gallery.add_widget(thumb)

        path_box = field("/storage/emulated/0/Download/photo.jpg", bg=self.t["card"], fg=self.t["text"])
        current = "Using your picture" if self.data["custom"] else f"Using {self.data['wallpaper']}"
        items.add_widget(self.info_row("Now", current))
        for w in (pill("Import from my pictures", browse), status, gallery, path_box,
                  pill("Use this file", lambda: use(path_box.text), SLATE, 48)):
            items.add_widget(w)

        for choice, colors in WALLPAPERS.items():
            preview = button(choice, lambda c=choice: pick(c), WHITE, 17, 18)
            preview.size_hint_y, preview.height = None, dp(72)
            preview.canvas.before.children[-1].texture = gradient(*colors)
            items.add_widget(preview)

    def find_pictures(self):
        """The newest pictures from the usual phone folders, plus AOS screenshots."""
        root = "/storage/emulated/0" if os.path.exists("/storage/emulated/0") else os.path.expanduser("~")
        folders = ("DCIM", "DCIM/Camera", "DCIM/Screenshots", "Pictures", "Pictures/Screenshots", "Download")
        found = glob.glob(os.path.join(self.user_data_dir, "shot*.png"))
        for folder in folders:
            for path in glob.glob(os.path.join(root, folder, "*")):
                if path.lower().endswith((".png", ".jpg", ".jpeg")):
                    found.append(path)
        return sorted(found, key=os.path.getmtime, reverse=True)[:24]

    def set_security(self, items):
        items.add_widget(self.info_row("Screen lock", LOCK_NAMES[self.data["lock_type"]]))
        area = stack()
        status = self.note("Choose a lock type")

        def store(kind, code):
            self.save("lock_type", kind)
            self.save("passcode", secret_hash(code) if code else "")
            if not kind:
                self.save("finger", False)
            self.build_screens("set_security")

        def choose(kind):
            area.clear_widgets()
            if kind == "pattern":
                first = []

                def drawn(code):
                    if len(code) < 4:
                        status.text = "Join at least 4 dots"
                    elif not first:
                        first.append(code)
                        status.text = "Draw it again to confirm"
                    elif code == first[0]:
                        store(kind, code)
                    else:
                        first.clear()
                        status.text = "They didn't match. Draw a new one."

                pad = PatternPad(drawn, self.t["sub"], size_hint_y=None, height=dp(280))
                status.text = "Draw your pattern below"
                # Show only the pad, with scrolling off, so dragging draws instead of scrolling.
                view = items.parent
                items.clear_widgets()
                area.clear_widgets()
                view.do_scroll_x = view.do_scroll_y = False
                view.scroll_y = 1
                items.add_widget(status)
                items.add_widget(pad)
                return
            digits = {"pin4": 4, "pin6": 6}.get(kind)
            entries = []
            for hint in ("New code", "Type it again"):
                entry = field(hint, bg=self.t["card"], fg=self.t["text"])
                entry.password = True
                if digits:
                    entry.input_filter = "int"
                entries.append(entry)
                area.add_widget(entry)

            def confirm():
                code, again = entries[0].text, entries[1].text
                if digits and len(code) != digits:
                    status.text = f"Type exactly {digits} digits"
                elif not digits and len(code) < 4:
                    status.text = "Use at least 4 characters"
                elif code != again:
                    status.text = "They don't match"
                else:
                    store(kind, code)

            status.text = f"Set your {LOCK_NAMES[kind]}"
            area.add_widget(pill("Save lock", confirm, GREEN))

        for kind in ("pin4", "pin6", "password", "pattern"):
            items.add_widget(pill(LOCK_NAMES[kind], lambda k=kind: choose(k), self.t["card"], 48, self.t["text"]))
        items.add_widget(pill("Turn lock off", lambda: store("", ""), SLATE, 48))
        items.add_widget(status)
        items.add_widget(area)
        if self.data["lock_type"] and BIOMETRIC:
            items.add_widget(self.switch_row("Fingerprint unlock", "finger"))
            items.add_widget(self.note("Uses the fingerprints saved in your phone's settings."))
        elif self.data["lock_type"]:
            items.add_widget(self.note("Fingerprint unlock works only in the installed AOS app."))

    def set_general(self, items):
        entry = field("Name on lock screen", text=self.data["owner"], bg=self.t["card"], fg=self.t["text"])

        def keep():
            self.save("owner", entry.text.strip()[:20])
            self.build_screens("set_general")

        items.add_widget(entry)
        items.add_widget(pill("Save name", keep))
        items.add_widget(self.switch_row("24-hour clock", "clock24"))

        def erase(*_):
            if reset.text.startswith("Tap again"):
                self.data = json.loads(json.dumps(DEFAULTS))
                self.save("notes", "")
                self.apply_display()
                self.build_screens("settings")
            else:
                reset.text = "Tap again to erase everything"

        reset = pill("Reset AOS", lambda: None, self.t["card"], 52, RED)
        reset.bind(on_release=erase)
        items.add_widget(reset)

    def set_storage(self, items):
        rows = (("Installed store apps", "installed"), ("Contacts", "contacts"),
                ("Reminders", "reminders"), ("Messages", "messages"))
        for label, key in rows:
            items.add_widget(self.info_row(label, str(len(self.data[key]))))
        items.add_widget(self.info_row("Note length", f"{len(self.data['notes'])} characters"))
        items.add_widget(self.note("Counts update when you reopen AOS."))

    def set_about(self, items):
        for label, value in (("Name", "AOS"), ("Version", VERSION), ("Built with", "Python and Kivy"),
                             ("Built-in apps", str(len(APPS))), ("Store apps", str(len(STORE)))):
            items.add_widget(self.info_row(label, value))

    def passcode_screen(self):
        return Screen(name="passcode")

    def fill_passcode(self):
        screen = self.sm.get_screen("passcode")
        screen.clear_widgets()
        kind = self.data["lock_type"]
        box = BoxLayout(orientation="vertical", padding=(dp(36), dp(40), dp(36), dp(24)), spacing=dp(12))
        self.wallpaper(box)
        with box.canvas.before:
            Color(0, 0, 0, 0.35)
            shade = Rectangle()
        box.bind(pos=lambda w, v: setattr(shade, "pos", v), size=lambda w, v: setattr(shade, "size", v))
        prompt = {"password": "Enter password", "pattern": "Draw pattern"}.get(kind, "Enter PIN")
        status = text_label(prompt, 20, height=36)
        tries = [0]

        def unlock():
            self.go("home", "up")

        def check(code):
            if secret_hash(code) == self.data["passcode"]:
                unlock()
                return
            tries[0] += 1
            status.text = "Wrong, try again"
            if tries[0] >= 5:
                forgot.opacity, forgot.disabled = 1, False

        box.add_widget(status)
        if kind == "pattern":
            box.add_widget(PatternPad(check))
        elif kind == "password":
            entry = field("Password")
            entry.password = True
            entry.bind(on_text_validate=lambda *_: check(entry.text))

            def submit():
                check(entry.text)
                entry.text = ""

            for w in (entry, pill("Unlock", submit), Widget()):
                box.add_widget(w)
        else:
            length = 6 if kind == "pin6" else 4
            dots = text_label("", 40, height=54)
            typed = []

            def press(key):
                if key == "<":
                    del typed[-1:]
                else:
                    typed.append(key)
                if len(typed) == length:
                    code = "".join(typed)
                    typed.clear()
                    check(code)
                dots.text = " ".join("\u2022" * len(typed))

            keys = GridLayout(cols=3, spacing=dp(12))
            for k in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "<"):
                keys.add_widget(button(k, lambda k=k: press(k), GLASS, 28, 34) if k else Widget())
            box.add_widget(dots)
            box.add_widget(keys)

        def remove_lock():
            for key, value in (("lock_type", ""), ("passcode", ""), ("finger", False)):
                self.save(key, value)
            self.build_screens("home")

        forgot = pill("Forgot? Remove lock", remove_lock, GLASS, 40, size=14)
        forgot.opacity, forgot.disabled = 0, True
        box.add_widget(forgot)
        if self.data["finger"] and BIOMETRIC:
            def ask():
                self.ask_fingerprint(unlock, status)

            box.add_widget(Fingerprint(ask))
            box.add_widget(text_label("Tap to use your fingerprint", 13, height=20))
            Clock.schedule_once(lambda _: self.sm.current == "passcode" and ask(), 0.4)
        screen.add_widget(box)

    def ask_fingerprint(self, matched, status):
        """Open the system prompt, then watch for its answer."""
        if getattr(self, "finger_job", None):
            return  # the prompt is already open
        BIOMETRIC.start(ACTIVITY.mActivity)

        def watch(_):
            if not BIOMETRIC.state:
                return True
            self.finger_job = None
            if BIOMETRIC.state == 1:
                matched()
            elif BIOMETRIC.message:
                status.text = BIOMETRIC.message
            return False  # stop checking

        self.finger_job = Clock.schedule_interval(watch, 0.2)

    def store(self):
        items = stack()

        def add_card(label, name, color, about):
            line = card(self.t["card"], 92, 20)
            action = button("", lambda: None, (0.5, 0.5, 0.55, 0.2), 14, 17)
            action.size_hint, action.size = (None, None), (dp(68), dp(34))
            action.pos_hint, action.color, action.bold = {"center_y": 0.5}, BLUE, True
            remove = button("X", lambda: None, (0.5, 0.5, 0.55, 0.2), 13, 17)
            remove.size_hint, remove.size = (None, None), (dp(34), dp(34))
            remove.pos_hint, remove.color = {"center_y": 0.5}, RED

            def refresh():
                have = name in self.data["installed"]
                action.text = "OPEN" if have else "GET"
                remove.opacity, remove.disabled = (1, False) if have else (0, True)

            def tap(*_):
                if name in self.data["installed"]:
                    self.go(name)
                else:
                    self.save("installed", self.data["installed"] + [name])
                    self.fill_home()
                    refresh()

            def uninstall(*_):
                self.save("installed", [n for n in self.data["installed"] if n != name])
                self.fill_home()
                refresh()

            action.bind(on_release=tap)
            remove.bind(on_release=uninstall)
            refresh()
            words = column(0)
            words.add_widget(text_label(label, 17, self.t["text"], align="left", bold=True))
            words.add_widget(text_label(about, 13, self.t["sub"], align="left"))
            icon = Icon(name, color, tap)
            icon.pos_hint = {"center_y": 0.5}
            for w in (icon, words, remove, action):
                line.add_widget(w)
            items.add_widget(line)

        for app in STORE:
            add_card(*app)
        return scrolled(items)

    def messages(self):
        box = column(10)
        chat = stack()
        view = scrolled(chat)

        def refresh():
            chat.clear_widgets()
            for text in self.data["messages"][-30:]:
                bubble = Label(text=text, font_size=sp(17), size_hint=(None, None),
                               padding=(dp(14), dp(10)), pos_hint={"right": 1})
                bubble.bind(texture_size=bubble.setter("size"))
                rounded(bubble, BLUE, 18)
                holder = BoxLayout(size_hint_y=None, orientation="vertical")
                bubble.bind(height=holder.setter("height"))
                holder.add_widget(bubble)
                chat.add_widget(holder)
            view.scroll_y = 0

        row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        entry = field("Message", bg=self.t["card"], fg=self.t["text"])

        def send():
            if entry.text.strip():
                self.save("messages", self.data["messages"] + [entry.text.strip()])
                entry.text = ""
                refresh()

        send_button = button("Send", send, BLUE, 16, 24)
        send_button.size_hint_x, send_button.width = None, dp(72)
        row.add_widget(entry)
        row.add_widget(send_button)
        box.add_widget(row)
        box.add_widget(text_label("Demo only: nothing is really sent", 13, self.t["sub"], 22))
        box.add_widget(view)
        refresh()
        return box

    def photos(self):
        self.photo_grid = GridLayout(cols=3, spacing=dp(4), size_hint_y=None)
        self.photo_grid.bind(minimum_height=self.photo_grid.setter("height"))
        self.fill_photos()
        return scrolled(self.photo_grid)

    def fill_photos(self):
        self.photo_grid.clear_widgets()
        shots = sorted(glob.glob(os.path.join(self.user_data_dir, "shot*.png")), reverse=True)
        for path in shots:
            self.photo_grid.add_widget(Image(source=path, size_hint_y=None, height=dp(220), nocache=True))
        for i in range(12):
            rng = random.Random(i)
            sky = [rng.randint(60, 255) for _ in range(3)]
            low = [rng.randint(20, 160) for _ in range(3)]
            tile = Widget(size_hint_y=None, height=dp(112))
            background(tile, texture=gradient(sky, low))
            self.photo_grid.add_widget(tile)

    # ---------- more built-in apps ----------
    def timer(self):
        box = column()
        display = text_label("01:00", 80, self.t["text"])
        state = {"left": 60.0, "end": None}

        def show():
            minutes, seconds = divmod(int(state["left"] + 0.99), 60)
            display.text = f"{minutes:02d}:{seconds:02d}"

        def run(*_):
            if state["end"]:
                state["left"] = max(state["end"] - time.monotonic(), 0)
                show()
                if not state["left"]:
                    state["end"], display.text, start.text = None, "Done!", "Start"

        def add(seconds):
            state.update(left=float(seconds), end=None)
            start.text = "Start"
            show()

        def toggle():
            if state["end"]:
                run()
                state["end"], start.text = None, "Start"
            elif state["left"]:
                state["end"], start.text = time.monotonic() + state["left"], "Pause"

        row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        for minutes in (1, 5, 10, 25):
            row.add_widget(button(f"{minutes} min", lambda m=minutes: add(m * 60), SLATE, 15, 18))
        start = pill("Start", toggle, ORANGE, 64)
        self.jobs.append(Clock.schedule_interval(run, 0.2))
        for w in (display, row, start):
            box.add_widget(w)
        return box

    def world(self):
        items = stack()
        cities = (("Delhi", 5.5), ("Dubai", 4), ("Singapore", 8), ("Tokyo", 9), ("Nairobi", 3))
        rows = []
        for city, offset in cities:
            row = self.info_row(city, "")
            rows.append((row.children[0], offset))
            items.add_widget(row)

        def show(*_):
            now = datetime.now(timezone.utc)
            for label, offset in rows:
                label.text = self.time_text(now + timedelta(hours=offset))

        show()
        self.jobs.append(Clock.schedule_interval(show, 5))
        return scrolled(items)

    def tip(self):
        box = column()
        bill = field("Bill amount", bg=self.t["card"], fg=self.t["text"])
        people = field("Number of people", bg=self.t["card"], fg=self.t["text"])
        result = text_label("", 24, self.t["text"], 90)

        def split(percent):
            try:
                each = float(bill.text) * (1 + percent / 100) / int(people.text or 1)
                result.text = f"Each person pays {each:.2f}"
            except (ValueError, ZeroDivisionError):
                result.text = "Check the numbers"

        for w in (bill, people, result):
            box.add_widget(w)
        for percent in (0, 5, 10):
            box.add_widget(pill(f"Split with {percent}% tip", lambda p=percent: split(p), GREEN))
        box.add_widget(Widget())
        return box

    def password(self):
        box = column()
        result = field("Your password appears here", bg=self.t["card"], fg=self.t["text"])
        result.readonly = True
        letters = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789!@#$%"

        def make(length):
            result.text = "".join(random.SystemRandom().choice(letters) for _ in range(length))

        box.add_widget(result)
        for length in (8, 12, 16):
            box.add_widget(pill(f"Make {length} characters", lambda n=length: make(n), SLATE))
        box.add_widget(Widget())
        return box

    def weather(self):
        box = column(8)
        box.add_widget(text_label("Sample data, not a live forecast", 13, height=24))
        box.add_widget(text_label("24\u00b0", 104, height=130))
        box.add_widget(text_label("Sunny", 24, height=36))
        for day, temp in (("Today", "26 / 14"), ("Tomorrow", "25 / 13"), ("Day after", "23 / 12")):
            row = card(GLASS, 52)
            row.add_widget(text_label(day, align="left"))
            row.add_widget(text_label(temp, align="right"))
            box.add_widget(row)
        box.add_widget(Widget())
        return box

    # ---------- App Store apps ----------
    def tictactoe(self):
        box = column()
        status = text_label("X to play", 22, height=40)
        grid = GridLayout(cols=3, spacing=dp(8))
        cells = []
        lines = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6))
        state = {"turn": "X", "over": False}

        def play(i):
            if state["over"] or cells[i].text:
                return
            turn = cells[i].text = state["turn"]
            if any(all(cells[j].text == turn for j in line) for line in lines):
                status.text, state["over"] = f"{turn} wins!", True
            elif all(c.text for c in cells):
                status.text, state["over"] = "Draw", True
            else:
                state["turn"] = "O" if turn == "X" else "X"
                status.text = f"{state['turn']} to play"

        def reset():
            for c in cells:
                c.text = ""
            state.update(turn="X", over=False)
            status.text = "X to play"

        for i in range(9):
            cells.append(button("", lambda i=i: play(i), (1, 1, 1, 0.14), 44, 22))
            grid.add_widget(cells[i])
        for w in (status, grid, pill("New game", reset, PURPLE)):
            box.add_widget(w)
        return box

    def dice(self):
        box = column()
        number = text_label("1", 150)
        box.add_widget(number)
        box.add_widget(pill("Roll", lambda: setattr(number, "text", str(random.randint(1, 6))),
                            WHITE, 64, RED, 22))
        return box

    def torch(self):
        """Lights up the screen. It does not control the phone's camera flash."""
        panel = button("Tap to turn on", lambda: None, (0.1, 0.1, 0.12, 1), 20, 30)

        def toggle(*_):
            on = panel.text == "Tap to turn on"
            panel.text = "Tap to turn off" if on else "Tap to turn on"
            panel.color = BLACK if on else WHITE
            panel.fill.rgba = WHITE if on else (0.1, 0.1, 0.12, 1)

        panel.bind(on_release=toggle)
        return panel

    def paint(self):
        box = column(10)
        sheet = Canvas2D()
        holder = BoxLayout(padding=0)
        rounded(holder, WHITE, 18)
        holder.add_widget(sheet)
        tools = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        for color in (BLACK, RED, ORANGE, GREEN, BLUE, PURPLE):
            tools.add_widget(button("", lambda c=color: setattr(sheet, "ink", c), color, 14, 22))
        box.add_widget(holder)
        box.add_widget(tools)
        box.add_widget(pill("Clear", sheet.canvas.clear, GREY, 48))
        return box

    def memory(self):
        box = column()
        status = text_label("Find all the pairs", 20, height=36)
        grid = GridLayout(cols=4, spacing=dp(8))
        cards, state = [], {"open": [], "found": 0, "moves": 0, "game": 0}

        def flip(i):
            if len(state["open"]) == 2 or cards[i].text:
                return
            cards[i].text = state["values"][i]
            state["open"].append(i)
            if len(state["open"]) < 2:
                return
            state["moves"] += 1
            a, b = state["open"]
            if cards[a].text == cards[b].text:
                state["found"] += 1
                state["open"] = []
                status.text = f"Pairs {state['found']}/8 in {state['moves']} moves"
            else:
                Clock.schedule_once(lambda _, g=state["game"]: hide(g), 0.8)

        def hide(game):
            if game == state["game"]:  # ignore timers from an earlier game
                for i in state["open"]:
                    cards[i].text = ""
                state["open"] = []

        def reset():
            values = list("AABBCCDDEEFFGGHH")
            random.shuffle(values)
            state.update(values=values, open=[], found=0, moves=0, game=state["game"] + 1)
            for c in cards:
                c.text = ""
            status.text = "Find all the pairs"

        for i in range(16):
            cards.append(button("", lambda i=i: flip(i), TEAL, 30, 16))
            grid.add_widget(cards[i])
        reset()
        for w in (status, grid, pill("New game", reset, (1, 1, 1, 0.2))):
            box.add_widget(w)
        return box

    def guess(self):
        box = column()
        status = text_label("I picked a number from 1 to 100", 20, height=80)
        entry = field("Your guess")
        entry.input_filter = "int"
        state = {"secret": random.randint(1, 100), "tries": 0}

        def check():
            if not entry.text:
                return
            guess = int(entry.text)
            entry.text = ""
            state["tries"] += 1
            if guess == state["secret"]:
                status.text = f"{guess} is right! Tries: {state['tries']}\nGuess a new one."
                state.update(secret=random.randint(1, 100), tries=0)
            else:
                status.text = f"{guess} is too {'low' if guess < state['secret'] else 'high'}"

        for w in (status, entry, pill("Check", check, ORANGE), Widget()):
            box.add_widget(w)
        return box

    def counter(self):
        box = column()
        number = text_label("0", 130, self.t["text"])

        def change(step):
            number.text = str(max(int(number.text) + step, 0))

        box.add_widget(number)
        box.add_widget(pill("+1", lambda: change(1), GREEN, 120, size=40))
        row = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(10))
        row.add_widget(pill("-1", lambda: change(-1), SLATE))
        row.add_widget(pill("Reset", lambda: setattr(number, "text", "0"), RED))
        box.add_widget(row)
        return box

    def converter(self):
        box = column()
        entry = field("Enter a number", bg=self.t["card"], fg=self.t["text"])
        result = text_label("", 28, self.t["text"], 80)

        def convert(formula, unit):
            try:
                result.text = f"{formula(float(entry.text)):.2f} {unit}"
            except ValueError:
                result.text = "Enter a number first"

        box.add_widget(entry)
        box.add_widget(result)
        for label, formula, unit in (("km to miles", lambda v: v * 0.621371, "miles"),
                                     ("kg to pounds", lambda v: v * 2.20462, "lb"),
                                     ("\u00b0C to \u00b0F", lambda v: v * 9 / 5 + 32, "\u00b0F")):
            box.add_widget(pill(label, lambda f=formula, u=unit: convert(f, u)))
        box.add_widget(Widget())
        return box

    def coin(self):
        box = column()
        face = Label(text="?", font_size=sp(44), bold=True, color=(0.3, 0.2, 0, 1),
                     size_hint=(None, None), size=(dp(220), dp(220)), pos_hint={"center_x": 0.5})
        rounded(face, YELLOW, 110)
        for w in (Widget(), face, Widget(),
                  pill("Flip", lambda: setattr(face, "text", random.choice(("HEADS", "TAILS"))),
                       YELLOW, 64, BLACK, 22)):
            box.add_widget(w)
        return box


if __name__ == "__main__":
    AOS().run()
