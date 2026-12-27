"""Read-only checks for this local workspace. No provider or trading calls."""

import argparse
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from investment_agent.config import Settings


def health(port, endpoint):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        connection.request("GET", endpoint)
        response = connection.getresponse()
        body = response.read(4096)
        if response.status != 200:
            return False
        if endpoint == "/api/health":
            return json.loads(body).get("service") == "zhiheng-web"
        return body.strip() == b"ok"
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def scan_credentials():
    secrets = [s.encode("utf-8") for s in Settings.load().secrets if len(s) > 7]
    paths = [ROOT / file for file in ["README.md", ".env.example", "app.py", "start_agent.bat"]]
    for base in ("investment_agent", "web", "docs", "scripts", "tests", "examples"):
        for directory, folders, files in os.walk(ROOT / base):
            folders[:] = [d for d in folders if d not in {"node_modules", "__pycache__", ".git", "artwork"}]
            paths.extend(
                Path(directory) / f
                for f in files
                if f.endswith((".py", ".md", ".js", ".mjs", ".jsx", ".html", ".json", ".css", ".bat", ".txt"))
            )
    # Never print any fragment or line of a credential.
    exposed = []
    for p in paths:
        if p.is_file() and not p.is_symlink():
            blob = p.read_bytes()
            if any(k in blob for k in secrets):
                exposed.append(str(p.relative_to(ROOT)))
    return exposed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--running", action="store_true", help="Require both the web and Streamlit services.")
    args = parser.parse_args()
    checks = {}
    for name, command in {
        "dependencies": ["check"],
        "constraints": [
            "install",
            "--dry-run",
            "--no-index",
            "-c",
            "requirements-lock.txt",
            "-r",
            "requirements.txt",
        ],
    }.items():
        result = subprocess.run(
            [sys.executable, "-m", "pip", "--disable-pip-version-check", *command],
            cwd=ROOT,
            capture_output=True,
        )
        checks[name] = result.returncode == 0
    checks["frontend"] = (ROOT / "web/frontend/dist/index.html").is_file()
    if args.running:
        checks.update(workspace=health(8501, "/api/health"), tools=health(8502, "/_stcore/health"))
    files = scan_credentials()
    checks["credentials_clear"] = not files
    print(json.dumps({"checks": checks, "files_to_review": files}, ensure_ascii=False, indent=2))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
