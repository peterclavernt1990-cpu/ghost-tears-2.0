"""Ghost Tears - a word-building elimination game (Kivy).

Run on a computer:   pip install kivy certifi && python main.py
Build for Android:   buildozer android debug   (see README.md)
"""
import os
import random
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import FadeTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import escape_markup

from dictionary import Dictionary
from game_logic import MAX_PENALTIES, MAX_PLAYERS, PENALTY_WORD, GhostGame

BG = (0.04, 0.065, 0.14, 1)
GOLD = (1.0, 0.79, 0.16, 1)
WHITE = (1, 1, 1, 1)
MUTED = (0.72, 0.78, 0.92, 1)

KV = """
<RedButton>:
    background_normal: ''
    background_down: ''
    background_color: 0, 0, 0, 0
    color: 1, 1, 1, 1
    disabled_color: 1, 1, 1, 0.45
    font_size: '20sp'
    canvas.before:
        Color:
            rgba: 1, 1, 1, (0.4 if self.disabled else 1)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(10)]
        Color:
            rgba: (0.27, 0.3, 0.42, 1) if self.disabled else ((0.6, 0.15, 0.2, 1) if self.state == 'down' else (0.83, 0.23, 0.27, 1))
        RoundedRectangle:
            pos: self.x + dp(2), self.y + dp(2)
            size: self.width - dp(4), self.height - dp(4)
            radius: [dp(8)]

<KeyButton>:
    background_normal: ''
    background_down: ''
    background_color: 0, 0, 0, 0
    color: 1, 1, 1, 1
    disabled_color: 1, 1, 1, 0.3
    font_size: '20sp'
    canvas.before:
        Color:
            rgba: (0.3, 0.34, 0.5, 1) if self.state == 'down' else (0.14, 0.18, 0.31, 1)
        RoundedRectangle:
            pos: self.x + dp(1), self.y + dp(1)
            size: self.width - dp(2), self.height - dp(2)
            radius: [dp(7)]
"""


class RedButton(Button):
    pass


class KeyButton(Button):
    pass


def make_button(text, callback, width=0.7, height=54, font_size=None):
    b = RedButton(text=text, size_hint=(width, None), height=dp(height), pos_hint={"center_x": 0.5})
    if font_size:
        b.font_size = font_size
    b.bind(on_release=lambda *_: callback())
    return b


def wrapped_label(text="", font_size="16sp", color=WHITE, halign="center", **kw):
    lbl = Label(text=text, font_size=font_size, color=color, halign=halign, valign="middle", **kw)
    lbl.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
    return lbl


