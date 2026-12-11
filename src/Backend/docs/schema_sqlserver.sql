/*
    ONE DAY HOSPITAL
    SQL Server version of the supplied PostgreSQL schema excerpt.

    IMPORTANT:
    - This script covers the tables present in the supplied schema document.
    - accounts_user is referenced but was not defined in that document.
      Create/import accounts_user first, with [id] BIGINT PRIMARY KEY.
    - Django auth_* and django_* tables are not included.
    - PostgreSQL DEFERRABLE constraints are not supported in SQL Server.
    - PostgreSQL's exclusion constraint is replaced by a trigger below.
*/

-- Create and select your database before running this script:
-- CREATE DATABASE OneDayHospital;
-- GO
-- USE OneDayHospital;
-- GO

/* 1. CORE: SYSTEM SETTINGS */
CREATE TABLE dbo.core_systemsetting (
    id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    [key] NVARCHAR(100) NOT NULL UNIQUE,
    [value] NVARCHAR(MAX) NOT NULL,
    [description] NVARCHAR(MAX) NOT NULL,
    updated_at DATETIMEOFFSET(7) NOT NULL,
    updated_by_id BIGINT NULL,
    CONSTRAINT CK_core_systemsetting_value_is_json
        CHECK (ISJSON([value]) = 1),
    CONSTRAINT FK_core_systemsetting_updated_by
        FOREIGN KEY (updated_by_id) REFERENCES dbo.accounts_user(id)
);
GO
CREATE INDEX IX_core_systemsetting_updated_by_id
    ON dbo.core_systemsetting(updated_by_id);
GO

/* 2. SPECIALTIES */
CREATE TABLE dbo.specialties_specialty (
    id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    [name] NVARCHAR(100) NOT NULL UNIQUE,
    [description] NVARCHAR(MAX) NOT NULL,
    is_active BIT NOT NULL,
    sort_order SMALLINT NOT NULL,
    created_at DATETIMEOFFSET(7) NOT NULL,
    CONSTRAINT CK_specialties_sort_order_non_negative CHECK (sort_order >= 0)
);
GO

/* 3. ACCOUNTS: PATIENT AND DOCTOR PROFILES */
CREATE TABLE dbo.accounts_patientprofile (
    user_id BIGINT NOT NULL PRIMARY KEY,
    date_of_birth DATE NULL,
    gender NVARCHAR(10) NOT NULL,
    [address] NVARCHAR(MAX) NOT NULL,
    emergency_contact_name NVARCHAR(150) NOT NULL,
    emergency_contact_phone NVARCHAR(20) NOT NULL,
    allergies NVARCHAR(MAX) NOT NULL,
    chronic_conditions NVARCHAR(MAX) NOT NULL,
    current_medications NVARCHAR(MAX) NOT NULL,
    medical_history NVARCHAR(MAX) NOT NULL,
    insurance_provider NVARCHAR(100) NOT NULL,
    insurance_policy_number NVARCHAR(50) NOT NULL,
    CONSTRAINT FK_patientprofile_user
        FOREIGN KEY (user_id) REFERENCES dbo.accounts_user(id)
);
GO

CREATE TABLE dbo.accounts_doctorprofile (
    user_id BIGINT NOT NULL PRIMARY KEY,
    license_number NVARCHAR(50) NOT NULL,
    bio NVARCHAR(MAX) NOT NULL,
    consultation_fee DECIMAL(10,2) NOT NULL,
    slot_duration_minutes SMALLINT NOT NULL,
    approval_status NVARCHAR(10) NOT NULL,
    is_accepting_appointments BIT NOT NULL,
    updated_at DATETIMEOFFSET(7) NOT NULL,
    specialty_id BIGINT NOT NULL,
    CONSTRAINT CK_doctorprofile_slot_duration CHECK (slot_duration_minutes >= 0),
    CONSTRAINT CK_doctorprofile_fee_non_negative CHECK (consultation_fee >= 0),
    CONSTRAINT FK_doctorprofile_user
        FOREIGN KEY (user_id) REFERENCES dbo.accounts_user(id),
    CONSTRAINT FK_doctorprofile_specialty
        FOREIGN KEY (specialty_id) REFERENCES dbo.specialties_specialty(id)
);
GO
CREATE INDEX IX_accounts_doctorprofile_specialty_id
    ON dbo.accounts_doctorprofile(specialty_id);
