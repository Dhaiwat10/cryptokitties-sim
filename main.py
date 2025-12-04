#!/usr/bin/env python3
"""
CryptoKitties EIP-1559 Simulation

Replays the December 2017 CryptoKitties congestion event against
Ethereum's EIP-1559 fee market with post-Fusaka parameters.

Usage:
    python main.py --api-key YOUR_ALCHEMY_KEY
    python main.py  # Uses ALCHEMY_API_KEY env var
    python main.py --fetch  # Force re-fetch data
    python main.py --skip-kitties  # Skip CryptoKitties tx fetching (faster)
"""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.data_fetcher import AlchemyFetcher, load_cached_data
from src.simulator import run_simulation
from src.visualize import generate_all_plots


def main():
    parser = argparse.ArgumentParser(
        description="Simulate EIP-1559 during CryptoKitties congestion"
    )
    parser.add_argument(
        "--api-key",
        help="Alchemy API key (or set ALCHEMY_API_KEY env var)"
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Force re-fetch data from API (ignore cache)"
    )
    parser.add_argument(
        "--skip-kitties",
        action="store_true",
        help="Skip fetching CryptoKitties transaction data"
    )
    parser.add_argument(
        "--initial-fee",
        type=float,
        default=1.0,
        help="Initial base fee in gwei (default: 1.0)"
    )
    args = parser.parse_args()

    # Load environment variables
    load_dotenv()

    # Get API key
    api_key = args.api_key or os.environ.get("ALCHEMY_API_KEY")

    # Set up paths
    project_dir = Path(__file__).parent
    data_dir = project_dir / "data"
    output_dir = project_dir / "output"

    # Try to load cached data first
    blocks, kitties_gas = load_cached_data(data_dir)

    # Determine what needs fetching
    need_blocks = blocks is None or args.fetch
    need_kitties = (kitties_gas is None or args.fetch) and not args.skip_kitties

    if need_blocks or need_kitties:
        if not api_key:
            if need_blocks:
                print("Error: No API key provided and no cached block data available.")
            else:
                print("Error: No API key provided and CryptoKitties data is missing.")
            print("Please provide an Alchemy API key via --api-key or ALCHEMY_API_KEY env var")
            print("Get a free key at: https://www.alchemy.com/pricing")
            sys.exit(1)

        fetcher = AlchemyFetcher(api_key, data_dir)

        if need_blocks:
            blocks = fetcher.fetch_blocks(force_refresh=args.fetch)

        if need_kitties:
            kitties_gas = fetcher.fetch_cryptokitties_gas(blocks, force_refresh=args.fetch)
        elif args.skip_kitties:
            kitties_gas = {}

    if not blocks:
        print("Error: No block data available")
        sys.exit(1)

    print(f"\nLoaded {len(blocks):,} blocks")
    if kitties_gas:
        print(f"CryptoKitties data for {len(kitties_gas):,} blocks")

    # Run simulation
    print("\nRunning EIP-1559 simulation...")
    results, stats = run_simulation(
        blocks,
        cryptokitties_gas=kitties_gas,
        initial_base_fee_gwei=args.initial_fee
    )

    # Generate outputs
    generate_all_plots(results, stats, output_dir)

    print(f"\nPlots saved to: {output_dir}")
    print("Done!")


if __name__ == "__main__":
    main()
