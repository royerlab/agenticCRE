# Acknowledgments

AgenticCRE builds on models, software and data that other groups made and shared. This file credits them. Each group keeps the rights to its work. For license terms, read [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Models and oracles

- **DanioDecima.** The zebrafish Decima checkpoints are the default oracle for zebrafish design. Use the [Zenodo deposit, version 23699899](https://zenodo.org/records/23699899). The source is in [czbiohub-sf/DanioDecima](https://github.com/czbiohub-sf/DanioDecima/blob/4fdf4eee7a86eab14abe040b6e6263fe906af76e/LICENSE.md). [CITATION.cff](CITATION.cff) and [AUTHORS](AUTHORS) name the contributor.
- **Decima.** Genentech publishes the human Decima weights as [Genentech/decima-model](https://huggingface.co/Genentech/decima-model/blob/bd12cada26a69c54f223791e1072ab76a3ffe7b4/README.md). The human route runs the Genentech Decima runtime ([license](https://github.com/Genentech/decima/blob/v0.7.2/LICENSE.txt)).
- **Borzoi.** Genentech converted the Borzoi human and mouse checkpoints ([model card](https://huggingface.co/Genentech/borzoi-model/blob/9d9e6915f21aba8bfeccca4af2c72deef291af8d/README.md)). Calico wrote the original [Borzoi implementation](https://github.com/calico/borzoi/blob/main/LICENSE).
- **ATAC-CATlas and MPRA-Gosai.** Genentech converted these models for gReLU ([CATlas card](https://huggingface.co/Genentech/human-atac-catlas-model/blob/cef8a3014be7f8a50747db2fabd845cfaa0cb12f/README.md), [Gosai card](https://huggingface.co/Genentech/human-mpra-gosai-2024-model/blob/dfe1130643fb594c6dfcde3d54dd941965d942d5/README.md)). The MPRA model follows Gosai et al., "Machine-guided design of cell-type-targeting cis-regulatory elements", *Nature* 634, 1211-1220 (2024).

## Software

- **gReLU.** Genentech's [gReLU](https://github.com/Genentech/gReLU/blob/v1.1.0/LICENSE.txt) supplies the sequence-modeling toolkit. The preprint is on [bioRxiv](https://www.biorxiv.org/content/10.1101/2024.09.18.613778v1).
- **Claude Agent SDK.** Anthropic's [Claude Agent SDK](https://docs.claude.com/en/agent-sdk/overview) runs the agents. Anthropic sets separate usage terms for Claude Code.
- **Polygraph and Ledidi.** The project uses [Genentech/polygraph](https://github.com/Genentech/polygraph/blob/v0.1/LICENSE.txt) and [Ledidi](https://github.com/jmschrei/ledidi/blob/master/LICENSE).
- **Motif tools.** The motif scans use [memelite](https://github.com/jmschrei/memesuite-lite/blob/v0.5.0/LICENSE), and TF-MoDISco discovery uses [modisco-lite](https://pypi.org/project/modisco-lite/2.4.0/#files).
- **CELLxGENE Census client.** The [cellxgene-census client](https://pypi.org/project/cellxgene-census/1.18.0/) reads the Census.

## Data resources

- **Zebrahub RNA.** The public Zebrahub RNA data come from CELLxGENE Discover. Credit Lange et al., [doi:10.1016/j.cell.2024.09.047](https://doi.org/10.1016/j.cell.2024.09.047), and the [Zebrahub collection](https://cellxgene.cziscience.com/collections/051dcb93-8464-4f9a-86e5-6db84a90e425).
- **Zebrahub-Multiome.** Credit the [Zebrahub-Multiome analysis repository](https://github.com/czbiohub-sf/zebrahub-multiome-analysis/blob/5d095ee3ce57099291a5808a162b601a84c92d67/README.md#license) and the raw data in NCBI project PRJNA1164307.
- **CZ CELLxGENE Census.** Human and mouse cohort discovery uses the [Census](https://chanzuckerberg.github.io/cellxgene-census/r/articles/census_citation_generation.html). Cite the Census release and the contributing studies when you share a cohort.
- **DanioCell.** The Farrell Lab at NICHD publishes the [DanioCell atlas](https://daniocell.nichd.nih.gov/), GEO GSE223922. Cite Sur et al. (2023).
- **Reference genomes.** Ensembl release 110 supplies GRCz11 ([data terms](https://www.ensembl.org/about/articles/ensembl-content-disclaimer)). [GENCODE](https://www.gencodegenes.org/pages/data_access) supplies the human and mouse annotations. [UCSC](https://genome.ucsc.edu/license/) supplies the mm10 assembly.
- **Motif collections.** [JASPAR](https://jaspar2024.elixir.no/) and [HOCOMOCO v12](https://hocomoco14.autosome.org/downloads_v12) supply motif matrices.

## People

[AUTHORS](AUTHORS) lists the contributors. [CITATION.cff](CITATION.cff) holds the citation metadata.
