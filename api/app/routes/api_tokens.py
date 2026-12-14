"""Jetons d'API et journal de leurs écritures — écran Paramètres, administrateurs.

Pas de route de modification d'un jeton : changer de portée, c'est en créer un
autre et révoquer l'ancien, ce qui laisse une trace lisible des deux.
"""

import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.auth.jeton_api import empreinte
from app.database import get_db
from app.models.api_token import ApiJournal, ApiToken
from app.schemas.api_token import ApiJournalRead, ApiTokenCreate, ApiTokenCree, ApiTokenRead

router = APIRouter(prefix="/api/api-tokens", tags=["api-tokens"])


@router.get("", response_model=list[ApiTokenRead])
def list_tokens(db: Session = Depends(get_db), _=Depends(require_admin)) -> list[ApiToken]:
    return list(db.execute(select(ApiToken).order_by(ApiToken.id.desc())).scalars().all())


@router.post("", response_model=ApiTokenCree, status_code=status.HTTP_201_CREATED)
def create_token(
    payload: ApiTokenCreate, db: Session = Depends(get_db), _=Depends(require_admin)
) -> ApiTokenCree:
    # Le nom signe chaque entrée du journal : deux jetons homonymes y seraient
    # indiscernables.
    if db.execute(select(ApiToken).where(ApiToken.nom == payload.nom)).first():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Un jeton s'appelle déjà {payload.nom!r}")
    jeton = "p9_" + secrets.token_urlsafe(32)
    t = ApiToken(nom=payload.nom, empreinte=empreinte(jeton), ecriture=payload.ecriture)
    db.add(t)
    db.commit()
    db.refresh(t)
    return ApiTokenCree(**ApiTokenRead.model_validate(t).model_dump(), jeton=jeton)


@router.delete("/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_token(token_id: int, db: Session = Depends(get_db), _=Depends(require_admin)) -> None:
    """RÉVOQUE sans supprimer : la ligne reste, datée, et le journal garde son auteur."""
    t = db.get(ApiToken, token_id)
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Jeton introuvable")
    if t.revoque_le is None:
        t.revoque_le = datetime.now(UTC)
        db.commit()


@router.get("/journal", response_model=list[ApiJournalRead])
def journal(
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    _=Depends(require_admin),
) -> list[ApiJournal]:
    # Plus récent d'abord. Aucune route n'écrit ni ne supprime ici : le journal
    # n'est alimenté que par `/api/v1`.
    q = select(ApiJournal).order_by(ApiJournal.id.desc()).limit(limit)
    return list(db.execute(q).scalars().all())
