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
         'generated', 'reset', 'reset-late', 'clients', 'remap', 'reattach', 'clip',
         'overlay', 'overlay-discard', 'untimed', 'metrics-off', 'reverse-present',
         'reverse-discard', 'reset-reuse', 'reset-discard', 'mailbox', 'overlay-reverse',
         'generated-first', 'generated-repeat', 'unmatched')

# Live plane methods, excluding the existing color/viewport fixture gap.
# Match both revisions of the optional-state overload by its type prefix.
PLANE = {
    'context': ('    struct WaylandPresentationFeedbackCtx', '    struct WaylandPlaneState'),
    'members': ('        bool m_bNeedsDecorCommit = ', '        uint32_t m_uFractionalScale = '),
    'callbacks': ('    void CWaylandPlane::Wayland_PresentationFeedback_SyncOutput(',
                  '    void CWaylandPlane::Wayland_FrogColorManagedSurface_PreferredMetadata('),
    'declarations': ('        void Present( std::optional<WaylandPlaneState>', '        void CommitLibDecor('),
    'state': ('    void CWaylandPlane::Present( std::optional<WaylandPlaneState>',
              '            if ( m_pWPColorManagedSurface )'),
    'attach': ('            if ( m_pFrame && m_bUnmappedAwaitingConfigure )',
               '    void CWaylandPlane::CommitLibDecor('),
    'layer': ('    void CWaylandPlane::Present( const FrameInfo_t::Layer_t',
              '    void CWaylandPlane::UpdateVRRRefreshRate('),
}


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
                               for h in ('deadline', 'scheduling', 'temporal', 'policy', 'types',
                                         'metrics', 'adaptation'))]:
        data = (drm.ROOT / path).read_bytes()
        manifest[path] = dict(sha256=sha256(data).hexdigest())
        (tmp / Path(path).name).write_bytes(data)

    def emit(name, lines, start, stop):
        manifest[FILES[name]]['ranges'].append([start, stop])
        return f'#line {start} "{FILES[name]}"\n' + ''.join(lines[start-1:stop])

    def plane(match):
        lines = live['host'].decode().splitlines(keepends=True)
        begin, end = PLANE[match[1]]
        declaration, = (line for line in lines if line.startswith(begin))
        return emit('host', lines, *drm.live_range(lines, declaration, end))

    def fragment(match):
        key, first, last = match.groups()
        name = boundaries[key][0] if key in boundaries else key
        old = frozen[name].decode().splitlines(keepends=True)
        lines = live[name].decode().splitlines(keepends=True)
        start, stop = int(first), int(last)
        if key in boundaries:
            start, stop = drm.live_range(lines, old[start-1], boundaries[key][1])
        elif lines[start-1:stop] != old[start-1:stop]:
            block = ''.join(old[start-1:stop])
            if live[name].count(block.encode()) != 1:
                raise ValueError('review changed production slice: ' + match.group())
            start = live[name].split(block.encode(), 1)[0].count(b'\n') + 1
            stop = start + len(block.splitlines()) - 1
        return emit(name, lines, start, stop)

    boundaries = dict(drm.LIVE, metrics=('vk', 'static void framegen_metrics_shutdown('),
                      mailbox=('vk', 'static constexpr uint64_t k_ulFramegenMetricsWindowNs'),
                      publish=('vk', 'void vulkan_framegen_drain_present_feedback('))
    cpu = drm.TEMPLATE.read_bytes()
    if sha256(cpu).hexdigest() != '9d96de1aedd66ca52c636be88afab414a4850463a03bc3f09cfe73b00838d418':
        raise ValueError('review shared CPU fixture ranges after 1D changes')
    shared = cpu.decode().splitlines(keepends=True)
    template = (HERE / 'fixture.cpp.in').read_text()
    source = re.sub(r'^// @cpu (\d+)-(\d+)\n',
                    lambda m: ''.join(shared[int(m[1])-1:int(m[2])]), template, flags=re.M)
    source = re.sub(r'^// @plane (\w+)\n', plane, source, flags=re.M)
    source = re.sub(r'^// @(\w+) (\d+)-(\d+)\n', fragment, source, flags=re.M)
    if '// @' in source:
        raise ValueError('incomplete replay source')
    (tmp / 'fixture.cpp').write_text(source)
    return manifest


