import os, json, requests, sys
from dotenv import load_dotenv
from groq import Groq

load_dotenv('.env')

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
NOTION_TOKEN = os.getenv("NOTION_TOKEN")
DATABASE_ID = os.getenv("NOTION_DATABASE_ID")

groq_client = Groq(api_key=GROQ_API_KEY)

NOTION_HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Content-Type": "application/json",
    "Notion-Version": "2022-06-28"
}

def extract_with_groq(incident_text):
    prompt = f"""You are a DevOps knowledge extractor. Given an incident report, extract structured information and return ONLY valid JSON with these exact keys:
- title: short incident title (max 8 words)
- root_cause: one clear sentence
- fix_applied: one clear sentence
- prevention: one clear sentence
- tags: list of 2-4 lowercase tags
- severity: exactly one of Low, Medium, High, Critical

Incident report:
{incident_text}

Return only the JSON object, no markdown, no explanation."""

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1
    )
    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())

def create_notion_page(data, date):
    url = "https://api.notion.com/v1/pages"
    payload = {
        "parent": {"database_id": DATABASE_ID},
        "properties": {
            "Name": {"title": [{"text": {"content": data["title"]}}]},
            "Root Cause": {"rich_text": [{"text": {"content": data["root_cause"]}}]},
            "Fix Applied": {"rich_text": [{"text": {"content": data["fix_applied"]}}]},
            "Prevention": {"rich_text": [{"text": {"content": data["prevention"]}}]},
            "Tags": {"multi_select": [{"name": tag} for tag in data["tags"]]},
            "Severity": {"multi_select": [{"name": data["severity"]}]},
            "Date": {"date": {"start": date}}
        }
    }
    response = requests.post(url, headers=NOTION_HEADERS, json=payload)
    return response.json()

def main():
    print("=== DevOps KB Auto-Builder ===")
    print("Paste your incident report below.")
    print("When done, press Enter then Ctrl+D\n")
    incident_text = sys.stdin.read().strip()

    if not incident_text:
        print("No input provided.")
        return

    from datetime import date
    today = date.today().isoformat()

    print("\nExtracting with Groq...")
    extracted = extract_with_groq(incident_text)
    print(f"Title: {extracted['title']}")
    print(f"Severity: {extracted['severity']}")
    print(f"Tags: {', '.join(extracted['tags'])}")

    print("\nCreating Notion page...")
    result = create_notion_page(extracted, today)

    if "url" in result:
        print(f"\nSuccess! Page created: {result['url']}")
    else:
        print(f"\nError: {json.dumps(result, indent=2)}")

if __name__ == "__main__":
    main()
