"""Module for asynchronous background downloading and disk caching of player portraits with LRU eviction."""

import io
import logging
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Final

import customtkinter as ctk
from PIL import Image

logger = logging.getLogger(__name__)

ImageCallback = Callable[[ctk.CTkImage | None], None]

MAX_EXTENSION_LENGTH: Final[int] = 4


class ImageHandler:
    """Manages downloading, disk caching, memory scaling, and LRU eviction of player images."""

    def __init__(
        self, cache_dir: str = "image_cache", max_workers: int = 4, timeout: int = 6, max_files: int = 20
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout
        self.max_files = max_files

        self._memory_cache: dict[str, ctk.CTkImage] = {}
        self._active_tasks: set[str] = set()
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="ImageHandlerWorker")

    def _get_cache_path(self, url: str) -> Path:
        """Generate a unique local file name derived safely from the URL string."""
        safe_name = "".join(c if c.isalnum() else "_" for c in url)
        ext = url.rsplit(".", maxsplit=1)[-1].split("?", maxsplit=1)[0]
        if len(ext) > MAX_EXTENSION_LENGTH or not ext.isalnum():
            ext = "png"
        return self.cache_dir / f"{safe_name}.{ext}"

    def load_player_image_async(
        self, url: str, target_size: tuple[int, int], tk_app: ctk.CTk, callback: ImageCallback
    ) -> None:
        """Fetch an image in the background and trigger the callback on the UI main loop thread."""
        if not url:
            callback(None)
            return

        mem_key = f"{url}_{target_size[0]}x{target_size[1]}"
        if mem_key in self._memory_cache:
            callback(self._memory_cache[mem_key])
            return

        with self._lock:
            if mem_key in self._active_tasks:
                return
            self._active_tasks.add(mem_key)

        self._executor.submit(lambda: self._worker_process(url, mem_key, target_size, tk_app, callback))

    def _worker_process(
        self, url: str, mem_key: str, target_size: tuple[int, int], tk_app: ctk.CTk, callback: ImageCallback
    ) -> None:
        """Thread worker function that manages the disk lookup, download pipeline, and UI dispatch."""
        try:
            cache_path = self._get_cache_path(url)
            img_data = self._read_cache_safely(cache_path)

            if not img_data:
                img_data = self._download_image(url)
                if img_data:
                    self._write_cache_safely(cache_path, img_data)
                    self._evict_old_cache_files()

            if img_data:
                pil_img = Image.open(io.BytesIO(img_data)).convert("RGBA")
                ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=target_size)
                self._memory_cache[mem_key] = ctk_img
                tk_app.after(0, lambda: self._finalize_task(mem_key, ctk_img, callback))
            else:
                tk_app.after(0, lambda: self._finalize_task(mem_key, None, callback))

        except Exception:
            logger.exception("Error processing image task for %s", url)
            tk_app.after(0, lambda: self._finalize_task(mem_key, None, callback))

    def _read_cache_safely(self, cache_path: Path) -> bytes | None:
        """Attempt to read from the disk cache path, updating its access time upon success."""
        if cache_path.exists():
            try:
                data = cache_path.read_bytes()
                cache_path.touch(exist_ok=True)
                return data  # noqa: TRY300
            except OSError:
                logger.warning("Failed to read cached file: %s", cache_path)
        return None

    def _write_cache_safely(self, cache_path: Path, img_data: bytes | None) -> None:
        """Attempt to save portrait assets locally to disk, catching filesystem anomalies."""
        if img_data:
            try:
                cache_path.write_bytes(img_data)
            except OSError:
                logger.warning("Failed to write to cache: %s", cache_path)

    def _evict_old_cache_files(self) -> None:
        """Enforce the max file limit by evicting the least recently accessed files (LRU)."""
        try:
            files = list(self.cache_dir.glob("*"))
            if len(files) <= self.max_files:
                return
            files.sort(key=lambda p: p.stat().st_atime)
            excess_count = len(files) - self.max_files
            for i in range(excess_count):
                old_file = files[i]
                try:
                    old_file.unlink()
                    logger.info("Evicted stale cache file from disk: %s", old_file.name)
                except OSError:
                    logger.warning("Failed to evict cache file: %s", old_file)
        except Exception:
            logger.exception("Error during LRU cache eviction routine")

    def _download_image(self, url: str) -> bytes | None:
        """Perform network request securely with explicit HTTP scheme constraints and timeouts."""
        if not url.startswith(("http://", "https://")):
            return None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ScoutIQ/1.0 Football Scout"})  # noqa: S310
            with urllib.request.urlopen(req, timeout=self.timeout) as response:  # noqa: S310 #nosec
                return response.read()
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
            logger.warning("Network error fetching avatar from %s: %s", url, exc)
            return None

    def _finalize_task(self, mem_key: str, img: ctk.CTkImage | None, callback: ImageCallback) -> None:
        """Clear task marker status lock and safely deliver the result payload back to the UI."""
        with self._lock:
            self._active_tasks.discard(mem_key)
        callback(img)

    def clear_disk_cache(self) -> None:
        """Completely wipe all cached image files from the local disk directory."""
        try:
            if self.cache_dir.exists():
                for file_path in self.cache_dir.glob("*"):
                    if file_path.is_file():
                        try:
                            file_path.unlink()
                        except OSError:
                            logger.warning("Failed to delete cache file during app close: %s", file_path)
                logger.info("Successfully cleared all images from disk cache directory.")
        except Exception:
            logger.exception("Error occurred while wiping image cache folder during exit")

    def shutdown(self) -> None:
        """Stop background worker threads during application shutdown routines."""
        self._executor.shutdown(wait=False)
