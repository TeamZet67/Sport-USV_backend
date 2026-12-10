# Sport Management USV – Backend

API REST pentru aplicația **Sport Management USV** (rezervarea facilităților
sportive ale Universității „Ștefan cel Mare” din Suceava).

Stack: Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2.0, psycopg 3, Pydantic v2,
PostgreSQL 16 (Docker), pytest, Ruff.

## Cerințe

- Python 3.12
- Docker cu Docker Compose v2

## Pornirea bazei de date

```bash
docker compose up -d
```

Pornește PostgreSQL pe `localhost:5432` (baza `sport_management_usv`,
utilizator `usv_admin`, parolă `usv_dev_pass`) și pgAdmin pe
<http://localhost:5050>. La prima pornire, pe un volum gol, schema și datele
de test se încarcă automat din `init/`. Schema este gestionată exclusiv de
aceste scripturi; aplicația nu creează și nu modifică tabele.

Verificare rapidă:

```bash
docker exec -it sport_management_usv_db psql -U usv_admin \
  -d sport_management_usv -c "SELECT * FROM facilities ORDER BY id;"
```

## Instalare la beneficiar (fără date de test)

Pentru producție baza de date pornește doar cu facilitățile și programul
lor (`init/prod/02-production-data.sql`): fără utilizatori, rezervări sau
notificări de test. Pe un volum nou:

```bash
cp .env.example .env
# în .env: SEED_FILE=./init/prod/02-production-data.sql
#          JWT_SECRET_KEY=<cheie nouă>, AUTH_COOKIE_SECURE=true (HTTPS)
docker compose down -v   # doar dacă a existat deja un volum cu date de test
docker compose up -d
python -m scripts.create_admin --email admin.sport@usv.ro \
  --first-name Admin --last-name Sport
```

`create_admin` cere parola de două ori (sau o citește din `ADMIN_PASSWORD`)
și creează contul de administrator; rulat din nou pentru același email,
resetează parola. Studenții își creează singuri conturile din aplicație.

## Instalare și pornire

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

- API: <http://localhost:8000>
- Documentație Swagger: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>

## Stil de cod

Codul respectă PEP 8 și PEP 257, verificate cu Ruff (configurat în
`pyproject.toml`):

```bash
ruff check .
ruff format .
```

## Teste

Testele rulează pe baza de date din Docker (trebuie pornită înainte). Fiecare
test rulează într-o tranzacție care se anulează la final, astfel încât datele
de test nu rămân în bază.

```bash
pytest
```

## API – autentificare

Autentificarea folosește JWT (PyJWT, HS256), iar parolele sunt salvate doar
ca hash bcrypt. La login, token-ul este setat într-un cookie `HttpOnly`
(`sportUsv_access_token`, `SameSite=Strict`), pe care JavaScript-ul din
frontend nu îl poate citi. Astfel, o vulnerabilitate XSS nu poate fura
token-ul. Clienții care nu sunt browsere (Swagger UI, scripturi, teste) pot
trimite în continuare antetul `Authorization: Bearer <token>`.

| Metodă | Rută              | Acces          | Răspuns                               |
|--------|-------------------|----------------|---------------------------------------|
| POST   | `/auth/register`  | public         | 201 `User`, 400, 409 (email existent) |
| POST   | `/auth/login`     | public         | 200 `AuthResponse`, 400, 401          |
| POST   | `/auth/logout`    | public         | 204 (șterge cookie-ul)                |
| GET    | `/users/me`       | autentificat   | 200 `User`, 401                       |

- La înregistrare se acceptă doar adrese `@usv.ro` / `@student.usv.ro`,
  parola are minim 8 caractere (maxim 72 de octeți, limita bcrypt), iar
  contul primește mereu rolul `STUDENT`.
- `AuthResponse`: `tokenType` (`Bearer`), `expiresIn` (secunde), `user`.
  Token-ul nu mai apare în corpul răspunsului, ci doar în cookie.
