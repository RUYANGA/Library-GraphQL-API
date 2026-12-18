import strawberry
import strawberry_django
from strawberry_django.pagination import OffsetPaginated

from library import models

from .types import Author, Book, Loan, Member


@strawberry.type
class Query:
    author: Author = strawberry_django.field(description="A single author by id.")
    authors: OffsetPaginated[Author] = strawberry_django.offset_paginated(
        description="Authors, with filtering, ordering and pagination."
    )

    book: Book = strawberry_django.field(description="A single book by id.")
    books: OffsetPaginated[Book] = strawberry_django.offset_paginated(
        description="Books, with filtering, ordering and pagination."
    )

    member: Member = strawberry_django.field(description="A single member by id.")
    members: OffsetPaginated[Member] = strawberry_django.offset_paginated(
        description="Members, with filtering, ordering and pagination."
    )

    loan: Loan = strawberry_django.field(description="A single loan by id.")
    loans: OffsetPaginated[Loan] = strawberry_django.offset_paginated(
        description="Loans, with filtering, ordering and pagination."
    )

    @strawberry_django.field(description="Loans past their due date that are not returned yet.")
    def overdue_loans(self) -> list[Loan]:
        return models.Loan.objects.overdue().order_by("due_date")
