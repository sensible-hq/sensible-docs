# Rubric: first draft of a docs PR

Version: draft-grade-v1

Grade the draft as it stands. Answer each question with a calibrated probability between 0 and 1 that the answer is yes: around 0.50 means you can't tell. Answer all five on one line in this order, optionally followed by a note, for example `0.8 0.4 0.7 0.6 0.9 the example felt made up`.

Claude grades first and blind, and saves its guess of Frances's grades, before she sees these questions. `scripts/docs_pr_metrics/draft_grade.py` reads the numbered list below, so keep each question on one line as `N. **key**: question`.

## Questions

1. **information architecture**: Is it placed and organized where a reader with this goal would look, and does it fit the goals they already bring to Sensible?
2. **example**: Does its example or scenario show a real reader's situation and why the feature matters? If it has none, does it need none?
3. **purpose**: Does it convey, clearly and as simply as possible, the purpose of the feature or the problem it solves, in the context of the product's overall feature set?
4. **gaps**: Can a reader get from their goal to a result with no missing step and no missing concept?
5. **size**: Is it right-sized: as long as the reader's goal needs, and no longer?
