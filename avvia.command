#!/bin/sh
# Avvio su Mac (doppio clic) e Linux (sh avvia.command).
# Per trascrivere sul computer: sh avvia.command whisper-gpu (scheda NVIDIA) oppure sh avvia.command whisper
# La prima volta installa uv, che porta Python e tutto il resto.
cd "$(dirname "$0")" || exit 1
PATH="$HOME/.local/bin:$PATH"; export PATH
if ! command -v uv >/dev/null 2>&1; then
  echo "Primo avvio: preparo il necessario, serve internet..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
if [ -n "$1" ]; then
  uv run --extra "$1" main.py --whisper
else
  uv run main.py
fi
