"""Hằng số thông điệp chuẩn hóa toàn hệ thống (100% English Constants)."""


class CommonMsg:
    SUCCESS = "Success"
    NOT_FOUND = "Resource not found"
    UNAUTHORIZED = "Unauthorized access"
    FORBIDDEN = "Forbidden access"
    BAD_REQUEST = "Bad request"
    INTERNAL_SERVER_ERROR = "Internal server error"


class AuthMsg:
    SIGN_IN_SUCCESS = "Sign in successful"
    SIGN_OUT_SUCCESS = "Sign out successful"
    INVALID_CREDENTIALS = "Email/username or password incorrect"
    ACCOUNT_BANNED = "Account has been banned"
    ACCOUNT_LOCKED = "Account is temporarily locked"
    TOKEN_EXPIRED = "Token has expired"
    TOKEN_INVALID = "Invalid token"
    REFRESH_TOKEN_SUCCESS = "Token refreshed successfully"
    USER_NOT_FOUND = "User does not exist"
    NOT_AUTHENTICATED = "Not authenticated"


class RoleMsg:
    ROLE_NOT_FOUND = "Role not found"
    ROLE_NAME_EXISTS = "Role name already exists"
    ROLE_NAME_REQUIRED = "Role name cannot be empty"
    SYSTEM_ROLE_PROTECTED = "System core role cannot be modified or deleted"
    CANNOT_DELETE_ROLE_WITH_USERS = "Cannot delete role assigned to active users"
    INVALID_PERMISSION_IDS = "One or more permission IDs do not exist"
    ROLE_CREATED = "Role created successfully"
    ROLE_UPDATED = "Role updated successfully"
    ROLE_DELETED = "Role deleted successfully"
    ROLE_PERMISSIONS_UPDATED = "Role permissions updated successfully"


class TermMsg:
    TERM_NOT_FOUND = "Term not found"
    ACTIVE_TERM_NOT_FOUND = "No active term found"
    TERM_TITLE_EXISTS = (
        "A term with this title already exists. Please edit the existing term instead."
    )
    TERM_TITLE_REQUIRED = "Term title cannot be empty"
    TERM_CONTENT_REQUIRED = "Term content cannot be empty"
    ACTIVE_TERM_PROTECTED = "Active term cannot be deleted"
    ACTIVE_TERM_REQUIRED_FOR_DELETE = (
        "At least one active term must exist in the system before deleting a term"
    )
    CANNOT_DEACTIVATE_ACTIVE_TERM = (
        "Active term cannot be deactivated. Please activate another term instead."
    )
    TERM_ALREADY_ACTIVE = "Term is already active"
    TERM_CREATED = "Term created successfully"
    TERM_UPDATED = "Term updated successfully"
    TERM_ACTIVATED = "Term activated successfully"
    TERM_DELETED = "Term deleted successfully"
