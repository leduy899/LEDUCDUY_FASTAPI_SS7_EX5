from fastapi import FastAPI, status, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from datetime import datetime
from typing import Any, Optional

app = FastAPI(title="Order Management API - Unified Envelope Architecture")

orders_db = [
    {"id": 1, "code": "SP001", "status": "PENDING"},
    {"id": 2, "code": "SP002", "status": "DELIVERED"}
]
def create_unified_response(
    status_code: int,
    message: str,
    data: Optional[Any] = None,
    error: Optional[str] = None,
    path: str = ""
) -> JSONResponse:
    """Hàm bổ trợ đảm bảo mọi phản hồi (Thành công/Thất bại) luôn có đúng 6 trường."""
    envelope = {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": datetime.now().isoformat(),
        "path": path
    }
    return JSONResponse(status_code=status_code, content=envelope)

@app.exception_handler(RequestValidationError)
def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    error_messages = []
    for err in errors:
        loc = " -> ".join(str(x) for x in err.get("loc", []))
        msg = err.get("msg", "Dữ liệu không hợp lệ")
        error_messages.append(f"[{loc}]: {msg}")
    
    combined_message = "; ".join(error_messages)
    
    return create_unified_response(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Dữ liệu yêu cầu không hợp lệ (Validation Error)",
        error=combined_message,
        path=request.url.path
    )

@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):

    error_phrase = "Bad Request"
    if exc.status_code == 404:
        error_phrase = "Not Found"
    elif exc.status_code == 401:
        error_phrase = "Unauthorized"
    elif exc.status_code == 403:
        error_phrase = "Forbidden"

    return create_unified_response(
        status_code=exc.status_code,
        message=exc.detail,
        error=error_phrase,
        path=request.url.path
    )


@app.exception_handler(Exception)
def global_runtime_exception_handler(request: Request, exc: Exception):

    return create_unified_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Đã xảy ra lỗi hệ thống nghiêm trọng. Vui lòng thử lại sau.",
        error=str(exc.__class__.__name__), 
        path=request.url.path
    )


@app.delete("/orders/{order_id}")
async def delete_order(order_id: int, request: Request):
    """
    API Hủy đơn hàng (Soft Delete - Cập nhật trạng thái thành CANCELLED)
    """
    target_order = None
    for order in orders_db:
        if order["id"] == order_id:
            target_order = order
            break

    # Trường hợp 1: Đơn hàng không tồn tại -> Lỗi 404 Not Found
    if not target_order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Đơn hàng không tồn tại trên hệ thống."
        )

    # Trường hợp 2: Đơn hàng đã giao thành công (DELIVERED) -> Lỗi 400 Bad Request
    if target_order["status"] == "DELIVERED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể hủy đơn hàng này vì đơn đã được giao thành công."
        )
        
    if target_order["status"] == "CANCELLED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Đơn hàng này đã được hủy trước đó."
        )

    target_order["status"] = "CANCELLED"
    
    return create_unified_response(
        status_code=status.HTTP_200_OK,
        message="Hủy đơn hàng thành công.",
        data={
            "id": target_order["id"],
            "code": target_order["code"],
            "status": target_order["status"]
        },
        path=request.url.path
    )
