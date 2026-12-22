# Changelog

## 2.1.0 - 2026-12-22

Claude Sonnet 5.5 and Claude Opus 5.6, 2026-12-22: written with the release that makes the Command Center the front door.

### Added
- `scripts/center.py`: the Command Center. `ask`, `note`, `new`, `sync`, `maintain` and `check` for topics, with dated, cited answers.
- `scripts/field_watch.py`: weekly look at what changed in the agent tools, filing at most three open items.
- `scripts/neuron-center.plist.template`: one daily 06:00 job, with `__HOME__`, `__KB_DIR__` and `__NODE_DIR__` to fill in.
- `skills/neuron/SKILL.md`: an Agent Skills file that tells any agent to run `ask` before it asks the owner, and to record with `note` or `new`.
- `setup.sh` now installs the Command Center scripts, makes `Projects/log` and `.neuron`, and writes `.neuron/center.json` and `.neuron/private-terms.txt` when they are absent.
- `scripts/center-daily.sh` (the daily job) and `scripts/test_center.py` (43 tests).
- `CHANGELOG.md`.

### Changed
- `README.md` rewritten around the Command Center. The older capture, compile, research and improve commands moved to one short section.
- `AGENTS.md` is the single source of agent rules. `CLAUDE.md` is one line that imports it. The wrong `project-Codex` path is gone, and the text no longer says the vault has no remote.
- `scripts/neuron-sync.sh` and `scripts/notes-sweep.sh` replaced with the versions the vault runs, so the public and private copies are the same file.
- `brain-cli/package.json` and `package-lock.json` version 2.0.0 to 2.1.0.

- `setup.sh` schedules nothing. It used to load weekly jobs on every install; `--with-old-jobs` brings back compile, lint and the notes sweep.
- `setup.sh` no longer needs a model to be installed.
- The credential check in CI skips `node_modules`.
- The owner is whoever installed it: `NEURON_OWNER`, or `owner` in `.neuron/center.json`. One name was written into the code, so nobody else's notes counted as their own.
- `neuron rollup` writes its memory index to the vault's `memory/MEMORY.md` unless `NEURON_MEMORY_INDEX` is set.

### Fixed
- `setup.sh` replaced an existing vault's `.gitignore` on every run. It keeps it now, and always adds `.neuron/`, which holds your private terms.
- `setup.sh` did not copy `brain-cli/lib/`, so an installed `rollup` or `review` stopped on a missing file. It copies every module now, and keeps your `neuron.config.json`.
- `setup.sh --uninstall` left the notes-sweep job loaded.
- `neuron-sync.sh` pulled before it committed, so it never pushed on a day with edits.
- `NEURON_NO_AGE=1` skips the age step in scheduled runs.
- A clock time no longer counts as evidence for a number in a model's claim.
- `setup.sh` stopped on a fresh install at `Notes/.about.md` because it never made `Notes/`.

### Removed
- `scripts/com.giani.neuron-digest.plist` and `scripts/com.giani.neuron-rollup.plist`. They held one person's paths. Use the template.
- `scripts/consolidate.sh`, a weekly unattended model run that could rewrite memory files, and `scripts/neuron-nightly.sh`. Both were retired in our own use.
- Internal design notes under `docs/`.

### Under review
- The capture, compile, research, deep-research, improve and smart-search commands still work. They are under review for removal on 2026-12-29 because our own use logs show no use.
