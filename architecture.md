# Architecture

## Component Diagram

```
┌──────────────────────────────────────────────────────────────────────────────┐
│  PRESENTATION LAYER                                                          │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐  │
│  │  Streamlit Dashboard  (app/dashboard/)                                 │  │
│  │                                                                        │  │
│  │  main.py ──► overview   patients   schedule   dispense_monitor         │  │
│  │              adherence  prediction inventory  alerts                   │  │
│  │                         │                                              │  │
│  │                  api_client.py  (httpx GET/POST, st.cache_data TTL)    │  │
│  └────────────────────────────────┬───────────────────────────────────────┘  │
└───────────────────────────────────│──────────────────────────────────────────┘
                                    │  HTTP / JSON
┌───────────────────────────────────▼──────────────────────────────────────────┐
│  API LAYER                                                                   │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐  │
│  │  FastAPI  (app/api/)                                                   │  │
│  │                                                                        │  │
│  │  main.py  ──► patients.py   medicines.py   schedules.py               │  │
│  │               dispense.py   alerts.py      adherence.py               │  │
│  │               prediction.py                                           │  │
│  │                                                                        │  │
│  │  schemas.py  (Pydantic request / response models)                     │  │
│  └────────────────────────────────┬───────────────────────────────────────┘  │
└───────────────────────────────────│──────────────────────────────────────────┘
                                    │  Python (injected Session)
┌───────────────────────────────────▼──────────────────────────────────────────┐
│  SERVICE LAYER                                                               │
│                                                                              │
│  ┌───────────────┐  ┌────────────────┐  ┌──────────────┐  ┌─────────────┐   │
│  │DispenseService│  │ScheduleService │  │ StockService │  │ AlertService│   │
│  │               │  │                │  │              │  │             │   │
│  │trigger_dispense  │create_schedule │  │deduct_stock  │  │create_alert │   │
│  │get_next_dispense │get_due_schedules  │check_low_stock  │trigger_remote   │
│  │get_history    │  │update_next     │  │get_status    │  │get_active   │   │
│  └───────┬───────┘  └────────────────┘  └──────────────┘  └─────────────┘   │
│          │                                                                   │
│  ┌───────▼──────────────────────────────────────────────────────────────┐    │
│  │  SchedulerService  (daemon thread, polls every SCHEDULER_INTERVAL_S) │    │
│  │  get_due_schedules() → trigger_dispense() → check_low_stock()        │    │
│  └──────────────────────────────────────────────────────────────────────┘    │
└──────────┬──────────────────────────────────────────┬────────────────────────┘
           │  SQLAlchemy ORM                          │  get_hardware()
┌──────────▼───────────────────────┐    ┌─────────────▼──────────────────────┐
│  DATA LAYER                      │    │  HARDWARE LAYER                    │
│                                  │    │                                    │
│  PostgreSQL                      │    │  HardwareInterface (ABC)           │
│  ┌───────────┐  ┌──────────────┐ │    │  ┌─────────────────────────────┐  │
│  │ patients  │  │  medicines   │ │    │  │  SimulatedGPIO              │  │
│  │ caregivers│  │  schedules   │ │    │  │  (print + time.sleep)       │  │
│  │ pcg_map   │  │  dispense_   │ │    │  └─────────────────────────────┘  │
│  └───────────┘  │  events      │ │    │  ┌─────────────────────────────┐  │
│  ┌───────────┐  └──────────────┘ │    │  │  RaspberryPiGPIO  (stub)    │  │
│  │  alerts   │  ┌──────────────┐ │    │  │  (requires RPi.GPIO)        │  │
│  │ adherence_│  │ prediction_  │ │    │  └─────────────────────────────┘  │
│  │   logs    │  │    logs      │ │    └────────────────────────────────────┘
│  └───────────┘  └──────────────┘ │
│  ┌────────────────────────────┐  │    ┌────────────────────────────────────┐
│  │       stock_logs           │  │    │  ML LAYER  (app/ml/)               │
│  └────────────────────────────┘  │    │                                    │
└──────────────────────────────────┘    │  generate_data.py  → CSV           │
                                        │  train.py  → .pt checkpoint         │
                                        │  model.py  (MissedDosePredictor)   │
                                        │  inference.py (MissedDoseInference) │
                                        └────────────────────────────────────┘
```

---

## Layer Descriptions

### Presentation Layer — `app/dashboard/`

Eight Streamlit pages served by a single `main.py` entry point. Navigation is a sidebar radio. All HTTP calls go through `api_client.py`, which wraps `httpx` and applies `@st.cache_data` with a 15–20 second TTL to avoid hammering the API on every re-render. POST calls clear the relevant cache keys immediately so the next render reflects the mutation.

Page responsibilities:

| Page | Responsibility |
|---|---|
| `overview.py` | Summary cards (next dose countdown, adherence %, alert count, low-stock count), recent events table |
| `patients.py` | Patient lookup, profile card, create patient form, active-patient selection |
| `schedule.py` | View inferred schedule history, create schedule form with per-dose time inputs |
| `dispense_monitor.py` | Manual dispense button, live colour-coded event log |
| `adherence.py` | 30-day adherence line chart, taken-vs-missed bar chart, rolling average |
| `prediction.py` | Live API prediction with Plotly gauge, interactive what-if sliders, feature impact table |
| `inventory.py` | Per-medicine stock bar chart, progress bars, low-stock banners, add medicine form |
| `alerts.py` | Active alert cards with Resolve & Dispense action, create alert form |

### API Layer — `app/api/`

