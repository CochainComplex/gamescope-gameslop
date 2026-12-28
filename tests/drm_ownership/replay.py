#!/usr/bin/env python3
"""Replay pinned CPU decisions or compare live bidir selection and DRM presentation."""
from hashlib import sha256
from itertools import zip_longest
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
CANDIDATE_CASES = ['off-retry', 'direct-vt', 'full-vt', 'retry-vt', 'gen-vt-recover',
                   'bidir-vt-recover', 'no-mode-recover', 'vt-pause', 'bidir-full-vt',
                   'bidir-reject-recover', 'bidir-full-vt-recover', 'bidir-consume-reject',
                   'bidir-consume-vt', 'bidir-inline', 'bidir-live-reject', 'bidir-refresh-reject',
                   'bidir-gen-reject', 'bidir-gen-vt', 'bidir-gen-hold', 'bidir-gen-endpoint',
                   'bidir-no-event', 'bidir-start-reject']
BUILDS = [('g++', ['-O0']), ('g++', ['-O3', '-ffast-math', '-fno-exceptions']),
          ('clang++', ['-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'])]
COMMON = ['-std=c++20', '-UNDEBUG', '-Wall', '-Wextra', '-Werror',
          '-Wno-unused-parameter', '-Wno-missing-field-initializers']


# Each live slice starts at the same unique declaration as its frozen
# counterpart. Stop at the next boundary even if the body changed size.
LIVE = {
    'present': ('drm', '\t\tvirtual void DirtyState('),
    'commit': ('drm', '\t};'),
    'owner': ('vk', '\t// The newest real frame that entered'),
    'front': ('vk', '// A generated front whose slot'),
    'consume': ('vk', '// A flip that shows no queued entry'),
    'flip': ('vk', 'static bool framegen_create_output_texture('),
    'pair': ('vk', '// Reactive causal catch-all'),
}


def live_range(lines, begin, end):
    if lines.count(begin) != 1:
        raise ValueError('missing or ambiguous declaration: ' + begin)
    start = lines.index(begin) + 1
    stop = next(i for i in range(start, len(lines)) if lines[i].startswith(end))
    return start, stop


def materialize(tmp, candidate=False):
    """Keep the other backend, scheduler and renderer fragments pinned."""
    blobs, manifest = {}, {}

    def read(rev, path):
        key = rev + ':' + path
        if key not in blobs:
            if rev == 'worktree':
                blobs[key] = (ROOT / path).read_bytes()
            else:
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
        rev = VALVE if valve else FORK
        path = FILES[LIVE[name][0] if name in LIVE else name]
        key, data = read(rev, path)
        lines = data.decode().splitlines(keepends=True)
        a, b = int(first), int(last)
        if candidate and name in LIVE:
            begin = lines[a-1]
            rev = 'worktree'
            key, data = read(rev, path)
            lines = data.decode().splitlines(keepends=True)
            a, b = live_range(lines, begin, LIVE[name][1])
        if not 1 <= a <= b <= len(lines):
            raise ValueError(m.group())
        manifest[key]['ranges'].append([a, b])
        return (f'#line {a} "{rev[:9]}/{path}"\n' + ''.join(lines[a-1:b])
                + f'#line {template.count(chr(10), 0, m.start()) + 2} "fixture.cpp"')

    template = TEMPLATE.read_text()
    source = re.sub(r'^// @(Valve/)?(\w+) (\d+)-(\d+)$', fragment, template, flags=re.M)
    if '// @' in source or any(template.count(f'// @{name} ') != 1 for name in LIVE):
        raise ValueError('missing or unexpanded source fragment')
    (tmp / 'fixture.cpp').write_text(source)
    return manifest


def parse_trace(case, output):
    rows = [dict(word.split('=', 1) for word in line.split()) for line in output.splitlines()]
    if not rows or rows[-1].get('case') != case:
        raise RuntimeError(case)
    steps = [int(row['step']) for row in rows if 'step' in row]
    if not steps or steps != list(range(1, int(rows[-1]['steps']) + 1)):
        raise RuntimeError('incomplete replay: ' + case)
    return dict(summary=rows[-1], events=rows[:-1])


