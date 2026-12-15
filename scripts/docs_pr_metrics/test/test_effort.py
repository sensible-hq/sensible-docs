import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import effort as E  # noqa: E402


def user(text, ts="2026-12-01T10:00:00Z", origin="human", **extra):
    rec = {"type": "user", "timestamp": ts, "message": {"role": "user", "content": text}, **extra}
    if origin:
        rec["origin"] = {"kind": origin}
    return rec


def reply(text, tools=()):
    content = [{"type": "text", "text": text}] + [{"type": "tool_use", "name": "Bash", "input": t} for t in tools]
    return {"type": "assistant", "message": {"content": content}}


def link(pr, ts, repo=E.M.DOCS_REPO):
    return {"type": "pr-link", "prNumber": pr, "prRepository": repo, "timestamp": ts}


@pytest.mark.parametrize("rec, expected", [
    (user("fix the intro"), "fix the intro"),
    (user([{"type": "text", "text": "see this"}, {"type": "image"}]), "see this"),
    (user("<command-name>/close-docs-pr</command-name>\n<command-args>857</command-args>"), "/close-docs-pr 857"),
    (user("Stop hook feedback: missing evidence", origin=None, isMeta=True), None),
    (user("Your usage limit has reset. Continue.", origin="auto-continuation"), None),
    (user("<task-notification>done</task-notification>", origin="task-notification"), None),
    (user([{"type": "tool_result", "content": "ok"}], origin=None), None),
    (user("[Request interrupted by user]"), None),
    (reply("hello"), None),
])
def test_typed_prompt_keeps_only_what_frances_typed(rec, expected):
    assert E.typed_prompt(rec) == expected


def test_shell_command():
    assert E.shell_command(user("<bash-input> ls -la</bash-input>", origin=None)) == "ls -la"
    assert E.shell_command(user("ls -la")) is None


def test_pr_links_ignores_other_repos_and_repeats():
    recs = [link(857, "t1"), link(857, "t2"), link(3523, "t3", "sensible-hq/sensible"), link(867, "t4"), link(857, "t5")]
    assert E.pr_links(recs) == [("t1", 857), ("t4", 867), ("t5", 857)]


@pytest.mark.parametrize("ts, expected", [
    ("2026-12-01T09:00:00Z", 857),   # before the first link: the session's first PR
    ("2026-12-01T11:00:00Z", 857),
    ("2026-12-01T13:00:00Z", 867),
])
def test_owner(ts, expected):
    links = [("2026-12-01T10:00:00Z", 857), ("2026-12-01T12:00:00Z", 867)]
    assert E.owner(ts, links) == expected


def test_session_prompts_split_at_links_and_carry_the_previous_reply():
    recs = [
        user("start the pipeline", ts="2026-12-01T09:00:00Z"),
        reply("Draft is up. Q1: a or b?"),
        link(857, "2026-12-01T09:30:00Z"),
        user("a", ts="2026-12-01T10:00:00Z"),
        user("<bash-input>git status</bash-input>", ts="2026-12-01T10:05:00Z", origin=None),
        link(867, "2026-12-01T12:00:00Z"),
        user("now the follow-up", ts="2026-12-01T13:00:00Z"),
    ]
    items, shell = E.session_prompts(recs, "s1", 857, linked=True)
    assert [i.text for i in items] == ["start the pipeline", "a"]
    assert items[1].context.endswith("Q1: a or b?")
    assert shell == ["git status"]
    items, _ = E.session_prompts(recs, "s1", 867, linked=True)
    assert [i.text for i in items] == ["now the follow-up"]


def test_session_named_only_in_a_checklist_counts_whole():
    recs = [user("one"), user("two"), link(900, "2026-12-01T00:00:00Z")]
    items, _ = E.session_prompts(recs, "s1", 857, linked=False)
    assert [i.text for i in items] == ["one", "two"]


def test_tool_strings_reaches_nested_inputs():
    rec = {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "input": {"command": "gh api x", "body": {"text": "Nested body"}}}]}}
    assert set(E.tool_strings(rec)) == {"gh api x", "Nested body"}


