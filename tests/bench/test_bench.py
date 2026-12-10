# SPDX-License-Identifier: GPL-3.0-only
import json
import subprocess
from pathlib import Path
from typing import cast

import pytest

from bench_cases import Score, differences, measure, traced, worse
from sara_draw.geometry import path as drawn

SCORE = Path(__file__).with_name("score.json")
UPDATE_HINT = "if it only got better: uv run pytest tests/bench --update-score"
REPOSITORY = SCORE.parents[2]


def recorded_score() -> dict[str, Score]:
    if not SCORE.exists():
        return {}
    # Only --update-score writes the file, from a dict[str, Score]; a hand edit that breaks the
    # shape fails the comparison in the test below.
    text = SCORE.read_text(encoding="utf-8")
    return cast("dict[str, Score]", json.loads(text))  # motivo: written by --update-score


def test_bench_matches_the_recorded_score(request: pytest.FixtureRequest) -> None:
    recorded, measured = recorded_score(), measure()
    if request.config.getoption("--update-score") is True:
        refused = worse(recorded, measured)
        assert not refused, "the score only goes down:\n" + "\n".join(refused)
        text = json.dumps(measured, indent=2, sort_keys=True) + "\n"
        _ = SCORE.write_text(text, encoding="utf-8")
        recorded = measured
    changes = "\n".join(differences(recorded, measured))
    assert measured == recorded, f"bench differs from score.json:\n{changes}\n{UPDATE_HINT}"


def test_bench_is_deterministic() -> None:
    assert measure() == measure()


def test_a_closed_path_is_traced_back_to_its_start() -> None:
    triangle = drawn.polygon([(0, 0), (4, 0), (0, 4)])
    assert traced(triangle) == ((0, 0), (4, 0), (0, 4), (0, 0))


def test_an_open_path_is_traced_to_its_end() -> None:
    corner = drawn.Path().move_to(0, 0).line_to(4, 0).line_to(4, 4)
    assert traced(corner) == ((0, 0), (4, 0), (4, 4))


def test_differences_say_worse_and_better() -> None:
    recorded = {"star": {"orphans": 2, "l_corners": 1}}
    measured = {"star": {"orphans": 3, "l_corners": 0}}
    assert differences(recorded, measured) == [
        "star.l_corners: 1 -> 0 (better)",
        "star.orphans: 2 -> 3 (worse)",
    ]


def test_the_ratchet_refuses_only_what_got_worse() -> None:
    recorded = {"star": {"orphans": 2}, "wave": {"thickness": 5}}
    measured = {"star": {"orphans": 1}, "wave": {"thickness": 6}, "new": {"orphans": 0}}
    assert worse(recorded, measured) == ["wave.thickness: 5 -> 6 (worse)"]


def test_a_metric_that_did_not_exist_is_new_not_worse() -> None:
    assert differences({}, {"star": {"orphans": 4}}) == ["star.orphans: None -> 4 (new)"]
    assert worse({}, {"star": {"orphans": 4}}) == []


def test_the_ratchet_refuses_a_case_or_metric_that_disappears() -> None:
    # Regression (audit A3, 01/11): dropping a metric or renaming a case hid a regression.
    recorded = {"star": {"orphans": 0, "l_corners": 0}, "wave": {"thickness": 0}}
    measured = {"star": {"orphans": 0}}
    assert worse(recorded, measured) == [
        "star.l_corners: 0 -> None (gone)",
        "wave.thickness: 0 -> None (gone)",
    ]


def _git(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603  # motivo: fixed git arguments, no shell
        ["git", *arguments],  # noqa: S607  # motivo: git from PATH, as the gate runs it
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=False,
    )


def committed_score() -> dict[str, Score]:
    """The score of the commit under this change: HEAD when score.json has uncommitted edits,
    the parent of HEAD otherwise (the CI checks out the commit itself, and needs depth 2).
    """
    edited = _git("diff", "--quiet", "HEAD", "--", "tests/bench/score.json").returncode != 0
    base = "HEAD" if edited else "HEAD~1"
    shown = _git("show", f"{base}:tests/bench/score.json")
    assert shown.returncode == 0 or "exists on disk, but not in" in shown.stderr, shown.stderr
    if shown.returncode != 0:
        return {}
    return cast("dict[str, Score]", json.loads(shown.stdout))  # motivo: a committed score.json


def test_the_score_is_never_worse_than_the_committed_one() -> None:
    # Regression (audit A3, 01/11): editing or deleting score.json by hand let a regression in.
    refused = worse(committed_score(), measure())
    assert not refused, "worse than the committed score:\n" + "\n".join(refused)
