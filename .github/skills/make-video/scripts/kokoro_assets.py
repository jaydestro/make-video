"""Verify the approved Kokoro assets before loading either into a runtime."""

import hashlib
import io
from pathlib import Path
import tempfile
import traceback

MODEL_SHA256 = "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a"
BANK_SHA256 = "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"
MODEL_BYTES = 325_505_369
BANK_BYTES = 28_214_398


def _check_digest(path, expected, actual):
    if actual != expected:
        raise ValueError(f"Kokoro asset SHA-256 mismatch: {path} (expected {expected}, got {actual})")


def _chunks(source, path, limit):
    size = 0
    while chunk := source.read(1024 * 1024):
        size += len(chunk)
        if size > limit:
            raise ValueError(f"Kokoro asset exceeds approved size: {path}")
        yield chunk


def verify_assets(model, bank):
    for path, expected, limit in ((Path(model), MODEL_SHA256, MODEL_BYTES),
                                  (Path(bank), BANK_SHA256, BANK_BYTES)):
        digest = hashlib.sha256()
        with path.open("rb") as file:
            for chunk in _chunks(file, path, limit):
                digest.update(chunk)
        _check_digest(path, expected, digest.hexdigest())


def _verified_bank_bytes(bank):
    path = Path(bank)
    with path.open("rb") as file:
        data = file.read(BANK_BYTES + 1)
    if len(data) > BANK_BYTES:
        raise ValueError(f"Kokoro asset exceeds approved size: {path}")
    _check_digest(path, BANK_SHA256, hashlib.sha256(data).hexdigest())
    return data


def open_verified_bank(bank):
    return io.BytesIO(_verified_bank_bytes(bank))


def _copy_verified_model(model, destination):
    path = Path(model)
    digest = hashlib.sha256()
    with path.open("rb") as source, destination.open("xb") as target:
        for chunk in _chunks(source, path, MODEL_BYTES):
            digest.update(chunk)
            target.write(chunk)
    _check_digest(path, MODEL_SHA256, digest.hexdigest())


def load_kokoro(model, bank, threads=None):
    with tempfile.TemporaryDirectory(prefix="make-video-kokoro-") as directory:
        staged_model = Path(directory) / "model.onnx"
        staged_bank = Path(directory) / "voices.bin"
        _copy_verified_model(model, staged_model)
        bank_bytes = _verified_bank_bytes(bank)
        with staged_bank.open("xb") as target:
            target.write(bank_bytes)
        verify_assets(staged_model, staged_bank)
        engine = None
        try:
            from kokoro_onnx import Kokoro
            if threads is None:
                engine = Kokoro(str(staged_model), str(staged_bank))
            else:
                import onnxruntime as ort
                options = ort.SessionOptions()
                options.intra_op_num_threads = threads
                session = ort.InferenceSession(str(staged_model), options, providers=["CPUExecutionProvider"])
                engine = Kokoro.from_session(session, str(staged_bank))
            import numpy as np
            voices = np.load(io.BytesIO(bank_bytes))
            engine.voices.close()
            engine.voices = voices
            engine.config.model_path = str(model)
            engine.config.voices_path = str(bank)
            return engine
        except BaseException as error:
            if engine is not None:
                engine.voices.close()
            # Kokoro can leave a lazy bank open in a failed constructor's traceback.
            traceback.clear_frames(error.__traceback__)
            raise
