"""
Scan the data directory for per-ticker price CSVs and write a sorted unique ticker list to JSON.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def collect_tickers_from_data_dir(data_dir: Path) -> list[str]:
    """
    Unique tickers inferred from `data/<name>_daily/*.csv` (e.g. sp500_daily).
    """
    tickers: set[str] = set()
    if not data_dir.is_dir():
        return []

    for child in sorted(data_dir.iterdir()):
        if not child.is_dir() or not child.name.endswith("_daily"):
            continue
        for path in sorted(child.glob("*.csv")):
            stem = path.stem.strip()
            if stem:
                tickers.add(stem)

    return sorted(tickers)


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    data_dir = project_root / "data"
    out_path = data_dir / "ticker_inventory.json"

    tickers = collect_tickers_from_data_dir(data_dir)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_dir": str(data_dir),
        "tickers": tickers,
        "count": len(tickers),
    }

    data_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {len(tickers)} unique tickers to {out_path}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr, flush=True)
        sys.exit(130)
