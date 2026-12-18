DROP TABLE IF EXISTS payments, bookings, trip_prices, trips, routes, vehicle_seats, vehicles,
    vehicle_models, travelers, passengers, carriers, employees, seat_classes, booking_statuses,
    cities, transport_types CASCADE;

CREATE TABLE transport_types (
    id          serial PRIMARY KEY,
    name        varchar(30)  NOT NULL UNIQUE,
    description text
);

CREATE TABLE cities (
    id      serial PRIMARY KEY,
    name    varchar(100) NOT NULL,
    region  varchar(100),
    CONSTRAINT uq_city UNIQUE (name, region)
);

CREATE TABLE booking_statuses (
    id          serial PRIMARY KEY,
    name        varchar(30) NOT NULL UNIQUE,
    description text
);

CREATE TABLE seat_classes (
    id          serial PRIMARY KEY,
    name        varchar(30)  NOT NULL UNIQUE,
    markup_pct  numeric(5,2) NOT NULL DEFAULT 0 CHECK (markup_pct BETWEEN 0 AND 100),
    description text
);

CREATE TABLE employees (
    id            serial PRIMARY KEY,
    full_name     varchar(150) NOT NULL,
    role          varchar(20)  NOT NULL CHECK (role IN ('Администратор', 'Бухгалтер')),
    login         varchar(50)  NOT NULL,
    password_hash varchar(150) NOT NULL,
    is_active     boolean      NOT NULL DEFAULT TRUE,
    created_by    integer REFERENCES employees(id) ON DELETE SET NULL,
    created_at    timestamp    NOT NULL DEFAULT now()
);

CREATE TABLE carriers (
    id                serial PRIMARY KEY,
    name              varchar(150) NOT NULL UNIQUE,
    transport_type_id integer NOT NULL REFERENCES transport_types(id) ON DELETE RESTRICT,
    inn               varchar(12)  UNIQUE CHECK (inn ~ '^([0-9]{10}|[0-9]{12})$'),
    phone             varchar(20),
    email             varchar(100),
    login             varchar(50)  NOT NULL,
    password_hash     varchar(150) NOT NULL,
    is_deleted        boolean NOT NULL DEFAULT FALSE
);

CREATE TABLE passengers (
    id            serial PRIMARY KEY,
    login         varchar(50)  NOT NULL,
    password_hash varchar(150) NOT NULL,
    phone         varchar(20),
    email         varchar(100),
    registered_at timestamp NOT NULL DEFAULT now(),
    is_blocked    boolean NOT NULL DEFAULT FALSE,
    is_deleted    boolean NOT NULL DEFAULT FALSE
);

CREATE TABLE travelers (
    id            serial PRIMARY KEY,
    passenger_id  integer NOT NULL REFERENCES passengers(id) ON DELETE CASCADE,
    last_name     varchar(60) NOT NULL,
    first_name    varchar(60) NOT NULL,
    middle_name   varchar(60),
    full_name     varchar(182) GENERATED ALWAYS AS
                  (last_name || ' ' || first_name || COALESCE(' ' || middle_name, '')) STORED,
    birth_date    date NOT NULL CHECK (birth_date >= DATE '1900-01-01'),
    doc_type      varchar(30) NOT NULL
                  CHECK (doc_type IN ('Паспорт РФ', 'Свидетельство о рождении')),
    doc_number    varchar(20) NOT NULL,
    is_self       boolean NOT NULL DEFAULT FALSE,
    is_saved      boolean NOT NULL DEFAULT FALSE,
    CONSTRAINT chk_traveler_doc CHECK (
        (doc_type = 'Паспорт РФ' AND doc_number ~ '^[0-9]{10}$') OR
        (doc_type = 'Свидетельство о рождении' AND doc_number ~ '^[IVXLC]{1,6}-[А-ЯЁ]{2} [0-9]{6}$')),
    CONSTRAINT uq_traveler_doc UNIQUE (passenger_id, doc_type, doc_number)
);

CREATE TABLE vehicle_models (
    id                serial PRIMARY KEY,
    transport_type_id integer NOT NULL REFERENCES transport_types(id) ON DELETE RESTRICT,
    manufacturer      varchar(60) NOT NULL,
    model_name        varchar(80) NOT NULL,
    seats_total       integer NOT NULL CHECK (seats_total BETWEEN 1 AND 400),
    status            varchar(20) NOT NULL DEFAULT 'Одобрена'
                      CHECK (status IN ('Одобрена', 'На рассмотрении', 'Отклонена')),
    requested_by      integer REFERENCES carriers(id) ON DELETE SET NULL,
    reviewed_by       integer REFERENCES employees(id) ON DELETE SET NULL,
    review_comment    varchar(300),
    CONSTRAINT chk_model_text CHECK (
        manufacturer ~ '^[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9 ./-]*$' AND manufacturer ~ '[A-Za-zА-Яа-яЁё]' AND
        model_name   ~ '^[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9 ./-]*$' AND model_name   ~ '[A-Za-zА-Яа-яЁё]'),
    CONSTRAINT uq_model UNIQUE (transport_type_id, manufacturer, model_name)
);

CREATE TABLE vehicles (
    id          serial PRIMARY KEY,
    carrier_id  integer NOT NULL REFERENCES carriers(id) ON DELETE CASCADE,
    model_id    integer NOT NULL REFERENCES vehicle_models(id) ON DELETE RESTRICT,
    reg_number  varchar(20) NOT NULL UNIQUE
                CHECK (reg_number ~ '^[A-ZА-ЯЁ0-9][A-ZА-ЯЁ0-9 -]*$' AND reg_number ~ '[A-ZА-ЯЁ]')
);

CREATE TABLE vehicle_seats (
    vehicle_id  integer NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
    seat_number integer NOT NULL CHECK (seat_number > 0),
    class_id    integer NOT NULL REFERENCES seat_classes(id),
    PRIMARY KEY (vehicle_id, seat_number)
);

CREATE TABLE routes (
    id           serial PRIMARY KEY,
    from_city_id integer NOT NULL REFERENCES cities(id) ON DELETE RESTRICT,
    to_city_id   integer NOT NULL REFERENCES cities(id) ON DELETE RESTRICT,
    transport_type_id integer NOT NULL REFERENCES transport_types(id) ON DELETE RESTRICT,
    distance_km  integer NOT NULL CHECK (distance_km > 0),
    CONSTRAINT chk_route_cities CHECK (from_city_id <> to_city_id),
    CONSTRAINT uq_route UNIQUE (from_city_id, to_city_id, transport_type_id)
);

CREATE TABLE trips (
    id           serial PRIMARY KEY,
    trip_number  varchar(20) NOT NULL,
    route_id     integer NOT NULL REFERENCES routes(id)   ON DELETE RESTRICT,
    vehicle_id   integer NOT NULL REFERENCES vehicles(id) ON DELETE RESTRICT,
    departure_at timestamp NOT NULL,
    arrival_at   timestamp NOT NULL,
    is_cancelled boolean NOT NULL DEFAULT FALSE,
    CONSTRAINT chk_trip_time CHECK (arrival_at > departure_at)
);

