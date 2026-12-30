# DZ-MedQueue — Machine à états des tickets (UML)

> **Statut** : implémentée dans `backend/app/domain/ticket_state_machine.py` (sous-étape 5.1). Ce module est **pur** : aucune base de données, aucune session SQLAlchemy, aucune route HTTP, aucune horloge système. L'horodatage UTC `at` est injecté par l'appelant ; `plan_transition` renvoie un `TransitionPlan` immuable que le futur service appliquera dans sa transaction.
>
> Référence contractuelle : `frontend/src/utils/ticketStateMachine.js` et `frontend/src/mocks/mockBackend.js` (graphe, rôles et horodatages alignés ; la garde de propriété médecin est un renforcement volontaire du backend).

## 1. Diagramme d'états-transitions (Mermaid)

```mermaid
stateDiagram-v2
    [*] --> EN_ATTENTE : création / created_at
    EN_ATTENTE --> APPELE : appel [SECRETARY] / called_at
    APPELE --> EN_CONSULTATION : démarrage [DOCTOR, actor.doctor_id = ticket.doctor_id] / consultation_started_at
    EN_CONSULTATION --> TERMINE : fin [DOCTOR, actor.doctor_id = ticket.doctor_id] / completed_at
    EN_ATTENTE --> ABSENT : absence [SECRETARY] / absence_marked_at
    APPELE --> ABSENT : absence [SECRETARY] / absence_marked_at
    TERMINE --> [*]
    ABSENT --> [*]

    note right of EN_ATTENTE
        Gardes prévues, appliquées par le service :
        - journée OUVERTE pour toute transition
        - aucune autre consultation EN_CONSULTATION
          pour ce médecin au démarrage
    end note
```

Légende : `événement [garde] / horodatage`. Les deux gardes de la note sont **prévues, appliquées par le service** (hors domaine pur 5.1) ; elles sont détaillées en §4.

## 2. Événements, gardes et horodatages appliqués par le domaine

| Événement | Depuis → Vers | Rôle requis | Garde de propriété | Horodatage écrit | Appelant |
|---|---|---|---|---|---|
| création | `[*]` → `EN_ATTENTE` | — (hors machine) | — | `created_at` | création du ticket (hors 5.1) |
| `appel` | `EN_ATTENTE` → `APPELE` | `SECRETARY` | aucune | `called_at` | `plan_transition` |
| `démarrage` | `APPELE` → `EN_CONSULTATION` | `DOCTOR` | `actor.doctor_id` et `ticket_doctor_id` non `NULL` et égaux | `consultation_started_at` | `plan_transition` |
| `fin` | `EN_CONSULTATION` → `TERMINE` | `DOCTOR` | idem | `completed_at` | `plan_transition` |
| `absence` | `EN_ATTENTE` → `ABSENT` | `SECRETARY` | aucune | `absence_marked_at` | `plan_transition` |
| `absence` | `APPELE` → `ABSENT` | `SECRETARY` | aucune | `absence_marked_at` | `plan_transition` |

- **« Ses patients »** : un compte `DOCTOR` est lié à un profil `Doctor` via `users.doctor_id` ; la propriété d'un ticket est définie par `tickets.doctor_id` (contrainte `ck_users_role_fk_consistent` : un `User` `DOCTOR` ne peut pas avoir `patient_id`). Si l'une des deux FK est `None`, le domaine refuse en **fail closed** avec `403 FORBIDDEN`.
- **Horodatages** : une seule colonne est produite par transition (`TIMESTAMP_FIELD_FOR_TARGET`), avec la valeur `at` injectée (UTC) ; `created_at` n'est jamais réécrit par une transition. Le domaine ne mute pas le ticket : il renvoie `TransitionPlan(target_status, timestamp_field, timestamp_at)`.
- **États terminaux** : `TERMINE` et `ABSENT` n'ont aucune transition sortante (`ALLOWED_TRANSITIONS = { TERMINE: (), ABSENT: () }`). `is_active_status` vrai pour `EN_ATTENTE`, `APPELE`, `EN_CONSULTATION` ; `is_terminal_status` vrai dès que la liste des successeurs est vide (donc aussi pour un statut inconnu).

## 3. Transitions interdites et codes d'erreur

L'ordre des contrôles est **transition d'abord (409), droits ensuite (403)**, fidèle à `mockBackend.transitionTicket` : toute paire hors graphe renvoie 409 quel que soit le rôle ; une paire légale avec un mauvais rôle ou un médecin non propriétaire renvoie 403.

| Catégorie | Paires concernées (sur les 5 statuts) | Résultat |
|---|---|---|
| Boucle sur soi-même | `EN_ATTENTE → EN_ATTENTE`, `APPELE → APPELE`, `EN_CONSULTATION → EN_CONSULTATION`, `TERMINE → TERMINE`, `ABSENT → ABSENT` | `409`, `detail` chaîne contenant `"transition"` |
| Retour arrière | `APPELE → EN_ATTENTE`, `EN_CONSULTATION → EN_ATTENTE`, `EN_CONSULTATION → APPELE` | idem |
| Saut d'étape | `EN_ATTENTE → EN_CONSULTATION`, `EN_ATTENTE → TERMINE`, `APPELE → TERMINE` | idem |
| Sortie d'un état terminal | `TERMINE → *` (5 cibles), `ABSENT → *` (5 cibles) | idem |
| Statut source ou cible inconnu | toute paire avec un statut absent de `TICKET_STATUSES` | idem (`allowed_next_states` renvoie `()` : fail closed) |

Au total, **20 des 25 paires** sont interdites et **5** sont autorisées.

- **409 — transition invalide** : `AppError(409, "transition invalide : {source} -> {cible} (attendu : {successeurs ou 'aucun'})")`. Le handler global renvoie `{"detail": "<chaîne>"}` ; `frontend/src/utils/errors.js` reconnaît la chaîne grâce au mot `"transition"` en minuscules et la mappe vers `TICKET_TRANSITION_INVALID`. Le nom du statut reste en majuscules pour la lisibilité.
- **403 — droits insuffisants** : `AppError(403, "FORBIDDEN")` sur une paire légale si `actor.role` ne correspond pas au rôle cible (`PATIENT` est refusé sur toute transition), ou si le médecin n'est pas propriétaire / une FK est absente.
- **404** (ticket absent) et la vérification de l'état de la journée relèvent de la couche service/route, absente du domaine pur 5.1.

## 4. Gardes prévues, appliquées par le service (hors 5.1)

Ces deux gardes **ne sont pas vérifiées par `app/domain`**, qui n'a accès ni à la journée ni aux autres tickets. Elles sont **prévues, appliquées par le service** lors de l'implémentation des routes de transition :

1. **Journée `OUVERTE` pour toute transition** : la journée du ticket (`tickets.day_id → consultation_days.status`) doit être `OUVERTE` ; sinon conflit (ex. `DAY_NOT_OPEN`, 409).
2. **Aucune autre consultation en cours pour ce médecin au démarrage** : avant `APPELE → EN_CONSULTATION`, vérifier qu'aucun ticket du même `(day_id, doctor_id)` n'est `EN_CONSULTATION` ; l'arbitre final en base est l'index partiel unique `uq_one_consultation` décrit dans `class-diagram.md` (§4).

La concurrence sera traitée comme pour les journées : `SELECT ... FOR UPDATE` sur le ticket (et la journée) côté service, puis contrôle des contraintes SQL en dernier rempart.
