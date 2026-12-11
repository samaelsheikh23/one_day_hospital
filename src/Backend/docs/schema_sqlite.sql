-- =============================================================================
-- ONE DAY HOSPITAL
-- Clinic Management & Appointment Booking System
-- SQLite Database Schema
--
-- IMPORTANT:
-- 1. This script converts the supplied PostgreSQL schema to SQLite.
-- 2. It does NOT create accounts_user, auth_* or django_* tables.
-- 3. Create/migrate the Django database first, or ensure accounts_user exists.
-- 4. Enable foreign keys on every SQLite connection:
--       PRAGMA foreign_keys = ON;
-- 5. SQLite stores date/time values as TEXT in ISO-8601 format.
-- =============================================================================

PRAGMA foreign_keys = ON;

-- -----------------------------------------------------------------------------
-- 1. CORE APP: SYSTEM SETTINGS
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS core_systemsetting (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    "key"       VARCHAR(100) NOT NULL UNIQUE,
    value       TEXT NOT NULL, -- JSON is stored as text in SQLite
    description TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    updated_by_id INTEGER NULL,
    FOREIGN KEY (updated_by_id)
        REFERENCES accounts_user(id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX IF NOT EXISTS core_systemsetting_key_idx
    ON core_systemsetting ("key");
CREATE INDEX IF NOT EXISTS core_systemsetting_updated_by_id_idx
    ON core_systemsetting (updated_by_id);

-- -----------------------------------------------------------------------------
-- 2. SPECIALTIES APP: MEDICAL SPECIALTIES
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS specialties_specialty (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    is_active   INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    sort_order  INTEGER NOT NULL CHECK (sort_order >= 0),
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS specialties_specialty_name_idx
    ON specialties_specialty (name);

-- -----------------------------------------------------------------------------
-- 3. ACCOUNTS APP: PATIENT AND DOCTOR PROFILES
-- NOTE: accounts_user must already exist.
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS accounts_patientprofile (
    user_id                 INTEGER PRIMARY KEY,
    date_of_birth           TEXT NULL,
    gender                  VARCHAR(10) NOT NULL,
    address                 TEXT NOT NULL,
    emergency_contact_name  VARCHAR(150) NOT NULL,
    emergency_contact_phone VARCHAR(20) NOT NULL,
    allergies               TEXT NOT NULL,
    chronic_conditions      TEXT NOT NULL,
    current_medications     TEXT NOT NULL,
    medical_history         TEXT NOT NULL,
    insurance_provider      VARCHAR(100) NOT NULL,
    insurance_policy_number VARCHAR(50) NOT NULL,
    FOREIGN KEY (user_id)
        REFERENCES accounts_user(id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE IF NOT EXISTS accounts_doctorprofile (
    user_id                    INTEGER PRIMARY KEY,
    license_number              VARCHAR(50) NOT NULL,
    bio                         TEXT NOT NULL,
    consultation_fee            NUMERIC(10, 2) NOT NULL
                                CHECK (consultation_fee >= 0),
    slot_duration_minutes       INTEGER NOT NULL
                                CHECK (slot_duration_minutes >= 0),
    approval_status             VARCHAR(10) NOT NULL,
    is_accepting_appointments   INTEGER NOT NULL
                                CHECK (is_accepting_appointments IN (0, 1)),
    updated_at                  TEXT NOT NULL,
    specialty_id                INTEGER NOT NULL,
    FOREIGN KEY (user_id)
        REFERENCES accounts_user(id)
        DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (specialty_id)
        REFERENCES specialties_specialty(id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX IF NOT EXISTS accounts_doctorprofile_specialty_id_idx
    ON accounts_doctorprofile (specialty_id);

-- -----------------------------------------------------------------------------
-- 4. SCHEDULES APP: DOCTOR WORKING HOURS AND EXCEPTIONS
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS schedules_doctorschedule (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    weekday    INTEGER NOT NULL CHECK (weekday >= 0),
    start_time TEXT NOT NULL,
    end_time   TEXT NOT NULL,
    is_active  INTEGER NOT NULL CHECK (is_active IN (0, 1)),
    doctor_id  INTEGER NOT NULL,
    CONSTRAINT schedules_window_unique
        UNIQUE (doctor_id, weekday, start_time, end_time),
    CONSTRAINT schedules_window_end_after_start
        CHECK (end_time > start_time),
    FOREIGN KEY (doctor_id)
        REFERENCES accounts_doctorprofile(user_id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX IF NOT EXISTS schedules_doctorschedule_doctor_id_idx
    ON schedules_doctorschedule (doctor_id);

CREATE TABLE IF NOT EXISTS schedules_scheduleoverride (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    date       TEXT NOT NULL,
    kind       VARCHAR(15) NOT NULL,
    start_time TEXT NULL,
    end_time   TEXT NULL,
    reason     VARCHAR(200) NOT NULL,
    doctor_id  INTEGER NOT NULL,
    CONSTRAINT schedules_override_one_per_day
        UNIQUE (doctor_id, date),
    CONSTRAINT schedules_override_hours_consistent
        CHECK (
            kind = 'day_off'
            OR (
                kind = 'custom_hours'
                AND start_time IS NOT NULL
                AND end_time IS NOT NULL
                AND end_time > start_time
            )
        ),
    FOREIGN KEY (doctor_id)
        REFERENCES accounts_doctorprofile(user_id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX IF NOT EXISTS schedules_scheduleoverride_doctor_id_idx
    ON schedules_scheduleoverride (doctor_id);

-- -----------------------------------------------------------------------------
-- 5. APPOINTMENTS APP: APPOINTMENTS, HISTORY AND PAYMENTS
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS appointments_appointment (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    start_at           TEXT NOT NULL,
    end_at             TEXT NOT NULL,
    status             VARCHAR(12) NOT NULL,
    reason_for_visit   TEXT NOT NULL,
    channel            VARCHAR(10) NOT NULL,
    confirmed_at       TEXT NULL,
    completed_at       TEXT NULL,
    cancelled_at       TEXT NULL,
    cancellation_reason VARCHAR(20) NOT NULL,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    booked_by_id       INTEGER NOT NULL,
    cancelled_by_id    INTEGER NULL,
    completed_by_id    INTEGER NULL,
    confirmed_by_id    INTEGER NULL,
    doctor_id          INTEGER NOT NULL,
    patient_id         INTEGER NOT NULL,

    CONSTRAINT appointments_end_after_start
        CHECK (julianday(end_at) > julianday(start_at)),
    CONSTRAINT appointments_confirmed_has_timestamp
        CHECK (status <> 'confirmed' OR confirmed_at IS NOT NULL),
    CONSTRAINT appointments_completed_has_timestamp
        CHECK (status <> 'completed' OR completed_at IS NOT NULL),
    CONSTRAINT appointments_cancelled_has_timestamp
        CHECK (status <> 'cancelled' OR cancelled_at IS NOT NULL),

    FOREIGN KEY (booked_by_id)
        REFERENCES accounts_user(id) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (cancelled_by_id)
        REFERENCES accounts_user(id) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (completed_by_id)
        REFERENCES accounts_user(id) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (confirmed_by_id)
        REFERENCES accounts_user(id) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (doctor_id)
        REFERENCES accounts_doctorprofile(user_id) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (patient_id)
        REFERENCES accounts_patientprofile(user_id) DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX IF NOT EXISTS appointments_doctor_start_idx
    ON appointments_appointment (doctor_id, start_at);
CREATE INDEX IF NOT EXISTS appointments_patient_start_idx
    ON appointments_appointment (patient_id, start_at);
CREATE INDEX IF NOT EXISTS appointments_appointment_booked_by_id_idx
    ON appointments_appointment (booked_by_id);
CREATE INDEX IF NOT EXISTS appointments_appointment_cancelled_by_id_idx
    ON appointments_appointment (cancelled_by_id);
CREATE INDEX IF NOT EXISTS appointments_appointment_completed_by_id_idx
    ON appointments_appointment (completed_by_id);
CREATE INDEX IF NOT EXISTS appointments_appointment_confirmed_by_id_idx
    ON appointments_appointment (confirmed_by_id);
CREATE INDEX IF NOT EXISTS appointments_appointment_doctor_id_idx
    ON appointments_appointment (doctor_id);
CREATE INDEX IF NOT EXISTS appointments_appointment_patient_id_idx
    ON appointments_appointment (patient_id);

-- SQLite has no PostgreSQL EXCLUDE USING GIST constraint.
-- These triggers prevent overlapping pending/confirmed appointments
-- for the same doctor. Use consistent ISO-8601 timestamps.
CREATE TRIGGER IF NOT EXISTS appointments_no_doctor_overlap_insert
BEFORE INSERT ON appointments_appointment
WHEN NEW.status IN ('pending', 'confirmed')
BEGIN
    SELECT CASE
        WHEN EXISTS (
            SELECT 1
            FROM appointments_appointment AS existing
            WHERE existing.doctor_id = NEW.doctor_id
              AND existing.status IN ('pending', 'confirmed')
              AND julianday(NEW.start_at) < julianday(existing.end_at)
              AND julianday(NEW.end_at) > julianday(existing.start_at)
        )
        THEN RAISE(ABORT, 'Doctor already has an overlapping appointment')
    END;
END;

CREATE TRIGGER IF NOT EXISTS appointments_no_doctor_overlap_update
BEFORE UPDATE OF doctor_id, start_at, end_at, status
ON appointments_appointment
WHEN NEW.status IN ('pending', 'confirmed')
BEGIN
    SELECT CASE
        WHEN EXISTS (
            SELECT 1
            FROM appointments_appointment AS existing
            WHERE existing.doctor_id = NEW.doctor_id
              AND existing.id <> NEW.id
              AND existing.status IN ('pending', 'confirmed')
              AND julianday(NEW.start_at) < julianday(existing.end_at)
              AND julianday(NEW.end_at) > julianday(existing.start_at)
        )
        THEN RAISE(ABORT, 'Doctor already has an overlapping appointment')
    END;
END;

-- -----------------------------------------------------------------------------
-- 6. APPOINTMENTS APP: HISTORY
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS appointments_appointmenthistory (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    action         VARCHAR(12) NOT NULL,
    from_status    VARCHAR(12) NOT NULL,
    to_status      VARCHAR(12) NOT NULL,
    from_start_at  TEXT NULL,
    to_start_at    TEXT NULL,
    note           TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    appointment_id INTEGER NOT NULL,
    changed_by_id  INTEGER NOT NULL,
    FOREIGN KEY (appointment_id)
        REFERENCES appointments_appointment(id)
        DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (changed_by_id)
        REFERENCES accounts_user(id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX IF NOT EXISTS appointments_history_appointment_id_idx
    ON appointments_appointmenthistory (appointment_id);
CREATE INDEX IF NOT EXISTS appointments_history_changed_by_id_idx
    ON appointments_appointmenthistory (changed_by_id);

-- -----------------------------------------------------------------------------
-- 7. APPOINTMENTS APP: PAYMENTS
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS appointments_payment (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    amount         NUMERIC(10, 2) NOT NULL CHECK (amount >= 0),
    method         VARCHAR(10) NOT NULL,
    status         VARCHAR(10) NOT NULL,
    paid_at        TEXT NOT NULL,
    refunded_at    TEXT NULL,
    notes          TEXT NOT NULL,
    appointment_id INTEGER NOT NULL UNIQUE,
    received_by_id INTEGER NOT NULL,
    FOREIGN KEY (appointment_id)
        REFERENCES appointments_appointment(id)
        DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (received_by_id)
        REFERENCES accounts_user(id)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE INDEX IF NOT EXISTS appointments_payment_received_by_id_idx
    ON appointments_payment (received_by_id);

-- =============================================================================
-- END OF SQLITE SCHEMA
-- =============================================================================
