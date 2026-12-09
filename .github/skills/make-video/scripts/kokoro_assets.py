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


# Kokoro v1.0 was trained on misaki phoneme tokens. Raw espeak-ng IPA (length marks, two-symbol
# diphthongs and affricates, flaps) is off-distribution and audibly mispronounced, so map it the
# way misaki's own espeak fallback does (github.com/hexgrad/misaki, Apache-2.0).
_ESPEAK_TO_MISAKI = sorted({
    "ʔˌn\u0329": "ʔn", "ʔn\u0329": "ʔn", "a^ɪ": "I", "a^ʊ": "W", "d^ʒ": "ʤ", "e^ɪ": "A", "e": "A",
    "t^ʃ": "ʧ", "ɔ^ɪ": "Y", "ə^l": "ᵊl", "ʲo": "jo", "ʲə": "jə", "ʲ": "", "ɚ": "əɹ", "r": "ɹ",
    "x": "k", "ç": "k", "ɐ": "ə", "ɬ": "l", "\u0303": "",
}.items(), key=lambda item: -len(item[0]))
_MISAKI_SHARED = set("AIWYbdfhijklmnpstuvwzðŋɑɔəɛɜɡɪɹʃʊʌʒʤʧˈˌθᵊ")
MISAKI_US = frozenset(_MISAKI_SHARED | set("OæɾᵻT"))
MISAKI_GB = frozenset(_MISAKI_SHARED | set("Qaɒː"))
_ESPEAK = {}


def misaki_from_espeak(phonemes, british=False):
    """Convert tie-marked (`^`) espeak-ng IPA to the misaki tokens Kokoro v1.0 expects."""
    import re
    for old, new in _ESPEAK_TO_MISAKI:
        phonemes = phonemes.replace(old, new)
    phonemes = re.sub(r"(\S)\u0329", r"ᵊ\1", phonemes).replace("\u0329", "")
    if british:
        phonemes = phonemes.replace("e^ə", "ɛː").replace("iə", "ɪə").replace("ə^ʊ", "Q")
    else:
        phonemes = (phonemes.replace("o^ʊ", "O").replace("ɜːɹ", "ɜɹ").replace("ɜː", "ɜɹ")
                    .replace("ɪə", "iə").replace("ː", ""))
    phonemes = phonemes.replace("o", "ɔ").replace("ɾ", "T").replace("ʔ", "t")
    return phonemes.replace("^", "")


def _espeak(text, british):
    import threading
    if british not in _ESPEAK:
        import espeakng_loader
        import phonemizer
        from phonemizer.backend.espeak.wrapper import EspeakWrapper
        EspeakWrapper.set_library(espeakng_loader.get_library_path())
        EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
        backend = phonemizer.backend.EspeakBackend(
            language="en-gb" if british else "en-us", preserve_punctuation=True, with_stress=True, tie="^")
        _ESPEAK[british] = (backend, threading.Lock())
    backend, lock = _ESPEAK[british]
    with lock:
        result = backend.phonemize([text])
    return result[0].strip() if result else ""


def english_phonemes(text, british=False, lexicon=None, espeak=None):
    """Phonemize English sentences for `create(..., is_phonemes=True)`.

    `lexicon` maps a word (case-insensitive, without surrounding punctuation) to misaki
    phonemes that replace the G2P reading. Other words are phonemized together in sentence
    context, which is how they will be spoken.
    """
    import re
    allowed = MISAKI_GB if british else MISAKI_US
    lexicon = {word.lower(): spoken for word, spoken in (lexicon or {}).items()}
    for word, spoken in lexicon.items():
        unknown = sorted(set(spoken) - allowed)
        if not spoken or unknown or " " in spoken:
            raise ValueError(f"Lexicon entry for {word!r} must be one word of misaki phonemes; "
                             f"unsupported: {''.join(unknown) or 'empty'}")
    espeak = espeak or _espeak
    parts, run = [], []

    def flush():
        if run:
            parts.append(misaki_from_espeak(espeak(" ".join(run), british), british))
            run.clear()

    for token in text.split():
        match = re.fullmatch(r"([\"“‘(]*)(.*?)([.,!?;:\"”’)]*)", token)
        if match.group(2).lower() in lexicon:
            flush()
            parts.append(match.group(1) + lexicon[match.group(2).lower()] + match.group(3))
        else:
            run.append(token)
    flush()
    return " ".join(part for part in parts if part)
