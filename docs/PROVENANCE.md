# Provenance of this repo

I tidied the git history before I published this repo. So the commit ids here differ from the ids in my original repo.

| What | Old id | New id |
|---|---|---|
| Tag `plan-frozen` (the plan and analysis, before the main run) | `363f3a7cae40e31e0ab25529291850f7af0b20ca` | `b68fbd5e0af16e41b359582cc37aefe3efcc4766` |
| The commit used for the main run | `988f6977fc93e4eee151916bb2c23cb004935f73` | `0a00f99bf7f74c6364063942f8340192e0a2ac51` |

## What I changed in the old commits
- I removed `CLAUDE.md`, `.claude/`, `.mcp.json` and `docs/PROMPTS.md`. These held my instructions and settings for the AI coding tool.
- I removed the `Co-Authored-By` lines from the commit messages. They named Claude, the AI tool that helped me.
- I set the author and committer to my name and my GitHub no-reply address.

I kept every commit, its dates, the rest of its message and all its other files. Old versions of some files still mention the removed ones.

## What this means for checking the data
- The files in `data/main/manifests/` are raw records, so I did not edit them. They hold the old id `988f697...`. In this repo that is
  the new id in the table.
- The manifests also hold SHA-256 fingerprints of the code that ran. I built the zip for the main run on Windows, so they are for files
  with Windows line endings. `tests/test_package.py` checks the recovery code against them.
- The dates come from my own computer. Nobody else has confirmed them.

AI tools helped me plan the study and write the code and these pages. The README says so too.
