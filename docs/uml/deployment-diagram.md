# DZ-MedQueue — Diagramme de déploiement

> **Statut** : architecture **cible**. Le frontend et le backend ne sont pas encore déployés (cartes #18 et #28). Ce diagramme doit être revérifié après le premier déploiement : remplacer les noms génériques par les vraies URL, puis les reporter dans le `README.md`.

## 1. Diagramme

```mermaid
flowchart LR
    subgraph CLIENT["Poste client"]
        BROWSER["Navigateur web<br/>Application React (build Vite)<br/>QR code généré localement"]
    end

    subgraph VERCEL["Vercel : hébergement statique, plan gratuit"]
        FE["Frontend : fichiers statiques<br/>VITE_API_BASE_URL<br/>VITE_USE_MOCK_API=false"]
    end

    subgraph RENDER["Render : Web Service, plan gratuit"]
        API["API FastAPI (uvicorn), Python 3.13<br/>/health, /docs, routes REST<br/>DATABASE_URL, JWT_SECRET, FRONTEND_URL"]
        ORM["SQLAlchemy 2 + psycopg 3<br/>Alembic : migrations"]
    end

    subgraph SUPABASE["Supabase : PostgreSQL, plan gratuit"]
        POOL["Session pooler, port 5432"]
        DB[("Base PostgreSQL<br/>users, doctors, tickets, ...")]
    end

    subgraph GITHUB["GitHub"]
        REPO["Dépôt public<br/>GitHub Actions : lint, tests, build"]
    end

    BROWSER -->|"HTTPS : chargement de l'application"| FE
    BROWSER -->|"HTTPS / REST JSON + Bearer JWT<br/>CORS limité à FRONTEND_URL"| API
    API --- ORM
    ORM -->|"TLS / PostgreSQL"| POOL
    POOL --- DB
    REPO -.->|"déploiement depuis main (prévu)"| FE
    REPO -.->|"déploiement depuis main (prévu)"| API
```

## 2. Nœuds et composants

| Nœud | Composants | Source dans le dépôt |
|---|---|---|
| Navigateur | Application React, services Axios, stores Zustand, génération du QR code (`qrcode.react`) | `frontend/` |
| Vercel | Fichiers statiques produits par `npm run build` | `frontend/package.json` |
| Render | `app.main` (FastAPI), `app.core` (config, base, erreurs), `app.models` (ORM), migrations Alembic | `backend/` |
| Supabase | PostgreSQL derrière le **Session pooler** (port 5432, compatible IPv4) | `backend/.env.example`, `backend/app/core/database.py` |
| GitHub | Dépôt public et workflow CI | `.github/workflows/ci.yml` |

## 3. Protocoles

| Liaison | Protocole |
|---|---|
| Navigateur → Vercel | HTTPS |
| Navigateur → API | HTTPS, REST en JSON, en-tête `Authorization: Bearer <JWT>` ; CORS limité à `FRONTEND_URL` ; méthodes `GET`, `POST`, `PATCH`, `OPTIONS` |
| API → base de données | PostgreSQL sur TLS, via le Session pooler de Supabase |

Aucune API externe n'est appelée à l'exécution : le QR code est généré dans le navigateur et le CSV de spécialités est importé par un script de seed.

## 4. Variables d'environnement

| Variable | Où | Rôle |
|---|---|---|
| `DATABASE_URL` | Render | connexion à la base de production |
| `JWT_SECRET` | Render | signature des jetons (au moins 32 caractères aléatoires) |
| `FRONTEND_URL` | Render | origine autorisée par CORS |
| `VITE_API_BASE_URL` | Vercel (au build) | adresse de l'API |
| `VITE_USE_MOCK_API` | Vercel (au build) | doit valoir `false` en production |
| `TEST_DATABASE_URL` | machines de développement et CI uniquement | base de test distincte, **jamais définie en production** |

Les valeurs réelles ne sont jamais commitées ; seuls les fichiers `.env.example` le sont.

## 5. Contraintes de l'hébergement gratuit

- **Render** met le service en veille après une période d'inactivité : la première requête est lente (démarrage à froid). Le frontend affiche un message d'attente après `VITE_COLD_START_THRESHOLD_MS` (3 s par défaut).
- **Supabase** : le Session pooler (port 5432) est utilisé parce qu'il est compatible IPv4, alors que la connexion directe de Supabase est en IPv6 seulement.
- **Temps réel** : polling toutes les 6 secondes, sans connexion persistante, ce qui convient à ces limites.
