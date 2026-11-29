
from unittest.mock import Mock

from fastapi.testclient import TestClient

from database import SessionLocal
from models import AdminAuditLog, User


def register_user(
    client: TestClient,
    email: str = "user@example.com",
    password: str = "SecurePass123",
    full_name: str = "Test User",
):
    return client.post(
        "/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
        },
    )


def login_user(
    client: TestClient,
    email: str = "user@example.com",
    password: str = "SecurePass123",
):
    response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )

    return response


def auth_headers(token: str):
    return {"Authorization": f"Bearer {token}"}


def set_user_role(email: str, role: str):
    """Change a user's role in the isolated test database."""
    db = SessionLocal()

    try:
        user = db.query(User).filter(User.email == email).first()

        assert user is not None, f"Test user {email} was not found."

        user.role = role
        db.commit()
    finally:
        db.close()


def test_health_endpoint_is_public(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_user_can_register(client):
    response = register_user(client)

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "user@example.com"
    assert response.json()["user"]["full_name"] == "Test User"
    assert "password" not in response.json()["user"]
    assert "password_hash" not in response.json()["user"]


def test_registration_normalizes_email_and_name(client):
    response = register_user(
        client,
        email="  ",
        full_name="  Test User  ",
    )

    # An invalid email should be rejected.
    assert response.status_code == 422

    response = register_user(
        client,
        email="USER@EXAMPLE.COM",
        full_name="  Test User  ",
    )

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "user@example.com"
    assert response.json()["user"]["full_name"] == "Test User"


def test_duplicate_email_registration_is_rejected(client):
    first = register_user(client)
    second = register_user(
        client,
        email="USER@EXAMPLE.COM",
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_user_can_login(client):
    register_user(client)

    response = login_user(client)

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]
    assert response.json()["user"]["email"] == "user@example.com"


def test_login_rejects_wrong_password(client):
    register_user(client)

    response = login_user(
        client,
        password="WrongPassword123",
    )

    assert response.status_code == 401


def test_expenses_require_authentication(client):
    response = client.get("/expenses")

    assert response.status_code == 401


def test_ai_insights_require_authentication(client):
    response = client.get("/ai/insights")

    assert response.status_code == 401


def test_users_can_only_view_their_own_expenses(client):
    register_user(client)

    first_login = login_user(client)
    first_token = first_login.json()["access_token"]

    first_expense = client.post(
        "/expenses",
        headers=auth_headers(first_token),
        json={
            "name": "Groceries",
            "amount": 5000,
            "category": "Food",
            "date": "2026-11-03",
        },
    )

    assert first_expense.status_code == 201

    register_user(
        client,
        email="another@example.com",
        full_name="Another User",
    )

    second_login = login_user(
        client,
        email="another@example.com",
    )
    second_token = second_login.json()["access_token"]

    second_expense = client.post(
        "/expenses",
        headers=auth_headers(second_token),
        json={
            "name": "Transport",
            "amount": 2000,
            "category": "Transport",
            "date": "2026-11-03",
        },
    )

    assert second_expense.status_code == 201

    first_user_expenses = client.get(
        "/expenses",
        headers=auth_headers(first_token),
    )

    second_user_expenses = client.get(
        "/expenses",
        headers=auth_headers(second_token),
    )

    assert len(first_user_expenses.json()) == 1
    assert first_user_expenses.json()[0]["name"] == "Groceries"

    assert len(second_user_expenses.json()) == 1
    assert second_user_expenses.json()[0]["name"] == "Transport"


def test_user_cannot_update_another_users_expense(client):
    register_user(client)

    first_token = login_user(client).json()["access_token"]

    expense = client.post(
        "/expenses",
        headers=auth_headers(first_token),
        json={
            "name": "Groceries",
            "amount": 5000,
            "category": "Food",
            "date": "2026-11-03",
        },
    ).json()["expense"]

    register_user(
        client,
        email="another@example.com",
    )

    second_token = login_user(
        client,
        email="another@example.com",
    ).json()["access_token"]

    response = client.put(
        f"/expenses/{expense['id']}",
        headers=auth_headers(second_token),
        json={
            "name": "Changed expense",
            "amount": 1000,
            "category": "Food",
            "date": "2026-11-03",
        },
    )

    assert response.status_code == 404


def test_user_cannot_delete_another_users_expense(client):
    register_user(client)

    first_token = login_user(client).json()["access_token"]

    expense = client.post(
        "/expenses",
        headers=auth_headers(first_token),
        json={
            "name": "Groceries",
            "amount": 5000,
            "category": "Food",
            "date": "2026-11-03",
        },
    ).json()["expense"]

    register_user(
        client,
        email="another@example.com",
    )

    second_token = login_user(
        client,
        email="another@example.com",
    ).json()["access_token"]

    response = client.delete(
        f"/expenses/{expense['id']}",
        headers=auth_headers(second_token),
    )

    assert response.status_code == 404


def test_ai_insights_only_receive_current_users_expenses(
    client,
    monkeypatch,
):
    import main

    register_user(client)

    first_token = login_user(client).json()["access_token"]

    client.post(
        "/expenses",
        headers=auth_headers(first_token),
        json={
            "name": "Groceries",
            "amount": 5000,
            "category": "Food",
            "date": "2026-11-03",
        },
    )

    register_user(
        client,
        email="another@example.com",
    )

    second_token = login_user(
        client,
        email="another@example.com",
    ).json()["access_token"]

    client.post(
        "/expenses",
        headers=auth_headers(second_token),
        json={
            "name": "Transport",
            "amount": 2000,
            "category": "Transport",
            "date": "2026-11-03",
        },
    )

    mock_generator = Mock(
        return_value="Your spending is within budget."
    )

    monkeypatch.setattr(
        main,
        "generate_spending_insights",
        mock_generator,
    )

    response = client.get(
        "/ai/insights?budget=10000",
        headers=auth_headers(first_token),
    )

    assert response.status_code == 200
    assert response.json()["expense_count"] == 1

    expenses_sent_to_ai = mock_generator.call_args.args[0]

    assert len(expenses_sent_to_ai) == 1
    assert expenses_sent_to_ai[0]["name"] == "Groceries"
    assert expenses_sent_to_ai[0]["category"] == "Food"


def test_regular_user_cannot_access_admin_overview(client):
    register_user(client)

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/overview",
        headers=auth_headers(token),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Administrator access required."


def test_admin_can_access_admin_overview(client):
    register_user(client)

    set_user_role("user@example.com", "admin")

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/overview",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total_users"] == 1
    assert response.json()["active_users"] == 1
