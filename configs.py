import json
import threading
from copy import deepcopy
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, ValidationError

from constants import CONFIG_FILE, DEFAULT_SINGLE_DOWNLOAD_CMD_TEMPLATE, DEFAULT_PLAYLIST_DOWNLOAD_CMD_TEMPLATE
from system_utils import sanitize_command


class ConfigDTO(BaseModel):
    fetch_max_attempts: int = Field(
        default=10,
        gt=0,
        description="Maximum number of fetch attempts"
    )
    fetch_max_delay_seconds: int = Field(
        default=10,
        gt=0,
        description="Maximum delay in seconds between attempts"
    )
    single_download_template: str = Field(
        default=DEFAULT_SINGLE_DOWNLOAD_CMD_TEMPLATE,
        min_length=1,
        description="Single download command template"
    )
    playlist_download_template: str = Field(
        default=DEFAULT_PLAYLIST_DOWNLOAD_CMD_TEMPLATE,
        min_length=1,
        description="Playlist download command template"
    )
    # Fixed: Wrapped type with Optional[str] so Pydantic safely permits a default of None
    proxy: Optional[str] = Field(
        default=None,
        description="SOCKS proxy for binary update"
    )


class ConfigurationManager:
    _instance = None
    _lock = threading.Lock()
    _file_path = Path(CONFIG_FILE)

    def __new__(cls):
        # Thread-safe Double-Checked Locking Singleton
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init_singleton()
        return cls._instance

    def __init__(self):
        # Prevent re-initialization on subsequent instance lookups
        if hasattr(self, "_cfg") and self._cfg is not None:
            return
        self._cfg: Optional[ConfigDTO] = None
        self._load_from_disk()

    def _init_singleton(self):
        """Internal initialization executed exactly once for the singleton instance."""
        self.__lock = threading.Lock()  # Instance-level lock for thread-safe field updates

    def _validate(self):
        ConfigDTO.model_validate(self._cfg.model_dump())

    def _load_from_disk(self):
        """Reads config from disk and utilizes the DTO definitions for missing keys/defaults."""
        raw_data = dict()

        if self._file_path.exists():
            try:
                with open(self._file_path, "r", encoding="utf-8") as f:
                    raw_data = json.load(f)
            except json.JSONDecodeError as e:
                print(f"Warning: '{self._file_path}' is invalid, self-healing with DTO defaults. Error: {e}")

        try:
            ConfigDTO.model_validate(raw_data)
            # Pydantic automatically injects the DTO defaults if keys are missing
            _raw_cfg = ConfigDTO(**raw_data)
            # Populate Java-like pseudo-private fields
            self._cfg = ConfigDTO(
                fetch_max_attempts=_raw_cfg.fetch_max_attempts,
                fetch_max_delay_seconds=_raw_cfg.fetch_max_delay_seconds,
                single_download_template=sanitize_command(_raw_cfg.single_download_template),
                playlist_download_template=sanitize_command(_raw_cfg.playlist_download_template),
                proxy=_raw_cfg.proxy,
            )
            # Immediately generate or repair the file if it didn't exist or was missing fields
            if not self._file_path.exists() or len(raw_data.keys()) == 0:
                self._save_to_disk()

        except ValidationError as e:
            print(f"Validation failed during config startup: {e}")
            raise RuntimeError("Configuration manager failed to load valid data structural types.")

    def _save_to_disk(self):
        """Flushes the private attributes safely back to the file system as JSON."""
        with open(self._file_path, "w", encoding="utf-8") as f:
            json.dump(self._cfg.model_dump(), f, indent=4)

    # --- Java-like Getters & Setters ---

    def get_fetch_max_attempts(self) -> int:
        with self.__lock:
            return self._cfg.fetch_max_attempts

    def set_fetch_max_attempts(self, value: int) -> None:
        with self.__lock:
            try:
                _cfg: ConfigDTO = deepcopy(self._cfg)
                _cfg.fetch_max_attempts = value
                ConfigDTO.model_validate(_cfg.model_dump())
                self._cfg.fetch_max_attempts = value
                self._save_to_disk()
            except ValidationError as e:
                raise ValueError(f"Invalid fetch_max_attempts constraint: {e}")

    def get_fetch_max_delay_seconds(self) -> int:
        with self.__lock:
            return self._cfg.fetch_max_delay_seconds

    def set_fetch_max_delay_seconds(self, value: int) -> None:
        with self.__lock:
            try:
                _cfg: ConfigDTO = deepcopy(self._cfg)
                _cfg.fetch_max_delay_seconds = value
                ConfigDTO.model_validate(_cfg.model_dump())
                self._cfg.fetch_max_delay_seconds = value
                self._save_to_disk()
            except ValidationError as e:
                raise ValueError(f"Invalid fetch_max_delay_seconds constraint: {e}")

    def get_single_download_template(self) -> str:
        with self.__lock:
            return self._cfg.single_download_template

    def set_single_download_template(self, value: str) -> None:
        s = sanitize_command(value)
        with self.__lock:
            try:
                _cfg: ConfigDTO = deepcopy(self._cfg)
                _cfg.single_download_template = s
                ConfigDTO.model_validate(_cfg.model_dump())
                self._cfg.single_download_template = s
                self._save_to_disk()
            except ValidationError as e:
                raise ValueError(f"Invalid single_download_template constraint: {e}")

    def get_playlist_download_template(self) -> str:
        with self.__lock:
            return self._cfg.playlist_download_template

    def set_playlist_download_template(self, value: str) -> None:
        s = sanitize_command(value)
        with self.__lock:
            try:
                _cfg: ConfigDTO = deepcopy(self._cfg)
                _cfg.playlist_download_template = s
                ConfigDTO.model_validate(_cfg.model_dump())
                self._cfg.playlist_download_template = s
                self._save_to_disk()
            except ValidationError as e:
                raise ValueError(f"Invalid playlist_download_template constraint: {e}")

    def get_proxy(self) -> Optional[str]:
        """Thread-safely retrieves the current proxy string or None."""
        with self.__lock:
            return self._cfg.proxy

    def set_proxy(self, value: Optional[str]) -> None:
        """Thread-safely validates, updates, and flushes the proxy value to disk."""
        with self.__lock:
            try:
                _cfg: ConfigDTO = deepcopy(self._cfg)
                _cfg.proxy = value
                ConfigDTO.model_validate(_cfg.model_dump())
                self._cfg.proxy = value
                self._save_to_disk()
            except ValidationError as e:
                raise ValueError(f"Invalid proxy constraint: {e}")
