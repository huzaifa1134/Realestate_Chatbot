import streamlit as st
import requests
import uuid
import time

# Backend API URL - Change this when you deploy
API_BASE_URL = "https://realestatechatbot-production-7602.up.railway.app"

# Page config
st.set_page_config(
    page_title="CoreGPT - Real Estate Assistant",
    page_icon="🏠",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Custom CSS
st.markdown("""
<style>
    .main {
        background-color: #f5f7fa;
    }
    .stButton>button {
        width: 100%;
        border-radius: 20px;
        height: 50px;
        font-weight: 600;
        margin: 5px 0;
    }
    .chat-message {
        padding: 15px;
        border-radius: 15px;
        margin: 10px 0;
        max-width: 80%;
    }
    .user-message {
        background-color: #007bff;
        color: white;
        margin-left: auto;
        text-align: right;
    }
    .bot-message {
        background-color: #e9ecef;
        color: #333;
    }
    .language-button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 15px;
        border-radius: 10px;
        text-align: center;
        margin: 10px 0;
        cursor: pointer;
        font-weight: 600;
    }
    .property-button {
        background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        color: white;
        padding: 12px;
        border-radius: 10px;
        text-align: center;
        margin: 5px;
        cursor: pointer;
    }
    h1 {
        color: #667eea;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if "user_id" not in st.session_state:
    st.session_state.user_id = str(uuid.uuid4())
if "language" not in st.session_state:
    st.session_state.language = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "current_buttons" not in st.session_state:
    st.session_state.current_buttons = []

# Helper Functions
def call_api(endpoint, method="GET", data=None):
    """Make API call to backend"""
    url = f"{API_BASE_URL}{endpoint}"
    try:
        if method == "GET":
            response = requests.get(url)
        elif method == "POST":
            response = requests.post(url, json=data)
        elif method == "DELETE":
            response = requests.delete(url)
        
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"API Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        st.error(f"Connection Error: {str(e)}")
        return None

def send_message(message, language=None):
    """Send chat message to backend"""
    if language is None:
        language = st.session_state.language or "english"
    
    data = {
        "user_id": st.session_state.user_id,
        "message": message,
        "language": language
    }
    
    response = call_api("/chat", method="POST", data=data)
    return response

def select_language(language):
    """Handle language selection"""
    data = {
        "user_id": st.session_state.user_id,
        "language": language
    }
    
    response = call_api("/select-language", method="POST", data=data)
    if response:
        st.session_state.language = language
        st.session_state.messages.append({
            "role": "assistant",
            "content": response.get("response", ""),
            "buttons": response.get("buttons", [])
        })
        st.session_state.current_buttons = response.get("buttons", [])

def handle_quick_filter(filter_type):
    """Handle property filter button clicks"""
    data = {
        "user_id": st.session_state.user_id,
        "filter_type": filter_type,
        "language": st.session_state.language or "english"
    }
    
    response = call_api("/quick-filter", method="POST", data=data)
    if response:
        st.session_state.messages.append({
            "role": "user",
            "content": f"Selected: {filter_type}"
        })
        st.session_state.messages.append({
            "role": "assistant",
            "content": response.get("response", ""),
            "buttons": response.get("buttons", [])
        })
        st.session_state.current_buttons = response.get("buttons", [])

# Main UI
st.title("🏠 CoreGPT - Real Estate Assistant")

# Language Selection Screen
if st.session_state.language is None:
    st.markdown("### Welcome! Please select your preferred language:")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("🇬🇧 English", use_container_width=True):
            select_language("english")
            st.rerun()
        
        if st.button("🇵🇰 Roman Urdu", use_container_width=True):
            select_language("roman_urdu")
            st.rerun()
    
    with col2:
        if st.button("🇸🇦 Arabic", use_container_width=True):
            select_language("arabic")
            st.rerun()
        
        if st.button("🇫🇷 French", use_container_width=True):
            select_language("french")
            st.rerun()

# Chat Interface
else:
    # Sidebar for settings
    with st.sidebar:
        st.header("⚙️ Settings")
        st.write(f"**Language:** {st.session_state.language.title()}")
        st.write(f"**User ID:** {st.session_state.user_id[:8]}...")
        
        if st.button("🔄 Change Language"):
            st.session_state.language = None
            st.session_state.messages = []
            st.session_state.current_buttons = []
            st.rerun()
        
        if st.button("🗑️ Clear Chat"):
            st.session_state.messages = []
            st.session_state.current_buttons = []
            call_api(f"/clear-history/{st.session_state.user_id}", method="DELETE")
            st.rerun()
    
    # Display chat messages
    chat_container = st.container()
    
    with chat_container:
        for message in st.session_state.messages:
            role = message["role"]
            content = message["content"]
            
            if role == "user":
                st.markdown(f"""
                <div class="chat-message user-message">
                    👤 {content}
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div class="chat-message bot-message">
                    🤖 {content}
                </div>
                """, unsafe_allow_html=True)
    
    # Display current quick action buttons
    if st.session_state.current_buttons:
        st.markdown("### 🔘 Quick Actions:")
        
        # Display buttons in rows of 2
        for i in range(0, len(st.session_state.current_buttons), 2):
            col1, col2 = st.columns(2)
            
            with col1:
                if i < len(st.session_state.current_buttons):
                    button_text = st.session_state.current_buttons[i]
                    if st.button(button_text, key=f"btn_{i}"):
                        handle_quick_filter(button_text)
                        st.rerun()
            
            with col2:
                if i + 1 < len(st.session_state.current_buttons):
                    button_text = st.session_state.current_buttons[i + 1]
                    if st.button(button_text, key=f"btn_{i+1}"):
                        handle_quick_filter(button_text)
                        st.rerun()
    
    # Chat input
    st.markdown("---")
    
    # Text input for custom queries
    user_input = st.chat_input("Type your message here...")
    
    if user_input:
        # Add user message
        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })
        
        # Get bot response
        with st.spinner("CoreGPT is thinking..."):
            response = send_message(user_input)
        
        if response:
            st.session_state.messages.append({
                "role": "assistant",
                "content": response.get("response", ""),
                "buttons": response.get("buttons", [])
            })
            st.session_state.current_buttons = response.get("buttons", [])
        
        st.rerun()

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <small>Powered by CoreGPT | Real Estate Assistant</small>
</div>
""", unsafe_allow_html=True)