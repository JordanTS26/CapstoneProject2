"""Flask app: upload a .txt file and get a summary from the Groq LLM API."""
import os

from dotenv import load_dotenv
from flask import Flask, render_template, request
from groq import Groq, GroqError

load_dotenv()

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024  # 2 MB upload limit

MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
CHUNK_CHARS = 12000  # long files are summarized in chunks, then combined
ALLOWED_EXT = {".txt"}

SYSTEM_PROMPT = (
    "You are a precise summarization assistant. Summarize the user's text "
    "clearly and concisely, keeping key facts, names, numbers and conclusions. "
    "Do not add information that is not in the text."
)


def get_client() -> Groq:
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is not set. Add it to your .env file.")
    return Groq(api_key=key)


def ask_groq(client: Groq, instruction: str, text: str) -> str:
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0.3,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"{instruction}\n\n---\n{text}\n---"},
        ],
    )
    return resp.choices[0].message.content.strip()


def chunk_text(text: str, size: int = CHUNK_CHARS) -> list[str]:
    """Split on paragraph boundaries where possible."""
    chunks, current = [], ""
    for para in text.split("\n"):
        while len(para) > size:  # a single huge line
            if current:
                chunks.append(current)
                current = ""
            chunks.append(para[:size])
            para = para[size:]
        if len(current) + len(para) + 1 > size and current:
            chunks.append(current)
            current = ""
        current += para + "\n"
    if current.strip():
        chunks.append(current)
    return chunks


def summarize(text: str, length: str) -> str:
    client = get_client()
    style = {
        "short": "Write a summary of 2-3 sentences.",
        "medium": "Write a summary of one or two short paragraphs.",
        "detailed": "Write a detailed summary using a short intro paragraph followed by bullet points.",
    }[length]

    chunks = chunk_text(text)
    if len(chunks) == 1:
        return ask_groq(client, f"Summarize the following text. {style}", chunks[0])

    partials = [
        ask_groq(client, "Summarize this section of a longer document in a few sentences.", c)
        for c in chunks
    ]
    combined = "\n\n".join(partials)
    return ask_groq(
        client,
        f"These are summaries of consecutive sections of one document. Merge them into one cohesive summary. {style}",
        combined,
    )


def read_upload(file) -> str:
    raw = file.read()
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode the file as text.")


@app.errorhandler(413)
def too_large(_):
    return render_template("index.html", error="File is too large (max 2 MB)."), 413


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render_template("index.html")

    file = request.files.get("file")
    length = request.form.get("length", "medium")
    if length not in {"short", "medium", "detailed"}:
        length = "medium"

    if not file or not file.filename:
        return render_template("index.html", error="Please choose a .txt file."), 400
    if os.path.splitext(file.filename)[1].lower() not in ALLOWED_EXT:
        return render_template("index.html", error="Only .txt files are supported."), 400

    try:
        text = read_upload(file).strip()
        if len(text) < 50:
            return render_template(
                "index.html", error="The file is too short to summarize (min 50 characters)."
            ), 400
        summary = summarize(text, length)
    except RuntimeError as e:  # missing API key
        return render_template("index.html", error=str(e)), 500
    except GroqError as e:
        app.logger.exception("Groq API error")
        return render_template("index.html", error=f"Groq API error: {e}"), 502
    except ValueError as e:
        return render_template("index.html", error=str(e)), 400

    return render_template(
        "index.html",
        summary=summary,
        filename=file.filename,
        length=length,
        stats={"chars": len(text), "words": len(text.split()), "sum_words": len(summary.split())},
        original_preview=text[:1500] + ("…" if len(text) > 1500 else ""),
    )


if __name__ == "__main__":
    app.run(debug=True)
