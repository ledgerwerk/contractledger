from pathlib import Path

from examples.effect_aware.app import load_text, text_length


def test_text_length(tmp_path: Path) -> None:
    source = tmp_path / "sample.txt"
    source.write_text("ledger", encoding="utf-8")

    assert load_text(source) == "ledger"
    assert text_length(source) == 6
