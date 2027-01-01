# DZ-MedQueue â€” Diagramme d'activitÃ© : recalcul en cascade des heures estimÃ©es

> **Statut** : implÃ©mentÃ© (cartes #24.1-#24.3). L'algorithme est une fonction pure `compute_queue_estimates(...)` dans `backend/app/domain/queue_estimation.py` (testÃ©e unitairement), branchÃ©e par `ticket_service` dans `GET /tickets`, `GET /bootstrap`, `POST /tickets`, `PATCH /tickets/{id}/status` et `PATCH /tickets/{id}/delay`. Le calcul est fait sur la file complÃ¨te par (journÃ©e, mÃ©decin), mÃªme quand l'appelant ne voit qu'un sous-ensemble de tickets. `now` est injectÃ© (horloge serveur).

C'est la contrainte mÃ©tier la plus complexe du projet (contrainte i du cahier des charges) : chaque motif a une durÃ©e standard, les urgences passent en tÃªte, et si un patient est marquÃ© absent ou prend du retard, l'heure estimÃ©e de tous les suivants est recalculÃ©e.

## 1. Principe

- L'heure estimÃ©e n'est **pas stockÃ©e** : c'est une fonction pure calculÃ©e Ã  chaque lecture/mutation qui renvoie la file, par mÃ©decin et par journÃ©e.
- Un ticket `ABSENT` ou `TERMINE` sort de la file de calcul ; les tickets suivants avancent donc automatiquement.
- Un retard (`delay_minutes`, total de remplacement 0..120) allonge la durÃ©e du ticket concernÃ© et dÃ©cale tous les suivants.
- DurÃ©es standard (source unique domaine) : `CONTROLE` = 10 min, `CONSULTATION` = 20 min, `URGENCE` = 10 min. `estimated_duration_minutes` renvoyÃ© = durÃ©e standard du motif (le retard n'est pas ajoutÃ© Ã  ce champ).
- JournÃ©e **non ouverte** (`PLANIFIEE`/`FERMEE`, historique) : pas de recalcul live. On renvoie `estimated_at=None`, `estimated_wait_minutes=None`, `queue_progress` statique (`TERMINE=100`, `APPELE/EN_CONSULTATION=0`, `EN_ATTENTE/ABSENT=None`), durÃ©e standard conservÃ©e.

## 2. Diagramme

```mermaid
flowchart TD
    A([DÃ©clencheur : GET /tickets, GET /bootstrap, POST /tickets, PATCH status ou PATCH delay]) --> B[Charger la file complÃ¨te des tickets de la journÃ©e]
    B --> C{JournÃ©e OUVERTE ?}
    C -- Non (PLANIFIEE/FERMEE) --> D[Pas de recalcul live : estimated_at=None, estimated_wait_minutes=None,\nqueue_progress statique, durÃ©e standard conservÃ©e]
    D --> Z([RÃ©ponse API avec estimations])
    C -- Oui --> E[Grouper les tickets par mÃ©decin]
    E --> F[Pour chaque mÃ©decin : sÃ©parer EN_CONSULTATION, APPELE, EN_ATTENTE ; ignorer TERMINE/ABSENT du curseur]
    F --> G[Calculer le curseur de dÃ©part]
    G --> G1{Un ticket EN_CONSULTATION ?}
    G1 -- Oui --> G2["remaining = max(0, consultation_started_at + (durÃ©e standard + delay_minutes) - now)\n(si consultation_started_at manquant : fallback conservateur = durÃ©e totale depuis now)"]
    G1 -- Non --> G3[remaining consultation = 0]
    G2 --> H["cursor = now + remaining consultation"]
    G3 --> H
    H --> I[Ajouter la durÃ©e totale des tickets APPELE dans l'ordre\ncalled_at asc nulls last, created_at asc, sequence asc]
    I --> J["estimated_at (APPELE) = heure de dÃ©but estimÃ©e ; estimated_wait_minutes = 0 ; queue_progress = 0"]
    J --> K[Trier les EN_ATTENTE : URGENCE d'abord, puis created_at asc, puis sequence asc]
    K --> L{Reste-t-il un ticket EN_ATTENTE ?}
    L -- Non --> M[Construire les estimations du mÃ©decin]
    L -- Oui --> N["estimated_at = cursor (heure de dÃ©but estimÃ©e)"]
    N --> O["estimated_wait_minutes = ceil(max(0, cursor-now) en secondes / 60)"]
    O --> P["cursor = cursor + (durÃ©e standard du motif + delay_minutes total)"]
    P --> L
    M --> Q[EN_CONSULTATION : estimated_at = dÃ©but rÃ©el, wait = 0, progress = 0]
    Q --> R[TERMINE : wait/estimated_at = None, progress = 100 ; ABSENT : wait/estimated_at/progress = None]
    R --> S{Autre mÃ©decin ?}
    S -- Oui --> F
    S -- Non --> Z
```

## 3. Exemple chiffrÃ© (valeurs des tests `test_queue_estimation.py`)

Contexte : `now = 2026-06-01T09:00:00Z`, 1 journÃ©e ouverte, 1 mÃ©decin. DurÃ©es : `CONTROLE=10`, `CONSULTATION=20`, `URGENCE=10`.

File :
- `T_done` (`TERMINE`, CONTROLE 10) : exclu du curseur.
- `T_abs` (`ABSENT`, CONTROLE 10) : exclu du curseur.
- `T_cons` (`EN_CONSULTATION`, CONSULTATION 20 + delay 5 = 25, `consultation_started_at=08:50`) : fin prÃ©vue `08:50 + 25 = 09:15`, restant `max(0, 09:15-09:00)=15 min` ; `estimated_at=08:50` (dÃ©but rÃ©el), `wait=0`, `progress=0`.
- `T_called` (`APPELE`, CONTROLE 10 + delay 10 = 20) : commence Ã  `09:15`, finit Ã  `09:35` ; `estimated_at=09:15`, `wait=0`, `progress=0`.
- `T_wait_U` (`EN_ATTENTE`, URGENCE 10, delay 0, crÃ©Ã© 08:50, `is_emergency=true`) : passe avant les non-urgents.
- `T_wait_A` (`EN_ATTENTE`, CONSULTATION 20 + delay 15 = 35, crÃ©Ã© 08:45).
- `T_wait_B` (`EN_ATTENTE`, CONTROLE 10, crÃ©Ã© 08:46).
- `T_wait_C` (`EN_ATTENTE`, CONTROLE 10, crÃ©Ã© 08:55).

Ordre d'attente calculÃ© : `U` (urgence), puis `A`, `B`, `C` (crÃ©ation/sequence). Curseur aprÃ¨s consultation+appelÃ© = `09:35`.

| Ticket | Statut | estimated_at (dÃ©but) | estimated_wait_minutes | progress |
|---|---|---:|---:|---:|
| T_done | TERMINE | null | null | 100 |
| T_abs | ABSENT | null | null | null |
| T_cons | EN_CONSULTATION | 08:50:00Z | 0 | 0 |
| T_called | APPELE | 09:15:00Z | 0 | 0 |
| T_wait_U | EN_ATTENTE (urgence) | 09:35:00Z | 35 | null |
| T_wait_A | EN_ATTENTE | 09:45:00Z | 45 | null |
| T_wait_B | EN_ATTENTE | 10:20:00Z | 80 | null |
| T_wait_C | EN_ATTENTE | 10:30:00Z | 90 | null |

Variante (mÃªme situation, `T_wait_A` devient `ABSENT`) : `A` sort du curseur, les suivants avancent.

| Ticket | Statut | estimated_at (dÃ©but) | estimated_wait_minutes |
|---|---|---:|---:|
| T_wait_U | EN_ATTENTE (urgence) | 09:35:00Z | 35 |
| T_wait_A | ABSENT | null | null |
| T_wait_B | EN_ATTENTE | 09:45:00Z | 45 |
| T_wait_C | EN_ATTENTE | 09:55:00Z | 55 |

RÃ¨gles illustrÃ©es par les tests : dÃ©passement de durÃ©e de consultation clampÃ© Ã  0 (jamais nÃ©gatif) ; arrondi `estimated_wait_minutes` au plafond (`ceil`) ; `consultation_started_at` manquant => repli conservateur sur la durÃ©e totale depuis `now` ; calcul isolÃ© par (journÃ©e, mÃ©decin).

## 4. OÃ¹ Ã§a vit

- `backend/app/domain/queue_estimation.py` : fonction pure `compute_queue_estimates(tickets, now=...)` + durÃ©es standard (`DURATION_MINUTES_BY_REASON`). Aucune DB/session/HTTP/horloge interne.
- `backend/app/services/ticket_service.py` : charge la file complÃ¨te du jour (`day_rows`/`full_rows`), calcule positions + estimations en mÃ©moire (pas de N+1), applique la rÃ¨gle "journÃ©e non ouverte => pas de recalcul live", renvoie `TicketPublic`.
- Endpoints branchÃ©s : `GET /tickets`, `GET /bootstrap`, `POST /tickets`, `PATCH /tickets/{id}/status`, `PATCH /tickets/{id}/delay`.
- `PATCH /tickets/{id}/delay` (carte #24.3) : met Ã  jour `delay_minutes` (total, 0..120) puis renvoie la file avec estimations recalculÃ©es (voir diagrammes de sÃ©quence/Ã©tats).

