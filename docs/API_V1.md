# API v1 pour agents — spec réconciliée avec le modèle existant

> **Statut : implémenté** (branche `feat/api-v1-agents`, code dans `api/app/v1.py`). Ce document reprend la demande d'API
> « /api/v1 + jetons » et la confronte au modèle réel de l'outil (code de `main` et données de
> production, lues le 2026-12-14). Le **mode brouillon de la demande initiale est retiré**
> (décision de Charles, 2026-12-14 : l'agent est de confiance) : un jeton `write` écrit
> directement dans le planning. Toutes les décisions sont prises.

## 0. Ce qu'il faut savoir de l'outil avant de l'appeler

- **Domaine** : planning de la pisciculture Les Fontaines. Hiérarchie **Epic → Projet → Tâche**,
  et elle s'arrête là (choix délibéré, cf. `SPEC.md`). Les sous-éléments d'une tâche sont une liste
  à cocher (`todos`), pas des sous-tâches.
- **Volumes en production** : 10 epics, 39 projets, 93 tâches (1 à 13 par projet), 7 jalons,
  40 dépendances, 5 équipes, 8 comptes actifs. Pas de pagination en v1.
- **Jalons ≠ tâches.** Un jalon est une échéance externe (fin de subvention, contrôle des rejets…)
  rattachée à **plusieurs** projets (jusqu'à 8). Ce n'est pas une tâche de durée nulle.
- **Une tâche avec `date_debut == date_fin` est une tâche d'un jour**, pas un jalon : en production,
  17 tâches sont dans ce cas (« Couler la dalle », « Livraison transformateur »…).
- **Les dépendances n'imposent aucune date** (INV-13 retiré). La cascade FS n'existe que dans
  l'interface, au glissé d'une barre. **Modifier une date par l'API ne décale pas les tâches
  suivantes** : l'agent calcule et envoie lui-même toutes les dates.
- **Les équipes sont des pots de capacité internes** (Maintenance 70 h/sem, R&D, Informatique…),
  servant à la vue *Charge équipes*. Aucun intervenant externe (HTI ELEC, Enedis, maçon) n'y figure.
- **Les écritures de l'agent sont immédiatement visibles** de toute l'équipe, dans le planning
  validé. Il n'y a pas de zone de brouillon.

## 1. Principes

- Préfixe `/api/v1`, JSON, base `https://projets9.charlesmurgat.com/api/v1`.
- OpenAPI 3 générée par FastAPI (sous-application dédiée) : `/api/v1/openapi.json`, doc `/api/v1/docs`.
- Dates ISO 8601 (`2027-03-15`). Identifiants entiers, stables.
- **Noms des champs : ceux du modèle**, identiques à l'API de l'interface (`date_fin`,
  `updated_at`, `FS`…). Un seul vocabulaire ; l'OpenAPI fait foi. Les réponses portent en plus
  `created_at`, `updated_at` et `updated_by_id`.

## 2. Authentification

- `Authorization: Bearer <jeton>`. Jetons opaques, préfixés `p9_`, **stockés hachés (SHA-256)**,
  montrés **une seule fois** à la création.
- Deux portées, comme demandé : `read`, `write` (`write` implique `read`).
- Création, révocation, nom, dernière utilisation : écran **Paramètres → Jetons d'API** (admins).
- 401 : jeton absent, inconnu ou révoqué. 403 : portée insuffisante.
- Les jetons Keycloak de l'interface ne sont **pas** acceptés sur `/api/v1`, et inversement.
- **HTTPS** : appliqué le 2026-12-14 sur l'**Apache frontal** (VPS partagé avec d'autres sites,
  hors dépôt), dans les seuls virtualhosts de projets9. En HTTP, `/api/v1` répond **403** au lieu
  d'être redirigé ; en HTTPS, `Strict-Transport-Security: max-age=31536000` (sans
  `includeSubDomains`). Raison : avec une simple redirection 301, le jeton part en clair dans la
  première requête, puis `requests` le renvoie sur HTTPS et l'appel réussit, donc la fuite passe
  inaperçue. Sauvegardes des virtualhosts d'origine : suffixe `.bak-20261214-api-v1`.

## 3. Ressources — demandé vs réel

### Projet (lecture seule)

| Demandé | Réel | Note |
|---|---|---|
| `id`, `nom`, `description`, `date_debut` | idem | |
| `date_fin_visee` | `date_fin` | exposé sous le nom réel |
| `statut` | `prevu \| en_cours \| realise \| abandonne` | |
| — | `epic_trigramme`, `responsable_id` | ajoutés : sans eux on ne situe pas le projet |

Pas de création de projet par l'API (non demandé).

### Tâche

| Demandé | Réel | Décision |
|---|---|---|
| `id`, `projet_id`, `nom`, `date_debut`, `date_fin` | idem | |
| `parent_id` | ❌ | **non exposé** : la hiérarchie s'arrête à la tâche |
| `type` (tache/jalon) | ❌ | **non exposé** : les jalons sont une ressource à part (§ Jalon) |
| `description` | ❌ | **ajouter une colonne** `description` (texte, facultatif) |
| `avancement` 0–100 | ❌ retiré (migration 0007, demande de Charles) | **non exposé** |
| `statut` a_faire/en_cours/termine/bloque | `ouvert \| archive` (migration 0004) | **valeurs réelles** ; `bloque` n'a pas d'équivalent |
| `responsable` | `responsable_id` → compte utilisateur | identifiants via `GET /responsables` |
| `lot` / intervenant | ❌ (les équipes ne conviennent pas : capacité interne, heures obligatoires) | **ajouter une colonne** `intervenant` (texte libre, facultatif) |
| `brouillon` | — | **retiré** avec le mode brouillon |
| `cree_par` | ❌ (seul `updated_by_id` existe) | **ajouter** : nom copié à l'écriture (utilisateur ou jeton), comme le journal d'activité |
| `modifie_le` | `updated_at` | exposé sous le nom réel |

