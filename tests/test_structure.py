from pathlib import Path

import pytest

from boltzgen_workbench.structure import (
    convert_author_ranges,
    read_structure,
    require_fixed_redesign_context,
    select_boltzgen_ranges,
    write_mapping_csv,
)


def pdb_atom(serial: int, name: str, residue: str, chain: str, number: int, insertion: str = "") -> str:
    return (
        f"ATOM  {serial:5d}  {name:<3s} {residue:>3s} {chain:1s}{number:4d}{insertion:1s}   "
        "  0.000   0.000   0.000  1.00 20.00           C\n"
    )


def test_pdb_author_mapping_handles_gaps_and_insertions(tmp_path: Path):
    target = tmp_path / "target.pdb"
    target.write_text(
        pdb_atom(1, "CA", "ALA", "A", 97)
        + pdb_atom(2, "CA", "GLY", "A", 99)
        + pdb_atom(3, "CA", "SER", "A", 100, "A")
        + pdb_atom(4, "CA", "THR", "A", 100, "B")
        + pdb_atom(5, "CA", "TYR", "B", 7),
        encoding="utf-8",
    )
    chains = read_structure(target)
    assert list(chains) == ["A", "B"]
    assert [r.author_id for r in chains["A"]] == ["97", "99", "100A", "100B"]
    converted, selected = convert_author_ranges("97-100B", chains["A"])
    assert converted == "1..4"
    assert [r.boltzgen_index for r in selected] == [1, 2, 3, 4]

    inserted, selected_insertions = convert_author_ranges("100A-100B", chains["A"])
    assert inserted == "3..4"
    assert [r.author_id for r in selected_insertions] == ["100A", "100B"]

    with pytest.raises(ValueError, match="98"):
        convert_author_ranges("98", chains["A"])


def test_mmcif_author_mapping_handles_gaps_and_insertions(tmp_path: Path):
    target = tmp_path / "target.cif"
    target.write_text(
        """data_mapping_test
#
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.auth_asym_id
_atom_site.auth_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.label_seq_id
ATOM 1 CA ALA A X 10 ? 1
ATOM 2 CA GLY A X 12 ? 2
ATOM 3 CA SER A X 12 A 3
ATOM 4 CA THR A X 12 B 4
#
""",
        encoding="utf-8",
    )

    residues = read_structure(target)["A"]
    assert {r.author_chain for r in residues} == {"X"}
    assert [r.author_id for r in residues] == ["10", "12", "12A", "12B"]
    assert [r.label_sequence_id for r in residues] == ["1", "2", "3", "4"]

    converted, selected = convert_author_ranges("10-12B", residues)
    assert converted == "1..4"
    assert [r.boltzgen_index for r in selected] == [1, 2, 3, 4]

    with pytest.raises(ValueError, match="11"):
        convert_author_ranges("11", residues)


def test_boltzgen_range_validation(tmp_path: Path):
    target = tmp_path / "target.pdb"
    target.write_text(pdb_atom(1, "CA", "ALA", "A", 62), encoding="utf-8")
    residues = read_structure(target)["A"]
    with pytest.raises(ValueError, match="not resolved"):
        select_boltzgen_ranges("2", residues)


def test_whole_chain_redesign_is_rejected_for_fixed_context(tmp_path: Path):
    target = tmp_path / "target.pdb"
    target.write_text(
        pdb_atom(1, "CA", "ALA", "A", 1)
        + pdb_atom(2, "CA", "GLY", "A", 2),
        encoding="utf-8",
    )
    residues = read_structure(target)["A"]
    with pytest.raises(ValueError, match="must remain fixed"):
        require_fixed_redesign_context(residues, residues)
    require_fixed_redesign_context(residues, residues[:1])


def test_mapping_csv_records_selected_residues(tmp_path: Path):
    target = tmp_path / "target.pdb"
    target.write_text(
        pdb_atom(1, "CA", "ALA", "A", 62) + pdb_atom(2, "CA", "GLY", "A", 64),
        encoding="utf-8",
    )
    residues = read_structure(target)["A"]
    output = tmp_path / "mapping.csv"
    write_mapping_csv(output, residues, {2})
    text = output.read_text(encoding="utf-8")
    assert "selected_for_design_or_binding" in text
    assert "A,A,1,62,ALA,,False" in text
    assert "A,A,2,64,GLY,,True" in text


def test_realistic_mmcif_uses_label_chain_for_boltzgen_and_keeps_author_chain(tmp_path: Path):
    target = tmp_path / "target.cif"
    target.write_text(
        """data_chain_mapping
#
loop_
_atom_site.group_PDB
_atom_site.id
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.auth_asym_id
_atom_site.auth_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.label_seq_id
ATOM 1 CA THR A N 29 ? 29
ATOM 2 CA GLY A N 31 ? 31
ATOM 3 CA ALA B R 65 ? 85
#
""",
        encoding="utf-8",
    )
    chains = read_structure(target)
    assert list(chains) == ["A", "B"]
    assert chains["A"][0].author_chain == "N"
    assert chains["B"][0].author_chain == "R"
    assert [r.boltzgen_index for r in chains["A"]] == [29, 31]
    assert chains["B"][0].boltzgen_index == 85

    converted, selected = convert_author_ranges("29-31", chains["A"])
    assert converted == "29,31"
    assert [r.author_id for r in selected] == ["29", "31"]

    with pytest.raises(ValueError, match="not resolved"):
        select_boltzgen_ranges("29-31", chains["A"])
