"""Review proposed entity kinds.
  python -m kg.kinds_cli list
  python -m kg.kinds_cli approve NAME [definition]
  python -m kg.kinds_cli map NAME TARGET"""

import sys

from neo4j import GraphDatabase

from kg.config import get_settings
from kg.graph.repository import GraphRepository
from kg.ingest.kinds import Kinds


def main(argv: list[str]) -> int:
    s = get_settings()
    driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    kinds = Kinds(GraphRepository(driver))
    try:
        match argv:
            case ["list"]:
                for p in kinds.pending() or []:
                    print(f"{p.name}: {p.entities} entities, e.g. {', '.join(p.examples)} (sources: {', '.join(p.sources)})")
            case ["approve", name, *definition]:
                print(f"{kinds.approve(name, ' '.join(definition))} entities relabelled")
            case ["map", name, target]:
                print(f"{kinds.map_to(name, target)} entities relabelled")
            case _:
                print(__doc__)
                return 2
    finally:
        driver.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
