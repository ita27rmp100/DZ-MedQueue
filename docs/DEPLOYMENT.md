# DZ-MedQueue — Guide de déploiement

> **Statut** : procédure complète, **pas encore exécutée** (cartes #18 Render et #28 Vercel). Après le premier déploiement, remplacer les adresses `<...>` ci-dessous par les vraies URL, puis les reporter dans le `README.md` et dans `docs/uml/deployment-diagram.md`.

Trois services gratuits, à créer dans cet ordre : **Supabase** (base PostgreSQL), **Render** (API FastAPI), **Vercel** (frontend React). Aucune valeur secrète ne doit être commitée ni collée dans une Pull Request.

## 1. Supabase : la base de données

1. Créer un projet sur supabase.com. Choisir un mot de passe de base aléatoire et le conserver dans un gestionnaire de mots de passe.
2. Cliquer sur **Connect**, choisir **Session pooler** et copier la chaîne de connexion. Elle a la forme `postgresql://postgres.<PROJECT_REF>:<MOT_DE_PASSE>@aws-0-<REGION>.pooler.supabase.com:5432/postgres`. Le port 5432 du Session pooler est compatible IPv4 ; la connexion directe (`db.<PROJECT_REF>.supabase.co`) n'est qu'en IPv6.
3. Si le mot de passe contient des caractères spéciaux (`@`, `/`, `#`, `:`), les encoder en URL, ou choisir un mot de passe alphanumérique.

## 2. Migrations et seed (depuis votre machine)

Le plan gratuit de Render n'offre pas de terminal : le schéma et les données de démonstration sont appliqués une fois depuis votre poste, vers la base de production.

```bash
cd backend
source .venv/bin/activate
read -rs -p "DATABASE_URL de production : " DATABASE_URL; export DATABASE_URL; echo
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"   # sert seulement à charger la configuration
unset TEST_DATABASE_URL

alembic upgrade head                 # crée le schéma complet
python -m scripts.seed               # simulation : n'écrit rien
python -m scripts.seed --apply       # écrit les spécialités, médecins et comptes de démonstration

unset DATABASE_URL JWT_SECRET
```

`read -rs` évite d'écrire l'URL dans l'historique du terminal. Le seed est idempotent : le relancer ne crée pas de doublons. À chaque nouvelle migration Alembic, relancer `alembic upgrade head` de la même façon.

## 3. Render : l'API

Créer un **New → Web Service**, relier le dépôt GitHub, puis :

| Réglage | Valeur |
|---|---|
| Branch | `main` |
| Root Directory | `backend` |
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Instance Type | Free |
| Health Check Path | `/health` |
| Auto-Deploy | After CI checks pass |

Variables d'environnement (onglet **Environment**) :

| Variable | Valeur |
|---|---|
| `PYTHON_VERSION` | une version complète de Python 3.13, par exemple `3.13.5` |
| `DATABASE_URL` | la chaîne du Session pooler (étape 1) |
| `JWT_SECRET` | une valeur aléatoire d'au moins 32 caractères, **différente** de celle de l'étape 2 |
| `FRONTEND_URL` | l'adresse du frontend sur Vercel, sans `/` final (à renseigner après l'étape 4) |
| `ENVIRONMENT` | `production` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | optionnel, 60 par défaut |

Ne **pas** définir `TEST_DATABASE_URL` sur Render. Pour générer un secret : `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.

Quand le déploiement est terminé, vérifier `https://<api>.onrender.com/health` (réponse 200) et `https://<api>.onrender.com/docs` (documentation OpenAPI).

## 4. Vercel : le frontend

Créer un **Add New → Project**, importer le dépôt, puis :

| Réglage | Valeur |
|---|---|
| Framework Preset | Vite |
| Root Directory | `frontend` |
| Build Command | `npm run build` |
| Output Directory | `dist` |

Variables d'environnement (valables au moment du build) :

| Variable | Valeur |
|---|---|
| `VITE_API_BASE_URL` | `https://<api>.onrender.com` |
| `VITE_USE_MOCK_API` | `false` |
| `VITE_COLD_START_THRESHOLD_MS` | optionnel, 3000 par défaut |

Le fichier `frontend/vercel.json` renvoie toutes les adresses vers `index.html` : sans lui, recharger une page comme `/login` renverrait une erreur 404. Une fois le frontend en ligne, revenir sur Render, renseigner `FRONTEND_URL` avec son adresse exacte et laisser l'API redémarrer.

## 5. Vérification de bout en bout

1. `GET /health` répond 200 et `/docs` s'affiche.
2. Sur le frontend, la connexion avec un compte de démonstration fonctionne pour chacun des trois rôles.
3. La console du navigateur ne contient aucune erreur CORS. Sinon, `FRONTEND_URL` ne correspond pas exactement à l'adresse du frontend (protocole, sous-domaine, pas de `/` final).
4. Après 15 minutes d'inactivité, la première requête met environ 30 secondes : le message d'attente doit s'afficher dès 3 secondes.
5. Le badge CI du `README.md` est vert.

## 6. Limites de l'hébergement gratuit

- Render met le service en veille après environ 15 minutes sans requête. Avant une démonstration, ouvrir `/health` quelques minutes à l'avance.
- Le système de fichiers de Render est éphémère : aucun fichier envoyé par les utilisateurs n'est stocké.
- Supabase suspend les projets gratuits inactifs pendant une longue période. Ouvrir l'application avant la soutenance pour vérifier que la base répond.

## 7. Création d'un compte staff (DOCTOR / SECRETARY)

Le script `backend/scripts/create_staff.py` crée un compte `DOCTOR` ou `SECRETARY` depuis le terminal. Il n'existe **aucun endpoint HTTP** pour cette opération (et `/auth/register` reste réservé aux patients).

**Important — base cible** : le script écrit dans la base désignée par `DATABASE_URL` (chargée depuis `backend/.env` ou l'environnement). Vérifiez cette valeur avant d'utiliser `--apply`, surtout si vous pointez vers une base de production.

```bash
cd backend
source .venv/bin/activate

# Vérifier quelle base sera ciblée (ne pas afficher/coller la valeur dans un canal public)
# -> confirmer que DATABASE_URL correspond bien à la base voulue avant --apply

# Simulation (par défaut) : aucune écriture, aucun mot de passe demandé.
# Affiche les médecins sans compte (DOCTOR) ou le rôle choisi (SECRETARY) puis rappelle --apply.
python -m scripts.create_staff --role DOCTOR
python -m scripts.create_staff --role SECRETARY

# Création réelle (écrit dans la base DATABASE_URL) :
python -m scripts.create_staff --role DOCTOR --apply
python -m scripts.create_staff --role SECRETARY --apply
```

Règles du script :
- **DOCTOR** : liste les médecins sans compte utilisateur et demande d'en choisir un (numéro). Refuse un médecin inconnu ou déjà lié à un compte.
- **SECRETARY** : aucun `doctor_id` ; le nom complet est demandé.
- **Email** : normalisé (minuscules, sans espaces) et refusé s'il est invalide ou déjà utilisé.
- **Mot de passe** : saisi de façon interactive (`getpass`, jamais en argument ni affiché), confirmé, minimum 6 caractères et maximum 72 octets UTF-8, puis haché (bcrypt) avant enregistrement.
- **Production** : `--apply` est refusé en production (ou sur Render) sauf si `--apply --allow-production` est fourni explicitement (même protection que `scripts/seed.py`). Le `--dry-run` ne fait jamais d'écriture.
- **Aucun nouveau rôle, aucune migration, aucune route.**
