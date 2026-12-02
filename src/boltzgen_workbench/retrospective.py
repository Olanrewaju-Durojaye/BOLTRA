from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .analysis import KNOWN_METRICS, metric_statistics


VALID_OPERATORS = {">", ">=", "<", "<="}


@dataclass(frozen=True)
class MetricTable:
    path: Path
    label: str


@dataclass(frozen=True)
class ScreeningRule:
    metric: str
    operator: str
    threshold: float


@dataclass(frozen=True)
class ScreeningProfile:
    name: str
    rules: tuple[ScreeningRule, ...]
    explicit_inclusions: tuple[str, ...] = ()
    inclusion_reason: str | None = None


def safe_label(value: str) -> str:
    label = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip()).strip("._-")
    if not label:
        raise ValueError("A source or profile label must contain a letter or number")
    return label


def _identifier_column(frame: pd.DataFrame) -> str:
    for name in ("id", "design_id", "name", "file_name", "filename"):
        if name in frame.columns:
            return name
    raise ValueError("Each metric table must contain an identifier column")


def consolidate_metric_tables(tables: list[MetricTable]) -> pd.DataFrame:
    if not tables:
        raise ValueError("At least one metric table is required")
    labels = [safe_label(table.label) for table in tables]
    if len(labels) != len(set(labels)):
        raise ValueError("Source labels must be unique")

    frames: list[pd.DataFrame] = []
    reference_columns: list[str] | None = None
    for table, label in zip(tables, labels):
        path = table.path.expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Metric table not found: {path}")
        frame = pd.read_csv(path)
        if frame.empty:
            raise ValueError(f"Metric table contains no records: {path}")
        reserved = {"source_file", "source_run", "original_id", "analysis_id"} & set(frame.columns)
        if reserved:
            raise ValueError(
                f"Metric table {path.name} already contains reserved provenance columns: "
                + ", ".join(sorted(reserved))
            )
        columns = list(frame.columns)
        if reference_columns is None:
            reference_columns = columns
        elif set(columns) != set(reference_columns):
            missing = sorted(set(reference_columns) - set(columns))
            extra = sorted(set(columns) - set(reference_columns))
            raise ValueError(
                f"Metric-table schemas differ for {path.name}; missing={missing}, extra={extra}"
            )
        elif columns != reference_columns:
            frame = frame[reference_columns]
        identifier = _identifier_column(frame)
        original = frame[identifier].astype(str).str.strip()
        if original.eq("").any() or original.duplicated().any():
            raise ValueError(f"Identifiers must be non-empty and unique within {path.name}")
        frame.insert(0, "source_file", path.name)
        frame.insert(1, "source_run", label)
        frame.insert(2, "original_id", original)
        frame.insert(3, "analysis_id", label + "::" + original)
        frames.append(frame)

    combined = pd.concat(frames, ignore_index=True)
    if combined["analysis_id"].duplicated().any():
        raise ValueError("Source-aware analysis identifiers are not unique")
    return combined


def apply_rule(frame: pd.DataFrame, rule: ScreeningRule) -> pd.Series:
    if rule.operator not in VALID_OPERATORS:
        raise ValueError(f"Unsupported comparison operator: {rule.operator}")
    if rule.metric not in frame.columns:
        raise ValueError(f"Metric not found in consolidated tables: {rule.metric}")
    values = pd.to_numeric(frame[rule.metric], errors="coerce")
    if rule.operator == ">":
        return values.gt(rule.threshold)
    if rule.operator == ">=":
        return values.ge(rule.threshold)
    if rule.operator == "<":
        return values.lt(rule.threshold)
    return values.le(rule.threshold)


def evaluate_profile(frame: pd.DataFrame, profile: ScreeningProfile) -> tuple[pd.Series, dict]:
    if not profile.rules:
        raise ValueError(f"Profile {profile.name!r} has no screening rules")
    mask = pd.Series(True, index=frame.index)
    rule_counts: dict[str, int] = {}
    for rule in profile.rules:
        passed = apply_rule(frame, rule)
        mask &= passed
        rule_counts[f"{rule.metric} {rule.operator} {rule.threshold:g}"] = int(passed.sum())

    requested = set(profile.explicit_inclusions)
    observed = set(frame["analysis_id"].astype(str))
    missing = sorted(requested - observed)
    if missing:
        raise ValueError(
            f"Profile {profile.name!r} explicitly includes unknown analysis IDs: {', '.join(missing)}"
        )
    if requested:
        mask |= frame["analysis_id"].isin(requested)
    details = {
        "name": profile.name,
        "rules": [asdict(rule) for rule in profile.rules],
        "individual_rule_pass_counts": rule_counts,
        "strict_intersection_count": int(
            pd.concat([apply_rule(frame, rule) for rule in profile.rules], axis=1).all(axis=1).sum()
        ),
        "explicit_inclusions": sorted(requested),
        "inclusion_reason": profile.inclusion_reason,
        "final_selected_count": int(mask.sum()),
    }
    return mask, details


