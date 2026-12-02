# BOLTRA v1.0.1

<img width="1983" height="793" alt="boltra-logo" src="https://github.com/user-attachments/assets/4772ab8a-9cbe-4e91-940b-5cf81e0fad53" />

**BOLTRA - BoltzGen Orchestration Layer for Targeted design and Results Analysis**
is an independent, menu-driven companion to BoltzGen. It converts common design
questions into validated BoltzGen specifications, manages interrupted projects,
and turns output metrics into traceable candidate-selection reports.

BOLTRA does not replace BoltzGen and does not contain its models. It calls the
locally installed BoltzGen command-line interface and preserves the native
specification and result files.

## Supported workflows

| Mode | BOLTRA guidance |
|---|---|
| Peptide | Linear or head-to-tail cyclic binders with selectable length |
| Cyclotide | Six-loop cystine-knot notation and explicit disulfide topology |
| De novo protein binder | Target chain, binding site, and binder-length range |
| Protein redesign | Selected-residue redesign with fixed structural context |
| Small-molecule binder | CCD code, SMILES, or a complete ligand structure file |
| Nanobody | Dynamically discovered BoltzGen VHH templates or a custom framework |
| Antibody | Dynamically discovered BoltzGen Fab templates or a custom framework |

All structure-guided modes support conversion between PDB/mmCIF author residue
identifiers and the indices required by BoltzGen. For mmCIF inputs, BOLTRA records
both author and label chain identifiers and preserves compatible label-sequence
indices rather than assuming that resolved residues form an uninterrupted numeric
series.

## Requirements

- Linux workstation
- Python 3.11 or newer; Python 3.12 is recommended
- BoltzGen 0.3.2 and its downloaded model/data artifacts (the tested and currently
  supported upstream version)
- NVIDIA GPU and CUDA-capable BoltzGen environment for practical design runs
- Adequate disk space, system RAM, and swap for the requested scale

See [TUTORIAL.md](TUTORIAL.md) for a beginner-oriented installation guide,
hardware checks, scaffold setup, and seven complete worked examples.

## Quick installation

After installing BoltzGen in a dedicated Conda environment, extract this release
and install BOLTRA into the same environment:

```bash
conda activate boltzgen
cd /path/to/boltzgen-workbench
python -m pip install -e .
hash -r
python -c "import boltzgen_workbench; print(boltzgen_workbench.__version__)"
boltra
```

The version check should print `1.0.1`. The historical `boltz-workbench` command
is retained as a compatibility alias.

## Main menu

```text
(1) Create a guided design or redesign project
(2) Open a project: inspect status or resume
(3) Perform post-design analysis
(4) Analyze archived metric tables
(5) Exit
```

Every new project contains a copied input structure when applicable, a readable
`design_specification.yaml`, metadata, residue-mapping records, and a dedicated
`boltzgen_output` directory after execution begins. BOLTRA validates generated
specifications with `boltzgen check` before offering to run them.

## Recovery and resource safety

BOLTRA inspects expected stage artifacts and resumes from the first incomplete
stage using BoltzGen's reuse mechanism. Existing files are preserved, although a
partially completed stage may be repeated because recovery is stage-aware rather
than a checkpoint inside an individual GPU operation. When BoltzGen can recognize
completed candidate-level analyses, it may skip them within the resumed stage.

Before new and resumed runs, BOLTRA reports available RAM, swap, project-disk space,
and the detected BoltzGen version. BOLTRA v1.0.1 warns when the detected version
differs from BoltzGen 0.3.2 because command, schema, stage, and output compatibility
cannot be assumed across upstream releases. It uses zero separate data-loader
workers by default to limit peak host-RAM use. Advanced users may override this
deliberately:

```bash
BOLTRA_NUM_WORKERS=1 boltra
```

After execution, BOLTRA distinguishes stage completeness from native filtering or
deduplication. An analysis stage with 19 of 20 expected candidate artifacts is
incomplete. By contrast, a complete 20-candidate analysis may legitimately yield
fewer final ranked rows when BoltzGen removes duplicate designs during native
filtering. BOLTRA reports these cases separately so that native deduplication is not
misclassified as an interrupted analysis.

