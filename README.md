# Sport Management USV – Backend

API REST pentru aplicația **Sport Management USV** (rezervarea facilităților
sportive ale Universității „Ștefan cel Mare” din Suceava).

Stack: Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2.0, psycopg 3, Pydantic v2,
PostgreSQL 16 (Docker), Ruff.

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
