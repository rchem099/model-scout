#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
source .venv/bin/activate
python -m rag.collect
python -m rag.table_doc
python -m rag.index
python -m rag.eval
