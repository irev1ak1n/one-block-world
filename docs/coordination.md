# Overnight schedule and coordination (28 December 2026)

Everything, for OneBlock and for Random Chunk World, must be finished by **15:00 Eastern (moved from 16:00 by the user at 13:40)**. The deadline wins over any
phase budget. Versions that are not verified are reported as unverified; they are never marked ready.

## Phases

| # | Phase | Budget | Starts when | Marker written |
|---|---|---|---|---|
| 0 | OneBlock 2 h item-distribution soak on 26.3, 1.21.1, 1.20.1 (running, started 03:09) | 2 h | already running, ends about 05:14 | `oneblock-testing.started`, `oneblock-testing.done` |
| 1 | Random Chunk World compatibility expansion | 4.5 h | after `oneblock-testing.done` | `phase1.started`, `phase1.done` (that project's) |
| 2 | Random Chunk World gameplay validation | 2 h | after its phase 1 | its own markers |
| 3 | **OneBlock compatibility expansion**, 20 versions | 4.5 h, and over by 14:00 | the moment `phase1.done` appears | `oneblock-compat.started`, `oneblock-compat.done` |
| 4 | OneBlock final gameplay validation | 1.5 h, and over by 15:30 | the moment phase 3 is done, not before | `oneblock-validation.started`, `oneblock-validation.done` |
| 5 | Packaging, documentation, final report | 30 min | when phase 4 is done, or 15:30 at the latest | `oneblock-final.done` |

Phase 3 ends at the earlier of start + 4.5 h and 14:00, so that phase 4 fits before 15:30. A later start therefore
shortens phase 3, never phase 5. Phase 4 may use phase 3's spare time: it starts as soon as development is done.

The 20 versions: 1.20, 1.20.1, 1.20.2, 1.20.3, 1.20.4, 1.20.5, 1.20.6, 1.21, 1.21.1, 1.21.2, 1.21.3, 1.21.4, 1.21.5,
1.21.6, 1.21.7, 1.21.8, 1.21.9, 1.21.10, 1.21.11 and 26.3.

## Markers

Folder `D:\one-block-world\tmp\coord`, mirrored (new files only) to `D:\random-chunk-world\tmp\coord`.
`python tools/coord.py status` lists them. `oneblock-heartbeat.json` is refreshed at least every 15 minutes while an
agent works on OneBlock. `oneblock-compat.go` says why phase 3 was allowed to start.

`tools/coord_wait.py` (running in the background) starts phase 3 when the first of these is true:
`phase1.done` exists or `status.json` reports a later phase; phase 1 started more than 4 h 40 min ago and never
finished; phase 1 never started within an hour of `oneblock-testing.done`; it is 10:45.

## Heavy tests

Only one heavy server test runs at a time across both projects. A heavy test is a real server with a connected
client, or several servers. Take the lock first: `python tools/coord.py heavy-acquire oneblock <purpose>`, release it
with `heavy-release`. The lock file is `D:\random-chunk-world\tmp\coord\heavy-server.lock`; a lock older than 45
minutes is stale. If Random Chunk World does not use the lock, check for its running servers before starting one.
Builds, unit tests and a single server start with no client are light and need no lock.

## Reuse

A passing result is reused when the jar it tested has not changed. The soak (phase 0) and the earlier integration
runs on 26.3, 1.21.1 and 1.20.1 stay valid as long as those three jars' code paths are unchanged; re-run a version's
integration scenarios only if a change touches its code. Versions that share a jar with a tested version need the
targeted checks only: start, `/oneblock status`, a few handouts, and the version's own risky points (world setup,
End platform, dragon).

## Takeover rules for scheduled fallbacks

Fallback tasks exist at 10:45 (phase 3), 14:00 (phase 4) and 15:30 (phase 5). Each first runs
`python tools/coord.py status`. If `oneblock-heartbeat.json` is less than 30 minutes old, another agent is working:
do nothing. Otherwise take over the phase it is in, write a heartbeat, and follow this document. Never run two agents
on OneBlock at once.

## Always

Follow CLAUDE.md: commit small and push to `main` after each finished piece, no AI attribution, never rewrite
history, do not publish a release. Do not describe anything as tested unless a test covered it. At 16:00 the final
report must list what is verified, what is only built, and what is unfinished.
