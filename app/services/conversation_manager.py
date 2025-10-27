import mysql.connector
import os
import logging
from datetime import datetime
from dotenv import load_dotenv 
from typing import List, Dict, Optional

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def get_db_connection():
  try:
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME"),
        port=int(os.getenv("DB_PORT", 3306))
    )
  except mysql.connector.Error as err:
    logger.error(f"Error connecting to database: {err}")
    return None


def create_conversation_table():
  """
  Create conversation table if not exists already
  Run this once during setup
  """
  conn = get_db_connection()
  if not conn:
    return False

  cursor = conn.cursor()

  create_table_query = """
  CREATE TABLE IF NOT EXISTS conversation_history(
      id INT AUTO_INCREMENT PRIMARY KEY,
      user_id VARCHAR(100) NOT NULL,
      message_type ENUM('user', 'bot') NOT NULL,
      message TEXT NOT NULL,
      language VARCHAR(20) DEFAULT 'english',
      timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
      INDEX idx_user_id (user_id),
      INDEX idx_timestamp (timestamp) 
  ) ENGINE=InnoDB DEFAULT CHARSET = utf8mb4 COLLATE utf8mb4_unicode_ci;
"""

  try:
      cursor.execute(create_table_query)
      conn.commit()
      logger.info(f"Conversation history table created/verified")
      return True
  except mysql.connector.Error as err:
    logger.info(f"Cant create table:{err}")
    return False
  finally:
    cursor.close()
    conn.close()

def save_message(user_id: str, message: str, message_type: str, language: str = 'english'):
  """
  Save a messsage to conversation history

  Args:
      user_id: Unique user identifier
      message: Message content
      message_type: 'user' or 'bot'
      language: Selected language
  """
  conn = get_db_connection()
  if not conn:
    logger.error(f"Cannot save message- no DB found")
    return False
  cursor = conn.cursor()

  insert_query = """
  INSERT INTO conversation_history(user_id, message_type, message, language)
  VALUES (%s, %s, %s, %s) 
"""

  try:
    cursor.execute(insert_query, (user_id, message_type, message, language))
    conn.commit()
    logger.debug(f"Saved {message_type} message for {user_id}")
    return True
  except mysql.connector.Error as err:
    logger.error(f"Error saving message: {err}")
    return False
  finally:
    cursor.close()
    conn.close()

def get_conversation_history(user_id: str, limit: int = 10) -> List[Dict]:
    """
      Get recent conversation history for a user
      
      Args:
          user_id: Unique user identifier
          limit: Number of recent messages to retrieve
          
      Returns:
          List of message dictionaries
      """
    conn = get_db_connection()
    if not conn:
      return []
    
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT message_type, message, language, timestamp
    FROM conversation_history
    WHERE user_id = %s
    ORDER BY timestamp DESC
    LIMIT %s
    """
    try:
      cursor.execute(query, (user_id, limit))
      results = cursor.fetchall()


      results.reverse()

      logger.info(f"retrieved {len(results)} messages for user {user_id}")
      return results
    except mysql.connector.Error as err:
      logger.error(f"Error retrieving messages for user: {err}")
      return []
    finally:
      cursor.close()
      conn.close()


def get_user_language(user_id: str) -> str:
    """
    Get user selected language from their last message

    Args:
        user_id: Unique user identifier
    Returns: 
        Language code (default: 'english')
    """
    conn = get_db_connection()
    if not conn:
       return 'english'
    cursor = conn.cursor()

    query = """
    SELECT language
    FROM conversation_history
    WHERE user_id = %s
    ORDER By timestamp DESC 
    LIMIT 1
    """

    try:
        cursor.execute(query, (user_id,))
        result = cursor.fetchone()

        if result:
          return result[0]
        return "english"
    except mysql.connector.Error as err:
      logger.error(f"Error getting user's language: {err}")
      return 'english'
    finally:
      cursor.close()
      conn.close()  

def format_history_for_llm(history: List[Dict]) -> str:
  """
  format conversation history for LLM context

  Args:
      history: List of message dictionaries
  Returns:
      Formatted string by LLM
  """
  if not history:
    return "No previous conversation"

  formatted = "=== CONVERSATION HISTORY ===\n"

  for msg in history:
    role = "User" if msg["message_type"] == "user" else "Assistant"
    formatted += f"{role}: {msg['message']}\n"
  formatted += "===END OF HISTORY===\n"

  return formatted

def clear_old_conversation(days: int = 30):
    """
    Delete conversation after specified days
    Run this periodically (cron job) to save space

    Args:
        days: delete conversation older than this many days
    """

    conn = get_db_connection()
    if not conn:
      return False

    cursor = conn.cursor()

    delete_query = """
    DELETE FROM conversation_history
    WHERE timestamp < DATE_SUB(NOW(), INTERVAL %s DAY)
    """

    try:
        cursor.execute(delete_query, (days,))
        deleted_count = cursor.rowcount
        conn.commit()
        logger.info(f"Deleted {deleted_count} old messages (older than {days} days)")
        return True
    except mysql.connector.Error as err:
      logger.error(f"Error deleting old conversations: {err}")
      return False
    finally:
      cursor.close()
      conn.close()

create_conversation_table()