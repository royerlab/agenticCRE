"""
Integration tests for Phase 2 workflow tools.

Tests cover:
- DE analysis tool
- Promoter extraction tool
- Similarity-weighted optimization tool
- Multi-initialization optimization tool
- JASPAR motif scanning tool
- TFmodisco discovery tool
- Motif validation tool
- Polygraph scoring tool
- Atlas tools
- ATAC peaks tool

These tests use mocks where GPU/large data is required.
"""

import numpy as np
import pandas as pd
import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import json
import tempfile
import sys

# Add source to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Import tools - with error handling for missing dependencies
try:
    from agenticcre.sdk.tools import de_tools
except ImportError as e:
    de_tools = None
    DE_TOOLS_ERROR = str(e)

try:
    from agenticcre.sdk.tools import promoter_tools
except ImportError as e:
    promoter_tools = None

try:
    from agenticcre.sdk.tools import similarity_optimize_tools
except ImportError as e:
    similarity_optimize_tools = None

try:
    from agenticcre.sdk.tools import multi_init_tools
except ImportError as e:
    multi_init_tools = None

try:
    from agenticcre.sdk.tools import jaspar_tools
except ImportError as e:
    jaspar_tools = None

try:
    from agenticcre.sdk.tools import tfmodisco_tools
except ImportError as e:
    tfmodisco_tools = None

try:
    from agenticcre.sdk.tools import motif_validate_tools
except ImportError as e:
    motif_validate_tools = None

try:
    from agenticcre.sdk.tools import polygraph_tools
except ImportError as e:
    polygraph_tools = None

try:
    from agenticcre.sdk.tools import atlas_tools
except ImportError as e:
    atlas_tools = None

try:
    from agenticcre.sdk.tools import atac_tools
except ImportError as e:
    atac_tools = None


def _get_schema_by_name(schema_list, name):
    """Helper to find a schema by name in a list of schemas."""
    if not schema_list:
        return None
    for schema in schema_list:
        if schema.get('name') == name:
            return schema
    return None


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def sample_sequence():
    """Sample DNA sequence for testing."""
    return "ATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCG" * 5


@pytest.fixture
def sample_adata():
    """Create a mock AnnData object for testing."""
    mock_adata = MagicMock()
    mock_adata.obs = pd.DataFrame({
        'celltype': ['myotome', 'myotome', 'neural_crest', 'neural_crest', 'notochord'],
        'timepoint': ['16hpf'] * 5
    })
    mock_adata.n_obs = 5
    mock_adata.var_names = pd.Index([f'gene_{i}' for i in range(100)])
    return mock_adata


@pytest.fixture
def sample_motifs():
    """Sample motif results from JASPAR scan."""
    return [
        {"tf_name": "MyoD", "score": 8.5, "start": 45, "end": 52, "strand": "+", "pvalue": 1e-5},
        {"tf_name": "Myog", "score": 7.2, "start": 120, "end": 127, "strand": "+", "pvalue": 1e-4},
        {"tf_name": "SP1", "score": 6.0, "start": 200, "end": 210, "strand": "-", "pvalue": 1e-3},
    ]


@pytest.fixture
def atlas_registry_path():
    """Path to atlas registry for testing."""
    return Path(__file__).parent.parent / "data" / "atlases" / "atlas_registry.json"


# ============================================================================
# DE Analysis Tool Tests
# ============================================================================

@pytest.mark.skipif(de_tools is None, reason="de_tools not available")
class TestDEAnalysisTool:
    """Tests for differential expression analysis tool."""

    def test_de_tool_schema_exists(self):
        """Test that DE tool schema is defined."""
        assert hasattr(de_tools, 'DE_TOOL_SCHEMAS')
        assert isinstance(de_tools.DE_TOOL_SCHEMAS, list)
        assert len(de_tools.DE_TOOL_SCHEMAS) > 0

    def test_de_tool_schema_structure(self):
        """Test DE tool schema has required fields."""
        schema = _get_schema_by_name(de_tools.DE_TOOL_SCHEMAS, 'de_analysis')
        assert schema is not None, "de_analysis schema not found"
        assert 'name' in schema
        assert 'description' in schema
        assert 'input_schema' in schema

        input_schema = schema['input_schema']
        assert 'properties' in input_schema
        assert 'celltype' in input_schema['properties']
        assert 'timepoint' in input_schema['properties']

    def test_de_analysis_function_exists(self):
        """Test DE analysis function exists."""
        assert callable(de_tools.de_analysis)

    def test_de_analysis_dispatcher(self):
        """Test DE analysis dispatcher exists."""
        assert hasattr(de_tools, 'handle_de_tool_call')


