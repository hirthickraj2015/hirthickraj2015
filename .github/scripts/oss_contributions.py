"""Rewrite the open-source contributions section of README.md.

Lists pull requests by the profile owner to repositories they do not own:
merged ones first, then the ones still in review. Run by
.github/workflows/oss-contributions.yml; reads GITHUB_TOKEN and USERNAME.
"""

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

USER = os.environ.get("USERNAME", "hirthickraj2015")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README = Path(__file__).resolve().parents[2] / "README.md"
START, END = "<!--OSS:START-->", "<!--OSS:END-->"
# Only list well-known projects; small practice or personal-org repos are left out.
MIN_STARS = int(os.environ.get("MIN_STARS", "1000"))
# Keep the README short: show at most this many open PRs.
MAX_OPEN = int(os.environ.get("MAX_OPEN", "6"))


def api(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def search(state: str) -> list[dict]:
    q = f"author:{USER} is:pr is:public {state} -user:{USER} -is:draft"
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": q, "per_page": 100, "sort": "updated"}
    )
    items = api(url)["items"]
    return [i for i in items if repo_stars(i) >= MIN_STARS]


stars: dict[str, int] = {}


def repo_stars(item: dict) -> int:
    url = item["repository_url"]
    if url not in stars:
        stars[url] = api(url)["stargazers_count"]
    return stars[url]


def repo_cell(item: dict) -> tuple[str, str]:
    full = item["repository_url"].removeprefix("https://api.github.com/repos/")
    s = repo_stars(item)
    star_txt = f"{s / 1000:.1f}k" if s >= 1000 else str(s)
    return full, f"[{full}](https://github.com/{full}) ({star_txt} stars)"


def row(item: dict, date: str) -> str:
    _, repo = repo_cell(item)
    title = item["title"].replace("|", "\\|")
    return f"| {repo} | [{title}]({item['html_url']}) | {date} |"


def build() -> str:
    merged = search("is:merged")
    merged.sort(key=lambda i: i["pull_request"]["merged_at"], reverse=True)
    in_review = search("is:open")
    in_review.sort(key=lambda i: i["created_at"], reverse=True)
    in_review = in_review[:MAX_OPEN]
    repos = {repo_cell(i)[0] for i in merged}

    lines = ["**Open source**", ""]
    if merged:
        n, r = len(merged), len(repos)
        lines += [f"{n} merged pull request{'s' * (n != 1)} in {r} project{'s' * (r != 1)}. "
                  "Rebuilt every 6 hours from the GitHub API.", ""]
        lines += ["| Project | Pull request | Merged |", "|---|---|---|"]
        lines += [row(i, i["pull_request"]["merged_at"][:10]) for i in merged]
        lines.append("")
    if in_review:
        lines += ["In review:", "", "| Project | Pull request | Opened |", "|---|---|---|"]
        lines += [row(i, i["created_at"][:10]) for i in in_review]
        lines.append("")
    if not merged and not in_review:
        lines += ["First contributions in review.", ""]
    return "\n".join(lines)


def main() -> None:
    text = README.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    new = pattern.sub(lambda _: f"{START}\n{build()}\n{END}", text)
    if new != text:
        README.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
