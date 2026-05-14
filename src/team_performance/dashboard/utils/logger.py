import streamlit as st
import logging
from datetime import datetime

# Configure standard logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("TeamPerformanceDashboard")

def log_info(message: str):
    """Log info level message to terminal and optional UI"""
    logger.info(message)

def log_error(message: str):
    """Log error level message to terminal and UI"""
    logger.error(message)
    st.error(message)

def log_warning(message: str):
    """Log warning level message to terminal only (silent to UI)."""
    logger.warning(message)

