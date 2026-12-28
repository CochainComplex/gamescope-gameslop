#!/usr/bin/env python3
"""Replay nested Wayland ownership offline. --qualify exits 2 on a violation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'drm_ownership'))
import replay as drm

FILES = dict(drm.FILES, host='src/Backends/WaylandBackend.cpp', fb='src/backend.cpp')
CASES = ('present', 'discard', 'late-present', 'late-discard', 'release-first',
         'no-feedback', 'consume-present', 'consume-discard', 'silent',
         'generated', 'reset', 'reset-late', 'clients', 'remap')


def materialize(tmp):
    """Reuse 1D's CPU device and scheduler inputs without executing DRM code.

    Locate unchanged slices by their exact frozen bytes. The changed renderer
    owners use the same live boundaries as 1D. Fail closed on ambiguous matches.
    """
    manifest = {}
    live, frozen = {}, {}
    for name in ('vk', 'backend', 'host', 'fb', 'wl', 'sc'):
        path = FILES[name]
        live[name] = (drm.ROOT / path).read_bytes()
        frozen[name] = sp.check_output(['git', '--no-replace-objects', 'show',
                                        drm.FORK + ':' + path], cwd=drm.ROOT)
        manifest[path] = dict(sha256=sha256(live[name]).hexdigest(), ranges=[])
    for path in ['src/rc.h', *('src/framegen/' + h + '.hpp'
                               for h in ('deadline', 'scheduling', 'temporal', 'policy', 'types'))]:
        data = (drm.ROOT / path).read_bytes()
        manifest[path] = dict(sha256=sha256(data).hexdigest())
        (tmp / Path(path).name).write_bytes(data)

    def fragment(match):
        key, first, last = match.groups()
        name = drm.LIVE[key][0] if key in drm.LIVE else key
        old = frozen[name].decode().splitlines(keepends=True)
        lines = live[name].decode().splitlines(keepends=True)
        start, stop = int(first), int(last)
        if key in drm.LIVE:
            start, stop = drm.live_range(lines, old[start-1], drm.LIVE[key][1])
        elif lines[start-1:stop] != old[start-1:stop]:
            block = ''.join(old[start-1:stop])
            if live[name].count(block.encode()) != 1:
                raise ValueError('review changed production slice: ' + match.group())
            start = live[name].split(block.encode(), 1)[0].count(b'\n') + 1
            stop = start + len(block.splitlines()) - 1
        manifest[FILES[name]]['ranges'].append([start, stop])
        return f'#line {start} "{FILES[name]}"\n' + ''.join(lines[start-1:stop])

    cpu = drm.TEMPLATE.read_bytes()
    if sha256(cpu).hexdigest() != '9d96de1aedd66ca52c636be88afab414a4850463a03bc3f09cfe73b00838d418':
        raise ValueError('review shared CPU fixture ranges after 1D changes')
    shared = cpu.decode().splitlines(keepends=True)
    template = (HERE / 'fixture.cpp.in').read_text()
    source = re.sub(r'^// @cpu (\d+)-(\d+)\n',
                    lambda m: ''.join(shared[int(m[1])-1:int(m[2])]), template, flags=re.M)
    source = re.sub(r'^// @(\w+) (\d+)-(\d+)\n', fragment, source, flags=re.M)
    if '// @' in source:
        raise ValueError('incomplete replay source')
    (tmp / 'fixture.cpp').write_text(source)
    return manifest


def run(tmp, compiler, flags):
    sp.run([compiler, *drm.COMMON, *flags, 'fixture.cpp', '-o', 'nested'],
           cwd=tmp, check=True, timeout=100)
    result = {}
    for case in CASES:
        output = sp.check_output(['./nested', case], cwd=tmp, text=True, timeout=10)
        result[case] = drm.parse_trace(case, output)
    for control, variants in (('present', ['discard', 'release-first']),
                              ('late-present', ['late-discard', 'silent']),
                              ('consume-present', ['consume-discard'])):
        for variant in variants:
            for key in ('steps', 'commits', 'waits', 'generated', 'polls'):
                if result[variant]['summary'][key] != result[control]['summary'][key]:
                    raise RuntimeError(f'{control} vs {variant}: changed {key}')
    return result


def check_controls(tmp):
    """Each deliberately broken production slice must hit its own oracle."""
    source = (tmp / 'fixture.cpp').read_text()
    controls = [
        ('clients', 'if ( w->commit_queue[ i ]->done )', 'if ( true )', 'client-count'),
        ('clients', 'std::exchange( timing.serial, std::nullopt )', 'timing.serial', 'duplicate-serial'),
        ('generated', 'm_pBackendFb && m_pBackendFb->GetRefCount() != 0', 'false', 'premature-reuse'),
    ]
    for case, before, after, reason in controls:
        if source.count(before) != 1:
            raise RuntimeError('review mutation site: ' + before)
        (tmp / 'control.cpp').write_text(source.replace(before, after))
        sp.run(['g++', *drm.COMMON, '-O0', 'control.cpp', '-o', 'control'],
               cwd=tmp, check=True, timeout=100)
        bad = sp.run(['./control', case], cwd=tmp, capture_output=True, text=True, timeout=10)
        if bad.returncode != 23 or bad.stderr.strip() != reason:
            raise RuntimeError(f'{reason} control missed: {bad.returncode} {bad.stderr}')
    return [reason for _, _, _, reason in controls]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualify', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        sources = materialize(tmp)
        hashes = {str(p.relative_to(drm.ROOT)): sha256(p.read_bytes()).hexdigest()
                  for p in (Path(__file__).resolve(), HERE / 'fixture.cpp.in',
                            drm.TEMPLATE, Path(drm.__file__))}
        hashes['materialized.cpp'] = sha256((tmp / 'fixture.cpp').read_bytes()).hexdigest()
        cases = None
        builds = []
        for compiler, flags in drm.BUILDS:
            result = run(tmp, compiler, flags)
            if cases is not None:
                drm.compare_traces(cases, result, compiler + ' ' + ' '.join(flags))
            cases = result
            builds.append([sp.check_output([compiler, '--version'], text=True).splitlines()[0],
                           *drm.COMMON, *flags])
        rejected = check_controls(tmp)
    failures = {name: case['summary']['failure'] for name, case in cases.items()
                if case['summary']['failure'] != 'none'}
    print(json.dumps(dict(sources=sources, harness=hashes, builds=builds, cases=cases,
                          rejected_controls=rejected, failures=failures,
                          verdict='HOLD' if failures else 'PASS'),
                     indent=2, sort_keys=True))
    return 2 if args.qualify and failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
