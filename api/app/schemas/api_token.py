from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, StringConstraints

from app.schemas.common import ORMModel


class ApiTokenCreate(BaseModel):
    nom: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    # False = portée `read`, True = `write` (qui inclut la lecture).
    ecriture: bool = False


class ApiTokenRead(ORMModel):
    id: int
    nom: str
    ecriture: bool
    created_at: datetime
    derniere_utilisation: datetime | None
    revoque_le: datetime | None


class ApiTokenCree(ApiTokenRead):
    """Réponse à la création, la SEULE à porter le jeton en clair."""

    jeton: str


class ApiJournalRead(ORMModel):
    id: int
    jeton_id: int | None
    jeton_nom: str
    action: str
    entite: str
    entite_id: int
    avant: dict[str, Any] | None
    apres: dict[str, Any] | None
    created_at: datetime
