from typing import Sequence
from power_grid.game_controller import GameController
from power_grid.power_grid_rules_game_interface import (
    PowerGridRulesGameInterface)
from power_grid.simple_types import (
    PlayerColor, PowerPlantNumber, RequestError, Resource,
    SerializedGameState)

RESOURCE_CODES: dict[str, Resource] = {
    "C": Resource.COAL, "O": Resource.OIL, "G": Resource.GARBAGE,
    "U": Resource.URANIUM}


class PowerGridGameAdapter(PowerGridRulesGameInterface):
    _controller: GameController
    _colors: list[PlayerColor]

    def __init__(self, controller: GameController,
                 player_colors: Sequence[PlayerColor]):
        self._controller = controller
        self._colors = list(player_colors)

    def select_power_plant_to_bid(
            self, player_id: int, power_plant_number: int,
            first_bid: int) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        if isinstance(color, RequestError):
            return color
        return self._state(self._controller.select_power_plant_to_bid(
            color, PowerPlantNumber(power_plant_number), first_bid))

    def do_not_want_power_plant(
            self, player_id: int) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        if isinstance(color, RequestError):
            return color
        return self._state(self._controller.do_not_want_power_plant(color))

    def bid_for_current_power_plant(
            self, player_id: int, bid: int) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        if isinstance(color, RequestError):
            return color
        return self._state(
            self._controller.bid_for_current_power_plant(color, bid))

    def do_not_bid_for_current_power_plant(
            self, player_id: int) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        if isinstance(color, RequestError):
            return color
        return self._state(
            self._controller.do_not_bid_for_current_power_plant(color))

    def remove_power_plant(
            self, player_id: int, power_plant_number: int,
            removed_resources: str) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        resources = self._resources(removed_resources)
        if isinstance(color, RequestError):
            return color
        if isinstance(resources, RequestError):
            return resources
        return self._state(self._controller.remove_power_plant(
            color, PowerPlantNumber(power_plant_number), resources))

    def buy_resources(
            self, player_id: int,
            resources: str) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        parsed = self._resources(resources)
        if isinstance(color, RequestError):
            return color
        if isinstance(parsed, RequestError):
            return parsed
        return self._state(self._controller.buy_resources(color, parsed))

    def buy_houses(
            self, player_id: int,
            town_names: Sequence[str]) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        if isinstance(color, RequestError):
            return color
        return self._state(self._controller.buy_houses(color, town_names))

    def use_power_plants(
            self, player_id: int, power_plant_numbers: Sequence[int],
            resources_to_burn: str) -> SerializedGameState | RequestError:
        color = self._color(player_id)
        resources = self._resources(resources_to_burn)
        if isinstance(color, RequestError):
            return color
        if isinstance(resources, RequestError):
            return resources
        return self._state(self._controller.use_power_plants(
            color, [PowerPlantNumber(x) for x in power_plant_numbers],
            resources))

    def _color(self, player_id: int) -> PlayerColor | RequestError:
        if 0 <= player_id < len(self._colors):
            return self._colors[player_id]
        return RequestError(f"Unknown player {player_id}")

    @staticmethod
    def _resources(text: str) -> list[Resource] | RequestError:
        resources: list[Resource] = []
        for code in text:
            if code not in RESOURCE_CODES:
                return RequestError(f"Unknown resource {code}")
            resources.append(RESOURCE_CODES[code])
        return resources

    def _state(self, error: RequestError | None
               ) -> SerializedGameState | RequestError:
        if error is not None:
            return error
        return SerializedGameState(self._controller.get_state())
