"""API v1 pour agents : jetons, journal, et trois champs de tâche.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-14

Cf. docs/API_V1.md. Un agent écrit dans le planning par `/api/v1`, avec un jeton
créé par un administrateur :

- `api_tokens` : seule l'empreinte SHA-256 est stockée ; révoquer garde la ligne.
- `api_journal` : chaque écriture par jeton, avec valeurs avant et après. Immuable.
- `tasks.description`, `tasks.intervenant` (entreprise ou corps de métier, texte
  libre — pas une équipe), `tasks.cree_par` (nom copié à la création). Tous
  facultatifs : les tâches existantes restent valides telles quelles.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("tasks", sa.Column("intervenant", sa.String(length=200), nullable=True))
    op.add_column("tasks", sa.Column("cree_par", sa.String(length=120), nullable=True))

    op.create_table(
        "api_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nom", sa.String(length=120), nullable=False),
        sa.Column("empreinte", sa.String(length=64), nullable=False),
        sa.Column("ecriture", sa.Boolean(), nullable=False),
        sa.Column("derniere_utilisation", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoque_le", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_api_tokens_nom", "api_tokens", ["nom"], unique=True)
    op.create_index("ix_api_tokens_empreinte", "api_tokens", ["empreinte"], unique=True)

    op.create_table(
        "api_journal",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "jeton_id",
            sa.Integer(),
            sa.ForeignKey("api_tokens.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("jeton_nom", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("entite", sa.String(length=20), nullable=False),
        sa.Column("entite_id", sa.Integer(), nullable=False),
        sa.Column("avant", sa.JSON(), nullable=True),
        sa.Column("apres", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_api_journal_jeton_id", "api_journal", ["jeton_id"])


def downgrade() -> None:
    op.drop_index("ix_api_journal_jeton_id", table_name="api_journal")
    op.drop_table("api_journal")
    op.drop_index("ix_api_tokens_empreinte", table_name="api_tokens")
    op.drop_index("ix_api_tokens_nom", table_name="api_tokens")
    op.drop_table("api_tokens")
    op.drop_column("tasks", "cree_par")
    op.drop_column("tasks", "intervenant")
    op.drop_column("tasks", "description")
