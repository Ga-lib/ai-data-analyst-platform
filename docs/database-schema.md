# Database Schema (Firebase Firestore)

The platform uses Firebase Firestore, a NoSQL document database. Each
collection below holds one document per record. Document IDs are generated
by Firestore. Access goes through the repository classes in
`backend/app/repositories/`, and every query is scoped by `user_id`.

## Collections

### users
| Field | Type | Notes |
|---|---|---|
| email | string | Unique, checked in code on register |
| hashed_password | string | bcrypt hash, never the raw password |
| full_name | string | |
| created_at, updated_at | timestamp | |

### datasets
| Field | Type | Notes |
|---|---|---|
| user_id | string | Owner |
| filename | string | Original file name |
| storage_path | string | Local path of the saved upload |
| file_type | string | csv, xlsx or xls |
| status | string | Upload and processing state |
| row_count | number | |
| columns | array of maps | Name, detected type, null count, unique count |
| created_at, updated_at | timestamp | |

Columns are embedded in the dataset document because they are always read
together with it and never queried alone.

### analyses
One document per run of the multi-agent pipeline.

| Field | Type | Notes |
|---|---|---|
| dataset_id, user_id | string | References and owner |
| status | string | |
| understanding_summary | string | From the understanding agent |
| cleaning_recommendations | array | From the cleaning agent |
| eda_stats_json | string | Statistics computed with pandas |
| eda_summary | string | Plain-English narration of the stats |
| charts | array of maps | Chart specs as JSON |
| insights | array of maps | category, title, description, severity |
| agent_logs | array of maps | Execution timeline per agent |
| errors | array | Errors from failed agent steps |
| created_at, completed_at | timestamp | |

### conversations
Chat threads for asking questions about one dataset.

| Field | Type | Notes |
|---|---|---|
| dataset_id, user_id | string | |
| messages | array of maps | role, content, timestamp, and for answers the code |
| created_at, updated_at | timestamp | |

New messages are appended with `ArrayUnion`.

## Relationships

```
users 1 --- * datasets 1 --- * analyses
                  |
                  +--- * conversations
```

## Notes
- Ownership: each route compares the document's `user_id` with the logged-in
  user and returns 403 on a mismatch. The database is only accessed from the
  backend through the Admin SDK.
- Sorting: lists are sorted in Python after filtering by `user_id`. This avoids
  needing a Firestore composite index.
- Secrets: the service-account JSON stays out of git (see `.env.example`).
