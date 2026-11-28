import json
import unittest
from typing import Any

from power_grid.connections import Connections
from power_grid.interfaces import (
    InterfaceStepListener, InterfaceBuildingHousesTowns,
    InterfaceBureaucracyTowns, InterfaceCheckAndBumpStepTowns,
    InterfaceDeterminePlayerOrderTowns)
from power_grid.simple_types import PlayerColor, RequestError
from power_grid.towns import Towns

RED = PlayerColor.RED
BLUE = PlayerColor.BLUE
GREEN = PlayerColor.GREEN


class TestTowns(unittest.TestCase):
    def setUp(self) -> None:
        # A-B 5, B-C 3, A-C 10, C-D 4
        connections = Connections([
            ("A", "B", 5), ("B", "C", 3), ("A", "C", 10), ("C", "D", 4)])
        self.towns = Towns(connections, ["A", "B", "C", "D"])

    def test_implements_the_interfaces_of_its_clients(self) -> None:
        for interface in (InterfaceStepListener, InterfaceBuildingHousesTowns,
                          InterfaceBureaucracyTowns,
                          InterfaceCheckAndBumpStepTowns,
                          InterfaceDeterminePlayerOrderTowns):
            self.assertIsInstance(self.towns, interface)

    def test_first_house_has_no_connection_cost(self) -> None:
        self.assertEqual(self.towns.buy_houses(RED, ["D"], 100), 10)
        self.assertEqual(self.towns.get_houses("D"), [RED])
        self.assertEqual(self.towns.get_number_of_houses(RED), 1)

    def test_next_house_pays_the_connection(self) -> None:
        self.towns.buy_houses(RED, ["A"], 100)
        self.assertEqual(self.towns.buy_houses(RED, ["B"], 100), 5 + 10)
        self.assertEqual(self.towns.buy_houses(RED, ["D"], 100), 7 + 10)

    def test_several_houses_at_once(self) -> None:
        self.assertEqual(self.towns.buy_houses(RED, ["A", "B"], 100),
                         10 + 10 + 5)
        self.assertEqual(self.towns.get_number_of_houses(RED), 2)

    def test_nothing_to_buy_is_free(self) -> None:
        self.assertEqual(self.towns.buy_houses(RED, [], 0), 0)

    def test_not_enough_money_buys_nothing(self) -> None:
        self.towns.buy_houses(RED, ["A"], 100)
        result = self.towns.buy_houses(RED, ["B", "C"], 27)
        self.assertIsInstance(result, RequestError)
        self.assertEqual(self.towns.get_number_of_houses(RED), 1)
        self.assertEqual(self.towns.buy_houses(RED, ["B", "C"], 28), 28)

    def test_an_invalid_town_means_nothing_is_bought(self) -> None:
        result = self.towns.buy_houses(RED, ["A", "Z"], 100)
        self.assertIsInstance(result, RequestError)
        self.assertEqual(self.towns.get_number_of_houses(RED), 0)

    def test_one_house_per_town_and_player(self) -> None:
        self.towns.buy_houses(RED, ["A"], 100)
        self.towns.start_step2()
        self.assertIsInstance(
            self.towns.buy_houses(RED, ["A"], 100), RequestError)
        self.assertIsInstance(
            self.towns.buy_houses(BLUE, ["B", "B"], 100), RequestError)

    def test_slots_depend_on_the_step(self) -> None:
        self.towns.buy_houses(RED, ["A"], 100)
        self.assertIsInstance(
            self.towns.buy_houses(BLUE, ["A"], 100), RequestError)
        self.towns.start_step2()
        self.assertEqual(self.towns.buy_houses(BLUE, ["A"], 100), 15)
        self.assertIsInstance(
            self.towns.buy_houses(GREEN, ["A"], 100), RequestError)
        self.towns.start_step3()
        self.assertEqual(self.towns.buy_houses(GREEN, ["A"], 100), 20)
        self.assertEqual(self.towns.get_houses("A"), [RED, BLUE, GREEN])

    def test_number_of_houses(self) -> None:
        self.towns.buy_houses(RED, ["A", "B", "C"], 100)
        self.towns.buy_houses(BLUE, ["D"], 100)
        self.assertEqual(self.towns.get_number_of_houses(RED), 3)
        self.assertEqual(self.towns.get_number_of_houses(BLUE), 1)
        self.assertEqual(self.towns.get_number_of_houses(GREEN), 0)
        self.assertEqual(self.towns.get_max_number_of_houses(), 3)

    def test_max_number_of_houses_without_houses(self) -> None:
        self.assertEqual(self.towns.get_max_number_of_houses(), 0)

    def test_steps_must_follow_in_order(self) -> None:
        with self.assertRaises(AssertionError):
            self.towns.start_step3()
        self.towns.start_step2()
        with self.assertRaises(AssertionError):
            self.towns.start_step2()

    def test_state(self) -> None:
        self.towns.buy_houses(RED, ["A"], 100)
        state: Any = json.loads(self.towns.get_state())
        self.assertEqual(state, {"step": 1, "houses": {"A": ["red"]}})


if __name__ == "__main__":
    unittest.main()
