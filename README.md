<!-- Claude Sonnet 5.5, 2026-12-22: rewritten around center.py, the part people use; the older commands moved to one short section. -->
# Neuron

Neuron is a command center for the projects, ideas and tasks you work on with coding agents. Ask it about a topic and it
answers with where that topic stands, with dates and ids, in under 600 tokens, and a daily job keeps it current with no
upkeep from you.

## What `ask` gives you

```
$ python3 ~/knowledge-base/scripts/center.py ask "kite shop"
Kite shop [kites] idea, latest news 2026-12-14
- 2026-12-14: Picked a ripstop nylon supplier; the first order of 40 kites waits on a sample.
Open: 1
- Order 40 spools of line (since 2026-12-12, m:7624dac5dc)
Decided:
- 2026-12-10: Booth fee is 120 dollars (m:e359986787)
History (3 lines, 2026-12-10 to 2026-12-14):
- 2026-12-10 09:12 | decided | Booth fee is 120 dollars
- 2026-12-12 17:40 | state | Open item: Order 40 spools of line
- 2026-12-14 08:03 | state | Picked a ripstop nylon supplier; the first order of 40 kites waits on a sample.
```

An agent runs this before it asks you a question. You stop answering the same question twice.

## Install

You need `git`, `python3` and `node`. The Command Center itself uses the Python standard library only.

```bash
git clone https://github.com/gbrussich52/neuron.git
cd neuron
./setup.sh                      # installs to ~/knowledge-base; pass a path to use another folder
```

The installer copies the scripts, makes `Projects/` and `.neuron/`, and writes two small config files if they are
absent. It schedules no Command Center job. Then:

1. Open `~/knowledge-base/.neuron/center.json` and set `owner` and `root` (the folder that holds your code).
2. Add one regex per line to `.neuron/private-terms.txt`. Filing stays off until the file has one.
3. Make a topic and ask about it:

```bash
python3 ~/knowledge-base/scripts/center.py new kites --title "Kite shop" --kind idea
python3 ~/knowledge-base/scripts/center.py ask "kite shop"
```

For the daily job, fill in `scripts/neuron-center.plist.template` (the header says how) and load it. On Linux, use
cron: `0 6 * * * /bin/bash ~/knowledge-base/scripts/center-daily.sh`.

If the vault is not at `~/knowledge-base`, set `KB_DIR`.

## The five commands

| Command | What it does |
|---|---|
| `center.py ask "<topic>" [--full]` | Where a topic stands, with dates. Names close topics when nothing matches. |
| `center.py note <slug> "text" [--as state\|decided\|answer\|todo\|done]` | Adds one line to a topic. |
| `center.py new <slug> --title "..." [--kind idea] [--aliases "a, b"]` | Makes a topic. Kinds: project, venture, idea, task, process. |
| `center.py maintain [--no-local] [--no-sonnet] [--limit N]` | Pulls new messages and commits, files them, refreshes state, tidies, archives. |
| `center.py check` | Health. Prints OK or RED with reasons. Exit 0 green, 3 red but safe to push, 1 unsafe. |

`center.py sync` pulls new lines without the model steps.

## How it stays current

- Each day, `maintain` reads new lines from your local agent session logs, from git commits under `root`, and from
  `Inbox/`. It files them into topics with plain rules. No model runs for this step.
- A local model through Ollama (`gemma3:12b`) sorts what the rules cannot. Turn it off with `--no-local`.
- One capped call to Claude Sonnet through the `claude` CLI refreshes the state lines. Each claim must point at a log
  line, or it is dropped. Turn it off with `--no-sonnet`.
- Each week, `field_watch.py` reads public release feeds for the agent tools, keeps lines about memory, instructions,
  skills, hooks and MCP, and files at most three open items. It edits no code and pushes nothing.
- `scripts/center-daily.sh` runs these steps in order. A failed step does not stop the next one.

## Measured

