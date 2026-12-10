# Rubric: first draft of a docs PR

Version: draft-grade-v2

Pass threshold: 0.7

Grade the draft as it stands. Answer each question with a calibrated probability between 0 and 1 that the answer is yes: around 0.50 means you can't tell. A grade at or above the pass threshold passes that question. Answer all five on one line in this order, optionally followed by a note, for example `0.8 0.4 0.7 0.6 0.9 the example felt made up`.

Claude grades first and blind, grades again after each revision, and saves its guess of Frances's grades before she sees these questions. Frances grades the final draft last. `scripts/docs_pr_metrics/draft_grade.py` reads the numbered list below, so keep each question on one line as `N. **key**: question`, and keep the `Version` and `Pass threshold` lines. Change the version whenever a question's wording changes, because a record compares grades only when both were given under the same version.

## Questions

1. **information architecture**: Is it placed and organized in a way that's modular (for example consistent w/ information typing frameworks like DITA or Diátaxis), maintainable, and consistent with the information architecture of the rest of the docs?
2. **example**: Does its example or scenario show a real reader's situation and why the feature matters? If it has none, does it need none?
3. **purpose**: Does it convey, clearly and as simply as possible, the purpose of the feature or the problem it solves, in the context of the product's overall feature set?
4. **gaps**: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?
5. **size**: Is it right-sized: as long as the reader's goal needs, and no longer?
