-- 1. Count bookings by state
SELECT status, COUNT(*) AS total
FROM hospital.appointments_appointment
GROUP BY status
ORDER BY status;

-- 2. Keep bookings without receipts
SELECT a.id, a.status, COALESCE(p.status, 'unpaid') AS payment
FROM hospital.appointments_appointment AS a
LEFT JOIN hospital.appointments_payment AS p
    ON p.appointment_id = a.id
ORDER BY a.id;

-- 3. Keep specialties with no bookings
SELECT s.id, s.name, COUNT(a.id) AS bookings
FROM hospital.specialties_specialty AS s
LEFT JOIN hospital.accounts_doctorprofile AS d ON d.specialty_id = s.id
LEFT JOIN hospital.appointments_appointment AS a ON a.doctor_id = d.user_id
GROUP BY s.id, s.name
ORDER BY bookings DESC, s.id;
