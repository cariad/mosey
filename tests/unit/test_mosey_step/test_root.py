"""Unit tests for the `MoseyStep.root` attribute."""

from pathlib import Path

from mosey.mosey_step import MoseyStep


def test_root(step: MoseyStep) -> None:
    """The root is assigned during initialisation."""
    assert step.root == Path("stuff")