def _write_report(output: Path, summary: dict) -> None:
    lines = [
        "# BOLTRA retrospective metric-table analysis",
        "",
        f"Generated: {summary['generated_utc']}",
        "",
        "## Inputs",
        "",
        f"- Source tables: {len(summary['sources'])}",
        f"- Consolidated records: {summary['total_records']}",
        f"- Unique source-aware identifiers: {summary['unique_analysis_ids']}",
        "",
        "## Screening profiles",
        "",
    ]
    for profile in summary["profiles"]:
        lines.append(f"### {profile['name']}")
        lines.append("")
        for rule in profile["rules"]:
            lines.append(f"- `{rule['metric']} {rule['operator']} {rule['threshold']:g}`")
        lines.append(f"- Strict intersection: {profile['strict_intersection_count']}")
        if profile["explicit_inclusions"]:
            lines.append("- Explicit inclusions: " + ", ".join(profile["explicit_inclusions"]))
            lines.append(f"- Inclusion reason: {profile['inclusion_reason'] or 'not recorded'}")
        lines.append(f"- Final selected: {profile['final_selected_count']}")
        lines.append("")
    lines.extend(["## Profile overlaps", "", summary["overlap_markdown"], ""])
    markdown = "\n".join(lines)
    (output / "retrospective_report.md").write_text(markdown, encoding="utf-8")
    body = "<br>\n".join(html.escape(line) for line in lines)
    (output / "retrospective_report.html").write_text(
        "<!doctype html><meta charset='utf-8'><title>BOLTRA retrospective analysis</title>"
        "<style>body{font:16px system-ui;max-width:1000px;margin:3rem auto;line-height:1.5}</style>"
        f"<body>{body}</body>\n",
        encoding="utf-8",
    )


def analyze_metric_tables(
    tables: list[MetricTable], output_directory: Path, profiles: list[ScreeningProfile]
) -> dict:
    from . import __version__

    if not profiles:
        raise ValueError("At least one screening profile is required")
    names = [safe_label(profile.name) for profile in profiles]
    if len(names) != len(set(names)):
        raise ValueError("Screening profile names must be unique")

    frame = consolidate_metric_tables(tables)
    result = frame.copy()
    profile_details = []
    masks: dict[str, pd.Series] = {}
    for profile, name in zip(profiles, names):
        mask, details = evaluate_profile(frame, profile)
        masks[name] = mask
        result[f"selected_{name}"] = mask
        profile_details.append(details)

    # Do not create a partial result directory when profile validation fails
    # (for example, because an explicit source-aware ID was mistyped).
    output_directory.mkdir(parents=True, exist_ok=False)

    overlap = pd.DataFrame(index=names, columns=names, dtype=int)
    for left in names:
        for right in names:
            overlap.loc[left, right] = int((masks[left] & masks[right]).sum())
    overlap = overlap.astype(int)

    result.to_csv(output_directory / "consolidated_profile_classifications.csv", index=False)
    overlap.to_csv(output_directory / "profile_overlap_counts.csv")
    configuration = {
        "sources": [{"path": str(table.path.expanduser().resolve()), "label": safe_label(table.label)}
                    for table in tables],
        "profiles": [asdict(profile) for profile in profiles],
    }
    (output_directory / "screening_profiles.json").write_text(
        json.dumps(configuration, indent=2) + "\n", encoding="utf-8"
    )

    metric_names = sorted({rule.metric for profile in profiles for rule in profile.rules})
    statistics = {
        name: metric_statistics(frame, KNOWN_METRICS[name])
        for name in metric_names
        if name in KNOWN_METRICS
    }
    header = "| " + " | ".join(["Profile", *names]) + " |"
    divider = "|" + "|".join(["---", *["---:" for _ in names]]) + "|"
    rows = [
        "| " + " | ".join([left, *[str(int(overlap.loc[left, right])) for right in names]]) + " |"
        for left in names
    ]
    overlap_markdown = "\n".join([header, divider, *rows])
    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "boltra_version": __version__,
        "sources": configuration["sources"],
        "total_records": int(len(frame)),
        "unique_analysis_ids": int(frame["analysis_id"].nunique()),
        "metric_statistics": statistics,
        "profiles": profile_details,
        "profile_overlap_counts": overlap.to_dict(),
        "overlap_markdown": overlap_markdown,
    }
    (output_directory / "retrospective_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    _write_report(output_directory, summary)
    return summary
