"""
GraphQL subscriptions, served over WebSocket at /graphql.

Each subscription joins a Channels group, waits for events published by the
mutations, and loads the current record from the database for each event.
"""

from collections.abc import AsyncGenerator
from typing import Any

import strawberry
from asgiref.sync import sync_to_async
from strawberry.types import Info

from library import events, services
from library.exceptions import NotFoundError

from .types import Book, LoanAction, LoanEvent


async def _listen(info: Info, group: str, event_type: str) -> AsyncGenerator[dict[str, Any], None]:
    consumer = info.context["ws"]
    async with consumer.listen_to_channel(event_type, groups=[group]) as messages:
        async for message in messages:
            yield message


@strawberry.type
class Subscription:
    @strawberry.subscription(description="Fires when a new book is added to the catalogue.")
    async def book_added(self, info: Info) -> AsyncGenerator[Book, None]:
        async for message in _listen(info, events.BOOKS_GROUP, events.BOOK_ADDED):
            try:
                yield await sync_to_async(services.get_book)(message["book_id"])
            except NotFoundError:
                continue  # Deleted before we could load it.

    @strawberry.subscription(
        description="Fires when a book's available copies change (borrow, return or edit). "
        "Pass bookId to watch one book."
    )
    async def book_availability_changed(
        self, info: Info, book_id: strawberry.ID | None = None
    ) -> AsyncGenerator[Book, None]:
        async for message in _listen(info, events.BOOKS_GROUP, events.BOOK_AVAILABILITY_CHANGED):
            if book_id is not None and str(message["book_id"]) != str(book_id):
                continue
            try:
                yield await sync_to_async(services.get_book)(message["book_id"])
            except NotFoundError:
                continue

    @strawberry.subscription(
        description="Fires on every borrow and return. Pass memberId to watch one member."
    )
    async def loan_activity(
        self, info: Info, member_id: strawberry.ID | None = None
    ) -> AsyncGenerator[LoanEvent, None]:
        async for message in _listen(info, events.LOANS_GROUP, events.LOAN_ACTIVITY):
            try:
                loan = await sync_to_async(services.get_loan)(message["loan_id"])
            except NotFoundError:
                continue
            if member_id is not None and str(loan.member_id) != str(member_id):
                continue
            yield LoanEvent(action=LoanAction(message["action"]), loan=loan)
