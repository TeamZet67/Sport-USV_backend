-- =====================================================================
-- Sport Management USV – schema bazei de date (PostgreSQL 15+)
-- Baza de date sport_management_usv este creată de containerul Docker
-- (variabila POSTGRES_DB), deci aici nu mai avem DROP/CREATE DATABASE.
-- =====================================================================

-- ---------------------------------------------------------------- USERS
CREATE TABLE users (
    id             SERIAL PRIMARY KEY,
    email          VARCHAR(255) NOT NULL UNIQUE
                   CHECK (email ~* '^[A-Za-z0-9._%+-]+@(student\.)?usv\.ro$'),
    password_hash  VARCHAR(255) NOT NULL,
    first_name     VARCHAR(100) NOT NULL,
    last_name      VARCHAR(100) NOT NULL,
    phone          VARCHAR(20),
    role           VARCHAR(20)  NOT NULL DEFAULT 'STUDENT'
                   CHECK (role IN ('STUDENT', 'ADMIN')),
    created_at     TIMESTAMP    NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------- FACILITIES
CREATE TABLE facilities (
    id                     SERIAL PRIMARY KEY,
    name                   VARCHAR(150) NOT NULL,
    type                   VARCHAR(20)  NOT NULL
                           CHECK (type IN ('SPORTS_FIELD', 'POOL', 'GYM')),
    description            TEXT,
    location               VARCHAR(255),
    capacity               INT NOT NULL CHECK (capacity > 0),
    slot_duration_minutes  INT NOT NULL DEFAULT 60 CHECK (slot_duration_minutes >= 15),
    is_active              BOOLEAN NOT NULL DEFAULT TRUE,
    image_url              VARCHAR(500)
);

-- ---------------------------------------------------------------- FACILITY_SCHEDULES
CREATE TABLE facility_schedules (
    id           SERIAL PRIMARY KEY,
    facility_id  INT NOT NULL REFERENCES facilities(id) ON DELETE CASCADE,
    day_of_week  SMALLINT NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    open_time    TIME NOT NULL,
    close_time   TIME NOT NULL,
    CHECK (close_time > open_time),
    UNIQUE (facility_id, day_of_week)
);

-- ---------------------------------------------------------------- BOOKINGS
CREATE TABLE bookings (
    id                SERIAL PRIMARY KEY,
    user_id           INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    facility_id       INT NOT NULL REFERENCES facilities(id) ON DELETE RESTRICT,
    booking_date      DATE NOT NULL,
    start_time        TIME NOT NULL,
    end_time          TIME NOT NULL,
    status            VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                      CHECK (status IN ('PENDING', 'ACCEPTED', 'REJECTED', 'CANCELLED')),
    notes             TEXT,
    rejection_reason  TEXT,
    reviewed_by       INT REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at       TIMESTAMP,
    created_at        TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMP NOT NULL DEFAULT NOW(),
    CHECK (end_time > start_time),
    CHECK (status <> 'REJECTED' OR rejection_reason IS NOT NULL)
);

CREATE INDEX idx_bookings_facility_date ON bookings (facility_id, booking_date);
CREATE INDEX idx_bookings_user          ON bookings (user_id);
CREATE INDEX idx_bookings_status        ON bookings (status);

-- ---------------------------------------------------------------- NOTIFICATIONS
CREATE TABLE notifications (
    id          SERIAL PRIMARY KEY,
    user_id     INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    booking_id  INT REFERENCES bookings(id) ON DELETE SET NULL,
    type        VARCHAR(30) NOT NULL
                CHECK (type IN ('BOOKING_ACCEPTED', 'BOOKING_REJECTED',
                                'BOOKING_MODIFIED', 'BOOKING_CANCELLED')),
    message     TEXT NOT NULL,
    is_read     BOOLEAN NOT NULL DEFAULT FALSE,
    sent_at     TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_notifications_user ON notifications (user_id, is_read);

-- =====================================================================
-- TRIGGERS
-- =====================================================================

-- 1) updated_at actualizat automat la fiecare modificare a unei rezervări
CREATE OR REPLACE FUNCTION fn_set_updated_at() RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_bookings_updated_at
BEFORE UPDATE ON bookings
FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

-- 2) Nu se permit două rezervări active (PENDING/ACCEPTED) suprapuse
--    pentru aceeași facilitate, în aceeași zi.
CREATE OR REPLACE FUNCTION fn_check_booking_overlap() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status IN ('PENDING', 'ACCEPTED') AND EXISTS (
        SELECT 1 FROM bookings b
        WHERE b.facility_id  = NEW.facility_id
          AND b.booking_date = NEW.booking_date
          AND b.status IN ('PENDING', 'ACCEPTED')
          AND b.id <> COALESCE(NEW.id, -1)
          AND b.start_time < NEW.end_time
          AND NEW.start_time < b.end_time
    ) THEN
        RAISE EXCEPTION 'Intervalul % - % din % este deja ocupat',
            NEW.start_time, NEW.end_time, NEW.booking_date
            USING ERRCODE = 'unique_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_bookings_no_overlap
