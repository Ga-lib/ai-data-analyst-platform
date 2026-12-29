# Known issues

- The API sleeps on the free plan. The first request after a quiet period can take about a minute.
- The free Groq plan limits requests per minute. A busy moment shows "The AI service failed. Try again."
- "Ask in SQL" reads the whole file again for each question, so large files are slow on the free plan.
- Dates such as 03/04/2026 are read month first, the same as in the rest of the app.
- A correct SQL query can still answer a different question than the one that was meant. The SQL is shown so it can be checked.
