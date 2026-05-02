import os
import re
import json
from openai import OpenAI, OpenAIError
from dotenv import load_dotenv
import datetime
import enum


load_dotenv()
openai_client = OpenAI(api_key=os.getenv("llm_key"), base_url="https://api.deepseek.com")


class Action(enum.Enum):
    IGNORE = "ignore"
    CREATE = "create"
    UPDATE = "update"
    APPEND = "append"
    REPLACE = "replace"
    DELETE_SECTION = "delete_section"
    DELETE_FILE = "delete_file"

def extract_json_object(text):
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        return None
    raw_json = match.group(0)
    try:
        return json.loads(raw_json)
    except json.JSONDecodeError:
        try:
            # fallback: remove trailing commas and retry
            cleaned = re.sub(r",\s*([}\]])", r"\1", raw_json)
            return json.loads(cleaned)
        except Exception:
            return None

def slugify(text):
    slug = re.sub(r"[^a-zA-Z0-9- ]", "", text).strip().lower()
    slug = re.sub(r"\s+", "-", slug)
    return slug or "page"

# --- i/o ---

class RawOperations:
    def __init__(self, raw_path, processed_path):
        self.raw_path = raw_path
        self.processed_path = processed_path
        os.makedirs(raw_path, exist_ok=True)
        os.makedirs(processed_path, exist_ok=True)

    def write_raw(self, data, filename):
        with open(f"{self.raw_path}/{filename}", "w") as f:
            f.write(data)

    def read_raw(self, filename):
        filepath = f"{self.raw_path}/{filename}"
        ext = os.path.splitext(filename)[1].lower()
        if ext in ('.md', '.txt'):
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        elif ext == '.docx':
            from docx import Document
            doc = Document(filepath)
            return '\n'.join(p.text for p in doc.paragraphs if p.text)
        elif ext == '.pdf':
            import pdfplumber
            with pdfplumber.open(filepath) as pdf:
                return '\n'.join(page.extract_text() or '' for page in pdf.pages)
        return ""
        
    def move_to_processed(self, filename):
        os.rename(f"{self.raw_path}/{filename}", f"{self.processed_path}/{filename}")

class WikiOperations:
    def __init__(self, wiki_path):
        self.wiki_path = wiki_path
        
    def write_wiki(self, data, filename):
        os.makedirs(self.wiki_path, exist_ok=True)
        with open(f"{self.wiki_path}/{filename}", "w") as f:
            f.write(data)
        
    def read_wiki(self, filename):
        with open(f"{self.wiki_path}/{filename}", "r") as f:
            return f.read()

    def read_wiki_index(self):
        index_path = f"{self.wiki_path}/index.md"
        if os.path.exists(index_path):
            with open(index_path, "r") as f:
                return f.read()
        else:
            return ""
    
    def update_wiki_index(self, data, section=None):
        os.makedirs(self.wiki_path, exist_ok=True)
        index_path = f"{self.wiki_path}/index.md"
        with open(index_path, "w") as f:
            f.write(data)

    def add_page_to_index(self, title, filename):
        os.makedirs(self.wiki_path, exist_ok=True)
        index_path = f"{self.wiki_path}/index.md"
        entry = f"- [{title}]({filename})"
        current_index = self.read_wiki_index().strip()

        if not current_index:
            new_index = f"{entry}\n"
        elif entry in current_index:
            return
        else:
            new_index = current_index.rstrip() + f"\n{entry}\n"

        with open(index_path, "w") as f:
            f.write(new_index)
    
    def update_file(self, filename, data):
        with open(f"{self.wiki_path}/{filename}", "w") as f:
            f.write(data)

    def delete_section(self, filename, section_title):
        content = self.read_wiki(filename)
        header = f"## {section_title}"
        if header not in content:
            return
        start = content.index(header)
        next_section = content.find("\n## ", start + 1)
        if next_section == -1:
            updated = content[:start].rstrip() + "\n"
        else:
            updated = content[:start] + content[next_section + 1:]
        self.update_file(filename, updated)

    def delete_file(self, filename):
        os.remove(f"{self.wiki_path}/{filename}")

    def remove_from_index(self, filename):
        current = self.read_wiki_index()
        lines = [l for l in current.split('\n') if filename not in l]
        self.update_wiki_index('\n'.join(lines))

    def parse_index(self):
        pages = {}
        for line in self.read_wiki_index().split('\n'):
            if line.strip().startswith('- [') and '](' in line:
                title = line.split('](')[0].split('[')[1]
                filename = line.split('](')[1].split(')')[0]
                pages[title.lower()] = filename
        return pages

    def read_pages(self, filenames):
        contents = ""
        for filename in filenames:
            try:
                contents += f"--- {filename} ---\n{self.read_wiki(filename)}\n\n"
            except FileNotFoundError:
                pass
        return contents

