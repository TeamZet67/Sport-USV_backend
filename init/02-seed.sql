-- =====================================================================
-- Date de test (rulat automat după 01-schema.sql la prima pornire)
-- Toți utilizatorii de test au parola: Parola123! (hash bcrypt, doar pentru dezvoltare).
-- =====================================================================

INSERT INTO users (email, password_hash, first_name, last_name, phone, role) VALUES
    ('admin.sport@usv.ro',        '$2b$12$1WOgqorq4pDOoCDm9qgeTu2US5FTV7qFDx4opWsV.gPFpO9buz3x6', 'Admin',  'Sport',     '0230000000', 'ADMIN'),
    ('ana.popescu@student.usv.ro', '$2b$12$1WOgqorq4pDOoCDm9qgeTu2US5FTV7qFDx4opWsV.gPFpO9buz3x6', 'Ana',    'Popescu',   '0740000001', 'STUDENT'),
    ('ion.ionescu@student.usv.ro', '$2b$12$1WOgqorq4pDOoCDm9qgeTu2US5FTV7qFDx4opWsV.gPFpO9buz3x6', 'Ion',    'Ionescu',   '0740000002', 'STUDENT'),
    ('maria.rusu@student.usv.ro',  '$2b$12$1WOgqorq4pDOoCDm9qgeTu2US5FTV7qFDx4opWsV.gPFpO9buz3x6', 'Maria',  'Rusu',      NULL,         'STUDENT');

INSERT INTO facilities (name, type, description, location, capacity, slot_duration_minutes, is_active) VALUES
    ('Teren fotbal sintetic', 'SPORTS_FIELD', 'Teren cu gazon sintetic, nocturnă', 'Campus Corp A', 22, 60, TRUE),
    ('Bazin USV',             'POOL',         'Bazin semiolimpic, 6 culoare',      'Campus Corp E', 30, 45, TRUE),
    ('Sală fitness',          'GYM',          'Aparate cardio și greutăți libere', 'Campus Corp D', 15, 90, TRUE),
    ('Teren tenis (închis)',  'SPORTS_FIELD', 'În renovare',                       'Campus Corp B',  4, 60, FALSE);

-- Teren fotbal: luni–sâmbătă 08:00–22:00
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT 1, d, '08:00', '22:00' FROM generate_series(1, 6) AS d;

-- Bazin: luni–vineri 07:00–20:00
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT 2, d, '07:00', '20:00' FROM generate_series(1, 5) AS d;

-- Sală fitness: în fiecare zi 06:00–23:00
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT 3, d, '06:00', '23:00' FROM generate_series(1, 7) AS d;

-- Teren tenis: program definit, dar facilitatea e inactivă
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT 4, d, '09:00', '18:00' FROM generate_series(1, 5) AS d;

-- Câteva rezervări (2026-11-02 este luni)
INSERT INTO bookings (user_id, facility_id, booking_date, start_time, end_time, notes) VALUES
    (2, 1, '2026-11-02', '10:00', '11:00', 'Meci amical anul II'),
    (3, 1, '2026-11-02', '18:00', '20:00', NULL),
    (4, 2, '2026-11-02', '07:00', '07:45', 'Antrenament dimineața'),
    (2, 3, '2026-11-03', '06:00', '07:30', NULL);

-- O rezervare acceptată și una respinsă (generează notificări prin trigger)
CALL sp_review_booking(1, 1, 'ACCEPTED');
CALL sp_review_booking(3, 1, 'REJECTED', 'Bazinul este rezervat pentru competiție');
