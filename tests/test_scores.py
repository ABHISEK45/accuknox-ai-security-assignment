import pytest

import scores


def test_average_and_chart(api_url, tmp_path, capsys):
    out_png = tmp_path / "chart.png"
    scores.main(["--api-url", f"{api_url}/students", "--out", str(out_png)])
    out = capsys.readouterr().out

    # 10 valid scores: (88+92+67+75+54+81+95+70+61+79) / 10 = 76.2
    assert "Average score: 76.2" in out
    assert "Skipped 3 invalid record(s)" in out
    assert out_png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_validation_rules():
    valid, skipped = scores.parse_scores([
        {"name": "A", "score": "80"},
        {"name": "B", "score": -1},
        {"name": "C", "score": float("nan")},
        {"name": "D", "score": True},
        {"name": "E"},
        "not a dict",
    ])
    assert [(s.name, s.score) for s in valid] == [("A", 80.0)]
    assert len(skipped) == 5


def test_empty_dataset_is_an_error():
    with pytest.raises(ValueError):
        scores.summarize([])
