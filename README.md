# PaperForensics V14

理工科论文科研诚信初筛工具，支持 PDF、图表、实验数据与参考文献核查。可用于定位需要人工复核的线索，不能据此认定学术不端。

[Skill 指令](SKILL.md) · [使用指南](GUIDE.md) · [示例](examples/) · [测试](tests/)

本地使用请按下方 Quick start 启动，在浏览器打开 `http://127.0.0.1:8765`。请勿将未公开稿件、原始数据或含有敏感信息的报告提交到公开仓库。

Local evidence review for scientific papers. Flags are prompts for verification. Never infer intent from numerical differences or image similarity.

## Quick start
Use Python 3.11 or 3.12. From the extracted directory on Windows run

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\desk.py
```

On macOS or Linux run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/desk.py
```

Open http://127.0.0.1:8765 in the same computer's browser. Stop with Ctrl+C. Use a private machine and an isolated environment. Keep the service on loopback. The desk processes submitted content in memory, makes no external API calls and accepts up to 30 MB combined. Reports can contain sensitive data.

## Demo
Choose 数据与代码. Select examples/values.csv and examples/analysis.py. Set the column to value, mean to 2 and tolerance to 0. Expect agreement. Change the reported mean to 3 to see the discrepancy. Python source is parsed, never executed. Call names cannot establish data flow, filtering or equivalence. Standard deviation uses n minus one.

Choose 论文 PDF for page-linked text candidates and simple t, F and Pearson r checks. Check direction, adjustments and rounding against the paper. Scans, complex layouts, equations split across lines and mathematical notation require manual review. Choose 图片比对 for two separate panels. Remove shared labels first. Export HTML with 导出 HTML. Batch PDF, DOI lookup and engineering checks are command-line features documented in SKILL.md.

