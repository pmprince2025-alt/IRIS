"""
Test script for Search Brain functionality
Tests DuckDuckGo search with Groq summarization
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from brains import SearchBrain

# Your Groq API key (same as in assistant.py)
GROQ_API_KEY = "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"
GROQ_MODEL = "llama-3.1-8b-instant"

def test_search_brain():
    """Test the search brain with sample queries"""
    print("="*70)
    print("IRIS SEARCH BRAIN TEST")
    print("="*70)
    
    # Initialize search brain
    brain = SearchBrain(GROQ_API_KEY, GROQ_MODEL)
    
    # Test queries
    test_queries = [
        "What is artificial intelligence",
        "who is the prime minister of India",
        "latest technology news today",
        "what is machine learning",
        "current temperature in Delhi"
    ]
    
    print(f"\nGroq Model: {GROQ_MODEL}")
    print(f"Test Queries: {len(test_queries)}")
    print("="*70)
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n{'='*70}")
        print(f"TEST {i}/{len(test_queries)}")
        print(f"Query: {query}")
        print(f"{'='*70}")
        
        # Check if it's a search query
        is_search = brain.is_search_query(query)
        print(f"\nIs Search Query: {is_search}")
        
        if is_search:
            # Extract clean query
            clean_query = brain.extract_search_query(query)
            print(f"Clean Query: {clean_query}")
            
            # Perform search
            print("\nSearching DuckDuckGo...")
            results, summary = brain.search(clean_query, max_results=3)
            
            print(f"\nResults Found: {len(results)}")
            
            # Display results
            for j, result in enumerate(results[:3], 1):
                print(f"\n  {j}. {result.title}")
                print(f"     Source: {result.source}")
                print(f"     Snippet: {result.snippet[:150]}...")
            
            # Display AI summary
            print(f"\n{'-'*70}")
            print("AI SUMMARY (Groq):")
            print(f"{'-'*70}")
            print(summary)
            print(f"{'-'*70}")
    
    print(f"\n{'='*70}")
    print("TEST COMPLETE")
    print("="*70)

if __name__ == "__main__":
    try:
        test_search_brain()
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user.")
    except Exception as e:
        print(f"\n\nError during testing: {e}")
        import traceback
        traceback.print_exc()
