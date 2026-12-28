"""Download public NHANES files to a private working directory."""

import hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

root = Path("survey")


def fetch(job):
    year, code, name = job
    url = f"https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/{year}/DataFiles/{name}_{code}.xpt"
    path = root / f"{name}_{code}.xpt"
    if not path.exists():
        partial = path.with_suffix(".part")
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "2",
                "--max-time",
                "90",
                url,
                "-o",
                str(partial),
            ],
            check=True,
        )
        partial.replace(path)
    known = {
        name: digest
        for digest, name in (
            line.split()
            for line in Path("models/survey.sha256").read_text().splitlines()
        )
    }
    if hashlib.sha256(path.read_bytes()).hexdigest() != known[path.as_posix()]:
        raise ValueError(
            f"CDC release differs from study snapshot. Inspect source before use: {url}"
        )
    if not path.read_bytes().startswith(b"HEADER RECORD"):
        raise ValueError(url)
    print(path, flush=True)


if __name__ == "__main__":
    root.mkdir(exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        list(
            pool.map(
                fetch,
                [
                    (2007 + 2 * i, c, n)
                    for i, c in enumerate("EFGHIJ")
                    for n in ["DEMO", "BMX", "ECQ", "DBQ"]
                ],
            )
        )
