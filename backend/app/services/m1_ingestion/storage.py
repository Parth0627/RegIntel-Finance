import hashlib
import os
from abc import ABC, abstractmethod
from pathlib import Path

import aiofiles
import aiofiles.os

from app.core.config import get_settings
from app.core.errors import AppError


class StorageError(AppError):
    def __init__(
        self, message: str, code: str = "STORAGE_ERROR", details: dict | None = None
    ) -> None:
        super().__init__(message=message, code=code, status_code=500, details=details)


class StorageService(ABC):
    """Abstract interface for immutable document binary storage."""

    @abstractmethod
    async def store(self, content: bytes, sha256_hash: str) -> str:
        """Stores document bytes content-addressed by sha256 and returns a storage_ref."""
        pass

    @abstractmethod
    async def get(self, storage_ref: str) -> bytes:
        """Retrieves document bytes from storage by storage_ref."""
        pass

    @abstractmethod
    async def exists(self, storage_ref: str) -> bool:
        """Checks if a storage_ref exists in the storage backend."""
        pass


class LocalFileSystemStorage(StorageService):
    """Local filesystem implementation of immutable content-addressed PDF storage."""

    def __init__(self, base_path: str | None = None) -> None:
        self.base_dir = Path(base_path or get_settings().STORAGE_PATH).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _get_relative_path(self, sha256_hash: str) -> Path:
        # Fan out directories by first 4 characters of hash: ab/cd/abcdef123...pdf
        return Path(sha256_hash[:2]) / sha256_hash[2:4] / f"{sha256_hash}.pdf"

    def _resolve_full_path(self, storage_ref: str) -> Path:
        resolved = (self.base_dir / storage_ref).resolve()
        # Path traversal guard
        if not str(resolved).startswith(str(self.base_dir)):
            raise StorageError(
                "Invalid storage reference path traversal attempt",
                code="PATH_TRAVERSAL_DETECTED",
            )
        return resolved

    def get_file_path(self, storage_ref: str) -> Path:
        """Resolves storage_ref to an absolute filesystem Path."""
        return self._resolve_full_path(storage_ref)

    async def store(self, content: bytes, sha256_hash: str) -> str:
        # 1. Verify hash integrity before writing
        computed_hash = hashlib.sha256(content).hexdigest()
        if computed_hash.lower() != sha256_hash.lower():
            raise StorageError(
                "Provided sha256 hash does not match computed bytes hash",
                code="HASH_MISMATCH",
                details={"provided": sha256_hash, "computed": computed_hash},
            )

        rel_path = self._get_relative_path(computed_hash)
        full_path = self.base_dir / rel_path
        storage_ref = str(rel_path).replace("\\", "/")

        # 2. Idempotency: if file already exists, verify and return storage_ref
        if full_path.exists():
            return storage_ref

        # 3. Atomic write using temporary file
        full_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = full_path.parent / f".tmp_{computed_hash}_{os.getpid()}"
        try:
            async with aiofiles.open(tmp_path, "wb") as f:
                await f.write(content)
            # Atomic rename into permanent content-addressed location
            await aiofiles.os.rename(tmp_path, full_path)
        except Exception as e:
            if tmp_path.exists():
                await aiofiles.os.remove(tmp_path)
            raise StorageError(
                f"Failed to write blob to disk: {e}", code="STORAGE_WRITE_FAILED"
            ) from e

        return storage_ref

    async def get(self, storage_ref: str) -> bytes:
        full_path = self._resolve_full_path(storage_ref)
        if not full_path.exists():
            raise StorageError(f"Storage reference not found: {storage_ref}", code="BLOB_NOT_FOUND")

        async with aiofiles.open(full_path, "rb") as f:
            return await f.read()

    async def exists(self, storage_ref: str) -> bool:
        try:
            full_path = self._resolve_full_path(storage_ref)
            return full_path.exists()
        except StorageError:
            return False


_storage_service: StorageService | None = None


def get_storage_service() -> StorageService:
    """Returns singleton instance of StorageService."""
    global _storage_service
    if _storage_service is None:
        _storage_service = LocalFileSystemStorage()
    return _storage_service