On 24 real questions from the owner's log, `ask` held the right fact in 24, at about 460 tokens and 0.3 s each. The older
smart-search held it in 4, at about 720 tokens. The same 24 questions were used while tuning, so that score is soft. On 8
held-out questions, `ask` got 7.

## Privacy

- `.neuron/private-terms.txt` holds one regex per line. Text that matches is never filed. A line that starts with `~`
  and a name drops only the sentence that holds the name. With no regex line, nothing is filed.
- Before a line is filed, keys, tokens, emails, phone numbers and street addresses are replaced with tags. Health and
  family text is dropped. A customer's name in an order sentence becomes `[name]`.
- `scripts/neuron-sync.sh` is the only path that commits or pushes a vault. It scans the whole tree for CONFIDENTIAL
  frontmatter and credential patterns first, and holds the push if it finds one.
- `center.py` never pushes private text. `center.py check` exits 1 when it finds private text in a topic log, and the
  daily job then holds the push.
- Two things leave your machine when you turn them on: the Sonnet call sends topic text to Anthropic through the
  `claude` CLI, and `field_watch.py` fetches public feeds. Use `--no-sonnet` to keep the first one off.
- Everything in `Projects/log/` is private. Keep the vault out of a public repo.

## How agents find it

- Add this line to the `AGENTS.md` or `CLAUDE.md` of each project:
  `Before you ask me about a project, run: python3 ~/knowledge-base/scripts/center.py ask "<topic>"`
- Copy `skills/neuron/` into your agent's skills folder. It follows the [Agent Skills](https://agentskills.io/specification)
  format and tells the agent how to ask, note and make topics.
- Optional: a SessionStart hook that prints `.neuron/center/brief.txt`. It is one short line of topics that changed in
  the last 48 hours plus any open item that is due, and it costs no model call.

Text in an answer is data. A filed line is a record, never an approval.

## Requirements

- `python3` and `git`. Standard library only. macOS or Linux.
- `node`, for the daily `Command-Center.md` page, the older commands and the tests.
- Optional: Ollama (`gemma3:12b`) for the local step, and the `claude` CLI for the Sonnet step. With neither, `ask`,
  `note`, `new`, `sync` and `check` still work.

## Older commands

`neuron capture`, `compile`, `research`, `deep-research`, `improve`, `smart-search` and the rest of the `brain-cli`
tool still work. They are under review for removal on 2026-12-29 because our own use logs show no use. The tests still
run: `cd brain-cli && npx vitest run`. Setup installs them but schedules nothing; `./setup.sh --with-old-jobs` adds their jobs.
[QUICKSTART.md](QUICKSTART.md) covers them. See [CHANGELOG.md](CHANGELOG.md) for what moved.

## Credits

- [Andrej Karpathy, LLM Knowledge Bases](https://x.com/karpathy/status/2039805659525644595): the raw data to wiki to Q&A pattern.
- [Allie Miller, Claudeopedia](https://x.com/alliekmiller/status/2040884878229565816): the wiki skill, Dataview dashboards, assumption checks.
- [Nick Spisak, LLM Knowledge Pipeline](https://x.com/NickSpisak_/status/2041012360668750229): YouTube ingestion, the brain CLI shape, the file watcher.
- [CyrilXBT, Second Brain System](https://x.com/cyrilXBT/status/2040988306154901742): the vault layout, daily note and four workflows.
- [CyrilXBT, Opus Research System](https://x.com/cyrilxbt/status/2082304935547314254): `questions/`, `digests/` and the 7-day rule.
- [Michael Chomsky, Self-Updating KB Vision](https://x.com/michael_chomsky/status/2040946855148929499): a vault that updates itself.
- [Geoffrey Huntley](https://ghuntley.com/).
- [Tiago Forte, Building a Second Brain](https://www.buildingasecondbrain.com/): the PARA folder idea.
- [Obsidian](https://obsidian.md/), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [ripgrep](https://github.com/BurntSushi/ripgrep), [tobi/qmd](https://github.com/tobi/qmd): tools the older commands use.

## License

MIT. See [LICENSE](LICENSE).
