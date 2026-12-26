import unittest
from copy import deepcopy

from analysis.calculations import dashboard_data, elo_rankings
from elo_testing.predictive import walk_forward


def day(day_id, date, row, team1, team2, score1, score2, mvp):
    return {
        "id": day_id,
        "date": date,
        "excel_row": row,
        "year": int(date[:4]),
        "teams": {"team1": team1, "team2": team2},
        "score": {"team1": score1, "team2": score2},
        "games": [{
            "type": "Test",
            "team1_score": score1,
            "team2_score": score2,
            "winner": 1 if score1 > score2 else 2 if score2 > score1 else 0,
        }],
        "awards": {"mvp": mvp, "clown": None},
        "warnings": [],
    }


class EloHistoryTests(unittest.TestCase):
    def setUp(self):
        self.days = [
            day("day-1", "2025-01-01", 2, ["A"], ["B"], 1, 0, "A"),
            day("day-2", "2025-01-02", 3, ["B"], ["C"], 0, 1, "C"),
        ]

    def test_snapshots_include_every_player_before_and_after_each_day(self):
        data = dashboard_data(self.days, [])
        history = data["elo_history"]
        self.assertEqual([row["day_id"] for row in history["days"]], ["day-1", "day-2"])
        self.assertEqual(set(history["players"]), {"A", "B", "C"})
        for snapshot in history["days"]:
            self.assertEqual({row["name"] for row in snapshot["players"]}, {"A", "B", "C"})

        first = {row["name"]: row for row in history["days"][0]["players"]}
        self.assertEqual(first["C"]["pre_rating"], 1500)
        self.assertEqual(first["C"]["post_rating"], 1500)
        self.assertEqual(first["C"]["appearances_before"], 0)
        self.assertFalse(first["C"]["participated"])
        first_day = history["days"][0]
        expected = 1 / (1 + 10 ** (-first_day["rating_difference"] / 400))
        self.assertAlmostEqual(first_day["predicted_team1_win_probability"], expected, places=14)
        self.assertNotEqual(first["A"]["post_rating"], first["A"]["pre_rating"])
        self.assertNotEqual(
            first["A"]["post_performance_adjusted_rating"],
            first["A"]["pre_performance_adjusted_rating"],
        )

    def test_nonparticipants_are_unchanged_and_pre_day_values_exclude_current_result(self):
        history = dashboard_data(self.days, [])["elo_history"]
        first = {row["name"]: row for row in history["days"][0]["players"]}
        second = {row["name"]: row for row in history["days"][1]["players"]}
        self.assertEqual(second["A"]["pre_rating"], first["A"]["post_rating"])
        self.assertEqual(second["A"]["post_rating"], second["A"]["pre_rating"])
        self.assertEqual(second["C"]["pre_rating"], 1500)
        self.assertEqual(second["C"]["pre_performance_adjusted_rating"], 1500)
        self.assertEqual(second["C"]["appearances_before"], 0)
        self.assertNotEqual(second["C"]["post_rating"], second["C"]["pre_rating"])
        self.assertEqual(history["days"][1]["actual_outcome"], "team2")

    def test_snapshots_are_reproducible_and_rankings_keep_the_existing_shape(self):
        first = dashboard_data(self.days, [])
        second = dashboard_data(list(reversed(self.days)), [])
        self.assertEqual(first["elo_history"], second["elo_history"])
        self.assertEqual(first["rankings"], second["rankings"])
        self.assertEqual(elo_rankings(self.days), first["rankings"]["all"])
        self.assertEqual(
            [(row["name"], row["score"]) for row in elo_rankings(self.days)],
            [("A", 1584), ("C", 1574), ("B", 1395)],
        )
        self.assertEqual(
            set(first) - {"elo_history"},
            {"metadata", "summary", "days", "warnings", "stats", "rankings",
             "game_types", "chemistry", "awards"},
        )

    def test_experiments_are_read_only_and_never_use_same_day_outcome(self):
        history = dashboard_data(self.days, [])["elo_history"]
        original = deepcopy(history)
        first_run = walk_forward(history)
        changed = deepcopy(history)
        changed["days"][1]["actual_team1_outcome_value"] = 1
        second_run = walk_forward(changed)
        self.assertEqual(history, original)
        self.assertEqual(first_run["predictions"][1]["predictions"], second_run["predictions"][1]["predictions"])


if __name__ == "__main__":
    unittest.main()
