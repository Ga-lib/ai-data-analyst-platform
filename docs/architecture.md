# Architecture

## Layers

| Layer | Folder | Job |
|---|---|---|
| API routes | `backend/app/api/v1/` | HTTP, auth checks, ownership checks (403) |
| Agents | `backend/app/agents/` | One LLM call each: build prompt, call Groq, validate output |
| Prompts | `backend/app/prompts/` | System prompts and prompt builders, kept separate from logic |
| Graph | `backend/app/graph/` | LangGraph state and the ordered pipeline |
| Utils | `backend/app/utils/` | Pure pandas work: profiling, stats, anomalies, chart specs, safe executor, PDF builder |
| Repositories | `backend/app/repositories/` | All Firestore reads and writes |
| Models / Schemas | `backend/app/models/`, `schemas/` | Stored documents and request/response shapes |
| Core | `backend/app/core/` | Settings, database connection, security, LLM client |

## Analysis pipeline

State is a TypedDict passed through the nodes in this order:

1. **understanding**: summarizes what the dataset contains
2. **cleaning**: recommends cleaning steps
3. **eda**: pandas computes statistics, then the LLM narrates them
4. **anomaly**: pandas flags outliers, duplicates and missing data, then the LLM explains them
5. **forecasting**: numpy fits a trend (plus seasonality when two full cycles exist), builds a 95% range and a backtest error, then the LLM explains it. Datasets without a date column skip this step without an error
6. **visualization**: pandas builds chart specs as JSON, no LLM
7. **business_insights**: LLM turns the computed facts into 3 to 5 actions

Every node is wrapped by `with_log`, which records start, end, duration and failure into `agent_logs`. A failing node writes to `state["errors"]` and the pipeline continues, so one failure does not lose the other results. EDA, anomaly and forecasting steps keep their computed numbers even if the LLM step fails.

## Question answering ("ask your data")

1. Build a prompt with the question, column names and 3 sample rows.
2. The LLM returns pandas code that sets a variable named `result`.
3. `validate_code` parses the code into an AST and rejects banned nodes, names and attributes.
4. The code runs in `python -I` in a separate process with restricted builtins and a 15 second timeout.
5. The result (table, list, dict or scalar, capped in size) is explained by the LLM.
6. If the code fails, there is one retry that includes the error message.
7. Question, answer, code and result are appended to the conversation.

## Design decisions

- **Compute first, narrate second.** Statistics never come from the model.
- **Firestore with the repository pattern.** Routes never touch the database directly.
- **No composite indexes.** Lists are filtered by `user_id` and sorted in Python.
- **Sync routes for blocking work** (pandas, subprocess), so FastAPI runs them in a thread pool.
- **Embedded data.** Columns, insights, logs and messages live inside their parent document because they are always read together.
# Architecture

## Layers

| Layer | Folder | Job |
|---|---|---|
| API routes | `backend/app/api/v1/` | HTTP, auth checks, ownership checks (403) |
| Agents | `backend/app/agents/` | One LLM call each: build prompt, call Groq, validate output |
| Prompts | `backend/app/prompts/` | System prompts and prompt builders, kept separate from logic |
| Graph | `backend/app/graph/` | LangGraph state and the ordered pipeline |
| Utils | `backend/app/utils/` | Pure pandas work: profiling, stats, anomalies, chart specs, safe executor, PDF builder |
| Repositories | `backend/app/repositories/` | All Firestore reads and writes |
| Models / Schemas | `backend/app/models/`, `schemas/` | Stored documents and request/response shapes |
| Core | `backend/app/core/` | Settings, database connection, security, LLM client |

## Analysis pipeline

State is a TypedDict passed through the nodes in this order:

1. **understanding**: summarizes what the dataset contains
2. **cleaning**: recommends cleaning steps
3. **eda**: pandas computes statistics, then the LLM narrates them
4. **anomaly**: pandas flags outliers, duplicates and missing data, then the LLM explains them
5. **visualization**: pandas builds chart specs as JSON, no LLM
6. **business_insights**: LLM turns the computed facts into 3 to 5 actions

Every node is wrapped by `with_log`, which records start, end, duration and failure into `agent_logs`. A failing node writes to `state["errors"]` and the pipeline continues, so one failure does not lose the other results. EDA and anomaly steps keep their computed numbers even if the LLM step fails.

## Question answering ("ask your data")

1. Build a prompt with the question, column names and 3 sample rows.
2. The LLM returns pandas code that sets a variable named `result`.
3. `validate_code` parses the code into an AST and rejects banned nodes, names and attributes.
4. The code runs in `python -I` in a separate process with restricted builtins and a 15 second timeout.
5. The result (table, list, dict or scalar, capped in size) is explained by the LLM.
6. If the code fails, there is one retry that includes the error message.
7. Question, answer, code and result are appended to the conversation.

## Design decisions

- **Compute first, narrate second.** Statistics never come from the model.
- **Firestore with the repository pattern.** Routes never touch the database directly.
- **No composite indexes.** Lists are filtered by `user_id` and sorted in Python.
- **Sync routes for blocking work** (pandas, subprocess), so FastAPI runs them in a thread pool.
- **Embedded data.** Columns, insights, logs and messages live inside their parent document because they are always read together.
