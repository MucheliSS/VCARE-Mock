# VCARE-SG Streamlit Prototype v1

Separate subfolder rebuild of the VCARE-SG pilot prototype.

## Scope

- Private, invite-only, synthetic-data pilot environment
- One flagship CAP case with a four-node reasoning arc
- Two formal study sessions per participant: one `control`, one `scaffolded`
- Think-first interaction order with bounded retrieval-grounded scaffolding
- Reflection, SUS capture, follow-up scheduling, and de-identified export
- No in-app rater workflow, no SSO, no Epic integration, no live patient data

## Architecture

- `app.py`
  - Streamlit entrypoint
- `vcare_app/`
  - typed models, adapters, repositories, services, and UI
- `cases/`
  - versioned case JSON files
- `corpus/`
  - manifest plus curated-summary source documents
- `db/schema.sql`
  - Postgres snapshot schema for target durable mode
- `scripts/`
  - bootstrap, corpus validation, and export helpers
- `tests/`
  - study flow, retrieval, safety, and export coverage

## Commit Scope

Keep the repo lean. The intended source-controlled files are:

- `app.py`
- `README.md`
- `requirements.txt`
- `.streamlit/`
- `cases/`
- `corpus/`
- `db/`
- `scripts/`
- `tests/`
- `vcare_app/`

Generated exports, temp video frames, local temp test folders, caches, logs, and local environment files are ignored in `.gitignore`.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Demo users in memory mode:

- `admin@vcare.local`
- `arun@vcare.local`
- `bea@vcare.local`
- `cam@vcare.local`

All seeded accounts use the password `demo-pass-2026`.

## Modes

- Memory mode is the default local fallback.
- Postgres mode is the intended durable target and uses the snapshot table in `db/schema.sql`.

## Tests

```bash
python -m unittest discover -s tests
```
