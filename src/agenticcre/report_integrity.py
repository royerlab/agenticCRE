"""Deterministic report evidence checks. Free prose is never certified."""
import json
import math
import re


def sequence_identity(row):
    if not isinstance(row, dict):
        return None
    return next((row[k] for k in ('sequence_id', 'seq_id', 'id', 'candidate_id')
                 if isinstance(row.get(k), str) and row[k]), None)


def recover_sequences(rows, sources):
    """Recover only exact-ID DNA; conflicting or invalid evidence fails closed."""
    evidence = {}
    for row in sources:
        sid = sequence_identity(row)
        if sid is not None:
            for key in ('sequence', 'final_sequence'):
                value = row.get(key)
                if value is not None and value != "":
                    evidence.setdefault(sid, []).append(value)
    for row in rows:
        sid = row.get('seq_id')
        if not isinstance(sid, str) or not sid:
            row['sequence'] = ''
            row['sequence_error'] = 'invalid sequence ID'
            continue
        values = evidence.get(sid, [])
        normalized = []
        error = None
        for value in values:
            if not isinstance(value, str) or not re.fullmatch('[ACGTacgt]+', value):
                error = 'malformed DNA (only A/C/G/T accepted)'
                break
            normalized.append(value.upper())
        if len(set(normalized)) > 1:
            error = 'conflicting DNA for exact sequence ID'
        if not values:
            error = 'no DNA for exact sequence ID'
        row['sequence'] = '' if error else normalized[0]
        row['sequence_error'] = error
    return rows


def validated_metrics(row):
    """Use the same numeric evidence policy for ranking and claim checks.

    Numeric strings and booleans are rejected even if float() could coerce them.
    """
    if row.get('metric_input_valid') is False:
        raise ValueError('source metrics were not real nonbool numbers')
    raw = (row['target_mean'], row['background_mean'])
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in raw):
        raise ValueError('evidence must contain real nonbool numbers')
    if not all(math.isfinite(x) and x >= 0 for x in raw):
        raise ValueError('metrics must be finite and nonnegative')
    return raw


def validate_claims(text, ranked):
    """Validate explicit claims, not natural language or contract completeness.

    All metrics are pinned to parent ranking; log_gap uses epsilon=0.1.
    Claims: {metric, seq_ids, comparison: eq|all_gt, threshold,
             baseline_ids?: [...]}. Baselines subtract their maximum metric.
    """
    result = {'status': 'failed', 'prose_status': 'unverified',
              'source': 'master_report.json:ranked_candidates',
              'log_gap_definition': 'ln((target_mean+0.1)/(background_mean+0.1))',
              'claims': []}
    blocks = re.findall(r'```report_claims\s*\n(.*?)```', text, re.S)
    try:
        if len(blocks) != 1:
            raise ValueError('exactly one report_claims JSON block required')
        claims = json.loads(blocks[0])
        if not isinstance(claims, list) or not claims:
            raise ValueError('non-empty claim list required')
    except (ValueError, TypeError) as exc:
        result['error'] = str(exc)
        return result
    by_id = {}
    for row in ranked:
        if not isinstance(row, dict) or not isinstance(row.get('seq_id'), str):
            result['error'] = 'malformed ranked evidence or sequence ID'
            return result
        by_id.setdefault(row['seq_id'], []).append(row)
    for claim in claims:
        check = {'claim': claim, 'status': 'failed'}
        try:
            if not isinstance(claim, dict):
                raise ValueError('claim must be an object')
            if set(claim) - {'metric', 'seq_ids', 'comparison', 'threshold', 'baseline_ids'}:
                raise ValueError('unsupported claim fields')
            metric = claim['metric']
            if metric not in ('target_mean', 'background_mean', 'log_gap', 'simple_gap'):
                raise ValueError('unsupported metric')
            def values(ids):
                if not isinstance(ids, list) or not ids or any(not isinstance(s, str) for s in ids) or len(set(ids)) != len(ids):
                    raise ValueError('IDs must be a non-empty unique string list')
                vals = []
                for sid in ids:
                    if len(by_id.get(sid, [])) != 1:
                        raise ValueError('unknown or ambiguous sequence ID: ' + sid)
                    row = by_id[sid][0]
                    t, b = validated_metrics(row)
                    vals.append({'target_mean': t, 'background_mean': b,
                                 'simple_gap': t-b, 'log_gap': math.log(t+0.1) - math.log(b+0.1)}[metric])
                return vals
            actual = values(claim['seq_ids'])
            if 'baseline_ids' in claim:
                baseline = max(values(claim['baseline_ids']))
                actual = [v-baseline for v in actual]
            if not all(math.isfinite(v) for v in actual):
                raise ValueError('nonfinite recomputed evidence')
            threshold = claim['threshold']
            if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
                raise ValueError('finite numeric threshold required')
            comparison = claim['comparison']
            if comparison == 'eq':
                passed = all(round(v, 3) == round(threshold, 3) for v in actual)
            elif comparison == 'all_gt':
                passed = all(v > threshold for v in actual)
            else:
                raise ValueError('unsupported comparison')
            check.update(status='passed' if passed else 'failed', recomputed=actual)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            check['error'] = str(exc)
        result['claims'].append(check)
    result['status'] = 'passed' if all(c['status'] == 'passed' for c in result['claims']) else 'failed'
    return result


def claim_banner(result):
    lines = ['> **REPORT VALIDATION: free-form narrative is UNVERIFIED.** '
             'Only explicit structured claims are checked; contract completeness is not certified.',
             '> Structured claim gate: **' + result['status'].upper() + '**. '
             'Evidence: `master_report.json:ranked_candidates`; '
             '`log_gap = ln((T+0.1)/(B+0.1))`. See `master_report_claims.json`.']
    if result.get('error'):
        lines.append('> Gate error: ' + result['error'])
    for i, check in enumerate(result['claims'], 1):
        if check['status'] != 'passed':
            lines.append('> Claim %d FAILED: %s; recomputed=%s; %s' %
                         (i, json.dumps(check['claim']), check.get('recomputed', 'unavailable'), check.get('error', 'threshold not met')))
    lines.extend(['', '### Deterministic structured-claim results', ''])
    for i, check in enumerate(result['claims'], 1):
        lines.append('- Claim %d: **%s**, values=%s; IDs=%s.' % (
            i, check['status'], check.get('recomputed', 'unavailable'),
            check['claim'].get('seq_ids', []) if isinstance(check['claim'], dict) else []))
    lines.extend(['', '### Unverified narrative', ''])
    return '\n'.join(lines) + '\n\n'
