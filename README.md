# PokerMind: a Texas Hold'em game with bluffing bots
This is PokerMind, my CS50P final project. My name is Manorom Banerjee ,so is my edX username, my GitHub username is moonarm2930, I'm from Kolkata,India , and I'm recording this on 28th December,2026.
#### Video Demo:

#### Description

PokerMind is a command-line Texas Hold'em game for one human and five computer
players. The computer players have different playing styles, estimate their chances by
simulation, learn how each opponent behaves, and sometimes bluff. A bluff is never a
dice roll on its own: it happens only when the bot's own arithmetic says it is
profitable.

The project is written from scratch in Python. It uses only the standard library
(pytest is needed to run the tests).

#### How to run

    python project.py              # play
    python project.py --explain    # also print each bot's reasoning (demo mode, not a fair game)
    python -m pytest               # run the tests
    python measure_bluffs.py       # measure how often each personality bluffs

You start with 1000 chips, blinds are 10/20, and the opponents are Nitpick, Shark, Callie,
Wildcard and Dusty. Commands: `f` fold, `k` check, `c` call, `b` bet, `r` raise (you type
the total you want to raise TO), `a` all-in (asks you to confirm), `q` quit. An empty answer
or `x` cancels an amount prompt.

#### Project structure

| File | What it does |
|---|---|
| `project.py` | Entry point: builds the table, runs the game loop, handles quitting. `main`, `build_players`, `game_status`, `standings` and a few helpers. |
| `card.py`, `deck.py` | A card (rank, suit, numeric value, equality and hashing) and a 52-card deck. |
| `player.py` | `Player` (name, chips, hand, state) and the `PlayerStates` enum. |
| `action.py` | `ActionType` and `Action`: the one language the engine and every player use. |
| `engine.py` | The rules: blinds, betting, legal actions, pots, the public action log, and `build_snapshot`, the only thing a bot ever sees. |
| `game.py` | Runs a hand: streets, betting rounds, showdown, events for the screen. |
| `evaluator.py` | Hand ranking. A hand's score is a tuple, so two hands compare with `>`. Best 5 of 7 cards. |
| `probability.py` | Monte Carlo win probability from a player's own cards and the board. |
| `personality.py` | The five personalities as frozen data (tightness, aggression, bet size, bluffiness...). |
| `strategy.py` | Pot odds, position, thresholds and `choose_action` (the non-bluffing decision). |
| `opponent_model.py` | Per-opponent statistics with smoothing, built only from public actions. |
| `draws.py` | Flush draws and straight draws. |
| `bluffing.py` | Bluff mathematics (expected value, break-even fold chance) and the bluff decision. |
| `bots.py` | `CallBot` (test opponent) and `StrategyBot` (the real computer player). |
| `human.py`, `cli.py` | Keyboard input for the human, and all text formatting and printing. |
| `test_*.py`, `helper.py`, `testing_bots.py` | The tests and their helpers. |
| `measure_bluffs.py` | A measurement script, not a test. |

#### Design decisions

**The information boundary.** The engine knows every card, but a player only receives a
snapshot: its own hole cards, the board, stacks, bets, positions, the legal actions and a
copy of the public action log. No snapshot contains another player's cards or any object
that could reach them. The bot modules never import the engine. Tests check that no other
player's card appears anywhere in a snapshot or on the screen, and every decision in the
stress tests is checked the same way while the game runs.

**Engine, game loop and players are separate.** The engine enforces the rules, the game
loop only asks "whose turn" and applies the answer, and a player only returns an `Action`.
Nothing but `cli.py` and `human.py` prints, which keeps the rest testable.

**Hand evaluation.** `evaluate_5` returns `(category, tiebreakers)`. Python compares tuples
left to right, so ranking, kickers and ties need no special comparison code. Seven cards are
scored by taking the best of their 21 five-card hands, which avoids special cases. A test
deals 20,000 random seven-card hands and compares the category frequencies with the known
poker probabilities.

**Equity by simulation.** A bot deals random hands to its opponents and random cards to the
board many times and counts how often it wins (a tie counts as a share). It uses 100
simulations per decision, chosen from timing measurements. Opponents are modelled as random
hands, not ranges.

**Personality is data, not code.** One decision function reads a small frozen record:
how tight, how aggressive, how big its bets, how bluffy. Five presets give five styles
with no duplicated logic.

**Opponent model.** For each opponent a bot counts public facts: how often they enter pots,
raise, and fold to a bet. Each rate is smoothed,
`(events + 5 x prior) / (opportunities + 5)`, so a few observations do not mislead and
the estimate moves toward the real rate as evidence grows. Every bot keeps its own notes,
so two bots can read the same opponent differently.

**How a bot decides to bluff.** A bluff is considered only when the bot is checked to after
the flop and can bet. It must pass three gates before any randomness is used:
1. *Spot:* at least one opponent, no opponent already all-in, and the personality can bluff.
2. *Candidate:* its win chance is below its fair share (1 / players). A hand with showdown
   value is not bluffed.
3. *Profit:* the expected value must be positive.
   `EV = f x pot + (1 - f) x (equity_if_called x (pot + 2 x bet) - bet)`, where `f` is the
   chance that every opponent folds (the product of their learned fold rates, adjusted for
   bet size).

If all three pass, the bot bluffs with probability `bluffiness x score`. The score combines how far the expected fold
chance is above break-even, how few opponents remain, and how consistent the bot's earlier
betting in the hand was; a draw adds a bonus (a semi-bluff). Bluffs are never bigger
than half the pot, because a smaller bet needs fewer folds to break even. After a bluff is called, the caller's
estimated fold chance is cut, so a pure bluff is usually abandoned while a real draw may fire again.
Every decision stores a plain-text reason, shown in `--explain` mode.

**Testing.** The tests cover each module with hand-computed expected values, plus stress
runs in which thousands of hands are played by strategy bots, random bots and all-in bots.
After every hand the stress tests check that the pot is empty and no chips were created or
lost. Random behaviour is always seeded so that a failure can be replayed exactly.
There are total of 890 tests in the program.

#### Measured behaviour

bot    bluffiness    bluff hands    per 100    bluffs    won pot    net chips
Nitpick    0.05    0    0.0       0        0      -3852
Shark    0.30    6    2.0       6        2       5143
Callie    0.05    1    0.3       1        1       1838
Wildcard    0.60    16      5.3      18        5       4269
Dusty    0.25    7      2.3       7        5      -7398
30 hands contained a bluff, out of 1500 bot-hands

#### Known limitations

- No side pots: a short all-in winner can collect more than they could match. Chips are
  always conserved.
- A short all-in raise reopens the betting for the others.
- With two players the simple blind rule is used, not the standard heads-up rule.
- Position uses the post-flop order on every street.
- Equity is computed against random hands, not against estimated ranges.
- Bots bluff only when checked to after the flop. They do not bluff-raise, slow-play or
  re-raise as a bluff.
- The bluff mathematics assumes at most one caller and independent opponents.
- A bot learns only from the hands it sees; hands in which it was not dealt in are not
  counted.
- `--explain` shows how strong a bot thinks its hand is, so it is a demo mode only.
- `--show-all` shows all the cards of the bots at the end of the game.

#### Possible improvements

Side pots, opponent hand ranges, bluff-raising and bluff-catching, faster seven-card
evaluation, and saving opponent statistics between sessions.