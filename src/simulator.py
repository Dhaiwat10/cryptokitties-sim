"""
EIP-1559 simulation engine for historical Ethereum data.
"""

from dataclasses import dataclass
from typing import Optional

from .eip1559 import (
    TARGET_GAS, MAX_BLOCK_GAS, GWEI,
    next_base_fee, wei_to_gwei
)


# 2017 average block time was ~15 seconds, current is 12 seconds
HISTORICAL_BLOCK_TIME = 15  # seconds
CURRENT_BLOCK_TIME = 12  # seconds


@dataclass
class BlockResult:
    """Result for a single simulated block."""
    timestamp: int
    block_number: int
    original_gas_used: int
    normalized_gas_demand: int
    simulated_gas_used: int
    base_fee_wei: int
    base_fee_gwei: float
    at_capacity: bool
    cryptokitties_gas: int
    cryptokitties_pct: float


@dataclass
class SimulationStats:
    """Summary statistics for the simulation."""
    total_blocks: int
    peak_base_fee_gwei: float
    avg_base_fee_gwei: float
    min_base_fee_gwei: float
    blocks_at_capacity: int
    pct_at_capacity: float
    avg_gas_used: int
    avg_headroom: int
    avg_cryptokitties_pct: float
    peak_cryptokitties_pct: float


class Simulator:
    def __init__(self, initial_base_fee_gwei: float = 1.0):
        """
        Initialize the simulator.

        Args:
            initial_base_fee_gwei: Starting base fee in gwei (default 1 gwei)
        """
        self.initial_base_fee = int(initial_base_fee_gwei * GWEI)

    def normalize_gas_demand(self, blocks: list) -> list:
        """
        Normalize historical gas demand to current 12-second block times.

        The 2017 blocks had ~15 second block times on average.
        To simulate what would happen with 12-second blocks, we need to
        scale the gas demand: more blocks per unit time means less gas per block,
        OR we can think of it as the same total gas demand compressed into
        fewer (longer) time slots.

        For this simulation, we scale gas used by 15/12 = 1.25 to represent
        the higher per-block demand that would occur with faster blocks
        (same total demand, fewer blocks to spread it across).

        Args:
            blocks: List of block data dicts

        Returns:
            List of blocks with added 'normalized_gas_demand' field
        """
        scale_factor = HISTORICAL_BLOCK_TIME / CURRENT_BLOCK_TIME

        normalized = []
        for block in blocks:
            normalized_demand = int(block["gas_used"] * scale_factor)
            normalized.append({
                **block,
                "normalized_gas_demand": normalized_demand
            })

        return normalized

    def run(self, blocks: list,
            cryptokitties_gas: Optional[dict] = None) -> list[BlockResult]:
        """
        Run the EIP-1559 simulation on historical block data.

        Args:
            blocks: List of block data (should be normalized first)
            cryptokitties_gas: Optional dict mapping block_number -> CK gas used

        Returns:
            List of BlockResult objects
        """
        if cryptokitties_gas is None:
            cryptokitties_gas = {}

        results = []
        current_base_fee = self.initial_base_fee

        for block in blocks:
            block_num = block["number"]
            timestamp = block["timestamp"]
            original_gas = block["gas_used"]

            # Use normalized demand if available, otherwise original
            gas_demand = block.get("normalized_gas_demand", original_gas)

            # Cap at max block gas (EIP-1559 allows up to 2x target)
            simulated_gas = min(gas_demand, MAX_BLOCK_GAS)
            at_capacity = gas_demand >= MAX_BLOCK_GAS

            # CryptoKitties contribution
            ck_gas = cryptokitties_gas.get(block_num, 0)
            ck_pct = (ck_gas / original_gas * 100) if original_gas > 0 else 0

            results.append(BlockResult(
                timestamp=timestamp,
                block_number=block_num,
                original_gas_used=original_gas,
                normalized_gas_demand=gas_demand,
                simulated_gas_used=simulated_gas,
                base_fee_wei=current_base_fee,
                base_fee_gwei=wei_to_gwei(current_base_fee),
                at_capacity=at_capacity,
                cryptokitties_gas=ck_gas,
                cryptokitties_pct=ck_pct
            ))

            # Calculate next block's base fee
            current_base_fee = next_base_fee(current_base_fee, simulated_gas)

        return results

    def calculate_stats(self, results: list[BlockResult]) -> SimulationStats:
        """Calculate summary statistics from simulation results."""
        if not results:
            raise ValueError("No results to calculate stats from")

        base_fees = [r.base_fee_gwei for r in results]
        gas_used = [r.simulated_gas_used for r in results]
        ck_pcts = [r.cryptokitties_pct for r in results]
        at_capacity = sum(1 for r in results if r.at_capacity)

        return SimulationStats(
            total_blocks=len(results),
            peak_base_fee_gwei=max(base_fees),
            avg_base_fee_gwei=sum(base_fees) / len(base_fees),
            min_base_fee_gwei=min(base_fees),
            blocks_at_capacity=at_capacity,
            pct_at_capacity=at_capacity / len(results) * 100,
            avg_gas_used=int(sum(gas_used) / len(gas_used)),
            avg_headroom=MAX_BLOCK_GAS - int(sum(gas_used) / len(gas_used)),
            avg_cryptokitties_pct=sum(ck_pcts) / len(ck_pcts) if ck_pcts else 0,
            peak_cryptokitties_pct=max(ck_pcts) if ck_pcts else 0
        )


def run_simulation(blocks: list,
                   cryptokitties_gas: Optional[dict] = None,
                   initial_base_fee_gwei: float = 1.0) -> tuple[list[BlockResult], SimulationStats]:
    """
    Convenience function to run a full simulation.

    Args:
        blocks: Raw block data from data_fetcher
        cryptokitties_gas: Optional CryptoKitties gas usage by block
        initial_base_fee_gwei: Starting base fee

    Returns:
        Tuple of (results list, stats object)
    """
    sim = Simulator(initial_base_fee_gwei)
    normalized = sim.normalize_gas_demand(blocks)
    results = sim.run(normalized, cryptokitties_gas)
    stats = sim.calculate_stats(results)
    return results, stats
