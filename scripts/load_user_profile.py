"""
Load Prince's profile data into the user database
"""

import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from brains.user_db import UserDataBrain

def load_prince_profile():
    """Load Prince's profile data into the database"""
    brain = UserDataBrain()
    
    # Clear existing data for a fresh start
    print("Clearing existing data...")
    all_data = brain.get_all_data()
    from brains.user_db import UserDatabase
    db = UserDatabase()
    for data in all_data:
        db.delete_data(data.id)
    
    print("Adding profile data...")
    
    entries_added = 0
    
    # Basic Profile
    brain.add_user_data(
        title="Basic Profile",
        content="Name: Prince Meher. Age: 15 years old. Location: India. Student. Builder mindset - prefers building over just using technology.",
        category="profile",
        tags=["profile", "basic", "identity"]
    )
    
    # AI Assistant Development
    brain.add_user_data(
        title="AI Assistant Project (IRIS)",
        content="Building own AI assistant similar to 'Iris' system. Goals: powerful, real-time, intelligent. Wants it to challenge assumptions rather than flatter. Prefers logical reasoning and truth over comfort. Sees AI as intellectual sparring partner.",
        category="projects",
        tags=["AI", "assistant", "IRIS", "development"]
    )
    
    # Technical Interests
    brain.add_user_data(
        title="Technical Interests",
        content="Focus areas: AI assistant development, object detection, real-time environmental awareness. Wants AI to: see through camera, understand screen content, analyze surroundings. Interested in self-hosted models and low-resource hardware optimization. UI: designing draggable persistent overlay bar with status indicators (idle, listening, processing, speaking) and controls for mic, camera, screen sharing.",
        category="interests",
        tags=["technical", "AI", "object-detection", "real-time", "computer-vision", "UI", "overlay"]
    )
    
    # Work Style & Values
    brain.add_user_data(
        title="Work Style & Values",
        content="Introvert but strategic thinker. Execution-focused and takes initiative. Resource-conscious: has 4GB RAM PC, very cost-conscious. Prefers free, unlimited, real-time solutions. Dislikes artificial limits and recurring payments. Values efficiency and one-click/streamlined execution.",
        category="preferences",
        tags=["work-style", "values", "constraints", "efficiency", "free-tools"]
    )
    
    # Creative Work
    brain.add_user_data(
        title="Cinematic Video Projects",
        content="Uses Samsung S21 FE and Samsung S24 FE. Uses Blackmagic Camera app. Prefers horizontal format and slow motion for cinematic effect. Interested in LUT selection and visual storytelling. Films religious/puja events. Thinks strategically about real-life opportunities for content creation. Combines traditional and modern aesthetics (scroll animations, clay/Lippan-style elements).",
        category="creative",
        tags=["video", "cinematic", "filmmaking", "Samsung", "Blackmagic", "LUT", "storytelling"]
    )
    
    # Long-term Goals
    brain.add_user_data(
        title="Long-term Goals",
        content="Master marketing using AI and grow own brand. Interested in automation, leverage, and scalable systems. Tension between wanting powerful systems and resource constraints. AI assistant should help make strategic trade-offs instead of reinforcing 'free and unlimited' preference blindly.",
        category="goals",
        tags=["marketing", "brand", "automation", "scaling", "long-term"]
    )
    
    # Undefined Areas
    brain.add_user_data(
        title="Undefined Areas (Do Not Assume)",
        content="Exact long-term career goal NOT defined. Academic strengths NOT explicitly defined. Programming level NOT explicitly defined. AI assistant should NOT assume these - only update when explicitly provided. Should evolve with Prince over time rather than locking into fixed identity.",
        category="notes",
        tags=["undefined", "assumptions", "flexible", "evolving"]
    )
    
    # Hardware Resources
    brain.add_user_data(
        title="Hardware Resources",
        content="Primary PC: 4GB RAM. Devices: Samsung S21 FE, Samsung S24 FE. Very limited hardware resources - needs optimization for low-resource environments.",
        category="resources",
        tags=["hardware", "PC", "4GB-RAM", "Samsung", "mobile"]
    )
    
    # API Preferences
    brain.add_user_data(
        title="API & Tool Preferences",
        content="Actively seeks: Free APIs, unlimited LLMs, free image generation, free PPT creation tools. Dislikes: Recurring payments, artificial rate limits, paid subscriptions. Wants: Real-time capabilities, no limits, self-hosted solutions.",
        category="preferences",
        tags=["APIs", "LLM", "free-tools", "no-limits", "self-hosted"]
    )
    
    # Display Stats
    stats = brain.get_database_stats()
    print(f"\n[OK] Profile loaded successfully!")
    print(f"Total entries: {stats['total_entries']}")
    print(f"Categories: {', '.join(stats['categories'])}")
    
    return True

if __name__ == "__main__":
    load_prince_profile()
