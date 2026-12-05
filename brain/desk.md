# Desk lessons

From the first run (5 Dec 2026). Each line is a stall or a correction and the fix now in the desk.

- c2 (CI) needed c0's game files to go green, so its Engineer copied them. The merge then conflicted by hand. Fix: `depends_on` in the plan, and c2 branches from c0.
- The CI file was committed before the code it ran. Fix: CI and the Containerfile are their own package and depend on the code package.
- Acceptance missed bad input, saved data, and the start script. They came back as a follow-up PR. Fix: brief needs a non-happy check; this repo's AGENTS.md lists the kinds.
- Two packages edited the verify skill files. Fix: a file belongs to one package unless one depends on the other; the checker fails the plan otherwise.
- The proposal diagram was hard-coded. Fix: it comes from the BA brief.