def test_regular_user_cannot_view_administrators(client):
    register_user(client)

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/administrators",
        headers=auth_headers(token),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Super administrator access required."
    )


def test_admin_cannot_view_administrators(client):
    register_user(client)

    set_user_role("user@example.com", "admin")

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/administrators",
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_super_admin_can_view_administrators(client):
    register_user(client)

    set_user_role("user@example.com", "super_admin")

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/administrators",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    administrators = response.json()["administrators"]

    assert len(administrators) == 1
    assert administrators[0]["email"] == "user@example.com"
    assert administrators[0]["role"] == "super_admin"

    assert "password" not in administrators[0]
    assert "password_hash" not in administrators[0]


def test_regular_user_cannot_access_admin_users(client):
    register_user(client)

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/users",
        headers=auth_headers(token),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Administrator access required."
    )


def test_admin_can_list_users_without_sensitive_fields(client):
    register_user(client)
    set_user_role("user@example.com", "admin")

    register_user(
        client,
        email="another@example.com",
        full_name="Another User",
    )

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/users",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["users"]) == 2

    for user in data["users"]:
        assert set(user.keys()) == {
            "id",
            "full_name",
            "email",
            "role",
            "is_active",
            "created_at",
        }

        assert "password" not in user
        assert "password_hash" not in user


def test_admin_can_search_users_by_name_and_email(client):
    register_user(client)
    set_user_role("user@example.com", "admin")

    register_user(
        client,
        email="jane@example.com",
        full_name="Jane Doe",
    )

    token = login_user(client).json()["access_token"]
    headers = auth_headers(token)

    name_response = client.get(
        "/admin/users",
        params={"search": "Jane"},
        headers=headers,
    )

    email_response = client.get(
        "/admin/users",
        params={"search": "JANE@EXAMPLE.COM"},
        headers=headers,
    )

    assert name_response.status_code == 200
    assert name_response.json()["total"] == 1
    assert name_response.json()["users"][0]["full_name"] == "Jane Doe"

    assert email_response.status_code == 200
    assert email_response.json()["total"] == 1
    assert email_response.json()["users"][0]["email"] == "jane@example.com"


