"""Small helpers to create test data with sensible defaults."""

import itertools

from library import services

_seq = itertools.count(1)


def make_author(**overrides):
    data = {"name": f"Author {next(_seq)}"} | overrides
    return services.create_author(**data)


def make_book(author=None, **overrides):
    author = author or make_author()
    n = next(_seq)
    data = {
        "title": f"Book {n}",
        "isbn": f"{9780000000000 + n}",
        "author_id": author.pk,
        "total_copies": 2,
    } | overrides
    return services.create_book(**data)


def make_member(**overrides):
    n = next(_seq)
    data = {"full_name": f"Member {n}", "email": f"member{n}@example.com"} | overrides
    return services.register_member(**data)
