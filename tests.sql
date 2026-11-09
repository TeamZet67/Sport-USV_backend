-- =====================================================================
-- Teste pentru Sport Management USV
-- Rulează tot scriptul în DBeaver cu Alt+X (Execute SQL Script).
-- Rezultatele apar în tab-ul "Output" (activează-l cu Ctrl+Shift+O).
-- Totul rulează într-o tranzacție cu ROLLBACK, deci datele rămân neschimbate.
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------- 1. Constrângeri
DO $$
BEGIN
    BEGIN
        INSERT INTO users (email, password_hash, first_name, last_name)
        VALUES ('cineva@gmail.com', 'x', 'A', 'B');
        RAISE EXCEPTION 'FAIL 1a: email non-USV acceptat';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS 1a: email non-USV respins';
    END;

    BEGIN
        INSERT INTO bookings (user_id, facility_id, booking_date, start_time, end_time)
        VALUES (2, 1, '2026-11-04', '12:00', '11:00');
        RAISE EXCEPTION 'FAIL 1b: end_time <= start_time acceptat';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS 1b: interval invers respins';
    END;

    BEGIN
        INSERT INTO bookings (user_id, facility_id, booking_date, start_time, end_time, status)
        VALUES (2, 1, '2026-11-04', '12:00', '13:00', 'REJECTED');
        RAISE EXCEPTION 'FAIL 1c: REJECTED fără motiv acceptat';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS 1c: REJECTED fără motiv respins';
    END;
END $$;

-- ---------------------------------------------------------------- 2. Trigger suprapunere
DO $$
BEGIN
    -- rezervarea 1 (teren 1, 2026-11-02, 10:00-11:00) este ACCEPTED
    BEGIN
        INSERT INTO bookings (user_id, facility_id, booking_date, start_time, end_time)
        VALUES (3, 1, '2026-11-02', '10:30', '11:30');
        RAISE EXCEPTION 'FAIL 2a: suprapunere acceptată';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'PASS 2a: suprapunere respinsă (%)', SQLERRM;
    END;

    -- capete adiacente (11:00-12:00) sunt permise
    INSERT INTO bookings (user_id, facility_id, booking_date, start_time, end_time)
    VALUES (3, 1, '2026-11-02', '11:00', '12:00');
    RAISE NOTICE 'PASS 2b: interval adiacent acceptat';

    -- rezervarea 3 (bazin, 07:00-07:45) e REJECTED, deci intervalul e liber
    INSERT INTO bookings (user_id, facility_id, booking_date, start_time, end_time)
    VALUES (2, 2, '2026-11-02', '07:00', '07:45');
    RAISE NOTICE 'PASS 2c: interval al unei rezervări respinse poate fi reluat';
END $$;

-- ---------------------------------------------------------------- 3. Trigger updated_at
DO $$
DECLARE
    v_before TIMESTAMP;
    v_after  TIMESTAMP;
BEGIN
    UPDATE bookings SET updated_at = '2000-01-01' WHERE id = 4;
    SELECT updated_at INTO v_before FROM bookings WHERE id = 4;
    UPDATE bookings SET notes = 'modificat' WHERE id = 4;
    SELECT updated_at INTO v_after FROM bookings WHERE id = 4;
    IF v_after > '2000-01-01' THEN
        RAISE NOTICE 'PASS 3: updated_at actualizat automat (%)', v_after;
    ELSE
        RAISE EXCEPTION 'FAIL 3: updated_at neschimbat';
    END IF;
END $$;

-- ---------------------------------------------------------------- 4. sp_review_booking + notificări
DO $$
DECLARE
    v_cnt INT;
BEGIN
    SELECT count(*) INTO v_cnt FROM notifications WHERE booking_id = 2;
    CALL sp_review_booking(2, 1, 'ACCEPTED');
    IF (SELECT count(*) FROM notifications WHERE booking_id = 2 AND type = 'BOOKING_ACCEPTED') = v_cnt + 1
       AND (SELECT reviewed_by FROM bookings WHERE id = 2) = 1 THEN
        RAISE NOTICE 'PASS 4a: acceptare + notificare creată';
    ELSE
        RAISE EXCEPTION 'FAIL 4a';
    END IF;

    BEGIN
        CALL sp_review_booking(2, 1, 'REJECTED', 'x');
        RAISE EXCEPTION 'FAIL 4b: rezervare deja acceptată a fost re-evaluată';
    EXCEPTION WHEN raise_exception THEN
        IF SQLERRM LIKE 'FAIL%' THEN RAISE; END IF;
        RAISE NOTICE 'PASS 4b: %', SQLERRM;
    END;

    BEGIN
        CALL sp_review_booking(4, 2, 'ACCEPTED');
        RAISE EXCEPTION 'FAIL 4c: student a putut aproba';
    EXCEPTION WHEN raise_exception THEN
        IF SQLERRM LIKE 'FAIL%' THEN RAISE; END IF;
        RAISE NOTICE 'PASS 4c: %', SQLERRM;
    END;

    BEGIN
        CALL sp_review_booking(4, 1, 'CANCELLED');
        RAISE EXCEPTION 'FAIL 4d: status invalid acceptat';
    EXCEPTION WHEN raise_exception THEN
        IF SQLERRM LIKE 'FAIL%' THEN RAISE; END IF;
        RAISE NOTICE 'PASS 4d: %', SQLERRM;
    END;

    BEGIN
        CALL sp_review_booking(4, 1, 'REJECTED');
        RAISE EXCEPTION 'FAIL 4e: respingere fără motiv acceptată';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'PASS 4e: respingere fără motiv blocată de CHECK';
    END;
END $$;

-- ---------------------------------------------------------------- 5. fn_get_availability
DO $$
DECLARE
    v_total INT;
    v_busy  INT;
BEGIN
    -- teren 1, luni 08:00-22:00, sloturi de 60 min => 14 sloturi
    SELECT count(*), count(*) FILTER (WHERE NOT available)
      INTO v_total, v_busy
      FROM fn_get_availability(1, '2026-11-02');
    IF v_total = 14 THEN
        RAISE NOTICE 'PASS 5a: 14 sloturi, % ocupate', v_busy;
    ELSE
        RAISE EXCEPTION 'FAIL 5a: % sloturi', v_total;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM fn_get_availability(1, '2026-11-08')) THEN
        RAISE NOTICE 'PASS 5b: teren închis duminica';
    ELSE
        RAISE EXCEPTION 'FAIL 5b';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM fn_get_availability(4, '2026-11-02')) THEN
        RAISE NOTICE 'PASS 5c: facilitate inactivă fără sloturi';
    ELSE
        RAISE EXCEPTION 'FAIL 5c';
    END IF;
END $$;

-- Vizualizare (apare ca tab de rezultat în DBeaver)
SELECT * FROM fn_get_availability(1, '2026-11-02');
SELECT id, user_id, booking_id, type, message, sent_at FROM notifications ORDER BY id;

ROLLBACK;
