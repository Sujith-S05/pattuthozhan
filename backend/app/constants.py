"""Project-wide constants shared by models, services, the seed script and (later) jobs."""

SERVICE_NAME = "pattuthozhan-api"

# --- Cocoon price validation (Tier-1 ingestion, admin entry and the seed script) ---
MIN_VALID_RATE_INR = 100.0      # reject anything below Rs 100/kg
MAX_VALID_RATE_INR = 1500.0     # reject anything above Rs 1,500/kg
ANOMALY_DEVIATION_PCT = 0.25    # flag if avg deviates > 25 % from the rolling mean
ROLLING_WINDOW_DAYS = 7         # rolling mean looks at the previous 7 calendar days
ANOMALY_MIN_HISTORY = 3         # need at least this many past auctions to judge

# Marks rows created by `python -m app.seed` so they can be told apart / purged.
SEED_TAG = "SEED_DEMO_V1"
