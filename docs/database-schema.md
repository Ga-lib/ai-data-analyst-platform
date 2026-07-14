# Database Schema Design (MongoDB)

## Why MongoDB (not PostgreSQL)
This platform ingests semi-structured, variable-shape data (arbitrary CSV/Excel columns, 
AI-generated insights of varying structure, agent execution logs). MongoDB's document 
model avoids the schema rigidity of relational tables for this kind of variable, 
nested data, while still allowing structured querying via indexes.

## Modeling Principle: Embed vs. Reference
- **Embed** when data is small, bounded, and always accessed together with its parent.
- **Reference** when data is large, grows unbounded, or needs independent querying.

## Collections

### `users`
```json
{
  "_id": "ObjectId",
  "email": "string (unique, indexed)",
  "hashed_password": "string (bcrypt)",
  "full_name": "string",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```
**Indexes:** unique index on `email`

---

### `datasets`
```json
{
  "_id": "ObjectId",
  "user_id": "ObjectId (ref -> users, indexed)",
  "original_filename": "string",
  "storage_path": "string",
  "file_type": "enum: csv | xlsx | xls",
  "file_size_bytes": "int",
  "row_count": "int",
  "column_count": "int",
  "columns": [
    {
      "name": "string",
      "detected_type": "enum: numerical | categorical | datetime | text | boolean",
      "null_count": "int",
      "unique_count": "int"
    }
  ],
  "status": "enum: uploaded | analyzing | ready | failed",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```
**Indexes:** `user_id`, compound `(user_id, created_at)` for "recent uploads" queries

---

### `analyses`
```json
{
  "_id": "ObjectId",
  "dataset_id": "ObjectId (ref -> datasets, indexed)",
  "user_id": "ObjectId (ref -> users, indexed)",
  "status": "enum: pending | running | completed | failed",
  "agent_logs": [
    {
      "agent_name": "string",
      "status": "enum: pending | running | completed | failed",
      "started_at": "datetime",
      "completed_at": "datetime",
      "output_summary": "string",
      "error_message": "string | null"
    }
  ],
  "insights": [
    {
      "category": "enum: cleaning | eda | business | prediction | anomaly",
      "title": "string",
      "description": "string",
      "severity": "enum: info | warning | critical",
      "generated_at": "datetime"
    }
  ],
  "charts": [
    {
      "chart_type": "string",
      "title": "string",
      "config_json": "object (Plotly/Recharts config)"
    }
  ],
  "created_at": "datetime",
  "completed_at": "datetime | null"
}
```
**Indexes:** `dataset_id`, `user_id`, compound `(user_id, created_at)`

---

### `conversations`
```json
{
  "_id": "ObjectId",
  "dataset_id": "ObjectId (ref -> datasets, indexed)",
  "user_id": "ObjectId (ref -> users, indexed)",
  "messages": [
    {
      "role": "enum: user | assistant",
      "content": "string",
      "timestamp": "datetime"
    }
  ],
  "created_at": "datetime",
  "updated_at": "datetime"
}
```
**Indexes:** `dataset_id`, `user_id`

---

### `reports`
```json
{
  "_id": "ObjectId",
  "analysis_id": "ObjectId (ref -> analyses, indexed)",
  "user_id": "ObjectId (ref -> users, indexed)",
  "format": "enum: pdf | xlsx | csv | markdown",
  "storage_path": "string",
  "file_size_bytes": "int",
  "created_at": "datetime"
}
```
**Indexes:** `analysis_id`, `user_id`

## Indexing Strategy Summary
| Collection | Indexes |
|---|---|
| users | `email` (unique) |
| datasets | `user_id`, `(user_id, created_at)` |
| analyses | `dataset_id`, `user_id`, `(user_id, created_at)` |
| conversations | `dataset_id`, `user_id` |
| reports | `analysis_id`, `user_id` |

Indexes are created programmatically via Beanie model `Settings` classes 
(see `backend/app/models/`), not via manual migration scripts — this is 
standard practice for MongoDB ODMs.