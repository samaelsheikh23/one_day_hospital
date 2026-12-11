-- One Day Hospital - PostgreSQL demo data
-- Run this AFTER applying Django migrations:
--   python manage.py migrate
-- Execute in pgAdmin Query Tool or with psql.
-- Demo password for all inserted users: Demo@12345
-- Password is stored using Django PBKDF2-SHA256 format.
-- This script is designed to be re-runnable.

BEGIN;

-- 1) Specialties
INSERT INTO specialties_specialty (name, description, is_active, sort_order, created_at)
VALUES
('Dentistry', 'Dental care, diagnosis and treatment.', TRUE, 1, NOW()),
('Internal Medicine', 'Diagnosis and treatment of internal and digestive system conditions.', TRUE, 2, NOW()),
('Pediatrics', 'Medical care for infants, children and adolescents.', TRUE, 3, NOW()),
('Orthopedics', 'Bone, joint and musculoskeletal care.', TRUE, 4, NOW()),
('Gynecology & Obstetrics', 'Women health, pregnancy and childbirth care.', TRUE, 5, NOW()),
('General Surgery', 'Surgical consultation and general surgical care.', TRUE, 6, NOW())
ON CONFLICT (name) DO UPDATE
SET description = EXCLUDED.description,
    is_active = EXCLUDED.is_active,
    sort_order = EXCLUDED.sort_order;

-- 2) Demo users
-- Note: Django's User.save() behavior is reflected by is_active = TRUE for active users.
INSERT INTO accounts_user
(password, last_login, is_superuser, username, first_name, last_name, email,
 is_staff, is_active, date_joined, phone_number, role, status, national_id,
 job_title, department, work_location, deleted_at)
VALUES
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, TRUE,  'admin_demo',      'Hospital', 'Admin',       'admin.demo@example.com',       TRUE, TRUE, NOW(), '01000000001', 'admin',        'active', '29001010000001', 'System Administrator', '', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'reception_demo', 'Mariam',  'Reception',   'reception.demo@example.com',   TRUE, TRUE, NOW(), '01000000002', 'receptionist', 'active', '29001010000002', 'Receptionist', 'Reception', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'ahmed_doctor',   'Ahmed',   'Hassan',      'ahmed.doctor@example.com',      FALSE, TRUE, NOW(), '01000000003', 'doctor',       'active', '29001010000003', 'Doctor', 'Orthopedics', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'mona_doctor',    'Mona',    'Elsayed',     'mona.doctor@example.com',       FALSE, TRUE, NOW(), '01000000004', 'doctor',       'active', '29001010000004', 'Doctor', 'Gynecology & Obstetrics', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'omar_doctor',    'Omar',    'Farouk',      'omar.doctor@example.com',       FALSE, TRUE, NOW(), '01000000005', 'doctor',       'active', '29001010000005', 'Doctor', 'Orthopedics', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'sara_doctor',    'Sara',    'Mahmoud',     'sara.doctor@example.com',       FALSE, TRUE, NOW(), '01000000006', 'doctor',       'active', '29001010000006', 'Doctor', 'Internal Medicine', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'youssef_doctor', 'Youssef', 'Ali',         'youssef.doctor@example.com',    FALSE, TRUE, NOW(), '01000000007', 'doctor',       'active', '29001010000007', 'Doctor', 'Dentistry', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'nour_doctor',    'Nour',    'Ibrahim',     'nour.doctor@example.com',       FALSE, TRUE, NOW(), '01000000008', 'doctor',       'active', '29001010000008', 'Doctor', 'Pediatrics', 'Damanhour', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'salma_patient',  'Salma',   'Mohamed',     'salma.patient@example.com',     FALSE, TRUE, NOW(), '01000000009', 'patient',      'active', '30001010000009', '', '', '', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'omar_patient',   'Omar',    'Mostafa',     'omar.patient@example.com',      FALSE, TRUE, NOW(), '01000000010', 'patient',      'active', '30001010000010', '', '', '', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'farida_patient', 'Farida',  'Ahmed',       'farida.patient@example.com',    FALSE, TRUE, NOW(), '01000000011', 'patient',      'active', '30001010000011', '', '', '', NULL),
('pbkdf2_sha256$1000000$ClinicDemo2026$UleZi4gIxitbtOBeUolAR9gUwnzOqyrXg+x6Yd5fFDk=', NULL, FALSE, 'yassin_patient', 'Yassin',  'Khaled',      'yassin.patient@example.com',    FALSE, TRUE, NOW(), '01000000012', 'patient',      'active', '30001010000012', '', '', '', NULL)
ON CONFLICT (email) DO UPDATE SET
    first_name = EXCLUDED.first_name,
    last_name = EXCLUDED.last_name,
    phone_number = EXCLUDED.phone_number,
    role = EXCLUDED.role,
    status = EXCLUDED.status,
    is_active = EXCLUDED.is_active;

