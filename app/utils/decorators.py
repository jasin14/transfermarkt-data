from functools import wraps
from typing import Any, Callable

from app.utils.data_saver import data_saver


def save_response_data(endpoint: str):
    """
    Decorator to automatically save API response data
    
    Args:
        endpoint: The endpoint name for organizing saved data
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            
            # Try to extract identifier from kwargs
            identifier = "unknown"
            for key in ["player_id", "club_id", "competition_id", "player_name", "club_name"]:
                if key in kwargs:
                    identifier = str(kwargs[key])
                    break
            
            # Save the response data
            if result:
                data_saver.save_response_data(
                    endpoint=endpoint,
                    identifier=identifier,
                    data=result
                )
                
                # Save request parameters
                request_info = {
                    "function": func.__name__,
                    "args": args,
                    "kwargs": kwargs
                }
                data_saver.save_request_info(
                    endpoint=endpoint,
                    identifier=identifier,
                    request_data=request_info
                )
            
            return result
        return wrapper
    return decorator
