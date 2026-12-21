# tests/test_path_resolver.py

import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote
import pytest
from rdflib import URIRef
from src.path_resolver import (
    Plan, entity_href, get_shard_output_files, plan_shards, set_plan, shard_of, split_path, uri_path
)
from src.purl import htaccess, resolve

MIXED = (
    [f"https://example.org/item/{n}" for n in range(1, 2501)]
    + [f"https://example.org/person/{s}" for s in ("d'este", "zo%C3%AB", "a%20b", "a", "ab", "abc")]
    + ["https://example.org/a", "https://example.org/a/b", "https://example.org/a/b/c"]
    + [f"https://example.org/flat/x{n:05d}" for n in range(700)]
    + ["https://example.org/doc#one", "https://example.org/doc#two"]
    + [f"https://example.org/doi/10.1000%2F{n}" for n in range(182, 185)]
    + [f"https://example.org/odd/a%5C{n}" for n in range(3)]
    + [f"https://example.org/servlet/resolver?alias=x&doi=10.3233/SW-{n}" for n in range(3)]
    + [f"https://example.org/odd/b;v={n}" for n in range(3)]
)


@pytest.fixture(autouse=True)
def default_plan():
    set_plan(Plan())
    yield
    set_plan(Plan())


def plan_for(uris, per_file=100, max_extra_rules=50):
    set_plan(plan_shards((uri_path(URIRef(u)) for u in uris), per_file, max_extra_rules))


def test_default_is_one_shard_per_entity():
    uri = URIRef("https://w3id.org/changes/4/aldrovandi/pip/foo/1")
    assert shard_of(uri) == ("changes/4/aldrovandi/pip/foo/1", "")
    assert entity_href(uri) == "changes/4/aldrovandi/pip/foo/1.html#"


def test_encoded_separators_keep_entities_apart():
    """%2F (in DOIs) splits the path; %5C, ;params and ?query are kept: none may drop a segment."""
    assert uri_path(URIRef("https://example.org/doi/10.1000%2F182")) == "doi/10.1000/182"
    assert uri_path(URIRef("https://example.org/odd/a%5C1")) == "odd/a\\1"
    plan_for(MIXED)
    odd = [URIRef(u) for u in MIXED if any(c in u for c in ("%2F", "%5C", "?", ";"))]
    assert len({shard_of(u) for u in odd}) == len(odd)


def test_get_shard_output_files():
    files = get_shard_output_files("changes/4/aldrovandi/pip", Path("docs"))
    assert files["html"] == Path("docs/changes/4/aldrovandi/pip.html")
    assert set(files) == {"html", "ttl", "nt", "xml", "jsonld"}


def test_shards_respect_the_size_limit_and_keep_entities_apart():
    plan_for(MIXED)
    places = [shard_of(URIRef(u)) for u in MIXED]
    assert len(set(places)) == len(MIXED)
    sizes = Counter(split_path(uri_path(URIRef(u)))[0] for u in MIXED)
    assert max(sizes.values()) <= 100
    assert len(sizes) < len(MIXED) / 10


def test_hash_uris_share_their_document():
    plan_for(MIXED)
    one, two = shard_of(URIRef("https://example.org/doc#one")), shard_of(URIRef("https://example.org/doc#two"))
    assert one[0] == two[0] and one[1].endswith("#one") and two[1].endswith("#two")


def test_sequential_numbers_need_no_extra_rules():
    plan_for([f"https://example.org/br/{n}" for n in range(1, 100_001)], per_file=1000)
    assert "digit" in get_plan_name()
    assert not get_splits()


def test_one_per_file():
    plan_for(MIXED, per_file=1)
    assert len({shard_of(URIRef(u))[0] for u in MIXED}) == len(MIXED) - 1  # the two hash URIs share


def test_extra_rules_stay_under_the_cap():
    plan_for(MIXED, per_file=10, max_extra_rules=5)
    assert len(get_splits()) <= 5


