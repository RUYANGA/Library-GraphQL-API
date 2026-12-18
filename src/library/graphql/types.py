"""GraphQL output types."""

from enum import Enum

import strawberry
import strawberry_django
from strawberry import auto

from library import models

from .filters import (
    AuthorFilter,
    AuthorOrder,
    BookFilter,
    BookOrder,
    LoanFilter,
    LoanOrder,
    MemberFilter,
    MemberOrder,
)


@strawberry_django.type(models.Author, filters=AuthorFilter, ordering=AuthorOrder)
class Author:
    id: auto
    name: auto
    bio: auto
    birth_date: auto
    created_at: auto
    books: list["Book"]


@strawberry_django.type(models.Book, filters=BookFilter, ordering=BookOrder)
class Book:
    id: auto
    title: auto
    isbn: auto
    published_year: auto
    total_copies: auto
    available_copies: auto
    created_at: auto
    author: Author
    loans: list["Loan"]

    @strawberry_django.field(only=["available_copies"])
    def is_available(self) -> bool:
        return self.available_copies > 0


@strawberry_django.type(models.Member, filters=MemberFilter, ordering=MemberOrder)
class Member:
    id: auto
    full_name: auto
    email: auto
    is_active: auto
    created_at: auto
    loans: list["Loan"]


@strawberry_django.type(models.Loan, filters=LoanFilter, ordering=LoanOrder)
class Loan:
    id: auto
    borrowed_at: auto
    due_date: auto
    returned_at: auto
    book: Book
    member: Member

    @strawberry_django.field(only=["returned_at"])
    def is_returned(self) -> bool:
        return self.returned_at is not None

    @strawberry_django.field(only=["returned_at", "due_date"])
    def is_overdue(self) -> bool:
        return self.is_overdue


# --- Subscription payloads ----------------------------------------------------


@strawberry.enum
class LoanAction(Enum):
    BORROWED = "borrowed"
    RETURNED = "returned"


@strawberry.type
class LoanEvent:
    action: LoanAction
    loan: Loan
