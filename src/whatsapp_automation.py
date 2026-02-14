import pyautogui
import time
import subprocess
import os
import webbrowser

# Contact mapping - Add your contacts here
CONTACTS = {
    "mom": "9556994620",
    "dad": "",  # Add your dad's number
    "brother": "",  # Add your brother's number
    "sister": "",  # Add your sister's number
}

def open_whatsapp_desktop():
    """Open WhatsApp Desktop app by searching in Windows search"""
    try:
        print("[WhatsApp] Opening WhatsApp Desktop app...")
        
        # Press Windows key to open search
        pyautogui.keyDown('win')
        pyautogui.keyUp('win')
        time.sleep(0.5)
        
        # Type "whatsapp" in search
        pyautogui.typewrite("whatsapp", interval=0.01)
        time.sleep(1.5)  # Wait for search results
        
        # Press Enter to open the app
        pyautogui.press('enter')
        time.sleep(5)  # Wait for WhatsApp to open
        
        print("[WhatsApp] WhatsApp Desktop opened successfully")
        return True
        
    except Exception as e:
        print(f"[WhatsApp] Error opening WhatsApp Desktop: {e}")
        # Fallback to web version
        print("[WhatsApp] Falling back to WhatsApp Web...")
        return open_whatsapp_web()

def open_whatsapp_web():
    """Open WhatsApp Web in default browser (fallback)"""
    try:
        print("[WhatsApp] Opening WhatsApp Web...")
        webbrowser.open("https://web.whatsapp.com")
        time.sleep(5)
        return True
    except Exception as e:
        print(f"[WhatsApp] Error opening WhatsApp Web: {e}")
        return False

def click_search_box():
    """Click on the search box in WhatsApp Desktop"""
    try:
        screen_width, screen_height = pyautogui.size()
        
        # In WhatsApp Desktop, search box is typically on the left side
        # Around 15-20% from left, 15-20% from top
        search_x = int(screen_width * 0.15)
        search_y = int(screen_height * 0.20)
        
        print(f"[WhatsApp] Clicking search box at ({search_x}, {search_y})")
        pyautogui.click(search_x, search_y)
        time.sleep(0.5)
        return True
    except Exception as e:
        print(f"[WhatsApp] Error clicking search box: {e}")
        return False

def search_contact(contact_name_or_number):
    """Search for a contact in WhatsApp Desktop"""
    try:
        # Check if it's a contact name
        contact_lower = contact_name_or_number.lower()
        if contact_lower in CONTACTS:
            number = CONTACTS[contact_lower]
            print(f"[WhatsApp] Found contact '{contact_name_or_number}' -> {number}")
        else:
            # Treat it as a phone number
            number = contact_name_or_number
            print(f"[WhatsApp] Using number: {number}")
        
        # Wait for WhatsApp to fully load
        print("[WhatsApp] Waiting for WhatsApp to load...")
        time.sleep(8)
        
        # Click on search box
        if not click_search_box():
            return False
        
        # Clear any existing text
        pyautogui.hotkey('ctrl', 'a')
        pyautogui.press('delete')
        time.sleep(0.3)
        
        # Type the number or name
        search_text = number if number else contact_name_or_number
        print(f"[WhatsApp] Typing in search: {search_text}")
        pyautogui.typewrite(search_text, interval=0.05)
        time.sleep(3)  # Wait for search results
        
        # Click on the first result (below the search box)
        screen_width, screen_height = pyautogui.size()
        result_x = int(screen_width * 0.15)
        result_y = int(screen_height * 0.32)  # First result typically appears here
        
        print(f"[WhatsApp] Clicking first result at ({result_x}, {result_y})")
        pyautogui.click(result_x, result_y)
        time.sleep(2)
        
        return True
    except Exception as e:
        print(f"[WhatsApp] Error searching contact: {e}")
        return False

def click_message_box():
    """Click on the message input box in WhatsApp Desktop"""
    try:
        screen_width, screen_height = pyautogui.size()
        
        # In WhatsApp Desktop, message box is typically at the bottom
        # Around 60-70% from left, 92-95% from top
        message_x = int(screen_width * 0.60)
        message_y = int(screen_height * 0.94)
        
        print(f"[WhatsApp] Clicking message box at ({message_x}, {message_y})")
        pyautogui.click(message_x, message_y)
        time.sleep(0.5)
        return True
    except Exception as e:
        print(f"[WhatsApp] Error clicking message box: {e}")
        return False

def type_and_send_message(message):
    """Type and send a message in WhatsApp Desktop"""
    try:
        # Click on message input area
        if not click_message_box():
            return False
        
        # Type the message
        print(f"[WhatsApp] Typing message: {message}")
        pyautogui.typewrite(message, interval=0.01)
        time.sleep(0.5)
        
        # Send the message (Press Enter)
        print("[WhatsApp] Sending message...")
        pyautogui.press('enter')
        time.sleep(1)
        
        return True
    except Exception as e:
        print(f"[WhatsApp] Error sending message: {e}")
        return False

def send_whatsapp_message(contact_name, message):
    """Complete workflow: Open WhatsApp Desktop, search contact, and send message"""
    try:
        print(f"[WhatsApp] Starting message to {contact_name}...")
        
        # Step 1: Open WhatsApp Desktop
        if not open_whatsapp_desktop():
            return "Failed to open WhatsApp"
        
        # Step 2: Search for contact
        if not search_contact(contact_name):
            return f"Failed to find contact {contact_name}"
        
        # Step 3: Type and send message
        if not type_and_send_message(message):
            return "Failed to send message"
        
        return f"Message sent to {contact_name} successfully!"
        
    except Exception as e:
        print(f"[WhatsApp] Error in send_whatsapp_message: {e}")
        return f"Error sending message: {e}"

def get_contact_number(contact_name):
    """Get phone number for a contact name"""
    contact_lower = contact_name.lower()
    if contact_lower in CONTACTS:
        return CONTACTS[contact_lower]
    return None

def add_contact(name, number):
    """Add a new contact to the mapping"""
    CONTACTS[name.lower()] = number
    return f"Added contact: {name} -> {number}"

def list_contacts():
    """List all saved contacts"""
    if not CONTACTS:
        return "No contacts saved yet."
    contact_list = ", ".join([f"{name}: {number}" for name, number in CONTACTS.items() if number])
    return f"Saved contacts: {contact_list}"

# Alias for backward compatibility
open_whatsapp = open_whatsapp_desktop
