class LibraryError(Exception):
    """A business rule was broken. The message is safe to show to API clients."""


class NotFoundError(LibraryError):
    pass
