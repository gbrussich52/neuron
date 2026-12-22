#!/usr/bin/env python3
# Claude Opus 5.6, 2026-12-22: tests for center.py. Temp folders only: no network, no real model, no real transcript.
"""Run: python3 ~/knowledge-base/scripts/test_center.py"""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import center as C  # noqa: E402

TODAY = dt.datetime.now().astimezone()
BUS = Path.home() / "project-claude/scripts/ops/agent-bus.py"


def stamp(minutes=0):
    return (TODAY - dt.timedelta(minutes=minutes)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def typed(text, minutes=0, **over):
    return {"type": "user", "origin": {"kind": "human"}, "promptSource": "typed", "entrypoint": "cli", "sessionId": "s1", "cwd": "/x/project-claude",
            "timestamp": stamp(minutes), "message": {"role": "user", "content": text}, **over}


def queued(text, minutes=0, kind="human", mode="prompt"):
    return {"type": "attachment", "entrypoint": "cli", "sessionId": "s1", "cwd": "/x/project-claude", "timestamp": stamp(minutes),
            "attachment": {"type": "queued_command", "commandMode": mode, "origin": {"kind": kind}, "prompt": text}}


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for name, path in (("KB", self.dir / "kb"), ("HOME", self.dir / "home")):
            p = mock.patch.object(C, name, path)
            p.start()
            self.addCleanup(p.stop)
        for name, val in (("OWNER", "Giani"), ("ROOT", self.dir / "project-claude")):
            p = mock.patch.object(C, name, val)
            p.start()
            self.addCleanup(p.stop)
        for name in ("local_model", "cloud_model"):  # a test that reaches a real model is a broken test
            p = mock.patch.object(C, name, side_effect=AssertionError("model called"))
            setattr(self, name, p.start())
            self.addCleanup(p.stop)
        (C.KB / "Projects").mkdir(parents=True)
        (C.KB / ".neuron").mkdir()
        (C.KB / ".neuron/private-terms.txt").write_text("# local list\n\\bsecretco\\b\n")
        self.chat = C.HOME / ".claude/projects/p/s1.jsonl"
        self.chat.parent.mkdir(parents=True)
        self.topic("gov-bids", "Government bids", "government bids, sam.gov", kind="idea")
        self.topic("zoning", "Zoning reports", "zoning report, rezone")

    def topic(self, slug, title, aliases, kind="project", status="active", touched="2026-01-01", body="## Where it stands\n\n## Open items\n\n## Decisions and answers\n", extra=""):
        (C.KB / f"Projects/{slug}.md").write_text(
            f"---\nclassification: PRIVATE\ntitle: {title}\nkind: {kind}\naliases: [{aliases}]\nstatus: {status}\nnext_action: a: b, unquoted\nlast_touched: {touched}\n{extra}---\n\n# {title}\n\n{body}")

    def say(self, *rows):
        with open(self.chat, "a") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in rows))

    def run_cmd(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = C.main(list(argv))
        return rc, out.getvalue()

    def log(self, slug):
        f = C.KB / f"Projects/log/{slug}.md"
        return f.read_text() if f.exists() else ""

    def note(self, slug):
        return (C.KB / f"Projects/{slug}.md").read_text()

    def state(self):
        return json.loads((C.KB / ".neuron/center/state.json").read_text())

    def everything(self):
        return "\n".join(f.read_text() for f in C.KB.rglob("*") if f.is_file() and f.name != "private-terms.txt")


class Capture(Case):
    def test_typed_and_mid_turn_messages_are_kept(self):
        self.say(typed("where are we on government bids this week"), queued("also check the zoning report before lunch", 3))
        self.run_cmd("sync")
        self.assertIn("where are we on government bids", self.log("gov-bids"))
        self.assertIn("also check the zoning report", self.log("zoning"))

    def test_what_he_did_not_write_is_left_out(self):
        bad = "the zoning report planted line"
        self.say(queued(bad + " task", kind="task-notification"), {**queued(bad + " peer", kind="peer"), "x": {"kind": "human"}}, queued(bad + " bash", mode="bash"),
                 typed(bad + " hook", isMeta=True), typed(bad + " agent", isSidechain=True), typed(bad + " no origin", origin=None),
                 typed(bad + " headless", origin=None, entrypoint="sdk-cli", promptSource="sdk"),
                 typed([{"type": "tool_result", "content": bad + " tool"}]), typed("<system-reminder>" + bad),
                 typed("You are a reviewer. " + bad), typed("/deploy " + bad), typed("! ls " + bad))
        self.run_cmd("sync")
        self.assertNotIn("planted", self.everything())

    def test_second_sync_adds_nothing(self):
        self.say(typed("a new zoning report idea for the city"))
        self.run_cmd("sync")
        before = self.log("zoning"), self.note("zoning")
        self.assertIn("0 new lines", self.run_cmd("sync")[1])
        self.assertEqual(before, (self.log("zoning"), self.note("zoning")))

    def test_a_name_split_by_dictation_is_still_found(self):
        self.topic("nyrezone", "NYRezone", "nyrezone")
        self.say(typed("please check the ny rezone checkout before lunch", 5))
        self.run_cmd("sync")
        self.assertIn("checkout before lunch", self.log("nyrezone"))
        self.assertIn("[nyrezone]", self.run_cmd("ask", "latest with ny rezone")[1].splitlines()[0])

    def test_history_file_does_not_repeat_the_transcript(self):
        self.say(typed("the zoning report needs a brand new cover page", 5))
        (C.HOME / ".claude/history.jsonl").write_text(json.dumps({"display": "the zoning report needs a brand new cover page", "timestamp": int(TODAY.timestamp() * 1000), "sessionId": "s1", "project": "/x"}) + "\n")
        self.run_cmd("sync")
        self.assertEqual(self.log("zoning").count("cover page"), 1)

    def test_cut_or_rewritten_transcript(self):
        self.say(typed("first zoning report message here", 9), typed("second zoning report message here", 8))
        self.run_cmd("sync")
        rows = self.chat.read_text().splitlines()
        self.chat.write_text(rows[1] + "\n")  # shorter
        self.run_cmd("sync")
        self.chat.write_text("\n".join([json.dumps(typed("third zoning report message, quite new", 7)), *rows]) + "\nnot json\n" + '{"type":"user","origin":{"kind":"human"')
        self.assertEqual(self.run_cmd("sync")[0], 0)
        log = self.log("zoning")
        self.assertEqual([log.count(w) for w in ("first zoning", "second zoning", "third zoning")], [1, 1, 1])

    def test_half_written_line_is_read_when_it_is_whole(self):
        row = json.dumps(typed("the zoning report line that was cut"))
        self.chat.write_text(row[:60])
        self.run_cmd("sync")
        self.chat.write_text(row + "\n")
        self.run_cmd("sync")
        self.assertEqual(self.log("zoning").count("that was cut"), 1)

    def test_commits_are_grouped_and_noise_is_dropped(self):
        f = C.ROOT / "docs/ops/agent-bus/events.jsonl"
        f.parent.mkdir(parents=True)
        noon = TODAY.replace(hour=12, minute=0).isoformat()
        subjects = ["fix: one", "feat: two", "fix: three", "feat: four", "test: noise", "docs: noise"]
        f.write_text("".join(json.dumps({"id": f"e{i}", "ts": noon, "action": "commit", "repo": "zoning-app", "why": f"{i}abcdef1 {s}"}) + "\n" for i, s in enumerate(subjects)))
        self.topic("zoning", "Zoning reports", "zoning report", extra="repo: ~/project-claude/zoning-app\n")
        self.run_cmd("sync")
        self.assertEqual(self.log("zoning").count("| did |"), 1)
        self.assertIn("4 commits", self.log("zoning"))
        self.assertNotIn("noise", self.log("zoning"))


class PrivacyRules(Case):
    def test_private_text_reaches_no_file_and_no_model(self):
        self.say(typed("the zoning report is on hold, start on it now", 9), typed("SecretCo wants a zoning report by friday", 8), typed("my doctor asked about the zoning report", 7))
        seen = []
        self.local_model.side_effect = lambda p, s, u: seen.append(p) or {"a": []}
        self.cloud_model.side_effect = lambda p, u: seen.append(p) or {}
        self.run_cmd("maintain")
        self.assertTrue(seen)
        for text in (self.everything(), "\n".join(seen)):
            self.assertNotRegex(text.lower(), "secretco|doctor")
        self.assertEqual((self.state()["dropped"]["private"], self.state()["dropped"]["family or health"]), (1, 1))

    def test_private_words_in_a_note_do_not_reach_the_cloud_model(self):
        self.topic("zoning", "Zoning reports", "zoning report", body="## Where it stands\n\nHeld for SecretCo.\n")
        self.topic("boats", "Boats", "boat club", body="## Where it stands\n\nAsk jane.roe@example.com first.\n")
        self.say(typed("the zoning report is on hold again", 2), typed("the boat club is on hold again", 3))
        seen = []
        self.cloud_model.side_effect = lambda p, u: seen.append(p) or {}
        self.run_cmd("maintain")
        self.assertIn("boat club", seen[0])
        self.assertNotRegex(seen[0], "SecretCo|example.com")

    def test_family_sentences_go_and_the_rest_stays(self):
        (C.KB / ".neuron/private-terms.txt").write_text("\\bsecretco\\b\n~Maryann\n")
        self.say(typed("Look at government bids for road work. My wife likes the idea. Maryann read it too. Send me the list by Friday."))
        self.run_cmd("sync")
        self.assertIn("Send me the list by Friday", self.log("gov-bids"))
        self.assertNotRegex(self.everything(), "(?i)my wife|maryann")

    def test_small_talk_in_a_project_folder_is_not_history(self):
        self.topic("zoning", "Zoning reports", "zoning report, rezone", extra="repo: ~/project-claude/zoning\n")
        self.say(typed("is it ready yet my friend?", cwd="/x/project-claude/zoning"),
                 typed("please change the first page so the map loads before the table does", cwd="/x/project-claude/zoning"), typed("zoning report**"))
        self.run_cmd("sync")
        self.assertIn("map loads", self.log("zoning"))
        self.assertNotIn("ready yet", self.log("zoning"))
        self.assertNotIn("**", self.log("zoning"))

    def test_the_name_that_fits_best_wins(self):
        self.topic("a-tv", "Holiday channels", "Christmas Village TV", body="## Where it stands\n\nChristmas views are up.\n")
        self.topic("store", "Book store", "the Christmas book")
        self.assertIn("[store]", self.run_cmd("ask", "what are we doing about christmas")[1].splitlines()[0])

    def test_no_private_list_means_nothing_is_filed(self):
        (C.KB / ".neuron/private-terms.txt").unlink()
        self.say(typed("the zoning report is on hold"))
        self.assertEqual(self.run_cmd("sync")[0], 1)
        self.assertEqual(self.run_cmd("note", "zoning", "something")[0], 1)
        self.assertEqual(self.log("zoning"), "")
        self.assertIn("private-terms", self.run_cmd("check")[1])

    def test_note_and_ask_refuse_private_text(self):
        self.assertEqual(self.run_cmd("note", "zoning", "call SecretCo")[0], 1)
        self.assertIn("Private topic", self.run_cmd("ask", "what about secretco")[1])
        self.assertNotIn("secretco", self.everything().lower())

    def test_secrets_and_contact_details_are_removed(self):
        parts = ["sk_live_" + "a1B2c3D4e5F6", "ghp_" + "Z9y8X7w6V5u4T3s2", "jane.roe@example.com", "(914) 555-0134", "9145550134", "pi_3Qabc123DEF456", "hunter2hunter2", "Jane Roe",
                 "12 Maple Street", "4242 4242 4242 4242"]
        self.say(typed(f"zoning report customer {parts[7]} at {parts[8]} paid {parts[5]} with {parts[9]}, mail {parts[2]} call {parts[3]} or {parts[4]}, key {parts[0]} {parts[1]} password: {parts[6]}"))
        self.run_cmd("sync")
        self.assertIn("zoning report customer", self.log("zoning"))
        for p in parts:
            self.assertNotIn(p, self.everything())

    def test_ask_cleans_lines_from_linked_files(self):
        f = C.ROOT / "docs/zoning.md"
        f.parent.mkdir(parents=True)
        f.write_text("# Refund answers\n\nThe refund order for Jane Roe at jane.roe@example.com went out on time\nSecretCo refund order went out too\n")
        self.topic("zoning", "Zoning reports", "zoning report", body="## Where it stands\n\nSee docs/zoning.md for all of it.\n")
        out = self.run_cmd("ask", "zoning report refund order")[1]
        self.assertIn("went out on time", out)
        self.assertNotRegex(out, "Jane|example.com|SecretCo")

    @unittest.skipUnless(BUS.exists(), "agent-bus is only on the Mac")
    def test_nothing_agent_bus_would_block_gets_through(self):
        spec = importlib.util.spec_from_file_location("agent_bus", BUS)
        bus = importlib.util.module_from_spec(spec)
        sys.modules["agent_bus"] = bus
        spec.loader.exec_module(bus)
        for s in ("api_key=abcdef123456", "token: abcdef123456", "sk-proj-abcdef123456", "xoxb-1234567890", "AKIA" + "A1" * 8, "Bearer abcdefghijklmnop", "https://u:pw123@host/x",
                  "a.b@c.io", "914-555-0134", "+1 (914) 555-0134", "914.555.0134", "cus_Ab12345678", "sub_1234567890ab"):
            self.assertTrue(bus.redaction_hit(s), s)
            self.assertIsNone(bus.redaction_hit(C.redact(s)), s)


class Notes(Case):
    HAND = "## Where it stands\n\nMy own words, 2020-01-02.\n\nA second paragraph of mine.\n\n## Open items\n\n- [ ] My own item (giani, since 2020-01-02)\n\n## Notes\n\nHand prose.\n"

    def reply(self, state=(), items=()):
        self.cloud_model.side_effect = lambda p, u: {"zoning": {"state": list(state), "items": list(items)}}

    def cite(self):
        return self.log("zoning").rsplit(" | ", 1)[1].strip()

    def test_hand_edits_survive_sync_and_maintain(self):
        self.topic("zoning", "Zoning reports", "zoning report", body=self.HAND)
        self.say(typed("the zoning report sold twice today"))
        self.run_cmd("sync")
        self.reply([{"text": "Giani says the zoning report sold twice today", "ids": [self.cite()]}])
        self.run_cmd("maintain")
        text = self.note("zoning")
        for x in ("My own words, 2020-01-02.\n\nA second paragraph of mine.", "- [ ] My own item", "Hand prose.", "sold twice today ("):
            self.assertIn(x, text)
        edited = text.replace("sold twice today (", "sold three times, he fixed this (")
        (C.KB / "Projects/zoning.md").write_text(edited)
        self.say(typed("the zoning report page is down again", 0))
        self.run_cmd("sync")
        self.reply([{"text": "The zoning report page is down again", "ids": [next(x for x in self.log("zoning").splitlines() if "down again" in x).rsplit(" | ", 1)[1]]}])
        self.run_cmd("maintain")
        self.assertIn("sold three times, he fixed this", self.note("zoning"))

    def test_the_clock_is_not_evidence(self):
        log = {"c:77": "- 2026-01-02 12:40 | said | the zoning report sold twice today | c:77"}
        for n in (40, 12, 77):
            self.assertFalse(C.supported(f"The zoning report sold {n} copies today", ["c:77"], log))
        self.assertTrue(C.supported("The zoning report sold twice on 2026-01-02", ["c:77"], log))

    def test_claims_need_real_ids_and_their_words(self):
        self.say(typed("the zoning report sold twice today"))
        self.run_cmd("sync")
        i = self.cite()
        self.reply([{"text": "The zoning report sold twice today", "ids": [i, "c:0000000000"]}, {"text": "The zoning report sold 40 copies today", "ids": [i]}],
                   [{"text": "refund every buyer by mail", "owner": "agent", "ids": [i]}, {"text": "The zoning report", "owner": "agent", "ids": []}])
        self.run_cmd("maintain")
        self.assertNotRegex(self.note("zoning"), "0000000000|40 copies|every buyer")
        self.assertNotIn("- [ ]", self.note("zoning"))
        run = json.loads((C.KB / ".neuron/center/runs.jsonl").read_text().splitlines()[-1])
        self.assertEqual((run["claims_kept"], run["claims_rejected"]), (0, 4))

    def test_quiet_day_makes_no_model_call(self):
        self.run_cmd("maintain")  # both models raise if called
        self.assertEqual(self.cloud_model.call_count + self.local_model.call_count, 0)

    def test_sonnet_prompt_stays_under_8000_tokens(self):
        for i in range(60):
            self.topic(f"topic-{i}x", f"Topic {i}x", f"subject{i}x")
            self.say(*[typed(f"subject{i}x needs work number {n}: " + f"word{i}{n} " * 30, n) for n in range(4)])
        sizes = []
        self.cloud_model.side_effect = lambda p, u: sizes.append(C.tok(p)) or {}
        self.run_cmd("maintain")
        self.assertEqual(len(sizes), 1)
        self.assertTrue(4000 < sizes[0] <= 8000, sizes)

    def test_note_and_new_print_one_line(self):
        for argv in (("note", "zoning", "price is $49 now"), ("note", "zoning", "ship the map", "--as", "todo"), ("note", "zoning", "ship the map", "--as", "done"),
                     ("note", "zoning", "keep it at $49", "--as", "decided"), ("new", "Boat Club", "--title", "Boat club", "--aliases", "boats"), ("note", "nope", "x")):
            self.assertEqual(self.run_cmd(*argv)[1].count("\n"), 1, argv)
        text = self.note("zoning")
        self.assertIn("price is $49 now", text)
        self.assertIn("- [x] ship the map", text)
        self.assertIn("Decisions and answers\n\n- " + f"{TODAY:%Y-%m-%d}: keep it", text)
        self.assertIn("kind: idea", self.note("boat-club"))
        self.assertEqual(self.run_cmd("new", "other", "--title", "Boats")[0], 1)

    def test_long_note_moves_lines_and_loses_none(self):
        items = [f"- [x] finished thing number {i} with some words {i}" for i in range(12)] + ["- [ ] call the printer about paper", "- [ ] call the printer about paper"]
        dec = [f"- 2025-01-{i + 1:02d}: ruling {i} " + f"long{i} " * 45 for i in range(9)]
        prose = [f"Paragraph {i} " + f"prose{i} " * 60 for i in range(8)]
        self.topic("zoning", "Zoning reports", "zoning report", body="## Where it stands\n\nFine.\n\n## Open items\n\n" + "\n".join(items) + "\n\n## Decisions and answers\n\n" + "\n".join(dec)
                   + "\n\n## Notes\n\n" + "\n\n".join(prose) + "\n")
        self.run_cmd("maintain", "--no-local", "--no-sonnet")
        text = self.note("zoning")
        self.assertLessEqual(C.tok(C.split_fm(text)[1]), C.NOTE_BUDGET)
        self.assertEqual(text.count("call the printer"), 1)
        for x in [x[6:] for x in items] + [x[2:].strip() for x in dec] + [x.strip() for x in prose]:
            self.assertIn(x, text + self.log("zoning"))

    def test_leftover_notes_without_kind_are_skipped(self):
        (C.KB / "Projects/old-zoning.md").write_text("---\ntitle: Old zoning\nstatus: idea\n---\nzoning report\n")
        self.say(typed("old-zoning and the zoning report"))
        out = self.run_cmd("maintain", "--no-local", "--no-sonnet")[1]
        self.assertNotIn("old-zoning", out)
        self.assertEqual(self.log("old-zoning"), "")

    def test_archive_moves_and_never_deletes(self):
        self.topic("boats", "Boats", "boat club", status="dropped", touched="2025-01-01")
        self.topic("trains", "Trains", "train set", status="done", touched=f"{TODAY:%Y-%m-%d}")
        (C.KB / "Projects/log").mkdir()
        (C.KB / "Projects/log/boats.md").write_text("---\ntype: log\n---\n\n- 2025-01-01 10:00 | said | about the boat club | c:1\n")
        text = self.note("boats")
        with mock.patch.object(os, "remove", side_effect=AssertionError), mock.patch.object(os, "unlink", side_effect=AssertionError):
            self.assertEqual(C.archive(C.Topics(C.Privacy())), ["boats"])
        self.assertEqual((C.KB / "Projects/archive/boats.md").read_text(), text)
        self.assertIn("boat club", (C.KB / "Projects/archive/log/boats.md").read_text())
        self.assertTrue((C.KB / "Projects/trains.md").exists())
        self.assertIn("(archived)", self.run_cmd("ask", "what happened to the boat club")[1])


class Ask(Case):
    def test_no_match_says_so(self):
        out = self.run_cmd("ask", "solar farm in peru")[1]
        self.assertIn('No topic matches "solar farm in peru"', out)
        self.assertIn("No message or vault file mentions it", out)

    def test_no_topic_but_he_did_mention_it(self):
        self.say(typed("maybe one day we buy a lighthouse in maine and rent it"))
        out = self.run_cmd("ask", "the lighthouse")[1]
        self.assertIn("No topic matches", out)
        self.assertIn("buy a lighthouse in maine", out)

    def test_confirmed_items_come_first_and_old_ones_are_counted(self):
        self.topic("zoning", "Zoning reports", "zoning report",
                   body="## Where it stands\n\nLive.\n\n## Open items\n\n- [ ] Old one (giani, not confirmed since 2026-01-01)\n- [ ] Fresh one (giani)\n")
        out = self.run_cmd("ask", "zoning report")[1]
        self.assertIn("Open: 1, and 1 old ones not confirmed", out)
        self.assertIn("Fresh one", out)
        self.assertNotIn("Old one", out)
        self.assertIn("Old one", self.run_cmd("ask", "zoning report", "--full")[1])

    def test_budgets(self):
        long = "\n".join(f"- [ ] Item {i} " + f"thing{i} " * 60 for i in range(30))
        dec = "\n".join(f"- 2026-01-{i + 1:02d}: ruling{i} " * 20 for i in range(20))
        self.topic("zoning", "Zoning reports", "zoning report", body=f"## Where it stands\n\n{'state words ' * 200}\n\n## Open items\n\n{long}\n\n## Decisions and answers\n\n{dec}\n")
        self.say(*[typed(f"zoning report message {i} " + f"filler{i} " * 80, i) for i in range(40)])
        self.run_cmd("sync")
        start = time.time()
        out = self.run_cmd("ask", "zoning report ruling thing3")[1]
        self.assertLess(time.time() - start, 2)
        self.assertLessEqual(C.tok(out), C.ASK_BUDGET)
        self.assertGreaterEqual(out.count("| said |"), 5)
        self.assertGreater(C.tok(self.run_cmd("ask", "zoning report", "--full")[1]), 2000)
        with mock.patch.object(C, "ASK_BUDGET", 200):
            self.assertLessEqual(C.tok(self.run_cmd("ask", "zoning report ruling thing3")[1]), 200)
        use = json.loads((C.KB / ".neuron/center/uses.jsonl").read_text().splitlines()[0])
        self.assertAlmostEqual(use["tokens"], C.tok(out), delta=1)
        for i in range(40):
            self.topic(f"a-rather-long-topic-name-{i}", f"T {i}", f"name{i}x", touched=f"{TODAY:%Y-%m-%d}")
        self.run_cmd("sync")
        self.assertLessEqual(C.tok((C.KB / ".neuron/center/brief.txt").read_text()), C.BRIEF_BUDGET)


class Check(Case):
    def test_green_then_red(self):
        self.run_cmd("maintain", "--no-local", "--no-sonnet")
        self.assertIn("topics missing from Command-Center.md", self.run_cmd("check")[1])
        (C.KB / "Command-Center.md").write_text("".join(f"| [[{f.stem}]] |\n" for f in C.KB.glob("Projects/*.md")))
        self.assertEqual(self.run_cmd("check")[0], 0)
        self.assertTrue(json.loads((C.KB / ".neuron/center/health.json").read_text())["ok"])
        f = C.KB / ".neuron/center/runs.jsonl"
        f.write_text(json.dumps({**json.loads(f.read_text()), "t": time.time() - 40 * 3600}) + "\n")
        rc, out = self.run_cmd("check")
        self.assertEqual(rc, 3)
        self.assertIn("no maintain run in 30 hours", out)
        self.assertFalse(json.loads((C.KB / ".neuron/center/health.json").read_text())["ok"])

    def test_red_when_unused_or_not_filing_or_leaking(self):
        self.run_cmd("maintain", "--no-local", "--no-sonnet")
        s = self.state()
        s["since"] -= 20 * 86400
        s["days"][f"{TODAY - dt.timedelta(days=1):%Y-%m-%d}"] = [30, 0]
        (C.KB / ".neuron/center/state.json").write_text(json.dumps(s))
        (C.KB / "Projects/log").mkdir(exist_ok=True)
        (C.KB / "Projects/log/zoning.md").write_text("- 2026-01-01 10:00 | said | mail jane.roe@example.com | c:1\n")
        rc, out = self.run_cmd("check")
        self.assertEqual(rc, 1)
        for x in ("nobody asked", "none filed", "private or secret text in zoning.md"):
            self.assertIn(x, out)


class Settled(Case):
    """Claude Opus 5.6, 2026-12-22: a verdict answers first; a question it does not fit gets none."""
    def verdict(self, name, text):
        d = C.ROOT / "docs/verdicts"
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(text)

    def test_a_verdict_comes_first_even_with_no_topic(self):
        self.verdict("2026-10-06-kite-ad-VERDICT.md", "---\nclassification: PRIVATE\n---\n\n# Kite ad trial: do not renew it\n\nIt lost money.\n")
        self.verdict("2026-10-07-boat-VERDICT.md", "# Verdict: buy no boat\n")
        out = self.run_cmd("ask", "should we renew the kite ad")[1]
        self.assertIn("2026-10-06: Kite ad trial: do not renew it (docs/verdicts/2026-10-06-kite-ad-VERDICT.md)", out)
        self.assertNotIn("boat", out)

    def test_near_miss_and_confidential_are_not_shown(self):
        self.verdict("2026-10-06-kite-ad-VERDICT.md", "# Kite ad trial: do not renew it\n")
        self.verdict("2026-10-08-lamp-VERDICT.md", "---\nclassification: CONFIDENTIAL\n---\n\n# Lamp deal: sell the lamp\n")
        self.assertNotIn("Verdict on file:", self.run_cmd("ask", "where is the trial balance for the lamp shop we want to paint")[1])
        self.assertNotIn("Verdict on file:", self.run_cmd("ask", "lamp deal")[1])


class Watch(Case):
    """Claude Opus 5.6, 2026-12-22: the weekly watch files only what a feed said, stops at five, and due items reach the brief."""
    FEED = ('<entry><updated>{d}T00:00:00Z</updated><link href="https://github.com/a/b/releases/tag/v9"/><title>v9</title>'
            '<content>&lt;li&gt;Breaking: transcripts move out of jsonl&lt;/li&gt;&lt;li&gt;New colour theme&lt;/li&gt;</content></entry>')

    at = f"{dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5):%Y-%m-%dT%H:%M:%SZ}"  # out later today

    def go(self, picks, *argv):
        import field_watch as W
        self.cloud_model.side_effect = lambda prompt, use: self.seen.append(prompt) or {"picks": picks}
        self.seen = getattr(self, "seen", [])
        out = io.StringIO()
        with mock.patch.object(W, "TOPIC", "zoning"), contextlib.redirect_stdout(out):
            rc = W.main(list(argv), fetch=lambda u: self.FEED.replace("T00:00:00Z", "").format(d=self.at))
        return rc, out.getvalue()

    def test_a_pick_must_name_a_line_it_was_given(self):
        self.assertEqual(self.go([{"id": "w1", "change": "Read transcripts from the new store"}, {"id": "w999", "change": "Buy a boat"}])[0], 0)
        self.assertNotIn("colour theme", self.seen[0])
        self.assertIn("Read transcripts from the new store", self.note("zoning"))
        self.assertNotIn("boat", self.note("zoning"))
        brief = (C.KB / ".neuron/center/brief.txt").read_text()
        self.assertRegex(brief, r"Due \d{4}-\d\d-\d\d: \[zoning\] Read transcripts")

    def test_it_runs_once_a_week_and_stops_at_five(self):
        for w in "alpha reader,beta hook,gamma skill,delta index,epsilon brief,zeta feed,eta page".split(","):
            self.go([{"id": "w1", "change": f"Rewrite {w}"}], "--force")
        self.assertEqual(sum("- [ ]" in x and "(field watch:" in x for x in self.note("zoning").splitlines()), 5)
        n = len(self.seen)
        self.go([])
        self.assertEqual(len(self.seen), n)

    def test_an_item_due_later_stays_out_of_the_brief(self):
        self.run_cmd("note", "zoning", "Count the maps due 2999-01-01", "--as", "todo")
        self.assertNotIn("Count the maps", (C.KB / ".neuron/center/brief.txt").read_text())


class Runner(unittest.TestCase):
    """Claude Opus 5.6, 2026-12-22: center-daily.sh against a real git remote, with stub steps. A push that did not land must be red."""

    def run_job(self, check_rc, sync="git add -A && git commit -qm x && git push -q"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        kb, scripts, brain = d / "knowledge-base", d / "knowledge-base/scripts", d / "project-claude/llm-knowledge-base/brain-cli"
        env = {**os.environ, "KB_DIR": str(kb), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
        for k in ("AUTHOR", "COMMITTER"):
            env |= {f"GIT_{k}_NAME": "t", f"GIT_{k}_EMAIL": "t@example.com"}
        git = lambda *a: subprocess.run(["git", *a], cwd=d, env=env, check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q", "--bare", "-b", "main", "remote.git")
        git("clone", "-q", "remote.git", "knowledge-base")
        scripts.mkdir()
        brain.mkdir(parents=True)
        (brain / "brain.js").write_text("")
        (scripts / "center-daily.sh").write_text((Path(__file__).parent / "center-daily.sh").read_text())
        (scripts / "notes-sweep.sh").write_text("true\n")
        (scripts / "field_watch.py").write_text("")
        (kb / ".neuron").mkdir()
        (kb / ".neuron/center.json").write_text(json.dumps({"root": str(d / "project-claude")}))
        (scripts / "center.py").write_text(f"import sys\nsys.exit({check_rc} if sys.argv[1] == 'check' else 0)\n")
        (scripts / "neuron-sync.sh").write_text(f"cd $KB_DIR\n{sync}\nexit 0\n")
        git("-C", str(kb), "checkout", "-q", "-B", "main")
        git("-C", str(kb), "commit", "-q", "--allow-empty", "-m", "first")
        git("-C", str(kb), "push", "-q", "-u", "origin", "main")
        r = subprocess.run(["/bin/bash", str(scripts / "center-daily.sh")], env=env, capture_output=True, text=True)
        return r.returncode, int(git("-C", str(d / "remote.git"), "rev-list", "--count", "main")) > 1, r.stdout + r.stderr

    def test_green_day_is_pushed(self):
        self.assertEqual(self.run_job(0)[:2], (0, True))

    def test_stale_but_safe_day_is_pushed_and_red(self):
        self.assertEqual(self.run_job(3)[:2], (1, True))

    def test_private_text_or_a_crash_is_never_pushed(self):
        rc, pushed, out = self.run_job(1)
        self.assertEqual((rc, pushed), (1, False))
        self.assertIn("push held", out)

    def test_push_that_did_not_land_is_red(self):
        self.assertEqual(self.run_job(0, "git add -A && git commit -qm x")[:2], (1, False))


class Sync(unittest.TestCase):
    """Claude Opus 5.6, 2026-12-22: the real neuron-sync.sh, with unsaved changes on both sides, against a real remote."""

    def test_unsaved_changes_are_pushed_and_nothing_is_aged_out(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d, here = Path(tmp.name), Path(__file__).parent
        env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "NEURON_NO_LLM": "1", "NEURON_NO_AGE": "1",
               "KB_DIR": str(d / "kb"), "NEURON_BIN": f"/bin/bash {d}/neuron"}
        for k in ("AUTHOR", "COMMITTER"):
            env |= {f"GIT_{k}_NAME": "t", f"GIT_{k}_EMAIL": "t@example.com"}
        git = lambda *a: subprocess.run(["git", *a], cwd=d, env=env, check=True, capture_output=True, text=True).stdout.strip()
        (d / "neuron").write_text(f"echo \"$@\" >> {d}/calls\n")
        git("init", "-q", "--bare", "-b", "main", "remote.git")
        for name in ("kb", "other"):
            git("clone", "-q", "remote.git", name)
            git("-C", name, "checkout", "-q", "-B", "main")
            if name == "kb":
                (d / "kb/wiki").mkdir()
                (d / "kb/scripts").mkdir()
                (d / "kb/wiki/a.md").write_text("one\n")
                for f in ("neuron-sync.sh", "auto-commit.sh", "classify-check.sh"):
                    (d / "kb/scripts" / f).write_bytes((here / f).read_bytes())
                    (d / "kb/scripts" / f).chmod(0o755)
                (d / "kb/.gitignore").write_text(".neuron/\nscripts/*.log\n")
                git("-C", "kb", "add", "-A")
                git("-C", "kb", "commit", "-qm", "first")
                git("-C", "kb", "push", "-q", "-u", "origin", "main")
        (d / "other/wiki/b.md").write_text("from another machine\n")
        git("-C", "other", "add", "-A")
        git("-C", "other", "commit", "-qm", "other")
        git("-C", "other", "push", "-q", "origin", "main")
        (d / "kb/wiki/a.md").write_text("two\n")
        with open(d / "kb/scripts/classify-check.sh", "a") as fh:
            fh.write("# unsaved, not on the list\n")
        r = subprocess.run(["/bin/bash", str(d / "kb/scripts/neuron-sync.sh")], env=env, capture_output=True, text=True)
        self.assertEqual(git("-C", "remote.git", "show", "main:wiki/a.md"), "two", r.stdout + r.stderr)
        self.assertTrue((d / "kb/wiki/b.md").exists())
        self.assertIn("# unsaved", (d / "kb/scripts/classify-check.sh").read_text())
        self.assertNotIn("--age", (d / "calls").read_text())


if __name__ == "__main__":
    unittest.main()
