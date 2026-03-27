# Smart Medicine Dispenser

An IoT-connected smart medicine dispenser with automated scheduling, missed-dose prediction, caregiver alerts, and a real-time monitoring dashboard.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Streamlit Dashboard                          │
│          (overview · patients · schedule · dispense monitor         │
│           adherence · prediction · inventory · alerts)              │
└──────────────────────────────┬──────────────────────────────────────┘
                               │  HTTP (httpx)
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        FastAPI Backend                              │
│  /patients  /medicines  /schedules  /dispense  /alerts              │
│  /adherence  /predict                                               │
│                                                                     │
│  ┌─────────────────┐   ┌──────────────────┐   ┌─────────────────┐  │
│  │ DispenseService │   │ ScheduleService  │   │  StockService   │  │
│  │ AlertService    │   │ SchedulerService │   │                 │  │
│  └────────┬────────┘   └────────┬─────────┘   └────────┬────────┘  │
│           │                     │                       │           │
│  ┌────────▼─────────────────────▼───────────────────────▼────────┐  │
│  │                     PostgreSQL (SQLAlchemy ORM)               │  │
│  │  patients · caregivers · medicines · schedules                │  │
│  │  dispense_events · alerts · adherence_logs                    │  │
│  │  stock_logs · prediction_logs                                 │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────┐    ┌──────────────────────────────────┐   │
│  │   ML Inference       │    │   Hardware Abstraction Layer     │   │
│  │   (PyTorch model)    │    │   SimulatedGPIO / RaspberryPiGPIO│   │
│  └──────────────────────┘    └──────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| API backend | FastAPI + Uvicorn |
| Dashboard | Streamlit + Plotly |
| Database | PostgreSQL + SQLAlchemy 2 (ORM) |
| ML | PyTorch · NumPy · Pandas · scikit-learn |
| Hardware | RPi.GPIO (production) / SimulatedGPIO (dev) |
| Testing | pytest + SQLite in-memory |
| Config | python-dotenv |

---

## Project Structure

```
smart-dispenser/
├── app/
│   ├── api/              # FastAPI routers + Pydantic schemas
│   ├── dashboard/        # Streamlit pages + shared API client
│   ├── db/               # SQLAlchemy session, schema.sql, seed.sql, init_db.py
│   ├── hardware/         # HardwareInterface ABC, SimulatedGPIO, RaspberryPiGPIO
│   ├── ml/               # Data generation, model, training, inference
│   ├── models/           # SQLAlchemy ORM models
│   ├── services/         # Business logic (dispense, schedule, stock, alerts, scheduler)
│   └── config.py         # Centralised settings (loaded from .env)
├── data/                 # Generated training CSV
├── models_saved/         # Trained .pt checkpoint
├── tests/                # pytest suite (SQLite in-memory)
├── .env.example
├── pytest.ini
└── requirements.txt
```

---

## Setup

### 1. Clone and create a virtual environment

```bash
git clone <repo-url>
cd smart-dispenser
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env with your database credentials and preferences
```

Key variables:

| Variable | Default | Description |
|---|---|---|
| `DB_HOST` | `localhost` | PostgreSQL host |
| `DB_PORT` | `5432` | PostgreSQL port |
| `DB_NAME` | `smart_dispenser` | Database name |
| `DB_USER` | `postgres` | Database user |
| `DB_PASSWORD` | `admin123` | Database password |
| `HARDWARE_BACKEND` | `simulated` | `simulated` or `rpi` |
| `SCHEDULER_INTERVAL_SECONDS` | `10` | How often the scheduler polls (seconds) |
| `LOW_STOCK_THRESHOLD` | `5` | Global fallback stock warning level |
| `LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |

---

## PostgreSQL Setup

### Create the database

```bash
psql -U postgres -c "CREATE DATABASE smart_dispenser;"
```

### Apply schema

```bash
psql -U postgres -d smart_dispenser -f app/db/schema.sql
```

### Load seed data (optional — demo patients, medicines, schedules)

```bash
psql -U postgres -d smart_dispenser -f app/db/seed.sql
```

### Alternative: ORM-based init (development only)

```bash
python -m app.db.init_db
```

---

## Running the FastAPI Backend

```bash
uvicorn app.api.main:app --host 0.0.0.0 --port 8000 --reload
```

The background scheduler thread starts automatically on server startup.

Interactive API docs are available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Health check: `http://localhost:8000/health`

