import mysql.connector
from mysql.connector import pooling
import logging
import re
from typing import Dict, Optional
import os
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
  level=logging.INFO,
  format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

required_vars = ['DB_HOST', 'DB_USER', 'DB_NAME']
for var in required_vars:
  if not os.getenv(var):
    raise ValueError(f'{var} not set in .env file')

USD_TO_AED = 3.67

try:
  connection_pool = pooling.MySQLConnectionPool(
    pool_name = "realestate_pool",
    pool_size = 10,
    pool_reset_session = True,
    host = os.getenv("DB_HOST"),
    user = os.getenv("DB_USER"),
    password = os.getenv("DB_PASSWORD", ""),
    database = os.getenv("DB_NAME"),
    port = int(os.getenv("DB_PORT", 3306))
  )
  logger.info("Database connection pool has been created successfully")
except mysql.connector.Error as err:
  logger.error(f"Error creating connection pool, Error: {err}")
  connection_pool = None

def get_db_connection():
  """Get a connection from pool"""
  try:
    if connection_pool:
      conn = connection_pool.get_connection()
      return conn
    else:
      logger.warning("Connection pool not found, creating connection directly")
      return mysql.connector.connect(
        host = os.getenv("DB_HOST"),
        user = os.getenv("DB_USER"),
        password = os.getenv("DB_PASSWORD", ""),
        database = os.getenv("DB_NAME"),
        port = os.getenv("DB_PORT", 3306)
      )
  except mysql.connector.Error as err:
    logger.error(f"Error connecting to database {err}")
    return None

def extract_query_params(user_query: str) -> Dict[str, Optional[any]]:
    """
    Extract search properties from user's natural language query
    supports: bedrooms, city, property_prie, price_aed

    args:
        user_query: user's natural language query
    return's:
        dict: extracted parameters {city, beds, property_type, min_price, max_price}
    """

    params = {
      "city": None,
      "beds": None,
      "property_type": None,
      "min_price": None,
      "max_price": None
    }

    query_lower = user_query.lower()

    bed_patterns = [
      r'(\d+)\s*(?:bed(?:room)?s?)',
      r'(?:bed(?:room)?s?)\s*(\d+)',
      r'(\d+)\s*(?:br|bhk)'
    ]
    for pattern in bed_patterns:
        match = re.search(pattern, query_lower)
        if match:
          try:
            params["beds"] = int(match.group(1))
            logger.debug(f"Extracted bedrooms: {params['beds']}")
            break
          except ValueError:
            pass

    property_types = {
      "house": "House",
      "villa": "Villa",
      "condo": "Condo",
      "apartment": "Apartment",
      "duplex": "Duplex",
      "studio": "Studio",
    }

    for key, value in property_types.items():
        if key in query_lower:
            params["property_type"] = value
            logger.debug(f"Extracted property type {params['property_type']}")
            break
    max_price_patterns = [
        r'under\s*(?:aed\s*)?(\d+)(?:k)?',
        r'below\s*(?:aed\s*)?(\d+)(?:k)?',
        r'(\d+)(?:k)?\s*dollar',
        r'(\d+)(?:k)?\s*usd',
        r'max(?:imum)?\s*(?:aed\s*)?(\d+)(?:k)?',
        r'(?:aed\s*)?(\d+)(?:k)?\s*(?:or\s*less|max|maximum)',
        r'less\s*than\s*(?:aed\s*)?(\d+)(?:k)?',
    ]
    for pattern in max_price_patterns:
      match = re.search(pattern, query_lower)
      if match: 
        try:
          price_value = int(match.group(1))
          if 'k' in query_lower[match.start():match.end() + 2]:
            price_value *= 1000
          params["max_price"] = price_value
          logger.debug(f"Extracted max price: AED {params['max_price']}")
          break
        except ValueError:
          pass

    min_price_patterns = [
      r'above\s*(?:aed\s*)?(\d+)(?:k)?',
      r'over\s*(?:aed\s*)?(\d+)(?:k)?',
      r'min(?:imum)?\s*(?:aed\s*)?(\d+)(?:k)?',
      r'more\s*than\s*(?:aed\s*)?(\d+)(?:k)?'
    ]

    for pattern in min_price_patterns:
      match = re.search(pattern, query_lower)
      if match:
        try:
          price_value = int(match.group(1))
          if 'k' in query_lower[match.start():match.end() + 2]:
            price_value *= 1000
          params["min_price"] = price_value
          logger.debug(f"Extracted min price: AED {params['min_price']}")
          break
        except ValueError:
          pass

    city_patterns = [
      r'in\s+([a-z\s]+?)(?:\s+under|\s+above|\s+with|\s+for|\s*$)',
      r'at\s+([a-z\s]+?)(?:\s+under|\s+above|\s+with\s+for|\s*$)',
      r'(?:properties|apartments|houses|villas)\s+in\s+([a-z\s]+)',
    ]
    for pattern in city_patterns:
      match = re.search (pattern ,query_lower)
      if match:
        potential_city = match.group(1).strip()
        if len(potential_city) > 2 and len(potential_city) < 30:
          params["city"] = potential_city.title()
          logger.debug(f"Extracted city: {params['city']}")
          break
    logger.info(f"Extracted Params: {params}")
    return params

