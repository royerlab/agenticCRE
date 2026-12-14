"""Setuptools entrypoint, including the small canonical runtime resources."""

from pathlib import Path

import setuptools
from setuptools.command.build_py import build_py


SOURCE_ROOT = Path(__file__).resolve().parent
RUNTIME_RESOURCES = (
    "configs/constructs.yaml",
    "data/fluorescent_proteins.fa",
    "data/utr_sequences.fa",
    "data/minimal_promoters.fa",
    "data/task_to_celltype_mapping.json",
    "data/celltype_to_task_mapping.json",
    "data/celltype_tissue_groups_refined.json",
    "data/atlases/atlas_registry.json",
    "data/demo/adaxial/trajectory.csv",
    "data/demo/adaxial/metadata.json",
    "data/demo/mhb/trajectory.csv",
    "data/demo/mhb/metadata.json",
)


class BuildPyWithRuntimeResources(build_py):
    """Copy one canonical source of each resource into the installed package.

    These source files are also included in the sdist via MANIFEST.in, so a
    wheel rebuilt from that archive has the same resources as a checkout build.
    """

    def run(self):
        super().run()
        resource_root = Path(self.build_lib) / "agenticcre" / "_resources"
        for relative_path in RUNTIME_RESOURCES:
            destination = resource_root / relative_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            self.copy_file(str(SOURCE_ROOT / relative_path), str(destination))

    def get_outputs(self, include_bytecode=1):
        resource_root = Path(self.build_lib) / "agenticcre" / "_resources"
        return super().get_outputs(include_bytecode) + [
            str(resource_root / path) for path in RUNTIME_RESOURCES
        ]


if __name__ == "__main__":
    setuptools.setup(
        cmdclass={"build_py": BuildPyWithRuntimeResources},
        license_files=["LICENSE.md", "LICENSE", "AUTHORS", "THIRD_PARTY_NOTICES.md", "LICENSES/*"],
    )
