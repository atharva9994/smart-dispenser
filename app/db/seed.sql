-- =============================================================================
-- Smart Medicine Dispenser — Seed Data
-- Run after schema.sql:
--   psql -U postgres -d smart_dispenser -f app/db/seed.sql
-- =============================================================================

-- ── caregivers ────────────────────────────────────────────────────────────────

INSERT INTO caregivers (name, email, phone) VALUES
    ('Dr. Priya Nair',    'priya.nair@hospital.com',   '+91-9876543210'),
    ('Rajan Mehta',       'rajan.mehta@carehome.com',  '+91-9123456780'),
    ('Nurse Anita Desai', 'anita.desai@clinic.com',    '+91-9001234567')
ON CONFLICT (email) DO NOTHING;

-- ── patients ──────────────────────────────────────────────────────────────────

INSERT INTO patients (name, dob, contact, caregiver_id) VALUES
    ('Ramesh Kumar',   '1948-05-14', '+91-9812345678', 1),
    ('Sunita Sharma',  '1955-11-03', '+91-9823456789', 1),
    ('Anil Verma',     '1962-07-22', '+91-9734567890', 2)
ON CONFLICT DO NOTHING;

-- ── patient_caregiver_map ─────────────────────────────────────────────────────

INSERT INTO patient_caregiver_map (patient_id, caregiver_id) VALUES
    (1, 1), (1, 3),
    (2, 1),
    (3, 2)
ON CONFLICT DO NOTHING;

-- ── medicines ─────────────────────────────────────────────────────────────────

INSERT INTO medicines (name, dosage_unit, stock_quantity, low_stock_threshold) VALUES
    ('Metformin 500mg',   'tablet', 60, 10),
    ('Lisinopril 10mg',   'tablet', 30,  5),
    ('Atorvastatin 20mg', 'tablet', 45,  8),
    ('Aspirin 75mg',      'tablet',  8,  5),   -- already near low stock
    ('Vitamin D3 1000IU', 'tablet', 90, 10)
ON CONFLICT DO NOTHING;

-- ── schedules ─────────────────────────────────────────────────────────────────

-- Ramesh: Metformin twice daily, Lisinopril once
INSERT INTO schedules (patient_id, medicine_id, times_per_day, scheduled_times, is_active) VALUES
    (1, 1, 2, '["08:00", "20:00"]', TRUE),
    (1, 2, 1, '["08:00"]',          TRUE),
-- Sunita: Atorvastatin once at night, Aspirin once morning
    (2, 3, 1, '["21:00"]',          TRUE),
    (2, 4, 1, '["08:00"]',          TRUE),
-- Anil: Metformin three times daily, Vitamin D once
    (3, 1, 3, '["07:30", "13:00", "19:30"]', TRUE),
    (3, 5, 1, '["09:00"]',                   TRUE)
ON CONFLICT DO NOTHING;

-- ── dispense_events (recent history) ─────────────────────────────────────────

INSERT INTO dispense_events (schedule_id, patient_id, medicine_id, dispensed_at, status, triggered_by) VALUES
    (1, 1, 1, NOW() - INTERVAL '2 days 12 hours', 'taken',   'scheduler'),
    (1, 1, 1, NOW() - INTERVAL '2 days 0 hours',  'taken',   'scheduler'),
    (2, 1, 2, NOW() - INTERVAL '2 days 12 hours', 'taken',   'scheduler'),
    (1, 1, 1, NOW() - INTERVAL '1 day 12 hours',  'taken',   'scheduler'),
    (1, 1, 1, NOW() - INTERVAL '1 day 0 hours',   'missed',  'scheduler'),
    (2, 1, 2, NOW() - INTERVAL '1 day 12 hours',  'taken',   'scheduler'),
    (3, 2, 3, NOW() - INTERVAL '2 days 3 hours',  'taken',   'scheduler'),
    (3, 2, 3, NOW() - INTERVAL '1 day 3 hours',   'missed',  'scheduler'),
    (4, 2, 4, NOW() - INTERVAL '1 day 12 hours',  'taken',   'scheduler'),
    (5, 3, 1, NOW() - INTERVAL '1 day 6 hours',   'taken',   'scheduler'),
    (5, 3, 1, NOW() - INTERVAL '1 day 1 hour',    'manual',  'manual_button'),
    (6, 3, 5, NOW() - INTERVAL '1 day 9 hours',   'taken',   'scheduler')
