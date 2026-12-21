# src/graph_loader.py

from rdflib import Graph
from SPARQLWrapper import (
    SPARQLWrapper, 
    GET, 
    TURTLE
    )
from pathlib import Path
from typing import Optional
from src.disk_store import DiskStore


def load_graph(source: dict, index_path: Optional[Path] = None, base: str = "") -> Graph:
    """
    Load an RDF graph from a file or a SPARQL endpoint.

    This function creates an RDFLib `Graph` instance and populates it with triples 
    either by parsing a local RDF file or by querying a SPARQL endpoint using a 
    `CONSTRUCT` query that retrieves all triples.

    Args:
        source (dict): A dictionary specifying the RDF source. Must contain:
            - **type** (str): The source type, either `"file"` or `"sparql"`.
            - **file_path** (str, optional): Path to the RDF file (required if type is `"file"`).
            - **file_format** (str, optional): RDF serialization format (e.g., `"turtle"`, `"xml"`).
            - **sparql_endpoint** (str, optional): URL of the SPARQL endpoint 
              (required if type is `"sparql"`).
        index_path (Path, optional): If given, triples are indexed in a SQLite
            file at this path instead of being held in memory, so graphs larger
            than RAM can be built. Any existing file there is replaced.
        base (str, optional): IRI that relative IRIs in a source file are
            resolved against, when the file names none (e.g. RDF/XML with
            rdf:about="#item_1" and no xml:base). Empty = the file's own path.

    Returns:
        Graph: An RDFLib `Graph` populated with triples from the specified source.

    Raises:
        ValueError: If the `type` key is not `"file"` or `"sparql"`.
        KeyError: If required keys for the chosen source type are missing.

    Example:
        >>> source_file = {
        ...     "type": "file",
        ...     "file_path": "data.ttl",
        ...     "file_format": "turtle"
        ... }
        >>> g = load_graph(source_file)
        >>> len(g)
        42

        >>> source_sparql = {
        ...     "type": "sparql",
        ...     "sparql_endpoint": "https://example.org/sparql"
        ... }
        >>> g = load_graph(source_sparql)
    """
    g = Graph(store=DiskStore(index_path)) if index_path else Graph()
    if source["type"] == "file":
        g.parse(str(source["file_path"]), format=source["file_format"], publicID=base or None)
    elif source["type"] == "sparql":
        endpoint = source["sparql_endpoint"]
        sparql = SPARQLWrapper(endpoint)
        sparql.setQuery("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }")
        sparql.setMethod(GET)
        sparql.setReturnFormat(TURTLE)
        result = sparql.query().convert()
        g.parse(data=result, format="turtle")
    else:
        raise ValueError("Unsupported source type. Must be 'file' or 'sparql'.")
    g.commit()
    return g
