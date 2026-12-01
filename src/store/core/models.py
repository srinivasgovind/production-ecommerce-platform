"""Base class for all ORM tables, with a fixed naming convention for constraints."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

PG_BIGINT_MAX = 2**63 - 1  # largest Postgres BIGINT: ids above this can never exist


class Base(DeclarativeBase):
    # Fixed names for constraints/indexes, so migrations can find and drop them on every DB.
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(column_0_label)s",
        }
    )
