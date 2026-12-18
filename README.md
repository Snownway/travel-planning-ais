# АИС «Планирование путешествий»

Курсовая работа по дисциплине «Системы управления базами данных».

Настольное приложение на Python (customtkinter) с базой данных PostgreSQL: поиск и бронирование билетов, кабинеты пассажира, перевозчика, администратора и бухгалтера, отчёты в PDF.

## Что нужно

- Windows 10/11
- Python 3.10 или новее, с python.org (при установке отметить «Add python.exe to PATH»)
- PostgreSQL 13 или новее (проверено на 16), сервер должен быть запущен
- Интернет при первом запуске: нужен для установки библиотек Python

## Запуск

1. Скачайте проект: Code → Download ZIP и распакуйте, или `git clone https://github.com/Snownway/travel-planning-ais.git`.
2. Дважды щёлкните `setup.bat`. Он:
   - устанавливает библиотеки из `requirements.txt`;
   - проверяет подключение к PostgreSQL. Если параметры в `app/db_config.ini` не подходят к вашему серверу, спрашивает адрес, порт, пользователя и пароль и сохраняет их;
   - создаёт базу `travelplan`: таблицы, триггеры и функции из `sql/01_objects.sql` и тестовые данные из `sql/data/*.csv`. Даты рейсов сдвигаются относительно текущего дня;
   - запускает программу.
3. В следующие разы программу запускает `start.bat`.

Повторный запуск `setup.bat` удаляет базу `travelplan` и создаёт её заново с исходными тестовыми данными.

Параметры подключения хранятся в `app/db_config.ini`, их можно изменить и вручную. У обычной установки PostgreSQL порт `5432`, пользователь `postgres`.

## Тестовые учётные записи

| Роль | Логин | Пароль |
|---|---|---|
| Администратор | `admin` | `Admin#2026` |
| Бухгалтер | `buh` | `Buh#2026` |
| Перевозчик | `stepwind` | `Carrier#2026` |
| Пассажир | `mihaylov99` | `Travel#2026` |

Пароли хранятся в базе только в виде хеша PBKDF2-SHA256 с солью.

## Архитектура

```mermaid
flowchart TB
    U["Пользователи<br/>пассажир · перевозчик · администратор · бухгалтер"]

    subgraph UI["Интерфейс (customtkinter)"]
        direction LR
        LV["login_view<br/>вход и регистрация"]
        PV["passenger_view<br/>поиск, бронирование, оплата"]
        CV["carrier_view<br/>рейсы, транспорт, посадка"]
        AV["admin_view<br/>справочники, пользователи, отчёты"]
        BV["accountant_view<br/>выручка, возвраты"]
        SH["shell · widgets · theme"]
    end

    subgraph BL["Бизнес-логика"]
        direction LR
        SV["services.py<br/>операции всех ролей, проверка прав,<br/>защита от подбора пароля"]
        VA["validators.py<br/>проверка ввода"]
        PDF["pdf_export · tickets<br/>билеты и отчёты в PDF"]
    end

    DB["db.py<br/>подключение psycopg2, параметризованные запросы,<br/>хеширование PBKDF2-SHA256, понятные сообщения об ошибках"]

    subgraph PG["PostgreSQL — база travelplan"]
        direction LR
        T["16 таблиц<br/>ограничения CHECK, UNIQUE, FK"]
        TR["14 триггеров<br/>проверка данных"]
        FN["функции<br/>поиск, цены, отчёты"]
    end

    subgraph INST["Развёртывание"]
        direction LR
        SB["setup.bat"]
        CF["configure_db.py<br/>параметры подключения"]
        SD["setup_db.py<br/>01_objects.sql + CSV"]
    end

    U --> UI
    UI --> BL
    BL --> DB
    DB --> PG
    SB --> CF --> SD --> PG
```

## Схемы базы данных

### Инфологическая модель

![Инфологическая модель](docs/infological_model.png)

### Даталогическая модель

![Даталогическая модель](docs/datalogical_model.png)

## ER-диаграмма

