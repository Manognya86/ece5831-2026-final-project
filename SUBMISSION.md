# ECE 5831 final-project submission checklist

Where each course requirement is met in this project, and what is left to do by hand.

## 1. Final project report (IEEE conference format, Word)

| Requirement | Where |
|---|---|
| IEEE conference template, Word version | [report/SentraAI_Final_Report.docx](report/SentraAI_Final_Report.docx) (US Letter, two columns, Times 10 pt, IEEE margins) |
| PDF copy | [report/SentraAI_Final_Report.pdf](report/SentraAI_Final_Report.pdf) |
| Length 5–10 pages | 8 pages, including 7 figures, 3 tables and 40 references |
| Abstract | First paragraph ("Abstract—") |
| Introduction: project, motivation | Section I |
| Related Work: prior research, how ours relates | Section II (A–F; F relates it to our work) |
| Methodology: dataset, model, algorithm, system | Section III (datasets, features, MLP and backpropagation, baselines, segment scoring, source-aware models, policy, system, evaluation protocol) |
| Results | Section IV (direct and indirect attacks, false alarms, robustness, latency) |
| Discussion: analysis, limitations, challenges | Section V (including V-D Limitations and V-E Lessons learned) |
| Conclusions and Future Work | Section VI |

## 2. GitHub repository

| Requirement | Where |
|---|---|
| Repository named `ece5831-2026-final-project` | **To do:** rename it on GitHub (Settings → General → Repository name) |
| Repository is PUBLIC | **To do:** Settings → General → Danger Zone → Change visibility → Public |
| `README.md` describing the project | [README.md](README.md) |
| README links: slides, report, dataset, demo video | "Project links" table at the top of the README. **To do:** replace `DRIVE_FOLDER_LINK` with the Google Drive link |
| `final-project.ipynb` showing how to run the project, executed | [final-project.ipynb](final-project.ipynb) (all cells executed, outputs visible) |

## 3. Google Drive folder

Build the folder with `python scripts/make_drive_folder.py`. It is written to `dist/ece5831-2026-final-project/`, which is not committed to git:

```
ece5831-2026-final-project/
├── dataset/
│   ├── sentra_dataset.zip        raw source datasets + processed train/val/test splits
│   └── README.txt                what is in the ZIP and how to use it
├── presentation/
│   ├── SentraAI_Presentation.pptx
│   ├── SentraAI_Presentation_Script.docx
│   └── SentraAI_Demo_Narrated.mp4
└── report/
    ├── SentraAI_Final_Report.docx
    └── SentraAI_Final_Report.pdf
```

**To do:**

1. Drag the whole `ece5831-2026-final-project` folder into Google Drive. This keeps its name and subfolders.
2. Right-click the folder, choose Share, set General access to **Anyone with the link** (Viewer), then Copy link.
3. Put that link in the README's Dataset row in place of `DRIVE_FOLDER_LINK`, then commit and push.
4. Open the link in a private or incognito window to check that it works without signing in.

## Final check before submitting

- Open `https://github.com/Manognya86/ece5831-2026-final-project` in a private window. It should load without signing in.
- Click every link in the README's "Project links" table.
- Open the Drive link in a private window and check that all three subfolders are visible.
- Submit the GitHub repository URL.
