# Field Days

Because my friends and I are too competitive

Flask dashboard and static GitHub Pages site for soccer statistics. The `Field_Days.xlsx` file is the input and source of truth; the dashboard recreates the app's dynamic statistics and history views.

## Data

Each `Game N` entry is a game type followed by the score recorded in parentheses. For example, `PK's (3-2)` means the first listed team won the penalty kicks' best of 5 by score of 3-2. A matchup winner contributes one point to the field-day score.

The loader flags tied field-day scores, tied matchup scores, missing game results, mismatches between the `Score` column and recorded game results, and award recipients outside the listed rosters.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. The local Flask app reads the workbook when serving and can refresh its loaded data. It never writes to the workbook.

## GitHub Pages

GitHub Pages serves the static app from `docs/`; `docs/data/dashboard.json` is built from the `Days` worksheet. Run `python build_dashboard.py` after changing the workbook, then commit the generated JSON with the app changes. The GitHub Actions workflow deploys `docs/` on pushes to `main`.

## Dashboard sections

- **Overview:** Field-day counts, players, game entries, awards, yearly trends, Elo chart, and recent history.
- **Player Stats:** Days, game scores, per-game-type score records, and awards, with season filters.
- **Game Types:** Player matchup records and aggregate scores by game type.
- **Elo Rankings:** Opponent-adjusted Elo model, rating history, and performance columns.
- **Teammates:** Shared-day counts and field-day records for player pairs.
- **Game History:** Searchable, filterable dates, team labels, scores, game results, and awards.
- **Awards:** MVP and Clown of the Match leaderboards.
