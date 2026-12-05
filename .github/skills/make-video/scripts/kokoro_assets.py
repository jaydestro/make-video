"""Verify the approved Kokoro assets before loading either into a runtime."""

import hashlib
from pathlib import Path

MODEL_SHA256 = "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a"
BANK_SHA256 = "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"


def verify_assets(model, bank):
    for path, expected in ((Path(model), MODEL_SHA256), (Path(bank), BANK_SHA256)):
        with path.open("rb") as file:
            actual = hashlib.file_digest(file, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"Kokoro asset SHA-256 mismatch: {path} (expected {expected}, got {actual})")


def load_kokoro(model, bank, threads=None):
    verify_assets(model, bank)
    from kokoro_onnx import Kokoro
    if threads is None:
        return Kokoro(str(model), str(bank))
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session, str(bank))