## Reproduce
Run from the root with the environment active. Use new output directories. Public PDF inputs are not redistributed.
```sh
python tests/blind.py prepare eval 523901
python tests/blind.py predict eval
python tests/blind.py score eval
python scripts/review.py run tests/engineering.json engineering
python tests/papers.py papers paper-results.json
```
Save publisher PDFs as papers/0247416.pdf, papers/0241351.pdf and papers/0010442.pdf from [study A](https://doi.org/10.1371/journal.pone.0247416), [study B](https://doi.org/10.1371/journal.pone.0241351) and [study C](https://doi.org/10.1371/journal.pone.0010442). The test checks one numerical anchor per PDF. It does not measure extraction recall. Study A uses a one-tailed test for the reaction-time comparison on page 10.

Seed 523901 yielded 24/24 detected synthetic pairs and one false alarm among 24 controls with shared text. Future evaluations should use a fresh seed and independently labeled real panels. See tests/run.py for the earlier BioFors regression cases. Before public release, choose a license, review dependency licenses and exclude private manuscripts, results and local settings.

## V6 checks
Open 公式验证 and paste examples/identities.txt. Use explicit multiplication, plain decimal numbers, real scalar variables and powers from 1 through 8. The checker compares exact rational polynomials after cross multiplication on the shared domain. Domain constraints are retained. Equations defining a variable, special parameter relationships, matrices, units and physical models need separate review. A nonidentity is not a finding about a paper.

Open 预测复算 and select examples/predictions.csv. Choose F1, reported 0.667, tolerance 0.0005. Expect agreement and one shared train/test ID. With examples/regression.csv select RMSE, 2.887 and 0.0005. UTF-8 columns actual and predicted are mandatory. Optional split uses train/test and defaults to test. Optional sample_id enables duplicate checks. Test rows are weighted equally. Class labels must be 0 or 1, positive class 1. No probability threshold or imputation is applied. Results describe the supplied predictions only. They do not establish their provenance, split independence or training reproducibility.

Run python tests/verification.py for the 17 V6 unit tests. Use the synthetic examples for demonstrations and keep private data outside the repository.

## V7 evidence reports

Use the four new tabs or run the commands from the project root. The included samples are synthetic. Reports label evidence and keep input hashes for single checks. For very long scans, split inputs to keep PDF exports under 400 records and each field below 1100 characters.

```sh
python scripts/evidence.py units dimensions.pdf examples/units.txt
python scripts/evidence.py series signals.pdf examples/signals.csv
python scripts/evidence.py graph relations.pdf examples/network.json
python scripts/evidence.py curves curves.pdf examples/curve0.png examples/curve1.png
python tests/evidence_checks.py
python tests/demo7.py demo.pdf
```

- Dimensions. One line per equation, with source locator, equality and variable declarations separated by vertical bars. Use explicit products and SI units, 1 for dimensionless values and integer exponents. No conversion factors are checked.
- Series. Numeric UTF-8 CSV, 12 to 50000 rows and up to 16 columns. Exclude row IDs. Exact repeated six-point windows, constant increments and absolute Pearson correlations at least 0.995 prompt review. These are not statistical tests for fabrication.
- Relations. Provide stable author IDs, paper IDs, cited paper IDs and dataset IDs. Links are supplied, never inferred from author names. Large graphs with more than 20 items per column or labels over 18 characters return the edge list only.
- Curves. Use two dark single traces on light backgrounds with identical axis ranges, without ticks or grid lines. The overlay normalizes panel dimensions. Strong median grayscale jumps can arise from labels, divisions or normal composition. The tool cannot establish that a patch was pasted. No real-world detection rate is claimed.

## V8 offline PDF triage
Run python scripts/auto.py examples/sample8.pdf screening.pdf or open the first tab of the desk. The PDF contains synthetic discrepancies for testing. Automatic triage reads the text layer, checks common t, F and Pearson r expressions and selected engineering patterns, and compares up to eight unique readable embedded bitmaps (96 px minimum side, at most 6 MP, resized to at most 640 px on the longest side). Repeated object IDs, possible matches and keyword hints need manual review. No external API calls, automatic model training or OCR of entire scans. Up to 300 prioritized entries and five cropped examples of selected damaged F expressions are shown. Never interpret omissions as evidence of integrity.

The 工程图 tab accepts one cropped image. Try examples/scope.png with 10 ms across the full width (500 Hz), examples/scale.png with 2 micrometers (20 nm per pixel) and examples/labels.png with optional Tesseract and English language data on PATH. OCR reads explicit R, C and L labels only. No circuit topology reconstruction. Use one saturated periodic trace without overlays, or one bright/dark rectangular scale bar near the bottom. Confirm every calibration. Engineering text examples use T=2 ms, f=750 Hz and 2theta=60 deg, lambda=0.154 nm, d=0.154 nm. RC calculations assume an isolated first-order filter.

### Reproducibility
Run python tests/auto_checks.py. Fixtures can be regenerated with python tests/fixtures8.py. For each seven-digit code in tests/anchors8.json, save the PDF from https://doi.org/10.1371/journal.pone.CODE as papers/CODE.pdf. Manuscripts are not bundled. Run python tests/holdout8.py papers results.json then python tests/demo8.py papers results.json demo.pdf. Initial results are in tests/initial8.json. The ten papers were selected for a reported F(1,23) result. Five anchors matched directly. Five had damaged text symbols. A post-test warning and crop feature covers those failures without changing the original scores. This small, selected regression set does not measure misconduct, real image accuracy, full-paper recall or specificity.

## V9 validation snapshot

The V8 detector is unchanged. The 300 PLOS ONE PDFs are not bundled. See benchmark/papers.json for individual records and benchmark/summary.json for totals. Group A uses selected [Retraction Watch](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) reasons including plagiarism. B uses language suggesting inadvertent errors in correction notices. C uses early 2018 [Europe PMC](https://europepmc.org/) records screened for linked updates. Check notices at [PLOS ONE](https://journals.plos.org/plosone/). Group membership does not establish intent or the absence of errors. Versions, selection and publication years differ. The sample was not preregistered or fully blinded. Treat alert counts as review workload. Image pair agreement does not validate a specific region.

Run from the package directory. The first command needs only Python. For the next two, put independently acquired PDFs in a flat directory with lowercase .pdf extensions and use the detector dependencies.

```sh
python scripts/benchmark.py summary
python scripts/benchmark.py score local_pdfs --results outputs --jobs 2
python scripts/benchmark.py join --results outputs
```

Join reports missing hashes and changed observations and exits nonzero for either. A revised PDF may have the same DOI and a different hash. Keep these separate. To rebuild the original offline index, substitute the UTF-8 contents of benchmark/papers.json for DATAHERE in benchmark/index-template.html, escaping each less-than character as \u003c. The template's explanatory text applies only to the original snapshot.

## V10 review

Run single-paper screening via the desktop interface or scripts/auto.py. The original V9 score command keeps the earlier detector. For a new label-free run and a separate cross-document comparison use:

```sh
python scripts/benchmark.py score local_pdfs --results fresh10 --v10
python scripts/regions.py fresh_review paper1.pdf paper2.pdf --limit 8
python tests/check10.py
```

Use new output directories. The cross-document command writes review.html and matches.json. Each point contains x,y on the left and x,y on the right, in resized bitmap pixels. Each document lists the first page of each selected object, its xref, width and height. Each distinct PDF contributes up to 8 readable images by default (1–24 allowed, short side at least 96 pixels, at most 6 million pixels, resized to at most 800 pixels on the long side). The run accepts up to 1500 pairs. No search of outside papers, vector panels or within-image cloning. Shared embedded objects have only one page reference.

Sparse SIFT transforms below 30% inliers need at least 12 inliers and 8 distinct positions whose high-pass patches have normalized correlation above 0.72. Matches confined to an outer fifth and under 15% area, or with over 82% near-black/white pixels in a bounding box, are routed for background review. This can include genuine scientific content. Inspect both groups. These are provisional heuristics. Numeric parsing adds z, chi-square with one explicit df, scientific e notation, <= and >=. Verify original symbols, tails, corrections and test family.

For independent validation, hold back new papers by discipline, keep related papers in one split and freeze the detector before revealing labels. Have reviewers annotate particular image pairs and applicable tests without seeing outputs. Resolve disagreements separately. Report misses, insufficient coverage, background routing and false alerts by discipline, retaining denominators. V9 papers and synthetic controls are development material.

## V11 optional local checks

Use a new destination on each run. The desktop and automatic PDF workflow still use V10. Run these additional tools on extracted panels.

```sh
python scripts/inspect11.py clone texture.png new_match
python scripts/inspect11.py curve changed.png new_trace --axes 0 10 0 10 --rgb 0A5AD2 --second line.png --raw raw.csv --tol 0.1
python tests/check11.py
```

The portable archive includes these synthetic inputs in examples/v11. Input images must have sides of at least 48 px and at most 8 million pixels total. Clone detection uses SIFT mutual matches separated by at least 20 working pixels, a 0.74 ratio test, similarity transforms and texture checks. It reports the first group with at least eight distinct pairs and sufficient spread. Coordinates are x,y,x2,y2 from the top left in original pixels. Small, low-texture, mirrored and heavily edited copies can be missed. The outlines are approximate. Repetitive structures can match legitimately.

For curves, crop exactly to the plot boundaries. Use increasing linear axes and a single dark trace or a specified RGB color (per-channel tolerance 40). Both images must use identical axes and color selection. Ambiguous columns are left blank. At least 85% of columns must be readable and long gaps cause rejection. The optional UTF-8 x,y CSV requires strictly increasing x. Reference values are linearly interpolated over the source range only. Verify sampling gaps, y units, resolution and uncertainty before choosing an absolute tolerance. Shape screening requires at least 80% overlap, r ≥ .99 and first-difference r ≥ .85. A null result is indeterminate. Inspect the overlay for selection errors.

### External image evaluation

[Emulated-Inc/copymove](https://huggingface.co/datasets/Emulated-Inc/copymove/tree/8a247675d5b11ac4547971850c65a1632fb134ee/data), CC BY-SA 4.0. Derived labels in benchmark/clone11.json are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Labels reduced to presence and paired-point counts, predictions added. No source images included. Python 3.12.16, OpenCV 5.1.0. From the sorted list of 4174 train/*.png names relative to data, random.Random(11128).sample(names,80) selected the cases before predictions. Write the keys of clone11.json's rows in order, one per line, to ids in a fresh copy of data containing the selected train files, SHA256SUMS and train.csv. Run:

```sh
python tests/eval11.py predict data
python tests/eval11.py evaluate data
```

Only evaluate reads the labels. This is a label-separated sample from the public training split, not a hidden test set or a multidisciplinary paper study. 13 TP, 30 FN, 27 TN, 0 FP, 5 positive and 5 negative skips. Seven unsupported images and three with insufficient features. 13 alerts had at least four matched pairs with both ends in a single annotated instance. This does not establish pixel-accurate segmentation. No subsequent tuning should be validated on these same cases.

## V12 within-image screening

```sh
python scripts/pdf12.py paper.pdf new_folder --limit 8
python scripts/clone12.py panel.png another_folder
python tests/check12.py
```

The PDF command is an additional pass. Read report.html and results.json. It attempts the first 8 size-eligible distinct embedded images by default (1–48), records repeated page references and reports failures. It does not rasterize vector figures or evaluate the displayed clipping of an object. Single-image output uses evidence.png and result.json. Inputs need a minimum side of 32 px and at most 16 million pixels. Neither command uploads data. Existing desktop, statistics and cross-document commands are unchanged.

V12 first calls the V11 keypoint detector. On unmatched images it inspects the most variable channel at up to 1600 and 800 px, tests ordinary and mirrored proposals and refines 14, 20 and 32 px windows. It checks texture, local correlations and a small neural classifier with 8 features and 16/8/4 hidden units trained on 4,800 synthetic pairs. This is a filter for candidate patches. Its margin is uncalibrated. Weights in scripts/patch12.json need no extra runtime library. Optional retraining uses scikit-learn 1.8.0 and python tests/train12.py new_weights.json. The evaluation compares the full pipelines and cannot attribute a gain to the network alone. Local point coordinates are a 4 by 4 window grid, not independently detected correspondences. Verify candidates against the underlying figure.

### Paired external test

Same Emulated-Inc/copymove revision and CC BY-SA 4.0 attribution as V11. The derived labels and annotated results in benchmark/v12 are shared under CC BY-SA 4.0. Exclude the original 80 file names from the sorted train list. Use random.Random(12128).sample(remaining,120). The sample is disjoint by SHA-256 from V11 development data. Related images or papers could still occur. Use the V11 data layout with benchmark/v12/ids and an empty output location for prediction files in data. Run predictions for both versions before evaluating either.

```sh
python tests/eval12.py predict data 11
python tests/eval12.py predict data 12
python tests/eval12.py evaluate data 11
python tests/eval12.py evaluate data 12
```

120 images included 66 positives and 54 negatives. V11 had 16 hits, 1 false alert and 10 skips. V12 had 36 hits, 5 false alerts and 1 skip. Among the 110 mutually scored, V11 detected 16/61 with 1/49 false alerts, V12 detected 31/61 with 3/49 false alerts. Scored-image rates omit skips. The mask count is descriptive only, since local grid points differ from V11 keypoints. The results miss the development targets. Do not reuse these images as a blind test. The public training split provides no independent multidisciplinary paper-level evaluation.

## V13 multi-region review

Run the additional PDF pass in a new folder or examine a single unaltered panel.

```sh
python scripts/pdf13.py paper.pdf pdf_output --limit 8
python scripts/clone13.py panel.png panel_output
python tests/check13.py
```

The existing desktop interface and earlier commands remain available. The new PDF report uses relative links. Keep its directory intact and protect the extracted images like the paper itself. PDF processing attempts 1–48 distinct size-eligible embedded objects, default 8. Reused objects retain all referencing pages. References can include hidden, clipped or transparency-related content. Check the displayed page. No rasterization of vector artwork or OCR is performed here.

Each input produces a same-sized mask.png (white marks candidate pixels), overlay.png and result.json. The mask is a union of estimated regions. Each group can span both sides of a match. The keypoint box represents one side in source pixels. Window centers use the stated working size and a top-left origin. The detector fits one keypoint transformation and tests up to five ranked local proposals per scale, with at most six retained groups. Geometrically overlapping matches are merged by retaining the first. Opposite-direction copies, small areas, large rotations or reflected material may be missed. Neither direction nor intent follows from the match.

The local classifier uses 48 randomized trees trained on scientific image correspondences, using the 80 and 120 previous development images. Of those, 191 produced 4,042 candidate patches including 576 pairs whose centers were in one annotated instance. A vote is a thresholding aid, not a calibrated probability. The mask uses local correlations of high-frequency texture, registration, connected components and inverse mapping. Background-like suggestions under secondary are retained for manual review and excluded from the primary mask. Repeated text, maps, charts, scales, symmetry, natural textures and common controls need context.

The same source, attribution and CC BY-SA 4.0 terms as the V11 section apply to derived labels in benchmark/v13. V13 uses the same public training split, excluding all previous 200 names and checking SHA-256 uniqueness. Sample with random.Random(13128).sample(sorted(remaining),180). No document-level independence is implied. Place the benchmark/v13/ids file at data/ids alongside train/, train.csv and SHA256SUMS. Use a fresh data folder.

```sh
python tests/eval12.py predict data 12
python tests/eval13.py predict data
python tests/eval13.py evaluate data
```

V13 predictions include binary mask hashes. Evaluate only after both runs. Positive-image IoU compares the union of predicted pixels to the union of labeled regions, including both sides where annotated. Misses score zero. No image with a secondary suggestion alone counts as a primary hit. Keep that distinction when reporting review burden. For optional retraining only, install scikit-learn 1.8.0 and use python tests/train13.py newcache.json newmodel.json dev80 dev120 with the two earlier data folders and their respective ids. Never retrain on the reported evaluation set to claim independent results.

## V14 combined review

Use a different new output folder for each run. Each mode produces report.html and review.json. Keep image subfolders with PDF reports and protect extracted content. The separate desktop workflow is unchanged.

```sh
python scripts/review14.py pdf paper.pdf figure_review --limit 8
python scripts/review14.py data channels.csv data_review
python scripts/review14.py refs metadata.json reference_review
python tests/check14.py
```

For PDF inputs this runs both within-image checks, not cross-document matching. The first two pages suggest discipline-specific checks. A single plausible nearby caption below a bitmap can supply keywords. Otherwise simple edge, contrast and background rules are used. Confirm every association on the rendered page. No vector or hidden-layer analysis. A matched pair counts toward overlap only if both endpoints lie on the V13 union mask. At least four and half of V12 pairs are required. V12 window points are synthetic grid positions. The two methods share components. Image-level agreement does not establish matching events. The union of primary alerts is the high-recall screen. Secondary leads must be tracked separately.

Data input is UTF-8 CSV with 1–16 unique column names and 12–50,000 finite numeric rows, absolute values up to 1e60. Supply evenly sampled comparable channels, without timestamps. Baseline sequence checks are followed for 40+ rows by second differences, approximately eight disjoint blocks of differences (minimum target length 12), a maximum/minimum standard deviation ratio over 8 and a channel-pair absolute correlation threshold of .985 over lags −4 through 4. These heuristic maxima are not significance tests. A derivative can contain real signal, artifacts or common processing.

References mode reads an offline list of records produced by scripts/batch.py crossref approved.csv metadata.json. The latter is a separate online operation for approved public DOIs only. Local input fields doi,location,title may also include claim,excerpt. The metadata fetch sends only the DOI as a URL path parameter. Verified title similarity below .80 is flagged. Check notice direction. Literal number and phrase comparisons do not establish entailment. Check the actual source, units, scope, translation and quotation boundaries. Missing or stale metadata cannot establish invention.

### Evaluation
Same Emulated-Inc/copymove revision, attribution and CC BY-SA 4.0 terms as V11. For benchmark/v14 remove 380 previous names, sort and sample 100 with random.Random(14128).sample. Use the prior data layout and the V14 ids file. Run python tests/eval14.py predict data and then python tests/eval14.py evaluate data. Hashes are distinct from earlier images. Related publications are possible. No caption or discipline is provided in the image-only sample. Both versions skipped three negatives. V12 alone hit 35/60 with 2/37 false alerts. V13 alone hit 32/60 with 0/37 false alerts. Their union hit 37/60 with 2/37 false alerts. The nine previous PDFs were reused for a routing smoke test limited to two eligible objects per paper. This does not measure classification accuracy or paper-level detection.
