"""Data models of a Fly-in map: zones, connections, the map and drones.

Pydantic checks types and limits (for example, capacities must be > 0)
when each object is created, so the rest of the program can trust them.
"""

from enum import Enum
from pydantic import BaseModel, Field


class State(Enum):
    """Lifecycle state of a drone during the simulation.

    WAITING: the drone is standing in a zone (at start or on its way).
    IN_TRANSIT: the drone is flying through a connection towards a
    restricted zone, which takes two turns.
    FINISHED: the drone has reached end_hub and leaves the simulation.
    """

    WAITING = "WAITING"
    IN_TRANSIT = "IN_TRANSIT"
    FINISHED = "FINISHED"


class HubType(str, Enum):
    """Kind of zone, which decides how drones may use it.

    normal: entering costs 1 turn.
    priority: entering costs 1 turn, and it is preferred when two paths
    are equally fast.
    restricted: entering costs 2 turns, and the drone cannot stop
    halfway on the connection.
    blocked: no drone may ever enter it.

    Inheriting from str lets pydantic build it directly from the text
    in the map file (for example "restricted").
    """

    NORMAL = "normal"
    RESTRICTED = "restricted"
    PRIORITY = "priority"
    BLOCKED = "blocked"


class Hub(BaseModel):
    """A zone of the map, that is, a node of the graph.

    Attributes:
        name: Unique name of the zone.
        x_axis: X coordinate, only used to draw the map.
        y_axis: Y coordinate, only used to draw the map.
        color: Optional color, only used for the visual output.
        max_drones: How many drones may be in the zone at the end of a
            turn. None means unlimited (start_hub and end_hub).
        zone: Kind of zone (see HubType).
    """

    name: str = Field(...)
    x_axis: int = Field(...)
    y_axis: int = Field(...)
    color: str | None = None
    max_drones: int | None = Field(1, gt=0)
    zone: HubType = HubType.NORMAL

    def move_cost(self) -> int:
        """Return how many turns it takes to enter this zone.

        Restricted zones take 2 turns and every other zone takes 1.
        The cost is paid when entering, not when leaving: a move from
        u to v costs v.move_cost().
        """
        if self.zone == HubType.RESTRICTED:
            return 2
        else:
            return 1


class Connection(BaseModel):
    """A link between two zones, that is, an edge of the graph.

    It can be travelled in both directions: origin_hub and dest_hub
    only keep the order in which the zones were written in the file.

    Attributes:
        origin_hub: First zone of the connection.
        dest_hub: Second zone of the connection.
        max_link_capacity: How many drones may cross the connection
            during the same turn.
    """

    origin_hub: Hub = Field(...)
    dest_hub: Hub = Field(...)
    max_link_capacity: int = Field(1, gt=0)


class MapGraph(BaseModel):
    """The whole validated map, as returned by the parser.

    It is the single source of truth: the solver reads it and never
    changes it.

    Attributes:
        nb_drones: Number of drones to move from start to end.
        start_hub: Zone where every drone begins.
        hubs: Every zone by name, start_hub and end_hub included.
        end_hub: Zone every drone must reach.
        connections: Every connection of the map.
    """

    nb_drones: int = Field(..., gt=0)
    start_hub: Hub = Field(...)
    hubs: dict[str, Hub] = Field(...)
    end_hub: Hub = Field(...)
    connections: list[Connection] = Field(...)

    def get_neighbors(self, hub_name: str) -> list[tuple[Hub, Connection]]:
        """Return the zones reachable in one step from a zone.

        Connections work in both directions, so a connection matches
        whether hub_name is its origin or its destination: the other
        end is the neighbour. Blocked zones are skipped, so no
        algorithm can ever move a drone into one.

        Args:
            hub_name: Name of the zone to look around.

        Returns:
            (neighbour zone, connection) pairs. The connection is kept
            because its capacity must be checked when moving through it.
        """

        result: list[tuple[Hub, Connection]] = []
        for c in self.connections:
            if c.origin_hub.name == hub_name:
                neighbor = c.dest_hub
            elif c.dest_hub.name == hub_name:
                neighbor = c.origin_hub
            else:
                continue
            if neighbor.zone != HubType.BLOCKED:
                result.append((neighbor, c))
        return result


class Drone:
    """A drone that has to travel from start_hub to end_hub."""

    def __init__(self, drone_id: str, start_hub: str) -> None:
        """Create a drone waiting at the start zone.

        Args:
            drone_id: Identifier shown in the output (D<id>).
            start_hub: Name of the zone where the drone begins.
        """
        self.id = drone_id
        self.start_hub = start_hub
        self.state = State.WAITING
        self.current_hub: str
        self.target_hub: str | None = None
        self.path: list[str]
