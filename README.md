# NagarSetu - Smart Civic Grievance System

Citizens report civic issues via a Telegram bot, AI (MobileNetV2 for images, DistilBERT for text) classifies them, PostGIS routes by zone, complaints are auto-assigned to field workers using a mobile PWA, and admins monitor via a web dashboard.

## Team

| Member  | Role           |
|---------|----------------|
| Sairaj  | Backend/DevOps |
| Sufiyan | Frontend/PWA   |
| Tushar  | ML             |

## Tech Stack

| Layer              | Technology                                                 |
|--------------------|------------------------------------------------------------|
| Backend            | FastAPI, SQLAlchemy 2.0, Alembic                           |
| Database           | PostgreSQL 16 + PostGIS                                    |
| Cache / State      | Redis 7                                                    |
| Object Storage     | Floci (S3-compatible object storage)                       |
| Frontend           | Vue 3 + Vite + Bootstrap 5 + Pinia                         |
| AI/ML              | MobileNetV2, DistilBERT, TensorFlow/Keras, Transformers    |
| Infrastructure     | Docker Compose, Caddy, Tailscale, GitHub Actions          |

## Repository Layout

```
smart-grievance-system/
├── .github/         # CI/CD workflows and repository automation
├── backend/         # FastAPI application, database models, and API endpoints
├── deploy/demo/     # Demo build, reverse proxy and HTTPS setup
├── frontend/        # Vue 3 web dashboard and worker PWA
├── docker-compose.yml
└── docker-compose.demo.yml
```

## Local Setup

The backend and Telegram bot use Docker Compose. Floci stores complaint and
resolution photos through the S3 API. Keep the public storage endpoint aligned
with the demo origin so signed photo links work.

For frontend development, run `npm ci` in `frontend/`, then `npm run dev`.
Use `npm run build` for a production build. The demo serves `frontend/dist/`
directly, so follow the [demo setup](deploy/demo/README.md) when rebuilding it.

## Branching Rules

- `main` = production
- `dev` = integration
- `feature/<short-description>` branches are created from `dev` and merged via PR into `dev`
- Never commit directly to `main` or `dev`
- One task = one branch

## License

This project is developed as part of a semester-3 academic project.
