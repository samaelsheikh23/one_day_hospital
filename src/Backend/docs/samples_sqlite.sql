-- One Day Hospital demo samples for SQLite
-- Run AFTER: python manage.py migrate
-- Execute against the SQLite database used by this Django project.
-- All demo accounts password: Demo@12345
-- Re-runnable seed script; uses Django's default table names.

PRAGMA foreign_keys = ON;
BEGIN TRANSACTION;

INSERT OR IGNORE INTO specialties_specialty (name, description, is_active, sort_order, created_at)
VALUES ('Dentistry', 'Dental care, diagnosis and treatment.', 1, 1, CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO specialties_specialty (name, description, is_active, sort_order, created_at)
VALUES ('Internal Medicine', 'Diagnosis and treatment of internal and digestive system conditions.', 1, 2, CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO specialties_specialty (name, description, is_active, sort_order, created_at)
VALUES ('Pediatrics', 'Medical care for infants, children and adolescents.', 1, 3, CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO specialties_specialty (name, description, is_active, sort_order, created_at)
VALUES ('Orthopedics', 'Bone, joint and musculoskeletal care.', 1, 4, CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO specialties_specialty (name, description, is_active, sort_order, created_at)
VALUES ('Gynecology & Obstetrics', 'Women health, pregnancy and childbirth care.', 1, 5, CURRENT_TIMESTAMP);
INSERT OR IGNORE INTO specialties_specialty (name, description, is_active, sort_order, created_at)
VALUES ('General Surgery', 'Surgical consultation and general surgical care.', 1, 6, CURRENT_TIMESTAMP);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,1,'admin_demo','Hospital','Admin','admin.demo@example.com',1,1,CURRENT_TIMESTAMP,
 '01000000001','admin','active','29001010000001','System Administrator','','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'reception_demo','Mariam','Reception','reception.demo@example.com',1,1,CURRENT_TIMESTAMP,
 '01000000002','receptionist','active','29001010000002','Receptionist','Reception','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'ahmed_doctor','Ahmed','Hassan','ahmed.doctor@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000003','doctor','active','29001010000003','Doctor','Orthopedics','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'mona_doctor','Mona','Elsayed','mona.doctor@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000004','doctor','active','29001010000004','Doctor','Gynecology & Obstetrics','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'omar_doctor','Omar','Farouk','omar.doctor@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000005','doctor','active','29001010000005','Doctor','Orthopedics','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'sara_doctor','Sara','Mahmoud','sara.doctor@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000006','doctor','active','29001010000006','Doctor','Internal Medicine','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'youssef_doctor','Youssef','Ali','youssef.doctor@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000007','doctor','active','29001010000007','Doctor','Dentistry','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'nour_doctor','Nour','Ibrahim','nour.doctor@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000008','doctor','active','29001010000008','Doctor','Pediatrics','Damanhour',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'salma_patient','Salma','Mohamed','salma.patient@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000009','patient','active','30001010000009','','','',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'omar_patient','Omar','Mostafa','omar.patient@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000010','patient','active','30001010000010','','','',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'farida_patient','Farida','Ahmed','farida.patient@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000011','patient','active','30001010000011','','','',NULL);

INSERT OR IGNORE INTO accounts_user
(password,last_login,is_superuser,username,first_name,last_name,email,is_staff,is_active,date_joined,
 phone_number,role,status,national_id,job_title,department,work_location,deleted_at)
VALUES ('pbkdf2_sha256$1000000$OneDayHospitalDemo$X3TuCcs2Wsq2M1qngNnljK3pnTfF8FvwKFk4fQVvarc=',NULL,0,'yassin_patient','Yassin','Khaled','yassin.patient@example.com',0,1,CURRENT_TIMESTAMP,
 '01000000012','patient','active','30001010000012','','','',NULL);

INSERT OR IGNORE INTO accounts_doctorprofile
(user_id,specialty_id,license_number,bio,consultation_fee,slot_duration_minutes,approval_status,
 is_accepting_appointments,updated_at,clinic,years_of_experience,qualifications,languages,clinical_interests)
SELECT u.id,s.id,'DOC-1001','Orthopedic specialist with experience in bone and joint care.',200,30,'approved',1,CURRENT_TIMESTAMP,'One Day Hospital',12,'MSc Orthopedics','Arabic, English','Fractures, joint pain and sports injuries'
FROM accounts_user u JOIN specialties_specialty s ON s.name='Orthopedics'
WHERE u.email='ahmed.doctor@example.com';

INSERT OR IGNORE INTO accounts_doctorprofile
(user_id,specialty_id,license_number,bio,consultation_fee,slot_duration_minutes,approval_status,
 is_accepting_appointments,updated_at,clinic,years_of_experience,qualifications,languages,clinical_interests)
SELECT u.id,s.id,'DOC-1002','Specialist in women health and obstetric care.',400,30,'approved',1,CURRENT_TIMESTAMP,'One Day Hospital',13,'MD Obstetrics and Gynecology','Arabic, English','Pregnancy follow-up and women health'
FROM accounts_user u JOIN specialties_specialty s ON s.name='Gynecology & Obstetrics'
WHERE u.email='mona.doctor@example.com';

INSERT OR IGNORE INTO accounts_doctorprofile
(user_id,specialty_id,license_number,bio,consultation_fee,slot_duration_minutes,approval_status,
 is_accepting_appointments,updated_at,clinic,years_of_experience,qualifications,languages,clinical_interests)
SELECT u.id,s.id,'DOC-1003','Orthopedic specialist focused on musculoskeletal conditions.',250,30,'approved',1,CURRENT_TIMESTAMP,'One Day Hospital',14,'MSc Orthopedics','Arabic, English','Joint disorders and rehabilitation'
FROM accounts_user u JOIN specialties_specialty s ON s.name='Orthopedics'
WHERE u.email='omar.doctor@example.com';

INSERT OR IGNORE INTO accounts_doctorprofile
(user_id,specialty_id,license_number,bio,consultation_fee,slot_duration_minutes,approval_status,
 is_accepting_appointments,updated_at,clinic,years_of_experience,qualifications,languages,clinical_interests)
SELECT u.id,s.id,'DOC-1004','Internal medicine specialist.',300,30,'approved',1,CURRENT_TIMESTAMP,'One Day Hospital',15,'MD Internal Medicine','Arabic, English','Digestive system and chronic conditions'
FROM accounts_user u JOIN specialties_specialty s ON s.name='Internal Medicine'
WHERE u.email='sara.doctor@example.com';

INSERT OR IGNORE INTO accounts_doctorprofile
(user_id,specialty_id,license_number,bio,consultation_fee,slot_duration_minutes,approval_status,
 is_accepting_appointments,updated_at,clinic,years_of_experience,qualifications,languages,clinical_interests)
SELECT u.id,s.id,'DOC-1005','Dentist providing general dental care.',250,30,'approved',1,CURRENT_TIMESTAMP,'One Day Hospital',8,'BDS Dentistry','Arabic, English','Preventive and restorative dentistry'
FROM accounts_user u JOIN specialties_specialty s ON s.name='Dentistry'
WHERE u.email='youssef.doctor@example.com';

INSERT OR IGNORE INTO accounts_doctorprofile
(user_id,specialty_id,license_number,bio,consultation_fee,slot_duration_minutes,approval_status,
 is_accepting_appointments,updated_at,clinic,years_of_experience,qualifications,languages,clinical_interests)
SELECT u.id,s.id,'DOC-1006','Pediatrician providing child healthcare.',220,30,'approved',1,CURRENT_TIMESTAMP,'One Day Hospital',7,'MSc Pediatrics','Arabic, English','Child growth and general pediatrics'
FROM accounts_user u JOIN specialties_specialty s ON s.name='Pediatrics'
WHERE u.email='nour.doctor@example.com';

INSERT OR IGNORE INTO accounts_patientprofile
(user_id,date_of_birth,gender,address,emergency_contact_name,emergency_contact_phone,
 allergies,chronic_conditions,current_medications,medical_history,insurance_provider,insurance_policy_number,blood_type,governorate)
SELECT id,'2002-04-15','female','Damanhour, Al-Beheira','Mona Mohamed','01010000001',
 '','','','','','','A+','Al-Beheira'
FROM accounts_user WHERE email='salma.patient@example.com';

INSERT OR IGNORE INTO accounts_patientprofile
(user_id,date_of_birth,gender,address,emergency_contact_name,emergency_contact_phone,
 allergies,chronic_conditions,current_medications,medical_history,insurance_provider,insurance_policy_number,blood_type,governorate)
SELECT id,'1999-08-21','male','Damanhour, Al-Beheira','Mostafa Ali','01010000002',
 'Penicillin','','','','','','O+','Al-Beheira'
FROM accounts_user WHERE email='omar.patient@example.com';

INSERT OR IGNORE INTO accounts_patientprofile
(user_id,date_of_birth,gender,address,emergency_contact_name,emergency_contact_phone,
 allergies,chronic_conditions,current_medications,medical_history,insurance_provider,insurance_policy_number,blood_type,governorate)
SELECT id,'2005-01-10','female','Damanhour, Al-Beheira','Ahmed Hassan','01010000003',
 '','Asthma','Inhaler','','','','B+','Al-Beheira'
FROM accounts_user WHERE email='farida.patient@example.com';

INSERT OR IGNORE INTO accounts_patientprofile
(user_id,date_of_birth,gender,address,emergency_contact_name,emergency_contact_phone,
 allergies,chronic_conditions,current_medications,medical_history,insurance_provider,insurance_policy_number,blood_type,governorate)
SELECT id,'2012-06-05','male','Damanhour, Al-Beheira','Khaled Yassin','01010000004',
 '','','','','','','AB+','Al-Beheira'
FROM accounts_user WHERE email='yassin.patient@example.com';

-- Schedules: Saturday through Thursday; Monday=0 ... Sunday=6; Friday=4 excluded.
INSERT OR IGNORE INTO schedules_doctorschedule (doctor_id,weekday,start_time,end_time,is_active)
SELECT dp.user_id, days.weekday,'09:00:00','17:00:00',1
FROM accounts_doctorprofile dp
JOIN accounts_user u ON u.id=dp.user_id
JOIN (SELECT 0 AS weekday UNION SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 5 UNION SELECT 6) days
WHERE u.role='doctor';

-- Demo appointments: 14 days from today, four different doctors.
INSERT INTO appointments_appointment
(patient_id,doctor_id,start_at,end_at,status,reason_for_visit,cancellation_reason,channel,
 booked_by_id,confirmed_by_id,confirmed_at,created_at,updated_at)
SELECT pp.user_id,dp.user_id,
 datetime('now','localtime','+14 days','start of day','+9 hours'),
 datetime('now','localtime','+14 days','start of day','+9 hours','+30 minutes'),
 'confirmed','Knee pain consultation','','online',r.id,r.id,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP
FROM accounts_user pu
JOIN accounts_patientprofile pp ON pp.user_id=pu.id
JOIN accounts_user du ON du.email='ahmed.doctor@example.com'
JOIN accounts_doctorprofile dp ON dp.user_id=du.id
JOIN accounts_user r ON r.email='reception.demo@example.com'
WHERE pu.email='salma.patient@example.com'
AND NOT EXISTS (SELECT 1 FROM appointments_appointment a WHERE a.doctor_id=dp.user_id AND a.status IN ('pending','confirmed'));

INSERT INTO appointments_appointment
(patient_id,doctor_id,start_at,end_at,status,reason_for_visit,cancellation_reason,channel,
 booked_by_id,confirmed_by_id,confirmed_at,created_at,updated_at)
SELECT pp.user_id,dp.user_id,
 datetime('now','localtime','+14 days','start of day','+10 hours'),
 datetime('now','localtime','+14 days','start of day','+10 hours','+30 minutes'),
 'confirmed','Routine women health consultation','','online',r.id,r.id,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP
FROM accounts_user pu JOIN accounts_patientprofile pp ON pp.user_id=pu.id
JOIN accounts_user du ON du.email='mona.doctor@example.com' JOIN accounts_doctorprofile dp ON dp.user_id=du.id
JOIN accounts_user r ON r.email='reception.demo@example.com'
WHERE pu.email='omar.patient@example.com'
AND NOT EXISTS (SELECT 1 FROM appointments_appointment a WHERE a.doctor_id=dp.user_id AND a.status IN ('pending','confirmed'));

INSERT INTO appointments_appointment
(patient_id,doctor_id,start_at,end_at,status,reason_for_visit,cancellation_reason,channel,
 booked_by_id,confirmed_by_id,confirmed_at,created_at,updated_at)
SELECT pp.user_id,dp.user_id,
 datetime('now','localtime','+14 days','start of day','+11 hours'),
 datetime('now','localtime','+14 days','start of day','+11 hours','+30 minutes'),
 'pending','General internal medicine consultation','','online',r.id,NULL,NULL,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP
FROM accounts_user pu JOIN accounts_patientprofile pp ON pp.user_id=pu.id
JOIN accounts_user du ON du.email='sara.doctor@example.com' JOIN accounts_doctorprofile dp ON dp.user_id=du.id
JOIN accounts_user r ON r.email='reception.demo@example.com'
WHERE pu.email='farida.patient@example.com'
AND NOT EXISTS (SELECT 1 FROM appointments_appointment a WHERE a.doctor_id=dp.user_id AND a.status IN ('pending','confirmed'));

INSERT INTO appointments_appointment
(patient_id,doctor_id,start_at,end_at,status,reason_for_visit,cancellation_reason,channel,
 booked_by_id,confirmed_by_id,confirmed_at,created_at,updated_at)
SELECT pp.user_id,dp.user_id,
 datetime('now','localtime','+14 days','start of day','+12 hours'),
 datetime('now','localtime','+14 days','start of day','+12 hours','+30 minutes'),
 'pending','Pediatric consultation','','online',r.id,NULL,NULL,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP
FROM accounts_user pu JOIN accounts_patientprofile pp ON pp.user_id=pu.id
JOIN accounts_user du ON du.email='nour.doctor@example.com' JOIN accounts_doctorprofile dp ON dp.user_id=du.id
JOIN accounts_user r ON r.email='reception.demo@example.com'
WHERE pu.email='yassin.patient@example.com'
AND NOT EXISTS (SELECT 1 FROM appointments_appointment a WHERE a.doctor_id=dp.user_id AND a.status IN ('pending','confirmed'));

INSERT OR IGNORE INTO appointments_payment
(appointment_id,amount,method,status,received_by_id,paid_at,refunded_at,notes)
SELECT a.id,dp.consultation_fee,'cash','paid',r.id,CURRENT_TIMESTAMP,NULL,'Demo offline payment received at reception'
FROM appointments_appointment a
JOIN accounts_doctorprofile dp ON dp.user_id=a.doctor_id
JOIN accounts_user r ON r.email='reception.demo@example.com'
WHERE a.status='confirmed' AND a.reason_for_visit IN ('Knee pain consultation','Routine women health consultation');

COMMIT;
