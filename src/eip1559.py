"""
EIP-1559 base fee calculator with post-Fusaka parameters.
"""

# Post-Fusaka parameters
TARGET_GAS = 30_000_000      # 30M gas target (50% of max)
MAX_BLOCK_GAS = 60_000_000   # 60M gas max

# Wei conversions
GWEI = 1_000_000_000


def next_base_fee(current_base_fee: int, gas_used: int) -> int:
    """
    Calculate the next block's base fee using EIP-1559 formula.

    Args:
        current_base_fee: Current base fee in wei
        gas_used: Gas used in the current block

    Returns:
        Next block's base fee in wei
    """
    if gas_used == TARGET_GAS:
        return current_base_fee
    elif gas_used > TARGET_GAS:
        # Block used more than target - increase fee
        delta = current_base_fee * (gas_used - TARGET_GAS) // TARGET_GAS // 8
        return current_base_fee + max(delta, 1)
    else:
        # Block used less than target - decrease fee
        delta = current_base_fee * (TARGET_GAS - gas_used) // TARGET_GAS // 8
        return current_base_fee - delta


def wei_to_gwei(wei: int) -> float:
    """Convert wei to gwei."""
    return wei / GWEI


def gwei_to_wei(gwei: float) -> int:
    """Convert gwei to wei."""
    return int(gwei * GWEI)
