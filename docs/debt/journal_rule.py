"""Why a torn last record in an append log does not cost you the earlier ones (jsonlines): each record is one line, so a crash that leaves a half-written last line affects only that line, not the complete records before it.

  tq debt docs/debt/journal_rule.py --against docs/debt/journal_never.py

`torn_tail` is whether the file ends in a half-written record because the program crashed mid-append.
`loses_earlier_blob` is a format that stores everything as one JSON document: a torn tail makes the whole document fail to parse, so every earlier record is lost too.  `loses_earlier_framed` is a line-framed log (one record per line, as jsonlines reads): the complete lines parse independently, so only the torn last line is affected."""


def loses_earlier_blob(torn_tail: bool) -> bool:
    return torn_tail               # one document: a torn tail breaks the whole parse, losing earlier records


def loses_earlier_framed(torn_tail: bool) -> bool:
    return torn_tail and False     # each line parses on its own, so earlier records survive
