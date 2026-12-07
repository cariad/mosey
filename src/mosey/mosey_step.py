"""The `MoseyStep` class, which describes a file system object discovered by a walk.

This is an internal class for the `mosey` package. It isn't exported, and its shape can
change without notice. Callers annotate it with the `Step` protocol.

The walker constructs a `MoseyStep` for every file it yields, so this module is on the
hot path and favours speed over memory. This includes:

- Constructing a `MoseyStep` never validates its arguments.
- Constructing a `MoseyStep` never touches the file system.
- Values that the walker already has to hand are stored as plain attributes, even when
  that duplicates data, so callers don't need to parse values themselves.
- Anything that takes time to build, like `path`, or to look up, like `is_file`, is
  built or looked up on-demand then cached.
- Attributes are plain rather than read-only properties, which are slower to read. The
  `Step` protocol declares them as read-only properties, so type checkers still refuse
  to let callers change them.
"""

import os
from pathlib import Path
from stat import S_ISREG
from typing import Final, final


@final
class MoseyStep:
    """A file system object discovered by a walk.

    It's what the `Step` protocol describes, and pyright checks that it still matches
    wherever the walker yields one.

    The class is intentionally optimised for performance rather than memory or code
    redundancy. For example, the filename is stored twice; in `name` and part of
    `relative_as_posix`. We have those values anyway when we construct an instance, and
    "wasting" bytes on duplicate data means the caller spends less time parsing strings
    themselves.
    """

    __slots__ = (
        "_is_file",
        "_path",
        "is_symlink",
        "name",
        "relative_as_posix",
        "root",
    )

    _is_file: bool
    """Whether the symlink leads to a file.

    Never assigned for a step that isn't a symlink, and only assigned for a symlink when
    the `is_file` property looks it up.
    """

    _path: Path | None
    """The path to the object.

    `None` until it's constructed on-demand by the `path` property.
    """

    is_symlink: Final[bool]
    """Indicates whether or not the object is a symlink."""

    name: Final[str]
    """The object's filename."""

    relative_as_posix: Final[str]
    """The object's path relative to `root` as a POSIX-style string."""

    root: Final[Path]
    """The walk's root directory."""

    def __init__(
        self,
        name: str,
        relative_as_posix: str,
        root: Path,
        *,
        is_symlink: bool = False,
    ) -> None:
        """Initialise a `MoseyStep`.

        For performance, there's intentionally no validation that — for example — the
        `relative_as_posix` path describes the same filename as `name`.

        Arguments are trusted implicitly, and so this initialiser isn't intended to be
        called outside of the `mosey` package.

        Args:
            name: The object's filename.
            relative_as_posix: The object's path relative to `root` as a POSIX-style
                string.
            root: The walk's root directory.
            is_symlink: Whether or not the object is a symlink.
        """
        self._path = None
        self.is_symlink = is_symlink
        self.name = name
        self.relative_as_posix = relative_as_posix
        self.root = root

    def __repr__(self) -> str:
        """Return the canonical string representation of the step."""
        # Callers know this as a `Step`, so that's the name it goes by. A `Step` can't
        # be created by calling it, so the angle brackets show that this isn't a call.
        return f"<Step {self.relative_as_posix!r}>"

    @property
    def is_file(self) -> bool:
        """Whether the object is a file, or a symlink that leads to one.

        A symlink is looked up on-demand then cached. The rules are documented at
        https://cariad.github.io/mosey/symlinks/.

        Raises:
            OSError: When a symlink can't be followed for any reason except that it's
                broken.
        """
        # A walk yields only files and symlinks, so anything that isn't a symlink is a
        # file. What counts as a candidate? https://cariad.github.io/mosey/walk-order/
        if not self.is_symlink:
            return True

        # NOTE: The slot is left unassigned until a symlink is looked up, rather than
        # NOTE: assigned `None` in `__init__`, because every step is constructed but few
        # NOTE: are symlinks.
        # NOTE:
        # NOTE: Claude helped me benchmark both on Python 3.11 to 3.15 on arm64 macOS.
        # NOTE: Assigning `None` made each construction 2-5 nanoseconds (1.5-4%) slower,
        # NOTE: and more on newer Pythons; leaving it unassigned cost nothing. Assigning
        # NOTE: `True` or `None` to suit the step was 4-10 nanoseconds slower, and made
        # NOTE: walks of 50,000 files 1-2% longer on 3.13 and later. Having the walker
        # NOTE: pass the value in, by name, made walks 2-4% longer.
        try:
            return self._is_file
        except AttributeError:
            pass

        # We look the symlink up outside the `except` block above, so that an error it
        # raises isn't chained to the `AttributeError`, which would be misleading.
        #
        # Any error except a broken symlink's, like `PermissionError` or a symlink
        # loop's `OSError`, rises before anything is cached, so the next read tries
        # again.
        try:
            mode = os.stat(self.path).st_mode

        except (FileNotFoundError, NotADirectoryError):
            # The symlink is broken.
            #
            # When its target goes through a file (say, "README.md/docs"), POSIX
            # reports "not a directory" while Windows reports "not found". No object
            # exists at the target either way, so both mean the symlink is broken.
            self._is_file = False

        else:
            self._is_file = S_ISREG(mode)

        return self._is_file

    @property
    def path(self) -> Path:
        """Path to the file system object, built on-demand then cached."""
        # NOTE: Some reviewers critique this code reading the `_path` slot twice, and
        # NOTE: suggest loading the path into a local variable to read twice instead.
        # NOTE:
        # NOTE: Claude helped me benchmark both approaches on Python 3.11 to 3.14 on
        # NOTE: arm64 macOS: using a local variable was never faster, and was in fact
        # NOTE: 10-20% slower on 3.13+.
        if self._path is None:
            self._path = self.root / self.relative_as_posix
        return self._path
