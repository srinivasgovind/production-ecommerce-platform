"""All database tables, in one place.

Importing this package registers every table on Base.metadata. Alembic needs that
to see the whole schema, and SQLAlchemy needs it to resolve relationships between features.
Add each new table module's classes here.
"""

from store.core.models import Base
from store.models.catalog import Category, Product, Variant

__all__ = ["Base", "Category", "Product", "Variant"]
