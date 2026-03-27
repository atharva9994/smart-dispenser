# Database Schema

PostgreSQL 14+. All timestamps are `TIMESTAMPTZ` (UTC). The ORM models live in `app/models/`; the raw DDL is in `app/db/schema.sql`.

---

## ER Diagram

```
                        ┌─────────────────┐
                        │   caregivers    │
                        │─────────────────│
                        │ PK id           │
                        │    name         │
                        │    email (UNIQ) │
                        │    phone        │
                        │    created_at   │
                        └────────┬────────┘
                                 │ 1
                 ┌───────────────┼───────────────────┐
                 │ M             │ M                  │
    ┌────────────▼────────────┐  │        ┌───────────▼──────────────┐
    │  patient_caregiver_map  │  │        │         patients          │
    │─────────────────────────│  │        │──────────────────────────│
    │ PK patient_id  ─────────┼──┼──────► │ PK id                    │
    │ PK caregiver_id─────────┼──┘        │    name                  │
    └─────────────────────────┘           │    dob                   │
                                          │    contact               │
                                          │ FK caregiver_id ─────────┼──► caregivers
                                          │    created_at            │
                                          └──────────┬───────────────┘
                                                     │ 1
                     ┌───────────────────────────────┼────────────────────────┐
                     │ M                             │ M                      │ M
          ┌──────────▼────────┐          ┌───────────▼────────┐   ┌───────────▼──────────┐
          │     schedules     │          │  dispense_events   │   │    adherence_logs    │
          │───────────────────│          │────────────────────│   │──────────────────────│
          │ PK id             │          │ PK id              │   │ PK id                │
          │ FK patient_id     │          │ FK schedule_id ────┼──►│ FK patient_id        │
          │ FK medicine_id    │          │ FK patient_id      │   │    date              │
          │    times_per_day  │          │ FK medicine_id     │   │    total_doses       │
          │    scheduled_times│          │    dispensed_at    │   │    taken_doses       │
          │    is_active      │          │    status (enum)   │   │    adherence_pct     │
          │    created_at     │          │    triggered_by    │   │    logged_at         │
          └──────────┬────────┘          └────────────────────┘   │ UNIQ(patient, date)  │
                     │ M                                          └──────────────────────┘
                     │
          ┌──────────▼────────┐
          │  prediction_logs  │          ┌───────────────────────┐
          │───────────────────│          │        alerts         │
          │ PK id             │          │───────────────────────│
          │ FK patient_id     │          │ PK id                 │
          │ FK schedule_id    │          │ FK patient_id         │
          │    predicted_at   │          │ FK medicine_id        │
          │    miss_probability          │    alert_type (enum)  │
          │    risk_label(enum│          │    message            │
          └───────────────────┘          │    is_resolved        │
                                         │    created_at         │
                                         └───────────────────────┘

┌──────────────────────┐
│      medicines       │          ┌──────────────────────┐
│──────────────────────│          │      stock_logs       │
│ PK id                │◄─────────│ FK medicine_id        │
│    name              │  1   M   │ PK id                 │
│    dosage_unit       │          │    change_qty         │
│    stock_quantity    │          │    reason             │
│    low_stock_threshold          │    logged_at          │
│    created_at        │          └──────────────────────┘
└──────────────────────┘
  ▲   ▲   ▲   ▲
  │   │   │   │
  │   │   │   └── stock_logs.medicine_id
  │   │   └────── alerts.medicine_id
  │   └────────── dispense_events.medicine_id
  └────────────── schedules.medicine_id
```

---

## Table Definitions

### `caregivers`

Stores the healthcare professionals or family members who monitor patients.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `name` | `VARCHAR(120)` | NOT NULL | Full name |
| `email` | `VARCHAR(180)` | NOT NULL, UNIQUE | Used as a natural identifier |
| `phone` | `VARCHAR(20)` | — | Optional contact number |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Account creation time |

---

### `patients`

The individuals whose medication adherence is tracked.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `name` | `VARCHAR(120)` | NOT NULL | Full name |
| `dob` | `DATE` | — | Date of birth |
| `contact` | `VARCHAR(20)` | — | Phone or short identifier |
| `caregiver_id` | `INT` | FK → `caregivers.id` SET NULL | Primary / default caregiver |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Record creation time |

