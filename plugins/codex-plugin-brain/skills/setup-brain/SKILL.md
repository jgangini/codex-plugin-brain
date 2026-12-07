---
name: setup-brain
description: Set up a Brain library connection, start a private Brain instance, or share library access with a named recipient. Use when Brain has just been installed or its connection needs verification.
---

# Set up Brain

Ask only the questions required by the selected path.

1. Ask whether the user wants to **Connect a shared library** or **Create or use my library**.
2. For a shared library, ask for the non-secret MCP endpoint and tell the user to accept the private network invitation if applicable. Have the user run the secure connection step in their own local terminal. Never request a token in the chat, place one in a command argument or URL, or access the user's credential store. A recipient needs Codex and network access to the endpoint.
3. For a personal library, ask whether it is on **This device** or **My VPS** and whether it is **Only me** or **Invite people**. Check Docker on the selected host. Use the documented Compose package to start a private instance when the user elects to host it. Verify the default loopback bind. For invitations, use an authenticated private network and a separate expiring Brain token for each reader. Consult the repository's [setup guide](https://github.com/jgangini/codex-plugin-brain#setup) for exact commands.

Use the existing local client configuration when available. After connecting, open a new local Codex chat and verify that the Brain tools are discoverable. Ask a harmless question about the authorized library and confirm that an exact citation can be read. Explain whether the connection, authorization, or retrieval check failed if setup is incomplete.