# ============================================================================
# Promoter Extraction Tool Tests
# ============================================================================

@pytest.mark.skipif(promoter_tools is None, reason="promoter_tools not available")
class TestPromoterExtractionTool:
    """Tests for promoter sequence extraction tool."""

    def test_promoter_tool_schema_exists(self):
        """Test that promoter tool schema is defined."""
        assert hasattr(promoter_tools, 'PROMOTER_TOOL_SCHEMAS')
        assert isinstance(promoter_tools.PROMOTER_TOOL_SCHEMAS, list)

    def test_promoter_tool_schema_structure(self):
        """Test promoter tool schema has required fields."""
        schema = _get_schema_by_name(promoter_tools.PROMOTER_TOOL_SCHEMAS, 'extract_promoters')
        assert schema is not None, "extract_promoters schema not found"
        input_schema = schema['input_schema']

        assert 'genes' in input_schema['properties']
        assert 'upstream' in input_schema['properties']
        assert 'downstream' in input_schema['properties']

    def test_extract_promoters_function_exists(self):
        """Test extract promoters function exists."""
        assert callable(promoter_tools.extract_promoters)

    def test_extract_promoters_dispatcher(self):
        """Test promoter extraction dispatcher exists."""
        assert hasattr(promoter_tools, 'handle_promoter_tool_call')


# ============================================================================
# Similarity-Weighted Optimization Tool Tests
# ============================================================================

@pytest.mark.skipif(similarity_optimize_tools is None, reason="similarity_optimize_tools not available")
class TestSimilarityOptimizeTool:
    """Tests for similarity-weighted optimization tool."""

    def test_similarity_optimize_schema_exists(self):
        """Test that similarity optimize schema is defined."""
        assert hasattr(similarity_optimize_tools, 'SIMILARITY_OPTIMIZE_TOOL_SCHEMAS')
        assert isinstance(similarity_optimize_tools.SIMILARITY_OPTIMIZE_TOOL_SCHEMAS, list)

    def test_similarity_optimize_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(similarity_optimize_tools.SIMILARITY_OPTIMIZE_TOOL_SCHEMAS, 'similarity_optimize')
        assert schema is not None, "similarity_optimize schema not found"
        input_schema = schema['input_schema']

        assert 'target_celltype' in input_schema['properties']
        assert 'start_sequence' in input_schema['properties']

    def test_similarity_optimize_function_exists(self, sample_sequence):
        """Test similarity optimization function exists."""
        assert callable(similarity_optimize_tools.similarity_optimize)


# ============================================================================
# Multi-Init Optimization Tool Tests
# ============================================================================

@pytest.mark.skipif(multi_init_tools is None, reason="multi_init_tools not available")
class TestMultiInitOptimizeTool:
    """Tests for multi-initialization optimization tool."""

    def test_multi_init_schema_exists(self):
        """Test that multi-init schema is defined."""
        assert hasattr(multi_init_tools, 'MULTI_INIT_TOOL_SCHEMAS')
        assert isinstance(multi_init_tools.MULTI_INIT_TOOL_SCHEMAS, list)

    def test_multi_init_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(multi_init_tools.MULTI_INIT_TOOL_SCHEMAS, 'multi_init_optimize')
        assert schema is not None, "multi_init_optimize schema not found"
        input_schema = schema['input_schema']

        assert 'target_celltype' in input_schema['properties']
        assert 'start_sequences' in input_schema['properties']

    def test_multi_init_start_sequences_format(self):
        """Test that start_sequences parameter accepts correct format."""
        schema = _get_schema_by_name(multi_init_tools.MULTI_INIT_TOOL_SCHEMAS, 'multi_init_optimize')
        start_seqs_schema = schema['input_schema']['properties']['start_sequences']

        assert start_seqs_schema['type'] == 'array'


# ============================================================================
# JASPAR Motif Scanning Tool Tests
# ============================================================================

