"""Build the Google Drive upload folder required by the course:

    dist/ece5831-2026-final-project/
        dataset/       sentra_dataset.zip  (data/raw + data/processed)
        presentation/  SentraAI_Presentation.pptx, SentraAI_Presentation_Script.docx, SentraAI_Demo_Narrated.mp4
        report/        SentraAI_Final_Report.docx / .pdf

Upload the ece5831-2026-final-project folder to Google Drive and share it with "Anyone with the link".
"""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "ece5831-2026-final-project"

DATASET_README = """SentraAI dataset (ECE 5831 final project)

sentra_dataset.zip contains:
  raw/        the downloaded source datasets
                deepset/prompt-injections, xTRam1/safe-guard-prompt-injection,
                BIPIA (microsoft/BIPIA), NotInject (leolee99/NotInject)
  processed/  the train / validation / test splits used in the report

To use it, unzip into the repository's data/ folder (giving data/raw and data/processed).
It can also be rebuilt from the public sources with:
  python -m sentra.download
  python -m sentra.data
"""


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    for sub in ("dataset", "presentation", "report"):
        (OUT / sub).mkdir(parents=True)

    with zipfile.ZipFile(OUT / "dataset" / "sentra_dataset.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for folder in ("data/raw", "data/processed"):
            for f in sorted((ROOT / folder).rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(ROOT / "data"))
    (OUT / "dataset" / "README.txt").write_text(DATASET_README, encoding="utf-8")

    shutil.copy2(ROOT / "report" / "SentraAI_Presentation.pptx", OUT / "presentation")
    shutil.copy2(ROOT / "report" / "SentraAI_Presentation_Script.docx", OUT / "presentation")
    shutil.copy2(ROOT / "demo" / "SentraAI_Demo_Narrated.mp4", OUT / "presentation")
    for f in ("SentraAI_Final_Report.docx", "SentraAI_Final_Report.pdf"):
        shutil.copy2(ROOT / "report" / f, OUT / "report")

    for f in sorted(OUT.rglob("*")):
        if f.is_file():
            print(f"{f.relative_to(OUT.parent)}  {f.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