def run(tmp, compiler, flags, candidate=False):
    cmd = [compiler, *COMMON, *flags, 'fixture.cpp', '-o', 'replay']
    sp.run(cmd, check=True, cwd=tmp, timeout=100)
    results = {}
    cases = CASES + CANDIDATE_CASES if candidate else CASES
    for case in cases:
        argv = ['./replay', case]
        if candidate:
            argv.append('--candidate')
        output = sp.check_output(argv, text=True, cwd=tmp, timeout=10)
        results[case] = parse_trace(case, output)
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


def compare_traces(expected, actual, label):
    """Report the first differing event or summary, including changed fields."""
    for name, ref in expected.items():
        got = actual[name]
        rows = zip_longest(ref['events'], got['events'], fillvalue={})
        for before, after in [*rows, (ref['summary'], got['summary'])]:
            if before != after:
                delta = {k: (before.get(k), after.get(k)) for k in before.keys() | after.keys()
                         if before.get(k) != after.get(k)}
                step = before.get('step', after.get('step', 'summary'))
                raise RuntimeError(f'{label}: {name} {step}: expected/actual {delta}')


def expect_confirmed_holds(baseline):
    """Derive the held identity from the last successful endpoint in each frozen trace."""
    for name in ('bidir', 'bidir-mixed', 'bidir-retry', 'bidir-vt', 'bidir-reject'):
        owner = None
        for event in baseline[name]['events']:
            if event['kind'] == 'hold':
                event.update(real=owner['real'], source=owner['source'])
            elif event['accepted'] == '1':
                owner = event
    for name in ('bidir-reject', 'bidir-vt'):
        # The renderer retains the previous FB alongside DRM's visible reference.
        skipped, = (e for e in baseline[name]['events'] if e['accepted'] == '0')
        skipped['visible_refs'] = '2'
    held = baseline['bidir-reject']['events'][-1]
    shown = held['before']
    held.update(first=shown, selected=shown, requested=shown, visible=shown)
    baseline['bidir-reject']['summary']['hold'] = 'none'


def candidate_expectations(baseline):
    """Apply the three documented corrections to the frozen fork's trace."""
    for name in ('retry', 'bidir-retry', 'failed-retry', 'missing-fb'):
        expected = baseline[name]
        event = expected['events'][-1]
        event['retry'] = event['selected']
        if name in ('retry', 'bidir-retry'):
            event['requested'] = event['visible'] = event['selected']
            expected['summary']['hold'] = 'none'
    # PaintOutcome_t: 1 defers the queued paint, 2 fails the initial modeset.
    baseline['gen-vt']['events'][2].update(paint='1', ended='0', yielded='0')
    delayed = baseline['bidir-vt']['events'][-1]
    carrier = delayed['unsubmitted_seq']
    delayed.update(paint='1', ended='0', held='0', overlay_carrier=carrier,
                   force_carrier=carrier, force_pending='1')
    baseline['no-mode']['events'][0]['paint'] = '2'
    for name in ('gen-vt', 'bidir-vt', 'no-mode'):
        baseline[name]['summary']['hold'] = 'none'
    expect_confirmed_holds(baseline)
    return baseline


def replay(tmp, candidate):
    """Require every compiler configuration to reproduce the same actions."""
    cases = None
    builds = []
    for compiler, flags in BUILDS:
        result = run(tmp, compiler, flags, candidate)
        if cases is not None:
            compare_traces(cases, result, ' '.join([compiler, *flags]))
        cases = result
        builds.append([sp.check_output([compiler, '--version'], text=True).splitlines()[0],
                       *COMMON, *flags])
    check_sequence_control(tmp)
    return cases, builds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', action='store_true',
                        help='compare live bidir selection and DRM presentation with the pinned fork')
    parser.add_argument('--qualify', action='store_true', help='exit 2 on any remaining hold')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        if args.candidate:
            materialize(tmp)
            baseline = run(tmp, *BUILDS[0])
        sources = materialize(tmp, args.candidate)
        hashes = {p.name: sha256(p.read_bytes()).hexdigest()
                  for p in (HERE / 'replay.py', TEMPLATE)}
        hashes['materialized.cpp'] = sha256((tmp / 'fixture.cpp').read_bytes()).hexdigest()
        cases, builds = replay(tmp, args.candidate)
        if args.candidate:
            compare_traces(candidate_expectations(baseline), cases, hashes['materialized.cpp'])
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
