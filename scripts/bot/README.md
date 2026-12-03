# Docs bot

Claude opens PRs and posts comments as a GitHub App, so Frances can review its PRs and her comments stay separate from Claude's.

`scripts/bot/gh-bot <gh arguments>` runs `gh` as the bot. `bot_token.py` mints a 1-hour installation token from the app's private key and caches it. Both fail with exit code 2 when the bot isn't configured, rather than fall back to Frances's account.

## Setup

1. Run `python3 scripts/bot/create_app.py`, open the localhost link it prints, and click **Create GitHub App** on GitHub's page. You can change the name there if `sensible-docs-bot` is taken. The script saves the app's ID and private key to `~/.config/sensible-docs-bot/`, readable only by you, and prints the install link.
2. Open the install link → `sensible-hq` → **Only select repositories** → `sensible-docs` → **Install**. If the button reads **Request**, an org owner has restricted installs by repo admins and has to approve it.
3. Check: `scripts/bot/gh-bot api repos/sensible-hq/sensible-docs --jq .full_name` prints `sensible-hq/sensible-docs`.

The app is registered under your personal account, with repository permissions only (contents, pull requests, and issues, read and write), and no webhook. It's public, which only means accounts other than yours, such as `sensible-hq`, can install it: a private app installs only on your own account. A repo admin can install an app only when it asks for no organization permissions and no Administration permission. It can't reach `sensible-hq/sensible` or `sensible-app`, so label changes there stay on your account.

To register it by hand instead: GitHub → Settings → Developer settings → GitHub Apps → New GitHub App, with the same permissions, the webhook off, and **Any account** under "Where can this GitHub App be installed?", then generate a private key, save it as `~/.config/sensible-docs-bot/private-key.pem` (`chmod 600`), and write `DOCS_BOT_APP_ID=<id>` to `~/.config/sensible-docs-bot/config`.
