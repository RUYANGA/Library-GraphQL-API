"""
GraphQL input types for mutations.

In `Update*` inputs every field is optional. A field that is left out, or sent
as `null`, is not changed. This lets clients send every field with `null` as a
placeholder and fill in only what they want to change.
"""

from dataclasses import fields
from datetime import date
from typing import Any

import strawberry
from strawberry import UNSET


def provided_fields(data: Any, exclude: tuple[str, ...] = ("id",)) -> dict[str, Any]:
    """Return only the fields the client gave a value (not left out, not null)."""
    return {
        f.name: value
        for f in fields(data)
        if f.name not in exclude and (value := getattr(data, f.name)) is not UNSET and value is not None
    }


# --- Authors ------------------------------------------------------------------


@strawberry.input
class CreateAuthorInput:
    name: str
    bio: str = ""
    birth_date: date | None = None


@strawberry.input
class UpdateAuthorInput:
    id: strawberry.ID
    name: str | None = UNSET
    bio: str | None = UNSET
    birth_date: date | None = UNSET


# --- Books --------------------------------------------------------------------


@strawberry.input
class CreateBookInput:
    title: str
    isbn: str
    author_id: strawberry.ID
    total_copies: int = 1
    published_year: int | None = None


@strawberry.input
class UpdateBookInput:
    id: strawberry.ID
    title: str | None = UNSET
    isbn: str | None = UNSET
    author_id: strawberry.ID | None = UNSET
    total_copies: int | None = UNSET
    published_year: int | None = UNSET


# --- Members ------------------------------------------------------------------


@strawberry.input
class RegisterMemberInput:
    full_name: str
    email: str


@strawberry.input
class UpdateMemberInput:
    id: strawberry.ID
    full_name: str | None = UNSET
    email: str | None = UNSET
    is_active: bool | None = UNSET


# --- Loans --------------------------------------------------------------------


@strawberry.input
class BorrowBookInput:
    book_id: strawberry.ID
    member_id: strawberry.ID
    loan_days: int | None = strawberry.field(
        default=None,
        description="Defaults to the library's standard loan period.",
    )
