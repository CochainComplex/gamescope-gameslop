# Measurable goals for frame generation

**Give the player smoother, sharper motion while preserving control response.**
The unit of success is a game running through the whole display path. A faster
warp can still lose if it delays a real frame, drives the ladder down or makes
a moving edge unstable.

Use this order to decide **what to work on next**. Correctness is always a
veto. The other goals remain checks on every change that could affect them.
The targets below are engineering proposals except where an existing contract
or automated threshold is identified. They do not change runtime policy.

Run three tracks throughout the plan. Develop the fork on `master`, evaluate
Valve changes on `integration/valve-master` and recover useful work from
parallel checkouts one change at a time. Review compatibility at each priority.
Keep an isolated candidate separate from the qualified fork until it passes
the same checks as a local change.

| Priority | Fork deliverable | Integration work at this priority |
|---|---|---|
| 0. Trust the comparison | Pin the fork and reproduce the control build | Refresh the worktree inventory, Valve tip and three-way comparison |
| 1. Protect frames and their owners | Replay identity, ordering, rejection and retirement through failures | Check DRM reuse, Wayland ownership and swapchain retirement |
| 2. Establish binary cost | Compare optimized callers, shaders, interfaces and enabled paths | Qualify structural changes separately from algorithm changes |
| 3. Bound real-frame delay | Locate the first late stage and measure client backpressure | Check where acquire waits move across the client, compositor and GPU |
| 4. Stabilize pacing | Explain lost opportunities, bursts and recovery under load | Test wakeup and cursor changes under fixed refresh and VRR |
| 5. Increase useful throughput | Show more useful output or lower resource cost at equal service | Check reuse and queue savings against fresh real progress on each device route |
| 6. Improve moving images | Verify numerical parity, held-out sequences and player preference | Check scaler, colour and HDR changes at both shader precisions where applicable |
| 7. Qualify and migrate | Pass every affected configuration | Promote or roll back one coherent change and update the ledger |

