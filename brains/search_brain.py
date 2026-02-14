"""
Search Brain Module for IRIS AI Assistant
Handles DuckDuckGo web search with Groq API summarization
"""

import requests
import json
import time
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from urllib.parse import quote, unquote
import re

@dataclass
class SearchResult:
    """Structured search result"""
    title: str
    link: str
    snippet: str
    source: str
    relevance_score: float = 0.0

class SearchBrain:
    """
    Intelligent search brain using DuckDuckGo + Groq API
    Provides real-time search with AI-powered summarization
    """
    
    def __init__(self, groq_api_key: str, groq_model: str = "llama-3.1-8b-instant"):
        self.groq_api_key = groq_api_key
        self.groq_model = groq_model
        self.groq_url = "https://api.groq.com/openai/v1/chat/completions"
        self.last_search_time = 0
        self.search_cooldown = 1.0  # Seconds between searches
        
    def search(self, query: str, max_results: int = 5) -> Tuple[List[SearchResult], str]:
        """
        Perform DuckDuckGo search and return results with AI summary
        
        Args:
            query: Search query
            max_results: Maximum number of results to fetch
            
        Returns:
            Tuple of (search_results, ai_summary)
        """
        # Rate limiting
        current_time = time.time()
        if current_time - self.last_search_time < self.search_cooldown:
            time.sleep(self.search_cooldown - (current_time - self.last_search_time))
        
        print(f"[SearchBrain] Searching for: {query}")
        
        # Perform DuckDuckGo search
        raw_results = self._duckduckgo_search(query, max_results)
        
        if not raw_results:
            return [], "कोई परिणाम नहीं मिला।"
        
        # Convert to SearchResult objects
        search_results = []
        for i, result in enumerate(raw_results):
            search_results.append(SearchResult(
                title=result.get('title', 'No Title'),
                link=result.get('href', ''),
                snippet=result.get('body', ''),
                source=self._extract_domain(result.get('href', '')),
                relevance_score=1.0 - (i * 0.1)  # Simple scoring based on position
            ))
        
        # Generate AI summary using Groq
        summary = self._summarize_with_groq(query, search_results)
        
        self.last_search_time = time.time()
        return search_results, summary
    
    def _duckduckgo_search(self, query: str, max_results: int = 5) -> List[Dict]:
        """
        Perform DuckDuckGo search using their HTML endpoint
        
        Args:
            query: Search query
            max_results: Maximum number of results
            
        Returns:
            List of search result dictionaries
        """
        try:
            encoded_query = quote(query)
            
            # Try DuckDuckGo HTML version first (more reliable)
            url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                return self._parse_duckduckgo_html(response.text, max_results)
            
            # Fallback to API endpoint
            api_url = f"https://api.duckduckgo.com/?q={encoded_query}&format=json&no_html=1&skip_disambig=1"
            api_response = requests.get(api_url, headers=headers, timeout=5)
            
            if api_response.status_code == 200:
                data = api_response.json()
                results = []
                
                # Get abstract if available
                abstract = data.get("AbstractText", "")
                abstract_url = data.get("AbstractURL", "")
                if abstract:
                    results.append({
                        'title': data.get("Heading", "Summary"),
                        'href': abstract_url,
                        'body': abstract
                    })
                
                # Get related topics
                related = data.get("RelatedTopics", [])
                for topic in related[:max_results-1]:
                    if isinstance(topic, dict) and "Text" in topic:
                        results.append({
                            'title': topic.get("FirstURL", "").split('/')[-1].replace('_', ' '),
                            'href': topic.get("FirstURL", ""),
                            'body': topic.get("Text", "")
                        })
                
                return results
                
        except Exception as e:
            print(f"[SearchBrain] Search error: {e}")
            
        return []
    
    def _parse_duckduckgo_html(self, html: str, max_results: int) -> List[Dict]:
        """Parse DuckDuckGo HTML response"""
        results = []
        
        try:
            # Extract results using regex
            # Look for result blocks
            result_pattern = r'<a[^>]*class="result__a"[^>]*href="([^"]*?)"[^>]*>(.*?)</a>.*?<a[^>]*class="result__snippet"[^>]*>(.*?)</a>'
            matches = re.findall(result_pattern, html, re.DOTALL | re.IGNORECASE)
            
            for i, (href, title, snippet) in enumerate(matches[:max_results]):
                # Clean up HTML entities
                title = re.sub(r'<[^>]+>', '', title)
                title = title.replace('&quot;', '"').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
                
                snippet = re.sub(r'<[^>]+>', '', snippet)
                snippet = snippet.replace('&quot;', '"').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
                
                # Decode redirect URLs
                if href.startswith('/l/?'):
                    # Extract actual URL from DuckDuckGo redirect
                    url_match = re.search(r'uddg=([^&]+)', href)
                    if url_match:
                        href = unquote(url_match.group(1))
                
                results.append({
                    'title': title.strip(),
                    'href': href.strip(),
                    'body': snippet.strip()
                })
            
            # If no results from first pattern, try alternative
            if not results:
                alt_pattern = r'<h2[^>]*class="result__title"[^>]*>.*?<a[^>]*href="([^"]*?)"[^>]*>(.*?)</a>.*?</h2>.*?<div[^>]*class="result__snippet"[^>]*>(.*?)</div>'
                matches = re.findall(alt_pattern, html, re.DOTALL | re.IGNORECASE)
                
                for i, (href, title, snippet) in enumerate(matches[:max_results]):
                    title = re.sub(r'<[^>]+>', '', title).strip()
                    snippet = re.sub(r'<[^>]+>', '', snippet).strip()
                    
                    results.append({
                        'title': title,
                        'href': href,
                        'body': snippet
                    })
                    
        except Exception as e:
            print(f"[SearchBrain] HTML parsing error: {e}")
        
        return results
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain name from URL"""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            domain = parsed.netloc.replace('www.', '')
            return domain
        except:
            return "unknown"
    
    def _summarize_with_groq(self, query: str, results: List[SearchResult]) -> str:
        """
        Summarize search results using Groq API
        
        Args:
            query: Original search query
            results: List of search results
            
        Returns:
            Hindi summary of search results
        """
        if not self.groq_api_key:
            return "Groq API key not configured."
        
        try:
            # Prepare context from search results
            context = f"Query: {query}\n\nSearch Results:\n"
            for i, result in enumerate(results[:5], 1):
                context += f"\n{i}. {result.title}\n"
                context += f"   Source: {result.source}\n"
                context += f"   Content: {result.snippet[:300]}\n"
            
            # Create prompt for Groq
            messages = [
                {
                    "role": "system",
                    "content": """You are IRIS, a helpful Hindi AI assistant. Your task is to summarize web search results in Hindi.
                    
