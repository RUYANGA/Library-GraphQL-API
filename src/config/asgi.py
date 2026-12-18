"""
ASGI entry point.

`/graphql` is served over both HTTP (queries, mutations, GraphiQL) and
WebSocket (subscriptions). Every other path goes to the regular Django app.
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Django must be set up before anything imports models.
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from django.urls import re_path  # noqa: E402
from strawberry.channels import GraphQLWSConsumer  # noqa: E402

from config.graphiql import GraphQLHTTPConsumerWithAutoVariables  # noqa: E402
from config.schema import schema  # noqa: E402

GRAPHQL_PATH = r"^graphql/?$"

application = ProtocolTypeRouter(
    {
        "http": URLRouter(
            [
                re_path(GRAPHQL_PATH, GraphQLHTTPConsumerWithAutoVariables.as_asgi(schema=schema)),
                re_path(r"^", django_asgi_app),
            ]
        ),
        "websocket": URLRouter(
            [re_path(GRAPHQL_PATH, GraphQLWSConsumer.as_asgi(schema=schema))]
        ),
    }
)
