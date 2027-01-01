# DZ-MedQueue — Diagramme d'états-transitions : cycle de vie d'un `Ticket`

> **Statut** : implémenté. La machine à états vit dans `backend/app/domain/ticket_state_machine.py` (module pur, carte #23). Elle n'accède ni à la base, ni à la session SQLAlchemy, ni à une route HTTP, ni à l'horloge : l'appelant fournit l'horodatage UTC `at`, et `plan_transition` renvoie un `TransitionPlan` immuable que le service applique dans sa transaction.
>
> Les routes/service sont en place (cartes #22) : création `POST /tickets` (22.2), transition `PATCH /tickets/{id}/status` (22.3), passage en `ABSENT` à la fermeture de journée (22.4). L'estimation en cascade (#24.1-#24.2) et le retard `PATCH /tickets/{id}/delay` (#24.3) sont implémentés.
>
> Référence contractuelle : `frontend/src/utils/ticketStateMachine.js` et `frontend/src/mocks/mockBackend.js` (graphe, rôles et horodatages identiques ; la garde de propriété du médecin est un renforcement volontaire du backend).

## 1. Diagramme

```mermaid
stateDiagram-v2
    [*] --> EN_ATTENTE : POST /tickets\n(patient pour lui-même, ou secrétaire)\n[doctor existe ; patient existe (secrétaire) ;\n journée OUVERTE ; pas de ticket actif patient/jour ;\n séquence globale max+1, plancher 2401]

    EN_ATTENTE --> APPELE : Secrétaire ou médecin (propriétaire)\n[PATCH /tickets/{id}/status {status:APPELE} ;\n journée OUVERTE ; timestamp called_at = at]
    EN_ATTENTE --> ABSENT : Secrétaire ou médecin (propriétaire)\n[PATCH /tickets/{id}/status {status:ABSENT} ;\n journée OUVERTE ; absence_marked_at = at]

    APPELE --> EN_CONSULTATION : Médecin (propriétaire)\n[PATCH /tickets/{id}/status {status:EN_CONSULTATION} ;\n journée OUVERTE ; aucune autre consultation active\n pour ce médecin ce jour ; consultation_started_at = at]
    APPELE --> ABSENT : Secrétaire ou médecin (propriétaire)\n[PATCH /tickets/{id}/status {status:ABSENT} ;\n journée OUVERTE ; absence_marked_at = at]

    EN_CONSULTATION --> TERMINE : Médecin (propriétaire)\n[PATCH /tickets/{id}/status {status:TERMINE} ;\n journée OUVERTE ; completed_at = at]

    EN_ATTENTE --> EN_ATTENTE : PATCH /tickets/{id}/delay {delay_minutes:n}\n[secrétaire ou médecin propriétaire ; journée OUVERTE ;\nn total 0..120 (remplacement) ; recalcul estimations]
    APPELE --> APPELE : PATCH /tickets/{id}/delay {delay_minutes:n}\n[secrétaire ou médecin propriétaire ; journée OUVERTE ;\nn total 0..120 (remplacement) ; recalcul estimations]
    EN_CONSULTATION --> EN_CONSULTATION : PATCH /tickets/{id}/delay {delay_minutes:n}\n[secrétaire ou médecin propriétaire ; journée OUVERTE ;\nn total 0..120 (remplacement) ; recalcul estimations]

    TERMINE --> [*]
    ABSENT --> [*]

    note right of EN_ATTENTE
        Statut initial à la création.
        doctorId fourni ; specialty dérivée du docteur.
        delay_minutes = 0, timestamps métier = null.
        Un seul ticket actif par (patient, journée)
        (EN_ATTENTE, APPELE, EN_CONSULTATION).
    end note

    note right of APPELE
        Le patient a été appelé.
        Le médecin propriétaire peut démarrer
        la consultation ou marquer absent.
        Le retard est modifiable (total 0..120).
    end note

    note right of EN_CONSULTATION
        Un seul ticket EN_CONSULTATION à la fois
        par médecin et par journée (contrainte SQL
        + garde service).
        Seul le médecin propriétaire termine.
        Le retard est modifiable (total 0..120).
    end note
```

> Note de lecture : le diagramme d'états UML pur ne porte normalement pas d'auto-transition pour une mutation de donnée sans changement d'état. L'auto-transition `PATCH /delay` est montrée ici explicitement pour rendre visible la règle métier #24 (retard modifiable sur statuts actifs, total remplacement, recalcul en cascade) ; elle ne modifie pas `status`.

## 2. Transitions autorisées

Source : `TRANSITIONS` (`ticket_state_machine.py`) / miroir `ALLOWED_TRANSITIONS` (frontend). La garde de propriété médecin est appliquée par le domaine/service (`doctor_id` du ticket == acteur).

| État courant | Cible | Rôle(s) autorisé(s) | Garde / effet |
|---|---|---|---|
| `EN_ATTENTE` | `APPELE` | `SECRETARY`, `DOCTOR` (propriétaire) | journée OUVERTE ; pose `called_at = at` |
| `EN_ATTENTE` | `ABSENT` | `SECRETARY`, `DOCTOR` (propriétaire) | journée OUVERTE ; pose `absence_marked_at = at` |
| `APPELE` | `EN_CONSULTATION` | `DOCTOR` (propriétaire) | journée OUVERTE ; aucune autre consultation active pour ce médecin/jour ; pose `consultation_started_at = at` |
| `APPELE` | `ABSENT` | `SECRETARY`, `DOCTOR` (propriétaire) | journée OUVERTE ; pose `absence_marked_at = at` |
| `EN_CONSULTATION` | `TERMINE` | `DOCTOR` (propriétaire) | journée OUVERTE ; pose `completed_at = at` |
| `TERMINE` | — | — | état final |
| `ABSENT` | — | — | état final |

Toute autre transition (y compris vers le même statut via PATCH status) : `409 TRANSITION_NOT_ALLOWED`. Rôle autorisé mais mauvais médecin propriétaire : `403 FORBIDDEN`.

Mutation hors machine d'états (endpoint dédié) :

| Endpoint | Statuts autorisés | Rôle(s) | Garde / effet |
|---|---|---|---|
| `PATCH /tickets/{id}/delay` body `{"delay_minutes": n}` | `EN_ATTENTE`, `APPELE`, `EN_CONSULTATION` | `SECRETARY`, `DOCTOR` (propriétaire) | journée OUVERTE ; `n` entier total 0..120 (remplacement) ; statut final (`TERMINE`/`ABSENT`) => `409 TICKET_NOT_DELAYABLE` ; pose `delay_minutes = n` ; recalcul des estimations en cascade |

## 3. Gardes structurelles (hors graphe d'états)

- **Journée ouverte** : création, transition de statut et saisie de retard refusées si la journée cible n'est pas `OUVERTE` (`409 DAY_NOT_OPEN`).
- **Un seul ticket actif par patient et par journée** : index unique partiel sur `(patient_id, day_id)` quand le statut est dans (`EN_ATTENTE`, `APPELE`, `EN_CONSULTATION`). Violation => `409 TICKET_ALREADY_ACTIVE` (mappée aussi sur contrainte DB).
- **Une seule consultation en cours par médecin et par journée** : index unique partiel sur `(doctor_id, day_id)` quand `status = EN_CONSULTATION`, plus garde service en conflit => `409 CONSULTATION_IN_PROGRESS`.
- **Création** : rôle `DOCTOR` refusé ; patient limité à lui-même (sinon 403) ; urgence (`URGENCE`) refusée au patient (403) ; `patient_id` requis côté secrétaire ; `doctor`/`patient` introuvable => 404.
- **Retard** : patient refusé (403 avant lecture ticket) ; docteur non propriétaire refusé (403) ; corps invalide => 422 ; total remplacement (10 puis 20 => 20, pas 30).
- **Séquence** : globale (toutes journées), plancher 2401, `max+1` sous verrou de la journée ouverte.
- **Estimation (#24)** : `estimated_at`/`estimated_wait_minutes` recalculés à chaque lecture/mutation qui renvoie la file (fonction pure, file complète par jour+médecin, `now` injecté). Journée non ouverte : pas de recalcul live (`estimated_at/wait=None`, `queueProgress` statique, durée standard conservée).

## 4. Effets de bord par endpoint

| Endpoint | Effet |
|---|---|
| `POST /tickets` | crée le ticket (`EN_ATTENTE`, `delay_minutes=0`, timestamps null), calcule/renvoie les estimations de la file |
| `PATCH /tickets/{id}/status` | applique la transition + timestamp métier, recalcule/renvoie les estimations |
| `PATCH /tickets/{id}/delay` | remplace `delay_minutes` (0..120), recalcule/renvoie les estimations (les suivants sont décalés) |
| `PATCH /days/{id}/close` | passe les tickets `EN_ATTENTE`/`APPELE` restants en `ABSENT` avec `absence_marked_at` |
| `GET /tickets` / `GET /bootstrap` | lecture seule, calcule les estimations à la volée (pas de persistance d'estimation) |
