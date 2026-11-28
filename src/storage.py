"""Thread-safe atomic JSON file persistence for CanteenFlow."""

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Callable, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from src.models import StorageError

ModelT = TypeVar("ModelT", bound=BaseModel)
ResultT = TypeVar("ResultT")


class JsonCollectionStore(Generic[ModelT]):
    """Manages a JSON-backed collection with in-process locking and atomic replacement.

    Note: In-process RLock and os.replace protect single-process concurrency only.
    They do not provide database-grade transactions, guaranteed crash durability,
    or multi-process concurrency safety across multiple worker processes.
    """

    _locks: dict[Path, threading.RLock] = {}
    _locks_guard = threading.Lock()

    def __init__(
        self,
        file_path: Path,
        root_key: str,
        item_model: type[ModelT],
        id_field: str,
    ) -> None:
        self.file_path = file_path.resolve()
        self.root_key = root_key
        self.item_model = item_model
        self.id_field = id_field

    @classmethod
    def _get_lock(cls, resolved_path: Path) -> threading.RLock:
        with cls._locks_guard:
            lock = cls._locks.get(resolved_path)
            if lock is None:
                lock = threading.RLock()
                cls._locks[resolved_path] = lock
            return lock

    def _atomic_write_payload(self, payload: dict[str, list[dict]]) -> None:
        """Write JSON payload via a same-directory temp file, fsync, and os.replace."""
        tmp_path: Path | None = None
        try:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.file_path.parent,
                prefix=f".{self.file_path.stem}_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                json.dump(payload, tmp_file, indent=2)
                tmp_file.write("\n")
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, self.file_path)
            tmp_path = None
        except OSError as exc:
            raise StorageError("Failed to persist data to storage.") from exc
        finally:
            if tmp_path is not None and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def ensure_initialized(self) -> None:
        """Initialize the JSON file only if it does not already exist."""
        lock = self._get_lock(self.file_path)
        with lock:
            if not self.file_path.exists():
                self._atomic_write_payload({self.root_key: []})

    def read_all(self) -> list[ModelT]:
        """Read, parse, and validate all records from the JSON file."""
        lock = self._get_lock(self.file_path)
        with lock:
            self.ensure_initialized()
            try:
                raw_text = self.file_path.read_text(encoding="utf-8")
                data = json.loads(raw_text)
            except (OSError, json.JSONDecodeError) as exc:
                raise StorageError("Unable to read or parse storage file.") from exc

            if not isinstance(data, dict) or not isinstance(data.get(self.root_key), list):
                raise StorageError("Storage file has an invalid top-level structure.")

            records: list[ModelT] = []
            seen_ids: set[str] = set()
            for entry in data[self.root_key]:
                try:
                    record = self.item_model.model_validate(entry)
                except ValidationError as exc:
                    raise StorageError("Storage file contains an invalid record.") from exc

                record_id = getattr(record, self.id_field)
                if record_id in seen_ids:
                    raise StorageError("Storage file contains duplicate record IDs.")
                seen_ids.add(record_id)
                records.append(record)

            return records

    def write_all(self, records: list[ModelT]) -> None:
        """Serialize and atomically persist all records."""
        lock = self._get_lock(self.file_path)
        with lock:
            payload = {
                self.root_key: [record.model_dump(mode="json") for record in records]
            }
            self._atomic_write_payload(payload)

    def update_atomic(
        self,
        mutator: Callable[[list[ModelT]], tuple[list[ModelT], ResultT]],
    ) -> ResultT:
        """Protect a full read-modify-write cycle under the file's in-process lock."""
        lock = self._get_lock(self.file_path)
        with lock:
            current_records = self.read_all()
            updated_records, result = mutator(current_records)
            self.write_all(updated_records)
            return result
