# Field Days

Field Days is a Flask dashboard and static GitHub Pages site for player, team, game-series, award, and Elo statistics.

## Source of truth

`Field_Days.xlsx` is read-only input to the application. Only its `Days` worksheet is used. The other workbook tabs are ignored; the app calculates the summaries from the day records each time it loads the data.

Each `Game N` entry has the form `Game type (sets won-sets lost)`. For example, `PK's (3-2)` means Team 1 won a best-of-five series, earned one point toward the field-day score, and won three sets to Team 2's two. The workbook `Score` is the field-day result and should match the number of series won by each team. The loader flags mismatches and ties for review.

## Run locally

Install dependencies, then start Flask:

```bash
python3 -m pip install -r requirements.txt
python3 app.py
```

Open `http://127.0.0.1:5001`. Flask checks the workbook's modification time every minute, and the **Refresh data** button checks immediately. A successful save loads the new records; a failed read leaves the last displayed data in place. The app does not write to the workbook.

## GitHub Pages

The static site in `docs/` uses the same dashboard and calculation code. To build a local Pages preview:

```bash
python3 build_dashboard.py
python3 -m http.server 8000 --directory docs
```

Open `http://127.0.0.1:8000`. The build reads `Days` and writes the generated `docs/data/dashboard.json` file; it never changes the Excel workbook.

The GitHub Actions workflow rebuilds the JSON from `Days` and deploys `docs/` to GitHub Pages on pushes to `main` and manual workflow dispatches. In repository settings, set **Pages → Build and deployment → Source** to **GitHub Actions**. After merging this branch to `main`, each update to the workbook and/or app will rebuild and publish the site.

## Dashboard sections

- **Overview:** season totals, yearly day outcomes, current Elo leaders, and recent records.
- **Player stats:** all-time and season tables with days, game points, set records by game type, and awards.
- **Elo rankings:** all-time or season-specific roster-adjusted Elo ratings.
- **Game types:** series win-loss records and set scores by player.
- **Teammates:** pair results, days played together, win rate, and each player's share of the other's field days.
- **Game history:** searchable and filterable field-day records with all series results and awards.
- **Awards:** MVP and Clown of the Match leaderboards.

## Calculation conventions

- Day wins and losses and Elo outcomes use the `Score` field. A tied score is shown as a data warning; the Elo calculation treats it as a half result until corrected.
- Overall `Games` totals add each day score to the player's points for and against, preserving the current Stats-sheet meaning.
- Per-type records show individual set wins and losses from the parenthesized score. The Game Types section also shows the series result once per `Game N` entry.
- Elo starts players at 1500, uses a K-factor of 24, compares the average rating of each roster, and divides the rating change by the square root of roster size. All-time Elo runs chronologically; each season's rating starts at 1500.
- Teammate comparisons show the sample size alongside pair win rate; they are descriptive and do not adjust for opponents or roster balance.

## Data entry checks

The app reports tied day scores, ties inside a series, missing game results, day-score/series-total mismatches, and award recipients outside the listed rosters. It also rejects missing required day fields, malformed scores, duplicated names within a roster, and players listed on both teams. Repeated dates are allowed because multiple field days may occur on the same date.
