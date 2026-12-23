# Recovery layer for AI agents

Detectors stop prompt injections but can also break the agent's work. This project tests what the agent should be given
after a detector fires, and turns the answer into a small library. It has tested code, 800 real pilot runs, research
notes, a fixed plan and prompts. The library has not been shown to work with real agents yet.

## Set up (Windows, PowerShell)
1. Install Git, Claude Code and uv (`winget install astral-sh.uv`, then reopen the terminal).
2. Unzip this folder, open it in VS Code and open a terminal there.
3. Run:
   ```
   git init
   git add .
   git commit -m "Starter"
   uv sync
   uv run pytest
   claude
   ```
4. Trust the folder. Claude Code will ask whether to allow the `colab-mcp` server from `.mcp.json`. It is Google's connector for
   Colab. I have not tested it, and the project works without it.
5. Open `docs/PROMPTS.md` and paste prompt 0.

For prompt 4, Colab needs to read the repo: create a GitHub repository and push to it. If it is private, Colab also needs a token
in its Secrets panel. Never paste a token into a prompt or a file.

The data is synthetic AgentDojo data. No real accounts are involved.