@pytest.mark.parametrize("body, expected", [
    ("Fixed in be2b86998: removed the line.", True),
    ("**Doc-test evidence**\n\n- page: report", True),
    ("It lists both, depending on the case (checked in the engine code)", True),   # text Claude sent
    ("this sounds inaccurate, does it list document types or configs?", False),
    ("Fixed it myself", False),
])
def test_claude_posted(body, expected):
    posted = [E.norm('gh api repos/x/pulls/1/comments/2/replies -f body="It lists both, depending on the case '
                     '(checked in the engine code) and more"')]
    assert E.claude_posted(body, posted) is expected


@pytest.mark.parametrize("text, expected", [
    ("a", "go_ahead"),
    ("Q3 b", "go_ahead"),
    ("1. a 2. c", "go_ahead"),
    ("go ahead!", "go_ahead"),
    ("ok go ahead", "go_ahead"),
    ("more comments", "go_ahead"),
    ("added another comment", "go_ahead"),
    ("ok unrelated: I'm collecting instances", "unrelated"),
    ("hey this is unrelated but disable the bot", "unrelated"),
    ("a but follow the pipeline skill", None),           # a pick with a condition goes to Jev
    ("add the example to the portfolio page", None),
    ("this is wrong", None),
])
def test_precheck(text, expected):
    assert E.precheck(text) == expected


def answers(**kw):
    return {k: kw.get(k, 0.0) for k in E.QUESTIONS}


@pytest.mark.parametrize("a, expected", [
    (answers(unrelated=0.9, corrects=0.9), "unrelated"),
    (answers(corrects=0.8, asks_new_work=0.9), "correction"),
    (answers(asks_new_work=0.8, asks_question=0.8), "new_request"),
    (answers(asks_question=0.9), "question"),
    (answers(approves=0.9), "go_ahead"),
    (answers(corrects=0.6, asks_question=0.6), "unsettled"),
])
def test_decide(a, expected):
    assert E.decide(a) == expected


def test_classify_falls_back_to_go_ahead_for_a_pick_with_a_condition(monkeypatch):
    def fake(state, questions, model):
        return {"answers": {k: {"noul": 0.4} for k in questions}}
    monkeypatch.setattr(E.jev, "call", fake)
    items = [E.Item("prompt", "", "a but follow the skill", 5, "s"),
             E.Item("prompt", "", "maybe reword this", 3, "s")]
    E.classify(items, "PR")
    assert [(i.kind, i.decided_by) for i in items] == [("go_ahead", "jev+code"), ("unsettled", "jev")]


def test_post_merge_commits_splits_direct_edits_from_follow_up_prs():
    log = ("\x1eaaa111111\x1f2026-12-01T23:44:07Z\x1fUpdated \"Fallbacks\" in docs\x1f\n8\t4\tdocs/f.md\n"
           "\x1ebbb222222\x1f2026-12-02T00:04:35Z\x1fFallback follow-ups (#867)\x1f\n40\t3\tdocs/f.md\n"
           "\x1eccc333333\x1f2026-12-02T01:00:00Z\x1fbinary only\x1f\n-\t-\tdocs/img.png\n")
    direct, followups = E.post_merge_commits(log, 857)
    assert direct == [{"sha": "aaa111111", "date": "2026-12-01T23:44:07Z",
                       "subject": 'Updated "Fallbacks" in docs', "lines": 12}]
    assert [(f["pr"], f["lines"]) for f in followups] == [(867, 43)]


def test_a_direct_edit_after_a_follow_up_on_the_same_page_belongs_to_the_follow_up():
    log = ("\x1ea1\x1f2026-11-20T21:00:00Z\x1fTest the example monthly (#840)\x1f\n6\t0\tdocs/ocr.md\n"
           "\x1ea2\x1f2026-11-20T22:17:00Z\x1fUpdated \"OCR preprocessor\" in docs\x1f\n9\t4\tdocs/ocr.md\n"
           "\x1ea3\x1f2026-11-20T22:30:00Z\x1fUpdated \"Other\" in docs\x1f\n1\t1\tdocs/other.md\n")
    direct, followups = E.post_merge_commits(log, 825)
    assert [d["sha"] for d in direct] == ["a3"]
    assert [f["pr"] for f in followups] == [840]


