"""Errors that map onto CLI exit codes."""


class GauntletError(Exception):
    """Base error for user-facing failures."""

    exit_code = 2


class SpecError(GauntletError):
    """The OpenAPI document could not be loaded or understood."""

    exit_code = 2


class UsageError(GauntletError):
    """Invalid CLI arguments or configuration."""

    exit_code = 2


class TargetError(GauntletError):
    """The live API could not be reached."""

    exit_code = 3
