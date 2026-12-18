"""
Business logic for the library.

Every write goes through this module, so the rules apply the same way whether
the caller is GraphQL, the admin, a management command or a test. These
functions are synchronous. Async callers wrap them in `sync_to_async`.
"""

from datetime import date, timedelta
from typing import Any, TypeVar

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from .exceptions import LibraryError, NotFoundError
from .models import Author, Book, Loan, Member

M = TypeVar("M", bound=models.Model)


# --- Helpers ------------------------------------------------------------------


def _get(model: type[M], pk: Any, queryset: models.QuerySet | None = None) -> M:
    qs = queryset if queryset is not None else model.objects.all()
    try:
        return qs.get(pk=pk)
    except (model.DoesNotExist, ValueError, TypeError):
        raise NotFoundError(f"{model.__name__} with id {pk} not found.") from None


def _save(instance: M) -> M:
    """Validate the model, then save it, with Django errors turned into `LibraryError`."""
    try:
        instance.full_clean()
    except ValidationError as exc:
        messages = [
            f"{field}: {msg}" if field != "__all__" else msg
            for field, errors in exc.message_dict.items()
            for msg in errors
        ]
        raise LibraryError(" ".join(messages)) from None
    instance.save()
    return instance


def get_book(book_id: Any) -> Book:
    return _get(Book, book_id, Book.objects.select_related("author"))


def get_loan(loan_id: Any) -> Loan:
    return _get(Loan, loan_id, Loan.objects.select_related("book__author", "member"))


# --- Authors ------------------------------------------------------------------


def create_author(*, name: str, bio: str = "", birth_date: date | None = None) -> Author:
    return _save(Author(name=name, bio=bio, birth_date=birth_date))


def update_author(author_id: Any, **changes: Any) -> Author:
    author = _get(Author, author_id)
    for field, value in changes.items():
        setattr(author, field, value)
    return _save(author)


def delete_author(author_id: Any) -> None:
    author = _get(Author, author_id)
    if author.books.exists():
        raise LibraryError("Cannot delete an author who still has books. Delete the books first.")
    author.delete()


# --- Books --------------------------------------------------------------------


def create_book(
    *,
    title: str,
    isbn: str,
    author_id: Any,
    total_copies: int = 1,
    published_year: int | None = None,
) -> Book:
    author = _get(Author, author_id)
    book = Book(
        title=title,
        isbn=isbn,
        author=author,
        published_year=published_year,
        total_copies=total_copies,
        available_copies=total_copies,
    )
    return _save(book)


@transaction.atomic
def update_book(book_id: Any, **changes: Any) -> Book:
    book = _get(Book, book_id, Book.objects.select_for_update())

    if "author_id" in changes:
        book.author = _get(Author, changes.pop("author_id"))

    if "total_copies" in changes:
        new_total = changes.pop("total_copies")
        on_loan = book.total_copies - book.available_copies
        if new_total < on_loan:
            raise LibraryError(
                f"Cannot set total copies to {new_total}: {on_loan} copies are currently on loan."
            )
        book.total_copies = new_total
        book.available_copies = new_total - on_loan

    for field, value in changes.items():
        setattr(book, field, value)
    _save(book)
    return get_book(book.pk)


def delete_book(book_id: Any) -> None:
    book = _get(Book, book_id)
    if book.loans.exists():
        raise LibraryError("Cannot delete a book with loan history.")
    book.delete()


# --- Members ------------------------------------------------------------------


def register_member(*, full_name: str, email: str) -> Member:
    return _save(Member(full_name=full_name, email=email.strip().lower()))


def update_member(member_id: Any, **changes: Any) -> Member:
    member = _get(Member, member_id)
    if "email" in changes and changes["email"]:
        changes["email"] = changes["email"].strip().lower()
    for field, value in changes.items():
        setattr(member, field, value)
    return _save(member)


# --- Loans --------------------------------------------------------------------


@transaction.atomic
def borrow_book(*, book_id: Any, member_id: Any, loan_days: int | None = None) -> Loan:
    # Lock the book row so two concurrent borrows cannot take the last copy.
    book = _get(Book, book_id, Book.objects.select_for_update())
    member = _get(Member, member_id)

    if not member.is_active:
        raise LibraryError(f"Member {member.full_name} is not active.")
    if book.available_copies < 1:
        raise LibraryError(f'No copies of "{book.title}" are available.')
    if Loan.objects.active().filter(book=book, member=member).exists():
        raise LibraryError(f'{member.full_name} already has "{book.title}" on loan.')

    max_loans = settings.LIBRARY_MAX_ACTIVE_LOANS
    if Loan.objects.active().filter(member=member).count() >= max_loans:
        raise LibraryError(f"{member.full_name} has reached the limit of {max_loans} active loans.")
    if Loan.objects.overdue().filter(member=member).exists():
        raise LibraryError(f"{member.full_name} has overdue books and cannot borrow more.")

    days = loan_days if loan_days is not None else settings.LIBRARY_LOAN_PERIOD_DAYS
    if days < 1:
        raise LibraryError("Loan period must be at least 1 day.")

    book.available_copies -= 1
    book.save(update_fields=["available_copies", "updated_at"])

    loan = Loan.objects.create(
        book=book,
        member=member,
        due_date=timezone.localdate() + timedelta(days=days),
    )
    return get_loan(loan.pk)


@transaction.atomic
def return_book(*, loan_id: Any) -> Loan:
    loan = _get(Loan, loan_id, Loan.objects.select_for_update())
    if loan.is_returned:
        raise LibraryError("This loan has already been returned.")

    book = _get(Book, loan.book_id, Book.objects.select_for_update())
    book.available_copies += 1
    book.save(update_fields=["available_copies", "updated_at"])

    loan.returned_at = timezone.now()
    loan.save(update_fields=["returned_at", "updated_at"])
    return get_loan(loan.pk)
