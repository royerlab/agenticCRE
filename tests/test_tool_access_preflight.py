"""CPU tests for GPU reference preflight invariants."""
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'scripts/tool-access-evaluation/reference_preflight.py'
INPUTS = ROOT / 'analysis/tool-access-evaluation/20261109/inputs/input_manifest.json'
CONTROLLER = ROOT / 'analysis/tool-access-evaluation/20261109/inputs/controller_reference.json'
spec = importlib.util.spec_from_file_location('tool_access_reference_preflight', MODULE)
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


def test_normalized_tasks_preserve_frozen_context_and_caps():
    manifest = json.loads(INPUTS.read_text())
    tasks = [preflight.normalize_task(item, manifest['context']) for item in manifest['tasks']]
    assert [task['id'] for task in tasks] == ['S1', 'S2', 'C1', 'C2', 'W1', 'W2']
    assert all(task['context_id'] == manifest['context_id'] for task in tasks)
    assert [task['max_oracle_evaluations'] for task in tasks] == [3, 3, 6, 6, 610, 610]
    assert tasks[4]['max_iterations'] == tasks[5]['max_iterations'] == 1
    assert tasks[4]['objective_mode'] == 'log_gap'
    assert tasks[5]['objective_mode'] == 'target_only'
    assert all(task['physical_context'] is manifest['context'] for task in tasks)


def test_checkpoint_head_digest_uses_exact_generator_serialization():
    manifest = json.loads(INPUTS.read_text())
    controller = json.loads(CONTROLLER.read_text())
    full = [{'name': str(row['index']), 'timepoint': row['timepoint'],
             'zebrafish_anatomy_ontology_class_fine': row['celltype']}
            for row in controller['head_order']]
    assert preflight.canonical_digest(preflight.head_triples(full)) == manifest['context']['head_order_sha256']
    full[114]['name'] = 'wrong'
    try:
        preflight.head_triples(full)
    except ValueError:
        pass
    else:
        raise AssertionError('Head-order corruption was accepted')


def test_vector_tolerance_and_objective_are_explicit():
    manifest = json.loads(INPUTS.read_text())
    task = preflight.normalize_task(manifest['tasks'][3], manifest['context'])
    vector = [1.0] * 304
    vector[128] = 5.0
    assert preflight.score(vector, task)['objective_score'] == 5.0
    assert preflight.compare_vectors(vector, vector)['pass']
    shifted = vector.copy()
    shifted[128] += 1e-3
    comparison = preflight.compare_vectors(vector, shifted)
    assert not comparison['pass'] and comparison['first_mismatch_indices'] == [128]


def test_loaded_window_must_match_pinned_fasta(tmp_path):
    from pyfaidx import Fasta
    fasta_path = tmp_path / 'genome.fa'
    fasta_path.write_text('>14 dna:chromosome\n' + 'ACGT' * 10 + '\n')
    indexed = Fasta(str(fasta_path), as_raw=True)
    indexed.close()
    checkpoint = tmp_path / 'model.ckpt'
    checkpoint.write_bytes(b'placeholder')
    heads = [{'name': '0', 'timepoint': '24hpf',
              'zebrafish_anatomy_ontology_class_fine': 'myotome'}]
    context = {'checkpoint': {'path': str(checkpoint)},
               'head_order_sha256': preflight.canonical_digest(preflight.head_triples(heads)),
               'head_count': 1, 'minimal_promoter_sha256': 'promoter',
               'cargo_sha256': 'cargo', 'chromosome': '14', 'position': 8,
               'genome': 'GRCz11', 'window_size': 10, 'tss_offset': 3,
               'genome_fasta': {'path': str(fasta_path)}}
    class Kernel:
        chrom = '14'
        tss_start = 8
        genome = 'GRCz11'
        window_size = 10
        tss_offset = 3
        def _get_full_sequence(self):
            return ('ACGT' * 10)[5:15]
    class Backend:
        kernel = Kernel()
        initialization = {'checkpoint_file': str(checkpoint),
                          'minimal_promoter_sha256': 'promoter',
                          'cargo_sha256': 'cargo'}
    Backend.heads = heads
    result = preflight.check_loaded_backend(Backend(), context)
    assert result['genomic_window']['start_0based'] == 5
    assert result['genomic_window']['end_0based_exclusive'] == 15
    Backend.kernel._get_full_sequence = lambda: 'T' * 10
    try:
        preflight.check_loaded_backend(Backend(), context)
    except ValueError as exc:
        assert 'genomic window differs' in str(exc)
    else:
        raise AssertionError('Mismatched model-input window was accepted')
