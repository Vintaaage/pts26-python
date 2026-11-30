import json
from typing import Any, Mapping, Sequence
from power_grid.auction_power_plants import AuctionPowerPlants
from power_grid.building_houses import BuildingHouses
from power_grid.bureaucracy import Bureaucracy
from power_grid.buying_resources import BuyingResources
from power_grid.check_and_bump_step import CheckAndBumpStep
from power_grid.determine_player_order import DeterminePlayerOrder
from power_grid.player_board_facade import PlayerBoardFacade
from power_grid.simple_types import (
    GamePhase, PhaseStatus, PlayerColor, PowerPlantNumber, RequestError,
    Resource)


class GameController:  # pylint: disable=too-many-instance-attributes
    _order: list[PlayerColor]
    _phase: GamePhase
    _is_first_turn: bool
    _result: list[PlayerColor] | None
    _boards: dict[PlayerColor, PlayerBoardFacade]
    _auction: AuctionPowerPlants
    _buying: BuyingResources
    _building: BuildingHouses
    _bureaucracy: Bureaucracy
    _step: CheckAndBumpStep
    _order_determiner: DeterminePlayerOrder

    def __init__(  # pylint: disable=too-many-arguments,too-many-positional-arguments
            self, player_order: Sequence[PlayerColor],
            boards: Mapping[PlayerColor, PlayerBoardFacade],
            auction: AuctionPowerPlants, buying: BuyingResources,
            building: BuildingHouses, bureaucracy: Bureaucracy,
            step: CheckAndBumpStep, order_determiner: DeterminePlayerOrder):
        self._order = list(player_order)
        self._boards = dict(boards)
        self._auction = auction
        self._buying = buying
        self._building = building
        self._bureaucracy = bureaucracy
        self._step = step
        self._order_determiner = order_determiner
        self._is_first_turn = True
        self._result = None
        self._phase = GamePhase.AUCTION_POWER_PLANTS
        self._auction.start_phase(self._order)

    @property
    def game_phase(self) -> GamePhase:
        return self._phase

    @property
    def is_first_turn(self) -> bool:
        return self._is_first_turn

    def select_power_plant_to_bid(
            self, player: PlayerColor, ppn: PowerPlantNumber,
            first_bid: int) -> RequestError | None:
        error = self._check_phase(GamePhase.AUCTION_POWER_PLANTS)
        if error is not None:
            return error
        return self._auction_done(
            self._auction.select_power_plant_to_bid(player, ppn, first_bid))

    def do_not_want_power_plant(
            self, player: PlayerColor) -> RequestError | None:
        error = self._check_phase(GamePhase.AUCTION_POWER_PLANTS)
        if error is not None:
            return error
        return self._auction_done(self._auction.do_not_want_power_plant(player))

    def bid_for_current_power_plant(
            self, player: PlayerColor, bid: int) -> RequestError | None:
        error = self._check_phase(GamePhase.AUCTION_POWER_PLANTS)
        if error is not None:
            return error
        return self._auction_done(
            self._auction.bid_for_current_power_plant(player, bid))

    def do_not_bid_for_current_power_plant(
            self, player: PlayerColor) -> RequestError | None:
        error = self._check_phase(GamePhase.AUCTION_POWER_PLANTS)
        if error is not None:
            return error
        return self._auction_done(
            self._auction.do_not_bid_for_current_power_plant(player))

    def remove_power_plant(
            self, player: PlayerColor, ppn: PowerPlantNumber,
            resources: Sequence[Resource]) -> RequestError | None:
        error = self._check_phase(GamePhase.AUCTION_POWER_PLANTS)
        if error is not None:
            return error
        return self._auction_done(
            self._auction.remove_power_plant(player, ppn, resources))

    def buy_resources(self, player: PlayerColor,
                      resources: Sequence[Resource]) -> RequestError | None:
        error = self._check_phase(GamePhase.BUY_RESOURCES)
        if error is not None:
            return error
        result = self._buying.buy_resources(player, resources)
        if isinstance(result, RequestError):
            return result
        if result == PhaseStatus.PHASE_ENDS:
            self._phase = GamePhase.BUY_HOUSES
            self._building.start_phase(self._order)
        return None

    def buy_houses(self, player: PlayerColor,
                   town_names: Sequence[str]) -> RequestError | None:
        error = self._check_phase(GamePhase.BUY_HOUSES)
        if error is not None:
            return error
        result = self._building.buy_houses(player, town_names)
        if isinstance(result, RequestError):
            return result
        if result == PhaseStatus.GAME_ENDS:
            self._result = self._order_determiner.game_result()
            self._phase = GamePhase.GAME_END
        elif result == PhaseStatus.PHASE_ENDS:
            self._step.check_and_bump_to_step2()
            self._phase = GamePhase.BUREAUCRACY
            self._bureaucracy.start_phase(self._order)
        return None

    def use_power_plants(
            self, player: PlayerColor, ppns: Sequence[PowerPlantNumber],
            resources_to_burn: Sequence[Resource]) -> RequestError | None:
        error = self._check_phase(GamePhase.BUREAUCRACY)
        if error is not None:
            return error
        result = self._bureaucracy.use_power_plants(
            player, ppns, resources_to_burn)
        if isinstance(result, RequestError):
            return result
        if result == PhaseStatus.PHASE_ENDS:
            self._step.check_and_bump_to_step3()
            self._is_first_turn = False
            self._order = self._order_determiner.reorder()
            self._phase = GamePhase.AUCTION_POWER_PLANTS
            self._auction.start_phase(self._order)
        return None

    def get_state(self) -> str:
        phase_states: dict[GamePhase, str] = {
            GamePhase.AUCTION_POWER_PLANTS: self._auction.get_state(),
            GamePhase.BUY_RESOURCES: self._buying.get_state(),
            GamePhase.BUY_HOUSES: self._building.get_state(),
            GamePhase.BUREAUCRACY: self._bureaucracy.get_state(),
        }
        phase_state: Any = (json.loads(phase_states[self._phase])
                            if self._phase in phase_states else None)
        players: dict[str, Any] = {
            color.name.lower(): json.loads(board.state())
            for color, board in self._boards.items()}
        return json.dumps({
            "phase": self._phase.name.lower(),
            "step": self._step.get_step(),
            "order": [x.name.lower() for x in self._order],
            "phase_state": phase_state,
            "players": players,
            "result": (None if self._result is None
                       else [x.name.lower() for x in self._result]),
        })

    def _check_phase(self, expected: GamePhase) -> RequestError | None:
        if self._phase != expected:
            return RequestError(
                f"This action is not possible in the phase "
                f"{self._phase.name.lower()}")
        return None

    def _auction_done(
            self, result: PhaseStatus | RequestError) -> RequestError | None:
        if isinstance(result, RequestError):
            return result
        if result == PhaseStatus.PHASE_ENDS:
            if self._is_first_turn:
                self._order = self._order_determiner.reorder()
            self._step.check_and_bump_to_step3()
            self._phase = GamePhase.BUY_RESOURCES
            self._buying.start_phase(self._order)
        return None
