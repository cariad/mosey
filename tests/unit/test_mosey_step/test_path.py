"""Unit tests for the `MoseyStep.path` property."""

from pathlib import Path

from mosey.mosey_step import MoseyStep


def test_path(step: MoseyStep) -> None:
    """The path is constructed from the root and relative path."""
    assert step.path == Path("stuff") / "documents" / "foo.txt"


def test_path__cached(step: MoseyStep) -> None:
    """The path is cached."""
    assert step.path is step.path


def test_path__lazy(step: MoseyStep) -> None:
    """The path isn't constructed during initialisation."""
    # I don't love that the test leans on hidden implementation, but it's an open-eyed
    # compromise over complexity.
    assert step._path is None  # pyright: ignore[reportPrivateUsage]
