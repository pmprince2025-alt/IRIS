"""
User Database Module for IRIS AI Assistant
Stores and retrieves user data with semantic search capabilities
"""

import os
import sqlite3
import json
import hashlib
from datetime import datetime
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from pathlib import Path
import re


@dataclass
class UserData:
    """Represents a user data entry"""
    id: Optional[int] = None
    title: str = ""
    content: str = ""
    category: str = "general"
    tags: List[str] = None
    metadata: Dict[str, Any] = None
    created_at: str = None
    updated_at: str = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.metadata is None:
            self.metadata = {}
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()
        if self.updated_at is None:
            self.updated_at = datetime.now().isoformat()


@dataclass  
class DataCollection:
    """Represents a collection of user data"""
    id: Optional[int] = None
    name: str = ""
    description: str = ""
    data_entries: List[UserData] = None
    created_at: str = None
    
    def __post_init__(self):
        if self.data_entries is None:
            self.data_entries = []
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()


class UserDatabase:
    """
    User Database for IRIS AI Assistant
    
    Features:
    - SQLite-based storage
    - CRUD operations for user data
    - Category and tag-based organization
    - Semantic search capability
    - Data collections management
    """
    
    def __init__(self, db_path: str = "user_data.db"):
        """
        Initialize the user database
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = db_path
        self._ensure_db_exists()
    
    def _ensure_db_exists(self):
        """Ensure database and tables exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create data entries table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                category TEXT DEFAULT 'general',
                tags TEXT DEFAULT '[]',
                metadata TEXT DEFAULT '{}',
                created_at TEXT,
                updated_at TEXT
            )
        ''')
        
        # Create collections table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS collections (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT,
                entry_ids TEXT DEFAULT '[]',
                created_at TEXT
            )
        ''')
        
        # Create search index table for full-text search
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS search_index (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data_id INTEGER,
                indexed_text TEXT,
                FOREIGN KEY (data_id) REFERENCES user_data(id)
            )
        ''')
        
        # Create simple FTS index if supported
        try:
            cursor.execute('CREATE VIRTUAL TABLE IF NOT EXISTS fts_data USING fts5(title, content, tags)')
        except sqlite3.OperationalError:
            pass  # FTS5 not supported, will use regular search
        
        conn.commit()
        conn.close()
    
    def add_data(self, data: UserData) -> int:
        """
        Add a new data entry to the database
        
        Args:
            data: UserData object to add
            
        Returns:
            ID of the newly created entry
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        data.created_at = datetime.now().isoformat()
        data.updated_at = data.created_at
        
        cursor.execute('''
            INSERT INTO user_data (title, content, category, tags, metadata, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            data.title,
            data.content,
            data.category,
            json.dumps(data.tags),
            json.dumps(data.metadata),
            data.created_at,
            data.updated_at
        ))
        
        data_id = cursor.lastrowid
        
        # Update search index
        indexed_text = f"{data.title} {data.content} {' '.join(data.tags)}"
        cursor.execute('INSERT INTO search_index (data_id, indexed_text) VALUES (?, ?)',
                      (data_id, indexed_text))
        
        # Try to update FTS index
        try:
            cursor.execute('INSERT INTO fts_data (title, content, tags) VALUES (?, ?, ?)',
                          (data.title, data.content, ' '.join(data.tags)))
        except:
            pass
        
        conn.commit()
        conn.close()
        
        return data_id
    
    def get_data(self, data_id: int) -> Optional[UserData]:
        """
        Retrieve a data entry by ID
        
        Args:
            data_id: ID of the entry to retrieve
            
        Returns:
            UserData object or None if not found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM user_data WHERE id = ?', (data_id,))
        row = cursor.fetchone()
        
        conn.close()
        
        if row:
            return UserData(
                id=row[0],
                title=row[1],
                content=row[2],
                category=row[3],
                tags=json.loads(row[4]),
                metadata=json.loads(row[5]),
                created_at=row[6],
                updated_at=row[7]
            )
        return None
    
    def update_data(self, data_id: int, **kwargs) -> bool:
        """
        Update an existing data entry
        
        Args:
            data_id: ID of the entry to update
            **kwargs: Fields to update (title, content, category, tags, metadata)
            
        Returns:
            True if updated successfully, False otherwise
        """
        allowed_fields = ['title', 'content', 'category', 'tags', 'metadata']
        if not any(k in allowed_fields for k in kwargs.keys()):
            return False
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        update_fields = []
        values = []
        
        for field, value in kwargs.items():
            if field in allowed_fields:
                if field in ['tags', 'metadata']:
                    update_fields.append(f"{field} = ?")
                    values.append(json.dumps(value))
                else:
                    update_fields.append(f"{field} = ?")
                    values.append(value)
        
        if not update_fields:
            conn.close()
            return False
        
        values.append(data_id)
        values.append(datetime.now().isoformat())
        
        query = f"UPDATE user_data SET {', '.join(update_fields)}, updated_at = ? WHERE id = ?"
        cursor.execute(query, values)
        
        # Update search index
        cursor.execute('DELETE FROM search_index WHERE data_id = ?', (data_id,))
        
        # Get updated data for re-indexing
        cursor.execute('SELECT title, content, tags FROM user_data WHERE id = ?', (data_id,))
        row = cursor.fetchone()
        if row:
            indexed_text = f"{row[0]} {row[1]} {row[2]}"
            cursor.execute('INSERT INTO search_index (data_id, indexed_text) VALUES (?, ?)',
                          (data_id, indexed_text))
        
        conn.commit()
        conn.close()
        
        return True
    
    def delete_data(self, data_id: int) -> bool:
        """
        Delete a data entry
        
        Args:
            data_id: ID of the entry to delete
            
        Returns:
            True if deleted successfully, False otherwise
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM user_data WHERE id = ?', (data_id,))
        cursor.execute('DELETE FROM search_index WHERE data_id = ?', (data_id,))
        
        try:
            cursor.execute('DELETE FROM fts_data WHERE rowid = ?', (data_id,))
        except:
            pass
        
        conn.commit()
        conn.close()
        
        return True
    
    def search(self, query: str, limit: int = 10, category: Optional[str] = None) -> List[UserData]:
        """
        Search for data entries
        
        Args:
            query: Search query
            limit: Maximum number of results
            category: Optional category filter
            
        Returns:
            List of matching UserData objects
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Try FTS search first
        results = []
        try:
            if category:
                cursor.execute('''
                    SELECT id FROM fts_data 
                    WHERE fts_data MATCH ? AND category = ?
                    LIMIT ?
                ''', (query, category, limit))
            else:
                cursor.execute('''
                    SELECT id FROM fts_data 
                    WHERE fts_data MATCH ?
                    LIMIT ?
                ''', (query, limit))
            
            rows = cursor.fetchall()
            results = [row[0] for row in rows]
        except sqlite3.OperationalError:
            # FTS not available, use LIKE search
            search_term = f"%{query}%"
            if category:
                cursor.execute('''
                    SELECT id FROM user_data 
                    WHERE (title LIKE ? OR content LIKE ? OR tags LIKE ?) AND category = ?
                    LIMIT ?
                ''', (search_term, search_term, search_term, category, limit))
            else:
                cursor.execute('''
                    SELECT id FROM user_data 
                    WHERE title LIKE ? OR content LIKE ? OR tags LIKE ?
                    LIMIT ?
                ''', (search_term, search_term, search_term, limit))
            
            rows = cursor.fetchall()
            results = [row[0] for row in rows]
        
        conn.close()
        
        # Fetch full data for results
        data_entries = []
        for data_id in results:
            data = self.get_data(data_id)
            if data:
                data_entries.append(data)
        
        return data_entries
    
    def get_all_data(self, category: Optional[str] = None) -> List[UserData]:
        """
        Get all data entries
        
        Args:
            category: Optional category filter
            
        Returns:
            List of all UserData objects
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        if category:
            cursor.execute('SELECT * FROM user_data WHERE category = ? ORDER BY updated_at DESC', (category,))
        else:
            cursor.execute('SELECT * FROM user_data ORDER BY updated_at DESC')
        
        rows = cursor.fetchall()
        conn.close()
        
        return [
            UserData(
                id=row[0],
                title=row[1],
                content=row[2],
                category=row[3],
                tags=json.loads(row[4]),
                metadata=json.loads(row[5]),
                created_at=row[6],
                updated_at=row[7]
            )
            for row in rows
        ]
    
    def get_categories(self) -> List[str]:
        """
        Get all unique categories
        
        Returns:
            List of category names
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT DISTINCT category FROM user_data ORDER BY category')
        rows = cursor.fetchall()
        
        conn.close()
        
        return [row[0] for row in rows]
    
    def create_collection(self, name: str, description: str = "") -> int:
        """
        Create a new collection
        
        Args:
            name: Collection name
            description: Collection description
            
        Returns:
            ID of the newly created collection
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO collections (name, description, entry_ids, created_at)
            VALUES (?, ?, ?, ?)
        ''', (name, description, json.dumps([]), datetime.now().isoformat()))
        
        collection_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return collection_id
    
    def add_to_collection(self, collection_id: int, data_id: int) -> bool:
        """
        Add a data entry to a collection
        
        Args:
            collection_id: Collection ID
            data_id: Data entry ID
            
        Returns:
            True if successful
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT entry_ids FROM collections WHERE id = ?', (collection_id,))
        row = cursor.fetchone()
        
        if row:
            entry_ids = json.loads(row[0])
            if data_id not in entry_ids:
                entry_ids.append(data_id)
                cursor.execute('UPDATE collections SET entry_ids = ? WHERE id = ?',
                              (json.dumps(entry_ids), collection_id))
                conn.commit()
        
        conn.close()
        return True
    
    def get_collection(self, collection_id: int) -> Optional[DataCollection]:
        """
        Get a collection by ID
        
        Args:
            collection_id: Collection ID
            
        Returns:
            DataCollection object or None
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM collections WHERE id = ?', (collection_id,))
        row = cursor.fetchone()
        
        if row:
            entry_ids = json.loads(row[3])
            data_entries = [self.get_data(data_id) for data_id in entry_ids if self.get_data(data_id)]
            
            return DataCollection(
                id=row[0],
                name=row[1],
                description=row[2],
                data_entries=data_entries,
                created_at=row[4]
            )
        
        conn.close()
        return None
    
    def bulk_add(self, data_list: List[UserData]) -> List[int]:
        """
        Add multiple data entries at once
        
        Args:
            data_list: List of UserData objects
            
        Returns:
            List of created entry IDs
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        ids = []
        for data in data_list:
            data.created_at = datetime.now().isoformat()
            data.updated_at = data.created_at
            
            cursor.execute('''
                INSERT INTO user_data (title, content, category, tags, metadata, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                data.title,
                data.content,
                data.category,
                json.dumps(data.tags),
                json.dumps(data.metadata),
                data.created_at,
                data.updated_at
            ))
            
            data_id = cursor.lastrowid
            ids.append(data_id)
            
            # Update search index
            indexed_text = f"{data.title} {data.content} {' '.join(data.tags)}"
            cursor.execute('INSERT INTO search_index (data_id, indexed_text) VALUES (?, ?)',
                          (data_id, indexed_text))
        
        conn.commit()
        conn.close()
        
        return ids
    
    def get_stats(self) -> Dict:
        """
        Get database statistics
        
        Returns:
            Dictionary with database stats
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM user_data')
        total_entries = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM collections')
        total_collections = cursor.fetchone()[0]
        
        categories = self.get_categories()
        
        conn.close()
        
        return {
            "total_entries": total_entries,
            "total_collections": total_collections,
            "categories": categories
        }


class UserDataBrain:
    """
    AI-powered user data brain for answering questions based on stored user data
    
    Uses semantic search to find relevant data and AI to generate answers
    """
    
    def __init__(self, groq_api_key: str = "", groq_model: str = "llama-3.1-8b-instant"):
        """
        Initialize the user data brain
        
        Args:
            groq_api_key: Groq API key for AI responses
            groq_model: Groq model to use
        """
        self.groq_api_key = groq_api_key
        self.groq_model = groq_model
        self.user_db = UserDatabase()
    
    def add_user_data(self, title: str, content: str, category: str = "general", 
                     tags: List[str] = None, metadata: Dict = None) -> int:
        """
        Add user data to the database
        
        Args:
            title: Data title
            content: Data content
            category: Category
            tags: List of tags
            metadata: Additional metadata
            
        Returns:
            ID of the created entry
        """
        data = UserData(
            title=title,
            content=content,
            category=category,
            tags=tags or [],
            metadata=metadata or {}
        )
        return self.user_db.add_data(data)
    
    def find_relevant_data(self, query: str, max_results: int = 5) -> List[UserData]:
        """
        Find data relevant to a query
        
        Args:
            query: Search query
            max_results: Maximum results to return
            
        Returns:
            List of relevant UserData objects
        """
        return self.user_db.search(query, limit=max_results)
    
    def answer_question(self, question: str, context_data: List[UserData] = None) -> str:
        """
        Answer a question based on user data
        
        Args:
            question: User question
            context_data: Optional pre-retrieved data
            
        Returns:
            AI-generated answer
        """
        if not context_data:
            context_data = self.find_relevant_data(question, max_results=5)
        
        if not context_data:
            return "I don't have any relevant information in your database to answer this question."
        
        # Build context from retrieved data
        context_parts = []
        for i, data in enumerate(context_data, 1):
            context_parts.append(f"[Data {i}] Title: {data.title}\nCategory: {data.category}\nContent: {data.content}")
        
        context = "\n\n".join(context_parts)
        
        # Generate prompt
        prompt = f"""You are an AI assistant helping answer questions based on the user's stored data.

