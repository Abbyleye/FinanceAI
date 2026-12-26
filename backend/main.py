
import hashlib
import os
import secrets
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, FiniteFloat, field_validator
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

load_dotenv()

from ai_service import NOT_SPENDING, generate_spending_insights
from auth import router as auth_router, user_response
from bank_alerts import NIGERIA_TIME, read_bank_alert
from database import Base, SessionLocal, engine
from models import (
    AdminAuditLog,
    AlertConnection,
    Expense,
    PendingAlert,
    User,
    UserFinances,
)
from password_reset import set_new_password
from security import verify_access_token, verify_password
from statements import MAX_FILE_BYTES, _name_words, read_statement


class AccountStatusUpdate(BaseModel):
    is_active: bool


class AdminRoleUpdate(BaseModel):
    role: Literal["user", "admin"]
app = FastAPI(title="FinanceAI API")

app.include_router(auth_router)


# Automatically create missing tables in local development.
# Production database changes are managed through Alembic migrations.
if os.getenv("AUTO_CREATE_TABLES", "true").lower() == "true":
    Base.metadata.create_all(bind=engine)

# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

frontend_url = os.getenv("FRONTEND_URL", "").rstrip("/")

allowed_origins = [
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
]

if frontend_url:
    allowed_origins.append(frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# DATABASE AND AUTHENTICATION
# --------------------------------------------------

bearer_scheme = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in to access your account.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = verify_access_token(credentials.credentials)

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="User account is unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


# --------------------------------------------------
# ROLE-BASED ACCESS CONTROL
# --------------------------------------------------

def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Allow administrators and super administrators."""

    if current_user.role not in {"admin", "super_admin"}:
        raise HTTPException(
            status_code=403,
            detail="Administrator access required.",
        )

    return current_user


def require_super_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Allow only the super administrator."""

    if current_user.role != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Super administrator access required.",
        )

    return current_user


# --------------------------------------------------
# ADMINISTRATOR ENDPOINTS
# --------------------------------------------------

