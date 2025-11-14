import os
import io
import base64
import asyncio
import httpx
from dotenv import load_dotenv
import nextcord
from nextcord import Interaction
from nextcord.ext import commands
from nextcord import SlashOption
import random
from urllib.parse import quote

load_dotenv()
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_API_BASE = os.getenv("OPENAI_API_BASE")
# Assuming OPENAI_API_KEY_IMG and OPENAI_API_BASE_IMG are no longer used for image generation
# OPENAI_API_KEY_IMG = os.getenv("OPENAI_API_KEY_IMG")
# OPENAI_API_BASE_IMG = os.getenv("OPENAI_API_BASE_IMG")
POLLINATIONS_API_KEY = os.getenv("POLLINATIONS_API_KEY")

# Intents
intents = nextcord.Intents.default()

# Create bot use Pycord
bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"Bot connected as {bot.user} (ID: {bot.user.id})")


# Helper: call text generation API endpoint
async def openai_text_query(prompt:str, model: str = "gpt-5-mini"):
    url = f"{OPENAI_API_BASE}/v1/chat/completions"
    headers = {
        "Authorization" : f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json"
    }
    json_data = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "max_tokens": 1024,
        "temperature": 0.7
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(url, headers=headers, json=json_data)
        resp.raise_for_status()
        data = resp.json()
        # Common OpenAI response structure
        return data['choices'][0]['message']['content'].strip()
    
# Helper: Pollinations image generation API endpoint
async def pollinations_query(prompt: str):
    # Generate a random seed for each run
    seed = random.randint(0, 2**32 - 1)
    
    # Encode the prompt to handle spaces
    encoded_prompt = quote(prompt)
    
    # Construct the URL with custom parameters
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}"
    params = {
        "width": 1024,
        "height": 1024,
        "model": "flux",
        "quality": "high",
        "enhance": "true",
        "seed": seed,
        "private": "true",
        "referrer": "silika-bot",
        "nologo": "true" # Ensure nologo is a string "true"
    }
    
    headers = {
        "Authorization": f"Bearer {POLLINATIONS_API_KEY}",
    }
    
    print("--- [DEBUG] Calling Pollinations API ---")
    print(f"URL: {url}")
    print(f"Params: {params}")
    print(f"Headers: {headers}")

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            print(f"API Status Code: {resp.status_code}")
            return resp.content
        except httpx.HTTPStatusError as e:
            print(f"HTTP Error during image generation: {e}")
            if e.response:
                print(f"Error Response: {e.response.text}")
            raise ValueError(f"Pollinations API error: {e.response.status_code}")
        except Exception as e:
            print(f'Generic Error during image generation: {e}')
            raise ValueError(f"An unexpected error occurred: {e}")
  
@bot.slash_command(name="ask", description="Ask the AI a question.")
async def ask(
    interaction: Interaction,
    prompt: str = SlashOption(
        description="Your question for the AI",
        required=True
    )
):
    # Defer the response first, as the API call may take time
    await interaction.response.defer()
    
    try:
        # Call your text generation helper
        response_text = await openai_text_query(prompt)
        
        # Send the response as a follow-up message
        await interaction.followup.send(f"**You asked:**\n> {prompt}\n\n**AI says:**\n{response_text}")
        
    except httpx.HTTPStatusError as e:
        print(f"HTTP Error in /ask: {e}")
        await interaction.followup.send(f"Sorry, I encountered an API error: {e.response.status_code}")
    except Exception as e:
        print(f"Error in /ask: {e}")
        await interaction.followup.send("Sorry, I encountered an unexpected error while processing your request.")


@bot.slash_command(name="image", description="Generate an image based on a prompt.")
async def image(
    interaction: Interaction,
    prompt: str = SlashOption(
        description="The description of the image you want to generate",
        required=True
    )
):
    # Defer the response, as image generation is slow
    await interaction.response.defer()
    
    try:
        # Call your image generation helper
        # This function returns raw image bytes
        image_bytes = await pollinations_query(prompt)
        
        # Create a nextcord.File object from the bytes
        # We wrap the bytes in io.BytesIO to make it a file-like object
        image_file = nextcord.File(io.BytesIO(image_bytes), filename="generated_image.png")
        
        # Send the file as a follow-up message
        await interaction.followup.send(f"**Prompt:**\n> {prompt}", file=image_file)
        
    except ValueError as e: # Catch specific ValueError from pollinations_query
        print(f"Error in /image: {e}")
        await interaction.followup.send(f"Sorry, I encountered an error: {e}")
    except Exception as e:
        print(f"Unexpected error in /image: {e}")
        await interaction.followup.send("Sorry, I encountered an unexpected error while generating the image.")

# Run the bot
if __name__ == "__main__":
    if DISCORD_TOKEN:
        bot.run(DISCORD_TOKEN)
    else:
        print("Error: DISCORD_TOKEN not found in .env file.")
