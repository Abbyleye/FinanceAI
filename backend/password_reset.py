"""Password-reset logic: issuing, delivering and redeeming reset links.

How it works:
1. A long random token is generated and put in the reset link.
2. Only a keyed hash of the token is saved, so a leaked database
   cannot be used to reset anyone's password.
3. The token works once, for 15 minutes.
"""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from database import DATABASE_URL, SessionLocal
from models import PasswordResetToken, User
from security import RESET_TOKEN_SECRET, hash_password

RESET_TOKEN_EXPIRE_MINUTES = 15


def hash_reset_token(token: str) -> str:
    """Return the keyed hash that is stored instead of the real token."""
    return hmac.new(
        RESET_TOKEN_SECRET.encode(),
        token.encode(),
        hashlib.sha256,
    ).hexdigest()


# --------------------------------------------------
# DELIVERY
# --------------------------------------------------

def dev_links_enabled() -> bool:
    """Allow printing reset links only on a local SQLite database.

    Production uses PostgreSQL, so links can never be printed there,
    even if the setting is switched on by mistake.
    """
    return (
        os.getenv("PASSWORD_RESET_DEV_LINKS", "").lower() == "true"
        and DATABASE_URL.startswith("sqlite")
    )


def delivery_available() -> bool:
    """Tell whether FinanceAI can currently deliver a reset link.

    Add the email provider here once a sender domain is verified.
    """
    return dev_links_enabled()


def build_reset_link(token: str) -> str:
    frontend_url = (
        os.getenv("FRONTEND_URL") or "http://localhost:5173"
    ).rstrip("/")

    # Text after "#" stays in the browser and is never sent to a server,
    # so the token does not end up in hosting or proxy logs.
    return f"{frontend_url}/reset-password#token={token}"


def deliver_reset_link(email: str, link: str) -> None:
    if dev_links_enabled():
        print(
            f"\n[DEVELOPMENT ONLY] Password reset link for {email}:\n{link}\n",
            flush=True,
        )


# --------------------------------------------------
# ISSUING AND REDEEMING TOKENS
# --------------------------------------------------

def send_reset_link(email: str) -> None:
    """Create and deliver a reset link if the account exists.

    This runs after the response has been sent, so response time does
    not reveal whether an email address has an account.
    """
    db = SessionLocal()

    try:
        user = db.query(User).filter(User.email == email).first()

        if user is None or not user.is_active:
            return

        token = secrets.token_urlsafe(32)

        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(token),
                expires_at=(
                    datetime.now(timezone.utc)
                    + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES)
                ),
            )
        )
        db.commit()

        deliver_reset_link(user.email, build_reset_link(token))
    finally:
        db.close()


def set_new_password(db: Session, user: User, new_password: str) -> None:
    """Change the password and cancel every unused reset token.

    Only the password hash changes. The user's ID, role and expenses
    are left alone. The caller must commit.
    """
    user.password_hash = hash_password(new_password)

    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=datetime.now(timezone.utc))
    )


def redeem_reset_token(db: Session, token: str, new_password: str) -> bool:
    """Set a new password if the token is valid. Return False otherwise."""
    now = datetime.now(timezone.utc)
    token_hash = hash_reset_token(token)

    # Checking and claiming the token in one UPDATE means two requests
    # sent at the same moment cannot both use it.
    claimed = db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )

    if claimed.rowcount != 1:
        db.rollback()
        return False

    user = (
        db.query(User)
        .join(PasswordResetToken, PasswordResetToken.user_id == User.id)
        .filter(PasswordResetToken.token_hash == token_hash)
        .first()
    )

    if user is None or not user.is_active:
        db.rollback()
        return False

    set_new_password(db, user, new_password)
    db.commit()
    return True
