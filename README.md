# Field Days

Field Days is a Flask dashboard and static GitHub Pages site for player, game-type, award, and Elo statistics. The `Days` worksheet in `Field_Days.xlsx` is the only workbook input and the source of truth; the dashboard recreates the statistics and history views in the app.

## Data interpretation

Each `Game N` entry is a game type followed by the score recorded in parentheses. For example, `PK's (3-2)` means the first listed team won that matchup and the score within it was 3-2. A matchup winner contributes one point to the field-day score. Team labels and score orientation are retained only in game history. Repeated dates are valid because multiple field days may happen on the same date.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. The local Flask app reads the workbook when serving and can refresh its loaded data. It never writes to the workbook.

## GitHub Pages

GitHub Pages serves the static app from `docs/`; `docs/data/dashboard.json` is built from the `Days` worksheet. Run `python build_dashboard.py` after changing the workbook, then commit the generated JSON with the app changes. The GitHub Actions workflow deploys `docs/` on pushes to `main` and manual workflow dispatches. In repository settings, select **Pages → Build and deployment → Source → GitHub Actions**.

## Dashboard sections

- **Overview:** field-day counts, players, game entries, awards, yearly trends, Elo chart, and recent history.
- **Player Stats:** days, game scores, per-game-type score records, and awards, with season filters.
- **Elo Rankings:** the existing opponent-adjusted Elo model, rating history, and performance columns.
- **Game Types:** player matchup records and aggregate scores by game type.
- **Teammates:** shared-day counts and field-day records for player pairs.
- **Game History:** searchable, filterable dates, team labels, scores, game results, and awards.
- **Awards:** MVP and Clown of the Match leaderboards.

All dashboard tables support sorting by column. The loader flags tied field-day scores, tied matchup scores, missing game results, mismatches between the `Score` column and recorded game results, and award recipients outside the listed rosters. Dates do not need to be unique.
