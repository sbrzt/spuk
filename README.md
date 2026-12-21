<img src="static/img/logo.svg" alt="logo" width="100" height="auto"/>

# SPUK (Static PUblisher of Knowledge)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.15389756.svg)](https://doi.org/10.5281/zenodo.15389756)

## Description

SPUK is a Static Site Generator (SSG) designed for RDF Knowledge Graphs. It transforms RDF data into a browsable, static HTML website.

## Live Demo

https://sbrzt.github.io/spuk/

## Requirements

* Python >= 3.11
* [uv](https://docs.astral.sh/uv/) for dependency management

## Installation

1. Clone repo and enter it:

    ```bash
    git clone https://github.com/sbrzt/spuk.git
    cd spuk
    ```

2. Install dependencies via `uv sync`:

    ```bash
    uv sync
    ```

## Configuration

All generation options live in `config.toml`:

* `[graph_source]`: RDF input, either a local `file_path` (turtle, etc.) or a `sparql_endpoint`.
* `[output]`: output/templates/static/documentation directory paths.
* `[dataset]`: title, description, creators, version, publication date and license of the dataset, shown on the overview page (title, description, creators, license), in the footer (license) and in the citation of each entity (title, creators, version, year), and written to the description (`void.ttl`, also inside `dataset.trig`); likewise identifier (also cited), contact point, spatial coverage, time period and the standards the data conforms to; also modification date, publisher, sources, subjects, keywords and URI space, written to the description only. Empty values are omitted.
* `[modelling]`: RDF property that types entities in addition to `rdf:type` (`type_property`), properties whose values are terms of controlled vocabularies such as the Getty AAT (`controlled_vocabulary_properties`), and the property path to an entity's display name (`label_path`).
* `[index]`: overview page content. `cards` lists the number boxes (`config.toml` lists the available ones, from triples to the share of entities with a display name); each `[[index.charts]]` block adds a chart (`stat`, `title`, optional `type`, `label_strip`, `label_case`, and `predicate` for `count_by_object`). In `title`, `{top}` is replaced by the chart's highest-ranked item. Vocabularies are those whose terms occur as properties, as classes, or as values of `controlled_vocabulary_properties`.
* `[data_viz]`: chart parameters (e.g. `n_objects`) and `max_entity_rows`, the number of statements an entity page lists per direction.
* `[query]`: `max_file_mb`, the file size above which the query page offers the dataset as a download instead of loading it into the browser.
* `[theme.colors]`: site palette (`primary`, `link`, `info`, `success`, `warning`, `danger`, `chart`), each a `#rrggbb` hex string. `link` colours links and main buttons (the build warns below 4.5:1 contrast with white); the others are hero backgrounds, with black or white text chosen for contrast.
* `[theme.hero.*]`: per-page hero: solid color from `theme.colors`, or an image path inside `static/`.
* `[[predefined_queries]]`: SPARQL presets shown on the query page.

## Usage

### Full build

Generates the complete static site into the output directory (`build` by default):

```bash
uv run main.py
```

The overview page offers three downloads:

* the dataset alone: the source file if it is inside `static/`, otherwise `dump.nt`, which the build writes (for example from a SPARQL source);
* `void.ttl`, the description of the dataset alone: [VoID](https://www.w3.org/TR/void/), [DCAT](https://www.w3.org/TR/vocab-dcat-3/) and [DQV](https://www.w3.org/TR/vocab-dqv/). It gives its statistics (triples, entities, distinct subjects and objects, documents, and with [void-ext](https://www.ldf.fi/void-ext) distinct literals and blank nodes and the datatypes and languages of literals), vocabularies, class and property partitions (inside each class partition, how many of its entities use each property, i.e. how complete that property is), URI space, example entities, linksets to controlled vocabularies (which VoID keeps apart from the vocabularies that define properties and classes) and to other datasets (namespaces outside the URI space that other properties point to), data quality measurements ([DQV](https://www.w3.org/TR/vocab-dqv/), in the [dimensions of Zaveri et al.](https://www.w3.org/2016/05/ldqd): share of entities with a display name, IRIs referred to but not described), license, provenance, topics, contact point, coverage, identifier, and both dumps with their formats;
* `dataset.trig`, both in one [TriG](https://www.w3.org/TR/trig/) file: the description in the graph `<site_url>void.ttl`, the data in the graph `<site_url>void.ttl#dataset` (written as N-Triples lines, so that large graphs stream).

The dataset is `<site_url>void.ttl#dataset`, so its IRI leads to the small description, not to a dump. All these IRIs start with `[shards] site_url`, so set that to the published address. The build also warns about IRIs in the URI space that statements point to but nothing describes. The query page loads the dataset alone (or queries the SPARQL endpoint if there is one).

### Development server

Starts a dev server with file watching, auto-reload and a limited entity count for fast rebuilds:

```bash
./dev.sh
```

This runs `uv run server.py`, which watches `static/`, `templates/`, `src/` and `documentation/`, rebuilding only what changed, and serves the site with live reload.

## Large graphs

SPUK stays fully static at any size: every entity lives in a shard (see below) that has an `.html`, `.ttl`, `.nt`, `.xml` and `.jsonld` file, so content negotiation keeps working with plain redirect rules (e.g. w3id.org) and no backend.

* **Build memory** does not grow with the number of triples: the graph is indexed in a scratch SQLite file (`.spuk-graph.sqlite`, rebuilt on every run) instead of being held in RAM. What does grow is the list of entity URIs (roughly 1 GB per few million entities) and the memory needed for the single largest entity.
* **Entities page**: the index is written in chunks (`entities/<n>.json`) that the page fetches on demand. Entities can be browsed by class or type (also as a link: `entities.html?type=<IRI>`), which reads only as many chunks as the page in view needs, and filtered by text, which scans the chunks one after the other and stops at 5,000 matches. Browsing a class also shows how many of its entities use each property (`entities/properties.json`), i.e. how complete each property is.
* **Hub entities** (thousands of statements): the page shows the first `max_entity_rows` statements per direction; the RDF files are always complete. Above 5,000 statements the `.ttl` file is written without prefixes.
* **Query page**: in-browser SPARQL only works for small files. Above `max_file_mb` the page links to the dump instead; use `type = "sparql"` if an endpoint is available.
* **Hosting** is the real limit. Each shard costs 5 files, so `entities_per_file` controls the file count; the size in bytes depends on the graph. GitHub Pages accepts sites up to 1 GB. Beyond that, publish the same `build/` folder on any web server or object storage.
* **SPARQL sources** are fetched with a single `CONSTRUCT` query, which most endpoints truncate. For a large graph, build from a dump file, ideally N-Triples (`file_format = "nt"`), which is parsed as a stream.

## Self-contained output

A built site loads nothing from other servers: rdfstore-js and the IBM Plex Sans and Mono fonts are vendored in `static/vendor/` with pinned versions, licences and checksums (see `static/vendor/README.md`), and icons are inline SVG. The site keeps working offline, from an archived copy, or if a CDN changes. Only the PURL service that redirects entity URIs (e.g. w3id.org) is external, by design.

## Shards (prototype)

On this branch entities are not published one by one. Entities whose URIs fall in the same group (a *shard*) share one `.html`, `.ttl`, `.nt`, `.xml` and `.jsonld` file, which cuts the number of published files by the average shard size.

* `[shards] entities_per_file` in `config.toml` is the most entities one shard may hold (`1` publishes one file set per entity). The limit is always respected, with one exception: it counts URI paths, so the hash URIs of one document (`doc#a`, `doc#b`) count as one and stay together, however many they are. SPUK groups the entities itself; there is nothing else to configure.
* The HTML page of a shard contains all its entities and shows only the one named in the URL fragment (CSS `:target`, no JavaScript needed). Without a fragment it lists them.
* An RDF file of a shard describes all its entities: asking for one entity returns its statements plus those of its shard neighbours. It also states its license and, with `void:inDataset`, the dataset that `void.ttl` describes.
* A PURL service such as w3id.org can only rewrite URLs with regular expressions, so a shard must be computable from the URI by a regex. The build tries a fixed family of groupings (drop the last path segments, keep the first characters of a segment, drop trailing digits) and picks the one that fits the URIs best. It writes the redirect rules to `<output_dir>/w3id.htaccess`: a fixed block of about 50 lines, whatever the size of the graph.
* Groups that the chosen grouping leaves larger than `entities_per_file` are split into alphabetical ranges, at the cost of three extra lines of rules each, up to `max_extra_rules`. A grouping that would need more rules than that is discarded: when the URIs fit no grouping well, SPUK publishes more, smaller shards (at worst one file set per entity), never shards above the limit.
* The build prints the chosen plan and the shard sizes, and saves the plan in `<output_dir>/shards.json`. Extra rules depend on the data: after a rebuild that changes them, the `.htaccess` at the PURL service must be updated. The fixed block only changes when the chosen grouping does.
* URIs with characters such as spaces, apostrophes or accents, hash URIs (`doc#a`, which share their document's place) and URIs nested in each other (`a/b`, `a/b/c`) are supported.

To see content negotiation at work locally (delete an output directory built by another branch first):

```bash
uv run main.py
uv run resolver.py   # port 8001 plays w3id.org, port 8000 the static host
```

```bash
E=changes/4/aldrovandi/acr/accademia_carrara/1
curl -sI -A Mozilla/5.0 http://localhost:8001/$E              # 303 to acr.html#accademia_carrara/1
curl -sIL -H "Accept: text/turtle" http://localhost:8001/$E   # 303 to acr.ttl, served as text/turtle
curl -sL http://localhost:8001/$E.jsonld                      # explicit extension wins over Accept
curl -sI http://localhost:8001/$E                             # 404: no format asked for (w3id.org goes on to its other rules)
```

Or open `http://localhost:8001/changes/4/aldrovandi/acr/accademia_carrara/1` in a browser.

## Testing

Run the test suite with:

```bash
uv run pytest
```

Tests live under `tests/` and cover the RDF loader, on-disk graph index, entity model, filesystem helpers, path resolver, stats collector, and VoID description.

---

## Roadmap

### Indexes & Listings

* [ ] Enhance data visualizations:
  * [ ] Add literal components (datatypes and languages)
  * [ ] Add subject RDF node types
  * [ ] Add object RDF node types
  * [ ] Add combined node types
  * [ ] Add IRI lengths
  * [ ] Add literal lengths
  * [ ] Add most referenced subjects?
  * [ ] Add most referenced objects?
  * [ ] Define personalized data charts via config file
* [ ] Consider listing entity properties

### Documentation

* [ ] Improve internal documentation:
  * [ ] Add docstrings
  * [ ] Add README files

### General Improvements

* [ ] Consider adding API support for advanced use cases
* [ ] Add CITATION.cff

## Author

Barzaghi, Sebastian (https://orcid.org/0000-0002-0799-1527).

## Citation

```
@software{barzaghi_spuk_2025,

  author       = {Sebastian B.},
  title        = {SPUK: v0.1.0},
  month        = may,
  year         = 2025,
  publisher    = {Zenodo},
  version      = {v0.1.0},
  doi          = {10.5281/zenodo.15389756},
  url          = {https://doi.org/10.5281/zenodo.15389756},
  swhid        = {swh:1:dir:13091e52df66e92690aa1f7d9beac02b0d5acaa4
                   ;origin=https://doi.org/10.5281/zenodo.15389755;vi
                   sit=swh:1:snp:26950210a2176283cdda0ea18c9fda2e0318
                   d697;anchor=swh:1:rel:3303c580deefd97c6b78c48c438e
                   ead829256a51;path=sbrzt-spuk-a7d3250
                  },
}
```
