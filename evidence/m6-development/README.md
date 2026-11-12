# M6 diagnostic attempts

All development records here are excluded from headline measurements.

- arm64-compile1.log records the first successful native build and inherited model/runtime tests. Null-safe access was added for disabled launcher/picker IPC before booting the first pilot.
- pilot-build.log builds the first native window-control images and initial x86-64 implementation.
- arm64-smoke1 is stopped after minimize because its harness incorrectly assumes automatic focus of the launcher.
- arm64-smoke2 is stopped because a single Alt/Tab selection chooses the launcher rather than Settings in the two-window switcher.
- arm64-smoke3 reaches read-only file access but its immediate F10 input occurs without focus after the picker closes. The subsequent move is attempted on a still-maximized window and correctly fails the scanout check.
- arm64-smoke4 confirms that explicit keyboard selection is required after picker close; the harness is updated to hold Alt and tap Tab twice.
- arm64-smoke5 reaches actual move and resize, but its resize matcher omits the event timestamp. The matcher is corrected.
- arm64-smoke6 and amd64-smoke1 pass the complete ordinary keyboard/pointer workflow.
- pilot2-build.log builds the full-collector images with strict launcher authorization tests and startup-install synchronization. The probe-update logs record scoped collector-only updates to these development images, including the independent final preference read.
- arm64-pilot1 and amd64-pilot1 pass the full workflow, permission probes, process/resource checks and cleanup. The ARM64 raw trace is the positive control for 30 evidence mutation tests.
- arm64-final-build.log and amd64-final-build.log record fresh frozen-source builds and read-only final image audits.

Only evidence/m6 supplies final measured results. Pilots and warm-ups are not
pooled into the statistics. Raw serial streams retain their original whitespace
and control characters. Final images are rebuilt fresh; the pilot updater does
not permit final-image paths.

The first acceptance attempt is preserved in evidence/m6-attempt1. Its ordinary
x86-64 boot passed, but the warm-up exposed a stock weston-keyboard Fontconfig
cache error before any measured boot. An empty input-method path disables this
unused helper, as confirmed in Weston 14 frontend/text-backend.c. The harness and
auditor now reject helper startup. The final2 build logs record fresh replacement
images from fa2f10c; final-build logs describe the rejected earlier candidates.

arm64-fixed-smoke is a passing preflight of the corrected ARM64 image without
the unused input-method helper. It is excluded from final resource statistics.
The accepted pointer-button boots are under evidence/m6/window-buttons, separately
from the six measured workflows and their RAM windows.

Visual report QA of the functionally passing second cohort found footer/card
overlap after resizing and a picker card/hit region retaining its old fixed
width. The footer and picker/document hit regions were corrected. The replacement
workflow now resizes Settings to the 640 by 600 minimum. The pre-correction
cohort is preserved under evidence/m6-before-layout-fix and supplies no final
statistics. Final3 build logs describe the replacement candidates from c286130.

The layout-smoke preflight of c286130 deliberately dragged below the advertised
minimum. Weston suggested 600 by 560 despite min_size, and the client exited.
880ffbf enforces the content minimum for normal configure suggestions. The
final4 build logs and layout-smoke2 replace these rejected candidates.

layout-smoke2 passes the full ordinary ARM64 workflow at the 640 by 600
minimum with 880ffbf. Its resized scanout was visually inspected: the footer
sits below the document card with no overlap. It is excluded from RAM statistics.
