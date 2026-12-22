"""Spatial memory: the places, things and routes one agent knows, and where it has seen
each of the others. Each agent knows only what it perceived: getting to a place shows
that place, what is in it and the routes to the places seen from there; seeing someone
somewhere is remembered as a sighting. Nobody reads another agent's spatial memory.
"""

from collections import Counter
from dataclasses import dataclass, field

from src.domain.society.garden_map import OBJECTS, neighbours
from src.domain.society.sim_time import SimTime


@dataclass(frozen=True)
class Sighting:
    agent: str
    place: str
    at: SimTime


@dataclass
class SpatialMemory:
    owner: str
    places: set[str] = field(default_factory=set)
    things: dict[str, tuple[str, ...]] = field(default_factory=dict)
    """Place to what the agent found there."""
    routes: set[tuple[str, str]] = field(default_factory=set)
    """Pairs of places the agent knows are connected, each pair sorted."""
    sightings: list[Sighting] = field(default_factory=list)

    def arrive(self, place: str) -> list[str]:
        """Learns the place, its things and the routes seen from it; returns what was new."""
        new: list[str] = []
        if place not in self.places:
            self.places.add(place)
            new.append(f"lugar {place}")
        if place not in self.things and OBJECTS.get(place):
            self.things[place] = OBJECTS[place]
            new.append(f"em {place} tem {', '.join(OBJECTS[place])}")
        for other in sorted(neighbours(place)):
            route = (min(place, other), max(place, other))
            if route not in self.routes:
                self.routes.add(route)
                new.append(f"caminho {route[0]}-{route[1]}")
        return new

    def see(self, agent: str, place: str, at: SimTime) -> None:
        if agent != self.owner:
            self.sightings.append(Sighting(agent, place, at))

    def usual_place(self, agent: str) -> str | None:
        """Where this agent has most often been seen (the latest place on a tie)."""
        seen = [s.place for s in self.sightings if s.agent == agent]
        if not seen:
            return None
        counts = Counter(seen)
        best = max(counts.values())
        return next(place for place in reversed(seen) if counts[place] == best)

    def last_seen(self, agent: str) -> Sighting | None:
        return next((s for s in reversed(self.sightings) if s.agent == agent), None)

    def way(self, start: str, goal: str) -> list[str] | None:
        """The shortest known way, place by place, or None if it knows no way there."""
        paths = {start: [start]}
        frontier = [start]
        while frontier:
            here = frontier.pop(0)
            if here == goal:
                return paths[here]
            for a, b in sorted(self.routes):
                step = b if a == here else a if b == here else None
                if step is not None and step not in paths:
                    paths[step] = [*paths[here], step]
                    frontier.append(step)
        return None
