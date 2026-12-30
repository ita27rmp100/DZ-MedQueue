# DZ-MedQueue — Conception de la base de données et diagramme de classes

Référence contractuelle : `origin/integrate-frontend` (`mocks/seedData.js`, `mocks/mockBackend.js`, `mocks/specialties.csv`, `utils/constants.js`).

> **Statut** : conception validée before implémentation. Les **méthodes** indiquées « prévu » dans le diagramme seront implémentées aux étapes 4 à 7 ; elles ne sont pas encore dans le code. La machine à états des tickets est implémentée dans `backend/app/domain/ticket_state_machine.py` : voir [ticket-state-machine.md](ticket-state-machine.md).

## 1. Entités

| Entité | Décision | Justification |
|---|---|---|
| `User` | Conservée | Authentification, rôle (`PATIENT`/`SECRETARY`/`DOCTOR`), `password_hash`, liens vers `Patient` ou `Doctor`. |
| `Doctor` | Conservée | Profil clinique (`specialty_id`, `room`) distinct du compte de connexion : le frontend expose `doctors[]` et `user.doctorId`. |
| `Specialty` | Conservée | Import du CSV (`code`, `name_fr`, `name_ar`, `default_reason`, `duration_minutes`). |
| `ConsultationDay` | Conservée | Journée commune au cabinet (`date`, `status`, `opened_at`, `closed_at`, `opened_by`). |
| `Ticket` | Conservée | File par médecin, numérotation, statut, horodatages, retard. |
| `Patient` | Ajoutée | La secrétaire crée des tickets pour des patients sans compte (urgence / passage) : `patients[]` du `/bootstrap` et `EmergencyTicketForm`. `tickets.patient_id` et `users.patient_id` exigent une cible stable. |
| `Clinic` | Non ajoutée | Cabinet unique, informations statiques (`id`, `name`, `address`, `phone`) renvoyées depuis des constantes dans `/bootstrap` ; pas de CRUD ni de clé étrangère. |

Convention : **PK `UUID`** pour toutes les tables (`uuid.uuid4()` côté ORM, `gen_random_uuid()` côté serveur), horodatages `TIMESTAMPTZ` UTC, `created_at NOT NULL DEFAULT now()`.

## 2. Attributs, types PostgreSQL, nullabilité, défauts

### `patients`
| Colonne | Type | Null | Défaut |
|---|---|---|---|
| `id` | `uuid` PK | NON | `gen_random_uuid()` |
| `full_name` | `varchar(120)` | NON | — |
| `phone` | `varchar(32)` | NON | `''` |
| `created_at` | `timestamptz` | NON | `now()` |

### `specialties`
| Colonne | Type | Null | Défaut |
|---|---|---|---|
| `id` | `uuid` PK | NON | `gen_random_uuid()` |
| `code` | `varchar(16)` UNIQUE | NON | — |
| `name_fr` | `varchar(120)` | NON | — |
| `name_ar` | `varchar(120)` | NON | — |
| `default_reason` | `varchar(20)` | NON | — |
| `default_duration_minutes` | `smallint` | NON | — |

### `doctors`
| Colonne | Type | Null | Défaut |
|---|---|---|---|
| `id` | `uuid` PK | NON | `gen_random_uuid()` |
| `full_name` | `varchar(120)` | NON | — |
| `specialty_id` | `uuid` FK → `specialties.id` | NON | — |
| `room` | `varchar(60)` | NON | `''` |
| `created_at` | `timestamptz` | NON | `now()` |

### `users`
| Colonne | Type | Null | Défaut |
|---|---|---|---|
| `id` | `uuid` PK | NON | `gen_random_uuid()` |
| `full_name` | `varchar(120)` | NON | — |
| `email` | `varchar(255)` | NON | — |
| `password_hash` | `varchar(255)` | NON | — |
| `role` | `varchar(20)` | NON | — |
| `patient_id` | `uuid` FK → `patients.id` | OUI | `NULL` |
| `doctor_id` | `uuid` FK → `doctors.id` | OUI | `NULL` |
| `created_at` | `timestamptz` | NON | `now()` |

`email` est normalisé en minuscules à l'écriture et protégé par un index unique fonctionnel `lower(email)`. Seul `password_hash` est stocké.

### `consultation_days`
| Colonne | Type | Null | Défaut |
|---|---|---|---|
| `id` | `uuid` PK | NON | `gen_random_uuid()` |
| `date` | `date` UNIQUE | NON | — |
| `status` | `varchar(20)` | NON | `'PLANIFIEE'` |
| `opened_at` | `timestamptz` | OUI | `NULL` |
| `closed_at` | `timestamptz` | OUI | `NULL` |
| `opened_by` | `uuid` FK → `users.id` | OUI | `NULL` |

