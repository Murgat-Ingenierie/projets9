import enum
from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, TimestampMixin


class TaskStatus(str, enum.Enum):
    ouvert = "ouvert"
    archive = "archive"


class Task(Base, TimestampMixin):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    projet_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    nom: Mapped[str] = mapped_column(String(255), nullable=False)
    date_debut: Mapped[date] = mapped_column(Date, nullable=False)
    date_fin: Mapped[date] = mapped_column(Date, nullable=False)
    responsable_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    statut: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus, name="task_status"), nullable=False, default=TaskStatus.ouvert
    )
    updated_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Entreprise ou corps de métier qui réalise (HTI ELEC, Enedis, maçon…). Texte
    # libre, PAS une équipe : les équipes sont des pots de capacité interne, et
    # rattacher une équipe impose des heures que l'on ne connaît pas (migration 0015).
    intervenant: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # COPIE du nom de l'auteur (compte, ou jeton d'API) à la création, comme
    # `task_activites.auteur_nom` : renommer ou révoquer ensuite ne réécrit pas
    # l'histoire. Nul pour les tâches antérieures à la migration 0015.
    cree_par: Mapped[str | None] = mapped_column(String(120), nullable=True)

    project = relationship("Project", back_populates="tasks")
