"""Schema initialization and compatibility validation against docs/schema.sql."""
from pathlib import Path


def _schema_statements():
    path = Path(__file__).resolve().parents[3] / 'docs' / 'schema.sql'
    return [statement.strip() for statement in path.read_text(encoding='utf-8').split(';') if statement.strip()]


def _split_column_defs(body):
    cols, part, depth = [], [], 0
    for ch in body:
        depth += (ch == '(') - (ch == ')')
        if ch == ',' and depth == 0:
            cols.append(''.join(part).strip())
            part = []
        else:
            part.append(ch)
    if part:
        cols.append(''.join(part).strip())
    return cols


def _extract_table_columns(definition):
    body = definition[definition.index('(') + 1:definition.rindex(')')]
    col_names = []
    for item in _split_column_defs(body):
        first = item.split()[0].upper()
        if first not in ('PRIMARY', 'FOREIGN', 'UNIQUE', 'CHECK', 'CONSTRAINT'):
            col_names.append(item.split()[0].lower())
    return tuple(col_names)


def _parse_schema(statements):
    tables = {}
    indexes = set()
    for statement in statements:
        definition = statement[statement.index('CREATE '):]
        tokens = definition.split()
        kind, name = tokens[1].lower(), tokens[2].lower()
        if kind == 'table':
            tables[name] = _extract_table_columns(definition)
        elif kind == 'index':
            indexes.add(name)
    return tables, indexes


def _validate_existing_schema(db, existing_objects, expected_tables, expected_indexes):
    views = [name for name, kind in existing_objects if kind != 'BASE TABLE']
    actual_tables = {name.lower() for name, kind in existing_objects if kind == 'BASE TABLE'}
    if views or actual_tables != set(expected_tables):
        raise ValueError('Incompatible schema: use a fresh database')
    col_rows = db.execute(
        'SELECT table_name, column_name FROM information_schema.columns '
        "WHERE table_schema = 'public' ORDER BY table_name, ordinal_position"
    ).fetchall()
    actual_columns = {}
    for table_name, column_name in col_rows:
        actual_columns.setdefault(table_name.lower(), []).append(column_name.lower())
    if {k: tuple(v) for k, v in actual_columns.items()} != expected_tables:
        raise ValueError('Incompatible schema: use a fresh database')
    actual_indexes = {
        row[0].lower()
        for row in db.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'").fetchall()
    }
    if not expected_indexes.issubset(actual_indexes):
        raise ValueError('Incompatible schema: use a fresh database')


def initialize(db):
    """Create the single fresh schema; never upgrade an existing layout."""
    statements = _schema_statements()
    expected_tables, expected_indexes = _parse_schema(statements)
    existing_objects = db.execute(
        "SELECT table_name, table_type FROM information_schema.tables WHERE table_schema = 'public'"
    ).fetchall()
    if existing_objects:
        _validate_existing_schema(db, existing_objects, expected_tables, expected_indexes)
        return
    with db.transaction():
        for statement in statements:
            db.execute(statement)
