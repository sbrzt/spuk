# Cultural Heritage Acquisition and Digitisation Knowledge Graph (CHAD-KG)

CHAD-KG is a knowledge graph containing descriptive metadata and digitisation paradata for a series of cultural heritage objects. These objects were initially displayed in a temporary museum exhibition dedicated to Ulisse Aldrovandi, an influential Italian Renaissance naturalist and botanist.

## CHAD-AP Ontology
The structure of CHAD-KG is built upon the Cultural Heritage Acquisition and Digitisation Application Profile (CHAD-AP), an OWL ontology designed for describing cultural heritage objects, as well as the processes of acquisition and digitisation. The ontology enables structured and machine-actionable data, providing a framework for representing cultural heritage information.

Documentation for CHAD-AP can be found here: [CHAD-AP Documentation](https://w3id.org/dharc/ontology/chad-ap).

## Construction of the Knowledge Graph

CHAD-KG was constructed via a Morph-KGC extension, which uses YARRRML mapping files, a configuration file, and a set of user-defined functions. This setup generates RDF triples that are aligned with the CHAD-AP ontology, starting from tabular data.

The software documentation for Morph-KGC can be accessed here: [Morph-KGC Documentation](https://github.com/dharc-org/morph-kgc-changes-metadata).

## Additional information

DOI: [10.5281/zenodo.15102845](https://doi.org/10.5281/zenodo.15102845)

License: [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

Endpoint: https://chad-kg.duckdns.org/chadkg/sparql