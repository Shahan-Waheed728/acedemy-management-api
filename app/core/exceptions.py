class AppError(Exception):
    status_code: int = 400

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)
        
class BadRequestError(AppError):
    status_code = 400

class UnauthorizedError(AppError):
    status_code = 401

class NotFoundError(AppError):
    status_code = 404

class ConflictError(AppError):
    status_code = 409