Prefer the existing Gamescope mechanism when it meets the fork's contracts.
Keep deterministic policy separate from mutable GPU state and keep each
resource with its [lifetime owner](framegen-maintenance.md#source-map).
Use Repowise to find duplicated policy or costly maintenance work. Preserve
necessary hot-path complexity when a split would obscure ordering or add work.

## Next checkpoints after the ownership replay

[1D](#1d-repeat-only-a-confirmed-drm-image),
[1E.1](#1e1-wayland-attachment-lifetime) and
[1E.2](#1e2-wayland-repeats) passed offline. The next checkpoint is 1F.
Native presentation, hardware timing and migration remain open.

| Checkpoint | Evidence needed to advance |
|---|---|
| **1F. Reconcile parallel work** | Refresh the [inventory](#keep-the-fork-reproducible) against current development, including dirty inputs. Account for every candidate and identify its owner, dependencies and rollback point. Require zero unresolved prerequisites for each proposed port. |
| **2A. Binary comparison** | Apply the [binary checks](#2-establish-binary-cost-before-restructuring) to matched release builds. Explain every interface, hot-path or shader difference before accepting a structural change. |
| **2B. First isolated Valve candidate** | Evaluate `ff9f6118f` alone. Verify both NIS precision variants rebuild when the shared body changes. Compare both compiled modules, validate all 34 control shader payloads and run the offline suite. Keep HDR changes separate. |
| **2C. Valve integration checkpoint** | Reproduce the first batch from pinned inputs. Record upstream IDs, fork adaptations, test results, open hardware checks and a rollback revision. Advance the qualified point only after all affected checks pass. |
| **3A. Matched timing** | When captures resume, run the [first qualification](#decide-what-counts-as-an-improvement) with A/A, OFF, forced-composition OFF where supported and causal Checked ×2. Record noise, budgets and the worst affected workload. |
| **3B. Locate backpressure** | Correlate each missed slot with client progress, submission, completion observations and display feedback. Identify the first delayed stage or record it as unknown before changing synchronization or scheduling. |

**First controlled workload.** Start with a repeatable scene, fixed output
rate H and a verified source rate H/2. Use OFF and causal Checked x2. With
adequate headroom, target one fresh real and one useful generated presentation
per source period in steady play. At 60 Hz over 25 aligned seconds that means
750 real and 750 generated, with no repeats or slow drops. Count actual source
events and account for partial periods at the boundaries. OFF should preserve
the same source progress without generating. At other rates scale by measured
time and count. This is a controlled test case, never a quota for real games.

Then vary one constraint at a time. Sweep the source through saturation,
inject a stall and restore the original rate. Repeat the affected cases with
the target algorithm and topology. If the real stream slows first, investigate
backpressure before optimizing a shader. If timely work misses selection,
establish why before changing its cost or starting it earlier.

## 0. Trust the comparison

### Keep the fork reproducible

The fixed source reference is the published gamescope-gameslop `master` at
`6441a18163854ae79d43e25addb076c475e42d46` (local annotated tag
`baseline/gamescope-gameslop-6441a1816`). Use the full ID in other clones.
Keep this reference fixed as both remotes advance. It identifies committed
source and submodule revisions. Qualify its binaries and timing separately.
Record the exact harness revision too, so both arms use the same measurements
even when the harness is newer than the control.

Keep one `gamescope` entry in the shared Repowise workspace. It describes
the primary checkout. For each parallel worktree, record its HEAD, branch or
detached state, index, working changes and untracked inputs separately.
Before selecting work for migration, account for **every** candidate change.

| Disposition | Evidence and action |
|---|---|
| Integrated | Locate the matching change and verify the intended behavior still exists. Do not replay it. |
| Superseded | Identify the replacement or deliberate removal. Keep the old experiment as evidence. |
| Unique | Identify the missing behavior and its owner. Reproduce the need before proposing a port. |
| Unresolved | Keep it isolated until the difference and its dependencies are understood. |

Use ancestry, tree and patch comparisons to narrow the review. An ancestor
can have been reverted, and a replay can carry the same change under a new
ID. Check merge results against both parents. Preserve dirty work in place.
Require zero unresolved dependencies in the unit being moved.

Refresh the ledger when a source checkout or destination changes and before
each port. Record the source commit or working blob, matching implementation
on the fork, disposition, evidence and remaining dependencies. Keep the
original checkout until all unique work and untracked inputs have an
explicit disposition and a recoverable copy.

**Worktree checkpoint, 2026-12-28.** This inventory predates this plan edit.
Refresh with `git worktree list --porcelain` and per-checkout
`git status --short --untracked-files=all` before using it. Counts exclude
ignored files. No changes were staged in any checkout.

| Checkout | HEAD | State at inventory |
|---|---|---|
| gamescope | `4f5a89db2` | Two measurement commits past the reference. Five modified files and two untracked logs remain separate. |
| gamescope-base | `a2122191a` | Clean detached historical control. Its source predates the fixed reference. |
| gamescope-exp | `a2122191a` | One modified file removes the old double-wake guard for a bisect. The fork now uses `VBlank::TargetFloor`. Preserve the experiment separately. |
| gamescope-wip-framegen-tune | `5a4b55b72` | 12 modified and 43 untracked files. Review renderer, HUD documentation and Vapor differences by intent. Check the unique benchmark caveat against original logs. |
| wt-spatial-learning | `65b6bb6d5` | Clean detached tree. Compared with `bab390758`, only local agent tooling differs. |
| gamescope-rebase | `6aeca04fe` | Clean but incomplete November trial. Keep separate from the integration branch. |

**Follow-up at `be91ee29e`.** The five previously modified primary files
match committed blobs. The two logs remain separate. The 1C and 1D edits
are a newer working change. The individual `health/*` branches showed no
unmatched non-merge patches against this HEAD. Check retained behavior before
replaying anything from them. The tuning checkout still has 55 local paths
to preserve, even where committed history matches.

### Track Valve independently

Keep `master` on the fork. Start `integration/valve-master` at the fixed
reference and track Valve's `upstream/master` there. At the start of each
integration cycle and before each promotion, fetch Valve's branch, pin the tip
and record the last qualified upstream commit. A tracking relationship
does not mean the upstream changes have landed.

At the checkpoint, the fork and Valve `7b1e43e0d` share `4d9bd7c79`.
The fixed fork has 364 commits outside that ancestor and Valve has 133.
These counts include replayed history. The three-way preview found 13
conflicting paths and 15 other paths changed on both sides. Review all 28
and their callers. Start with repeated-composite reuse in DRM, the sequence
that owns each presented image, and its interaction with generated frames.
Then check the Wayland thread and lifetime changes, WSI swapchain retirement,
fixed-refresh wakeups, HDR formats and shader bindings.

The November trial reached `8e0a5beed` (12 upstream commits). Its DRM path
uses a composite result outside its scope and assumes the last output can
be reused during frame generation. Keep that trial out of timing comparisons.
The historical merge `dc8affc5f` took its second parent's tree verbatim.
Replaying both sides would reintroduce older copies of the work.

1. Compare the common ancestor, fork and pinned Valve tip. Preview conflicts
   without touching a checkout. Review shared behavior even when Git merges
   cleanly, especially frame ownership, client feedback, waits and wakeups.
2. Qualify small dependency-ordered batches in isolation. Keep upstream fixes
   where they satisfy the fork's contracts. Record the upstream IDs, remaining
   fork adaptations, affected configurations, test results and rollback point.
   Never count a clean merge as a passed build or runtime check.
3. Compare the fork change against its immediate parent **and** the fixed
   reference to catch cumulative drift. Repeat against the integration parent
   to isolate the cost of adapting to Valve. Run comparable OFF paths against
   stock Valve where possible. Keep fork-only modes on matched fork controls.
   Advance the qualified point only after the affected checks below pass.

At the pinned Valve tip, review resource ownership (`ef7382e06`) and the
Wayland command thread (`f4e3e13c2`) before asynchronous acquire handling
(`e0ad8beda`). Check WSI retirement (`2a76b2634`) against outstanding client
images. Test fixed-refresh wakeups (`309eee74f`) separately. Before taking
Steam UI idle reuse (`8e0a5beed`), review cursor damage handling (`c8fecc6cb`,
`32b2b7a65`) and replay real → generated → idle with VRR hybrid. The last
real composite can differ from the visible image. Recheck each dependency
against the new tip before selecting a batch.

### Decide what counts as an improvement

For a health refactor, identify the concrete maintenance problem and show its
removal with the same analyzer and scope. Preserve observable behavior. Keep
each performance loss within measured A/A noise **and** its predeclared
budget. A noisy control cannot relax the budget. For an optimization,
also demonstrate a useful gain above noise on the primary metric. In both
cases a regression in an affected workload blocks promotion, even when the
average improves. Review the worst row and any missing evidence explicitly.

**First qualification.** Reproduce the fixed build, then measure A/A, OFF,
forced-composition OFF where supported and causal Checked x2. Use the
controlled workload above. Require 750 fresh reals in each arm, zero generated
in OFF and 750 generated in ON, with zero slow drops and late generated frames.
Require zero steady repeats in ON. Keep separate diagnostic traces for
post-submit readiness. Resolve the first delayed stage before retuning it.

### Collect comparable observations

Declare the affected configurations **before** collecting a candidate. One row
means one workload and scene, source cap and present policy, output size and
refresh regime, backend, device route, driver, queue topology, algorithm and
profile state. Compare within rows. Record the actual game GPU, the GPU doing
composition and generation, and the display owner. Requested selectors alone
cannot establish which route ran.

- **Target 100% of planned rows and repetitions.** Record revision, local
  patches and untracked inputs, submodules, build options, artifact hashes,
  launch command, effective pipeline and rung, cache state, power conditions
  and observer settings. Keep raw logs, exit status, validation and cleanup
  outcome. Missing required evidence means **inconclusive**. A confirmed
  correctness violation still blocks the change.
- Start with identical release builds and repeated A/A runs to measure noise.
  Then alternate matched A/B and B/A pairs. Use at least three repetitions per
  arm and two complete post-warmup windows per repetition as an initial screen.
  Keep cold start, steady play and transitions separate. Keep bad runs and
  explain exclusions. Run validation and tracing separately from timing.
  [Showcase procedure](framegen-testing.md#end-to-end-showcase-and-baseline-compare)
  documents the shorter diagnostic runs and comparison limits.
- Before A/B, write down the primary metric, smallest useful improvement and
  maximum tolerable loss for each guard metric in its own units. Aim for zero
  loss. Choose limits from the player's budget and measurement resolution.
  If baseline noise exceeds that budget, improve the experiment. Never widen
  a margin to admit an observed result.
- For a quantitative claim, report paired run differences, counts, worst run
  and an uncertainty interval with the method stated. For example, resample
  independent pairs for a 95% interval, keeping whole sessions together.
  Three runs alone are weak tail evidence. Express a loss as positive. Its
  upper bound must fit the declared margin in **every affected row**. A speed
  claim also needs the lower bound on the primary gain to clear the useful
  threshold. Overlap with a limit means collect more evidence or defer.

**Existing automated screen.** The showcase rejects a relative fall in
`real_s` over 10%, an absolute fall in `fill` over 0.01, or increases over
0.5 ms in `flip_ms_sd`, 1 ms in `lat_p50` or 2 ms in `lat_p95`. These are
outer limits for matching rows. A 9% loss of fresh real presentations can
pass this screen and still disqualify an optimization. Check the planned list
separately because two sessions can omit the same row.

## 1. Protect frames and their owners

**Target zero** stale identities selected, causal real frames held for generation,
invented client events, out-of-order bidir endpoints, unsafe buffer reuse,
unretired reset work, hangs, leaks or new validation errors. The current limit
is one generation batch in flight. Normal presentation adds zero waits for it.

Replay the same arrivals and completion observations before, at and after
deadlines. Include empty history, overload, late work, a real frame racing a
generated commit, focus loss, reset, failed import, shutdown and restart.
Compare actions **and next state** after each step. Test the fallback when a
capability is missing. Trace submission, completion, selection, backend feedback
and final release individually. A successful import or KMS test commit proves
neither completion nor safe reuse.

Start with `framegen`, `framegen_deadline`, the admission and device fixtures
and `vulkan_sync2`. For GPU changes follow the
[runtime contracts](framegen-maintenance.md#non-negotiable-runtime-contracts)
and [validation by change class](framegen-maintenance.md#validation-by-change-class).
CPU fixtures cannot exercise a driver or prove external-buffer lifetime.

### 1A. Reproduce the DRM ownership baseline

The [offline replay](../tests/drm_ownership/replay.py) reads pinned Git
objects even when the checkout has moved on. It needs the fixed fork above
and Valve `7b1e43e0d713808195b561b1544a9c37ad6ad2a0` locally. Run it
separately from timing campaigns with Python 3, GCC and Clang with C++20,
ASan and UBSan available. In a shared workspace take the campaign lock
around the command. No display or GPU is required.

```sh
python3 tests/drm_ownership/replay.py > /tmp/gamescope-drm-ownership.json
```

Default success means the pinned observations reproduced. With
`--qualify`, the same JSON accompanies exit 2 for **HOLD**. Check
`holds` and the per-step events. The fixture extracts production decisions
and controls the clock, layer inputs, completion, KMS responses and client
commit selection. It compares all 28 cases and 347 steps across three builds.
On the reference, 323 completed real composites each recorded their own
returned sequence once. No other paint recorded a composite sequence.

| Cases requiring a hold | What the replay exposed |
|---|---|
| `retry`, `bidir-retry` | After mode rollback, the second prepare can submit an input framebuffer while the tag describes the selected output. |
| `no-mode`, `gen-vt`, `bidir-vt` | A paint can report Presented without submitting. The delayed case also retires repaint requests. |
| `bidir-reject` | After atomic rejection, the next hold can display the rejected endpoint for the first time. |

Two negative controls check the measurement itself. Substituting the newest
queue sequence must fail the sequence check. Separately, applying Valve's
idle repeat decision to the fork's VRR hybrid state would reuse the last
real composite after the generated frame became visible. The fork itself
leaves the generated image visible on that idle tick.

### 1B. Keep the selected image through a DRM mode retry

After rollback, retry the same scanout description once. The composite
inputs may belong to a newer real frame than the selected delayed output.
If the output cannot be imported or the restored mode rejects it, keep
the previous image visible and follow the existing failure path. A failed
direct scanout can still fall back to a newly composed image.

Run under the same conditions as 1A. At 1B and 1C only `CDRMBackend::Present`
came from the checkout. See 1D for the current live source boundaries.

```sh
python3 tests/drm_ownership/replay.py --candidate > /tmp/gamescope-drm-candidate.json
```

The offline check reduced the two successful retry mismatches to zero.
Both attempts selected the same framebuffer and the matching flip made
it visible. Across the 347 shared steps, only the retried framebuffer,
its successful submission and visibility, and the two resolved holds
changed. Tags, repaint carriers, 323 sequence notes, 323 composite waits
and 324 KMS waits matched. An additional two-step case checks forced
composition with frame generation off and PQ output metadata.

### 1C. Report skipped DRM paints without crediting a presentation

Keep the [runtime contracts](framegen-maintenance.md#non-negotiable-runtime-contracts)
and the upstream event loop intact. The renderer selects an image. DRM
reports whether submission proceeded. The compositor applies its existing
repaint policy. Only matching flip feedback establishes visible ownership.

- If DRM loses access while consuming a queued image, defer the paint.
  Selection can already have produced a delayed real sequence. Preserve
  the overlay and force requests until a qualifying real presentation or
  an explicit drop. Deferral does not put the image back in the queue.
- On access loss during direct scanout, composition or a mode retry, fail
  the base paint. Leaving it pending can repeat the work on an idle vblank.
  A failed initial modeset with no fallback propagates its error. A display
  change can request another paint without a new client frame.

Run the same `--candidate` check as in 1B. On its 349 shared steps, false
Presented outcomes fell from three to zero. Both versions made 331 commit
attempts, 325 composite waits and 326 KMS waits. Retry mismatches stayed
at zero. Eight more cases cover access loss, pause and recovery. Across all
37 cases and 489 steps the candidate never reported Presented without a
request. In delayed recovery the previous framebuffer stayed visible and
the next real endpoint retired both requests.

One issue remained at 1C. In `bidir-reject` a later Hold could show a
rejected endpoint for the first time.

### 1D. Repeat only a confirmed DRM image

The renderer consumes a due bidirectional entry once. The prepared layer
keeps that selection alive through the atomic request. After DRM's existing
wait for the matching page flip, the compositor thread confirms the selected
token and image. A failed prepare, rejected request or update without a flip
event leaves the previous Hold owner intact. Until the first successful
flip, continue sampling timing and prime live without queuing older frames.
Nested presentation keeps its existing ownership rules.

A repeat of the held image uses its real ID and composite sequence with a
fresh presentation token, slot and target. An interpolation can share its
real endpoint's ID and sequence. Only a confirmed real presentation makes
a subsequent overlay refresh of that endpoint a repeat.

```sh
python3 tests/drm_ownership/replay.py --candidate --qualify
```

Candidate mode reads DRM Present and Commit plus the renderer's bidir owner,
front selection, consume, flip and pair planning from the checkout. See
`sources` in the JSON for exact hashes and ranges. Other production slices
stay pinned. The frozen run without `--candidate` still exits 2 under
`--qualify` with the six original findings.

**Offline 1D passed** across 50 cases and 1,059 scheduled steps per build.
The unshown Hold fell from one to zero. On all 489 shared steps, commit
attempts (451), retries (7), composite waits (449), KMS waits (446) and
completion queries (54) matched 1C. False Presented outcomes and retry
owner mismatches stayed at zero. A separate backend-only check exercises
a successful atomic update without a flip event. Native VT switching, GPU
retirement, physical pacing and latency still require hardware evidence.

### 1E. Nested Wayland ownership

The [Wayland replay](../tests/wayland_ownership/replay.py) uses the same
offline prerequisites and campaign lock as 1A. Run each command separately.
It reads the checkout, checks source slices against the fixed fork and
records their hashes and ranges. Review the boundaries when those bodies
change. Keep the failing trace for comparison.

```sh
python3 -B tests/wayland_ownership/replay.py --qualify
python3 tests/drm_ownership/replay.py --candidate --qualify
```

**The original 1E replay returned HOLD** (exit 2). All three builds agreed across 14 cases
and 685 steps. In output-space Motion Checked ×2, the nested renderer saves
the selected image before the host reports presentation. In `late-discard`
the host discards delayed real token 55 after the next commit. Token 56
then shows that image for the first time as Hold. In `late-present` the
original presentation succeeds and the same repeat is valid. Both cases
made 57 host commits, 55 composite waits and two generation submissions.
Counting the image at feedback time distinguishes these outcomes.

- Five traces first showed an image as Hold, including one without any
  client requests. The covered XDG latch path produced zero invented or
  duplicate client events. There were zero backwards presentations and
  zero observed reuses before release. Missing feedback stays unknown
  during the observation window. A discard does not release a buffer.
- In `remap`, the plane acquired one buffer before the configure guard
  skipped attachment. That buffer remained busy after replacement and
  reset. No host release can be expected for an attachment that never
  happened. Count this separately from premature reuse.

For both corrections compare each trace against its own baseline. Require
zero new waits, retries or submissions, one generation batch at most, and
no regressions in client delivery, ordering, buffer reuse or the 50-case
DRM control. A late outcome must never roll back a newer image. Exercise
the case where a repeat is already submitted before the original outcome
arrives. Keep host callbacks, client notifications and image lifetime
separate. Recheck these boundaries when adapting Valve's Wayland thread.
The host, configure event, client completion and GPU completion are
controlled inputs. Live protocol timing, shutdown races, overlays and
physical presentation still require separate evidence.

### 1E.1. Wayland attachment lifetime

**Passed offline.** The layer keeps the framebuffer alive during
`CWaylandPlane::Present`. Acquire the host reference immediately before
attaching the buffer, after clipping and the configure check. A skip leaves
the previous reference count alone. Only `wl_buffer.release` ends an
outstanding use. The backend retains its own black backing.

Run the 1E commands above. In the Wayland JSON, require `failure=none` and
`retained=0` for `remap`, `clip` and `reattach`. Before 1E.2 the combined
check exited 2 for five `unshown-hold` cases.

- In `remap`, the retained pin after replacement and reset fell from one
  to zero. With framegen off, a fully clipped subplane also went from one
  to zero. A one-pixel strip still attached.
- Two attachments and a skipped reattachment of the same busy buffer
  kept one reference through reset. One host release cleared it. The next
  attachment acquired one new reference.
- Across 16 cases and 692 steps, only the pin observations and corresponding
  failure labels changed. Both builds made 690 root commits, 690 polls,
  659 composite waits and 23 generation submissions. The strict 1D replay
  matched all 50 cases and 1,059 steps. These are work counts. Live Wayland
  pacing and release timing still need measurement.

### 1E.2. Wayland repeats

**Passed offline.** Run both 1E commands above and require exit 0. Check
the image attached at each host commit independently of its submission tag.
A Hold can be submitted before the original outcome is known. Keep the
selected image and its source ID and sequence together. Switching back to
an older image could play backwards if the original succeeds.

On the plane, matching Holds refer to the original feedback context without
keeping a buffer alive. Credit the first observed success once, using the
source kind and original deadline. Later successes count as repeats with
their own deadlines. Preserve each attempt's tag for scheduling. A discard
doesn't consume the source credit. An unmatched Hold stays a Hold.

- Across the original 16 traces, 33 incorrect source tags fell to zero.
  Correcting identity alone left all five first appearances counted as
  Holds. With feedback accounting, that count fell to zero too. Work stayed
  at 690 root commits, 690 polls, 659 composite waits and 23 generation
  submissions, with matching counts per trace.
- `late-present` and `late-discard` agree through submission 56. Both count
  two delayed real frames. Discarding 55 costs one repeat and exposes the
  missed original deadline. Neither path retries or waits for the outcome.
- All 29 cases and 1,214 steps passed, including reverse callbacks, missing
  feedback, generated frames, reset and the 1E.1 controls. All 11 negative
  controls failed as intended. The 1D control matched all 1,059 steps.

First observed success cannot establish the earliest physical presentation
under missing or reordered callbacks. Qualify live intervals, latency and
the cost of feedback bookkeeping separately.

## 2. Establish binary cost before restructuring

**Target zero unintended ABI or behavior changes and zero added hot-path cost
for structural edits.** Compare A and B on each supported target under test
with the same compiler, ISA, optimization, LTO, fast-math and feature settings.
Record toolchain versions and enabled backends. Repeat affected checks on a
second compiler or architecture where available. Never compare instruction
counts across different ISAs as a speed ranking.

| Check | Evidence to keep for both builds |
|---|---|
| Identity and compatibility | Hash the executable, WSI layer, reaper, shader inputs and profiles actually used. Check machine type, dynamic dependencies, exported symbols, shared layouts, offsets and alignment. |
| CPU work | Inspect optimized linked callers including inlined code. Compare hot branches, calls, loads, spills, stack and text bytes. Count added allocations, copies, clock reads, atomics, waits, syscalls and wakeups per event or frame. |
| GPU work | Check emitted SPIR-V, descriptors, formats, push constants and dispatch counts. Verify actual pass time, traffic and overlap separately. |

Run `meson test -C build shader_modules ycbcr_samplers` against the tree under
test. The first uses `spirv-val` on each compute module in the build list with
the renderer's Vulkan 1.2 baseline and scalar block layout enabled. A missing
validator yields a skip and leaves that check open. The second inspects
converted sampler access in the compositor shaders it covers. Neither check
establishes driver execution time or CPU/shader layout agreement.

For Linux builds, `sha256sum`, `readelf -h -d -Ws`, `size` and `objdump -drC`
or LLVM equivalents provide the first comparison. Inspect the final executable
when the helper disappears into a caller. A changed build ID or smaller text
section alone says nothing about frame time. Unexplained new hot work blocks
a cost-neutral refactor. If extra work buys a benefit, assess it as a separate
behavior or algorithm change.

## 3. Bound real-frame delay

**Target zero extra intentional causal buffering, zero new recurring one-slot
delays, and no increase beyond the agreed margins in client waits or real-frame
p50 and p95.** Compare the old and new implementations in the same mode. Also
measure OFF, OFF with composition forced, and ON on the same build to separate
composition overhead from generation overhead where supported.

1. Measure client production rate, present wait duration, outstanding images
   and queue residence with the same DXVK or VKD3D-Proton settings. Earlier
   compositor admission can simply move a wait into the game.
2. For live reals use `src_flip_ms_*`. Split at the first present attempt with
   `src_rec_ms_*` and `rec_flip_ms_*`. Never add stage percentiles. For bidir
   use `dreal_flip_ms_*` from record and report the target `bidir_delay_ms`
   separately. On native KMS track `real_wait` per thousand fresh reals and
   target zero real arrivals blocked by an early generated commit. Compare
   the modes directly only with a common clock and origin.
3. Keep time to first client content, worst startup wait and steady tails
   separate. A single 99 ms wait cannot establish a 99 ms baseline. Require
   independently synchronized input and display observations for input-to-photon
   claims. See [measurement boundaries](framegen-testing.md#measuring-it).

**First investigation after qualification.** For a missed opportunity, correlate
the due slot with real arrival, submission, first observed completion, selection
and feedback by frame identity. Record the last incomplete observation too.
Completion between polls is an interval. If it straddles the deadline, mark
the cause unknown. Separate work skipped at admission from work submitted late,
GPU backlog, late observation and a late backend flip. A summary with no such
observations cannot justify changing a wait, margin or wakeup.

## 4. Stabilize pacing and recovery

At fixed refresh use the measured period `T = 1000 / Hz` in ms. A slot costs
16.67 ms at 60 Hz, 8.33 at 120 Hz and 4.17 at 240 Hz. Report ms and fractions
of T. Under VRR compare against each eligible planned target and actual
feedback. Variable spacing can be intentional.

| Population | Measurement and target |
|---|---|
| Steady workload with enough source frames and proven GPU headroom | Aim for zero avoidable repeats, late generated frames, overflow and slow drops. Compare interval SD, p95, max, longest consecutive misses and signed phase drift. Smooth intervals can all be one slot late. |
| Planned generated and delayed-real presents | Maximize `dl_hit` toward 1 and minimize absolute `dl_ms_p95` and worst error. Keep signed mean error too. Report eligible and presented counts, `gen_late`, `slow`, `disc` and `dreal_drop` alongside them. No planned presents means no hit-rate claim. |
| Startup, source stalls, cuts, refresh and focus changes | Measure time and opportunities to first fresh real, then to sustained target cadence. Define the required consecutive good slots before testing. Compare worst recovery, `reprime`, `ring_ovf`, resets and ladder oscillation. Require bounded recovery and no new persistent stalls. |

Use the [counter definitions](framegen-reference.md#frame-counts).
For valid targeted feedback a hit means the absolute error against the final
biased target is at most half the display interval. `gen_late` counts only
generated frames strictly more than half an interval late. Keep the denominator
of valid deadline observations when available. Never infer exact misses by
multiplying a rounded hit ratio by all presentations.
`rep` includes startup and no-paint opportunities. Count actual repeated display
content separately when observable. A discarded stale prediction can be correct.
Preserve outliers. The showcase reports medians of five-second window percentiles
and then medians across repetitions. For a session p99 or p99.9, use raw events
or compatible merged histograms with counts. Report the observations in the
tail and clipping. Real latency uses 1 ms buckets up to 256 ms. Flip intervals
and absolute deadline error use 0.25 ms buckets up to 64 and 16 ms respectively.
At full scale only a bound is available.

As a sampling check, 1,000 intervals leave roughly one observation above p99.9.
For a planned 100 observations in that tail collect at least 100,000 intervals
per population. Correlated stalls still require independent runs. With less
evidence, report the worst observed gaps and event counts without claiming a
stable p99.9.

## 5. Increase useful throughput within the budget

**Target no loss in client progress, fresh real rate or fill.** Improve one
declared outcome at fixed quality and cadence, such as more fresh presentations
per second under load or fewer joules per fresh presentation at the same cap.
Use steady counts over the same elapsed seconds S.

- Track client frames/s independently. `real_s = (real + dreal) / S` is the
  fresh real presentation rate. Report `gen / S` separately. With
  `F = real + dreal + gen`, `shown_s = F / S` and `fill = F / (F + rep)`.
  Zero opportunities leave fill undefined. A multiplier does not guarantee
  that many useful generated frames. Check [effective capacity](framegen-reference.md#multipliers).
- Measure CPU time per event and per fresh frame, blocked time, queue depth,
  wakeups/s, allocations/frame, peak and steady memory, and idle CPU and power.
  Compare the game and compositor separately and together. Repeated reset cycles
  should leave zero growing resource counts after retirement.
- On each GPU, measure submission rate, per-pass and batch time, queue delay,
  overlap and time left before the target. Track `copy_bytes / S`, bytes per
  fresh real and copy duration on split routes. Zero timestamp samples mean
  unknown cost. Use calibrated clocks with uncertainty for cross-domain spans.
  Avoid double-counting concurrent work or shared power rails.

## 6. Improve moving images

**Target zero new corruption, HDR clipping, alpha errors, static shimmer or
stale history.** For an algorithm change predeclare a useful gain in the target
scene class. Protect the worst class and recheck delay, cadence and throughput
at the effective rung. A cheaper fallback can hide a cost increase.

1. Verify [field parity](framegen-testing.md#field-gate) before trusting offline
   rankings. The existing checked/8 gate requires at least 99.9% matching vectors,
   confidence MAE at most 0.01 per field and finite outputs. The documented
   99.6469% result on one broad corpus leaves that model unqualified there.
2. Use held-out sequences. Report error, lost and false edges, flicker, ghost
   trails and generated-to-real correction by scene and phase. Include text,
   particles, cuts, disocclusion and fast turns. Test colour, HDR and overlays
   separately. Start learning arms from identical profile snapshots and separate
   frozen inference from training. Measure skip reasons and rejected updates.
3. Run [blind A/B including OFF](framegen-testing.md#blind-ab-protocol) and
   confirm in games. Record ties, preferences, control feel and visible defects
   separately. A player-visible regression blocks promotion even with better
   offline scores. See the [quality experiments](framegen-quality-roadmap.md).

## 7. Qualify and migrate

**Require every affected supported configuration to pass.** Include OFF and
the cheapest fallback, shared and dedicated queues, single GPU and supported
split routes including iGPU and second dGPU, same and mixed vendors. Exercise
relevant fixed and VRR modes, low and high source rates, SDR and HDR, nested and
native presentation. Use supported combinations only. Nested feedback cannot
qualify native DRM. Record unsupported paths separately from untested ones.

For a large change, freeze a replay and baseline first. For example, separate
a deterministic admission decision from queue mutation only after capturing
the old decision inputs, emitted actions and next state. Run both versions
offline against the same transitions. Move all callers to one owner, remove
the old path and verify reset, failure and shutdown. Keep the mechanical move
independently reversible. Optimize only after equivalence and binary cost are
established. Reapply the full affected matrix and retain the known-good build,
settings and profile backup for rollback.

Record one decision per change using the [review perspectives](framegen-review.md).
Update the worktree ledger after promotion. Record individual ports separately
from the last fully qualified Valve revision. A single port cannot qualify
the intervening history.
If a batch fails, retain the last qualified point and the failing evidence.

```text
Change and suspected cause | affected rows and control | rollback
Fixed reference | parent | Valve tip and last qualified point | unresolved dependencies
Source + artifact IDs | actual route and mode | workload and phase
Metric + unit + population | A/A noise | allowed loss | useful gain
A and B samples | paired change + interval | worst row | missing evidence
Correctness | binary cost | response | pacing | throughput | quality
Decision and reason | next blocking measurement
```
