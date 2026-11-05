"""Explicit, repeatable schema initialization: python -m server.db.init."""

from .load import connect, initialize

if __name__ == "__main__":
    db = connect()
    try:
        initialize(db)
    finally:
        db.close()
