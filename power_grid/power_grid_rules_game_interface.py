# pylint: disable=unused-argument
from typing import Sequence
from power_grid.simple_types import RequestError, SerializedGameState


class PowerGridRulesGameInterface:
    def select_power_plant_to_bid(
            self, player_id: int, power_plant_number: int,
            first_bid: int) -> SerializedGameState | RequestError:
        assert False

    def do_not_want_power_plant(
            self, player_id: int) -> SerializedGameState | RequestError:
        assert False

    def bid_for_current_power_plant(
            self, player_id: int, bid: int) -> SerializedGameState | RequestError:
        assert False

    def do_not_bid_for_current_power_plant(
            self, player_id: int) -> SerializedGameState | RequestError:
        assert False

    def remove_power_plant(
            self, player_id: int, power_plant_number: int,
            removed_resources: str) -> SerializedGameState | RequestError:
        assert False

    def buy_resources(
            self, player_id: int,
            resources: str) -> SerializedGameState | RequestError:
        assert False

    def buy_houses(
            self, player_id: int,
            town_names: Sequence[str]) -> SerializedGameState | RequestError:
        assert False

    def use_power_plants(
            self, player_id: int, power_plant_numbers: Sequence[int],
            resources_to_burn: str) -> SerializedGameState | RequestError:
        assert False
