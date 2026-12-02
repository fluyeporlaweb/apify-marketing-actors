# AGENTS.md

Instructions for coding agents working in this repository.

## What this repo is
A list of Apify Actors for marketing. `README.md`, `README.es.md`, `llms.txt` and `data/last-run.md` are **generated** by `python3 build.py` from `data/actors.json` plus live data from the public Apify Store API. Do not edit them by hand.

## Add or remove an Actor
1. Edit `data/actors.json`: add an entry with `group`, `id` (`user/name`) and a one-sentence factual `note`. Optional `name` overrides a messy Store title and optional `note_es` is the Spanish note.
2. Run `python3 build.py --dry-run` and paste its output in the PR.
3. Run `python3 build.py` and commit the regenerated files.

An Actor is listed only if it passes `RULES` in `build.py` (public, not deprecated, no Store notice, enough users, reviews and rating, updated recently). Do not loosen the rules to fit an Actor in.

## Rules
- Links to Actors carry `?fpr=fplw`. It is the only affiliate code allowed; never add third-party affiliate links.
- Keep the disclosure at the top of the README.
- No invented numbers: figures come from the API.
- Work on a branch. Never push to `main`. Never edit `LICENSE`.
- Run `python3 -m unittest discover -s tests -v` before every PR.
