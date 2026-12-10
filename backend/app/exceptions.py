from typing import Any, Dict, Optional
from fastapi import Request, status
from fastapi.responses import JSONResponse

class NIDSException(Exception):

    def __init__(self, message: str, code: str='NIDS_ERROR', status_code: int=status.HTTP_500_INTERNAL_SERVER_ERROR, details: Optional[Dict[str, Any]]=None):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)

class ResourceLimitExceededException(NIDSException):

    def __init__(self, message: str, details: Optional[Dict[str, Any]]=None):
        super().__init__(message=message, code='RESOURCE_LIMIT_EXCEEDED', status_code=status.HTTP_507_INSUFFICIENT_STORAGE, details=details)

class StorageQuotaException(NIDSException):

    def __init__(self, message: str, details: Optional[Dict[str, Any]]=None):
        super().__init__(message=message, code='STORAGE_QUOTA_EXCEEDED', status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, details=details)

class EntityNotFoundException(NIDSException):

    def __init__(self, entity_name: str, entity_id: Any):
        super().__init__(message=f"{entity_name} with identifier '{entity_id}' was not found.", code='ENTITY_NOT_FOUND', status_code=status.HTTP_404_NOT_FOUND, details={'entity': entity_name, 'id': str(entity_id)})

class ModelExecutionException(NIDSException):

    def __init__(self, message: str, details: Optional[Dict[str, Any]]=None):
        super().__init__(message=message, code='MODEL_EXECUTION_ERROR', status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, details=details)

async def nids_exception_handler(request: Request, exc: NIDSException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={'success': False, 'error': {'code': exc.code, 'message': exc.message, 'details': exc.details}})

async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={'success': False, 'error': {'code': 'INTERNAL_SERVER_ERROR', 'message': str(exc), 'details': {'path': str(request.url.path)}}})
