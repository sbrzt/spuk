<a id="readme-top"></a>

[![DOI][doi-shield]][doi-url]
[![MIT License][license-shield]][license-url]
[![Python][python-shield]][python-url]

<br />
<div align="center">
  <a href="https://github.com/sbrzt/spuk">
    <img src="static/img/logo.svg" alt="SPUK logo" width="100">
  </a>

<h3 align="center">SPUK</h3>

  <p align="center">
    Static PUblisher of Knowledge: a static site generator for RDF knowledge graphs.
    <br />
    <br />
    <a href="https://sbrzt.github.io/spuk/">View Demo</a>
    &middot;
    <a href="https://github.com/sbrzt/spuk/issues/new?labels=bug">Report Bug</a>
    &middot;
    <a href="https://github.com/sbrzt/spuk/issues/new?labels=enhancement">Request Feature</a>
  </p>
</div>

<details>
  <summary>Table of Contents</summary>
  <ol>
    <li><a href="#about-the-project">About The Project</a>
      <ul><li><a href="#built-with">Built With</a></li></ul>
    </li>
    <li><a href="#getting-started">Getting Started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#contributing">Contributing</a></li>
    <li><a href="#license">License</a></li>
    <li><a href="#contact">Contact</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

## About The Project

SPUK turns an RDF graph (a file or a SPARQL endpoint) into a browsable static website that needs no backend. You can host it on GitHub Pages or any web server. It builds:

* **Entity pages** in HTML, Turtle, N-Triples, RDF/XML and JSON-LD. Entity IRIs resolve through a PURL service such as w3id.org, and SPUK writes the redirect rules for it.
* **An overview page** with dataset statistics. You choose its cards and charts in `config.toml`.
* **An entities page** where you can browse entities by class, see how many entities of each class use each property, and search by text.
* **A query page** that runs SPARQL in the browser, or against the endpoint if the data comes from one.
* **A dataset description** in VoID, DCAT and DQV (`void.ttl`), plus downloads of the data.

Large graphs are supported. Entities can be grouped into *shards*, so that several entities share one set of files and the site needs fewer files. The graph is indexed on disk instead of in memory. A built site loads nothing from other servers.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

### Built With

* [Python](https://www.python.org/) and [uv](https://docs.astral.sh/uv/)
* [RDFLib](https://rdflib.readthedocs.io/) and [SPARQLWrapper](https://sparqlwrapper.readthedocs.io/)
* [Jinja](https://jinja.palletsprojects.com/)
* [rdfstore-js](https://github.com/antoniogarrote/rdfstore-js), for in-browser SPARQL

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Getting Started

### Prerequisites

* Python 3.11 or later
* [uv](https://docs.astral.sh/uv/getting-started/installation/)

### Installation

```sh
git clone https://github.com/sbrzt/spuk.git
cd spuk
uv sync
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Usage

1. **Configure** the site in `config.toml`. Each option is documented in the file itself.

   | Section | What it sets |
   |---|---|
   | `[graph_source]` | The input: a file (`file_path`, `file_format`) or a `sparql_endpoint` |
   | `[dataset]` | Title, creators, version, license, identifier, `uri_space` and other metadata for the site and `void.ttl` |
   | `[shards]` | `entities_per_file`, `max_extra_rules`, `site_url` (where the site is published), `htaccess_folder` |
   | `[modelling]` | Extra type property, controlled-vocabulary properties, `label_path` for display names |
   | `[index]` | Cards and charts on the overview page |
   | `[data_viz]`, `[query]` | Chart and entity-page limits, size limit for in-browser queries |
   | `[theme.*]` | Colours and page heroes |
   | `[[predefined_queries]]` | Example queries on the query page |

2. **Build** the site into `build/`:

   ```sh
   uv run main.py
   ```

   The build prints the shard plan it chose. It also writes a JSON report of the run to `reports/`.

3. **Preview** with live reload while you edit templates, styles or code:

   ```sh
   ./dev.sh
   ```

4. **Publish** the contents of `build/` at `site_url`. Pushes to `main` deploy it to GitHub Pages through `.github/workflows/pages.yml`. Then add the rules from `build/w3id.htaccess` to your PURL service's `.htaccess`.
   With `entities_per_file = 1`, each entity gets its own files at its IRI path, and you only need the generic rules. With larger shards, the rules depend on the data, so update them whenever the build prints a different plan.

5. **Test content negotiation** locally. `resolver.py` plays the PURL service on port 8001:

   ```sh
   uv run resolver.py
   curl -sIL -H "Accept: text/turtle" http://localhost:8001/<entity IRI path>
   ```

6. **Run the tests:**

   ```sh
   uv run pytest
   ```

For large graphs, build from a dump file, ideally N-Triples (`file_format = "nt"`), rather than from an endpoint: SPUK fetches an endpoint with a single `CONSTRUCT` query, and many endpoints cut that short. GitHub Pages limits a site to 1 GB. Raise `entities_per_file` to publish fewer files.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Roadmap

- [ ] More charts: subject and object node types, IRI and literal lengths, most referenced subjects and objects
- [ ] Docstrings and module documentation
- [ ] `CITATION.cff`
- [ ] API for advanced use cases

See the [open issues](https://github.com/sbrzt/spuk/issues) for the full list.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contributing

Suggestions and fixes are welcome. Open an issue, or fork the repository, create a branch, and open a pull request. Please run `uv run pytest` before you submit.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## License

The code is released under the MIT License. See `LICENSE.md`. The license of a generated site's content is set in `[dataset]` in `config.toml`.

To cite SPUK, use the Zenodo concept DOI [10.5281/zenodo.15389755](https://doi.org/10.5281/zenodo.15389755). It always resolves to the latest release.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contact

Sebastian Barzaghi ([ORCID 0000-0002-0799-1527](https://orcid.org/0000-0002-0799-1527))

Project link: [https://github.com/sbrzt/spuk](https://github.com/sbrzt/spuk)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Acknowledgments

* [rdfstore-js](https://github.com/antoniogarrote/rdfstore-js), [IBM Plex](https://github.com/IBM/plex) and [Ionicons](https://ionic.io/ionicons), vendored in `static/vendor/` (versions, licenses and checksums in its README)
* [Best-README-Template](https://github.com/othneildrew/Best-README-Template)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

[doi-shield]: https://img.shields.io/badge/DOI-10.5281%2Fzenodo.15389755-blue?style=for-the-badge
[doi-url]: https://doi.org/10.5281/zenodo.15389755
[license-shield]: https://img.shields.io/github/license/sbrzt/spuk.svg?style=for-the-badge
[license-url]: https://github.com/sbrzt/spuk/blob/main/LICENSE.md
[python-shield]: https://img.shields.io/badge/python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
