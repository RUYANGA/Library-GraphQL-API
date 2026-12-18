"""
GraphQL mutations.

Resolvers stay thin: they turn the input into a service call, run it outside
the event loop (`sync_to_async`), then publish an event for subscribers.
A `LibraryError` from a service shows up in the response's `errors` list.
"""

import strawberry
from asgiref.sync import sync_to_async

from library import events, services

from .inputs import (
    BorrowBookInput,
    CreateAuthorInput,
    CreateBookInput,
    RegisterMemberInput,
    UpdateAuthorInput,
    UpdateBookInput,
    UpdateMemberInput,
    provided_fields,
)
from .types import Author, Book, Loan, LoanAction, Member


@strawberry.type
class Mutation:
    # --- Authors --------------------------------------------------------------

    @strawberry.mutation(description="Add a new author.")
    async def create_author(self, input: CreateAuthorInput) -> Author:
        return await sync_to_async(services.create_author)(
            name=input.name, bio=input.bio, birth_date=input.birth_date
        )

    @strawberry.mutation(description="Update an author. Fields left out or null are not changed.")
    async def update_author(self, input: UpdateAuthorInput) -> Author:
        return await sync_to_async(services.update_author)(input.id, **provided_fields(input))

    @strawberry.mutation(description="Delete an author who has no books. Returns the deleted id.")
    async def delete_author(self, id: strawberry.ID) -> strawberry.ID:
        await sync_to_async(services.delete_author)(id)
        return id

    # --- Books ----------------------------------------------------------------

    @strawberry.mutation(description="Add a book to the catalogue.")
    async def create_book(self, input: CreateBookInput) -> Book:
        book = await sync_to_async(services.create_book)(
            title=input.title,
            isbn=input.isbn,
            author_id=input.author_id,
            total_copies=input.total_copies,
            published_year=input.published_year,
        )
        await events.book_added(book.pk)
        return book

    @strawberry.mutation(description="Update a book. Fields left out or null are not changed.")
    async def update_book(self, input: UpdateBookInput) -> Book:
        book = await sync_to_async(services.update_book)(input.id, **provided_fields(input))
        await events.book_availability_changed(book.pk)
        return book

    @strawberry.mutation(description="Delete a book that has never been borrowed. Returns the deleted id.")
    async def delete_book(self, id: strawberry.ID) -> strawberry.ID:
        await sync_to_async(services.delete_book)(id)
        return id

    # --- Members --------------------------------------------------------------

    @strawberry.mutation(description="Register a new library member.")
    async def register_member(self, input: RegisterMemberInput) -> Member:
        return await sync_to_async(services.register_member)(
            full_name=input.full_name, email=input.email
        )

    @strawberry.mutation(description="Update a member, for example set isActive to false. Fields left out or null are not changed.")
    async def update_member(self, input: UpdateMemberInput) -> Member:
        return await sync_to_async(services.update_member)(input.id, **provided_fields(input))

    # --- Loans ----------------------------------------------------------------

    @strawberry.mutation(description="Lend a book to a member.")
    async def borrow_book(self, input: BorrowBookInput) -> Loan:
        loan = await sync_to_async(services.borrow_book)(
            book_id=input.book_id, member_id=input.member_id, loan_days=input.loan_days
        )
        await events.book_availability_changed(loan.book_id)
        await events.loan_activity(loan.pk, LoanAction.BORROWED.value)
        return loan

    @strawberry.mutation(description="Mark a loan as returned and put the copy back on the shelf.")
    async def return_book(self, loan_id: strawberry.ID) -> Loan:
        loan = await sync_to_async(services.return_book)(loan_id=loan_id)
        await events.book_availability_changed(loan.book_id)
        await events.loan_activity(loan.pk, LoanAction.RETURNED.value)
        return loan
