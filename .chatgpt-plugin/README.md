# Krea ChatGPT Plugin Package

This directory builds the ZIP for Krea's listing in the OpenAI plugin directory
(ChatGPT and Codex). Upload it in the OpenAI Plugins dashboard to update the
listing copy, keywords, starter prompts, onboarding skill, or skills.

```bash
npm run build:chatgpt-plugin
```

The build writes `.chatgpt-plugin/dist/krea-chatgpt-plugin.zip`, laid out like the
package the dashboard exports (`.codex-plugin/plugin.json` plus `skills/`), with
the plugin's existing MCP server declared in `.mcp.json` and the Krea logo from
`assets/` (1024×1024, the dashboard maximum) as the app icon. The MCP server is
`https://api.krea.ai/openai-mcp`, with OAuth through krea.ai. The dashboard rejects
a package that omits that server, and the server's origin can't change.

The build fails if the plugin name (`app-6a456b312b388191823141ebd1b0f461`), display
name (`Krea`), skills path, MCP declaration, author, developer name, category, capabilities, or website,
support, privacy, and terms URLs differ from the live package, or if listing text
exceeds OpenAI's submission limits.

Bump `version` for each upload. It is independent of the repository `VERSION`.