def record(**over):
    items = [{"source": "prompt", "ts": "2026-11-18T10:00:00Z", "text": "fix the intro", "words": 3,
              "where": "s1", "context": "", "kind": "correction", "decided_by": "jev", "answers": {}},
             {"source": "prompt", "ts": "2026-11-18T11:00:00Z", "text": "turn off the bot", "words": 4,
              "where": "s1", "context": "", "kind": "unrelated", "decided_by": "code", "answers": {}}]
    rec = {"pr": 857, "title": "Fallbacks", "merged": "2026-12-01T23:41:27Z", "sessions": [{"id": "s1"}],
           "prompts": {"tally": E.tally([E.Item(**i) for i in items]), "shell": 1, "items": items},
           "comments": {"tally": E.tally([]), "claude_replies_skipped": 2, "items": []},
           "branch": {"commits": 5, "hand_commits": 1, "hand_doc_lines": 2, "doc_lines": 100},
           "post_merge": {"direct": [{"sha": "a", "date": "2026-12-01", "subject": "Updated", "lines": 12, "words": 30}],
                          "followups": [], "until": "2026-12-08", "open": True},
           "verdict": None}
    rec.update(over)
    return rec


def test_render_leaves_unrelated_out_of_the_totals():
    out = E.render(record())
    assert "| Prompts in Claude Code | 1 | 3 words |" in out
    assert "1 prompt(s)" in out and "Claude's replies" in out
    assert "First prompt or comment 2026-11-18" in out
    assert "open until 2026-12-08" in out


def test_render_list_shows_both_sizes():
    out = E.render_list([record(guess={"size": "M", "why": "w"}, verdict={"size": "L", "note": ""})])
    assert "| #857 | main | docs | 2026-12-01 | 0 words | 1 | 3 | – | 1 | – | 0 | 30 words (open) | unknown | M | L |" in out


def test_an_old_check_still_shows():
    out = E.render_list([record(verdict={"feels": "more", "note": ""})])
    assert "| unknown | – | more |" in out
    assert "Your size: more" in E.render(record(verdict={"feels": "more", "note": ""}))


def test_verdict_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path))
    path = E.record_path(857)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(record()))
    assert E.main(["guess", "857", "M", "one session, two corrections"]) == 0
    assert E.main(["verdict", "857", "L", "the review took a day"]) == 0
    rec = json.loads(path.read_text())
    assert rec["guess"]["size"] == "M" and rec["verdict"] == {**rec["verdict"], "size": "L", "note": "the review took a day"}
    out = E.render(rec)
    assert "Claude's size guess: M. one session, two corrections" in out and "Your size: L (the review took a day)" in out
    with pytest.raises(SystemExit):
        E.main(["verdict", "857", "huge"])


def saved(tmp_path, monkeypatch, rec=None):
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path))
    path = E.record_path(857)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(rec or record()))
    return path


def test_both_guesses_then_both_sizes_in_one_verdict(tmp_path, monkeypatch, capsys):
    path = saved(tmp_path, monkeypatch)
    assert E.main(["guess", "857", "M", "two sessions"]) == 0
    assert E.main(["guess-feature", "857", "L", "touches three methods", "--drivers", "complex,broad-impact"]) == 0
    assert E.main(["verdict", "857", "S", "XL", "the spec changed twice", "--drivers", "underspecified"]) == 0
    assert "saved: #857 Frances sized it S, feature XL" in capsys.readouterr().out
    rec = json.loads(path.read_text())
    assert rec["feature_guess"] == {**rec["feature_guess"], "size": "L", "why": "touches three methods",
                                    "drivers": ["complex", "broad-impact"]}
    assert rec["verdict"] == {**rec["verdict"], "size": "S", "note": "the spec changed twice"}
    assert rec["feature_verdict"] == {**rec["feature_verdict"], "size": "XL", "drivers": ["underspecified"]}
    out = E.render(rec)
    assert "Claude's feature difficulty guess: L: complex, broad-impact. touches three methods" in out
    assert "Your feature difficulty: XL: underspecified" in out
    row = E.render_list([rec]).splitlines()[2]
    assert row.endswith("| M | S | L: complex, broad-impact | XL: underspecified | – |")


def test_a_feature_size_with_no_note_and_no_drivers(tmp_path, monkeypatch):
    path = saved(tmp_path, monkeypatch, record(guess={"size": "M", "why": "w"},
                                               feature_guess={"size": "M", "why": "w", "drivers": []}))
    assert E.main(["verdict", "857", "L", "S"]) == 0
    rec = json.loads(path.read_text())
    assert rec["verdict"]["size"] == "L" and rec["verdict"]["note"] == "" and rec["feature_verdict"]["size"] == "S"
    assert E.render_list([rec]).splitlines()[2].endswith("| M | L | M | S | – |")


