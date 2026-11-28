import json
import unittest
from typing import Any, Sequence

from power_grid.auction_power_plants import AuctionPowerPlants
from power_grid.interfaces import (
    InterfaceAuctionPowerPlantsPowerPlantMarket,
    InterfaceAuctionPowerPlantsPlayerBoard)
from power_grid.simple_types import (
    PhaseStatus, PlayerColor, PowerPlant, PowerPlantNumber, RequestError,
    Resource)

A = PlayerColor.RED
B = PlayerColor.BLUE
C = PlayerColor.GREEN
CONTINUES = PhaseStatus.PHASE_CONTINUES
ENDS = PhaseStatus.PHASE_ENDS


def num(number: int) -> PowerPlantNumber:
    return PowerPlantNumber(number)


def plant(number: int) -> PowerPlant:
    return PowerPlant(num(number), (), 0, 1)


class MarketFake(InterfaceAuctionPowerPlantsPowerPlantMarket):
    error: RequestError | None
    taken: list[PowerPlantNumber]
    discounted_removed: int

    def __init__(self) -> None:
        self.error = None
        self.taken = []
        self.discounted_removed = 0

    def can_take_power_plant(self, ppn: PowerPlantNumber,
                             price: int) -> RequestError | None:
        return self.error

    def take_power_plant(self, ppn: PowerPlantNumber) -> PowerPlant:
        self.taken.append(ppn)
        return PowerPlant(ppn, (), 0, 1)

    def remove_discounted_power_plant(self) -> None:
        self.discounted_removed += 1


class BoardFake(InterfaceAuctionPowerPlantsPlayerBoard):
    money: int
    at_limit: bool
    remove_error: RequestError | None
    received: list[tuple[PowerPlant, int]]
    removed: list[tuple[PowerPlantNumber, Sequence[Resource]]]

    def __init__(self) -> None:
        self.money = 100
        self.at_limit = False
        self.remove_error = None
        self.received = []
        self.removed = []

    def has_enough_money(self, amount: int) -> bool:
        return self.money >= amount

    def receive_power_plant(self, power_plant: PowerPlant,
                            price: int) -> bool:
        if self.at_limit:
            return False
        self.received.append((power_plant, price))
        return True

    def remove_power_plant(
            self, ppn: PowerPlantNumber,
            removed_resources: Sequence[Resource]) -> RequestError | None:
        if self.remove_error is not None:
            return self.remove_error
        self.removed.append((ppn, removed_resources))
        self.at_limit = False
        return None


