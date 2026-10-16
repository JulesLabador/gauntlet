# Code Review Rules

Report a finding only when you can state all three: the file and line; the exact
input or condition that triggers it; the wrong outcome that reaches a user (a wrong
answer, a wrong write, a user-visible crash, lost data, a security bypass). If any
of the three is missing, do not report it. A wrong value that stays in an operator
log, a dev script, or CI tooling has not reached a user. Style, naming, documentation,
logging gaps, missing test coverage, and "could be cleaner" are not findings; list
them in one Advisory line at the end, unranked. One finding per failure mode.
A race counts only when you name the concurrent request or job and what the user
receives when it fires; a guard you can see (a CAS, a unique index, an idempotency
key) is not a finding unless you show what escapes it.

P0: corrupts or loses user data, bypasses auth. Blocks merge.
P1: a wrong answer, wrong write, or user-visible crash for a user on a reachable
path. Fix before merge.
P2: same failure, but minor or rarely reached. Never holds a merge.
