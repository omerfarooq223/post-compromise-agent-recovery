"""Check distributed manuscript evidence and rebuild the Gemma supplement offline."""

from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
REPRO = Path(__file__).resolve().parent


def checked_file(name, expected):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Evidence digest mismatch: {name}")
    return path


def main():
    data = json.loads((REPRO / "evidence/manifest.json").read_text())
    for row in data["analyses"]:
        analysis_path = checked_file(row["analysis"], row["analysis_sha256"])
        checked_file(row["seal"], row["seal_sha256"])
        analysis = json.loads(analysis_path.read_text())
        field = row["count_field"]
        count = (sum(sum(item["terminal"].values()) for item in analysis["availability"].values())
                 if field == "availability" else analysis[field])
        if count != row["expected_count"]:
            raise ValueError(f"Unexpected count for {row['cohort']}")
    for name, expected in data["additional_files"].items():
        checked_file(name, expected)
    with TemporaryDirectory() as temp:
        output = Path(temp) / "gemma.json"
        subprocess.run(
            [sys.executable, str(REPRO / "gemma_cluster_intervals.py"),
             "--clusters", str(REPRO / "gemma-cluster-totals.json"), "--output", str(output)],
            check=True,
        )
        if output.read_bytes() != (REPRO / "gemma-cluster-intervals.json").read_bytes():
            raise ValueError("Gemma supplement differs from its offline rebuild")
    print(f"Verified {len(data['analyses'])} evidence sets and rebuilt the Gemma intervals.")


if __name__ == "__main__":
    main()
