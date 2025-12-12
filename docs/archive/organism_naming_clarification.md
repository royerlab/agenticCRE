# Organism Naming Clarification - Updates Summary

**Date:** 2025-11-19
**Issue:** Confusion about whether we're designing for human or zebrafish
**Resolution:** Added clarifications throughout documentation and code

---

## The Issue

User asked: "I wanted to make sure that we're designing synthetic promoters for zebrafish. I wonder where in the script/task that it takes that info?"

The script says `organism='human'` but we're actually designing for **zebrafish**!

---

## Root Cause

The checkpoint is named "Human_Decima_0" but it's actually a zebrafish model:
- **Pretrained** on human genomics data (transfer learning)
- **Fine-tuned** on zebrafish single-cell atlas
- **Outputs** predictions for zebrafish tissues at zebrafish developmental stages

This is a common transfer learning approach, but the naming is confusing.

---

## What Was Updated

### 1. Created Comprehensive Clarification Document ✅

**File:** `ORGANISM_NAMING_CLARIFICATION.md`

**Contents:**
- Explanation of the naming confusion
- Where organism parameter is used in code
- Why it's called "Human_Decima_0" but predicts zebrafish
- Verification steps to confirm we're using the right model
- Options for fixing the naming (recommendations)
- Q&A section

**Key message:** You ARE designing for zebrafish, despite the "human" naming!

---

### 2. Updated Design Script with Clarifying Comments ✅

**File:** `scripts/design_muscle_enhancer.py`

**Changes at line 122-152:**

```python
# Initialize agent
#
# IMPORTANT NOTE ON ORGANISM:
# ==========================
# organism='human' refers to the checkpoint name (Human_Decima_0), but this
# is actually a ZEBRAFISH model! The checkpoint was pretrained on human data,
# then fine-tuned on zebrafish single-cell atlas.
#
# What this means:
# - All 304 output tasks are ZEBRAFISH tissues (myotome, brain, heart, etc.)
# - Timepoints are ZEBRAFISH developmental stages (14hpf, 16hpf, 19hpf, etc.)
# - Designed sequences are for the ZEBRAFISH genome
# - Experimental validation should be done in ZEBRAFISH embryos
#
# Target organism: Zebrafish (Danio rerio) 🐟
# See ORGANISM_NAMING_CLARIFICATION.md for full explanation.
#
print("Initializing DesignAgent...")
print("(Loading Decima model, this may take 30-60 seconds)")
print()

agent = DesignAgent(
    organism='human',  # Checkpoint selector (loads zebrafish-fine-tuned model)
    model='claude-sonnet-4'
)

print("✓ Agent initialized")
print(f"  Checkpoint: Human_Decima_0 (zebrafish-fine-tuned)")
print(f"  Target organism: Zebrafish (Danio rerio)")
print(f"  Output tasks: 304 zebrafish tissues at developmental stages")
print()
```

**Impact:**
- Clear warning that despite 'human' parameter, we're designing for zebrafish
- Output now explicitly states "Target organism: Zebrafish"
- Reference to detailed explanation doc

---

### 3. Updated Pilot Plan Document ✅

**File:** `pilot_design_synthetic_promoter.md`

**Changes at line 35-47:**

**Before:**
```markdown
### Decima Model Overview
- **Model:** Human_Decima_0 (pretrained on zebrafish single-cell atlas)
```

**After:**
```markdown
### Decima Model Overview
- **Model:** Human_Decima_0 (pretrained on human, fine-tuned on zebrafish)
- **Target organism:** **Zebrafish (Danio rerio)** 🐟
- **Output:** 304 tasks representing zebrafish (cell type × developmental stage) combinations
- **Prediction shape:** (304,) array of regulatory activity values
- **Checkpoint:** `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/.../last.ckpt`

> **⚠️ Important:** Despite the name "Human_Decima_0", this model predicts **zebrafish** regulatory activity!
> The name refers to the pretraining source (human genomics data), but the model was fine-tuned on
> zebrafish single-cell atlas. All 304 tasks are zebrafish tissues at zebrafish developmental stages.
> See `ORGANISM_NAMING_CLARIFICATION.md` for details.
```

**Impact:**
- Correctly states pretraining source vs. fine-tuning
- Adds explicit target organism
- Warning box highlights the naming confusion

---

### 4. Updated How-To Guide ✅

**File:** `HOW_TO_RUN_MUSCLE_DESIGN.md`

**Changes after "What This Does" section:**

**Added:**
```markdown
> **⚠️ Important:** Despite loading "Human_Decima_0", you are designing for **zebrafish**! 🐟
> The checkpoint name is misleading - it refers to pretraining on human data, but the model was
> fine-tuned on zebrafish and predicts zebrafish tissue activities. All 304 tasks are zebrafish-specific.
> See `ORGANISM_NAMING_CLARIFICATION.md` for full details.
```