# --- llm ---

class LLMInterface:
    def __init__(self):
        self.client = openai_client
        self.llm_model = "deepseek-chat"

    def get_response(self, query):
        try:
            response = self.client.chat.completions.create(
                model=self.llm_model,
                messages=[{"role": "user", "content": query}],
                temperature=0.0
            )
            if response.choices and len(response.choices) > 0:
                return response.choices[0].message.content
            else:
                return "Error: No response from API."
        except OpenAIError as e:
            return f"OpenAI API Error: {e}"
        except Exception as e:
            return f"Unexpected error: {e}"
    
# --- orchestration ---

class LLMWiki:
    def __init__(self, raw_ops, wiki_ops, llm_interface):
        self.raw_ops = raw_ops
        self.wiki_ops = wiki_ops
        self.llm_interface = llm_interface
        
    def user_query(self, question):
        wiki_index = self.wiki_ops.read_wiki_index()

        #step 1 - find relevant pages from the index
        relevance_prompt = (
            f"Question: {question}\n"
            f"Wiki Index: {wiki_index}\n"
            "Based on the page titles in the wiki index, identify which pages are most likely to contain relevant information. "
            "Return valid JSON with key: relevant_filenames (list of filenames from the index)."
        )
        result_json = extract_json_object(self.llm_interface.get_response(relevance_prompt)) or {}
        relevant_filenames = result_json.get("relevant_filenames", [])

        #step 2 - load pages and check coverage against actual content
        page_contents = self.wiki_ops.read_pages(relevant_filenames)
        coverage_prompt = (
            f"Question: {question}\n\n"
            f"Wiki Content:\n{page_contents}\n\n"
            "Based on the actual wiki content above, can this question be answered? "
            "Return valid JSON with keys: coverage (YES or NO) and answer (the answer if YES, empty string if NO)."
        )
        result_json = extract_json_object(self.llm_interface.get_response(coverage_prompt)) or {}
        coverage_check = result_json.get("coverage", "").strip().upper()
        answer = result_json.get("answer", "").strip()

        if coverage_check == "NO" or not answer:
            timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
            filename = f"question_{timestamp}.md"
            self.raw_ops.write_raw(
                f"# Unanswered Question\n\n**Question:** {question}\n\n**Relevant pages found:** {relevant_filenames}\n\n**Timestamp:** {timestamp}\n",
                filename
            )
            return f"I don't have sufficient information in the wiki to fully answer your question. I've saved it for content generation.\n\nRelevant pages found: {relevant_filenames}"

        return answer

    def _append_section(self, existing_content, section_title, section_body):
        body = section_body.strip()

        if section_title:
            header = f"## {section_title}"
            # strip header if the LLM included it in the body
            if body.startswith(header):
                body = re.sub(r'^[\n#]*', '', body[len(header):]).strip()
            if header in existing_content:
                return existing_content + f"\n\n{body}"
            return existing_content + f"\n\n{header}\n\n{body}"

        return existing_content + f"\n\n{body}"

    def process_raws(self):
        wiki_index = self.wiki_ops.read_wiki_index()
        existing_pages = self.wiki_ops.parse_index()
        print(f"Current wiki index: {wiki_index}")

        for filename in os.listdir(self.raw_ops.raw_path):
            if os.path.splitext(filename)[1].lower() not in ('.md', '.txt', '.docx', '.pdf'):
                continue
            if filename.startswith("question_"):
                continue
            print(f"Processing {filename}")
            raw_content = self.raw_ops.read_raw(filename)

            # call 1 - find which existing pages are relevant to this raw content
            relevance_prompt = (
                "Return only valid JSON.\n"
                "Given the wiki index and raw content below, list which existing wiki pages are relevant and may need to be created or updated.\n"
                "Return JSON with key 'relevant_filenames' containing a list of filenames from the index (e.g. ['karim.md', 'thoughts.md']).\n"
                "Wiki Index:\n" + wiki_index + "\n\n"
                "Raw Content:\n" + raw_content
            )
            relevance_text = self.llm_interface.get_response(relevance_prompt)
            relevance_json = extract_json_object(relevance_text) or {}
            relevant_filenames = relevance_json.get("relevant_filenames", [])
            page_contents = self.wiki_ops.read_pages(relevant_filenames)

            # call 2 - get full list of actions with content
            actions_prompt = (
                "Return only valid JSON.\n"
                "This is a personal knowledge wiki. All content including thoughts, observations, and reflections is valuable.\n"
                "Analyze the raw content and decide what wiki changes are needed. A single raw file may contain multiple topics.\n"
                "Return a JSON object with an 'actions' key containing a list of action objects.\n"
                "Valid actions: create, update, append, replace, delete_section, delete_file, ignore.\n"
                "Each action must include: action, target_page, target_section, content, reason.\n"
                "The relevant page contents are provided — always include the full content to add in each action.\n"
                "Wiki Index:\n" + wiki_index + "\n\n"
                "Relevant Page Contents:\n" + page_contents + "\n\n"
                "Raw Content:\n" + raw_content
            )
            recommendation_text = self.llm_interface.get_response(actions_prompt)
            print(f"LLM recommendation for {filename}: {recommendation_text}")
            recommendation = extract_json_object(recommendation_text)
            if not recommendation:
                print(f"Invalid JSON from LLM for {filename}: {recommendation_text}")
                self.raw_ops.move_to_processed(filename)
                continue

            actions = recommendation.get("actions", [])
            if not actions:
                print(f"No actions returned for {filename}")
                self.raw_ops.move_to_processed(filename)
                continue

            for rec in actions:
                action = rec.get("action", "ignore").lower()
                page_title = rec.get("target_page") or rec.get("page")
                section_title = rec.get("target_section") or rec.get("section")
                content_to_add = rec.get("content") or ""

                print(f"Action: {action}, Page: {page_title}, Section: {section_title}")

                try:
                    action_enum = Action(action)
                except ValueError:
                    print(f"Unknown action '{action}': {rec.get('reason', '')}")
                    continue

                if action_enum == Action.IGNORE:
                    print(f"Ignoring: {rec.get('reason', 'no reason provided')}")
                elif action_enum == Action.DELETE_FILE:
                    if not page_title:
                        print("No page specified for delete_file")
                        continue
                    page_name = existing_pages.get(page_title.lower(), slugify(page_title) + ".md")
                    self.wiki_ops.delete_file(page_name)
                    self.wiki_ops.remove_from_index(page_name)
                    existing_pages.pop(page_title.lower(), None)
                    print(f"Deleted page: {page_name}")
                elif action_enum == Action.DELETE_SECTION:
                    if not page_title or not section_title:
                        print("No page or section specified for delete_section")
                        continue
                    page_name = existing_pages.get(page_title.lower(), slugify(page_title) + ".md")
                    self.wiki_ops.delete_section(page_name, section_title)
                    print(f"Deleted section '{section_title}' from {page_name}")
                elif action_enum == Action.CREATE:
                    page_title = page_title or "new page"
                    page_name = slugify(page_title) + ".md"
                    page_content = f"# {page_title}\n\n"
                    if section_title:
                        page_content += f"## {section_title}\n\n{content_to_add}\n"
                    else:
                        page_content += f"{content_to_add}\n"
                    self.wiki_ops.write_wiki(page_content, page_name)
                    self.wiki_ops.add_page_to_index(page_title, page_name)
                    existing_pages[page_title.lower()] = page_name
                    print(f"Created new page: {page_name}")
                elif action_enum in {Action.UPDATE, Action.APPEND, Action.REPLACE}:
                    if not page_title:
                        print(f"No page specified for update")
                        continue
                    if page_title.lower() in existing_pages:
                        page_name = existing_pages[page_title.lower()]
                        print(f"Using existing page: {page_name}")
                    else:
                        page_name = slugify(page_title) + ".md"
                        print(f"Creating new page for update: {page_name}")
                    try:
                        existing_content = self.wiki_ops.read_wiki(page_name)
                    except FileNotFoundError:
                        existing_content = f"# {page_title}\n\n"
                    updated_content = self._append_section(existing_content, section_title, content_to_add)
                    self.wiki_ops.update_file(page_name, updated_content)
                    print(f"Updated page: {page_name}")

            self.raw_ops.move_to_processed(filename)
            print(f"Moved {filename} to processed")
    


