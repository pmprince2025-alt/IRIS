"""
Creative Brain Module for IRIS AI Assistant
Handles creation of PowerPoint, Excel, and Word documents with internet-sourced visuals
"""

import os
import json
import requests
import time
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass
from urllib.parse import quote, urlencode

# Import search brain for data
try:
    from .search_brain import SearchBrain, SearchResult, get_search_brain
    SEARCH_BRAIN_AVAILABLE = True
except ImportError:
    SEARCH_BRAIN_AVAILABLE = False
    SearchBrain = None


@dataclass
class DocumentItem:
    """Represents an item for document creation"""
    title: str
    content: str
    image_url: Optional[str] = None
    bullet_points: Optional[List[str]] = None
    sub_title: Optional[str] = None


class CreativeBrain:
    """
    Creative brain for generating documents (PPT, Excel, Word)
    Uses search brain data and internet images for visual content
    """
    
    def __init__(self, groq_api_key: str = "", groq_model: str = "llama-3.1-8b-instant"):
        self.groq_api_key = groq_api_key
        self.groq_model = groq_model
        self.search_brain = None
        
        # Image search configuration (using free sources)
        self.image_sources = [
            "unsplash",
            "pixabay",
            "pexels"
        ]
        
        # Try to initialize search brain
        if SEARCH_BRAIN_AVAILABLE and groq_api_key:
            self.search_brain = get_search_brain(groq_api_key, groq_model)
    
    def set_search_brain(self, search_brain: SearchBrain):
        """Set the search brain instance"""
        self.search_brain = search_brain
    
    def search_for_content(self, query: str, max_results: int = 5) -> Tuple[List[SearchResult], str]:
        """
        Search for content using the search brain
        
        Args:
            query: Search query
            max_results: Maximum number of results
            
        Returns:
            Tuple of (search_results, ai_summary)
        """
        if not self.search_brain:
            if SEARCH_BRAIN_AVAILABLE:
                self.search_brain = get_search_brain(self.groq_api_key, self.groq_model)
        
        if self.search_brain:
            return self.search_brain.search(query, max_results)
        else:
            return [], "Search brain not available"
    
    def find_images(self, query: str, num_images: int = 3) -> List[str]:
        """
        Find relevant images from the internet
        
        Args:
            query: Image search query
            num_images: Number of images to find
            
        Returns:
            List of image URLs
        """
        image_urls = []
        
        try:
            # Try Unsplash API (free tier available)
            unsplash_key = os.getenv("UNSPLASH_ACCESS_KEY", "")
            if unsplash_key:
                url = "https://api.unsplash.com/search/photos"
                params = {
                    "query": query,
                    "per_page": num_images,
                    "orientation": "landscape"
                }
                headers = {
                    "Authorization": f"Client-ID {unsplash_key}"
                }
                
                response = requests.get(url, params=params, headers=headers, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    for photo in data.get("results", [])[:num_images]:
                        image_urls.append(photo.get("urls", {}).get("regular", ""))
            
            # If no Unsplash results, try Pixabay
            if not image_urls:
                pixabay_key = os.getenv("PIXABAY_API_KEY", "")
                if pixabay_key:
                    url = "https://pixabay.com/api/"
                    params = {
                        "q": query,
                        "per_page": num_images,
                        "orientation": "horizontal"
                    }
                    
                    response = requests.get(url, params=params, timeout=10)
                    
                    if response.status_code == 200:
                        data = response.json()
                        for hit in data.get("hits", [])[:num_images]:
                            image_urls.append(hit.get("largeImageURL", ""))
            
            # Fallback: Use placeholder images with text
            if not image_urls:
                for i in range(num_images):
                    # Create a placeholder URL that can be used
                    placeholder_url = f"https://via.placeholder.com/800x400?text={quote(query)}"
                    image_urls.append(placeholder_url)
        
        except Exception as e:
            print(f"[CreativeBrain] Error finding images: {e}")
            # Fallback to placeholder images
            for i in range(num_images):
                image_urls.append(f"https://via.placeholder.com/800x400?text={quote(query)}")
        
        return image_urls[:num_images]
    
    def create_presentation(self, topic: str, items: List[DocumentItem], 
                           output_path: str = "presentation.pptx",
                           include_images: bool = True) -> str:
        """
        Create a PowerPoint presentation
        
        Args:
            topic: Presentation topic/title
            items: List of DocumentItem objects for slides
            output_path: Output file path
            include_images: Whether to include images from internet
            
        Returns:
            Path to created presentation
        """
        try:
            from pptx import Presentation
            from pptx.util import Inches, Pt
            from pptx.dml.color import RgbColor
            from pptx.enum.text import PP_ALIGN
            from pptx.enum.shapes import MSO_SHAPE
        except ImportError:
            print("[CreativeBrain] python-pptx not installed. Install with: pip install python-pptx")
            return ""
        
        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)
        
        # Title slide
        title_slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(title_slide_layout)
        
        title = slide.shapes.title
        subtitle = slide.placeholders[1]
        
        title.text = topic
        subtitle.text = f"Generated by IRIS AI Assistant\n{datetime.now().strftime('%B %d, %Y')}"
        
        # Content slides
        for i, item in enumerate(items):
            # Choose appropriate layout
            if item.image_url and include_images:
                layout = prs.slide_layouts[1]  # Title and Content layout
            else:
                layout = prs.slide_layouts[1]
            
            slide = prs.slides.add_slide(layout)
            
            # Set title
            title = slide.shapes.title
            title.text = item.title
            
            # Set content
            content = slide.placeholders[1]
            text_frame = content.text_frame
            text_frame.clear()
            
            if item.sub_title:
                p = text_frame.add_paragraph()
                p.text = item.sub_title
                p.font.bold = True
                p.font.size = Pt(18)
                p.level = 0
            
            # Add bullet points
            if item.bullet_points:
                for point in item.bullet_points[:5]:  # Limit to 5 points
                    p = text_frame.add_paragraph()
                    p.text = point
                    p.level = 1
                    p.font.size = Pt(16)
            
            # Add main content
            if item.content:
                p = text_frame.add_paragraph()
                p.text = item.content
                p.level = 1
                p.font.size = Pt(14)
            
            # Add image if available
            if item.image_url and include_images:
                try:
                    # Download image
                    img_response = requests.get(item.image_url, timeout=10)
                    if img_response.status_code == 200:
                        img_path = f"temp_image_{i}.jpg"
                        with open(img_path, "wb") as f:
                            f.write(img_response.content)
                        
                        # Add to slide
                        left = Inches(9)
                        top = Inches(2)
                        width = Inches(4)
                        height = Inches(3)
                        
                        slide.shapes.add_picture(img_path, left, top, width, height)
                        
                        # Clean up
                        os.remove(img_path)
                except Exception as e:
                    print(f"[CreativeBrain] Error adding image: {e}")
        
        # Save presentation
        prs.save(output_path)
        print(f"[CreativeBrain] Presentation saved to: {output_path}")
        
        return output_path
    
    def create_spreadsheet(self, title: str, headers: List[str], 
                          data: List[List], output_path: str = "spreadsheet.xlsx") -> str:
        """
        Create an Excel spreadsheet
        
        Args:
            title: Spreadsheet title
            headers: Column headers
            data: Row data
            output_path: Output file path
            
        Returns:
            Path to created spreadsheet
        """
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError:
            print("[CreativeBrain] openpyxl not installed. Install with: pip install openpyxl")
            return ""
        
        wb = Workbook()
        ws = wb.active
        ws.title = title[:31] if len(title) > 31 else title  # Excel sheet name limit
        
        # Title in first cell
        ws['A1'] = title
        ws['A1'].font = Font(bold=True, size=16)
        ws.merge_cells('A1:' + get_column_letter(len(headers)) + '1')
        ws['A1'].alignment = Alignment(horizontal='center')
        
        # Headers
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
        
        # Data rows
        for row_idx, row_data in enumerate(data, 4):
            for col_idx, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = Alignment(horizontal='left')
        
        # Adjust column widths
        for col in range(1, len(headers) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 20
        
        # Save spreadsheet
        wb.save(output_path)
        print(f"[CreativeBrain] Spreadsheet saved to: {output_path}")
        
        return output_path
    
    def create_document(self, title: str, content: str, 
                       output_path: str = "document.docx") -> str:
        """
        Create a Word document
        
        Args:
            title: Document title
            content: Document content
            output_path: Output file path
            
        Returns:
            Path to created document
        """
        try:
            from docx import Document
            from docx.shared import Pt, Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            from docx.enum.style import WD_STYLE_TYPE
        except ImportError:
            print("[CreativeBrain] python-docx not installed. Install with: pip install python-docx")
            return ""
        
        doc = Document()
        
        # Title
        title_para = doc.add_heading(title, 0)
        title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # Metadata
        doc.add_paragraph(f"Generated by IRIS AI Assistant")
        doc.add_paragraph(f"Date: {datetime.now().strftime('%B %d, %Y')}")
        doc.add_paragraph()  # Spacer
        
        # Parse content into structured format
        lines = content.split('\n')
        current_paragraph = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Check for headings
            if line.startswith('#'):
                level = len(line) - len(line.lstrip('#'))
                heading_text = line.lstrip('#').strip()
                doc.add_heading(heading_text, level=min(level, 4))
            
            # Check for bullet points
            elif line.startswith(('•', '-', '*', '1.', '2.', '3.')):
                doc.add_paragraph(line, style='List Bullet')
            
            # Regular paragraph
            else:
                doc.add_paragraph(line)
        
        # Save document
        doc.save(output_path)
        print(f"[CreativeBrain] Document saved to: {output_path}")
        
        return output_path
    
    def create_presentation_from_search(self, topic: str, output_path: str = "presentation.pptx") -> str:
        """
        Create a presentation by searching for content
        
        Args:
            topic: Presentation topic
            output_path: Output file path
            
        Returns:
            Path to created presentation
        """
        # Search for content
        search_results, summary = self.search_for_content(topic, max_results=5)
        
        if not search_results:
            # Create basic presentation if no results
            items = [DocumentItem(
                title=topic,
                content="No search results available.",
                bullet_points=["Please try again with a different topic"]
            )]
        else:
            # Create items from search results
            items = []
            
            for result in search_results[:5]:
                # Find relevant image
                image_urls = self.find_images(result.title, 1)
                image_url = image_urls[0] if image_urls else None
                
                items.append(DocumentItem(
                    title=result.title,
                    content=result.snippet[:200] + "..." if len(result.snippet) > 200 else result.snippet,
                    sub_title=f"Source: {result.source}",
                    image_url=image_url,
                    bullet_points=[
                        f"Link: {result.link[:50]}..." if len(result.link) > 50 else f"Link: {result.link}",
                        f"Relevance Score: {result.relevance_score:.2f}"
                    ]
                ))
        
        # Create presentation
        return self.create_presentation(topic, items, output_path)
    
    def create_report_document(self, topic: str, output_path: str = "report.docx") -> str:
        """
        Create a comprehensive Word document report
        
        Args:
            topic: Report topic
            output_path: Output file path
            
        Returns:
            Path to created document
        """
        # Search for content
        search_results, summary = self.search_for_content(topic, max_results=10)
        
        if not search_results:
            content = f"# {topic}\n\nNo search results available."
        else:
            # Build structured content
            content_lines = []
            
            content_lines.append(f"# {topic}")
            content_lines.append("")
            content_lines.append(f"Generated: {datetime.now().strftime('%B %d, %Y')}")
            content_lines.append("")
            
            content_lines.append(f"## Summary")
            content_lines.append("")
            content_lines.append(summary if summary else "No summary available.")
            content_lines.append("")
            
            content_lines.append(f"## Key Findings")
            content_lines.append("")
            
            for i, result in enumerate(search_results[:5], 1):
                content_lines.append(f"### {i}. {result.title}")
                content_lines.append(f"**Source:** {result.source}")
                content_lines.append("")
                content_lines.append(result.snippet)
                content_lines.append("")
                content_lines.append(f"[Link to source]({result.link})")
                content_lines.append("")
            
            content_lines.append("## Conclusion")
            content_lines.append("This report was generated by IRIS AI Assistant using data from multiple sources.")
            
            content = '\n'.join(content_lines)
        
        return self.create_document(topic, content, output_path)
    
    def create_data_spreadsheet(self, topic: str, output_path: str = "data.xlsx") -> str:
        """
        Create a data spreadsheet from search results
        
        Args:
            topic: Data topic
            output_path: Output file path
            
        Returns:
            Path to created spreadsheet
        """
        search_results, summary = self.search_for_content(topic, max_results=10)
        
        if not search_results:
            return self.create_spreadsheet(
                topic,
                ["Topic", "Data"],
                [[topic, "No data available"]]
            )
        
        # Prepare data
        headers = ["Title", "Source", "Snippet", "Link", "Relevance Score"]
        data = []
        
        for result in search_results:
            data.append([
                result.title[:50] + "..." if len(result.title) > 50 else result.title,
                result.source,
                result.snippet[:100] + "..." if len(result.snippet) > 100 else result.snippet,
                result.link[:50] + "..." if len(result.link) > 50 else result.link,
                str(result.relevance_score)
            ])
        
        return self.create_spreadsheet(topic, headers, data, output_path)


# Global instance for easy import
_creative_brain_instance = None

def get_creative_brain(groq_api_key: str = "", groq_model: str = "llama-3.1-8b-instant") -> Optional[CreativeBrain]:
    """Get or create creative brain instance"""
    global _creative_brain_instance
    if _creative_brain_instance is None:
        _creative_brain_instance = CreativeBrain(groq_api_key, groq_model)
    return _creative_brain_instance

def reset_creative_brain():
    """Reset the global creative brain instance"""
    global _creative_brain_instance
    _creative_brain_instance = None


# Example usage and testing
if __name__ == "__main__":
    import os
    
    # Initialize
    api_key = os.getenv("GROQ_API_KEY", "")
    creative = CreativeBrain(api_key)
    
    # Example: Create a presentation
    print("=" * 60)
    print("Testing Creative Brain")
    print("=" * 60)
    
    # Test with sample data
    sample_items = [
        DocumentItem(
            title="Introduction",
            content="This is a sample presentation created by IRIS",
            sub_title="Welcome",
            bullet_points=["Point 1", "Point 2", "Point 3"],
            image_url="https://via.placeholder.com/800x400?text=Introduction"
        ),
        DocumentItem(
            title="Main Topic",
            content="Detailed information about the main topic",
            sub_title="Core Content",
            bullet_points=["Detail 1", "Detail 2", "Detail 3"],
            image_url="https://via.placeholder.com/800x400?text=Main+Topic"
        ),
        DocumentItem(
            title="Conclusion",
            content="Summary and key takeaways",
            sub_title="Final Thoughts",
            bullet_points=["Summary", "Next Steps", "References"]
        )
    ]
    
    # Create presentations
    print("\n1. Creating sample presentation...")
    creative.create_presentation("Sample Presentation", sample_items, "sample_presentation.pptx")
    
    print("\n2. Creating sample spreadsheet...")
    creative.create_spreadsheet(
        "Sample Data",
        ["Name", "Age", "City", "Country"],
        [
            ["John Doe", "30", "New York", "USA"],
            ["Jane Smith", "25", "London", "UK"],
            ["Bob Johnson", "35", "Paris", "France"]
        ],
        "sample_spreadsheet.xlsx"
    )
    
    print("\n3. Creating sample document...")
    creative.create_document(
        "Sample Document",
        """# Sample Document
        
This is a sample document created by IRIS AI Assistant.

## Introduction
Welcome to the sample document demonstrating the capabilities of the Creative Brain module.

## Key Features
- PowerPoint creation
- Excel spreadsheet creation
- Word document creation
- Internet image integration

## Conclusion
The Creative Brain module provides comprehensive document generation capabilities.""",
        "sample_document.docx"
    )
    
    print("\n" + "=" * 60)
    print("Test completed! Files created:")
    print("- sample_presentation.pptx")
    print("- sample_spreadsheet.xlsx")
    print("- sample_document.docx")
    print("=" * 60)
