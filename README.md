# DZ-MedQueue

[![CI](https://github.com/ita27rmp100/DZ-MedQueue/actions/workflows/ci.yml/badge.svg)](https://github.com/ita27rmp100/DZ-MedQueue/actions/workflows/ci.yml)

Gestion de file d'attente en temps réel pour les cabinets médicaux. Projet GL 2025/2026, ESTIN.

Le patient prend un ticket à distance et suit sa position avec une estimation du temps d'attente. Le médecin ou la secrétaire appelle le patient suivant depuis un tableau de bord en direct.

## Équipe

| Membre | Rôle |
|---|---|
| ISMAIL Tayeb Abderahimm | Documentation & CI/CD |
| CHEKIROU Mohammed El Amine | Backend |
| CHOUABBI Diaa Eddine | Frontend |

## Liens
- Frontend : à venir
- API : à venir
- API docs (/docs) : à venir
- Kanban : https://github.com/users/ita27rmp100/projects/4

## Fonctionnalités (MVP)

- Authentification JWT avec 3 rôles (patient, secrétaire, médecin).
- Création d'une journée de consultation.
- Prise de ticket à distance.
- Tableau de bord en temps réel pour appeler le patient suivant.
- Estimation du temps d'attente en cascade (Contrôle 10 min, Consultation 20 min, Urgence prioritaire, recalcul sur absence ou retard).
- Machine à états stricte des tickets : `EN_ATTENTE → APPELE → EN_CONSULTATION → TERMINE` ou `ABSENT`. Une transition illégale renvoie une erreur 409.

## Stack

| Couche | Technologies |
|---|---|
| Backend | FastAPI, SQLAlchemy 2, Alembic, PostgreSQL (Supabase), JWT + bcrypt |
| Frontend | React, Vite, Tailwind CSS |
| Tests | pytest (backend), `node --test` (frontend) |
| CI | GitHub Actions : ruff, black, ESLint, Prettier, tests, build |
| Déploiement | Vercel (frontend), Render (backend), Supabase (base de données) |

## Structure du dépôt

```
backend/    API FastAPI (app/, tests/, scripts/)
frontend/   Application React (Vite)
docs/uml/   Diagrammes UML (Mermaid)
.github/    Workflow CI et modèle de Pull Request
```

## Lancement en local

Prérequis : Python 3.13, Node.js 20, une base PostgreSQL (par exemple un projet Supabase).

### Backend

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # puis renseigner DATABASE_URL et JWT_SECRET
uvicorn app.main:app --reload
```

L'API tourne sur http://localhost:8000 et la documentation sur http://localhost:8000/docs.

Dans `.env`, `JWT_SECRET` doit être une valeur aléatoire d'au moins 32 caractères :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Le fichier `.env` n'est jamais commité. Pour vérifier la connexion à la base :

```bash
python -m scripts.check_db
```

### Frontend

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

L'application tourne sur http://localhost:5173. Par défaut `VITE_USE_MOCK_API=true` : elle utilise un backend simulé en mémoire. Pour utiliser la vraie API, mettre `VITE_USE_MOCK_API=false` et `VITE_API_BASE_URL=http://localhost:8000`.

## Tests et qualité

Ces commandes sont exactement celles exécutées par la CI.

```bash
# Backend (depuis backend/, environnement virtuel activé)
ruff check .
black --check .
pytest

# Frontend (depuis frontend/)
npm run lint
npm run format:check
npm test
npm run build
```

Les tests backend actuels n'ont pas besoin de base de données.

## Comptes de démonstration

À venir (l'authentification est en cours de développement).

## Documentation

- [Guide de contribution](CONTRIBUTING.md) : branches, commits, Pull Requests.
- Diagrammes UML (Mermaid) :
  - [Cas d'utilisation](docs/uml/use-case-diagram.md)
  - [Classes](docs/uml/class-diagram.md)
  - [Séquence : prise de ticket et recalcul](docs/uml/sequence-diagram.md)
  - [États-transitions : cycle de vie d'un ticket](docs/uml/state-diagram.md)
  - [Activité : recalcul en cascade des heures estimées](docs/uml/activity-diagram.md)
  - [Déploiement](docs/uml/deployment-diagram.md)
- [Journal des décisions d'architecture](docs/ADR.md), [Guide de déploiement](docs/DEPLOYMENT.md), [Rapport du Sprint 1](docs/SPRINT_1.md).