class StarField(Widget):
    """Static scattering of small stars behind every screen."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(size=self._draw, pos=self._draw)

    def _draw(self, *_):
        self.canvas.clear()
        rnd = random.Random(7)
        with self.canvas:
            for _i in range(110):
                x = self.x + rnd.random() * self.width
                y = self.y + rnd.random() * self.height
                r = dp(rnd.choice([1, 1, 1.5, 2.5]))
                Color(0.55, 0.65, 0.95, rnd.uniform(0.25, 0.8))
                Ellipse(pos=(x, y), size=(r, r))


# --------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------
class MenuScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="menu", **kw)
        self.app = app
        box = BoxLayout(orientation="vertical", padding=dp(28), spacing=dp(14))
        box.add_widget(Widget(size_hint_y=0.6))
        box.add_widget(
            wrapped_label("GHOST\nTEARS", font_size="52sp", color=GOLD, size_hint_y=None, height=dp(150))
        )
        self.status = wrapped_label("", font_size="14sp", color=MUTED, size_hint_y=None, height=dp(44))
        box.add_widget(self.status)
        self.play_btn = make_button("PLAY", self.on_play)
        box.add_widget(self.play_btn)
        box.add_widget(make_button("HOW TO PLAY", lambda: app.go("howto")))
        box.add_widget(make_button("QUIT", app.stop))
        box.add_widget(Widget(size_hint_y=1))
        self.add_widget(box)

    def set_status(self, text):
        self.status.text = text

    def refresh(self):
        d = self.app.dictionary
        if d.ready:
            self.status.text = f"Dictionary ready ({len(d.words):,} words)"
            self.play_btn.text, self.play_btn.disabled = "PLAY", False
        elif d.error:
            self.status.text = "Could not download the dictionary. Check your connection."
            self.play_btn.text, self.play_btn.disabled = "RETRY DOWNLOAD", False
        else:
            self.play_btn.text, self.play_btn.disabled = "LOADING...", True

    def on_play(self):
        if self.app.dictionary.ready:
            self.app.go("setup")
        else:
            self.app.start_dictionary_load()


class HowToScreen(Screen):
    RULES = [
        "1. At least two players are required.",
        "2. Each player adds one letter per turn.",
        "3. A completed valid word starts a new word.",
        "4. A misspelled word earns a penalty letter.",
        "5. Complete GHOST TEARS and you are eliminated.",
        "6. The last player remaining wins.",
    ]
    TIPS = (
        "On your turn tap a letter, or:\n"
        "SUBMIT WORD says the letters so far are a finished word. If it is not, you get a penalty letter.\n"
        "CHALLENGE says no word can start with these letters. If you are wrong, you get the penalty letter."
    )

    def __init__(self, app, **kw):
        super().__init__(name="howto", **kw)
        box = BoxLayout(orientation="vertical", padding=dp(28), spacing=dp(12))
        box.add_widget(wrapped_label("HOW TO PLAY", font_size="34sp", color=GOLD, size_hint_y=None, height=dp(70)))
        for rule in self.RULES:
            box.add_widget(wrapped_label(rule, font_size="16sp", halign="left", size_hint_y=None, height=dp(34)))
        box.add_widget(wrapped_label(self.TIPS, font_size="14sp", color=MUTED, halign="left", size_hint_y=1))
        box.add_widget(make_button("BACK", lambda: app.go("menu")))
        self.add_widget(box)


class SetupScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="setup", **kw)
        self.app = app
        self.count = 2
        self.inputs = []
        box = BoxLayout(orientation="vertical", padding=dp(28), spacing=dp(12))
        box.add_widget(wrapped_label("PLAYERS", font_size="34sp", color=GOLD, size_hint_y=None, height=dp(64)))

        row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(12))
        minus = RedButton(text="-", size_hint_x=None, width=dp(60))
        plus = RedButton(text="+", size_hint_x=None, width=dp(60))
        minus.bind(on_release=lambda *_: self.change(-1))
        plus.bind(on_release=lambda *_: self.change(1))
        self.count_label = wrapped_label("2 players", font_size="20sp")
        row.add_widget(minus)
        row.add_widget(self.count_label)
        row.add_widget(plus)
        box.add_widget(row)

        self.grid = GridLayout(cols=1, spacing=dp(8), size_hint_y=None)
        self.grid.bind(minimum_height=self.grid.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(self.grid)
        box.add_widget(scroll)
        box.add_widget(make_button("START", self.start))
        box.add_widget(make_button("BACK", lambda: app.go("menu")))
        self.add_widget(box)
        self.rebuild()

    def change(self, delta):
        self.count = max(2, min(MAX_PLAYERS, self.count + delta))
        self.rebuild()

    def rebuild(self):
        old = [t.text for t in self.inputs]
        self.grid.clear_widgets()
        self.inputs = []
        for i in range(self.count):
            t = TextInput(
                text=old[i] if i < len(old) else f"Player {i + 1}",
                multiline=False,
                size_hint_y=None,
                height=dp(46),
                font_size="18sp",
                padding=(dp(12), dp(11)),
                background_color=(0.12, 0.16, 0.28, 1),
                foreground_color=WHITE,
                cursor_color=GOLD,
                write_tab=False,
            )
            self.inputs.append(t)
            self.grid.add_widget(t)
        self.count_label.text = f"{self.count} players"

    def start(self):
        names = [(t.text.strip() or f"Player {i + 1}") for i, t in enumerate(self.inputs)]
        self.app.start_game(names)


class GameScreen(Screen):
    ROWS = ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]

    def __init__(self, app, **kw):
        super().__init__(name="game", **kw)
        self.app = app
        self.game = None
        self.keys = []

        box = BoxLayout(orientation="vertical", padding=[dp(14), dp(10)], spacing=dp(8))
        header = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        header.add_widget(wrapped_label("GHOST TEARS", font_size="22sp", color=GOLD, halign="left"))
        menu_btn = RedButton(text="MENU", size_hint_x=None, width=dp(84), font_size="14sp")
        menu_btn.bind(on_release=lambda *_: app.go("menu"))
        header.add_widget(menu_btn)
        box.add_widget(header)

        self.score_grid = GridLayout(cols=1, size_hint_y=None, spacing=dp(2))
        self.score_grid.bind(minimum_height=self.score_grid.setter("height"))
        score_scroll = ScrollView(size_hint_y=0.3)
        score_scroll.add_widget(self.score_grid)
        box.add_widget(score_scroll)

        self.fragment_label = Label(text="", font_size="44sp", color=GOLD, size_hint_y=None, height=dp(70))
        box.add_widget(self.fragment_label)
        self.turn_label = wrapped_label("", font_size="20sp", size_hint_y=None, height=dp(30))
        box.add_widget(self.turn_label)
        self.message_label = wrapped_label("", font_size="14sp", color=MUTED, size_hint_y=None, height=dp(52))
        box.add_widget(self.message_label)

        for row_letters in self.ROWS:
            row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(4))
            if len(row_letters) < 10:
                row.padding = [dp(14) * (10 - len(row_letters)) / 2, 0]
            for ch in row_letters:
                k = KeyButton(text=ch)
                k.bind(on_release=lambda _b, c=ch: self.press(c))
                self.keys.append(k)
                row.add_widget(k)
            box.add_widget(row)

        actions = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(10))
        self.submit_btn = RedButton(text="SUBMIT WORD", font_size="15sp")
        self.challenge_btn = RedButton(text="CHALLENGE", font_size="15sp")
        self.submit_btn.bind(on_release=lambda *_: self.act("submit"))
        self.challenge_btn.bind(on_release=lambda *_: self.act("challenge"))
        actions.add_widget(self.submit_btn)
        actions.add_widget(self.challenge_btn)
        box.add_widget(actions)
        self.add_widget(box)

    # keyboard from a physical keyboard (desktop)
    def on_enter(self, *_):
        Window.bind(on_textinput=self._on_text)

    def on_leave(self, *_):
        Window.unbind(on_textinput=self._on_text)

    def _on_text(self, _win, text):
        if text and text.isalpha() and len(text) == 1:
            self.press(text)

    def new_game(self, names):
        self.game = GhostGame(names, self.app.dictionary)
        self.refresh()

    def press(self, ch):
        if self.game and not self.game.over:
            self.game.add_letter(ch)
            self.refresh()

    def act(self, kind):
        if not self.game or self.game.over:
            return
        getattr(self.game, "submit_word" if kind == "submit" else "challenge")()
        self.refresh()

    def refresh(self):
        g = self.game
        self.score_grid.clear_widgets()
        for i, name in enumerate(g.names):
            alive = g.is_alive(i)
            name_col = "ffc929" if (i == g.current and not g.over) else ("ffffff" if alive else "5b6485")
            letters = ""
            for k, ch in enumerate(PENALTY_WORD):
                col = "d33a45" if k < g.penalties[i] else "3a4466"
                letters += f"[color={col}]{ch}[/color]"
                if k == 4:
                    letters += "  "
            out = "" if alive else "  (out)"
            row = wrapped_label(
                f"[color={name_col}]{escape_markup(name)}[/color]{out}   {letters}",
                font_size="16sp",
                halign="left",
                size_hint_y=None,
                height=dp(28),
                markup=True,
            )
            self.score_grid.add_widget(row)

        self.fragment_label.text = " ".join(g.fragment) if g.fragment else "_"
        self.message_label.text = g.message
        playing = not g.over
        self.turn_label.text = f"{g.names[g.current]}'s turn" if playing else ""
        for k in self.keys:
            k.disabled = not playing
        self.submit_btn.disabled = not (playing and g.fragment)
        self.challenge_btn.disabled = not (playing and g.fragment)
        if g.over:
            Clock.schedule_once(lambda _dt: self.app.show_winner(g), 1.6)


class GameOverScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="over", **kw)
        box = BoxLayout(orientation="vertical", padding=dp(28), spacing=dp(16))
        box.add_widget(Widget(size_hint_y=1))
        box.add_widget(wrapped_label("GAME OVER", font_size="40sp", color=GOLD, size_hint_y=None, height=dp(70)))
        self.winner_label = wrapped_label("", font_size="26sp", size_hint_y=None, height=dp(80))
        box.add_widget(self.winner_label)
        box.add_widget(make_button("PLAY AGAIN", app.play_again))
        box.add_widget(make_button("MENU", lambda: app.go("menu")))
        box.add_widget(Widget(size_hint_y=1))
        self.add_widget(box)

    def show(self, game):
        self.winner_label.text = f"{game.names[game.winner]} wins!"


# --------------------------------------------------------------------------
# App
# --------------------------------------------------------------------------
class GhostTearsApp(App):
    title = "Ghost Tears"

    def build(self):
        Builder.load_string(KV)
        Window.clearcolor = BG
        self.dictionary = Dictionary(os.path.join(self.user_data_dir, "words.txt"))
        self.last_names = ["Player 1", "Player 2"]

        root = FloatLayout()
        root.add_widget(StarField())
        self.sm = ScreenManager(transition=FadeTransition(duration=0.15))
        self.menu = MenuScreen(self)
        self.setup = SetupScreen(self)
        self.game_screen = GameScreen(self)
        self.over = GameOverScreen(self)
        for s in (self.menu, HowToScreen(self), self.setup, self.game_screen, self.over):
            self.sm.add_widget(s)
        root.add_widget(self.sm)

        self.start_dictionary_load()
        return root

    def go(self, name):
        self.sm.current = name

    # -- dictionary ------------------------------------------------------
    def start_dictionary_load(self):
        self.dictionary.error = None
        self.menu.refresh()
        self.menu.set_status("Preparing dictionary...")
        threading.Thread(target=self._dictionary_worker, daemon=True).start()

    def _dictionary_worker(self):
        def progress(fraction):
            Clock.schedule_once(
                lambda _dt: self.menu.set_status(f"Downloading dictionary... {int(fraction * 100)}%")
            )

        self.dictionary.ensure(progress)
        Clock.schedule_once(lambda _dt: self.menu.refresh())

    # -- game flow -------------------------------------------------------
    def start_game(self, names):
        self.last_names = names
        self.game_screen.new_game(names)
        self.go("game")

    def play_again(self):
        self.start_game(self.last_names)

    def show_winner(self, game):
        if self.game_screen.game is game and self.sm.current == "game":
            self.over.show(game)
            self.go("over")


if __name__ == "__main__":
    GhostTearsApp().run()
