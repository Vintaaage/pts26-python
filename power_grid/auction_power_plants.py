import json
from dataclasses import dataclass
from typing import Mapping, Sequence
from power_grid.interfaces import (
    InterfaceAuctionPowerPlantsPowerPlantMarket,
    InterfaceAuctionPowerPlantsPlayerBoard)
from power_grid.simple_types import (
    PhaseStatus, PlayerColor, PowerPlant, PowerPlantNumber, RequestError,
    Resource)


@dataclass
class _Bidding:
    ppn: PowerPlantNumber
    bid: int
    high_bidder: PlayerColor
    bidders: list[PlayerColor]
    turn: PlayerColor


@dataclass(frozen=True)
class _Discard:
    winner: PlayerColor
    plant: PowerPlant
    price: int


class AuctionPowerPlants:
    _market: InterfaceAuctionPowerPlantsPowerPlantMarket
    _boards: dict[PlayerColor, InterfaceAuctionPowerPlantsPlayerBoard]
    _is_first_round: bool
    _order: list[PlayerColor]
    _done: set[PlayerColor]
    _bidding: _Bidding | None
    _discard: _Discard | None

    def __init__(
            self, market: InterfaceAuctionPowerPlantsPowerPlantMarket,
            boards: Mapping[PlayerColor,
                            InterfaceAuctionPowerPlantsPlayerBoard],
            is_first_round: bool = True):
        self._market = market
        self._boards = dict(boards)
        self._is_first_round = is_first_round
        self._order = []
        self._done = set()
        self._bidding = None
        self._discard = None

    @property
    def is_first_round(self) -> bool:
        return self._is_first_round

    def start_phase(self, player_order: Sequence[PlayerColor]) -> None:
        assert len(set(player_order)) == len(player_order)
        assert set(player_order) == set(self._boards)
        self._order = list(player_order)
        self._done = set()
        self._bidding = None
        self._discard = None

    def select_power_plant_to_bid(
            self, player: PlayerColor, ppn: PowerPlantNumber,
            first_bid: int) -> PhaseStatus | RequestError:
        error = self._check_selecting(player)
        if error is not None:
            return error
        error = self._market.can_take_power_plant(ppn, first_bid)
        if error is not None:
            return error
        if not self._boards[player].has_enough_money(first_bid):
            return RequestError("Not enough money for the first bid")
        active = [x for x in self._order if x not in self._done]
        start = active.index(player)
        bidders = active[start:] + active[:start]
        # With a single participant nobody can outbid him.
        turn = bidders[1] if len(bidders) > 1 else player
        self._bidding = _Bidding(ppn, first_bid, player, bidders, turn)
        if len(bidders) == 1:
            return self._win()
        return PhaseStatus.PHASE_CONTINUES

    def do_not_want_power_plant(
            self, player: PlayerColor) -> PhaseStatus | RequestError:
        error = self._check_selecting(player)
        if error is not None:
            return error
        if self._is_first_round:
            return RequestError("In the first round every player must buy a power plant")
        self._done.add(player)
        return self._next()

    def bid_for_current_power_plant(
            self, player: PlayerColor, bid: int) -> PhaseStatus | RequestError:
        bidding = self._bidding
        if bidding is None or player != bidding.turn:
            return RequestError("It is not your turn to bid")
        if bid <= bidding.bid:
            return RequestError(f"The bid must be higher than {bidding.bid}")
        if not self._boards[player].has_enough_money(bid):
            return RequestError("Not enough money for this bid")
        bidding.bid = bid
        bidding.high_bidder = player
        bidding.turn = self._after(bidding, player)
        return PhaseStatus.PHASE_CONTINUES

    def do_not_bid_for_current_power_plant(
            self, player: PlayerColor) -> PhaseStatus | RequestError:
        bidding = self._bidding
        if bidding is None or player != bidding.turn:
            return RequestError("It is not your turn to bid")
        following = self._after(bidding, player)
        bidding.bidders.remove(player)
        if len(bidding.bidders) == 1:
            return self._win()
        bidding.turn = following
        return PhaseStatus.PHASE_CONTINUES

    def remove_power_plant(
            self, player: PlayerColor, ppn: PowerPlantNumber,
            resources: Sequence[Resource]) -> PhaseStatus | RequestError:
        discard = self._discard
        if discard is None or player != discard.winner:
            return RequestError("You do not have to remove a power plant")
        board = self._boards[player]
        error = board.remove_power_plant(ppn, resources)
        if error is not None:
            return error
        received = board.receive_power_plant(discard.plant, discard.price)
        assert received
        self._discard = None
        return self._next()

    def get_state(self) -> str:
        bidding = self._bidding
        discard = self._discard
        chooser = self._chooser()
        return json.dumps({
            "phase": "auction_power_plants",
            "first_round": self._is_first_round,
            "selecting": chooser.name.lower() if chooser else None,
            "bidding": None if bidding is None else {
                "power_plant": bidding.ppn.number,
                "bid": bidding.bid,
                "high_bidder": bidding.high_bidder.name.lower(),
                "turn": bidding.turn.name.lower(),
            },
            "must_remove_power_plant": (
                discard.winner.name.lower() if discard else None),
        })

    def _chooser(self) -> PlayerColor | None:
        if self._bidding is not None or self._discard is not None:
            return None
        for player in self._order:
            if player not in self._done:
                return player
        return None

    def _check_selecting(self, player: PlayerColor) -> RequestError | None:
        if player != self._chooser():
            return RequestError("It is not your turn to select")
        return None

    @staticmethod
    def _after(bidding: _Bidding, player: PlayerColor) -> PlayerColor:
        bidders = bidding.bidders
        return bidders[(bidders.index(player) + 1) % len(bidders)]

    def _win(self) -> PhaseStatus:
        bidding = self._bidding
        assert bidding is not None
        self._bidding = None
        winner = bidding.high_bidder
        plant = self._market.take_power_plant(bidding.ppn)
        self._done.add(winner)
        if self._boards[winner].receive_power_plant(plant, bidding.bid):
            return self._next()
        self._discard = _Discard(winner, plant, bidding.bid)
        return PhaseStatus.PHASE_CONTINUES

    def _next(self) -> PhaseStatus:
        if len(self._done) < len(self._order):
            return PhaseStatus.PHASE_CONTINUES
        self._market.remove_discounted_power_plant()
        self._is_first_round = False
        self._order = []
        return PhaseStatus.PHASE_ENDS
