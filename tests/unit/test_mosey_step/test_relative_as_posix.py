"""Unit tests for the `MoseyStep.relative_as_posix` attribute."""

from mosey.mosey_step import MoseyStep


def test_relative_as_posix(step: MoseyStep) -> None:
    """The relative path is assigned during initialisation."""
    assert step.relative_as_posix == "documents/foo.txt"
