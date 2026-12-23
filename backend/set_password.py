"""Set a new password for an existing account from the command line.

For the project owner only: it needs direct access to the database.
It changes the password and nothing else (same ID, role and expenses).
"""

from getpass import getpass

from dotenv import load_dotenv

load_dotenv()

from sqlalchemy import inspect

from database import SessionLocal, engine
from models import PasswordResetToken, User
from password_reset import set_new_password
from security import hash_password


def set_password():
    # Show where we are connected, without showing any credentials.
    print("\nFinanceAI - Set Account Password")
    print("--------------------------------")
    print(f"Database type: {engine.url.get_backend_name()}")
    print(f"Database host: {engine.url.host or 'local file'}")
    print(f"Database name: {engine.url.database}")

    email = input("\nEnter the account email: ").strip().lower()

    db = SessionLocal()

    try:
        user = db.query(User).filter(User.email == email).first()

        if user is None:
            print("\nNo account with this email exists in THIS database.")
            print("No changes were made.")
            return

        print("\nAccount found:")
        print(f"ID: {user.id}")
        print(f"Name: {user.full_name}")
        print(f"Role: {user.role}")
        print(f"Active: {user.is_active}")

        print("\nYour typing will not be shown. Press Ctrl+C to cancel.")
        password = getpass("New password (8 to 128 characters): ")

        if not 8 <= len(password) <= 128:
            print("\nPassword must be 8 to 128 characters. No changes were made.")
            return

        if getpass("Type it again: ") != password:
            print("\nPasswords do not match. No changes were made.")
            return

        # The reset-token table may not exist yet in production.
        if inspect(engine).has_table(PasswordResetToken.__tablename__):
            set_new_password(db, user, password)
        else:
            user.password_hash = hash_password(password)

        db.commit()
        print("\nPassword changed. You can now log in with it.")
    except KeyboardInterrupt:
        print("\nCancelled. No changes were made.")
    finally:
        db.close()


if __name__ == "__main__":
    set_password()
