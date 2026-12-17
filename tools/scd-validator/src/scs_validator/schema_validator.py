"""Schema validation module for SCDs."""

import re
from pathlib import Path
from typing import Any, Dict

import jsonschema
from jsonschema import Draft202012Validator

from .parser import Parser
from .policy_kind import PolicyKindValidator
from .utils import ValidationError, ValidationResult, find_schema_file, get_tier_from_id


class SchemaValidator:
    """Validator for JSON Schema compliance."""

    def __init__(self, schema_dir: Path):
        """Initialize schema validator.

        Args:
            schema_dir: Root directory containing schema files
        """
        self.schema_dir = schema_dir
        self._schema_cache: Dict[str, Dict[str, Any]] = {}
        self.policy = PolicyKindValidator(schema_dir)

    def validate_scd(self, scd: Dict[str, Any], file_path: str | None = None) -> ValidationResult:
        """Validate an SCD against its tier-specific schema.

        Args:
            scd: SCD data as dictionary
            file_path: Optional file path for error messages

        Returns:
            ValidationResult with errors if validation fails
        """
        result = ValidationResult("schema")

        # Extract SCD ID and tier
        scd_id = scd.get("id")
        if not scd_id:
            result.add_error(
                ValidationError(
                    "Missing required field 'id'", file_path=file_path, code="SCD_ID_MISSING"
                )
            )
            return result

        # Get tier from ID
        tier = get_tier_from_id(scd_id)
        if not tier:
            result.add_error(
                ValidationError(
                    f"Invalid SCD ID format: '{scd_id}'. Expected format: scd:<tier>:<name>",
                    scd_id=scd_id,
                    file_path=file_path,
                    code="SCD_ID_INVALID",
                )
            )
            return result

        # Load schema for tier
        try:
            schema = self._load_schema(tier)
        except ValidationError as e:
            result.add_error(e)
            return result

        # Validate against schema
        try:
            validator = Draft202012Validator(schema)
            errors = list(validator.iter_errors(scd))

            if errors:
                for error in errors:
                    error_msg = self._format_schema_error(error)
                    result.add_error(
                        ValidationError(
                            error_msg, scd_id=scd_id, file_path=file_path, code="SCHEMA_SCD_INVALID"
                        )
                    )
        except Exception as e:
            result.add_error(
                ValidationError(
                    f"Schema validation failed: {e}",
                    scd_id=scd_id,
                    file_path=file_path,
                    code="SCHEMA_VALIDATION_FAILED",
                )
            )

        if result.passed:
            result.extend(self.policy.validate_scd(scd, file_path))

        if result.passed:
            result.details["tier"] = tier
            result.details["scd_id"] = scd_id

        return result

    def validate_bundle(
        self, bundle: Dict[str, Any], file_path: str | None = None
    ) -> ValidationResult:
        """Validate a bundle against the bundle schema.

        Args:
            bundle: Bundle data as dictionary
            file_path: Optional file path for error messages

        Returns:
            ValidationResult with errors if validation fails
        """
        result = ValidationResult("bundle_schema")

        # Load bundle schema
        try:
            schema = self._load_bundle_schema()
        except ValidationError as e:
            result.add_error(e)
            return result

        # Validate against schema
        try:
            validator = Draft202012Validator(schema)
            errors = list(validator.iter_errors(bundle))

            if errors:
                for error in errors:
                    error_msg = self._format_schema_error(error)
                    result.add_error(
                        ValidationError(
                            error_msg, file_path=file_path, code="SCHEMA_BUNDLE_INVALID"
                        )
                    )
        except Exception as e:
            result.add_error(
                ValidationError(
                    f"Bundle schema validation failed: {e}",
                    file_path=file_path,
                    code="SCHEMA_VALIDATION_FAILED",
                )
            )

        if result.passed:
            bundle_id = bundle.get("id", "unknown")
            result.details["bundle_id"] = bundle_id

        return result

    def validate_domain_manifest(
        self, manifest: Dict[str, Any], file_path: str | None = None
    ) -> ValidationResult:
        """Validate a domain manifest against the domain manifest schema.

        Args:
            manifest: Domain manifest data as dictionary
            file_path: Optional file path for error messages

        Returns:
            ValidationResult with errors if validation fails
        """
        result = ValidationResult("domain_manifest_schema")

        try:
            schema = self._load_domain_manifest_schema()
        except ValidationError as e:
            result.add_error(e)
            return result

        try:
            validator = Draft202012Validator(schema)
            errors = list(validator.iter_errors(manifest))

            if errors:
                for error in errors:
                    error_msg = self._format_schema_error(error)
                    result.add_error(
                        ValidationError(
                            error_msg, file_path=file_path, code="SCHEMA_DOMAIN_MANIFEST_INVALID"
                        )
                    )
        except Exception as e:
            result.add_error(
                ValidationError(
                    f"Domain manifest schema validation failed: {e}",
                    file_path=file_path,
                    code="SCHEMA_VALIDATION_FAILED",
                )
            )

        if result.passed:
            domain = manifest.get("domain", {})
            result.details["domain_id"] = domain.get("id", "unknown")

        return result

    def _load_domain_manifest_schema(self) -> Dict[str, Any]:
        """Load domain manifest schema (with caching).

        Returns:
            Domain manifest schema as dictionary

        Raises:
            ValidationError: If schema cannot be loaded
        """
        cache_key = "__domain_manifest__"
        if cache_key in self._schema_cache:
            return self._schema_cache[cache_key]

        try:
            from .utils import find_domain_manifest_schema

            schema_file = find_domain_manifest_schema(self.schema_dir)
            schema = Parser.load_schema(schema_file)
            self._schema_cache[cache_key] = schema
            return schema
        except FileNotFoundError as e:
            raise ValidationError(str(e), code="SCHEMA_NOT_FOUND")
        except Exception as e:
            raise ValidationError(
                f"Failed to load domain manifest schema: {e}", code="SCHEMA_LOAD_FAILED"
            )

    def validate_checkpoint_record(
        self, record: Dict[str, Any], file_path: str | None = None
    ) -> ValidationResult:
        """Validate a checkpoint record against the checkpoint record schema.

        Args:
            record: Checkpoint record data as dictionary
            file_path: Optional file path for error messages

        Returns:
            ValidationResult with errors if validation fails
        """
        result = ValidationResult("checkpoint_record_schema")

        try:
            schema = self._load_checkpoint_record_schema()
        except ValidationError as e:
            result.add_error(e)
            return result

        try:
            validator = Draft202012Validator(schema)
            errors = list(validator.iter_errors(record))

            if errors:
                for error in errors:
                    error_msg = self._format_schema_error(error)
                    result.add_error(
                        ValidationError(
                            error_msg, file_path=file_path, code="SCHEMA_CHECKPOINT_RECORD_INVALID"
                        )
                    )
        except Exception as e:
            result.add_error(
                ValidationError(
                    f"Checkpoint record schema validation failed: {e}",
                    file_path=file_path,
                    code="SCHEMA_VALIDATION_FAILED",
                )
            )

        if result.passed:
            checkpoint = record.get("checkpoint", {})
            result.details["bundle"] = checkpoint.get("bundle", "unknown")
            result.details["agent"] = checkpoint.get("agent", "unknown")
            result.details["intent"] = checkpoint.get("intent", "unknown")

        return result

    def _load_checkpoint_record_schema(self) -> Dict[str, Any]:
        """Load checkpoint record schema (with caching).

        Returns:
            Checkpoint record schema as dictionary

        Raises:
            ValidationError: If schema cannot be loaded
        """
        cache_key = "__checkpoint_record__"
        if cache_key in self._schema_cache:
            return self._schema_cache[cache_key]

        try:
            from .utils import find_checkpoint_record_schema

            schema_file = find_checkpoint_record_schema(self.schema_dir)
            schema = Parser.load_schema(schema_file)
            self._schema_cache[cache_key] = schema
            return schema
        except FileNotFoundError as e:
            raise ValidationError(str(e), code="SCHEMA_NOT_FOUND")
        except Exception as e:
            raise ValidationError(
                f"Failed to load checkpoint record schema: {e}", code="SCHEMA_LOAD_FAILED"
            )

    def _load_schema(self, tier: str) -> Dict[str, Any]:
        """Load schema for a specific tier (with caching).

        Args:
            tier: Tier name (meta, project, standards)

        Returns:
            Schema as dictionary

        Raises:
            ValidationError: If schema cannot be loaded
        """
        if tier in self._schema_cache:
            return self._schema_cache[tier]

        try:
            schema_file = find_schema_file(tier, self.schema_dir)
            schema = Parser.load_schema(schema_file)
            self._schema_cache[tier] = schema
            return schema
        except FileNotFoundError as e:
            raise ValidationError(str(e), code="SCHEMA_NOT_FOUND")
        except Exception as e:
            raise ValidationError(
                f"Failed to load schema for tier '{tier}': {e}", code="SCHEMA_LOAD_FAILED"
            )

    def _load_bundle_schema(self) -> Dict[str, Any]:
        """Load bundle schema (with caching).

        Returns:
            Bundle schema as dictionary

        Raises:
            ValidationError: If schema cannot be loaded
        """
        cache_key = "__bundle__"
        if cache_key in self._schema_cache:
            return self._schema_cache[cache_key]

        try:
            from .utils import find_bundle_schema

            schema_file = find_bundle_schema(self.schema_dir)
            schema = Parser.load_schema(schema_file)
            self._schema_cache[cache_key] = schema
            return schema
        except FileNotFoundError as e:
            raise ValidationError(str(e), code="SCHEMA_NOT_FOUND")
        except Exception as e:
            raise ValidationError(f"Failed to load bundle schema: {e}", code="SCHEMA_LOAD_FAILED")

    @staticmethod
    def _format_schema_error(error: jsonschema.ValidationError) -> str:
        """Format a JSON Schema validation error into a readable message.

        Args:
            error: JSON Schema validation error

        Returns:
            Formatted error message
        """
        # Get the path to the error location
        path = ".".join(str(p) for p in error.absolute_path) if error.absolute_path else "root"

        # Handle different error types
        if error.validator == "required":
            missing_field = error.message.split("'")[1] if "'" in error.message else "unknown"
            return f"Missing required field: '{missing_field}'"
        elif error.validator == "pattern":
            target = error.instance
            if (
                isinstance(target, str)
                and target.startswith("concept:")
                and re.fullmatch(r"relationships\.\d+\.target", path)
            ):
                # ISS-040: concept-to-concept links belong in the Domain Ontology
                return (
                    f"Field '{path}' is '{target}', but an SCD relationship targets an SCD "
                    "(scd:...) or a citation (std:...). Declare a link between concepts in the "
                    "domain manifest's ontology (concepts[].relationships), and the SCD's own "
                    "concept with its 'concept' field (domain-ontology.md §3.3)"
                )
            return f"Field '{path}' does not match required pattern: {error.message}"
        elif error.validator == "type":
            return f"Field '{path}' has incorrect type: {error.message}"
        elif error.validator == "const":
            return f"Field '{path}' must be: {error.message}"
        elif error.validator == "minLength":
            return f"Field '{path}' is too short: {error.message}"
        else:
            return f"Field '{path}': {error.message}"
