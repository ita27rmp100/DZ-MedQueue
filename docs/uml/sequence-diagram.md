# DZ-MedQueue — Diagramme de séquence : prise de ticket (dont urgence) et recalcul

> **Statut** : conception. Les requêtes, rôles et codes d'erreur reprennent le contrat du frontend (`frontend/src/services/clinicService.js`, `frontend/src/mocks/mockBackend.js`). Le backend de cette route n'est pas encore implémenté (carte #22) ; les contraintes de base de données citées existent déjà (migration `0001_initial_schema`).

Flux critique choisi (cahier des charges) : prise d'un ticket, avec insertion en tête de file lorsque le motif est `URGENCE`, et recalcul des heures estimées. Le même flux sert au patient (ticket pour lui-même) et à la secrétaire (ticket pour un patient de passage ou une urgence, avec `patientId`).

## 1. Diagramme

```mermaid
sequenceDiagram
    autonumber
    actor U as Patient ou Secrétaire
    participant FE as Frontend React (Vercel)
    participant API as API FastAPI (Render)
    participant DB as PostgreSQL (Supabase)

    U->>FE: Choisit le médecin et le motif (CONTROLE, CONSULTATION ou URGENCE)
    FE->>API: POST /tickets (doctorId, specialtyId, reasonKey, patientId si secrétaire) + Bearer JWT
    API->>API: Vérifier le JWT et le rôle

    alt Jeton absent ou invalide
        API-->>FE: 401 UNAUTHORIZED
    else Rôle non autorisé
        API-->>FE: 403 FORBIDDEN
    else Données invalides (motif ou patient inconnu)
        API-->>FE: 422 VALIDATION_ERROR
    else Requête valide
        API->>DB: BEGIN puis SELECT de la journée au statut OUVERTE
        DB-->>API: journée ouverte ou aucune ligne

        alt Aucune journée ouverte
            API->>DB: ROLLBACK
            API-->>FE: 409 DAY_NOT_OPEN
        else Journée ouverte
            API->>DB: Attribuer sequence sous verrou (unique par jour)
            API->>DB: INSERT du ticket (status EN_ATTENTE, is_emergency selon le motif)

            alt Le patient a déjà un ticket actif ce jour (uq_active_patient_ticket)
                DB-->>API: violation d'unicité
                API->>DB: ROLLBACK
                API-->>FE: 409 CONFLICT
            else Insertion réussie
                DB-->>API: ticket créé
                API->>DB: SELECT des tickets actifs du médecin pour la journée
                DB-->>API: file courante
                API->>API: estimate() : urgences d'abord, puis created_at, calcul en cascade

                opt Motif URGENCE
                    Note over API: Le ticket prend la tête de la file d'attente.<br/>Les heures estimées des tickets suivants sont décalées.
                end

                API->>DB: COMMIT
                API-->>FE: 201 ticket (number, status, estimatedAt, patientsAhead)
                FE->>FE: Générer le QR code localement (identifiant du ticket seul)
                FE-->>U: Afficher le ticket, la position et l'heure estimée
            end
        end
    end

    loop Toutes les 6 secondes tant que l'onglet est visible
        FE->>API: GET /tickets
        API->>DB: SELECT des tickets visibles par l'appelant
        DB-->>API: tickets
        API-->>FE: tickets avec estimatedAt et patientsAhead recalculés
    end
```

## 2. Cas alternatifs et erreurs

| Cas | Réponse | Origine |
|---|---|---|
| Pas de jeton ou jeton expiré | `401 UNAUTHORIZED` | JWT |
| Rôle non autorisé à créer ce ticket | `403 FORBIDDEN` | RBAC |
| Motif inconnu, patient inconnu | `422 VALIDATION_ERROR` | validation |
| Aucune journée ouverte | `409 DAY_NOT_OPEN` | règle métier (déjà dans le mock) |
| Le patient a déjà un ticket actif ce jour | `409 CONFLICT` | index unique partiel `uq_active_patient_ticket` |

Les codes `DAY_NOT_OPEN` et `VALIDATION_ERROR` sont ceux du mock. Avec l'API réelle, le frontend ne voit que le statut HTTP et le texte `detail` : il déduit `CONFLICT` pour tout `409` et `VALIDATION_ERROR` pour `422`. Pour que l'interface affiche le message précis « journée non ouverte », le backend doit renvoyer `detail = "DAY_NOT_OPEN"` et le frontend doit reconnaître ce texte (voir `errors.js`).

## 3. Gestion de la concurrence

- **Numérotation** : deux créations simultanées ne peuvent pas obtenir le même numéro, grâce à l'attribution de `sequence` sous verrou et à la contrainte `uq_ticket_day_sequence` sur `(day_id, sequence)`.
- **Double ticket** : deux requêtes simultanées du même patient ne créent qu'un ticket, car la seconde viole `uq_active_patient_ticket` et reçoit `409`.
- **Cohérence de l'estimation** : l'insertion et la lecture de la file se font dans la même transaction, donc l'heure renvoyée tient compte du ticket qui vient d'être créé.

## 4. Temps réel

Le « temps réel » est du **polling** toutes les 6 secondes (`useLiveQueue`, onglet masqué ignoré), pas des WebSockets. Les patients déjà en file voient leur nouvelle heure estimée au prochain rafraîchissement, après une urgence ou un absent. Ce choix est cohérent avec l'hébergement gratuit : Render met le service en veille, et le frontend affiche un message d'attente après 3 secondes si l'API démarre à froid.
