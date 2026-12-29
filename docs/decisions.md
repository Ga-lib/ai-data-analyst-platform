# Decisions

**2026-12-29, "Ask in SQL"**

- **A new mode next to the pandas chat, not a replacement.** The chat, charts and login code did not change.
- **SQLite, one temporary file per request.** It is free, needs no server, and one user's query can never reach another user's data.
- **Safety check copied from Ga-lib/sql-mcp-server.** That package needs newer versions of shared libraries than this app uses, so the one file is copied with a note about where it comes from.
- **The chart type is chosen by plain rules, not by the AI.** The chart always shows the same rows as the table.
- **Dates are stored as ISO text.** SQLite's date functions only understand that form.
- **The eval uses the app's own code path**, including the retry, so the score is what a user would see.
