import json
import unittest
from typing import Any

from power_grid.resource_pool import ResourcePool
from power_grid.simple_types import Resource

COAL = Resource.COAL
OIL = Resource.OIL
GARBAGE = Resource.GARBAGE
URANIUM = Resource.URANIUM


class TestResourcePool(unittest.TestCase):
    def setUp(self) -> None:
        self.pool = ResourcePool([COAL, COAL, OIL, URANIUM],
                                 storage_resource=COAL)

    def check(self, coal: int, oil: int, garbage: int, uranium: int) -> None:
        state: Any = json.loads(self.pool.to_string())
        self.assertEqual(state["coal"], coal)
        self.assertEqual(state["oil"], oil)
        self.assertEqual(state["garbage"], garbage)
        self.assertEqual(state["uranium"], uranium)

    def test_initial_state(self) -> None:
        self.check(2, 1, 0, 1)

    def test_empty_pool(self) -> None:
        empty = ResourcePool()
        state: Any = json.loads(empty.to_string())
        self.assertEqual(sum(state.values()), 0)

    def test_take_resources_enough(self) -> None:
        taken = self.pool.take_resources([COAL, OIL])
        self.assertEqual(taken, [COAL, OIL])
        self.check(1, 0, 0, 1)

    def test_take_resources_returns_only_available(self) -> None:
        taken = self.pool.take_resources([COAL, COAL, COAL, GARBAGE])
        self.assertEqual(taken, [COAL, COAL])
        self.check(0, 1, 0, 1)

    def test_can_take_from_storage_space(self) -> None:
        self.assertTrue(
            self.pool.can_take_resources_from_storage_space([COAL, COAL]))
        self.assertTrue(self.pool.can_take_resources_from_storage_space([]))
        self.assertFalse(self.pool.can_take_resources_from_storage_space(
            [COAL, COAL, COAL]))

    def test_only_the_storage_resource_can_be_taken_from_storage(self) -> None:
        self.assertFalse(self.pool.can_take_resources_from_storage_space([OIL]))
        self.assertFalse(self.pool.can_take_resources_from_storage_space(
            [COAL, URANIUM]))

    def test_no_storage_space_by_default(self) -> None:
        pool = ResourcePool([COAL])
        self.assertFalse(pool.can_take_resources_from_storage_space([COAL]))
        self.assertTrue(pool.can_take_resources_from_storage_space([]))

    def test_get_from_storage_space(self) -> None:
        self.pool.get_from_storage_space([COAL])
        self.check(1, 1, 0, 1)

    def test_get_from_storage_space_fails_when_missing(self) -> None:
        with self.assertRaises(AssertionError):
            self.pool.get_from_storage_space([OIL])
        self.check(2, 1, 0, 1)

    def test_put_resources(self) -> None:
        self.pool.put_resources([GARBAGE, COAL])
        self.check(3, 1, 1, 1)


if __name__ == "__main__":
    unittest.main()
