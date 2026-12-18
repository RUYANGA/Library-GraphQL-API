from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

isbn_validator = RegexValidator(
    regex=r"^(\d{9}[\dX]|\d{13})$",
    message="ISBN must be 10 or 13 characters (digits, or a final X for ISBN-10), without dashes.",
)


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Author(TimeStampedModel):
    name = models.CharField(max_length=200)
    bio = models.TextField(blank=True)
    birth_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Book(TimeStampedModel):
    title = models.CharField(max_length=255)
    isbn = models.CharField(max_length=13, unique=True, validators=[isbn_validator])
    author = models.ForeignKey(Author, on_delete=models.PROTECT, related_name="books")
    published_year = models.PositiveSmallIntegerField(null=True, blank=True)
    total_copies = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    available_copies = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["title"]
        constraints = [
            models.CheckConstraint(
                condition=Q(available_copies__lte=F("total_copies")),
                name="book_available_lte_total",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.isbn})"

    @property
    def is_available(self) -> bool:
        return self.available_copies > 0


class Member(TimeStampedModel):
    full_name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self) -> str:
        return self.full_name


class LoanQuerySet(models.QuerySet):
    def active(self):
        return self.filter(returned_at__isnull=True)

    def overdue(self):
        return self.active().filter(due_date__lt=timezone.localdate())


class Loan(TimeStampedModel):
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="loans")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="loans")
    borrowed_at = models.DateTimeField(default=timezone.now)
    due_date = models.DateField()
    returned_at = models.DateTimeField(null=True, blank=True)

    objects = LoanQuerySet.as_manager()

    class Meta:
        ordering = ["-borrowed_at"]
        constraints = [
            # A member cannot hold two copies of the same book at once.
            models.UniqueConstraint(
                fields=["book", "member"],
                condition=Q(returned_at__isnull=True),
                name="loan_unique_active_per_member_book",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.member} → {self.book}"

    @property
    def is_returned(self) -> bool:
        return self.returned_at is not None

    @property
    def is_overdue(self) -> bool:
        return not self.is_returned and self.due_date < timezone.localdate()
