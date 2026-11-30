import json
import unittest
from typing import Any, Sequence

from power_grid.connections import Connections
from power_grid.game_controller import GameController
from power_grid.game_factory import GameSetup, create_game
from power_grid.power_grid_game_adapter import PowerGridGameAdapter
from power_grid.power_plant_market import PowerPlantMarket
from power_grid.resource_market import ResourceMarket
from power_grid.resource_pool import ResourcePool
from power_grid.simple_types import (
    PlayerColor, PowerPlant, PowerPlantNumber, RequestError, Resource,
    SerializedGameState)

RED, BLUE = 0, 1


def plant(number: int, accepted: tuple[Resource, ...], amount: int,
          cities: int) -> PowerPlant:
    return PowerPlant(PowerPlantNumber(number), accepted, amount, cities)


def identity_shuffle(plants: Sequence[PowerPlant]) -> list[PowerPlant]:
    return list(plants)


def create_adapter(houses_to_end_game: int) -> PowerGridGameAdapter:
    colors = [PlayerColor.RED, PlayerColor.BLUE]
    market_plants = [
        plant(3, (Resource.OIL,), 2, 1), plant(4, (Resource.COAL,), 2, 1),
        plant(5, (Resource.COAL, Resource.OIL), 2, 1),
        plant(6, (Resource.GARBAGE,), 1, 1),
        plant(7, (Resource.OIL,), 3, 2), plant(8, (Resource.COAL,), 3, 2),
        plant(9, (Resource.OIL,), 1, 1), plant(10, (Resource.COAL,), 2, 2)]
    deck = [plant(11, (), 0, 1), plant(12, (), 0, 2), plant(13, (), 0, 2)]
    no_refill = {x: 0 for x in Resource}
    pool = ResourcePool()
    resource_market = ResourceMarket(
        pool, 24 * [Resource.COAL] + 24 * [Resource.OIL],
        {1: no_refill, 2: no_refill, 3: no_refill})
    controller: GameController = create_game(GameSetup(
        colors, Connections([("A", "B", 2), ("B", "C", 3)]),
        ["A", "B", "C"],
        PowerPlantMarket(market_plants, deck, identity_shuffle),
        resource_market, pool, houses_for_step2=2,
        houses_to_end_game=houses_to_end_game))
    return PowerGridGameAdapter(controller, colors)


def state_of(result: SerializedGameState | RequestError) -> Any:
    assert isinstance(result, SerializedGameState), result
    return json.loads(result.state)


def play_until_building(game: PowerGridGameAdapter,
                        blue_buys_resources: bool) -> None:
    state_of(game.select_power_plant_to_bid(RED, 3, 3))
    state_of(game.do_not_bid_for_current_power_plant(BLUE))
    state_of(game.select_power_plant_to_bid(BLUE, 4, 4))
    state_of(game.buy_resources(RED, "OO"))
    state_of(game.buy_resources(BLUE, "CC" if blue_buys_resources else ""))


class TestIntegration(unittest.TestCase):
    def test_full_round(self) -> None:
        game = create_adapter(houses_to_end_game=5)
        state = state_of(game.select_power_plant_to_bid(RED, 3, 3))
        self.assertEqual(state["phase"], "auction_power_plants")
        self.assertEqual(state["phase_state"]["bidding"]["turn"], "blue")

        self.assertIsInstance(game.buy_resources(RED, "OO"), RequestError)
        self.assertIsInstance(game.select_power_plant_to_bid(BLUE, 4, 4),
                              RequestError)
        state = state_of(game.do_not_bid_for_current_power_plant(BLUE))
        self.assertEqual(state["players"]["red"]["money"], 47)
        self.assertEqual(state["players"]["red"]["power_plants"], [3])

        state = state_of(game.select_power_plant_to_bid(BLUE, 4, 4))
        self.assertEqual(state["phase"], "buy_resources")
        self.assertEqual(state["players"]["blue"]["money"], 46)
        self.assertEqual(state["order"], ["blue", "red"])

        state = state_of(game.buy_resources(RED, "OO"))
        self.assertEqual(state["players"]["red"]["resources"], ["oil", "oil"])
        self.assertEqual(state["players"]["red"]["money"], 45)
        self.assertIsInstance(game.buy_resources(BLUE, "OO"), RequestError)
        state = state_of(game.buy_resources(BLUE, "CC"))
        self.assertEqual(state["phase"], "buy_houses")
        self.assertEqual(state["players"]["blue"]["money"], 44)

        state = state_of(game.buy_houses(RED, ["B"]))
        self.assertEqual(state["players"]["red"]["money"], 35)
        state = state_of(game.buy_houses(BLUE, ["A"]))
        self.assertEqual(state["phase"], "bureaucracy")
        self.assertEqual(state["step"], 1)
        self.assertEqual(state["players"]["blue"]["money"], 34)

        state_of(game.use_power_plants(RED, [3], "OO"))
        state = state_of(game.use_power_plants(BLUE, [4], "CC"))
        self.assertEqual(state["players"]["red"]["money"], 35 + 22)
        self.assertEqual(state["players"]["blue"]["money"], 34 + 22)
        self.assertEqual(state["players"]["red"]["resources"], [])

        self.assertEqual(state["phase"], "auction_power_plants")
        self.assertEqual(state["order"], ["blue", "red"])
        self.assertEqual(state["phase_state"]["selecting"], "blue")
        self.assertFalse(state["phase_state"]["first_round"])

    def test_game_ends_after_building_houses(self) -> None:
        game = create_adapter(houses_to_end_game=1)
        play_until_building(game, blue_buys_resources=False)
        state_of(game.buy_houses(RED, ["B"]))
        state = state_of(game.buy_houses(BLUE, ["A"]))
        self.assertEqual(state["phase"], "game_end")
        self.assertEqual(state["result"], ["red", "blue"])
        self.assertIsInstance(game.use_power_plants(RED, [3], "OO"),
                              RequestError)


if __name__ == "__main__":
    unittest.main()
