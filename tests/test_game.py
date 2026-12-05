"""Rules only. No server and no database."""

import pytest

from game import Accepted, Hint, Rejected, Status, Unchanged, judge, new_game


def play(secret, *guesses):
    game = new_game("g", secret)
    verdict = None
    for raw in guesses:
        verdict = judge(game, raw)
        if isinstance(verdict, Accepted):
            game = verdict.game
    return game, verdict


@pytest.mark.parametrize(
    "gap, hint",
    [(1, Hint.Hot), (5, Hint.Hot), (6, Hint.Warm), (15, Hint.Warm), (16, Hint.Cold), (49, Hint.Cold)],
)
def test_hint_bands_on_both_sides(gap, hint):
    for side in (1, -1):
        game, verdict = play(50, str(50 + side * gap))
        assert isinstance(verdict, Accepted)
        assert game.hint is hint and game.status is Status.playing and game.tries_left == 2


def test_exact_guess_wins_with_no_hint():
    game, _ = play(42, "42")
    assert game.status is Status.won and game.hint is None and game.tries_left == 2


@pytest.mark.parametrize("raw", ["A", "", " ", "4.5", "-3", "0", "101", "1e2", "٣"])
def test_bad_input_is_rejected_and_costs_nothing(raw):
    game = new_game("g", 50)
    assert isinstance(judge(game, raw), Rejected)
    assert game.tries_left == 3


@pytest.mark.parametrize("raw", ["1", "100", " 7 "])
def test_bounds_and_whitespace_are_accepted(raw):
    assert isinstance(judge(new_game("g", 50), raw), Accepted)


def test_three_misses_lose_then_nothing_changes():
    game, _ = play(50, "1", "2", "3")
    assert game.status is Status.lost and game.tries_left == 0
    assert isinstance(judge(game, "50"), Unchanged)


def test_judge_does_not_mutate_the_game():
    game = new_game("g", 50)
    judge(game, "10")
    assert game.tries_left == 3 and game.hint is None
