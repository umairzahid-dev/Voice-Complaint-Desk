from sqlmodel import Session, select

from core.config import settings
from core.security import hash_password
from database.session import engine
from models import SupportUser


SUPPORT_WORKERS = [
    (
        settings.support_agent_1_name,
        settings.support_agent_1_email,
        settings.support_agent_1_password,
    ),
    (
        settings.support_agent_2_name,
        settings.support_agent_2_email,
        settings.support_agent_2_password,
    ),
]


def seed_support_users() -> None:
    with Session(engine) as session:
        for name, email, password_secret in SUPPORT_WORKERS:
            password = password_secret.get_secret_value() if password_secret else ""
            is_placeholder = password.lower().startswith(
                ("replace-", "change-me", "your-")
            )
            if not name or not email or len(password) < 9 or is_placeholder:
                raise RuntimeError(
                    "Set SUPPORT_AGENT_1/2_NAME, SUPPORT_AGENT_1/2_EMAIL, "
                    "and real passwords of at least 9 characters in .env "
                    "(not example placeholders)."
                )

            normalized_email = email.strip().lower()
            user = session.exec(
                select(SupportUser).where(SupportUser.email == normalized_email)
            ).first()
            if user:
                print(f"Already exists: {normalized_email}")
                continue
            session.add(
                SupportUser(
                    display_name=name.strip(),
                    email=normalized_email,
                    password_hash=hash_password(password),
                    role="agent",
                )
            )
            print(f"Added support worker: {normalized_email}")
        session.commit()
    print("Support worker seeding complete.")


if __name__ == "__main__":
    seed_support_users()
