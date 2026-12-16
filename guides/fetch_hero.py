"""Fetch everything a hero guide needs: datafeed, OpenDota stats, Valve CDN art.

  python guides/fetch_hero.py bex            # internal name without npc_dota_hero_
Output: out/guides/<hero>/data/*.json and out/guides/<hero>/public/*.png|webm
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FEED = "https://www.dota2.com/datafeed"
CDN = "https://cdn.cloudflare.steamstatic.com/apps/dota2"
DOTA = "https://api.opendota.com/api"


def get(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def save_json(path, url):
    data = json.loads(get(url))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def save_bin(path, url):
    if path.exists():
        return True
    try:
        path.write_bytes(get(url, 90))
        return True
    except Exception as e:
        print("  miss", url, e)
        return False


def main(short):
    base = ROOT / "out" / "guides" / short
    data, pub = base / "data", base / "public"
    data.mkdir(parents=True, exist_ok=True)
    pub.mkdir(parents=True, exist_ok=True)

    heroes = save_json(data / "herolist.json", f"{FEED}/herolist?language=english")["result"]["data"]["heroes"]
    hid = next(h["id"] for h in heroes if h["name"] == f"npc_dota_hero_{short}")
    hero = save_json(data / "hero.json", f"{FEED}/herodata?language=english&hero_id={hid}")["result"]["data"]["heroes"][0]
    save_json(data / "patches.json", f"{FEED}/patchnoteslist?language=english")
    save_json(data / "itemlist.json", f"{FEED}/itemlist?language=english")
    for name, url in {
        "item_popularity": f"{DOTA}/heroes/{hid}/itemPopularity",
        "matchups": f"{DOTA}/heroes/{hid}/matchups",
        "hero_stats": f"{DOTA}/heroStats",
    }.items():
        try:
            save_json(data / f"{name}.json", url)
        except Exception as e:
            print("  miss", name, e)

    save_bin(pub / "render.png", f"{CDN}/videos/dota_react/heroes/renders/{short}.png")
    save_bin(pub / "render.webm", f"{CDN}/videos/dota_react/heroes/renders/{short}.webm")
    save_bin(pub / "portrait.png", f"{CDN}/images/dota_react/heroes/{short}.png")
    for a in hero["abilities"]:
        save_bin(pub / f"{a['name']}.png", f"{CDN}/images/dota_react/abilities/{a['name']}.png")
        save_bin(pub / f"{a['name']}.webm", f"{CDN}/videos/dota_react/abilities/{short}/{a['name']}.webm")
    for s in ("aghanims_scepter", "aghanims_shard"):
        save_bin(pub / f"{short}_{s}.webm", f"{CDN}/videos/dota_react/abilities/{short}/{short}_{s}.webm")
    print("hero", hid, hero["name_loc"], "->", base)


if __name__ == "__main__":
    main(sys.argv[1])
