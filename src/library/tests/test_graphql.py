"""
End-to-end tests through the real ASGI application: HTTP for queries and
mutations, WebSocket for subscriptions.

TransactionTestCase is used because the Channels consumers run database
code in worker threads, outside the per-test transaction that TestCase uses.
"""

import asyncio
import json

from asgiref.sync import sync_to_async
from channels.testing import HttpCommunicator
from django.test import TransactionTestCase
from strawberry.channels.testing import GraphQLWebsocketCommunicator

from config.asgi import application

from .factories import make_book, make_member


async def gql(query: str, variables: dict | None = None) -> dict:
    communicator = HttpCommunicator(
        application,
        "POST",
        "/graphql",
        body=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers=[(b"content-type", b"application/json")],
    )
    response = await communicator.get_response()
    return json.loads(response["body"])


CREATE_AUTHOR = """
mutation ($input: CreateAuthorInput!) { createAuthor(input: $input) { id name } }
"""
CREATE_BOOK = """
mutation ($input: CreateBookInput!) {
  createBook(input: $input) { id title availableCopies isAvailable author { name } }
}
"""
BORROW = """
mutation ($input: BorrowBookInput!) {
  borrowBook(input: $input) { id isReturned book { availableCopies } member { fullName } }
}
"""


class GraphQLQueryMutationTests(TransactionTestCase):
    async def test_create_author_and_book_then_query_books(self):
        author = (await gql(CREATE_AUTHOR, {"input": {"name": "Chinua Achebe"}}))["data"]["createAuthor"]

        result = await gql(
            CREATE_BOOK,
            {"input": {"title": "Things Fall Apart", "isbn": "9780385474542",
                       "authorId": author["id"], "totalCopies": 3}},
        )
        self.assertNotIn("errors", result)
        self.assertEqual(
            result["data"]["createBook"],
            {"id": result["data"]["createBook"]["id"], "title": "Things Fall Apart",
             "availableCopies": 3, "isAvailable": True, "author": {"name": "Chinua Achebe"}},
        )

        listing = await gql("""
          query { books(filters: {title: {iContains: "things"}}, ordering: [{title: ASC}],
                        pagination: {limit: 10}) {
            totalCount results { title author { name } } } }
        """)
        self.assertEqual(listing["data"]["books"]["totalCount"], 1)
        self.assertEqual(listing["data"]["books"]["results"][0]["author"]["name"], "Chinua Achebe")

    async def test_borrow_and_return_flow(self):
        book = await sync_to_async(make_book)(total_copies=1)
        member = await sync_to_async(make_member)(full_name="Ada")

        borrowed = await gql(BORROW, {"input": {"bookId": book.pk, "memberId": member.pk}})
        loan = borrowed["data"]["borrowBook"]
        self.assertEqual(loan["book"]["availableCopies"], 0)
        self.assertFalse(loan["isReturned"])

        available = await gql("query { books(filters: {isAvailable: true}) { totalCount } }")
        self.assertEqual(available["data"]["books"]["totalCount"], 0)

        returned = await gql(
            "mutation ($id: ID!) { returnBook(loanId: $id) { isReturned book { availableCopies } } }",
            {"id": loan["id"]},
        )
        self.assertEqual(
            returned["data"]["returnBook"], {"isReturned": True, "book": {"availableCopies": 1}}
        )

    async def test_update_ignores_null_fields(self):
        book = await sync_to_async(make_book)(title="Old title", total_copies=2, published_year=1990)

        result = await gql(
            """mutation ($input: UpdateBookInput!) {
                 updateBook(input: $input) { title isbn totalCopies publishedYear author { id } }
               }""",
            {"input": {"id": book.pk, "title": None, "isbn": None, "authorId": None,
                       "totalCopies": 5, "publishedYear": None}},
        )
        self.assertNotIn("errors", result)
        updated = result["data"]["updateBook"]
        self.assertEqual(updated["totalCopies"], 5)
        self.assertEqual(updated["title"], "Old title")  # null → unchanged
        self.assertEqual(updated["publishedYear"], 1990)  # null → unchanged
        self.assertEqual(updated["isbn"], book.isbn)

    async def test_business_rule_errors_are_reported(self):
        book = await sync_to_async(make_book)(total_copies=1)
        m1, m2 = await sync_to_async(make_member)(), await sync_to_async(make_member)()
        await gql(BORROW, {"input": {"bookId": book.pk, "memberId": m1.pk}})

        result = await gql(BORROW, {"input": {"bookId": book.pk, "memberId": m2.pk}})
        self.assertIsNone(result["data"])
        self.assertIn("No copies", result["errors"][0]["message"])


class GraphQLSubscriptionTests(TransactionTestCase):
    async def _next_event(self, query: str, trigger, variables: dict | None = None) -> dict:
        async with GraphQLWebsocketCommunicator(application, "/graphql") as ws:
            stream = ws.subscribe(query, variables)
            pending = asyncio.ensure_future(anext(stream))
            await asyncio.sleep(0.2)  # Let the subscription join its group.
            await trigger()
            result = await asyncio.wait_for(pending, timeout=5)
            await stream.aclose()
            self.assertIsNone(result.errors)
            return result.data

    async def test_book_added(self):
        author = (await gql(CREATE_AUTHOR, {"input": {"name": "Ngugi"}}))["data"]["createAuthor"]

        async def trigger():
            await gql(CREATE_BOOK, {"input": {"title": "Petals of Blood", "isbn": "9780143039174",
                                              "authorId": author["id"]}})

        data = await self._next_event("subscription { bookAdded { title author { name } } }", trigger)
        self.assertEqual(data, {"bookAdded": {"title": "Petals of Blood", "author": {"name": "Ngugi"}}})

    async def test_loan_activity_and_availability(self):
        book = await sync_to_async(make_book)(total_copies=2)
        member = await sync_to_async(make_member)(full_name="Grace")

        async def borrow():
            await gql(BORROW, {"input": {"bookId": book.pk, "memberId": member.pk}})

        data = await self._next_event(
            "subscription ($m: ID) { loanActivity(memberId: $m) { action loan { member { fullName } book { availableCopies } } } }",
            borrow,
            {"m": str(member.pk)},
        )
        self.assertEqual(
            data["loanActivity"],
            {"action": "BORROWED", "loan": {"member": {"fullName": "Grace"}, "book": {"availableCopies": 1}}},
        )

        async def borrow_again():
            await gql(BORROW, {"input": {"bookId": book.pk, "memberId": (await sync_to_async(make_member)()).pk}})

        data = await self._next_event(
            "subscription ($b: ID) { bookAvailabilityChanged(bookId: $b) { availableCopies isAvailable } }",
            borrow_again,
            {"b": str(book.pk)},
        )
        self.assertEqual(data["bookAvailabilityChanged"], {"availableCopies": 0, "isAvailable": False})
