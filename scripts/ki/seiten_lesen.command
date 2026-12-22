#!/bin/bash
# Doppelklick im Finder: Bonsai liest alle Seiten (scripts/ki/seiten_lesen.py). Fenster offen lassen; schließen hält an,
# ein neuer Doppelklick setzt fort. Der Mac bleibt dabei wach.
cd "$(dirname "$0")/../.." || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
PY=.venv/bin/python
[ -x "$PY" ] || PY=python3
curl -s -m 3 http://127.0.0.1:8080/v1/models > /dev/null || open "$HOME/Applications/Bonsai.app"
echo "Bonsai liest die Seiten. Stand in einem zweiten Fenster: $PY scripts/ki/seiten_lesen.py stand"
caffeinate -i "$PY" scripts/ki/seiten_lesen.py lauf 2>&1 | tee -a tajik_corpus/corpus/bonsai_seiten.log
echo
read -r -p "Beendet. Eingabetaste schließt das Fenster. "