---

### `patient_caregiver_map`

Many-to-many bridge. A patient can have multiple caregivers; a caregiver can manage multiple patients.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `patient_id` | `INT` | PK, FK → `patients.id` CASCADE | Patient side |
| `caregiver_id` | `INT` | PK, FK → `caregivers.id` CASCADE | Caregiver side |

Composite primary key `(patient_id, caregiver_id)` prevents duplicate links.

---

### `medicines`

Catalogue of medications managed by the dispenser.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `name` | `VARCHAR(150)` | NOT NULL | Medicine name and dose (e.g. "Metformin 500mg") |
| `dosage_unit` | `VARCHAR(40)` | NOT NULL | Unit label: `"tablet"`, `"mg"`, `"ml"` |
| `stock_quantity` | `INT` | NOT NULL, DEFAULT 0 | Current units in the dispenser |
| `low_stock_threshold` | `INT` | NOT NULL, DEFAULT 5 | Alert fires when `stock_quantity ≤ this` |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Record creation time |

The computed property `is_low_stock` (`stock_quantity <= low_stock_threshold`) is evaluated in Python, not stored.

---

### `schedules`

Defines when and how often a patient should take a specific medicine.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `patient_id` | `INT` | NOT NULL, FK → `patients.id` CASCADE | Owning patient |
| `medicine_id` | `INT` | NOT NULL, FK → `medicines.id` CASCADE | Medicine to dispense |
| `times_per_day` | `INT` | NOT NULL | Number of daily doses |
| `scheduled_times` | `JSONB` | NOT NULL, DEFAULT `'[]'` | Array of `"HH:MM"` strings, e.g. `["08:00","20:00"]`. Length must equal `times_per_day`. |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT TRUE | Inactive schedules are ignored by the scheduler |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Record creation time |

**Indexes:** `patient_id`, `medicine_id`, `is_active`.

---

### `dispense_events`

Immutable audit log of every dispense attempt.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `schedule_id` | `INT` | FK → `schedules.id` SET NULL | `NULL` for ad-hoc manual dispenses |
| `patient_id` | `INT` | NOT NULL, FK → `patients.id` CASCADE | Receiving patient |
| `medicine_id` | `INT` | NOT NULL, FK → `medicines.id` CASCADE | Dispensed medicine |
| `dispensed_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Exact timestamp of dispense |
| `status` | `dispense_status` | NOT NULL | See enum below |
| `triggered_by` | `VARCHAR(100)` | — | Free text: `"scheduler"`, `"manual_button"`, `"api_remote"`, caregiver name |

**Enum `dispense_status`:**

| Value | Meaning |
|---|---|
| `taken` | Automatic scheduled dispense confirmed |
| `missed` | Scheduled slot passed without dispense |
| `manual` | Triggered via physical button or manual API call |
| `remote` | Triggered remotely by a caregiver via the dashboard |

**Indexes:** `patient_id`, `medicine_id`, `status`, `dispensed_at DESC`.

---

### `alerts`

Notifications surfaced to caregivers via the dashboard.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `patient_id` | `INT` | NOT NULL, FK → `patients.id` CASCADE | Affected patient |
| `medicine_id` | `INT` | FK → `medicines.id` SET NULL | Relevant medicine (optional) |
| `alert_type` | `alert_type` | NOT NULL | See enum below |
| `message` | `TEXT` | NOT NULL | Human-readable description |
| `is_resolved` | `BOOLEAN` | NOT NULL, DEFAULT FALSE | Cleared once acted on |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | When the alert was raised |

**Enum `alert_type`:**

| Value | Trigger |
|---|---|
| `low_stock` | `StockService.check_low_stock()` when `stock_quantity ≤ low_stock_threshold` |
| `missed_dose` | Raised when a scheduled dose window passes without a `taken` event |
| `remote_trigger` | Created when a caregiver requests a remote dispense |
| `system` | Internal events (startup errors, hardware faults, etc.) |

**Indexes:** `patient_id`; partial index on `is_resolved = FALSE` for fast active-alert queries.

---

### `adherence_logs`

Daily adherence summary per patient. One row per `(patient_id, date)`, upserted by `DispenseService._upsert_adherence` after each taken dispense.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `patient_id` | `INT` | NOT NULL, FK → `patients.id` CASCADE | Patient |
| `date` | `DATE` | NOT NULL | Calendar date |
| `total_doses` | `INT` | NOT NULL, DEFAULT 0 | Doses scheduled for that day |
| `taken_doses` | `INT` | NOT NULL, DEFAULT 0 | Doses actually dispensed |
| `adherence_pct` | `FLOAT` | NOT NULL, DEFAULT 0.0 | `taken / total × 100`, capped at 100 |
| `logged_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Last update time |