FastAPI application mounted in `main.py`. Each route file maps to one resource. Routes receive a `Session = Depends(get_db)` which is committed (or rolled back) by the `get_db` generator after the route returns. Routes delegate all business logic to the service layer; they only validate input, convert errors to `HTTPException`, and serialise responses through Pydantic schemas.

CORS middleware is configured with `allow_origins=["*"]` for development. In production, replace with the dashboard's explicit origin.

### Service Layer — `app/services/`

Contains all business logic. Each service accepts an optional `Session` in `__init__`. When injected (API routes), it shares the caller's transaction. When `None` (scheduler thread), it opens its own session via `db_session()`.

| Service | Responsibilities |
|---|---|
| `DispenseService` | Calls hardware, persists `DispenseEvent`, calls `StockService.deduct_stock`, upserts `AdherenceLog` |
| `ScheduleService` | Creates schedules, computes due slots, resolves next-dispense time |
| `StockService` | Deducts stock, writes `StockLog`, creates `low_stock` alerts via `AlertService` |
| `AlertService` | Creates alerts, resolves alerts, triggers remote dispense |
| `SchedulerService` | Daemon thread — polls `get_due_schedules()` every `SCHEDULER_INTERVAL_SECONDS`, calls `trigger_dispense` for each due slot, then runs `check_low_stock` |

### Data Layer — `app/db/` and `app/models/`

SQLAlchemy 2 ORM with `DeclarativeBase`. `session.py` creates the engine with connection pooling (`pool_size=5`, `max_overflow=10`). All models are imported in `app/models/__init__.py` so metadata is complete before `create_all` or Alembic is invoked.

### Hardware Layer — `app/hardware/`

`HardwareInterface` is an abstract base class defining four methods:
- `dispense_medicine()` — actuate servo
- `set_indicator_light(on: bool)` — LED control
- `read_button_state() -> bool` — confirmation button
- `get_sensor_reading() -> dict` — stock sensor, temperature

`get_hardware(mode)` factory reads `HARDWARE_BACKEND` from settings and returns the appropriate implementation. `SimulatedGPIO` emits log messages and sleeps 1–2 seconds to mimic real hardware. `RaspberryPiGPIO` is a stub that raises `NotImplementedError` until physical GPIO wiring is implemented.

### ML Layer — `app/ml/`

| File | Role |
|---|---|
| `generate_data.py` | Produces 2 000 synthetic training rows using a logistic ground-truth model. Saves to `data/training_data.csv`. |
| `model.py` | `MissedDosePredictor` nn.Module. Also defines `FEATURE_COLS` — the canonical 7-feature list shared by training and inference. |
| `train.py` | Loads CSV, z-score normalises, 80/20 split, BCELoss + Adam, 50 epochs. Saves best checkpoint (by val loss) to `models_saved/missed_dose_model.pt` bundled with normalisation stats. |
| `inference.py` | `MissedDoseInference` — lazy-loads model via `@cached_property`, normalises input, returns `{probability, risk_label, confidence}`. Module-level `predictor` singleton used by the API. |

---

## Data Flow: Automatic Dispense

```
Every SCHEDULER_INTERVAL_SECONDS (default 10 s):

SchedulerService._tick()
        │
        ▼
ScheduleService.get_due_schedules()
  └─ For each active Schedule:
       For each "HH:MM" slot in scheduled_times:
         slot_dt = today's date + HH:MM:00 UTC
         if (now - grace_window) <= slot_dt <= now:
           if no DispenseEvent(schedule_id, status=taken) in window:
             → (Schedule, slot) added to due list
        │
        ▼  (for each due schedule)
DispenseService.trigger_dispense(schedule_id, patient_id, medicine_id)
        │
        ├─ 1. get_hardware().dispense_medicine()
        │         └─ SimulatedGPIO: log + sleep
        │            RaspberryPiGPIO: servo PWM pulse (stub)
        │
        ├─ 2. INSERT dispense_events (status='taken', triggered_by='scheduler')
        │
        ├─ 3. StockService.deduct_stock(medicine_id, qty=1)
        │         ├─ UPDATE medicines SET stock_quantity -= 1
        │         └─ INSERT stock_logs (change_qty=-1, reason='dispense')
        │
        └─ 4. _upsert_adherence(patient_id)
                  ├─ COUNT taken events today for patient
                  ├─ SUM times_per_day across active schedules → expected
                  └─ INSERT or UPDATE adherence_logs (taken_doses, adherence_pct)

After all due schedules are processed:
StockService.check_low_stock()
  └─ For each Medicine where stock_quantity <= low_stock_threshold:
       For each patient with an active schedule for that medicine:
         if no open low_stock Alert exists:
           INSERT alerts (alert_type='low_stock')
```

---

## Data Flow: Missed-Dose Prediction

```
POST /predict/{patient_id}
        │
        ▼
prediction.py route handler
        │
        ├─ Query AdherenceLog for last 14 days
        ├─ Query most-recent active Schedule
        ├─ Query DispenseEvent count (status=missed, last 7 days) → prev_missed_doses
        ├─ Query last DispenseEvent → compute last_delay_minutes
        │
        ▼
MissedDoseInference.predict(features_dict)   [if model file exists]
  └─ Load checkpoint (lazy, cached)
       ├─ Normalise input: x_norm = (x - feature_mean) / feature_std
       ├─ Forward pass: MissedDosePredictor.net(x_norm)  → sigmoid output
       └─ Return {probability, risk_label, confidence}
              │
              │  [fallback if model not trained]
              ▼
       Heuristic: miss_prob = 1 - mean(adherence_pct / 100) over 14 days
        │
        ▼
INSERT prediction_logs (patient_id, schedule_id, miss_probability, risk_label)
        │
        ▼
PredictionOut response → Dashboard gauge chart
```
