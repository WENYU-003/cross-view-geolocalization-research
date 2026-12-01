# Cross-View Geo-Localization Research

Research notes, paper reproductions, experiments, and ongoing exploration in **Cross-View Geo-Localization (CVGL)**, **UAV Visual Localization**, **Feature Matching**, **Vision Transformers**, and **Multimodal Vision**.

This repository documents my research progress from fundamental computer vision and multi-view geometry to paper reproduction, experimental analysis, and the exploration of potential front-end improvements for cross-view geo-localization.

---

## 🔍 Research Interests

My current research interests focus on:

- Cross-View Geo-Localization (CVGL)
- UAV Visual Localization
- Image Retrieval & Feature Matching
- Cross-View Feature Alignment
- Vision Transformers
- Multimodal Representation Learning
- Geometry-Aware Visual Localization
- Coarse-to-Fine Matching
- Feature Reuse across Retrieval and Matching

A major focus of my current work is understanding how **retrieval, feature representation, cross-view matching, and geometric reasoning** interact in practical geo-localization systems.

---

## 📚 Paper Reading

### Cross-View Geo-Localization & UAV Localization

| Paper / Method | Main Topic | Status |
|---|---|---|
| **AnyVisLoc** | UAV visual localization under low-altitude multi-view observation | Reproduced |
| **UniGeoRS / CAME** | Unified tri-view geo-localization and cross-view matching enhancement | Studied |
| **GAGeo** | Geometry-aware cross-view geo-localization | Reproduction in progress |
| **[MMLANDMARKS](https://arxiv.org/abs/2512.17492v2)** | Multimodal Cross-View Geospatial Understanding | Official-resource audit completed; baseline deployment prepared |
| **Wrivinder** | SfM + 3DGS based ground-to-satellite geo-localization | Studied |
| **PiLoT** | Neural pixel-to-3D registration for UAV geo-localization | Studied |

#### MMLANDMARKS Reading Checkpoint

MMLANDMARKS studies instance-level geospatial understanding across four modalities: **Ground**, **Satellite**, **Text**, and **GPS Coordinate**. Its MMCLIP baseline maps them into a unified feature space using **All-to-All Contrastive Learning**.

- Full paper reading: completed.
- Main formulas and model architecture analysis: completed.
- Main experiments and ablation analysis: completed.
- Initial potential research questions: completed.
- Independent reproduction: not started.
- Mechanism validation experiments: not started.
- Limitation 2: not determined.
- New method design: not started.
- Detailed Chinese reading notes: [`papers/mmlandmarks.md`](papers/mmlandmarks.md).
- Reproduction feasibility audit: [`notes/mmlandmarks_related_work/`](notes/mmlandmarks_related_work/).
- Baseline deployment and smoke-test entry points: [`reproductions/mmlandmarks/`](reproductions/mmlandmarks/).

### Feature Matching & 3D Vision

Topics and representative methods studied include:

- SIFT
- Lowe Ratio Test
- RANSAC
- Homography
- SuperGlue
- LoFTR
- DUSt3R
- MASt3R
- Sparse and dense feature matching
- Learned local feature correspondence

---

## 🧪 Reproduction Projects

### 1. AnyVisLoc / UAV-AVL

**Status: Core paper-level reproduction completed**

I reproduced and analyzed the main UAV visual localization pipeline:

```text
UAV Query
    ↓
Image Retrieval
    ↓
Reference Candidate Selection
    ↓
2D-2D Feature Matching
    ↓
DSM-assisted 2D-3D Correspondence Construction
    ↓
PnP / P3P
    ↓
UAV Position Estimation
```

The completed UAV-AVL research line includes related-work synthesis, raw-evidence-backed Scene_16 failure attribution, satellite GT-reference diagnostics, spatial-support analysis, counterexample isolation, and solver-provenance recovery.

Current decision:

- reproduction completed;
- aerial/satellite gap confirmed;
- retrieval alone does not explain the gap;
- Agreement, match count, and simple coverage are insufficient localization-utility indicators;
- the current satellite correspondence-consistency proposed-method direction is **NO-GO / frozen**;
- UAV-AVL remains available as a future external validation / secondary benchmark.

Start here:

- [UAV-AVL research checkpoint](notes/uavavl_related_work/12_uavavl_research_checkpoint.md)
- [Related-work and failure-analysis index](notes/uavavl_related_work/README.md)
- [AnyVisLoc reproduction and analysis scripts](reproductions/anyvisloc/README.md)

### 2. GAGeo / CMA-Loc

The existing GAGeo/CMA-Loc reproduction results and per-sample failure evidence remain preserved. Active baseline preparation has moved to the MMLandmarks multimodal cross-view line; hypotheses must not be transferred between these projects without independent support.

Existing record: [GAGeo reproduction](reproductions/gageo/README.md).

### 3. MMLandmarks / MMCLIP

**Status: Conditional GO for NSCC baseline verification**

The official paper, project page, dataset archive, training/evaluation code, and released checkpoint have been audited. The repository now records pinned official revisions, Table 6 configuration templates, external storage rules, and NSCC-ready download, validation, training, evaluation, and smoke-test commands.

No local dataset, checkpoint, pretrained model, or GPU experiment was downloaded or run. Paper-reported metrics remain distinct from future locally reproduced results.

Start here:

- [MMLandmarks reproduction guide](reproductions/mmlandmarks/README.md)
- [Chinese feasibility audit](notes/mmlandmarks_related_work/00_reproduction_feasibility_audit.md)
- [Cross-paper supervision question](notes/mmlandmarks_related_work/01_cross_paper_supervision_question.md)

---

## Repository Map

- `papers/`: individual paper-reading notes;
- `notes/`: technical learning notes and cross-paper research synthesis;
- `reproductions/`: baseline reproduction records, lightweight derived results, and analysis code;
- `ideas/`: research directions that remain hypotheses until supported by evidence.

Datasets, model weights, checkpoints, raw result bundles, caches, and large generated outputs are intentionally kept outside Git.
