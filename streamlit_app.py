import streamlit as st
import requests
import time
import json
import os
import uuid

# Configure the main Streamlit page settings (title and favicon)
st.set_page_config(page_title="Ollama Financial Chat", page_icon="💰")

# The local file path where all advisor chat histories will be stored in JSON format
CHATS_FILE = "saved_chats.json"

def load_chats():
    """
    Helper function to load the saved chats from the local JSON file.
    Returns an empty dictionary if the file does not exist or if there's a JSON decoding error.
    """
    if os.path.exists(CHATS_FILE):
        try:
            with open(CHATS_FILE, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}

def save_chats(chats):
    """
    Helper function to write the updated chats dictionary back to the local JSON file.
    Uses indentation for readability in the JSON file.
    """
    with open(CHATS_FILE, "w") as f:
        json.dump(chats, f, indent=4)

# Initialize global session variables
# st.session_state ensures these variables persist across Streamlit app reruns
if "advisor_id" not in st.session_state:
    st.session_state.advisor_id = None

if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None

# ==========================================
# 1. Login Screen
# ==========================================
if not st.session_state.advisor_id:
    # If no advisor is logged in, show the login interface
    st.title("💰 Ollama Financial Chatbot - Login")
    st.write("Please enter your Advisor ID to access your chats.")
    
    # Use a form so the page doesn't rerun until the user clicks "Login"
    with st.form("login_form"):
        advisor_id_input = st.text_input("Advisor ID:")
        submitted = st.form_submit_button("Login")
        
        if submitted:
            if advisor_id_input.strip():
                # Save the logged-in ID to session state and rerun the app to show the main interface
                st.session_state.advisor_id = advisor_id_input.strip()
                st.rerun()
            else:
                st.error("Please enter a valid Advisor ID.")
else:
    # ==========================================
    # 2. Main Application & Sidebar Navigation
    # ==========================================
    
    # Load all chats and ensure the current advisor has an entry in the dictionary
    all_chats = load_chats()
    advisor_id = st.session_state.advisor_id
    
    if advisor_id not in all_chats:
        all_chats[advisor_id] = {}
        save_chats(all_chats)
        
    advisor_chats = all_chats[advisor_id]

    # Sidebar section for navigation and settings
    with st.sidebar:
        st.header(f"🧑‍💼 Advisor: {advisor_id}")
        
        # Logout button to clear session state and return to login screen
        if st.button("Logout", use_container_width=True):
            st.session_state.advisor_id = None
            st.session_state.current_chat_id = None
            st.rerun()
            
        st.divider()
        st.subheader("💬 Your Chats")
        
        # Button to create a new chat session
        if st.button("➕ New Chat", use_container_width=True):
            new_chat_id = str(uuid.uuid4()) # Generate a unique ID for the new chat
            # Initialize empty chat structure
            advisor_chats[new_chat_id] = {
                "title": f"New Chat",
                "messages": [],
                "created_at": time.time()
            }
            # Save the new chat structure to file immediately
            all_chats[advisor_id] = advisor_chats
            save_chats(all_chats)
            # Switch the active view to this new chat and rerun
            st.session_state.current_chat_id = new_chat_id
            st.rerun()
            
        st.write("---")
        
        # Sort existing chats so the most recently created appear at the top
        sorted_chats = sorted(
            advisor_chats.items(), 
            key=lambda x: x[1].get("created_at", 0), 
            reverse=True
        )
        
        # Display a button for each saved chat in the sidebar
        for chat_id, chat_data in sorted_chats:
            # Visually indicate which chat is currently active
            is_selected = (chat_id == st.session_state.current_chat_id)
            button_label = f"🟢 {chat_data['title']}" if is_selected else f"⚪ {chat_data['title']}"
            
            # If clicked, update the current active chat ID and refresh the UI
            if st.button(button_label, key=chat_id, use_container_width=True):
                st.session_state.current_chat_id = chat_id
                st.rerun()

    # If the user is logged in but hasn't explicitly clicked a chat yet, auto-select the most recent one
    if not st.session_state.current_chat_id and advisor_chats:
        st.session_state.current_chat_id = sorted_chats[0][0]
        
    # ==========================================
    # 3. Chat Interface
    # ==========================================
    if st.session_state.current_chat_id:
        # Retrieve the data for the currently active chat
        current_chat = advisor_chats[st.session_state.current_chat_id]
        
        st.title("💰 Ollama Financial Chatbot")
        st.write("Welcome! You can ask me about the risk or return of our funds (Fund A, Fund B, Fund C, Fund D, Model X) or ask to compare all funds.")
        
        # Iterate over saved messages and render them on the screen (both user and assistant roles)
        for message in current_chat["messages"]:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        # Create an input box at the bottom of the screen for the user to type new messages
        if prompt := st.chat_input("Ask about fund returns..."):
            
            # If this is the very first message in a "New Chat", rename the chat title to match the prompt
            if len(current_chat["messages"]) == 0:
                current_chat["title"] = prompt[:25] + "..." if len(prompt) > 25 else prompt

            # 1. Add the user's message to the session dictionary and save it
            current_chat["messages"].append({"role": "user", "content": prompt})
            all_chats[advisor_id] = advisor_chats
            save_chats(all_chats)
            
            # 2. Render the user's message on the screen immediately
            with st.chat_message("user"):
                st.markdown(prompt)

            # 3. Prepare the conversation payload to send to the FastAPI backend
            payload = {
                "messages": current_chat["messages"],
                "model": "llama3.2"
            }

            # 4. Fetch the response from the AI backend while displaying a loading spinner
            with st.spinner("Thinking..."):
                try:
                    response = requests.post("http://localhost:8000/chat", json=payload)
                    response.raise_for_status() # Raise an exception if the HTTP request failed
                    
                    data = response.json()
                    assistant_response = data.get("response", "Sorry, I couldn't get a response.")
                    
                    # Helper generator function to simulate a streaming "typing" effect
                    def stream_data():
                        for word in assistant_response.split(" "):
                            yield word + " "
                            time.sleep(0.02)
                    
                    # 5. Render the assistant's reply using the streaming typing effect
                    with st.chat_message("assistant"):
                        st.write_stream(stream_data)
                        
                    # 6. Append the assistant's final response to the history and save the JSON file
                    current_chat["messages"].append({"role": "assistant", "content": assistant_response})
                    all_chats[advisor_id] = advisor_chats
                    save_chats(all_chats)
                    
                except requests.exceptions.RequestException as e:
                    # Handle backend connection errors gracefully
                    st.error(f"Error connecting to backend: {e}")
                    st.info("Please ensure the FastAPI backend is running (uvicorn app:app --reload) on http://localhost:8000")
    else:
        # Fallback screen if the advisor has absolutely zero chat history
        st.title("💰 Ollama Financial Chatbot")
        st.info("👈 Please click 'New Chat' in the sidebar to start a conversation.")
