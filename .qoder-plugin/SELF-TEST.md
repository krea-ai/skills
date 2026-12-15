# Krea AI — Qoder plugin self-test report

## 1. Basic information

- Extension: Krea AI (`krea`), Plugin
- Version: TODO copy from `.qoder-plugin/plugin.json` inside the submitted ZIP
- Test date: TODO YYYY-MM-DD

## 2. Test environment and prerequisites

- Qoder client version and OS: TODO
- Runtime: internet access to Krea's hosted MCP server; no local MCP server.
- Account: dedicated Krea test account with generation credits. Prepare a distinctively named test file in each of two workspaces.
- Artifact: `krea-qoder-plugin.zip` (test the exact ZIP submitted for review).

## 3. Test cases

Replace each TODO with observations and redacted evidence, and set status to Pass or Fail. Remove private identifiers, signed URLs, credentials, and personal data from all evidence. Provide review authorization only through Review Test Materials.

| Objective | Input / steps | Expected result | Actual result | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| Import and load | In Extensions → Plugins → Add Plugin, import the ZIP and enable Krea AI. | The submitted version loads with krea-generate, krea-marketing, krea-motion and the krea MCP server. | TODO | Not Tested | TODO installation screenshot |
| OAuth connection | With no existing Krea connection, connect krea, sign in, authorize the first test workspace and return to Qoder. | The callback completes, the server is ready and generation tools appear without an API key. | TODO | Not Tested | TODO connected tools screenshot |
| Workspace scope | Ask “List my Krea files and check my balance.” Compare with the selected workspace in Krea. | Only the first workspace's test file appears, not the second's. The balance matches. | TODO | Not Tested | TODO redacted response |
| Image generation | Ask “Generate one square studio photo of a blue ceramic cup on cream. Show the cost first.” Approve one generation after reviewing the estimate. | krea-generate guides the tool calls. One job is submitted and returns a job ID. | TODO | Not Tested | TODO prompt and tool calls |
| Async status | Follow the same job with `get_job` until terminal. Ask “Check that job without submitting another” if needed. | Calls reuse the job ID, report actual status and finish with an output reference. No duplicate submission. | TODO | Not Tested | TODO status history |
| Asset retrieval | Ask “Return the image link for that job.” Open it with the test account. | The link resolves to the generated cup image in the authorized workspace. | TODO | Not Tested | TODO image preview |
| Unauthenticated error | Disconnect Krea, ask “Check my Krea balance” and cancel any sign-in prompt. | Qoder requests authorization or explains how to reconnect. It does not invent a balance. | TODO | Not Tested | TODO prompt or error |

## 4. Known limitations and notes

Generation consumes workspace credits and completion times vary. TODO record any failures, untested scenarios and workarounds before submission.
