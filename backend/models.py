
from sqlalchemy import (
    Column,
    Date,
    Float,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
)
from sqlalchemy.sql import func

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False, default="")
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    role = Column(
        String(20),
        nullable=False,
        default="user",
        server_default="user",
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    amount = Column(Float, nullable=False)
    category = Column(String(50), nullable=False)
    date = Column(Date, nullable=False)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )

    # Identifies a payment added from a bank statement, so uploading the
    # same statement again cannot add it twice. Empty for other expenses.
    source_key = Column(String(64), nullable=True)

    __table_args__ = (
        Index("ux_expenses_user_source", "user_id", "source_key", unique=True),
    )


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True, index=True)

    actor_user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    target_user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    action = Column(String(20), nullable=False)

    previous_is_active = Column(Boolean, nullable=False)

    new_is_active = Column(Boolean, nullable=False)

    previous_role = Column(String(20), nullable=True)

    new_role = Column(String(20), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # A keyed hash of the token. The real token is never stored.
    token_hash = Column(String(64), unique=True, index=True, nullable=False)

    expires_at = Column(DateTime(timezone=True), nullable=False)

    used_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )



class UserFinances(Base):
    """A user's own monthly budget and manually entered balance."""

    __tablename__ = "user_finances"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)

    # Empty until the user sets a value.
    monthly_budget = Column(Float, nullable=True)
    available_balance = Column(Float, nullable=True)



class AlertConnection(Base):
    """Lets one user's phone send bank alerts, and do nothing else."""

    __tablename__ = "alert_connections"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)

    # A hash of the phone's key. The real key is shown once, never stored.
    key_hash = Column(String(64), unique=True, index=True, nullable=False)

    last_received_at = Column(DateTime(timezone=True), nullable=True)
    last_result = Column(String(20), nullable=True)


class PendingAlert(Base):
    """A payment read from a phone alert, waiting for the user's approval.

    The alert's own wording is never stored.
    """

    __tablename__ = "pending_alerts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    app_name = Column(String(50), nullable=False)
    name = Column(String(100), nullable=False)
    amount = Column(Float, nullable=False)
    category = Column(String(50), nullable=False)
    date = Column(Date, nullable=False)
    is_certain = Column(Boolean, nullable=False)
    received_at = Column(DateTime(timezone=True), nullable=False)
