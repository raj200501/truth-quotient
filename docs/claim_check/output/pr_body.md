Modernizes a few helpers:

- replace deprecated `datetime.utcfromtimestamp` with `fromtimestamp`
- use `itertools.batched` for chunking
- cache `default_headers` (it is called on every request)
- use `statistics.fmean`, simplify `slugify` and `total_quantity`

No functional changes; all existing tests pass.
