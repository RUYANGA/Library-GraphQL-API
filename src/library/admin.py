from django.contrib import admin

from .models import Author, Book, Loan, Member


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ("name", "birth_date", "created_at")
    search_fields = ("name",)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title", "isbn", "author", "available_copies", "total_copies")
    list_filter = ("author",)
    search_fields = ("title", "isbn", "author__name")
    autocomplete_fields = ("author",)


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("full_name", "email")


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("book", "member", "borrowed_at", "due_date", "returned_at")
    list_filter = ("returned_at",)
    search_fields = ("book__title", "member__full_name", "member__email")
    autocomplete_fields = ("book", "member")