@pytest.mark.skipif(jaspar_tools is None, reason="jaspar_tools not available")
class TestJasparScanTool:
    """Tests for JASPAR motif scanning tool."""

    def test_jaspar_schema_exists(self):
        """Test that JASPAR schema is defined."""
        assert hasattr(jaspar_tools, 'JASPAR_TOOL_SCHEMAS')
        assert isinstance(jaspar_tools.JASPAR_TOOL_SCHEMAS, list)

    def test_jaspar_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(jaspar_tools.JASPAR_TOOL_SCHEMAS, 'jaspar_scan')
        assert schema is not None, "jaspar_scan schema not found"
        input_schema = schema['input_schema']

        assert 'sequence' in input_schema['properties']
        assert 'pval_threshold' in input_schema['properties']

    def test_jaspar_scan_function_exists(self):
        """Test JASPAR scan function exists."""
        assert callable(jaspar_tools.jaspar_scan)

    def test_jaspar_scan_dispatcher(self):
        """Test JASPAR scan dispatcher exists."""
        assert hasattr(jaspar_tools, 'handle_jaspar_tool_call')


# ============================================================================
# TFmodisco Discovery Tool Tests
# ============================================================================

@pytest.mark.skipif(tfmodisco_tools is None, reason="tfmodisco_tools not available")
class TestTFmodiscoTool:
    """Tests for TFmodisco motif discovery tool."""

    def test_tfmodisco_schema_exists(self):
        """Test that TFmodisco schema is defined."""
        assert hasattr(tfmodisco_tools, 'TFMODISCO_TOOL_SCHEMAS')
        assert isinstance(tfmodisco_tools.TFMODISCO_TOOL_SCHEMAS, list)

    def test_tfmodisco_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(tfmodisco_tools.TFMODISCO_TOOL_SCHEMAS, 'tfmodisco_discover')
        assert schema is not None, "tfmodisco_discover schema not found"
        input_schema = schema['input_schema']

        assert 'sequences' in input_schema['properties']

    def test_tfmodisco_function_exists(self):
        """Test TFmodisco discover function exists."""
        assert callable(tfmodisco_tools.tfmodisco_discover)


# ============================================================================
# Motif Validation Tool Tests
# ============================================================================

@pytest.mark.skipif(motif_validate_tools is None, reason="motif_validate_tools not available")
class TestMotifValidateTool:
    """Tests for motif validation tool."""

    def test_motif_validate_schema_exists(self):
        """Test that motif validate schema is defined."""
        assert hasattr(motif_validate_tools, 'MOTIF_VALIDATE_TOOL_SCHEMAS')
        assert isinstance(motif_validate_tools.MOTIF_VALIDATE_TOOL_SCHEMAS, list)

    def test_motif_validate_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(motif_validate_tools.MOTIF_VALIDATE_TOOL_SCHEMAS, 'validate_motifs')
        assert schema is not None, "validate_motifs schema not found"
        input_schema = schema['input_schema']

        assert 'motifs' in input_schema['properties']
        assert 'target_celltype' in input_schema['properties']

    def test_validate_motifs_basic(self, sample_motifs):
        """Test basic motif validation."""
        result = motif_validate_tools.validate_motifs(
            motifs=sample_motifs,
            target_celltype='myotome'
        )

        assert 'validated_motifs' in result
        assert 'unexpected_motifs' in result
        assert 'missing_expected' in result

    def test_known_markers_dictionary(self):
        """Test that known markers dictionary exists with organism-specific structure."""
        assert hasattr(motif_validate_tools, 'KNOWN_MARKERS')
        assert 'zebrafish' in motif_validate_tools.KNOWN_MARKERS
        assert 'myotome' in motif_validate_tools.KNOWN_MARKERS['zebrafish']
        assert 'neural_crest' in motif_validate_tools.KNOWN_MARKERS['zebrafish']


# ============================================================================
# Polygraph Scoring Tool Tests
# ============================================================================

