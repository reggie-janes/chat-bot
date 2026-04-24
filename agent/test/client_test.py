import pytest

from ..client import load_models


def test_load_models_strips_comments_and_blanks(tmp_path):
    path = tmp_path / "models.txt"
    path.write_text(
        "# top comment\n"
        "\n"
        "foo/bar:free\n"
        "   # indented comment\n"
        "baz/qux:free  # trailing comment\n"
        "\n"
    )
    assert load_models(path) == ["foo/bar:free", "baz/qux:free"]


def test_load_models_empty_raises(tmp_path):
    path = tmp_path / "models.txt"
    path.write_text("# only a comment\n\n")
    with pytest.raises(SystemExit):
        load_models(path)


def test_load_models_missing_file_raises(tmp_path):
    path = tmp_path / "nonexistent.txt"
    with pytest.raises(SystemExit):
        load_models(path)