def test_her_feature_size_is_refused_until_both_guesses_are_saved(tmp_path, monkeypatch):
    path = saved(tmp_path, monkeypatch)
    with pytest.raises(SystemExit, match="save Claude's guess and guess-feature for #857"):
        E.main(["verdict", "857", "M", "L", "note"])
    assert E.main(["guess", "857", "M", "w"]) == 0
    with pytest.raises(SystemExit, match="save Claude's guess-feature for #857"):
        E.main(["verdict", "857", "M", "L"])
    assert json.loads(path.read_text())["verdict"] is None  # nothing saved by a refused verdict
    assert E.main(["guess-feature", "857", "L", "w"]) == 0
    assert E.main(["verdict", "857", "M", "L"]) == 0


def test_the_one_size_verdict_still_works_and_keeps_a_feature_rating(tmp_path, monkeypatch):
    fv = {"size": "XL", "drivers": [], "at": "x"}
    path = saved(tmp_path, monkeypatch, record(feature_verdict=fv))
    assert E.main(["verdict", "857", "M", "it felt medium"]) == 0  # no guesses needed for the old form
    rec = json.loads(path.read_text())
    assert rec["verdict"]["size"] == "M" and rec["verdict"]["note"] == "it felt medium"
    assert rec["feature_verdict"] == fv


@pytest.mark.parametrize("argv, message", [
    (["guess-feature", "857", "L", "w", "--drivers", "hard"], "not a driver"),
    (["guess-feature", "857", "XXL", "w"], "invalid choice"),
    (["verdict", "857", "M", "--drivers", "complex"], "goes with a feature size"),
    (["verdict", "857", "M", "L", "note", "extra"], "quote the note"),
])
def test_bad_feature_arguments_are_refused(tmp_path, monkeypatch, capsys, argv, message):
    saved(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):
        E.main(argv)
    assert message in capsys.readouterr().err


def test_a_record_from_before_feature_difficulty_loads_and_lists(tmp_path, monkeypatch, capsys):
    old = record(guess={"size": "M", "why": "w"}, verdict={"size": "L", "note": ""})
    assert "feature_guess" not in old
    saved(tmp_path, monkeypatch, old)
    assert E.main(["list"]) == 0
    assert capsys.readouterr().out.splitlines()[2].endswith("| M | L | – | – | – |")
    out = E.render(old)
    assert "Claude's feature difficulty guess: none yet" in out and "Your feature difficulty: none yet" in out
    assert E.main(["guess-feature", "857", "S", "one method"]) == 0  # and takes a feature guess


def test_her_satisfaction_saves_with_her_sizes_and_passes_at_point_seven(tmp_path, monkeypatch, capsys):
    path = saved(tmp_path, monkeypatch, record(guess={"size": "M", "why": "w"},
                                               feature_guess={"size": "M", "why": "w", "drivers": []}))
    assert E.main(["verdict", "857", "L", "S", "--satisfaction", "0.7"]) == 0
    assert "saved: #857 Frances sized it L, feature S, satisfaction 0.7, pass" in capsys.readouterr().out
    rec = json.loads(path.read_text())
    assert rec["satisfaction"]["score"] == 0.7
    assert "Your satisfaction with the whole experience: 0.7, pass" in E.render(rec)
    assert E.render_list([rec]).splitlines()[2].endswith("| M | L | M | S | 0.7, pass |")
    assert E.main(["verdict", "857", "L", "--satisfaction", "0.65"]) == 0  # with the effort size alone too
    rec = json.loads(path.read_text())
    assert E.satisfaction_cell(rec["satisfaction"]) == "0.65, fail" and rec["feature_verdict"]["size"] == "S"
    assert E.main(["verdict", "857", "M"]) == 0  # a verdict without it keeps the one saved
    assert json.loads(path.read_text())["satisfaction"]["score"] == 0.65
    assert "Your satisfaction with the whole experience: none yet" in E.render(record())


@pytest.mark.parametrize("value", ["1.2", "-0.1", "high"])
def test_a_satisfaction_outside_zero_to_one_is_refused(tmp_path, monkeypatch, capsys, value):
    path = saved(tmp_path, monkeypatch)
    with pytest.raises(SystemExit):
        E.main(["verdict", "857", "M", "--satisfaction", value])
    assert "not a number from 0 to 1" in capsys.readouterr().err
    assert json.loads(path.read_text())["verdict"] is None


