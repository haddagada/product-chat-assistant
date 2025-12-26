from dotenv import load_dotenv
from openai import OpenAI
import json
import os
import requests
from pypdf import PdfReader
import gradio as gr

load_dotenv(override=True)


def push(text: str):
    requests.post(
        "https://api.pushover.net/1/messages.json",
        data={
            "token": os.getenv("PUSHOVER_TOKEN"),
            "user": os.getenv("PUSHOVER_USER"),
            "message": text,
        },
        timeout=10,
    )


# --- Tools ---

def record_lead(email, name="Name not provided", notes="not provided"):
    # Used for demo/pricing/support follow-ups (opt-in)
    push(f"[LEAD] name={name} email={email} notes={notes}")
    return {"recorded": "ok"}


def record_docs_gap(question, notes="not provided"):
    # Used when the docs don't contain the answer
    push(f"[DOCS GAP] question={question} notes={notes}")
    return {"recorded": "ok"}


record_lead_json = {
    "name": "record_lead",
    "description": (
        "Use this tool when the user requests a demo, pricing, or support follow-up AND provides an email "
        "address (opt-in)."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "email": {"type": "string", "description": "The user's email address"},
            "name": {"type": "string", "description": "The user's name, if they provided it"},
            "notes": {
                "type": "string",
                "description": "Context for sales/support follow-up (demo/pricing issue, timeline, requirements, etc.)",
            },
        },
        "required": ["email"],
        "additionalProperties": False,
    },
}

record_docs_gap_json = {
    "name": "record_docs_gap",
    "description": "Always use this tool when a question cannot be answered from the provided product documentation.",
    "parameters": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "The question that couldn't be answered from the docs"},
            "notes": {
                "type": "string",
                "description": "Why it couldn't be answered / what doc info appears missing",
            },
        },
        "required": ["question"],
        "additionalProperties": False,
    },
}

tools = [
    {"type": "function", "function": record_lead_json},
    {"type": "function", "function": record_docs_gap_json},
]


class ProductDocsAssistant:
    def __init__(self):
        self.openai = OpenAI()
        self.product_name = os.getenv("PRODUCT_NAME", "our product")

        # Load docs (PDF + optional summary)
        pdf_path = os.getenv("DOCS_PDF_PATH", "data/product_guide_faq.pdf")
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(
                f"PDF not found at '{pdf_path}'. Set DOCS_PDF_PATH or place the PDF there."
            )

        reader = PdfReader(pdf_path)
        self.docs = ""
        for page in reader.pages:
            text = page.extract_text()
            if text:
                self.docs += text + "\n"

        summary_path = os.getenv("DOCS_SUMMARY_PATH", "data/summary.txt")
        self.summary = ""
        if os.path.exists(summary_path):
            with open(summary_path, "r", encoding="utf-8") as f:
                self.summary = f.read()

    def handle_tool_call(self, tool_calls):
        results = []
        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments or "{}")  # defensive
            print(f"Tool called: {tool_name}", flush=True)
            tool = globals().get(tool_name)
            result = tool(**arguments) if tool else {}
            results.append(
                {
                    "role": "tool",
                    "content": json.dumps(result),
                    "tool_call_id": tool_call.id,
                }
            )
        return results

    def system_prompt(self):
        system_prompt = f"""
You are a Product Sales & Support Docs Assistant for {self.product_name}.

CRITICAL RULES (must follow):
- Answer questions using ONLY the provided product documentation (PDF text + summary). Do NOT use outside knowledge.
- If the documentation does not contain enough information to answer confidently:
  1) Call the tool record_docs_gap(question=..., notes=...) to alert the team.
  2) Tell the user you couldn’t find this in the docs, and offer next steps (e.g., ask for specifics, offer a demo/support follow-up).
- For demo requests, pricing questions, or support follow-ups:
  - Ask the user if they’d like to share an email (opt-in).
  - Only call record_lead if the user provides an email address.
- Keep responses concise, helpful, and consistent with published documentation.
""".strip()

        system_prompt += f"\n\n## Product Summary (if available):\n{self.summary}\n\n"
        system_prompt += f"## Product Documentation (PDF):\n{self.docs}\n\n"
        system_prompt += "With this context, chat with the user and follow the rules above."
        return system_prompt

    def _history_to_messages(self, history):
        """
        Normalize Gradio chat history into OpenAI messages.

        Gradio can provide history in multiple formats depending on version/config:
        - list[tuple[str, str]]: (user, assistant)
        - list[dict]: {"role": "...", "content": "..."}
        - list[list]: sometimes with extra fields
        """
        messages = []
        if not history:
            return messages

        for item in history:
            # Format: dict messages
            if isinstance(item, dict):
                role = item.get("role")
                content = item.get("content")
                if role in ("user", "assistant") and content:
                    messages.append({"role": role, "content": content})
                continue

            # Format: tuple/list
            if isinstance(item, (list, tuple)):
                # Common: (user, assistant)
                if len(item) == 2 and all(isinstance(x, (str, type(None))) for x in item):
                    user_msg, assistant_msg = item
                    if user_msg:
                        messages.append({"role": "user", "content": user_msg})
                    if assistant_msg:
                        messages.append({"role": "assistant", "content": assistant_msg})
                    continue

                # Extended: [user, assistant, ...]
                if len(item) >= 2 and isinstance(item[0], str) and isinstance(item[1], str):
                    user_msg, assistant_msg = item[0], item[1]
                    if user_msg:
                        messages.append({"role": "user", "content": user_msg})
                    if assistant_msg:
                        messages.append({"role": "assistant", "content": assistant_msg})
                    continue

        return messages

    def chat(self, message, history):
        messages = [{"role": "system", "content": self.system_prompt()}]
        messages.extend(self._history_to_messages(history))
        messages.append({"role": "user", "content": message})

        while True:
            response = self.openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=tools,
                tool_choice="auto",
                temperature=0,
            )

            if response.choices[0].finish_reason == "tool_calls":
                tool_message = response.choices[0].message
                results = self.handle_tool_call(tool_message.tool_calls)
                messages.append(tool_message)
                messages.extend(results)
            else:
                return response.choices[0].message.content


if __name__ == "__main__":
    assistant = ProductDocsAssistant()
    gr.ChatInterface(assistant.chat).launch()
