#!/usr/bin/env python3
"""Reproducible staged Census DE/promoter preparation and optimizer handoff."""
import argparse
import csv
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='stage', required=True)
    de = sub.add_parser('de')
    de.add_argument('--target', required=True)
    de.add_argument('--off-target', action='append', required=True)
    de.add_argument('--tissue', required=True)
    de.add_argument('--organism', choices=['human', 'mouse'], required=True)
    de.add_argument('--census-version', required=True)
    de.add_argument('--max-cells', type=int, default=5000)
    de.add_argument('--seed', type=int, default=0)
    de.add_argument('--n-genes', type=int, default=20)
    extract = sub.add_parser('extract')
    extract.add_argument('--input', required=True)
    for name in ['fasta', 'gtf', 'assembly', 'annotation-assembly', 'annotation-release']:
        extract.add_argument('--' + name, required=True)
    optimize = sub.add_parser('optimize')
    optimize.add_argument('--input', required=True)
    optimize.add_argument('--index', type=int, required=True)
    optimize.add_argument('--config', required=True, help='JSON grelu_optimize kwargs; explicit model/track mapping required')
    rank = sub.add_parser('rank')
    rank.add_argument('results', nargs='+')
    for command in [de, extract, optimize, rank]:
        command.add_argument('--output', required=True)
    args = parser.parse_args()
    if args.stage == 'de':
        from agenticcre.sdk.tools.census_tools import census_de_genes
        result = census_de_genes(target_celltype=args.target, off_target_celltypes=args.off_target,
            tissue=args.tissue, organism=args.organism, census_version=args.census_version,
            max_cells=args.max_cells, n_genes=args.n_genes, seed=args.seed)
    elif args.stage == 'extract':
        from agenticcre.tools.census_seeds import promoter_seeds
        result = promoter_seeds(json.loads(Path(args.input).read_text()), fasta_path=args.fasta,
            gtf_path=args.gtf, assembly=args.assembly, annotation_assembly=args.annotation_assembly,
            annotation_release=args.annotation_release)
    elif args.stage == 'optimize':
        from agenticcre.sdk.tools.grelu_tools import grelu_optimize
        source = json.loads(Path(args.input).read_text())
        if args.index < 0 or args.index >= len(source['sequences']):
            raise ValueError('Seed index must be within the input sequence list')
        seed = source['sequences'][args.index]
        config = json.loads(Path(args.config).read_text())
        if not {'model', 'target_celltype', 'off_target_celltypes', 'organism', 'seed'} <= config.keys():
            raise ValueError('Explicit model, organism, target/off-target tracks and seed required')
        if config['organism'] != source['census']['organism']:
            raise ValueError('Optimizer organism does not match seed provenance')
        if config['model'] == 'borzoi':
            raise ValueError('Borzoi requires a validated construct-context adapter; bare promoters are unsupported')
        if 'start_sequence' in config or 'element_length' in config:
            raise ValueError('Seed sequence and length come from the input artifact')
        result = grelu_optimize(start_sequence=seed['sequence'], element_length=seed['length'], **config)
        if 'error' in result:
            raise RuntimeError(result)
        result = {'seed': seed, 'provenance': source, 'optimizer_config': config, 'result': result}
    else:
        rows = []
        config_reference = None
        for filename in args.results:
            artifact = json.loads(Path(filename).read_text())
            config = artifact['optimizer_config']
            comparison = {k: v for k, v in config.items() if k not in ('seed', 'output_csv')}
            if config_reference is not None and comparison != config_reference:
                raise ValueError('Cannot rank incompatible model/objective/track configurations')
            config_reference = comparison
            result = artifact['result']
            if 'error' in result:
                raise ValueError(f'Optimizer failed: {filename}: {result["error"]}')
            identity_keys = ('model', 'organism', 'objective', 'objective_formula',
                             'prediction_scale', 'target_indices', 'off_target_indices')
            if any(key not in result for key in identity_keys):
                raise ValueError('Resolved model/objective/track identity required in optimizer result')
            identity = {key: result[key] for key in identity_keys}
            if rows and identity != resolved_reference:
                raise ValueError('Cannot rank incompatible resolved model/objective/track identities')
            resolved_reference = identity
            trajectory = result.get('output_csv')
            if not trajectory:
                raise ValueError('Optimizer output_csv trajectory required for auditable ranking')
            with open(trajectory) as handle:
                history = list(csv.DictReader(handle))
            if not history:
                raise ValueError('Optimizer trajectory is empty')
            import math
            if any(not math.isfinite(float(row['specificity'])) for row in history):
                raise ValueError('Nonfinite trajectory specificity')
            best_iteration = result.get('best_iteration')
            if isinstance(best_iteration, bool) or not isinstance(best_iteration, int) or best_iteration < 0:
                raise ValueError('best_iteration must be a nonnegative integer')
            seed = artifact['seed']
            initial = [row for row in history if int(row['round']) == 0]
            if len(initial) != 1 or initial[0].get('sequence') != seed['sequence'] or len(seed['sequence']) != seed['length']:
                raise ValueError('Trajectory round zero does not match seed lineage')
            winner = [row for row in history if int(row['round']) == best_iteration]
            if len(winner) != 1:
                raise ValueError('Expected exactly one trajectory row for best_iteration')
            score = float(winner[0]['specificity'])
            if not math.isfinite(float(result['best_score'])) or not math.isclose(score, float(result['best_score']), rel_tol=1e-6, abs_tol=1e-8):
                raise ValueError('Winner trajectory score disagrees with best_score')
            if score < max(float(row['specificity']) for row in history) - 1e-8:
                raise ValueError('Declared winner is not the trajectory optimum')
            if len(result['best_sequence']) != seed['length']:
                raise ValueError('Winner sequence length disagrees with seed')
            if winner[0].get('sequence') != result['best_sequence']:
                raise ValueError('Winner trajectory sequence disagrees with best_sequence')
            rows.append({'feature_id': artifact['seed']['feature_id'], 'best_specificity': score,
                         'best_iteration': result['best_iteration'],
                         'result_path': filename, 'trajectory_path': trajectory})
        rows.sort(key=lambda row: (-row['best_specificity'], row['feature_id']))
        with open(args.output, 'w') as handle:
            writer = csv.DictWriter(handle, fieldnames=['feature_id', 'best_specificity', 'best_iteration', 'result_path', 'trajectory_path'], delimiter='\t')
            writer.writeheader(); writer.writerows(rows)
        return
    if 'error' in result:
        raise RuntimeError(result)
    Path(args.output).write_text(json.dumps(result, indent=2) + '\n')
    if args.stage == 'de':
        rows = result.get('top_genes', [])
        with open(str(args.output) + '.tsv', 'w') as handle:
            columns = list(rows[0]) if rows else ['feature_id']
            writer = csv.DictWriter(handle, fieldnames=columns, delimiter='\t')
            writer.writeheader(); writer.writerows(rows)


if __name__ == '__main__':
    main()
