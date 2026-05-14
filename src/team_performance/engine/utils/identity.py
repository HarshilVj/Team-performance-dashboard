import logging
import pandas as pd
import difflib

logger = logging.getLogger(__name__)

def normalize_id(val) -> str:
    """Standardize employee IDs."""
    if pd.isna(val):
        return ""
    return str(val).strip().upper().replace(" ", "")

def match_name(name: str, valid_names_list: list) -> str:
    """
    Find the closest matching name from a list of valid names.
    Uses fuzzy matching to handle typos and inconsistent naming.
    """
    name_str = str(name).strip().lower()
    if not name_str:
        return ""

    if name_str in valid_names_list:
        return name_str

    # Fuzzy matching (Strict)
    matches = difflib.get_close_matches(name_str, valid_names_list, n=1, cutoff=0.85)
    if matches:
        return matches[0]

    # Token-based matching (Very Strict)
    common_names = {'kumar', 'singh', 'sharma', 'verma', 'gupta', 'shroff', 'khan', 'prajapat', 'jangid'}
    tokens = set(name_str.split())
    
    for valid_name in valid_names_list:
        valid_tokens = set(valid_name.split())
        intersection = tokens.intersection(valid_tokens)
        
        if not intersection:
            continue
            
        # If the only matching token is a common surname, don't match
        significant_match = any(t not in common_names and len(t) > 3 for t in intersection)
        
        # Or if multiple tokens match
        if len(intersection) >= 2 or significant_match:
            return valid_name
    
    return name_str

