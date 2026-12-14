"""API v1 pour agents — sous-application montée sur `/api/v1` (cf. docs/API_V1.md).

Sous-application plutôt que routeur : elle a SA documentation
(`/api/v1/openapi.json`, `/api/v1/docs`), limitée à ce qu'un agent peut appeler,
et son authentification (jetons d'API, jamais Keycloak).

Les écritures APPELLENT les fonctions des routes internes au lieu de les
réécrire : un jeton passe par exactement les mêmes contrôles que l'interface
(INV-4, INV-7, INV-14, INV-15…), avec les mêmes codes d'erreur. Ce qui est
propre à v1 tient en trois choses : le jeton, la portée, le journal.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth.jeton_api import jeton_courant, jeton_ecriture
from app.database import get_db
from app.models.api_token import ApiJournal, ApiToken
from app.models.dependency import Dependency
from app.models.milestone import Milestone, milestone_project
from app.models.project import Project
from app.models.task import Task, TaskStatus
from app.routes import dependencies as r_dependencies
from app.routes import projects as r_projects
from app.routes import tasks as r_tasks
from app.routes import users as r_users
from app.schemas.dependency import DependencyCreate, DependencyRead
from app.schemas.milestone import MilestoneRead
from app.schemas.project import ProjectRead
from app.schemas.task import TaskBase, TaskCreate, TaskRead, TaskUpdate
from app.schemas.user import UserAnnuaire

app = FastAPI(
    title="Gestionnaire de projet — API v1 (agents)",
    version="1.0.0",
    description=(
        "Planning de la pisciculture Les Fontaines : Epic → Projet → Tâche. "
        "Les dépendances n'imposent aucune date et rien n'est recalculé côté serveur : "
        "déplacer une tâche ne décale pas ses suivantes. Les jalons sont des échéances "
        "externes, distinctes des tâches. Détails : docs/API_V1.md du dépôt."
    ),
    dependencies=[Depends(jeton_courant)],
)


@dataclass
class _Auteur:
    """Ce que les routes internes lisent de l'utilisateur courant : `id` (posé en
    `updated_by_id`) et `nom` (posé en `cree_par`). Un jeton n'est pas un compte,
    d'où `id = None` — l'attribution est dans le journal (INV-21 révisé)."""

    id: None
    nom: str


def _auteur(jeton: ApiToken) -> Any:
    return _Auteur(id=None, nom=jeton.nom)


def _photo(objet: Task | Dependency) -> dict[str, Any]:
    schema = TaskRead if isinstance(objet, Task) else DependencyRead
    return schema.model_validate(objet).model_dump(mode="json")


def _journaliser(
    db: Session,
    jeton: ApiToken,
    action: str,
    entite: str,
    entite_id: int,
    avant: dict[str, Any] | None,
    apres: dict[str, Any] | None,
) -> None:
    # shortcut: écriture puis journal en deux commits (les routes internes
    # committent elles-mêmes) ; une panne entre les deux laisse une écriture sans
    # trace. À passer en transaction unique si le journal doit faire preuve.
    db.add(
        ApiJournal(
            jeton_id=jeton.id,
            jeton_nom=jeton.nom,
            action=action,
            entite=entite,
            entite_id=entite_id,
            avant=avant,
            apres=apres,
        )
    )
    db.commit()


# --- Lecture (portée `read`) ------------------------------------------------


@app.get("/projets", response_model=list[ProjectRead], tags=["lecture"])
def lister_projets(db: Session = Depends(get_db)) -> list[Project]:
    return list(db.execute(select(Project).order_by(Project.id)).scalars().all())


@app.get("/projets/{projet_id}", response_model=ProjectRead, tags=["lecture"])
def lire_projet(projet_id: int, db: Session = Depends(get_db)) -> Project:
    return r_projects.get_project(projet_id, db, None)


@app.get("/projets/{projet_id}/taches", response_model=list[TaskRead], tags=["lecture"])
def lister_taches(
    projet_id: int,
    statut: TaskStatus | None = None,
    depuis: date | None = None,
    jusqu_a: date | None = None,
    db: Session = Depends(get_db),
) -> list[Task]:
    """`depuis` / `jusqu_a` retiennent les tâches qui CHEVAUCHENT la période :
    une tâche commencée avant `depuis` et encore en cours en fait partie."""
    r_projects.get_project(projet_id, db, None)
    q = select(Task).where(Task.projet_id == projet_id).order_by(Task.date_debut, Task.id)
    if statut is not None:
        q = q.where(Task.statut == statut)
    if depuis is not None:
        q = q.where(Task.date_fin >= depuis)
    if jusqu_a is not None:
        q = q.where(Task.date_debut <= jusqu_a)
    return list(db.execute(q).scalars().all())


@app.get("/taches/{tache_id}", response_model=TaskRead, tags=["lecture"])
def lire_tache(tache_id: int, db: Session = Depends(get_db)) -> Task:
    return r_tasks.get_task(tache_id, db, None)


@app.get(
    "/projets/{projet_id}/dependances", response_model=list[DependencyRead], tags=["lecture"]
)
def lister_dependances(projet_id: int, db: Session = Depends(get_db)) -> list[Dependency]:
    """Toute dépendance qui touche le projet : sa tâche aval ou amont en fait
    partie, ou le projet lui-même est le prédécesseur (sa fin)."""
    r_projects.get_project(projet_id, db, None)
    ids = select(Task.id).where(Task.projet_id == projet_id)
    q = (
        select(Dependency)
        .where(
            or_(
                Dependency.tache_aval_id.in_(ids),
                Dependency.tache_amont_id.in_(ids),
                Dependency.projet_amont_id == projet_id,
            )
        )
        .order_by(Dependency.id)
    )
    return list(db.execute(q).scalars().all())


@app.get("/projets/{projet_id}/jalons", response_model=list[MilestoneRead], tags=["lecture"])
def lister_jalons(projet_id: int, db: Session = Depends(get_db)) -> list[Milestone]:
    r_projects.get_project(projet_id, db, None)
    q = (
        select(Milestone)
        .join(milestone_project, milestone_project.c.milestone_id == Milestone.id)
        .where(milestone_project.c.project_id == projet_id)
        .order_by(Milestone.date, Milestone.id)
    )
    return list(db.execute(q).scalars().all())


@app.get("/responsables", response_model=list[UserAnnuaire], tags=["lecture"])
def lister_responsables(db: Session = Depends(get_db)) -> list[Any]:
    """Comptes actifs (id + nom) : les valeurs possibles de `responsable_id`."""
    return r_users.annuaire(db, None)


# --- Écriture (portée `write`) ----------------------------------------------


@app.post(
    "/projets/{projet_id}/taches",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
    tags=["écriture"],
)
def creer_tache(
    projet_id: int,
    payload: TaskBase,
    db: Session = Depends(get_db),
    jeton: ApiToken = Depends(jeton_ecriture),
) -> Task:
    r_projects.get_project(projet_id, db, None)
    t = r_tasks.create_task(
        TaskCreate(**payload.model_dump(), projet_id=projet_id), db, _auteur(jeton)
    )
    _journaliser(db, jeton, "creation", "tache", t.id, None, _photo(t))
    return t


@app.patch("/taches/{tache_id}", response_model=TaskRead, tags=["écriture"])
def modifier_tache(
    tache_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
    jeton: ApiToken = Depends(jeton_ecriture),
) -> Task:
    """Seuls les champs envoyés changent. Aucune cascade : les tâches suivantes
    ne bougent pas, c'est à l'appelant d'envoyer leurs nouvelles dates."""
    avant = _photo(r_tasks.get_task(tache_id, db, None))
    t = r_tasks.update_task(tache_id, payload, db, _auteur(jeton))
    _journaliser(db, jeton, "modification", "tache", t.id, avant, _photo(t))
    return t


