from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base, TimestampMixin


class ApiToken(Base, TimestampMixin):
    """Jeton d'accès à `/api/v1`, pour un agent (cf. docs/API_V1.md).

    Seule l'EMPREINTE SHA-256 est stockée : le jeton en clair n'est montré qu'une
    fois, à la création. SHA-256 sans sel suffit ici, contrairement à un mot de
    passe : le jeton est un aléa de 256 bits, qu'aucun dictionnaire ne devine.

    La révocation garde la ligne (`revoque_le`) : l'écran montre ce qui a existé,
    et le journal continue de pointer vers un jeton identifiable.
    """

    __tablename__ = "api_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    empreinte: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    # Portée : False = `read`, True = `write` (qui inclut la lecture).
    ecriture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    derniere_utilisation: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoque_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApiJournal(Base, TimestampMixin):
    """Trace d'une écriture faite par un jeton : qui, quoi, quand, avant, après.

    IMMUABLE, comme `task_activites` : aucune route ne la modifie ni ne la
    supprime. `jeton_nom` est une COPIE, pour que la trace reste lisible quel que
    soit le sort du jeton.
    """

    __tablename__ = "api_journal"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jeton_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("api_tokens.id", ondelete="SET NULL"), nullable=True, index=True
    )
    jeton_nom: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # creation|modification|suppression
    entite: Mapped[str] = mapped_column(String(20), nullable=False)  # tache|dependance
    entite_id: Mapped[int] = mapped_column(Integer, nullable=False)
    avant: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    apres: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
