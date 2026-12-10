# Response to Gemini review, round 1

### round-1-information-architecture-1

Disagree: merging Anchor variables and Type variables into one "Named definitions" page would rename a published page (`doc:anchor-nuances`) and break its inbound links, for a PR that adds types and changes nothing about anchors. The concepts folder already holds one concept per page, and the new page points to Anchor variables for the shared rules rather than repeating them. The quoted line is verbatim on line 200 of the new page, with the link.

### round-1-example-1

Disagree: the minimal example Gemini asks for already comes first. "Define and use a type variable" (lines 17-37) shows a 2-field config with one `typeDefinition` and one `ref`, before "Extract amounts with decimal commas". Gemini made 0 tool calls this round and didn't read the brief, which frames the worked example around the 19-field decimal-comma request in the engine PR.

### round-1-gaps-1

Disagree: `.claude/preferences/editorial-preferences.md` says not to add tables for behavior the user can't configure, because a table implies configurability; visibility rules are fixed engine behavior. Each bullet already leads with a bold rule ("Sections don't see definitions from outside.") that scans like a table row.

### Changes not prompted by Gemini

Changed: checked 2 claims live and made them exact (commit fc64a8f6d). A ref with extra keys makes publishing fail with schema errors, so the page now says Sensible won't save or publish the config. An undefined ref and a cycle return null with `ConfigurationError: Undefined named type euAmont` and `ConfigurationError: Circular named type a -> b -> a`, so the page now quotes the messages with their prefix. Style pass: Vale clean, Jev 2 advisory `unsure` on headings, kept; the style guides are unchanged since my full read in step 5 this session.
