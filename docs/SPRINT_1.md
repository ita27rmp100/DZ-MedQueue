# DZ-MedQueue — Rapport du Sprint 1

**Période** : du lundi 21 décembre 2026 (début de projet retenu par l'équipe) au dimanche 3 janvier 2027.
**État décrit ici** : mercredi 30 décembre 2026. La section « À mettre à jour avant le 3 janvier » liste ce qui reste à confirmer.
**Équipe** : ISMAIL Tayeb Abderahim (documentation, CI/CD), CHEKIROU Mohammed El Amine (backend), CHOUABBI Diaa Eddine (frontend).
**Kanban public** : https://github.com/users/ita27rmp100/projects/4

## 1. Objectifs du sprint

1. Poser les fondations : dépôt, CI, règles de branche, conventions de contribution.
2. Concevoir : les 6 diagrammes UML, alignés sur le code.
3. Backend : schéma de base de données migré, authentification à 3 rôles, journées de consultation, machine à états des tickets.
4. Frontend : application complète sur un backend simulé, avec le contrat d'API de référence.
5. Démonstration du MVP au premier jalon : authentification, création d'une journée, prise de ticket, appel du patient suivant.

## 2. Tâches accomplies par membre

| Membre | Réalisé (Pull Requests fusionnées) |
|---|---|
| **Tayeb** (documentation, CI/CD) | Pipeline GitHub Actions frontend (#5) puis backend : ruff, black, pytest (#29). `README.md` et `CONTRIBUTING.md` (#30). Diagrammes cas d'utilisation, états, activité, séquence, déploiement (#32). Règles de la branche `main` (PR obligatoire, 1 approbation, checks Backend et Frontend requis). Tableau Kanban et tickets. Relecture et fusion de #33, #34, #35, #36. |
| **Mohammed** (backend) | Squelette FastAPI, configuration, CORS, `GET /health`, modèles SQLAlchemy et diagramme de classes (#7). Migration Alembic initiale avec contraintes et index (#31). Authentification JWT et bcrypt, RBAC (#33). Script de seed avec validation du CSV des spécialités, journées de consultation (#34). Machine à états des tickets pure et ses tests unitaires (#35). |
| **Diaa** (frontend) | Application React complète sur API simulée : rôles, formulaires, estimation d'attente, QR code (#4). Rafraîchissement automatique de la file toutes les 6 secondes (#36). |

**Qualité** : 403 tests backend (361 unitaires et 42 d'intégration sur PostgreSQL). Les tests d'intégration tournent en CI depuis #39 (en revue). Lint ruff, black, ESLint et Prettier verts sur `main`.

## 3. Obstacles rencontrés

- **Démarrage tardif de l'organisation.** Le tableau Kanban, les tickets et les règles de branche n'existent que depuis le 29 décembre, alors que le code a commencé avant. L'historique des tickets a dû être reconstruit.
- **Pull Request empilée sans CI.** #35 a été ouverte sur la branche des journées, donc sans base `main` : aucun check ne s'est déclenché. Il a fallu fermer puis rouvrir la PR après le changement de base.
- **Tests d'intégration ignorés en CI.** Les 42 tests d'intégration étaient « skipped » faute de base de test : la CI était verte sans les exécuter. Découvert le 30 décembre.
- **Deux diagrammes d'états** pour la même entité, écrits en parallèle par deux membres.
- **Fonctionnalités du sprint non terminées** : prise de ticket côté API (#22) et connexion du frontend à la vraie API (#26).

## 4. Changement de Cap et Leçons Apprises

| Ce qui a changé | Pourquoi | Leçon |
|---|---|---|
| Frontend développé d'abord sur une API simulée, backend aligné ensuite sur ce contrat | Permettre à deux membres d'avancer sans attendre l'un l'autre | Le simulateur est une référence à vérifier : on a relevé des écarts (sens de `estimatedAt`, codes d'erreur, rôles trop permissifs du simulateur) avant qu'ils ne se propagent. |
| CI : ajout d'un service PostgreSQL jetable (#39) | Les tests d'intégration exigés par le sujet ne tournaient pas | Une CI verte ne prouve rien tant qu'on n'a pas lu le nombre de tests ignorés. |
| Un seul diagramme d'états, `state-diagram.md` (#38) | Éviter deux sources de vérité qui divergent | Mettre à jour le diagramme existant dans la même PR que le code, et annoncer les nouveaux fichiers à l'équipe. |
| Règles de contribution écrites dans `CONTRIBUTING.md` | Branches, messages de commit, relecture par un autre membre | À fixer dès le premier jour, pas en milieu de sprint. |
| Règles métier précisées : à la fermeture de la journée, les patients en attente deviennent absents ; les urgences sont créées par la secrétaire ; secrétaire et médecin peuvent ajouter un retard | Ces cas n'étaient pas tranchés par le sujet | À implémenter avec les routes de tickets au Sprint 2, puis à reporter dans les diagrammes. |

## 5. Plan du Sprint 2

Prise de ticket à distance (#22), estimation en cascade côté backend (#24), frontend connecté à l'API réelle (#26), premier déploiement Render avec `/health` (#18) et Vercel (#28), comptes de démonstration dans le README, `ADR.md` et `DEPLOYMENT.md` à jour, diagrammes de séquence et d'activité revérifiés contre le code final.

## 6. À mettre à jour avant le 3 janvier

- Passer en revue la liste des PR fusionnées (#38 et #39 sont en revue).
- Reporter l'état final de #22 et #26.
- Ajouter l'URL de l'application déployée si elle est en ligne.