## Post-design analysis

BOLTRA discovers numerical columns from the actual BoltzGen metrics table and
shows each metric's minimum, median, maximum, and optimization direction. A user
chooses one central threshold plus optional supporting thresholds. BOLTRA keeps
custom selection separate from BoltzGen's native `pass_filters` decision.

Each named analysis produces:

- complete screened and selected-candidate CSV files;
- custom-only, native-only, both-pass, and neither classifications;
- PNG, SVG, and PDF scatter plots with scalable numeric labels;
- figure captions and a machine-readable JSON summary;
- Markdown and HTML scientific reports;
- grouped candidate structures when source structures can be located.

Thresholds are project-specific screening choices, not universal biological
cutoffs. Computational prioritization does not replace experimental validation.
BOLTRA blocks project-level analysis when its artifact audit identifies an
incomplete configured stage. Resume the project through menu option 2 before
interpreting its final metric table.

## Retrospective analysis of archived metric tables

Menu option 4 accepts one or more compatible BoltzGen metric CSV files without
requiring their original candidate structures. BOLTRA preserves each source file,
source-run label, and original identifier, then creates a unique `analysis_id` such
as `run_1::design_spec_00`. Input files are never modified.

Users may define multiple named screening profiles with strict or inclusive
operators (`>`, `>=`, `<`, `<=`). Profiles may also record explicit candidate
inclusions, but every included analysis ID and its reason are written to the
configuration and report. Outputs include the consolidated classification table,
per-profile counts, profile-overlap matrix, metric summaries, and machine-readable
screening definitions. This route validates metric ingestion, screening logic, and
classifications; structure copying is unavailable when the corresponding structure
files are absent.

## Reproducibility and validation evidence

BOLTRA records commands, timestamps, software versions, platform/GPU information,
effective worker settings, and execution outcomes in
`boltra_execution_log.jsonl`. Scaffold files selected from BoltzGen are copied into
the project so later changes to the installed template collection do not alter an
existing specification.

The accompanying Zenodo dataset contains two complete seven-mode pilot sets with
20 designs per mode, giving 14 projects, 280 generated structures, and 280 unique
metric-bearing records. The first set contains four recovered projects whose
initial analysis stages stopped at 19/20 records. The independent second set uses
alternative targets, a SMILES-defined ligand, a different redesign target, and
alternative nanobody and antibody scaffolds. The deposit also contains residue-
mapping and recovery evidence and a retrospective 200-record analysis that
reproduces a previously reported screening outcome. Its Zenodo description,
machine-readable file inventory, and SHA-256 manifest document the archive.

## Development and tests

```bash
python -m pip install -e '.[test]'
python -m pytest
```

The v1.0.1 regression suite contains 48 passing tests covering specification
generation, PDB/mmCIF residue mapping with gaps and insertion codes,
status/recovery logic, incomplete-output analysis safeguards, native-deduplication
status handling, single-project and multi-table metric analysis, source-aware
identifiers, dynamic scaffold discovery, compatibility warnings, and ligand-file
validation. Model checkpoints and large structures are not bundled with the
software release.

## Scope and independence

BOLTRA was independently implemented against the public BoltzGen CLI, schema,
examples, and output formats. It contains no Tamarind Bio code, assets, or user
interface. BoltzGen is a separate dependency and should be cited alongside BOLTRA
in scientific work.

## Citation and license

Citation metadata are provided in [CITATION.cff](CITATION.cff). Until the BOLTRA
article is published, cite the BOLTRA software release and the accompanying Zenodo
dataset. BOLTRA is distributed under the [MIT License](LICENSE).

## Zenodo dataset

Durojaye, O. A., Baammi, S., Moussaoui, M., EL HADAD, S. E., Alimoussa, L.,
Benhida, R., & Daoud, R. (2026). *BOLTRA functional and robustness pilot dataset:
multi-class biomolecular design, recovery, and post-design analysis* [Data set].
Zenodo. https://doi.org/10.5281/zenodo.24749914

The concept DOI https://doi.org/10.5281/zenodo.22872771 resolves to the latest
published version of the dataset.