CREATE TABLE trip_prices (
    trip_id    integer NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    class_id   integer NOT NULL REFERENCES seat_classes(id),
    base_price numeric(10,2) NOT NULL CHECK (base_price BETWEEN 100 AND 500000),
    markup_pct numeric(5,2)  NOT NULL CHECK (markup_pct BETWEEN 0 AND 100),
    PRIMARY KEY (trip_id, class_id)
);

CREATE TABLE bookings (
    id                       serial PRIMARY KEY,
    traveler_id              integer NOT NULL REFERENCES travelers(id) ON DELETE RESTRICT,
    trip_id                  integer NOT NULL REFERENCES trips(id)     ON DELETE RESTRICT,
    seat_number              integer NOT NULL CHECK (seat_number > 0),
    class_id                 integer NOT NULL REFERENCES seat_classes(id),
    status_id                integer NOT NULL REFERENCES booking_statuses(id),
    price_at_moment          numeric(10,2) NOT NULL CHECK (price_at_moment > 0),
    route_name_at_moment     varchar(250) NOT NULL,
    created_at               timestamp NOT NULL DEFAULT now(),
    cancelled_by_employee_id integer REFERENCES employees(id) ON DELETE SET NULL
);

CREATE TABLE payments (
    id          serial PRIMARY KEY,
    booking_id  integer NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
    amount      numeric(10,2) NOT NULL CHECK (amount > 0),
    method      varchar(20) NOT NULL CHECK (method IN ('Карта', 'СБП', 'Наличные')),
    paid_at     timestamp NOT NULL DEFAULT now(),
    refunded_at timestamp,
    CONSTRAINT chk_refund_time CHECK (refunded_at IS NULL OR refunded_at >= paid_at)
);

CREATE INDEX idx_trips_route_dep     ON trips (route_id, departure_at);
CREATE INDEX idx_trips_vehicle_dep   ON trips (vehicle_id, departure_at);
CREATE INDEX idx_bookings_traveler   ON bookings (traveler_id);
CREATE INDEX idx_bookings_trip       ON bookings (trip_id);
CREATE INDEX idx_travelers_passenger ON travelers (passenger_id);
CREATE INDEX idx_vehicles_carrier    ON vehicles (carrier_id);
CREATE INDEX idx_payments_paid_at    ON payments (paid_at);
CREATE INDEX idx_payments_refunded   ON payments (refunded_at) WHERE refunded_at IS NOT NULL;
CREATE INDEX idx_bookings_created    ON bookings (created_at);
CREATE INDEX idx_trips_departure     ON trips (departure_at);
CREATE UNIQUE INDEX uq_active_seat ON bookings (trip_id, seat_number)
    WHERE status_id IN (1, 2, 3);
CREATE UNIQUE INDEX uq_active_traveler ON bookings (trip_id, traveler_id)
    WHERE status_id IN (1, 2, 3);
CREATE UNIQUE INDEX uq_saved_self ON travelers (passenger_id)
    WHERE is_self AND is_saved;
CREATE UNIQUE INDEX uq_passengers_login ON passengers (lower(login));
CREATE UNIQUE INDEX uq_carriers_login ON carriers (lower(login));
CREATE UNIQUE INDEX uq_employees_login ON employees (lower(login));

CREATE OR REPLACE FUNCTION search_norm(p text) RETURNS text AS $$
    SELECT translate(lower(p), 'АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯЁё', 'абвгдежзийклмнопрстуфхцчшщъыьэюяее');
$$ LANGUAGE sql IMMUTABLE;

CREATE OR REPLACE FUNCTION fn_check_login() RETURNS trigger AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(hashtext(lower(NEW.login)));
    IF EXISTS (SELECT 1 FROM passengers WHERE lower(login) = lower(NEW.login)
                 AND (TG_TABLE_NAME <> 'passengers' OR id <> NEW.id))
       OR EXISTS (SELECT 1 FROM carriers WHERE lower(login) = lower(NEW.login)
                 AND (TG_TABLE_NAME <> 'carriers' OR id <> NEW.id))
       OR EXISTS (SELECT 1 FROM employees WHERE lower(login) = lower(NEW.login)
                 AND (TG_TABLE_NAME <> 'employees' OR id <> NEW.id)) THEN
        RAISE EXCEPTION 'Логин «%» уже занят', NEW.login;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_login_passengers BEFORE INSERT OR UPDATE OF login ON passengers
    FOR EACH ROW EXECUTE FUNCTION fn_check_login();
CREATE TRIGGER trg_login_carriers BEFORE INSERT OR UPDATE OF login ON carriers
    FOR EACH ROW EXECUTE FUNCTION fn_check_login();
CREATE TRIGGER trg_login_employees BEFORE INSERT OR UPDATE OF login ON employees
    FOR EACH ROW EXECUTE FUNCTION fn_check_login();

CREATE OR REPLACE FUNCTION trip_has_passengers(p_trip integer) RETURNS boolean AS $$
    SELECT EXISTS (SELECT 1 FROM bookings WHERE trip_id = p_trip AND status_id IN (1, 2));
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION vehicle_has_passengers(p_vehicle integer) RETURNS boolean AS $$
    SELECT EXISTS (SELECT 1 FROM trips t JOIN bookings b ON b.trip_id = t.id
                    WHERE t.vehicle_id = p_vehicle AND NOT t.is_cancelled AND t.departure_at > now()
                      AND b.status_id IN (1, 2));
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION fn_check_vehicle() RETURNS trigger AS $$
DECLARE
    v_model vehicle_models%ROWTYPE;
BEGIN
    IF TG_OP = 'UPDATE' AND (NEW.model_id <> OLD.model_id OR NEW.reg_number <> OLD.reg_number)
       AND vehicle_has_passengers(OLD.id) THEN
        RAISE EXCEPTION 'На рейсы этого транспорта оформлены билеты — изменить его нельзя. Сначала отмените эти рейсы';
    END IF;
    SELECT * INTO v_model FROM vehicle_models WHERE id = NEW.model_id;
    IF v_model.transport_type_id <> (SELECT transport_type_id FROM carriers WHERE id = NEW.carrier_id) THEN
        RAISE EXCEPTION 'Модель % не подходит для вашего вида перевозок. Выберите модель из списка', v_model.model_name;
    END IF;
    IF v_model.status = 'Отклонена' THEN
        RAISE EXCEPTION 'Администратор сервиса отклонил модель %. Выберите другую модель или обратитесь к администратору', v_model.model_name;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_vehicle
    BEFORE INSERT OR UPDATE ON vehicles
    FOR EACH ROW EXECUTE FUNCTION fn_check_vehicle();

CREATE OR REPLACE FUNCTION fn_check_vehicle_seat() RETURNS trigger AS $$
DECLARE
    v_total integer;
