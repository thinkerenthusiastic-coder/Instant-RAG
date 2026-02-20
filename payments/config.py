import os

# Treasury wallet — receives USDC payments from agents
TREASURY_ADDRESS = os.environ.get(
    "TREASURY_ADDRESS",
    "0x581b3F06527983f611EF909B6Ae3804ff9400d40"
)

# Polygon RPC endpoint — set via environment variable in production
# Defaults to public RPC (rate-limited); use Alchemy/Infura for production
POLYGON_RPC = os.environ.get("POLYGON_RPC", "")

USDC = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"
CONFIRMATIONS = 3
SCAN_FROM = 0