def test_a_rerun_keeps_the_feature_ratings(tmp_path, monkeypatch):
    fg, fv = {"size": "L", "why": "w", "drivers": [], "at": "x"}, {"size": "XL", "drivers": [], "at": "x"}
    sat = {"score": 0.8, "at": "x"}
    path = saved(tmp_path, monkeypatch, record(feature_guess=fg, feature_verdict=fv, satisfaction=sat))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(E, "measure", lambda pr, repo: record(**dict.fromkeys(E.RATINGS)))
    assert E.main(["report", "857"]) == 0
    rec = json.loads(path.read_text())
    assert rec["feature_guess"] == fg and rec["feature_verdict"] == fv and rec["satisfaction"] == sat


def test_added_tests_counts_page_tests_and_table_rows_but_not_the_table_test():
    diff = "\n".join([
        "+++ b/docs/p.md",
        '+{/* code test {"testId": "extract_example", "description": "x"} */}',
        '+{/* test {"testId": "ui_tab", "description": "y"} */}',
        '+{/* table test {"testId": "rows_tests", "table": "t"} */}',
        '+{/* row {"rowId": "first", "fixture": {"name": "f"}} */}',
        '+{/* row {"rowId": "second"} */}',
        '-{/* code test {"testId": "removed_one"} */}',
        ' {/* code test {"testId": "unchanged_one"} */}',
    ])
    assert E.added_tests(diff) == {"extract_example", "ui_tab", "row:first", "row:second"}


def test_claim_files_finds_the_prs_lists_and_records_only():
    d = E.CLAIMS_DIR
    paths = [f"{d}/pr-857-fallback/claims/pr857-claims.json", f"{d}/pr-857-fallback/claims/pr857-scored.json",
             f"{d}/pr-857-fallback/fallback_llm_unknown.json", f"{d}/pr-857-fallback/files/response_1.json",
             f"{d}/pr-857-fallback/README.md", f"{d}/pr-8570-other/x.json", f"{d}/pr-858-batch/y.json"]
    claims, scored, records = E.claim_files(paths, 857)
    assert claims.endswith("pr857-claims.json") and scored.endswith("pr857-scored.json")
    assert records == [f"{d}/pr-857-fallback/fallback_llm_unknown.json"]


def test_coverage():
    scored = [{"verdict": "test"}] * 4 + [{"verdict": "skip"}]
    cov = E.coverage([{}] * 10, scored, records=2, tests=1)
    assert (cov["percent"], cov["percent_worth_testing"]) == (30, 75)
    assert E.coverage([{}] * 2, None, records=3, tests=0)["percent"] == 100     # capped
    assert E.coverage(None, None, records=1, tests=0)["percent"] is None        # no list saved


def test_render_says_when_no_claims_list_was_saved():
    cov = E.coverage(None, None, records=3, tests=0)
    assert "unknown, because no claims list was saved" in E.render(record(claims=cov))
    cov = E.coverage([{}] * 19, [{"verdict": "test"}] * 15, records=5, tests=1)
    assert "32% of 19 claims, 40% of the 15 Jev scored worth testing" in E.render(record(claims=cov))


def test_a_follow_up_that_only_adds_tests_leaves_the_pages_edits_with_this_pr():
    log = ("\x1ea1\x1f2026-11-20T21:00:00Z\x1fTest the example monthly (#840)\x1f\n6\t0\tdocs/ocr.md\n"
           "\x1ea2\x1f2026-11-20T22:17:00Z\x1fUpdated \"OCR preprocessor\" in docs\x1f\n9\t4\tdocs/ocr.md\n")
    direct, followups = E.post_merge_commits(log, 825, tests_only={840})
    assert [d["sha"] for d in direct] == ["a2"] and [f["pr"] for f in followups] == [840]


@pytest.mark.parametrize("diff, expected", [
    ('+++ b/d.md\n+{/* code test {"testId": "x"} */}\n+\n+{/* code test end */}', True),
    ('+++ b/d.md\n+{/* inline config */}\n+Some new prose.', False),
    ('+++ b/d.md\n-Old prose.\n+{/* test end */}', False),
    ("", False),
])
def test_markup_only(diff, expected):
    assert E.markup_only(diff) is expected