BEGIN
    IF TG_OP <> 'INSERT' AND vehicle_has_passengers(OLD.vehicle_id) THEN
        RAISE EXCEPTION 'На рейсы этого транспорта оформлены билеты — схему салона изменить нельзя. Сначала отмените эти рейсы';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    IF TG_OP = 'INSERT' AND vehicle_has_passengers(NEW.vehicle_id) THEN
        RAISE EXCEPTION 'На рейсы этого транспорта оформлены билеты — схему салона изменить нельзя. Сначала отмените эти рейсы';
    END IF;
    SELECT m.seats_total INTO v_total FROM vehicles v JOIN vehicle_models m ON m.id = v.model_id
     WHERE v.id = NEW.vehicle_id;
    IF NEW.seat_number > v_total THEN
        RAISE EXCEPTION 'Место % отсутствует: в модели % мест', NEW.seat_number, v_total;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_vehicle_seat
    BEFORE INSERT OR UPDATE OR DELETE ON vehicle_seats
    FOR EACH ROW EXECUTE FUNCTION fn_check_vehicle_seat();

CREATE OR REPLACE FUNCTION fn_check_trip() RETURNS trigger AS $$
DECLARE
    v_status  varchar(20);
    v_deleted boolean;
    v_other   varchar(20);
    v_type    integer;
    v_rtype   integer;
BEGIN
    IF TG_OP = 'UPDATE' AND (NEW.trip_number, NEW.route_id, NEW.vehicle_id, NEW.departure_at, NEW.arrival_at)
                IS DISTINCT FROM (OLD.trip_number, OLD.route_id, OLD.vehicle_id, OLD.departure_at, OLD.arrival_at) THEN
        IF OLD.is_cancelled THEN
            RAISE EXCEPTION 'Отменённый рейс изменить нельзя';
        END IF;
        IF OLD.departure_at <= now() THEN
            RAISE EXCEPTION 'Рейс уже отправился — изменить его нельзя';
        END IF;
        IF trip_has_passengers(OLD.id) THEN
            RAISE EXCEPTION 'На рейс оформлены билеты — изменить его нельзя, рейс можно только отменить';
        END IF;
    END IF;
    IF TG_OP = 'UPDATE' AND (NEW.trip_number, NEW.route_id, NEW.vehicle_id, NEW.departure_at, NEW.arrival_at)
                IS NOT DISTINCT FROM (OLD.trip_number, OLD.route_id, OLD.vehicle_id, OLD.departure_at, OLD.arrival_at) THEN
        RETURN NEW;
    END IF;
    SELECT m.status, c.is_deleted, c.transport_type_id INTO v_status, v_deleted, v_type
      FROM vehicles v JOIN vehicle_models m ON m.id = v.model_id JOIN carriers c ON c.id = v.carrier_id
     WHERE v.id = NEW.vehicle_id;
    IF v_deleted THEN
        RAISE EXCEPTION 'Учётная запись перевозчика отключена. Обратитесь к администратору сервиса';
    END IF;
    SELECT transport_type_id INTO v_rtype FROM routes WHERE id = NEW.route_id;
    IF v_rtype IS DISTINCT FROM v_type THEN
        RAISE EXCEPTION 'Это направление предназначено для другого вида транспорта. Выберите направление из списка';
    END IF;
    IF v_status <> 'Одобрена' THEN
        RAISE EXCEPTION 'Этот транспорт ещё проверяется администратором сервиса. Рейсы на нём можно будет создавать после проверки';
    END IF;
    IF NEW.arrival_at <= NEW.departure_at THEN
        RAISE EXCEPTION 'Время прибытия должно быть позже времени отправления';
    END IF;
    IF NEW.arrival_at - NEW.departure_at > interval '7 days' THEN
        RAISE EXCEPTION 'Длительность рейса не может превышать 7 суток';
    END IF;
    IF TG_OP = 'INSERT' OR NEW.departure_at IS DISTINCT FROM OLD.departure_at
       OR NEW.arrival_at IS DISTINCT FROM OLD.arrival_at OR NEW.vehicle_id IS DISTINCT FROM OLD.vehicle_id THEN
        IF NEW.departure_at < now() THEN
            RAISE EXCEPTION 'Дата отправления не может быть в прошлом';
        END IF;
        SELECT trip_number INTO v_other FROM trips
         WHERE vehicle_id = NEW.vehicle_id AND id <> COALESCE(NEW.id, 0) AND NOT is_cancelled
           AND departure_at < NEW.arrival_at + interval '1 hour'
           AND arrival_at + interval '1 hour' > NEW.departure_at
         LIMIT 1;
        IF v_other IS NOT NULL THEN
            RAISE EXCEPTION 'В это время транспорт уже выполняет рейс %. Выберите другое время или другой транспорт (между рейсами нужен перерыв не меньше часа)', v_other;
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_trip
    BEFORE INSERT OR UPDATE ON trips
    FOR EACH ROW EXECUTE FUNCTION fn_check_trip();

CREATE OR REPLACE FUNCTION fn_check_trip_price() RETURNS trigger AS $$
DECLARE
    v_bad varchar(30);
BEGIN
    IF trip_has_passengers(CASE WHEN TG_OP = 'DELETE' THEN OLD.trip_id ELSE NEW.trip_id END) THEN
        RAISE EXCEPTION 'На рейс оформлены билеты — цены изменить нельзя, рейс можно только отменить';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM trips t JOIN vehicle_seats s ON s.vehicle_id = t.vehicle_id
                    WHERE t.id = NEW.trip_id AND s.class_id = NEW.class_id) THEN
        RAISE EXCEPTION 'В салоне транспорта нет мест класса «%»',
            (SELECT name FROM seat_classes WHERE id = NEW.class_id);
    END IF;
    IF TG_OP = 'INSERT' THEN
        NEW.markup_pct := (SELECT markup_pct FROM seat_classes WHERE id = NEW.class_id);
    END IF;
    SELECT c.name INTO v_bad FROM trip_prices p JOIN seat_classes c ON c.id = p.class_id
     WHERE p.trip_id = NEW.trip_id AND p.class_id <> NEW.class_id
       AND ((p.class_id < NEW.class_id AND p.base_price > NEW.base_price)
         OR (p.class_id > NEW.class_id AND p.base_price < NEW.base_price))
     LIMIT 1;
    IF v_bad IS NOT NULL THEN
        RAISE EXCEPTION 'Цены указаны неверно: более высокий класс не может стоить дешевле, чем «%»', v_bad;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_trip_price
    BEFORE INSERT OR UPDATE OR DELETE ON trip_prices
    FOR EACH ROW EXECUTE FUNCTION fn_check_trip_price();