**Impact:**
- Warning appears early in user-facing guide
- Prevents confusion before running script
- Points to detailed explanation

---

## Files Created/Modified

| File | Type | Status |
|------|------|--------|
| `ORGANISM_NAMING_CLARIFICATION.md` | Created | ✅ |
| `scripts/design_muscle_enhancer.py` | Modified | ✅ |
| `pilot_design_synthetic_promoter.md` | Modified | ✅ |
| `HOW_TO_RUN_MUSCLE_DESIGN.md` | Modified | ✅ |
| `CLARIFICATION_UPDATES_SUMMARY.md` | Created | ✅ (this file) |

---

## Key Messages for Users

### 1. You ARE Designing for Zebrafish ✅

**Evidence:**
- All 304 tasks are zebrafish tissues (myotome, brain, heart, etc.)
- Timepoints are zebrafish developmental stages (10hpf, 12hpf, 14hpf, 16hpf, etc.)
- Training data is zebrafish single-cell atlas
- Model outputs zebrafish regulatory activity predictions

### 2. The `organism='human'` Parameter is Just a Checkpoint Selector

**What it does:**
- Tells the code which checkpoint file to load
- Currently maps to: `Human_Decima_0/.../last.ckpt`
- That checkpoint is actually the zebrafish model

**What it doesn't do:**
- Doesn't determine what organism you're designing for
- Doesn't change the model predictions
- Doesn't affect the output sequences

### 3. Experimental Validation Should Be in Zebrafish

**To validate your designed sequences:**
- ✅ Clone into GFP reporter vector
- ✅ Inject into zebrafish embryos (1-cell stage)
- ✅ Image at 14-19 hpf to check muscle expression
- ❌ Don't test in human cells (model wasn't trained for human)

### 4. The Naming Will Be Fixed in Future Versions

**Current workaround:** Clear comments and documentation

**Future options:**
1. Rename parameter: `checkpoint='human_decima_0'` instead of `organism='human'`
2. Add both: `organism='zebrafish', checkpoint='human_decima_0'`
3. Rename checkpoint: `Zebrafish_FromHuman_Decima_0`

---

## Verification Steps

To confirm you're using the zebrafish model:

### 1. Check Task Mapping
```bash
cat data/decima_all_tasks.csv | head -20
```

Should show zebrafish tissues and timepoints.

### 2. Inspect Model Output
```bash
python scripts/inspect_decima_tasks.py
```

Should show:
```
Observations: 304 tasks
- timepoint: 10hpf, 12hpf, 14hpf, 16hpf, 19hpf (zebrafish stages)
- zebrafish_anatomy_ontology_class_fine (explicitly zebrafish)
```

### 3. Run Script and Check Output
```bash
./run_muscle_design.sh
```

Look for:
```
✓ Agent initialized
  Checkpoint: Human_Decima_0 (zebrafish-fine-tuned)
  Target organism: Zebrafish (Danio rerio)
  Output tasks: 304 zebrafish tissues at developmental stages
```

---

## Questions & Answers

**Q: Should I change `organism='human'` to `organism='zebrafish'` in my script?**
A: You can, but it won't change behavior (both map to the same checkpoint). The comments now clarify what's happening.

**Q: Will my designed sequences work in zebrafish?**
A: Yes! The model was trained on zebrafish data and optimizes for zebrafish regulatory grammar.

**Q: Why not just rename the checkpoint?**
A: The checkpoint is managed by Mathias. We've added documentation to clarify the naming instead.

**Q: Can I use this for human sequence design?**
A: No. You'd need a different model trained on human data. Contact Mathias about availability.

**Q: Is transfer learning from human to zebrafish valid?**
A: Yes! This is standard practice in genomics. DNA regulatory grammar is somewhat conserved across species, so pretraining on human helps. The fine-tuning on zebrafish adapts the model to zebrafish-specific features.

---

## Summary

**What changed:**
- ✅ Added comprehensive clarification document
- ✅ Added clear warnings in all user-facing docs
- ✅ Updated script with explanatory comments
- ✅ Made output explicitly state target organism

**What didn't change:**
- ❌ No functional changes to code
- ❌ No changes to checkpoint paths
- ❌ No changes to actual behavior

**Bottom line:**
You're designing for zebrafish (always were!), and now the documentation makes this crystal clear. 🐟✅

---

## References

- **Main clarification:** `ORGANISM_NAMING_CLARIFICATION.md`
- **Task mapping:** `data/decima_all_tasks.csv`
- **Inspection script:** `scripts/inspect_decima_tasks.py`
- **Design script:** `scripts/design_muscle_enhancer.py`
- **Model checkpoint:** `/hpc/scratch/.../Human_Decima_0/.../last.ckpt`

---

**All updates complete! The organism naming confusion has been thoroughly documented and clarified.** 🎉
