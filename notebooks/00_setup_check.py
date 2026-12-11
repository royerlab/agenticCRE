# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.14.0
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Setup Verification Notebook
#
# This notebook verifies that all required packages and frameworks are installed correctly.
#
# ## What we check:
# 1. Python version (>= 3.10)
# 2. Core dependencies (numpy, pandas, torch)
# 3. Agent base class
# 4. gReLU installation
# 5. Single-cell tools (scanpy, anndata)
# 6. AgenticCRE package structure

# %%
import sys
import importlib
from pathlib import Path

print(f"Python version: {sys.version}")
print(f"Python executable: {sys.executable}")

# %% [markdown]
# ## 1. Check Python Version

# %%
assert sys.version_info >= (3, 10), "Python 3.10 or higher required"
print("✓ Python version OK")

# %% [markdown]
# ## 2. Check Core Dependencies

# %%
try:
    import numpy as np

    print(f"✓ numpy {np.__version__}")
except ImportError as e:
    print(f"✗ numpy not found: {e}")

try:
    import pandas as pd

    print(f"✓ pandas {pd.__version__}")
except ImportError as e:
    print(f"✗ pandas not found: {e}")

try:
    import torch

    print(f"✓ torch {torch.__version__}")
    print(f"  CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"  CUDA device: {torch.cuda.get_device_name(0)}")
except ImportError as e:
    print(f"✗ torch not found: {e}")

# %% [markdown]
# ## 3. Check the agent base class

# %%
try:
    from agenticcre.agents.base_agent import Agent

    print("✓ agenticcre.agents.base_agent importable")

    # Test creating an agent
    test_agent = Agent(
        title="Test Agent",
        expertise="testing",
        goal="verify installation",
        role="test",
        model="gpt-4o",
    )
    print(f"  Created test agent: {test_agent.title}")
except ImportError as e:
    print(f"✗ agenticcre.agents not found: {e}")
    print("  Install the package: pip install -e .")
except Exception as e:
    print(f"✗ Error using agenticcre.agents: {e}")

# %% [markdown]
# ## 4. Check gReLU

# %%
try:
    import grelu

    print("✓ gReLU installed")

    # Check submodules
    try:
        from grelu import resources

        print("  ✓ grelu.resources available")
    except ImportError:
        print("  ✗ grelu.resources not available")

    try:
        from grelu import design

        print("  ✓ grelu.design available")
    except ImportError:
        print("  ✗ grelu.design not available")

    try:
        from grelu import interpret

        print("  ✓ grelu.interpret available")
    except ImportError:
        print("  ✗ grelu.interpret not available")

except ImportError as e:
    print(f"✗ gReLU not found: {e}")
    print("  Install from: /hpc/projects/data.science/yangjoon.kim/github_repos/gReLU")

# %% [markdown]
# ## 5. Check Single-Cell Tools

# %%
try:
    import anndata

    print(f"✓ anndata {anndata.__version__}")
except ImportError as e:
    print(f"✗ anndata not found: {e}")

try:
    import scanpy as sc

    print(f"✓ scanpy {sc.__version__}")
except ImportError as e:
    print(f"✗ scanpy not found: {e}")

# %% [markdown]
# ## 6. Check AgenticCRE Package Structure

# %%
# Check if agenticcre package is importable
try:
    import agenticcre

    print("✓ agenticcre package found")

    # Check submodules
    submodules = ["agents", "tools", "data", "similarity", "design", "utils"]

    for submodule in submodules:
        try:
            importlib.import_module(f"agenticcre.{submodule}")
            print(f"  ✓ agenticcre.{submodule}")
        except ImportError:
            print(f"  ✗ agenticcre.{submodule}")

except ImportError as e:
    print(f"✗ agenticcre not found: {e}")
    print("  Run: pip install -e . from project root")

# %% [markdown]
# ## 7. Check AgenticCRE Base Classes

# %%
try:
    from agenticcre.agents.base_agent import BiologicalAgent

    print("✓ BiologicalAgent imported successfully")

    # Create test agent
    test_agent = BiologicalAgent(
        title="Test Biological Agent",
        expertise="testing",
        goal="verify agent system",
        role="test base agent functionality",
    )
    print(f"  Created test agent: {test_agent.title}")
    print(f"  Default model: {test_agent.model}")
    print(f"  Available tools: {len(test_agent.tools)}")

except ImportError as e:
    print(f"✗ BiologicalAgent import failed: {e}")
except Exception as e:
    print(f"✗ Error creating BiologicalAgent: {e}")

# %%
try:
    from agenticcre.tools.grelu_tools import GReLUTools

    print("✓ GReLUTools imported successfully")

    # Create tools instance (won't load model yet - lazy loading)
    tools = GReLUTools(model_name="enformer")
    print(f"  Created GReLUTools instance: {tools.model_name}")

except ImportError as e:
    print(f"✗ GReLUTools import failed: {e}")
except Exception as e:
    print(f"✗ Error creating GReLUTools: {e}")

# %% [markdown]
# ## 8. Check Anthropic SDK and API Key

# %%
try:
    import anthropic

    print(f"✓ anthropic SDK installed")
except ImportError as e:
    print(f"✗ anthropic SDK not found: {e}")
    print("  Install with: pip install anthropic")

# %%
import os

if "ANTHROPIC_API_KEY" in os.environ:
    key = os.environ["ANTHROPIC_API_KEY"]
    # Only show first 8 and last 4 characters for security
    masked_key = f"{key[:8]}...{key[-4:]}" if len(key) > 12 else "***"
    print(f"✓ ANTHROPIC_API_KEY is set ({masked_key})")

    # Test API connection
    try:
        client = anthropic.Anthropic()
        print("  ✓ Anthropic client initialized successfully")
    except Exception as e:
        print(f"  ✗ Error initializing Anthropic client: {e}")
else:
    print("✗ ANTHROPIC_API_KEY not set")
    print("  Should be in ~/.bashrc")
    print("  Or run: export ANTHROPIC_API_KEY=<your_key>")
    print("  ⚠️  NEVER commit API keys to git!")

# %% [markdown]
# ## 9. Check OpenAI API Key (Optional - only for Virtual Lab meetings)

# %%
if "OPENAI_API_KEY" in os.environ:
    key = os.environ["OPENAI_API_KEY"]
    # Only show first 8 and last 4 characters for security
    masked_key = f"{key[:8]}...{key[-4:]}" if len(key) > 12 else "***"
    print(f"✓ OPENAI_API_KEY is set ({masked_key})")
    print("  (Optional - only needed for Virtual Lab meeting functions)")
else:
    print("ℹ OPENAI_API_KEY not set (optional)")
    print("  Only needed if using Virtual Lab's meeting coordination features")

# %% [markdown]
# ## Summary
#
# If all checks passed, you're ready to start development!
#
# ### Next Steps:
# 1. **Load single-cell data**: See `01_data_preprocessing.py`
# 2. **Compute similarities**: See `02_similarity_computation.py`
# 3. **Design workflow**: See `03_minimal_agent_design.py`
# 4. **Meta-agent reasoning**: See `04_meta_agent_reasoning.py`
#
# ### If checks failed:
# - Install missing packages
# - Activate correct conda environment
# - Run `pip install -e .` from project root

# %%
print("\n" + "=" * 60)
print("Setup verification complete!")
print("=" * 60)

# %%