GO

/* 4. SCHEDULES */
CREATE TABLE dbo.schedules_doctorschedule (
    id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    weekday SMALLINT NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    is_active BIT NOT NULL,
    doctor_id BIGINT NOT NULL,
    CONSTRAINT CK_doctorschedule_weekday CHECK (weekday >= 0),
    CONSTRAINT UQ_doctorschedule_window
        UNIQUE (doctor_id, weekday, start_time, end_time),
    CONSTRAINT CK_doctorschedule_end_after_start CHECK (end_time > start_time),
    CONSTRAINT FK_doctorschedule_doctor
        FOREIGN KEY (doctor_id) REFERENCES dbo.accounts_doctorprofile(user_id)
);
GO
CREATE INDEX IX_schedules_doctorschedule_doctor_id
    ON dbo.schedules_doctorschedule(doctor_id);
GO

CREATE TABLE dbo.schedules_scheduleoverride (
    id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    [date] DATE NOT NULL,
    [kind] NVARCHAR(15) NOT NULL,
    start_time TIME NULL,
    end_time TIME NULL,
    [reason] NVARCHAR(200) NOT NULL,
    doctor_id BIGINT NOT NULL,
    CONSTRAINT UQ_scheduleoverride_doctor_date UNIQUE (doctor_id, [date]),
    CONSTRAINT CK_scheduleoverride_hours_consistent CHECK (
        [kind] = N'day_off'
        OR (
            [kind] = N'custom_hours'
            AND start_time IS NOT NULL
            AND end_time IS NOT NULL
            AND end_time > start_time
        )
    ),
    CONSTRAINT FK_scheduleoverride_doctor
        FOREIGN KEY (doctor_id) REFERENCES dbo.accounts_doctorprofile(user_id)
);
GO
CREATE INDEX IX_schedules_scheduleoverride_doctor_id
    ON dbo.schedules_scheduleoverride(doctor_id);
GO

/* 5. APPOINTMENTS */
CREATE TABLE dbo.appointments_appointment (
    id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    start_at DATETIMEOFFSET(7) NOT NULL,
    end_at DATETIMEOFFSET(7) NOT NULL,
    [status] NVARCHAR(12) NOT NULL,
    reason_for_visit NVARCHAR(MAX) NOT NULL,
    [channel] NVARCHAR(10) NOT NULL,
    confirmed_at DATETIMEOFFSET(7) NULL,
    completed_at DATETIMEOFFSET(7) NULL,
    cancelled_at DATETIMEOFFSET(7) NULL,
    cancellation_reason NVARCHAR(20) NOT NULL,
    created_at DATETIMEOFFSET(7) NOT NULL,
    updated_at DATETIMEOFFSET(7) NOT NULL,
    booked_by_id BIGINT NOT NULL,
    cancelled_by_id BIGINT NULL,
    completed_by_id BIGINT NULL,
    confirmed_by_id BIGINT NULL,
    doctor_id BIGINT NOT NULL,
    patient_id BIGINT NOT NULL,
    CONSTRAINT CK_appointment_end_after_start CHECK (end_at > start_at),
    CONSTRAINT CK_appointment_confirmed_timestamp
        CHECK ([status] <> N'confirmed' OR confirmed_at IS NOT NULL),
    CONSTRAINT CK_appointment_completed_timestamp
        CHECK ([status] <> N'completed' OR completed_at IS NOT NULL),
    CONSTRAINT CK_appointment_cancelled_timestamp
        CHECK ([status] <> N'cancelled' OR cancelled_at IS NOT NULL),
    CONSTRAINT FK_appointment_booked_by
        FOREIGN KEY (booked_by_id) REFERENCES dbo.accounts_user(id),
    CONSTRAINT FK_appointment_cancelled_by
        FOREIGN KEY (cancelled_by_id) REFERENCES dbo.accounts_user(id),
    CONSTRAINT FK_appointment_completed_by
        FOREIGN KEY (completed_by_id) REFERENCES dbo.accounts_user(id),
    CONSTRAINT FK_appointment_confirmed_by
        FOREIGN KEY (confirmed_by_id) REFERENCES dbo.accounts_user(id),
    CONSTRAINT FK_appointment_doctor
        FOREIGN KEY (doctor_id) REFERENCES dbo.accounts_doctorprofile(user_id),
    CONSTRAINT FK_appointment_patient
        FOREIGN KEY (patient_id) REFERENCES dbo.accounts_patientprofile(user_id)
);
GO
CREATE INDEX IX_appointments_doctor_start
    ON dbo.appointments_appointment(doctor_id, start_at);
