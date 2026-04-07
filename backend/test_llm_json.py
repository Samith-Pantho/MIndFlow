import sys
import unittest
from unittest.mock import MagicMock, patch

# Mock dependencies before importing services
sys.modules['numpy'] = MagicMock()
sys.modules['sqlalchemy'] = MagicMock()
sys.modules['sqlalchemy.orm'] = MagicMock()
sys.modules['models'] = MagicMock()
sys.modules['models.topic'] = MagicMock()
sys.modules['services.topic_utils'] = MagicMock()
sys.modules['services.rag_service'] = MagicMock()

import json
import os

# Add backend to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.llm_service import call_llm, validate_flow_with_rag
from iLogger import Logger

logger = Logger("MindFlow:backend")

def test_call_llm_api_generate():
    logger.info("Testing call_llm with /api/generate and format=json...")
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "response": '{"feedback": "Great job!", "points": 0.95}'
    }
    
    with patch('requests.post', return_value=mock_response) as mock_post:
        result = call_llm("test prompt", format="json")
        
        # Verify the URL and payload
        args, kwargs = mock_post.call_args
        url = args[0]
        payload = kwargs.get('json')
        
        assert "/api/generate" in url
        assert payload['format'] == 'json'
        
        logger.info("Test call_llm_api_generate PASSED")

def test_validate_flow_simplification():
    logger.info("\nTesting validate_flow_with_rag JSON simplification...")
    
    # Complex flow data
    flow_data = {
        "nodes": [
            {"id": "node1", "type": "topicnode", "data": {"label": "AI", "extra": "garbage"}},
            {"id": "node2", "type": "topicnode", "data": {"label": "ML", "other": 123}}
        ],
        "edges": [
            {"id": "e1-2", "source": "node1", "target": "node2", "sourceHandle": "b", "targetHandle": "t", "markerEnd": {}}
        ]
    }
    document_id = 1
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "response": '{"feedback": "OK", "points": 0.8}'
    }
    
    with patch('requests.post', return_value=mock_response) as mock_post:
        with patch('services.llm_service.find_matching_missing_topics', return_value=([], [])):
            with patch('services.rag_service.fetch_related_files', return_value=[]):
                validate_flow_with_rag(flow_data, document_id, db=None)
                
                # Check the prompt sent to call_llm (via mock_post)
                args, kwargs = mock_post.call_args
                payload = kwargs.get('json')
                prompt = payload['prompt']
                
                # Verify specific simplified fields are present
                assert '"nodes"' in prompt
                assert '"edges"' in prompt
                assert '"id": "node1"' in prompt or '"id":"node1"' in prompt
                assert '"label": "AI"' in prompt or '"label":"AI"' in prompt
                assert '"source": "node1"' in prompt or '"source":"node1"' in prompt
                
                # Verify "garbage" and "markerEnd" are NOT present (filtered out)
                assert '"extra"' not in prompt
                assert '"garbage"' not in prompt
                assert '"markerEnd"' not in prompt
                
                # Verify it's a single line (flattened)
                # Find the JSON start and end. Since it's in a prompt, we look for the nodes/edges block.
                # Just check that there are no newlines within a reasonable range after '{"nodes":'
                json_start = prompt.find('{"nodes":')
                if json_start != -1:
                    json_end = prompt.find('}', json_start + 100) # heuristic
                    snippet = prompt[json_start:json_end]
                    assert '\n' not in snippet, "JSON snippet contains newlines!"
                
                logger.info("Test validate_flow_simplification PASSED")

if __name__ == "__main__":
    try:
        test_call_llm_api_generate()
        test_validate_flow_simplification()
        logger.info("\nAll tests passed successfully!")
    except Exception as e:
        logger.error(f"\nTest FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
