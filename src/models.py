from enum import Enum
from pydantic import BaseModel, Field


class State(Enum):
    WAITING = "WAITING"
    IN_TRANSIT = "IN_TRANSIT"
    FINISHED = "FINISHED"


class HubType(str, Enum):
    NORMAL = "normal"
    RESTRICTED = "restricted"
    PRIORITY = "priority"
    BLOCKED = "blocked"


class Hub(BaseModel):
    name: str = Field(...)
    x_axis: int = Field(...)
    y_axis: int = Field(...)
    color: str | None = None
    max_drones: int | None = Field(1, gt=0)
    zone: HubType = HubType.NORMAL

    def move_cost(self) -> int:
        if self.zone == HubType.RESTRICTED:
            return 2
        else:
            return 1


class Connection(BaseModel):
    origin_hub: Hub = Field(...)
    dest_hub: Hub = Field(...)
    max_link_capacity: int = Field(1, gt=0)


class MapGraph(BaseModel):
    nb_drones: int = Field(..., gt=0)
    start_hub: Hub = Field(...)
    hubs: dict[str, Hub] = Field(...)
    end_hub: Hub = Field(...)
    connections: list[Connection] = Field(...)

    def get_neighbors(self, hub_name: str) -> list[tuple[Hub, Connection]]:
        """ Dado el nombre de un hub, devuelve sus vecinos
        accesibles junto a la conexion que los une """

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
    def __init__(self, drone_id: str, start_hub: str) -> None:
        self.id = drone_id
        self.start_hub = start_hub
        self.state = State.WAITING
        self.current_hub: str
        self.target_hub: str | None = None
        self.path: list[str]
