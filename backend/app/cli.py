"""CLI commands for creating admin users and seeding the question bank."""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from app.config import get_settings
from app.container import build_container
from app.domain.entities import Category, Question, User
from app.domain.enums import Difficulty, InterviewType, Role, RoleTrack
from app.domain.ports.unit_of_work import UnitOfWork
from app.infrastructure.security.bcrypt_hasher import BcryptPasswordHasher


async def create_admin(email: str, password: str) -> None:
    """Create an active, verified ADMIN user account."""
    container = build_container(get_settings())
    hasher = BcryptPasswordHasher()
    now = container.clock.now()
    try:
        async with container.uow_factory() as uow:
            existing = await uow.users.get_by_email(email.strip().lower())
            if existing is not None:
                print(f"User {email} already exists.")
                return
            await uow.users.create(
                User(
                    id=uuid4(),
                    email=email.strip().lower(),
                    password_hash=hasher.hash(password),
                    role=Role.ADMIN,
                    is_active=True,
                    is_email_verified=True,
                    failed_login_count=0,
                    locked_until=None,
                    created_at=now,
                    updated_at=now,
                )
            )
        print(f"Admin user {email} created.")
    finally:
        await container.dispose()


async def _insert_seed_item(uow: UnitOfWork, item: dict[str, str], now: datetime) -> None:
    track = RoleTrack(item["role_track"])
    cat = await uow.categories.get_by_name_track(item["category"], track)
    if cat is None:
        cat = await uow.categories.create(
            Category(uuid4(), item["category"], track, True, now, now)
        )
    await uow.questions.create(
        Question(
            uuid4(),
            cat.id,
            item["topic"],
            Difficulty(item["difficulty"]),
            InterviewType(item["interview_type"]),
            item["text"],
            item.get("answer_guidance"),
            True,
            False,
            now,
            now,
        )
    )


async def seed_questions(seed_path: Path) -> None:
    """Seed categories and questions from JSON file idempotently."""
    data = json.loads(seed_path.read_text(encoding="utf-8"))  # noqa: ASYNC240
    container = build_container(get_settings())
    now = container.clock.now()
    try:
        async with container.uow_factory() as uow:
            for item in data:
                await _insert_seed_item(uow, item, now)
        print(f"Seeded {len(data)} questions.")
    finally:
        await container.dispose()


def main() -> None:
    """Entrypoint for python -m app.cli."""
    parser = argparse.ArgumentParser(description="InterviewIQ management CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    admin_cmd = sub.add_parser("create-admin", help="Create initial admin user")
    admin_cmd.add_argument("--email", required=True)
    admin_cmd.add_argument("--password", required=True)

    seed_cmd = sub.add_parser("seed-questions", help="Seed question bank from JSON")
    seed_cmd.add_argument(
        "--file",
        default=str(Path(__file__).resolve().parents[1] / "seed" / "questions.json"),
    )

    args = parser.parse_args()
    if args.command == "create-admin":
        asyncio.run(create_admin(args.email, args.password))
    elif args.command == "seed-questions":
        asyncio.run(seed_questions(Path(args.file)))


if __name__ == "__main__":
    main()
