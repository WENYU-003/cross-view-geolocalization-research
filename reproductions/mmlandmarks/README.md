# MMLandmarks / MMCLIP Baseline Reproduction

## 1. Status and evidence boundary

**Decision: CONDITIONAL GO for NSCC baseline verification.**

The official paper, project page, dataset archive, data-tool repository, PyTorch code, and one released checkpoint are public. The training and evaluation path is sufficiently complete to begin environment and baseline verification on NSCC, but the paper results have **not** been reproduced locally or on NSCC.

Evidence labels used here:

- **Source-confirmed:** verified in the pinned official repositories or official archive.
- **Locally checked:** syntax/static checks run on the local Mac without data, weights, or pretrained models.
- **NSCC-reported:** command output supplied from the active NSCC deployment; retain raw logs before promoting it to repository-artifact-confirmed evidence.
- **NSCC required:** still needs a pending real-data or GPU check.
- **Unconfirmed:** the public release does not provide enough evidence.

No official source code is vendored here. The scripts clone fixed revisions into an external directory, which avoids nested Git repositories and keeps large resources outside this research repository.

## 2. Official resources and pinned identity

| Resource | Location | Pinned identity / license | Audit result |
| --- | --- | --- | --- |
| Paper | <https://arxiv.org/abs/2512.17492v2> | arXiv v2, 2026-04-28; paper page is CC BY-SA 4.0 | Source-confirmed |
| Project page | <https://mmlandmarks.compute.dtu.dk/> | CVPR 2026 project page | Source-confirmed |
| Training/evaluation code | <https://github.com/Oshkr/mml-codebase> | `9c167ac4d2daf977cb2f0b38870071c62d1aa939`; MIT | Source-confirmed |
| Dataset guide/tools | <https://github.com/Oshkr/mmlandmarks> | `25c3ba99f7507942b563338b615560591c354d0d`; no repository-level software license file found | Source-confirmed; do not redistribute its script here |
| Dataset archive | <https://archive.compute.dtu.dk/files/public/projects/MMLandmarks/> | annotations: CC BY-SA 4.0; image licenses vary; NAIP public domain with requested acknowledgement | Source-confirmed |
| Released checkpoint | official archive `pretrained_model/125849_.../weights_best.pth` | 3.2 GB; no official checksum published | Available, identity verification incomplete |

Official citation:

```bibtex
@InProceedings{Kristoffersen_2026_MMLandmarks,
  author    = {Oskar Kristoffersen and Alba Reinders and Morten R. Hannemose and Anders Bjorholm Dahl and Dim P. Papadopoulos},
  title     = {MMLandmarks: a Cross-View Instance-Level Benchmark for Geo-Spatial Understanding},
  booktitle = {Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)},
  month     = {June},
  year      = {2026},
}
```

## 3. Official code audit

| Component | Official location | Status and boundary |
| --- | --- | --- |
| Training entry | `train.py` | Present; saves `train.log` and `weights_best.pth` selected by validation loss |
| Cross-view evaluation | `evaluate_retrieval.py` | Present for G2S and S2G; saves aggregate JSON and per-query CSV |
| Geolocalization evaluation | `evaluate_geolocalization.py` | Present for G2C and S2C; saves metrics and predictions |
| Text evaluation | `evaluate_text.py` | Present for T2G, T2S, and T2C |
| Dataset/DataLoader | `mmlandmarks/data/` | Train, query, index, text collators, and transforms are present |
| Model | `mmlandmarks/models/mml_clip.py` | Frozen CLIP image/text encoders, modality projectors, GPS encoder, and learnable temperature are present |
| Projection heads | `MmlCLIP._make_projector` | Two Linear layers with ReLU for G, S, and T; GPS encoder directly emits 512 dimensions |
| Complete loss | `FullyContrastiveLoss` | Symmetric InfoNCE over every available modality pair |
| Ground-centric loss | `ImageBindLoss` | Symmetric InfoNCE between output index 0 and each other available modality |
| Metrics | `mmlandmarks/metrics.py`, `geoutils.py` | R@1/5/10, medR, mAP@1k, and Haversine threshold accuracy are present |

