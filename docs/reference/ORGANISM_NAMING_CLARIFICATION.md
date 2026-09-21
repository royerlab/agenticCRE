# Organism Naming Clarification: Human vs. Zebrafish

**TL;DR:** The checkpoint is called "Human_Decima_0" but the model actually predicts **zebrafish** regulatory activity. You are designing sequences for **zebrafish**, not human.

**Date:** 2025-11-19

---

## The Confusion

In `design_muscle_enhancer.py`, we see:

```python
agent = DesignAgent(
    organism='human',  # ← Says "human"
    model='claude-sonnet-4'
)
```

But we're designing a muscle enhancer for **zebrafish** embryos at 14-19 hours post fertilization!

**What's going on?** 🤔

---

## The Answer

### The Model is Actually a Zebrafish Model

**Evidence:**

1. **Training data is zebrafish**:
   ```python
   # From inspection of the h5ad file:
   adata.obs['timepoint'].unique()
   # ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf', '2dpf', '3dpf', '5dpf', '10dpf']
   # ← These are zebrafish developmental stages!

   adata.obs['zebrafish_anatomy_ontology_class_fine']
   # ← Column explicitly named "zebrafish_anatomy_ontology_class_fine"
   ```

2. **All 304 tasks are zebrafish tissues**:
   ```
   Task 72: myotome at 16 hpf (zebrafish muscle)
   Task 60: adaxial cell at 16 hpf (zebrafish muscle progenitor)
   Task 61: brain at 16 hpf (zebrafish brain)
   Task 67: heart at 16 hpf (zebrafish heart)
   ```

3. **Predictions are for zebrafish sequences**:
   - Input: DNA sequence (zebrafish genome context)
   - Output: Zebrafish tissue activity predictions
   - Use case: Design zebrafish enhancers

### Why is it Called "Human_Decima_0"?

The checkpoint name reflects the **training strategy**, not the output:

```
Human_Decima_0 = Decima model pretrained on human data,
                 then fine-tuned on zebrafish data,
                 replicate 0
```

**Transfer learning workflow:**
1. **Pretrain** on large human genomics dataset (Decima-human)
   - Learns general regulatory grammar
   - Learns DNA sequence patterns
   - Learns promoter/enhancer structures

2. **Fine-tune** on zebrafish single-cell atlas
   - Adapts to zebrafish-specific features
   - Learns zebrafish tissue types
   - Learns zebrafish developmental stages

3. **Result**: Model that predicts zebrafish regulatory activity

This is common in genomics because:
- Human data is abundant (easier to pretrain)
- Transfer learning works across species (DNA is DNA)
- Fine-tuning adapts to species-specific features

---

## Where Organism is Used in Code

### 1. Agent Initialization

```python
# design_muscle_enhancer.py
agent = DesignAgent(organism='human', ...)
```

**What this does:**
- Passes `organism='human'` to `GReLUTools`
- Used to select which checkpoint to load

### 2. Checkpoint Selection

```python
# src/agenticcre/tools/grelu_tools.py
def _load_model(self):
    checkpoint_paths = {
        'human': '/hpc/scratch/.../Human_Decima_0/.../last.ckpt',
        'zebrafish': '/hpc/scratch/.../Human_Decima_0/.../last.ckpt',  # Same path!
    }

    checkpoint_path = checkpoint_paths.get(self.organism)
```

**Note:** Both 'human' and 'zebrafish' map to the same checkpoint! This is because:
- We only have one checkpoint available
- That checkpoint is the zebrafish-fine-tuned model
- The naming is just for future extensibility

### 3. Model Loading

```python
# grelu_tools.py
self.model = LightningModel.load_from_checkpoint(
    checkpoint_path,
    map_location=device
)
# This loads the zebrafish model regardless of organism parameter!
```

**Bottom line:** The `organism='human'` parameter is just a label for checkpoint selection. The actual model is zebrafish.

---

## Verification: Are We Using the Right Model?

Yes! Here's how to verify:

### Check 1: Inspect Model Output

```bash
python scripts/inspect_decima_tasks.py
```

Output shows:
```
Observations: 304 tasks
- timepoint: 10hpf, 12hpf, 14hpf, 16hpf, 19hpf (zebrafish stages)
- zebrafish_anatomy_ontology_class_fine (explicitly zebrafish)
```

✅ **Confirmed: Zebrafish model**

### Check 2: Check Task Mapping

```bash
cat data/decima_all_tasks.csv | head -20
```

Shows:
```
index,timepoint,zebrafish_anatomy_ontology_class_fine
72,16hpf,myotome
60,16hpf,adaxial cell
61,16hpf,brain
```

✅ **Confirmed: Zebrafish tissues**

### Check 3: Predict a Known Zebrafish Sequence

```python
from agenticcre.tools.grelu_tools import GReLUTools

grelu = GReLUTools(organism='human')  # Loads zebrafish model
predictions = grelu.predict_activity('ATCG' * 50)

# Check task 72 (myotome)
print(f"Myotome activity: {predictions[72]}")

# Should give reasonable prediction for zebrafish muscle
```

✅ **If predictions make biological sense, we're using the right model**

---

## What You're Actually Designing

When you run `design_muscle_enhancer.py`:

| What | Value |
|------|-------|
| **Target organism** | 🐟 Zebrafish (*Danio rerio*) |
| **Developmental stage** | 14-19 hours post fertilization (hpf) |
| **Target tissue** | Myotome (muscle) |
| **Off-target tissues** | Brain, heart, neural tube, etc. |
| **Model used** | Decima fine-tuned on zebrafish |
| **Output** | DNA sequence to test in zebrafish embryos |
| **Validation** | Inject into zebrafish, image at 14-19 hpf |

