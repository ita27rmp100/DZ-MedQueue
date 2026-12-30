# DZ-MedQueue — Journal des décisions d'architecture (ADR)

Trois décisions couvrent les axes du cahier des charges : modélisation et concurrence, données externes et performance, sécurité et déploiement gratuit. Chaque décision renvoie au code qui l'applique.

## ADR-1 — Modélisation et concurrence : la base garantit les règles de la file

**Contexte.** La contrainte métier principale est la file d'attente : un patient ne peut avoir qu'un ticket actif par jour, un médecin ne peut avoir qu'une consultation en cours, une seule journée peut être ouverte, et un ticket suit un cycle strict `EN_ATTENTE → APPELE → EN_CONSULTATION → TERMINE` ou `ABSENT`. La secrétaire et le médecin agissent en même temps sur les mêmes tickets.

**Alternatives envisagées.**
1. Vérifier ces règles uniquement dans le code Python. Deux requêtes simultanées peuvent passer toutes les deux le contrôle (condition de course).
2. Type `ENUM` PostgreSQL pour les statuts. Ajouter une valeur impose une migration plus lourde.
3. Colonne de version (verrouillage optimiste). Plus de code et de cas de réessai, sans gain ici.

**Décision.** Trois couches complémentaires :
- Les statuts sont du texte avec une contrainte `CHECK` (5 valeurs).
- Des **index uniques partiels** portent les invariants dans la base : `uq_one_consultation` (une consultation en cours par médecin et par jour), `uq_active_patient_ticket` (un ticket actif par patient et par jour), `uq_one_open_day` (une seule journée ouverte), `uq_ticket_day_sequence` (numéro de ticket unique par jour). Voir `backend/alembic/versions/0001_initial_schema.py`.
- La machine à états est un **module pur**, sans accès à la base (`backend/app/domain/ticket_state_machine.py`) : graphe autorisé, rôle requis, propriété du médecin, horodatage. Une paire interdite renvoie 409, un rôle ou un médecin non autorisé renvoie 403. Le service des tickets ajoutera la vérification de la journée ouverte et un `SELECT ... FOR UPDATE` sur le ticket (prévu au Sprint 2, voir `docs/uml/state-diagram.md`).

**Conséquences.** Même si le code applicatif oublie un contrôle, la base refuse l'état incohérent. La machine à états se teste sans base (127 tests unitaires). En contrepartie, une violation de contrainte doit être traduite en erreur HTTP lisible ; c'est déjà fait pour les e-mails et les journées (codes `EMAIL_ALREADY_EXISTS`, `DAY_ALREADY_OPEN`) et reste à faire pour les tickets.

## ADR-2 — Données externes et performance : import validé et index sur la file

**Contexte.** La seule donnée externe est la liste des spécialités (CSV : code, noms français et arabe, motif par défaut, durée). Elle alimente les listes de choix et les durées de consultation. Le projet n'appelle aucune API tierce à l'exécution. La file est lue très souvent : les écrans de file se rafraîchissent toutes les 6 secondes.

**Alternatives envisagées.** Lire le CSV à chaque requête (lent, et une erreur de fichier casse l'API en production). Appeler une API externe de spécialités (dépendance réseau et latence inutiles pour une liste de 6 lignes).

**Décision.**
- Le CSV est importé **une fois**, par le script `backend/scripts/seed.py`, après validation stricte (en-têtes exacts, code valide, motif parmi `CONTROLE` et `CONSULTATION`, durée bornée). Toute ligne invalide arrête l'import avec le numéro de ligne. Le script est idempotent, en `--dry-run` par défaut, et refuse d'écrire en production sans `--apply --allow-production`.
- L'index `idx_tickets_queue` couvre exactement la lecture de la file : `(day_id, doctor_id, status, is_emergency DESC, created_at, sequence)`. `idx_tickets_doctor` et `idx_tickets_patient_created` couvrent le tableau du médecin et l'historique du patient. Les clés étrangères sont indexées.
- Connexions : `pool_pre_ping`, délai de connexion borné et recyclage du pool (`backend/app/core/database.py`).

**Conséquences.** Aucune panne externe possible à l'exécution, et un jeu de données propre dès le premier lancement. La lecture de la file n'a pas besoin de tri en mémoire. Reste à faire : charger les relations des tickets avec `selectinload` dans le service des tickets pour éviter les requêtes N+1, à vérifier avec un test qui compte les requêtes.

## ADR-3 — Sécurité et déploiement gratuit : RBAC en base, jeton sans état, polling

**Contexte.** Trois rôles (patient, secrétaire, médecin) avec des droits différents, et un hébergement gratuit : Render met le service en veille, Supabase n'offre l'IPv4 que par son Session pooler, et les connexions persistantes sont coûteuses.

**Alternatives envisagées.** Sessions avec cookies (CORS et CSRF plus lourds, état côté serveur). WebSocket ou SSE pour le temps réel (connexions longues, fragiles avec la mise en veille de Render). Connexion directe à Supabase (IPv6 seulement).

**Décision.**
- **Authentification** : mot de passe haché avec bcrypt (12 tours), jeton JWT signé HS256 envoyé dans l'en-tête `Authorization: Bearer`. L'inscription force le rôle `PATIENT`. La connexion renvoie la même erreur 401 pour un e-mail inconnu et un mauvais mot de passe, en payant le même coût de hachage. Le secret doit faire au moins 32 caractères et n'être ni répétitif ni un texte d'exemple (`backend/app/core/config.py`).
- **RBAC** : le rôle du jeton est comparé au rôle lu **en base** à chaque requête (`get_current_user`), donc un changement de rôle prend effet immédiatement. Les routes d'écriture des journées sont réservées à la secrétaire. Le médecin ne peut agir que sur ses propres tickets (`actor.doctor_id == ticket.doctor_id`, refus par défaut).
- **CORS** limité à `FRONTEND_URL` et à `localhost:5173`, aux méthodes `GET`, `POST`, `PATCH`, `OPTIONS`, sans cookies.
- **Temps réel par polling** toutes les 6 secondes, sans connexion persistante.
- **Hébergement gratuit** : route `GET /health` légère et message d'attente côté frontend après 3 secondes (démarrage à froid), Session pooler de Supabase (port 5432), aucun fichier stocké sur Render, base de test distincte de la base de production et jamais utilisée par défaut (`TEST_DATABASE_URL`).

**Conséquences.** Pas de session serveur à répliquer et une surface CORS minimale. Le polling a un coût : jusqu'à 6 secondes de décalage et des requêtes répétées, acceptable pour une file de clinique. Un jeton volé reste valable jusqu'à son expiration (60 minutes par défaut) car il n'y a pas de liste de révocation.