@pytest.mark.parametrize("old, new, expected", [
    ("", "one two three", (3, 0)),                      # a new page
    ("one two three", "one 2 three", (1, 1)),           # a reworded word counts both ways
    ("a b c d", "a d", (0, 2)),
    ("same words\nhere", "same   words here", (0, 0)),  # whitespace isn't a change
])
def test_word_change(old, new, expected):
    assert E.word_change(old, new) == expected


def test_render_list_normalizes_by_words_changed():
    out = E.render_list([record(size={"pages": 1, "words_added": 1500, "words_removed": 500, "words_changed": 2000})])
    assert "| #857 | main | docs | 2026-12-01 | 2,000 words | 1 | 3 | 0 | 1 | 0.5 |" in out


def test_render_gives_the_ratios_for_one_pr():
    out = E.render(record(size={"pages": 1, "words_added": 1500, "words_removed": 500, "words_changed": 2000}))
    assert "you typed 0.00 words, and made 0.5 corrections per 1,000 words changed" in out


def test_claudes_direct_commits_to_v0_are_not_post_merge_edits():
    bot = E.M.BOT_AUTHOR_EMAIL
    log = (f"\x1ea1\x1f2026-12-04T10:00:00Z\x1fFix a link\x1f{bot}\x1f\x1f\n1\t1\tdocs/f.md\n"
           "\x1ea2\x1f2026-12-04T11:00:00Z\x1fFix\x1fme@x\x1fCo-Authored-By: Claude Opus 5.5 <n@a.com>\x1f\n1\t1\tdocs/f.md\n"
           "\x1ea3\x1f2026-12-04T12:00:00Z\x1fUpdated \"F\" in docs\x1ffrances@sensible.so\x1f\x1f\n2\t2\tdocs/f.md\n")
    direct, _ = E.post_merge_commits(log, 857)
    assert [d["sha"] for d in direct] == ["a3"]


def test_pr_kind():
    assert E.pr_kind(["docs/a.md", "scripts/x.py"]) == "docs"
    assert E.pr_kind(["reference/api.json"]) == "docs"
    assert E.pr_kind([".claude/skills/x/SKILL.md", "scripts/x.py"]) == "tooling"


@pytest.mark.parametrize("path, head, counts", [
    ("scripts/bot/gh-bot", "#!/usr/bin/env bash", True),
    (".claude/skills/effort-report/SKILL.md", "---\nname: effort-report", True),
    ("scripts/docs_pr_metrics/jev-recordings/ab12.json", "{", False),
    ("scripts/doc-detective/fixtures/x/config.json", "{", False),
    ("scripts/doc-detective/reports/page.html", "<html>", False),
    ("scripts/doc-detective/TEST-MATRIX.md", "# Docs test matrix", False),
    ("style-rules/HIERARCHY.md", "# Style rule hierarchy\n\nGenerated by `python3 rule_map.py`", False),
    ("llms.txt", "Don't edit this by hand", False),
    (".claude/settings.json", "{", False),
    (".claude-session", "x", False),
    (".claude/sessions/effort-report/checklist.md", "# checklist", False),
])
def test_tooling_file(path, head, counts):
    assert E.tooling_file(path, head) is counts


def test_tooling_size_splits_code_and_prose_and_skips_generated():
    numstat = "\n".join([
        "100\t20\tscripts/bot/bot_token.py",
        "30\t0\t.claude/skills/x/SKILL.md",
        "5000\t0\tscripts/docs_pr_metrics/jev-recordings/a.json",
        "-\t-\tassets/x.png",
        "4\t1\t.claude/settings.json",
    ])
    size = E.tooling_size_from(numstat, {})
    assert (size["lines_changed"], size["code_lines"], size["prose_lines"]) == (150, 120, 30)
    assert (size["files"], size["skipped_files"]) == (2, 3)
    assert size["counted"] == ["scripts/bot/bot_token.py", ".claude/skills/x/SKILL.md"]


def tooling_record(**over):
    rec = record(kind="tooling", claims=None,
                 size={"files": 2, "lines_changed": 200, "code_lines": 150, "prose_lines": 50, "skipped_files": 4},
                 post_merge={"direct": [], "followups": [{"sha": "b", "date": "2026-12-03", "pr": 872,
                                                          "subject": "Fix (#872)", "lines": 40, "rework_lines": 12}],
                             "until": "2026-12-10", "open": False})
    rec.update(over)
    return rec


