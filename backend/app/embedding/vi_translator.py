"""Pinned, offline Vietnamese-to-English Marian translation; never encodes assets."""

from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import time


MODEL_ID = "Helsinki-NLP/opus-mt-vi-en"
MODEL_REVISION = "c8d2853e77f5fae31124d993e0b35176b1c8914e"
PREPROCESSING_VERSION = "marian-vi-en-nfc-space-moses-greedy-v1"
MAX_INPUT_TOKENS = 128
MAX_NEW_TOKENS = 96
FILES = {
    "config.json": "190952e8f4572e178fcadb653ed67d6fbd5a576e411b1e69b5628f3a287d40e4",
    "generation_config.json": "bdf35ed0c2adac39290be99dc3111f704270425875f4a15b21403f15c2429161",
    "source.spm": "9deb4f9e7bebd3876f4bf238a9eb52f2f95a1fba2210a4a8239167c55c15e67d",
    "target.spm": "629182070d11db929990c603779345a11743b749f6586f224829303fa979c138",
    "tokenizer_config.json": "8209e0a7ea4e8b8da5172e4c260320ab0bfd485d5735c722a084148e6e60274f",
    "vocab.json": "07a5fc1c8250a0e3c503933c7e9145a9b5eee83afde59408deb640d85d79dd35",
    "pytorch_model.bin": "b824e712e1668a5387d897cdd55f58ef45431bd61b14298d0426650cda4de58d",
    "README.md": "a01298b73b38800792c820bd3a649a7f8d6580f6a3cd1c95c4f1743acbc0da5e",
}
DEPENDENCIES = {
    "torch": "2.8.0", "transformers": "4.57.1",
    "sentencepiece": "0.2.1", "sacremoses": "0.1.1", "joblib": "1.5.2",
}


def file_sha256(path):
    with Path(path).open("rb") as stream:
        return sha256_stream(stream)


def sha256_stream(stream):
    digest = sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def verify_snapshot(root):
    """No imports/models/network; caller must supply the pinned local snapshot."""
    root = Path(root).resolve()
    for name, expected in FILES.items():
        if not (root / name).is_file() or file_sha256(root / name) != expected:
            raise ValueError("translation_snapshot_missing_or_mismatched")
    return root


def cached_snapshot():
    from huggingface_hub import snapshot_download
    return Path(snapshot_download(MODEL_ID, revision=MODEL_REVISION,
                                 allow_patterns=list(FILES), local_files_only=True,
                                 token=False))


class MarianVITranslator:
    """Load once per process; QueryProcessor serializes tokenizer/generation.

    Deadline is cooperative (checked between decode steps and after generate),
    not preemption of a CPU kernel. No remote code, network or unsafe pickle load.
    """

    model_id = MODEL_ID
    revision = MODEL_REVISION
    preprocessing_version = PREPROCESSING_VERSION

    def __init__(self, root=None):
        for package, expected in DEPENDENCIES.items():
            if version(package).split("+")[0] != expected:
                raise ValueError("translation_dependency_version_mismatch")
        self.snapshot = verify_snapshot(root if root is not None else cached_snapshot())
        import torch
        from transformers import MarianMTModel, MarianTokenizer
        self.torch = torch
        self.tokenizer = MarianTokenizer.from_pretrained(
            self.snapshot, local_files_only=True, source_lang="vi", target_lang="en",
            sp_model_kwargs={"enable_sampling": False},
        )
        self.model = MarianMTModel.from_pretrained(
            self.snapshot, local_files_only=True, use_safetensors=False, weights_only=True,
        ).to("cpu").eval()
        if self.model.config.model_type != "marian" or self.model.config.max_position_embeddings != 512:
            raise ValueError("translation_model_config_mismatch")

    def translate(self, query, *, deadline):
        from transformers import StoppingCriteria, StoppingCriteriaList

        class Deadline(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                return time.monotonic() >= deadline

        if time.monotonic() >= deadline:
            raise TimeoutError("translation_deadline")
        inputs = self.tokenizer(query, return_tensors="pt", truncation=False)
        if inputs["input_ids"].shape[-1] > MAX_INPUT_TOKENS:
            raise ValueError("translation_input_token_limit")
        with self.torch.inference_mode():
            output = self.model.generate(
                **inputs, do_sample=False, num_beams=1, max_new_tokens=MAX_NEW_TOKENS,
                stopping_criteria=StoppingCriteriaList([Deadline()]),
            )
        if time.monotonic() >= deadline:
            raise TimeoutError("translation_deadline")
        # forced_eos at the length ceiling can hide a truncated translation.
        if output.shape[-1] - 1 >= MAX_NEW_TOKENS:
            raise ValueError("translation_output_token_limit")
        return self.tokenizer.decode(output[0], skip_special_tokens=True,
                                     clean_up_tokenization_spaces=False)
