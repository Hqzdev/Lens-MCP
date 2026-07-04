class LensError(Exception):
    pass


class ConfigurationError(LensError):
    pass


class SecurityError(LensError):
    pass


class TableAccessError(SecurityError):
    pass


class QueryValidationError(SecurityError):
    pass


class DatabaseError(LensError):
    pass
