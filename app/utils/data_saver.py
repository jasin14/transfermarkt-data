import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from app.settings import settings


class DataSaver:
    """Utility class to save API response data to files"""
    
    def __init__(self, base_path: str = "data"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(exist_ok=True)
    
    def save_response_data(
        self, 
        endpoint: str, 
        identifier: str, 
        data: Any, 
        file_format: str = "json"
    ) -> str:
        """
        Save API response data to a file
        
        Args:
            endpoint: API endpoint name (e.g., 'players/profile', 'clubs/search')
            identifier: Unique identifier for the data (e.g., player_id, club_name)
            data: The response data to save
            file_format: File format ('json' or 'txt')
        
        Returns:
            str: Path to the saved file
        """
        if not settings.DATA_SAVING_ENABLE:
            return ""
        
        # Create directory structure
        endpoint_dir = self.base_path / endpoint.replace("/", "_")
        endpoint_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{identifier}_{timestamp}.{file_format}"
        file_path = endpoint_dir / filename
        
        try:
            if file_format == "json":
                with open(file_path, "w", encoding="utf-8") as f:
                    if hasattr(data, "dict"):
                        # For Pydantic models
                        json.dump(data.dict(), f, indent=2, ensure_ascii=False, default=str)
                    else:
                        json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            else:
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(str(data))
            
            return str(file_path)
        except Exception as e:
            print(f"Error saving data to {file_path}: {e}")
            return ""
    
    def save_request_info(
        self, 
        endpoint: str, 
        identifier: str, 
        request_data: Dict[str, Any]
    ) -> str:
        """
        Save request information (parameters, timestamp, etc.)
        
        Args:
            endpoint: API endpoint name
            identifier: Unique identifier
            request_data: Request information dictionary
        
        Returns:
            str: Path to the saved file
        """
        if not settings.DATA_SAVING_ENABLE:
            return ""
        
        request_data["timestamp"] = datetime.now().isoformat()
        request_data["endpoint"] = endpoint
        
        return self.save_response_data(
            endpoint=f"{endpoint}/requests",
            identifier=identifier,
            data=request_data,
            file_format="json"
        )


# Global instance
data_saver = DataSaver()