The requested combinations are representable with the public `modalities` argument:

- G+S: `GS`
- G+S+T: `GST`
- G+S+C: `GSC`
- G+S+T+C: `GSTC`

The objectives are selected with:

- All-to-All: `loss: complete`
- Ground-centric: `loss: imagebind`

Important source-level caveats:

1. `MMLDataset` always opens ground, satellite, text, and coordinate records before inactive tensors are discarded in `train.py`. A nominal `GS` run therefore still needs the text metadata/files and GPS metadata. This is source-confirmed behavior, not a paper requirement.
   For `GS`/`GSC`, the required `text_sampling` argument is operationally irrelevant to the Loss, but `random` text sampling consumes Python RNG state inside each worker. Without the original run manifest, the exact inactive-text setting and its possible effect on later image sampling cannot be recovered.
2. `ImageBindLoss` assumes the first non-`None` feature is Ground. The intended Table 6 configurations include Ground, so the audited use is compatible; arbitrary combinations without Ground are unsafe.
3. The official `requirements.txt` imports `yaml` in code but omits `PyYAML`. Install [`requirements-compat.txt`](requirements-compat.txt).
4. Dependency versions are broad lower bounds rather than a lock file. Exact Python, PyTorch, CUDA, Transformers, and Albumentations compatibility remains an NSCC check.
5. `train.py` calls CUDA peak-memory APIs unconditionally in the training loop. Static/code checks work locally, but official training should be treated as GPU-oriented until tested.
6. The GPS encoder has a `pretrained_path` option, but the default `MmlCLIP` construction does not pass a GeoCLIP checkpoint. The released MMCLIP checkpoint contains the learned state; the exact initialization used for every paper run is not independently recoverable from a run manifest.

## 4. Table 6 protocol mapping

The paper reports mAP@1k for Satellite→Ground and Ground→Satellite. The following four rows were rechecked against arXiv v2 Table 6:

| Configuration | S→G mAP@1k | G→S mAP@1k | Local template |
| --- | ---: | ---: | --- |
| G+S, complete, random satellite, full ground | 17.59 | 25.59 | [`table6_gs.yaml`](configs/table6_gs.yaml) |
| G+S+T, random text/satellite, complete, full ground | 17.29 | 26.16 | [`table6_gst_random.yaml`](configs/table6_gst_random.yaml) |
| G+S+C, complete, random satellite, full ground | 16.19 | 22.96 | [`table6_gsc.yaml`](configs/table6_gsc.yaml) |
| G+S+T+C, random text/satellite, complete, full ground | 16.93 | 24.94 | [`table6_gstc_random.yaml`](configs/table6_gstc_random.yaml) |

The templates combine paper-stated row switches with public-code defaults (`n_val=1024`, `dataset_seed=42`, `seed=1`, 20 epochs, batch 512, LR `1e-4`, weight decay `5e-4`). They are **reconstruction templates**, not recovered immutable configs from the original runs. The public release provides no per-row checkpoint, log, environment lock, repeated-seed result, or config snapshot for Table 6.

The released checkpoint is documented as `GSTC + first text + random satellite + full ground + complete loss`. Its official README reports S→G mAP 16.86 and G→S mAP 24.88, while the matching paper Table 6 row reports 17.39 and 25.05. Treat the checkpoint as an official released run, not as a bit-exact checkpoint for that paper row.

## 5. Repository contents

