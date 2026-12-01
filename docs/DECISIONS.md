# Implementation decisions

- The master specification governs business positioning and score gates when the supporting documents differ.
- Business identity merges observed redirect aliases and common protocol and www variants. Paths and meaningful query strings remain significant because a host can serve multiple businesses.
- Stage 1 is serial to make canonical duplicate handling predictable. Stage 2 defaults to one worker. A global authentication or subscription error pauses further submissions after the current bounded group settles.
- An existing or unverified capability cannot independently justify CONTACT_NOW. The initial policy requires a directly evidenced confirmed gap and feasible implementation for that action. Conditional delivery uses validation-first when appropriate.
- Weightings, thresholds, score cap, expiry and research limits are YAML settings. Run snapshots store instructions and settings with a content hash. Source records carry stable URL-derived IDs within a business research result.
- Report scores and counts are authoritative snapshot values produced from persisted results. Summary ratios use Excel formulas with cached snapshot values and named denominator definitions. Worksheets show all criterion points, point exclusions, and caps.
- Official role-based mailboxes, tagged business phones and links are extracted conservatively. An identified decision maker needs a matching name-and-role quote from an official source.
- Page cache shares SQLite with research runs. There is no second content-cache directory to manage. A local catalog of numbered tables and content signatures keeps the installation self-contained.
- The official CLI's current `login status` accepts the global configuration override for the forced login method. `--ignore-user-config` applies to `exec`, as verified on 0.172.0. [Codex configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference)
