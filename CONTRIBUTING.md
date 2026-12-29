# Guide de contribution : DZ-MedQueue

Ce guide décrit comment travailler avec Git et GitHub dans l'équipe. Il suit les exigences du cahier des charges (branches dédiées, Pull Requests relues par un autre membre, historique propre).

## Règles essentielles

- **Jamais de push direct sur `main`** : la branche est protégée (Pull Request + 1 approbation obligatoires).
- **Une tâche = une issue = une branche = une PR.**
- **Aucun secret dans Git** : `.env` n'est jamais commité. Toute nouvelle variable est ajoutée (avec une valeur factice) dans `backend/.env.example`.
- **Une PR doit être relue et approuvée par un autre membre** (on ne peut pas approuver sa propre PR).

## Flux de travail, étape par étape

### 1. Prendre une tâche
1. Choisir une issue assignée à vous dans le tableau Kanban (colonne `À faire`).
2. La déplacer en `En cours`.

### 2. Créer une branche à jour
```bash
git checkout main
git pull
git checkout -b feat/nom-fonctionnalite
```

Préfixes de branche :

| Préfixe | Usage |
|---|---|
| `feat/` | nouvelle fonctionnalité |
| `fix/` | correction de bug |
| `docs/` | documentation, diagrammes UML |
| `chore/` | configuration, CI, outillage |

### 3. Travailler et commiter
Commits petits et clairs, au format `type: description courte` :

```
feat: add ticket creation endpoint
fix: correct cascade recalculation when a patient is absent
docs: add state diagram for Ticket
chore: add ruff and black configuration
```

### 4. Vérifier en local AVANT de pousser
Backend (depuis `backend/`, environnement virtuel activé) :
```bash
ruff check .
black --check .
pytest
```
Frontend (depuis `frontend/`) :
```bash
npm run lint
npm run format:check
npm test
npm run build
```

Puis vérifier ce qui sera envoyé :
```bash
git status
```
`.env` et `.venv/` ne doivent **jamais** apparaître.

### 5. Pousser et ouvrir la Pull Request
```bash
git add .
git commit -m "feat: ..."
git push -u origin feat/nom-fonctionnalite
```

Sur GitHub, ouvrir la PR vers `main` :
- Remplir le modèle (description, type, checklist).
- Lier l'issue dans la description : `Closes #12`.
- Déplacer la carte en `En revue` et demander une relecture à un autre membre.

### 6. Relecture
- Le relecteur vérifie le code, lance les tests si besoin et laisse ses commentaires.
- L'auteur corrige en poussant de nouveaux commits sur la même branche.
- Quand la PR est approuvée et que les conversations sont résolues, l'auteur fusionne.

### 7. Après la fusion
```bash
git checkout main
git pull
git branch -d feat/nom-fonctionnalite
```
La carte passe en `Terminé` (automatiquement à la fermeture de l'issue, sinon à la main).

## UML et documentation

Les diagrammes dans `docs/uml/` doivent **toujours correspondre au code réel**. Si une PR modifie le modèle de données, la machine à états des tickets ou l'algorithme de recalcul en cascade, elle met aussi à jour le diagramme concerné dans **la même PR**.

## Rappels

- Les contributions doivent être équilibrées entre les trois membres (l'historique Git est évalué).
- Chaque membre doit comprendre l'ensemble du code : la soutenance comporte un audit de code individuel.