def test_purl_redirects_agree_with_the_build():
    """What the PURL service redirects to must be the very files the build writes."""
    plan_for(MIXED)
    for uri in map(URIRef, MIXED):
        path = unquote(uri.split("://", 1)[1].split("/", 1)[1].split("#")[0])
        shard, anchor = shard_of(uri)
        page = entity_href(uri).split("#")[0]
        assert resolve(path, "text/html").split("#")[0] == page
        assert resolve(path, "text/turtle") == page.replace(".html", ".ttl")
        assert resolve(path, "application/ld+json, */*;q=0.1") == page.replace(".html", ".jsonld")
        assert resolve(path + ".nt", "text/html") == page.replace(".html", ".nt")
        if "#" not in uri:
            assert resolve(path + ".html", "text/turtle") == entity_href(uri)


def test_negotiation_matches_the_w3id_rules_it_replaces():
    """What https://w3id.org/changes/ did before SPUK generated its rules."""
    plan_for(MIXED)
    path = "item/1"
    page = entity_href(URIRef("https://example.org/item/1")).split("#")[0]
    browser = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    assert resolve(path, browser).split("#")[0] == page             # HTML before application/xml
    assert resolve(path, "*/*", "Mozilla/5.0").split("#")[0] == page  # any browser gets HTML
    assert resolve(path, "text/turtle, text/html;q=0.1").split("#")[0] == page
    assert resolve(path, "application/json") == page.replace(".html", ".jsonld")
    assert resolve(path, "application/xml") == page.replace(".html", ".xml")
    assert resolve(path, "text/ttl") == resolve(path, "*/turtle") == page.replace(".html", ".ttl")
    assert resolve(path + ".json") == page.replace(".html", ".jsonld")
    assert resolve(path + ".rdf") == page.replace(".html", ".xml")
    assert resolve(path, "*/*", "curl/8.0") is None                    # left to the other rules
    rules = htaccess()
    assert "RewriteCond %{HTTP_USER_AGENT} ^Mozilla/" in rules
    assert rules.index("text/html") < rules.index("application/xml")
    assert rules.rstrip().endswith("rest of the file.")                # no catch-all redirect


def test_htaccess_size_does_not_grow_with_the_graph():
    plan_for([f"https://example.org/br/{n}" for n in range(1, 1_001)], per_file=100)
    small = htaccess().count("\n")
    plan_for([f"https://example.org/br/{n}" for n in range(1, 200_001)], per_file=100)
    assert htaccess().count("\n") == small < 60


def test_htaccess_escapes_literal_prefixes():
    plan_for(MIXED, per_file=2)
    rules = htaccess()
    assert all(ord(ch) < 128 for ch in rules)
    assert not re.search(r"\^\(\?:[^)]*[ '][^)]*\)", rules)


def test_htaccess_block_for_a_folder_handles_only_its_uri_space(monkeypatch):
    """In w3id.org/changes/, Apache sees "4/aldrovandi/x": the block puts "changes/" back and skips other paths."""
    import src.purl as purl
    monkeypatch.setattr(purl, "HTACCESS_FOLDER", "changes/")
    plan_for(["https://w3id.org/changes/4/aldrovandi/acr/1", "https://w3id.org/changes/4/aldrovandi/acr/2"])
    lines = htaccess("https://w3id.org/changes/4/aldrovandi/").splitlines()
    skip = next(i for i, line in enumerate(lines) if line.startswith("RewriteRule !^4/aldrovandi/ - [S="))
    rules_after = sum(line.startswith("RewriteRule") for line in lines[skip + 1:])
    assert lines[skip].endswith(f"[S={rules_after}]")
    assert "RewriteRule ^(.*)$ - [E=SPUK_PATH:changes/$1]" in lines  # the folder itself: "" becomes "changes"
    assert lines[lines.index("RewriteCond %{ENV:SPUK_PATH} ^(.*)/$") + 1] == "RewriteRule ^ - [E=SPUK_PATH:%1]"
    with pytest.raises(ValueError):
        htaccess("https://w3id.org/other/4/aldrovandi/")


def get_plan_name():
    from src.path_resolver import get_plan
    return get_plan().name


def get_splits():
    from src.path_resolver import get_plan
    return get_plan().splits
