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

from strawberry.channels import GraphQLProtocolTypeRouter  # noqa: E402

from config.schema import schema  # noqa: E402

application = GraphQLProtocolTypeRouter(
    schema,
    django_application=django_asgi_app,
    url_pattern=r"^graphql/?$",
)