@app.get("/admin/overview")
def admin_overview(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Return basic platform statistics for administrators."""

    total_users = (
        db.query(func.count(User.id)).scalar() or 0
    )

    active_users = (
        db.query(func.count(User.id))
        .filter(User.is_active.is_(True))
        .scalar()
        or 0
    )

    return {
        "total_users": total_users,
        "active_users": active_users,
    }

@app.get("/admin/users")
def list_users(
    search: str | None = None,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    """Return a read-only directory of platform users."""

    users_query = db.query(User)

    # Search by full name or email when a search term is provided.
    if search and search.strip():
        search_term = f"%{search.strip()}%"

        from sqlalchemy import or_

        users_query = users_query.filter(
            or_(
                User.full_name.ilike(search_term),
                User.email.ilike(search_term),
            )
        )

    total = users_query.count()

    users = (
        users_query
        .order_by(User.created_at.desc(), User.id.desc())
        .all()
    )

    return {
        "total": total,
        "users": [
            {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role": user.role,
                "is_active": user.is_active,
                "created_at": (
                    user.created_at.isoformat()
                    if user.created_at
                    else None
                ),
            }
            for user in users
        ],
    }

@app.get("/admin/administrators")
def list_administrators(
    db: Session = Depends(get_db),
    super_admin: User = Depends(require_super_admin),
):
    """List administrator accounts for the super administrator."""

    administrators = (
        db.query(User)
        .filter(User.role.in_(["admin", "super_admin"]))
        .order_by(User.id.asc())
        .all()
    )

    return {
        "administrators": [
            {
                "id": administrator.id,
                "full_name": administrator.full_name,
                "email": administrator.email,
                "role": administrator.role,
            }
            for administrator in administrators
        ]
    }


@app.get("/admin/audit-logs")
def list_admin_audit_logs(
    db: Session = Depends(get_db),
    super_admin: User = Depends(require_super_admin),
):
    """List recent account-management audit records."""

    actor = aliased(User)
    target = aliased(User)

    records = (
        db.query(AdminAuditLog, actor, target)
        .join(actor, AdminAuditLog.actor_user_id == actor.id)
        .join(target, AdminAuditLog.target_user_id == target.id)
        .order_by(
            AdminAuditLog.created_at.desc(),
            AdminAuditLog.id.desc(),
        )
        .limit(100)
        .all()
    )

    return {
        "total": len(records),
        "audit_logs": [
            {
                "id": log.id,
                "actor": {
                    "id": administrator.id,
                    "full_name": administrator.full_name,
                    "email": administrator.email,
                },
                "target": {
                    "id": affected_user.id,
                    "full_name": affected_user.full_name,
                    "email": affected_user.email,
                },
                "action": log.action,
                "previous_is_active": log.previous_is_active,
                "new_is_active": log.new_is_active,
                "previous_role": log.previous_role,
                "new_role": log.new_role,
                "created_at": (
                    log.created_at.isoformat()
                    if log.created_at
                    else None
                ),
            }
            for log, administrator, affected_user in records
        ],
    }


@app.patch("/admin/users/{user_id}/status")
def update_user_status(
    user_id: int,
    status_data: AccountStatusUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_super_admin),
):
    """Activate or deactivate a user account with an audit record."""

    target_user = (
        db.query(User)
        .filter(User.id == user_id)
        .with_for_update()
        .first()
    )

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    if target_user.id == current_admin.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot change your own account status.",
        )

    if target_user.role == "super_admin":
        raise HTTPException(
            status_code=403,
            detail="You cannot change another Super Admin's account status.",
        )

    previous_status = target_user.is_active
    new_status = status_data.is_active

    if previous_status == new_status:
        return {
            "message": "Account status is already set to the requested value.",
            "changed": False,
            "user": {
                "id": target_user.id,
                "full_name": target_user.full_name,
                "email": target_user.email,
                "role": target_user.role,
                "is_active": target_user.is_active,
            },
        }

    target_user.is_active = new_status

    audit_log = AdminAuditLog(
        actor_user_id=current_admin.id,
        target_user_id=target_user.id,
        action="activated" if new_status else "deactivated",
        previous_is_active=previous_status,
        new_is_active=new_status,
    )

    db.add(audit_log)

    try:
        db.commit()
        db.refresh(target_user)
    except Exception:
        db.rollback()
        raise

    return {
        "message": (
            "Account activated successfully."
            if new_status
            else "Account deactivated successfully."
        ),
        "changed": True,
        "user": {
            "id": target_user.id,
            "full_name": target_user.full_name,
            "email": target_user.email,
            "role": target_user.role,
            "is_active": target_user.is_active,
        },
    }



@app.patch("/admin/users/{user_id}/role")
def update_user_role(
    user_id: int,
    role_data: AdminRoleUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_super_admin),
):
    """Promote a user to admin or demote an admin to user."""

    target_user = (
        db.query(User)
        .filter(User.id == user_id)
        .with_for_update()
        .first()
    )

    if target_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    if target_user.role == "super_admin":
        raise HTTPException(
            status_code=403,
            detail="A Super Admin's role cannot be changed.",
        )

    previous_role = target_user.role
    new_role = role_data.role

    if previous_role == new_role:
        return {
            "message": "User already has the requested role.",
            "changed": False,
            "user": {
                "id": target_user.id,
                "full_name": target_user.full_name,
                "email": target_user.email,
                "role": target_user.role,
                "is_active": target_user.is_active,
            },
        }

    previous_status = target_user.is_active

    target_user.role = new_role

    audit_log = AdminAuditLog(
        actor_user_id=current_admin.id,
        target_user_id=target_user.id,
        action="role_changed",
        previous_is_active=previous_status,
        new_is_active=previous_status,
        previous_role=previous_role,
        new_role=new_role,
    )

    db.add(audit_log)

    try:
        db.commit()
        db.refresh(target_user)
    except Exception:
        db.rollback()
        raise

    return {
        "message": (
            "Administrator privileges granted successfully."
            if new_role == "admin"
            else "Administrator privileges removed successfully."
        ),
        "changed": True,
        "user": {
            "id": target_user.id,
            "full_name": target_user.full_name,
            "email": target_user.email,
            "role": target_user.role,
            "is_active": target_user.is_active,
        },
    }


# --------------------------------------------------
# EXPENSE VALIDATION
# --------------------------------------------------

class ExpenseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: FiniteFloat = Field(gt=0)
    category: str = Field(min_length=1, max_length=50)
    date: date

    @field_validator("name", "category")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be blank.")

        return value


def expense_response(expense: Expense):
    return {
        "id": expense.id,
        "name": expense.name,
        "amount": expense.amount,
        "category": expense.category,
        "date": expense.date.isoformat(),
    }


# --------------------------------------------------
# PUBLIC ENDPOINTS
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to FinanceAI!",
        "status": "Backend is running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


# --------------------------------------------------
# EXPENSE MANAGEMENT
# --------------------------------------------------

@app.post("/expenses", status_code=201)
def create_expense(
    expense: ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_expense = Expense(
        name=expense.name,
        amount=expense.amount,
        category=expense.category,
        date=expense.date,
        user_id=current_user.id,
    )

    try:
        db.add(db_expense)
        db.commit()
        db.refresh(db_expense)

        return {
            "message": "Expense saved successfully",
            "expense": expense_response(db_expense),
        }

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not save the expense.",
        ) from error


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=100)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Full name cannot be blank.")

        return value


@app.patch("/me")
def update_profile(
    profile: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.full_name = profile.full_name
    db.commit()
    db.refresh(current_user)

    return user_response(current_user)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


@app.post("/me/password")
def change_password(
    change: PasswordChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 400, not 401: the user is logged in, only this password is wrong.
    if not verify_password(
        change.current_password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=400,
            detail="Your current password is not correct.",
        )

    if change.new_password == change.current_password:
        raise HTTPException(
            status_code=400,
            detail="Please choose a password different from your current one.",
        )

    set_new_password(db, current_user, change.new_password)
    db.commit()

    return {"message": "Your password has been changed."}


class FinancesUpdate(BaseModel):
    monthly_budget: FiniteFloat = Field(default=0, ge=0, le=1e15)
    available_balance: FiniteFloat = Field(default=0, ge=0, le=1e15)


def finances_response(finances: UserFinances | None):
    return {
        "monthly_budget": finances.monthly_budget if finances else None,
        "available_balance": finances.available_balance if finances else None,
    }


@app.get("/me/finances")
def get_finances(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return finances_response(db.get(UserFinances, current_user.id))


@app.patch("/me/finances")
def update_finances(
    changes: FinancesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    finances = db.get(UserFinances, current_user.id)

    if finances is None:
        finances = UserFinances(user_id=current_user.id)
        db.add(finances)

    # Change only the figures that were sent.
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(finances, name, value)

    db.commit()
    db.refresh(finances)

    return finances_response(finances)


class BankAlertText(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@app.post("/expenses/read-alert")
def read_alert(
    alert: BankAlertText,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Suggest an expense from a pasted bank alert. Nothing is saved."""

    try:
        suggestion = read_bank_alert(alert.text)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    # Warn when an expense with the same amount and date already exists.
    possible_duplicate = (
        suggestion["date"] is not None
        and db.query(Expense)
        .filter(
            Expense.user_id == current_user.id,
            Expense.amount == suggestion["amount"],
            Expense.date == date.fromisoformat(suggestion["date"]),
        )
        .first()
        is not None
    )

    return {**suggestion, "possible_duplicate": possible_duplicate}


# --------------------------------------------------
# AUTOMATIC BANK ALERTS
# --------------------------------------------------

MAX_ALERT_BYTES = 8000
MAX_PENDING_ALERTS = 300


def hash_alert_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


async def alert_body(request: Request) -> str:
    content = bytearray()

    async for chunk in request.stream():
        content += chunk
        if len(content) > MAX_ALERT_BYTES:
            raise HTTPException(status_code=413, detail="This alert is too long.")

    return bytes(content).decode("utf-8", errors="replace").replace("\x00", "")


@app.post("/alerts/incoming")
def receive_alert(
    x_alert_key: str = Header(default="", max_length=200),
    text: str = Depends(alert_body),
    db: Session = Depends(get_db),
):
    """Receive one alert from a user's phone.

    The first line is the app's name and the rest is the alert. The key
    can only add alerts for review. It cannot read or change anything.
    """
    connection = (
        db.query(AlertConnection)
        .filter(AlertConnection.key_hash == hash_alert_key(x_alert_key))
        .first()
    )
    user = db.get(User, connection.user_id) if connection else None

    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="This alert key is not valid.")

    now = datetime.now(timezone.utc)
    app_name, _, message = text.strip().partition("\n")

    try:
        alert = read_bank_alert(message[:2000])
        result = {
            "debit": "added",
            "unknown": "added",
            "credit": "money_in",
            "failed": "failed_payment",
        }[alert["type"]]
    except ValueError:
        result = "not_a_payment"

    waiting = (
        db.query(func.count(PendingAlert.id))
        .filter(PendingAlert.user_id == user.id)
        .scalar()
    )

    if result == "added" and waiting >= MAX_PENDING_ALERTS:
        result = "too_many_waiting"

    if result == "added":
        name = alert["name"] or "Bank payment"

        chosen_before = (
            db.query(Expense.category)
            .filter(
                Expense.user_id == user.id,
                func.lower(Expense.name) == name.lower(),
            )
            .order_by(Expense.id.desc())
            .limit(1)
            .scalar()
        )
        to_own_account = (
            len(_name_words(user.full_name) & _name_words(name)) >= 2
        )

        db.add(
            PendingAlert(
                user_id=user.id,
                app_name=app_name.strip()[:50] or "Bank alert",
                name=name,
                amount=alert["amount"],
                category=(
                    chosen_before
                    or (NOT_SPENDING if to_own_account else alert["category"])
                    or "Others"
                ),
                date=(
                    date.fromisoformat(alert["date"])
                    if alert["date"]
                    else now.astimezone(NIGERIA_TIME).date()
                ),
                is_certain=alert["type"] == "debit",
                received_at=now,
            )
        )

    connection.last_received_at = now
    connection.last_result = result
    db.commit()

    return {"result": result}


