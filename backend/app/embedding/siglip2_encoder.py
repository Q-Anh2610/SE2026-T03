"""Adapter ảnh/text SigLIP 2 FixRes; pin checkpoint và preprocessing."""

from collections.abc import Sequence
from PIL import Image
import torch
from transformers import AutoImageProcessor, AutoModel, AutoTokenizer

from app.embedding.image_encoding import encode_image_batches
from app.search.retrieval_timing import retrieval_phase

MODEL_ID = "google/siglip2-base-patch16-224"
MODEL_REVISION = "75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2"
PREPROCESSING_VERSION = "siglip2-fixres-slow-processor-rgb-l2-v1"
TEXT_PREPROCESSING_VERSION = "siglip2-gemma-fast-lower-pad64-truncate-fp32-l2-v1"


class SigLIP2Encoder:
    def __init__(self, *, device: str = "cpu", local_files_only: bool = False,
                 cache_dir: str | None = None):
        if not isinstance(local_files_only, bool):
            raise ValueError("local_files_only phải là boolean.")
        if cache_dir is not None and (not isinstance(cache_dir, str) or not cache_dir.strip()):
            raise ValueError("cache_dir phải là chuỗi không rỗng hoặc None.")
        self.model_id = MODEL_ID
        self.revision = MODEL_REVISION
        self.preprocessing_version = PREPROCESSING_VERSION
        self.text_preprocessing_version = TEXT_PREPROCESSING_VERSION
        self.device = torch.device(device)
        self._loader_options = {"local_files_only": True} if local_files_only else {}
        if cache_dir is not None:
            self._loader_options["cache_dir"] = cache_dir
        self.processor = AutoImageProcessor.from_pretrained(
            MODEL_ID, revision=MODEL_REVISION, use_fast=False, **self._loader_options)
        self.model = AutoModel.from_pretrained(
            MODEL_ID, revision=MODEL_REVISION, **self._loader_options)
        self.model.to(self.device)
        self.model.eval()
        self.dimension = int(self.model.config.vision_config.hidden_size)
        # Image-only callers keep their existing cache/dependency requirements.
        self.tokenizer = None

    def encode_images(self, images: Sequence[Image.Image], *, batch_size: int = 8) -> list[list[float]]:
        return encode_image_batches(self, images, batch_size=batch_size)

    @torch.inference_mode()
    def encode_text(self, query: str) -> list[float]:
        """Lowercase, fixed checkpoint padding, rồi FP32/L2; không thêm prompt."""
        if not isinstance(query, str):
            raise TypeError("query phải là chuỗi.")
        query = query.strip()
        if not 1 <= len(query) <= 500:
            raise ValueError("query sau trim phải có từ 1 đến 500 ký tự.")

        with retrieval_phase("text_preprocess"):
            if self.tokenizer is None:
                self.tokenizer = AutoTokenizer.from_pretrained(
                    MODEL_ID, revision=MODEL_REVISION, use_fast=True,
                    **self._loader_options)
            inputs = self.tokenizer(
                [query.lower()], padding="max_length", truncation=True,
                max_length=self.model.config.text_config.max_position_embeddings,
                return_tensors="pt",
            ).to(self.device)

        with retrieval_phase("text_forward"):
            features = self.model.get_text_features(**inputs).float()

        with retrieval_phase("text_postprocess"):
            if features.shape != (1, self.dimension):
                raise RuntimeError("Kích thước text embedding không hợp lệ.")
            norms = torch.linalg.vector_norm(features, dim=-1, keepdim=True)
            if (not torch.isfinite(features).all() or not torch.isfinite(norms).all()
                    or torch.any(norms <= 0)):
                raise RuntimeError("Text embedding chứa vector không hợp lệ.")
            return (features / norms)[0].cpu().tolist()
