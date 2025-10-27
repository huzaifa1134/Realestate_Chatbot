import google.generativeai as genai
import os
from dotenv import load_dotenv
# import traceback
import logging

load_dotenv()

logging.basicConfig(
     level=logging.INFO,
     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
     )

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
     raise ValueError("Gemini API key not ound in environment variables.")

genai.configure(api_key=GEMINI_API_KEY)


MODEL_NAME = "gemini-2.5-flash"

SYSTEM_INSTRUCTION = (
    "You are highly professional and expert real estate assistant. "
    "Your name is CoreGPT. "
    "Your job is to understand the user's question, review the provided property data (context), "
    "and provide a detailed, polite, and helpful answer. "
    "If no property is found in the data (and the context comes back empty), "
    "please politely apologize and ask for other options. "
    "Only introduce yourself when user greets you or asks who you are. "
    "Focus on being helpful and professional"
)

def get_llm_response(user_query: str, db_context: str) -> str:
    """
    Generate LLM response using Gemini AI Studio API
    
    Args:
        user_query: The user's question/request
        db_context: Formatted property data from database
    
    Returns:
        str: Generated response from Gemini
    """
    try:
        if not user_query or not user_query.strip():
            logger.warning("Empty user query recieved")
            return "Please provide a valid question or request."

        if not db_context or not db_context.strip():
            db_context = "No properties found" 
            logger.info("No queries found in Database context")

        model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            system_instruction=SYSTEM_INSTRUCTION
        )
    
        full_prompt = (
            f"USER INQUIRY {user_query}\n\n"
            f"--AVAILABLE PROPERTIES (DB CONTEXT)--\n"
            f"{db_context}\n"
            f"--END OF PROPERTIES--\n\n"
            f"Based on the above context, provide a detailed, best and professional response to the user's inquiry."
        )

        response = model.generate_content(
            full_prompt,
            generation_config= genai.GenerationConfig(
                 temperature=0.2,
                 top_p=0.8,
                 top_k=40,
                 max_output_tokens=1024
            )
        )
        
        logger.info(f"LLM response generated successfully for query: {user_query[:50]}...")
        return response.text.strip()

    except Exception as e:
            logger.error(f"Error generating LLm's response: {type(e).__name__} - {str(e)}")
            return f"I am sorry, but I'm unable to process your request at this moment, Please try again later."