`label` n'est pas stocké : il est dérivé de `status` à la lecture.

### `tickets`
| Colonne | Type | Null | Défaut |
|---|---|---|---|
| `id` | `uuid` PK | NON | `gen_random_uuid()` |
| `sequence` | `integer` (`> 0`, unique par jour) | NON | — |
| `number` | `varchar(16)` **générée** | NON | `'MQ-' \|\| sequence::text` |
| `day_id` | `uuid` FK → `consultation_days.id` | NON | — |
| `patient_id` | `uuid` FK → `patients.id` | NON | — |
| `doctor_id` | `uuid` FK → `doctors.id` | NON | — |
| `specialty_id` | `uuid` FK → `specialties.id` | NON | — |
| `reason_key` | `varchar(20)` | NON | — |
| `status` | `varchar(20)` | NON | `'EN_ATTENTE'` |
| `is_emergency` | `boolean` **générée** | NON | `reason_key = 'URGENCE'` |
| `delay_minutes` | `integer` (`0..120`) | NON | `0` |
| `created_at` | `timestamptz` | NON | `now()` |
| `called_at` | `timestamptz` | OUI | `NULL` |
| `consultation_started_at` | `timestamptz` | OUI | `NULL` |
| `completed_at` | `timestamptz` | OUI | `NULL` |
| `absence_marked_at` | `timestamptz` | OUI | `NULL` |

`specialty_id` est un instantané de la spécialité du médecin à la création du ticket. `number` et `is_emergency` sont des colonnes générées `STORED` (PostgreSQL ≥ 12) : elles ne peuvent pas diverger. Le départ de la séquence à `2401` est décidé par le service/seed, pas par la base.

## 3. Relations, cardinalités et suppression

Écriture UML : `A "x" --> "y" B` signifie `x` instance(s) de `A` pour `y` instances de `B`.

| Relation | Cardinalité | `ON DELETE` | Pourquoi |
|---|---|---|---|
| `Specialty` → `Doctor` | 1 → 0..* | `RESTRICT` | Pas de suppression de spécialité utilisée. |
| `Specialty` → `Ticket` | 1 → 0..* | `RESTRICT` | Instantané figé sur le ticket. |
| `Doctor` → `Ticket` | 1 → 0..* | `RESTRICT` | Historique conservé. |
| `Patient` → `Ticket` | 1 → 0..* | `RESTRICT` | Historique conservé. |
| `ConsultationDay` → `Ticket` | 1 → 0..* | `RESTRICT` | Aucun ticket orphelin. |
| `Patient` → `User` | 0..1 → 0..1 | `RESTRICT` | Patient de passage sans compte possible ; au plus un compte. |
| `Doctor` → `User` | 0..1 → 0..1 | `RESTRICT` | Médecin sans compte possible ; au plus un compte. |
| `User` → `ConsultationDay` (`opened_by`) | 0..1 → 0..* | `SET NULL` | Chaque journée a 0 ou 1 ouvreur ; un utilisateur peut ouvrir plusieurs journées. |

Aucune FK directe `User` → `Ticket` : les droits se vérifient en comparant `user.patient_id` / `user.doctor_id` aux colonnes du ticket, ce qui évite un cycle `users ↔ doctors/patients`.

## 4. Contraintes

| Contrainte | Implémentation |
|---|---|
| Email unique | `UNIQUE INDEX uq_users_email_lower ON users (lower(email))` |
| `(day_id, sequence)` unique | `UNIQUE (day_id, sequence)` |
| Une seule journée ouverte | `UNIQUE INDEX uq_one_open_day ON consultation_days ((true)) WHERE status = 'OUVERTE'` |
| Une journée par date | `UNIQUE (date)` |
| Une consultation en cours par médecin/jour | `UNIQUE INDEX uq_one_consultation ON tickets (day_id, doctor_id) WHERE status = 'EN_CONSULTATION'` |
| Un ticket actif par patient/jour | `UNIQUE INDEX uq_active_patient_ticket ON tickets (day_id, patient_id) WHERE status IN ('EN_ATTENTE','APPELE','EN_CONSULTATION')` |
| Valeurs autorisées | `CHECK` : `users.role ∈ {PATIENT,SECRETARY,DOCTOR}` ; `consultation_days.status ∈ {PLANIFIEE,OUVERTE,FERMEE}` ; `tickets.status ∈ {EN_ATTENTE,APPELE,EN_CONSULTATION,TERMINE,ABSENT}` ; `tickets.reason_key ∈ {CONTROLE,CONSULTATION,URGENCE}` ; `specialties.default_reason ∈ {CONTROLE,CONSULTATION}` |
| Cohérence des rôles | `CHECK` sur `users` : `PATIENT` ⇒ `patient_id NOT NULL` et `doctor_id NULL` ; `DOCTOR` ⇒ `doctor_id NOT NULL` et `patient_id NULL` ; `SECRETARY` ⇒ les deux `NULL` |
| Cycle de vie d'une journée | `CHECK` : `PLANIFIEE` ⇒ `opened_at/closed_at NULL` ; `OUVERTE` ⇒ `opened_at NOT NULL, closed_at NULL` ; `FERMEE` ⇒ les deux `NOT NULL` |
| Plages | `sequence > 0`, `delay_minutes BETWEEN 0 AND 120`, `default_duration_minutes > 0` |