-- 3) Doctor profiles
INSERT INTO accounts_doctorprofile
(user_id, specialty_id, license_number, bio, consultation_fee, slot_duration_minutes,
 approval_status, is_accepting_appointments, updated_at, clinic, years_of_experience,
 qualifications, languages, clinical_interests)
SELECT u.id, s.id, d.license_number, d.bio, d.fee, 30, 'approved', TRUE, NOW(),
       'One Day Hospital', d.experience, d.qualification, 'Arabic, English', d.interests
FROM (VALUES
 ('ahmed.doctor@example.com', 'Orthopedics', 'DOC-1001', 'Orthopedic specialist with experience in bone and joint care.', 200.00::numeric, 12, 'MSc Orthopedics', 'Fractures, joint pain and sports injuries'),
 ('mona.doctor@example.com', 'Gynecology & Obstetrics', 'DOC-1002', 'Specialist in women health and obstetric care.', 400.00::numeric, 13, 'MD Obstetrics and Gynecology', 'Pregnancy follow-up and women health'),
 ('omar.doctor@example.com', 'Orthopedics', 'DOC-1003', 'Orthopedic specialist focused on musculoskeletal conditions.', 250.00::numeric, 14, 'MSc Orthopedics', 'Joint disorders and rehabilitation'),
 ('sara.doctor@example.com', 'Internal Medicine', 'DOC-1004', 'Internal medicine specialist.', 300.00::numeric, 15, 'MD Internal Medicine', 'Digestive system and chronic conditions'),
 ('youssef.doctor@example.com', 'Dentistry', 'DOC-1005', 'Dentist providing general dental care.', 250.00::numeric, 8, 'BDS Dentistry', 'Preventive and restorative dentistry'),
 ('nour.doctor@example.com', 'Pediatrics', 'DOC-1006', 'Pediatrician providing child healthcare.', 220.00::numeric, 7, 'MSc Pediatrics', 'Child growth and general pediatrics')
) AS d(email, specialty, license_number, bio, fee, experience, qualification, interests)
JOIN accounts_user u ON u.email = d.email
JOIN specialties_specialty s ON s.name = d.specialty
ON CONFLICT (user_id) DO UPDATE SET
    specialty_id = EXCLUDED.specialty_id,
    license_number = EXCLUDED.license_number,
    bio = EXCLUDED.bio,
    consultation_fee = EXCLUDED.consultation_fee,
    approval_status = EXCLUDED.approval_status,
    is_accepting_appointments = EXCLUDED.is_accepting_appointments,
    clinic = EXCLUDED.clinic,
    years_of_experience = EXCLUDED.years_of_experience,
    qualifications = EXCLUDED.qualifications,
    languages = EXCLUDED.languages,
    clinical_interests = EXCLUDED.clinical_interests,
    updated_at = NOW();

-- 4) Patient profiles
INSERT INTO accounts_patientprofile
(user_id, date_of_birth, gender, address, emergency_contact_name, emergency_contact_phone,
 allergies, chronic_conditions, current_medications, medical_history,
 insurance_provider, insurance_policy_number, blood_type, governorate)
SELECT u.id, p.dob::date, p.gender, p.address, p.emergency_name, p.emergency_phone,
       p.allergies, p.conditions, p.medications, p.history,
       p.insurance, p.policy, p.blood, 'Al-Beheira'
FROM (VALUES
 ('salma.patient@example.com', '2002-04-15', 'female', 'Damanhour, Al-Beheira', 'Mona Mohamed', '01010000001', '', '', '', '', '', '', 'A+'),
 ('omar.patient@example.com', '1999-08-21', 'male', 'Damanhour, Al-Beheira', 'Mostafa Ali', '01010000002', 'Penicillin', '', '', '', '', '', 'O+'),
 ('farida.patient@example.com', '2005-01-10', 'female', 'Damanhour, Al-Beheira', 'Ahmed Hassan', '01010000003', '', 'Asthma', 'Inhaler', '', '', '', 'B+'),
 ('yassin.patient@example.com', '2012-06-05', 'male', 'Damanhour, Al-Beheira', 'Khaled Yassin', '01010000004', '', '', '', '', '', '', 'AB+')
) AS p(email, dob, gender, address, emergency_name, emergency_phone, allergies, conditions, medications, history, insurance, policy, blood)
JOIN accounts_user u ON u.email = p.email
ON CONFLICT (user_id) DO UPDATE SET
    date_of_birth = EXCLUDED.date_of_birth,
    gender = EXCLUDED.gender,
    address = EXCLUDED.address,
    emergency_contact_name = EXCLUDED.emergency_contact_name,
    emergency_contact_phone = EXCLUDED.emergency_contact_phone,
    allergies = EXCLUDED.allergies,
    chronic_conditions = EXCLUDED.chronic_conditions,
    current_medications = EXCLUDED.current_medications,
    medical_history = EXCLUDED.medical_history,
    blood_type = EXCLUDED.blood_type,
    governorate = EXCLUDED.governorate;

