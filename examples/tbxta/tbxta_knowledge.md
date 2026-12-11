# tbxta / notochord — Known Biology & Regulatory Elements
# last updated: 3/2/2026
# generated with an AI assistant; citations not independently verified

## Gene Identity

- **tbxta** (aka *ntla*, "no tail a") is the zebrafish ortholog of vertebrate **Brachyury/T/TBXT**
- Master regulator of gastrulation, tailbud patterning, and notochord formation
- Classic *ntla* mutant fails to form tail and notochord — one of the most well-characterized zebrafish genes
- Expression window: ~4–30+ hpf (gastrulation through somitogenesis)

## Regulatory Architecture in Zebrafish

- **Promoter-proximal regulation**: tbxta harbors a **−2.1 kb upstream notochord element** containing two sub-elements, **E1** and **E2** (Harvey et al., 2010)
- Unlike mammalian Brachyury (where notochord control comes from distal enhancers), zebrafish tbxta uses promoter-proximal regions for early organizer and notochord activity
- This is relevant for AgenticCRE: tbxta's specificity comes from proximal elements, contrasting with the general finding that cell-type specificity emerges from distal regulatory elements

## Cross-Species Enhancer Conservation (Kemmler et al., 2023, *Nat Commun*)

**Key reference: [Kemmler et al., 2023](https://doi.org/10.1038/s41467-023-42151-3)**

- Identified **three conserved notochord enhancers** in mammalian Brachyury locus: **T3, C, and I** (in human, mouse, marsupial genomes)
- These are **Brachyury-responsive, auto-regulatory shadow enhancers**
- Enhancers contain essential **TBXT binding motifs (T-box motifs)**; deleting these motifs abolishes reporter activity
- Human enhancer elements drive notochord-specific expression in zebrafish, demonstrating **functionally conserved regulatory logic** despite undetectable sequence similarity by direct alignment
- Deletion of all three enhancers in mouse abolishes Brachyury expression selectively in the notochord → trunk and neural tube defects without gastrulation/tailbud defects
- Zebrafish tbxta E1/E2 elements represent a **distinct evolutionary solution** (promoter-proximal) to the same regulatory problem

## Why tbxta/Notochord Is a Good Benchmarking Target

1. **Known regulatory regions**: Well-characterized enhancer elements (E1, E2) with identified necessary motifs → ground truth for validating ML model predictions of tissue specificity and localization
2. **Clean tissue specificity**: Strong notochord expression provides clear signal-vs-background for distinguishing tissue-specific from ubiquitous effects
3. **Cross-species conservation of regulatory grammar**: Conserved T-box motifs and auto-regulatory feedback provide mechanistic understanding to validate against, not just expression patterns

## Implications for AgenticCRE Pipeline

- **Positive control**: If models recover known E1/E2 elements and predict notochord-specific activity, strong evidence the approach works
- **Validation strategy**: Test whether metacell correlation approach identifies the −2.1 kb upstream region as notochord-associated
- **Design challenge**: Proximal regulation means the tbxta promoter itself carries specificity information — different from targets where specificity comes purely from distal enhancers
- **Temporal dynamics**: Expression from ~4 hpf onward with sustained notochord expression provides a "ramp-up then maintain" temporal profile to model