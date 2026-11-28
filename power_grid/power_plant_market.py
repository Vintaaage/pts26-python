import json
from typing import Callable, Sequence
from power_grid.interfaces import (
    InterfaceStepListener, InterfaceCheckAndBumpStepPowerPlantMarket,
    InterfaceBureaucracyPowerPlantMarket,
    InterfaceAuctionPowerPlantsPowerPlantMarket)
from power_grid.simple_types import PowerPlant, PowerPlantNumber, RequestError

Shuffle = Callable[[Sequence[PowerPlant]], list[PowerPlant]]


class PowerPlantMarket(InterfaceStepListener,
                       InterfaceCheckAndBumpStepPowerPlantMarket,
                       InterfaceBureaucracyPowerPlantMarket,
                       InterfaceAuctionPowerPlantsPowerPlantMarket):
    CURRENT_MARKET_SIZE = 4
    MARKET_SIZE = 8

    _market: list[PowerPlant]
    _deck: list[PowerPlant]
    _below_step3: list[PowerPlant]
    _shuffle: Shuffle
    _discounted: PowerPlantNumber | None
    _step3_drawn: bool
    _step3: bool

    def __init__(self, market: Sequence[PowerPlant],
                 deck: Sequence[PowerPlant], shuffle: Shuffle,
                 below_step3: Sequence[PowerPlant] = ()):
        assert len(market) <= PowerPlantMarket.MARKET_SIZE
        self._market = sorted(market, key=PowerPlantMarket._order)
        self._deck = list(deck)
        self._below_step3 = list(below_step3)
        self._shuffle = shuffle
        self._step3_drawn = False
        self._step3 = False
        self._discounted = None
        self._place_discount()

    @staticmethod
    def _order(power_plant: PowerPlant) -> int:
        return power_plant.number.number

    @property
    def current_market(self) -> list[PowerPlant]:
        if self._step3:
            return list(self._market)
        return self._market[:PowerPlantMarket.CURRENT_MARKET_SIZE]

    @property
    def future_market(self) -> list[PowerPlant]:
        if self._step3:
            return []
        return self._market[PowerPlantMarket.CURRENT_MARKET_SIZE:]

    @property
    def is_first_power_plant_discounted(self) -> bool:
        return self._discounted is not None

    def can_take_power_plant(self, ppn: PowerPlantNumber,
                             price: int) -> RequestError | None:
        if ppn not in [x.number for x in self.current_market]:
            return RequestError(
                f"Power plant {ppn.number} is not in the current market")
        minimum = 1 if ppn == self._discounted else ppn.number
        if price < minimum:
            return RequestError(f"The minimum bid is {minimum}")
        return None

    def take_power_plant(self, ppn: PowerPlantNumber) -> PowerPlant:
        assert ppn in [x.number for x in self.current_market]
        taken = next(x for x in self._market if x.number == ppn)
        self._market.remove(taken)
        if self._discounted == ppn:
            self._discounted = None
        self._draw_replacement()
        return taken

    def remove_discounted_power_plant(self) -> None:
        if self._discounted is None:
            return
        discounted = next(
            x for x in self._market if x.number == self._discounted)
        self._discounted = None
        self._market.remove(discounted)
        self._draw_replacement()

    def prepare_next_turn(self) -> None:
        if self._step3:
            self._remove_lowest()
        elif len(self._market) > PowerPlantMarket.CURRENT_MARKET_SIZE:
            highest = self._market.pop()
            self._below_step3.append(highest)
            self._draw_replacement()
        self._place_discount()

    def is_step3_start(self) -> bool:
        return self._step3_drawn and not self._step3

    def start_step2(self) -> None:
        self._remove_lowest()

    def start_step3(self) -> None:
        assert self.is_step3_start()
        self._step3 = True
        if self._market:
            self._market.pop(0)
        if self._discounted is not None:
            self._place_discount()

    def get_state(self) -> str:
        return json.dumps({
            "current_market": [x.number.number for x in self.current_market],
            "future_market": [x.number.number for x in self.future_market],
            "step3": self._step3,
            "discounted": (self._discounted.number if self._discounted is not None else None),
        })

    def _place_discount(self) -> None:
        current = self.current_market
        self._discounted = current[0].number if current else None

    def _remove_lowest(self) -> None:
        if self._market:
            self._market.pop(0)
            self._draw_replacement()

    def _draw(self) -> PowerPlant | None:
        if self._deck:
            return self._deck.pop(0)
        if not self._step3_drawn:
            self._step3_drawn = True
            self._deck = self._shuffle(self._below_step3)
            self._below_step3 = []
        return None

    def _draw_replacement(self) -> None:
        while True:
            drawn = self._draw()
            if drawn is None:
                return
            if (self._discounted is not None and
                    drawn.number.number < self._discounted.number):
                self._discounted = None
                continue
            self._market.append(drawn)
            self._market.sort(key=PowerPlantMarket._order)
            return
