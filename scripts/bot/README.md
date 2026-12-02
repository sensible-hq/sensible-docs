# Docs bot

Claude opens PRs and posts comments as a GitHub App, so Frances can review its PRs and her comments stay separate from Claude's.

`scripts/bot/gh-bot <gh arguments>` runs `gh` as the bot. `bot_token.py` mints a 1-hour installation token from the app's private key and caches it. Both fail with exit code 2 when the bot isn't configured, rather than fall back to Frances's account.

## Setup

1. Register the app under your personal account: GitHub → Settings → Developer settings → GitHub Apps → New GitHub App.
   - Homepage URL: `https://github.com/sensible-hq/sensible-docs`
   - Webhook: clear **Active**.
   - Repository permissions: Contents read and write, Pull requests read and write, Issues read and write. Metadata is read-only by default. No organization permissions and no Administration permission: a repo admin can only install an app without them.
   - Where can this app be installed: Only on this account. Installing on `sensible-hq` still works, because the installer is a repo admin.
2. On the app's page, note the App ID, then generate a private key and save it as `~/.config/sensible-docs-bot/private-key.pem` (`chmod 600`).
3. Write `DOCS_BOT_APP_ID=<id>` to `~/.config/sensible-docs-bot/config`.
4. Install the app: the app's page → Install App → `sensible-hq` → Only select repositories → `sensible-docs`. If the button reads **Request**, an org owner has restricted installs by repo admins and has to approve it.
5. Check: `scripts/bot/gh-bot api repos/sensible-hq/sensible-docs --jq .full_name` prints the repo name.
