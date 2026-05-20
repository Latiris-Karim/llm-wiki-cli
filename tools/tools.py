# removes the need for ambigious LLM call "output JSON objects"

WIKI_TOOLS = [
    {
    "type": "function",
    "function": {
        "name": "create_wiki_page",
        "description": "Create a new wiki page",
        "parameters": {
            "type": "object",
            "properties": {    #this tells the llm the format it needs to output
                "target_page": {"type": "string"},
                "target_section": {"type": "string"},
                "content": {"type": "string"},
                "reason": {"type": "string"}
            },
            "required": ["target_page", "content", "reason"]
        }
    }
},
    {
    "type": "function",
    "function": {
        "name": "edit_wiki_page",
        "description": "Edit an existing wiki page",
        "parameters": {
            "type": "object",
            "properties": {
                "action_type": {"type": "string", "enum": ["add_section", "edit_section", "delete_section"]},
                "target_page": {"type": "string"},
                "target_section": {"type": "string"},
                "content": {"type": "string"},
                "reason": {"type": "string"}
            },
            "required": ["target_page", "reason", "action_type"]
        }
    }
},
    {
    "type": "function",
    "function": {
        "name": "delete_wiki_page",
        "description": "Delete an existing wiki page",
        "parameters": {
            "type": "object",
            "properties": {
                "target_page": {"type": "string"},
            },
            "required": ["target_page"]
        }
    }
}
]

COVERAGE_TOOLS = [     
{
    "type": "function",
    "function": {
        "name": "coverage",
        "description": "Answer whether the files are enough to answer the user question",
        "parameters": {
            "type": "object",
            "properties": {
                "coverage": {"type": "boolean"},
                "answer": {"type": "string"}
                },
        "required": ["coverage", "answer"]
            }
        }
    }
]

RELEVANCE_TOOLS = [
    {
    "type": "function",
    "function": {
        "name": "relevant_files",
        "description": "Return a list of relevant files for a given query",
        "parameters": {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "items": {"type": "string"}
                }
            },
        "required": ["files"]
    }
    }
}
]
