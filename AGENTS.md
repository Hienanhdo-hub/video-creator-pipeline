# AGENTS.md

Operate the local Video Creator Pipeline. For each user script, make a new local job and deliver a verified MP4. Work through reversible blockers; never pretend a render or clone succeeded.

1. Preserve user constraints. If asked to rewrite, draft original spoken Vietnamese separately. Mark character dialogue with <CHAR>...</CHAR>. Do not read headings, timestamps or SFX.
2. Use pinned toolchain; inspect dependency updates before execution. No network from rendered scenes, paid API or publisher calls without authorization. No credentials in code/logs.
3. Check actual voice reference and consent (speaker owns/granted permission). LumReels Voice Studio prepareClone + VieNeu. Don't quietly substitute a preset and call it cloning. Keep sample and embedding local.
4. Generate measured cue times, choose story-specific motifs, revise repetitive or mismatched scenes. Use textual guidance 025/029/024/032 and relevant Vietnamese theme, original visual design. Blender-exported keyframes must align motion with narration.
5. Render via LumReels/HyperFrames. Inspect representative frames, title, subtitle diacritics, climax and ending. Listen to narrator/character if audio tools permit; report what couldn't be verified. Validate FFmpeg full decode and FFprobe for 1080x1920, 30fps, audio, expected length.
6. Return requested video as attachment with concise deviations. Never publish without independent explicit authorization.
7. Only commit original code/docs/tests. Never commit .runtime, jobs, models, MP4/audio, sample embeddings, private scripts or credentials. Verify repository, visibility, branch and commit before saying pushed.

Lite: use the authenticated storyboard to review shot meaning before export, exclude stage directions from speech and character tags from literal reading. Keep exports clean (no scene counters or narrator badges), show subtitles only while their cues are active, and use `--visual-only` for a silent check without invoking narration. Lite does not synthesize music or SFX; do not claim Full or native LumReels capability in Lite.

Atelier 03: verify selected director options in `qa.json` and real storyboard comparisons; art source is the finite original painted pack or procedural fallback, never claim generic AI text-to-video. The user-requested HIỀN ANH ĐỖ signature exists on the website only, not as a mandatory video watermark.