User's Stored Data:
{context}

User Question: {question}

Instructions:
1. Use the provided data to answer the question
2. If the data doesn't contain enough information, say so
3. Reference which data entry your answer comes from
4. Be concise but helpful

Answer:"""
        
        # Call Groq API if available
        if self.groq_api_key:
            try:
                import requests
                
                response = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.groq_api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.groq_model,
                        "messages": [
                            {"role": "system", "content": "You are a helpful AI assistant."},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.7,
                        "max_tokens": 1024
                    },
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result["choices"][0]["message"]["content"]
                else:
                    print(f"[UserDataBrain] API error: {response.status_code}")
                    
            except Exception as e:
                print(f"[UserDataBrain] Error calling API: {e}")
        
        # Fallback: Simple response without AI
        return self._simple_answer(question, context_data)
    
    def _simple_answer(self, question: str, context_data: List[UserData]) -> str:
        """Generate a simple answer without AI"""
        answer_lines = ["Based on your stored data:"]
        
        for data in context_data:
            answer_lines.append(f"\n• {data.title}: {data.content[:200]}")
        
        return "\n".join(answer_lines)
    
    def get_all_data(self, category: str = None) -> List[UserData]:
        """Get all stored data"""
        return self.user_db.get_all_data(category)
    
    def get_database_stats(self) -> Dict:
        """Get database statistics"""
        return self.user_db.get_stats()


# Global instance
_user_data_brain = None

def get_user_data_brain(groq_api_key: str = "", groq_model: str = "llama-3.1-8b-instant") -> UserDataBrain:
    """Get or create the global user data brain instance"""
    global _user_data_brain
    if _user_data_brain is None:
        _user_data_brain = UserDataBrain(groq_api_key, groq_model)
    return _user_data_brain

def reset_user_data_brain():
    """Reset the global user data brain instance"""
    global _user_data_brain
    _user_data_brain = None
