#!/bin/bash
# Doppelklick (macOS): die lokale KI liest alle Seiten; Fenster schließen hält an, erneuter Doppelklick setzt fort.
cd "$(dirname "$0")/../.." || exit 1
PY=.venv/bin/python
[ -x "$PY" ] || PY=python3
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
"$PY" scripts/import/gesamtlesung.py "${1:-start}"
echo
read -r -p "Eingabetaste schließt das Fenster. "
