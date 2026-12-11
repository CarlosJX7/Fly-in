"""Command-line entry point of Fly-in: python3 main.py <map_file>."""

from src.parsing import MapParser
from pydantic import ValidationError
import sys


def main() -> None:
    """Read the map given on the command line and show the result.

    It checks that exactly one argument was given, then parses the
    map. An invalid map prints an error message instead of a
    traceback. For now it prints the parsed map; once the solver is
    finished it will print the drone moves turn by turn.
    """
    if len(sys.argv) != 2:
        print("Usage: python3 main.py <map_file>", file=sys.stderr)
        sys.exit(1)
    print("=== Getting Graph ===")
    try:
        graph = MapParser().get_graph(sys.argv[1])
        for element in graph:
            print(f"{element}\n")
    except (ValueError, ValidationError, IndexError) as err:
        print(f"Error: {err}")


if __name__ == "__main__":
    main()
