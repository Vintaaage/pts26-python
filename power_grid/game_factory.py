from dataclasses import dataclass
from typing import Sequence
from power_grid.auction_power_plants import AuctionPowerPlants
from power_grid.building_houses import BuildingHouses
from power_grid.bureaucracy import Bureaucracy
from power_grid.buying_resources import BuyingResources
from power_grid.check_and_bump_step import CheckAndBumpStep
from power_grid.connections import Connections
from power_grid.determine_player_order import DeterminePlayerOrder
from power_grid.game_controller import GameController
from power_grid.player_board_facade import PlayerBoardFacade
from power_grid.power_plant_market import PowerPlantMarket
from power_grid.resource_market import ResourceMarket
from power_grid.resource_pool import ResourcePool
from power_grid.simple_types import PlayerColor
from power_grid.towns import Towns


@dataclass(frozen=True)
class GameSetup:  # pylint: disable=too-many-instance-attributes
    player_order: Sequence[PlayerColor]
    connections: Connections
    town_names: Sequence[str]
    power_plant_market: PowerPlantMarket
    resource_market: ResourceMarket
    resource_pool: ResourcePool
    houses_for_step2: int
    houses_to_end_game: int


def create_game(setup: GameSetup) -> GameController:
    boards = {x: PlayerBoardFacade(x) for x in setup.player_order}
    towns = Towns(setup.connections, setup.town_names)
    plants = setup.power_plant_market
    step = CheckAndBumpStep(towns, plants, setup.houses_for_step2,
                            [setup.resource_market, towns, plants])
    return GameController(
        setup.player_order, boards,
        AuctionPowerPlants(plants, boards),
        BuyingResources(setup.resource_market, boards),
        BuildingHouses(towns, boards, setup.houses_to_end_game),
        Bureaucracy(boards, towns, setup.resource_pool,
                    setup.resource_market, plants),
        step, DeterminePlayerOrder(setup.player_order, towns, boards))
