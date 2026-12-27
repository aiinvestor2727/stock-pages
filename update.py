from datetime import datetime, timezone

from pathlib import Path
from urllib.request import Request, urlopen
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor


def history(symbol):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + symbol + "?range=10y&interval=1d"
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as response:
        result = json.load(response)["chart"]["result"][0]
    meta = result["meta"]
    if meta["currency"] != "USD" or meta["instrumentType"] != "EQUITY":
        raise ValueError()
    prices = {}
    for stamp, price in zip(result["timestamp"], result["indicators"]["quote"][0]["close"]):
        if price and price > 0:
            prices[datetime.fromtimestamp(stamp, timezone.utc).date().isoformat()] = round(price, 6)
    if not prices:
        raise ValueError()
    return {"symbol": symbol, "name": meta.get("shortName", symbol), "prices": prices}


def download(symbol):
    if not re.fullmatch(r"[A-Z][A-Z0-9-]{0,11}", symbol):
        raise ValueError(symbol)
    for attempt in range(3):
        time.sleep(0.5 + attempt * 2)
        try:
            data = history(symbol)
            data["prices"] = dict(list(data["prices"].items())[-1350:])
            target = folder / (symbol + ".json")
            target.write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
            return True
        except Exception as exc:
            print(symbol, exc, flush=True)
    return False


if __name__ == "__main__":
    folder = Path("public/history")
    folder.mkdir(parents=True, exist_ok=True)
    symbols = sorted(set(Path("symbols.txt").read_text().upper().replace(".", "-").split()))
    for old in folder.glob("*.json"):
        if old.stem not in symbols:
            old.unlink()
    with ThreadPoolExecutor(max_workers=3) as pool:
        count = sum(pool.map(download, symbols))
    available = [s for s in symbols if (folder / (s + ".json")).exists()]
    print("Updated", count, "Available", len(available), "Requested", len(symbols))
    if not count or len(available) < len(symbols) * .9:
        raise SystemExit("Insufficient data, keeping previous deployment")
    Path("public/list.json").write_text(json.dumps(available))
    Path("public/index.html").write_bytes(Path("index.html").read_bytes())