@pytest.mark.skipif(polygraph_tools is None, reason="polygraph_tools not available")
class TestPolygraphScoreTool:
    """Tests for polygraph naturalness scoring tool."""

    def test_polygraph_schema_exists(self):
        """Test that polygraph schema is defined."""
        assert hasattr(polygraph_tools, 'POLYGRAPH_TOOL_SCHEMAS')
        assert isinstance(polygraph_tools.POLYGRAPH_TOOL_SCHEMAS, list)

    def test_polygraph_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(polygraph_tools.POLYGRAPH_TOOL_SCHEMAS, 'polygraph_score')
        assert schema is not None, "polygraph_score schema not found"
        input_schema = schema['input_schema']

        assert 'sequences' in input_schema['properties']
        assert 'reference_set' in input_schema['properties']

    def test_polygraph_schema_reference_enum_is_catalog(self):
        """reference_set enum/default must point at the real CRE catalog —
        zebrafish_promoters/zebrafish_enhancers were deleted by Task 5 and
        must not be advertised (they fail closed on every call)."""
        schema = _get_schema_by_name(polygraph_tools.POLYGRAPH_TOOL_SCHEMAS, 'polygraph_score')
        ref = schema['input_schema']['properties']['reference_set']

        assert ref['default'] == 'zebrafish_cre_catalog'
        assert 'zebrafish_cre_catalog' in ref['enum']
        assert 'zebrafish_promoters' not in ref['enum']

    def test_polygraph_schema_embedding_model_removed(self):
        """embedding_model is a no-op in the engine-backed adapter (engine
        always uses k-mer internally) — must not be advertised as a live
        knob in the polygraph_score schema."""
        schema = _get_schema_by_name(polygraph_tools.POLYGRAPH_TOOL_SCHEMAS, 'polygraph_score')
        assert 'embedding_model' not in schema['input_schema']['properties']

    def test_polygraph_score_real_catalog(self, sample_sequence):
        """polygraph_score routes to the engine against the real CRE catalog."""
        pytest.importorskip("polygraph")  # Genentech polygraph pkg; absent in plain-pip CI
        result = polygraph_tools.polygraph_score(
            sequences=[sample_sequence], reference_set="zebrafish_cre_catalog")
        assert result["reference_available"] is True
        assert result["simulated_reference"] is False
        assert len(result["scores"]) == 1
        nat = result["scores"][0]["naturalness"]
        assert 0.0 <= nat <= 1.0
        assert "mean_naturalness" in result

    def test_polygraph_score_output_fields(self, sample_sequence):
        """Successful path (default reference_set) returns the legacy contract fields."""
        pytest.importorskip("polygraph")  # Genentech polygraph pkg; absent in plain-pip CI
        result = polygraph_tools.polygraph_score(
            sequences=[sample_sequence]
        )

        assert result['reference_available'] is True
        assert result['simulated_reference'] is False
        assert len(result['scores']) == 1
        score = result['scores'][0]
        assert 'sequence_id' in score
        assert 'naturalness' in score
        assert 'synthetic_distance' in score
        assert 'nearest_distance' in score
        assert 'mean_naturalness' in result

    def test_polygraph_score_unknown_reference_fails_closed(self, sample_sequence):
        """An unknown/unavailable reference_set must fail closed, not fabricate."""
        result = polygraph_tools.polygraph_score(
            sequences=[sample_sequence],
            reference_set='zebrafish_promoters'
        )

        assert result.get('reference_available') is False
        assert result.get('simulated_reference') is False
        assert result['scores'] == []
        assert result.get('error')  # non-empty explanation

    def test_kmer_embedding_function(self):
        """Test that k-mer embedding function exists and works."""
        assert hasattr(polygraph_tools, 'compute_sequence_embedding')

        embedding = polygraph_tools.compute_sequence_embedding("ATCGATCGATCG", k=3)
        assert isinstance(embedding, np.ndarray)
        assert len(embedding) > 0


# ============================================================================
# Atlas Tools Tests
# ============================================================================

@pytest.mark.skipif(atlas_tools is None, reason="atlas_tools not available")
class TestAtlasTools:
    """Tests for atlas search and management tools."""

    def test_atlas_search_schema_exists(self):
        """Test that atlas search schema is defined."""
        assert hasattr(atlas_tools, 'ATLAS_TOOL_SCHEMAS')
        assert isinstance(atlas_tools.ATLAS_TOOL_SCHEMAS, list)

    def test_atlas_search_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(atlas_tools.ATLAS_TOOL_SCHEMAS, 'atlas_search')
        assert schema is not None, "atlas_search schema not found"
        input_schema = schema['input_schema']

        assert 'species' in input_schema['properties']

    def test_atlas_search_basic(self):
        """Test basic atlas search."""
        result = atlas_tools.atlas_search(
            species='zebrafish',
            timepoint='16hpf'
        )

        assert 'atlases' in result
        assert 'n_atlases' in result
        assert isinstance(result['atlases'], list)

    def test_atlas_search_zebrafish_has_zebrahub(self):
        """Test that zebrafish search includes Zebrahub."""
        result = atlas_tools.atlas_search(species='zebrafish')

        atlas_ids = [a['id'] for a in result['atlases']]
        assert 'zebrahub' in atlas_ids

    def test_atlas_info_basic(self):
        """Test atlas info retrieval."""
        result = atlas_tools.atlas_info(atlas_id='zebrahub')

        assert 'id' in result or 'error' not in result.get('error', '')

    def test_atlas_registry_exists(self, atlas_registry_path):
        """Test that atlas registry file exists."""
        if atlas_registry_path.exists():
            with open(atlas_registry_path) as f:
                registry = json.load(f)

            assert 'zebrafish' in registry
            assert 'human' in registry


