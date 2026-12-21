# AI Data Analyst Agent Platform

[![CI](https://github.com/Ga-lib/ai-data-analyst-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Ga-lib/ai-data-analyst-platform/actions/workflows/ci.yml)

A multi-agent AI system that takes a raw CSV or Excel file and produces a full analysis: data understanding, cleaning advice, exploratory statistics, charts, anomaly detection, forecasting, business insights, a downloadable PDF report, and a chat where you can ask questions about your data in plain English.

The key design rule: **all numbers are computed with pandas, never by the AI.** The language model only explains results that were already calculated, so it cannot invent statistics.

**Live demo:** https://ai-data-analyst-web-sof7.onrender.com (free hosting: the first load after a quiet period can take about a minute)

## Features

| Feature | How it works |
|---|---|
| Upload and profiling | Validates CSV/XLS/XLSX, detects column types, counts nulls and uniques |
| 7-agent analysis pipeline | LangGraph runs understanding, cleaning, EDA, anomaly detection, forecasting, visualization and business insights in order |
| Forecasting | Linear trend with optional seasonality, a 95% range, and a backtest error on held-out recent data. Needs a date column and at least 8 time periods. No extra API or paid service |
| Anomaly detection | IQR and z-score checks must both agree, plus duplicate rows and missing-value checks |
| Chart specs | Histograms, bar, scatter and line charts built as JSON from real data |
| Ask your data | The AI writes pandas code for a question, which runs in a locked-down sandbox, and the result is explained in plain English |
| PDF reports | Overview, insights, stats table, anomalies and charts in one download |
| Agent timeline | Every agent run is logged with start time, duration and errors |
| Saved history | Analyses and chat threads are stored per user |

## Screenshots

| Landing page | Analysis results |
|---|---|
| ![Landing page](docs/screenshots/landing.jpg) | ![Analysis results](docs/screenshots/analysis.jpg) |

| Charts | Ask your data |
|---|---|
| ![Charts](docs/screenshots/charts.jpg) | ![Chat](docs/screenshots/chat.jpg) |

## Architecture

```
Upload -> Firestore (metadata) + local file storage
             |
     POST /datasets/{id}/analyze
             v
  LangGraph:  understanding -> cleaning -> eda -> anomaly -> forecasting -> visualization -> insights
                                   (each step: pandas first, then the LLM explains)
             v
      Analysis saved to Firestore  -->  GET /analyses/{id}/report  (PDF)

POST /datasets/{id}/ask
   LLM writes pandas code -> AST safety check -> isolated subprocess (15 s limit)
   -> real result -> LLM explains it -> saved to the conversation
```

More detail: [docs/architecture.md](docs/architecture.md) and [docs/database-schema.md](docs/database-schema.md).

## Safety of AI-written code

Code from the model is never run directly. It first passes an AST validator that blocks imports, file access, `eval`/`exec`, dunder attributes and similar tricks. Then it runs in a separate Python process in isolated mode, with restricted builtins and a 15 second timeout. This is defense in depth, not a perfect sandbox, so a production deployment should also run the container with no network access and a read-only filesystem.

## Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, Recharts
- **Backend:** FastAPI, Pydantic v2, LangGraph, Groq API
- **Data:** pandas, NumPy, matplotlib, ReportLab
- **Database:** Firebase Firestore
- **Auth:** JWT (python-jose) with bcrypt password hashing
- **Tooling:** pytest, structlog, Docker, GitHub Actions

## API

All routes are under `/api/v1`. Interactive docs are at `/docs`.

| Method | Route | Purpose |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | Create account, get a token |
| POST | `/datasets/upload` | Upload a CSV or Excel file |
| GET | `/datasets` | List your datasets |
| GET | `/datasets/{id}/understand` | AI summary of the dataset |
| POST | `/datasets/{id}/analyze` | Run the full agent pipeline |
| POST | `/datasets/{id}/ask` | Ask a question in plain English |
| GET | `/analyses`, `/analyses/{id}` | Analysis history and full results |
| GET | `/analyses/{id}/report` | Download the PDF report |
| GET | `/conversations`, `/conversations/{id}` | Saved chat threads |

## Run locally

Requirements: Python 3.12, Node 20 or newer, a Firebase project with Firestore, and a free Groq API key.

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows (use source venv/bin/activate on Mac/Linux)
pip install -r requirements.txt
copy .env.example .env         # then fill in your own values
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the API. Put your Firebase service-account JSON at `backend/firebase-credentials.json`. Never commit it or `.env`.

Start the frontend in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:3000. The dev server forwards `/api` calls to the backend on port 8000.

Run the tests:

```bash
cd backend
pytest
```

## Run with Docker

```bash
cd backend
docker build -t ai-data-analyst .
docker run -p 8000:8000 --env-file .env ^
  -v "%cd%\firebase-credentials.json:/app/firebase-credentials.json:ro" ai-data-analyst
```

## Deploy

A `render.yaml` Blueprint deploys the API and the web app. Step-by-step guide with free Backblaze B2 storage: [docs/deployment.md](docs/deployment.md).

## Configuration

See `backend/.env.example` for every variable. The main ones: `FIREBASE_CREDENTIALS_PATH` (or `FIREBASE_CREDENTIALS_JSON` when hosting), `FIREBASE_PROJECT_ID`, `JWT_SECRET_KEY`, `GROQ_API_KEY`, `GROQ_MODEL`, `CORS_ORIGINS`, and `STORAGE_BACKEND` (`local` or `s3`, with the `S3_*` settings).

## Known limits

- Uploads default to local disk. For hosting, set `STORAGE_BACKEND=s3` to use any S3-compatible bucket.
- The AI sees column names and the first 3 rows of a dataset to write code. Do not upload sensitive data.
- Outlier checks need at least 8 rows.
- Forecasts need a date column and at least 8 time periods. They are projections from past data only.

## Roadmap

- Seasonal models with holiday effects
- Scheduled re-analysis when new data is uploaded

## License

MIT
# AI Data Analyst Agent Platform

[![CI](https://github.com/Ga-lib/ai-data-analyst-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Ga-lib/ai-data-analyst-platform/actions/workflows/ci.yml)

A multi-agent AI system that takes a raw CSV or Excel file and produces a full analysis: data understanding, cleaning advice, exploratory statistics, charts, anomaly detection, business insights, a downloadable PDF report, and a chat where you can ask questions about your data in plain English.

The key design rule: **all numbers are computed with pandas, never by the AI.** The language model only explains results that were already calculated, so it cannot invent statistics.

**Live demo:** https://ai-data-analyst-web-sof7.onrender.com (free hosting: the first load after a quiet period can take about a minute)

## Features

| Feature | How it works |
|---|---|
| Upload and profiling | Validates CSV/XLS/XLSX, detects column types, counts nulls and uniques |
| 6-agent analysis pipeline | LangGraph runs understanding, cleaning, EDA, anomaly detection, visualization and business insights in order |
| Anomaly detection | IQR and z-score checks must both agree, plus duplicate rows and missing-value checks |
| Chart specs | Histograms, bar, scatter and line charts built as JSON from real data |
| Ask your data | The AI writes pandas code for a question, which runs in a locked-down sandbox, and the result is explained in plain English |
| PDF reports | Overview, insights, stats table, anomalies and charts in one download |
| Agent timeline | Every agent run is logged with start time, duration and errors |
| Saved history | Analyses and chat threads are stored per user |

## Screenshots

| Landing page | Analysis results |
|---|---|
| ![Landing page](docs/screenshots/landing.jpg) | ![Analysis results](docs/screenshots/analysis.jpg) |

| Charts | Ask your data |
|---|---|
| ![Charts](docs/screenshots/charts.jpg) | ![Chat](docs/screenshots/chat.jpg) |

## Architecture

```
Upload -> Firestore (metadata) + local file storage
             |
     POST /datasets/{id}/analyze
             v
  LangGraph:  understanding -> cleaning -> eda -> anomaly -> visualization -> insights
                                   (each step: pandas first, then the LLM explains)
             v
      Analysis saved to Firestore  -->  GET /analyses/{id}/report  (PDF)

POST /datasets/{id}/ask
   LLM writes pandas code -> AST safety check -> isolated subprocess (15 s limit)
   -> real result -> LLM explains it -> saved to the conversation
```

More detail: [docs/architecture.md](docs/architecture.md) and [docs/database-schema.md](docs/database-schema.md).

## Safety of AI-written code

Code from the model is never run directly. It first passes an AST validator that blocks imports, file access, `eval`/`exec`, dunder attributes and similar tricks. Then it runs in a separate Python process in isolated mode, with restricted builtins and a 15 second timeout. This is defense in depth, not a perfect sandbox, so a production deployment should also run the container with no network access and a read-only filesystem.

## Stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, Recharts
- **Backend:** FastAPI, Pydantic v2, LangGraph, Groq API
- **Data:** pandas, NumPy, matplotlib, ReportLab
- **Database:** Firebase Firestore
- **Auth:** JWT (python-jose) with bcrypt password hashing
- **Tooling:** pytest, structlog, Docker, GitHub Actions

## API

All routes are under `/api/v1`. Interactive docs are at `/docs`.

| Method | Route | Purpose |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | Create account, get a token |
| POST | `/datasets/upload` | Upload a CSV or Excel file |
| GET | `/datasets` | List your datasets |
| GET | `/datasets/{id}/understand` | AI summary of the dataset |
| POST | `/datasets/{id}/analyze` | Run the full agent pipeline |
| POST | `/datasets/{id}/ask` | Ask a question in plain English |
| GET | `/analyses`, `/analyses/{id}` | Analysis history and full results |
| GET | `/analyses/{id}/report` | Download the PDF report |
| GET | `/conversations`, `/conversations/{id}` | Saved chat threads |

## Run locally

Requirements: Python 3.12, Node 20 or newer, a Firebase project with Firestore, and a free Groq API key.

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows (use source venv/bin/activate on Mac/Linux)
pip install -r requirements.txt
copy .env.example .env         # then fill in your own values
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the API. Put your Firebase service-account JSON at `backend/firebase-credentials.json`. Never commit it or `.env`.

Start the frontend in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:3000. The dev server forwards `/api` calls to the backend on port 8000.

Run the tests:

```bash
cd backend
pytest
```

## Run with Docker

```bash
cd backend
docker build -t ai-data-analyst .
docker run -p 8000:8000 --env-file .env ^
  -v "%cd%\firebase-credentials.json:/app/firebase-credentials.json:ro" ai-data-analyst
```

## Deploy

A `render.yaml` Blueprint deploys the API and the web app. Step-by-step guide with free Backblaze B2 storage: [docs/deployment.md](docs/deployment.md).

## Configuration

See `backend/.env.example` for every variable. The main ones: `FIREBASE_CREDENTIALS_PATH` (or `FIREBASE_CREDENTIALS_JSON` when hosting), `FIREBASE_PROJECT_ID`, `JWT_SECRET_KEY`, `GROQ_API_KEY`, `GROQ_MODEL`, `CORS_ORIGINS`, and `STORAGE_BACKEND` (`local` or `s3`, with the `S3_*` settings).

## Known limits

- Uploads default to local disk. For hosting, set `STORAGE_BACKEND=s3` to use any S3-compatible bucket.
- The AI sees column names and the first 3 rows of a dataset to write code. Do not upload sensitive data.
- Outlier checks need at least 8 rows.

## Roadmap

- Forecasting agent

## License

MIT
