import pytest

from pdv_india import config
from pdv_india.us_check import run

needs_us = pytest.mark.skipif(not (config.RAW / "us" / "vix_history.csv").exists(), reason="US data not here")


@pytest.fixture(scope="module")
def result():
    return run()


@needs_us
def test_scores_are_close_to_the_paper(result):
    s = result["scores"]
    assert s["train_r2"] == pytest.approx(0.946, abs=0.005)
    assert s["test_r2"] == pytest.approx(0.855, abs=0.015)


@needs_us
def test_signs_match_the_paper(result):
    p = result["params"]
    assert p["beta0"] > 0 and p["beta1"] < 0 and 0 < p["beta2"] < 1


@needs_us
def test_no_days_lost_after_2000(result):
    assert result["missing"] == []