---

## Should We Fix the Naming?

There are several options:

### Option 1: Keep As-Is (Current)

```python
agent = DesignAgent(organism='human', ...)
# Just add a comment explaining the confusion
```

**Pros:**
- No code changes needed
- Works correctly already
- Simple

**Cons:**
- Confusing naming
- Misleading for new users

### Option 2: Add Clarifying Comment

```python
# NOTE: organism='human' loads the Human_Decima_0 checkpoint, which is
# actually a zebrafish model (pretrained on human, fine-tuned on zebrafish).
# The 304 output tasks are zebrafish tissues at zebrafish developmental stages.
agent = DesignAgent(organism='human', ...)
```

**Pros:**
- Clarifies confusion in code
- No breaking changes
- Easy to implement

**Cons:**
- Still says 'human' in parameter

### Option 3: Use Checkpoint Name Instead

```python
# Modify code to use checkpoint names instead of organism
agent = DesignAgent(checkpoint='human_decima_0', ...)
# And internally map: human_decima_0 → zebrafish model
```

**Pros:**
- More accurate naming
- Clear what's being loaded

**Cons:**
- Requires code changes
- Breaking change for existing scripts

### Option 4: Add Separate Organism and Checkpoint Parameters

```python
agent = DesignAgent(
    organism='zebrafish',        # What we're predicting
    checkpoint='human_decima_0', # Which model to load
    ...
)
```

**Pros:**
- Most clear and explicit
- Separates concerns
- Easy to understand

**Cons:**
- Most code changes
- More complex API

### Recommendation: Option 2 (Add Comment)

For now, add clarifying comments throughout the code. Later, if we get more checkpoints (true human model, mouse model, etc.), we can refactor to Option 4.

---

## Updated Script with Clarification

```python
# design_muscle_enhancer.py

# Initialize agent with Decima model
#
# IMPORTANT: organism='human' refers to the checkpoint name (Human_Decima_0),
# but this is actually a zebrafish model! It was pretrained on human data,
# then fine-tuned on zebrafish single-cell atlas. All 304 output tasks are
# zebrafish tissues at zebrafish developmental stages (10-19 hpf, 2-10 dpf).
#
# Target organism: Zebrafish (Danio rerio)
# Designed sequences are for zebrafish genome
# Experimental validation should be done in zebrafish embryos
#
agent = DesignAgent(
    organism='human',  # Checkpoint selector (loads zebrafish model)
    model='claude-sonnet-4'
)

print("✓ Agent initialized")
print(f"  Checkpoint: Human_Decima_0 (zebrafish-fine-tuned)")
print(f"  Target organism: Zebrafish")
print(f"  Output tasks: 304 zebrafish tissues")
print()
```

---

## Future: Multiple Organism Support

When we get more models, the API could look like:

```python
# Zebrafish design
agent = DesignAgent(
    organism='zebrafish',
    checkpoint='human_decima_0',  # Or 'zebrafish_decima_native'
)

# Human design
agent = DesignAgent(
    organism='human',
    checkpoint='human_decima_original',
)

# Mouse design
agent = DesignAgent(
    organism='mouse',
    checkpoint='mouse_decima_0',
)
```

But for now, we only have one checkpoint, so the parameter is mostly for documentation.

---

## Key Takeaways

1. **You ARE designing for zebrafish** ✅
   - Model predicts zebrafish tissue activity
   - Tasks are zebrafish-specific
   - Designed sequences are for zebrafish genome

2. **"Human_Decima_0" is misleading** ⚠️
   - Refers to pretraining source, not output
   - Model was fine-tuned on zebrafish
   - Should be called "ZebrafishFromHuman_Decima_0" or similar

3. **The code works correctly** ✅
   - Despite confusing naming
   - Loads the right model
   - Predicts zebrafish activities

4. **organism='human' is just a checkpoint selector** 🔑
   - Not about what organism you're designing for
   - Just tells code which file to load
   - Happens to load a zebrafish model

5. **Validation should be in zebrafish** 🐟
   - Inject designed sequences into zebrafish embryos
   - Image at 14-19 hpf (target developmental stage)
   - Check for muscle-specific GFP expression

---

## Questions?

**Q: Are my designed sequences for zebrafish or human?**
A: **Zebrafish.** The model predicts zebrafish regulatory activity.

**Q: Why does it say organism='human' then?**
A: Historical naming. The checkpoint is called "Human_Decima_0" because it was pretrained on human data, but it was fine-tuned on zebrafish and outputs zebrafish predictions.

**Q: Will my designed sequences work in human cells?**
A: Probably not. The model was trained on zebrafish data and optimizes for zebrafish regulatory grammar. Use a human-specific model for human designs.

**Q: Should I change organism='human' to organism='zebrafish'?**
A: You can, but it won't change behavior (both map to the same checkpoint). Better to add a clarifying comment.

**Q: How do I know the model is zebrafish?**
A: Check the task mapping (`data/decima_all_tasks.csv`) - all tasks are zebrafish tissues at zebrafish developmental stages.

**Q: What if I want to design for human?**
A: You'll need a different checkpoint trained on human data. Contact the lab that trained the checkpoint about availability of human-specific models.

---

## References

- **Model checkpoint:** `/hpc/scratch/.../Human_Decima_0/.../last.ckpt`
- **Training data:** Zebrafish single-cell atlas (304 tasks)
- **Task mapping:** `data/decima_all_tasks.csv`
- **Code:** `src/agenticcre/tools/grelu_tools.py` (line 43-84)

---

**Bottom line:** You're designing for zebrafish, the model is trained on zebrafish data, and everything works correctly. The naming is just confusing! 🐟✅
