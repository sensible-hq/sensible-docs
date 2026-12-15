# Final steps: proofread and check links

Run these when Frances says she's ready for the final steps, after the hidden draft is on readme.io and she has edited it there. They work on the live page, so her edits are the base, and they change nothing she saved after the pull.

Scripts are in `.claude/skills/changelog/scripts/`. `<slug>` is the changelog's slug, such as `december-2026`.

## 1. Pull the live page

```bash
python3 $DOCS_DIR/.claude/skills/changelog/scripts/pull_changelog.py <slug> drafts/<slug>-changelog.pulled.md
cp drafts/<slug>-changelog.pulled.md drafts/<slug>-changelog.md
```

Make every fix in `drafts/<slug>-changelog.md` and keep the `.pulled.md` copy unchanged: the push compares the live page with it.

## 2. Run Vale

```bash
vale --minAlertLevel=suggestion drafts/<slug>-changelog.md
```

Fix every error and warning. Report each suggestion you don't take, with why, such as a method name Vale reads as an acronym.

## 3. Check every link

```bash
python3 $DOCS_DIR/.claude/skills/changelog/scripts/check_links.py drafts/<slug>-changelog.md
```

Every link must be `[text](doc:slug)` or `[text](reference:slug)`, with an optional `#anchor` on a `doc:` link, and point to a page and heading that exist. The script also fails on bare URLs and `DOC LINK NEEDED` markers. Fix each failure. Report each hidden page it notes: the link opens, but readers can't reach the page from the docs navigation.

## 4. Proofread

Read the whole page, intro first, and fix:
- Typos, doubled spaces, and stray editor markup such as `&#x20;`.
- Link syntax that renders wrong, such as punctuation inside the link text: `[portfolio)](doc:portfolio)`.
- Terms used two ways on the page. Use the docs' term: "configs", not "configurations".
- Sentences that run on, such as two "then" clauses in one sentence.
- An intro that leaves out an entry, or names one the page no longer has.
- Code examples that don't match the prose around them, such as a use case that rounds to 3 places and an example that rounds to 2.

Don't rewrite what Frances changed unless it has one of these problems.

## 5. Push the fixes

```bash
python3 $DOCS_DIR/.claude/skills/changelog/scripts/push_changelog.py <slug> drafts/<slug>-changelog.pulled.md drafts/<slug>-changelog.md
```

If the script refuses, Frances saved from the editor after the pull: go back to step 1 and redo the fixes on the new body. Never push a whole body over a page she may have changed.

Run Vale and `check_links.py` again on the pushed file, then report the fixes, a line each, and each suggestion or hidden page you left. Tell Frances to navigate away from the page and back before she edits: a refresh keeps the editor's old copy, and saving from it puts the old text back.
