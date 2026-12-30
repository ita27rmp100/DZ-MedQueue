# DZ-MedQueue — Diagramme d'activité : recalcul en cascade des heures estimées

> **Statut** : conception. L'algorithme suit `class-diagram.md` §6 (« Stocké vs calculé »), qui est la référence du backend. Il n'est pas encore implémenté côté API (carte #24). Le frontend contient une version simplifiée qui **diffère** de cette référence : voir §4.

C'est la contrainte métier la plus complexe du projet (contrainte i du cahier des charges) : chaque motif a une durée standard, les urgences passent en tête, et si un patient est marqué absent ou prend du retard, l'heure estimée de tous les suivants est recalculée.

## 1. Principe

L'heure estimée n'est **pas stockée** : c'est une fonction pure calculée à chaque lecture, par médecin et par journée. Un ticket absent ou terminé sort de la file ; les tickets suivants avancent donc automatiquement. Un retard (`delay_minutes`) allonge la durée du ticket concerné et décale tous les suivants.

Durées standard : `CONTROLE` = 10 min, `CONSULTATION` = 20 min, `URGENCE` = 10 min et prioritaire.

## 2. Diagramme

```mermaid
flowchart TD
    START(("●"))
    START --> EVT["Événement qui modifie la file :<br/>ticket créé ou urgence, patient ABSENT,<br/>retard saisi, changement d'état,<br/>ou lecture périodique de la file"]
    EVT --> LOAD["Charger les tickets du médecin<br/>pour la journée ouverte"]
    LOAD --> D1{"Un ticket<br/>EN_CONSULTATION ?"}
    D1 -- oui --> C1["curseur = maintenant + temps restant<br/>de la consultation en cours"]
    D1 -- non --> C2["curseur = maintenant"]
    C1 --> D2{"Un ticket<br/>APPELE ?"}
    C2 --> D2
    D2 -- oui --> C3["curseur = curseur + durée<br/>du patient appelé"]
    D2 -- non --> SEL
    C3 --> SEL["Sélectionner les tickets EN_ATTENTE<br/>(TERMINE et ABSENT sont exclus)"]
    SEL --> SORT["Trier : urgences d'abord,<br/>puis created_at, puis sequence"]
    SORT --> D3{"Reste-t-il un ticket<br/>à estimer ?"}
    D3 -- oui --> NEXT["Prendre le ticket suivant dans l'ordre"]
    NEXT --> DUR["durée = durée standard du motif + delay_minutes"]
    DUR --> EST["estimatedAt = curseur<br/>patientsAhead = rang du ticket"]
    EST --> ADV["curseur = curseur + durée"]
    ADV --> D3
    D3 -- non --> OUT["Retourner les estimations de la file"]
    OUT --> END(("◉"))
```

## 3. Exemple chiffré

Il est 09:00, aucune consultation en cours, aucun patient appelé. Trois tickets en attente :

| Ticket | Motif | Créé à |
|---|---|---|
| A | `CONSULTATION` (20 min) | 08:40 |
| B | `CONTROLE` (10 min) | 08:45 |
| C | `URGENCE` (10 min) | 08:50 |

| Situation | Ordre et heures estimées (début) |
|---|---|
| Départ | C 09:00, A 09:10, B 09:30 (C passe devant bien qu'arrivé après) |
| C est marqué `ABSENT` | A 09:00, B 09:20 (les suivants avancent) |
| En plus, A prend 10 min de retard | A 09:00, B 09:30 (B est décalé de 10 min) |

Ces valeurs sont à reprendre comme cas de test de l'estimateur (carte #24) : ils ont été calculés avec une implémentation de référence de l'algorithme ci-dessus.

## 4. Écarts connus avec le frontend

`frontend/src/utils/queueEstimation.js` est une version de démonstration (mode mock). Elle diffère de la référence sur trois points :

| Point | Référence (`class-diagram.md` §6) | Frontend actuel |
|---|---|---|
| Sens de `estimatedAt` | **heure de début** estimée du patient | `curseur + durée` : heure de **fin** de sa consultation |
| Périmètre du calcul | par couple (journée, médecin) | une seule file pour **tous** les médecins (le filtre ne porte que sur le statut) |
| Point de départ | `maintenant` + reste de la consultation en cours + durée du patient appelé | `maintenant` seulement (consultation en cours et patient appelé ignorés) |

Conséquence : avec le vrai backend, le frontend doit **afficher les valeurs renvoyées par l'API** (`VITE_USE_MOCK_API=false`) et ne pas recalculer. Avant la démonstration, l'équipe doit se mettre d'accord sur le sens de `estimatedAt` (début ou fin) et le libellé affiché à l'écran.

Point restant à fixer à l'implémentation : la formule exacte du « temps restant de la consultation en cours » (par exemple durée standard moins temps écoulé, avec un minimum de 0). `class-diagram.md` ne la précise pas.
