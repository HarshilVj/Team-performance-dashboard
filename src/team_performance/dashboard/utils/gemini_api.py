import os
import google.generativeai as genai
from dotenv import load_dotenv

# Load env variables (for GOOGLE_API_KEY)
load_dotenv()

def generate_dashboard_insights(summary_data: str, custom_api_key: str = None) -> str:
    """
    Sends the aggregated performance metrics to Gemini API and returns insights.
    Allows passing a session-scoped custom API key to override environment defaults.
    """
    api_key = custom_api_key or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return "🔑 **API Key Missing**: Please configure your custom Gemini API key in the sidebar or add `GOOGLE_API_KEY` to the `.env` file."

    # Configure Gemini securely with the provided key
    genai.configure(api_key=api_key.strip())
    
    # Use confirmed working model (found via find_working_model.py)
    model = genai.GenerativeModel("gemini-2.5-flash")
    
    prompt = f"""
    You are an expert Performance Analytics AI for a high-performing operations team.
    Your task is to analyze aggregated performance metrics and provide actionable insights.
    
    CRITICAL: Keep your response concise, professional, and directly tied to the metrics provided.
    Use bullet points and bold text for easy reading. Do not make up any numbers; only use what is given.
    
    Here are the summarized metrics for the selected operations month/team:
    {summary_data}
    
    Please provide:
    1. A brief summary of overall performance.
    2. Key Highlights (e.g., top performers or excellent efficiency).
    3. Areas of Concern (if any).
    """

    try:
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        error_msg = str(e)
        if "401" in error_msg or "API_KEY_INVALID" in error_msg:
            return "🚫 **Authentication Error**: The provided Gemini API key is invalid, revoked, or expired. Please verify your credentials."
        elif "429" in error_msg or "quota" in error_msg.lower():
            return "⏳ **Rate Limit Exceeded**: Gemini API quota exhausted or rate limits breached. Please try again later."
        return f"⚠️ **Error generating insights**: {error_msg}"


