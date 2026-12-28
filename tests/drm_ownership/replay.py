#!/usr/bin/env python3
"""Replay pinned CPU decisions. --qualify also fails on known baseline violations."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import subprocess as sp
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEMPLATE = HERE / 'fixture.cpp.in'
FORK = '6441a18163854ae79d43e25addb076c475e42d46'
VALVE = '7b1e43e0d713808195b561b1544a9c37ad6ad2a0'
FILES = dict(drm='src/Backends/DRMBackend.cpp', vk='src/rendervulkan.cpp',
             sc='src/steamcompmgr.cpp', backend='src/backend.h', wl='src/wlserver.cpp',
             shared='src/gamescope_shared.h')
CASES = ['hybrid', 'late', 'early', 'inflight', 'race', 'direct', 'ring-full',
         'gen-busy', 'gen-denied', 'gen-prepare', 'gen-defer', 'gen-vt', 'gen-no-slot', 'overlay',
         'missing-fb', 'failed-retry', 'no-mode', 'retry', 'busy', 'denied', 'inline-flip',
         'bidir', 'bidir-mixed', 'bidir-retry', 'bidir-vt', 'bidir-reject', 'reset', 'retired']
BUILDS = [('g++', ['-O0']), ('g++', ['-O3', '-ffast-math', '-fno-exceptions']),
          ('clang++', ['-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'])]
COMMON = ['-std=c++20', '-UNDEBUG', '-Wall', '-Wextra', '-Werror',
          '-Wno-unused-parameter', '-Wno-missing-field-initializers']


def materialize(tmp):
    """Emit only verbatim fragments at immutable revisions. Keep original diagnostics."""
    blobs, manifest = {}, {}

    def read(rev, path):
        key = rev + ':' + path
        if key not in blobs:
            blobs[key] = sp.check_output(['git', '--no-replace-objects', 'show', key], cwd=ROOT)
            manifest[key] = dict(sha256=sha256(blobs[key]).hexdigest(), ranges=[])
        return key, blobs[key]

    _, refs = read(FORK, 'src/rc.h')
    (tmp / 'rc.h').write_bytes(refs)
    for header in ['deadline', 'scheduling', 'temporal', 'policy', 'types']:
        name = header + '.hpp'
        _, data = read(FORK, 'src/framegen/' + name)
        (tmp / name).write_bytes(data)

    def fragment(m):
        valve, name, first, last = m.groups()
        rev, path = VALVE if valve else FORK, FILES[name]
        key, data = read(rev, path)
        lines = data.decode().splitlines(keepends=True)
        a, b = int(first), int(last)
        if not 1 <= a <= b <= len(lines):
            raise ValueError(m.group())
        manifest[key]['ranges'].append([a, b])
        return (f'#line {a} "{rev[:9]}/{path}"\n' + ''.join(lines[a-1:b])
                + f'#line {template.count(chr(10), 0, m.start()) + 2} "fixture.cpp"')

    template = TEMPLATE.read_text()
    source = re.sub(r'^// @(Valve/)?(\w+) (\d+)-(\d+)$', fragment, template, flags=re.M)
    if '// @' in source:
        raise ValueError('unexpanded source fragment')
    (tmp / 'fixture.cpp').write_text(source)
    return manifest


def run(tmp, compiler, flags):
    cmd = [compiler, *COMMON, *flags, 'fixture.cpp', '-o', 'replay']
    sp.run(cmd, check=True, cwd=tmp, timeout=100)
    results = {}
    for case in CASES:
        output = sp.check_output(['./replay', case], text=True, cwd=tmp, timeout=10)
        rows = [dict(word.split('=', 1) for word in line.split()) for line in output.splitlines()]
        if not rows or rows[-1].get('case') != case:
            raise RuntimeError(case)
        steps = [int(row['step']) for row in rows if 'step' in row]
        if not steps or steps != list(range(1, int(rows[-1]['steps']) + 1)):
            raise RuntimeError('incomplete replay: ' + case)
        results[case] = dict(summary=rows[-1], events=rows[:-1])
    return results


def check_sequence_control(tmp):
    # Corrupt only the sequence argument in a disposable copy. It must
    # reach the sequence check; a compilation error or crash is no pass.
    p = tmp / 'fixture.cpp'
    source = p.read_text()
    call = 'vulkan_framegen_note_present_composite_seqno( *oCompositeResult );'
    if source.count(call) != 1:
        raise RuntimeError('sequence call unavailable')
    p.write_text(source.replace(call, call.replace('*oCompositeResult', 'newestSequence')))
    sp.run(['g++', *COMMON, '-O0', 'fixture.cpp', '-o', 'mutant'], check=True, cwd=tmp, timeout=100)
    mutated = sp.run(['./mutant', 'hybrid'], cwd=tmp, capture_output=True, text=True, timeout=10)
    if mutated.returncode != 23 or 'wrong-sequence' not in mutated.stderr:
        raise RuntimeError('newest-sequence mutation escaped the oracle')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualify', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        sources = materialize(tmp)
        hashes = {p.name: sha256(p.read_bytes()).hexdigest()
                  for p in (HERE / 'replay.py', TEMPLATE)}
        hashes['materialized.cpp'] = sha256((tmp / 'fixture.cpp').read_bytes()).hexdigest()
        cases = None
        builds = []
        for compiler, flags in BUILDS:
            result = run(tmp, compiler, flags)
            if cases is not None and cases != result:
                raise RuntimeError('semantic traces differ: ' + compiler + ' ' + str(flags))
            cases = result
            builds.append([sp.check_output([compiler, '--version'], text=True).splitlines()[0],
                           *COMMON, *flags])
        check_sequence_control(tmp)
    holds = {k: v['summary']['hold'] for k, v in cases.items() if v['summary']['hold'] != 'none'}
    if cases['hybrid']['summary']['stale'] != '1':
        raise RuntimeError('no discriminating repeat counterexample')
    print(json.dumps(dict(fork=FORK, valve=VALVE, sources=sources, harness=hashes, builds=builds,
                          controls=['newest-sequence rejected', 'Valve stale reuse detected'],
                          cases=cases, holds=holds, verdict='HOLD' if holds else 'PASS'),
                     sort_keys=True, indent=2))
    return 2 if args.qualify and holds else 0


if __name__ == '__main__':
    raise SystemExit(main())
