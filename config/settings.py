from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    hls_url: str = ""
    hls_transport: str = "tcp"
    capture_width: int = 960
    capture_height: int = 540
    capture_fps: int = 12
    ffmpeg_path: str = "ffmpeg"
    use_nvdec: bool = True
    prefer_gpu_inference: bool = True
    yolo_model: str = ""
    yolo_confidence: float = 0.35
    yolo_img_size: int = 512
    yolo_inference_fps: float = 3.0
    yolo_half: bool = False
    api_host: str = "127.0.0.1"
    api_port: int = 8765


@lru_cache
def get_settings() -> Settings:
    return Settings()
