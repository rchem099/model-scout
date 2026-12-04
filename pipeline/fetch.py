"""Downloads the models from Artificial Analysis and saves the raw response, dated."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

URL = "https://artificialanalysis.ai/api/v2/language/models/free"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def fetch_all(api_key):
    models, page = [], 1
    while True:
        r = requests.get(URL, headers={"x-api-key": api_key}, params={"page": page}, timeout=30)
        r.raise_for_status()  # stops on an error (401 = bad key, 429 = quota used up)
        body = r.json()
        models += body["data"]
        if not body["pagination"]["has_more"]:
            return models
        page += 1


def main():
    load_dotenv()
    api_key = os.environ.get("AA_API_KEY")
    if not api_key:
        raise SystemExit("AA_API_KEY is missing from .env")

    now = datetime.now(timezone.utc)
    models = fetch_all(api_key)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / f"aa_{now:%Y-%m-%d}.json"
    out.write_text(json.dumps({"fetched_at": now.isoformat(), "data": models}, indent=1))
    print(f"{len(models)} models saved to {out}")


if __name__ == "__main__":
    main()
