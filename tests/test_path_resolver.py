# tests/test_path_resolver.py

from pathlib import Path
from rdflib import URIRef
from src.path_resolver import entity_href, get_shard_output_files, shard_of
from src.purl import htaccess, resolve

ENTITY = URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1")


def test_shard_of():
    assert shard_of(ENTITY) == ("changes/4/aldrovandi/pip", "foo/1")
    assert shard_of(URIRef("https://example.org/short")) == ("_root", "short")
    assert entity_href(ENTITY) == "changes/4/aldrovandi/pip.html#foo/1"


def test_get_shard_output_files():
    files = get_shard_output_files("changes/4/aldrovandi/pip", Path("docs"))
    assert files["html"] == Path("docs/changes/4/aldrovandi/pip.html")
    assert set(files) == {"html", "ttl", "nt", "xml", "jsonld"}


def test_purl_redirects_agree_with_the_build():
    """What the PURL service redirects to must be the very files the build writes."""
    for uri in (ENTITY, URIRef("https://example.org/short"), URIRef("http://example.org/a/b/c/d/e")):
        path = uri.split("://", 1)[1].split("/", 1)[1]
        shard, _ = shard_of(uri)
        assert resolve(path) == entity_href(uri)
        assert resolve(path, "text/html,application/xhtml+xml") == entity_href(uri)
        assert resolve(path, "text/turtle") == f"{shard}.ttl"
        assert resolve(path, "application/ld+json, */*;q=0.1") == f"{shard}.jsonld"
        assert resolve(path + ".nt", "text/html") == f"{shard}.nt"
        assert resolve(path + ".html", "text/turtle") == entity_href(uri)


def test_htaccess_uses_the_shard_pattern():
    rules = htaccess()
    assert "RewriteRule ^(.+)/([^/]+/[^/]+)$ http://localhost:8000/$1.html#$2 [R=303,NE,L]" in rules
    assert "RewriteRule ^(.+)/([^/]+/[^/]+)\\.(ttl|nt|jsonld|xml)$ http://localhost:8000/$1.$3 [R=303,L]" in rules
