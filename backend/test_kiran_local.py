import os
import sys
from iLogger import Logger

# Add backend to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.llm_service import call_llm

logger = Logger("MindFlow:backend")

def test_local_kiran():
    logger.info("Testing local Kiran2.0 inference...")
    prompt = "Hello Kiran, can you confirm you are running locally using Transformers?"
    
    # This should trigger the local Transformers path
    response = call_llm(prompt, model="kiran2.0", format="text")
    
    if response:
        logger.info("\n--- RESPONSE ---")
        logger.info(response)
        logger.info("----------------\n")
        logger.info("Local inference test PASSED (received response).")
    else:
        logger.info("Local inference test FAILED (no response).")

if __name__ == "__main__":
    test_local_kiran()
