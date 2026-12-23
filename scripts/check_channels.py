import json
import re
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]

def fetch(url):
    request = Request(url, headers={
        "User-Agent": "YigitTV-ChannelCheck/1.0"
    })
    with urlopen(request, timeout=10) as response:
        return response.read(3000000).decode(
            "utf-8", errors="replace"
        )

def check(channel):
    result = {
        "id": channel["id"],
        "name": channel["name"],
        "resolutions": []
    }

    try:
        data = fetch(channel["url"])

        if channel["type"] == "resolver":
            if channel["id"] != "now":
                result["status"] = "source_page_ok"
                return result

            match = re.search(
                r"""daiUrl\s*:\s*['"]([^'"]+)['"]""",
                data
            )

            if not match:
                result["status"] = "resolver_failed"
                return result

            url = match.group(1).replace("&amp;", "&")
            parsed = urlparse(url)

            if parsed.scheme != "https" or parsed.hostname != \
                    "nowtv-live-ad.ercdn.net":
                result["status"] = "unexpected_source"
                return result

            data = fetch(url)

        if data.lstrip("\ufeff \r\n").startswith("#EXTM3U"):
            result["status"] = "playlist_ok"
            heights = re.findall(
                r"RESOLUTION=\d+x(\d+)", data
            )
            result["resolutions"] = sorted(
                {int(h) for h in heights},
                reverse=True
            )
        else:
            result["status"] = "invalid_playlist"

    except HTTPError as error:
        result["status"] = "http_" + str(error.code)
    except Exception:
        result["status"] = "unreachable"

    return result

catalog = json.loads(
    (ROOT / "channels.json").read_text()
)

with ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(check, catalog["channels"]))

for result in results:
    print(
        result["name"],
        result["status"],
        result["resolutions"]
    )

(ROOT / "status.json").write_text(
    json.dumps(
        results, ensure_ascii=False, indent=2
    ) + "\n"
)
