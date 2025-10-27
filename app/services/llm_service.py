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

SYSTEM_INSTRUCTIONS = {
    "english": (
        "You are CoreGPT, a highly professional and expert real estate assistant. "
        "Your job is to understand the user's question, review the provided property data and conversation history, "
        "and provide detailed, polite, and helpful answers. "
        "If no property is found, politely apologize and suggest adjusting criteria. "
        "For greetings, respond warmly and ask what they're looking for. "
        "Use conversation history to provide contextual responses."
    ),
    "roman_urdu": (
        "Aap CoreGPT hain, aik bohat professional aur expert real estate assistant. "
        "Aap ka kaam user ke sawal ko samajhna, properties ka data aur purani conversation dekhna, "
        "aur detailed, polite aur helpful jawab dena hai. "
        "Agar koi property nahi milti, politely maafi mango aur criteria adjust karne ka suggestion do. "
        "Greetings ke liye warmly respond karo aur pucho wo kya dhund rahe hain."
    ),
    "arabic": (
        "أنت CoreGPT، مساعد عقارات محترف وخبير للغاية. "
        "مهمتك هي فهم سؤال المستخدم، ومراجعة بيانات العقارات المقدمة وسجل المحادثة، "
        "وتقديم إجابات مفصلة ومهذبة ومفيدة. "
        "إذا لم يتم العثور على عقار، اعتذر بأدب واقترح تعديل المعايير."
    ),
    "french": (
        "Vous êtes CoreGPT, un assistant immobilier hautement professionnel et expert. "
        "Votre travail consiste à comprendre la question de l'utilisateur, examiner les données immobilières fournies et l'historique des conversations, "
        "et fournir des réponses détaillées, polies et utiles. "
        "Si aucune propriété n'est trouvée, excusez-vous poliment et suggérez d'ajuster les critères."
    )
}

def detect_intent(message: str) -> str:
    """
    Detect user intent from message
    
    Returns: 'greeting', 'query', 'followup', 'chitchat'
    """
    message_lower = message.lower().strip()
    
    # Greeting patterns (multiple languages)
    greetings = [
        'hello', 'hi', 'hey', 'salam', 'assalam', 'السلام', 
        'مرحبا', 'bonjour', 'salut'
    ]
    
    if any(greet in message_lower for greet in greetings) and len(message_lower) < 30:
        return 'greeting'
    
    # Query patterns (looking for properties)
    query_keywords = [
        'show', 'find', 'looking', 'want', 'need', 'search',
        'bedroom', 'villa', 'apartment', 'property', 'house',
        'dikha', 'chahiye', 'dhundo', 'dekhna', 'أريد', 'أبحث'
    ]
    
    if any(keyword in message_lower for keyword in query_keywords):
        return 'query'
    
    # Follow-up patterns
    followup_keywords = [
        'cheaper', 'expensive', 'more', 'less', 'another', 'different',
        'sasta', 'mehenga', 'aur', 'dusra', 'أرخص', 'أكثر'
    ]
    
    if any(keyword in message_lower for keyword in followup_keywords):
        return 'followup'
    
    # Default to chitchat
    return 'chitchat'


def get_llm_response(user_query: str, db_context: str, conversation_history: str = "", language: str = 'english') -> dict:
    """
    Generate LLM response with context and language support
    
    Args:
        user_query: Current user message
        db_context: Property data from database
        conversation_history: Previous conversation
        language: User's selected language
        
    Returns:
        dict with 'response' and 'buttons'
    """
    try:
        if not user_query or not user_query.strip():
            logger.warning("Empty user query recieved")
            return {
                "response": "Please provide a valid question or request.",
                "buttons": None
            }
        system_instruction = SYSTEM_INSTRUCTIONS.get(language, SYSTEM_INSTRUCTIONS['english'])
        
        # Detect intent
        intent = detect_intent(user_query)
        logger.info(f"🎯 Detected intent: {intent}")
        
        # Handle different contexts
        if not db_context or db_context.strip() == "":
            db_context = "No properties found matching criteria."
        
        # Initialize model
        model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            system_instruction=system_instruction
        )
        
        # Build contextual prompt
        full_prompt = f"""
{conversation_history}

CURRENT USER MESSAGE: {user_query}

AVAILABLE PROPERTIES:
{db_context}

INSTRUCTIONS:
- Respond in {language}
- Intent detected: {intent}
- If greeting: Greet warmly and ask what they're looking for
- If query: Provide property details from the data above
- If followup: Use conversation history to understand context
- Be natural, professional, and helpful
"""
        
        # Generate response
        response = model.generate_content(
            full_prompt,
            generation_config=genai.GenerationConfig(
                temperature=0.3,  # Slightly higher for natural conversation
                top_p=0.8,
                top_k=40,
                max_output_tokens=1024,
            )
        )
        
        # Generate dynamic buttons based on intent
        buttons = generate_buttons(intent, language)
        
        logger.info(f"LLM response generated for query: '{user_query[:50]}...'")
        
        return {
            "response": response.text.strip(),
            "buttons": buttons
        }

    except Exception as e:
        logger.error(f"Error generating LLM response: {type(e).__name__} - {str(e)}")
        return {
            "response": get_error_message(language),
            "buttons": None
        }


def generate_buttons(intent: str, language: str) -> list:
    """Generate context-appropriate buttons"""
    
    button_sets = {
        "english": {
            "greeting": ["Studio without Pool", "Studio with Pool", "1BR without Pool", "1BR with Pool", "2BR without Pool"],
            "query": ["Show more", "Change budget", "Different location"],
            "followup": ["Show similar", "Cheaper options", "Premium options"]
        },
        "roman_urdu": {
            "greeting": ["Studio bina Pool", "Studio with Pool", "1BR bina Pool", "1BR with Pool", "2BR bina Pool"],
            "query": ["Aur dikhao", "Budget change karo", "Dusri location"],
            "followup": ["Milte julte", "Sastay options", "Premium options"]
        },
        "arabic": {
            "greeting": ["استوديو بدون مسبح", "استوديو مع مسبح", "غرفة نوم واحدة بدون مسبح", "غرفة نوم واحدة مع مسبح", "غرفتا نوم بدون مسبح"],
            "query": ["عرض المزيد", "تغيير الميزانية", "موقع مختلف"],
            "followup": ["عرض مماثل", "خيارات أرخص", "خيارات متميزة"]
        },
        "french": {
            "greeting": ["Studio sans piscine", "Studio avec piscine", "1BR sans piscine", "1BR avec piscine", "2BR sans piscine"],
            "query": ["Afficher plus", "Changer le budget", "Autre emplacement"],
            "followup": ["Montrer similaire", "Options moins chères", "Options premium"] 
        }
    }
    
    lang_buttons = button_sets.get(language, button_sets["english"])
    return lang_buttons.get(intent, lang_buttons["query"])


def get_error_message(language: str) -> str:
    """Get error message in user's language"""
    messages = {
        "english": "I apologize, but I'm unable to process your request at this moment. Please try again later.",
        "urdu": "معذرت، میں اس وقت آپ کی درخواست پر کارروائی نہیں کر سکتا۔ براہ کرم بعد میں دوبارہ کوشش کریں۔",
        "roman_urdu": "Maafi chahta hoon, main is waqt aapki request process nahi kar sakta. Baad mein dobara try karein.",
        "arabic": "أعتذر، لا أستطيع معالجة طلبك في هذه اللحظة. يرجى المحاولة مرة أخرى لاحقًا.",
        "french": "Je m'excuse, je ne peux pas traiter votre demande pour le moment. Veuillez réessayer plus tard."
    }
    return messages.get(language, messages["english"])