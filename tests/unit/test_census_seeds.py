"""Local indexed-FASTA integration; no model/scientific validation implied."""
import importlib.util
import json
from pathlib import Path

import pytest

from agenticcre.tools.census_seeds import promoter_seeds


@pytest.fixture
def references(tmp_path):
    fasta = tmp_path / 'fixture.fa'
    fasta.write_text('>chr1\n' + 'AACCGT' * 500 + '\n')
    rows = []
    for i in range(7):
        rows.append(f'chr1\tfixture\tgene\t{201+i*300}\t{251+i*300}\t.\t{"-" if i % 2 else "+"}\t.\tgene_id "ENSG{i}.1";')
    rows += [
        'chr1\tfixture\tgene\t1\t20\t.\t+\t.\tgene_id "EDGE";',
        'chr1\tfixture\tgene\t2900\t3000\t.\t-\t.\tgene_id "RIGHT";',
        'chr1\tfixture\tgene\t400\t500\t.\t+\t.\tgene_id "AMBIG";',
        'chr1\tfixture\tgene\t600\t700\t.\t+\t.\tgene_id "AMBIG.2";',
    ]
    gtf = tmp_path / 'fixture.gtf'
    gtf.write_text('\n'.join(rows) + '\n')
    return dict(fasta_path=fasta, gtf_path=gtf, assembly='GRCh38',
                annotation_assembly='hg38', annotation_release='fixture-v1')


def de(ids):
    return {'organism': 'human', 'census_version': 'fixture-census-v1',
            'top_genes': [{'feature_id': x, 'log2fc': 2., 'adj_pval': .01} for x in ids]}


def test_seven_seeds_and_strand_coordinates(references):
    result = promoter_seeds(de([f'ENSG{i}' for i in range(7)]), **references)
    assert len(result['sequences']) == 7
    assert not result['rejected']
    plus, minus = result['sequences'][:2]
    assert (plus['start'], plus['end'], plus['tss']) == (100, 300, 200)
    assert (minus['start'], minus['end'], minus['tss']) == (451, 651, 550)
    genome = 'AACCGT' * 500
    assert plus['sequence'] == genome[100:300]
    assert minus['sequence'] == genome[451:651].translate(str.maketrans('ACGT', 'TGCA'))[::-1]
    assert all(row['length'] == 200 for row in result['sequences'])
    assert result['annotation_release'] == 'fixture-v1'


def test_rejections_are_explicit(references):
    result = promoter_seeds(de(['ENSG0', 'ENSG0.3', 'EDGE', 'RIGHT', 'AMBIG', 'MISSING']), **references)
    assert len(result['sequences']) == 1
    assert [row['reason'] for row in result['rejected']] == [
        'duplicate_de_id', 'contig_boundary', 'contig_boundary',
        'ambiguous_gene_loci', 'missing_coordinates']


@pytest.mark.parametrize('key,value', [('annotation_assembly', 'GRCm39'), ('annotation_release', ''), ('assembly', 'mm10'), ('upstream', -1)])
def test_invalid_reference_metadata(references, key, value):
    references[key] = value
    with pytest.raises(ValueError):
        promoter_seeds(de(['ENSG0']), **references)


def test_cli_extract_and_rank_local_artifacts(references, tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[2] / 'scripts/census_seeds/pipeline.py'
    spec = importlib.util.spec_from_file_location('census_pipeline', script)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    source, output = tmp_path / 'de.json', tmp_path / 'seeds.json'
    source.write_text(json.dumps(de([f'ENSG{i}' for i in range(7)])))
    args = ['pipeline', 'extract', '--input', str(source), '--output', str(output)]
    for key, value in references.items():
        args += ['--' + key.replace('_path', '').replace('_', '-'), str(value)]
    monkeypatch.setattr('sys.argv', args); module.main()
    seeds = json.loads(output.read_text())['sequences']
    artifacts = []
    for i, seed in enumerate(seeds):
        trajectory = tmp_path / f'{i}.csv'
        trajectory.write_text(f"round,specificity,sequence\n0,0,{seed['sequence']}\n1,{i},{'C' * 200}\n2,-1,{'G' * 200}\n")
        artifact = tmp_path / f'{i}.json'
        artifact.write_text(json.dumps({'seed': seed, 'optimizer_config': {'model': 'fixture'}, 'result': {'output_csv': str(trajectory), 'model': 'fixture', 'organism': 'human', 'objective': 'difference', 'objective_formula': 'T - B', 'prediction_scale': 'native_model_output', 'target_indices': [0], 'off_target_indices': [1], 'best_iteration': 1, 'best_score': i, 'best_sequence': 'C' * 200}}))
        artifacts.append(str(artifact))
    ranked = tmp_path / 'ranked.tsv'
    monkeypatch.setattr('sys.argv', ['pipeline', 'rank', *artifacts, '--output', str(ranked)])
    module.main()
    assert ranked.read_text().splitlines()[1].startswith('ENSG6\t6.0\t')
    assert len(ranked.read_text().splitlines()) == 8
    # A lower final round must not replace the optimizer's actual winner.
    assert '\t6.0\t1\t' in ranked.read_text().splitlines()[1]
    original = json.loads(Path(artifacts[0]).read_text())
    for field, value, message in [
        ('model', 'other-model', 'resolved'),
        ('best_score', 99, 'disagrees'),
        ('best_iteration', 77, 'exactly one'),
        ('best_sequence', 'T' * 200, 'sequence'),
        ('best_iteration', True, 'nonnegative integer'),
    ]:
        changed = json.loads(json.dumps(original))
        changed['result'][field] = value
        Path(artifacts[0]).write_text(json.dumps(changed))
        with pytest.raises(ValueError, match=message):
            module.main()
    Path(artifacts[0]).write_text(json.dumps(original))
    trajectory = Path(original['result']['output_csv'])
    for content, message in [('round,specificity,sequence\n', 'empty'),
                             ('round,specificity,sequence\n1,nan,CCCC\n', 'Nonfinite')]:
        trajectory.write_text(content)
        with pytest.raises(ValueError, match=message):
            module.main()

    trajectory.write_text(f"round,specificity,sequence\n0,0,{original['seed']['sequence']}\n1,0,{'C' * 200}\n2,9,{'G' * 200}\n")
    with pytest.raises(ValueError, match='not the trajectory optimum'):
        module.main()
    trajectory.write_text(f"round,specificity,sequence\n0,0,{'T' * 200}\n1,0,{'C' * 200}\n")
    with pytest.raises(ValueError, match='seed lineage'):
        module.main()
