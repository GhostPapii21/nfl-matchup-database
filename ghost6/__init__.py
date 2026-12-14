"""Ghost6 intelligence infrastructure: access, persistence, recall and reliability.

This package does not forecast football. It connects what the engines already
produce (learning ledger, positional memory, frozen theses, grades, film notes,
research intake) so it can be stored durably, retrieved point-in-time, recalled
before every protected pregame run and served through a GraphQL contract.

Ownership: football intelligence engines (Codex) and prediction / slip engines
(Grok) stay where they are. Nothing in this package changes a projection weight
and nothing sets projection_ready.
"""

VERSION = "0.1.0"
SCHEMA_VERSION = "ghost6-memory/1"
GRAPHQL_SCHEMA_VERSION = "ghost6-graphql/v1"
