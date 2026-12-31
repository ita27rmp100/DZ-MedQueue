# DZ-MedQueue — Diagramme d'états-transitions : cycle de vie d'un `Ticket`

> **Statut** : implémenté. La machine à états vit dans `backend/app/domain/ticket_state_machine.py` (module pur, carte #23). Elle n'accède ni à la base, ni à la session SQLAlchemy, ni à une route HTTP, ni à l'horloge : l'appelant fournit l'horodatage UTC `at`, et `plan_transition` renvoie un `TransitionPlan` immuable que le service applique dans sa transaction.
>
> Les routes/service sont en place (carte #22) : création `POST /tickets` (22.2) et transition `PATCH /tickets/{id}/status` (22.3), plus le passage en `ABSENT` à la fermeture de journée (22.4). Les gardes « journée ouverte » et « une seule consultation en cours par médecin » sont appliquées par le service (et garanties en dernier ressort par les contraintes SQL). L'estimation/recalcul en cascade reste **prévu (#24)**.
>
> Référence contractuelle : `frontend/src/utils/ticketStateMachine.js` et `frontend/src/mocks/mockBackend.js` (graphe, rôles et horodatages identiques ; la garde de propriété du médecin est un renforcement volontaire du backend).

## 1. Diagramme

```mermaid
stateDiagram-v2
    [*] --> EN_ATTENTE : création / created_at [journée OUVERTE, aucun ticket actif pour ce patient]

    EN_ATTENTE --> APPELE : appel [SECRETARY] / called_at
    EN_ATTENTE --> ABSENT : absence [SECRETARY] / absence_marked_at

    APPELE --> EN_CONSULTATION : démarrage [DOCTOR propriétaire, aucune autre consultation en cours] / consultation_started_at
    APPELE --> ABSENT : absence [SECRETARY] / absence_marked_at

    EN_CONSULTATION --> TERMINE : fin [DOCTOR propriétaire] / completed_at

    EN_ATTENTE --> ABSENT : fermeture journée [SECRETARY, même transaction] / absence_marked_at
    APPELE --> ABSENT : fermeture journée [SECRETARY, même transaction] / absence_marked_at

    TERMINE --> [*]
    ABSENT --> [*]

    note right of EN_ATTENTE
        Compté dans la file. Calcul/recalcul des heures
        estimées : prévu (#24).
    end note

    note right of ABSENT
        Retiré de la file. À la fermeture de la journée,
        les tickets EN_ATTENTE/APPELE passent ici en masse
        (sans requête par ticket). Recalcul estimations : prévu (#24).
    end note
```

Légende : `événement [garde] / horodatage écrit`. « DOCTOR propriétaire » signifie que `actor.doctor_id` est égal à `ticket.doctor_id`.

## 2. Matrice des transitions

Ligne = état courant, colonne = état demandé. Sur les 25 paires, **5 sont autorisées et 20 interdites**.

| De \ Vers | `EN_ATTENTE` | `APPELE` | `EN_CONSULTATION` | `TERMINE` | `ABSENT` |
|---|:---:|:---:|:---:|:---:|:---:|
| `EN_ATTENTE` | interdite | autorisée | interdite | interdite | autorisée |
| `APPELE` | interdite | interdite | autorisée | interdite | autorisée |
| `EN_CONSULTATION` | interdite | interdite | interdite | autorisée | interdite |
| `TERMINE` (final) | interdite | interdite | interdite | interdite | interdite |
| `ABSENT` (final) | interdite | interdite | interdite | interdite | interdite |

Cette matrice est identique à `ALLOWED_TRANSITIONS` dans `ticket_state_machine.py` et dans `ticketStateMachine.js`. Un statut inconnu n'a aucun successeur (le module refuse par défaut, « fail closed »).

## 3. Événements, rôles, gardes et horodatages

| Événement | De → Vers | Rôle requis | Garde de propriété / précondition | Horodatage écrit |
|---|---|---|---|---|
| création | `[*]` → `EN_ATTENTE` | `PATIENT` (soi-même) ou `SECRETARY` ; `DOCTOR` refusé | journée `OUVERTE`, aucun ticket actif patient/jour, spécialité déduite du médecin, séquence globale sous verrou | `created_at` |
| appel | `EN_ATTENTE` → `APPELE` | `SECRETARY` | journée `OUVERTE` (verrou), ticket verrouillé | `called_at` |
| démarrage | `APPELE` → `EN_CONSULTATION` | `DOCTOR` | `actor.doctor_id == ticket_doctor_id` (non nuls), journée `OUVERTE`, aucune autre consultation en cours pour ce médecin/jour | `consultation_started_at` |
| fin | `EN_CONSULTATION` → `TERMINE` | `DOCTOR` | idem propriété médecin, journée `OUVERTE` | `completed_at` |
| absence | `EN_ATTENTE` → `ABSENT` | `SECRETARY` | journée `OUVERTE` (verrou), ticket verrouillé | `absence_marked_at` |
| absence | `APPELE` → `ABSENT` | `SECRETARY` | journée `OUVERTE` (verrou), ticket verrouillé | `absence_marked_at` |
| fermeture journée (masse) | `EN_ATTENTE`/`APPELE` → `ABSENT` | `SECRETARY` (`POST /consultation-days/{id}/close`) | journée `OUVERTE` verrouillée ; refus `409 DAY_HAS_CONSULTATION_IN_PROGRESS` si une consultation est en cours ; sources dérivées de la machine à états, UPDATE bulk (pas de requête par ticket), même transaction | `absence_marked_at` |

- Une seule colonne d'horodatage est produite par transition ; `created_at` n'est jamais réécrit. Le domaine ne modifie pas le ticket : il renvoie `TransitionPlan(target_status, timestamp_field, timestamp_at)`.
- Un compte `DOCTOR` est lié à un profil médecin par `users.doctor_id`. Si l'une des deux clés (`actor.doctor_id`, `ticket_doctor_id`) est absente, la transition est refusée par `403`.
- `PATIENT` est refusé sur toute transition `PATCH /tickets/{id}/status` (403 avant lecture du ticket).

## 4. Transitions interdites et codes d'erreur

L'ordre des contrôles est **la transition d'abord (409), les droits ensuite (403)**, comme dans `mockBackend.transitionTicket` : toute paire hors matrice renvoie `409`, quel que soit le rôle ; une paire légale avec un mauvais rôle ou un médecin non propriétaire renvoie `403`.

Le backend renvoie toujours un corps `{"detail": "<texte>"}` (`AppError`, `backend/app/core/errors.py`). Le frontend en déduit un code (`frontend/src/utils/errors.js`) :

| Situation | Statut HTTP | `detail` | Code déduit par le frontend |
|---|---|---|---|
| Paire hors matrice | `409` | `transition invalide : {source} -> {cible} (attendu : {successeurs ou aucun})` | `TICKET_TRANSITION_INVALID`, grâce au mot `transition` en minuscules |
| Mauvais rôle, ou médecin non propriétaire | `403` | `FORBIDDEN` | `FORBIDDEN` |
| Ticket inconnu | `404` | `NOT_FOUND` | `NOT_FOUND` (couche service) |
| Jeton absent ou invalide | `401` | `UNAUTHORIZED` | `UNAUTHORIZED` |

Le mot `transition` en minuscules ne doit pas être modifié sans prévenir le frontend.

## 5. Invariants déjà imposés par la base (migration `0001`)

| Invariant | Mécanisme |
|---|---|
| `status` ne prend que les 5 valeurs | `CHECK` sur `tickets.status` |
| Une seule consultation en cours par médecin et par jour | index unique partiel `uq_one_consultation` (`WHERE status = 'EN_CONSULTATION'`) |
| Un seul ticket actif par patient et par jour | index unique partiel `uq_active_patient_ticket` (`status IN ('EN_ATTENTE','APPELE','EN_CONSULTATION')`) |
| Numéro de ticket unique par jour | contrainte `uq_ticket_day_sequence` sur `(day_id, sequence)` |

## 6. Gardes appliquées par le service (implémentées)

Le domaine pur n'a accès ni à la journée ni aux autres tickets. Ces gardes sont vérifiées par le service (transaction + verrous) :

1. **Journée `OUVERTE`** pour toute transition de ticket : la journée est verrouillée (`SELECT ... FOR UPDATE`) puis vérifiée `OUVERTE` ; sinon `409 DAY_NOT_OPEN`. Idem à la création (`POST /tickets`) sur la journée ouverte.
2. **Aucune autre consultation en cours pour ce médecin** avant `APPELE → EN_CONSULTATION` : pré-vérif bornée sous verrou + filet sur la contrainte unique `uq_one_consultation` → `409 CONSULTATION_IN_PROGRESS`.
3. **Fermeture de journée** (`POST /consultation-days/{id}/close`) : journée verrouillée ; refus `409 DAY_HAS_CONSULTATION_IN_PROGRESS` si un ticket `EN_CONSULTATION` existe (aucune modification) ; sinon `EN_ATTENTE`/`APPELE` → `ABSENT` avec `absence_marked_at` via UPDATE bulk (statuts dérivés de `ALLOWED_TRANSITIONS`/`TIMESTAMP_FIELD_FOR_TARGET`), dans la même transaction, puis journée `FERMEE`.
4. **Création** : PATIENT pour soi uniquement (jamais `URGENCE`), SECRETARY avec `patientId` existant, unicité ticket actif patient/jour (`409 TICKET_ALREADY_ACTIVE`), spécialité déduite du médecin.

## 7. Concurrence (implémentée côté service)

Deux utilisateurs peuvent agir sur le même ticket en même temps. Le service lit et modifie dans la **même transaction**, avec `SELECT ... FOR UPDATE` sur la journée puis sur le ticket (`populate_existing=True` pour rafraîchir l'état), comme pour les journées ; les contraintes SQL du §5 (`uq_one_consultation`, `uq_active_patient_ticket`, `uq_ticket_day_sequence`) restent le dernier rempart (mappées en 409). Le contrôle du frontend ne sert qu'à masquer les boutons ; il ne remplace pas ce contrôle serveur.

> Ce qui relève de l'estimation/recalcul en cascade reste **prévu (#24)**.
