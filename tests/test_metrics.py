import pytest

from metrics import (
    percentile,
    summarize,
    distance,
    bandwidth_kbps,
    percentage,
    improvement_percent,
    position_error,
    interpolate_position,
)


def test_percentile():
    assert percentile([0, 10, 20, 30, 40], 95) == pytest.approx(38)


def test_empty_percentile():
    assert percentile([], 95) == 0


def test_invalid_percentile():
    with pytest.raises(ValueError):
        percentile([1, 2, 3], 101)


def test_summary():
    result = summarize([10, 20, 30])

    assert result["count"] == 3
    assert result["mean"] == 20
    assert result["median"] == 20
    assert result["max"] == 30
    assert result["p95"] == pytest.approx(29)


def test_empty_summary():
    assert summarize([])["count"] == 0
    assert summarize([])["mean"] == 0


def test_distance():
    assert distance(
        {"x": 0, "y": 0},
        {"x": 3, "y": 4},
    ) == 5


def test_bandwidth():
    assert bandwidth_kbps(1000, 1) == 8


def test_zero_duration():
    assert bandwidth_kbps(1000, 0) == 0


def test_percentage():
    assert percentage(5, 100) == 5


def test_improvement():
    assert improvement_percent(20, 10) == 50


def test_zero_baseline():
    assert improvement_percent(0, 0) is None


def test_position_error():
    rendered = {
        1: {"x": 0, "y": 0},
        2: {"x": 10, "y": 10},
    }

    authoritative = {
        1: {"x": 3, "y": 4},
    }

    assert position_error(rendered, authoritative) == [5]


def test_interpolate_position():
    result = interpolate_position(
        {"x": 0, "y": 0},
        {"x": 100, "y": 200},
        0.5,
    )

    assert result == {"x": 50, "y": 100}
