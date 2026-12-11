"""Path-finding logic of Fly-in."""

import heapq
from src.models import MapGraph


def compute_distances_to_goal(graph: MapGraph) -> dict[str, int]:
    """Return the minimum number of turns from every zone to end_hub.

    It is a reverse Dijkstra: it starts at the goal with distance 0 and
    walks the connections backwards, always expanding the closest zone
    first (heapq gives the smallest distance). Going back from a zone v
    to its neighbour u means a drone would fly u -> v, so the step
    costs v.move_cost(): 2 for restricted zones and 1 for the rest.
    An entry taken from the heap that is worse than the distance
    already stored is old, and it is skipped.

    Other drones are ignored, so the result is a lower bound. It is
    used to detect impossible maps (start is missing), to avoid dead
    ends (zones that cannot reach the goal are missing) and as the
    heuristic that guides the A* search.

    Args:
        graph: The parsed map.

    Returns:
        Turns to the goal by zone name, for example
        {"goal": 0, "exit_point": 1, "loop_b": 3}.
    """

    goal = graph.end_hub.name
    dist: dict[str, int] = {goal: 0}
    heap: list[tuple[int, str]] = [(0, goal)]
    while heap:
        d, name = heapq.heappop(heap)
        if d > dist[name]:
            continue
        cost = graph.hubs[name].move_cost()
        for neighbour, _ in graph.get_neighbors(name):
            new_d = d + cost
            if neighbour.name not in dist or new_d < dist[neighbour.name]:
                dist[neighbour.name] = new_d
                heapq.heappush(heap, (new_d, neighbour.name))

    return dist
