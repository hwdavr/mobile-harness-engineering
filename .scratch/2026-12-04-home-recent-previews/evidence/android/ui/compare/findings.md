# Android UI pre-review findings

Review captures are on the right; approved design frames are on the left. Status-bar chrome is review-only.

### loading

- Minor: the transient shimmer band is captured at a different animation phase from the static design; the folder strip geometry and shared loading status align.

### populated

- Minor: native text and icon rasterization differs slightly. Folder cards retain uniform 96 × 103 dp bounds; all count labels are visible without text-layout overflow, and note cards show readable body excerpts.

### empty-folders

- None.

### empty-notes

- Minor: the rendered empty-notes copy omits the design’s trailing period.

### load-error

- None.

### note-with-empty-body

- Minor: native text and icon rasterization differs slightly; the title-only note remains visible without a body excerpt.