- În producție (HTTPS) setați `AUTH_COOKIE_SECURE=true`.
- Rolul se citește din baza de date la fiecare cerere, deci schimbarea
  rolului sau ștergerea contului are efect imediat.

**Acces pe roluri:** `GET /facilities` și `GET /facilities/{id}` sunt
publice; `POST`, `PUT`, `DELETE` pe facilități cer rolul `ADMIN`
(**401** fără token / token invalid sau expirat, **403** pentru alt rol).

Conturi de test (din `init/02-seed.sql`), toate cu parola `Parola123!`:
`admin.sport@usv.ro` (ADMIN), `ana.popescu@student.usv.ro`,
`ion.ionescu@student.usv.ro`, `maria.rusu@student.usv.ro` (STUDENT).

Dacă volumul bazei de date a fost creat înainte de această versiune
(hash-uri placeholder), actualizați parolele conturilor de test:

```bash
docker exec -it sport_management_usv_db psql -U usv_admin -d sport_management_usv   -c "UPDATE users SET password_hash = '$2b$12$1WOgqorq4pDOoCDm9qgeTu2US5FTV7qFDx4opWsV.gPFpO9buz3x6' WHERE password_hash LIKE '%placeholder%';"
```

```bash
curl -X POST http://localhost:8000/api/v1/auth/login   -H 'Content-Type: application/json'   -d '{"email":"admin.sport@usv.ro","password":"Parola123!"}'
curl http://localhost:8000/api/v1/users/me -H "Authorization: Bearer $TOKEN"
```

## API – facilități

Prefix: `/api/v1`. Corpurile JSON folosesc camelCase, conform specificației
OpenAPI.

| Metodă | Rută                          | Răspuns                         |
|--------|-------------------------------|---------------------------------|
| GET    | `/facilities?type=&active=`   | 200 – listă ordonată după `id`  |
| GET    | `/facilities/{facilityId}`    | 200, 404                        |
| POST   | `/facilities`                 | 201, 400                        |
| PUT    | `/facilities/{facilityId}`    | 200, 400, 404                   |
| DELETE | `/facilities/{facilityId}`    | 204, 404, 409                   |
| GET    | `/health`                     | 200 – `{"status": "ok"}`        |

Filtre pentru listare: `type` = `SPORTS_FIELD` | `POOL` | `GYM`,
`active` = `true` | `false`.

Corpul pentru `POST` / `PUT` (`FacilityInput`):

```json
{
  "name": "Sală fitness",
  "type": "GYM",
  "description": "Aparate cardio și greutăți",
  "location": "Cămin C3",
  "capacity": 30,
  "slotDurationMinutes": 60,
  "isActive": true,
  "imageUrl": null
}
```

Validări: `name` obligatoriu (1–150 caractere), `type` din enum,
`capacity` ≥ 1, `slotDurationMinutes` ≥ 15, `isActive` implicit `true`.

Ștergerea returnează **409** dacă facilitatea are rezervări viitoare acceptate
sau orice altă rezervare (cheia străină `bookings.facility_id` are
`ON DELETE RESTRICT`). În acest caz facilitatea se poate dezactiva
(`isActive: false`).

Toate erorile au formatul schemei `Error`:

```json
{
  "status": 404,
  "error": "Not Found",
  "message": "Facilitatea cu id-ul 99 nu există.",
  "timestamp": "2026-11-09T10:00:00Z"
}
```

Erorile de validare se returnează cu **400 Bad Request**.

### Exemple cu curl

```bash
curl http://localhost:8000/api/v1/facilities?type=GYM
curl http://localhost:8000/api/v1/facilities/1
curl -X POST http://localhost:8000/api/v1/facilities \
  -H 'Content-Type: application/json' \
  -d '{"name":"Teren baschet","type":"SPORTS_FIELD","capacity":10,"slotDurationMinutes":60}'
curl -X PUT http://localhost:8000/api/v1/facilities/5 \
  -H 'Content-Type: application/json' \
  -d '{"name":"Teren baschet","type":"SPORTS_FIELD","capacity":12,"slotDurationMinutes":90,"isActive":false}'
curl -X DELETE http://localhost:8000/api/v1/facilities/5 -H "Authorization: Bearer $TOKEN"
```

