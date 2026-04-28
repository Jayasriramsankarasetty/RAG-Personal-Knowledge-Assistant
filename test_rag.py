"""Test RAG chatbot with sample queries."""

from dotenv import load_dotenv
from app import RAGChatBot

# Load environment variables
load_dotenv()

# Initialize and run
chatbot = RAGChatBot(data_dir="data")
chatbot.load_and_index_documents()

# Test query
print("\n" + "="*60)
print("📝 Testing RAG with sample query")
print("="*60)

query = "What is machine learning?"
print(f"\n🎯 Query: {query}")

response, results = chatbot.query(query)
print(f"\n{response}")

print("\n✅ RAG System Test Complete!")