@app.get("/alerts")
def list_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    connection = db.get(AlertConnection, current_user.id)

    alerts = (
        db.query(PendingAlert)
        .filter(PendingAlert.user_id == current_user.id)
        .order_by(PendingAlert.id)
        .all()
    )

    # Expenses already saved with the same amount and date.
    saved = Counter(
        (day, round(amount, 2))
        for day, amount in db.query(Expense.date, Expense.amount).filter(
            Expense.user_id == current_user.id,
            Expense.date.in_({alert.date for alert in alerts}),
        )
    )

    response = []
    last_seen: dict[tuple, datetime] = {}

    for alert in alerts:
        same = (alert.date, round(alert.amount, 2))
        repeat = (*same, alert.name.lower())

        # Phones sometimes send one notification twice within moments.
        sent_twice = (
            repeat in last_seen
            and alert.received_at - last_seen[repeat] <= timedelta(minutes=2)
        )
        last_seen[repeat] = alert.received_at

        already_saved = saved[same] > 0
        if already_saved:
            saved[same] -= 1

        response.append({
            "id": alert.id,
            "app_name": alert.app_name,
            "name": alert.name,
            "amount": alert.amount,
            "category": alert.category,
            "date": alert.date.isoformat(),
            "status": (
                "possible_duplicate" if already_saved
                else "sent_twice" if sent_twice
                else "new" if alert.is_certain
                else "unsure"
            ),
        })

    last_received = connection.last_received_at if connection else None
    if last_received and last_received.tzinfo is None:
        last_received = last_received.replace(tzinfo=timezone.utc)

    return {
        "connected": connection is not None,
        "last_received_at": last_received.isoformat() if last_received else None,
        "last_result": connection.last_result if connection else None,
        "alerts": response[::-1],
    }


