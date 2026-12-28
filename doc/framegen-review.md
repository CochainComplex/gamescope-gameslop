# Engineering priorities for frame generation

The goal is smoother motion while the game stays responsive and the image
stays sharp. Only the game supplies new input. A generated frame earns its
display slot when it improves motion without displacing a more useful frame.
Use [Measurable goals](framegen-goals.md) to plan the work in dependency order
and decide what counts as a system-wide improvement.

## What takes priority

1. **Protect correctness first.** Trace a real frame from the client through
   composition, GPU work, presentation and final buffer release. Identify who
   owns each image and which signal permits reuse, including on failure, reset
   and shutdown. Frame corruption, unsafe reuse or fabricated client feedback
   blocks the change regardless of speed.
2. **Protect responsiveness and pacing together.** In causal mode a new real
   frame wins over stale predictions. Drop incomplete generated work instead
   of waiting for it. Bidirectional interpolation deliberately delays real
   endpoints and keeps them in an ordered timeline. Judge each mode against
   its own baseline and disclose the cost of switching modes.
3. **Preserve useful throughput and image quality.** Check how many fresh
   game frames arrive, which images actually reach presentation, and whether
   motion advances cleanly. Higher output FPS cannot compensate for a slower
   game, repeated content, ghosting, unstable edges or lost HDR detail.
4. **Keep the supported paths working.** Check framegen off, the cheapest
   fallback and the affected device combinations. An improvement on a
   dedicated queue can consume the game's budget on a shared queue. Keep
   capability checks and verified driver workarounds intact.
5. **Make the next change safer.** Prefer a small change that exposes an
   invariant, removes conflicting policy or makes a failure reproducible.
   Keep upstream Gamescope's event loop and ownership boundaries recognizable.
   Use health scores to locate review work and record the reason for retaining
   necessary complexity.

## How to triage a large function

Start with a reproduced defect or a measured stall. If neither exists, prefer
adding coverage for a fragile decision over rearranging working code. Group
Repowise findings by the decision or resource they concern. Length, nesting
and complexity can all describe the same block. History points to change
risk. A missing paired test calls for checking the actual fixtures.

| Example | What to investigate first | What would justify a change |
|---|---|---|
| `handle_property_notify` | An X11 opacity notification can rescan overlays even when the value is unchanged. The last eligible window wins equal-opacity ties. | Replay repeated updates, missing windows and ties. Isolate one property family only if focus and repaint side effects keep their order. |
| `CVulkanTexture::BInit` | Texture creation and import, including during play. Client DMA-BUFs and compositor-owned images shared across queue families have different ownership rules. | Characterize modifier, plane layout, allocation failure and cleanup paths before isolating a capability decision. Test the actual import path. |
| `drm_prepare` | Request construction mutates pending state. A failed attempt can roll back properties, release framebuffer references and restore the modeset request. | Compare request contents, omitted properties, retry order and failure state. Verify real commits and flip completion separately on native KMS. |
| `step_repaint_requests` | The previous iteration's acknowledgements affect the next decision. A new force can have the same counter value as a retired one. | Replay successive iterations, including a deferred paint, a repeated vblank target and a re-raised force. Compare actions **and** carried state. |

Inspect possible stalls before cosmetic splits. For example, Repowise can
trace file I/O from `steamcompmgr_main` through `update_edid_prop` to
`EnsureVirtualEdid`. In the loop, the backend must report a state change
and the connector must be headless to reach that read. Count calls and time
spent on the affected thread before adding a cache or moving work. Likewise,
hoisting a lock out of a loop can make another thread wait longer.

