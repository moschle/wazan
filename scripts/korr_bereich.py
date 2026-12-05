#!/usr/bin/python3
"""Seitenbereiche als Korrektur eintragen.  korr_bereich.py ORDNER AKTION VON-BIS [VON-BIS ...]
AKTION: seite_weg | neu_seite"""
import json, subprocess, sys
from pathlib import Path
ordner, aktion = Path(sys.argv[1]).resolve(), sys.argv[2]
if not ordner.is_dir() or aktion not in ("seite_weg", "neu_seite"):
    sys.exit(__doc__)
k = []
for b in sys.argv[3:]:
    a, e = (int(x) for x in b.split("-"))
    k += [{"s": p, "a": aktion} for p in range(a, e + 1)]
# own script, arguments as a list, no shell
subprocess.run([  # nosemgrep
    sys.executable, str(Path(__file__).parent / "korr.py"), str(ordner), "0", json.dumps(k, ensure_ascii=False)], check=True)
