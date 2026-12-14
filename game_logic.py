"""Ghost Tears rules. Pure Python so it can be tested without a screen.

Rules (from the How to Play screen):
  1. At least two players.
  2. Each player adds one letter per turn.
  3. A completed valid word starts a new word.
  4. A misspelled word earns a penalty letter.
  5. Complete GHOST TEARS and you are eliminated.
  6. The last player remaining wins.

Two controls on a turn:
  SUBMIT WORD  - "the letters so far are a finished word".
                 Valid word: no penalty, a new word starts with the next player.
                 Not a word: the submitter earns a penalty letter.
  CHALLENGE    - "nothing can be spelled from these letters".
                 If no word starts with them the previous player earns a
                 penalty letter, otherwise the challenger does.
"""

PENALTY_WORD = "GHOSTTEARS"
MAX_PENALTIES = len(PENALTY_WORD)
MAX_PLAYERS = 8


class GhostGame:
    def __init__(self, names, dictionary):
        if len(names) < 2:
            raise ValueError("At least two players are required.")
        self.names = list(names)
        self.dictionary = dictionary
        self.penalties = [0] * len(self.names)
        self.current = 0
        self.last_player = None  # who added the most recent letter
        self.fragment = ""
        self.message = "Add a letter to start the word."
        self.winner = None

    # -- helpers ---------------------------------------------------------
    @property
    def over(self):
        return self.winner is not None

    def is_alive(self, i):
        return self.penalties[i] < MAX_PENALTIES

    def alive_players(self):
        return [i for i in range(len(self.names)) if self.is_alive(i)]

    def next_alive(self, i):
        n = len(self.names)
        for step in range(1, n + 1):
            j = (i + step) % n
            if self.is_alive(j):
                return j
        return i

    def _new_word(self, starter):
        self.fragment = ""
        self.last_player = None
        self.current = starter if self.is_alive(starter) else self.next_alive(starter)

    def _penalize(self, i, reason):
        self.penalties[i] += 1
        letter = PENALTY_WORD[self.penalties[i] - 1]
        text = f"{reason} {self.names[i]} gets a penalty letter: {letter}."
        if not self.is_alive(i):
            text += f" {self.names[i]} is eliminated!"
        alive = self.alive_players()
        if len(alive) == 1:
            self.winner = alive[0]
            self.fragment = ""
            self.last_player = None
            self.message = text
            return
        self._new_word(i)  # the penalized player starts the next word
        self.message = text

    # -- actions ---------------------------------------------------------
    def add_letter(self, ch):
        ch = ch.upper()
        if self.over or len(ch) != 1 or not ch.isalpha():
            return
        self.fragment += ch
        self.last_player = self.current
        self.current = self.next_alive(self.current)
        self.message = ""

    def submit_word(self):
        if self.over or not self.fragment:
            return
        word = self.fragment
        player = self.current
        if self.dictionary.is_word(word):
            self.message = f"{word} is a word! A new word starts."
            self._new_word(self.next_alive(player))
        else:
            self._penalize(player, f"{word} is not a word.")

    def challenge(self):
        if self.over or not self.fragment or self.last_player is None:
            return
        challenger = self.current
        target = self.last_player
        if self.dictionary.has_prefix(self.fragment):
            self._penalize(challenger, f"Challenge failed, words do start with {self.fragment}.")
        else:
            self._penalize(target, f"No word starts with {self.fragment}.")