def test_super_admin_can_access_admin_users(client):
    register_user(client)
    set_user_role("user@example.com", "super_admin")

    token = login_user(client).json()["access_token"]

    response = client.get(
        "/admin/users",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1



def test_super_admin_can_deactivate_user_account(client):
    register_user(
        client,
        email="target@example.com",
        full_name="Target User",
    )

    register_user(
        client,
        email="super@example.com",
        full_name="Super Admin",
    )

    set_user_role("super@example.com", "super_admin")

    token = login_user(
        client,
        email="super@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": False},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["changed"] is True
    assert response.json()["user"]["is_active"] is False

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "target@example.com"
        ).first()

        audit = db.query(AdminAuditLog).filter(
            AdminAuditLog.target_user_id == target_id
        ).first()

        assert target.is_active is False
        assert audit is not None
        assert audit.action == "deactivated"
        assert audit.previous_is_active is True
        assert audit.new_is_active is False
    finally:
        db.close()


def test_super_admin_can_activate_inactive_user_account(client):
    register_user(
        client,
        email="inactive@example.com",
    )

    register_user(
        client,
        email="super@example.com",
    )

    set_user_role("super@example.com", "super_admin")

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "inactive@example.com"
        ).first()
        target.is_active = False
        db.commit()
        target_id = target.id
    finally:
        db.close()

    token = login_user(
        client,
        email="super@example.com",
    ).json()["access_token"]

    response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": True},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["changed"] is True
    assert response.json()["user"]["is_active"] is True



