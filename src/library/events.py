"""
Real-time events for GraphQL subscriptions.

Mutations publish an event to a Channels group after the database write.
Subscriptions listen to that group. Messages carry only IDs, and subscribers
load fresh data from the database, so no stale objects go over the channel layer.
"""

from typing import Any

from channels.layers import get_channel_layer

# Groups
BOOKS_GROUP = "library.books"
LOANS_GROUP = "library.loans"

# Message types (also used as the `type` filter in listen_to_channel)
BOOK_ADDED = "book.added"
BOOK_AVAILABILITY_CHANGED = "book.availability_changed"
LOAN_ACTIVITY = "loan.activity"


async def publish(group: str, event_type: str, **payload: Any) -> None:
    layer = get_channel_layer()
    if layer is None:  # Channels not configured, e.g. in some unit tests.
        return
    await layer.group_send(group, {"type": event_type, **payload})


async def book_added(book_id: int) -> None:
    await publish(BOOKS_GROUP, BOOK_ADDED, book_id=book_id)


async def book_availability_changed(book_id: int) -> None:
    await publish(BOOKS_GROUP, BOOK_AVAILABILITY_CHANGED, book_id=book_id)


async def loan_activity(loan_id: int, action: str) -> None:
    await publish(LOANS_GROUP, LOAN_ACTIVITY, loan_id=loan_id, action=action)
