import re
from pathlib import Path

from app.models import Base


def test_er_tables_and_columns_match_models():
    document = (Path(__file__).resolve().parents[1] / "docs" / "ER.md").read_text(encoding="utf-8")
    diagram = re.search(r"```mermaid\s+erDiagram\s+(.*?)```", document, flags=re.DOTALL)
    assert diagram, "Expected a Mermaid erDiagram"
    entities = re.findall(r"^\s*(\w+)\s*\{\n([^}]+)\}", diagram[1], flags=re.MULTILINE)
    assert len(entities) == len(Base.metadata.tables)
    actual = {table: [line.split()[1] for line in body.strip().splitlines()] for table, body in entities}
    assert actual == {table.name: list(table.columns.keys()) for table in Base.metadata.tables.values()}

    edges = re.findall(r"^\s*(\w+)\s+\|\|--o\{\s+(\w+)", diagram[1], flags=re.MULTILINE)
    assert len(edges) == len(set(edges))
    assert set(edges) == {
        (foreign_key.column.table.name, table.name)
        for table in Base.metadata.tables.values()
        for foreign_key in table.foreign_keys
    }