```mermaid
erDiagram
    transport_types ||--o{ carriers : "вид транспорта"
    transport_types ||--o{ vehicle_models : "вид транспорта"
    transport_types ||--o{ routes : "вид транспорта"
    cities ||--o{ routes : "отправление и прибытие"
    carriers ||--o{ vehicles : "владеет"
    carriers |o--o{ vehicle_models : "подал заявку"
    employees |o--o{ vehicle_models : "рассмотрел"
    employees |o--o{ employees : "создал"
    employees |o--o{ bookings : "отменил"
    vehicle_models ||--o{ vehicles : "модель"
    vehicles ||--|{ vehicle_seats : "места"
    seat_classes ||--o{ vehicle_seats : "класс"
    vehicles ||--o{ trips : "выполняет"
    routes ||--o{ trips : "маршрут"
    trips ||--|{ trip_prices : "цены"
    seat_classes ||--o{ trip_prices : "класс"
    passengers ||--o{ travelers : "путешественники"
    travelers ||--o{ bookings : "бронирует"
    trips ||--o{ bookings : "рейс"
    seat_classes ||--o{ bookings : "класс"
    booking_statuses ||--o{ bookings : "статус"
    bookings ||--o| payments : "оплата"

    transport_types {
        int id PK
        varchar name UK
        text description
    }
    cities {
        int id PK
        varchar name
        varchar region
    }
    booking_statuses {
        int id PK
        varchar name UK
        text description
    }
    seat_classes {
        int id PK
        varchar name UK
        numeric markup_pct
        text description
    }
    employees {
        int id PK
        varchar full_name
        varchar role
        varchar login UK
        varchar password_hash
        bool is_active
        int created_by FK
        timestamp created_at
    }
    carriers {
        int id PK
        varchar name UK
        int transport_type_id FK
        varchar inn UK
        varchar phone
        varchar email
        varchar login UK
        varchar password_hash
        bool is_deleted
    }
    passengers {
        int id PK
        varchar login UK
        varchar password_hash
        varchar phone
        varchar email
        timestamp registered_at
        bool is_blocked
        bool is_deleted
    }
    travelers {
        int id PK
        int passenger_id FK
        varchar last_name
        varchar first_name
        varchar middle_name
        varchar full_name
        date birth_date
        varchar doc_type
        varchar doc_number
        bool is_self
        bool is_saved
    }
    vehicle_models {
        int id PK
        int transport_type_id FK
        varchar manufacturer
        varchar model_name
        int seats_total
        varchar status
        int requested_by FK
        int reviewed_by FK
        varchar review_comment
    }
    vehicles {
        int id PK
        int carrier_id FK
        int model_id FK
        varchar reg_number UK
    }
    vehicle_seats {
        int vehicle_id PK, FK
        int seat_number PK
        int class_id FK
    }
    routes {
        int id PK
        int from_city_id FK
        int to_city_id FK
        int transport_type_id FK
        int distance_km
    }
    trips {
        int id PK
        varchar trip_number
        int route_id FK
        int vehicle_id FK
        timestamp departure_at
        timestamp arrival_at
        bool is_cancelled
    }
    trip_prices {
        int trip_id PK, FK
        int class_id PK, FK
        numeric base_price
        numeric markup_pct
    }
    bookings {
        int id PK
        int traveler_id FK
        int trip_id FK
        int seat_number
        int class_id FK
        int status_id FK
        numeric price_at_moment
        varchar route_name_at_moment
        timestamp created_at
        int cancelled_by_employee_id FK
    }
    payments {
        int id PK
        int booking_id FK, UK
        numeric amount
        varchar method
        timestamp paid_at
        timestamp refunded_at
    }
```

## Структура

- `app/` — код приложения, точка входа `app/main.py`
- `app/configure_db.py` — проверка и настройка подключения к PostgreSQL
- `app/setup_db.py` — создание и заполнение базы данных
- `sql/01_objects.sql` — таблицы, индексы, ограничения, триггеры, функции
- `sql/data/` — тестовые данные в CSV
- `sql/gen_test_data.py` — генератор тестовых данных
- `docs/` — инфологическая и даталогическая схемы
