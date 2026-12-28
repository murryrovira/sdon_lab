# engineering/examples/ — verified, runnable examples

| Path | What it proves |
|---|---|
| `worked-profile/` | **Data-only profile addition (gate G8 acceptance path):** a SYNTHETIC fiber profile (`vendor-x-smf-1550`, invented values, clearly labelled) + minimal scenario, validated and executed with the real loader and `labctl linkcalc --catalog` — zero calculation-code change. Full guide, commands and verified outputs: `engineering/PROFILES.md` §4. |

These examples live OUTSIDE `engineering/profiles/` and
`engineering/scenarios/` on purpose: they are documentation artifacts and are
not picked up by the real catalogue or by any test suite glob.

All commands referenced here were run from the repo root on 2026-12-28
(CPython 3.12.16, `/tmp/opencode/le-venv`); recorded in
`engineering/evidence/implementation/final-test-matrix.md`.