def check_matched_work(cases):
    """Compare host work for the same opportunities and completion inputs."""
    def counts(name):
        summary = cases[name]['summary']
        return {key: int(summary[key]) for key in ('steps', 'commits', 'waits', 'generated', 'polls')}

    for control, variants in (('present', ['discard', 'release-first']),
                              ('late-present', ['late-discard', 'silent', 'reverse-present',
                                                'reverse-discard', 'untimed', 'mailbox', 'metrics-off']),
                              ('generated-first', ['generated-repeat']),
                              ('consume-present', ['consume-discard'])):
        expected = counts(control)
        for variant in variants:
            actual = counts(variant)
            if actual != expected:
                raise RuntimeError(f'{control} vs {variant}: {expected} != {actual}')


def run(tmp, compiler, flags):
    sp.run([compiler, *drm.COMMON, *flags, 'fixture.cpp', '-o', 'nested'],
           cwd=tmp, check=True, timeout=100)
    result = {}
    for case in CASES:
        output = sp.check_output(['./nested', case], cwd=tmp, text=True, timeout=10)
        result[case] = drm.parse_trace(case, output)
    check_matched_work(result)
    return result


def check_controls(tmp):
    """Each deliberately broken production slice must hit its own oracle."""
    source = (tmp / 'fixture.cpp').read_text()
    # Model compensating for a skipped attachment by dropping an older host pin.
    layer_tail = '        }\n        else\n        {\n            Present( std::nullopt );'
    drop_pin = '            if ( m_bUnmappedAwaitingConfigure ) pWaylandFb->OnCompositorRelease();\n'
    controls = [
        ('clients', 'if ( w->commit_queue[ i ]->done )', 'if ( true )', 'client-count'),
        ('clients', 'std::exchange( timing.serial, std::nullopt )', 'timing.serial', 'duplicate-serial'),
        ('generated', 'm_pBackendFb && m_pBackendFb->GetRefCount() != 0', 'false', 'premature-reuse'),
        ('reattach', layer_tail, drop_pin + layer_tail, 'lost-host-pin'),
        ('reattach', 'if ( !m_bCompositorAcquired )\n        {\n            m_bCompositorAcquired = true;',
         '{\n            m_bCompositorAcquired = true;', 'host-pin-count'),
        ('late-discard', 'FramegenPresentKind_t::Hold : source.tag.eKind',
         'FramegenPresentKind_t::Hold : tag.eKind', 'unshown-hold'),
        ('late-present', 'std::exchange( source.bPresented, true )', 'false', 'double-credit'),
        ('generated-first', 'FramegenPresentKind_t::Hold : source.tag.eKind',
         'FramegenPresentKind_t::Hold : tag.eKind', 'lost-generated'),
        ('discard', 'feedback.ulActualFlipNs, feedback.ulContentTargetNs,',
         'feedback.ulActualFlipNs, feedback.tag.ulTargetFlipNs,', 'missed-endpoint'),
        ('present', 'g_displayFeedbackMailbox.nCount++;',
         'g_displayFeedbackMailbox.records[nWrite].tag.ulRealFrameId++;\n'
         '\tg_displayFeedbackMailbox.nCount++;', 'feedback-source'),
        ('reset-discard', 'vulkan_framegen_publish_present_feedback( pFeedbackCtx->tag, 0,',
         'pFeedbackCtx->pPlane->m_pLastSource->bPresented = false;\n'
         '        vulkan_framegen_publish_present_feedback( pFeedbackCtx->tag, 0,', 'double-credit'),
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
