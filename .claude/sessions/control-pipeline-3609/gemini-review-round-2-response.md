# Response to Gemini review, round 2

### round-2-gaps-1

Changed: `euAmont` is deliberate: it shows the error a misspelled name produces, and it's the exact message a live extraction returned. Gemini reading it as a typo shows a reader could too, so the Errors section now says "a field that misspells `euAmount` as `euAmont` returns `ConfigurationError: Undefined named type euAmont`" (commit 0bc28609f).

### round-2-gaps-2

Changed: reordered the paragraph to state the save-time behavior first, then the extraction-time check and its consequence: "Sensible doesn't check names when you save a config. It checks a reference only when it extracts the field that uses it, so a field that Sensible skips … reports no error." (commit 0bc28609f). Style pass: Vale clean, Jev 2 ok.
