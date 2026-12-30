# DZ-MedQueue — Diagramme d'états-transitions : cycle de vie d'un `Ticket`

> **Statut** : la machine à états est implémentée côté **frontend** (`frontend/src/utils/ticketStateMachine.js`) et côté **backend** en fonctions pures (`backend/app/domain/ticket_state_machine.py`, sans base ni HTTP). La base impose les valeurs autorisées et des invariants (migration `0001_initial_schema`). La création des tickets, la route de changement de statut et les gardes marquées « prévue » **ne sont pas encore implémentées**.

## 1. Diagramme

```mermaid
stateDiagram-v2
    [*] --> EN_ATTENTE : créer le ticket (prévu) [journée OUVERTE, aucun ticket actif]

    EN_ATTENTE --> APPELE : appeler() [rôle SECRETARY]
    EN_ATTENTE --> ABSENT : marquerAbsent() [rôle SECRETARY]

    APPELE --> EN_CONSULTATION : demarrer() [rôle DOCTOR du ticket]
    APPELE --> ABSENT : marquerAbsent() [rôle SECRETARY]

    EN_CONSULTATION --> TERMINE : terminer() [rôle DOCTOR du ticket]

    TERMINE --> [*]
    ABSENT --> [*]

    note right of EN_ATTENTE
        Compté dans la file et dans le calcul
        des heures estimées
    end note

    note left of APPELE
        Gardes prévues (service) :
        journée OUVERTE pour toute transition,
        une seule consultation en cours par médecin
    end note

    note right of ABSENT
        Retiré de la file : les heures estimées
        des tickets suivants seront recalculées (prévu)
    end note
```

## 2. Matrice des transitions

Ligne = état courant, colonne = état demandé. Tout couple absent de la liste « autorisée » est **interdit** et rejeté.

| De \ Vers | `EN_ATTENTE` | `APPELE` | `EN_CONSULTATION` | `TERMINE` | `ABSENT` |
|---|:---:|:---:|:---:|:---:|:---:|
| `EN_ATTENTE` | – | autorisée | interdite | interdite | autorisée |
| `APPELE` | interdite | – | autorisée | interdite | autorisée |
| `EN_CONSULTATION` | interdite | interdite | – | autorisée | interdite |
| `TERMINE` (final) | interdite | interdite | interdite | – | interdite |
| `ABSENT` (final) | interdite | interdite | interdite | interdite | – |

Cette matrice est identique à `ALLOWED_TRANSITIONS` dans le frontend et le backend : **5 transitions autorisées, 20 interdites** (boucles, retours arrière, sauts, sorties d'un état final). Un statut inconnu n'autorise aucune transition.

## 3. Événements, gardes et effets

| Transition | Événement | Garde (domaine) | Horodatage écrit |
|---|---|---|---|
| création → `EN_ATTENTE` | `POST /tickets` (prévu) | journée `OUVERTE`, pas de ticket actif (prévu) | `created_at` |
| `EN_ATTENTE` → `APPELE` | `PATCH /tickets/{id}/status` (prévu) | rôle `SECRETARY` | `called_at` |
| `APPELE` → `EN_CONSULTATION` | idem | rôle `DOCTOR`, propriétaire du ticket | `consultation_started_at` |
| `EN_CONSULTATION` → `TERMINE` | idem | rôle `DOCTOR`, propriétaire du ticket | `completed_at` |
| `EN_ATTENTE` ou `APPELE` → `ABSENT` | idem | rôle `SECRETARY` | `absence_marked_at` |

- **Propriétaire** : `actor.doctor_id` et `ticket.doctor_id` sont tous deux renseignés et égaux, sinon `403`. Un `PATIENT` ne peut déclencher aucune transition.
- **Domaine pur** : l'heure `at` (UTC) est fournie par l'appelant. `plan_transition` ne modifie pas le ticket, il renvoie un `TransitionPlan`.
- **Gardes prévues, appliquées par le service** : journée `OUVERTE` pour toute transition ; aucune autre consultation `EN_CONSULTATION` pour ce médecin au démarrage.

## 4. Réponses d'erreur

Le backend renvoie `{"detail": "<texte>"}` (`AppError`, `backend/app/core/errors.py`). La transition est contrôlée **avant** les droits : un couple interdit donne `409` quel que soit le rôle.

| Situation | Statut HTTP | Code déduit par le frontend |
|---|---|---|
| Transition absente de la matrice | `409` | `TICKET_TRANSITION_INVALID` |
| Rôle ou propriétaire non autorisé | `403` | `FORBIDDEN` |
| Ticket inconnu (prévu, hors domaine) | `404` | `NOT_FOUND` |
| Jeton absent ou invalide | `401` | `UNAUTHORIZED` |

Message d'une transition illégale : `transition invalide : EN_ATTENTE -> TERMINE (attendu : APPELE, ABSENT)`. Le mot `transition` en minuscules est nécessaire au frontend.

## 5. Invariants déjà imposés par la base (migration `0001`)

| Invariant | Mécanisme |
|---|---|
| `status` ne prend que les 5 valeurs | `CHECK` sur `tickets.status` |
| Une seule consultation en cours par médecin et par jour | index unique partiel `uq_one_consultation` (`WHERE status = 'EN_CONSULTATION'`) |
| Un seul ticket actif par patient et par jour | index unique partiel `uq_active_patient_ticket` (`status IN ('EN_ATTENTE','APPELE','EN_CONSULTATION')`) |
| Numéro de ticket unique par jour | contrainte `uq_ticket_day_sequence` sur `(day_id, sequence)` |

## 6. Concurrence (prévue, service des tickets)

Deux utilisateurs peuvent agir sur le même ticket en même temps (par exemple la secrétaire marque absent pendant que le médecin démarre). La transition doit être **atomique** : lire l'état courant et le modifier dans la même transaction, avec verrou de ligne ou `UPDATE ... WHERE id = :id AND status = :état_attendu` suivi du contrôle du nombre de lignes modifiées. Si aucune ligne n'est modifiée, répondre `409`. Le contrôle du frontend ne sert qu'à masquer les boutons ; il ne remplace pas ce contrôle serveur.
