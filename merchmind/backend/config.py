import os
from dotenv import load_dotenv

load_dotenv()

# Anthropic
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Reddit
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "MerchMind/1.0")

# X/Twitter
TWITTER_BEARER_TOKEN = os.getenv("TWITTER_BEARER_TOKEN", "")

# Image Generation
IDEOGRAM_API_KEY = os.getenv("IDEOGRAM_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Printful
PRINTFUL_API_KEY = os.getenv("PRINTFUL_API_KEY", "")
PRINTFUL_STORE_ID = os.getenv("PRINTFUL_STORE_ID", "")

# Etsy
ETSY_API_KEY = os.getenv("ETSY_API_KEY", "")
ETSY_API_SECRET = os.getenv("ETSY_API_SECRET", "")
ETSY_ACCESS_TOKEN = os.getenv("ETSY_ACCESS_TOKEN", "")
ETSY_REFRESH_TOKEN = os.getenv("ETSY_REFRESH_TOKEN", "")
ETSY_SHOP_ID = os.getenv("ETSY_SHOP_ID", "")
ETSY_SHIPPING_PROFILE_ID = os.getenv("ETSY_SHIPPING_PROFILE_ID", "")
ETSY_RETURN_POLICY_ID = os.getenv("ETSY_RETURN_POLICY_ID", "")

# App
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./merchmind.db")
DESIGNS_DIR = os.getenv("DESIGNS_DIR", "./designs")
PIPELINE_INTERVAL_MINUTES = int(os.getenv("PIPELINE_INTERVAL_MINUTES", "60"))
AUTO_APPROVE_THRESHOLD = float(os.getenv("AUTO_APPROVE_THRESHOLD", "7.5"))
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:8000")
