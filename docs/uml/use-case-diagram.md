# DZ-MedQueue — Diagramme de cas d'utilisation

> **Statut** : conception. Les rôles et droits ci-dessous reprennent exactement le contrat du frontend (`frontend/src/utils/constants.js`, `frontend/src/mocks/mockBackend.js`, `frontend/src/routes/AppRoutes.jsx`). Le backend les appliquera aux étapes #20 à #23 ; il n'est pas encore implémenté.

## 1. Périmètre

Le MVP couvre un **cabinet unique** (voir `class-diagram.md` §1, entité `Clinic` non ajoutée). Le système a trois acteurs humains authentifiés par JWT :

| Acteur | Rôle en base (`users.role`) | Page d'accueil (frontend) |
|---|---|---|
| Patient | `PATIENT` | `/patient` |
| Secrétaire | `SECRETARY` | `/secretary` |
| Médecin | `DOCTOR` | `/doctor` |

## 2. Diagramme

```mermaid
flowchart LR
    P["«acteur»<br/>Patient"]
    S["«acteur»<br/>Secrétaire"]
    D["«acteur»<br/>Médecin"]

    subgraph SYS["Système DZ-MedQueue : périmètre du MVP"]
        UC0(["S'authentifier"])
        UC1(["Prendre un ticket à distance"])
        UC2(["Suivre sa position et son heure estimée"])
        UC3(["Créer une journée de consultation"])
        UC4(["Ouvrir ou clôturer la journée"])
        UC5(["Créer un ticket pour un patient<br/>(passage ou urgence)"])
        UC6(["Appeler le patient suivant"])
        UC7(["Marquer un patient absent"])
        UC8(["Signaler un retard"])
        UC9(["Démarrer la consultation"])
        UC10(["Terminer la consultation"])
        UC11(["Consulter la file en temps réel"])
        UC12(["Générer le ticket avec QR code"])
        UC13(["Recalculer les heures estimées<br/>en cascade"])
        UC14(["Valider la transition d'état du ticket"])
    end

    P --- UC0
    P --- UC1
    P --- UC2

    S --- UC0
    S --- UC3
    S --- UC4
    S --- UC5
    S --- UC6
    S --- UC7
    S --- UC8
    S --- UC11

    D --- UC0
    D --- UC9
    D --- UC10
    D --- UC11

    UC1 -.->|«include»| UC12
    UC5 -.->|«include»| UC12
    UC5 -.->|«include»| UC13
    UC7 -.->|«include»| UC13
    UC8 -.->|«include»| UC13
    UC6 -.->|«include»| UC14
    UC7 -.->|«include»| UC14
    UC9 -.->|«include»| UC14
    UC10 -.->|«include»| UC14
```

## 3. Description des cas d'utilisation

| Cas d'utilisation | Acteur | Page frontend | Endpoint | Carte backend |
|---|---|---|---|---|
| S'authentifier (inscription patient, connexion) | tous | `/login`, `/register` | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` | #20 |
| Créer une journée de consultation | Secrétaire | `/secretary/days` | `POST /consultation-days` | #21 |
| Ouvrir ou clôturer la journée | Secrétaire | `/secretary/days` | `POST /consultation-days/{id}/open`, `POST /consultation-days/{id}/close` | #21 |
| Prendre un ticket à distance | Patient | `/patient/tickets/new` | `POST /tickets` | #22 |
| Créer un ticket pour un patient (passage ou urgence) | Secrétaire | `/secretary/queue` | `POST /tickets` (avec `patientId`) | #22 |
| Suivre sa position et son heure estimée | Patient | `/patient/ticket` | `GET /tickets` (rafraîchi toutes les 6 s) | #22, #24 |
| Appeler le patient suivant | Secrétaire | `/secretary/queue` | `PATCH /tickets/{id}/status` (`APPELE`) | #23 |
| Marquer un patient absent | Secrétaire | `/secretary/queue` | `PATCH /tickets/{id}/status` (`ABSENT`) | #23, #24 |
| Signaler un retard | Secrétaire | `/secretary/queue` | `PATCH /tickets/{id}/delay` | #24 |
| Démarrer la consultation | Médecin | `/doctor`, `/doctor/consultations` | `PATCH /tickets/{id}/status` (`EN_CONSULTATION`) | #23 |
| Terminer la consultation | Médecin | `/doctor`, `/doctor/consultations` | `PATCH /tickets/{id}/status` (`TERMINE`) | #23 |
| Consulter la file en temps réel | Secrétaire, Médecin | `/secretary`, `/doctor` | `GET /tickets`, `GET /bootstrap` | #27 |
| Générer le ticket avec QR code | (inclus) | composant `TicketQr` | aucun : généré **côté client** (`qrcode.react`) | : |
| Recalculer les heures estimées en cascade | (inclus) | : | calculé à la lecture, voir `activity-diagram.md` | #24 |
| Valider la transition d'état du ticket | (inclus) | : | refus `409` si illégale, voir `state-diagram.md` | #23 |

Le QR code encode uniquement l'identifiant opaque du ticket, jamais de donnée patient (`TicketQr.jsx`).

## 4. Droits par rôle (RBAC)

| Action | Patient | Secrétaire | Médecin |
|---|:---:|:---:|:---:|
| Créer / ouvrir / clôturer une journée | non | **oui** | non |
| Créer un ticket pour soi | **oui** | non | non |
| Créer un ticket pour un autre patient | non | **oui** | non |
| Appeler (`APPELE`) / marquer absent (`ABSENT`) | non | **oui** | non |
| Démarrer (`EN_CONSULTATION`) / terminer (`TERMINE`) | non | non | **oui** |
| Voir la file | ses tickets | tous les tickets | sa propre file |

Tout rôle non autorisé reçoit `403 FORBIDDEN` ; une requête sans jeton valide reçoit `401 UNAUTHORIZED`.

## 5. Hors périmètre du MVP

- Plusieurs cabinets : cabinet unique, informations statiques.
- Création d'un patient sans compte : aucune route ne le permet (limite connue, `class-diagram.md` §8).
- Gestion (CRUD) des médecins et des spécialités : les spécialités sont importées par script depuis `specialties.csv` (carte #25).

## 6. Points à confirmer avec l'équipe

1. **Qui appelle le patient suivant.** Le frontend actuel donne `APPELE` et `ABSENT` à la secrétaire, `EN_CONSULTATION` et `TERMINE` au médecin. Le backend doit appliquer la même répartition (ou le frontend doit changer).
2. **Qui peut signaler un retard.** L'interface ne le propose qu'à la secrétaire, mais le mock accepte tout utilisateur connecté (`setDelay` n'appelle que `requireUser`). Le backend doit restreindre le rôle.
3. **Qui peut créer un ticket pour un autre patient.** L'interface ne le propose qu'à la secrétaire, mais le mock l'accepte pour tout utilisateur qui n'est pas un patient (donc aussi un médecin). Le backend doit le limiter à `SECRETARY`.
