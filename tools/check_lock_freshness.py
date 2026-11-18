"""Controle de fraicheur de engine/Cargo.lock (stdlib seule).

Pour chaque paquet de source registry, interroge l'API crates.io, affiche la date de
publication de la version verrouillee et liste celles publiees apres la date limite.
Usage : python -I tools/check_lock_freshness.py [Cargo.lock] [--limit 2026-11-04]
"""

import argparse
import json
import sys
import time
import tomllib
import urllib.error
import urllib.request

UA = "paris-twin-lock-freshness/1.0 (controle de fraicheur Cargo.lock; usage academique)"
API = "https://crates.io/api/v1/crates/{name}/{version}"


def registry_packages(lock_path):
    with open(lock_path, "rb") as f:
        data = tomllib.load(f)
    return sorted(
        (p["name"], p["version"])
        for p in data["package"]
        if str(p.get("source", "")).startswith("registry+")
    )


def published_at(name, version, retries=4):
    req = urllib.request.Request(API.format(name=name, version=version), headers={"User-Agent": UA})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["version"]["created_at"]
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
            print(f"# erreur {name} {version} (essai {attempt + 1}): {e}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lock", nargs="?", default="engine/Cargo.lock")
    ap.add_argument("--limit", default="2026-11-04")
    args = ap.parse_args()
    pkgs = registry_packages(args.lock)
    late, unknown = [], []
    for name, version in pkgs:
        date = published_at(name, version)
        print(f"{name} {version} {date}", flush=True)
        if date is None:
            unknown.append((name, version))
        elif date[:10] >= args.limit:
            late.append((name, version, date))
        time.sleep(1.0)
    print(f"\nPaquets registry : {len(pkgs)}")
    print(f"Publies a partir de {args.limit} : {len(late)}")
    for n, v, d in late:
        print(f"  FAUTIF {n} {v} {d}")
    print(f"Dates inconnues : {len(unknown)}")
    for n, v in unknown:
        print(f"  INCONNU {n} {v}")
    return 1 if late or unknown else 0


if __name__ == "__main__":
    sys.exit(main())
