from pathlib import Path

import pandas as pd
import pytest

from boltzgen_workbench.retrospective import (
    MetricTable,
    ScreeningProfile,
    ScreeningRule,
    analyze_metric_tables,
    consolidate_metric_tables,
)


def _write_table(path: Path, rows: list[dict]) -> None:
    pd.DataFrame(rows).to_csv(path, index=False)


def test_multiple_tables_preserve_provenance_and_resolve_identifier_collisions(tmp_path: Path):
    run_1 = tmp_path / "run_1.csv"
    run_2 = tmp_path / "run_2.csv"
    rows = [
        {"id": "design_00", "design_ptm": 0.81, "complex_pde": 1.0},
        {"id": "design_01", "design_ptm": 0.70, "complex_pde": 1.2},
    ]
    _write_table(run_1, rows)
    _write_table(run_2, rows)

    frame = consolidate_metric_tables([
        MetricTable(run_1, "run_1"), MetricTable(run_2, "run_2")
    ])
    assert len(frame) == 4
    assert frame["original_id"].nunique() == 2
    assert frame["analysis_id"].nunique() == 4
    assert set(frame["analysis_id"]) == {
        "run_1::design_00", "run_1::design_01",
        "run_2::design_00", "run_2::design_01",
    }


def test_named_profiles_support_strict_rules_exceptions_and_overlap(tmp_path: Path):
    run_1 = tmp_path / "run_1.csv"
    run_2 = tmp_path / "run_2.csv"
    _write_table(run_1, [
        {"id": "boundary", "design_ptm": 0.85, "complex_pde": 1.00008,
         "design_ipsae_min": 0.03},
        {"id": "strict", "design_ptm": 0.84, "complex_pde": 0.95,
         "design_ipsae_min": 0.04},
    ])
    _write_table(run_2, [
        {"id": "low", "design_ptm": 0.79, "complex_pde": 0.90,
         "design_ipsae_min": 0.01},
        {"id": "interface", "design_ptm": 0.82, "complex_pde": 1.20,
         "design_ipsae_min": 0.03},
    ])
    profiles = [
        ScreeningProfile(
            "global_confidence",
            (ScreeningRule("design_ptm", ">", 0.8),
             ScreeningRule("complex_pde", "<=", 1.0)),
            ("run_1::boundary",),
            "Prespecified PDE boundary exception",
        ),
        ScreeningProfile(
            "interface_confidence",
            (ScreeningRule("design_ptm", ">", 0.8),
             ScreeningRule("design_ipsae_min", ">", 0.02)),
        ),
    ]
    output = tmp_path / "result"
    summary = analyze_metric_tables(
        [MetricTable(run_1, "run_1"), MetricTable(run_2, "run_2")], output, profiles
    )
    assert summary["total_records"] == 4
    assert summary["profiles"][0]["strict_intersection_count"] == 1
    assert summary["profiles"][0]["final_selected_count"] == 2
    assert summary["profiles"][1]["final_selected_count"] == 3
    assert summary["profile_overlap_counts"]["global_confidence"]["interface_confidence"] == 2
    assert (output / "consolidated_profile_classifications.csv").is_file()
    assert (output / "screening_profiles.json").is_file()
    assert (output / "retrospective_summary.json").is_file()


def test_mismatched_metric_table_schemas_are_rejected(tmp_path: Path):
    first = tmp_path / "first.csv"
    second = tmp_path / "second.csv"
    _write_table(first, [{"id": "a", "design_ptm": 0.8}])
    _write_table(second, [{"id": "a", "complex_pde": 1.0}])
    with pytest.raises(ValueError, match="schemas differ"):
        consolidate_metric_tables([MetricTable(first, "one"), MetricTable(second, "two")])


def test_compatible_columns_may_arrive_in_different_order(tmp_path: Path):
    first = tmp_path / "first.csv"
    second = tmp_path / "second.csv"
    pd.DataFrame([{"id": "a", "design_ptm": 0.8}]).to_csv(first, index=False)
    pd.DataFrame([{"design_ptm": 0.9, "id": "b"}]).to_csv(second, index=False)
    frame = consolidate_metric_tables([MetricTable(first, "one"), MetricTable(second, "two")])
    assert list(frame.columns[-2:]) == ["id", "design_ptm"]


def test_invalid_explicit_inclusion_leaves_no_partial_output(tmp_path: Path):
    table = tmp_path / "run_1.csv"
    _write_table(table, [{"id": "design_00", "design_ptm": 0.85}])
    output = tmp_path / "result"
    profile = ScreeningProfile(
        "global_confidence",
        (ScreeningRule("design_ptm", ">", 0.8),),
        ("wrong_label::design_00",),
        "Deliberate invalid identifier for regression testing",
    )

    with pytest.raises(ValueError, match="unknown analysis IDs"):
        analyze_metric_tables([MetricTable(table, "run_1")], output, [profile])

    assert not output.exists()
