import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


SUPPORTED_OPERATIONS = frozenset(
    {"inspect", "verify", "rename", "convert", "pack", "validateKeys"}
)
FILE_OPERATIONS = SUPPORTED_OPERATIONS - {"validateKeys"}
SUPPORTED_EXTENSIONS = frozenset({".nsp", ".xci", ".nsz", ".xcz", ".nsx"})
DESTINATION_FORMATS = frozenset({"nsp", "xci"})


class RequestError(ValueError):
    """A request that cannot be safely dispatched."""


def _absolute_path(raw_path: Any, field: str) -> Path:
    if not isinstance(raw_path, str) or not raw_path or "\0" in raw_path:
        raise RequestError("%s must be a non-empty absolute path" % field)
    path = Path(raw_path)
    if not path.is_absolute():
        raise RequestError("%s must be an absolute path" % field)
    return path


def _optional_absolute_path(data: Dict[str, Any], field: str) -> Optional[Path]:
    raw_path = data.get(field)
    if raw_path is None:
        return None
    return _absolute_path(raw_path, field)


@dataclass(frozen=True)
class JobRequest:
    id: str
    operation: str
    inputs: Tuple[Path, ...] = ()
    destination_format: Optional[str] = None
    key_path: Optional[Path] = None
    output_directory: Optional[Path] = None

    @classmethod
    def from_json(cls, text: str) -> "JobRequest":
        try:
            data = json.loads(text)
        except (TypeError, json.JSONDecodeError) as error:
            raise RequestError("request must be valid JSON") from error
        if not isinstance(data, dict):
            raise RequestError("request must be a JSON object")

        job_id = data.get("id")
        if not isinstance(job_id, str) or not job_id.strip():
            raise RequestError("id must be a non-empty string")

        operation = data.get("operation")
        if not isinstance(operation, str) or operation not in SUPPORTED_OPERATIONS:
            raise RequestError("unsupported operation")

        raw_inputs = data.get("inputs", [])
        if not isinstance(raw_inputs, list) or not all(
            isinstance(item, str) and item for item in raw_inputs
        ):
            raise RequestError("inputs must be a list of paths")
        inputs = tuple(_absolute_path(item, "input") for item in raw_inputs)
        if operation in FILE_OPERATIONS and not inputs:
            raise RequestError("file operation requires at least one input")
        if operation == "validateKeys" and inputs:
            raise RequestError("validateKeys does not accept file inputs")
        for path in inputs:
            if path.name.startswith("._"):
                raise RequestError("macOS metadata files are not valid game inputs")
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                raise RequestError("unsupported input extension")

        destination_format = data.get("destinationFormat")
        if destination_format is not None:
            if not isinstance(destination_format, str):
                raise RequestError("destinationFormat must be nsp or xci")
            destination_format = destination_format.lower()
            if destination_format not in DESTINATION_FORMATS:
                raise RequestError("destinationFormat must be nsp or xci")
        if operation in {"convert", "pack"} and destination_format is None:
            raise RequestError("operation requires a destinationFormat")

        key_path = _optional_absolute_path(data, "keyPath")
        if operation == "validateKeys" and key_path is None:
            raise RequestError("validateKeys requires a keyPath")

        output_directory = _optional_absolute_path(data, "outputDirectory")

        return cls(
            id=job_id,
            operation=operation,
            inputs=inputs,
            destination_format=destination_format,
            key_path=key_path,
            output_directory=output_directory,
        )


@dataclass(frozen=True)
class KeyValidation:
    syntax_valid: bool
    key_names: Tuple[str, ...]
    errors: Tuple[str, ...]
    missing_keys: Tuple[str, ...] = ()

    def to_payload(self) -> Dict[str, Any]:
        return {
            "syntaxValid": self.syntax_valid,
            "keyNames": list(self.key_names),
            "errors": list(self.errors),
            "missingKeys": list(self.missing_keys),
        }