Instructions:
- Summarize the search results in clear, natural Hindi (Devanagari script)
- Provide key insights and main points
- Mention important facts, dates, names, and numbers
- Keep it informative but concise (100-150 words)
- If the query asks for current/time-sensitive info, mention it's based on latest available data
- Be objective and factual
- End with a brief conclusion

Respond ONLY in Hindi language."""
                },
                {
                    "role": "user",
                    "content": f"Summarize these search results for the query '{query}':\n\n{context}"
                }
            ]
            
            payload = {
                "model": self.groq_model,
                "messages": messages,
                "temperature": 0.3,
                "max_tokens": 400
            }
            
            headers = {
                "Authorization": f"Bearer {self.groq_api_key}",
                "Content-Type": "application/json"
            }
            
            response = requests.post(
                self.groq_url,
                headers=headers,
                json=payload,
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                summary = data.get('choices', [{}])[0].get('message', {}).get('content', '')
                return summary.strip()
            else:
                error_msg = response.json().get('error', {}).get('message', 'Unknown error')
                print(f"[SearchBrain] Groq API error: {error_msg}")
                return f"सारांश तैयार करने में त्रुटि।"
                
        except Exception as e:
            print(f"[SearchBrain] Summarization error: {e}")
            return "सारांश तैयार करने में त्रुटि हुई।"
    
    def quick_search(self, query: str) -> str:
        """
        Quick search with summary - main interface
        
        Args:
            query: Search query
            
        Returns:
            Hindi summary of search results
        """
        results, summary = self.search(query)
        
        if not results:
            return "मुझे इस बारे में कोई जानकारी नहीं मिली। कृपया दूसरे शब्दों में पूछें।"
        
        # Format response with sources
        sources = [f"{i+1}. {r.source}" for i, r in enumerate(results[:3])]
        sources_text = " | ".join(sources)
        
        response = f"{summary}\n\n(Sources: {sources_text})"
        return response
    
    def is_search_query(self, text: str) -> bool:
        """
        Detect if text is a search query
        
        Args:
            text: Input text
            
        Returns:
            True if text appears to be a search query
        """
        search_keywords = [
            'search', 'google', 'find', 'lookup', 'खोज', 'खोजो',
            'who is', 'what is', 'where is', 'when is', 'how to',
            'latest', 'news', 'update', 'current', 'today',
            'tell me about', 'information about', 'details about',
            'कौन है', 'क्या है', 'कहाँ है', 'कब है', 'कैसे',
            'latest news', 'today news', 'current affairs'
        ]
        
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in search_keywords)
    
    def extract_search_query(self, text: str) -> str:
        """
        Extract clean search query from text
        
        Args:
            text: Input text with potential search keywords
            
        Returns:
            Clean search query
        """
        # Remove common prefixes
        prefixes = [
            'search for', 'search', 'google', 'find', 'lookup',
            'who is', 'what is', 'where is', 'when is', 'how to',
            'tell me about', 'information about', 'details about',
            'खोजो', 'खोज', 'बताओ', 'जानकारी दो'
        ]
        
        text_lower = text.lower()
        cleaned = text_lower
        
        for prefix in prefixes:
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix):].strip()
                break
        
        # Remove punctuation
        cleaned = cleaned.strip('?.,!')
        
        return cleaned if cleaned else text


# Global instance for easy import
_search_brain_instance = None

def get_search_brain(groq_api_key: str = "", groq_model: str = "llama-3.1-8b-instant") -> Optional[SearchBrain]:
    """Get or create search brain instance"""
    global _search_brain_instance
    if _search_brain_instance is None and groq_api_key:
        _search_brain_instance = SearchBrain(groq_api_key, groq_model)
    return _search_brain_instance

def reset_search_brain():
    """Reset the global search brain instance"""
    global _search_brain_instance
    _search_brain_instance = None


# Simple test function
if __name__ == "__main__":
    # Test the search brain
    import os
    
    # Get API key from environment or use test key
    api_key = os.getenv("GROQ_API_KEY", "test-key")
    
    brain = SearchBrain(api_key)
    
    # Test queries
    test_queries = [
        "What is artificial intelligence",
        "latest technology news",
        "who is the prime minister of India"
    ]
    
    for query in test_queries:
        print(f"\n{'='*60}")
        print(f"Query: {query}")
        print(f"{'='*60}")
        
        results, summary = brain.search(query, max_results=3)
        
        print(f"\nResults found: {len(results)}")
        for i, r in enumerate(results[:3], 1):
            print(f"\n{i}. {r.title}")
            print(f"   Source: {r.source}")
            print(f"   Snippet: {r.snippet[:100]}...")
        
        print(f"\nAI Summary:\n{summary}")
        print(f"\n{'='*60}")
