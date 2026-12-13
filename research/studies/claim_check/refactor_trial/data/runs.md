# Which workflow run supplies each batch

Fixed on 13 Dec 2026 at 04:27 UTC, before any refactor came back.

| Batches | Supplied by | Why |
|---|---|---|
| 0, 1 | first run | it started them |
| 4, 5 | second run, started at 04:07 UTC | the agents test and benchmark their own work, so each batch is slow |
| 2, 3 | third run, started at 04:26 UTC | same reason |

The first run would also have gone on to batches 2 to 5. It is stopped once batches 0 and 1 have finished, and any
second attempt it started is discarded unread.
