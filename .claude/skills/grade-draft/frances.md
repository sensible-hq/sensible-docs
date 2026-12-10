# grade-draft: Frances grades the final draft

The last grade of a draft, after every other grader. This invocation always stops for Frances, even in an unattended run, because her grades are the control and can't come from you. Show her no grade of yours or any other grader's, and no summary of their feedback, before she has saved hers.

In an experiment run, add `--run <label>` after the PR number in each command below, and link the pages on the run's branch.

## Step 1 — Save your guess of her grades

The final draft is the docs PR's head commit. In `pipeline-for-pr`, that's the style pass's commit, which your latest iteration graded. If you changed `docs/` after your latest iteration, grade the new commit first with the `claude` invocation in `SKILL.md`, as the next iteration, so your last grade and hers judge the same commit. Then guess what Frances will answer to each of the five questions, and save the guess; it goes with your latest iteration:

```bash
python3 scripts/docs_pr_metrics/draft_grade.py guess <N> <<'EOF'
{"guess": [0.0, 0.0, 0.0, 0.0, 0.0]}
EOF
```

Don't repeat the guess outside that call.

## Step 2 — Ask for her grades

Give her the branch link to each changed page, then the five questions from `python3 scripts/docs_pr_metrics/draft_grade.py questions` word for word, numbered. Ask her to answer on one line with five numbers between 0 and 1 in question order, optionally followed by a note, for example `0.8 0.4 0.7 0.6 0.9 the example felt made up`. Offer no recommendation and no default. Then stop and wait for her answer.

## Step 3 — Save her grades

```bash
python3 scripts/docs_pr_metrics/draft_grade.py frances <N> --commit <head-commit> <p1> <p2> <p3> <p4> <p5> <her note, in her words>
```

`<head-commit>` is the docs PR's head commit when you asked; if she says she graded another, use hers. If she answers in another form, confirm your reading of it in one line before saving. After the save, show this PR's rows from `list`: each of your iterations, each other grader's grades, and your guess, beside her grade, with the deltas. Her note is the useful data where a delta is large; don't argue with it.
