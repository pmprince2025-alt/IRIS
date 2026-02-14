# Search Brain Integration for IRIS

## Overview
The Search Brain module has been integrated into IRIS to provide real-time web search with AI-powered summarization using DuckDuckGo and Groq API.

## Features
- **Real-time Search**: Uses DuckDuckGo to fetch current information from the web
- **AI Summarization**: Groq API (llama-3.1-8b-instant) summarizes search results in Hindi
- **Intelligent Detection**: Automatically detects search queries
- **Source Attribution**: Lists sources with the summary
- **Rate Limiting**: Built-in cooldown to prevent API abuse

## Files Created

### 1. `brains/search_brain.py`
Main search brain module with:
- `SearchBrain` class - Core search functionality
- `SearchResult` dataclass - Structured search results
- DuckDuckGo integration (HTML parsing + API fallback)
- Groq API integration for summarization
- Query extraction and detection logic

### 2. `brains/__init__.py`
Module exports for easy importing

### 3. `test_search_brain.py`
Test script to verify search functionality

## Integration Changes in `assistant.py`

### Import
```python
from brains import get_search_brain

# Initialize Search Brain
search_brain = get_search_brain(GROQ_API_KEY, GROQ_MODEL)
```

### Enhanced `web_search()` function
Now uses SearchBrain instead of basic DuckDuckGo API:
- Fetches multiple results (up to 5)
- Generates AI summary using Groq
- Returns structured response with sources

### Improved Search Detection
```python
# Old: Simple keyword matching
is_search = any(k in text_low for k in ["search", "google", "who is", "what is"])

# New: Intelligent detection via SearchBrain
is_search = search_brain.is_search_query(text)
```

### Smart Query Extraction
```python
# Extracts clean query from various phrasings
query = search_brain.extract_search_query(text)
# "Can you search for latest news" → "latest news"
# "Google who is the president" → "who is the president"
```

## How It Works

1. **Query Detection**: When user speaks, IRIS checks if it's a search query
2. **Query Cleaning**: Extracts the actual search terms from the command
3. **Web Search**: Fetches results from DuckDuckGo
4. **AI Summarization**: Sends results to Groq API with a Hindi summarization prompt
5. **Response**: Returns a natural Hindi response with key information and sources

## Example Usage

### User Commands
- "Search for artificial intelligence"
- "What is machine learning"
- "Latest news today"
- "Who is the prime minister of India"
- "Google current weather in Delhi"

### IRIS Response Format
```
[AI-generated Hindi summary of search results]

(Sources: 1. wikipedia.org | 2. bbc.com | 3. news.google.com)
```

## Testing

Run the test script:
```bash
python test_search_brain.py
```

This will test 5 different queries and show:
- Search detection
- Query extraction
- Raw search results
- AI-generated Hindi summary

## Configuration

No additional configuration needed. The Search Brain uses the same:
- `GROQ_API_KEY` from assistant.py
- `GROQ_MODEL` (default: llama-3.1-8b-instant)

## API Usage

- **DuckDuckGo**: Free, no API key required
- **Groq API**: Used for summarization (uses your existing API key)

## Benefits

1. **Real-time Information**: Unlike training data, gets current web information
2. **Hindi Responses**: All summaries are in Hindi (Devanagari script)
3. **Source Transparency**: Users can see where information came from
4. **Natural Integration**: Works seamlessly with existing IRIS commands
5. **Faster Responses**: Groq's fast inference for quick summaries

## Technical Details

- Rate limit: 1 second between searches
- Max results: 5 (configurable)
- Summary length: ~100-150 words in Hindi
- Timeout: 10 seconds for DuckDuckGo, 15 seconds for Groq
- Fallback: If DuckDuckGo HTML fails, tries JSON API endpoint

## Future Enhancements

Potential improvements:
- Cache search results for 5-10 minutes
- Add support for news-specific searches
- Image search integration
- Multiple result pages
- Search history tracking