```text
reproductions/mmlandmarks/
├── README.md
├── env.example
├── requirements-compat.txt
├── pbs/
│   ├── benchmark_mmlandmarks_download.pbs
│   └── download_mmlandmarks_cpu.pbs
├── configs/
│   ├── released_checkpoint_gstc_first.yaml
│   ├── table6_gs.yaml
│   ├── table6_gsc.yaml
│   ├── table6_gst_random.yaml
│   ├── table6_gstc_ground_centric.yaml
│   └── table6_gstc_random.yaml
├── scripts/
│   ├── check_dataset_layout.py
│   ├── benchmark_download.py
│   ├── download_checkpoint.sh
│   ├── download_dataset.sh
│   ├── download_shards.sh
│   ├── download_metadata.sh
│   ├── deploy_data_tools.sh
│   ├── fetch_official_sources.sh
│   ├── run_eval.sh
│   ├── run_train.sh
│   ├── smoke_dataloader.py
│   ├── smoke_model_forward.py
│   ├── verify_dataset_download.py
│   └── verify_official_source.py
└── tests/
    ├── test_download_benchmark.py
    ├── test_check_dataset_layout.py
    └── test_download_shards.sh
```

## 6. External paths and storage policy

Set all large paths outside the Git checkout:

```bash
export RESEARCH_ROOT=/external/path/cross-view-geolocalization-research
export PAPER4_ROOT=/external/path/paper4_MMLandmarks
export OFFICIAL_ROOT=/external/path/mmlandmarks-official
export OFFICIAL_CODE_ROOT="$OFFICIAL_ROOT/mml-codebase"
export OFFICIAL_DATA_REPO="$OFFICIAL_ROOT/mmlandmarks"
export DATA_ROOT=/external/path/MMLandmarks
export CHECKPOINT_ROOT=/external/path/mmlandmarks-checkpoints
export CACHE_ROOT=/external/path/huggingface-cache
export OUTPUT_ROOT=/external/path/mmlandmarks-outputs
```

The public archive is large. From the official shard description, the compressed image/text archives are roughly 450 GB in total before allowing for extraction overhead, caches, checkpoints, and results. Confirm NSCC quota and scratch policy first; reserve substantially more than the compressed total. The released checkpoint alone is 3.2 GB. Do not place any of these resources inside this repository.

## 7. NSCC environment preparation

In a new VS Code SSH window, obtain this research branch first.

Fresh checkout:

```bash
git clone https://github.com/WENYU-003/cross-view-geolocalization-research.git
cd cross-view-geolocalization-research
git switch --track origin/research/mmlandmarks-data-download
git status --short --branch
```

Existing clean checkout:

```bash
cd /path/to/cross-view-geolocalization-research
git fetch --prune origin
git switch research/mmlandmarks-data-download 2>/dev/null || \
  git switch --track origin/research/mmlandmarks-data-download
git pull --ff-only origin research/mmlandmarks-data-download
git status --short --branch
```

First inspect the active server instead of assuming a scheduler, module name, CUDA version, or GPU:

```bash
nvidia-smi
python --version
df -h
quota -s 2>/dev/null || true
```

Create an isolated Python 3.10 or 3.11 environment using the environment manager actually available on NSCC. Install a PyTorch/torchvision build compatible with the reported driver and CUDA runtime first. Then install the pinned official package:

```bash
bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/fetch_official_sources.sh"

python -m pip install --upgrade pip
python -m pip install -r "$OFFICIAL_CODE_ROOT/requirements.txt"
python -m pip install -e "$OFFICIAL_CODE_ROOT" --no-deps
python -m pip install -r "$RESEARCH_ROOT/reproductions/mmlandmarks/requirements-compat.txt"
```

Do not copy a CUDA-specific PyTorch command from another server. Record the final output of:

