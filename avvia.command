#!/bin/sh
# Avvio su Mac (doppio clic) e Linux (sh avvia.command).
# La prima volta installa uv, che porta Python e tutto il resto.
cd "$(dirname "$0")" || exit 1
PATH="$HOME/.local/bin:$PATH"; export PATH
if ! command -v uv >/dev/null 2>&1; then
  echo "Primo avvio: preparo il necessario, serve internet..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
uv run main.py
