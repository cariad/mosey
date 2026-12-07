"""Unit tests for the `MoseyStep.__repr__` function."""

from mosey.mosey_step import MoseyStep


def test_repr(step: MoseyStep) -> None:
    """The canonical string representation is meaningful."""
    assert repr(step) == "<Step 'documents/foo.txt'>"