def test_render_tooling_pr():
    out = E.render(tooling_record())
    assert "Tooling PR (changes no docs pages). Size: 200 lines changed in 2 file(s)" in out
    assert "Per line changed: you typed 0.01 words, and made 5 corrections per 1,000 lines changed" in out
    assert "| Rework: this PR's lines that follow-up PRs changed or removed | 1 PR(s) | 12 lines |" in out
    assert "- Follow-up: #872 Fix (#872) (changed or removed 12 of this PR's lines; 40 lines changed" in out
    assert "Claim coverage" not in out


def test_render_list_groups_by_kind_and_gives_rework_for_tooling():
    out = E.render_list([tooling_record(), record()])
    rows = out.splitlines()[2:]
    assert rows[0].startswith("| #857 | main | docs |")
    assert rows[1] == "| #857 | main | tooling | 2026-12-01 | 200 lines | 1 | 3 | 0.01 | 1 | 5 | 0 | 12 rework lines | – | – | – | – | – | – |"


def test_a_follow_up_squash_with_claudes_trailer_is_still_a_follow_up():
    bot = E.M.BOT_AUTHOR_EMAIL
    log = (f"\x1ea1\x1f2026-12-03T10:00:00Z\x1fFix the report (#872)\x1f{bot}\x1f"
           "Co-Authored-By: Claude Opus 5.5 <n@a.com>\x1f\n3\t1\tscripts/x.py\n")
    direct, followups = E.post_merge_commits(log, 871)
    assert direct == [] and [f["pr"] for f in followups] == [872]


def test_split_diff_keeps_every_file():
    diff = "\n".join(["--- a/scripts/x.py", "+++ b/scripts/x.py", "@@ -1 +1 @@", "-old line", "+new line",
                      "--- /dev/null", "+++ b/.claude/skills/y/SKILL.md", "@@ -0,0 +1 @@", "+added"])
    added, deleted = E.split_diff(diff)
    assert added == {"scripts/x.py": ["new line"], ".claude/skills/y/SKILL.md": ["added"]}
    assert deleted == {"scripts/x.py": ["old line"]}


def test_rework_counts_only_this_prs_lines_a_follow_up_changed():
    mine = {"scripts/x.py": ["def report(rec): return render(rec)", "x = 1"]}
    later = {"scripts/x.py": ["def report(rec): return render(rec)", "unrelated old line of code"]}
    assert E.M.fix_overlap(mine, later) == 1      # the short "x = 1" never counts; the other old line wasn't ours


def test_a_store_outside_a_clone_needs_no_check(tmp_path):
    E.check_private(tmp_path)  # no git repo: nothing to check, no error


def test_a_store_in_a_public_clone_is_refused(tmp_path, monkeypatch):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", "https://github.com/sensible-hq/sensible-docs.git"], check=True)
    real = subprocess.run

    def fake(cmd, **kw):
        if cmd[:3] == ["gh", "repo", "view"]:
            return subprocess.CompletedProcess(cmd, 0, "PUBLIC\n", "")
        return real(cmd, **kw)
    monkeypatch.setattr(E.subprocess, "run", fake)
    with pytest.raises(SystemExit, match="isn't private"):
        E.check_private(tmp_path)


def test_publish_commits_the_store_and_reports_a_failed_push(tmp_path, capsys):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        subprocess.run(["git", "-C", str(tmp_path), "config", k, v], check=True)
    (tmp_path / "records").mkdir()
    (tmp_path / "records/pr-1.json").write_text("{}")
    E.publish(tmp_path, "#1: effort report")
    log = subprocess.run(["git", "-C", str(tmp_path), "log", "--format=%s"], capture_output=True, text=True).stdout
    assert log.strip() == "#1: effort report" and "push failed" in capsys.readouterr().err
    E.publish(tmp_path, "#1: nothing new")  # no change, no commit
    log = subprocess.run(["git", "-C", str(tmp_path), "log", "--format=%s"], capture_output=True, text=True).stdout
    assert log.count("\n") == 1


def test_every_report_shows_both_sizes_even_before_either_is_given():
    out = E.render(record())
    assert "Claude's size guess: none yet" in out and "Your size: none yet" in out
    assert out.index("Claude's size guess") < out.index("| What you did |")


# --- experiment runs --------------------------------------------------------------------------------------

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
MARKER = {"label": "no-style", "docs_pr": 857, "branch": "docs-run-no-style", "note": "is the style pass worth it?",
          "skipped": ["step 5 full style pass: the control"]}


