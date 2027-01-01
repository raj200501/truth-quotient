"""What a reader-writer lock must guarantee (fasteners.ReaderWriterLock): many readers may hold it together, but a writer holds it alone -- never while any reader or any other writer holds it.

  tq debt docs/debt/rwlock_rule.py --against docs/debt/rwlock_never.py

`has_reader` is whether a reader currently holds the lock, `has_other_writer` whether another writer does; this worker is a writer.
`writer_overlaps` is the real rule: a write lock is granted only when there is no reader and no other writer, so a granted writer never overlaps anyone.  `writer_overlaps_reader_bug` forgets to exclude readers, so it grants a write lock while a reader holds it."""


def writer_overlaps(has_reader: bool, has_other_writer: bool) -> bool:
    granted = (not has_reader) and (not has_other_writer)
    return granted and (has_reader or has_other_writer)       # granted yet not exclusive: must never happen


def writer_overlaps_reader_bug(has_reader: bool, has_other_writer: bool) -> bool:
    granted = not has_other_writer                            # forgot to exclude readers
    return granted and (has_reader or has_other_writer)
