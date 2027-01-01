# DZ-MedQueue — Diagramme de séquence : prise de ticket, transition, retard et recalcul

> **Statut** : implémenté. La création/liste/bootstrap/transitions sont en place (cartes #22) et l'estimation en cascade + le retard sont implémentés (cartes #24.1-#24.3). Les requêtes, rôles et codes d'erreur reprennent le contrat du frontend (`frontend/src/services/clinicService.js`) et le code backend (`app/api/routes/tickets.py`, `app/services/ticket_service.py`).

Point clé #24 : `estimated_at` / `estimated_wait_minutes` / `queue_progress` ne sont **pas stockés**. Ils sont recalculés à chaque lecture/mutation qui renvoie la file (`GET /tickets`, `GET /bootstrap`, `POST /tickets`, `PATCH /tickets/{id}/status`, `PATCH /tickets/{id}/delay`) via la fonction pure `compute_queue_estimates(..., now=horloge_serveur)` sur la **file complète** de la journée (tous statuts, tous médecins), même si l'appelant ne voit qu'un sous-ensemble.

## 1. Prise de ticket (POST /tickets) + recalcul

La séquence est **globale** (toutes journées) : `max(sequence)+1`, plancher 2401, calculée sous verrou de la journée ouverte.

```mermaid
sequenceDiagram
    autonumber
    actor U as Patient ou Secrétaire
    participant FE as Frontend React (Vercel)
    participant API as API FastAPI (Render)
    participant DB as PostgreSQL (Supabase)

    U->>FE: Choisit le médecin et le motif (CONTROLE, CONSULTATION ou URGENCE)
    FE->>API: POST /tickets (doctorId, reasonKey, specialtyId ignoré) + patientId (secrétaire) + JWT

    alt JWT absent / invalide / expiré
        API-->>FE: 401 UNAUTHORIZED
    else Rôle non autorisé (médecin, ou patient sur ticket d'autrui / urgence)
        API-->>FE: 403 FORBIDDEN
    else Corps invalide (doctorId absent, reasonKey hors enum)
        API-->>FE: 422 Validation error
    else Rôle autorisé
        API->>DB: Vérifier docteur + patient cible (secrétaire) et dériver specialty_id depuis le docteur
        alt docteur/patient introuvable
            API-->>FE: 404 NOT_FOUND
        else OK
            API->>DB: Verrouiller la journée OUVERTE (FOR UPDATE)
            alt Pas de journée OUVERTE
                API-->>FE: 409 DAY_NOT_OPEN
            else Journée OUVERTE
                API->>DB: Vérifier absence de ticket actif du patient ce jour (partial unique)
                alt Ticket actif déjà existant
                    API-->>FE: 409 TICKET_ALREADY_ACTIVE
                else Pas de ticket actif
                    API->>DB: Calculer next_sequence = max(2401, max(sequence global)+1)
                    API->>DB: INSERT ticket (status=EN_ATTENTE, delay_minutes=0, is_emergency dérivé, timestamps null)
                    alt Conflit de concurrence (contrainte unique active/patient/jour ou séquence)
                        API-->>FE: 409 TICKET_ALREADY_ACTIVE
                    else INSERT OK
                        API->>DB: Relire la file complète du jour (tous statuts, tous médecins) + positions
                        API->>API: compute_queue_estimates(file complète, now) (journée OUVERTE)
                        Note over API: estimation pure en mémoire, pas de N+1, visibilité conservée
                        API-->>FE: 201 { ticket, tickets } (ticket créé + file visible avec estimations)
                        FE-->>U: Affiche le numéro et la place dans la file
                    end
                end
            end
        end
    end
```

## 2. Transition de statut (PATCH /tickets/{id}/status) + recalcul

```mermaid
sequenceDiagram
    autonumber
    actor S as Secrétaire ou Médecin
    participant FE as Frontend React (Vercel)
    participant API as API FastAPI (Render)
    participant DB as PostgreSQL (Supabase)

    S->>FE: Action (Appeler / Démarrer / Terminer / Absent)
    FE->>API: PATCH /tickets/{id}/status { status: cible } + JWT

    alt JWT absent / invalide / expiré
        API-->>FE: 401 UNAUTHORIZED
    else Rôle non autorisé (patient)
        API-->>FE: 403 FORBIDDEN
    else Corps invalide
        API-->>FE: 422 Validation error
    else Rôle autorisé
        API->>DB: Lire day_id du ticket (lookup léger)
        alt Ticket introuvable
            API-->>FE: 404 NOT_FOUND
        else Ticket trouvé
            API->>DB: Verrouiller la journée (FOR UPDATE)
            alt Journée absente
                API-->>FE: 404 NOT_FOUND
            else Journée non OUVERTE
                API-->>FE: 409 DAY_NOT_OPEN
            else Journée OUVERTE
                API->>DB: Verrouiller le ticket (FOR UPDATE, refresh état)
                alt Ticket introuvable après lock
                    API-->>FE: 404 NOT_FOUND
                else Ticket verrouillé
                    API->>API: plan_transition(état, cible, acteur, horodatage UTC)
                    alt Transition interdite / acteur non autorisé / médecin non propriétaire
                        API-->>FE: 409 TRANSITION_NOT_ALLOWED ou 403 FORBIDDEN
                    else Transition autorisée
                        alt Cible = EN_CONSULTATION et une autre consultation est active pour ce médecin ce jour
                            API-->>FE: 409 CONSULTATION_IN_PROGRESS
                        else Garde OK
                            API->>DB: UPDATE statut + timestamp métier (flush)
                            API->>DB: Relire la file complète du jour
                            API->>API: compute_queue_estimates(file complète, now)
                            API-->>FE: 200 { ticket, tickets } (file visible avec estimations recalculées)
                            FE-->>S: File/écran rafraîchis (absent/terminé sort de la file de calcul)
                        end
                    end
                end
            end
        end
    end
```

## 3. Saisie d'un retard (PATCH /tickets/{id}/delay) + recalcul

`delay_minutes` est un **total de remplacement** (0..120), corps snake_case `{"delay_minutes": n}`. Envoyer 10 puis 20 donne 20 (pas 30). Autorisé sur `EN_ATTENTE | APPELE | EN_CONSULTATION`.

```mermaid
sequenceDiagram
    autonumber
    actor S as Secrétaire ou Médecin
    participant FE as Frontend React (Vercel)
    participant API as API FastAPI (Render)
    participant DB as PostgreSQL (Supabase)

    S->>FE: Saisit un retard (minutes)
    FE->>API: PATCH /tickets/{id}/delay { delay_minutes: n } + JWT

    alt JWT absent / invalide / expiré
        API-->>FE: 401 UNAUTHORIZED
    else Rôle patient
        API-->>FE: 403 FORBIDDEN (avant toute lecture ticket)
    else Corps invalide (hors 0..120, champ manquant, extra, mauvais type)
        API-->>FE: 422 Validation error
    else Rôle secrétaire ou médecin
        API->>DB: Lire day_id du ticket (lookup léger)
        alt Ticket introuvable
            API-->>FE: 404 NOT_FOUND
        else Ticket trouvé
            API->>DB: Verrouiller la journée (FOR UPDATE)
            alt Journée absente
                API-->>FE: 404 NOT_FOUND
            else Journée non OUVERTE
                API-->>FE: 409 DAY_NOT_OPEN
            else Journée OUVERTE
                API->>DB: Verrouiller le ticket (FOR UPDATE, refresh état)
                alt Ticket introuvable après lock
                    API-->>FE: 404 NOT_FOUND
                else Ticket verrouillé
                    alt Médecin non propriétaire du ticket
                        API-->>FE: 403 FORBIDDEN
                    else Propriétaire / secrétaire
                        alt Statut non retardable (TERMINE / ABSENT)
                            API-->>FE: 409 TICKET_NOT_DELAYABLE
                        else Statut EN_ATTENTE / APPELE / EN_CONSULTATION
                            API->>DB: UPDATE delay_minutes = n (total, remplacement), flush
                            API->>DB: Relire la file complète du jour
                            API->>API: compute_queue_estimates(file complète, now)
                            Note over API: la durée du ticket retardé augmente de n et les suivants sont décalés en cascade
                            API-->>FE: 200 { ticket, tickets } (estimations recalculées)
                            FE-->>S: Heures estimées des suivants mises à jour
                        end
                    end
                end
            end
        end
    end
```

## 4. Règles de calcul (référence implémentée)

- Groupe de calcul : `(day_id, doctor_id)`. Journée non ouverte => pas de recalcul live (`estimated_at/wait=None`, `queueProgress` statique, durée standard conservée).
- Curseur de départ : `now + remaining(EN_CONSULTATION)` ; `remaining = max(0, consultation_started_at + (durée_standard + delay_minutes) - now)` ; `consultation_started_at` manquant => repli conservateur = durée totale depuis `now`.
- Puis consommation des tickets `APPELE` (ordre `called_at asc nulls last, created_at asc, sequence asc`), chacun avec sa durée totale.
- Puis tickets `EN_ATTENTE` triés par `is_emergency desc`, `created_at asc`, `sequence asc`.
- `estimated_at` = heure de **début** (début réel pour `EN_CONSULTATION`, début estimé pour `APPELE`/`EN_ATTENTE`). `estimated_wait_minutes` = `ceil` des secondes restantes, clampé >= 0 (0 pour `APPELE`/`EN_CONSULTATION`, `None` pour `TERMINE`/`ABSENT`).
- `queueProgress` : `TERMINE=100`, `APPELE/EN_CONSULTATION=0`, `EN_ATTENTE/ABSENT=None`.
- `estimated_duration_minutes` = durée standard du motif (jamais augmenté du retard).
- Aucune requête N+1 : calcul en mémoire sur les lignes déjà chargées pour la journée.
