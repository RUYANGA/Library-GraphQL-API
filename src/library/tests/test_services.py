from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from library import services
from library.exceptions import LibraryError, NotFoundError
from library.models import Loan

from .factories import make_author, make_book, make_member


class BookServiceTests(TestCase):
    def test_create_book_starts_with_all_copies_available(self):
        book = make_book(total_copies=3)
        self.assertEqual(book.available_copies, 3)

    def test_invalid_isbn_is_rejected(self):
        with self.assertRaisesMessage(LibraryError, "isbn"):
            make_book(isbn="123")

    def test_duplicate_isbn_is_rejected(self):
        make_book(isbn="9781234567897")
        with self.assertRaises(LibraryError):
            make_book(isbn="9781234567897")

    def test_reducing_total_below_copies_on_loan_is_rejected(self):
        book = make_book(total_copies=2)
        services.borrow_book(book_id=book.pk, member_id=make_member().pk)
        services.borrow_book(book_id=book.pk, member_id=make_member().pk)
        with self.assertRaisesMessage(LibraryError, "currently on loan"):
            services.update_book(book.pk, total_copies=1)

    def test_increasing_total_adds_available_copies(self):
        book = make_book(total_copies=2)
        services.borrow_book(book_id=book.pk, member_id=make_member().pk)
        book = services.update_book(book.pk, total_copies=5)
        self.assertEqual((book.total_copies, book.available_copies), (5, 4))

    def test_unknown_book_raises_not_found(self):
        with self.assertRaises(NotFoundError):
            services.get_book(999_999)

    def test_cannot_delete_author_with_books(self):
        author = make_author()
        make_book(author=author)
        with self.assertRaises(LibraryError):
            services.delete_author(author.pk)


class LoanServiceTests(TestCase):
    def setUp(self):
        self.book = make_book(total_copies=1)
        self.member = make_member()

    def test_borrow_decrements_and_return_restores_copies(self):
        loan = services.borrow_book(book_id=self.book.pk, member_id=self.member.pk)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 0)

        services.return_book(loan_id=loan.pk)
        self.book.refresh_from_db()
        self.assertEqual(self.book.available_copies, 1)

    def test_cannot_borrow_when_no_copies_left(self):
        services.borrow_book(book_id=self.book.pk, member_id=self.member.pk)
        with self.assertRaisesMessage(LibraryError, "No copies"):
            services.borrow_book(book_id=self.book.pk, member_id=make_member().pk)

    def test_inactive_member_cannot_borrow(self):
        services.update_member(self.member.pk, is_active=False)
        with self.assertRaisesMessage(LibraryError, "not active"):
            services.borrow_book(book_id=self.book.pk, member_id=self.member.pk)

    def test_cannot_return_twice(self):
        loan = services.borrow_book(book_id=self.book.pk, member_id=self.member.pk)
        services.return_book(loan_id=loan.pk)
        with self.assertRaisesMessage(LibraryError, "already been returned"):
            services.return_book(loan_id=loan.pk)

    @override_settings(LIBRARY_MAX_ACTIVE_LOANS=1)
    def test_active_loan_limit(self):
        services.borrow_book(book_id=self.book.pk, member_id=self.member.pk)
        with self.assertRaisesMessage(LibraryError, "limit"):
            services.borrow_book(book_id=make_book().pk, member_id=self.member.pk)

    def test_member_with_overdue_loan_cannot_borrow(self):
        loan = services.borrow_book(book_id=self.book.pk, member_id=self.member.pk)
        Loan.objects.filter(pk=loan.pk).update(due_date=timezone.localdate() - timedelta(days=1))
        self.assertTrue(Loan.objects.get(pk=loan.pk).is_overdue)
        with self.assertRaisesMessage(LibraryError, "overdue"):
            services.borrow_book(book_id=make_book().pk, member_id=self.member.pk)
