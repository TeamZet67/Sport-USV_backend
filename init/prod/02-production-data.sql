-- =====================================================================
-- Date de producție (instalarea la beneficiar)
-- Doar datele necesare execuției: facilitățile și programul lor.
-- Fără utilizatori de test, fără rezervări, fără notificări.
-- Contul de administrator se creează după pornire cu:
--     python -m scripts.create_admin
-- Se folosește setând în .env:  SEED_FILE=./init/prod/02-production-data.sql
-- =====================================================================

INSERT INTO facilities (name, type, description, location, capacity, slot_duration_minutes, is_active) VALUES
    ('Teren fotbal sintetic', 'SPORTS_FIELD', 'Teren cu gazon sintetic, nocturnă', 'Campus Corp A', 22, 60, TRUE),
    ('Bazin USV',             'POOL',         'Bazin semiolimpic, 6 culoare',      'Campus Corp E', 30, 45, TRUE),
    ('Sală fitness',          'GYM',          'Aparate cardio și greutăți libere', 'Campus Corp D', 15, 90, TRUE),
    ('Teren tenis',           'SPORTS_FIELD', 'În renovare',                       'Campus Corp B',  4, 60, FALSE);

-- Teren fotbal: luni–sâmbătă 08:00–22:00
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT f.id, d, '08:00', '22:00'
FROM facilities f, generate_series(1, 6) AS d
WHERE f.name = 'Teren fotbal sintetic';

-- Bazin: luni–vineri 07:00–20:00
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT f.id, d, '07:00', '20:00'
FROM facilities f, generate_series(1, 5) AS d
WHERE f.name = 'Bazin USV';

-- Sală fitness: în fiecare zi 06:00–23:00
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT f.id, d, '06:00', '23:00'
FROM facilities f, generate_series(1, 7) AS d
WHERE f.name = 'Sală fitness';

-- Teren tenis: program definit, activat după renovare
INSERT INTO facility_schedules (facility_id, day_of_week, open_time, close_time)
SELECT f.id, d, '09:00', '18:00'
FROM facilities f, generate_series(1, 5) AS d
WHERE f.name = 'Teren tenis';