@pytest.fixture
def marked(tmp_path, monkeypatch):
    """Run from an experiment worktree that holds its marker, with the store in a scratch folder."""
    wt = tmp_path / "wt"
    (wt / ".claude").mkdir(parents=True)
    subprocess.run(["git", "-C", str(wt), "init", "-q", "-b", MARKER["branch"]], check=True)
    (wt / ".claude/experiment-run.json").write_text(json.dumps(MARKER))
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path / "store"))
    monkeypatch.chdir(wt)
    return wt


def test_a_runs_sizes_go_to_its_own_record(marked, capsys):
    main, run = E.record_path(857), E.record_path(857, "no-style")
    for path, rec in ((main, record()), (run, record(run={"label": "no-style", "started": "x", "note": MARKER["note"],
                                                           "skipped": []}))):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec))
    before = main.read_bytes()
    assert E.main(["guess", "857", "S", "one sitting"]) == 0
    assert E.main(["verdict", "857", "M", "short", "--run", "no-style"]) == 0  # a flag that agrees is fine
    assert "Saving to run `no-style`" in capsys.readouterr().out
    assert main.read_bytes() == before
    rec = json.loads(run.read_text())
    assert rec["guess"]["size"] == "S" and rec["verdict"]["size"] == "M" and rec["run"]["label"] == "no-style"
    assert rec["run"]["skipped"] == MARKER["skipped"]  # the marker's skips are added
    with pytest.raises(SystemExit, match="--run says run `other`"):
        E.main(["guess", "857", "S", "x", "--run", "other"])
    with pytest.raises(SystemExit, match="isn't a run label"):
        E.main(["guess", "857", "S", "x", "--run", "Bad"])


def test_a_runs_report_takes_its_run_object_from_the_marker(marked, monkeypatch, capsys):
    monkeypatch.setattr(E, "measure", lambda pr, repo: record(guess=None))
    with pytest.raises(SystemExit, match="docs #857, not #858"):
        E.main(["report", "858"])
    assert E.main(["report", "857"]) == 0
    assert "Saving to run `no-style`" in capsys.readouterr().out
    path = E.record_path(857, "no-style")
    first = json.loads(path.read_text())["run"]
    assert first["note"] == MARKER["note"] and first["skipped"] == MARKER["skipped"]
    assert E.main(["guess", "857", "S", "x"]) == 0
    assert E.main(["report", "857"]) == 0  # a rerun keeps the run object and the sizes
    rec = json.loads(path.read_text())
    assert rec["run"] == first and rec["guess"]["size"] == "S"
    assert not E.record_path(857).exists()


def test_with_no_marker_a_save_goes_to_the_main_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path / "store"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(E, "measure", lambda pr, repo: record(guess=None))
    assert E.main(["report", "857"]) == 0
    assert "Saving to the main run" in capsys.readouterr().out
    assert E.record_path(857).is_file() and "run" not in json.loads(E.record_path(857).read_text())


def test_list_shows_and_filters_by_run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path))
    for path, rec in ((E.record_path(857), record()),
                      (E.record_path(857, "no-style"), record(run={"label": "no-style"}))):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec))
    E.main(["list"])
    out = capsys.readouterr().out
    assert "| #857 | main | docs |" in out and "| #857 | no-style | docs |" in out
    E.main(["list", "--run", "no-style"])
    out = capsys.readouterr().out
    assert "| #857 | no-style |" in out and "| main |" not in out


def test_a_runs_feature_ratings_go_to_its_own_record(marked, capsys):
    main, run = E.record_path(857), E.record_path(857, "no-style")
    for path, rec in ((main, record()), (run, record(run={"label": "no-style", "started": "x", "note": MARKER["note"],
                                                           "skipped": []}))):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec))
    before = main.read_bytes()
    assert E.main(["guess", "857", "S", "one sitting"]) == 0
    assert E.main(["guess-feature", "857", "M", "one method"]) == 0
    assert E.main(["verdict", "857", "S", "L", "harder than it looked"]) == 0
    assert capsys.readouterr().out.count("Saving to run `no-style`") == 3
    assert main.read_bytes() == before
    rec = json.loads(run.read_text())
    assert rec["feature_guess"]["size"] == "M" and rec["feature_verdict"]["size"] == "L"
    E.main(["list", "--run", "no-style"])
    assert "| #857 | no-style |" in capsys.readouterr().out