---

## Running the Streamlit Dashboard

In a separate terminal (with the FastAPI server already running):

```bash
streamlit run app/dashboard/main.py
```

The dashboard opens at `http://localhost:8501`. Navigate using the sidebar.

---

## Training the ML Model

The missed-dose predictor is a small PyTorch neural network trained on synthetic data.

### Step 1 — Generate training data

```bash
python -m app.ml.generate_data
# Output: data/training_data.csv  (~2 000 rows, ~30% missed-dose rate)
```

### Step 2 — Train the model

```bash
python -m app.ml.train
# Output: models_saved/missed_dose_model.pt
# Prints per-epoch train/val loss and accuracy
```

### Step 3 — Verify inference

```python
from app.ml.inference import MissedDoseInference

inf = MissedDoseInference()
result = inf.predict({
    "hour_of_day": 8,
    "day_of_week": 1,
    "prev_missed_doses": 0,
    "last_delay_minutes": 5,
    "doses_per_day": 2,
    "adherence_pct": 85.0,
    "stock_level": 12,
})
# {"probability": 0.14, "risk_label": "low", "confidence": 0.72}
```

Once `models_saved/missed_dose_model.pt` exists, the `/predict/{patient_id}` API endpoint uses it automatically. Before training it falls back to a heuristic (1 − mean adherence).

---

## Running Tests

```bash
pytest
# or with verbose output
pytest -v
```

Tests use SQLite in-memory (no PostgreSQL required) and mock all hardware calls.

---

## Demo Flow Walkthrough

1. **Start services** — launch PostgreSQL, then the FastAPI server, then the Streamlit dashboard.
2. **Load seed data** — run `seed.sql` to populate three patients, five medicines, and recent dispense history.
3. **Select a patient** — go to the **Patients** page, enter patient ID `1` (Ramesh Kumar), click **Load Patient**.
4. **View the overview** — the **Overview** page shows the next dose countdown, today's adherence %, active alerts, and recent events.
5. **Manual dispense** — go to **Dispense Monitor**, select a schedule, click **Dispense**. Watch the simulated servo log in the server console.
6. **Check adherence** — the **Adherence** page shows a 30-day line chart and a taken-vs-missed bar chart per medicine.
7. **Run a prediction** — go to **Prediction**, click **Run Prediction**. A Plotly gauge displays the miss probability. Use the sliders for what-if analysis.
8. **Manage stock** — the **Inventory** page shows progress bars per medicine. Aspirin starts near its low-stock threshold, triggering an alert.
9. **Resolve an alert** — go to **Alerts**, click **Resolve & Dispense** on the low-stock alert. The alert is resolved and a remote dispense event is logged.

---

## Raspberry Pi Deployment

To run on real hardware, set `HARDWARE_BACKEND=rpi` in `.env` and ensure `RPi.GPIO` is installed:

```bash
pip install RPi.GPIO
```

The `RaspberryPiGPIO` class in `app/hardware/raspberry_pi_gpio.py` is currently a stub — implement the GPIO pin assignments for your specific servo, LED, and button wiring before deploying.

Recommended additional steps for production:
- Use `systemd` units or `supervisord` to manage the FastAPI server and Streamlit processes.
- Point `DB_HOST` to a remote PostgreSQL instance or a managed database service.
- Set `HARDWARE_BACKEND=rpi` and `LOG_LEVEL=WARNING` in the production `.env`.
- Replace `allow_origins=["*"]` in `app/api/main.py` CORS config with the dashboard's actual origin.
