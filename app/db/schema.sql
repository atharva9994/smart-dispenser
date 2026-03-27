-- =============================================================================
-- Smart Medicine Dispenser — PostgreSQL Schema
-- Run once against an empty database:
--   psql -U postgres -d smart_dispenser -f app/db/schema.sql
-- =============================================================================

-- ── Enum types ────────────────────────────────────────────────────────────────

DO $$ BEGIN
    CREATE TYPE dispense_status AS ENUM ('taken', 'missed', 'manual', 'remote');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE alert_type AS ENUM ('low_stock', 'missed_dose', 'remote_trigger', 'system');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE risk_label AS ENUM ('low', 'medium', 'high');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- ── caregivers ────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS caregivers (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(120)  NOT NULL,
    email       VARCHAR(180)  NOT NULL UNIQUE,
    phone       VARCHAR(20),
    created_at  TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- ── patients ──────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS patients (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(120)  NOT NULL,
    dob           DATE,
    contact       VARCHAR(20),
    caregiver_id  INT           REFERENCES caregivers(id) ON DELETE SET NULL,
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- ── patient_caregiver_map (many-to-many) ─────────────────────────────────────

CREATE TABLE IF NOT EXISTS patient_caregiver_map (
    patient_id    INT NOT NULL REFERENCES patients(id)   ON DELETE CASCADE,
    caregiver_id  INT NOT NULL REFERENCES caregivers(id) ON DELETE CASCADE,
    PRIMARY KEY (patient_id, caregiver_id)
);

-- ── medicines ─────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS medicines (
    id                   SERIAL PRIMARY KEY,
    name                 VARCHAR(150)  NOT NULL,
    dosage_unit          VARCHAR(40)   NOT NULL,   -- "mg", "tablet", "ml"
    stock_quantity       INT           NOT NULL DEFAULT 0,
    low_stock_threshold  INT           NOT NULL DEFAULT 5,
    created_at           TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- ── schedules ─────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS schedules (
    id               SERIAL PRIMARY KEY,
    patient_id       INT  NOT NULL REFERENCES patients(id)  ON DELETE CASCADE,
    medicine_id      INT  NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    times_per_day    INT  NOT NULL,
    scheduled_times  JSONB NOT NULL DEFAULT '[]',   -- ["08:00","14:00","20:00"]
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_schedules_patient   ON schedules(patient_id);
CREATE INDEX IF NOT EXISTS idx_schedules_medicine  ON schedules(medicine_id);
CREATE INDEX IF NOT EXISTS idx_schedules_active    ON schedules(is_active);

-- ── dispense_events ───────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS dispense_events (
    id            SERIAL PRIMARY KEY,
    schedule_id   INT             REFERENCES schedules(id) ON DELETE SET NULL,
    patient_id    INT    NOT NULL REFERENCES patients(id)  ON DELETE CASCADE,
    medicine_id   INT    NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    dispensed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status        dispense_status NOT NULL,
    triggered_by  VARCHAR(100)    -- "scheduler" | "manual_button" | "api_remote" | caregiver name
);

CREATE INDEX IF NOT EXISTS idx_dispense_patient    ON dispense_events(patient_id);
CREATE INDEX IF NOT EXISTS idx_dispense_medicine   ON dispense_events(medicine_id);
CREATE INDEX IF NOT EXISTS idx_dispense_status     ON dispense_events(status);
CREATE INDEX IF NOT EXISTS idx_dispense_at         ON dispense_events(dispensed_at DESC);

-- ── alerts ────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS alerts (
    id           SERIAL PRIMARY KEY,
    patient_id   INT    NOT NULL REFERENCES patients(id)  ON DELETE CASCADE,
    medicine_id  INT             REFERENCES medicines(id) ON DELETE SET NULL,
    alert_type   alert_type  NOT NULL,
    message      TEXT        NOT NULL,
    is_resolved  BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_alerts_patient      ON alerts(patient_id);
CREATE INDEX IF NOT EXISTS idx_alerts_unresolved   ON alerts(is_resolved) WHERE is_resolved = FALSE;

-- ── adherence_logs ────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS adherence_logs (
    id             SERIAL PRIMARY KEY,
    patient_id     INT    NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    date           DATE   NOT NULL,
    total_doses    INT    NOT NULL DEFAULT 0,
    taken_doses    INT    NOT NULL DEFAULT 0,
    adherence_pct  FLOAT  NOT NULL DEFAULT 0.0,
    logged_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_adherence_patient_date UNIQUE (patient_id, date)
);

CREATE INDEX IF NOT EXISTS idx_adherence_patient   ON adherence_logs(patient_id);
CREATE INDEX IF NOT EXISTS idx_adherence_date      ON adherence_logs(date DESC);

-- ── stock_logs ────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS stock_logs (
    id           SERIAL PRIMARY KEY,
    medicine_id  INT  NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    change_qty   INT  NOT NULL,          -- negative = deduction, positive = refill
    reason       VARCHAR(200),           -- "dispense", "refill", "manual_correction"
    logged_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_stock_medicine  ON stock_logs(medicine_id);

-- ── prediction_logs ───────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS prediction_logs (
    id                SERIAL PRIMARY KEY,
    patient_id        INT    NOT NULL REFERENCES patients(id)  ON DELETE CASCADE,
    schedule_id       INT             REFERENCES schedules(id) ON DELETE SET NULL,
    predicted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    miss_probability  FLOAT   NOT NULL,
    risk_label        risk_label NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_prediction_patient  ON prediction_logs(patient_id);
CREATE INDEX IF NOT EXISTS idx_prediction_at       ON prediction_logs(predicted_at DESC);