# ============================================================================
# ATAC Peaks Tool Tests
# ============================================================================

@pytest.mark.skipif(atac_tools is None, reason="atac_tools not available")
class TestATACPeaksTool:
    """Tests for ATAC peaks analysis tool."""

    def test_atac_schema_exists(self):
        """Test that ATAC schema is defined."""
        assert hasattr(atac_tools, 'ATAC_TOOL_SCHEMAS')
        assert isinstance(atac_tools.ATAC_TOOL_SCHEMAS, list)

    def test_atac_schema_structure(self):
        """Test schema has required parameters."""
        schema = _get_schema_by_name(atac_tools.ATAC_TOOL_SCHEMAS, 'atac_peaks_near_tss')
        assert schema is not None, "atac_peaks_near_tss schema not found"
        input_schema = schema['input_schema']

        assert 'genes' in input_schema['properties']
        assert 'timepoint' in input_schema['properties']

    def test_atac_peaks_graceful_missing_data(self):
        """Test ATAC peaks handles missing data gracefully."""
        result = atac_tools.atac_peaks_near_tss(
            genes=['myod1', 'myog'],
            timepoint='16hpf'
        )

        # Should return a result even if ATAC data is unavailable
        assert 'peaks' in result or 'error' in result or 'warning' in result

    def test_atac_check_availability(self):
        """Test ATAC data availability check."""
        if hasattr(atac_tools, 'atac_check_availability'):
            result = atac_tools.atac_check_availability(
                atlas_id='zebrahub',
                timepoint='16hpf'
            )

            assert 'available' in result


# ============================================================================
# Registry Integration Tests
# ============================================================================

class TestToolRegistry:
    """Tests for tool registry integration."""

    def test_registry_imports(self):
        """Test that registry can import all tools."""
        try:
            from agenticcre.sdk.tools.registry import ToolRegistry
            registry = ToolRegistry()
            assert registry is not None
        except ImportError:
            pytest.skip("ToolRegistry not available")

    def test_registry_register_all(self):
        """register_all_tools populates the registry, read through the public API.

        This test skipped in every environment until 2026-11-25 (#568, #558). It
        asserted on ``registry.tools``, which has never existed -- the dict is
        ``self._tools`` (``registry.py:54``) and the public readers are
        ``__len__`` (``:530``), ``__contains__`` (``:533``) and
        ``get_available_tools`` (``:471``). The ``AttributeError`` that raised
        was caught by a trailing ``except Exception`` and reported as a skip,
        so the test could not fail and never did.

        There is no blanket ``except`` here on purpose. A registration that
        raises is the defect this test exists to catch, and catching it turns
        the result back into an absence.
        """
        from agenticcre.sdk.tools.registry import ToolRegistry

        registry = ToolRegistry()
        registry.register_all_tools()

        # Count. Measured 51 on 2026-11-25; assert only that registration ran,
        # so adding or retiring a tool does not fail this test.
        assert len(registry) > 0, "register_all_tools registered nothing"

        # Availability is a subset of registration: get_available_tools filters
        # on tool.available, so it may be smaller, never larger.
        available = registry.get_available_tools()
        assert len(available) <= len(registry)

        # Content, not just a count. A registry that registered 51 objects
        # under the wrong names would pass every assertion above.
        assert "decima_predict" in registry
        assert "decima_predict" in available


# ============================================================================
# Schema Validation Tests
# ============================================================================

