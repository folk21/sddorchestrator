"""Shared schema-v1 ZIP and registry grammar owned by mo_handoff."""

import re

# Safe external ZIP basename, without directory components.
PATCH_BASENAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.zip\Z")

# Safe repository basename used as the sole ZIP root.
REPOSITORY_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")

# Required prefix for planned and actual feature branches.
FEATURE_BRANCH_PREFIX = "feature/"

# Feature branch syntax; traversal components are checked separately.
FEATURE_BRANCH_PATTERN = re.compile(
    rf"{re.escape(FEATURE_BRANCH_PREFIX)}[A-Za-z0-9][A-Za-z0-9._/-]*\Z"
)

# Exact 40-character lowercase Git commit identifier required by schema v1.
BASE_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}\Z")

# Lowercase hexadecimal SHA-256 digest (64 characters).
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}\Z")

# Reserved apatch runtime directory; not candidate source.
APATCH_DIRECTORY = ".apatch"
PARAMS_FILENAME = "params.json"  # Required schema-v1 metadata.
REGISTRY_FILENAME = "created_patches.txt"  # Ordered archive creation history.
APPLIED_FILENAME = "applied_patches.txt"  # Applied predecessor journal.

# Maximum serialized params.json size in bytes, independent of source limits.
MAX_METADATA_BYTES = 65536

# One required params member and at most one optional creation registry.
MAX_RESERVED_MEMBERS = 2

# ZIP creator system identifier for Unix permissions.
ZIP_UNIX_SYSTEM = 3

# ZIP external attributes store Unix mode in the upper sixteen bits.
ZIP_UNIX_MODE_SHIFT = 16

# POSIX file type mask for those stored mode bits.
ZIP_FILE_TYPE_MASK = 0o170000

# ZIP member permissions for ordinary regular source files.
SOURCE_FILE_MODE = 0o644

# ZIP member permissions preserving executable source files.
EXECUTABLE_FILE_MODE = 0o755

# Owner-only permissions for reserved metadata members.
METADATA_FILE_MODE = 0o600

# The schema-v1 producer and verifier must agree on the wire version.
METADATA_SCHEMA_VERSION = 1

# Exact schema-v1 JSON keys; their spelling is part of the apatch contract.
SCHEMA_VERSION_KEY = "schema_version"  # Wire schema discriminator.
REPOSITORY_KEY = "repository"  # Expected repository root name.
FEATURE_BRANCH_KEY = "feature_branch"  # Planned destination branch.
PATCH_FILE_KEY = "patch_file"  # Exact external ZIP basename.
COMMIT_MESSAGE_KEY = "commit_message"  # Full subject and body.
BASE_COMMIT_KEY = "base_commit"  # Verified source commit.
DELETE_PATHS_KEY = "delete_paths"  # Tracked removals absent from ZIP.
PATCH_SHA256_KEY = "patch_sha256"  # Forbidden self-referential archive digest.
