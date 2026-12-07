---
icon: lucide/file-symlink
---

# Symlinks

Mosey yields a symlink as a file, regardless of what it points to, and never walks into one, as described in [walk order](walk-order.md#behaviour-you-might-not-expect).

[`Step.is_symlink`][mosey.Step.is_symlink] tells you whether a step is a symlink, [`Step.is_file`][mosey.Step.is_file] tells you whether it's a file or leads to one, and [`Mosey.ignore_symlinks`][mosey.Mosey.ignore_symlinks] leaves symlinks out of the walk altogether.

For example, this walker never yields a symlink:

```python
from mosey import Mosey

builder = Mosey()
builder.ignore_symlinks()
walker = builder.build()
```

## Rules

- [`Step.is_symlink`][mosey.Step.is_symlink] is `True` for a symlink, whatever it points to, even if its target doesn't exist.
- `is_symlink` describes the file itself, as it was when the walk read its directory, never what it points to.
- [`Step.is_file`][mosey.Step.is_file] is `True` for a file, and for a symlink that leads to a file, even through other symlinks.
- `is_file` is `False` for a broken symlink, and for a symlink that leads to anything else, like a directory, a FIFO, a socket, or a device.
- A symlink is broken when nothing exists where it leads, including when its target goes through a file, like `notes.txt/x`.
- A step that isn't a symlink is always a file, so its `is_file` is `True`, as it was when the walk read its directory.
- A symlink is followed the first time you read its `is_file`, and the answer is kept.
- When a symlink can't be followed for any reason except that it's broken, reading `is_file` raises an `OSError`, like a `PermissionError` when permissions deny it. The error isn't kept, so the next read tries again.
- When a walker ignores symlinks, it never yields one, and no line in an [ignore-file](ignore-files.md) or [pattern](default-and-overriding-patterns.md) of any weight can re-include one.
- Ignoring symlinks changes what's yielded, not where the walk goes:
    - When the directory you walk is itself a symlink to a directory, Mosey still walks it.
    - Mosey still reads a symlinked [ignore-file](ignore-files.md) through the link, but never yields it.

## Example

!!! success "Microsoft Windows"

    On Windows, a junction (what `mklink /J` makes) isn't a symlink. Mosey walks into a junction like any other directory, even when it ignores symlinks, and a file inside one is a symlink only if it's one itself.

    These conventions aside, **Mosey supports Windows as a first-class platform**. Every code change is tested on Linux, macOS, *and* Windows, for compatibility and feature parity.

Take a directory with these files, subdirectories and symlinks:

```text
root/
├── current -> releases/v2/
├── missing -> nowhere.txt
├── notes.txt
├── readme.md -> notes.txt
└── releases/
    └── v2/
        └── app.py
```

Nothing named `nowhere.txt` exists, so `missing` is a broken symlink.

A walker that doesn't ignore symlinks yields every file, symlinks included, in the usual [walk order](walk-order.md):

| Path                 | `is_symlink` | `is_file` | Why                                                                                                          |
| -                    | -            | -         | -                                                                                                            |
| `current`            | `True`       | `False`   | It's a symlink to a directory, so it's yielded as a file and never walked into, but it doesn't lead to a file. |
| `missing`            | `True`       | `False`   | A broken symlink is yielded like any other, but leads to nothing.                                            |
| `notes.txt`          | `False`      | `True`    | It's a file.                                                                                                 |
| `readme.md`          | `True`       | `True`    | It's a symlink to a file.                                                                                    |
| `releases/v2/app.py` | `False`      | `True`    | It's a file, reached through the `releases` directory, not `current`.                                        |

The walker above, which ignores symlinks, yields only these files:

```text
notes.txt
releases/v2/app.py
```

## Behaviour you might not expect

- **A symlinked ignore-file that can't be read still stops the walk**, even when the walker ignores symlinks, because Mosey still reads it. For example, a broken symlink named like the ignore-file raises an `OSError`, as described in [ignore-files](ignore-files.md#behaviour-you-might-not-expect).
- **Only symlinks are ignored.** A hard link is a file like any other, and so is a macOS Finder alias, so Mosey yields them both, with `is_symlink` set to `False` and `is_file` set to `True`.
- **A symlink loop isn't broken.** A symlink that leads back to itself, directly or through other symlinks, can't be followed, so reading its `is_file` raises an `OSError`.
- **`is_file` follows a symlink anywhere.** A symlink that leads outside the directory you walk, or to a file that an [ignore-file](ignore-files.md) or [pattern](default-and-overriding-patterns.md) leaves out, is still `True`.
- **`True` doesn't mean you can read the file.** In a directory that can be listed but not searched, a file's `is_file` is `True`, because it comes from the listing, but reading a symlink's raises a `PermissionError`. On Linux and macOS, that's a directory with read but not execute permission.
- **A symlink's `is_file` can be read long after the walk.** It's followed when you first read it, so it describes the symlink as it is then, and a relative root is found from the working directory at that moment.
