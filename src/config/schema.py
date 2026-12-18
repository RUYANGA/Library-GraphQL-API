"""
Root GraphQL schema.

Each Django app exposes its own Query / Mutation / Subscription types under
`<app>/graphql/`. They are merged here, so adding an app means adding one line
to each tuple below.
"""

import strawberry
from graphql import GraphQLError
from strawberry.tools import merge_types
from strawberry.types import ExecutionContext
from strawberry_django.optimizer import DjangoOptimizerExtension

from library.exceptions import LibraryError
from library.graphql.mutations import Mutation as LibraryMutation
from library.graphql.queries import Query as LibraryQuery
from library.graphql.subscriptions import Subscription as LibrarySubscription

Query = merge_types("Query", (LibraryQuery,))
Mutation = merge_types("Mutation", (LibraryMutation,))
Subscription = merge_types("Subscription", (LibrarySubscription,))


class Schema(strawberry.Schema):
    """Logs only unexpected errors. Broken business rules are normal API responses."""

    def process_errors(
        self, errors: list[GraphQLError], execution_context: ExecutionContext | None = None
    ) -> None:
        unexpected = [e for e in errors if not isinstance(e.original_error, LibraryError)]
        super().process_errors(unexpected, execution_context)


schema = Schema(
    query=Query,
    mutation=Mutation,
    subscription=Subscription,
    # Adds select_related / prefetch_related automatically to avoid N+1 queries.
    extensions=[DjangoOptimizerExtension],
)
