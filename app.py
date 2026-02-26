import streamlit as st
import asyncio
from dotenv import load_dotenv
import os

from agent_engine import run_research

# Load environment variables
load_dotenv()

st.set_page_config(page_title="Deep-Source Research Agent", layout="wide")
st.title("Deep-Source Research Agent")
st.markdown("Enter a complex topic to autonomously research, audit, and synthesize a comprehensive report.")

topic = st.text_input("Research Topic", "Future of Solid State Batteries 2026")

if st.button("Start Research"):
    if not os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") == "your_gemini_api_key_here":
        st.error("Please set a valid GEMINI_API_KEY in the .env file.")
        st.stop()
        
    status_container = st.container()
    with status_container:
        st.subheader("Agent Progress")
        status_text = st.empty()
    
    class StatusUpdater:
        def __init__(self):
            self.msgs = []
        def update(self, msg):
            self.msgs.append(msg)
            # Display last 10 messages
            display_text = "\n".join(self.msgs[-10:])
            status_text.code(display_text, language="text")
            
    updater = StatusUpdater()
    
    with st.spinner("Agent is researching..."):
        try:
            # Create a new event loop and run the async research task
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            final_report = loop.run_until_complete(run_research(topic, updater.update))
            loop.close()
            
            st.success("Research Complete!")
            st.markdown("---")
            st.markdown("## Final Report")
            st.markdown(final_report)
        except Exception as e:
            st.error(f"An error occurred during research: {e}")
