import json
import unittest
from typing import Any, Sequence

from power_grid.interfaces import (
    InterfaceStepListener, InterfaceCheckAndBumpStepPowerPlantMarket,
    InterfaceBureaucracyPowerPlantMarket)
from power_grid.power_plant_market import PowerPlantMarket
from power_grid.simple_types import PowerPlant, PowerPlantNumber, RequestError


def plant(number: int) -> PowerPlant:
    return PowerPlant(PowerPlantNumber(number), (), 0, 1)


def plants(*values: int) -> list[PowerPlant]:
    return [plant(x) for x in values]


def ppn(number: int) -> PowerPlantNumber:
    return PowerPlantNumber(number)


def reverse(items: Sequence[PowerPlant]) -> list[PowerPlant]:
    return list(reversed(items))


def numbers(items: Sequence[PowerPlant]) -> list[int]:
    return [x.number.number for x in items]


class TestPowerPlantMarket(unittest.TestCase):
    def make(self, deck: Sequence[int] = (),
             below: Sequence[int] = ()) -> PowerPlantMarket:
        return PowerPlantMarket(
            plants(10, 3, 9, 4, 8, 5, 7, 6), plants(*deck), reverse,
            plants(*below))

    def test_market_is_sorted_into_current_and_future(self) -> None:
        market = self.make()
        self.assertEqual(numbers(market.current_market), [3, 4, 5, 6])
        self.assertEqual(numbers(market.future_market), [7, 8, 9, 10])

    def test_implements_the_interfaces_of_its_clients(self) -> None:
        market = self.make()
        self.assertIsInstance(market, InterfaceStepListener)
        self.assertIsInstance(
            market, InterfaceCheckAndBumpStepPowerPlantMarket)
        self.assertIsInstance(market, InterfaceBureaucracyPowerPlantMarket)

    def test_lowest_plant_is_discounted_at_the_start(self) -> None:
        market = self.make()
        self.assertTrue(market.is_first_power_plant_discounted)
        self.assertIsNone(market.can_take_power_plant(ppn(3), 1))
        self.assertIsInstance(
            market.can_take_power_plant(ppn(4), 3), RequestError)
        self.assertIsNone(market.can_take_power_plant(ppn(4), 4))

    def test_only_the_current_market_can_be_taken(self) -> None:
        market = self.make()
        self.assertIsInstance(
            market.can_take_power_plant(ppn(7), 50), RequestError)
        self.assertIsInstance(
            market.can_take_power_plant(ppn(99), 50), RequestError)

    def test_taking_a_plant_draws_a_replacement(self) -> None:
        market = self.make(deck=[12, 13])
        taken = market.take_power_plant(ppn(5))
        self.assertEqual(taken, plant(5))
        self.assertEqual(numbers(market.current_market), [3, 4, 6, 7])
        self.assertEqual(numbers(market.future_market), [8, 9, 10, 12])
        self.assertTrue(market.is_first_power_plant_discounted)

    def test_taking_the_discounted_plant_removes_the_discount(self) -> None:
        market = self.make(deck=[12])
        market.take_power_plant(ppn(3))
        self.assertFalse(market.is_first_power_plant_discounted)
        self.assertEqual(numbers(market.current_market), [4, 5, 6, 7])
        self.assertIsInstance(
            market.can_take_power_plant(ppn(4), 3), RequestError)

    def test_lower_replacement_is_removed_with_the_discount(self) -> None:
        market = self.make(deck=[2, 12])
        market.take_power_plant(ppn(6))
        self.assertFalse(market.is_first_power_plant_discounted)
        self.assertEqual(numbers(market.current_market), [3, 4, 5, 7])
        self.assertEqual(numbers(market.future_market), [8, 9, 10, 12])

    def test_unbought_discounted_plant_is_replaced(self) -> None:
        market = self.make(deck=[12])
        market.remove_discounted_power_plant()
        self.assertFalse(market.is_first_power_plant_discounted)
        self.assertEqual(numbers(market.current_market), [4, 5, 6, 7])
        market.remove_discounted_power_plant()
        self.assertEqual(numbers(market.current_market), [4, 5, 6, 7])

    def test_prepare_next_turn_in_step_one(self) -> None:
        market = self.make(deck=[12, 13])
        market.take_power_plant(ppn(3))
        market.prepare_next_turn()
        self.assertEqual(numbers(market.current_market), [4, 5, 6, 7])
        self.assertEqual(numbers(market.future_market), [8, 9, 10, 13])
        self.assertTrue(market.is_first_power_plant_discounted)
        self.assertIsNone(market.can_take_power_plant(ppn(4), 1))
        self.assertFalse(market.is_step3_start())

    def test_highest_plant_returns_after_the_step3_card(self) -> None:
        market = self.make(deck=[12])
        market.take_power_plant(ppn(3))
        market.prepare_next_turn()
        self.assertTrue(market.is_step3_start())
        market.start_step3()
        self.assertEqual(numbers(market.current_market), [5, 6, 7, 8, 9, 10])
        market.prepare_next_turn()
        self.assertEqual(numbers(market.current_market), [6, 7, 8, 9, 10, 12])

    def test_step_two_removes_the_lowest_plant(self) -> None:
        market = self.make(deck=[12])
        market.start_step2()
        self.assertEqual(numbers(market.current_market), [4, 5, 6, 7])
        self.assertEqual(numbers(market.future_market), [8, 9, 10, 12])

    def test_step3_card_drawn_during_the_auction(self) -> None:
        market = self.make(below=[20, 21, 22])
        self.assertFalse(market.is_step3_start())
        market.take_power_plant(ppn(4))
        self.assertTrue(market.is_step3_start())
        self.assertEqual(numbers(market.current_market), [3, 5, 6, 7])
        market.start_step3()
        self.assertFalse(market.is_step3_start())
        self.assertEqual(numbers(market.current_market),
                         [5, 6, 7, 8, 9, 10])
        self.assertEqual(market.future_market, [])
        self.assertIsNone(market.can_take_power_plant(ppn(10), 10))

    def test_step3_card_drawn_during_bureaucracy(self) -> None:
        market = self.make(below=[20, 21])
        market.prepare_next_turn()
        self.assertTrue(market.is_step3_start())
        market.start_step3()
        self.assertEqual(numbers(market.current_market), [4, 5, 6, 7, 8, 9])
        market.prepare_next_turn()
        self.assertEqual(numbers(market.current_market),
                         [5, 6, 7, 8, 9, 10])

    def test_step3_replacements_come_from_the_shuffled_stack(self) -> None:
        market = self.make(below=[20, 21, 22])
        market.take_power_plant(ppn(4))
        market.start_step3()
        market.prepare_next_turn()
        self.assertEqual(numbers(market.current_market),
                         [6, 7, 8, 9, 10, 22])

    def test_exhausted_stack_in_step3_is_not_replaced(self) -> None:
        market = self.make()
        market.take_power_plant(ppn(4))
        market.start_step3()
        self.assertEqual(len(market.current_market), 6)
        market.prepare_next_turn()
        self.assertEqual(numbers(market.current_market), [6, 7, 8, 9, 10])
        self.assertTrue(market.is_first_power_plant_discounted)

    def test_discount_moves_when_step3_starts_in_bureaucracy(self) -> None:
        market = self.make()
        market.prepare_next_turn()
        self.assertTrue(market.is_step3_start())
        market.start_step3()
        self.assertIsNone(market.can_take_power_plant(ppn(4), 1))
        self.assertIsInstance(
            market.can_take_power_plant(ppn(5), 1), RequestError)

    def test_state(self) -> None:
        state: Any = json.loads(self.make().get_state())
        self.assertEqual(state, {
            "current_market": [3, 4, 5, 6], "future_market": [7, 8, 9, 10],
            "step3": False, "discounted": 3})


if __name__ == "__main__":
    unittest.main()
