"""Unit tests for the `MoseyStep.is_file` property."""

import errno
import os
import sys
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path

from pytest import mark, param, raises

from mosey.mosey_step import MoseyStep
from tests.file_system_helpers import (
    make_broken_symlink,
    make_directory,
    make_fifo,
    make_file,
    make_junction,
    make_nothing,
    make_socket,
    make_symlink_loop,
    make_symlink_to_directory,
    make_symlink_to_file,
    symlink_target,
)
from tests.markers import (
    needs_fifos,
    needs_junctions,
    needs_posix_permissions,
    needs_symlinks,
    needs_unix_sockets,
)
from tests.timeouts import alarm


def symlink_step(link: Path) -> MoseyStep:
    """Return a `MoseyStep` for a symlink, as a walk of its directory would yield it.

    Args:
        link: Path to the symlink.

    Returns:
        The step.
    """
    return MoseyStep(
        link.name,
        link.name,
        link.parent,
        is_symlink=True,
    )


IS_FILE_CASES = [
    param(make_file, True, id="file"),
    param(make_symlink_to_file, True, id="symlink-to-file"),
    param(make_nothing, False, id="nothing"),
    param(make_broken_symlink, False, id="broken-symlink"),
    param(make_directory, False, id="directory"),
    param(make_symlink_to_directory, False, id="symlink-to-directory"),
    param(make_junction, False, marks=needs_junctions, id="junction"),
    param(make_fifo, False, marks=needs_fifos, id="fifo"),
    param(make_socket, False, marks=needs_unix_sockets, id="socket"),
]
"""How to make each kind of target, and whether a symlink to it is a file."""


@needs_symlinks
@mark.parametrize(("make", "expect"), IS_FILE_CASES)
def test_is_file(
    tmp_path: Path,
    make: Callable[[Path], None],
    expect: bool,
) -> None:
    """A symlink is a file when it leads to one, even through other symlinks."""
    link = tmp_path / "link"
    target = symlink_target(link)
    make(target)

    # Windows has distinct file and directory symlinks, and a link doesn't change its
    # kind to suit its target.
    link.symlink_to(target, target_is_directory=target.is_dir())

    step = symlink_step(link)

    # Opening a FIFO waits for a writer, which here would be never. Following a symlink
    # should never open its target, but if it does, the alarm fails the test rather than
    # hangs it.
    guard = (
        alarm(1, "Waited for the FIFO to be opened for writing")
        if make is make_fifo
        else nullcontext()
    )

    with guard:
        assert step.is_file is expect


@needs_symlinks
@mark.parametrize(
    ("make", "change", "expect"),
    [
        param(make_broken_symlink, make_file, False, id="broken-then-file"),
        param(make_symlink_to_file, Path.unlink, True, id="file-then-broken"),
    ],
)
def test_is_file__cached(
    tmp_path: Path,
    make: Callable[[Path], None],
    change: Callable[[Path], None],
    expect: bool,
) -> None:
    """A symlink is followed once, and the answer is kept even if its target changes."""
    link = tmp_path / "link"
    make(link)
    step = symlink_step(link)

    assert step.is_file is expect

    change(symlink_target(link))

    assert step.is_file is expect


@needs_symlinks
@needs_posix_permissions
def test_is_file__denied(tmp_path: Path) -> None:
    """`PermissionError` is raised when permissions deny following a symlink.

    The error isn't kept, so the next read tries again.
    """
    parent = tmp_path / "parent"
    parent.mkdir()
    make_file(parent / "target")

    link = tmp_path / "link"
    link.symlink_to(parent / "target")
    step = symlink_step(link)

    # Read and write but not search ("execute"), so nothing beneath the parent can be
    # `stat`-ed.
    parent.chmod(0o600)

    try:
        with raises(PermissionError) as raised:
            _ = step.is_file

    finally:
        # Restore access so the next read can follow the symlink, and so pytest can
        # clean up `tmp_path`.
        parent.chmod(0o700)

    assert raised.value.errno == errno.EACCES
    assert raised.value.filename == os.fspath(step.path)

    # The error describes only the symlink, and isn't chained to anything that the
    # step did before following it.
    assert raised.value.__context__ is None

    assert step.is_file is True


@needs_symlinks
@mark.skipif(sys.platform == "win32", reason="Windows has no /dev/null")
def test_is_file__device(tmp_path: Path) -> None:
    """A symlink to a device isn't a file.

    Only the root user can create a device, so this uses the one every Linux and macOS
    system has: "/dev/null", a character device.
    """
    link = tmp_path / "link"
    link.symlink_to("/dev/null")

    assert symlink_step(link).is_file is False


@needs_symlinks
def test_is_file__lazy(tmp_path: Path) -> None:
    """A symlink isn't followed until `is_file` is read."""
    link = tmp_path / "link"
    make_broken_symlink(link)
    step = symlink_step(link)

    make_file(symlink_target(link))

    assert step.is_file is True


def test_is_file__not_a_symlink(tmp_path: Path) -> None:
    """A step that isn't a symlink is a file, without anything being looked up."""
    # Nothing exists at the step's path, so if it were looked up, it wouldn't be a file.
    step = MoseyStep(
        "foo.txt",
        "foo.txt",
        tmp_path,
    )

    assert step.is_file is True


@needs_symlinks
def test_is_file__symlink_loop(tmp_path: Path) -> None:
    """`OSError` is raised when a symlink is a loop, which isn't broken."""
    link = tmp_path / "link"
    make_symlink_loop(link)

    with raises(OSError) as raised:
        _ = symlink_step(link).is_file

    # Exactly `OSError`, and not a subclass like `FileNotFoundError`: something exists
    # at the path, but it can't be resolved.
    assert type(raised.value) is OSError


@needs_symlinks
def test_is_file__through_a_file(tmp_path: Path) -> None:
    """A symlink is broken when its target goes through a file."""
    make_file(tmp_path / "file")

    link = tmp_path / "link"
    link.symlink_to(Path("file", "x"))

    assert symlink_step(link).is_file is False
