"""What saving a file safely must get right if the program crashes partway (boltons.atomic_save): write the new content to a temporary file and rename it into place, so the destination is always either the whole old content or the whole new content, never a half-written file.

  tq debt docs/debt/atomicwrite_rule.py --against docs/debt/atomicwrite_never.py

`crashed_mid_write` is whether the program crashed after starting to write the new content but before finishing.
`corrupt_inplace` writes straight over the destination: a crash partway leaves a half-written, corrupt file.  `corrupt_atomic` writes to a temp file and renames it only once the write is complete (`os.rename`, which is atomic): a crash before the rename leaves the old file untouched, and the rename itself is all-or-nothing, so the destination is never half-written."""


def corrupt_inplace(crashed_mid_write: bool) -> bool:
    return crashed_mid_write               # the destination was being overwritten and is now partial


def corrupt_atomic(crashed_mid_write: bool) -> bool:
    return crashed_mid_write and False     # the rename is all-or-nothing; the destination is old or new, never partial
