# Library GraphQL API

A library management API built with **Django**, **Strawberry GraphQL** and
**Django Channels**. It has queries, mutations and real-time subscriptions.

## Features

- **Queries:** authors, books, members and loans, with filtering, ordering and pagination
- **Mutations:** manage the catalogue and members, borrow and return books
- **Subscriptions:** live updates over WebSocket when books are added, availability changes or loans happen
- **Business rules in one place:** copies available, a limit on active loans, no borrowing while overdue, inactive members
- **No N+1 queries:** the strawberry-django optimizer adds `select_related` and `prefetch_related` for you

## Project structure

```
Graphql/
├── requirements.txt
├── .env.example
└── src/
    ├── manage.py
    ├── config/                  # Project configuration
    │   ├── settings.py          # Settings, read from environment variables
    │   ├── asgi.py              # HTTP + WebSocket routing for /graphql
    │   ├── graphiql/            # GraphiQL add-on: Explorer values go to Variables
    │   ├── schema.py            # Root schema, merges each app's types
    │   └── urls.py              # Django routes (admin)
    └── library/                 # Library domain app
        ├── models.py            # Author, Book, Member, Loan
        ├── services.py          # Business logic (every write goes through here)
        ├── events.py            # Pub/sub events for subscriptions
        ├── exceptions.py        # Errors that are safe to show to clients
        ├── admin.py
        ├── graphql/
        │   ├── types.py         # Output types
        │   ├── inputs.py        # Mutation inputs
        │   ├── filters.py       # Filter and ordering inputs
        │   ├── queries.py
        │   ├── mutations.py
        │   └── subscriptions.py
        ├── management/commands/seed_library.py
        └── tests/
```

**Request flow:** a GraphQL resolver calls a function in `services.py`. That
function checks the rules and writes to the database. The mutation then
publishes an event in `events.py`, and subscribed WebSocket clients receive it.

## Getting started

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cd src
python manage.py migrate
python manage.py seed_library        # optional sample data
python manage.py createsuperuser     # optional, for /admin
python manage.py runserver
```

Open **http://127.0.0.1:8000/graphql** for GraphiQL. It runs queries,
mutations *and* subscriptions.

**No typing needed:** use the **Explorer** panel on the left of GraphiQL.

1. To switch to mutations or subscriptions, change the **Add new** dropdown at
   the bottom of Explorer and click **+**.
2. Tick an operation, then tick its argument (for example `input`). The value
   moves to the **Variables** tab automatically, with every field ready to fill in:
   ```json
   { "input": { "name": "", "bio": "", "birthDate": null } }
   ```
3. Tick the fields you want back, fill in the values in Variables, and click ▶.

Dates use the `YYYY-MM-DD` format. Update inputs only start with `id`: add the
fields you want to change (press `Ctrl+Space` inside Variables for suggestions).
A field you leave out is not changed.

This auto-fill is a small add-on to strawberry's GraphiQL page
(`src/config/graphiql/`). Typing in the query editor is never rewritten.

Run the tests:

```bash
cd src && python manage.py test library
```

## Example operations

### Queries

```graphql
query {
  books(
    filters: { isAvailable: true, author: { name: { iContains: "achebe" } } }
    ordering: [{ title: ASC }]
    pagination: { offset: 0, limit: 10 }
  ) {
    totalCount
    results { id title isbn availableCopies author { name } }
  }
}
```

```graphql
query {
  book(pk: 1) { title loans { member { fullName } dueDate isOverdue } }
  overdueLoans { id dueDate member { fullName email } book { title } }
}
```

### Mutations

```graphql
mutation {
  createAuthor(input: { name: "Chinua Achebe" }) { id }
}

mutation {
  createBook(input: { title: "Arrow of God", isbn: "9780385014809", authorId: 1, totalCopies: 2 }) {
    id title availableCopies
  }
}

mutation {
  registerMember(input: { fullName: "Alice Uwase", email: "alice@example.com" }) { id }
}

mutation {
  borrowBook(input: { bookId: 1, memberId: 1 }) {
    id dueDate book { title availableCopies }
  }
}

mutation {
  returnBook(loanId: 1) { returnedAt book { availableCopies } }
}

mutation {
  updateBook(input: { id: 1, totalCopies: 5 }) { totalCopies availableCopies }
}
```

When a rule is broken, the response's `errors` list carries a readable
message, for example `"No copies of \"Things Fall Apart\" are available."`.

### Subscriptions

Open two GraphiQL tabs. Start a subscription in one, then run a mutation in the other.

```graphql
subscription {
  loanActivity {            # optional: loanActivity(memberId: 1)
    action                  # BORROWED | RETURNED
    loan { book { title } member { fullName } dueDate }
  }
}
```

```graphql
subscription {
  bookAvailabilityChanged(bookId: 1) { title availableCopies isAvailable }
}
```

```graphql
subscription {
  bookAdded { id title author { name } }
}
```

## Configuration

Settings are read from environment variables (see `.env.example`). Export
them in your shell or use a tool such as `direnv`.

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | dev key | **Set this in production** |
| `DJANGO_DEBUG` | `true` | |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated |
| `LIBRARY_LOAN_PERIOD_DAYS` | `14` | Default loan length |
| `LIBRARY_MAX_ACTIVE_LOANS` | `5` | Most books a member can hold at once |
| `SQLITE_PATH` | `src/db.sqlite3` | Database file location |
| `REDIS_URL` | not set | Use Redis for the channel layer (needs `channels-redis`) when running more than one process |
