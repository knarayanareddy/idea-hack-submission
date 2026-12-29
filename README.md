# Hack submission

Deterministic Python reference implementation for the Muse hackathon
submission: it indexes a ranked finalist archive, validates submission
evidence, builds a chronological visibility campaign, and writes local
deployment receipts and escaped SVG meme assets.

This repository is a standard-library Python 3.12+ prototype inspired by the
Hackathon 2025 submission metadata. It has no external runtime dependencies
and never calls third-party publishing APIs. Deployment receipts are written
locally for a future provider adapter.

## Contents

- `hack_submission/models.py` — validated dataclasses for submissions,
  archive projects, tasks, plans, and execution reports.
- `hack_submission/engine.py` — archive search, campaign planning, atomic
  JSON state storage, local artifact deployment, and SVG rendering.
- `hack_submission/cli.py` and `main.py` — command-line entry point.
- `tests/` — automated tests for the engine, models, and CLI.
- `SPEC.md` and `DESCRIPTION.md` — background and selection notes from the
  original idea record.

## Quick start

```bash
python3 -m pip install -e ".[test]"

# Run the test suite
python3 -m pytest -q

# Print the built-in Muse reference submission
python3 main.py muse-data

# Validate it and create a campaign plan
python3 main.py validate
python3 main.py plan --launch-at 2027-01-01T12:00:00Z \
  --state .hack-submission/state.json --output plan.json

# Execute due tasks (or use --allow-early for a dry run)
python3 main.py execute --plan plan.json --output-dir out \
  --state .hack-submission/state.json --now 2027-01-02T00:00:00Z
```

`python3 main.py --help` lists all commands (`muse-data`, `validate`, `index`,
`plan`, `execute`, `status`).

## Security notes

- Input JSON is validated for required fields, URL schemes (`http`/`https`
  only, no embedded credentials), identifiers, and safe filenames.
- Generated SVG text is HTML-escaped; meme/caption text is length-clipped.
- JSON state and receipts are written atomically. State files use mode `0600`;
  output artifacts use mode `0644`.
- Campaign execution writes local files only. It does not authenticate to or
  post to Devpost, YouTube, or GitHub.
- Do not commit a real `.env` or campaign state directory.

## Known limitations

- The archive and campaign data describe the historical Muse submission; no
  live archive crawler or social scheduling daemon is included.
- Provider deployment adapters are placeholders (`durable-local` receipts).
