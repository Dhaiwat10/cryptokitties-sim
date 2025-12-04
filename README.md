# CryptoKitties EIP-1559 Simulation

**What if the December 2017 CryptoKitties congestion happened with today's Ethereum?**

This simulation replays historical Ethereum block data from the CryptoKitties era against the EIP-1559 fee market with post-Fusaka parameters (60M gas limit).

## Key Findings

| | 2017 Actual | Post-Fusaka Simulation |
|---|---|---|
| Block gas limit | 8M | 60M |
| Utilization | 96% | 13% |
| Avg gas price | 25 gwei | 0.0004 gwei |
| Peak gas price | 70 gwei | 1 gwei |

**The CryptoKitties crisis that "broke" Ethereum would barely register today.**

![Capacity Comparison](output/capacity_comparison.png)

![Fee Comparison](output/fee_comparison.png)

## Quick Start

```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run (needs Alchemy API key - get free at https://alchemy.com)
python main.py --api-key YOUR_KEY

# Or use cached data (if available)
python main.py --skip-kitties
```

## How It Works

1. **Fetch historical data** - Pulls block-by-block gas usage from Dec 2017 via Alchemy API
2. **Simulate EIP-1559** - Applies the base fee formula with post-Fusaka parameters:
   - Target: 30M gas (50% of max)
   - Max: 60M gas
3. **Compare** - Shows what fees would have been vs actual 2017 prices

## Results

See [output/RESULTS.md](output/RESULTS.md) for full analysis.

## Parameters

| Parameter | Value |
|-----------|-------|
| Block range | 4,620,000 - 4,750,000 |
| Date range | Nov 25 - Dec 15, 2017 |
| EIP-1559 target | 30M gas |
| EIP-1559 max | 60M gas |
| CryptoKitties contract | `0x06012c8cf97BEaD5deAe237070F9587f8E7A266d` |

## License

MIT
