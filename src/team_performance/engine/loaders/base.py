from abc import ABC, abstractmethod
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class BaseLoader(ABC):
    """Abstract base class for all data loaders."""
    
    @abstractmethod
    def load(self, source: str) -> pd.DataFrame:
        """Load data from the specified source."""
        pass

class CSVLoader(BaseLoader):
    """Loads data from CSV files."""
    
    def load(self, source: str, **kwargs) -> pd.DataFrame:
        logger.info(f"Loading CSV from {source}")
        return pd.read_csv(source, **kwargs)

# Future loaders: SQLLoader, MongoLoader, APILoader

