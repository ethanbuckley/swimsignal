"""app/photos.js: which files hold each place's opening photo, by the site's own rule (src/dipcast/hero_photos.py).

python tools/photos.py <hero.json> > app/photos.js"""

import json
import sys

hero = json.load(open(sys.argv[1]))
out = {}
for i, p in sorted(hero.items()):
    stem = p["file"].rsplit(".", 1)[0]
    out[i] = {
        "lg": f"sizes/{stem}-lg.webp" if "lg" in p else p["file"],
        "sm": f"sizes/{stem}-sm.webp" if "sm" in p else p["file"],
    }
print("const PHOTOS = " + json.dumps(out, separators=(",", ":")) + ";")
