from pathlib import Path

import yaml
import boltzgen_workbench.scaffolds as scaffold_module

from boltzgen_workbench.scaffolds import (
    copy_scaffolds,
    custom_scaffold_definition,
    discover_scaffolds,
    scaffold_setup_guidance,
)


def test_discovers_and_snapshots_complete_scaffolds(tmp_path: Path):
    source = tmp_path / "example" / "nanobody_scaffolds"
    source.mkdir(parents=True)
    (source / "7eow.cif").write_text("data_7eow\n", encoding="utf-8")
    (source / "7eow.yaml").write_text("path: 7eow.cif\ninclude: all\n", encoding="utf-8")
    scaffolds = discover_scaffolds("nanobody", tmp_path)
    assert [item.name for item in scaffolds] == ["7eow"]
    project = tmp_path / "project"
    (project / "inputs").mkdir(parents=True)
    references = copy_scaffolds(scaffolds, project)
    assert references == ["inputs/scaffolds/7eow.yaml"]
    assert (project / "inputs" / "scaffolds" / "7eow.cif").is_file()


def test_explicit_scaffold_root_is_isolated_from_machine_defaults(
    tmp_path: Path, monkeypatch,
):
    explicit = tmp_path / "explicit"
    explicit_source = explicit / "example" / "nanobody_scaffolds"
    explicit_source.mkdir(parents=True)
    (explicit_source / "chosen.cif").write_text("data_chosen\n", encoding="utf-8")
    (explicit_source / "chosen.yaml").write_text("path: chosen.cif\n", encoding="utf-8")

    unrelated = tmp_path / "unrelated"
    unrelated_source = unrelated / "example" / "nanobody_scaffolds"
    unrelated_source.mkdir(parents=True)
    (unrelated_source / "ambient.cif").write_text("data_ambient\n", encoding="utf-8")
    (unrelated_source / "ambient.yaml").write_text("path: ambient.cif\n", encoding="utf-8")
    monkeypatch.setattr(scaffold_module, "_candidate_roots", lambda: [unrelated])

    scaffolds = discover_scaffolds("nanobody", explicit)
    assert [item.name for item in scaffolds] == ["chosen"]


def test_custom_antibody_scaffold_has_two_design_masks():
    scaffold = custom_scaffold_definition("framework.cif", {"H": "26..32,52..57", "L": "24..34"})
    assert scaffold["include"] == [{"chain": {"id": "H"}}, {"chain": {"id": "L"}}]
    assert scaffold["design"][1]["chain"]["res_index"] == "24..34"
    assert len(scaffold["reset_res_index"]) == 2


def test_scaffold_guidance_mentions_environment_and_tutorial():
    guidance = scaffold_setup_guidance()
    assert "BOLTZGEN_ROOT" in guidance
    assert "TUTORIAL.md" in guidance
