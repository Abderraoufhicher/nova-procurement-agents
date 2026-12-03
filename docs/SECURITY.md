# Security and credential handling

## Repository visibility

The repository is currently visible as a public repository in the GitHub repository metadata checked during this review. Treat all content in its Git history as public.

## Previously committed agent seeds

Earlier versions of the agent files contained fixed seed strings in source code. Even though the current versions require environment variables, the old strings remain in Git history unless history is rewritten.

- Do not reuse any seed phrase that appeared in an earlier commit.
- If an agent was ever deployed using one of those old seed phrases, retire that agent identity and create a new one with a fresh private seed.
- Store new seeds only in Codespaces secrets or the runtime's secret settings.
- Never put actual seed phrases in this repository, an issue, a commit message, or a chat message.

## Human approval

No code in this project may send a purchase order, make a supplier commitment, or execute a payment without explicit human approval and an audit reference.

## Visibility

If the repository was intended to remain private, change its visibility in GitHub repository Settings. The current connected GitHub tools do not provide a repository-visibility change operation, so this review has not changed that setting.