def search_properties_for_gemini(
    city: str = None,
    beds: int = None,
    property_type: str = None,
    min_price: int = None,
    max_price: int = None,
    limit: int = 10
  ) -> str :
    """
    Search properties based on filters and return formatted results in AED

    Args:
          City: city name filter
          beds: minimum bedrooms filter
          prperty_type : prperty type filter (Villa, apartment etc)
          min_price: minimum price filter in AED
          max_price: maximum price filter in AED
          limit: maximum number of reslts, default(10), Max(28)

    Returns:
            str: formatted property results for LLM context
    """
    conn = get_db_connection()
    if conn is None:
      logger.error("Database connection failed")
      return "Database connection error, pkease try again later"
    cursor = conn.cursor(dictionary=True)

    conditions = []
    params = []

    sql_query = "SELECT Property_Name, Type, City, Bedrooms, Area_sqft, Price_USD FROM properties"

    if city and isinstance(city, str) and len(city) > 0:
      conditions.append("City = %s")
      params.append(city)
    
    if beds and isinstance(beds, int) and beds > 0:
      conditions.append("Bedrooms >= %s")
      params.append(beds)

    if property_type and isinstance(property_type, str) and len(property_type) > 0:
      conditions.append("Type = %s")
      params.append(property_type)

    if min_price and isinstance(min_price, (int, float)) and min_price > 0:
      min_price_usd = int(min_price / USD_TO_AED)
      conditions.append("Price_USD >= %s")
      params.append(min_price_usd)

    if max_price and isinstance(max_price, (int, float)) and max_price > 0:
      max_price_usd = int(max_price / USD_TO_AED)
      conditions.append("Price_USD <= %s")
      params.append(max_price_usd)

    if conditions:
      sql_query += " WHERE " + " AND ".join(conditions)

    if not isinstance(limit, int) or limit < 1:
      limit = 10  
    limit = min(limit, 20)

    sql_query += f" LIMIT {limit}"

    try:
      cursor.execute(sql_query, tuple(params))
      results = cursor.fetchall()

      if not results:
        logger.info(f"No properties found for filters: city={city}, beds{beds}, type{property_type}, price_range{min_price}---{max_price} AED")
        return "No matching porperties found in Database"

      formatted_results = []
      for row in results:
        price_aed =   int(row['Price_USD'] * USD_TO_AED)

        formatted_results.append(
          f"Property: {row['Property_Name']} | "
          f"Type: {row['Type']} | "
          f"Location: {row['City']} | "
          f"Bedrooms: {row['Bedrooms']} | "
          f"Area_sqft: {row['Area_sqft']} sqft | "
          f"Price: AED {price_aed:,}"
        )

      logger.info(f"Found {len(results)} properties of matching criteria")
      return "\n".join(formatted_results)

    except mysql.connector.Error as err:
      logger.error(f"database query error: {err}")
      return "An internal error occured while searching, please try again"

    finally:
      cursor.close()
      conn.close()