ON CONFLICT DO NOTHING;

-- ── alerts ────────────────────────────────────────────────────────────────────

INSERT INTO alerts (patient_id, medicine_id, alert_type, message, is_resolved) VALUES
    (2, 4, 'low_stock',    'Aspirin 75mg stock is low (8 tablets remaining). Please refill soon.', FALSE),
    (1, 1, 'missed_dose',  'Ramesh Kumar missed the 20:00 Metformin dose on ' || (NOW() - INTERVAL '1 day')::date::text, FALSE),
    (2, 3, 'missed_dose',  'Sunita Sharma missed the 21:00 Atorvastatin dose on ' || (NOW() - INTERVAL '1 day')::date::text, FALSE),
    (3, 1, 'remote_trigger', 'Remote dispense triggered by caregiver Rajan Mehta', TRUE)
ON CONFLICT DO NOTHING;

-- ── adherence_logs ────────────────────────────────────────────────────────────

INSERT INTO adherence_logs (patient_id, date, total_doses, taken_doses, adherence_pct) VALUES
    (1, CURRENT_DATE - 2, 3, 3, 100.0),
    (1, CURRENT_DATE - 1, 3, 2,  66.7),
    (2, CURRENT_DATE - 2, 2, 2, 100.0),
    (2, CURRENT_DATE - 1, 2, 1,  50.0),
    (3, CURRENT_DATE - 2, 4, 4, 100.0),
    (3, CURRENT_DATE - 1, 4, 3,  75.0)
ON CONFLICT (patient_id, date) DO UPDATE
    SET total_doses   = EXCLUDED.total_doses,
        taken_doses   = EXCLUDED.taken_doses,
        adherence_pct = EXCLUDED.adherence_pct,
        logged_at     = NOW();

-- ── stock_logs ────────────────────────────────────────────────────────────────

INSERT INTO stock_logs (medicine_id, change_qty, reason, logged_at) VALUES
    (1, 100, 'initial_stock',    NOW() - INTERVAL '30 days'),
    (2,  50, 'initial_stock',    NOW() - INTERVAL '30 days'),
    (3,  60, 'initial_stock',    NOW() - INTERVAL '30 days'),
    (4,  20, 'initial_stock',    NOW() - INTERVAL '30 days'),
    (5, 100, 'initial_stock',    NOW() - INTERVAL '30 days'),
    (1,  -1, 'dispense',         NOW() - INTERVAL '2 days 12 hours'),
    (1,  -1, 'dispense',         NOW() - INTERVAL '2 days'),
    (2,  -1, 'dispense',         NOW() - INTERVAL '2 days 12 hours'),
    (1,  -1, 'dispense',         NOW() - INTERVAL '1 day 12 hours'),
    (2,  -1, 'dispense',         NOW() - INTERVAL '1 day 12 hours'),
    (3,  -1, 'dispense',         NOW() - INTERVAL '2 days 3 hours'),
    (4,  -1, 'dispense',         NOW() - INTERVAL '1 day 12 hours'),
    (1,  -1, 'dispense',         NOW() - INTERVAL '1 day 6 hours'),
    (1,  -1, 'dispense',         NOW() - INTERVAL '1 day 1 hour'),
    (5,  -1, 'dispense',         NOW() - INTERVAL '1 day 9 hours')
ON CONFLICT DO NOTHING;

-- ── prediction_logs ───────────────────────────────────────────────────────────

INSERT INTO prediction_logs (patient_id, schedule_id, predicted_at, miss_probability, risk_label) VALUES
    (1, 1, NOW() - INTERVAL '6 hours', 0.72, 'high'),
    (2, 3, NOW() - INTERVAL '5 hours', 0.55, 'medium'),
    (3, 5, NOW() - INTERVAL '4 hours', 0.21, 'low')
ON CONFLICT DO NOTHING;