def test_regular_user_cannot_change_account_status(client):
    register_user(client, email="target@example.com")
    register_user(client, email="regular@example.com")

    token = login_user(
        client,
        email="regular@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": False},
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_normal_admin_cannot_change_account_status(client):
    register_user(client, email="target@example.com")
    register_user(client, email="admin@example.com")

    set_user_role("admin@example.com", "admin")

    token = login_user(
        client,
        email="admin@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": False},
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_super_admin_cannot_change_own_account_status(client):
    register_user(
        client,
        email="super@example.com",
    )

    set_user_role("super@example.com", "super_admin")

    db = SessionLocal()
    try:
        super_admin = db.query(User).filter(
            User.email == "super@example.com"
        ).first()
        super_admin_id = super_admin.id
    finally:
        db.close()

    token = login_user(
        client,
        email="super@example.com",
    ).json()["access_token"]

    response = client.patch(
        f"/admin/users/{super_admin_id}/status",
        json={"is_active": False},
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_super_admin_cannot_change_another_super_admin_status(client):
    register_user(client, email="first@example.com")
    register_user(client, email="second@example.com")

    set_user_role("first@example.com", "super_admin")
    set_user_role("second@example.com", "super_admin")

    token = login_user(
        client,
        email="first@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "second@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": False},
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_repeating_account_status_does_not_create_duplicate_audit(client):
    register_user(client, email="target@example.com")
    register_user(client, email="super@example.com")

    set_user_role("super@example.com", "super_admin")

    token = login_user(
        client,
        email="super@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": True},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["changed"] is False

    db = SessionLocal()
    try:
        audit_count = db.query(AdminAuditLog).filter(
            AdminAuditLog.target_user_id == target_id
        ).count()

        assert audit_count == 0
    finally:
        db.close()



def test_super_admin_cannot_change_nonexistent_user(client):
    register_user(client, email="super@example.com")
    set_user_role("super@example.com", "super_admin")

    token = login_user(
        client,
        email="super@example.com",
    ).json()["access_token"]

    response = client.patch(
        "/admin/users/999999/status",
        json={"is_active": False},
        headers=auth_headers(token),
    )

    assert response.status_code == 404








def test_super_admin_can_view_audit_logs(client):
    register_user(client, email="audit-target@example.com")
    register_user(client, email="audit-super@example.com")

    set_user_role("audit-super@example.com", "super_admin")

    token = login_user(
        client,
        email="audit-super@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "audit-target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    # Create two audit records through the real account-status endpoint.
    deactivate_response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": False},
        headers=auth_headers(token),
    )
    assert deactivate_response.status_code == 200

    activate_response = client.patch(
        f"/admin/users/{target_id}/status",
        json={"is_active": True},
        headers=auth_headers(token),
    )
    assert activate_response.status_code == 200

    response = client.get(
        "/admin/audit-logs",
        headers=auth_headers(token),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["audit_logs"]) == 2

    record = data["audit_logs"][0]

    assert record["actor"]["email"] == "audit-super@example.com"
    assert record["target"]["email"] == "audit-target@example.com"
    assert record["action"] in ["activated", "deactivated"]
    assert record["created_at"] is not None

    actions = {log["action"] for log in data["audit_logs"]}
    assert actions == {"activated", "deactivated"}


def test_normal_admin_cannot_view_audit_logs(client):
    register_user(client, email="audit-admin@example.com")
    set_user_role("audit-admin@example.com", "admin")

    token = login_user(
        client,
        email="audit-admin@example.com",
    ).json()["access_token"]

    response = client.get(
        "/admin/audit-logs",
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_regular_user_cannot_view_audit_logs(client):
    register_user(client, email="audit-regular@example.com")

    token = login_user(
        client,
        email="audit-regular@example.com",
    ).json()["access_token"]

    response = client.get(
        "/admin/audit-logs",
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_super_admin_can_promote_user_to_admin(client):
    register_user(client, email="promote-target@example.com")
    register_user(client, email="promote-super@example.com")
    set_user_role("promote-super@example.com", "super_admin")

    token = login_user(
        client,
        email="promote-super@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "promote-target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/role",
        json={"role": "admin"},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["changed"] is True
    assert response.json()["user"]["role"] == "admin"

    db = SessionLocal()
    try:
        target = db.query(User).filter(User.id == target_id).first()
        audit = db.query(AdminAuditLog).filter(
            AdminAuditLog.target_user_id == target_id
        ).first()

        assert target.role == "admin"
        assert audit is not None
        assert audit.action == "role_changed"
        assert audit.previous_role == "user"
        assert audit.new_role == "admin"
    finally:
        db.close()


def test_super_admin_can_demote_admin_to_user(client):
    register_user(client, email="demote-target@example.com")
    register_user(client, email="demote-super@example.com")

    set_user_role("demote-target@example.com", "admin")
    set_user_role("demote-super@example.com", "super_admin")

    token = login_user(
        client,
        email="demote-super@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "demote-target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/role",
        json={"role": "user"},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["changed"] is True
    assert response.json()["user"]["role"] == "user"

    db = SessionLocal()
    try:
        target = db.query(User).filter(User.id == target_id).first()
        audit = db.query(AdminAuditLog).filter(
            AdminAuditLog.target_user_id == target_id
        ).first()

        assert target.role == "user"
        assert audit is not None
        assert audit.previous_role == "admin"
        assert audit.new_role == "user"
    finally:
        db.close()


def test_regular_user_cannot_change_user_role(client):
    register_user(client, email="role-regular@example.com")
    register_user(client, email="role-target@example.com")

    token = login_user(
        client,
        email="role-regular@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "role-target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/role",
        json={"role": "admin"},
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_normal_admin_cannot_change_user_role(client):
    register_user(client, email="role-admin@example.com")
    register_user(client, email="role-admin-target@example.com")

    set_user_role("role-admin@example.com", "admin")

    token = login_user(
        client,
        email="role-admin@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "role-admin-target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/role",
        json={"role": "admin"},
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_super_admin_cannot_change_super_admin_role(client):
    register_user(client, email="role-super-one@example.com")
    register_user(client, email="role-super-two@example.com")

    set_user_role("role-super-one@example.com", "super_admin")
    set_user_role("role-super-two@example.com", "super_admin")

    token = login_user(
        client,
        email="role-super-one@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "role-super-two@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/role",
        json={"role": "user"},
        headers=auth_headers(token),
    )

    assert response.status_code == 403


def test_role_update_rejects_invalid_role(client):
    register_user(client, email="invalid-role-target@example.com")
    register_user(client, email="invalid-role-super@example.com")
    set_user_role("invalid-role-super@example.com", "super_admin")

    token = login_user(
        client,
        email="invalid-role-super@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "invalid-role-target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/role",
        json={"role": "super_admin"},
        headers=auth_headers(token),
    )

    assert response.status_code == 422


def test_super_admin_cannot_change_nonexistent_user_role(client):
    register_user(client, email="missing-role-super@example.com")
    set_user_role("missing-role-super@example.com", "super_admin")

    token = login_user(
        client,
        email="missing-role-super@example.com",
    ).json()["access_token"]

    response = client.patch(
        "/admin/users/999999/role",
        json={"role": "admin"},
        headers=auth_headers(token),
    )

    assert response.status_code == 404


def test_repeating_role_update_does_not_create_duplicate_audit(client):
    register_user(client, email="repeat-role-target@example.com")
    register_user(client, email="repeat-role-super@example.com")
    set_user_role("repeat-role-super@example.com", "super_admin")

    token = login_user(
        client,
        email="repeat-role-super@example.com",
    ).json()["access_token"]

    db = SessionLocal()
    try:
        target = db.query(User).filter(
            User.email == "repeat-role-target@example.com"
        ).first()
        target_id = target.id
    finally:
        db.close()

    response = client.patch(
        f"/admin/users/{target_id}/role",
        json={"role": "user"},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["changed"] is False

    db = SessionLocal()
    try:
        audit_count = db.query(AdminAuditLog).filter(
            AdminAuditLog.target_user_id == target_id
        ).count()

        assert audit_count == 0
    finally:
        db.close()