## API – program, disponibilitate, rezervări, notificări

| Metodă | Rută                                         | Acces        | Răspuns                     |
|--------|----------------------------------------------|--------------|-----------------------------|
| GET    | `/facilities/{facilityId}/schedules`         | public       | 200, 404                    |
| PUT    | `/facilities/{facilityId}/schedules`         | ADMIN        | 200, 400, 404               |
| GET    | `/facilities/{facilityId}/availability?date=`| public       | 200, 400, 404               |
| GET    | `/bookings?status=&facilityId=&from=&to=`    | autentificat | 200                         |
| POST   | `/bookings`                                  | autentificat | 201, 400, 404, 409          |
| GET    | `/bookings/{bookingId}`                      | autentificat | 200, 403, 404               |
| DELETE | `/bookings/{bookingId}`                      | proprietar   | 204, 403, 404, 409          |
| PUT    | `/bookings/{bookingId}`                      | ADMIN        | 200, 400, 404, 409          |
| PUT    | `/bookings/{bookingId}/status`               | ADMIN        | 200, 400, 404, 409          |
| GET    | `/notifications?unread=`                     | autentificat | 200                         |
| PUT    | `/notifications/{notificationId}`            | proprietar   | 200, 404                    |

- **Program:** `PUT` înlocuiește tot programul săptămânal
  (`[{"dayOfWeek": 1, "openTime": "08:00", "closeTime": "20:00"}]`,
  1 = luni … 7 = duminică); ora de închidere trebuie să fie după cea de
  deschidere, iar fiecare zi apare o singură dată.
- **Disponibilitate:** intervalele se calculează cu funcția
  `fn_get_availability`; intervalele trecute apar ca ocupate. Dacă ziua nu
  are niciun interval liber, `suggestedDates` conține următoarele (maxim 3)
  zile cu locuri libere.
- **Rezervare:** se creează cu statusul `PENDING`; intervalul trebuie să
  înceapă și să se termine la limitele sloturilor din program și să nu fie
  în trecut (**400**). Un interval deja ocupat returnează **409**.
- **Listare:** studentul primește doar rezervările proprii, administratorul
  pe toate (ex. `?status=PENDING` pentru dashboard).
- **Anulare:** doar proprietarul, doar pentru rezervări `PENDING` /
  `ACCEPTED` care nu au început (altfel **409**); statusul devine
  `CANCELLED`.
- **Acceptare / respingere:** `{"status": "ACCEPTED"}` sau
  `{"status": "REJECTED", "rejectionReason": "..."}` (motiv obligatoriu);
  folosește procedura `sp_review_booking`, iar trigger-ul creează
  notificarea pentru student.
- **Modificare:** administratorul mută rezervarea
  (`bookingDate`, `startTime`, `endTime`, `notes`); studentul primește o
  notificare `BOOKING_MODIFIED`.

## Structura proiectului

```
app/
  main.py                 aplicația FastAPI, CORS, handler-e, routere
  config.py               setări citite din .env
  security.py             hash bcrypt și token-uri JWT
  dependencies.py         utilizatorul curent și verificarea rolului
  database.py             engine, SessionLocal, get_db
  errors.py               handler-e pentru formatul Error
  models/                 modele SQLAlchemy
  schemas/                scheme Pydantic (request / response)
  repositories/           acces la date
  services/               reguli de business
  routers/                endpoint-uri REST (controller)
tests/                    teste pytest
init/                     schema și datele de test PostgreSQL
```

Variabile din `.env`: `DATABASE_URL`, `CORS_ORIGINS` (originile permise,
separate prin virgulă; implicit `http://localhost:5173`), `JWT_SECRET_KEY`
(cheia de semnare a token-urilor – obligatoriu de schimbat în producție),
`ACCESS_TOKEN_EXPIRE_MINUTES` (implicit 60).
