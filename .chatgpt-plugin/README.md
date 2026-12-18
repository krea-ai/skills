# Krea ChatGPT Plugin Package

This directory builds the ZIP for Krea's listing in the OpenAI plugin directory
(ChatGPT and Codex). Upload it in the OpenAI Plugins dashboard to update the
listing copy, keywords, starter prompts, onboarding skill, or skills.

```bash
npm run build:chatgpt-plugin
```

The build writes `.chatgpt-plugin/dist/krea-chatgpt-plugin.zip`, laid out like the
package the dashboard exports: `.codex-plugin/plugin.json` plus `skills/`.

The listing is a skills-only package bound to the existing Krea ChatGPT app
(`app-6a456b312b388191823141ebd1b0f461`). The app owns the MCP connection, so the
package has no `mcpServers` or `.mcp.json`. The build fails if the plugin name,
skills path, author, developer name, category, capabilities, or website, support,
privacy, and terms URLs differ from the live package, or if listing text exceeds
OpenAI's submission limits.

Bump `version` for each upload. It is independent of the repository `VERSION`.