-- 5) Weekly doctor schedules: Saturday through Thursday, 09:00-17:00.
-- weekday: Monday=0 ... Sunday=6. Friday (4) is intentionally excluded.
INSERT INTO schedules_doctorschedule
(doctor_id, weekday, start_time, end_time, is_active)
SELECT dp.user_id, days.weekday, TIME '09:00', TIME '17:00', TRUE
FROM accounts_doctorprofile dp
JOIN accounts_user u ON u.id = dp.user_id
CROSS JOIN (VALUES (0), (1), (2), (3), (5), (6)) AS days(weekday)
WHERE u.email IN (
 'ahmed.doctor@example.com', 'mona.doctor@example.com', 'omar.doctor@example.com',
 'sara.doctor@example.com', 'youssef.doctor@example.com', 'nour.doctor@example.com'
)
ON CONFLICT (doctor_id, weekday, start_time, end_time) DO NOTHING;

-- 6) Four demo appointments (two confirmed, two pending).
-- They are placed 14 days from today, at different doctors to avoid overlaps.
WITH demo_rows AS (
    SELECT *
    FROM (VALUES
      ('salma.patient@example.com', 'ahmed.doctor@example.com',  'confirmed', TIME '09:00', 'Knee pain consultation'),
      ('omar.patient@example.com',  'mona.doctor@example.com',   'confirmed', TIME '10:00', 'Routine women health consultation'),
      ('farida.patient@example.com','sara.doctor@example.com',   'pending',   TIME '11:00', 'General internal medicine consultation'),
      ('yassin.patient@example.com','nour.doctor@example.com',   'pending',   TIME '12:00', 'Pediatric consultation')
    ) AS v(patient_email, doctor_email, status, start_time, reason)
)
INSERT INTO appointments_appointment
(patient_id, doctor_id, start_at, end_at, status, reason_for_visit, cancellation_reason, channel,
 booked_by_id, confirmed_by_id, confirmed_at, created_at, updated_at)
SELECT pp.user_id, dp.user_id,
       (CURRENT_DATE + 14 + r.start_time) AT TIME ZONE 'Africa/Cairo',
       (CURRENT_DATE + 14 + r.start_time + INTERVAL '30 minutes') AT TIME ZONE 'Africa/Cairo',
       r.status, r.reason, '', 'online', reception.id,
       CASE WHEN r.status = 'confirmed' THEN reception.id ELSE NULL END,
       CASE WHEN r.status = 'confirmed' THEN NOW() ELSE NULL END,
       NOW(), NOW()
FROM demo_rows r
JOIN accounts_user patient_user ON patient_user.email = r.patient_email
JOIN accounts_patientprofile pp ON pp.user_id = patient_user.id
JOIN accounts_user doctor_user ON doctor_user.email = r.doctor_email
JOIN accounts_doctorprofile dp ON dp.user_id = doctor_user.id
JOIN accounts_user reception ON reception.email = 'reception.demo@example.com'
WHERE NOT EXISTS (
    SELECT 1 FROM appointments_appointment a
    WHERE a.doctor_id = dp.user_id
      AND a.start_at = ((CURRENT_DATE + 14 + r.start_time) AT TIME ZONE 'Africa/Cairo')
);

-- 7) Payments for the confirmed demo appointments.
INSERT INTO appointments_payment
(appointment_id, amount, method, status, received_by_id, paid_at, refunded_at, notes)
SELECT a.id, dp.consultation_fee, 'cash', 'paid', reception.id, NOW(), NULL,
       'Demo offline payment received at reception'
FROM appointments_appointment a
JOIN accounts_user reception ON reception.email = 'reception.demo@example.com'
JOIN accounts_doctorprofile dp ON dp.user_id = a.doctor_id
JOIN accounts_user patient_user ON patient_user.id = a.patient_id
WHERE a.status = 'confirmed'
  AND patient_user.email IN ('salma.patient@example.com', 'omar.patient@example.com')
  AND NOT EXISTS (
      SELECT 1 FROM appointments_payment p WHERE p.appointment_id = a.id
  );

COMMIT;

-- Demo login accounts:
-- Admin:        admin.demo@example.com
-- Reception:    reception.demo@example.com
-- Doctors:      ahmed.doctor@example.com, mona.doctor@example.com,
--               omar.doctor@example.com, sara.doctor@example.com,
--               youssef.doctor@example.com, nour.doctor@example.com
-- Patients:     salma.patient@example.com, omar.patient@example.com,
--               farida.patient@example.com, yassin.patient@example.com
-- Password for all accounts: Demo@12345
