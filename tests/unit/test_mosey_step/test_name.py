"""Unit tests for the `MoseyStep.name` attribute."""

from mosey.mosey_step import MoseyStep


def test_name(step: MoseyStep) -> None:
    """The name is assigned during initialisation."""
    assert step.name == "foo.txt"
