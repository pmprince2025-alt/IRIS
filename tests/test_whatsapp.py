"""
WhatsApp Automation Test Script for IRIS

This script tests the WhatsApp automation functionality.
Run this to verify the setup is working correctly.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from src.whatsapp_automation import (
    CONTACTS, 
    open_whatsapp, 
    search_contact, 
    type_and_send_message,
    add_contact,
    list_contacts
)

def test_add_contacts():
    """Test adding contacts"""
    print("\n=== Testing Add Contacts ===")
    print(add_contact("mom", "9556994620"))
    print(add_contact("dad", "9876543210"))
    print("\nContact list:")
    print(list_contacts())

def test_whatsapp_flow():
    """Test the complete WhatsApp flow"""
    print("\n=== Testing WhatsApp Automation ===")
    print("This test will:")
    print("1. Open WhatsApp Web in your browser")
    print("2. Search for the contact 'mom' (9556994620)")
    print("3. Wait for you to type a test message")
    print("\nPress Ctrl+C to cancel, or wait 5 seconds to continue...")
    
    try:
        time.sleep(5)
        
        # Step 1: Open WhatsApp
        print("\n1. Opening WhatsApp Web...")
        if open_whatsapp():
            print("✓ WhatsApp Web opened successfully")
        else:
            print("✗ Failed to open WhatsApp Web")
            return
        
        # Step 2: Search for contact
        print("\n2. Searching for contact 'mom'...")
        if search_contact("mom"):
            print("✓ Contact search completed")
        else:
            print("✗ Failed to search contact")
            return
        
        # Step 3: Type and send message
        print("\n3. Type your test message in the console:")
        test_message = input("Enter test message: ")
        
        if test_message:
            print(f"Sending: '{test_message}'")
            if type_and_send_message(test_message):
                print("✓ Message sent successfully!")
            else:
                print("✗ Failed to send message")
        else:
            print("No message entered, skipping send.")
        
        print("\n=== Test Complete ===")
        print("Check your WhatsApp Web to verify the message was sent!")
        
    except KeyboardInterrupt:
        print("\n\nTest cancelled by user.")
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")

def show_usage():
    """Show how to use WhatsApp automation in IRIS"""
    print("\n" + "="*60)
    print("WHATSAPP AUTOMATION USAGE GUIDE")
    print("="*60)
    print("\nAvailable Commands:")
    print("1. 'send a message to [contact name]'")
    print("   Example: 'send a message to mom'")
    print("   Example: 'send a message to 9556994620'")
    print("\n2. 'send message to [contact name]'")
    print("   Example: 'send message to dad'")
    print("\n3. 'whatsapp [contact name]'")
    print("   Example: 'whatsapp mom'")
    print("\nHow it works:")
    print("1. Say one of the commands above")
    print("2. IRIS will open WhatsApp Web")
    print("3. IRIS will search for the contact")
    print("4. IRIS will ask: 'What message would you like to send?'")
    print("5. Say your message")
    print("6. IRIS will type and send the message automatically!")
    print("\nNote: Make sure you're logged into WhatsApp Web in your browser")
    print("="*60)

if __name__ == "__main__":
    print("IRIS WhatsApp Automation Test")
    print("="*60)
    
    while True:
        print("\nOptions:")
        print("1. Test add contacts")
        print("2. Test WhatsApp flow (opens browser)")
        print("3. Show usage guide")
        print("4. Exit")
        
        choice = input("\nSelect option (1-4): ").strip()
        
        if choice == "1":
            test_add_contacts()
        elif choice == "2":
            test_whatsapp_flow()
        elif choice == "3":
            show_usage()
        elif choice == "4":
            print("Goodbye!")
            break
        else:
            print("Invalid option. Please try again.")