```bash
python -m pip freeze
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

## 8. Data and checkpoint preparation

The official downloader at the pinned data-tool commit uses the retired
`/downloads/public/...` archive route. The independent compatibility downloader
in this repository uses the confirmed `/files/public/...` route and does not
modify the official checkout. Its fixed official manifest contains exactly 496
shards: Query 15, Index 200, and Train 281.

For the confirmed NSCC layout, use:

```bash
export RESEARCH_ROOT="$HOME/CVPR2027/cross-view-geolocalization-research"
export PAPER4_ROOT="$HOME/CVPR2027/paper4_MMLandmarks"
export DATA_ROOT="$HOME/scratch/datasets/MMLandmarks"
export CHECKPOINT_ROOT="$PAPER4_ROOT/checkpoints"
export CACHE_ROOT="$PAPER4_ROOT/cache"
export OUTPUT_ROOT="$PAPER4_ROOT/outputs"
```

Deploy only the maintained wrappers into the runtime workspace. This verifies
the official data-tool checkout is still at `25c3ba9` and does not move or edit
either official repository:

```bash
export PAPER4_ROOT="$HOME/CVPR2027/paper4_MMLandmarks"
bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/deploy_data_tools.sh"
```

Metadata first:

```bash
bash "$PAPER4_ROOT/scripts/download_metadata.sh"
python "$PAPER4_ROOT/scripts/check_dataset_layout.py" \
  --data-root "$DATA_ROOT"
```

The metadata-only check validates public CSV row/item counts, landmark ID
uniqueness, full-train cross-modal ID alignment, and the outdoor Ground subset
relationships. The outdoor subset is allowed to omit landmarks for which no
outdoor Ground image remains; it must not add a landmark or reference an image
outside that landmark's full Ground list. Metadata-only validation does not
prove image availability.

Download image/text shards only after Scratch quota is confirmed. Start with
three curl workers unless the bounded NSCC benchmark supports another setting.
`all` always executes Query,
Index, then Train; every rerun skips committed shards and resumes `.part` files:

```bash
export MML_TRANSFER_BACKEND=curl
export MML_PARALLEL=3
bash "$PAPER4_ROOT/scripts/download_dataset.sh" all

python "$PAPER4_ROOT/scripts/verify_dataset_download.py" \
  --data-root "$DATA_ROOT" \
  --plan all

python "$PAPER4_ROOT/scripts/check_dataset_layout.py" \
  --data-root "$DATA_ROOT" \
  --verify-files
```

The downloader writes transfer state, completion markers, and timestamped logs
only below `$DATA_ROOT/.mml-download/`. A marker is atomically written only after
the official MD5 matches and both TAR validation and extraction succeed. On an
extraction error the archive remains for diagnosis. With the default
`MML_KEEP_ARCHIVES=0`, a verified TAR is removed only after marker commit.

For a resumable CPU PBS job, copy the template as described above and submit one
stage at a time. The template deliberately contains no project, queue, or email:

```bash
cd "$PAPER4_ROOT"
qsub -v PAPER4_ROOT="$PAPER4_ROOT",DATA_ROOT="$DATA_ROOT",MML_PLAN=query,MML_TRANSFER_BACKEND=curl,MML_PARALLEL=3 \
  scripts/download_mmlandmarks_cpu.pbs
# After Query verifies, repeat with MML_PLAN=index, then MML_PLAN=train.
```

If PBS walltime expires, resubmit the same command. Completed markers are
skipped and incomplete `.part` transfers resume. The official TAR shards have
author-published MD5 files; metadata CSVs and the released checkpoint do not
have author-published checksums in the inspected archive.

### 8.1 Bounded NSCC download benchmark

Before the full dataset, run the CPU-only benchmark. By default it requests
8 MiB from each transfer: curl single connection, three parallel shards, six
parallel shards, plus one complete Query/Text shard (officially about 7 MiB)
with four aria2 connections. The aria2 test is refused unless a 1-byte Range
probe reports a total size no larger than 64 MiB.

```bash
cd "$PAPER4_ROOT"
qsub -v PAPER4_ROOT="$PAPER4_ROOT",OUTPUT_ROOT="$OUTPUT_ROOT",DATA_ROOT="$DATA_ROOT",MML_BENCH_SAMPLE_BYTES=8388608,MML_BENCH_ARIA2_CONNECTIONS=4 \
  scripts/benchmark_mmlandmarks_download.pbs
