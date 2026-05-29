"""
Google Cloud Storage Service
─────────────────────────────
Handles uploading/downloading document files to/from GCS.
Falls back to local filesystem when GCS is not configured.

In production (GCP deployment):
  - Files are stored in GCS instead of /tmp
  - Enables stateless backend (Cloud Run instances share no local disk)
"""
import logging
from pathlib import Path
from app.core.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class StorageService:
    """
    Unified storage interface.
    Auto-selects GCS or local based on settings.gcs_bucket_name.
    """

    def __init__(self):
        self.use_gcs = bool(settings.gcs_bucket_name)
        self._client = None
        self._bucket = None
        if self.use_gcs:
            logger.info(f"Storage: GCS bucket '{settings.gcs_bucket_name}'")
        else:
            logger.info("Storage: local filesystem (set GCS_BUCKET_NAME for GCS)")

    # ── Public API ────────────────────────────────────────────────────────────

    async def upload(self, local_path: str, destination_blob: str) -> str:
        """
        Upload a local file to storage.
        Returns the storage URI (gs://... or local path).
        """
        if self.use_gcs:
            return await self._upload_gcs(local_path, destination_blob)
        # Local: file is already in place, just return the path
        return local_path

    async def download(self, storage_uri: str, local_path: str) -> str:
        """
        Download a file from storage to a local path.
        Returns the local path.
        """
        if self.use_gcs and storage_uri.startswith("gs://"):
            return await self._download_gcs(storage_uri, local_path)
        # Local: already there
        return storage_uri

    async def delete(self, storage_uri: str) -> bool:
        """Delete a file from storage. Returns True on success."""
        if self.use_gcs and storage_uri.startswith("gs://"):
            return await self._delete_gcs(storage_uri)
        import os
        try:
            os.remove(storage_uri)
            return True
        except FileNotFoundError:
            return False

    def get_blob_name(self, user_id: int, filename: str) -> str:
        """Deterministic blob path: users/{user_id}/documents/{filename}"""
        from app.utils.file_utils import safe_filename
        return f"users/{user_id}/documents/{safe_filename(filename)}"

    # ── GCS internals ────────────────────────────────────────────────────────

    def _get_bucket(self):
        if self._bucket is None:
            from google.cloud import storage
            self._client = storage.Client(project=settings.gcp_project_id)
            self._bucket = self._client.bucket(settings.gcs_bucket_name)
        return self._bucket

    async def _upload_gcs(self, local_path: str, blob_name: str) -> str:
        import asyncio
        bucket = self._get_bucket()
        blob = bucket.blob(blob_name)
        await asyncio.get_event_loop().run_in_executor(
            None, lambda: blob.upload_from_filename(local_path)
        )
        uri = f"gs://{settings.gcs_bucket_name}/{blob_name}"
        logger.info(f"Uploaded to GCS: {uri}")
        return uri

    async def _download_gcs(self, uri: str, local_path: str) -> str:
        import asyncio
        blob_name = uri.replace(f"gs://{settings.gcs_bucket_name}/", "")
        bucket = self._get_bucket()
        blob = bucket.blob(blob_name)
        Path(local_path).parent.mkdir(parents=True, exist_ok=True)
        await asyncio.get_event_loop().run_in_executor(
            None, lambda: blob.download_to_filename(local_path)
        )
        return local_path

    async def _delete_gcs(self, uri: str) -> bool:
        import asyncio
        blob_name = uri.replace(f"gs://{settings.gcs_bucket_name}/", "")
        bucket = self._get_bucket()
        blob = bucket.blob(blob_name)
        await asyncio.get_event_loop().run_in_executor(None, blob.delete)
        return True
