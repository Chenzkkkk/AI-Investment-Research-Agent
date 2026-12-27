"""Offline worker for the pinned Kronos source and safetensors weights."""

import hashlib
import json
from pathlib import Path
import sys

SOURCE_HASHES = {
    "__init__.py": "fd7bb571b7b3904d0b683194f79a2b5dc982da13bffc448d171ed953ad767a00",
    "kronos.py": "0a5f90282e2039c2de0771473419715c845def154896dbd0f5747837e6241032",
    "module.py": "a4df669998fa8115ac219b06687abaff2fac0fce9da762007dd142038949eee5",
}
CHECKPOINT_HASHES = {
    "Kronos-mini": (
        "70daca2cb11e3a979dd6b8ac12ee08e2aace877acf28f5b8dfb4fe5609736201",
        "a7d5f37e2e9fbd9891f7d7d4f72574512dd1f704fee14223e0a8cd0fbf54197c",
    ),
    "Kronos-Tokenizer-2k": (
        "0b30a443affb03e05a876a083857de9164f899feb7b4d261da02c485c9a3e3b6",
        "b97ec46b3b72160509e289183eaf7bdf5f0dac5bb9b49522f6d46638a99a8717",
    ),
}


def verify(path, expected, normalize_newlines=False):
    content = path.read_bytes()
    if normalize_newlines:
        content = content.replace(b"\r\n", b"\n")
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError("Pinned artifact hash mismatch")


def predict(root, validation, forward):
    import pandas as pd
    import torch
    from safetensors.torch import load_file

    source = root / "external/Kronos"
    for name, digest in SOURCE_HASHES.items():
        verify(source / "model" / name, digest, normalize_newlines=True)
    sys.path.insert(0, str(source))
    from model import Kronos, KronosPredictor, KronosTokenizer

    def load(cls, name):
        folder = root / "data/kronos" / name
        config, weights = folder / "config.json", folder / "model.safetensors"
        config_hash, weights_hash = CHECKPOINT_HASHES[name]
        verify(config, config_hash)
        verify(weights, weights_hash)
        model = cls(**json.loads(config.read_text(encoding="utf-8")))
        model.load_state_dict(load_file(str(weights)), strict=True)
        return model.eval()

    torch.set_num_threads(2)
    predictor = KronosPredictor(load(Kronos, "Kronos-mini"), load(KronosTokenizer, "Kronos-Tokenizer-2k"),
                                device="cpu", max_context=2048)
    columns = ["open", "high", "low", "close", "volume", "amount"]

    def batch(items):
        torch.manual_seed(20261107)
        frames = [pd.DataFrame(j["bars"], columns=columns) for j in items]
        stamps = [pd.to_datetime(pd.Series(j["dates"])) for j in items]
        targets = [pd.to_datetime(pd.Series(j["targets"])) for j in items]
        with torch.inference_mode():
            forecasts = predictor.predict_batch(frames, stamps, targets, pred_len=len(targets[0]),
                                                sample_count=8, verbose=False)
        return [frame.close.tolist() for frame in forecasts]

    # Keep the validation batch invariant when an extra forward scenario is requested.
    return batch(validation) + (batch(forward) if forward else [])


if __name__ == "__main__":
    try:
        batches = json.load(sys.stdin)
        print(json.dumps({"close_paths": predict(Path(sys.argv[1]), **batches)}, allow_nan=False))
    except FileNotFoundError:
        print(json.dumps({"error": "缺少固定版本的源文件或模型权重"}))
    except Exception as exc:
        print(json.dumps({"error": type(exc).__name__}))
