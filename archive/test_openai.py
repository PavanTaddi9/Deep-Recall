from dotenv import load_dotenv
import os
from openai import OpenAI

def test_openai_connection():
    load_dotenv()
    client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
    
    try:
        # Test API connection with a simple completion
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Hello, this is a test!"}],
            max_tokens=10
        )
        print("✅ OpenAI API connection successful!")
        print(f"Response: {response.choices[0].message.content}")
        return True
    except Exception as e:
        print("❌ Error testing OpenAI API connection:")
        print(str(e))
        return False

if __name__ == "__main__":
    test_openai_connection()