CREATE OR REPLACE FUNCTION fn_check_traveler() RETURNS trigger AS $$
BEGIN
    IF NEW.birth_date > current_date THEN
        RAISE EXCEPTION 'Дата рождения не может быть в будущем';
    END IF;
    IF NEW.doc_type = 'Паспорт РФ' AND NEW.doc_number !~ '^[0-9]{10}$' THEN
        RAISE EXCEPTION 'Серия и номер паспорта должны содержать ровно 10 цифр';
    END IF;
    IF NEW.doc_type = 'Свидетельство о рождении'
       AND NEW.doc_number !~ '^[IVXLC]{1,6}-[А-ЯЁ]{2} [0-9]{6}$' THEN
        RAISE EXCEPTION 'Номер свидетельства о рождении указывается в формате IV-АР 123456';
    END IF;
    IF NEW.doc_type = 'Паспорт РФ' AND age(current_date, NEW.birth_date) < interval '14 years' THEN
        RAISE EXCEPTION 'Паспорт РФ выдаётся с 14 лет: для ребёнка укажите свидетельство о рождении';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_traveler
    BEFORE INSERT OR UPDATE ON travelers
    FOR EACH ROW EXECUTE FUNCTION fn_check_traveler();

CREATE OR REPLACE FUNCTION fn_check_booking() RETURNS trigger AS $$
DECLARE
    v_trip   trips%ROWTYPE;
    v_trav   travelers%ROWTYPE;
    v_class  integer;
    v_price  numeric(10,2);
    v_route  varchar(250);
BEGIN
    SELECT * INTO v_trip FROM trips WHERE id = NEW.trip_id;
    IF TG_OP = 'INSERT' OR NEW.trip_id IS DISTINCT FROM OLD.trip_id
       OR NEW.seat_number IS DISTINCT FROM OLD.seat_number THEN
        IF v_trip.is_cancelled THEN
            RAISE EXCEPTION 'Рейс % отменён перевозчиком — билеты на него не продаются', v_trip.trip_number;
        END IF;
        SELECT class_id INTO v_class FROM vehicle_seats
         WHERE vehicle_id = v_trip.vehicle_id AND seat_number = NEW.seat_number;
        IF v_class IS NULL THEN
            RAISE EXCEPTION 'Места % нет в этом транспорте. Выберите место на схеме', NEW.seat_number;
        END IF;
        NEW.class_id := v_class;
    END IF;
    IF TG_OP = 'INSERT' OR NEW.traveler_id IS DISTINCT FROM OLD.traveler_id THEN
        SELECT * INTO v_trav FROM travelers WHERE id = NEW.traveler_id;
        IF age(current_date, v_trav.birth_date) < interval '14 years'
           AND age(v_trip.departure_at::date, v_trav.birth_date) >= interval '14 years' THEN
            RAISE EXCEPTION 'Пассажиру % к дате поездки исполнится 14 лет: ехать можно только по паспорту РФ, а его выдают после 14 лет. Оформите билет, когда паспорт будет получен',
                v_trav.full_name;
        END IF;
        IF v_trav.doc_type = 'Свидетельство о рождении'
           AND age(v_trip.departure_at::date, v_trav.birth_date) >= interval '14 years' THEN
            RAISE EXCEPTION 'Пассажиру % на дату поездки исполнится 14 лет: билет оформляется по паспорту',
                v_trav.full_name;
        END IF;
        IF v_trav.doc_type = 'Паспорт РФ'
           AND age(v_trip.departure_at::date, v_trav.birth_date) < interval '14 years' THEN
            RAISE EXCEPTION 'Пассажиру % нет 14 лет: билет оформляется по свидетельству о рождении',
                v_trav.full_name;
        END IF;
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF v_trip.departure_at < now() AND NEW.status_id IN (1, 2) THEN
            RAISE EXCEPTION 'Этот рейс уже отправился — билеты на него не продаются';
        END IF;
        v_price := class_price(NEW.trip_id, NEW.class_id);
        IF v_price IS NULL THEN
            RAISE EXCEPTION 'Билеты этого класса сейчас не продаются. Выберите место другого класса';
        END IF;
        NEW.price_at_moment := v_price;
        SELECT cf.name || ' — ' || ct.name INTO v_route
          FROM routes r JOIN cities cf ON cf.id = r.from_city_id
                        JOIN cities ct ON ct.id = r.to_city_id
         WHERE r.id = v_trip.route_id;
        NEW.route_name_at_moment := v_route;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_check_payment() RETURNS trigger AS $$
DECLARE
    v_price  numeric(10,2);
    v_status integer;
BEGIN
    SELECT price_at_moment, status_id INTO v_price, v_status
      FROM bookings WHERE id = NEW.booking_id;
    IF TG_OP = 'INSERT' AND v_status <> 1 THEN
        RAISE EXCEPTION 'Этот билет уже оплачен или отменён';
    END IF;
    IF NEW.amount <> v_price THEN
        RAISE EXCEPTION 'Сумма оплаты (%) не совпадает со стоимостью билета (%)',
            NEW.amount, v_price;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_payment
    BEFORE INSERT OR UPDATE ON payments
    FOR EACH ROW EXECUTE FUNCTION fn_check_payment();

CREATE OR REPLACE FUNCTION fn_after_payment() RETURNS trigger AS $$
BEGIN
    UPDATE bookings SET status_id = 2 WHERE id = NEW.booking_id AND status_id = 1;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_after_payment
    AFTER INSERT ON payments
    FOR EACH ROW EXECUTE FUNCTION fn_after_payment();

CREATE OR REPLACE FUNCTION fn_trip_cancelled() RETURNS trigger AS $$
BEGIN
    IF NEW.is_cancelled AND NOT OLD.is_cancelled THEN
        UPDATE payments p SET refunded_at = now()
          FROM bookings b
         WHERE p.booking_id = b.id AND b.trip_id = NEW.id AND b.status_id = 2;
        UPDATE bookings SET status_id = CASE WHEN status_id = 2 THEN 5 ELSE 4 END
         WHERE trip_id = NEW.id AND status_id IN (1, 2);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_trip_cancelled
    AFTER UPDATE OF is_cancelled ON trips
    FOR EACH ROW EXECUTE FUNCTION fn_trip_cancelled();

CREATE OR REPLACE FUNCTION fn_check_model() RETURNS trigger AS $$
BEGIN
    IF (NEW.manufacturer, NEW.model_name, NEW.seats_total, NEW.transport_type_id)
       IS DISTINCT FROM (OLD.manufacturer, OLD.model_name, OLD.seats_total, OLD.transport_type_id)
       AND EXISTS (SELECT 1 FROM vehicles v WHERE v.model_id = NEW.id AND vehicle_has_passengers(v.id)) THEN
        RAISE EXCEPTION 'На рейсы транспорта модели % оформлены билеты — изменить модель нельзя', OLD.model_name;
    END IF;
    IF NEW.seats_total <> OLD.seats_total AND EXISTS (
           SELECT 1 FROM trips t JOIN vehicles v ON v.id = t.vehicle_id WHERE v.model_id = NEW.id) THEN
        RAISE EXCEPTION 'По транспорту модели % уже есть рейсы — вместимость изменить нельзя', NEW.model_name;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_model
    BEFORE UPDATE ON vehicle_models
    FOR EACH ROW EXECUTE FUNCTION fn_check_model();

