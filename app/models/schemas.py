from pydantic import BaseModel, Field, validator
import re
from typing import Optional

class ChatRequest(BaseModel):
    """
    Request model for chat endpoint
    """
    user_id: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Unique user identifier (e.g, session id or user email hash)"     
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="User chat message/query"
    )
    language: Optional[str] = Field(
        default="english",
        description="User's preferred language"
    )

    @validator('message')
    def validate_message(cls, v):
        """
        Validate and sanitize message
        - Remove leading/trailing whitespace
        - Ensure not empty after stripping
        - check for minimum meaningful length
        """
        if not v or not v.strip():
            raise ValueError('Message cannot be empty or only whitespaces')
        
        cleaned_message = v.strip()

        if len(cleaned_message) < 2:
            raise ValueError("Message is too short, please provide a meaningful query.")
        return cleaned_message
    
    @validator('user_id')
    def validate_user_id(cls, v):
        """
        validate user id format
        - Prevent SQL injection attempts
        - Ensure reasonable format
        - Remove dangerous characters
        """

        if not v or not v.strip():
            raise ValueError("User Id cannot be empty")

        cleaned_id = v.strip()

        dangerous_patterns = [
            r';\s*DROP',
            r';\s*DELETE',
            r';\s*INSERT',
            r';\s*UPDATE',
            r'--',
            r'/\*',
            r'\*/',
            r'xp_',
            r'sp_'
        ]

        for pattern in dangerous_patterns:
            if re.search(pattern, cleaned_id, re.IGNORECASE):
                raise ValueError('User Id contains invalid characters')

        if not re.match(r'^[a-zA-Z0-9_@.\-]+$', cleaned_id):
            raise ValueError('User id can only contain letter, numbers, @, ., _, and -')
        return cleaned_id
    
    class Config:
        json_schema_extra = {
            "example" : {
                "user_id": "user_12345",
                "message": "Show me 3 bedrooms villas in dubai under 2 milion aed",
                "language": "english"
            }
        }

class ChatResponse(BaseModel):
    """
    Response model for chat endpoint
    """
    response : str = Field(...,
                           description="AI generated response for user query"
                           )
    buttons : Optional[list] = Field(default=None,
                                     description='Quick action buttons'
                                     )
    class Config:
        json_schema_extra = {
            "example": {
                "response": "I found 3 properties of matching your criteria in Dubai...",
                "buttons": ["Show more", "Change budget", "Different location"]
            }
        }

class WelcomeResponse(BaseModel):
    """Response model for welcome endpoint"""
    message: str = Field(...,
                         description="Welcome message"
                         )
    language_options: list = Field(...,
                                  description="Available language options"
                                  )
    class Config:
        json_schema_extra = {
            "example": {
                "message": "Welcome please select your preferred language.",
                "language_options": ['English', 'Roman Urdu', 'العربية (Arabic)' ,'Français']
            }
        }

class LanguageSelection(BaseModel):
    """Request model for language selection"""
    user_id: str = Field(...,
                         min_length=1,
                         max_length=100
                        )
    language: str = Field(...,
                          description="Selected language"
                        )
    @validator('language')
    def validate_language(cls, v):
        """Validate language selection"""
        allowed = ['english', 'roman_urdu', 'arabic', 'french']
        if v.lower() not in allowed:
            raise ValueError(f"language must be one of: {' ,'.join(allowed)}")
        return v.lower()
    
class QuickFilterRequest(BaseModel):
    """Request model for quick filter buttons"""
    user_id: str = Field(...,
                         min_length=1,
                         max_length=100
                        )
    filter_type: str = Field(...,
                             description="Type of quick filter (e.g., 'studio', '1br', '2br')"
                            )
    language: Optional[str] = Field(default='english')