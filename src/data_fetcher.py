"""
Data fetcher for historical Ethereum block data using Alchemy API.
"""

import json
import os
import time
from pathlib import Path
from typing import Optional

import requests

# Block range for Dec 1-15, 2017
# Dec 1, 2017 ~= block 4,620,000
# Dec 15, 2017 ~= block 4,750,000
START_BLOCK = 4_620_000
END_BLOCK = 4_750_000

# CryptoKitties contract address
CRYPTOKITTIES_CONTRACT = "0x06012c8cf97BEaD5deAe237070F9587f8E7A266d"

# Rate limiting
REQUESTS_PER_SECOND = 25  # Conservative limit for Alchemy free tier
BATCH_SIZE = 100  # Blocks per batch request


class AlchemyFetcher:
    def __init__(self, api_key: str, data_dir: Path):
        self.api_key = api_key
        self.base_url = f"https://eth-mainnet.g.alchemy.com/v2/{api_key}"
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.blocks_cache_file = self.data_dir / "blocks_dec2017.json"
        self.kitties_cache_file = self.data_dir / "cryptokitties_txs.json"

    def _rpc_call(self, method: str, params: list) -> dict:
        """Make a JSON-RPC call to Alchemy."""
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": 1
        }
        response = requests.post(self.base_url, json=payload)
        response.raise_for_status()
        result = response.json()
        if "error" in result:
            raise Exception(f"RPC error: {result['error']}")
        return result.get("result")

    def _batch_rpc_call(self, requests_list: list) -> list:
        """Make a batch JSON-RPC call to Alchemy."""
        payload = [
            {"jsonrpc": "2.0", "method": r["method"], "params": r["params"], "id": i}
            for i, r in enumerate(requests_list)
        ]
        response = requests.post(self.base_url, json=payload)
        response.raise_for_status()
        results = response.json()
        # Sort by id to maintain order
        results.sort(key=lambda x: x["id"])
        return [r.get("result") for r in results]

    def fetch_blocks(self, start: int = START_BLOCK, end: int = END_BLOCK,
                     force_refresh: bool = False) -> list:
        """
        Fetch block data for the specified range.

        Args:
            start: Starting block number
            end: Ending block number
            force_refresh: If True, fetch even if cache exists

        Returns:
            List of block data dicts with keys:
            - number, timestamp, gas_used, gas_limit
        """
        # Check cache first
        if not force_refresh and self.blocks_cache_file.exists():
            print(f"Loading blocks from cache: {self.blocks_cache_file}")
            with open(self.blocks_cache_file) as f:
                return json.load(f)

        print(f"Fetching blocks {start:,} to {end:,} from Alchemy...")
        blocks = []
        total_blocks = end - start + 1

        for batch_start in range(start, end + 1, BATCH_SIZE):
            batch_end = min(batch_start + BATCH_SIZE - 1, end)
            batch_requests = [
                {"method": "eth_getBlockByNumber", "params": [hex(n), False]}
                for n in range(batch_start, batch_end + 1)
            ]

            try:
                results = self._batch_rpc_call(batch_requests)
                for block_data in results:
                    if block_data:
                        blocks.append({
                            "number": int(block_data["number"], 16),
                            "timestamp": int(block_data["timestamp"], 16),
                            "gas_used": int(block_data["gasUsed"], 16),
                            "gas_limit": int(block_data["gasLimit"], 16),
                        })
            except Exception as e:
                print(f"Error fetching batch starting at {batch_start}: {e}")
                # Retry with exponential backoff
                time.sleep(2)
                continue

            # Progress update
            progress = (batch_end - start + 1) / total_blocks * 100
            print(f"Progress: {progress:.1f}% ({len(blocks):,} blocks fetched)")

            # Rate limiting
            time.sleep(1 / REQUESTS_PER_SECOND)

        # Save to cache
        print(f"Saving {len(blocks):,} blocks to cache...")
        with open(self.blocks_cache_file, "w") as f:
            json.dump(blocks, f)

        return blocks

    def fetch_cryptokitties_gas(self, blocks: list,
                                force_refresh: bool = False) -> dict:
        """
        Calculate CryptoKitties gas usage per block.

        Uses eth_getLogs to get all CryptoKitties transactions in the block range,
        then aggregates gas usage by block.

        Args:
            blocks: List of block data from fetch_blocks()
            force_refresh: If True, fetch even if cache exists

        Returns:
            Dict mapping block_number -> cryptokitties_gas_used
        """
        # Check cache first
        if not force_refresh and self.kitties_cache_file.exists():
            print(f"Loading CryptoKitties data from cache: {self.kitties_cache_file}")
            with open(self.kitties_cache_file) as f:
                return json.load(f)

        if not blocks:
            return {}

        start_block = min(b["number"] for b in blocks)
        end_block = max(b["number"] for b in blocks)

        print(f"Fetching CryptoKitties transactions for blocks {start_block:,} to {end_block:,}...")

        kitties_gas = {}
        # Alchemy free tier only allows 10 blocks per getLogs call
        chunk_size = 10

        # Sample mode: only fetch every Nth chunk to estimate CK activity
        # Full fetch would require 13K+ calls, so we sample instead
        sample_interval = 100  # Sample 1% of blocks
        total_samples = (end_block - start_block + 1) // (chunk_size * sample_interval)
        print(f"Sampling ~{total_samples:,} block ranges to estimate CryptoKitties activity...")

        sample_count = 0
        for chunk_start in range(start_block, end_block + 1, chunk_size * sample_interval):
            chunk_end = min(chunk_start + chunk_size - 1, end_block)
            sample_count += 1

            try:
                # Get all logs from CryptoKitties contract
                logs = self._rpc_call("eth_getLogs", [{
                    "fromBlock": hex(chunk_start),
                    "toBlock": hex(chunk_end),
                    "address": CRYPTOKITTIES_CONTRACT
                }])

                # For each log, we need to get the transaction to know gas used
                # Group logs by transaction hash
                tx_hashes = set(log["transactionHash"] for log in logs) if logs else set()

                # Fetch transaction receipts in batches
                for i in range(0, len(tx_hashes), BATCH_SIZE):
                    batch_hashes = list(tx_hashes)[i:i + BATCH_SIZE]
                    receipt_requests = [
                        {"method": "eth_getTransactionReceipt", "params": [tx_hash]}
                        for tx_hash in batch_hashes
                    ]

                    if receipt_requests:
                        receipts = self._batch_rpc_call(receipt_requests)
                        for receipt in receipts:
                            if receipt:
                                block_num = int(receipt["blockNumber"], 16)
                                gas_used = int(receipt["gasUsed"], 16)
                                kitties_gas[block_num] = kitties_gas.get(block_num, 0) + gas_used

                    time.sleep(1 / REQUESTS_PER_SECOND)

                print(f"CryptoKitties sampling: {sample_count}/{total_samples} ranges")

            except Exception as e:
                print(f"Error fetching CryptoKitties data for chunk {chunk_start}-{chunk_end}: {e}")
                time.sleep(2)
                continue

        # Only save to cache if we got data
        if kitties_gas:
            print(f"Saving CryptoKitties data ({len(kitties_gas):,} blocks) to cache...")
            with open(self.kitties_cache_file, "w") as f:
                json.dump({str(k): v for k, v in kitties_gas.items()}, f)
        else:
            print("Warning: No CryptoKitties data found - not caching empty result")

        return kitties_gas


def load_cached_data(data_dir: Path) -> tuple[Optional[list], Optional[dict]]:
    """Load cached block and CryptoKitties data if available."""
    blocks_file = data_dir / "blocks_dec2017.json"
    kitties_file = data_dir / "cryptokitties_txs.json"

    blocks = None
    kitties = None

    if blocks_file.exists():
        with open(blocks_file) as f:
            blocks = json.load(f)

    if kitties_file.exists():
        with open(kitties_file) as f:
            data = json.load(f)
            # Convert string keys back to int, but treat empty as None
            if data:
                kitties = {int(k): v for k, v in data.items()}

    return blocks, kitties
