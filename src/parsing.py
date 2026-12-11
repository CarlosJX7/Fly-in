"""Parser of Fly-in map files.

It reads a map (.txt), checks every line and builds a validated
MapGraph. Every problem raises a ValueError that says which line is
wrong, so main.py can show a clear message instead of crashing.
"""

from enum import Enum
from src.models import MapGraph, Hub, Connection


class ValidKeys(str, Enum):
    """Keys allowed inside the optional [...] block of a line.

    color, zone and max_drones belong to zones; max_link_capacity
    belongs to connections. ValidKeys(key) fails for any other key,
    which is how unknown keys are rejected.
    """

    COLOR = "color"
    MAX_DRONES = "max_drones"
    ZONE = "zone"
    MAX_LINK_CAP = "max_link_capacity"


class MapParser():
    """Turn a map file into a MapGraph.

    It works in two stages:
    1. input_parser splits the file into (line, key, value) tuples.
    2. get_graph walks those tuples once and builds zones and
       connections, checking order, duplicates and references.
    """

    @staticmethod
    def optionals_check(opt: str, owner: str) -> list[str]:
        """Check the syntax of an optional block and split it into items.

        It receives the text after '[', for example
        "color=red max_drones=2]". That text must end with exactly one
        ']', contain no other bracket and not be empty.

        Args:
            opt: Text of the block after the opening '['.
            owner: Zone or connection that owns the block, only used
                in error messages.

        Returns:
            The items, for example ["color=red", "max_drones=2"].

        Raises:
            ValueError: If the block is malformed.
        """
        opt = opt.strip()
        if not opt.endswith("]"):
            raise ValueError(f"Missing closing bracket in: {owner}")
        content = opt[:-1]
        if "[" in content or "]" in content:
            raise ValueError(f"Extra brackets found in {owner}")
        items = content.split()
        if not items:
            raise ValueError(f"Empty brackets in {owner}")
        return items

    @staticmethod
    def get_optionals(items: list[str]) -> dict[str, str | int]:
        """Turn "key=value" items into a dictionary.

        Each key must be a ValidKeys member and appear only once.
        Capacities (max_drones, max_link_capacity) must be positive
        integers and are converted to int; other values stay as text.

        Args:
            items: Items returned by optionals_check.

        Returns:
            The options, for example {"color": "red", "max_drones": 2}.

        Raises:
            ValueError: If an item has no '=', a key is unknown or
                repeated, or a capacity is not a positive integer.
        """
        elements: dict[str, str | int] = {}
        for item in items:
            key, sep, value = item.partition("=")
            if not sep or not key or not value:
                raise ValueError(f"Separator '=' not found in '{item}'")
            try:
                valid_key = ValidKeys(key)
            except ValueError:
                raise ValueError(f"Invalid key found: '{key}'")

            if valid_key.value in elements:
                raise ValueError(f"Duplicate optional key: '{key}'")

            if valid_key in (ValidKeys.MAX_DRONES, ValidKeys.MAX_LINK_CAP):
                if not value.isdigit() or int(value) <= 0:
                    raise ValueError(
                        f"'{key}' must be a positive integer, "
                        f"for '{value}'"
                        )
                elements[valid_key.value] = int(value)
            else:
                elements[valid_key.value] = value
        return elements

    @staticmethod
    def input_parser(path: str) -> list[tuple[int, str, str]]:
        """Read the map file and split it into (line, key, value) tuples.

        Everything after '#' is a comment, and empty lines are skipped.
        Every other line must look like "key: value". The line number
        is kept so that later errors can say where the problem is.

        Args:
            path: Path of the map file.

        Returns:
            For example [(2, "nb_drones", "4"), (4, "hub", "a 1 0")].

        Raises:
            ValueError: If the file cannot be opened or a line has no
                ':' separator.
        """
        try:
            with open(path, "r", encoding="utf-8") as file:
                params: list[tuple[int, str, str]] = []
                for position, line in enumerate(file, 1):
                    line = line.partition('#')[0].strip()
                    if not line:
                        continue
                    key, sep, value = line.partition(":")
                    if not sep:
                        raise ValueError(
                            f"line {position}: "
                            f"missing ':' separator"
                            )
                    key = key.strip()
                    value = value.strip()
                    params.append((position, key, value))
                return params
        except OSError as err:
            raise ValueError(
                f"Error opening map file '{path}': "
                f"{err}"
                ) from err

    @staticmethod
    def parse_hub(value: str, is_endpoint: bool) -> Hub:
        """Build a validated Hub from the text of a zone line.

        The text is "<name> <x> <y> [options]". The name cannot contain
        '-', because a dash separates the two zones of a connection,
        and the coordinates must be integers. The options may set
        color, zone and max_drones. start_hub and end_hub get
        max_drones=None because they have no capacity limit.

        Args:
            value: Text after "hub:", "start_hub:" or "end_hub:".
            is_endpoint: True for start_hub and end_hub.

        Returns:
            The new zone.

        Raises:
            ValueError: If the text or any option is invalid.
        """
        mandatory, sep, opt = value.partition("[")
        mandatory = mandatory.strip()
        mand = mandatory.split()
        if len(mand) != 3:
            raise ValueError(
                f"Invalid hub definition '{mandatory}'"
                f"Expected '<name> <x> <y>'"
                )

        if "-" in mand[0]:
            raise ValueError(f"Invalid hub name '{mand[0]}': forbidden char")

        try:
            x_axis = int(mand[1])
            y_axis = int(mand[2])
        except ValueError:
            raise ValueError(
                f"Coordinates for hub '{mand[0]}' "
                f"must be valid integers"
                )

        hub_params: dict[str, str | int | None] = {
            "name": mand[0],
            "x_axis": x_axis,
            "y_axis": y_axis
        }

        if sep:
            opt_list = MapParser.optionals_check(opt, mand[0])
            ops = MapParser.get_optionals(opt_list)
            if "max_link_capacity" in ops:
                raise ValueError(
                    f"'max_link_capacity' is not "
                    f"valid for hub '{mand[0]}'"
                    )
            hub_params.update(ops)

        if is_endpoint:
            hub_params["max_drones"] = None
        new_hub = Hub.model_validate(hub_params)
        return new_hub

    @staticmethod
    def register_hub(hub: Hub, hubs_dict: dict[str, Hub]) -> None:
        """Add a zone to hubs_dict, rejecting repeated names or places.

        Not used yet: get_graph checks repeated names by itself.

        Args:
            hub: Zone to add.
            hubs_dict: Zones defined so far, by name.

        Raises:
            ValueError: If the name or the coordinates already exist.
        """
        if hub.name in hubs_dict:
            raise ValueError(f"Duplicate hub name '{hub.name}'")
        for existing in hubs_dict.values():
            if (existing.x_axis, existing.y_axis) == (hub.x_axis, hub.y_axis):
                raise ValueError(f"Duplicate coordinates for {hub.name}")
        hubs_dict[hub.name] = hub

    @staticmethod
    def parse_connection(raw_value: str, hubs: dict[str, Hub]) -> Connection:
        """Build a validated Connection from the text of a connection line.

        The text is "<zone1>-<zone2> [max_link_capacity=N]". Both zones
        must be defined before (zones come before their connections), a
        zone cannot connect to itself, and the only allowed option is
        max_link_capacity, which is 1 by default.

        Args:
            raw_value: Text after "connection:".
            hubs: Zones defined so far, by name.

        Returns:
            The new connection.

        Raises:
            ValueError: If the format, a zone or the option is invalid.
        """
        max_link_capacity = 1
        mandatory, sep_mand, opt = raw_value.partition("[")
        origin, sep_conn, dest = mandatory.strip().partition("-")
        origin = origin.strip()
        dest = dest.strip()
        if (
            not sep_conn
            or not origin
            or not dest
            or "-" in dest
            or " " in origin
            or " " in dest
        ):
            raise ValueError(
                f"Invalid connection format '{mandatory.strip()}':"
                f" expected '<zone1>-<zone2>'"
                )

        origin_hub = hubs.get(origin)
        destiny_hub = hubs.get(dest)
        if origin_hub is None or destiny_hub is None:
            raise ValueError(
                f"Connection '{origin}-{dest}' "
                f"references an undefined hub"
                )

        if origin == dest:
            raise ValueError(
                f"Self-connection '{origin}-{dest}'"
                f"is not allowed"
                )

        if sep_mand:
            opt_list = MapParser.optionals_check(opt, f"{origin}-{dest}")
            ops = MapParser.get_optionals(opt_list)
            if set(ops.keys()) != {"max_link_capacity"}:
                raise ValueError(
                    f"Connection '{origin}-{dest}' only accepts "
                    f"'max_link_capacity'")
            max_link_capacity = int(ops["max_link_capacity"])

        new_conn = Connection(
            origin_hub=origin_hub,
            dest_hub=destiny_hub,
            max_link_capacity=max_link_capacity
        )
        return new_conn

    def get_graph(self, path: str) -> MapGraph:
        """Read a map file and return the validated MapGraph.

        The first directive must be nb_drones. Then every line is
        handled by its key: nb_drones, start_hub, hub, end_hub or
        connection, all in a single pass. Repeated zone names, repeated
        connections (in either direction) and a second start or end are
        rejected. Any ValueError is raised again with "line N:" in
        front, keeping the original error as its cause. At the end,
        pydantic validates the whole map.

        Args:
            path: Path of the map file.

        Returns:
            The validated map.

        Raises:
            ValueError: If anything in the map is invalid. Pydantic's
                ValidationError is also a ValueError.
        """
        nb_drones = None
        start_hub = None
        end_hub = None
        hubs_dict: dict[str, Hub] = {}
        connections: list[Connection] = []

        elements: list[tuple[int, str, str]] = self.input_parser(path)
        if not elements:
            raise ValueError("Empty map: no parameters found")
        number, f_key, _ = elements[0]
        if f_key != "nb_drones":
            raise ValueError(f"line {number}: first parameter not nb_drones")
        for pos, key, value in elements:
            try:
                match key:
                    case "nb_drones":
                        if nb_drones is not None:
                            raise ValueError("Duplicate 'nb_drones'")
                        if not value.isdigit() or int(value) <= 0:
                            raise ValueError(
                                f"'nb_drones' must be a positive integer,"
                                f"got '{value}'"
                                )
                        nb_drones = int(value)

                    case "start_hub":
                        if start_hub is not None:
                            raise ValueError(f"Duplicate '{key}'")
                        start_hub = self.parse_hub(value, is_endpoint=True)
                        if start_hub.name in hubs_dict:
                            raise ValueError(
                                f"Duplicate hub name "
                                f"'{start_hub.name}'"
                                )
                        hubs_dict[start_hub.name] = start_hub

                    case "hub":
                        hub = self.parse_hub(value, is_endpoint=False)
                        if hub.name in hubs_dict:
                            raise ValueError(
                                f"Duplicate hub name"
                                f" '{hub.name}'"
                                )
                        hubs_dict[hub.name] = hub

                    case "end_hub":
                        if end_hub is not None:
                            raise ValueError("Duplicate 'end_hub'")
                        end_hub = self.parse_hub(value, is_endpoint=True)
                        if end_hub.name in hubs_dict:
                            raise ValueError(
                                f"Duplicate hub name"
                                f"'{end_hub.name}'"
                                )
                        hubs_dict[end_hub.name] = end_hub

                    case "connection":
                        conn = self.parse_connection(value, hubs_dict)
                        for c in connections:
                            if {
                                c.origin_hub.name, c.dest_hub.name
                                } == {
                                    conn.origin_hub.name, conn.dest_hub.name}:
                                raise ValueError(
                                    f"Duplicate connection: '"
                                    f"{conn.origin_hub.name}"
                                    f"-{conn.dest_hub.name}'"
                                )
                        connections.append(conn)

                    case _:
                        raise ValueError(f"Unknown token: '{key}'")
            except ValueError as err:
                raise ValueError(f"line {pos}: {err}") from err
        if start_hub is None or end_hub is None:
            raise ValueError("Map must contain 'start_hub' and 'end_hub'")
        graph = MapGraph.model_validate({
                "nb_drones": nb_drones,
                "start_hub": start_hub,
                "hubs": hubs_dict,
                "end_hub": end_hub,
                "connections": connections
            })
        return graph