CREATE OR REPLACE FUNCTION fn_check_route() RETURNS trigger AS $$
BEGIN
    IF (NEW.from_city_id, NEW.to_city_id, NEW.transport_type_id)
           IS DISTINCT FROM (OLD.from_city_id, OLD.to_city_id, OLD.transport_type_id)
       AND EXISTS (SELECT 1 FROM trips WHERE route_id = OLD.id) THEN
        RAISE EXCEPTION 'По маршруту уже были рейсы — города и вид транспорта изменить нельзя. Создайте новый маршрут';
    END IF;
    IF EXISTS (SELECT 1 FROM trips WHERE route_id = OLD.id AND NOT is_cancelled AND departure_at > now()) THEN
        RAISE EXCEPTION 'По маршруту есть предстоящие рейсы — изменить его нельзя';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_route
    BEFORE UPDATE OF from_city_id, to_city_id, transport_type_id, distance_km ON routes
    FOR EACH ROW EXECUTE FUNCTION fn_check_route();

CREATE OR REPLACE FUNCTION class_price(p_trip integer, p_class integer) RETURNS numeric AS $$
    SELECT round(base_price * (1 + markup_pct / 100), 2)
      FROM trip_prices WHERE trip_id = p_trip AND class_id = p_class;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION free_seats(p_trip integer, p_class integer DEFAULT NULL) RETURNS integer AS $$
    SELECT count(*)::int
      FROM trips t JOIN vehicle_seats s ON s.vehicle_id = t.vehicle_id
      JOIN trip_prices tp ON tp.trip_id = t.id AND tp.class_id = s.class_id
     WHERE t.id = p_trip AND (p_class IS NULL OR s.class_id = p_class)
       AND NOT EXISTS (SELECT 1 FROM bookings b WHERE b.trip_id = t.id
                         AND b.seat_number = s.seat_number AND b.status_id IN (1, 2, 3));
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION calc_trip_price(p_trip integer, p_class integer, p_count integer DEFAULT 1)
RETURNS numeric AS $$
    SELECT class_price(p_trip, p_class) * p_count;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION search_trips(p_from integer, p_to integer, p_date date,
                                        p_type integer DEFAULT NULL)
RETURNS TABLE (trip_id integer, trip_number varchar, carrier varchar,
               transport varchar, departure_at timestamp, arrival_at timestamp,
               duration interval, min_price numeric, free integer) AS $$
    SELECT t.id, t.trip_number, c.name, tt.name, t.departure_at, t.arrival_at,
           t.arrival_at - t.departure_at,
           (SELECT min(class_price(t.id, p.class_id)) FROM trip_prices p
             WHERE p.trip_id = t.id AND free_seats(t.id, p.class_id) > 0),
           free_seats(t.id)
      FROM trips t
      JOIN routes r          ON r.id = t.route_id
      JOIN vehicles v        ON v.id = t.vehicle_id
      JOIN carriers c        ON c.id = v.carrier_id
      JOIN transport_types tt ON tt.id = c.transport_type_id
     WHERE r.from_city_id = p_from AND r.to_city_id = p_to
       AND t.departure_at >= p_date AND t.departure_at < p_date + 1
       AND t.departure_at > now()
       AND NOT t.is_cancelled
       AND (p_type IS NULL OR c.transport_type_id = p_type)
       AND free_seats(t.id) > 0
     ORDER BY 8, t.departure_at;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION price_calendar(p_from integer, p_to integer,
                                          p_date date, p_days integer DEFAULT 3,
                                          p_type integer DEFAULT NULL)
RETURNS TABLE (day date, min_price numeric, trips_count bigint) AS $$
    SELECT d::date, min(x.price), count(DISTINCT x.trip_id)
      FROM generate_series(p_date - p_days, p_date + p_days, interval '1 day') d
      LEFT JOIN LATERAL (
            SELECT t.id AS trip_id, class_price(t.id, p.class_id) AS price
              FROM routes r
              JOIN trips t       ON t.route_id = r.id
              JOIN trip_prices p ON p.trip_id = t.id
             WHERE r.from_city_id = p_from AND r.to_city_id = p_to
               AND (p_type IS NULL OR r.transport_type_id = p_type)
               AND t.departure_at >= d AND t.departure_at < d + interval '1 day'
               AND t.departure_at > now() AND NOT t.is_cancelled
               AND free_seats(t.id, p.class_id) > 0) x ON TRUE
     GROUP BY d
     ORDER BY d;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION search_with_transfer(p_from integer, p_to integer, p_date date,
                                                p_count integer DEFAULT 1)
RETURNS TABLE (first_trip integer, transfer_city varchar, second_trip integer,
               departure_at timestamp, arrival_at timestamp,
               total_time interval, total_price numeric) AS $$
    SELECT * FROM (
        SELECT t1.id, cm.name, t2.id, t1.departure_at, t2.arrival_at,
               t2.arrival_at - t1.departure_at,
               (SELECT min(class_price(t1.id, class_id)) FROM trip_prices
                 WHERE trip_id = t1.id AND free_seats(t1.id, class_id) >= p_count)
             + (SELECT min(class_price(t2.id, class_id)) FROM trip_prices
                 WHERE trip_id = t2.id AND free_seats(t2.id, class_id) >= p_count) AS price
          FROM trips t1
          JOIN routes r1 ON r1.id = t1.route_id
          JOIN routes r2 ON r2.from_city_id = r1.to_city_id
          JOIN trips  t2 ON t2.route_id = r2.id
          JOIN cities cm ON cm.id = r1.to_city_id
         WHERE r1.from_city_id = p_from AND r2.to_city_id = p_to
           AND t1.departure_at >= p_date AND t1.departure_at < p_date + 1
           AND t1.departure_at > now()
           AND t2.departure_at BETWEEN t1.arrival_at + interval '1 hour'
                                   AND t1.arrival_at + interval '12 hours'
           AND NOT t1.is_cancelled AND NOT t2.is_cancelled
    ) x
     WHERE x.price IS NOT NULL
     ORDER BY 7, 6;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION money_flow(p_from date, p_to date)
RETURNS TABLE (booking_id integer, sign integer, amount numeric, carrier_part numeric,
               service_part numeric, moved_at timestamp) AS $$
    SELECT m.booking_id, m.sign, m.sign * m.amount, m.sign * tp.base_price,
           m.sign * (m.amount - tp.base_price), m.moved_at
      FROM (SELECT p.booking_id, 1 AS sign, p.amount, p.paid_at AS moved_at FROM payments p
             WHERE p.paid_at >= p_from AND p.paid_at < p_to + 1
            UNION ALL
            SELECT p.booking_id, -1, p.amount, p.refunded_at FROM payments p
             WHERE p.refunded_at >= p_from AND p.refunded_at < p_to + 1) m
      JOIN bookings b     ON b.id = m.booking_id
      JOIN trip_prices tp ON tp.trip_id = b.trip_id AND tp.class_id = b.class_id;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION report_income(p_from date, p_to date)
