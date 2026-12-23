# Dependency notices

Only original project source is included. All third-party packages, browser binaries and weights are installed separately.

- [LumReels](https://github.com/lumtekvn/lumreels): MIT, pinned 49ac3bd2c727b4bb687155f7fb7aa62d2a8656a3. See its LICENSE and THIRD_PARTY_NOTICES.md.
- HyperFrames 0.9.102: Apache-2.0, pinned LumReels lockfile. GSAP upstream standard no-charge license (not MIT), Three.js MIT, Fontsource/fonts retain package/OFL licenses.
- [VieNeu](https://pypi.org/project/vieneu/) 3.9.1: Apache-2.0. [v3 Turbo model](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo) model card states Apache-2.0; pinned b5daee790bf7f94da74232259b4d8388dd2b80a7; accompanying [MOSS Audio Tokenizer Nano ONNX](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX) pinned ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae. Review model cards if distributing model files; no bundled models.
- Blender, FFmpeg and Chrome Headless Shell are independently installed under their upstream licenses.
- No reference footage, copied original characters, private voices, scripts or generated videos distributed. User voice requires consent.

- web/public/catalog.json contains only derived public metadata (titles, IDs, descriptions and categories) from the pinned LumReels MIT catalog; copyright 2026 Lumtek. See docs/LumReels-LICENSE.txt for its upstream MIT terms. Thumbnails are served from installed runtime, not bundled. Local adapter descriptions and authoring are original.

- Free Lite worker only: [Piper 1.5.0](https://github.com/OHF-Voice/piper1-gpl) GPL-3.0, separately installed and invoked as a process; ONNX Runtime MIT; Pillow HPND. Vietnamese vais1000 voice pinned `97f2183611472245675bc257b5849a85ad0e853e` ([model card and source attribution](https://huggingface.co/rhasspy/piper-voices/blob/97f2183611472245675bc257b5849a85ad0e853e/vi/vi_VN/vais1000/medium/MODEL_CARD)); VAIS dataset CC BY 4.0. No weights in Git; image build retrieves verified checksum. Preset is synthetic, not user voice.
