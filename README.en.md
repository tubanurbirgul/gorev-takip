# Görev Takip — Team Task Tracker

[![CI](https://github.com/tubanurbirgul/gorev-takip/actions/workflows/ci.yml/badge.svg)](https://github.com/tubanurbirgul/gorev-takip/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[🇹🇷 Türkçe](README.md) · **🇬🇧 English**

A team task tracker built with **Flask + SQLite** (Turkish UI). List, Kanban and Calendar views,
a team dashboard, comments and an activity feed. No build step, no database server, no front-end framework.

<p align="center">
  <img src="docs/screenshots/panel.png" alt="Team dashboard" width="860">
</p>

<details>
<summary>More screenshots</summary>

| Dark theme | Kanban |
|---|---|
| ![Dark dashboard](docs/screenshots/panel-dark.png) | ![Kanban](docs/screenshots/kanban.png) |

</details>

## Highlights

- **Teams & roles** — invite-code onboarding, admin/member roles, server-side membership checks on every request
- **Three views** — List, drag-and-drop Kanban, Calendar; slide-over task drawer with shareable `?task=ID` links
- **Dashboard** — status breakdown, per-member load, project progress, clickable stat tiles (overdue shows days late)
- **Polish** — light/dark theme, responsive layout, keyboard shortcuts, 5-second undo on delete
- **Security-first** — CSRF tokens, `HttpOnly`/`SameSite` cookies, login rate limiting, security headers ([SECURITY.md](SECURITY.md))
- **Tested & automated** — 27 tests (auth, authorization leaks, CSRF, rate limiting, open redirect, task flows); CI on Python 3.10–3.13 plus Docker build and health check

## Quick start

```bash
git clone https://github.com/tubanurbirgul/gorev-takip.git
cd gorev-takip
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env     # then set SECRET_KEY (python -c "import secrets; print(secrets.token_hex(32))")
python app.py            # http://127.0.0.1:5000
```

**With Docker**

```bash
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
docker compose up --build    # http://localhost:8000
```

**With demo data** — `make demo` (login: `demo@example.com` / `demo1234`).

## Development

```bash
pip install -r requirements-dev.txt
make lint test     # ruff + pytest
make cov           # coverage report
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Roadmap

- [x] CSRF protection · secure session cookies · login rate limiting
- [ ] Content-Security-Policy (move inline scripts/styles out of templates)
- [ ] Password reset & email verification
- [ ] Overdue-task email reminders
- [ ] Split routes into Flask Blueprints

## License

[MIT](LICENSE)
