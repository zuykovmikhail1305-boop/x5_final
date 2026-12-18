class DomainError(Exception):
    def __init__(self, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.code = code
        self.details = (
            []
            if field is None
            else [{"field": field, "issue": "business_rule", "message": message}]
        )


def unauthorized():
    return DomainError("UNAUTHORIZED", "Неверные учётные данные или токен")


def require_admin(is_admin: bool):
    if not is_admin:
        raise DomainError("FORBIDDEN", "Операция доступна только администратору")