RETURNS TABLE (transport varchar, tickets bigint, refunds bigint, income numeric,
               carrier_share numeric, service_share numeric) AS $$
    SELECT tt.name, count(*) FILTER (WHERE f.sign = 1), count(*) FILTER (WHERE f.sign = -1),
           sum(f.amount), sum(f.carrier_part), sum(f.service_part)
      FROM money_flow(p_from, p_to) f
      JOIN bookings b  ON b.id = f.booking_id
      JOIN trips t     ON t.id = b.trip_id
      JOIN vehicles v  ON v.id = t.vehicle_id
      JOIN carriers c  ON c.id = v.carrier_id
      JOIN transport_types tt ON tt.id = c.transport_type_id
     GROUP BY tt.name
     ORDER BY 4 DESC;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION report_popular_routes(p_from date, p_to date)
RETURNS TABLE (route varchar, bookings bigint, avg_price numeric) AS $$
    SELECT (cf.name || ' — ' || ct.name)::varchar, count(b.id),
           round(avg(b.price_at_moment), 2)
      FROM bookings b
      JOIN trips t   ON t.id = b.trip_id
      JOIN routes r  ON r.id = t.route_id
      JOIN cities cf ON cf.id = r.from_city_id
      JOIN cities ct ON ct.id = r.to_city_id
     WHERE b.created_at >= p_from AND b.created_at < p_to + 1 AND b.status_id IN (1, 2, 3)
     GROUP BY cf.name, ct.name
     ORDER BY 2 DESC, 1;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION report_trip_load(p_from date, p_to date)
RETURNS TABLE (trip_number varchar, carrier varchar, departure_at timestamp,
               seats integer, sold bigint, load_pct numeric) AS $$
    SELECT t.trip_number, c.name, t.departure_at, m.seats_total, count(b.id),
           round(100.0 * count(b.id) / m.seats_total, 1)
      FROM trips t
      JOIN vehicles v  ON v.id = t.vehicle_id
      JOIN vehicle_models m ON m.id = v.model_id
      JOIN carriers c  ON c.id = v.carrier_id
      LEFT JOIN bookings b ON b.trip_id = t.id AND b.status_id IN (1, 2, 3)
     WHERE t.departure_at >= p_from AND t.departure_at < p_to + 1 AND NOT t.is_cancelled
     GROUP BY t.id, c.name, m.seats_total
     ORDER BY 6 DESC, 3;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION report_carrier_income(p_from date, p_to date)
RETURNS TABLE (carrier varchar, transport varchar, tickets bigint, refunds bigint, income numeric,
               carrier_share numeric, service_share numeric) AS $$
    SELECT c.name, tt.name, count(*) FILTER (WHERE f.sign = 1), count(*) FILTER (WHERE f.sign = -1),
           sum(f.amount), sum(f.carrier_part), sum(f.service_part)
      FROM money_flow(p_from, p_to) f
      JOIN bookings b  ON b.id = f.booking_id
      JOIN trips t     ON t.id = b.trip_id
      JOIN vehicles v  ON v.id = t.vehicle_id
      JOIN carriers c  ON c.id = v.carrier_id
      JOIN transport_types tt ON tt.id = c.transport_type_id
     GROUP BY c.name, tt.name
     ORDER BY 6 DESC;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION report_daily(p_from date, p_to date)
RETURNS TABLE (day date, payments bigint, paid numeric, refunds bigint,
               refunded numeric, net numeric) AS $$
    WITH pay AS (SELECT paid_at::date AS d, count(*) AS n, sum(amount) AS s
                   FROM payments WHERE paid_at >= p_from AND paid_at < p_to + 1 GROUP BY 1),
         ref AS (SELECT refunded_at::date AS d, count(*) AS n, sum(amount) AS s
                   FROM payments WHERE refunded_at >= p_from AND refunded_at < p_to + 1 GROUP BY 1)
    SELECT g::date, COALESCE(pay.n, 0), COALESCE(pay.s, 0), COALESCE(ref.n, 0), COALESCE(ref.s, 0),
           COALESCE(pay.s, 0) - COALESCE(ref.s, 0)
      FROM generate_series(p_from, p_to, interval '1 day') g
      LEFT JOIN pay ON pay.d = g::date
      LEFT JOIN ref ON ref.d = g::date
     ORDER BY 1;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION report_refunds(p_from date, p_to date)
RETURNS TABLE (booking_id integer, refunded_at timestamp, paid_at timestamp, traveler varchar,
               route varchar, trip_number varchar, amount numeric, method varchar, reason varchar) AS $$
    SELECT b.id, p.refunded_at, p.paid_at, tr.full_name, b.route_name_at_moment, t.trip_number,
           p.amount, p.method,
           (CASE WHEN t.is_cancelled THEN 'Отмена рейса перевозчиком'
                 WHEN b.cancelled_by_employee_id IS NOT NULL THEN 'Отмена администратором'
                 ELSE 'Отказ пассажира' END)::varchar
      FROM payments p
      JOIN bookings b   ON b.id = p.booking_id
      JOIN travelers tr ON tr.id = b.traveler_id
      JOIN trips t      ON t.id = b.trip_id
     WHERE p.refunded_at >= p_from AND p.refunded_at < p_to + 1
     ORDER BY p.refunded_at DESC;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION report_expected(p_from date, p_to date)
RETURNS TABLE (carrier varchar, transport varchar, trips bigint, paid_tickets bigint, paid_amount numeric,
               carrier_share numeric, booked_tickets bigint, booked_amount numeric) AS $$
    SELECT c.name, tt.name, count(DISTINCT t.id),
           count(b.id) FILTER (WHERE b.status_id IN (2, 3)),
           COALESCE(sum(b.price_at_moment) FILTER (WHERE b.status_id IN (2, 3)), 0),
           COALESCE(sum(tp.base_price) FILTER (WHERE b.status_id IN (2, 3)), 0),
           count(b.id) FILTER (WHERE b.status_id = 1),
           COALESCE(sum(b.price_at_moment) FILTER (WHERE b.status_id = 1), 0)
      FROM trips t
      JOIN vehicles v  ON v.id = t.vehicle_id
      JOIN carriers c  ON c.id = v.carrier_id
      JOIN transport_types tt ON tt.id = c.transport_type_id
      LEFT JOIN bookings b ON b.trip_id = t.id AND b.status_id IN (1, 2, 3)
      LEFT JOIN trip_prices tp ON tp.trip_id = b.trip_id AND tp.class_id = b.class_id
     WHERE t.departure_at >= p_from AND t.departure_at < p_to + 1
       AND t.departure_at > now() AND NOT t.is_cancelled
     GROUP BY c.name, tt.name
     ORDER BY 5 DESC, 8 DESC, 1;
