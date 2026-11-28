import json
from collections import Counter
from typing import Sequence
from power_grid.connections import Connections
from power_grid.interfaces import (
    InterfaceStepListener, InterfaceBuildingHousesTowns,
    InterfaceBureaucracyTowns, InterfaceCheckAndBumpStepTowns,
    InterfaceDeterminePlayerOrderTowns)
from power_grid.simple_types import PlayerColor, RequestError


class Towns(InterfaceStepListener, InterfaceBuildingHousesTowns,
            InterfaceBureaucracyTowns, InterfaceCheckAndBumpStepTowns,
            InterfaceDeterminePlayerOrderTowns):
    HOUSE_PRICES = (10, 15, 20)

    _connections: Connections
    _houses: dict[str, list[PlayerColor]]
    _step: int

    def __init__(self, connections: Connections,
                 town_names: Sequence[str]):
        assert len(set(town_names)) == len(town_names)
        self._connections = connections
        self._houses = {name: [] for name in town_names}
        self._step = 1

    def buy_houses(self, player: PlayerColor, town_names: Sequence[str],
                   max_money: int) -> int | RequestError:
        error = self._check_towns(player, town_names)
        if error is not None:
            return error
        if not town_names:
            return 0
        house_cost = sum(Towns.HOUSE_PRICES[len(self._houses[x])]
                         for x in town_names)
        connection_cost = self._connections.calculate_connecting_cost(
            self._towns_of(player), town_names)
        total = house_cost + connection_cost
        if total > max_money:
            return RequestError(
                f"The houses cost {total} but only {max_money} is available")
        for name in town_names:
            self._houses[name].append(player)
        return total

    def get_number_of_houses(self, player: PlayerColor) -> int:
        return len(self._towns_of(player))

    def get_max_number_of_houses(self) -> int:
        counts = Counter(x for owners in self._houses.values()
                         for x in owners)
        return max(counts.values(), default=0)

    def get_houses(self, town_name: str) -> list[PlayerColor]:
        return list(self._houses[town_name])

    def start_step2(self) -> None:
        assert self._step == 1
        self._step = 2

    def start_step3(self) -> None:
        assert self._step == 2
        self._step = 3

    def get_state(self) -> str:
        return json.dumps({
            "step": self._step,
            "houses": {name: [x.name.lower() for x in owners]
                       for name, owners in self._houses.items() if owners},
        })

    def _towns_of(self, player: PlayerColor) -> list[str]:
        return [name for name, owners in self._houses.items()
                if player in owners]

    def _check_towns(self, player: PlayerColor,
                     town_names: Sequence[str]) -> RequestError | None:
        if len(set(town_names)) != len(town_names):
            return RequestError("A town is listed more than once")
        for name in town_names:
            if name not in self._houses:
                return RequestError(f"Unknown town {name}")
            if player in self._houses[name]:
                return RequestError(f"You already have a house in {name}")
            if len(self._houses[name]) >= self._step:
                return RequestError(f"There is no free slot in {name}")
        return None
