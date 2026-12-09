"""Error type rendered as {"error": {"code", "message"}} (spec section 8)."""


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message

    def to_dict(self) -> dict:
        return {"error": {"code": self.code, "message": self.message}}


def not_found() -> AppError:
    return AppError(404, "NOT_FOUND", "Không tìm thấy")