@app.post("/alerts/connection", status_code=201)
def connect_phone(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new key for the user's phone. Any earlier key stops working."""

    key = f"fai_{secrets.token_urlsafe(32)}"
    db.merge(
        AlertConnection(
            user_id=current_user.id,
            key_hash=hash_alert_key(key),
            last_received_at=None,
            last_result=None,
        )
    )
    db.commit()

    return {"key": key}


@app.delete("/alerts/connection")
def disconnect_phone(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(AlertConnection).filter(
        AlertConnection.user_id == current_user.id
    ).delete()
    db.commit()

    return {"message": "Your phone has been disconnected."}


@app.delete("/alerts/{alert_id}")
def dismiss_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db.query(PendingAlert).filter(
        PendingAlert.id == alert_id,
        PendingAlert.user_id == current_user.id,
    ).delete()
    db.commit()

    return {"message": "Alert dismissed."}


async def uploaded_file(request: Request) -> bytes:
    """Read an uploaded file, stopping as soon as it is too large."""
    content = bytearray()

    async for chunk in request.stream():
        content += chunk
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(
                status_code=413,
                detail="This file is larger than 5 MB. Try a shorter period.",
            )

    return bytes(content)


@app.post("/expenses/read-statement")
def read_uploaded_statement(
    current_user: User = Depends(get_current_user),
    content: bytes = Depends(uploaded_file),
    db: Session = Depends(get_db),
):
    """List the payments in an Excel statement. Nothing is saved."""

    try:
        statement = read_statement(content)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error

    saved = (
        db.query(Expense)
        .filter(Expense.user_id == current_user.id)
        .order_by(Expense.id)
        .all()
    )

    imported = {expense.source_key for expense in saved if expense.source_key}

    # Reuse the category this user last chose for the same name.
    usual_category = {
        expense.name.lower(): expense.category for expense in saved
    }

    # Expenses added by hand or from an alert, which may be the same payment.
    other = Counter(
        (expense.date.isoformat(), round(expense.amount, 2))
        for expense in saved
        if not expense.source_key
    )

    for payment in statement["payments"]:
        chosen_before = usual_category.get(payment["name"].lower())
        payment["category"] = chosen_before or payment["category"] or "Others"

        same = (payment["date"], round(payment["amount"], 2))
        refunded = payment.pop("refunded")
        own_name = payment.pop("own_name")

        if payment["source_key"] in imported:
            payment["status"] = "already_added"
        elif refunded:
            payment["status"] = "refunded"
        elif other[same] > 0:
            other[same] -= 1
            payment["status"] = "possible_duplicate"
        elif own_name and not chosen_before:
            payment["status"] = "own_account"
            payment["category"] = NOT_SPENDING
        else:
            payment["status"] = "new"

    return statement


class CategoryChange(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = Field(min_length=1, max_length=50)


@app.patch("/expenses/category")
def change_category_by_name(
    change: CategoryChange,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Give every expense with this name the same category."""

    name = change.name.strip().lower()

    matching = [
        expense
        for expense in db.query(Expense).filter(
            Expense.user_id == current_user.id
        )
        if expense.name.strip().lower() == name
    ]

    if not matching:
        raise HTTPException(
            status_code=404,
            detail="No expenses have this name.",
        )

    for expense in matching:
        expense.category = change.category.strip() or "Others"

    db.commit()

    return {"updated": len(matching)}


class StatementExpense(ExpenseCreate):
    source_key: str = Field(pattern=r"^[0-9a-f]{64}$")


class ApprovedAlert(ExpenseCreate):
    id: int


class AlertApproval(BaseModel):
    alerts: list[ApprovedAlert] = Field(min_length=1, max_length=MAX_PENDING_ALERTS)


@app.post("/alerts/approve", status_code=201)
def approve_alerts(
    approval: AlertApproval,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save the approved alerts as expenses."""

    added = 0

    for alert in approval.alerts:
        # Only the request that removes the alert may save it, so tapping
        # twice cannot add the same payment twice.
        removed = db.query(PendingAlert).filter(
            PendingAlert.id == alert.id,
            PendingAlert.user_id == current_user.id,
        ).delete()

        if removed:
            db.add(
                Expense(
                    **alert.model_dump(exclude={"id"}),
                    user_id=current_user.id,
                )
            )
            added += 1

    db.commit()

    return {"added": added}


class StatementImport(BaseModel):
    expenses: list[StatementExpense] = Field(min_length=1, max_length=5000)


@app.post("/expenses/import", status_code=201)
def import_expenses(
    statement: StatementImport,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save the payments the user approved. All are saved, or none."""

    existing = {
        key
        for (key,) in db.query(Expense.source_key).filter(
            Expense.user_id == current_user.id,
            Expense.source_key.is_not(None),
        )
    }

    added = 0

    for expense in statement.expenses:
        if expense.source_key in existing:
            continue

        existing.add(expense.source_key)
        db.add(Expense(**expense.model_dump(), user_id=current_user.id))
        added += 1

    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This statement is already being added. Please check your expenses.",
        ) from error

    return {"added": added, "skipped": len(statement.expenses) - added}


@app.get("/expenses")
def list_expenses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expenses = (
        db.query(Expense)
        .filter(Expense.user_id == current_user.id)
        .order_by(Expense.date.desc(), Expense.id.desc())
        .all()
    )

    return [
        expense_response(expense)
        for expense in expenses
    ]


@app.put("/expenses/{expense_id}")
def update_expense(
    expense_id: int,
    expense: ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_expense = (
        db.query(Expense)
        .filter(
            Expense.id == expense_id,
            Expense.user_id == current_user.id,
        )
        .first()
    )

    if db_expense is None:
        raise HTTPException(
            status_code=404,
            detail="Expense not found.",
        )

    db_expense.name = expense.name
    db_expense.amount = expense.amount
    db_expense.category = expense.category
    db_expense.date = expense.date

    try:
        db.commit()
        db.refresh(db_expense)

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not update the expense.",
        ) from error

    return {
        "message": "Expense updated successfully",
        "expense": expense_response(db_expense),
    }


@app.delete("/expenses/{expense_id}")
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_expense = (
        db.query(Expense)
        .filter(
            Expense.id == expense_id,
            Expense.user_id == current_user.id,
        )
        .first()
    )

    if db_expense is None:
        raise HTTPException(
            status_code=404,
            detail="Expense not found.",
        )

    try:
        db.delete(db_expense)
        db.commit()

    except Exception as error:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not delete the expense.",
        ) from error

    return {
        "message": "Expense deleted successfully"
    }


# --------------------------------------------------
# AI SPENDING INSIGHTS
# --------------------------------------------------

@app.get("/ai/insights")
def get_ai_insights(
    budget: float | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expenses = (
        db.query(Expense)
        .filter(Expense.user_id == current_user.id)
        .order_by(Expense.date.desc())
        .all()
    )

    expense_data = [
        {
            "name": expense.name,
            "amount": expense.amount,
            "category": expense.category,
            "date": expense.date.isoformat(),
        }
        for expense in expenses
    ]

    try:
        insights = generate_spending_insights(
            expense_data,
            budget=budget,
        )

    except Exception as error:
        print(
            "AI insights generation failed: "
            f"{type(error).__name__}"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "AI insights are temporarily unavailable. "
                "Please try again shortly."
            ),
        ) from error

    return {
        "insights": insights,
        "expense_count": len(expense_data),
    }
