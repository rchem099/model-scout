#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
source .venv/bin/activate
python -m pipeline.fetch
python -m pipeline.build