### Jalon (lecture seule, ajout)

`id`, `nom`, `date`, `atteint`, `projet_ids`. Route `GET /projets/{id}/jalons`.

### Dépendance

| Demandé | Réel |
|---|---|
| `id`, `tache_aval_id` | idem |
| `tache_amont_id` | idem, **ou** `projet_amont_id` (la fin d'un projet précède la tâche, #141) — exactement l'un des deux |
| `type` (`fin_debut` par défaut) | `FS` (fin → début, défaut), `SS` (début → début), `FF` (fin → fin) ; pas de début → fin. En production, seul `FS` est utilisé. Un projet amont n'accepte que `FS` |
| `decalage_jours` | ❌ **non exposé** : aucun décalage dans le modèle, et la dépendance ne contraint pas les dates |

Le graphe est global (inter-projets et inter-epics) et doit rester sans cycle (INV-14).

### Responsable (lecture seule, ajout)

`GET /responsables` → `[{id, nom}]`, comptes actifs (calqué sur `/api/users/annuaire`).

## 4. Routes

Lecture (`read`) :

- `GET /projets`, `GET /projets/{id}`
- `GET /projets/{id}/taches` — filtres : `statut`, `depuis`, `jusqu_a`. La période retient les
  tâches qui **chevauchent** `[depuis, jusqu_a]`. Filtres `type`, `parent_id` et `brouillon`
  retirés, faute de champ.
- `GET /taches/{id}`
- `GET /projets/{id}/dependances` — les dépendances dont la tâche aval **ou** la tâche amont
  appartient au projet, ou dont le projet amont est ce projet.
- `GET /projets/{id}/jalons`, `GET /responsables`

Écriture (`write`) :

- `POST /projets/{id}/taches`, `PATCH /taches/{id}`, `DELETE /taches/{id}` — `PATCH` ne change
  que les champs envoyés ; `null` est refusé (422) sur `nom`, les dates, `statut` et `projet_id`
- `POST /projets/{id}/dependances` (la tâche aval doit appartenir au projet ; l'amont peut être
  ailleurs), `DELETE /dependances/{id}`

## 5. Droits d'un jeton `write` et journal

- **Mêmes contrôles que l'interface** : chaque écriture repasse par les validations des routes
  existantes (INV-4 projet existant, INV-7 dates, INV-14 sans cycle, INV-15 pas
  d'auto-dépendance). Un refus a le même code et le même message que dans l'interface.
- **Plus de droits qu'un membre.** Dans l'interface, supprimer une tâche et créer ou supprimer une
  dépendance sont réservés aux admins (INVENTAIRE R4). Un jeton `write` peut tout cela, sur toute
  tâche : c'est la conséquence directe de la confiance accordée à l'agent.
- **Suppression = cascade.** Supprimer une tâche emporte ses dépendances, sa liste à cocher, son
  journal d'activité et ses allocations d'équipe. Le journal de l'API garde les valeurs de la
  tâche, pas celles de ces éléments liés.
- **Concurrence** : le dernier qui écrit gagne, comme dans l'interface.
- **Journal** des écritures par jeton : nom du jeton (copié), action, entité, valeurs avant et
  après, horodatage. Immuable, consultable dans Paramètres. C'est la seule trace de ce qu'a fait
  l'agent.
- Une écriture par jeton laisse `updated_by_id = null` : l'attribution est dans le journal.
  INV-21 est reformulé en conséquence.

## 6. Invariants (à reporter dans `SPEC.md`)

| ID | Énoncé |
|---|---|
| INV-API-1 | Un jeton n'est stocké que haché ; absent, inconnu ou révoqué ⇒ 401 ; portée insuffisante ⇒ 403. |
| INV-API-2 | Une écriture par jeton est soumise aux mêmes invariants que la même écriture faite dans l'interface. |
| INV-API-3 | Toute écriture par jeton laisse une entrée de journal immuable (jeton, action, entité, avant, après, date). |
| INV-21 (révisé) | Toute mutation met à jour `updated_at` ; `updated_by` vaut l'utilisateur, ou `null` pour une écriture par jeton. |

## 7. Interface

- **Paramètres → Jetons d'API** (admins) : créer (le jeton est affiché une seule fois),
  révoquer, voir la dernière utilisation ; consulter le journal de l'API.
- Rien d'autre : les écritures de l'agent s'affichent comme les autres dans le planning.

## 8. Décisions

- ✅ Mode brouillon retiré (2026-12-14).
- ✅ Refus de `/api/v1` en HTTP et HSTS sur l'Apache frontal (décidé et appliqué le 2026-12-14).
- ✅ Colonnes ajoutées sur la tâche : `description`, `intervenant`, `cree_par` (2026-12-14).