BEFORE INSERT OR UPDATE ON bookings
FOR EACH ROW EXECUTE FUNCTION fn_check_booking_overlap();

-- 3) La acceptare / respingere se creează automat o notificare pentru student
CREATE OR REPLACE FUNCTION fn_notify_on_status_change() RETURNS TRIGGER AS $$
DECLARE
    v_facility VARCHAR(150);
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status
       AND NEW.status IN ('ACCEPTED', 'REJECTED') THEN
        SELECT name INTO v_facility FROM facilities WHERE id = NEW.facility_id;
        INSERT INTO notifications (user_id, booking_id, type, message)
        VALUES (
            NEW.user_id,
            NEW.id,
            'BOOKING_' || NEW.status,
            CASE NEW.status
                WHEN 'ACCEPTED' THEN format('Rezervarea pentru %s din %s, %s-%s a fost acceptată.',
                                            v_facility, NEW.booking_date, NEW.start_time, NEW.end_time)
                ELSE format('Rezervarea pentru %s din %s a fost respinsă. Motiv: %s',
                            v_facility, NEW.booking_date, NEW.rejection_reason)
            END
        );
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_bookings_notify
AFTER UPDATE OF status ON bookings
FOR EACH ROW EXECUTE FUNCTION fn_notify_on_status_change();

-- =====================================================================
-- PROCEDURI STOCATE / FUNCȚII
-- =====================================================================

-- Intervalele zilei pentru o facilitate (folosită de GET /facilities/{id}/availability)
CREATE OR REPLACE FUNCTION fn_get_availability(p_facility_id INT, p_date DATE)
RETURNS TABLE (start_time TIME, end_time TIME, available BOOLEAN) AS $$
DECLARE
    v_open  TIME;
    v_close TIME;
    v_step  INT;
BEGIN
    SELECT s.open_time, s.close_time, f.slot_duration_minutes
      INTO v_open, v_close, v_step
      FROM facilities f
      JOIN facility_schedules s ON s.facility_id = f.id
     WHERE f.id = p_facility_id
       AND f.is_active
       AND s.day_of_week = EXTRACT(ISODOW FROM p_date);

    IF v_open IS NULL THEN
        RETURN;  -- facilitate închisă în ziua respectivă
    END IF;

    RETURN QUERY
    SELECT g::TIME,
           (g + make_interval(mins => v_step))::TIME,
           NOT EXISTS (
               SELECT 1 FROM bookings b
               WHERE b.facility_id  = p_facility_id
                 AND b.booking_date = p_date
                 AND b.status IN ('PENDING', 'ACCEPTED')
                 AND b.start_time < (g + make_interval(mins => v_step))::TIME
                 AND g::TIME < b.end_time)
    FROM generate_series(p_date + v_open,
                         p_date + v_close - make_interval(mins => v_step),
                         make_interval(mins => v_step)) AS g;
END;
$$ LANGUAGE plpgsql;

-- Acceptare / respingere cerere (folosită de PUT /bookings/{id}/status)
CREATE OR REPLACE PROCEDURE sp_review_booking(
    p_booking_id INT,
    p_admin_id   INT,
    p_status     VARCHAR,
    p_reason     TEXT DEFAULT NULL)
LANGUAGE plpgsql AS $$
BEGIN
    IF p_status NOT IN ('ACCEPTED', 'REJECTED') THEN
        RAISE EXCEPTION 'Status invalid: %', p_status;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM users WHERE id = p_admin_id AND role = 'ADMIN') THEN
        RAISE EXCEPTION 'Utilizatorul % nu este administrator', p_admin_id;
    END IF;

    UPDATE bookings
       SET status = p_status,
           rejection_reason = CASE WHEN p_status = 'REJECTED' THEN p_reason END,
           reviewed_by = p_admin_id,
           reviewed_at = NOW()
     WHERE id = p_booking_id
       AND status = 'PENDING';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Rezervarea % nu există sau nu este în așteptare', p_booking_id;
    END IF;
END;
$$;
