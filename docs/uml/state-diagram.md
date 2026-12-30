# DZ-MedQueue — Diagramme d'états-transitions : cycle de vie d'un `Ticket`

> **Statut** : conception conforme au cahier des charges (contrainte métier ii) et au code existant. La machine à états du **frontend** est implémentée (`frontend/src/utils/ticketStateMachine.js`, testée). La machine à états du **backend** n'est pas encore implémentée (carte #23) ; la base impose déjà les valeurs autorisées et trois invariants (migration `0001_initial_schema`).

## 1. Diagramme

```mermaid
stateDiagram-v2
    [*] --> EN_ATTENTE : créer le ticket [journée OUVERTE, aucun ticket actif pour ce patient]

    EN_ATTENTE --> APPELE : appeler() [rôle SECRETARY]
    EN_ATTENTE --> ABSENT : marquerAbsent() [rôle SECRETARY]

    APPELE --> EN_CONSULTATION : demarrer() [rôle DOCTOR du ticket, aucune consultation en cours pour ce médecin]
    APPELE --> ABSENT : marquerAbsent() [rôle SECRETARY]

    EN_CONSULTATION --> TERMINE : terminer() [rôle DOCTOR du ticket]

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

## 2. Matrice des transitions

Ligne = état courant, colonne = état demandé. Tout couple absent de la liste « autorisée » est **interdit** et rejeté.

| De \ Vers | `EN_ATTENTE` | `APPELE` | `EN_CONSULTATION` | `TERMINE` | `ABSENT` |
|---|:---:|:---:|:---:|:---:|:---:|
| `EN_ATTENTE` | – | autorisée | interdite | interdite | autorisée |
| `APPELE` | interdite | – | autorisée | interdite | autorisée |
| `EN_CONSULTATION` | interdite | interdite | – | autorisée | interdite |
| `TERMINE` (final) | interdite | interdite | interdite | – | interdite |
| `ABSENT` (final) | interdite | interdite | interdite | interdite | – |

Cette matrice est identique à `ALLOWED_TRANSITIONS` dans `ticketStateMachine.js`.

## 3. Événements, gardes et effets

| Transition | Événement | Garde | Effet sur le ticket |
|---|---|---|---|
| création → `EN_ATTENTE` | `POST /tickets` | une journée `OUVERTE` existe ; le patient n'a pas déjà un ticket actif ce jour | `status = EN_ATTENTE`, `sequence` attribuée, `created_at` |
| `EN_ATTENTE` → `APPELE` | `PATCH /tickets/{id}/status` | rôle `SECRETARY` | `called_at` renseigné |
| `APPELE` → `EN_CONSULTATION` | `PATCH /tickets/{id}/status` | rôle `DOCTOR` du ticket ; pas d'autre ticket `EN_CONSULTATION` pour ce médecin ce jour | `consultation_started_at` renseigné |
| `EN_CONSULTATION` → `TERMINE` | `PATCH /tickets/{id}/status` | rôle `DOCTOR` du ticket | `completed_at` renseigné |
| `EN_ATTENTE` ou `APPELE` → `ABSENT` | `PATCH /tickets/{id}/status` | rôle `SECRETARY` | `absence_marked_at` renseigné ; recalcul en cascade des suivants |

## 4. Réponses d'erreur

Le backend renvoie toujours un corps `{"detail": "<texte>"}` (classe `AppError`, `backend/app/core/errors.py`). Le frontend en déduit un code (`frontend/src/utils/errors.js`) :

| Situation | Statut HTTP | Code déduit par le frontend |
|---|---|---|
| Transition absente de la matrice | `409` | `TICKET_TRANSITION_INVALID`, **seulement si** `detail` contient le mot `transition` en minuscules |
| Rôle non autorisé pour cette transition | `403` | `FORBIDDEN` |
| Ticket inconnu | `404` | `NOT_FOUND` |
| Jeton absent ou invalide | `401` | `UNAUTHORIZED` |

Pour une transition illégale, le texte de `detail` doit donc contenir `transition` (par exemple « Illegal ticket transition EN_ATTENTE -> TERMINE »). Sans ce mot, l'interface affiche le message générique de conflit.

## 5. Invariants déjà imposés par la base (migration `0001`)

| Invariant | Mécanisme |
|---|---|
| `status` ne prend que les 5 valeurs | `CHECK` sur `tickets.status` |
| Une seule consultation en cours par médecin et par jour | index unique partiel `uq_one_consultation` (`WHERE status = 'EN_CONSULTATION'`) |
| Un seul ticket actif par patient et par jour | index unique partiel `uq_active_patient_ticket` (`status IN ('EN_ATTENTE','APPELE','EN_CONSULTATION')`) |
| Numéro de ticket unique par jour | contrainte `uq_ticket_day_sequence` sur `(day_id, sequence)` |

## 6. Concurrence (à implémenter, carte #23)

Deux utilisateurs peuvent agir sur le même ticket en même temps (par exemple la secrétaire marque absent pendant que le médecin démarre). La transition doit être **atomique** : lire l'état courant et le modifier dans la même transaction, avec verrou de ligne ou `UPDATE ... WHERE id = :id AND status = :état_attendu` suivi du contrôle du nombre de lignes modifiées. Si aucune ligne n'est modifiée, répondre `409`. Le contrôle du frontend ne sert qu'à masquer les boutons ; il ne remplace pas ce contrôle serveur.
