from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from app.services import db_service, llm_service, conversation_manager
from app.models.schemas import (ChatRequest, ChatResponse, WelcomeResponse,
                                LanguageSelection, QuickFilterRequest)
import logging
from slowapi import Limiter
from slowapi.util import get_remote_address

logging.basicConfig(
  level = logging.INFO,
  format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

limiter = Limiter(key_func= get_remote_address)

router = APIRouter()

@router.get("/welcome", response_model=WelcomeResponse)
async def get_welcome_message():
    """
    Welcome endpoint: called when user first opens chatbot
    Returns Welcome message and language options
    """
    return WelcomeResponse(
        message = "Welcome to our Real Estate Assistant! Please select your prefered language to continue",
        language_options=[
            'English',
            'Roman Urdu',
            'Arabic',
            'French'
        ]
    )

@router.post("/select-language")
@limiter.limit("10/minute")
async def select_language(request: Request, selection: LanguageSelection):
    """
    Language selection endpoint
    Saves user language preference and returns greetings with property type buttons
    """
    try:
        user_id = selection.user_id
        language = selection.language

        logger.info(f"User {user_id} selected language: {language}")

        conversation_manager.save_message(
            user_id=user_id,
            message=f"Language selected: {language}",
            message_type="user",
            language=language
        )

        greetings = {
            "english": "Hello Iam CoreGpt, your real estate assistant, What are you looking for?",
            "roman_urdu": "Hello, Main CoreGPT hoon, aap ka real estate assistant. Main aap ki kiya madad kr skta hn?",
            "arabic": "مرحباً! أنا CoreGPT، مساعدك العقاري. ماذا تبحث عنه؟",
            "french": "Bonjour! Je suis CoreGPT, votre assistant immobilier. Que recherchez-vous?"  
        }

        greeting = greetings.get(language, greetings["english"])

        button_sets = {
            "english": ["Studio without Pool", "Studio with Pool", "1BR without Pool", "1BR with Pool", "2BR without Pool"],
            "roman_urdu": ["Studio bina Pool", "Studio with Pool", "1BR bina Pool", "1BR with Pool", "2BR bina Pool"],
            "arabic": ["استوديو بدون مسبح", "استوديو مع مسبح", "غرفة واحدة بدون مسبح", "غرفة واحدة مع مسبح", "غرفتان بدون مسبح"],
            "french": ["Studio sans Piscine", "Studio avec Piscine", "1 Chambre sans Piscine", "1 Chambre avec Piscine", "2 Chambres sans Piscine"]
        
        }

        buttons = button_sets.get(language, button_sets["english"])

        conversation_manager.save_message(
            user_id=user_id,
            message=greeting,
            message_type="bot",
            language=language
        )

        return ChatResponse(response=greeting, buttons=buttons)
    except Exception as e:
        logger.error(f"Error in language selection {str(e)}")
        raise HTTPException(status_code=500, detail="Error processing language selection")
    
@router.post("/quick-filter")
@limiter.limit("30/minute")
async def quick_filter(request: Request, filter_request: QuickFilterRequest):
    """
    Quick filter button endpoint
    Handles property type button clicks
    """
    try:
        user_id = filter_request.user_id
        filter_type = filter_request.filter_type
        language = filter_request.language

        logger.info(f"User {user_id} clicked filter: {filter_type}")

        filter_mapping = {
            "studio without pool": {"property_type": "Studio", "beds": 0},
            "studio with pool": {"property_type": "Studio", "beds": 0},
             "1br without pool": {"beds": 1},
            "1br with pool": {"beds": 1},
            "2br without pool": {"beds": 2},
            "2br with pool": {"beds": 2}
        }

        search_params = filter_mapping.get(filter_type.lower(), {})

        db_context = db_service.search_properties_for_gemini(
            property_type=search_params.get("property_type"),
            beds=search_params.get("beds"),
            limit=10
        )
        
        # Get conversation history
        history = conversation_manager.get_conversation_history(user_id, limit=5)
        formatted_history = conversation_manager.format_history_for_llm(history)
        
        # Save user's filter selection
        conversation_manager.save_message(
            user_id=user_id,
            message=f"Selected filter: {filter_type}",
            message_type="user",
            language=language
        )
        
        # Generate LLM response
        llm_result = llm_service.get_llm_response(
            user_query=f"Show me {filter_type}",
            db_context=db_context,
            conversation_history=formatted_history,
            language=language
        )
        
        # Save bot response
        conversation_manager.save_message(
            user_id=user_id,
            message=llm_result["response"],
            message_type="bot",
            language=language
        )
        
        return ChatResponse(
            response=llm_result["response"],
            buttons=llm_result.get("buttons")
        )
        
    except Exception as e:
        logger.error(f"❌ Error in quick filter: {str(e)}")
        raise HTTPException(status_code=500, detail="Error processing filter")



@router.post("/chat", response_model=ChatResponse)
@limiter.limit("30/minute")
async def get_chatbot_response(request: Request, chat_request: ChatRequest):
    """
    Main chat endpoint with conversation memory and multi-language support

    Args:
        request:Fast API request object (for rate limiting)
        chat_request: user's chat essage with user id  
    Returns:
        ChatResponse: AI-generated response with optional buttons
    """
    try:
        user_query = chat_request.message
        user_id = chat_request.user_id
        language = chat_request.language

        logger.info(f"📨 Received query from user '{user_id}': '{user_query[:100]}...' (Language: {language})")

        history = conversation_manager.get_conversation_history(user_id, limit=10)
        formatted_history = conversation_manager.format_history_for_llm(history)
        
        # Save user message
        conversation_manager.save_message(
            user_id=user_id,
            message=user_query,
            message_type="user",
            language=language
        )
        
        # Detect intent
        intent = llm_service.detect_intent(user_query)
        logger.info(f"🎯 Intent detected: {intent}")
        
        # For greetings or chitchat, don't search database
        if intent in ['greeting', 'chitchat']:
            db_context = ""
        else:
            # Extract search parameters from query
            query_params = db_service.extract_query_params(user_query)
            logger.info(f"🔍 Searching with params: {query_params}")
            
            # Search database
            db_context = db_service.search_properties_for_gemini(
                city=query_params.get("city"),
                beds=query_params.get("beds"),
                property_type=query_params.get("property_type"),
                min_price=query_params.get("min_price"),
                max_price=query_params.get("max_price"),
                limit=10
            )
        
        # Generate LLM response with context and memory
        llm_result = llm_service.get_llm_response(
            user_query=user_query,
            db_context=db_context,
            conversation_history=formatted_history,
            language=language
        )
        
        # Save bot response
        conversation_manager.save_message(
            user_id=user_id,
            message=llm_result["response"],
            message_type="bot",
            language=language
        )
        
        logger.info(f"✅ Response generated successfully for user '{user_id}'")
        
        return ChatResponse(
            response=llm_result["response"],
            buttons=llm_result.get("buttons")
        )
    
    except ValueError as ve:
        logger.error(f"❌ Validation error: {str(ve)}")
        raise HTTPException(status_code=400, detail=f"Invalid input: {str(ve)}")
    
    except Exception as e:
        logger.error(f"❌ Unexpected error in chat endpoint: {type(e).__name__} - {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="An error occurred processing your request. Please try again later."
        )


@router.delete("/clear-history/{user_id}")
async def clear_user_history(user_id: str):
    """
    Clear conversation history for a specific user
    Useful for testing or user privacy requests
    """
    try:
        conn = conversation_manager.get_db_connection()
        if not conn:
            raise HTTPException(status_code=500, detail="Database connection failed")
        
        cursor = conn.cursor()
        cursor.execute("DELETE FROM conversation_history WHERE user_id = %s", (user_id,))
        deleted_count = cursor.rowcount
        conn.commit()
        cursor.close()
        conn.close()
        
        logger.info(f"🗑️ Cleared {deleted_count} messages for user {user_id}")
        
        return {"message": f"Cleared {deleted_count} messages", "user_id": user_id}
        
    except Exception as e:
        logger.error(f"❌ Error clearing history: {str(e)}")
        raise HTTPException(status_code=500, detail="Error clearing history")
