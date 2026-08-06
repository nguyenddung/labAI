from __future__ import annotations

from core.config import Settings
from pipelines.corruption_flow import run_corruption_flow
from pipelines.phase1 import run_phase1


def main() -> None:
    settings = Settings()
    settings.prepare()

    print("=== RUNNING BASELINE PHASE ===")

    baseline = run_phase1(
        settings=settings,
        sample_query="retrieval augmented generation",
    )

    print(
        f"Baseline complete: "
        f"{baseline['clean_rows']} clean rows"
    )

    print("\n=== RUNNING CORRUPTION PHASE ===")

    corruption = run_corruption_flow(settings)

    corrupted_rows = getattr(
        corruption,
        "corrupted_rows",
        "N/A",
    )

    print(
        f"Corruption complete: "
        f"{corrupted_rows} corrupted rows"
    )


if __name__ == "__main__":
    main()