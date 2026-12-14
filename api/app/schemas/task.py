from datetime import date

from pydantic import BaseModel, Field, model_validator

from app.models.task import TaskStatus
from app.schemas.common import TimestampedRead


class TaskBase(BaseModel):
    nom: str = Field(min_length=1, max_length=255)
    date_debut: date
    date_fin: date
    responsable_id: int | None = None
    statut: TaskStatus = TaskStatus.ouvert
    description: str | None = None
    intervenant: str | None = Field(default=None, max_length=200)


class TaskCreate(TaskBase):
    projet_id: int


class TaskUpdate(BaseModel):
    nom: str | None = Field(default=None, min_length=1, max_length=255)
    date_debut: date | None = None
    date_fin: date | None = None
    responsable_id: int | None = None
    statut: TaskStatus | None = None
    projet_id: int | None = None
    description: str | None = None
    intervenant: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _pas_de_null_sur_un_champ_obligatoire(self) -> "TaskUpdate":
        # `null` envoyé explicitement serait appliqué tel quel par la route, puis
        # refusé par la base (NOT NULL) : un 500 au lieu d'un 422 lisible.
        nuls = [
            k
            for k in ("nom", "date_debut", "date_fin", "statut", "projet_id")
            if k in self.model_fields_set and getattr(self, k) is None
        ]
        if nuls:
            raise ValueError(f"Champ obligatoire, null refusé : {', '.join(nuls)}")
        return self


class TaskRead(TaskBase, TimestampedRead):
    id: int
    projet_id: int
    # Posé par le serveur à la création, jamais lu dans la requête.
    cree_par: str | None = None
