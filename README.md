# Castle Math

Chess where you answer a math question before each move.

- Play the computer (two strengths) or a friend on the same screen
- Topics: multiplication and division, order of operations, negative numbers, fractions, solving for x, or a mix
- 120 checkmate puzzles: win in one, two, or three moves
- Games: pawn race, points battle, king of the hill, three-check, or full chess
- Small squares show how hard each piece's question is
- In points battle, players work out their own score on every capture
- No login and no data collected. The current game is saved only in the player's browser.

## Run it

Open `index.html` in a browser. There is nothing to install or build.

## Files

- `index.html`: the game, including the questions and the computer player
- `teachers.html`, `privacy.html`, `pages.css`: the teacher guide, privacy page and their styles
- `chess.js`: chess rules, version 0.10.3 by Jeff Hlywa, with one small addition for the computer player
- `besley.woff2`, `atkinson.woff2`: the fonts
- `LICENSES.txt`: licenses for chess.js, the chess pieces and the fonts

## Tests

`tests/test_castle_math.py` plays the real page in a browser: chess rules, questions, typed answers, saved games, screen sizes and random play.

    pip install playwright
    playwright install chromium
    python tests/test_castle_math.py

Run it after every change. Add a word to run only matching tests, such as `python tests/test_castle_math.py typed`.

Built with help from Claude.
