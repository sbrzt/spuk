# src/disk_store.py

import os
import sqlite3
from pathlib import Path
from rdflib import BNode, Literal, URIRef
from rdflib.plugins.stores.memory import SimpleMemory

_SEP = "\x1f"
_BATCH = 50_000


def _encode(term) -> str:
    if isinstance(term, URIRef):
        return "U" + term
    if isinstance(term, BNode):
        return "B" + term
    return f"L{term.language or ''}{_SEP}{term.datatype or ''}{_SEP}{term}"


def _decode(text: str):
    kind, value = text[0], text[1:]
    if kind == "U":
        return URIRef(value)
    if kind == "B":
        return BNode(value)
    language, datatype, lexical = value.split(_SEP, 2)
    return Literal(lexical, lang=language or None, datatype=URIRef(datatype) if datatype else None)


class DiskStore(SimpleMemory):
    # The parsers of formats with named graphs (JSON-LD, TriG, N-Quads) need a
    # context- and graph-aware store. This one keeps a single graph: the
    # triples of every named graph go into it, which is what the site shows.
    context_aware = True
    graph_aware = True

    def add_graph(self, graph) -> None:
        pass

    def remove_graph(self, graph) -> None:
        pass  # never delete: all graphs share the one table (N-Quads drops its empty default graph)

    def __init__(self, path: Path):
        super().__init__()
        self.path = Path(path)
        self.path.unlink(missing_ok=True)
        self._pending = []
        self._connection = None
        self._pid = None
        self._db().executescript(
            "PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF;"
            "CREATE TABLE triples (s TEXT, p TEXT, o TEXT, PRIMARY KEY (s, p, o)) WITHOUT ROWID;"
        )

    def _db(self) -> sqlite3.Connection:
        if self._pid != os.getpid():
            self._inherited = self._connection
            self._connection = sqlite3.connect(self.path)
            self._pid = os.getpid()
        return self._connection

    def _flush(self) -> None:
        if self._pending:
            with self._db() as db:
                db.executemany("INSERT OR IGNORE INTO triples VALUES (?, ?, ?)", self._pending)
            self._pending = []

    def add(self, triple, context=None, quoted=False) -> None:
        self._pending.append(tuple(map(_encode, triple)))
        if len(self._pending) >= _BATCH:
            self._flush()

    def commit(self) -> None:
        self._flush()
        with self._db() as db:
            db.execute("CREATE INDEX IF NOT EXISTS by_object ON triples (o)")

    def triples(self, triple_pattern, context=None):
        self._flush()
        bound = [(column, _encode(term)) for column, term in zip("spo", triple_pattern) if term is not None]
        sql = "SELECT s, p, o FROM triples"
        if bound:
            sql += " WHERE " + " AND ".join(f"{column} = ?" for column, _ in bound)
        for row in self._db().execute(sql, [value for _, value in bound]):
            yield tuple(map(_decode, row)), iter(())

    def __len__(self, context=None) -> int:
        self._flush()
        return self._db().execute("SELECT COUNT(*) FROM triples").fetchone()[0]
