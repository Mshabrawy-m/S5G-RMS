"""Domain exceptions for S5G-RMS."""


class S5GRMSError(Exception):
    """Base error for the S5G-RMS domain."""


class ValidationError(S5GRMSError):
    """Raised when configuration or scenario data is invalid."""

    def __init__(self, errors):
        if isinstance(errors, str):
            errors = [errors]
        self.errors = list(errors)
        message = "Validation failed:\n- " + "\n- ".join(self.errors)
        super().__init__(message)


class SimulationError(S5GRMSError):
    """Raised when a simulation step cannot be executed."""


class ConfigurationError(S5GRMSError):
    """Raised when application configuration is invalid."""