`VARCHAR + CHECK` est préféré aux `ENUM` PostgreSQL pour des migrations Alembic simples et réversibles.

## 5. Index (et requête servie)

PostgreSQL n'indexe pas automatiquement les clés étrangères : elles sont indexées explicitement.

| Index | Requête servie |
|---|---|
| `uq_users_email_lower ON users (lower(email))` | `WHERE lower(email) = :email` (login/inscription) + unicité |
| `uq_user_patient ON users (patient_id) WHERE patient_id IS NOT NULL` | Résolution `user → patientId` + unicité du compte |
| `uq_user_doctor ON users (doctor_id) WHERE doctor_id IS NOT NULL` | Résolution `user → doctorId` + unicité du compte |
| `uq_specialty_code ON specialties (code)` | Import CSV idempotent |
| `idx_doctors_specialty ON doctors (specialty_id)` | FK `specialty_id` : `SELECT ... FROM doctors WHERE specialty_id = :id` |
| `uq_day_date ON consultation_days (date)` | Création d'une journée (doublon) et tri |
| `uq_one_open_day ON consultation_days ((true)) WHERE status = 'OUVERTE'` | `getOpenDay()` |
| `idx_days_opened_by ON consultation_days (opened_by)` | FK `opened_by` |
| `uq_ticket_day_sequence ON tickets (day_id, sequence)` | Allocation de `sequence` sous verrou, tri par numéro, unicité |
| `idx_tickets_queue ON tickets (day_id, doctor_id, status, is_emergency DESC, created_at, sequence)` | Estimateur : `WHERE day_id=:d AND doctor_id=:doc AND status='EN_ATTENTE' ORDER BY is_emergency DESC, created_at, sequence` ; recherche de la consultation en cours ; filtre `stats` par `day_id` |
| `idx_tickets_doctor ON tickets (doctor_id, day_id, status)` | Visibilité `DOCTOR` (« sa propre file »), même sans filtre `day_id` |
| `idx_tickets_patient_created ON tickets (patient_id, created_at DESC)` | Visibilité `PATIENT` et historique |
| `uq_one_consultation ON tickets (day_id, doctor_id) WHERE status='EN_CONSULTATION'` | Invariant + départ de l'estimation |
| `uq_active_patient_ticket ON tickets (day_id, patient_id) WHERE status IN (...)` | Invariant + contrôle d'unicité |
| `idx_tickets_specialty ON tickets (specialty_id)` | FK `specialty_id` (jointure d'affichage) |

Il n'y a pas d'index dédié `(day_id, status)` : le préfixe `day_id` de `idx_tickets_queue` et `uq_ticket_day_sequence` suffisent à cette échelle. La recherche `ILIKE` n'utilise pas encore `pg_trgm`.

## 6. Stocké vs calculé

**Stocké** : identités, libellés, téléphones, salles, `password_hash`, rôles, statuts, `date`, horodatages, `sequence`, `delay_minutes`, `opened_by`, données du CSV. `number` et `is_emergency` sont stockés mais **générés** (non modifiables).

**Calculé à la lecture** :
- `estimatedAt` (**heure de début**), `estimatedWaitMinutes`, `patientsAhead`, `queueProgress`, `estimatedDurationMinutes` : fonction pure par `(day, doctor)`, départ = `now + temps restant de la consultation en cours + durée du patient appelé`, tri urgences → `created_at` → `sequence`, puis `curseur += durée + delay_minutes`. Durées : `CONTROLE = 10`, `CONSULTATION = 20`, `URGENCE = 10` (prioritaire). `default_duration_minutes` du CSV est documentaire.
- `day.stats` : `{total, waiting, called, inConsultation, completed, absent}` calculé sur les **tickets visibles par l'appelant**.
- `day.label`, `active_day_id`, `server_time`, `clinic`.
- Champs enrichis du ticket par jointures (sans N+1) : `patientName`, `patientPhone`, `doctorName`, `room`, `specialtyNameFr`, `specialtyNameAr`.

## 7. Correspondance colonnes → JSON camelCase

Objets en camelCase ; seules `access_token`, `active_day_id`, `server_time` et le corps `delay_minutes` restent snake_case.

| Objet | Correspondance |
|---|---|
| `user` | `id`, `full_name→fullName`, `email`, `role`, `patient_id→patientId`, `doctor_id→doctorId` ; `password_hash` jamais exposé |
| `specialty` | `id`, `code`, `name_fr→nameFr`, `name_ar→nameAr`, `default_reason→defaultReason`, `default_duration_minutes→defaultDurationMinutes` |
| `doctor` | `id`, `full_name→fullName`, `specialty_id→specialtyId`, `room` |
| `patient` | `id`, `full_name→fullName`, `phone` ; `patients` = `[]` sauf pour `SECRETARY` |
| `day` | `id`, `date`, `status`, `opened_at→openedAt`, `closed_at→closedAt`, `opened_by→openedBy` ; `label` et `stats` calculés |
| `ticket` | `id`, `number`, `sequence`, `day_id→dayId`, `patient_id→patientId`, `doctor_id→doctorId`, `specialty_id→specialtyId`, `reason_key→reasonKey`, `status`, `is_emergency→isEmergency`, `delay_minutes→delayMinutes`, `created_at→createdAt`, `called_at→calledAt`, `consultation_started_at→consultationStartedAt`, `completed_at→completedAt`, `absence_marked_at→absenceMarkedAt` ; champs calculés/joints §6 |

## 8. Limite connue

**Aucune route ne permet de créer un `Patient` sans compte `User`.** Les patients existants proviennent de `/auth/register` ou du seed ; la secrétaire ne peut sélectionner que ceux-là pour un ticket de passage ou d'urgence. Une future `POST /patients` serait nécessaire pour enregistrer un patient de passage à la réception sans lui créer de compte.

## 9. Diagramme de classes UML (Mermaid)

> Toutes les méthodes ci-dessous sont **prévues** (étapes 4 à 7), pas encore implémentées. Pour les transitions de `Ticket.status`, voir [ticket-state-machine.md](ticket-state-machine.md).

```mermaid
classDiagram
    class Patient {
        +uuid id PK
        +varchar full_name
        +varchar phone
        +timestamptz created_at
    }
    class Specialty {
        +uuid id PK
        +varchar code UK
        +varchar name_fr
        +varchar name_ar
        +varchar default_reason
        +smallint default_duration_minutes
        +importFromCsv(path) Specialty[] «prévu»
    }
    class Doctor {
        +uuid id PK
        +varchar full_name
        +uuid specialty_id FK
        +varchar room
        +timestamptz created_at
    }
    class User {
        +uuid id PK
        +varchar full_name
        +varchar email UK
        +varchar password_hash
        +varchar role
        +uuid patient_id FK
        +uuid doctor_id FK
        +timestamptz created_at
        +register(fullName, email, password, phone) User «prévu»
        +authenticate(email, password) User «prévu»
    }
    class ConsultationDay {
        +uuid id PK
        +date date UK
        +varchar status
        +timestamptz opened_at
        +timestamptz closed_at
        +uuid opened_by FK
        +create(date, user) ConsultationDay «prévu»
        +open(user) ConsultationDay «prévu»
        +close(user) ConsultationDay «prévu»
        +stats(visibleTickets) dict «prévu»
    }
    class Ticket {
        +uuid id PK
        +integer sequence
        +varchar number «générée»
        +uuid day_id FK
        +uuid patient_id FK
        +uuid doctor_id FK
        +uuid specialty_id FK
        +varchar reason_key
        +varchar status
        +boolean is_emergency «générée»
        +integer delay_minutes
        +timestamptz created_at
        +timestamptz called_at
        +timestamptz consultation_started_at
        +timestamptz completed_at
        +timestamptz absence_marked_at
        +create(payload, user, openDay) Ticket «prévu»
        +transition(targetStatus, user) Ticket «prévu»
        +setDelay(minutes, user) Ticket «prévu»
        +estimate(now, doctorTickets) dict «prévu»
    }

    Specialty "1" --> "0..*" Doctor : specialite
    Specialty "1" --> "0..*" Ticket : instantane
    Doctor "1" --> "0..*" Ticket : file
    Patient "1" --> "0..*" Ticket : titulaire
    ConsultationDay "1" --> "0..*" Ticket : journee
    Patient "0..1" --> "0..1" User : compte
    Doctor "0..1" --> "0..1" User : compte
    User "0..1" --> "0..*" ConsultationDay : opened_by
```
