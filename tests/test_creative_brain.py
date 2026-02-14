"""
Test script for Creative Brain functionality
Tests PowerPoint, Excel, and Word document creation
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from brains import CreativeBrain, DocumentItem

# Your Groq API key (same as in assistant.py)
GROQ_API_KEY = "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"
GROQ_MODEL = "llama-3.1-8b-instant"


def test_creative_brain():
    """Test the creative brain with sample document creation"""
    print("="*70)
    print("IRIS CREATIVE BRAIN TEST")
    print("="*70)
    
    # Initialize creative brain
    creative = CreativeBrain(GROQ_API_KEY, GROQ_MODEL)
    
    print("\nTesting document creation capabilities...")
    print("-"*70)
    
    # Test 1: Image finding
    print("\n1. Testing image finding...")
    images = creative.find_images("artificial intelligence", num_images=2)
    print(f"   Found {len(images)} images")
    for i, img in enumerate(images[:2], 1):
        print(f"   {i}. {img[:60]}...")
    
    # Test 2: Create sample presentation
    print("\n2. Creating sample presentation...")
    sample_items = [
        DocumentItem(
            title="Introduction to AI",
            content="Artificial Intelligence is transforming the world",
            sub_title="Welcome",
            bullet_points=[
                "AI is the future of technology",
                "Machine learning powers modern AI",
                "Deep learning enables complex patterns"
            ],
            image_url=images[0] if images else None
        ),
        DocumentItem(
            title="Applications of AI",
            content="AI is used in various industries",
            sub_title="Use Cases",
            bullet_points=[
                "Healthcare: Diagnosis and treatment",
                "Finance: Fraud detection and trading",
                "Transportation: Autonomous vehicles"
            ],
            image_url=images[1] if len(images) > 1 else None
        ),
        DocumentItem(
            title="Future of AI",
            content="The future looks promising",
            sub_title="What's Next",
            bullet_points=[
                "More personalized AI assistants",
                "Better natural language processing",
                "Ethical AI development"
            ]
        )
    ]
    
    ppt_path = creative.create_presentation(
        "Artificial Intelligence Overview",
        sample_items,
        "test_ai_presentation.pptx"
    )
    print(f"   Created: {ppt_path}")
    
    # Test 3: Create sample spreadsheet
    print("\n3. Creating sample spreadsheet...")
    xlsx_path = creative.create_spreadsheet(
        "AI Technology Comparison",
        ["Technology", "Type", "Application", "Year Introduced", "Adoption Rate"],
        [
            ["Machine Learning", "Supervised Learning", "Image Recognition", "1959", "85%"],
            ["Deep Learning", "Neural Networks", "Natural Language", "2012", "78%"],
            ["Reinforcement Learning", "Trial & Error", "Game Playing", "2016", "65%"],
            ["Computer Vision", "Image Processing", "Medical Imaging", "2010", "72%"],
            ["NLP", "Language Models", "Chatbots", "2018", "90%"]
        ],
        "test_ai_data.xlsx"
    )
    print(f"   Created: {xlsx_path}")
    
    # Test 4: Create sample document
    print("\n4. Creating sample document...")
    doc_content = """# Artificial Intelligence Report

## Executive Summary
This report provides an overview of artificial intelligence and its applications.

## Introduction
Artificial Intelligence (AI) refers to the simulation of human intelligence in machines.

## Key Technologies
- Machine Learning: Algorithms that learn from data
- Deep Learning: Neural networks with multiple layers
- Natural Language Processing: Understanding human language
- Computer Vision: Interpreting visual data

## Applications
### Healthcare
AI helps in diagnosis, drug discovery, and personalized medicine.

### Finance
AI is used for fraud detection, algorithmic trading, and risk assessment.

### Transportation
Self-driving cars and traffic optimization are key applications.

## Conclusion
AI continues to evolve and will play a major role in shaping the future.
"""
    
    docx_path = creative.create_document(
        "Artificial Intelligence Report",
        doc_content,
        "test_ai_report.docx"
    )
    print(f"   Created: {docx_path}")
    
    # Test 5: Create presentation from search (if API key available)
    if GROQ_API_KEY:
        print("\n5. Creating presentation from web search...")
        search_ppt_path = creative.create_presentation_from_search(
            "Climate Change Overview",
            "test_climate_search.pptx"
        )
        print(f"   Created: {search_ppt_path}")
    
    print("\n" + "="*70)
    print("TEST COMPLETE")
    print("="*70)
    print("\nCreated files:")
    print("- test_ai_presentation.pptx")
    print("- test_ai_data.xlsx")
    print("- test_ai_report.docx")
    if GROQ_API_KEY:
        print("- test_climate_search.pptx")
    print("\nNote: Install required packages for full functionality:")
    print("  pip install python-pptx openpyxl python-docx")


if __name__ == "__main__":
    try:
        test_creative_brain()
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user.")
    except Exception as e:
        print(f"\n\nError during testing: {e}")
        import traceback
        traceback.print_exc()
