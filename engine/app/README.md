# engine/app

Executable entry point. It should contain little logic of its own: CLI parsing, engine config loading, and wiring components together. Two modes ([specs/0010](../../specs/0010-sessions.md)):

- **Server mode:** long-running. Starts the session manager and the server, restores saved sessions, and waits for clients. This is what the launcher (`up`) starts.
- **Headless mode:** runs one session from a session config file with no server, then exits. Used by scripts and CI.
