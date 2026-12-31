# DZ-MedQueue — Diagramme de séquence : prise de ticket (dont urgence) et recalcul

> **Statut** : implémenté (prise de ticket, carte #22.2) pour la création/liste/bootstrap ; l'estimation en cascade reste **prévue (#24)**. Les requêtes, rôles et codes d'erreur reprennent le contrat du frontend (`frontend/src/services/clinicService.js`). Contraintes DB existantes (migration `0001_initial_schema`).

Flux critique : prise d'un ticket. Le même flux sert au patient (ticket pour lui-même) et à la secrétaire (ticket pour un patient existant, y compris urgence, avec `patientId`). La séquence est **globale** (toutes journées) : `max(sequence)+1`, plancher 2401, calculée sous verrou de la journée ouverte.

## 1. Diagramme

```mermaid
sequenceDiagram
    autonumber
    actor U as Patient ou Secrétaire
    participant FE as Frontend React (Vercel)
    participant API as API FastAPI (Render)
    participant DB as PostgreSQL (Supabase)

    U->>FE: Choisit le médecin et le motif (CONTROLE, CONSULTATION ou URGENCE)
    FE->>API: POST /tickets (doctorId, reasonKey, specialtyId ignoré, patientId si secrétaire) + Bearer JWT
    API->>API: Vérifier le JWT

    alt Jeton absent ou invalide
        API-->>FE: 401 UNAUTHORIZED
    else Rôle DOCTOR
        API-->>FE: 403 FORBIDDEN
    else Données invalides (motif / body)
        API-->>FE: 422 (validation)
    else Requête authentifiée (PATIENT ou SECRETARY)
        API->>API: Contrôles RBAC métier
        alt PATIENT: URGENCE demandée ou patientId != soi
            API-->>FE: 403 FORBIDDEN
        else SECRETARY: patientId manquant / patient inconnu
            API-->>FE: 404 NOT_FOUND
        else Médecin inconnu
            API-->>FE: 404 NOT_FOUND
        else Contrôles OK
            API->>DB: BEGIN + SELECT journée OUVERTE FOR UPDATE
            DB-->>API: journée ouverte ou aucune

            alt Aucune journée ouverte
                API->>DB: ROLLBACK
                API-->>FE: 409 DAY_NOT_OPEN
            else Journée ouverte (verrouillée)
                API->>API: spécialité = médecin.specialty_id (specialtyId client ignoré)
                API->>DB: SELECT max(sequence) global (tous tickets)
                API->>DB: vérif ticket actif patient/jour
                alt Le patient a déjà un ticket actif ce jour
                    API->>DB: ROLLBACK
                    API-->>FE: 409 TICKET_ALREADY_ACTIVE
                else Pas de ticket actif
                    API->>DB: INSERT ticket (status EN_ATTENTE, sequence globale, created_at UTC)
                    alt Conflit unicité (uq_active_patient_ticket / uq_ticket_day_sequence)
                        DB-->>API: IntegrityError
                        API->>DB: ROLLBACK
                        API-->>FE: 409 TICKET_ALREADY_ACTIVE
                    else Insertion réussie
                        API->>DB: SELECT file complète du jour (patientsAhead) + tickets visibilité bootstrap
                        DB-->>API: lignes
                        API->>API: calcul patientsAhead (file complète) ; estimation cascade prévue #24 (estimatedAt null)
                        API->>DB: COMMIT
                        API-->>FE: 201 {ticket, tickets} (visibilité /bootstrap)
                        FE->>FE: Générer le QR code localement (identifiant du ticket seul)
                        FE-->>U: Afficher le ticket, la position et l'heure estimée
                    end
                end
            end
        end
    end

    loop Toutes les 6 secondes tant que l'onglet est visible
        FE->>API: GET /tickets
        API->>DB: SELECT des tickets visibles par l'appelant
        DB-->>API: tickets
        API-->>FE: tickets avec patientsAhead (estimatedAt null tant que #24 non livré)
    end
```

## 2. Cas alternatifs et erreurs

| Cas | Réponse | Origine |
|---|---|---|
| Pas de jeton ou jeton expiré | `401 UNAUTHORIZED` | JWT |
| DOCTOR tente de créer / PATIENT crée une URGENCE / PATIENT crée pour autrui | `403 FORBIDDEN` | RBAC métier |
| Motif inconnu / body invalide | `422` | validation Pydantic |
| Patient (secrétaire) ou médecin inconnu | `404 NOT_FOUND` | règle métier |
| Aucune journée ouverte | `409 DAY_NOT_OPEN` | règle métier (journée verrouillée) |
| Le patient a déjà un ticket actif ce jour | `409 TICKET_ALREADY_ACTIVE` | pré-vérif + index unique partiel `uq_active_patient_ticket` |

Le backend renvoie `detail` explicite (`DAY_NOT_OPEN`, `TICKET_ALREADY_ACTIVE`, `FORBIDDEN`, `NOT_FOUND`, ...). Le frontend normalise ces codes (`errors.js`).

## 3. Gestion de la concurrence

- **Numérotation globale** : `max(sequence)+1` (plancher 2401) calculé sous `SELECT ... FOR UPDATE` sur la journée OUVERTE, donc sérialisé par la journée ouverte ; contrainte `uq_ticket_day_sequence` garde-fou.
- **Double ticket actif** : pré-vérif + contrainte `uq_active_patient_ticket` → 409 `TICKET_ALREADY_ACTIVE`.
- **Cohérence lecture** : insertion et construction de la réponse (`ticket` + `tickets` visibilité bootstrap) se font dans la même transaction.

## 4. Temps réel

Le « temps réel » est du **polling** toutes les 6 secondes (`useLiveQueue`, onglet masqué ignoré), pas des WebSockets. L'estimation en cascade/recalcul temps réel des `estimatedAt` reste **prévue (#24)** (pour l'instant `estimatedAt` est `null`, `patientsAhead` est calculé).
