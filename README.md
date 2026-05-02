# llm-wiki

A personal knowledge base that grows from raw, unstructured notes. Dump thoughts, observations, and journal entries into `/raw` — the LLM organizes them into a clean, structured wiki automatically.

## How it works

1. Drop any text into `/raw` — `.md`, `.txt`, `.docx`, or `.pdf` (messy notes, full sentences, bullet points — anything)
2. Run `/process` in the CLI
3. The LLM reads the raw content, decides which wiki pages to create or update, and writes structured Markdown

The wiki builds itself. You write naturally, it handles the structure.

## Setup

Clone the repo and install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```
llm_key=your_api_key_here
raw_path=path/to/raw
processed_path=path/to/processed
wiki_path=path/to/wiki
```

All folders are created automatically on first run. The project uses the [DeepSeek](https://platform.deepseek.com/) API via an OpenAI-compatible client. Swap in any OpenAI-compatible endpoint by changing `base_url` in `main.py`.

## CLI

Start the CLI:

```bash
python main.py
```

On Windows, copy `wiki.bat` to `C:\Windows\System32\` (as Administrator) to run `wiki` from any terminal.

| Command | Description |
|---|---|
| `/note` | Write a note directly into `/raw` |
| `/process` | Process all raw files into the wiki |
| `/ask [question]` | Query the wiki |
| `/questions` | Answer questions the wiki couldn't resolve |
| `/quit` | Exit |

## The question loop

When `/ask` can't find an answer in the wiki, it saves the question to `/raw`. Later, `/questions` surfaces those unanswered questions one by one and prompts you to answer them. Your answer drops back into `/raw` and gets processed into the wiki on the next `/process` — ensuring only verified information makes it in.

## Project structure

```
/raw          ← unprocessed notes land here
/processed    ← processed raw moves here
/wiki         ← structured MD + Wiki index pages here
main.py       ← core logic
```