Keep deterministic decisions in the [policy headers](framegen-maintenance.md#source-map)
and mutable history, dispatch and retirement with their owners. Share a rule
only when units, guard order, failure behavior and lifetime agree. A named
predicate can clarify a policy. A second scheduler or a generic dispatch
framework needs a reason beyond a shorter function.

For a hot-path refactor, compare optimized output with the same compiler and
flags. Check inlining, stack use, copies, branches, clock reads, atomics and
calls on the common path. Keep the existing code if zero added cost cannot
be established. A timing or algorithm change needs its own measured case.

## Questions for each reviewer

| Perspective | Question that can change the verdict |
|---|---|
| Player | During a turn, a sudden stop or a scene cut, do controls feel later, does motion hesitate, or do text and fine edges break up? Judge responsiveness and appearance separately. |
| Gamescope and Wayland | Does a repaint preserve focus, overlay order, client lifetime and lock scope? Generated output must never manufacture client commits, frame callbacks or presentation feedback. |
| DXVK and VKD3D-Proton | Does a held buffer, an earlier generated commit or a changed present policy push waiting back into the game? Compare client progress and real-frame tails with identical caps and queue settings. |
| Mesa and Vulkan | Which dependency orders each read and write? In `submitFramegenCommands` the wait also keeps composite delay out of the opening GPU timestamp used by the quality ladder. Preserve one batch in flight and completion-gated reuse. |
| GPU hardware | Which GPU pays for imports, copies, bandwidth, motion passes and training? Measure contention with rendering and composition. Separate queues can still compete for the same execution units and memory bandwidth. |
| Linux kernel and display | Can a generated commit occupy the next real frame's vblank? Distinguish timer wake, atomic test, submission, page flip and buffer retirement. Exercise fixed refresh and VRR separately where supported. |
| Motion, learning and colour | Does the method use only eligible history, preserve confidence and fallback semantics, and maintain colour, alpha and HDR precision? Check disocclusion, particles, translucent edges, HUD and irregular source cadence. |

## Compare the algorithm that ran

Record the requested mode, **effective** pipeline, degradation rung and queue
topology. Extrapolation, motion matching, confidence checks and reconstruction
solve different problems. A cheaper rung can hide a regression in the requested
one. Spatial is a causal branch that falls back to Learned, bypassing Guided
and Predict. On the dedicated-queue causal deadline path, selecting 3× reserves
buffers and does not promise two predictions per real frame. See
[pipelines](framegen-reference.md#pipelines) and [multipliers](framegen-reference.md#multipliers).

For learned comparisons, give each run a separate copy of the same starting
profile. Keep encoding and Spatial weight sets distinct. Separate inference
cost from online updates. A later real frame can supply a training label but
cannot inform an earlier causal prediction.

## Evidence for a decision

- **Before editing**, state the suspected failure and what would disprove it.
  Add a failing reproduction for a bug or passing characterization for a
  refactor. Follow [validation by change class](framegen-maintenance.md#validation-by-change-class).
- **For timing**, compare repeated, interleaved release runs. Fix the game,
  GPU routing, driver, resolution, refresh, VRR, frame cap and workload.
  Separate startup, steady play and transitions. Keep builds, tests and other
  campaigns out of the measurement window. Report sample counts and baseline
  variation per configuration.
- **Read the [metrics](framegen-reference.md#metrics-log-fields) together.**
  Compare live `src_flip_ms_p95` and delayed `dreal_flip_ms_p95` within their
  respective modes. Their start events differ. Check `flip_ms_sd`,
  `flip_ms_p95`, `dl_hit` and `dl_ms_p95` alongside `real`, `dreal`, `gen`,
  `rep`, `slow` and `disc`. A high deadline hit rate can coexist with many
  empty slots. `rep` includes startup opportunities before the first client
  frame. Backend feedback alone cannot establish input-to-photon latency.
- **For quality**, verify capture parity, evaluate held-out sequences, then
  run matched blind comparisons including framegen off and confirm in real
  games. The [finer field experiment](framegen-testing.md#the-blind-verdict-outranks-the-metrics)
  improved offline flicker scores yet looked blocky on particle swarms.
  Evaluate colour and HDR separately from luma.

Finish the review with the observed benefit, the worst affected case, the
evidence still missing and a decision to change, retain or defer. Nested
Wayland tests cannot settle native DRM timing. A passing CPU replay cannot
establish GPU lifetime safety.
