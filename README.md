# llm-wiki

A personal knowledge base that grows from raw, unstructured notes. Dump thoughts, observations, and journal entries into the raw folder. The LLM organizes them into a clean, structured wiki automatically.

## How it works

1. Drop any text into the raw folder: `.md`, `.txt`, `.docx`, or `.pdf` (messy notes, full sentences, bullet points, anything)
2. Run `/process` in the CLI
3. The LLM reads the raw content, decides which wiki pages to create or update, and writes structured Markdown

The wiki builds itself. You write naturally, it handles the structure.

## Setup

Clone the repo and install dependencies:

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your values. The paths you set will be created on first run. The project uses the [DeepSeek](https://platform.deepseek.com/) API via an OpenAI-compatible client. Swap in any OpenAI-compatible endpoint by changing `base_url` in `main.py`.

## CLI

Start the CLI:

```bash
python main.py
```

On Windows, copy `wiki.bat` to `C:\Windows\System32\` (as Administrator) to run `wiki` from any terminal.

| Command | Description |
|---|---|
| `/note` | Write a note directly into the raw folder |
| `/process` | Process all raw files into the wiki |
| `/ask [question]` | Query the wiki |
| `/questions` | Answer questions the wiki could not resolve |
| `/quit` | Exit |

## The question loop

When `/ask` can't find an answer in the wiki, it saves the question to the raw folder. Later, `/questions` surfaces those unanswered questions one by one and prompts you to answer them. Your answer drops back into raw and gets processed into the wiki on the next `/process`, ensuring only verified information makes it in.

## Architecture

```
CLI
 └── LLMWiki
      ├── /process flow
      │    ├── LLMInterface (RELEVANCE_TOOLS) -> find relevant wiki pages
      │    ├── LLMInterface (WIKI_TOOLS)      -> decide actions (create/edit/delete)
      │    └── WikiOperations                 -> write changes to disk
      │
      └── /ask flow
           ├── LLMInterface (RELEVANCE_TOOLS) -> find relevant wiki pages
           ├── LLMInterface (COVERAGE_TOOLS)  -> check if answer exists + return it
           └── RawOperations                  -> save unanswered questions to raw
```

LLM calls use tool calling. Schemas in `tools/tools.py` enforce output shape per call.

## Project structure

```
/raw            unprocessed notes
/processed      processed raw files
/wiki           structured Markdown pages + index
main.py         core logic
tools/tools.py  tool schemas
```
