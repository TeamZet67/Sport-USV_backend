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
curl -X DELETE http://localhost:8000/api/v1/facilities/5
```

## Structura proiectului

```
app/
  main.py                 aplicația FastAPI, CORS, handler-e, routere
  config.py               setări citite din .env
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
separate prin virgulă; implicit `http://localhost:5173`).
