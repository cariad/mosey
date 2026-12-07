"""Fixtures for the unit tests of the `MoseyStep` class."""

from pathlib import Path

from pytest import fixture

from mosey.mosey_step import MoseyStep


@fixture
def step() -> MoseyStep:
    """Return a `MoseyStep` with known values for testing."""
    return MoseyStep(
        "foo.txt",
        "documents/foo.txt",
        Path("stuff"),
    )