$$ LANGUAGE sql STABLE;

CREATE TRIGGER trg_check_booking
    BEFORE INSERT OR UPDATE ON bookings
    FOR EACH ROW EXECUTE FUNCTION fn_check_booking();

CREATE OR REPLACE FUNCTION transport_type_summary()
RETURNS TABLE (transport varchar, carriers bigint, vehicles bigint, routes bigint, upcoming_trips bigint) AS $$
    SELECT tt.name,
           (SELECT count(*) FROM carriers c WHERE c.transport_type_id = tt.id AND NOT c.is_deleted),
           (SELECT count(*) FROM vehicles v JOIN carriers c ON c.id = v.carrier_id
             WHERE c.transport_type_id = tt.id),
           (SELECT count(*) FROM routes r WHERE r.transport_type_id = tt.id),
           (SELECT count(*) FROM trips t JOIN routes r ON r.id = t.route_id
             WHERE r.transport_type_id = tt.id AND NOT t.is_cancelled AND t.departure_at > now())
      FROM transport_types tt
     ORDER BY tt.id;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION city_search(p_text varchar, p_limit integer DEFAULT 10)
RETURNS TABLE (city_id integer, name varchar, region varchar) AS $$
    SELECT id, c.name, c.region FROM cities c
     WHERE c.name ILIKE replace(replace(replace(p_text, '\', '\\'), '%', '\%'), '_', '\_') || '%'
     ORDER BY c.name
     LIMIT GREATEST(1, LEAST(p_limit, 100));
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION city_destinations(p_from integer, p_type integer DEFAULT NULL)
RETURNS TABLE (city_id integer, name varchar, region varchar, route_id integer, distance_km integer) AS $$
    SELECT c.id, c.name, c.region, r.id, r.distance_km
      FROM routes r JOIN cities c ON c.id = r.to_city_id
     WHERE r.from_city_id = p_from AND (p_type IS NULL OR r.transport_type_id = p_type)
     ORDER BY c.name;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION booking_status_summary(p_from date, p_to date)
RETURNS TABLE (status varchar, bookings bigint, amount numeric) AS $$
    SELECT bs.name, COALESCE(x.n, 0), COALESCE(x.s, 0)
      FROM booking_statuses bs
      LEFT JOIN (SELECT status_id, count(*) AS n, sum(price_at_moment) AS s
                   FROM bookings WHERE created_at >= p_from AND created_at < p_to + 1
                  GROUP BY status_id) x ON x.status_id = bs.id
     ORDER BY bs.id;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION bookings_by_status(p_status integer, p_from date, p_to date)
RETURNS TABLE (booking_id integer, created_at timestamp, traveler varchar, route varchar,
               trip_number varchar, price numeric) AS $$
    SELECT b.id, b.created_at, tr.full_name, b.route_name_at_moment, t.trip_number, b.price_at_moment
      FROM bookings b JOIN travelers tr ON tr.id = b.traveler_id JOIN trips t ON t.id = b.trip_id
     WHERE b.status_id = p_status AND b.created_at::date BETWEEN p_from AND p_to
     ORDER BY b.created_at DESC;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION set_class_markup(p_class integer, p_markup numeric)
RETURNS numeric AS $$
DECLARE
    v_old numeric;
BEGIN
    IF p_markup IS NULL OR p_markup < 0 OR p_markup > 100 THEN
        RAISE EXCEPTION 'Наценка должна быть от 0 до 100 %%';
    END IF;
    SELECT markup_pct INTO v_old FROM seat_classes WHERE id = p_class FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Класс мест не найден';
    END IF;
    UPDATE seat_classes SET markup_pct = round(p_markup, 2) WHERE id = p_class;
    RETURN v_old;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION report_class_sales(p_from date, p_to date)
RETURNS TABLE (seat_class varchar, tickets bigint, refunds bigint, income numeric,
               service_share numeric) AS $$
    SELECT sc.name, COALESCE(x.n, 0), COALESCE(x.r, 0), COALESCE(x.income, 0), COALESCE(x.service, 0)
      FROM seat_classes sc
      LEFT JOIN (SELECT b.class_id, count(*) FILTER (WHERE f.sign = 1) AS n,
                        count(*) FILTER (WHERE f.sign = -1) AS r,
                        sum(f.amount) AS income, sum(f.service_part) AS service
                   FROM money_flow(p_from, p_to) f
                   JOIN bookings b ON b.id = f.booking_id
                  GROUP BY b.class_id) x ON x.class_id = sc.id
     ORDER BY sc.id;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION employee_by_login(p_login varchar)
RETURNS TABLE (employee_id integer, full_name varchar, role varchar, is_active boolean,
               password_hash varchar) AS $$
    SELECT id, e.full_name, e.role, e.is_active, e.password_hash FROM employees e
     WHERE lower(e.login) = lower(p_login);
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION employees_by_role(p_role varchar DEFAULT NULL)
RETURNS TABLE (employee_id integer, full_name varchar, role varchar, login varchar, is_active boolean,
               created_at timestamp, reviewed_models bigint, cancelled_bookings bigint) AS $$
    SELECT e.id, e.full_name, e.role, e.login, e.is_active, e.created_at,
           (SELECT count(*) FROM vehicle_models m WHERE m.reviewed_by = e.id),
           (SELECT count(*) FROM bookings b WHERE b.cancelled_by_employee_id = e.id)
      FROM employees e
     WHERE p_role IS NULL OR e.role = p_role
     ORDER BY e.role, e.full_name;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION carrier_summary(p_carrier integer)
RETURNS TABLE (trips_month bigint, sold bigint, revenue numeric, upcoming bigint) AS $$
    SELECT count(DISTINCT t.id) FILTER (WHERE date_trunc('month', t.departure_at) = date_trunc('month', now())
                                          AND NOT t.is_cancelled),
           count(b.id) FILTER (WHERE b.status_id IN (1, 2, 3)),
           COALESCE(sum(tp.base_price) FILTER (WHERE b.status_id IN (2, 3)), 0),
           count(DISTINCT t.id) FILTER (WHERE t.departure_at > now() AND NOT t.is_cancelled)
      FROM trips t JOIN vehicles v ON v.id = t.vehicle_id
      LEFT JOIN bookings b ON b.trip_id = t.id
      LEFT JOIN trip_prices tp ON tp.trip_id = b.trip_id AND tp.class_id = b.class_id
     WHERE v.carrier_id = p_carrier;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION passenger_bookings(p_passenger integer, p_upcoming boolean DEFAULT TRUE)
RETURNS TABLE (booking_id integer, traveler varchar, route varchar, trip_number varchar,
               departure_at timestamp, seat_number integer, seat_class varchar, status varchar, price numeric) AS $$
    SELECT b.id, tr.full_name, b.route_name_at_moment, t.trip_number, t.departure_at, b.seat_number,
           sc.name, bs.name, b.price_at_moment
      FROM bookings b
      JOIN travelers tr ON tr.id = b.traveler_id
      JOIN trips t ON t.id = b.trip_id
      JOIN seat_classes sc ON sc.id = b.class_id
      JOIN booking_statuses bs ON bs.id = b.status_id
     WHERE tr.passenger_id = p_passenger
       AND (NOT p_upcoming OR (t.departure_at > now() AND b.status_id IN (1, 2)))
     ORDER BY t.departure_at DESC, b.seat_number;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION passenger_summary(p_passenger integer)
RETURNS TABLE (tickets bigint, trips_done bigint, spent numeric, saved_travelers bigint) AS $$
    SELECT (SELECT count(*) FROM bookings b JOIN travelers tr ON tr.id = b.traveler_id
             WHERE tr.passenger_id = p_passenger AND b.status_id IN (1, 2, 3)),
           (SELECT count(*) FROM bookings b JOIN travelers tr ON tr.id = b.traveler_id
             WHERE tr.passenger_id = p_passenger AND b.status_id = 3),
           (SELECT COALESCE(sum(p.amount), 0) FROM payments p JOIN bookings b ON b.id = p.booking_id
              JOIN travelers tr ON tr.id = b.traveler_id
             WHERE tr.passenger_id = p_passenger AND p.refunded_at IS NULL),
           (SELECT count(*) FROM travelers WHERE passenger_id = p_passenger AND is_saved);
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION traveler_age(p_traveler integer, p_date date DEFAULT CURRENT_DATE)
RETURNS integer AS $$
    SELECT date_part('year', age(p_date, birth_date))::int FROM travelers WHERE id = p_traveler;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION saved_travelers(p_passenger integer)
RETURNS TABLE (id integer, last_name varchar, first_name varchar, middle_name varchar, full_name varchar,
               birth_date date, doc_type varchar, doc_number varchar, is_self boolean) AS $$
    SELECT t.id, t.last_name, t.first_name, t.middle_name, t.full_name, t.birth_date, t.doc_type,
           t.doc_number, t.is_self
      FROM travelers t
     WHERE t.passenger_id = p_passenger AND t.is_saved
     ORDER BY t.is_self DESC, t.full_name;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION models_for_review()
RETURNS TABLE (model_id integer, transport varchar, manufacturer varchar, model_name varchar,
               seats_total integer, carrier varchar) AS $$
    SELECT m.id, tt.name, m.manufacturer, m.model_name, m.seats_total, c.name
      FROM vehicle_models m
      JOIN transport_types tt ON tt.id = m.transport_type_id
      LEFT JOIN carriers c ON c.id = m.requested_by
     WHERE m.status = 'На рассмотрении'
     ORDER BY m.id;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION model_usage(p_model integer)
RETURNS TABLE (vehicles bigint, upcoming_trips bigint) AS $$
    SELECT (SELECT count(*) FROM vehicles WHERE model_id = p_model),
           (SELECT count(*) FROM trips t JOIN vehicles v ON v.id = t.vehicle_id
             WHERE v.model_id = p_model AND NOT t.is_cancelled AND t.departure_at > now());
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION vehicle_schedule(p_vehicle integer, p_from date, p_to date)
RETURNS TABLE (trip_id integer, trip_number varchar, route varchar, departure_at timestamp,
               arrival_at timestamp, is_cancelled boolean, sold bigint) AS $$
    SELECT t.id, t.trip_number, (cf.name || ' — ' || ct.name)::varchar, t.departure_at, t.arrival_at,
           t.is_cancelled,
           (SELECT count(*) FROM bookings b WHERE b.trip_id = t.id AND b.status_id IN (1, 2, 3))
      FROM trips t JOIN routes r ON r.id = t.route_id
      JOIN cities cf ON cf.id = r.from_city_id JOIN cities ct ON ct.id = r.to_city_id
     WHERE t.vehicle_id = p_vehicle AND t.departure_at::date BETWEEN p_from AND p_to
     ORDER BY t.departure_at;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION vehicle_class_counts(p_vehicle integer)
RETURNS TABLE (class_id integer, seat_class varchar, seats bigint) AS $$
    SELECT sc.id, sc.name, count(*)
      FROM vehicle_seats s JOIN seat_classes sc ON sc.id = s.class_id
     WHERE s.vehicle_id = p_vehicle
     GROUP BY sc.id, sc.name
     ORDER BY sc.id;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION trip_seat_map(p_trip integer)
RETURNS TABLE (seat_number integer, class_id integer, taken boolean) AS $$
    SELECT s.seat_number, s.class_id,
           EXISTS (SELECT 1 FROM bookings b WHERE b.trip_id = t.id AND b.seat_number = s.seat_number
                     AND b.status_id IN (1, 2, 3))
           OR NOT EXISTS (SELECT 1 FROM trip_prices p WHERE p.trip_id = t.id AND p.class_id = s.class_id)
      FROM trips t JOIN vehicle_seats s ON s.vehicle_id = t.vehicle_id
     WHERE t.id = p_trip
     ORDER BY s.seat_number;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION routes_for_carrier(p_carrier integer)
RETURNS TABLE (route_id integer, from_city_id integer, to_city_id integer, name varchar, distance_km integer) AS $$
    SELECT r.id, r.from_city_id, r.to_city_id, (cf.name || ' — ' || ct.name)::varchar, r.distance_km
      FROM routes r
      JOIN carriers c ON c.id = p_carrier AND c.transport_type_id = r.transport_type_id
      JOIN cities cf ON cf.id = r.from_city_id JOIN cities ct ON ct.id = r.to_city_id
     ORDER BY cf.name, ct.name;
$$ LANGUAGE sql STABLE;

CREATE OR REPLACE FUNCTION trip_manifest(p_trip integer, p_carrier integer)
RETURNS TABLE (id integer, seat_number integer, full_name varchar, doc_type varchar, doc_number varchar,
               phone varchar, seat_class varchar, class_id integer, status_id integer, status varchar) AS $$
    SELECT b.id, b.seat_number, tr.full_name, tr.doc_type, tr.doc_number, p.phone, sc.name, b.class_id,
           bs.id, bs.name
      FROM bookings b
      JOIN travelers tr ON tr.id = b.traveler_id
      JOIN passengers p ON p.id = tr.passenger_id
      JOIN seat_classes sc ON sc.id = b.class_id
      JOIN booking_statuses bs ON bs.id = b.status_id
      JOIN trips t ON t.id = b.trip_id
      JOIN vehicles v ON v.id = t.vehicle_id
     WHERE b.trip_id = p_trip AND v.carrier_id = p_carrier AND b.status_id IN (1, 2, 3)
     ORDER BY b.seat_number;
$$ LANGUAGE sql STABLE;
