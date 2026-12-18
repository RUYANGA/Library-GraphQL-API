"""Filter and ordering inputs used by the list queries."""

import strawberry_django
from django.db.models import Q
from django.utils import timezone
from strawberry import auto

from library import models

# --- Filters ------------------------------------------------------------------


@strawberry_django.filter_type(models.Author, lookups=True)
class AuthorFilter:
    id: auto
    name: auto
    birth_date: auto


@strawberry_django.filter_type(models.Book, lookups=True)
class BookFilter:
    id: auto
    title: auto
    isbn: auto
    published_year: auto
    author: AuthorFilter | None

    @strawberry_django.filter_field
    def is_available(self, value: bool, prefix: str) -> Q:
        q = Q(**{f"{prefix}available_copies__gt": 0})
        return q if value else ~q


@strawberry_django.filter_type(models.Member, lookups=True)
class MemberFilter:
    id: auto
    full_name: auto
    email: auto
    is_active: auto


@strawberry_django.filter_type(models.Loan, lookups=True)
class LoanFilter:
    id: auto
    due_date: auto
    book: BookFilter | None
    member: MemberFilter | None

    @strawberry_django.filter_field
    def is_active(self, value: bool, prefix: str) -> Q:
        return Q(**{f"{prefix}returned_at__isnull": value})

    @strawberry_django.filter_field
    def is_overdue(self, value: bool, prefix: str) -> Q:
        q = Q(**{f"{prefix}returned_at__isnull": True, f"{prefix}due_date__lt": timezone.localdate()})
        return q if value else ~q


# --- Ordering -----------------------------------------------------------------


@strawberry_django.order_type(models.Author)
class AuthorOrder:
    name: auto
    birth_date: auto
    created_at: auto


@strawberry_django.order_type(models.Book)
class BookOrder:
    title: auto
    published_year: auto
    available_copies: auto
    created_at: auto


@strawberry_django.order_type(models.Member)
class MemberOrder:
    full_name: auto
    email: auto
    created_at: auto


@strawberry_django.order_type(models.Loan)
class LoanOrder:
    borrowed_at: auto
    due_date: auto
    returned_at: auto
