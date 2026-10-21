#!/usr/bin/env python3
"""Evaluate timeout functions extracted from the pinned 2.1.291 native CLI.

No API calls. This verifies native timeout computation, not a live delayed MCP
transport call. The long real GPU tool calls provide separate runtime evidence.
Unknown binary layouts fail closed; no approximate reimplementation is used.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli-path', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    path = args.cli_path.resolve()
    binary = path.read_bytes()
    marker = binary.find(b'.CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT??')
    if marker < 0:
        raise ValueError('Pinned binary does not contain the expected idle timeout setting')
    left = binary.rfind(b'function $o(', 0, marker)
    right = binary.find(b'var Dr=', marker)
    if left < 0 or right < 0 or right-left > 1200:
        raise ValueError('Unrecognized native timeout function layout; manually inspect this version')
    excerpt = binary[left:right].decode()
    default_marker = binary.rfind(b'var Mr=', 0, marker)
    default = re.match(rb'var Mr=([0-9e]+),', binary[default_marker:]).group(1).decode()
    assert b'var Qu=2147483647;' in binary
    program = 'let a={}; const Mr=' + default + ',Qu=2147483647;\n' + excerpt + r'''
const cases = [
  {name:'old_unrecognized_idle_key',env:{MCP_TOOL_IDLE_TIMEOUT:14400000,MCP_TOOL_TIMEOUT:14400000},expected:1800000},
  {name:'correct_global_key',env:{CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT:14400000,MCP_TOOL_TIMEOUT:14400000},expected:14400000},
  {name:'idle_cannot_exceed_hard_timeout',env:{CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT:14400000,MCP_TOOL_TIMEOUT:120000},expected:120000},
  {name:'short_timeout_probe',env:{CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT:1000,MCP_TOOL_TIMEOUT:5000},expected:1000}
];
const results=cases.map(test=>{a=test.env;const idle=Or({type:'stdio'}),hard=$o({type:'stdio'});if(idle!==test.expected)throw Error(test.name+': '+idle);return {...test,idle_timeout_ms:idle,hard_timeout_ms:hard};});
console.log(JSON.stringify(results));
'''
    result = subprocess.run(['node', '-e', program], text=True, capture_output=True, check=True)
    evidence = {'status': 'passed', 'scope': 'extracted native CLI timeout computation; no live transport or API invocation',
                'cli_path': str(path), 'cli_sha256': hashlib.sha256(binary).hexdigest(),
                'cli_version': subprocess.check_output([str(path), '--version'], text=True).strip(),
                'native_source_excerpt': excerpt, 'native_default_hard_timeout_ms': int(float(default)),
                'native_source_sha256': hashlib.sha256(excerpt.encode()).hexdigest(),
                'cases': json.loads(result.stdout), 'llm_calls': 0}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as stream:
        json.dump(evidence, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'status': evidence['status'], 'evidence': str(args.out)}))

if __name__ == '__main__':
    main()
