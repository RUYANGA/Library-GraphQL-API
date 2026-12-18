"""
GraphiQL served at /graphql, with one add-on: argument values picked in the
Explorer go to the Variables tab automatically (see auto_variables.js).

The add-on is injected into strawberry's own GraphiQL page. If a future
strawberry version changes that page so the hook point is gone, the stock
page is served unchanged and a warning is logged.
"""

import logging
from pathlib import Path

from strawberry.channels import GraphQLHTTPConsumer

logger = logging.getLogger(__name__)

_SCRIPT = Path(__file__).with_name("auto_variables.js")

# Where the add-on plugs into strawberry's page.
_MAIN_SCRIPT = "<script>\n      const EXAMPLE_QUERY"
_ON_EDIT_QUERY = "function onEditQuery(newQuery) {\n          setQuery(newQuery);"
_ON_EDIT_QUERY_PATCHED = """function onEditQuery(newQuery) {
          const moved = window.moveArgumentsToVariables
            ? window.moveArgumentsToVariables(newQuery, variables)
            : null;
          if (moved) {
            newQuery = moved.query;
            setVariables(moved.variables);
            updateURL({ variables: moved.variables });
          }
          setQuery(newQuery);"""


def _patch(html: str) -> str:
    # Read on every page load (the file is tiny), so edits to the script show up
    # after a browser refresh without restarting the server.
    if _MAIN_SCRIPT not in html or _ON_EDIT_QUERY not in html:
        logger.warning("GraphiQL page layout changed; auto-variables add-on is disabled.")
        return html
    script = f"<script>\n{_SCRIPT.read_text()}\n</script>\n    "
    return html.replace(_MAIN_SCRIPT, script + _MAIN_SCRIPT, 1).replace(
        _ON_EDIT_QUERY, _ON_EDIT_QUERY_PATCHED, 1
    )


class GraphQLHTTPConsumerWithAutoVariables(GraphQLHTTPConsumer):
    @property
    def graphql_ide_html(self) -> str:
        return _patch(super().graphql_ide_html)