@app.delete(
    "/taches/{tache_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["écriture"]
)
def supprimer_tache(
    tache_id: int,
    db: Session = Depends(get_db),
    jeton: ApiToken = Depends(jeton_ecriture),
) -> None:
    """Emporte aussi les dépendances, la liste à cocher, le journal d'activité et
    les allocations d'équipe de la tâche (cascade). Le journal de l'API ne garde
    que les valeurs de la tâche."""
    avant = _photo(r_tasks.get_task(tache_id, db, None))
    r_tasks.delete_task(tache_id, db, None)
    _journaliser(db, jeton, "suppression", "tache", tache_id, avant, None)


@app.post(
    "/projets/{projet_id}/dependances",
    response_model=DependencyRead,
    status_code=status.HTTP_201_CREATED,
    tags=["écriture"],
)
def creer_dependance(
    projet_id: int,
    payload: DependencyCreate,
    db: Session = Depends(get_db),
    jeton: ApiToken = Depends(jeton_ecriture),
) -> Dependency:
    """La tâche aval appartient au projet ; le prédécesseur peut être ailleurs."""
    if r_tasks.get_task(payload.tache_aval_id, db, None).projet_id != projet_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"La tâche aval {payload.tache_aval_id} n'appartient pas au projet {projet_id}",
        )
    d = r_dependencies.create_dep(payload, db, _auteur(jeton))
    _journaliser(db, jeton, "creation", "dependance", d.id, None, _photo(d))
    return d


@app.delete(
    "/dependances/{dep_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["écriture"]
)
def supprimer_dependance(
    dep_id: int,
    db: Session = Depends(get_db),
    jeton: ApiToken = Depends(jeton_ecriture),
) -> None:
    d = db.get(Dependency, dep_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dépendance introuvable")
    avant = _photo(d)
    r_dependencies.delete_dep(dep_id, db, None)
    _journaliser(db, jeton, "suppression", "dependance", dep_id, avant, None)
