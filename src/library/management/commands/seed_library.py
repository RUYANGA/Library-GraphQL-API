from django.core.management.base import BaseCommand
from django.db import transaction

from library import services
from library.models import Author, Book, Member

AUTHORS = {
    "Chinua Achebe": [("Things Fall Apart", "9780385474542", 1958, 3)],
    "Chimamanda Ngozi Adichie": [
        ("Half of a Yellow Sun", "9781400095209", 2006, 2),
        ("Americanah", "9780307455925", 2013, 4),
    ],
    "Ngũgĩ wa Thiong'o": [("Petals of Blood", "9780143039174", 1977, 1)],
}

MEMBERS = [
    ("Alice Uwase", "alice@example.com"),
    ("Jean Mugisha", "jean@example.com"),
]


class Command(BaseCommand):
    help = "Load sample authors, books and members. Safe to run more than once."

    @transaction.atomic
    def handle(self, *args, **options):
        for name, books in AUTHORS.items():
            author = Author.objects.filter(name=name).first() or services.create_author(name=name)
            for title, isbn, year, copies in books:
                if not Book.objects.filter(isbn=isbn).exists():
                    services.create_book(
                        title=title, isbn=isbn, author_id=author.pk,
                        published_year=year, total_copies=copies,
                    )

        for full_name, email in MEMBERS:
            if not Member.objects.filter(email=email).exists():
                services.register_member(full_name=full_name, email=email)

        self.stdout.write(self.style.SUCCESS(
            f"Library has {Author.objects.count()} authors, {Book.objects.count()} books, "
            f"{Member.objects.count()} members."
        ))