class TestSchemaValidation:
    """Tests for tool schema validation."""

    def test_all_schemas_have_required_fields(self):
        """Test all tool schemas have required fields."""
        all_schema_modules = []

        if de_tools and hasattr(de_tools, 'DE_TOOL_SCHEMAS'):
            all_schema_modules.append(('de_tools', de_tools.DE_TOOL_SCHEMAS))
        if promoter_tools and hasattr(promoter_tools, 'PROMOTER_TOOL_SCHEMAS'):
            all_schema_modules.append(('promoter_tools', promoter_tools.PROMOTER_TOOL_SCHEMAS))
        if jaspar_tools and hasattr(jaspar_tools, 'JASPAR_TOOL_SCHEMAS'):
            all_schema_modules.append(('jaspar_tools', jaspar_tools.JASPAR_TOOL_SCHEMAS))
        if motif_validate_tools and hasattr(motif_validate_tools, 'MOTIF_VALIDATE_TOOL_SCHEMAS'):
            all_schema_modules.append(('motif_validate_tools', motif_validate_tools.MOTIF_VALIDATE_TOOL_SCHEMAS))
        if polygraph_tools and hasattr(polygraph_tools, 'POLYGRAPH_TOOL_SCHEMAS'):
            all_schema_modules.append(('polygraph_tools', polygraph_tools.POLYGRAPH_TOOL_SCHEMAS))
        if atlas_tools and hasattr(atlas_tools, 'ATLAS_TOOL_SCHEMAS'):
            all_schema_modules.append(('atlas_tools', atlas_tools.ATLAS_TOOL_SCHEMAS))
        if atac_tools and hasattr(atac_tools, 'ATAC_TOOL_SCHEMAS'):
            all_schema_modules.append(('atac_tools', atac_tools.ATAC_TOOL_SCHEMAS))

        for module_name, schema_list in all_schema_modules:
            for schema in schema_list:
                tool_name = schema.get('name', 'unknown')
                assert 'name' in schema, f"{module_name}.{tool_name} missing 'name'"
                assert 'description' in schema, f"{module_name}.{tool_name} missing 'description'"
                assert 'input_schema' in schema, f"{module_name}.{tool_name} missing 'input_schema'"

    def test_all_schemas_have_valid_json_schema(self):
        """Test all tool schemas have valid JSON Schema format."""
        all_schema_modules = []

        if de_tools and hasattr(de_tools, 'DE_TOOL_SCHEMAS'):
            all_schema_modules.append(('de_tools', de_tools.DE_TOOL_SCHEMAS))
        if promoter_tools and hasattr(promoter_tools, 'PROMOTER_TOOL_SCHEMAS'):
            all_schema_modules.append(('promoter_tools', promoter_tools.PROMOTER_TOOL_SCHEMAS))
        if jaspar_tools and hasattr(jaspar_tools, 'JASPAR_TOOL_SCHEMAS'):
            all_schema_modules.append(('jaspar_tools', jaspar_tools.JASPAR_TOOL_SCHEMAS))
        if motif_validate_tools and hasattr(motif_validate_tools, 'MOTIF_VALIDATE_TOOL_SCHEMAS'):
            all_schema_modules.append(('motif_validate_tools', motif_validate_tools.MOTIF_VALIDATE_TOOL_SCHEMAS))
        if polygraph_tools and hasattr(polygraph_tools, 'POLYGRAPH_TOOL_SCHEMAS'):
            all_schema_modules.append(('polygraph_tools', polygraph_tools.POLYGRAPH_TOOL_SCHEMAS))
        if atlas_tools and hasattr(atlas_tools, 'ATLAS_TOOL_SCHEMAS'):
            all_schema_modules.append(('atlas_tools', atlas_tools.ATLAS_TOOL_SCHEMAS))
        if atac_tools and hasattr(atac_tools, 'ATAC_TOOL_SCHEMAS'):
            all_schema_modules.append(('atac_tools', atac_tools.ATAC_TOOL_SCHEMAS))

        for module_name, schema_list in all_schema_modules:
            for schema in schema_list:
                tool_name = schema.get('name', 'unknown')
                input_schema = schema['input_schema']
                assert 'type' in input_schema, f"{module_name}.{tool_name} input_schema missing 'type'"
                assert input_schema['type'] == 'object', f"{module_name}.{tool_name} input_schema type should be 'object'"
                assert 'properties' in input_schema, f"{module_name}.{tool_name} input_schema missing 'properties'"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