```

Temporary sample bytes exist only below `$DATA_ROOT/.mml-download/benchmark-samples/`
and are deleted at the end of the run. Each run writes `transfers.csv`,
`report.json`, available aria2 logs, and
`recommended.env` below `$OUTPUT_ROOT/download_benchmarks/<UTC timestamp>/`.
The recommendation policy does not simply select the largest concurrency:

- three curl shards require at least 15% improvement over single curl;
- six require zero failures and at least 20% improvement over stable three;
- aria2 requires zero failures, confirmed Range support, and at least 20%
  improvement over the best stable curl mode;
- an aria2 recommendation uses one shard at a time so connections are not
  multiplied across concurrent shards.

Review the report, then load only the three `MML_*` settings:

```bash
cat "$OUTPUT_ROOT/download_benchmarks/<run-id>/recommended.env"
set -a
source "$OUTPUT_ROOT/download_benchmarks/<run-id>/recommended.env"
set +a
```

`download_shards.sh` supports both selected backends while retaining the same
official MD5, TAR validation, extraction-status and atomic marker gates. Curl
parallelism is capped at six; total aria2 connections are capped at eight.

Checkpoint:

```bash
bash "$PAPER4_ROOT/scripts/download_checkpoint.sh"
```

The script records a local SHA-256 after transfer. That hash is useful for repeat transfers within this project, but it is not an author-verified checksum.

## 9. Smoke tests

### 9.1 Static source and configuration audit

```bash
python "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/verify_official_source.py" \
  --code-root "$OFFICIAL_CODE_ROOT" \
  --data-repo "$OFFICIAL_DATA_REPO" \
  --config-dir "$RESEARCH_ROOT/reproductions/mmlandmarks/configs"
```

### 9.2 Dataset loading precondition

Run the metadata check, then the full `--verify-files` check. Only after both pass should an official DataLoader be started.

Load exactly one small batch through the official `MMLDataset`, transforms, tokenizer, and collator:

```bash
python "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/smoke_dataloader.py" \
  --official-code-root "$OFFICIAL_CODE_ROOT" \
  --data-root "$DATA_ROOT" \
  --cache-root "$CACHE_ROOT" \
  --batch-size 2 \
  --num-workers 0
```

This is a loading/shape test only. It does not train or evaluate a model.

### 9.3 Model initialization and synthetic forward

This downloads/caches the official CLIP backbone and therefore belongs on NSCC, not the local Mac:

```bash
python "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/smoke_model_forward.py" \
  --official-code-root "$OFFICIAL_CODE_ROOT" \
  --cache-root "$CACHE_ROOT" \
  --device cuda \
  --batch-size 2
```

After downloading the released checkpoint, repeat with:

```bash
python "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/smoke_model_forward.py" \
  --official-code-root "$OFFICIAL_CODE_ROOT" \
  --cache-root "$CACHE_ROOT" \
  --checkpoint "$CHECKPOINT_ROOT/125849_GSTC_textfirst_losscomplete_bs512_lr0.0001_ep20/weights_best.pth" \
  --device cuda \
  --batch-size 2
```

The required success conditions are finite `[B, 512]` outputs for G/S/T/C, finite complete and Ground-centric losses, and no checkpoint missing/unexpected keys.

## 10. Official checkpoint evaluation

Use a small scheduler allocation only after recording the real NSCC GPU and memory. The committed PBS template is CPU-only and applies only to data download; no GPU queue or training scheduler settings are assumed.

```bash
export CHECKPOINT_RUN_ID=125849_GSTC_textfirst_losscomplete_bs512_lr0.0001_ep20

bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/run_eval.sh" \
  G2S "$CHECKPOINT_RUN_ID"
bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/run_eval.sh" \
  S2G "$CHECKPOINT_RUN_ID"
```

Start with a conservative evaluation batch size if GPU memory is unknown:

```bash
export BATCH_SIZE=8
```

Evaluation writes aggregate JSON plus per-query retrieval/prediction CSVs beneath `OUTPUT_ROOT/<direction>/`. Preserve command, environment, checkpoint local SHA-256, sample counts, logs, and outputs together.

## 11. Baseline training commands

The first scientific comparison is G+S versus G+S+C. Do not begin full training until the released-checkpoint evaluation has passed.

```bash
bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/run_train.sh" \
  "$RESEARCH_ROOT/reproductions/mmlandmarks/configs/table6_gs.yaml"

bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/run_train.sh" \
  "$RESEARCH_ROOT/reproductions/mmlandmarks/configs/table6_gsc.yaml"
```

The preserved secondary controls are:

```bash
bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/run_train.sh" \
  "$RESEARCH_ROOT/reproductions/mmlandmarks/configs/table6_gst_random.yaml"

bash "$RESEARCH_ROOT/reproductions/mmlandmarks/scripts/run_train.sh" \
  "$RESEARCH_ROOT/reproductions/mmlandmarks/configs/table6_gstc_random.yaml"
```

The paper used one NVIDIA H100 and batch size 512. The available NSCC GPU model/memory is unknown. A reduced batch size changes optimization and is not a protocol-equivalent reproduction unless gradient accumulation or another controlled equivalence is established and documented. Do not silently change it.

## 12. Confirmed, locally tested, and pending

### Source-confirmed

- public model, Dataset/DataLoader, transforms, projection heads, losses, training and three evaluation entry points;
- G/S/T/C selection and complete/Ground-centric objectives;
- dataset split metadata, downloadable shards, per-shard MD5 files, and licenses;
- one downloadable official checkpoint and its stated configuration;
- Table 6 values and row switches listed above.

### Locally checked

- pinned Git commit identities and clean official checkouts;
- Python syntax compilation for the official code;
- shell syntax for the official downloader and our wrappers;
- mocked download recovery tests covering marker skip, corrupt partial recovery,
  invalid TAR retention, and parallel failure propagation;
- synthetic metadata tests covering a valid smaller outdoor subset, unknown and
  duplicate landmark IDs, illegal image references, empty image lists, and
  preservation of referenced-file checks;
- static architecture/config/source contract checks;
- no data, checkpoint, pretrained model, or GPU run was performed.

### NSCC-reported completed

- Query 15/15, Index 200/200, and Train 281/281 completion markers;
- 496/496 total markers, zero partial transfer files, and download-state check passed;
- official checkpoint download completed;
- CLIP model and tokenizer downloaded and loaded with `CLIP_DOWNLOAD_OK`;
- metadata inspection found full Ground 17,557 unique landmarks and the outdoor
  subset 17,362 unique landmarks, with 195 removed, zero unexpected IDs, zero
  empty subset rows, and 259,451 subset Ground references.

These items are recorded from the NSCC output supplied on 2026-12-09. The full
CSV-to-file validation has **not** passed yet: its previous run stopped on the
old validator's incorrect equal-row assumption and must be rerun with this fix.

### NSCC required

- fixed metadata-relationship check and complete `--verify-files` validation;
- DataLoader sample load;
- MMCLIP initialization and synthetic forward;
- released checkpoint key compatibility and official evaluation;
- batch-512 memory feasibility and full baseline training.

### Unconfirmed or unavailable

- exact original environment lock and hardware/runtime details beyond the paper's H100 statement;
- immutable Table 6 per-row configs, logs, random seeds beyond public defaults, and checkpoints;
- official checksum for the released checkpoint and metadata CSVs;
- whether every paper run used the public code's default GPS initialization;
- repeated-seed variance and statistical significance of Table 6 differences;
- absence of any private preprocessing beyond the released dataset artifacts cannot be proven solely from public files.

## 13. Difference from the official implementation

This repository does **not** change MMCLIP architecture, losses, metrics, or evaluation definitions. It adds only:

- fixed-revision source acquisition;
- external path and storage controls;
- Table 6 reconstruction templates;
- metadata/file-layout validation;
- model-contract smoke testing;
- wrappers for official train/evaluation entry points;
- a corrected-URL, resumable, MD5-gated shard downloader and PBS CPU template;
- explicit evidence and reproducibility boundaries.

Any future compatibility patch must be stored separately, justified against a concrete failing environment, and rechecked against the unmodified pinned source.
