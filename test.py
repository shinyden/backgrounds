"""
check_espn_structure.py

Run this locally (where you have network access to ESPN) to print the
real shape of the standings JSON. Paste the output back and I'll give
you the exact fix for _extract_groups() / wc_group / wc_groups.

Usage:
    pip install requests
    python check_espn_structure.py
"""

import json
import requests

URL = "https://site.api.espn.com/apis/v2/sports/soccer/fifa.world/standings"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; DiscordBot)"}


def describe(obj, prefix="", max_depth=4, depth=0):
    """Print keys / shapes without dumping huge arrays."""
    if depth > max_depth:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                kind = "dict" if isinstance(v, dict) else f"list[{len(v)}]"
                print(f"{prefix}{k}: {kind}")
                if isinstance(v, list) and v:
                    describe(v[0], prefix + "    [0].", max_depth, depth + 1)
                elif isinstance(v, dict):
                    describe(v, prefix + "    ", max_depth, depth + 1)
            else:
                val = str(v)
                if len(val) > 60:
                    val = val[:60] + "..."
                print(f"{prefix}{k}: {type(v).__name__} = {val}")
    elif isinstance(obj, list):
        print(f"{prefix}(list of {len(obj)})")
        if obj:
            describe(obj[0], prefix + "    [0].", max_depth, depth + 1)


def main():
    resp = requests.get(URL, headers=HEADERS, timeout=15)
    print(f"HTTP {resp.status_code}\n")
    data = resp.json()

    print("=== TOP LEVEL KEYS ===")
    describe(data, max_depth=2)

    print("\n=== FULL SHAPE (depth 6) — this is the important part ===")
    describe(data, max_depth=6)

    # Save full raw JSON to a file too, in case it's needed
    with open("espn_standings_raw.json", "w") as f:
        json.dump(data, f, indent=2)
    print("\nFull raw JSON saved to espn_standings_raw.json")
    print("(Open it and search for a team name you recognize, e.g. 'France',")
    print(" to see exactly which nested path the group/entries data lives at.)")


if __name__ == "__main__":
    main()