class TestAuctionPowerPlants(unittest.TestCase):
    def setUp(self) -> None:
        self.market = MarketFake()
        self.boards = {A: BoardFake(), B: BoardFake(), C: BoardFake()}
        self.auction = AuctionPowerPlants(self.market, self.boards)
        self.auction.start_phase([A, B, C])

    def test_only_the_first_player_selects(self) -> None:
        self.assertIsInstance(
            self.auction.select_power_plant_to_bid(B, num(5), 5),
            RequestError)
        self.assertEqual(
            self.auction.select_power_plant_to_bid(A, num(5), 5), CONTINUES)

    def test_selection_errors_change_nothing(self) -> None:
        self.market.error = RequestError("Not in the market")
        self.assertIsInstance(
            self.auction.select_power_plant_to_bid(A, num(5), 5),
            RequestError)
        self.market.error = None
        self.boards[A].money = 4
        self.assertIsInstance(
            self.auction.select_power_plant_to_bid(A, num(5), 5),
            RequestError)
        self.boards[A].money = 100
        self.assertEqual(
            self.auction.select_power_plant_to_bid(A, num(5), 5), CONTINUES)

    def test_winner_when_everybody_else_passes(self) -> None:
        self.auction.select_power_plant_to_bid(A, num(5), 7)
        self.assertEqual(
            self.auction.do_not_bid_for_current_power_plant(B), CONTINUES)
        self.assertEqual(
            self.auction.do_not_bid_for_current_power_plant(C), CONTINUES)
        self.assertEqual(self.market.taken, [num(5)])
        self.assertEqual(self.boards[A].received, [(plant(5), 7)])
        # the winner is done, the next player selects
        self.assertEqual(
            self.auction.select_power_plant_to_bid(B, num(6), 6), CONTINUES)

    def test_bidding_goes_around_until_only_one_is_left(self) -> None:
        self.auction.select_power_plant_to_bid(A, num(5), 5)
        self.assertEqual(self.auction.bid_for_current_power_plant(B, 12),
                         CONTINUES)
        self.auction.do_not_bid_for_current_power_plant(C)
        # A was outbid and is asked again, B (high bidder) is not
        self.assertEqual(self.auction.bid_for_current_power_plant(A, 14),
                         CONTINUES)
        self.auction.do_not_bid_for_current_power_plant(B)
        self.assertEqual(self.boards[A].received, [(plant(5), 14)])
        self.assertEqual(self.boards[B].received, [])

    def test_bidding_rules(self) -> None:
        self.auction.select_power_plant_to_bid(A, num(5), 10)
        self.assertIsInstance(
            self.auction.bid_for_current_power_plant(C, 20), RequestError)
        self.assertIsInstance(
            self.auction.bid_for_current_power_plant(B, 10), RequestError)
        self.boards[B].money = 11
        self.assertIsInstance(
            self.auction.bid_for_current_power_plant(B, 12), RequestError)
        self.assertEqual(self.auction.bid_for_current_power_plant(B, 11),
                         CONTINUES)

    def test_no_bidding_without_an_auction(self) -> None:
        self.assertIsInstance(
            self.auction.bid_for_current_power_plant(A, 5), RequestError)
        self.assertIsInstance(
            self.auction.do_not_bid_for_current_power_plant(A), RequestError)

    def test_players_who_passed_bidding_may_select_later(self) -> None:
        self.auction.select_power_plant_to_bid(A, num(5), 5)
        self.auction.do_not_bid_for_current_power_plant(B)
        self.auction.do_not_bid_for_current_power_plant(C)
        self.assertEqual(
            self.auction.select_power_plant_to_bid(B, num(6), 6), CONTINUES)

    def test_players_who_bought_do_not_bid_again(self) -> None:
        self.auction.select_power_plant_to_bid(A, num(5), 5)
        self.auction.do_not_bid_for_current_power_plant(B)
        self.auction.do_not_bid_for_current_power_plant(C)
        self.auction.select_power_plant_to_bid(B, num(6), 6)
        # A is done, so after B the turn is C's and then B wins
        self.assertIsInstance(
            self.auction.bid_for_current_power_plant(A, 9), RequestError)
        self.auction.do_not_bid_for_current_power_plant(C)
        self.assertEqual(self.boards[B].received, [(plant(6), 6)])

    def test_last_player_wins_without_competition(self) -> None:
        later = AuctionPowerPlants(self.market, self.boards, False)
        later.start_phase([A, B, C])
        later.do_not_want_power_plant(A)
        later.do_not_want_power_plant(B)
        self.assertEqual(later.select_power_plant_to_bid(C, num(5), 5), ENDS)
        self.assertEqual(self.boards[C].received, [(plant(5), 5)])

    def test_first_round_everybody_must_buy(self) -> None:
        self.assertTrue(self.auction.is_first_round)
        self.assertIsInstance(
            self.auction.do_not_want_power_plant(A), RequestError)

    def test_not_wanting_a_power_plant(self) -> None:
        later = AuctionPowerPlants(self.market, self.boards, False)
        later.start_phase([A, B, C])
        self.assertIsInstance(later.do_not_want_power_plant(B), RequestError)
        self.assertEqual(later.do_not_want_power_plant(A), CONTINUES)
        self.assertEqual(later.do_not_want_power_plant(B), CONTINUES)
        self.assertEqual(later.do_not_want_power_plant(C), ENDS)
        self.assertEqual(self.market.discounted_removed, 1)

    def test_phase_ends_when_everybody_bought(self) -> None:
        for player, number in ((A, 5), (B, 6)):
            self.auction.select_power_plant_to_bid(player, num(number), number)
            self.auction.do_not_bid_for_current_power_plant(
                B if player == A else C)
            if player == A:
                self.auction.do_not_bid_for_current_power_plant(C)
        self.assertEqual(
            self.auction.select_power_plant_to_bid(C, num(7), 7), ENDS)
        self.assertEqual(self.market.discounted_removed, 1)
        self.assertFalse(self.auction.is_first_round)
        self.assertIsInstance(
            self.auction.select_power_plant_to_bid(A, num(8), 8),
            RequestError)

    def test_winner_with_too_many_power_plants_has_to_remove_one(self) -> None:
        self.boards[A].at_limit = True
        self.auction.select_power_plant_to_bid(A, num(5), 9)
        self.auction.do_not_bid_for_current_power_plant(B)
        self.auction.do_not_bid_for_current_power_plant(C)
        self.assertEqual(self.boards[A].received, [])
        # nothing else is possible until the plant is removed
        self.assertIsInstance(
            self.auction.select_power_plant_to_bid(B, num(6), 6),
            RequestError)
        self.assertIsInstance(
            self.auction.remove_power_plant(B, num(3), []), RequestError)
        self.boards[A].remove_error = RequestError("Resources do not fit")
        self.assertIsInstance(
            self.auction.remove_power_plant(A, num(3), []), RequestError)
        self.boards[A].remove_error = None
        self.assertEqual(
            self.auction.remove_power_plant(A, num(3), [Resource.COAL]),
            CONTINUES)
        self.assertEqual(self.boards[A].removed, [(num(3), [Resource.COAL])])
        self.assertEqual(self.boards[A].received, [(plant(5), 9)])
        self.assertEqual(
            self.auction.select_power_plant_to_bid(B, num(6), 6), CONTINUES)

    def test_remove_power_plant_without_need(self) -> None:
        self.assertIsInstance(
            self.auction.remove_power_plant(A, num(3), []), RequestError)

    def test_not_active_before_start(self) -> None:
        auction = AuctionPowerPlants(self.market, self.boards)
        self.assertIsInstance(
            auction.select_power_plant_to_bid(A, num(5), 5), RequestError)
        self.assertIsInstance(auction.do_not_want_power_plant(A), RequestError)

    def test_state(self) -> None:
        self.auction.select_power_plant_to_bid(A, num(5), 7)
        state: Any = json.loads(self.auction.get_state())
        self.assertEqual(state["bidding"], {
            "power_plant": 5, "bid": 7, "high_bidder": "red", "turn": "blue"})
        self.assertIsNone(state["selecting"])


if __name__ == "__main__":
    unittest.main()
