"""Authentification de `/api/v1` : jetons d'API, distincts des jetons Keycloak.

Un agent n'a pas de compte dans le realm ; un administrateur lui crée un jeton
dans Paramètres. Les deux mondes ne se croisent pas : un jeton Keycloak est
refusé ici (son empreinte ne correspond à aucun jeton d'API), et un jeton d'API
est refusé par `get_current_user` (ce n'est pas un JWT signé par le realm).
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.api_token import ApiToken

_bearer = HTTPBearer(
    auto_error=False,
    description="Jeton d'API `p9_…`, créé par un administrateur dans Paramètres → Jetons d'API.",
)


def empreinte(jeton: str) -> str:
    return hashlib.sha256(jeton.encode()).hexdigest()


def _refus(detail: str) -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"}
    )


def jeton_courant(
    cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> ApiToken:
    if cred is None:
        raise _refus("Jeton manquant")
    t = db.execute(
        select(ApiToken).where(ApiToken.empreinte == empreinte(cred.credentials))
    ).scalar_one_or_none()
    if t is None or t.revoque_le is not None:
        # Même réponse pour « inconnu » et « révoqué » : la distinction n'aide
        # que celui qui cherche un jeton encore valable.
        raise _refus("Jeton invalide")
    t.derniere_utilisation = datetime.now(UTC)
    db.commit()
    return t


def jeton_ecriture(t: ApiToken = Depends(jeton_courant)) -> ApiToken:
    if not t.ecriture:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce jeton n'a pas la portée `write`")
    return t
