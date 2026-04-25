from __future__ import annotations

import argparse
from pathlib import Path

from .lbm import run
from .models import load_params, paper_preview_series


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the shale fracture LBM batch simulator.")
    parser.add_argument("--params", default="config/default-params.json", help="Path to parameter JSON.")
    parser.add_argument("--out", default="outputs/demo", help="Output directory.")
    parser.add_argument("--steps", type=int, default=None, help="Override number of LBM steps.")
    parser.add_argument("--preview-only", action="store_true", help="Print simplified paper preview and exit.")
    args = parser.parse_args()

    params = load_params(args.params)
    if args.preview_only:
        for row in paper_preview_series(params):
            print(
                f"theta={row['contactAngleDeg']:.2f} deg "
                f"paper={row['velocityUmS']:.2f} um/s "
                f"preview={row['predictedUmS']:.2f} um/s"
            )
        return

    out = Path(args.out)
    result = run(params, out, steps=args.steps)
    print(f"metrics: {result['metrics']}")
    print(f"gif: {result['gif']}")
    print(f"frames: {result['frames']}")


if __name__ == "__main__":
    main()