**Unique constraint:** `(patient_id, date)` — prevents duplicate daily rows.
**Indexes:** `patient_id`, `date DESC`.

---

### `stock_logs`

Append-only audit trail for every change to `medicines.stock_quantity`.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `medicine_id` | `INT` | NOT NULL, FK → `medicines.id` CASCADE | Affected medicine |
| `change_qty` | `INT` | NOT NULL | Negative for deductions (`-1` per dispense), positive for refills |
| `reason` | `VARCHAR(200)` | — | `"dispense"`, `"refill"`, `"manual_correction"`, `"initial_stock"` |
| `logged_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Timestamp of the change |

**Index:** `medicine_id`.

---

### `prediction_logs`

Records every ML inference result for audit and dashboard display.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `SERIAL` | PK | Auto-increment surrogate key |
| `patient_id` | `INT` | NOT NULL, FK → `patients.id` CASCADE | Patient evaluated |
| `schedule_id` | `INT` | FK → `schedules.id` SET NULL | Most-recent active schedule at prediction time (optional) |
| `predicted_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT NOW() | Inference timestamp |
| `miss_probability` | `FLOAT` | NOT NULL | Model output: P(missed\_next=1), range [0, 1] |
| `risk_label` | `risk_label` | NOT NULL | See enum below |

**Enum `risk_label`:**

| Value | `miss_probability` range |
|---|---|
| `low` | < 0.30 |
| `medium` | 0.30 – 0.59 |
| `high` | ≥ 0.60 |

**Indexes:** `patient_id`, `predicted_at DESC`.

---

## Relationships Summary

| From | Column | To | On Delete |
|---|---|---|---|
| `patients` | `caregiver_id` | `caregivers.id` | SET NULL |
| `patient_caregiver_map` | `patient_id` | `patients.id` | CASCADE |
| `patient_caregiver_map` | `caregiver_id` | `caregivers.id` | CASCADE |
| `schedules` | `patient_id` | `patients.id` | CASCADE |
| `schedules` | `medicine_id` | `medicines.id` | CASCADE |
| `dispense_events` | `schedule_id` | `schedules.id` | SET NULL |
| `dispense_events` | `patient_id` | `patients.id` | CASCADE |
| `dispense_events` | `medicine_id` | `medicines.id` | CASCADE |
| `alerts` | `patient_id` | `patients.id` | CASCADE |
| `alerts` | `medicine_id` | `medicines.id` | SET NULL |
| `adherence_logs` | `patient_id` | `patients.id` | CASCADE |
| `stock_logs` | `medicine_id` | `medicines.id` | CASCADE |
| `prediction_logs` | `patient_id` | `patients.id` | CASCADE |
| `prediction_logs` | `schedule_id` | `schedules.id` | SET NULL |

**CASCADE** — deleting the parent row deletes all child rows automatically (e.g. deleting a patient removes all their schedules, events, and logs).
**SET NULL** — the foreign key column is set to `NULL` rather than deleting the child row (e.g. deleting a caregiver does not delete their patients; `caregiver_id` becomes `NULL`).

---

## Enum Types

```sql
CREATE TYPE dispense_status AS ENUM ('taken', 'missed', 'manual', 'remote');
CREATE TYPE alert_type      AS ENUM ('low_stock', 'missed_dose', 'remote_trigger', 'system');
CREATE TYPE risk_label      AS ENUM ('low', 'medium', 'high');
```

These are native PostgreSQL enum types. SQLAlchemy maps them to Python `str` enums defined in the corresponding model files. For SQLite (used in tests) they are stored as plain `VARCHAR`.