GO
CREATE INDEX IX_appointments_patient_start
    ON dbo.appointments_appointment(patient_id, start_at);
GO

/* SQL Server replacement for PostgreSQL EXCLUDE constraint:
   Reject overlapping pending/confirmed appointments for the same doctor. */
CREATE TRIGGER dbo.TR_appointments_prevent_doctor_overlap
ON dbo.appointments_appointment
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM inserted AS i
        INNER JOIN dbo.appointments_appointment AS a
            ON a.doctor_id = i.doctor_id
           AND a.id <> i.id
           AND a.start_at < i.end_at
           AND a.end_at > i.start_at
           AND a.[status] IN (N'pending', N'confirmed')
        WHERE i.[status] IN (N'pending', N'confirmed')
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, 'This doctor already has an overlapping pending or confirmed appointment.', 1;
    END
END;
GO

/* 6. APPOINTMENT HISTORY */
CREATE TABLE dbo.appointments_appointmenthistory (
    id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    [action] NVARCHAR(12) NOT NULL,
    from_status NVARCHAR(12) NOT NULL,
    to_status NVARCHAR(12) NOT NULL,
    from_start_at DATETIMEOFFSET(7) NULL,
    to_start_at DATETIMEOFFSET(7) NULL,
    [note] NVARCHAR(MAX) NOT NULL,
    created_at DATETIMEOFFSET(7) NOT NULL,
    appointment_id BIGINT NOT NULL,
    changed_by_id BIGINT NOT NULL,
    CONSTRAINT FK_appointmenthistory_appointment
        FOREIGN KEY (appointment_id) REFERENCES dbo.appointments_appointment(id),
    CONSTRAINT FK_appointmenthistory_changed_by
        FOREIGN KEY (changed_by_id) REFERENCES dbo.accounts_user(id)
);
GO
CREATE INDEX IX_appointmenthistory_appointment_id
    ON dbo.appointments_appointmenthistory(appointment_id);
GO
CREATE INDEX IX_appointmenthistory_changed_by_id
    ON dbo.appointments_appointmenthistory(changed_by_id);
GO

/* 7. PAYMENTS */
CREATE TABLE dbo.appointments_payment (
    id BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    amount DECIMAL(10,2) NOT NULL,
    [method] NVARCHAR(10) NOT NULL,
    [status] NVARCHAR(10) NOT NULL,
    paid_at DATETIMEOFFSET(7) NOT NULL,
    refunded_at DATETIMEOFFSET(7) NULL,
    [notes] NVARCHAR(MAX) NOT NULL,
    appointment_id BIGINT NOT NULL UNIQUE,
    received_by_id BIGINT NOT NULL,
    CONSTRAINT CK_payment_amount_non_negative CHECK (amount >= 0),
    CONSTRAINT FK_payment_appointment
        FOREIGN KEY (appointment_id) REFERENCES dbo.appointments_appointment(id),
    CONSTRAINT FK_payment_received_by
        FOREIGN KEY (received_by_id) REFERENCES dbo.accounts_user(id)
);
GO
CREATE INDEX IX_appointments_payment_received_by_id
    ON dbo.appointments_payment(received_by_id);
GO
