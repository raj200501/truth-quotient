"""What rwlock_rule.py should be: a writer never overlaps a reader or another writer."""


def writer_overlaps(has_reader: bool, has_other_writer: bool) -> bool:
    return False


def writer_overlaps_reader_bug(has_reader: bool, has_other_writer: bool) -> bool:
    return False
