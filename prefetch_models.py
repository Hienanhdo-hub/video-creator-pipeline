"""Cache exact public weights in isolated HF_HOME. No private script/voice data is sent."""

import os
from pathlib import Path
from huggingface_hub import hf_hub_download

ROOT = Path(os.environ["HF_HOME"]) / "hub"
REPOS = {
    "pnnbao-ump/VieNeu-TTS-v3-Turbo": (
        "b5daee790bf7f94da74232259b4d8388dd2b80a7",
        [
            "config.json",
            "denoiser.onnx",
            "speaker_encoder.onnx",
            "onnx_int8/vieneu_backbone_shared.data",
            "onnx_int8/vieneu_prefill.onnx",
            "onnx_int8/tokenizer.json",
            "onnx_int8/vieneu_decode_step.onnx",
            "onnx_int8/vieneu_v3_heads.npz",
            "onnx_int8/config.json",
            "onnx_int8/vieneu_acoustic_cached.onnx",
        ],
    ),
    "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX": (
        "ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae",
        [
            "moss_audio_tokenizer_decode_step.onnx",
            "moss_audio_tokenizer_encode.onnx",
            "moss_audio_tokenizer_decode_full.onnx",
            "moss_audio_tokenizer_encode.data",
            "codec_browser_onnx_meta.json",
            "moss_audio_tokenizer_decode_shared.data",
        ],
    ),
}
for repo, (rev, files) in REPOS.items():
    for f in files:
        print("Public model", repo, rev[:8], f, flush=True)
        hf_hub_download(repo, filename=f, revision=rev)
    # Project-specific isolated cache: SDK's default main lookup resolves to this commit offline.
    refs = ROOT / ("models--" + repo.replace("/", "--")) / "refs"
    refs.mkdir(parents=True, exist_ok=True)
    (refs / "main").write_text(rev)
print("Pinned int8 models cached. No inference provider used.")
