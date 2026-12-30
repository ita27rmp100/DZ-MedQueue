# DZ-MedQueue — Diagramme d'états-transitions : cycle de vie d'un `Ticket`

> **Statut** : la machine à états est implémentée dans `backend/app/domain/ticket_state_machine.py` (module pur, carte #23, sous-étape 5.1). Il n'accède ni à la base, ni à la session SQLAlchemy, ni à une route HTTP, ni à l'horloge : l'appelant fournit l'horodatage UTC `at`, et `plan_transition` renvoie un `TransitionPlan` immuable que le futur service applique dans sa transaction.
>
> Deux gardes sont **prévues, appliquées par le service** (pas encore implémentées, voir §6). Référence contractuelle : `frontend/src/utils/ticketStateMachine.js` et `frontend/src/mocks/mockBackend.js` (graphe, rôles et horodatages identiques ; la garde de propriété du médecin est un renforcement volontaire du backend).

## 1. Diagramme

```mermaid
stateDiagram-v2
    [*] --> EN_ATTENTE : création / created_at [journée OUVERTE, aucun ticket actif pour ce patient]

    EN_ATTENTE --> APPELE : appel [SECRETARY] / called_at
    EN_ATTENTE --> ABSENT : absence [SECRETARY] / absence_marked_at

    APPELE --> EN_CONSULTATION : démarrage [DOCTOR propriétaire, aucune autre consultation en cours] / consultation_started_at
    APPELE --> ABSENT : absence [SECRETARY] / absence_marked_at

    EN_CONSULTATION --> TERMINE : fin [DOCTOR propriétaire] / completed_at

    TERMINE --> [*]
    ABSENT --> [*]

    note right of EN_ATTENTE
        Compté dans la file et dans le calcul
        des heures estimées
    end note

    note right of ABSENT
        Retiré de la file : les heures estimées
        des tickets suivants sont recalculées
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

| Événement | De → Vers | Rôle requis | Garde de propriété | Horodatage écrit |
|---|---|---|---|---|
| création | `[*]` → `EN_ATTENTE` | hors machine (création du ticket) | : | `created_at` |
| appel | `EN_ATTENTE` → `APPELE` | `SECRETARY` | aucune | `called_at` |
| démarrage | `APPELE` → `EN_CONSULTATION` | `DOCTOR` | `actor.doctor_id` et `ticket.doctor_id` non nuls et égaux | `consultation_started_at` |
| fin | `EN_CONSULTATION` → `TERMINE` | `DOCTOR` | idem | `completed_at` |
| absence | `EN_ATTENTE` → `ABSENT` | `SECRETARY` | aucune | `absence_marked_at` |
| absence | `APPELE` → `ABSENT` | `SECRETARY` | aucune | `absence_marked_at` |

- Une seule colonne d'horodatage est produite par transition ; `created_at` n'est jamais réécrit. Le domaine ne modifie pas le ticket : il renvoie `TransitionPlan(target_status, timestamp_field, timestamp_at)`.
- Un compte `DOCTOR` est lié à un profil médecin par `users.doctor_id`. Si l'une des deux clés (`actor.doctor_id`, `ticket.doctor_id`) est absente, la transition est refusée par `403`.
- `PATIENT` est refusé sur toute transition.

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

## 6. Gardes prévues, appliquées par le service (pas encore implémentées)

Le domaine pur n'a accès ni à la journée ni aux autres tickets. Ces deux gardes seront vérifiées par le service lors de l'implémentation des routes de transition :

1. **Journée `OUVERTE`** pour toute transition : la journée du ticket (`tickets.day_id → consultation_days.status`) doit être `OUVERTE` ; sinon `409 DAY_NOT_OPEN`.
2. **Aucune autre consultation en cours pour ce médecin** avant `APPELE → EN_CONSULTATION` : aucun autre ticket du même `(day_id, doctor_id)` ne doit être `EN_CONSULTATION`. L'arbitre final est l'index unique `uq_one_consultation`.

## 7. Concurrence (à implémenter avec le service)

Deux utilisateurs peuvent agir sur le même ticket en même temps (par exemple la secrétaire marque absent pendant que le médecin démarre). Le service doit lire et modifier le ticket dans la **même transaction**, avec `SELECT ... FOR UPDATE` sur le ticket et sur la journée, comme `consultation_day_service` le fait déjà pour les journées, puis laisser les contraintes SQL du §5 comme dernier rempart. Le contrôle du frontend ne sert qu'à masquer les boutons ; il ne remplace pas ce contrôle serveur.