# --- cli ---

class CLIInterface:
    def __init__(self, wiki):
        self.wiki = wiki

    def start(self):
        print("Wiki CLI — commands: /questions, /note, /ask, /process, /quit")
        while True:
            cmd = input("\n> ").strip()
            if cmd == "/quit":
                break
            elif cmd == "/questions":
                self._handle_questions()
            elif cmd == "/note":
                self._handle_note()
            elif cmd == "/process":
                self.wiki.process_raws()
                print("Done processing raw files.")
            elif cmd.startswith("/ask"):
                question = cmd[4:].strip() or input("Question: ").strip()
                if question:
                    print(self.wiki.user_query(question))
            elif cmd.startswith("/commands"):
                print("Available commands: \n /questions - answer pending questions\n /note - add a new note to raw\n /ask [question] - ask a question to the wiki\n /process - process raw files into the wiki\n /quit - exit the CLI")
            else:
                print("Unknown command. Use /questions, /note, /ask, /process, /quit")

    def _read_multiline(self, prompt):
        print(prompt)
        lines = []
        while True:
            line = input()
            if line == "" and lines and lines[-1] == "":
                break
            lines.append(line)
        return "\n".join(lines).strip()

    def _handle_questions(self):
        raw_path = self.wiki.raw_ops.raw_path
        question_files = sorted(
            f for f in os.listdir(raw_path) if f.startswith("question_") and f.endswith(".md")
        )
        if not question_files:
            print("No pending questions.")
            return
        print(f"{len(question_files)} pending question(s).")
        for qfile in question_files:
            content = self.wiki.raw_ops.read_raw(qfile)
            question = ""
            for line in content.split("\n"):
                if line.startswith("**Question:**"):
                    question = line.replace("**Question:**", "").strip()
                    break
            print(f"\nQuestion: {question}")
            answer = self._read_multiline("Your answer (blank line twice to finish):")
            if not answer:
                print("Skipped.")
                continue
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            note = f"# Answer\n\n**Original question:** {question}\n\n{answer}\n"
            self.wiki.raw_ops.write_raw(note, f"answer_{timestamp}.md")
            self.wiki.raw_ops.move_to_processed(qfile)
            print("Saved. Run /process to integrate into the wiki.")

    def _handle_note(self):
        note = self._read_multiline("Enter your note (blank line twice to finish):")
        if not note:
            return
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.wiki.raw_ops.write_raw(note, f"note_{timestamp}.md")
        print("Note saved to raw. Run /process to integrate into the wiki.")

if __name__ == "__main__":
    wiki = LLMWiki(
        RawOperations(os.getenv("raw_path"), os.getenv("processed_path")),
        WikiOperations(os.getenv("wiki_path")),
        LLMInterface()
    )
    CLIInterface(wiki).start()
